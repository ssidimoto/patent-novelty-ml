"""Hypothesis-coefficient inference (PLAN §5.4): logit with examiner-clustered standard errors, joint Wald tests,
McFadden R² (H6 simple version)."""
import numpy as np
import pandas as pd
import pytest

from src.eval.inference import clustered_logit, mcfadden_r2, wald_test


def _sim(n=4000, k=80, seed=0):
    rng = np.random.default_rng(seed)
    ex = rng.integers(0, k, n)
    u = rng.normal(0, 0.8, k)
    x_ex = rng.normal(0, 1, k)[ex]                  # an examiner-level covariate (constant within cluster)
    d = pd.DataFrame({"examiner_key": ex.astype(str), "x1": rng.normal(0, 1, n), "x2": rng.normal(0, 1, n),
                      "x_ex": x_ex, "art_unit": rng.choice(["a", "b", "c"], n)})
    p = 1 / (1 + np.exp(-(0.8 * d.x1 + u[ex])))
    d["y"] = (rng.random(n) < p).astype(int)
    return d


def test_signal_and_noise_coefficients():
    r = clustered_logit(_sim(), "y", ["x1", "x2"], "examiner_key", fe_cols=["art_unit"])
    t = r["table"]
    assert t.loc["x1", "coef"] > 0 and t.loc["x1", "p"] < 1e-6
    assert abs(t.loc["x2", "z"]) < 3
    assert r["n"] == 4000 and r["n_clusters"] == 80 and 0 < r["mcfadden_r2"] < 1


def test_clustered_se_exceed_naive_for_cluster_level_covariate():
    r = clustered_logit(_sim(), "y", ["x_ex"], "examiner_key")
    assert r["table"].loc["x_ex", "se"] > 1.5 * r["table"].loc["x_ex", "se_naive"]


def test_joint_wald_test():
    r = clustered_logit(_sim(), "y", ["x1", "x2"], "examiner_key")
    assert wald_test(r, ["x1", "x2"])["p"] < 1e-6
    w = wald_test(r, ["x2"])
    assert w["df"] == 1 and w["p"] > 0.001


def test_mcfadden():
    y = np.array([0, 1] * 50)
    assert mcfadden_r2(y, np.full(100, 0.5)) == pytest.approx(0.0, abs=1e-12)
    assert mcfadden_r2(y, np.where(y == 1, 0.9, 0.1)) > 0.5
