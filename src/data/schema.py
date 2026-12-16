"""The interface contract (TEAM_WORKPLAN §2). Shared by the builders and the leakage checks."""

SLICE_REQUIRED = [
    "app_id", "filing_date", "first_ctnf_date", "ipc_main", "ipc_codes", "cpc_codes",
    "examiner_id", "examiner_name", "art_unit", "family_id", "split",
    "title", "abstract", "claims_text", "claim1_text",
    "claim1_words", "n_claims", "n_indep_claims", "n_codes", "small_entity", "foreign_priority", "pct_371",
    "pgpub_number", "patent_number",
]
# Extra columns P1 adds (documented in docs/schemas.md). None of them is outcome-derived.
SLICE_EXTRA = ["examiner_key", "claim1_cancelled_in_pub", "claims_parse_ok", "pct_371_text", "art_unit_app"]
# Columns left out of the replication package (scripts/make_replication_data.py): full text that no analysis reads,
# and the examiner name columns (examiner_key is shipped pseudonymised).
SLICE_NOT_IN_REPLICATION = ["title", "abstract", "claims_text", "examiner_name", "examiner_id"]

R0_CONTROLS = ["claim1_words", "n_claims", "n_indep_claims", "n_codes", "small_entity", "foreign_priority", "pct_371"]

LABELS_REQUIRED = [
    "app_id", "y_core", "y102", "y103", "y103_multi", "granted",
    "oa_flag_header_missing", "oa_flag_fp_missing", "oa_flag_fp_mismatch", "oa_flag_closing_missing",
    "y_faom3",
]
LABELS_EXTRA = [
    "split", "y103_multi_lenient", "y102_app", "y103_app", "oa_flag_any",
    "c1_listed", "c1_112", "c1_101", "c1_dp", "c1_allowed", "c1_objected", "c1_cancelled",
    "oa_has_101", "cite103_eq1", "cite103_max", "n_ctnf_total", "ifw_number",
    "oa_flag_102_no_rows", "oa_flag_103_no_rows", "y102_h2", "y103_h2",
    "faom_type", "faom_date", "faom_mail_date", "restriction_before_faom", "g1_status",
]

# Name patterns that mark an outcome-derived column. No slice or feature column may match them.
OUTCOME_PREFIXES = ("y_", "y1", "c1_", "oa_", "granted", "decision", "cite10", "rejection_", "rej10",
                    "form892", "form1449", "citation_in_oa", "appl_status", "patent_issue", "abandon")
