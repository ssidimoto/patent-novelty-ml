"""Reproduce the pre-registered test-set run, for checking only.

  REPORTS_DIR=reproduction/reports python scripts/reproduce_test.py [--n-boot 2000]

The numbers in the report come from the single pre-registered run of 2026-12-15 (scripts/run_test.py), frozen in
reports/test_run/ (its run_info.json records the SHA-256 of PREREGISTRATION.md). This script runs the same code,
src/eval/test_run.py::evaluate, with the same settings (fit on train + validation, scored on test, 2,000
examiner-clustered bootstrap draws, 5 CV folds), and writes to $REPORTS_DIR/test_run/ so that
scripts/check_reproduction.py can compare the two. It refuses to write into reports/test_run/ and never changes a
modelling choice: it is a re-execution, not a second test run.

Test labels come from data/test_labels/labels_test.parquet (the replication package; same file as
data/locked/labels_test.parquet in the authors' build).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from src.eval.test_run import evaluate  # noqa: E402
from src.models.frame import load_frame  # noqa: E402
from src.paths import reports_dir  # noqa: E402

LABELS = ROOT / "data" / "test_labels" / "labels_test.parquet"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-boot", type=int, default=2000)
    a = ap.parse_args()
    out = reports_dir(ROOT) / "test_run"
    if out.resolve() == (ROOT / "reports" / "test_run").resolve():
        sys.exit("REFUSED: reports/test_run/ holds the frozen pre-registered run. Set REPORTS_DIR, e.g. "
                 "REPORTS_DIR=reproduction/reports (the Makefile does).")
    if not LABELS.exists():
        sys.exit(f"missing {LABELS.relative_to(ROOT)}: run `make data` first")
    t0 = time.time()
    df = load_frame(ROOT, extra_labels=pd.read_parquet(LABELS))
    train = df["split"].isin(["train", "val"]).to_numpy()
    test = (df["split"] == "test").to_numpy()
    info = evaluate(df, train, test, out, "test", n_boot=a.n_boot, root=ROOT)
    sha = hashlib.sha256((ROOT / "PREREGISTRATION.md").read_bytes()).hexdigest()
    info = {"reproduction_of": "reports/test_run (pre-registered run of 2026-12-15)",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "preregistration_sha256": sha,
            "n_test_labelled": info.pop("n_eval_labelled"), **info, "seconds": round(time.time() - t0)}
    (out / "run_info.json").write_text(json.dumps(info, indent=2, default=str))
    print(json.dumps(info, indent=2, default=str))


if __name__ == "__main__":
    main()
