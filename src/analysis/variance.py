"""Variance decomposition with a mixed-effects logit (PLAN §5.2, H6 "should"; owner P1).

logit P(y=1) = b0 + u_examiner + u_art_unit, with u ~ N(0, sd^2), fit by variational Bayes
(statsmodels BinomialBayesMixedGLM). Shares on the latent scale: sd^2 / (sd_ex^2 + sd_au^2 + pi^2/3).
Examiners and art units are crossed, not nested (an examiner can move between art units).
Only examiners with >= `min_apps` applications enter (PLAN §3.5 threat 11 uses 20 for examiner analyses).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM

RESID = np.pi ** 2 / 3


def variance_shares(df: pd.DataFrame, y: str, examiner: str = "examiner_key", art_unit: str = "art_unit",
                    min_apps: int = 1) -> dict:
    d = df[[y, examiner, art_unit]].dropna().copy()
    d[y] = d[y].astype(int)
    keep = d.groupby(examiner)[y].transform("size") >= min_apps
    d = d[keep].reset_index(drop=True)
    d["ex"], d["au"] = d[examiner].astype(str), d[art_unit].astype(str)
    model = BinomialBayesMixedGLM.from_formula(f"{y} ~ 1", {"examiner": "0 + C(ex)", "art_unit": "0 + C(au)"}, d)
    fit = model.fit_vb()
    sd = dict(zip(model.vcp_names, np.exp(fit.vcp_mean)))
    v_ex, v_au = sd["examiner"] ** 2, sd["art_unit"] ** 2
    tot = v_ex + v_au + RESID
    return {"outcome": y, "n": len(d), "n_examiners": d["ex"].nunique(), "n_art_units": d["au"].nunique(),
            "base_rate": float(d[y].mean()), "sd_examiner": float(sd["examiner"]), "sd_art_unit": float(sd["art_unit"]),
            "share_examiner": v_ex / tot, "share_art_unit": v_au / tot, "share_residual": RESID / tot}
