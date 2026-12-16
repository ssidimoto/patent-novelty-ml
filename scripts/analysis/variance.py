"""Examiner / art-unit variance shares for claim-1 outcomes at the first CTNF (train + val only).
Writes variance_shares_trainval.csv into results/robustness/ (or $RESULTS_DIR/robustness/)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from src.analysis.variance import variance_shares  # noqa: E402
from src.models.frame import load_frame  # noqa: E402
from src.paths import results_dir  # noqa: E402


def main():
    df = load_frame(ROOT, feature_files=())
    df = df[df.split.isin(["train", "val"]) & df.y_core.notna()]
    # H2 convention: claim 1 not named in any rejection row = not examined -> missing, not 0
    df = df[~((df.y_core == "noart") & ~df.c1_listed.astype(bool))].copy()
    df["y103only"] = (df.y_core == "103only").astype(int)
    rows = []
    for sub, d in [("pooled", df), ("A61B", df[df.ipc_main == "A61B"]), ("H04W", df[df.ipc_main == "H04W"])]:
        for y in ("y102", "y103", "y103only"):
            r = variance_shares(d, y, min_apps=20)
            rows.append({"subset": sub, **r})
            print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in rows[-1].items()}, flush=True)
    pd.DataFrame(rows).round(4).to_csv(results_dir(ROOT, "robustness") / "variance_shares_trainval.csv", index=False)


if __name__ == "__main__":
    main()
