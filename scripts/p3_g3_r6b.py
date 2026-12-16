"""Gate G3 (on TRAIN) and R6-b (frozen PaECTER claim-1 embedding + logistic regression; reported on validation).

G3 (PLAN §4.2 N4, TEAM_WORKPLAN checkpoints): out-of-fold (5-fold, grouped by family) predictions on training
rows of the core target, from R0 + fixed effects + exam_n_set + exam_maxsim (own) versus the same with
exam_maxsim_placebo (colleague, matched set size). GO if the own-examiner model beats the placebo model:
paired ΔAUROC > 0 with the examiner-clustered 95% CI above 0. Validation rows are not used.
R6-b: LR on the 768-d claim-1 embedding (C by grouped CV on train), AUROC on validation with an
examiner-clustered CI; also writes out-of-fold / validation scores to parts/r6b_scores.parquet.
Inputs: data/processed/features_text.parquet, data/processed/parts/focal_emb.npy + focal_emb.parquet (cluster).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.model_selection import GroupKFold  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from src.eval.bootstrap import metric_ci, paired_delta  # noqa: E402
from src.models.frame import load_frame  # noqa: E402
from src.models.ladder import FAMILIES, _pipeline, add_fixed_effects, make_target, FE  # noqa: E402
from src.paths import reports_dir  # noqa: E402


def oof(df, num, cat, y, groups, C=1.0, folds=5):
    p = np.full(len(df), np.nan)
    X = df[num + cat].copy()
    for c in cat:
        X[c] = X[c].astype(str)
    for a, b in GroupKFold(n_splits=folds).split(X, y, groups):
        m = _pipeline(num, cat, "lr", C=C).fit(X.iloc[a], y[a].astype(int))
        p[b] = m.predict_proba(X.iloc[b])[:, 1]
    return p


def g3(df):
    d = add_fixed_effects(df).reset_index(drop=True)
    y, keep = make_target(d, "core")
    tr = d[(d.split == "train").to_numpy() & keep & d.exam_maxsim.notna().to_numpy()
           & d.exam_maxsim_placebo.notna().to_numpy()].reset_index(drop=True)
    yt = (tr.y_core == "102").astype(int).to_numpy()
    groups = tr.family_id.astype(str).to_numpy()
    base = FAMILIES["R0"] + ["exam_n_set"]
    p_own = oof(tr, base + ["exam_maxsim"], FE, yt, groups)
    p_pla = oof(tr, base + ["exam_maxsim_placebo"], FE, yt, groups)
    p_0 = oof(tr, base, FE, yt, groups)
    dl = paired_delta(yt, p_own, p_pla, tr.examiner_key.to_numpy())
    d0 = paired_delta(yt, p_own, p_0, tr.examiner_key.to_numpy())
    r = {"n_train": len(tr), "auroc_own": roc_auc_score(yt, p_own), "auroc_placebo": roc_auc_score(yt, p_pla),
         "auroc_base": roc_auc_score(yt, p_0), "delta_own_vs_placebo": dl["delta"], "ci_low": dl["ci_low"],
         "ci_high": dl["ci_high"], "p_value": dl.get("p_value"), "delta_own_vs_base": d0["delta"],
         "own_vs_base_ci_low": d0["ci_low"], "own_vs_base_ci_high": d0["ci_high"],
         "corr_own_placebo": float(np.corrcoef(tr.exam_maxsim, tr.exam_maxsim_placebo)[0, 1]),
         "mean_own": tr.exam_maxsim.mean(), "mean_placebo": tr.exam_maxsim_placebo.mean()}
    r["decision"] = "GO" if r["ci_low"] > 0 else "NO-GO"
    return pd.DataFrame([r])


def r6b(df, emb_keys, emb):
    pos = dict(zip(emb_keys, range(len(emb_keys))))
    y, keep = make_target(df.reset_index(drop=True), "core")
    d = df.reset_index(drop=True)
    tr = np.flatnonzero((d.split == "train").to_numpy() & keep)
    va = np.flatnonzero((d.split == "val").to_numpy() & keep)
    X = emb[[pos[a] for a in d.app_id]].astype(np.float32)
    groups = d.family_id.astype(str).to_numpy()
    best, scores = None, {}
    for C in (0.01, 0.1, 1.0, 10.0):
        s = []
        for a, b in GroupKFold(n_splits=5).split(tr, groups=groups[tr]):
            m = LogisticRegression(C=C, max_iter=3000).fit(X[tr[a]], y[tr[a]].astype(int))
            s.append(roc_auc_score(y[tr[b]], m.predict_proba(X[tr[b]])[:, 1]))
        scores[C] = float(np.mean(s))
    best = max(scores, key=scores.get)
    out = np.full(len(d), np.nan)
    for a, b in GroupKFold(n_splits=5).split(tr, groups=groups[tr]):
        m = LogisticRegression(C=best, max_iter=3000).fit(X[tr[a]], y[tr[a]].astype(int))
        out[tr[b]] = m.predict_proba(X[tr[b]])[:, 1]
    m = LogisticRegression(C=best, max_iter=3000).fit(X[tr], y[tr].astype(int))
    rest = np.flatnonzero((d.split == "val").to_numpy())
    out[rest] = m.predict_proba(X[rest])[:, 1]
    ci = metric_ci(y[va].astype(int), out[va], d.examiner_key.to_numpy()[va])
    res = pd.DataFrame([{"rung": "R6-b", "C": best, "cv_auroc_train": scores[best], "n_val": len(va),
                         "auroc_val": roc_auc_score(y[va], out[va]), **{f"auroc_{k}": v for k, v in ci.items()}}])
    sc = pd.DataFrame({"app_id": d.app_id, "r6b_score": out})
    return res, sc


def main():
    P = ROOT / "data/processed"
    df = load_frame(ROOT)
    g = g3(df)
    g.round(4).to_csv(reports_dir(ROOT) / "g3_gate_train.csv", index=False)
    print("G3 (train, out-of-fold):\n", g.round(4).T.to_string())
    if (P / "parts/focal_emb.npy").exists():
        k = pd.read_parquet(P / "parts/focal_emb.parquet").key.to_numpy()
        res, sc = r6b(df, k, np.load(P / "parts/focal_emb.npy"))
        res.round(4).to_csv(reports_dir(ROOT) / "r6b_val.csv", index=False)
        sc.to_parquet(P / "parts/r6b_scores.parquet", index=False)
        print("R6-b:\n", res.round(4).T.to_string())


if __name__ == "__main__":
    main()
