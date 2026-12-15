"""(Cluster, CPU) Extract the text of the corpus documents from the HUPD year archives.

Input : data/processed/parts/corpus_ids.parquet (scripts/p3_corpus_ids.py), HUPD archives in --hupd.
Output: data/processed/corpus.parquet (TEAM_WORKPLAN §2.3): doc_id, app_id, pgpub_number, patent_number,
        filing_date, pub_date, ipc_codes, ipc_main, abstract, claims_text, title, claim1_text (first live claim),
        is_prior_art, is_docket, is_slice, has_text.
Usage: python scripts/p3_extract_corpus.py --hupd /scratch/.../hupd [--years 2004 ... 2015] [--workers 12]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tarfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from src.data.claims import parse_claims  # noqa: E402

FIELDS = ["title", "abstract", "claims", "date_published"]


def _extract(args) -> str:
    tar_path, ids, out = args
    t0 = time.time()
    if Path(out).exists():
        return f"{tar_path}: exists"
    rows = []
    proc = subprocess.Popen(["pigz", "-dc", str(tar_path)], stdout=subprocess.PIPE, bufsize=1 << 20)
    tf = tarfile.open(fileobj=proc.stdout, mode="r|")
    for m in tf:
        if not m.isfile() or not m.name.endswith(".json"):
            continue
        stem = Path(m.name).stem
        if stem not in ids:
            continue
        f = tf.extractfile(m)
        try:
            doc = json.loads(f.read())
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        rows.append({"app_id": stem, **{k: doc.get(k) for k in FIELDS}})
    tf.close(); proc.stdout.close(); proc.wait()
    df = pd.DataFrame(rows, columns=["app_id"] + FIELDS)
    df.to_parquet(out + ".tmp", index=False)
    Path(out + ".tmp").rename(out)
    return f"{tar_path}: {len(df)} docs in {time.time() - t0:.0f}s"


def first_live_claim(s) -> str | None:
    for c in parse_claims(s):
        if not c.cancelled and c.text:
            return c.text
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hupd", required=True)
    ap.add_argument("--years", nargs="+", type=int, default=list(range(2004, 2016)))
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    P = ROOT / "data/processed"
    parts = P / "parts" / "text"
    parts.mkdir(parents=True, exist_ok=True)
    ids = pd.read_parquet(P / "parts" / "corpus_ids.parquet")
    idset = set(ids["app_id"])
    jobs = [(Path(a.hupd) / f"{y}.tar.gz", idset, str(parts / f"text_{y}.parquet")) for y in a.years]
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        for msg in ex.map(_extract, jobs):
            print(msg, flush=True)
    text = pd.concat([pd.read_parquet(parts / f"text_{y}.parquet") for y in a.years], ignore_index=True)
    text = text.drop_duplicates("app_id")
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        text["claim1_text"] = list(ex.map(first_live_claim, text["claims"], chunksize=2000))
    c = ids.merge(text.rename(columns={"claims": "claims_text"}), on="app_id", how="left")
    c["has_text"] = c["abstract"].notna() | c["claims_text"].notna()
    c.to_parquet(P / "corpus.parquet", index=False)
    print(f"corpus: {len(c):,} docs, with text {int(c.has_text.sum()):,}; "
          f"prior art with text {int((c.has_text & c.is_prior_art).sum()):,}; docket with text "
          f"{int((c.has_text & c.is_docket).sum()):,}; claim1 found {int(c.claim1_text.notna().sum()):,}", flush=True)


if __name__ == "__main__":
    main()
