"""Dress rehearsal of the test run on VALIDATION: the same `evaluate` as src/eval/test_run.py, fit on train and
scored on val, written to --out (default results/validation_rehearsal/, or
$RESULTS_DIR/validation_rehearsal/). Never reads
data/locked/.

  .venv/bin/python scripts/analysis/rehearse_test_run.py [--out DIR] [--n-boot 2000]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.eval.test_run import evaluate  # noqa: E402
from src.models.frame import load_frame  # noqa: E402
from src.paths import results_dir  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(results_dir(ROOT, "validation_rehearsal")))
    ap.add_argument("--n-boot", type=int, default=2000)
    a = ap.parse_args()
    t0 = time.time()
    df = load_frame(ROOT)
    df = df[df.split.isin(["train", "val"])].reset_index(drop=True)
    info = evaluate(df, df.split == "train", df.split == "val", Path(a.out), "val", n_boot=a.n_boot, root=ROOT)
    info["seconds"] = round(time.time() - t0)
    (Path(a.out) / "run_info.json").write_text(json.dumps(info, indent=2, default=str))
    print(json.dumps(info, indent=2, default=str))


if __name__ == "__main__":
    main()
