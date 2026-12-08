"""Assembling slice.parquet and labels.parquet from population + HUPD text + Lu labels (toy data)."""
import numpy as np
import pandas as pd
import pytest

from src.data.build import make_slice, make_labels, lock_test
from src.data.schema import SLICE_REQUIRED, LABELS_REQUIRED, OUTCOME_PREFIXES


def _pop():
    rows = [
        # app,       filed,       ipc,         decision,   small,          foreign, examiner,             pgpub
        ("13000001", "2011-02-01", "A61B1734", "ACCEPTED", "SMALL", True, "doe, jane", "US20120000001A1"),
        ("13000002", "2011-05-01", "H04W6400", "REJECTED", "UNDISCOUNTED", False, None, "US20120000002A1"),
        ("13000003", "2012-05-01", "A61B500", "PENDING", "MICRO", False, "ROE, RICHARD", "US20120000003A1"),
        ("13000004", "2012-08-01", "H04W2402", "ACCEPTED", "UNDISCOUNTED", False, "ROE, RICHARD", None),
        ("13000005", "2011-03-01", "A61B1734", "ACCEPTED", "UNDISCOUNTED", False, "DOE, JANE", "US20120000005A1"),
        ("13000006", "2011-04-01", "A61B1734", "ACCEPTED", "UNDISCOUNTED", False, "DOE, JANE", "US20120000006A1"),
        ("13000007", "2011-06-01", "A61B1734", "ACCEPTED", "UNDISCOUNTED", False, "DOE, JANE", "US20120000007A1"),
        ("13000008", "2011-07-01", "A61B1734", "ACCEPTED", "UNDISCOUNTED", False, "DOE, JANE", "US20120000008A1"),
    ]
    df = pd.DataFrame(rows, columns=["app_id", "filing_date", "main_ipcr_label", "decision_as_of_2020",
                                     "small_entity_indicator", "foreign", "examiner_full_name", "earliest_pgpub_number"])
    df["filing_date"] = pd.to_datetime(df.filing_date)
    df["ipc_main"] = df.main_ipcr_label.str[:4]
    df["ipcr_labels"] = df.main_ipcr_label + ", G06F1700"
    df["publication_number"] = df.earliest_pgpub_number.fillna("US20129999999A1") + "-20120101"
    df["patent_number"] = ["9114971", None, None, "9,000,001", None, None, None, None]
    df["examiner_art_unit"] = ["3731", "2617", "3736", "2617", "3731", "3731", "3731", "3731"]
    return df


def _text():
    claims = {
        "13000001": "1. A device comprising a body. 2. The device of claim 1. 3. A method.",
        "13000002": "1. A radio. 2. The radio of claim 1.",
        "13000003": "1. A probe. 2. The probe of claim 1.",
        "13000004": "1. A station.",
        "13000005": "1-3. (canceled) 4. A tool.",               # claim 1 cancelled in the publication
        "13000006": "1. A device. 2. The device of claim 1.",
        "13000007": "1. A device.",
        "13000008": "1. A device.",
    }
    df = pd.DataFrame({"app_id": list(claims), "claims": list(claims.values())})
    df["title"] = "T"
    df["abstract"] = "Abstract " + df.app_id
    df["ipcr_labels"] = [["A61B1734", "G06F1700"]] * len(df)
    df["cpc_labels"] = [[]] * len(df)
    df["examiner_id"] = ["92691.0", "123.0", None, "5.0", "92691.0", "92691.0", "92691.0", "92691.0"]
    df["examiner_name_last"] = ["DOE", "SMITH", "ROE", "ROE", "DOE", "DOE", "DOE", "DOE"]
    df["examiner_name_first"] = ["JANE", "ANN", "RICHARD", "RICHARD", "JANE", "JANE", "JANE", "JANE"]
    df["examiner_name_middle"] = ""
    df["description_head"] = ["This application is a U.S. national stage of International Application No. PCT/EP2009/057936",
                              "", "", "", "", "", "", ""]
    return df


def _lab():
    # rows as produced by build_labels (labels_core), restricted to population apps
    base = dict(y_core="102", y102=1, y103=1, y103_multi=0, y103_multi_lenient=0, y102_app=1, y103_app=1,
                c1_listed=True, c1_112=False, c1_101=False, c1_dp=False, c1_allowed=False, c1_objected=False,
                c1_cancelled=False, no_rejection_rows=False, oa_has_101=0, cite103_eq1=0, cite103_max=1,
                oa_flag_header_missing=0, oa_flag_fp_missing=0, oa_flag_fp_mismatch=0, oa_flag_closing_missing=0,
                tie_first_ctnf=False, ctfr_before_ctnf=False, n_ctnf_total=1,
                oa_flag_102_no_rows=0, oa_flag_103_no_rows=0)
    rows = [
        dict(base, app_id="13000001", ifw_number="A", first_ctnf_date="2012-09-01", art_unit="3731"),
        dict(base, app_id="13000002", ifw_number="B", first_ctnf_date="2013-01-01", art_unit="2617",
             y_core="103only", y102=0, oa_flag_fp_mismatch=1),
        dict(base, app_id="13000003", ifw_number="C", first_ctnf_date="2013-05-01", art_unit="3737", y_core="noart",
             y102=0, y103=0, y103_multi=np.nan, y103_multi_lenient=np.nan),
        dict(base, app_id="13000004", ifw_number="D", first_ctnf_date="2013-09-01", art_unit="2617"),  # test split
        dict(base, app_id="13000005", ifw_number="E", first_ctnf_date="2012-09-01", art_unit="3731"),  # c1 cancelled
        dict(base, app_id="13000006", ifw_number="F", first_ctnf_date="2012-09-01", art_unit="3731", tie_first_ctnf=True),
        dict(base, app_id="13000007", ifw_number="G", first_ctnf_date="2012-09-01", art_unit="3731", ctfr_before_ctnf=True),
        dict(base, app_id="13000008", ifw_number="H", first_ctnf_date="2010-01-01", art_unit="3731"),  # before filing
    ]
    df = pd.DataFrame(rows)
    df["first_ctnf_date"] = pd.to_datetime(df.first_ctnf_date)
    return df


@pytest.fixture
def built():
    pop, text, lab = _pop(), _text(), _lab()
    fam = {a: "F" + a for a in pop.app_id}
    sl, dropped = make_slice(pop, text, lab, fam)
    labels, yld = make_labels(sl, lab, pop)
    return sl, dropped, labels, yld


def test_slice_schema_and_one_row_per_app(built):
    sl, _, _, _ = built
    assert set(SLICE_REQUIRED) <= set(sl.columns)
    assert sl.app_id.is_unique and len(sl) == 8


def test_slice_has_no_outcome_columns(built):
    sl, _, _, _ = built
    bad = [c for c in sl.columns if c.startswith(OUTCOME_PREFIXES)]
    assert bad == []


def test_slice_values(built):
    sl, _, _, _ = built
    r = sl.set_index("app_id")
    assert r.loc["13000001", "art_unit"] == "3731"                       # from the first office action
    assert r.loc["13000001", "examiner_id"] == "92691" and r.loc["13000001", "examiner_name"] == "DOE, JANE"
    assert r.loc["13000002", "examiner_name"] == "SMITH, ANN"             # fallback: JSON name
    assert r.loc["13000001", "pgpub_number"] == "20120000001"
    assert r.loc["13000004", "pgpub_number"] == "20129999999"             # fallback: publication_number
    assert r.loc["13000001", "patent_number"] == "9114971" and r.loc["13000004", "patent_number"] == "9000001"
    assert pd.isna(r.loc["13000002", "patent_number"])
    assert list(r.loc["13000001", "ipc_codes"]) == ["A61B1734", "G06F1700"] and r.loc["13000001", "n_codes"] == 2
    assert r.loc["13000001", "n_claims"] == 3 and r.loc["13000001", "n_indep_claims"] == 2
    assert r.loc["13000001", "claim1_text"] == "A device comprising a body." and r.loc["13000001", "claim1_words"] == 5
    assert (r.loc["13000001", "small_entity"], r.loc["13000002", "small_entity"], r.loc["13000003", "small_entity"]) == (1, 0, 1)
    assert r.loc["13000001", "foreign_priority"] == 1 and r.loc["13000002", "foreign_priority"] == 0
    assert pd.isna(r.loc["13000001", "pct_371"]) and r.loc["13000001", "pct_371_text"] == 1   # PatEx pending
    assert r.loc["13000005", "claim1_cancelled_in_pub"] and pd.isna(r.loc["13000005", "claim1_text"])
    assert (r.loc["13000001", "split"], r.loc["13000003", "split"], r.loc["13000004", "split"]) == ("train", "val", "test")


def test_labels_exclusions_and_yield(built):
    _, _, labels, yld = built
    assert set(LABELS_REQUIRED) <= set(labels.columns)
    # 05 claim 1 cancelled, 06 tie, 07 CTFR first, 08 first CTNF before filing: all excluded
    assert sorted(labels.app_id) == ["13000001", "13000002", "13000003", "13000004"]
    y = yld.set_index("step").n
    assert y["slice applications"] == 8 and y["claim 1 text found in the publication"] == 4


def test_labels_values(built):
    _, _, labels, _ = built
    r = labels.set_index("app_id")
    assert (r.loc["13000001", "granted"], r.loc["13000002", "granted"]) == (1, 0)
    assert pd.isna(r.loc["13000003", "granted"])                          # PENDING -> missing, not 0
    assert r.loc["13000002", "oa_flag_any"] == 1 and r.loc["13000001", "oa_flag_any"] == 0
    assert r.y_faom3.isna().all()                                         # gate G1 pending PatEx


def test_test_lock(built):
    _, _, labels, _ = built
    trainval, test = lock_test(labels)
    assert set(trainval.split) <= {"train", "val"} and set(test.split) == {"test"}
    assert sorted(test.app_id) == ["13000004"]
    assert not set(trainval.app_id) & set(test.app_id)


def test_family_conflicts_are_dropped_from_slice():
    pop, text, lab = _pop(), _text(), _lab()
    fam = {a: "F" + a for a in pop.app_id}
    fam["13000003"] = fam["13000004"] = "FX"                               # val + test in one family
    sl, dropped = make_slice(pop, text, lab, fam)
    assert "13000004" not in set(sl.app_id) and list(dropped.app_id) == ["13000004"]
    assert sl.set_index("app_id").loc["13000003", "split"] == "val"


def test_patex_fills_pct371_and_foreign_priority_when_available():
    pop, text, lab = _pop(), _text(), _lab()
    fam = {a: "F" + a for a in pop.app_id}
    sl, _ = make_slice(pop, text, lab, fam, nst_apps={"13000002"}, foreign_priority_apps={"13000003"})
    r = sl.set_index("app_id")
    assert r.loc["13000002", "pct_371"] == 1 and r.loc["13000001", "pct_371"] == 0
    # PatEx replaces the HUPD `foreign` proxy (13000001 had foreign=True in HUPD)
    assert r.loc["13000003", "foreign_priority"] == 1 and r.loc["13000001", "foreign_priority"] == 0


def test_apps_absent_from_patex_get_missing_controls_and_hupd_art_unit():
    pop, text, lab = _pop(), _text(), _lab()
    fam = {a: "F" + a for a in pop.app_id}
    in_patex = set(pop.app_id) - {"13000004"}
    sl, _ = make_slice(pop, text, lab, fam, nst_apps={"13000002"}, foreign_priority_apps={"13000003"},
                       patex_apps=in_patex, patex_art_units={"13000001": "3739"})
    r = sl.set_index("app_id")
    assert pd.isna(r.loc["13000004", "pct_371"]) and pd.isna(r.loc["13000004", "foreign_priority"])
    assert r.loc["13000002", "pct_371"] == 1 and r.loc["13000001", "pct_371"] == 0
    # application-level art unit: PatEx application_data, else HUPD metadata; never Lu's first CTNF
    assert r.loc["13000001", "art_unit_app"] == "3739" and r.loc["13000002", "art_unit_app"] == "2617"


def test_more_exclusions_core_step_and_h2_columns():
    pop, text, lab = _pop(), _text(), _lab()
    lab.loc[lab.app_id == "13000002", "c1_cancelled"] = True          # cancelled at the first CTNF
    text.loc[text.app_id == "13000004", "claims"] = "a station without numbering"   # claim 1 not parsed
    lab.loc[lab.app_id == "13000001", "oa_flag_102_no_rows"] = 1
    fam = {a: "F" + a for a in pop.app_id}
    sl, _ = make_slice(pop, text, lab, fam)
    labels, yld = make_labels(sl, lab, pop)
    assert sorted(labels.app_id) == ["13000001", "13000003"]
    steps = list(yld.step)
    assert "claim 1 not cancelled at the first CTNF" in steps and "claim 1 text found in the publication" in steps
    last = yld.iloc[-1]
    assert last.step.startswith("core contrast") and pd.isna(last.n_test) and last.n_train == 1 and last.n_val == 0
    r = labels.set_index("app_id")
    assert r.loc["13000001", "oa_flag_any"] == 1                      # extraction inconsistency counts as flagged
    assert pd.isna(r.loc["13000003", "y102_h2"]) or r.loc["13000003", "c1_listed"]
    assert r.loc["13000001", "y102_h2"] == 1


def test_make_labels_with_g1_adds_first_action_allowances():
    pop, text, lab = _pop(), _text(), _lab()
    lab = lab[lab.app_id != "13000003"]                          # 03: no CTNF in Lu at all
    fam = {a: "F" + a for a in pop.app_id}
    sl, _ = make_slice(pop, text, lab, fam)
    g1 = pd.DataFrame({
        "app_id": ["13000001", "13000002", "13000003", "13000004", "13000005"],
        "faom_type": ["ctnf", "ctnf", "allowance", "ctnf", "allowance"],
        "faom_date": pd.to_datetime(["2012-09-01", "2013-01-01", "2013-02-01", "2013-09-01", "2012-09-01"]),
        "restriction_before_faom": [False] * 5,
        "y_faom3": [None, "103only", "none", "102", "none"],
        "g1_status": ["ctnf_date_mismatch", "ok", "ok", "ok", "ok"]})
    labels, yld = make_labels(sl, lab, pop, g1=g1)
    r = labels.set_index("app_id")
    assert r.loc["13000002", "y_faom3"] == "103only" and r.loc["13000002", "y_core"] == "103only"
    assert pd.isna(r.loc["13000001", "y_faom3"]) and r.loc["13000001", "y_core"] == "102"    # core row kept
    assert r.loc["13000003", "y_faom3"] == "none" and pd.isna(r.loc["13000003", "y_core"])  # allowance, no CTNF
    assert r.loc["13000003", "split"] == "val" and r.loc["13000003", "g1_status"] == "ok"
    assert "13000005" not in r.index                             # claim 1 cancelled in the publication
    steps = list(yld.step)
    assert any(s.startswith("G1:") for s in steps)
    assert labels.app_id.is_unique
    # test counts of these rows would give the number of test 'none' labels (locked rows minus core rows)
    g1_rows = yld[yld.step.str.startswith("G1:")]
    assert g1_rows.n_test.iloc[1:].isna().all()
