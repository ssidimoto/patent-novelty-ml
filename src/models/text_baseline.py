"""R6-a (PLAN §4.1): TF-IDF + logistic regression on claim 1.

The vectoriser lives inside the pipeline, so its vocabulary and IDF are always fit on the training
rows only. `text_scores` gives out-of-fold scores on training rows (for stacking, M6+M5) and
scores from the model fit on all training rows elsewhere.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline

TOKEN = r"(?u)\b[a-zA-Z][a-zA-Z0-9\-]+\b"


def fit_text_model(texts: pd.Series, y, C: float = 1.0, min_df: int = 3, max_features: int = 200_000,
                   ngram_range=(1, 2)) -> Pipeline:
    pipe = Pipeline([
        ("tfidf", TfidfVectorizer(lowercase=True, sublinear_tf=True, min_df=min_df, max_df=0.9,
                                  ngram_range=ngram_range, max_features=max_features, token_pattern=TOKEN)),
        ("lr", LogisticRegression(C=C, max_iter=3000, solver="liblinear")),
    ])
    return pipe.fit(pd.Series(texts).fillna(""), np.asarray(y).astype(int))


def choose_C(texts: pd.Series, y, groups, Cs=(0.3, 1.0, 3.0, 10.0), cv_folds: int = 5, **kw) -> tuple[float, dict]:
    """Grouped cross-validation on the training rows only; returns the C with the best mean AUROC."""
    texts = pd.Series(texts).reset_index(drop=True).fillna("")
    y, groups = np.asarray(y).astype(int), np.asarray(groups)
    scores = {}
    for C in Cs:
        s = []
        for tr, te in GroupKFold(n_splits=cv_folds).split(texts, y, groups):
            m = fit_text_model(texts.iloc[tr], y[tr], C=C, **kw)
            s.append(roc_auc_score(y[te], m.predict_proba(texts.iloc[te])[:, 1]))
        scores[C] = float(np.mean(s))
    return max(scores, key=scores.get), scores


def text_scores(texts: pd.Series, y, train_mask, groups, C: float = 1.0, cv_folds: int = 5, **kw) -> np.ndarray:
    """P(y=1) for every row: out-of-fold on training rows, fit-on-all-training elsewhere."""
    texts = pd.Series(texts).reset_index(drop=True).fillna("")
    y, train_mask, groups = np.asarray(y), np.asarray(train_mask, dtype=bool), np.asarray(groups)
    out = np.full(len(texts), np.nan)
    tr_idx = np.flatnonzero(train_mask)
    for a, b in GroupKFold(n_splits=cv_folds).split(tr_idx, groups=groups[tr_idx]):
        m = fit_text_model(texts.iloc[tr_idx[a]], y[tr_idx[a]], C=C, **kw)
        out[tr_idx[b]] = m.predict_proba(texts.iloc[tr_idx[b]])[:, 1]
    full = fit_text_model(texts.iloc[tr_idx], y[tr_idx], C=C, **kw)
    rest = np.flatnonzero(~train_mask)
    if len(rest):
        out[rest] = full.predict_proba(texts.iloc[rest])[:, 1]
    return out
