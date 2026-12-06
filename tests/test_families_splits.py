"""Priority families and the temporal, family-grouped split (PLAN §5.1)."""
import pandas as pd
import pytest

from src.data.families import (continuity_links, foreign_priority_links, duplicate_text_links,
                               assign_families)
from src.data.splits import temporal_split, family_split, TRAIN_END, VAL_END


# ---------------- families ----------------
def _cont():
    # PatEx 2022 continuity_parents.csv header: application_number,parent_application_number,parent_filing_date,continuation_type
    return pd.DataFrame([
        ("13000001", "61500001", "2010-01-01", "PRO"),        # 01 and 02 share a provisional -> one family
        ("13000002", "61500001", "2010-01-01", "PRO"),
        ("13000003", "PCT/US2010/034030", "2010-05-01", "NST"),   # 03 and 04 are national stages of one PCT
        ("13000004", "PCT/US2010/034030/", "2010-05-01", "NST"),  # dirty trailing slash in the real file
        ("13000005", "11999999", "2009-01-01", "REI"),        # reissue link: ignored
        ("13000006", "11999999", "2009-01-01", "?"),          # "Not data": ignored
        ("13000007", "", "", "CON"),                          # empty parent: ignored
    ], columns=["application_number", "parent_application_number", "parent_filing_date", "continuation_type"])


def test_continuity_links_types_and_cleaning():
    links = set(continuity_links(_cont()))
    assert ("13000001", "61500001") in links and ("13000002", "61500001") in links
    assert ("13000003", "PCT:US2010/034030") in links and ("13000004", "PCT:US2010/034030") in links
    assert not any(a in ("13000005", "13000006", "13000007") for a, _ in links)


def test_assign_families_from_continuity():
    apps = [f"1300000{i}" for i in range(1, 9)]
    fam = assign_families(apps, continuity_links(_cont()))
    assert fam["13000001"] == fam["13000002"] == "F13000001"
    assert fam["13000003"] == fam["13000004"] == "F13000003"
    assert fam["13000005"] == "F13000005" and fam["13000006"] == "F13000006"   # singletons
    assert fam["13000008"] == "F13000008"                                      # no continuity row at all
    assert set(fam) == set(apps)                                              # only population apps returned


def test_foreign_priority_links_match_on_country_and_cleaned_id():
    fp = pd.DataFrame([("13000001", "2010-123 456", "2010-01-01", "JAPAN"),
                       ("13000002", "2010123456", "2010-01-01", "JAPAN"),
                       ("13000003", "2010123456", "2010-01-01", "GERMANY")],
                      columns=["application_number", "foreign_parent_id", "foreign_parent_date", "parent_country"])
    fam = assign_families(["13000001", "13000002", "13000003"], foreign_priority_links(fp))
    assert fam["13000001"] == fam["13000002"] != fam["13000003"]


def test_duplicate_text_fallback():
    long = "A wireless device comprising a radio, a processor and a memory storing instructions " * 2
    df = pd.DataFrame({"app_id": ["13000001", "13000002", "13000003", "13000004", "13000005"],
                       "abstract": [long, "  " + long.upper() + " ", "short text", "short text", None]})
    fam = assign_families(list(df.app_id), duplicate_text_links(df, "abstract", min_chars=100))
    assert fam["13000001"] == fam["13000002"]
    assert fam["13000003"] != fam["13000004"]          # too short to be trusted
    assert fam["13000005"] == "F13000005"


def test_links_can_be_combined():
    fam = assign_families(["13000001", "13000002", "13000003"],
                          [("13000001", "X")], [("13000002", "X")], [("13000003", "Y")])
    assert fam["13000001"] == fam["13000002"] != fam["13000003"]


# ---------------- splits ----------------
@pytest.mark.parametrize("d, s", [("2011-01-01", "train"), ("2012-03-31", "train"), ("2012-04-01", "val"),
                                  ("2012-06-30", "val"), ("2012-07-01", "test"), ("2012-12-31", "test")])
def test_temporal_boundaries(d, s):
    assert temporal_split(pd.Series(pd.to_datetime([d]))).iloc[0] == s
    assert TRAIN_END == "2012-04-01" and VAL_END == "2012-07-01"


def test_family_split_earliest_member_wins_and_later_members_dropped():
    df = pd.DataFrame({
        "app_id": ["1", "2", "3", "4", "5"],
        "filing_date": pd.to_datetime(["2012-03-01", "2012-05-01", "2012-08-01", "2012-05-02", "2012-09-01"]),
        "family_id": ["A", "A", "A", "B", "C"]})
    out = family_split(df).set_index("app_id")
    assert out.loc["1", "split"] == "train" and not out.loc["1", "family_conflict"]
    assert out.loc["2", "family_conflict"] and out.loc["3", "family_conflict"]   # dropped later
    assert out.loc["4", "split"] == "val" and out.loc["5", "split"] == "test"
    kept = out[~out.family_conflict]
    assert kept.groupby("family_id").split.nunique().max() == 1


def test_family_split_same_split_members_are_kept():
    df = pd.DataFrame({"app_id": ["1", "2"], "filing_date": pd.to_datetime(["2011-03-01", "2011-09-01"]),
                       "family_id": ["A", "A"]})
    out = family_split(df)
    assert not out.family_conflict.any() and set(out.split) == {"train"}


def test_patex_flag_sets():
    from src.data.families import nst_applications, foreign_priority_applications
    assert nst_applications(_cont()) == {"13000003", "13000004"}
    fp = pd.DataFrame([("13000001", "2010-1", "2010-01-01", "JAPAN"), ("13000009", "", "2010-01-01", "JAPAN")],
                      columns=["application_number", "foreign_parent_id", "foreign_parent_date", "parent_country"])
    assert foreign_priority_applications(fp) == {"13000001", "13000009"}


def test_near_duplicate_text_links():
    from src.data.families import near_duplicate_text_links
    base = ("A base station for transmitting common information which is used in common by plural mobile stations "
            "and control information indicating that the common information is transmitted in a subframe")
    df = pd.DataFrame({"app_id": ["13000001", "13000002", "13000003", "13000004"],
                       "abstract": [base, base.replace("transmitting common", "transmitting both common"),
                                    "A catheter with a balloon and a guide wire lumen for delivering a stent to a "
                                    "stenosis in a coronary artery of a patient under fluoroscopy", None]})
    fam = assign_families(list(df.app_id), near_duplicate_text_links(df, "abstract", threshold=0.9))
    assert fam["13000001"] == fam["13000002"]
    assert fam["13000003"] == "F13000003" and fam["13000004"] == "F13000004"
