"""Phase-0 table (PLAN §3.3) and the citation neighbourhood (PLAN §3.6, TEAM_WORKPLAN §2.5)."""
import pandas as pd
import pytest

from src.data.phase0 import phase0_table, period_of
from src.data.neighbourhood import neighbourhood_table


# ---------------- Phase 0 ----------------
@pytest.mark.parametrize("d, p", [("2011-05-01", "2011"), ("2012-06-30", "2012H1"), ("2012-07-01", "2012H2-test")])
def test_period(d, p):
    assert period_of(pd.Series(pd.to_datetime([d]))).iloc[0] == p


def _phase0_inputs():
    pop = pd.DataFrame({"app_id": [f"{i:08d}" for i in range(1, 9)],
                        "filing_date": pd.to_datetime(["2011-02-01"] * 4 + ["2012-02-01"] * 2 + ["2012-08-01"] * 2),
                        "ipc_main": ["A61B"] * 8})
    lab = pd.DataFrame({
        "app_id": [f"{i:08d}" for i in (1, 2, 3, 4, 5, 7, 8)],
        "y_core": ["102", "103only", "noart", "102", "102", "102", "103only"],
        "oa_has_101": [1, 0, 0, 0, 0, 1, 1], "c1_101": [False, False, True, False, False, True, True],
        "tie_first_ctnf": [False, False, False, True, False, False, False],
        "ctfr_before_ctnf": [False] * 7})
    cites = pd.DataFrame({"app_id": ["00000001", "00000001", "00000002", "00000007"],
                          "cited_kind": ["patent", "other", "pgpub", "other"],
                          "is_first_ctnf": [True, True, True, True], "citation_in_oa": [1, 1, 1, 1]})
    return pop, lab, cites


def test_phase0_counts_and_shares():
    t = phase0_table(*_phase0_inputs(), min_per_year=1).set_index(["ipc_main", "period"])
    r = t.loc[("A61B", "2011")]
    assert r.originals == 4 and r.with_ctnf == 4 and r.usable == 3          # 1 tie dropped
    assert r.pct_102 == pytest.approx(100 / 3, abs=0.1) and r.pct_noart == pytest.approx(100 / 3, abs=0.1)
    assert r.pct_102_among_art == pytest.approx(50.0) and r.pct_103only_among_art == pytest.approx(50.0)
    assert r.pct_101_oa == pytest.approx(100 / 3, abs=0.1)                   # app 1 (of usable 1, 2, 3)
    assert r.pct_us_cites == pytest.approx(200 / 3, abs=0.1)                 # 2 US of 3 first-action cites


def test_phase0_never_shows_label_shares_for_the_test_window():
    t = phase0_table(*_phase0_inputs(), min_per_year=1).set_index(["ipc_main", "period"])
    r = t.loc[("A61B", "2012H2-test")]
    assert r.originals == 2 and r.with_ctnf == 2                              # counts are allowed
    for c in ("usable", "pct_102", "pct_103only", "pct_noart", "pct_101_oa", "pct_101_claim1", "pct_us_cites"):
        assert pd.isna(r[c]), c


# ---------------- neighbourhood ----------------
def _cites():
    # (doc, form892, citation_in_oa, split); every row a distinct application, except the duplicates below
    spec = [("d1", 1, 0)] * 5 + [("d2", 1, 1)] * 3 + [("d3", 0, 1)] + [("d4", 1, 0)] + [("dX", 1, 0)] * 4
    rows = [(f"A{i}", "train", d, f, o) for i, (d, f, o) in enumerate(spec)]
    rows += [("A0", "train", "d1", 1, 1)] * 3                       # same (app, doc) again: counted once
    rows += [(f"B{i}", "train", "d1", 0, 0) for i in range(50)]     # applicant-only (form1449): ignored
    rows += [(f"C{i}", "val", "d4", 1, 0) for i in range(100)]      # validation period: ignored
    return pd.DataFrame(rows, columns=["app_id", "split", "cited_doc_id", "form892", "citation_in_oa"])


DOC_IPC = pd.DataFrame({"doc_id": ["d1", "d2", "d3", "d4"], "ipc_main": ["A61B", "A61M", "A61F", "G06F"]})


def test_neighbourhood_cumulative_cutoff():
    t = neighbourhood_table(_cites(), DOC_IPC, coverage=0.9).set_index("ipc_main")
    # train, examiner-cited (form892 or in OA), matched: A61B 5, A61M 3, A61F 1, G06F 1 -> 10
    assert t.loc["A61B", "n_cites"] == 5 and t.loc["A61B", "share"] == pytest.approx(0.5)
    assert t.loc["A61M", "cum_share"] == pytest.approx(0.8)
    assert t.loc["A61B", "in_neighbourhood"] and t.loc["A61M", "in_neighbourhood"]
    assert t.loc[["A61F", "G06F"], "in_neighbourhood"].sum() == 1           # 0.9 reached with one of them


def test_neighbourhood_reports_unmatched_and_ignores_val_and_applicant_only():
    t = neighbourhood_table(_cites(), DOC_IPC, coverage=0.9)
    assert t.attrs["n_examiner_cites_train"] == 14 and t.attrs["n_matched"] == 10
    assert t.attrs["match_rate"] == pytest.approx(10 / 14)
    assert t.n_cites.sum() == 10                                              # val and applicant-only rows excluded
