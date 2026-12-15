"""Toy tests for the claim splitter and N1 coverage (hand-computed)."""
import numpy as np
import pytest

from src.text.coverage import a1_a2, element_doc_scores, ipc_distance, softmin
from src.text.splitter import split_claim


def test_softmin_two_weakest():
    assert softmin(np.array([0.9, 0.2, 0.5, 0.4])) == pytest.approx(0.3)
    assert softmin(np.array([0.7])) == pytest.approx(0.7)


def test_element_doc_scores_max_over_passages():
    # 2 elements, 4 passages: passages 0,1 belong to doc 0; passages 2,3 to doc 1
    sims = np.array([[0.1, 0.8, 0.3, 0.2],
                     [0.6, 0.2, 0.9, 0.1]])
    s = element_doc_scores(sims, np.array([0, 0, 1, 1]), 3)
    assert s[:, 0].tolist() == [0.8, 0.6]
    assert s[:, 1].tolist() == [0.3, 0.9]
    assert np.isneginf(s[:, 2]).all()                      # doc 2 has no passage


def test_a1_a2_by_hand():
    # 3 elements x 3 docs. Doc A covers e1, e2; doc B covers e3; doc C is weak everywhere.
    s = np.array([[0.9, 0.1, 0.3],
                  [0.8, 0.2, 0.3],
                  [0.1, 0.9, 0.3]])
    r = a1_a2(s)
    # per-doc softmin: A = (0.1+0.8)/2 = 0.45, B = (0.1+0.2)/2 = 0.15, C = 0.3  -> A1 = 0.45 (doc A)
    assert r["A1"] == pytest.approx(0.45) and r["best_doc"] == 0
    # pair (A,B): max per element = [0.9, 0.8, 0.9] -> softmin = 0.85; (A,C): [0.9,0.8,0.3] -> 0.55; (B,C): [.3,.3,.9] -> .3
    assert r["A2"] == pytest.approx(0.85) and set(r["best_pair"]) == {0, 1}
    assert r["A2"] >= r["A1"]


def test_a2_needs_two_distinct_documents():
    s = np.array([[0.9], [0.8]])
    r = a1_a2(s)
    assert r["A1"] == pytest.approx(0.85) and np.isnan(r["A2"])


def test_torch_matches_numpy():
    torch = pytest.importorskip("torch")
    rng = np.random.default_rng(0)
    sims = rng.uniform(-1, 1, (5, 30))
    owner = rng.integers(0, 6, 30)
    s_np = element_doc_scores(sims, owner, 6)
    s_t = element_doc_scores(torch.tensor(sims), torch.tensor(owner), 6)
    np.testing.assert_allclose(s_t.numpy(), s_np)
    keep = ~np.isneginf(s_np).any(0)
    r_np, r_t = a1_a2(s_np[:, keep]), a1_a2(torch.tensor(s_np[:, keep]))
    assert r_np["A1"] == pytest.approx(r_t["A1"]) and r_np["A2"] == pytest.approx(r_t["A2"])


def test_ipc_distance():
    assert ipc_distance(["A61B500", "A61B1700"], ["A61B1000"]) == 0.0
    assert ipc_distance(["A61B500"], ["H04W400"]) == 1.0
    assert ipc_distance(["A61B500", "H04W400"], ["H04W1200"]) == pytest.approx(0.5)
    assert np.isnan(ipc_distance([], ["H04W400"]))


def test_splitter_semicolons_preamble_wherein():
    c = ("A device comprising: a housing having an opening; a lever mounted in the housing; and a spring "
         "biasing the lever, wherein the spring is made of steel.")
    # a preamble shorter than MIN_WORDS words carries no content: it is merged into the first element
    assert split_claim(c) == ["A device comprising a housing having an opening", "a lever mounted in the housing",
                              "a spring biasing the lever", "wherein the spring is made of steel"]
    c2 = "An implantable cardiac stimulation device comprising: a pulse generator for pacing; and a lead coupled to the generator."
    assert split_claim(c2)[0] == "An implantable cardiac stimulation device comprising"


def test_splitter_long_comma_list_and_short_merge():
    c = ("A system comprising: a sensor configured to measure a first physiological signal of a patient over time "
         "and to transmit it, a processor configured to receive the first physiological signal from the sensor and "
         "compute an index, and a display configured to show the index to a user of the system in real time.")
    e = split_claim(c)
    assert len(e) == 3 and e[0].startswith("A system comprising a sensor")
    assert e[1].startswith("a processor") and e[2].startswith("a display")
    assert split_claim("A widget.") == ["A widget"]
    assert split_claim(None) == []
