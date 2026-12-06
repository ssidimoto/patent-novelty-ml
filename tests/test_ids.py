"""Identifier normalisers. Formats come from the real files:
- HUPD application_number '13264674', publication 'US20120043352A1-20120223',
  earliest_pgpub_number 'US20120101874A1', patent_number '9114971', examiner_id '92691.0'
- Lu citations `parsed`: pgpub '20090148965' (11 digits), patents '6493711', design 'D454139', reissue 'RE38708'
"""
import pytest
from src.data.ids import (normalize_app_id, normalize_pgpub, normalize_patent,
                          normalize_examiner_id, normalize_examiner_name, examiner_key)


@pytest.mark.parametrize("raw, want", [
    ("13264674", "13264674"), (13264674, "13264674"), ("13/264,674", "13/264,674".replace("/", "").replace(",", "")),
    ("8123456", "08123456"), (" 13264674 ", "13264674"), (13264674.0, "13264674"),
])
def test_app_id(raw, want):
    assert normalize_app_id(raw) == want


@pytest.mark.parametrize("raw", [None, "", "nan", float("nan"), "PCT/US2010/1", "123456789"])
def test_app_id_bad(raw):
    assert normalize_app_id(raw) is None


@pytest.mark.parametrize("raw, want", [
    ("US20120043352A1-20120223", "20120043352"),
    ("US20120101874A1", "20120101874"),
    ("20120043352", "20120043352"),
    ("US 2012/0043352 A1", "20120043352"),
    ("2009/0148965", "20090148965"),
])
def test_pgpub(raw, want):
    assert normalize_pgpub(raw) == want


@pytest.mark.parametrize("raw", [None, "", "nan", float("nan"), "9114971", "JP 2009025707"])
def test_pgpub_bad(raw):
    assert normalize_pgpub(raw) is None


@pytest.mark.parametrize("raw, want", [
    ("9114971", "9114971"), ("09114971", "9114971"), (9114971.0, "9114971"), ("9,114,971", "9114971"),
    ("US9114971B2", "9114971"), ("D454139", "D454139"), ("RE38708", "RE38708"), ("USD0454139S", "D454139"),
])
def test_patent(raw, want):
    assert normalize_patent(raw) == want


@pytest.mark.parametrize("raw", [None, "", "nan", float("nan"), "20120043352"])
def test_patent_bad(raw):
    assert normalize_patent(raw) is None


@pytest.mark.parametrize("raw, want", [("92691.0", "92691"), (92691.0, "92691"), ("92691", "92691"), ("", None),
                                       (None, None), ("nan", None), (float("nan"), None)])
def test_examiner_id(raw, want):
    assert normalize_examiner_id(raw) == want


def test_examiner_name():
    assert normalize_examiner_name(" pancholi,  vishal ") == "PANCHOLI, VISHAL"
    assert normalize_examiner_name("LEON JR., JORGE LUIS") == "LEON JR, JORGE LUIS"
    assert normalize_examiner_name("ALEJANDRO MULERO, LUZ L") == "ALEJANDRO MULERO, LUZ L"
    assert normalize_examiner_name(None) is None and normalize_examiner_name("nan") is None


def test_examiner_key_prefers_name_then_id():
    # name first (available for every HUPD application in the metadata, so P2 can key the whole history)
    assert examiner_key("Pancholi, Vishal", "92691.0") == "PANCHOLI, VISHAL"
    assert examiner_key(None, "92691.0") == "ID:92691"
    assert examiner_key(None, None) is None
    assert examiner_key(float("nan"), float("nan")) is None


# ---------- cited document IDs (Lu `citations.parsed`) ----------
from src.data.ids import normalize_cited_id


@pytest.mark.parametrize("raw, want", [
    ("20090148965", ("20090148965", "pgpub")),
    ("20030206933A1", ("20030206933", "pgpub")),        # occasional kind code in `parsed`
    ("6493711", ("6493711", "patent")),
    ("343564", ("343564", "patent")),
    ("D454139", ("D454139", "patent")),
    ("RE38708", ("RE38708", "patent")),
    ("JP 2009025707", ("JP 2009025707", "other")),       # foreign: kept verbatim, never joins to US numbers
    ("WO 2007039310", ("WO 2007039310", "other")),
    (None, (None, "unparsed")),
    (float("nan"), (None, "unparsed")),
])
def test_cited_id(raw, want):
    assert normalize_cited_id(raw) == want


def test_cited_id_matches_slice_normalisers():
    # the join keys of slice.parquet (pgpub_number, patent_number) and of the cited IDs must agree
    assert normalize_cited_id("20120043352")[0] == normalize_pgpub("US20120043352A1-20120223")
    assert normalize_cited_id("9114971")[0] == normalize_patent("09114971")
