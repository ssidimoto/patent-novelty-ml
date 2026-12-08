"""PatEx from BigQuery: `patents-public-data.uspto_oce_pair` (USPTO OCE Patent Examination Research Data,
Public PAIR, tables last updated 2017-10-12; activity through mid-2017).

The USPTO Open Data Portal now needs an account we cannot create, so this public BigQuery copy replaces the
2022 release. Column names of the three tables we use are identical to the 2022 CSV headers, so the files
written to data/raw/patex/ drop into scripts/build_p1.py and scripts/run_g1.py unchanged.

Only rows of our population are exported (filter passed as a query parameter, never inlined).
"""
from __future__ import annotations

import pandas as pd

from src.data.ids import normalize_app_id

DATASET = "patents-public-data.uspto_oce_pair"
RELEASE = "BigQuery uspto_oce_pair, tables last updated 2017-10-12"
TABLES = {        # name -> (columns, filtered on our application numbers)
    "continuity_parents": (["application_number", "parent_application_number", "parent_filing_date",
                            "continuation_type"], True),
    "foreign_priority": (["application_number", "foreign_parent_id", "foreign_parent_date", "parent_country_code",
                          "parent_country"], True),
    "transactions": (["application_number", "event_code", "recorded_date", "sequence_number", "status_code"], True),
    "application_data": (["application_number", "filing_date", "application_type", "examiner_name_last",
                          "examiner_name_first", "examiner_name_middle", "examiner_id", "examiner_art_unit",
                          "small_entity_indicator", "aia_first_to_file", "earliest_pgpub_number", "patent_number",
                          "disposal_type", "appl_status_code", "appl_status_date", "abandon_date",
                          "patent_issue_date"], True),
    "event_codes": (["event_code", "event_description"], False),
    "status_codes": (["appl_status_code", "status_description"], False),
}


def build_query(table: str) -> str:
    cols, filtered = TABLES[table]
    sql = f"SELECT {', '.join(cols)} FROM `{DATASET}.{table}`"
    if filtered:
        sql += " WHERE application_number IN UNNEST(@ids)"
    return sql


def id_variants(app_ids) -> list[str]:
    """PatEx may store numbers with or without leading zeros: query both."""
    out = set()
    for a in app_ids:
        a = normalize_app_id(a)
        if a:
            out |= {a, a.lstrip("0")}
    return sorted(out)


def to_contract(table: str, df: pd.DataFrame, keep_ids: set[str] | None = None) -> pd.DataFrame:
    cols, filtered = TABLES[table]
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"{table}: expected columns {missing} not returned (schema changed?)")
    d = df[cols].copy()
    if filtered:
        d["application_number"] = d["application_number"].map(normalize_app_id)
        if keep_ids is not None:
            d = d[d["application_number"].isin(keep_ids)]
    return d.reset_index(drop=True)
