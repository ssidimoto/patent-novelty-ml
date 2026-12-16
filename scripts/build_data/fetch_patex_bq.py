"""Download the PatEx tables P1 needs from BigQuery into data/raw/patex/ (run scripts/build_data/patex_login.py once first).

  .venv/bin/python scripts/build_data/fetch_patex_bq.py --project <your-gcp-project-id> [--dry-run]

Rows are restricted to our population (data/interim/population.parquet). Writes <table>.csv with the 2022
release headers, plus SOURCE.md (what, when, how many rows). Prints bytes scanned before each query.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import pydata_google_auth  # noqa: E402
from google.cloud import bigquery  # noqa: E402

from src.data.patex_bq import DATASET, RELEASE, TABLES, build_query, id_variants, to_contract  # noqa: E402

OUT = ROOT / "data" / "raw" / "patex"
SCOPES = ["https://www.googleapis.com/auth/bigquery"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--tables", nargs="*", default=list(TABLES))
    a = ap.parse_args()
    creds = pydata_google_auth.get_user_credentials(SCOPES, use_local_webserver=True)
    client = bigquery.Client(project=a.project, credentials=creds)
    pop = pd.read_parquet(ROOT / "data" / "interim" / "population.parquet", columns=["app_id"])
    keep = set(pop.app_id)
    ids = id_variants(keep)
    OUT.mkdir(parents=True, exist_ok=True)
    log = []
    for t in a.tables:
        sql = build_query(t)
        params = [bigquery.ArrayQueryParameter("ids", "STRING", ids)] if TABLES[t][1] else []
        dry = client.query(sql, job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False,
                                                                     query_parameters=params))
        gb = dry.total_bytes_processed / 1e9
        print(f"{t}: scans {gb:.2f} GB", flush=True)
        if a.dry_run:
            continue
        df = client.query(sql, job_config=bigquery.QueryJobConfig(query_parameters=params)).to_dataframe(
            create_bqstorage_client=True)
        out = to_contract(t, df.astype("string"), keep_ids=keep if TABLES[t][1] else None)
        out.to_csv(OUT / f"{t}.csv", index=False)
        n_apps = out["application_number"].nunique() if TABLES[t][1] else None
        print(f"  -> {len(out)} rows" + (f", {n_apps} of {len(keep)} population applications" if n_apps else ""),
              flush=True)
        log.append({"table": t, "rows": len(out), "population_apps": n_apps, "gb_scanned": round(gb, 2)})
    if log:
        lines = [f"# PatEx (from BigQuery)\n", f"- Source: `{DATASET}` ({RELEASE}); Public PAIR via USPTO OCE.",
                 f"- Downloaded: {time.strftime('%Y-%m-%d %H:%M')} by scripts/build_data/fetch_patex_bq.py, rows of the "
                 f"{len(keep)} population applications only (small code tables in full).",
                 "- Replaces the 2022 release (USPTO Open Data Portal needs an account). Same column names.\n",
                 "```", pd.DataFrame(log).to_string(index=False), "```"]
        (OUT / "SOURCE.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
