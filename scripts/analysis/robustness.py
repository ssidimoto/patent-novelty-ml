"""Robustness table on train + val: the same rungs under
  temporal split (reference) | random family-grouped split | dropping flagged office actions |
  application-level labels | per subclass (A61B, H04W).
Writes robustness_val.csv and robustness_comparisons_val.csv into results/robustness/ (or $RESULTS_DIR/robustness/). Never reads data/locked/.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from src.models.frame import load_frame  # noqa: E402
from src.models.ladder import run_ladder  # noqa: E402
from src.models.robustness import app_level_core, drop_flagged, random_family_split  # noqa: E402
from src.paths import results_dir  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--no-text", action="store_true")
    a = ap.parse_args()
    base = load_frame(ROOT)
    base = base[base.split.isin(["train", "val"])].reset_index(drop=True)
    variants = {
        "temporal split (reference)": base,
        "no fixed effects (claim scope only in M0)": base,
        "art unit x half-year interaction fixed effects": base,
        "random family-grouped split": random_family_split(base, val_frac=0.2, seed=0),
        "drop flagged office actions": drop_flagged(base),
        "application-level labels": app_level_core(base),
        "A61B only": base[base.ipc_main == "A61B"],
        "H04W only": base[base.ipc_main == "H04W"],
    }
    rows, comps = [], []
    for name, d in variants.items():
        d = d.reset_index(drop=True)
        fe = False if name.startswith("no fixed effects") else ("interaction" if "interaction" in name else True)
        res = run_ladder(d, d.split == "train", d.split == "val", with_text=not a.no_text, n_boot=a.n_boot,
                         fixed_effects=fe)
        comps.append(res["comparisons"].assign(variant=name))
        m = res["metrics"].assign(variant=name)
        rows.append(m)
        print(m[["variant", "rung", "n", "base_rate", "auroc", "auroc_ci_low", "auroc_ci_high"]].round(3).to_string(index=False), flush=True)
    out = pd.concat(rows, ignore_index=True)
    cols = ["variant", "rung", "n", "base_rate", "auroc", "auroc_ci_low", "auroc_ci_high", "auprc", "auprc_lift", "log_loss", "brier"]
    out[cols].round(4).to_csv(results_dir(ROOT, "robustness") / "robustness_val.csv", index=False)
    pd.concat(comps, ignore_index=True).round(4).to_csv(results_dir(ROOT, "robustness") / "robustness_comparisons_val.csv", index=False)


if __name__ == "__main__":
    main()
