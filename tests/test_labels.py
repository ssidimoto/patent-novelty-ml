import duckdb
import pandas as pd
import pytest
from src.data.labels import parse_claim_numbers, build_labels


# ---------- parser ----------
def test_list():
    assert parse_claim_numbers("1,2,3") == {1, 2, 3}

def test_spaces_and_ranges():
    assert parse_claim_numbers("1-3, 7 ,9-10") == {1, 2, 3, 7, 9, 10}

@pytest.mark.parametrize("s", [None, "", "  ", "nan", "NaN"])
def test_empty(s):
    assert parse_claim_numbers(s) == set()

@pytest.mark.parametrize("s", ["1,a", "3-1", "1..3"])
def test_bad_input_raises(s):
    with pytest.raises(ValueError):
        parse_claim_numbers(s)

def test_claim_one_is_not_confused_with_11_or_21():
    assert 1 not in parse_claim_numbers("11,21,31")


# ---------- label logic on a toy database ----------
OA_COLS = ("app_id,ifw_number,document_cd,mail_dt,art_unit,rejection_101,cite103_eq1,cite103_max,"
           "header_missing,fp_missing,rejection_fp_mismatch,closing_missing,rejection_102,rejection_103")

def toy_con():
    con = duckdb.connect()
    con.sql(f"CREATE TABLE office_actions ({', '.join(c + ' VARCHAR' for c in OA_COLS.split(','))})")
    con.sql("CREATE TABLE rejections (app_id VARCHAR, ifw_number VARCHAR, action_type VARCHAR, "
            "action_subtype VARCHAR, claim_numbers VARCHAR)")
    def oa(app, ifw, cd, dt, eq1="0", mx="1", r102="0", r103="0", fpm="0"):
        con.sql(f"INSERT INTO office_actions VALUES ('{app}','{ifw}','{cd}','{dt}','3700','0','{eq1}','{mx}',"
                f"'0','0','{fpm}','0','{r102}','{r103}')")
    def rej(app, ifw, typ, claims):
        cl = "NULL" if claims is None else f"'{claims}'"
        con.sql(f"INSERT INTO rejections VALUES ('{app}','{ifw}','{typ}','a',{cl})")
    # A: 12000001 — 1st CTNF §103+§112 on 1-16, later CTFR  -> 103only
    oa("12000001", "A1", "CTNF", "2010-05-10"); rej("12000001", "A1", "103", "1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16")
    rej("12000001", "A1", "112", "1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16")
    oa("12000001", "A2", "CTFR", "2010-08-06"); rej("12000001", "A2", "103", "6,7,8,9")
    # B: 12000003 — claim 1 only 'allowed', claim 4 rejected under 112 -> noart
    oa("12000003", "B1", "CTNF", "2009-03-31"); rej("12000003", "B1", "112", "4"); rej("12000003", "B1", "allowed", "1,2,3")
    # C: 12000005 — claim 1 in both §102 and §103 -> 102
    oa("12000005", "C1", "CTNF", "2010-01-04"); rej("12000005", "C1", "102", "1,11,12"); rej("12000005", "C1", "103", "1,2,3")
    # D: claim 1 is '11' and '21' only (must NOT match '1') -> noart
    oa("12000007", "D1", "CTNF", "2010-01-04"); rej("12000007", "D1", "103", "11,21")
    # E: a CTFR precedes the earliest CTNF -> flagged
    oa("12000009", "E0", "CTFR", "2010-01-01"); rej("12000009", "E0", "103", "1")
    oa("12000009", "E1", "CTNF", "2010-06-01"); rej("12000009", "E1", "103", "1")
    # F: two CTNFs the same earliest day, different outcomes -> tie flag, OR-ed
    oa("12000011", "F1", "CTNF", "2010-02-02"); rej("12000011", "F1", "103", "1")
    oa("12000011", "F2", "CTNF", "2010-02-02"); rej("12000011", "F2", "102", "1")
    # G: only a CTFR, no CTNF at all -> no label row
    oa("12000013", "G1", "CTFR", "2010-02-02"); rej("12000013", "G1", "103", "1")
    # H: earliest CTNF is picked by date, not by file order
    oa("12000015", "H2", "CTNF", "2011-09-09"); rej("12000015", "H2", "102", "1")
    oa("12000015", "H1", "CTNF", "2011-01-01"); rej("12000015", "H1", "103", "1")
    # I: OA with no row in `rejections`
    oa("12000017", "I1", "CTNF", "2011-01-01")
    # J: §103 on claim 1, every §103 ground cites >= 2 references -> y103_multi = 1
    oa("12000019", "J1", "CTNF", "2011-01-01", eq1="0", mx="3", r103="1"); rej("12000019", "J1", "103", "1,2")
    # K: mixed OA (one single-reference §103 ground, another with 2) -> strict NA, lenient 1
    oa("12000021", "K1", "CTNF", "2011-01-01", eq1="1", mx="2", r103="1"); rej("12000021", "K1", "103", "1,2")
    # L: §103 but no reference counted (cite103_max = 0, e.g. NPL only) -> NA in both versions
    oa("12000023", "L1", "CTNF", "2011-01-01", eq1="0", mx="0", r103="1"); rej("12000023", "L1", "103", "1")
    # M: §102 on claim 3 only, §103 on claim 1; OA-level flags say both -> claim-1 label 103only, app-level y102_app = 1
    oa("12000025", "M1", "CTNF", "2011-01-01", eq1="1", mx="1", r102="1", r103="1", fpm="1")
    rej("12000025", "M1", "102", "3"); rej("12000025", "M1", "103", "1,2")
    # N: claim 1 only 'cancelled' in the first CTNF (preliminary amendment) -> noart, NOT examined
    oa("12000027", "N1", "CTNF", "2011-01-01"); rej("12000027", "N1", "cancelled", "1,2"); rej("12000027", "N1", "103", "3")
    # O: OA-level §102 flag but no §102 row for any claim -> extraction inconsistency flag
    oa("12000029", "O1", "CTNF", "2011-01-01", r102="1", r103="1"); rej("12000029", "O1", "103", "1,2")
    build_labels(con)
    return con

def get(con, app):
    return con.sql(f"SELECT * FROM labels_core WHERE app_id='{app}'").df().iloc[0]

def test_core_labels():
    con = toy_con()
    assert get(con, "12000001").y_core == "103only"
    assert get(con, "12000003").y_core == "noart" and get(con, "12000003").c1_allowed
    assert get(con, "12000005").y_core == "102"
    assert get(con, "12000007").y_core == "noart"

def test_binary_outcomes_for_h2():
    con = toy_con()
    r = get(con, "12000005"); assert (r.y102, r.y103) == (1, 1)
    r = get(con, "12000001"); assert (r.y102, r.y103) == (0, 1)
    r = get(con, "12000003"); assert (r.y102, r.y103) == (0, 0)

def test_uses_earliest_ctnf_by_date():
    con = toy_con()
    r = get(con, "12000015")
    assert r.y_core == "103only" and str(r.first_ctnf_date)[:10] == "2011-01-01"

def test_ctfr_before_ctnf_flag():
    con = toy_con()
    assert bool(get(con, "12000009").ctfr_before_ctnf) is True
    assert bool(get(con, "12000001").ctfr_before_ctnf) is False

def test_flags_are_never_null():
    """Regression: an application with no CTFR used to get ctfr_before_ctnf = NULL,
    and `WHERE NOT ctfr_before_ctnf` silently dropped it."""
    con = toy_con()
    assert bool(get(con, "12000003").ctfr_before_ctnf) is False      # no CTFR at all
    n_null = con.sql("SELECT count(*) FROM labels_core WHERE ctfr_before_ctnf IS NULL OR tie_first_ctnf IS NULL").fetchall()[0][0]
    assert n_null == 0
    n_kept = con.sql("SELECT count(*) FROM labels_core WHERE NOT tie_first_ctnf AND NOT ctfr_before_ctnf").fetchall()[0][0]
    assert n_kept == 12  # 12000001, 03, 05, 07, 15, 17, 19, 21, 23, 25, 27, 29  (09 = ctfr before, 11 = tie)


def test_tie_flag_and_or():
    con = toy_con()
    r = get(con, "12000011")
    assert bool(r.tie_first_ctnf) and r.y_core == "102"

def test_only_ctfr_has_no_label():
    con = toy_con()
    assert con.sql("SELECT count(*) FROM labels_core WHERE app_id='12000013'").fetchall()[0][0] == 0

def test_oa_without_rejection_rows():
    con = toy_con()
    r = get(con, "12000017")
    assert bool(r.no_rejection_rows) and r.y_core == "noart"

def test_one_row_per_application():
    con = toy_con()
    n, nd = con.sql("SELECT count(*), count(DISTINCT app_id) FROM labels_core").fetchall()[0]
    assert n == nd


def test_c1_listed():
    """claim 1 named in some row (any type) vs not named at all (not examined in this action)."""
    con = toy_con()
    assert bool(get(con, "12000003").c1_listed) is True    # 'allowed' row names claim 1
    assert bool(get(con, "12000001").c1_listed) is True
    assert bool(get(con, "12000007").c1_listed) is False   # only claims 11, 21
    assert bool(get(con, "12000017").c1_listed) is False   # no rows at all


# ---------- y103_multi (Lu: cite103_eq1 = "some §103 ground cites one reference",
#            cite103_max = "largest number of references in any §103 ground", both per office action) ----------
def test_y103_multi_strict_and_lenient():
    con = toy_con()
    r = get(con, "12000019"); assert (r.y103_multi, r.y103_multi_lenient) == (1, 1)
    r = get(con, "12000001"); assert (r.y103_multi, r.y103_multi_lenient) == (0, 0)   # max = 1: all single-reference
    r = get(con, "12000021"); assert pd.isna(r.y103_multi) and r.y103_multi_lenient == 1
    r = get(con, "12000023"); assert pd.isna(r.y103_multi) and pd.isna(r.y103_multi_lenient)


def test_y103_multi_is_missing_without_claim1_103():
    con = toy_con()
    for app in ("12000003", "12000007", "12000017"):     # noart rows
        r = get(con, app)
        assert pd.isna(r.y103_multi) and pd.isna(r.y103_multi_lenient)


def test_application_level_outcomes_for_robustness():
    """y102_app / y103_app: any §102 / §103 in the first CTNF (office-action flags), not claim 1."""
    con = toy_con()
    r = get(con, "12000025")
    assert r.y_core == "103only" and (r.y102_app, r.y103_app) == (1, 1)
    assert r.oa_flag_fp_mismatch == 1



def test_cancelled_claim1_is_not_listed():
    r = get(toy_con(), "12000027")
    assert r.y_core == "noart" and bool(r.c1_cancelled) and not bool(r.c1_listed)


def test_oa_level_rejection_without_claim_rows_is_flagged():
    con = toy_con()
    r = get(con, "12000029")
    assert r.oa_flag_102_no_rows == 1 and r.oa_flag_103_no_rows == 0
    m = get(con, "12000025")                         # §102 row exists (on claim 3): not flagged
    assert m.oa_flag_102_no_rows == 0 and m.oa_flag_103_no_rows == 0
