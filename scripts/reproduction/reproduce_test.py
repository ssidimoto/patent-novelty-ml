"""Reproduce the pre-registered test-set run, for checking only.

  RESULTS_DIR=reproduction/results python scripts/reproduction/reproduce_test.py [--n-boot 2000]

The numbers in the report come from the single pre-registered run of 2026-12-15 (scripts/analysis/run_test.py), frozen in
results/test_preregistered/ (its run_info.json records the SHA-256 of PREREGISTRATION.md). This script runs the same code,
src/eval/test_run.py::evaluate, with the same settings (fit on train + validation, scored on test, 2,000
examiner-clustered bootstrap draws, 5 CV folds), and writes to $RESULTS_DIR/test_preregistered/ (sorted like the committed run) so that
scripts/reproduction/check_reproduction.py can compare the two. It refuses to write into results/test_preregistered/ and never changes a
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

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from src.eval.test_run import evaluate  # noqa: E402
from src.models.frame import load_frame  # noqa: E402
from src.paths import TEST_RUN, frozen, results_dir, split_test_run  # noqa: E402

LABELS = ROOT / "data" / "test_labels" / "labels_test.parquet"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-boot", type=int, default=2000)
    a = ap.parse_args()
    out = results_dir(ROOT, TEST_RUN)
    if out.resolve() == frozen(ROOT, TEST_RUN).resolve():
        sys.exit("REFUSED: results/test_preregistered/ holds the frozen pre-registered run. Set RESULTS_DIR, e.g. "
                 "RESULTS_DIR=reproduction/results (the Makefile does).")
    if not LABELS.exists():
        sys.exit(f"missing {LABELS.relative_to(ROOT)}: run `make data` first")
    t0 = time.time()
    df = load_frame(ROOT, extra_labels=pd.read_parquet(LABELS))
    train = df["split"].isin(["train", "val"]).to_numpy()
    test = (df["split"] == "test").to_numpy()
    info = evaluate(df, train, test, out, "test", n_boot=a.n_boot, root=ROOT)
    split_test_run(out)
    sha = hashlib.sha256((ROOT / "PREREGISTRATION.md").read_bytes()).hexdigest()
    info = {"reproduction_of": "results/test_preregistered (pre-registered run of 2026-12-15)",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "preregistration_sha256": sha,
            "n_test_labelled": info.pop("n_eval_labelled"), **info, "seconds": round(time.time() - t0)}
    (out / "run_info.json").write_text(json.dumps(info, indent=2, default=str))
    print(json.dumps(info, indent=2, default=str))


if __name__ == "__main__":
    main()
