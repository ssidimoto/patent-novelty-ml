"""THE test-set run. Run once, with the whole team, after PREREGISTRATION.md says "Status: FROZEN".
It ran on 2026-12-15; the frozen plan is in commit d5f6bd2 (the file was removed from the repository afterwards).

  .venv/bin/python scripts/analysis/run_test.py --confirm I-HAVE-PREREGISTERED-AND-RUN-THE-TEST-SET-ONCE

It is the only reader of data/locked/. It refuses to run twice. Results: results/test_preregistered/ (sorted
afterwards into used_in_report/ and not_in_report/, see src/paths.py).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.eval.test_run import TestRunRefused, run_test_once  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--confirm", default="")
    ap.add_argument("--n-boot", type=int, default=2000)
    a = ap.parse_args()
    try:
        out = run_test_once(ROOT, a.confirm, n_boot=a.n_boot)
    except TestRunRefused as e:
        sys.exit(f"REFUSED: {e}")
    print(f"test run written to {out}")


if __name__ == "__main__":
    main()
