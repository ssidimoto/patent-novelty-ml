"""HUPD (Suzgun et al. 2023) per-application JSON: streaming extraction from the year archives.

The archives (`data/raw/hupd/<year>.tar.gz`, ~4-5 GB each) hold one JSON file per application,
named `<year>/<application_number>.json`. We stream each archive once and keep only the
applications we need, and only the fields we need (the full description is cut to its head,
which holds the cross-reference paragraph used for the PCT §371 proxy).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tarfile
from pathlib import Path

import pandas as pd

KEEP_FIELDS = [
    "application_number", "publication_number", "title", "decision", "date_published",
    "main_ipcr_label", "ipcr_labels", "main_cpc_label", "cpc_labels", "patent_number", "filing_date",
    "examiner_id", "examiner_name_last", "examiner_name_first", "examiner_name_middle",
    "abstract", "claims",
]
DESCRIPTION_HEAD_CHARS = 3000
OUT_COLUMNS = ["app_id"] + KEEP_FIELDS + ["inventor_list", "description_head"]


def _row(doc: dict, app_id: str) -> dict:
    r = {"app_id": app_id}
    for k in KEEP_FIELDS:
        v = doc.get(k)
        r[k] = None if v == "" and k == "examiner_id" else v
    r["inventor_list"] = json.dumps(doc.get("inventor_list") or [])
    r["description_head"] = (doc.get("full_description") or "")[:DESCRIPTION_HEAD_CHARS]
    return r


def extract_archive(tar_path, app_ids: set[str], use_pigz: bool | None = None) -> pd.DataFrame:
    """Return one row per selected application found in the archive.

    Members whose file stem is not in `app_ids`, non-JSON members and unreadable JSON are skipped.
    With `use_pigz` (default: when available), decompression runs in a separate pigz process.
    """
    tar_path = Path(tar_path)
    if use_pigz is None:
        use_pigz = shutil.which("pigz") is not None
    rows: list[dict] = []
    proc = None
    if use_pigz:
        proc = subprocess.Popen(["pigz", "-dc", str(tar_path)], stdout=subprocess.PIPE)
        tf = tarfile.open(fileobj=proc.stdout, mode="r|")
    else:
        tf = tarfile.open(tar_path, mode="r|gz")
    try:
        if app_ids:
            for m in tf:
                if not m.isfile() or not m.name.endswith(".json"):
                    continue
                stem = Path(m.name).stem
                if stem not in app_ids:
                    continue
                f = tf.extractfile(m)
                if f is None:
                    continue
                try:
                    doc = json.loads(f.read())
                except (json.JSONDecodeError, UnicodeDecodeError):
                    continue
                rows.append(_row(doc, stem))
    finally:
        tf.close()
        if proc is not None:
            proc.stdout.close()
            proc.kill() if proc.poll() is None else None
            proc.wait()
    return pd.DataFrame(rows, columns=OUT_COLUMNS)
