"""Mixed-effects variance decomposition (PLAN §5.2 H6 should-have): random intercepts for examiner and
art unit in a logit; shares on the latent scale (residual variance pi^2/3)."""
import numpy as np
import pandas as pd
import pytest

from src.analysis.variance import variance_shares


def _sim(sd_ex, sd_au, n_au=12, ex_per_au=10, apps=25, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for a in range(n_au):
        ua = rng.normal(0, sd_au)
        for e in range(ex_per_au):
            ue = rng.normal(0, sd_ex)
            p = 1 / (1 + np.exp(-(-0.2 + ua + ue)))
            for _ in range(apps):
                rows.append((f"E{a}_{e}", f"AU{a}", int(rng.random() < p)))
    return pd.DataFrame(rows, columns=["examiner_key", "art_unit", "y"])


def test_recovers_a_large_examiner_share():
    r = variance_shares(_sim(sd_ex=1.2, sd_au=0.0), "y")
    assert r["sd_examiner"] == pytest.approx(1.2, abs=0.35)
    assert r["share_examiner"] > 0.2 and r["share_examiner"] > r["share_art_unit"]


def test_small_when_there_is_no_examiner_effect():
    r = variance_shares(_sim(sd_ex=0.0, sd_au=0.0, seed=1), "y")
    assert r["share_examiner"] < 0.05


def test_shares_add_up_with_residual():
    r = variance_shares(_sim(sd_ex=0.8, sd_au=0.5, seed=2), "y")
    assert r["share_examiner"] + r["share_art_unit"] + r["share_residual"] == pytest.approx(1.0)
    assert r["n"] == 12 * 10 * 25


def test_crossed_design_recovers_art_unit_sd():
    """Examiners work in several art units (crossed, not nested)."""
    rng = np.random.default_rng(3)
    ue, ua = rng.normal(0, 0.5, 150), rng.normal(0, 0.8, 30)
    ex = rng.integers(0, 150, 9000); au = rng.integers(0, 30, 9000)
    p = 1 / (1 + np.exp(-(ue[ex] + ua[au])))
    df = pd.DataFrame({"examiner_key": ex.astype(str), "art_unit": au.astype(str), "y": (rng.random(9000) < p).astype(int)})
    r = variance_shares(df, "y")
    assert r["sd_art_unit"] == pytest.approx(0.8, abs=0.3) and r["sd_examiner"] == pytest.approx(0.5, abs=0.2)
