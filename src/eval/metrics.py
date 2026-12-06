"""Metrics for the binary and 3-class targets (PLAN §5.4). Not accuracy.

All functions accept optional sample weights; the clustered bootstrap passes resampling counts as
weights (a weight of k is the same as the row appearing k times).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score

EPS = 1e-15


def auroc(y, p, w=None) -> float:
    return float(roc_auc_score(y, p, sample_weight=w))


def auprc(y, p, w=None) -> float:
    return float(average_precision_score(y, p, sample_weight=w))


def binary_metrics(y, p, w=None) -> dict:
    y, p = np.asarray(y).astype(int), np.asarray(p, dtype=float)
    base = float(np.average(y, weights=w))
    pc = np.clip(p, EPS, 1 - EPS)
    out = {"n": int(len(y)) if w is None else float(np.sum(w)), "base_rate": base,
           "auroc": auroc(y, p, w), "auprc": auprc(y, p, w),
           "log_loss": float(log_loss(y, pc, sample_weight=w, labels=[0, 1])),
           "brier": float(brier_score_loss(y, pc, sample_weight=w))}
    out["auprc_lift"] = out["auprc"] / base if base > 0 else np.nan
    return out


def multiclass_metrics(y, P, classes) -> dict:
    """One-vs-rest AUROC per class and macro, multi-class log-loss (for the gated 3-class label)."""
    y = np.asarray(y)
    P = np.asarray(P, dtype=float)
    out = {f"auroc_{c}": auroc((y == c).astype(int), P[:, i]) for i, c in enumerate(classes)}
    out["auroc_macro"] = float(np.mean(list(out.values())))
    out["log_loss"] = float(log_loss(y, np.clip(P, EPS, 1), labels=list(classes)))
    return out


def reliability_table(y, p, n_bins: int = 10, strategy: str = "quantile") -> pd.DataFrame:
    y, p = np.asarray(y).astype(int), np.asarray(p, dtype=float)
    if strategy == "quantile":
        edges = np.unique(np.quantile(p, np.linspace(0, 1, n_bins + 1)))
    else:
        edges = np.linspace(0, 1, n_bins + 1)
    b = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, len(edges) - 2)
    df = pd.DataFrame({"bin": b, "y": y, "p": p})
    t = df.groupby("bin").agg(mean_pred=("p", "mean"), frac_pos=("y", "mean"), count=("y", "size")).reset_index()
    return t


def plot_reliability(curves: dict, path, title: str = "Reliability (validation)") -> None:
    """curves: model name -> (y, p). Saves a reliability plot (quantile bins) to `path`."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(4.5, 4.5))
    ax.plot([0, 1], [0, 1], ls="--", c="grey", lw=1)
    for name, (y, p) in curves.items():
        t = reliability_table(y, p)
        ax.plot(t.mean_pred, t.frac_pos, marker="o", ms=3, label=name)
    ax.set(xlabel="mean predicted probability", ylabel="observed frequency", title=title, xlim=(0, 1), ylim=(0, 1))
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


LADDER_ORDER = ["M0", "M1", "M2", "M3", "M4", "M5", "M7", "R6-a", "M6", "M6+M5"]


def plot_ladder(metrics, path, title: str = "Model ladder (validation)"):
    """AUROC per rung with its examiner-clustered 95% CI. `metrics` is run_ladder()['metrics']."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from pathlib import Path
    m = metrics.copy()
    m["_o"] = m["rung"].map({r: i for i, r in enumerate(LADDER_ORDER)}).fillna(99)
    m = m.sort_values("_o")
    x = range(len(m))
    fig, ax = plt.subplots(figsize=(1.0 + 0.8 * len(m), 3.6))
    ax.errorbar(list(x), m["auroc"], yerr=[m["auroc"] - m["auroc_ci_low"], m["auroc_ci_high"] - m["auroc"]],
                fmt="o", capsize=4, color="#1f4e79")
    ax.axhline(0.5, ls="--", c="grey", lw=1)
    ax.set_xticks(list(x), list(m["rung"]))
    ax.set(ylabel="AUROC (95% CI, examiner bootstrap)", title=title,
           ylim=(min(0.45, float(m["auroc_ci_low"].min()) - 0.02), max(0.75, float(m["auroc_ci_high"].max()) + 0.02)))
    fig.tight_layout()
    path = Path(path)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path
