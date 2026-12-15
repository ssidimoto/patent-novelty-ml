"""R2 atypicality / peculiarity (src/classic/atypicality.py) on a toy network computed by hand. No data/ access.

Prior documents (cutoff 2011-01-01):
    d1 {A,B}  d2 {A,B}  d3 {A,C}  d4 {C,D}  d5 {D}          published before the cutoff
    d6 {A,D} published ON the cutoff, d7 {B,D} after it      must not count
  w_AB = 2, w_AC = 1, w_CD = 1;  s = (A 3, B 2, C 2, D 1);  m = Σ s = 8
  p = (A 3, B 2, C 2, D 2);  d = (A 2, B 1, C 2, D 1)
Focal {A,B,D}:  E_AB = 3·2/8 = 0.75, E_AD = 0.375, E_BD = 0.25
  foster  σ = E / (1 − 2 s_k s_l / m²):  z_AB = 1.25·0.8125/0.75 = 1.3541667, z_AD = −(1 − 6/64) = −0.90625,
          z_BD = −(1 − 4/64) = −0.9375;  10th pct (linear) = −0.9375 + 0.2·0.03125 = −0.93125
  poisson σ = sqrt(E):  z = 1.4433757, −0.6123724, −0.5;  10th pct = −0.6123724 + 0.2·0.1123724 = −0.5898979
  peculiarity = 3 / (2/3 + 1/2 + 1/2) = 1.8
"""
import numpy as np
import pandas as pd
import pytest

from src.classic.atypicality import CooccurrenceNetwork, r2_features

DOCS = [["A", "B"], ["A", "B"], ["A", "C"], ["C", "D"], ["D"], ["A", "D"], ["B", "D"]]
PUB = pd.to_datetime(["2008-01-01", "2009-01-01", "2009-06-01", "2010-01-01", "2010-06-01",
                      "2011-01-01", "2012-01-01"])
CUT = pd.Timestamp("2011-01-01")
AS_OF = pd.Timestamp("2011-03-01")


@pytest.fixture
def net():
    return CooccurrenceNetwork(DOCS, PUB, cutoff=CUT)


def _ids(net, *g):
    return net.index.get_indexer(list(g))


def test_network_by_hand(net):
    assert net.n_docs == 5 and net.m == 8
    A, B, C, D = _ids(net, "A", "B", "C", "D")
    assert list(net.s[[A, B, C, D]]) == [3, 2, 2, 1]
    assert list(net.p[[A, B, C, D]]) == [3, 2, 2, 2]
    assert list(net.d[[A, B, C, D]]) == [2, 1, 2, 1]
    assert net.weight(np.array([A, B, A]), np.array([B, A, D])).tolist() == [2, 2, 0]
    assert net.max_input_date == pd.Timestamp("2010-06-01")


def test_cutoff_is_strict(net):
    A, D = _ids(net, "A", "D")
    assert net.weight(np.array([A]), np.array([D]))[0] == 0               # d6 is published on the cutoff
    later =CooccurrenceNetwork(DOCS, PUB, cutoff="2011-01-02")       # now d6 {A,D} is before the cutoff
    A, D = _ids(later, "A", "D")
    assert later.weight(np.array([A]), np.array([D]))[0] == 1


def test_atypicality_and_peculiarity_by_hand(net):
    focal = [["A", "B", "D"], ["A"], ["A", "E"], ["B", "C"], ["A", "A"]]
    f = r2_features(focal, [AS_OF] * len(focal), net, variance="foster")
    assert f.loc[0, "atypicality"] == pytest.approx(0.93125, abs=1e-12)
    assert f.loc[0, "peculiarity"] == pytest.approx(1.8, abs=1e-12)
    assert f.loc[0, "has_unseen_pair"] == 1 and f.loc[0, "n_pairs_z"] == 3
    # one main group -> NaN for both (task rule), duplicates collapse to one group
    assert f.loc[[1, 4], ["atypicality", "peculiarity"]].isna().all().all()
    # E unseen before the cutoff: no z for (A,E); peculiarity over the seen groups only: 1 / (2/3)
    assert np.isnan(f.loc[2, "atypicality"])
    assert f.loc[2, "peculiarity"] == pytest.approx(1.5)
    assert f.loc[2, "n_unseen_groups"] == 1
    # B, C seen but never together: E = 0.5, z = −(1 − 2·4/64) = −0.875
    assert f.loc[3, "atypicality"] == pytest.approx(0.875)
    assert f.loc[3, "peculiarity"] == pytest.approx(2 / 1.5)


def test_poisson_variance(net):
    f = r2_features([["A", "B", "D"], ["B", "C"]], [AS_OF] * 2, net, variance="poisson")
    assert f.loc[0, "atypicality"] == pytest.approx(0.6123724 - 0.2 * 0.1123724, abs=1e-6)
    assert f.loc[1, "atypicality"] == pytest.approx(np.sqrt(0.5))


def test_as_of_before_cutoff_is_rejected(net):
    with pytest.raises(AssertionError):
        r2_features([["A", "B"]], [pd.Timestamp("2010-12-31")], net)
    # documents published on/after the cutoff never enter: same network without them
    clean = CooccurrenceNetwork(DOCS[:5], PUB[:5], cutoff=CUT)
    a = r2_features([["A", "B", "D"]], [AS_OF], net)
    b = r2_features([["A", "B", "D"]], [AS_OF], clean)
    pd.testing.assert_frame_equal(a, b)
