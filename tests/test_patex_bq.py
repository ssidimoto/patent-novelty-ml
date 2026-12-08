"""Export of the PatEx tables we need from BigQuery (`patents-public-data.uspto_oce_pair`, 2017 release).
Network-free parts only: query construction, id variants, output schema."""
import pandas as pd
import pytest

from src.data.patex_bq import DATASET, TABLES, build_query, id_variants, to_contract


def test_dataset_and_tables():
    assert DATASET == "patents-public-data.uspto_oce_pair"
    assert {"continuity_parents", "foreign_priority", "transactions", "application_data", "event_codes",
            "status_codes"} <= set(TABLES)


def test_filtered_tables_use_a_parameter_never_inlined_ids():
    sql = build_query("transactions")
    assert "`patents-public-data.uspto_oce_pair.transactions`" in sql
    assert "IN UNNEST(@ids)" in sql and "13000001" not in sql
    assert "application_number, event_code, recorded_date, sequence_number, status_code" in sql


def test_small_tables_are_not_filtered():
    sql = build_query("event_codes")
    assert "UNNEST" not in sql and "event_code, event_description" in sql


def test_id_variants_cover_padding():
    v = id_variants(["13000001", "08123456"])
    assert {"13000001", "08123456", "8123456"} == set(v)


def test_to_contract_normalises_ids_and_keeps_the_expected_header():
    raw = pd.DataFrame({"application_number": ["8123456", "13000001"],
                        "parent_application_number": ["61500001", "PCT/US2010/034030"],
                        "parent_filing_date": ["2010-01-01", "2010-05-01"], "continuation_type": ["PRO", "NST"]})
    out = to_contract("continuity_parents", raw, keep_ids={"08123456"})
    assert list(out.columns) == ["application_number", "parent_application_number", "parent_filing_date",
                                 "continuation_type"]
    assert list(out.application_number) == ["08123456"]           # normalised, and only population rows


def test_to_contract_rejects_a_changed_schema():
    with pytest.raises(ValueError, match="columns"):
        to_contract("transactions", pd.DataFrame({"application_number": ["1"], "code": ["CTNF"]}))
