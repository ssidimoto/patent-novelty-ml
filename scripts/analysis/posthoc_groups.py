"""POST HOC group comparisons relative to M0 (declared on 2026-12-16 in commit 3b71e32, before running).

Each group of measures is added to the baseline M0 alone (not cumulatively) and compared with M0, on the core target,
with the ladder's procedure (src.models.ladder.run_ladder). One run per split:
  val : fit on train, score validation;
  test: fit on train + val, score test. Test labels come from results/test_preregistered/used_in_report/predictions_core_test.parquet (the
        saved output of the single pre-registered test run); data/locked/ is NOT read.

  .venv/bin/python scripts/analysis/posthoc_groups.py --split val|test [--n-boot 2000]
Writes posthoc_groups/{metrics,comparisons}_<split>.csv into results/ (or $RESULTS_DIR). Refuses to overwrite an
existing test result.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

import src.models.ladder as ladder  # noqa: E402
from src.models.frame import load_frame  # noqa: E402
from src.paths import TEST_RUN, frozen, results_dir  # noqa: E402

GROUP_RUNGS = {
    "M0": ["R0"],
    "M0+classic": ["R0", "R1", "R2", "R3", "R4"],
    "M0+R5": ["R0", "R5"],
    "M0+N1": ["R0", "N1", "N2"],
    "M0+R5+N1": ["R0", "R5", "N1", "N2"],
    "M0+N4": ["R0", "N4"],
    "M0+N5": ["R0", "N5"],
    "M0+N4+N5": ["R0", "N4", "N5"],
}
COMPARISONS = [(r, "M0") for r in GROUP_RUNGS if r != "M0"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True, choices=["val", "test"])
    ap.add_argument("--n-boot", type=int, default=2000)
    a = ap.parse_args()
    out = results_dir(ROOT, "posthoc_groups")
    out.mkdir(parents=True, exist_ok=True)
    is_frozen = out.resolve() == frozen(ROOT, "posthoc_groups").resolve()
    if a.split == "test" and is_frozen and (out / "comparisons_test.csv").exists():
        sys.exit("REFUSED: the post hoc test run was already done (results/posthoc_groups/comparisons_test.csv). "
                 "To re-run it for checking, set RESULTS_DIR (e.g. RESULTS_DIR=reproduction/results).")
    df = load_frame(ROOT)
    if a.split == "val":
        df = df[df.split.isin(["train", "val"])].reset_index(drop=True)
        train, ev = (df.split == "train").to_numpy(), (df.split == "val").to_numpy()
    else:
        pr = pd.read_parquet(frozen(ROOT, TEST_RUN, "used_in_report", "predictions_core_test.parquet"),
                             columns=["app_id", "y"])
        lab = pr.set_index("app_id")["y"].map({1: "102", 0: "103only"})
        is_test = df.split == "test"
        assert df.loc[is_test, "y_core"].isna().all(), "test labels must not be in the frame before this step"
        df.loc[is_test, "y_core"] = df.loc[is_test, "app_id"].map(lab)
        train, ev = df.split.isin(["train", "val"]).to_numpy(), is_test.to_numpy()
    ladder.RUNGS = GROUP_RUNGS                      # this script's rungs only; nothing is written back
    ladder.PRIMARY, ladder.SECONDARY = COMPARISONS, []
    res = ladder.run_ladder(df, train, ev, target="core", rungs=list(GROUP_RUNGS), n_boot=a.n_boot, with_text=False)
    cols = ["rung", "n", "base_rate", "auroc", "auroc_ci_low", "auroc_ci_high", "auprc", "auprc_lift", "log_loss",
            "brier", "C", "features"]
    res["metrics"][cols].to_csv(out / f"metrics_{a.split}.csv", index=False)
    res["comparisons"].to_csv(out / f"comparisons_{a.split}.csv", index=False)
    print(res["metrics"][["rung", "n", "auroc", "auroc_ci_low", "auroc_ci_high"]].round(4).to_string(index=False))
    print(res["comparisons"][["comparison", "delta", "ci_low", "ci_high", "p_value"]].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
