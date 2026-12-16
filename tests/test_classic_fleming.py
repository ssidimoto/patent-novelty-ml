"""R1 Fleming familiarity (src/classic/fleming.py) on toy corpora computed by hand. No data/ access."""
import numpy as np
import pandas as pd
import pytest

from src.classic.fleming import FamiliarityIndex, familiarity_reference

TAU = 5 * 365.25

# Worked example: focal filed 2011-01-01 with {A, B}; priors dated by filing (publication dates added, all
# before the focal filing date).
PRIOR = pd.DataFrame({
    "codes": [["A"], ["A", "B"], ["B"]],
    "filing": pd.to_datetime(["2010-01-01", "2006-01-01", "2001-01-01"]),
    "pub": pd.to_datetime(["2010-07-01", "2006-07-01", "2001-07-01"]),
})
T = pd.Timestamp("2011-01-01")


def _w(filed, t=T):
    return np.exp(-((t - pd.Timestamp(filed)).days) / TAU)


def _run(prior, focal_codes, as_of):
    idx = FamiliarityIndex(prior["codes"].tolist(), prior["filing"], prior["pub"])
    return idx.compute(focal_codes, as_of)


def test_appendix_b_by_hand():
    out = _run(PRIOR, [["A", "B"]], [T]).iloc[0]
    I_A = _w("2010-01-01") + _w("2006-01-01")
    I_B = _w("2006-01-01") + _w("2001-01-01")
    assert out["comp_fam"] == pytest.approx(np.sqrt((I_A + I_B) / 2), rel=1e-12)
    assert out["comb_fam"] == pytest.approx(_w("2006-01-01"), rel=1e-12)
    assert out["comb_count"] == 1
    # The worked example uses whole years (e^(-1/5) + e^(-1) = 1.1866, ...); with days/365.25 they agree to ~2e-4
    assert I_A == pytest.approx(1.1866, rel=1e-3) and I_B == pytest.approx(0.5032, rel=1e-3)
    assert out["comp_fam"] == pytest.approx(0.9192, rel=1e-3)
    assert out["comb_fam"] == pytest.approx(0.3679, rel=1e-3)
    assert out["max_input_date"] == pd.Timestamp("2010-07-01")     # latest publication among the documents used


def test_as_of_excludes_documents_published_on_or_after_filing_date():
    late = pd.DataFrame({
        "codes": [["A", "B"], ["A"]],
        "filing": pd.to_datetime(["2010-06-01", "2010-12-01"]),
        "pub": pd.to_datetime(["2011-01-01", "2011-03-01"]),        # on tᵢ, after tᵢ: must not count
    })
    prior = pd.concat([PRIOR, late], ignore_index=True)
    base = _run(PRIOR, [["A", "B"]], [T])
    got = _run(prior, [["A", "B"]], [T])
    pd.testing.assert_frame_equal(got, base)
    # one day later, the document published on 2011-01-01 counts (filed 2010-06-01, identical combination)
    t2 = T + pd.Timedelta(days=1)
    nxt = _run(prior, [["A", "B"]], [t2]).iloc[0]
    assert nxt["comb_count"] == 2
    assert nxt["comb_fam"] == pytest.approx(_w("2006-01-01", t2) + _w("2010-06-01", t2), rel=1e-12)
    assert nxt["max_input_date"] == pd.Timestamp("2011-01-01")


def test_unknown_codes_count_as_zero_and_combination_is_exact():
    out = _run(PRIOR, [["A", "Z"], ["A"], ["B", "A"], []], [T] * 4)
    I_A = _w("2010-01-01") + _w("2006-01-01")
    assert out.loc[0, "comp_fam"] == pytest.approx(np.sqrt(I_A / 2))
    assert out.loc[0, "comb_fam"] == 0 and out.loc[0, "comb_count"] == 0
    assert out.loc[1, "comb_fam"] == pytest.approx(_w("2010-01-01"))   # {A} alone: k1 only, not k2
    assert out.loc[2, "comb_count"] == 1                                   # order of codes does not matter
    assert out.loc[3, ["comp_fam", "comb_fam", "comb_count"]].isna().all()
    assert pd.isna(out.loc[3, "max_input_date"])


def test_prior_filed_after_publication_is_rejected():
    bad = PRIOR.copy()
    bad.loc[0, "filing"] = pd.Timestamp("2010-08-01")
    with pytest.raises(AssertionError):
        FamiliarityIndex(bad["codes"].tolist(), bad["filing"], bad["pub"])


def test_compute_asserts_on_inputs_dated_after_as_of():
    idx = FamiliarityIndex(PRIOR["codes"].tolist(), PRIOR["filing"], PRIOR["pub"])
    idx.comp.pub[:] = 20000                      # corrupt the index: publication days in 2024
    with pytest.raises(AssertionError):
        idx.compute([["A"]], [T])


def test_fast_path_matches_reference_on_random_corpus():
    rng = np.random.default_rng(0)
    codes = list("ABCDEF")
    n = 80
    filing = pd.Timestamp("2004-01-01") + pd.to_timedelta(rng.integers(0, 9 * 365, n), unit="D")
    pub = filing + pd.to_timedelta(rng.integers(0, 800, n), unit="D")
    prior_codes = [list(rng.choice(codes, size=rng.integers(1, 4), replace=False)) for _ in range(n)]
    focal = [list(rng.choice(codes + ["Z"], size=rng.integers(1, 4), replace=False)) for _ in range(25)]
    focal += [prior_codes[i][::-1] for i in range(5)]                     # guaranteed combination hits
    as_of = pd.Timestamp("2006-01-01") + pd.to_timedelta(rng.integers(0, 7 * 365, len(focal)), unit="D")
    as_of = as_of.append(pd.DatetimeIndex(pub[:3]))                         # as_of exactly on a publication
    focal += [prior_codes[i] for i in range(3)]
    fast = FamiliarityIndex(prior_codes, filing, pub).compute(focal, as_of)
    ref = familiarity_reference(focal, as_of, prior_codes, filing, pub)
    for c in ["comp_fam", "comb_fam", "comb_count", "n_codes"]:
        np.testing.assert_allclose(fast[c].to_numpy(float), ref[c].to_numpy(float), rtol=1e-10, atol=1e-12)
    pd.testing.assert_series_equal(fast["max_input_date"], ref["max_input_date"], check_names=False)
    assert (fast["comb_count"] > 0).sum() >= 3
