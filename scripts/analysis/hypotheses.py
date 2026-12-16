"""Hypothesis analyses on train (coefficients) and validation (prediction): H1, H4, H5, H6-simple.

H1  core: logit of §102 (vs §103-only) on standardised A1, A2, D_emb, D_ipc, maxsim, Fleming combination
    familiarity, with R0 controls and subclass + half-year dummies, examiner-clustered SEs; pooled and per subclass.
    Prediction side: validation ΔAUROC of R0+FE+A1 vs R0+FE+maxsim (fit on train).
H1  multi: within §103-only, y103_multi on the same measures plus A2 - A2_placebo.
H4  own (exam_maxsim) and placebo (exam_maxsim_placebo) entered jointly, + exam_n_set; validation ΔAUROC own vs placebo.
H5  retrieval recall of the examiner's first-CTNF references (top-K), and validation error of the text model
    (R0+FE+R5+N1) by whether any examiner reference was retrieved.
H6  y102_h2 / y103_h2: validation ΔAUROC and McFadden R² when the N5 examiner/art-unit rates are added to R0+FE.
Writes hypotheses_*.csv into results/hypotheses/ (or $RESULTS_DIR/hypotheses/). Never reads data/locked/; never touches test rows.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import log_loss, roc_auc_score  # noqa: E402

from src.eval.bootstrap import paired_delta  # noqa: E402
from src.eval.inference import clustered_logit, mcfadden_r2  # noqa: E402
from src.models.frame import load_frame  # noqa: E402
from src.models.ladder import FAMILIES, _pipeline, add_fixed_effects  # noqa: E402
from src.paths import results_dir  # noqa: E402

R0 = FAMILIES["R0"]
FE = ["ipc_main", "art_unit_fe", "half_year"]
REP = results_dir(ROOT, "hypotheses")


def fit_predict(d, num, y, tr, ev, C=1.0):
    X = d[num + FE].copy()
    for c in FE:
        X[c] = X[c].astype(str)
    m = _pipeline(num, FE, "lr", C=C).fit(X[tr], y[tr].astype(int))
    return m.predict_proba(X[ev])[:, 1]


def coef_table(d, y, x, tag):
    rows = []
    for sub, g in [("pooled", d)] + list(d.groupby("ipc_main")):
        fe = ["half_year"] + (["ipc_main"] if sub == "pooled" else [])
        try:
            r = clustered_logit(g.assign(_y=y.loc[g.index]), "_y", x + R0, "examiner_key", fe_cols=fe)
        except Exception as e:  # noqa: BLE001
            print(tag, sub, "failed:", e); continue
        t = r["table"].loc[x].reset_index().rename(columns={"index": "term"})
        t.insert(0, "subclass", sub); t.insert(0, "analysis", tag)
        t["n"], t["mcfadden_r2"] = r["n"], r["mcfadden_r2"]
        rows.append(t)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def main():
    df = add_fixed_effects(load_frame(ROOT)).reset_index(drop=True)
    df["A2_net"] = df["A2"] - df["A2_placebo"]
    tr_all, va_all = (df.split == "train").to_numpy(), (df.split == "val").to_numpy()
    out = {}

    # ---- H1 core
    core = df.y_core.isin(["102", "103only"]).to_numpy()
    y = (df.y_core == "102").astype(float)
    x1 = [c for c in ["A1", "A2", "D_emb", "D_ipc", "maxsim", "fleming_comb_fam_mg"] if c in df]
    d = df[tr_all & core]
    out["h1_core_train"] = coef_table(d, y, x1, "H1 core (train)")
    dv = df[va_all & core]
    out["h1_core_val"] = coef_table(dv, y, x1, "H1 core (val)")
    m = core & df[["A1", "maxsim"]].notna().all(1).to_numpy()
    tr, ev = tr_all & m, va_all & m
    p_a1 = fit_predict(df, R0 + ["A1"], y.to_numpy(), tr, ev)
    p_ms = fit_predict(df, R0 + ["maxsim"], y.to_numpy(), tr, ev)
    p_both = fit_predict(df, R0 + ["A1", "A2", "maxsim"], y.to_numpy(), tr, ev)
    yv, cl = y.to_numpy()[ev].astype(int), df.examiner_key.to_numpy()[ev]
    pdl = [{"comparison": "R0+A1 vs R0+maxsim", **paired_delta(yv, p_a1, p_ms, cl)},
           {"comparison": "R0+A1+A2+maxsim vs R0+maxsim", **paired_delta(yv, p_both, p_ms, cl)}]

    # ---- H1 multi
    mu = ((df.y_core == "103only") & df.y103_multi.notna()).to_numpy()
    ym = pd.to_numeric(df.y103_multi, errors="coerce")
    xm = [c for c in ["A2", "A1", "A2_net", "D_emb", "D_ipc", "fleming_comb_fam_mg"] if c in df]
    out["h1_multi_train"] = coef_table(df[tr_all & mu], ym, xm, "H1 multi (train)")

    # ---- H4
    if "exam_maxsim_placebo" in df:
        x4 = ["exam_maxsim", "exam_maxsim_placebo", "exam_n_set", "maxsim"]
        out["h4_train"] = coef_table(df[tr_all & core], y, x4, "H4 (train)")
        m4 = core & df[["exam_maxsim", "exam_maxsim_placebo"]].notna().all(1).to_numpy()
        tr, ev = tr_all & m4, va_all & m4
        p_own = fit_predict(df, R0 + ["exam_n_set", "exam_maxsim"], y.to_numpy(), tr, ev)
        p_pla = fit_predict(df, R0 + ["exam_n_set", "exam_maxsim_placebo"], y.to_numpy(), tr, ev)
        pdl.append({"comparison": "H4: R0+own vs R0+colleague placebo",
                    **paired_delta(y.to_numpy()[ev].astype(int), p_own, p_pla, df.examiner_key.to_numpy()[ev])})
    out["prediction_deltas_val"] = pd.DataFrame(pdl)

    # ---- H5
    refs_p = ROOT / "data/processed/parts/oa_refs.parquet"
    cand_p = ROOT / "data/processed/parts/n1_candidates.parquet"
    if refs_p.exists() and cand_p.exists():
        refs = pd.read_parquet(refs_p)
        cand = pd.read_parquet(cand_p)
        hit = refs.merge(cand[["app_id", "doc_id", "rank"]], on=["app_id", "doc_id"], how="left")
        hit["found"] = hit["rank"].notna()
        rec = hit.groupby(["split", "action_type"]).agg(
            refs=("app_id", "size"), in_corpus=("doc_id", lambda s: s.notna().mean()),
            in_prior_art=("in_prior_art", "mean"), recall_at_50=("found", "mean"),
            recall_at_50_given_prior_art=("found", lambda s: s[hit.loc[s.index, "in_prior_art"]].mean()),
            recall_at_10=("rank", lambda s: (s <= 10).mean())).reset_index()
        out["h5_recall"] = rec
        found_app = hit.groupby("app_id").found.any()
        num = R0 + [c for c in FAMILIES["R5"] + FAMILIES["N1"] if c in df]
        m5 = core
        p = fit_predict(df, num, y.to_numpy(), tr_all & m5, va_all & m5)
        v = df[va_all & m5].assign(p=p, y=y[va_all & m5].to_numpy())
        v["found"] = v.app_id.map(found_app).fillna(False)
        rows = []
        for f, g in v.groupby("found"):
            rows.append({"examiner_ref_retrieved": f, "n": len(g), "base_rate": g.y.mean(),
                         "auroc": roc_auc_score(g.y, g.p) if g.y.nunique() > 1 else np.nan,
                         "log_loss": log_loss(g.y, np.clip(g.p, 1e-6, 1 - 1e-6), labels=[0, 1]),
                         "brier": float(np.mean((g.p - g.y) ** 2))})
        out["h5_error_by_found_val"] = pd.DataFrame(rows)

    # ---- H6-simple
    n5 = [c for c in FAMILIES["N5"] if c in df]
    rows = []
    for target in ["y102_h2", "y103_h2"]:
        yy = pd.to_numeric(df[target], errors="coerce")
        mm = yy.notna().to_numpy() & df[n5].notna().all(1).to_numpy()
        tr, ev = tr_all & mm, va_all & mm
        p0 = fit_predict(df, R0, yy.to_numpy(), tr, ev)
        p1 = fit_predict(df, R0 + n5, yy.to_numpy(), tr, ev)
        yv = yy.to_numpy()[ev].astype(int)
        dl = paired_delta(yv, p1, p0, df.examiner_key.to_numpy()[ev])
        rows.append({"target": target, "n_val": int(ev.sum()), "base_rate": yv.mean(),
                     "auroc_R0": dl["metric_b"], "auroc_R0_N5": dl["metric_a"], "delta": dl["delta"],
                     "ci_low": dl["ci_low"], "ci_high": dl["ci_high"],
                     "mcfadden_R0": mcfadden_r2(yv, p0), "mcfadden_R0_N5": mcfadden_r2(yv, p1)})
    out["h6_val"] = pd.DataFrame(rows)

    for k, t in out.items():
        t.round(4).to_csv(REP / f"hypotheses_{k}.csv", index=False)
        print(f"\n== {k}\n{t.round(3).to_string(index=False)}")


if __name__ == "__main__":
    main()
