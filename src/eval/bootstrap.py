"""Bootstrap clustered by examiner (PLAN §5.4).

Applications of one examiner share the examiner's leniency, so they are not independent: we resample
whole examiners with replacement. A resample is represented by row weights (the number of times the
row's examiner was drawn), which keeps paired comparisons exact: both models see the same resample.
Rows without an examiner become their own singleton cluster (never one big "missing" cluster).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.eval.metrics import auroc


def cluster_codes(clusters) -> np.ndarray:
    s = pd.Series(clusters).astype("object")
    codes, _ = pd.factorize(s, use_na_sentinel=True)
    codes = codes.copy()
    miss = codes < 0
    start = codes.max() + 1 if (~miss).any() else 0
    codes[miss] = np.arange(start, start + miss.sum())
    return codes


def cluster_weights(codes: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    k = int(codes.max()) + 1
    counts = rng.multinomial(k, np.full(k, 1.0 / k))
    return counts[codes]


def _valid(y, w) -> bool:
    pos = np.sum(w * (y == 1))
    neg = np.sum(w * (y == 0))
    return pos > 0 and neg > 0


def metric_ci(y, p, clusters, metric=auroc, n_boot: int = 2000, seed: int = 0, alpha: float = 0.05) -> dict:
    y, p = np.asarray(y).astype(int), np.asarray(p, dtype=float)
    codes = cluster_codes(clusters)
    rng = np.random.default_rng(seed)
    vals, skipped = [], 0
    for _ in range(n_boot):
        w = cluster_weights(codes, rng)
        if not _valid(y, w):
            skipped += 1
            continue
        vals.append(metric(y, p, w))
    vals = np.asarray(vals)
    lo, hi = (np.quantile(vals, [alpha / 2, 1 - alpha / 2]) if len(vals) else (np.nan, np.nan))
    return {"estimate": metric(y, p), "ci_low": float(lo), "ci_high": float(hi),
            "n_boot_used": len(vals), "n_skipped": skipped, "n_clusters": int(codes.max()) + 1}


def paired_delta(y, p_a, p_b, clusters, metric=auroc, n_boot: int = 2000, seed: int = 0, alpha: float = 0.05) -> dict:
    """metric(A) - metric(B) on the same examiner-clustered resamples. Two-sided bootstrap p-value."""
    y = np.asarray(y).astype(int)
    p_a, p_b = np.asarray(p_a, dtype=float), np.asarray(p_b, dtype=float)
    codes = cluster_codes(clusters)
    rng = np.random.default_rng(seed)
    deltas, skipped = [], 0
    for _ in range(n_boot):
        w = cluster_weights(codes, rng)
        if not _valid(y, w):
            skipped += 1
            continue
        deltas.append(metric(y, p_a, w) - metric(y, p_b, w))
    d = np.asarray(deltas)
    ma, mb = metric(y, p_a), metric(y, p_b)
    if len(d):
        lo, hi = np.quantile(d, [alpha / 2, 1 - alpha / 2])
        if np.all(d == 0):
            pval = 1.0
        else:
            pval = min(1.0, 2 * min((np.sum(d <= 0) + 1) / (len(d) + 1), (np.sum(d >= 0) + 1) / (len(d) + 1)))
    else:
        lo = hi = pval = np.nan
    return {"metric_a": ma, "metric_b": mb, "delta": ma - mb, "ci_low": float(lo), "ci_high": float(hi),
            "p_value": float(pval), "n_boot_used": len(d), "n_skipped": skipped,
            "n_clusters": int(codes.max()) + 1}
