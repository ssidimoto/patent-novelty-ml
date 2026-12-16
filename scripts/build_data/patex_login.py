"""One-time Google login for BigQuery (opens a browser). Credentials are cached by pydata-google-auth
in ~/.config/pydata/ and reused by scripts/fetch_patex_bq.py.

  .venv/bin/python scripts/build_data/patex_login.py --project <your-gcp-project-id>
"""
from __future__ import annotations

import argparse

import pydata_google_auth
from google.cloud import bigquery

SCOPES = ["https://www.googleapis.com/auth/bigquery"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True, help="GCP project billed for queries (BigQuery sandbox is fine)")
    a = ap.parse_args()
    creds = pydata_google_auth.get_user_credentials(SCOPES, use_local_webserver=True)
    client = bigquery.Client(project=a.project, credentials=creds)
    job = client.query("SELECT COUNT(*) FROM `patents-public-data.uspto_oce_pair.event_codes`",
                       job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False))
    print(f"OK: logged in, project {a.project} can query uspto_oce_pair (dry run: {job.total_bytes_processed} bytes)")


if __name__ == "__main__":
    main()
