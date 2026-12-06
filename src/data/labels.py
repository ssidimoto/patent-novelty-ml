"""P1 — Labels from the Lu et al. (2017) Office Action Research Dataset.

Core label (PLAN.md §3.4): status of claim 1 at the *earliest non-final rejection* (CTNF)
    '102'      claim 1 appears in at least one §102 row   (§102/§103 in the alternative counts as §102)
    '103only'  claim 1 appears in a §103 row but in no §102 row
    'noart'    claim 1 has no prior-art rejection in that action

Everything is read as text (all_varchar): Lu's `ifw_number` mixes numeric and alphanumeric ids,
and DuckDB's type guessing crashes on it.
"""
from __future__ import annotations
import re
from pathlib import Path

# ----------------------------------------------------------------------------------------
# 1. Reference parser (plain Python). Used for unit tests and to cross-check the SQL.
# ----------------------------------------------------------------------------------------
_TOKEN = re.compile(r"^\s*(\d+)\s*(?:-\s*(\d+))?\s*$")


def parse_claim_numbers(s) -> set[int]:
    """'1,2,3' -> {1,2,3};  '1-3, 7' -> {1,2,3,7};  None/''/NaN -> set().

    Raises ValueError on a token it cannot read, so bad data never passes silently.
    """
    if s is None:
        return set()
    s = str(s).strip()
    if s == "" or s.lower() == "nan":
        return set()
    out: set[int] = set()
    for tok in s.split(","):
        if tok.strip() == "":
            continue
        m = _TOKEN.match(tok)
        if not m:
            raise ValueError(f"cannot parse claim token {tok!r} in {s!r}")
        lo = int(m.group(1))
        hi = int(m.group(2)) if m.group(2) else lo
        if hi < lo:
            raise ValueError(f"descending range {tok!r} in {s!r}")
        out.update(range(lo, hi + 1))
    return out


# ----------------------------------------------------------------------------------------
# 2. Loading the raw Lu tables
# ----------------------------------------------------------------------------------------
def load_lu(con, lu_dir: Path) -> None:
    """Create tables `office_actions` and `rejections` (all columns as text)."""
    for name in ("office_actions", "rejections"):
        con.sql(
            f"CREATE OR REPLACE TABLE {name} AS "
            f"SELECT * FROM read_csv('{Path(lu_dir) / (name + '.csv')}', all_varchar=true, header=true)"
        )


def assert_no_ranges(con) -> None:
    """The SQL below splits claim_numbers on commas only. Fail loudly if ranges ever appear."""
    n = con.execute("SELECT count(*) FROM rejections WHERE claim_numbers LIKE '%-%'").fetchall()[0][0]
    if n:
        raise AssertionError(f"{n} rejection rows contain a range like '1-5': extend the SQL parser first")


# ----------------------------------------------------------------------------------------
# 3. Build the label table
# ----------------------------------------------------------------------------------------
_BUILD_SQL = """
CREATE OR REPLACE TABLE labels_core AS
WITH oa AS (
    SELECT regexp_replace(app_id, '[^0-9]', '', 'g')   AS app_id,
           ifw_number,
           document_cd,
           try_cast(mail_dt AS DATE)                    AS mail_dt,
           art_unit,
           try_cast(rejection_101 AS INTEGER)           AS rejection_101,
           try_cast(rejection_102 AS INTEGER)           AS rejection_102,
           try_cast(rejection_103 AS INTEGER)           AS rejection_103,
           try_cast(cite103_eq1  AS INTEGER)            AS cite103_eq1,
           try_cast(cite103_max  AS INTEGER)            AS cite103_max,
           try_cast(header_missing AS INTEGER)          AS oa_flag_header_missing,
           try_cast(fp_missing AS INTEGER)              AS oa_flag_fp_missing,
           try_cast(rejection_fp_mismatch AS INTEGER)   AS oa_flag_fp_mismatch,
           try_cast(closing_missing AS INTEGER)         AS oa_flag_closing_missing
    FROM office_actions
),
per_app AS (            -- dates of the earliest CTNF / earliest CTFR, number of CTNFs
    SELECT app_id,
           min(mail_dt) FILTER (WHERE document_cd = 'CTNF') AS first_ctnf_date,
           min(mail_dt) FILTER (WHERE document_cd = 'CTFR') AS first_ctfr_date,
           count(*)     FILTER (WHERE document_cd = 'CTNF') AS n_ctnf_total
    FROM oa GROUP BY app_id
),
first_oa AS (           -- the CTNF(s) mailed on the earliest CTNF date
    SELECT oa.*, p.first_ctfr_date, p.n_ctnf_total,
           count(*) OVER (PARTITION BY oa.app_id) AS n_first_day
    FROM oa JOIN per_app p ON oa.app_id = p.app_id AND oa.mail_dt = p.first_ctnf_date
    WHERE oa.document_cd = 'CTNF'
),
claim1 AS (             -- what happens to claim 1 in each of those rejections
    SELECT ifw_number,
           bool_or(action_type = '102'      AND cl LIKE '%,1,%') AS c1_102,
           bool_or(action_type = '103'      AND cl LIKE '%,1,%') AS c1_103,
           bool_or(action_type = '112'      AND cl LIKE '%,1,%') AS c1_112,
           bool_or(action_type = '101'      AND cl LIKE '%,1,%') AS c1_101,
           bool_or(action_type LIKE 'nonstatutory%' AND cl LIKE '%,1,%') AS c1_dp,
           bool_or(action_type = 'allowed'  AND cl LIKE '%,1,%') AS c1_allowed,
           bool_or(action_type = 'objected' AND cl LIKE '%,1,%') AS c1_objected,
           bool_or(action_type = 'cancelled' AND cl LIKE '%,1,%') AS c1_cancelled,
           bool_or(action_type <> 'cancelled' AND cl LIKE '%,1,%') AS c1_listed,    -- claim 1 named in a non-cancel row
           bool_or(action_type = '102')                            AS any_102_row,  -- a §102 row for any claim
           bool_or(action_type = '103')                            AS any_103_row
    FROM (SELECT ifw_number, action_type,
                 ',' || replace(coalesce(claim_numbers, ''), ' ', '') || ',' AS cl
          FROM rejections)
    GROUP BY ifw_number
)
SELECT f.app_id,
       any_value(f.ifw_number)            AS ifw_number,
       f.mail_dt                          AS first_ctnf_date,
       any_value(f.art_unit)              AS art_unit,
       CASE WHEN bool_or(coalesce(c.c1_102, false)) THEN '102'
            WHEN bool_or(coalesce(c.c1_103, false)) THEN '103only'
            ELSE 'noart' END              AS y_core,
       bool_or(coalesce(c.c1_102, false))::INTEGER AS y102,   -- noart counts as 0 (for H2)
       bool_or(coalesce(c.c1_103, false))::INTEGER AS y103,   -- "has any §103"
       bool_or(coalesce(c.c1_112, false)) AS c1_112,
       bool_or(coalesce(c.c1_101, false)) AS c1_101,
       bool_or(coalesce(c.c1_dp, false))  AS c1_dp,
       bool_or(coalesce(c.c1_allowed, false))   AS c1_allowed,
       bool_or(coalesce(c.c1_objected, false))  AS c1_objected,
       bool_or(coalesce(c.c1_cancelled, false)) AS c1_cancelled,
       bool_or(coalesce(c.c1_listed, false))   AS c1_listed,  -- false: claim 1 not examined in this action
                                                              -- (restriction, or cancelled by preliminary amendment):
                                                              -- treat y102/y103 as MISSING for H2, not as 0
       bool_or(c.ifw_number IS NULL)      AS no_rejection_rows,   -- OA exists but has no rows in `rejections`
       max(f.rejection_101)               AS oa_has_101,
       max(f.rejection_102)               AS y102_app,            -- application-level: any §102 in the first CTNF
       max(f.rejection_103)               AS y103_app,            -- (robustness label, PLAN §5.1)
       max(f.cite103_eq1)                 AS cite103_eq1,         -- raw: definitions still to verify (PLAN §9)
       max(f.cite103_max)                 AS cite103_max,
       max(f.oa_flag_header_missing)      AS oa_flag_header_missing,
       max(f.oa_flag_fp_missing)          AS oa_flag_fp_missing,
       max(f.oa_flag_fp_mismatch)         AS oa_flag_fp_mismatch,
       max(f.oa_flag_closing_missing)     AS oa_flag_closing_missing,
       (max(f.n_first_day) > 1)           AS tie_first_ctnf,      -- several CTNFs mailed the same earliest day
       coalesce(min(f.first_ctfr_date) < f.mail_dt, false) AS ctfr_before_ctnf,  -- a final rejection precedes: first action is missing (false, never NULL, when there is no CTFR)
       max(f.n_ctnf_total)                AS n_ctnf_total,
       -- extraction inconsistency: the OA-level flag says §102 (§103) but no claim carries a §102 (§103) row
       (coalesce(max(f.rejection_102), 0) = 1 AND NOT bool_or(coalesce(c.any_102_row, false)))::INTEGER AS oa_flag_102_no_rows,
       (coalesce(max(f.rejection_103), 0) = 1 AND NOT bool_or(coalesce(c.any_103_row, false)))::INTEGER AS oa_flag_103_no_rows
FROM first_oa f
LEFT JOIN claim1 c ON c.ifw_number = f.ifw_number
GROUP BY f.app_id, f.mail_dt
"""

# y103_multi (PLAN §3.4 step 3). Lu et al. define, per office action:
#   cite103_eq1 = 1 if SOME §103 ground cites only one reference;
#   cite103_max = the largest number of references in any §103 ground (overcounts with NPL / chemical codes).
# The rejections table does not say which ground rejects claim 1, so:
#   strict   : 1 if every §103 ground has >= 2 references (max >= 2 and eq1 = 0); 0 if max = 1; NA if mixed / unknown
#   lenient  : 1 if max >= 2, 0 if max = 1, NA if max = 0
# Both are NA unless claim 1 carries a §103 rejection (y103 = 1).
_MULTI_SQL = """
CREATE OR REPLACE TABLE labels_core AS
SELECT *,
       CASE WHEN y103 = 1 AND cite103_max >= 2 AND cite103_eq1 = 0 THEN 1
            WHEN y103 = 1 AND cite103_max = 1 THEN 0 END        AS y103_multi,
       CASE WHEN y103 = 1 AND cite103_max >= 2 THEN 1
            WHEN y103 = 1 AND cite103_max = 1 THEN 0 END        AS y103_multi_lenient
FROM labels_core
"""


def build_labels(con) -> None:
    """Create table `labels_core` (one row per application that has at least one CTNF).

    NOTE on ties: if two CTNFs share the earliest date, labels are OR-ed across them and
    `tie_first_ctnf` is set. The core analysis should drop those rows (report their share).
    """
    assert_no_ranges(con)
    con.sql(_BUILD_SQL)
    con.sql(_MULTI_SQL)
