"""Inference on hypothesis coefficients (PLAN §5.4 "tests with examiner-clustered standard errors"; §5.2 H6).

clustered_logit: binomial GLM (logit link) on standardised numeric covariates + fixed-effect dummies, with
cluster-robust (examiner) covariance. Coefficients are per one SD of the covariate.
wald_test: joint cluster-robust Wald test that a set of coefficients is zero. With a clustered covariance a
likelihood-ratio statistic has no chi-square reference, so the robust Wald test replaces the LR test.
mcfadden_r2: 1 - logL(model) / logL(null), the null predicting the sample base rate.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats


def mcfadden_r2(y, p, eps: float = 1e-15) -> float:
    y = np.asarray(y, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), eps, 1 - eps)
    ll = np.sum(y * np.log(p) + (1 - y) * np.log(1 - p))
    b = np.clip(y.mean(), eps, 1 - eps)
    ll0 = np.sum(y * np.log(b) + (1 - y) * np.log(1 - b))
    return float(1 - ll / ll0)


def clustered_logit(df: pd.DataFrame, y: str, x_cols, cluster: str, fe_cols=()) -> dict:
    d = df[[y, cluster, *x_cols, *fe_cols]].dropna(subset=[y, cluster, *x_cols]).copy()
    X = (d[list(x_cols)] - d[list(x_cols)].mean()) / d[list(x_cols)].std(ddof=0).replace(0, 1)
    if fe_cols:
        X = pd.concat([X, pd.get_dummies(d[list(fe_cols)].astype(str), drop_first=True, dtype=float)], axis=1)
    X = sm.add_constant(X, has_constant="add")
    yv = d[y].astype(float).to_numpy()
    groups = pd.factorize(d[cluster])[0]
    model = sm.GLM(yv, X, family=sm.families.Binomial())
    rob = model.fit(cov_type="cluster", cov_kwds={"groups": groups})
    naive = model.fit()
    ci = rob.conf_int()
    table = pd.DataFrame({"coef": rob.params, "se": rob.bse, "z": rob.tvalues, "p": rob.pvalues,
                          "ci_low": ci[0], "ci_high": ci[1], "se_naive": naive.bse}).loc[list(x_cols)]
    return {"table": table, "n": int(len(d)), "n_clusters": int(groups.max() + 1),
            "mcfadden_r2": mcfadden_r2(yv, rob.fittedvalues), "_fit": rob}


def wald_test(res: dict, terms) -> dict:
    fit = res["_fit"]
    names = list(fit.params.index)
    R = np.zeros((len(terms), len(names)))
    for i, t in enumerate(terms):
        R[i, names.index(t)] = 1.0
    b = R @ fit.params.to_numpy()
    V = R @ fit.cov_params().to_numpy() @ R.T
    chi2 = float(b @ np.linalg.solve(V, b))
    return {"chi2": chi2, "df": len(terms), "p": float(stats.chi2.sf(chi2, len(terms)))}
