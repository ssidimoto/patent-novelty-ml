"""Build the replication package replication/data.tar.gz from a full local build (run by the authors, once).

  python scripts/reproduction/make_replication_data.py --source /path/to/full/checkout

The package holds every table the analysis stage reads, so the analyses can be re-run without the 61 GB of raw
data, the BigQuery export or the GPU stage. `make data` extracts it into data/.

  data/processed/slice.parquet               one row per application (26,810), WITHOUT the full text columns
                                             (title, abstract, claims_text: no analysis reads them) and WITHOUT the
                                             examiner name columns (examiner_name, examiner_id); claim1_text stays
                                             (R6-a TF-IDF). examiner_key is pseudonymised (see below).
  data/processed/labels.parquet              train + validation labels
  data/processed/features_classic.parquet    R1-R3 and N5 features
  data/processed/features_text.parquet       R5, N1 and N4 features (GPU stage output)
  data/processed/parts/oa_refs.parquet       examiner-cited references of the first rejection (H5 recall)
  data/processed/parts/n1_candidates.parquet our top-50 retrieved documents per application (H5 recall)
  data/test_labels/labels_test.parquet       test labels, for scripts/reproduction/reproduce_test.py only. The single
                                             pre-registered run read the same file from data/locked/.
  data/MANIFEST.sha256                       SHA-256 of each file above (paths relative to the repository root)

Pseudonymisation: examiner_key (a normalised full name) becomes E0001, E0002, ... in the sorted order of the names.
The order is kept so that every result is unchanged: the bootstrap clusters by order of first appearance and the
examiner fixed effects sort the keys. Missing keys would stay missing (there are none).
This hides names in the shipped table only: application numbers are public, so an examiner can still be looked up.

The archive is deterministic (sorted members, mtime 0), so rebuilding it from the same inputs gives the same bytes.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from src.data.schema import SLICE_NOT_IN_REPLICATION as DROP_SLICE  # noqa: E402

COPY = ["data/processed/labels.parquet", "data/processed/features_classic.parquet",
        "data/processed/features_text.parquet", "data/processed/parts/oa_refs.parquet",
        "data/processed/parts/n1_candidates.parquet"]
TEST_LABELS = ("data/locked/labels_test.parquet", "data/test_labels/labels_test.parquet")


def pseudonymise(keys: pd.Series) -> pd.Series:
    names = sorted(keys.dropna().unique())
    width = max(4, len(str(len(names))))
    code = {n: f"E{i + 1:0{width}d}" for i, n in enumerate(names)}
    return keys.map(code).astype(keys.dtype)


def parquet_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_parquet(buf, index=False, compression="zstd")
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="root of a checkout with the full data/ folder (read only)")
    ap.add_argument("--out", default=str(ROOT / "replication" / "data.tar.gz"))
    a = ap.parse_args()
    src = Path(a.source).resolve()

    files: dict[str, bytes] = {}
    sl = pd.read_parquet(src / "data/processed/slice.parquet")
    order = sl["app_id"].tolist()
    sl = sl.drop(columns=DROP_SLICE)
    before = sl["examiner_key"].copy()
    sl["examiner_key"] = pseudonymise(sl["examiner_key"])
    assert (pd.factorize(before)[0] == pd.factorize(sl["examiner_key"])[0]).all(), "first-appearance order changed"
    assert sl["examiner_key"].isna().equals(before.isna())
    assert sl["app_id"].tolist() == order
    files["data/processed/slice.parquet"] = parquet_bytes(sl)
    for f in COPY:
        files[f] = (src / f).read_bytes()
    files[TEST_LABELS[1]] = (src / TEST_LABELS[0]).read_bytes()

    manifest = "".join(f"{hashlib.sha256(b).hexdigest()}  {name}\n" for name, b in sorted(files.items()))
    files["data/MANIFEST.sha256"] = manifest.encode()

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for name in sorted(files):
            info = tarfile.TarInfo(name)
            info.size, info.mtime, info.mode = len(files[name]), 0, 0o644
            info.uname = info.gname = ""
            tar.addfile(info, io.BytesIO(files[name]))
    with open(out, "wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", mtime=0, filename="") as gz:
        gz.write(raw.getvalue())
    print(manifest, end="")
    print(f"{out}: {out.stat().st_size / 1e6:.1f} MB, sha256 {hashlib.sha256(out.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
