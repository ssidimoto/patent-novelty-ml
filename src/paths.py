"""Where the analysis scripts write their result files.

`reports/` holds the committed results that the report cites. Set the environment variable REPORTS_DIR to write a
re-run somewhere else (the Makefile uses `reproduction/reports`), so that a reproduction never overwrites the
committed results; `scripts/check_reproduction.py` then compares the two folders.
Inputs that are frozen outputs (e.g. the test-run predictions, the GPU-stage G2 ranks) are always read from
`reports/`.
"""
from __future__ import annotations

import os
from pathlib import Path


def reports_dir(root) -> Path:
    root = Path(root)
    d = Path(os.environ.get("REPORTS_DIR") or root / "reports")
    if not d.is_absolute():
        d = root / d
    d.mkdir(parents=True, exist_ok=True)
    return d
