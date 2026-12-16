"""H2, Tan (2023) replication (descriptive, hypothesis H2): Fleming unfamiliarity -> §102 / §103 on claim 1 at
the first non-final rejection. Train and val separately; the test split is never read.

    .venv/bin/python scripts/analysis/h2_tan.py

Unfamiliarity = −fleming_comp_fam_mg (Tan: −F), standardized within each estimation sample, so coefficients are
per 1 SD. Outcomes: y102, y103 (rows with y_core not null; no-art claim 1s are zeros) and the y102_h2 / y103_h2
versions. Controls: R0 (src.data.schema.R0_CONTROLS), standardized. Models:
  lpm_examFE           OLS with examiner fixed effects (within transformation, singleton examiners dropped),
                       examiner-clustered SEs: Tan's specification (LPM, examiner FE).
  lpm_examFE_sub_hy    + main-subclass (A61B/H04W) and filing half-year dummies: the corpus starts in 2004, so
                       familiarity grows mechanically with tᵢ and differs by subclass.
  logit / logit_sub_hy binomial GLM, examiner-clustered SEs (src.eval.inference.clustered_logit), no examiner
                       FE: a FE logit was not attempted (with ~1-2k examiner dummies it is expected to separate
                       on examiners with all-0 / all-1 outcomes). ame_pp = average marginal effect.
Writes results/hypotheses/h2_tan_val.csv (both splits).
Tan's §102 coefficient: −0.768 (LPM, claim level, examiner FE); we compare the sign only (different unit,
outcome window and scale). For §103 Tan reports teach-away +0.324*, other §103 +0.072 (n.s.): aggregate §103 has
no predicted sign here.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.data.schema import R0_CONTROLS  # noqa: E402
from src.eval.inference import clustered_logit  # noqa: E402

PROC = ROOT / "data" / "processed"
FEAT = PROC / "parts" / "classic_r1r2.parquet"
OUT = ROOT / "results" / "hypotheses" / "h2_tan_val.csv"
OUTCOMES = ["y102", "y103", "y102_h2", "y103_h2"]
TAN = {"y102": -0.768, "y102_h2": -0.768}
X = ["unfam"] + list(R0_CONTROLS)


def load() -> pd.DataFrame:
    lab = pd.read_parquet(PROC / "labels.parquet", columns=["app_id", "split", "y_core", *OUTCOMES])
    sl = pd.read_parquet(PROC / "slice.parquet",
                         columns=["app_id", "split", "examiner_key", "ipc_main", "filing_date", *R0_CONTROLS])
    feat = pd.read_parquet(FEAT, columns=["app_id", "fleming_comp_fam_mg"])
    assert set(lab["split"]) <= {"train", "val"}, "labels.parquet must not hold test rows"
    d = lab.merge(sl, on="app_id", how="left", suffixes=("", "_slice")).merge(feat, on="app_id", how="left")
    assert (d["split"] == d["split_slice"]).all() and set(d["split_slice"]) <= {"train", "val"}
    d = d[d["y_core"].notna()].copy()
    d["unfam"] = -d["fleming_comp_fam_mg"].astype(float)
    for c in R0_CONTROLS + OUTCOMES:
        d[c] = pd.to_numeric(d[c], errors="coerce").astype(float)
    fd = pd.to_datetime(d["filing_date"])
    d["half_year"] = fd.dt.year.astype(str) + "H" + np.where(fd.dt.month <= 6, "1", "2")
    d["examiner_key"] = d["examiner_key"].astype("string")
    return d


def _std(df: pd.DataFrame, cols) -> pd.DataFrame:
    return (df[cols] - df[cols].mean()) / df[cols].std(ddof=0).replace(0, 1)


def lpm_fe(d: pd.DataFrame, y: str, fe: str = "examiner_key", dummies=()) -> dict:
    d = d.dropna(subset=[y, fe, *X]).copy()
    d = d[d.groupby(fe)[fe].transform("size") > 1]                     # singletons carry no within variation
    Xm = _std(d, X)
    if dummies:
        Xm = pd.concat([Xm, pd.get_dummies(d[list(dummies)].astype(str), drop_first=True, dtype=float)], axis=1)
    g = d[fe].to_numpy()
    Xd = Xm - Xm.groupby(g).transform("mean")
    yd = d[y] - d[y].groupby(g).transform("mean")
    Xd = Xd.loc[:, Xd.abs().max() > 1e-12]                              # dummies nested in examiners vanish
    groups = pd.factorize(g)[0]
    fit = sm.OLS(yd.to_numpy(), Xd).fit(cov_type="cluster", cov_kwds={"groups": groups})
    ci = fit.conf_int().loc["unfam"]
    return {"coef": fit.params["unfam"], "se": fit.bse["unfam"], "p": fit.pvalues["unfam"], "ci_low": ci[0],
            "ci_high": ci[1], "n": len(d), "n_clusters": int(groups.max() + 1), "mean_y": d[y].mean(),
            "coef_pp": 100 * fit.params["unfam"], "ame_pp": np.nan}


def logit(d: pd.DataFrame, y: str, fe_cols=()) -> dict:
    d = d.dropna(subset=[y, "examiner_key", *X])
    r = clustered_logit(d, y, X, "examiner_key", fe_cols=list(fe_cols))
    t = r["table"].loc["unfam"]
    p = r["_fit"].fittedvalues
    return {"coef": t["coef"], "se": t["se"], "p": t["p"], "ci_low": t["ci_low"], "ci_high": t["ci_high"],
            "n": r["n"], "n_clusters": r["n_clusters"], "mean_y": d[y].mean(), "coef_pp": np.nan,
            "ame_pp": 100 * t["coef"] * float(np.mean(p * (1 - p)))}


def main() -> None:
    d = load()
    rows = []
    for split in ["train", "val"]:
        ds = d[d["split"] == split]
        for y in OUTCOMES:
            specs = {"lpm_examFE": lambda: lpm_fe(ds, y),
                     "lpm_examFE_sub_hy": lambda: lpm_fe(ds, y, dummies=("ipc_main", "half_year")),
                     "logit": lambda: logit(ds, y),
                     "logit_sub_hy": lambda: logit(ds, y, fe_cols=("ipc_main", "half_year"))}
            for model, fn in specs.items():
                r = fn()
                tan = TAN.get(y, np.nan)
                rows.append({"split": split, "outcome": y, "model": model, **r, "tan_coef": tan,
                             "sign_agrees_tan": (np.sign(r["coef"]) == np.sign(tan)) if not np.isnan(tan) else np.nan})
    res = pd.DataFrame(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    res.to_csv(OUT, index=False)
    with pd.option_context("display.width", 200, "display.max_columns", 30):
        print(res.round(4).to_string(index=False))
    print(f"\nwrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
