"""Phase-0 table, neighbourhood list, audit sheet and schema notes (run after scripts/build_p1.py).

Writes
  reports/phase0_table.csv, reports/phase0_criteria.csv   (8 candidate subclasses; test window: counts only)
  data/processed/neighbourhood.csv (+ neighbourhood_v0.csv, same content) and reports/neighbourhood_summary.csv
  reports/audit.csv     (50 training first actions to check by hand; never overwritten once filled in)
  notes/schemas.md      (columns and types of every raw and processed file)
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402
import pandas as pd  # noqa: E402

from src.data.audit import audit_sample  # noqa: E402
from src.data.eval_only import build_citations  # noqa: E402
from src.data.ids import normalize_patent, normalize_pgpub  # noqa: E402
from src.data.labels import build_labels  # noqa: E402
from src.data.neighbourhood import neighbourhood_table  # noqa: E402
from src.data.phase0 import phase0_criteria, phase0_table  # noqa: E402
from src.data.population import load_metadata, select_population  # noqa: E402
from src.data.splits import VAL_END  # noqa: E402

RAW, INTERIM, PROCESSED = ROOT / "data" / "raw", ROOT / "data" / "interim", ROOT / "data" / "processed"
EVAL, REPORTS, NOTES = ROOT / "data" / "eval_only", ROOT / "reports", ROOT / "notes"
CANDIDATES = ("A61B", "H04W", "H01L", "A61K", "G06F", "H04L", "H04N", "G06Q")
META = RAW / "hupd" / "hupd_metadata_2022-02-22.feather"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def lu_tables(con):
    for name in ("office_actions", "rejections"):
        con.sql(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM read_parquet('{INTERIM / 'lu' / (name + '.parquet')}')")
    con.sql(f"CREATE OR REPLACE VIEW citations AS SELECT * FROM read_csv('{RAW / 'lu' / 'citations.csv'}', "
            f"all_varchar=true, header=true)")


def phase0(con, meta):
    pop, _ = select_population(meta, subclasses=CANDIDATES)
    con.register("p0_ids", pop[["app_id"]])
    lab = con.sql("SELECT l.* FROM labels_core l JOIN p0_ids USING (app_id)").df()
    pre = pop[pop.filing_date < pd.Timestamp(VAL_END)][["app_id"]].assign(split="pre_test")
    cites = build_citations(con, pre)[["app_id", "cited_kind", "is_first_ctnf", "citation_in_oa"]]
    t = phase0_table(pop[["app_id", "filing_date", "ipc_main"]], lab, cites)
    crit = phase0_criteria(t)
    t.round(1).to_csv(REPORTS / "phase0_table.csv", index=False)
    crit.round(1).to_csv(REPORTS / "phase0_criteria.csv", index=False)
    log("Phase 0 written")
    print(crit.round(1).to_string(index=False))


def neighbourhood(meta):
    cites = pd.read_parquet(EVAL / "citations.parquet")
    wanted = set(cites.cited_doc_id.dropna())
    ipc = meta["main_ipcr_label"].astype(str).str[:4]
    pg = meta["earliest_pgpub_number"].map(normalize_pgpub)
    pat = meta["patent_number"].map(normalize_patent)
    doc_ipc = pd.concat([pd.DataFrame({"doc_id": pg, "ipc_main": ipc}), pd.DataFrame({"doc_id": pat, "ipc_main": ipc})])
    doc_ipc = doc_ipc[doc_ipc.doc_id.isin(wanted) & doc_ipc.ipc_main.str.fullmatch(r"[A-H]\d{2}[A-Z]")]
    doc_ipc = doc_ipc.drop_duplicates("doc_id")          # documents without a valid main IPC stay unmatched
    t = neighbourhood_table(cites, doc_ipc, coverage=0.9)
    nb = t[t.in_neighbourhood]
    for name in ("neighbourhood.csv", "neighbourhood_v0.csv"):
        nb[["ipc_main", "n_cites", "share", "cum_share"]].round(4).to_csv(PROCESSED / name, index=False)
    t.round(4).to_csv(REPORTS / "neighbourhood_full.csv", index=False)
    summ = pd.DataFrame([{**t.attrs, "n_subclasses_in_neighbourhood": len(nb)}])
    summ.to_csv(REPORTS / "neighbourhood_summary.csv", index=False)
    log(f"neighbourhood: {len(nb)} subclasses cover 90% of matched training examiner citations; "
        f"match rate to HUPD 2004+ = {t.attrs['match_rate']:.3f}")
    print(nb.head(15).round(3).to_string(index=False))


def audit():
    out = REPORTS / "audit.csv"
    if out.exists():
        old = pd.read_csv(out, dtype=str)
        if "audit_y_core" in old and old["audit_y_core"].notna().any():
            log("reports/audit.csv already has human entries: not overwritten (writing reports/audit_new.csv)")
            out = REPORTS / "audit_new.csv"
    lab = pd.read_parquet(PROCESSED / "labels.parquet")
    sl = pd.read_parquet(PROCESSED / "slice.parquet")
    lab = lab.merge(sl[["app_id", "first_ctnf_date"]], on="app_id", how="left")
    a = audit_sample(lab, sl, per_subclass=25, seed=20261206)
    oa = pd.read_parquet(EVAL / "oa_rows.parquet")
    oa = oa[oa.is_first_ctnf & oa.app_id.isin(a.app_id)]
    has1 = oa.claim_numbers.fillna("").map(lambda s: "1" in s.split(","))
    c1 = (oa[has1].assign(t=lambda d: d.action_type + "(" + d.action_subtype.fillna("") + ")")
          .groupby("app_id").t.agg(lambda s: "; ".join(sorted(set(s)))).rename("lu_claim1_rows"))
    a = a.merge(c1, on="app_id", how="left").merge(sl[["app_id", "claim1_text"]], on="app_id", how="left")
    a["claim1_text"] = a.claim1_text.str[:300]
    cols = ["app_id", "ipc_main", "ifw_number", "first_ctnf_date", "y_core", "y103_multi", "lu_claim1_rows",
            "patent_center_url", "claim1_text", "audit_oa_found", "audit_y_core", "audit_n_refs_103",
            "auditor", "audit_notes"]
    a[cols].to_csv(out, index=False)
    log(f"audit sheet: {out.relative_to(ROOT)} ({len(a)} rows)")


def schemas(meta):
    lines = ["# Schemas (generated by scripts/build_p1_reports.py; do not edit by hand)", ""]

    def block(title, df, note=""):
        lines.extend([f"## {title}", note, "", "| column | dtype | example |", "|---|---|---|"])
        for c in df.columns:
            ex = df[c].dropna().astype(str).head(1)
            ex = ex.iloc[0][:60].replace("|", "/").replace("\n", " ") if len(ex) else ""
            lines.append(f"| `{c}` | {df[c].dtype} | {ex} |")
        lines.append("")

    con = duckdb.connect()
    for name in ("office_actions", "rejections", "citations"):
        df = con.sql(f"SELECT * FROM read_csv('{RAW / 'lu' / (name + '.csv')}', all_varchar=true, header=true) LIMIT 50").df()
        block(f"Lu et al. `{name}.csv`", df, "Read with DuckDB, `all_varchar=true` (ifw_number mixes formats).")
    block("HUPD metadata `hupd_metadata_2022-02-22.feather`", meta.head(50))
    t = pd.read_parquet(INTERIM / "hupd_text.parquet").head(50)
    block("HUPD per-application JSON (fields kept in `data/interim/hupd_text.parquet`)", t,
          "`description_head` = first 3,000 characters of `full_description`.")
    for f, note in [(PROCESSED / "slice.parquet", "Contract §2.1 + extras: examiner_key, claim1_cancelled_in_pub, claims_parse_ok, pct_371_text."),
                    (PROCESSED / "labels.parquet", "Contract §2.2, train + val only. Test rows: data/locked/labels_test.parquet."),
                    (EVAL / "oa_rows.parquet", "One row per office action x rejection row (train + val)."),
                    (EVAL / "citations.parquet", "One row per Lu citation row (train + val).")]:
        df = pd.read_parquet(f)
        if f.name == "labels.parquet":
            df = df.head(50)
        block(f"`{f.relative_to(ROOT)}` ({len(pd.read_parquet(f, columns=['app_id']))} rows)", df.head(50), note)
    lines.extend(["## PatEx 2022 (expected; not yet downloaded)",
                  "Headers checked in the official CSVs (data.uspto.gov, product ECOPAIR, 2022):",
                  "- `application_data.csv`: application_number, filing_date, application_invention_type, examiner_full_name, "
                  "examiner_art_unit, uspc_class, uspc_subclass, confirm_number, atty_docket_number, appl_status_desc, "
                  "appl_status_date, file_location, file_location_date, earliest_pgpub_number, earliest_pgpub_date, "
                  "wipo_pub_number, wipo_pub_date, patent_number, patent_issue_date, invention_title, small_entity_indicator, aia_first_to_file",
                  "- `continuity_parents.csv`: application_number, parent_application_number, parent_filing_date, continuation_type "
                  "(PRO, CON, NST, CIP, DIV, REI, REX, ?, SER, SUB)",
                  "- `continuity_children.csv`: application_number, child_application_number, child_filing_date",
                  "- `foreign_priority.csv`: application_number, foreign_parent_id, foreign_parent_date, parent_country",
                  "- `transactions.csv`: application_number, event_code, recorded_date",
                  "- `event_codes.csv`: event_cd, event_desc (2022; earlier releases: event_code, description)",
                  "", "Put them in `data/raw/patex/`; `scripts/build_p1.py` picks up continuity and foreign priority automatically."])
    (NOTES / "schemas.md").write_text("\n".join(lines) + "\n")
    log("notes/schemas.md written")


def main():
    meta = load_metadata(META)
    con = duckdb.connect()
    con.sql("SET threads=12")
    lu_tables(con)
    build_labels(con)
    phase0(con, meta)
    neighbourhood(meta)
    audit()
    schemas(meta)


if __name__ == "__main__":
    main()
