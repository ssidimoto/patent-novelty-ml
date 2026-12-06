"""eval_only/ files (TEAM_WORKPLAN §2.4): office-action rows and citations of slice applications,
with the test-split rows kept apart (they go to data/locked/)."""
import duckdb
import pandas as pd
import pytest

from src.data.eval_only import build_oa_rows, build_citations, split_lock


@pytest.fixture
def con():
    c = duckdb.connect()
    c.sql("""CREATE TABLE office_actions AS SELECT * FROM (VALUES
        ('13000001','A1','CTNF','2012-05-01','3731','0','0','0','0','0','1','1','0','0','0','0','0','0','0','2','0'),
        ('13000001','A2','CTFR','2012-11-01','3731','0','0','0','0','0','1','1','0','0','0','0','0','0','0','2','0'),
        ('13000002','B1','CTNF','2013-01-01','2617','1','0','0','0','0','0','1','0','0','0','0','0','0','1','1','0'),
        ('13000009','Z1','CTNF','2013-01-01','2617','0','0','0','0','0','0','1','0','0','0','0','0','0','1','1','0')
      ) t(app_id, ifw_number, document_cd, mail_dt, art_unit, header_missing, fp_missing, rejection_fp_mismatch,
          closing_missing, rejection_101, rejection_102, rejection_103, rejection_112, rejection_dp, objection,
          allowed_claims, cite102_gt1, cite103_gt3, cite103_eq1, cite103_max, signature_type)""")
    c.sql("""CREATE TABLE rejections AS SELECT * FROM (VALUES
        ('13000001','A1','102','b','1,2','0','0','0','0'),
        ('13000001','A1','103','a','3','0','0','0','0'),
        ('13000001','A2','103','a','1','0','0','0','0'),
        ('13000002','B1','103','a','1,2,3','0','0','0','0'),
        ('13000009','Z1','103','a','1','0','0','0','0')
      ) t(app_id, ifw_number, action_type, action_subtype, claim_numbers, alice_in, bilski_in, mayo_in, myriad_in)""")
    c.sql("""CREATE TABLE citations AS SELECT * FROM (VALUES
        ('13000001','20090148965','20090148965','A1','102','b','1','0','1'),
        ('13000001','Smith US 6,493,711','6493711',NULL,NULL,NULL,'0','1','0'),
        ('13000001','JP 2009-025707A','JP 2009025707','A2','103','a','1','0','1'),
        ('13000002','20030206933A1','20030206933A1','B1','103','a','1','0','1'),
        ('13000009','6493711','6493711','Z1','103','a','1','0','1')
      ) t(app_id, citation_pat_pgpub_id, parsed, ifw_number, action_type, action_subtype, form892, form1449, citation_in_oa)""")
    return c


SL = pd.DataFrame({"app_id": ["13000001", "13000002"], "split": ["train", "test"]})


def test_oa_rows_long_format_and_first_ctnf(con):
    oa = build_oa_rows(con, SL)
    assert set(oa.app_id) == {"13000001", "13000002"}               # 13000009 is not in the slice
    a = oa[oa.app_id == "13000001"]
    assert len(a) == 3                                               # A1 x (102, 103) + A2 x 103
    assert a[a.ifw_number == "A1"].is_first_ctnf.all() and not a[a.ifw_number == "A2"].is_first_ctnf.any()
    assert {"claim_numbers", "art_unit", "rejection_fp_mismatch", "action_type", "split"} <= set(oa.columns)
    assert str(a.mail_dt.dtype).startswith("datetime64")


def test_citations_ids_dates_and_kinds(con):
    ci = build_citations(con, SL).set_index("cited_doc_id")
    assert ci.loc["20090148965", "mail_dt"] == pd.Timestamp("2012-05-01") and ci.loc["20090148965", "is_first_ctnf"]
    assert ci.loc["6493711", "cited_kind"] == "patent" and pd.isna(ci.loc["6493711", "mail_dt"])  # not in an OA
    assert ci.loc["JP 2009025707", "cited_kind"] == "other"
    assert ci.loc["20030206933", "split"] == "test"
    assert ci.loc["20090148965", "form892"] == 1 and ci.loc["20090148965", "citation_in_oa"] == 1


def test_split_lock(con):
    trainval, test = split_lock(build_citations(con, SL))
    assert set(trainval.app_id) == {"13000001"} and set(test.app_id) == {"13000002"}
