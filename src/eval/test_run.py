"""The one test-set run (PLAN §5.1 "locked test set"; TEAM_WORKPLAN §3 "Test-set run").

This is the ONLY code that reads data/locked/. It refuses unless
  1. PREREGISTRATION.md exists and has exactly one "Status:" line, and that line is "Status: FROZEN";
  2. the caller passes the exact confirmation phrase (see scripts/run_test.py);
  3. reports/test_run/ does not exist yet (the test set is evaluated once).
It creates reports/test_run/STARTED.json BEFORE reading anything locked, so a crash or Ctrl-C still blocks a rerun.

Every pre-registered analysis comes out of this one call (`evaluate`), with models refit on train + val by the
same procedure as on validation and scored on test:
  - the ladder, targets core and multi; pooled, per IPC subclass, per filing quarter (PLAN §5.4 "across subclasses
    and test months"), and two robustness subsets: claim 1 without a §101 rejection, unflagged office actions;
    all from the same fitted models;
  - per-row predictions, reliability and ladder plots, fixed-effect coverage;
  - H6-simple (N5 examiner rates added to R0 + FE, for "has §102" and "has §103") with the difference of the two
    gains under one examiner-clustered bootstrap;
  - H2 (Tan): LPM with examiner fixed effects, unfamiliarity -> §102 / §103 on claim 1.
The ladder files are written first. The extra analyses run afterwards, each guarded: an error there is recorded in
run_info.json and never aborts the run. `scripts/rehearse_test_run.py` runs the same `evaluate` train -> val.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import time
import traceback
from pathlib import Path

import numpy as np
import pandas as pd

from src.eval.bootstrap import cluster_codes, cluster_weights, paired_delta, _valid
from src.eval.inference import mcfadden_r2
from src.eval.metrics import auroc, plot_ladder, plot_reliability
from src.models.frame import load_frame
from src.models.ladder import FAMILIES, FE, _pipeline, add_fixed_effects, make_target, results_by_subset, run_ladder

CONFIRM_PHRASE = "I-HAVE-PREREGISTERED-AND-RUN-THE-TEST-SET-ONCE"
TARGETS = ("core", "multi")     # Gate G1 = NO-GO: faom_art is not pre-registered. A target with no labelled rows is skipped
ROOT_DEFAULT = Path(__file__).resolve().parents[2]


class TestRunRefused(RuntimeError):
    __test__ = False      # not a pytest test class


def _out(root: Path) -> Path:
    return root / "reports" / "test_run"


def guard(root, confirm: str) -> Path:
    root = Path(root)
    pre = root / "PREREGISTRATION.md"
    if not pre.exists():
        raise TestRunRefused("PREREGISTRATION.md not found: pre-register before the test run")
    status = re.findall(r"^Status:[ \t]*(.*?)[ \t]*$", pre.read_text(), flags=re.MULTILINE)
    if status != ["FROZEN"]:
        raise TestRunRefused(f"PREREGISTRATION.md needs exactly one 'Status: FROZEN' line (found Status lines: {status})")
    if confirm != CONFIRM_PHRASE:
        raise TestRunRefused("wrong or missing --confirm phrase (see the docstring of scripts/run_test.py)")
    if _out(root).exists():
        raise TestRunRefused(f"the test set was already run (or a run started): {_out(root)} exists; results are frozen")
    return pre


# ---------------------------------------------------------------------------------------------------- subsets
def _subset_specs(ev: pd.DataFrame) -> list[tuple[str, np.ndarray, str | None]]:
    """(by, label per eval row, the only subset to keep or None = keep all incl. pooled)."""
    quarter = pd.to_datetime(ev["filing_date"]).dt.to_period("Q").astype(str).to_numpy()
    specs = [("subclass", ev["ipc_main"].astype(str).to_numpy(), None),
             ("filing_quarter", quarter, "*")]
    if "c1_101" in ev:
        c = ev["c1_101"].astype("boolean").fillna(False).to_numpy(dtype=bool)
        specs.append(("claim1_101", np.where(c, "claim1_101", "no_claim1_101"), "no_claim1_101"))
    if "oa_flag_any" in ev:
        f = pd.to_numeric(ev["oa_flag_any"], errors="coerce").fillna(0).astype(int).to_numpy() != 0
        specs.append(("oa_flag", np.where(f, "flagged", "unflagged"), "unflagged"))
    return specs


# ---------------------------------------------------------------------------------------------------- H6
def _fit_predict(d, num, y, tr, ev, C=1.0):
    X = d[num + FE].copy()
    for c in FE:
        X[c] = X[c].astype(str)
    m = _pipeline(num, FE, "lr", C=C).fit(X[tr], y[tr].astype(int))
    return m.predict_proba(X[ev])[:, 1]


def h6_simple(df, train, ev, n_boot=2000, seed=0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Same specification as scripts/p23_hypotheses.py (H6-simple): R0 + FE vs R0 + FE + N5, LR with C = 1, for
    y102_h2 and y103_h2; plus the difference of the two ΔAUROC on the rows labelled for both, from one
    examiner-clustered bootstrap (the same resample for both outcomes)."""
    d = add_fixed_effects(df).reset_index(drop=True)
    r0, n5 = FAMILIES["R0"], [c for c in FAMILIES["N5"] if c in d]
    n5_ok = d[n5].notna().all(1).to_numpy()
    both = n5_ok.copy()
    for t in ("y102_h2", "y103_h2"):
        both &= pd.to_numeric(d[t], errors="coerce").notna().to_numpy()
    rows, store = [], {}
    for t in ("y102_h2", "y103_h2"):
        yy = pd.to_numeric(d[t], errors="coerce").to_numpy(dtype=float)
        mm = ~np.isnan(yy) & n5_ok
        tr, e = train & mm, ev & mm
        p0, p1 = _fit_predict(d, r0, yy, tr, e), _fit_predict(d, r0 + n5, yy, tr, e)
        yv, cl = yy[e].astype(int), d["examiner_key"].to_numpy()[e]
        dl = paired_delta(yv, p1, p0, cl, n_boot=n_boot, seed=seed)
        rows.append({"target": t, "n_eval": int(e.sum()), "base_rate": yv.mean(), "auroc_R0": dl["metric_b"],
                     "auroc_R0_N5": dl["metric_a"], "delta": dl["delta"], "ci_low": dl["ci_low"],
                     "ci_high": dl["ci_high"], "p_value": dl["p_value"],
                     "mcfadden_R0": mcfadden_r2(yv, p0), "mcfadden_R0_N5": mcfadden_r2(yv, p1)})
        idx = np.flatnonzero(e)
        store[t] = pd.DataFrame({"y": yv, "p0": p0, "p1": p1}, index=idx)
    common = np.flatnonzero(ev & both)
    a, b = store["y103_h2"].loc[common], store["y102_h2"].loc[common]
    codes = cluster_codes(d["examiner_key"].to_numpy()[common])
    rng = np.random.default_rng(seed)
    ya, yb = a.y.to_numpy(), b.y.to_numpy()

    def gap(w=None):
        return (auroc(ya, a.p1.to_numpy(), w) - auroc(ya, a.p0.to_numpy(), w)) - \
               (auroc(yb, b.p1.to_numpy(), w) - auroc(yb, b.p0.to_numpy(), w))
    vals = []
    for _ in range(n_boot):
        w = cluster_weights(codes, rng)
        if _valid(ya, w) and _valid(yb, w):
            vals.append(gap(w))
    vals = np.asarray(vals)
    est = gap()
    lo, hi = np.quantile(vals, [0.025, 0.975])
    pval = min(1.0, 2 * min((np.sum(vals <= 0) + 1) / (len(vals) + 1), (np.sum(vals >= 0) + 1) / (len(vals) + 1)))
    diff = pd.DataFrame([{"comparison": "gain(y103_h2) - gain(y102_h2)", "n_eval": len(common), "delta": est,
                          "ci_low": float(lo), "ci_high": float(hi), "p_value": float(pval), "n_boot_used": len(vals)}])
    return pd.DataFrame(rows), diff


# ---------------------------------------------------------------------------------------------------- H2
def h2_tan(df, ev, root=ROOT_DEFAULT) -> pd.DataFrame:
    """Tan's specification from scripts/p2_run_h2.py (lpm_fe: OLS, examiner FE, examiner-clustered SEs,
    unfamiliarity = −fleming_comp_fam_mg standardised within the sample) on the evaluation rows."""
    spec = importlib.util.spec_from_file_location("p2_run_h2", Path(root) / "scripts" / "p2_run_h2.py")
    h2 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h2)
    d = df.loc[np.asarray(ev, bool)].copy()
    d = d[d["y_core"].notna()].copy()
    d["unfam"] = -pd.to_numeric(d["fleming_comp_fam_mg"], errors="coerce").astype(float)
    for c in list(FAMILIES["R0"]) + h2.OUTCOMES:
        d[c] = pd.to_numeric(d[c], errors="coerce").astype(float)
    d["examiner_key"] = d["examiner_key"].astype("string")
    rows = []
    for y in h2.OUTCOMES:
        r = h2.lpm_fe(d, y)
        rows.append({"outcome": y, "model": "lpm_examFE", **r, "coef_pp": 100 * r["coef"],
                     "tan_coef": h2.TAN.get(y, np.nan),
                     "sign_agrees_tan": (np.sign(r["coef"]) == np.sign(h2.TAN[y])) if y in h2.TAN else np.nan})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------------------------------- evaluate
def evaluate(df: pd.DataFrame, train, ev, out: Path, tag: str, n_boot: int = 2000, cv_folds: int = 5,
             with_text: bool = True, root=ROOT_DEFAULT) -> dict:
    """All pre-registered analyses, fit on `train`, scored on `ev`. Writes into `out`; returns the run info."""
    out = Path(out)
    (out / "figures").mkdir(parents=True, exist_ok=True)
    train, ev = np.asarray(train, bool), np.asarray(ev, bool)
    mets, comps, n_lab, fe_cov, errors = [], [], {}, {}, {}
    for target in TARGETS:
        _, keep = make_target(df, target)
        if not (keep & train).any() or not (keep & ev).any():
            continue
        res = run_ladder(df, train, ev, target=target, n_boot=n_boot, cv_folds=cv_folds, with_text=with_text)
        evf = df.iloc[res["eval_index"]].reset_index(drop=True)
        for by, values, only in _subset_specs(evf):
            m, c = results_by_subset(res, values, n_boot=n_boot)
            if only is not None:                                   # pooled once is enough
                m, c = m[m.subset != "pooled"], c[c.subset != "pooled"]
                if only != "*":
                    m, c = m[m.subset == only], c[c.subset == only]
            mets.append(m.assign(target=target, by=by)); comps.append(c.assign(target=target, by=by))
        n_lab[target] = int(len(res["y_eval"]))
        fe_cov[target] = {k: round(v, 4) for k, v in res["fe_coverage"].items()}
        k = res["eval_keep"]
        pr = evf.loc[k, [c for c in ["app_id", "examiner_key", "ipc_main", "filing_date", "c1_101", "oa_flag_any"]
                         if c in evf]].reset_index(drop=True)
        pr["y"] = res["y_eval"]
        for rung, p in res["predictions"].items():
            pr[f"p_{rung}"] = p[k]
        pr.to_parquet(out / f"predictions_{target}_{tag}.parquet", index=False)
        res["metrics"].to_csv(out / f"ladder_fit_{target}_{tag}.csv", index=False)       # C and feature lists
        try:
            plot_reliability({r: (res["y_eval"], p[k]) for r, p in res["predictions"].items()},
                             out / "figures" / f"reliability_{target}_{tag}.png", title=f"Reliability, {tag} ({target})")
            plot_ladder(res["metrics"], out / "figures" / f"ladder_{target}_{tag}.png", title=f"Model ladder, {tag} ({target})")
        except Exception:  # noqa: BLE001
            errors[f"plots_{target}"] = traceback.format_exc()
    pd.concat(mets, ignore_index=True).to_csv(out / f"metrics_{tag}.csv", index=False)
    pd.concat(comps, ignore_index=True).to_csv(out / f"comparisons_{tag}.csv", index=False)

    try:
        h6, h6d = h6_simple(df, train, ev, n_boot=n_boot)
        h6.to_csv(out / f"h6_{tag}.csv", index=False)
        h6d.to_csv(out / f"h6_difference_{tag}.csv", index=False)
    except Exception:  # noqa: BLE001
        errors["h6"] = traceback.format_exc()
    try:
        h2_tan(df, ev, root=root).to_csv(out / f"h2_tan_{tag}.csv", index=False)
    except Exception:  # noqa: BLE001
        errors["h2"] = traceback.format_exc()
    return {"targets": list(n_lab), "n_eval_labelled": n_lab, "fe_coverage": fe_cov, "errors": errors,
            "n_boot": n_boot, "cv_folds": cv_folds}


def run_test_once(root, confirm: str, n_boot: int = 2000, cv_folds: int = 5, with_text: bool = True) -> Path:
    root = Path(root)
    pre = guard(root, confirm)
    out = _out(root)
    out.mkdir(parents=True, exist_ok=False)                  # exclusive: a concurrent second run fails here
    sha = hashlib.sha256(pre.read_bytes()).hexdigest()
    (out / "STARTED.json").write_text(json.dumps({"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                                  "preregistration_sha256": sha}, indent=2))
    test_labels = pd.read_parquet(root / "data" / "locked" / "labels_test.parquet")
    df = load_frame(root, extra_labels=test_labels)
    train = df["split"].isin(["train", "val"]).to_numpy()
    test = (df["split"] == "test").to_numpy()
    info = evaluate(df, train, test, out, "test", n_boot=n_boot, cv_folds=cv_folds, with_text=with_text, root=ROOT_DEFAULT)
    info = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "preregistration_sha256": sha,
            "n_test_labelled": info.pop("n_eval_labelled"), **info}
    (out / "run_info.json").write_text(json.dumps(info, indent=2, default=str))
    return out
