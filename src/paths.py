"""Where the analysis scripts write their result files.

`results/` holds the committed results that the report cites, one folder per part of the analysis. Set the
environment variable RESULTS_DIR to write a re-run somewhere else (the Makefile uses `reproduction/results`), so that
a reproduction never overwrites the committed results; `scripts/reproduction/check_reproduction.py` then compares the
two folders. Inputs that are frozen outputs (the test-run labels, the GPU-stage G2 ranks) are always read from
`results/` (`frozen`).
"""
from __future__ import annotations

import os
from pathlib import Path


import shutil

RESULTS = "results"
TEST_RUN = "test_preregistered"
# src/eval/test_run.py::evaluate writes all its files into one folder. The files of the single pre-registered run
# were then sorted, unchanged, into those the report uses and the pre-registered outputs it does not discuss;
# scripts/reproduction/reproduce_test.py sorts its re-run the same way.
TEST_LAYOUT = {
    "used_in_report": ["metrics_test.csv", "comparisons_test.csv", "h6_test.csv", "h6_difference_test.csv",
                       "predictions_core_test.parquet"],
    "not_in_report": ["h2_tan_test.csv", "ladder_fit_core_test.csv", "ladder_fit_multi_test.csv",
                      "predictions_multi_test.parquet", "figures"],
}


def results_dir(root, sub: str = "") -> Path:
    """Folder to write into: $RESULTS_DIR (or results/) / sub, created if needed."""
    root = Path(root)
    d = Path(os.environ.get("RESULTS_DIR") or root / RESULTS)
    if not d.is_absolute():
        d = root / d
    d = d / sub if sub else d
    d.mkdir(parents=True, exist_ok=True)
    return d


def frozen(root, *parts: str) -> Path:
    """A committed result file (never redirected by RESULTS_DIR)."""
    return Path(root).joinpath(RESULTS, *parts)


def split_test_run(d) -> None:
    """Sort the files that `evaluate` wrote into `d` into the sub-folders of TEST_LAYOUT."""
    d = Path(d)
    for sub, names in TEST_LAYOUT.items():
        (d / sub).mkdir(exist_ok=True)
        for n in names:
            src, dst = d / n, d / sub / n
            if src.exists():
                if dst.is_dir():
                    shutil.rmtree(dst)
                src.replace(dst)
