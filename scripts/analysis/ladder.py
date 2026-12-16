"""Model ladder on VALIDATION (train -> val). Uses every feature file present in data/processed/.

Writes ladder_val_<target>_<model>.csv, comparisons_val_<target>_<model>.csv (+ _by_subclass) and
figures/{reliability,ladder}_val_<target>_<model>.png into results/robustness/ (or $RESULTS_DIR/robustness/). Never reads data/locked/.
Usage: .venv/bin/python scripts/analysis/ladder.py [--target core|multi] [--model lr|lgbm] [--no-text] [--n-boot 2000]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.eval.metrics import plot_ladder, plot_reliability  # noqa: E402
from src.models.frame import load_frame  # noqa: E402
from src.models.ladder import available_rungs, results_by_subset, run_ladder  # noqa: E402
from src.paths import results_dir  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default="core", choices=["core", "multi", "faom_art"])
    ap.add_argument("--model", default="lr", choices=["lr", "lgbm"])
    ap.add_argument("--no-text", action="store_true")
    ap.add_argument("--n-boot", type=int, default=2000)
    a = ap.parse_args()
    df = load_frame(ROOT)
    print("rungs available:", available_rungs(df), flush=True)
    res = run_ladder(df, df.split == "train", df.split == "val", target=a.target, model=a.model,
                     with_text=not a.no_text, n_boot=a.n_boot)
    tag = f"{a.target}_{a.model}"
    rep = results_dir(ROOT, "robustness")
    (rep / "figures").mkdir(parents=True, exist_ok=True)
    res["metrics"].round(4).to_csv(rep / f"ladder_val_{tag}.csv", index=False)
    res["comparisons"].round(4).to_csv(rep / f"comparisons_val_{tag}.csv", index=False)
    m_sub, c_sub = results_by_subset(res, df["ipc_main"].to_numpy()[res["eval_index"]], n_boot=a.n_boot)
    m_sub.round(4).to_csv(rep / f"ladder_val_{tag}_by_subclass.csv", index=False)
    c_sub.round(4).to_csv(rep / f"comparisons_val_{tag}_by_subclass.csv", index=False)
    print("fixed-effect levels unseen or infrequent in training (share of val rows):",
          {k: round(v, 3) for k, v in res["fe_coverage"].items()})
    keep = res["eval_keep"]
    plot_reliability({r: (res["y_eval"], p[keep]) for r, p in res["predictions"].items()},
                     rep / "figures" / f"reliability_val_{tag}.png", title=f"Reliability, validation ({tag})")
    plot_ladder(res["metrics"], rep / "figures" / f"ladder_val_{tag}.png", title=f"Model ladder, validation ({tag})")
    cols = ["rung", "n", "base_rate", "auroc", "auroc_ci_low", "auroc_ci_high", "auprc", "auprc_lift", "log_loss", "brier", "C"]
    print(res["metrics"][cols].round(3).to_string(index=False))
    if len(res["comparisons"]):
        print(res["comparisons"][["comparison", "primary", "delta", "ci_low", "ci_high", "p_value"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
