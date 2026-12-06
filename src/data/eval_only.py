"""Outcome-derived files for evaluation only (TEAM_WORKPLAN §2.4). Never features.

oa_rows   : every office action (CTNF/CTFR) of a slice application x its rejection rows (long format)
citations : every Lu citation row of a slice application, with normalised cited-document IDs

Test-split rows are returned apart by `split_lock` and written to data/locked/ (DECISIONS.md):
the cited art and the rejection flags of a test application are as much its label as y_core is.
"""
from __future__ import annotations

import pandas as pd

from src.data.ids import normalize_cited_id

_APP = "lpad(regexp_replace({c}, '[^0-9]', '', 'g'), 8, '0')"

_OA_SQL = f"""
WITH oa AS (
    SELECT {_APP.format(c='app_id')} AS app_id, * EXCLUDE (app_id), try_cast(mail_dt AS DATE) AS mail_date
    FROM office_actions
),
first AS (SELECT app_id, min(mail_date) AS first_ctnf FROM oa WHERE document_cd = 'CTNF' GROUP BY app_id)
SELECT s.app_id, s.split, o.ifw_number, o.document_cd, o.mail_date AS mail_dt, o.art_unit,
       (o.document_cd = 'CTNF' AND o.mail_date = f.first_ctnf) AS is_first_ctnf,
       o.* EXCLUDE (app_id, ifw_number, document_cd, mail_dt, mail_date, art_unit),
       r.action_type, r.action_subtype, r.claim_numbers, r.alice_in, r.bilski_in, r.mayo_in, r.myriad_in
FROM slice_ids s
JOIN oa o ON o.app_id = s.app_id
LEFT JOIN first f ON f.app_id = s.app_id
LEFT JOIN rejections r ON r.ifw_number = o.ifw_number
ORDER BY s.app_id, o.mail_date, o.ifw_number, r.action_type
"""

_CIT_SQL = f"""
WITH oa AS (
    SELECT {_APP.format(c='app_id')} AS app_id, ifw_number, document_cd, try_cast(mail_dt AS DATE) AS mail_date
    FROM office_actions
),
first AS (SELECT app_id, min(mail_date) AS first_ctnf FROM oa WHERE document_cd = 'CTNF' GROUP BY app_id),
c AS (SELECT {_APP.format(c='app_id')} AS app_id, * EXCLUDE (app_id) FROM citations)
SELECT s.app_id, s.split, c.ifw_number, o.document_cd, o.mail_date AS mail_dt,
       coalesce(o.document_cd = 'CTNF' AND o.mail_date = f.first_ctnf, false) AS is_first_ctnf,
       c.citation_pat_pgpub_id AS citation_raw, c.parsed,
       try_cast(c.form892 AS INTEGER) AS form892, try_cast(c.form1449 AS INTEGER) AS form1449,
       try_cast(c.citation_in_oa AS INTEGER) AS citation_in_oa, c.action_type, c.action_subtype
FROM slice_ids s
JOIN c ON c.app_id = s.app_id
LEFT JOIN oa o ON o.ifw_number = c.ifw_number
LEFT JOIN first f ON f.app_id = s.app_id
"""


def _register(con, slice_ids: pd.DataFrame):
    con.register("slice_ids", slice_ids[["app_id", "split"]])


def build_oa_rows(con, slice_ids: pd.DataFrame) -> pd.DataFrame:
    _register(con, slice_ids)
    df = con.sql(_OA_SQL).df()
    df["mail_dt"] = pd.to_datetime(df["mail_dt"])
    return df


def build_citations(con, slice_ids: pd.DataFrame) -> pd.DataFrame:
    _register(con, slice_ids)
    df = con.sql(_CIT_SQL).df()
    ids = df["parsed"].map(normalize_cited_id)
    df.insert(df.columns.get_loc("parsed"), "cited_doc_id", [i for i, _ in ids])
    df.insert(df.columns.get_loc("parsed"), "cited_kind", [k for _, k in ids])
    df["mail_dt"] = pd.to_datetime(df["mail_dt"])
    return df


def split_lock(df: pd.DataFrame):
    test = df["split"] == "test"
    return df[~test].reset_index(drop=True), df[test].reset_index(drop=True)
