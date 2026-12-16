"""Compare a re-run of the analyses (default reproduction/results/) with the committed results (results/).

  python scripts/reproduction/check_reproduction.py [--reproduced reproduction/results] [--quick] [--atol 5e-4] [--only PREFIX ...]

Every committed result file that the replication package can regenerate is compared with its re-run: rows are
matched on the text columns (model, comparison, subset, ...), numbers must agree within --atol. With --quick (a
re-run with fewer bootstrap draws) the bootstrap columns (confidence intervals, p-values, draw counts) are skipped
and only point estimates are compared. Files of the test-set reproduction are checked when
<reproduced>/test_preregistered/ exists. --only restricts the check to files whose path starts with one of the prefixes. Also checked: no error recorded in the re-runs' run_info.json, and the SHA-256 of
PREREGISTRATION.md equals the one recorded by the pre-registered test run.
Exit code 1 if anything fails.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.paths import TEST_LAYOUT, TEST_RUN  # noqa: E402

# committed file (in results/) -> the script that regenerates it
R = "scripts/analysis/"
VAL_FILES = {
    **{f"validation_rehearsal/{f}_val.csv": R + "rehearse_test_run.py" for f in ("metrics", "comparisons", "h6", "h6_difference")},
    **{f"posthoc_groups/{f}_{s}.csv": R + f"posthoc_groups.py --split {s}" for s in ("val", "test")
       for f in ("metrics", "comparisons")},
    "robustness/comparisons_val_core_lgbm.csv": R + "ladder.py --model lgbm --no-text",
    "robustness/robustness_val.csv": R + "robustness.py",
    "robustness/robustness_comparisons_val.csv": R + "robustness.py",
    "robustness/variance_shares_trainval.csv": R + "variance.py",
    **{f"hypotheses/hypotheses_{f}.csv": R + "hypotheses.py"
       for f in ("h1_core_train", "h1_multi_train", "h5_recall", "prediction_deltas_val")},
    "gates/g3_gate_train.csv": R + "g3_r6b.py",
    "gates/g2_gate_subsets.csv": R + "g2_subsets.py",
}
TEST_FILES = {f"{TEST_RUN}/{sub}/{f}": "scripts/reproduction/reproduce_test.py"
              for sub, names in TEST_LAYOUT.items() for f in names if f != "figures"}
NOT_REPRODUCIBLE = {
    "data_checks/label_yield.csv": "needs the raw HUPD / Lu et al. / PatEx files (scripts/build_data/build_slice_labels.py)",
    "data_checks/phase0_criteria.csv": "needs the raw files (scripts/build_data/build_data_checks.py)",
    "data_checks/audit_claude.csv": "label audit: office actions read in the USPTO file wrappers (DECISIONS.md)",
    "robustness/r6b_val.csv": "needs the PaECTER claim-1 embeddings from the GPU stage (scripts/analysis/g3_r6b.py)",
    "gates/g2_ranks_train.parquet": "GPU stage output (scripts/gpu/n1_coverage.py); input of gates/g2_gate_subsets.csv",
}
BOOT_COL = re.compile(r"(ci_low|ci_high|p_value|n_boot_used|n_skipped)$")
IGNORE_COL = {"examiner_key"}          # pseudonymised in the replication package


def _read(p: Path) -> pd.DataFrame:
    return pd.read_parquet(p) if p.suffix == ".parquet" else pd.read_csv(p)


def compare(a: pd.DataFrame, b: pd.DataFrame, quick: bool, atol: float) -> tuple[bool, str]:
    """a = committed, b = re-run."""
    a, b = a.drop(columns=[c for c in IGNORE_COL if c in a]), b.drop(columns=[c for c in IGNORE_COL if c in b])
    if set(a.columns) != set(b.columns):
        return False, f"columns differ: {sorted(set(a.columns) ^ set(b.columns))}"
    if len(a) != len(b):
        return False, f"{len(a)} rows committed, {len(b)} re-run"
    num = [c for c in a.columns if pd.api.types.is_numeric_dtype(a[c]) and not pd.api.types.is_bool_dtype(a[c])]
    keys = [c for c in a.columns if c not in num]
    for d in (a, b):
        d["_k"] = d.groupby(keys, dropna=False).cumcount() if keys else np.arange(len(d))
    a = a.sort_values(keys + ["_k"]).reset_index(drop=True) if keys else a
    b = b.sort_values(keys + ["_k"]).reset_index(drop=True) if keys else b
    for c in keys:
        if not a[c].astype(str).equals(b[c].astype(str)):
            return False, f"text column {c!r} differs"
    cols = [c for c in num if not (quick and BOOT_COL.search(c))]
    worst, where = 0.0, ""
    for c in cols:
        x, y = pd.to_numeric(a[c], errors="coerce").to_numpy(float), pd.to_numeric(b[c], errors="coerce").to_numpy(float)
        if not np.array_equal(np.isnan(x), np.isnan(y)):
            return False, f"missing values differ in {c!r}"
        d = np.nanmax(np.abs(x - y)) if np.isfinite(x).any() else 0.0
        if d > worst:
            worst, where = float(d), c
    ok = worst <= atol
    return ok, f"{len(cols)} numeric columns, max |diff| {worst:.2g}" + (f" ({where})" if worst > 0 else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reproduced", default=str(ROOT / "reproduction" / "results"))
    ap.add_argument("--committed", default=str(ROOT / "results"))
    ap.add_argument("--quick", action="store_true", help="skip bootstrap columns (re-run with fewer draws)")
    ap.add_argument("--atol", type=float, default=5e-4)
    ap.add_argument("--only", nargs="+", default=None, metavar="PREFIX", help="check only these files, e.g. posthoc_groups/")
    a = ap.parse_args()
    rep, com = Path(a.reproduced), Path(a.committed)
    files = dict(VAL_FILES)
    if (rep / TEST_RUN).exists():
        files.update(TEST_FILES)
    if a.only:
        files = {f: how for f, how in files.items() if f.startswith(tuple(a.only))}
    fails, rows = 0, []
    for f, how in files.items():
        if not (rep / f).exists():
            rows.append(("MISSING", f, f"not re-run ({how})")); fails += 1
            continue
        ok, msg = compare(_read(com / f), _read(rep / f), a.quick, a.atol)
        rows.append(("PASS" if ok else "FAIL", f, msg)); fails += not ok
    for d in ("validation_rehearsal", TEST_RUN):
        p = rep / d / "run_info.json"
        if p.exists():
            err = json.loads(p.read_text()).get("errors", {})
            rows.append(("PASS" if not err else "FAIL", f"{d}/run_info.json", f"errors: {sorted(err) or 'none'}"))
            fails += bool(err)
    sha = hashlib.sha256((ROOT / "PREREGISTRATION.md").read_bytes()).hexdigest()
    frozen = json.loads((com / TEST_RUN / "run_info.json").read_text())["preregistration_sha256"]
    rows.append(("PASS" if sha == frozen else "FAIL", "PREREGISTRATION.md",
                 "SHA-256 equals the one recorded by the test run" if sha == frozen else "changed since the test run"))
    fails += sha != frozen
    w = max(len(r[1]) for r in rows)
    print(f"Committed: {com}\nRe-run:    {rep}\nMode:      {'quick (point estimates)' if a.quick else 'full'}, "
          f"atol {a.atol}\n")
    for s, f, msg in rows:
        print(f"{s:8s}{f:{w}s}  {msg}")
    print("\nNot regenerated from the replication package (inputs not shipped):")
    for f, why in NOT_REPRODUCIBLE.items():
        print(f"  {f:{w - 2}s}  {why}")
    print(f"\n{'ALL CHECKS PASSED' if not fails else f'{fails} CHECK(S) FAILED'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
