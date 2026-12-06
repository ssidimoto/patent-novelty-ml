"""Evaluation harness (PLAN §5.4): metrics and the examiner-clustered paired bootstrap."""
import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import roc_auc_score

from src.eval.metrics import binary_metrics, reliability_table, auroc
from src.eval.bootstrap import cluster_codes, cluster_weights, paired_delta, metric_ci


# ---------------- metrics ----------------
def test_binary_metrics_hand_computed():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.1, 0.4, 0.35, 0.8])
    m = binary_metrics(y, p)
    assert m["auroc"] == pytest.approx(0.75)                        # 3 of 4 positive-negative pairs ordered
    assert m["brier"] == pytest.approx((0.01 + 0.16 + 0.4225 + 0.04) / 4)
    assert m["base_rate"] == 0.5 and m["n"] == 4
    assert m["log_loss"] == pytest.approx(-np.mean(np.log([0.9, 0.6, 0.35, 0.8])))
    assert m["auprc"] == pytest.approx((1 / 1 + 2 / 3) / 2)        # AP: precision at each positive
    assert m["auprc_lift"] == pytest.approx(m["auprc"] / 0.5)


def test_metrics_accept_weights_equal_to_duplication():
    rng = np.random.default_rng(1)
    y, p = rng.integers(0, 2, 50), rng.random(50)
    w = rng.integers(0, 3, 50)
    idx = np.repeat(np.arange(50), w)
    assert auroc(y, p, w) == pytest.approx(roc_auc_score(y[idx], p[idx]))


def test_reliability_table():
    y = np.array([0, 0, 0, 1, 0, 1, 1, 1])
    p = np.array([0.1, 0.1, 0.2, 0.2, 0.8, 0.8, 0.9, 0.9])
    t = reliability_table(y, p, n_bins=2, strategy="uniform")
    assert list(t["count"]) == [4, 4]
    assert t["frac_pos"].tolist() == pytest.approx([0.25, 0.75])
    assert t["mean_pred"].tolist() == pytest.approx([0.15, 0.85])


# ---------------- bootstrap ----------------
def test_missing_examiners_become_singleton_clusters():
    codes = cluster_codes(pd.Series(["A", None, "A", np.nan, "B"]))
    assert codes[0] == codes[2] and len({codes[1], codes[3], codes[0], codes[4]}) == 4


def test_cluster_weights_keep_clusters_whole():
    codes = np.array([0, 0, 0, 1, 1, 2])
    rng = np.random.default_rng(0)
    for _ in range(20):
        w = cluster_weights(codes, rng)
        assert w[0] == w[1] == w[2] and w[3] == w[4]
        assert sum(w[[0, 3, 5]]) == 3                                # 3 clusters drawn with replacement


def _toy(n=600, seed=0):
    rng = np.random.default_rng(seed)
    y = rng.integers(0, 2, n)
    good = y + rng.normal(0, 0.7, n)
    bad = rng.random(n)
    clusters = rng.integers(0, 60, n).astype(str)
    return y, good, bad, clusters


def test_paired_delta_detects_a_real_difference():
    y, good, bad, cl = _toy()
    r = paired_delta(y, good, bad, cl, n_boot=300, seed=1)
    assert r["delta"] == pytest.approx(auroc(y, good) - auroc(y, bad))
    assert r["ci_low"] > 0.2 and r["p_value"] < 0.01


def test_paired_delta_identical_models_is_exactly_zero():
    y, good, _, cl = _toy()
    r = paired_delta(y, good, good, cl, n_boot=100, seed=1)
    assert r["delta"] == 0 and r["ci_low"] == 0 and r["ci_high"] == 0


def test_bootstrap_is_reproducible():
    y, good, bad, cl = _toy()
    assert paired_delta(y, good, bad, cl, n_boot=50, seed=7) == paired_delta(y, good, bad, cl, n_boot=50, seed=7)


def test_clustered_ci_is_wider_than_iid_when_outcomes_cluster():
    rng = np.random.default_rng(3)
    k, m = 30, 40
    u = np.repeat(rng.normal(0, 1.5, k), m)                          # examiner effect drives y and the score
    y = (u + rng.normal(0, 1, k * m) > 0).astype(int)
    score = u + rng.normal(0, 1, k * m)
    cl = np.repeat(np.arange(k), m)
    clustered = metric_ci(y, score, cl, n_boot=400, seed=0)
    iid = metric_ci(y, score, np.arange(k * m), n_boot=400, seed=0)
    assert clustered["ci_high"] - clustered["ci_low"] > 1.5 * (iid["ci_high"] - iid["ci_low"])


def test_degenerate_resamples_are_skipped_and_counted():
    y = np.array([0, 0, 0, 1])
    p = np.array([0.1, 0.2, 0.3, 0.9])
    cl = np.array(["a", "b", "c", "d"])
    r = metric_ci(y, p, cl, n_boot=200, seed=0)
    assert r["n_skipped"] > 0 and r["n_boot_used"] + r["n_skipped"] == 200


def test_plot_ladder_writes_png(tmp_path):
    import pandas as pd
    from src.eval.metrics import plot_ladder
    m = pd.DataFrame({"rung": ["M0", "M6"], "auroc": [0.66, 0.63], "auroc_ci_low": [0.64, 0.61],
                      "auroc_ci_high": [0.69, 0.66], "base_rate": [0.55, 0.55]})
    out = plot_ladder(m, tmp_path / "ladder.png", title="t")
    assert out.exists() and out.stat().st_size > 1000
