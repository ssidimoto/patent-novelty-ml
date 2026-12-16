"""Compare a re-run of the analyses (default reproduction/reports/) with the committed results (reports/).

  python scripts/check_reproduction.py [--reproduced reproduction/reports] [--quick] [--atol 5e-4] [--only PREFIX ...]

Every committed result file that the replication package can regenerate is compared with its re-run: rows are
matched on the text columns (model, comparison, subset, ...), numbers must agree within --atol. With --quick (a
re-run with fewer bootstrap draws) the bootstrap columns (confidence intervals, p-values, draw counts) are skipped
and only point estimates are compared. Files of the test-set reproduction are checked when
<reproduced>/test_run/ exists. --only restricts the check to files whose path starts with one of the prefixes. Also checked: no error recorded in the re-runs' run_info.json, and the SHA-256 of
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

ROOT = Path(__file__).resolve().parents[1]

# committed file -> the make target / script that regenerates it
VAL_FILES = {
    "rehearsal_val/metrics_val.csv": "scripts/rehearse_test_run.py",
    "rehearsal_val/comparisons_val.csv": "scripts/rehearse_test_run.py",
    "rehearsal_val/ladder_fit_core_val.csv": "scripts/rehearse_test_run.py",
    "rehearsal_val/ladder_fit_multi_val.csv": "scripts/rehearse_test_run.py",
    "rehearsal_val/h6_val.csv": "scripts/rehearse_test_run.py",
    "rehearsal_val/h6_difference_val.csv": "scripts/rehearse_test_run.py",
    "rehearsal_val/h2_tan_val.csv": "scripts/rehearse_test_run.py",
    "rehearsal_val/predictions_core_val.parquet": "scripts/rehearse_test_run.py",
    "rehearsal_val/predictions_multi_val.parquet": "scripts/rehearse_test_run.py",
    "posthoc_groups/metrics_val.csv": "scripts/posthoc_groups.py --split val",
    "posthoc_groups/comparisons_val.csv": "scripts/posthoc_groups.py --split val",
    "posthoc_groups/metrics_test.csv": "scripts/posthoc_groups.py --split test",
    "posthoc_groups/comparisons_test.csv": "scripts/posthoc_groups.py --split test",
    "ladder_val_core_lgbm.csv": "scripts/run_ladder.py --model lgbm --no-text",
    "comparisons_val_core_lgbm.csv": "scripts/run_ladder.py --model lgbm --no-text",
    "robustness_val.csv": "scripts/run_robustness.py",
    "robustness_comparisons_val.csv": "scripts/run_robustness.py",
    "variance_shares_trainval.csv": "scripts/run_variance.py",
    "hypotheses_h1_core_train.csv": "scripts/p23_hypotheses.py",
    "hypotheses_h1_multi_train.csv": "scripts/p23_hypotheses.py",
    "hypotheses_h5_recall.csv": "scripts/p23_hypotheses.py",
    "hypotheses_prediction_deltas_val.csv": "scripts/p23_hypotheses.py",
    "g3_gate_train.csv": "scripts/p3_g3_r6b.py",
    "g2_gate_subsets.csv": "scripts/g2_subsets.py",
}
TEST_FILES = {f"test_run/{f}": "scripts/reproduce_test.py" for f in [
    "metrics_test.csv", "comparisons_test.csv", "ladder_fit_core_test.csv", "ladder_fit_multi_test.csv",
    "h6_test.csv", "h6_difference_test.csv", "h2_tan_test.csv",
    "predictions_core_test.parquet", "predictions_multi_test.parquet"]}
NOT_REPRODUCIBLE = {
    "label_yield.csv": "needs the raw HUPD / Lu et al. / PatEx files (scripts/build_p1.py)",
    "phase0_criteria.csv": "needs the raw files (scripts/build_p1_reports.py)",
    "neighbourhood_summary.csv": "needs the raw files (scripts/build_p1_reports.py)",
    "audit_claude.csv": "label audit read from the USPTO file wrappers (docs/audit_protocol.md)",
    "r6b_val.csv": "needs the PaECTER claim-1 embeddings from the GPU stage (scripts/p3_g3_r6b.py)",
    "g2_ranks_train.parquet": "GPU stage output (scripts/p3_n1.py); input of g2_gate_subsets.csv",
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
    ap.add_argument("--reproduced", default=str(ROOT / "reproduction" / "reports"))
    ap.add_argument("--committed", default=str(ROOT / "reports"))
    ap.add_argument("--quick", action="store_true", help="skip bootstrap columns (re-run with fewer draws)")
    ap.add_argument("--atol", type=float, default=5e-4)
    ap.add_argument("--only", nargs="+", default=None, metavar="PREFIX", help="check only these files, e.g. posthoc_groups/")
    a = ap.parse_args()
    rep, com = Path(a.reproduced), Path(a.committed)
    files = dict(VAL_FILES)
    if (rep / "test_run").exists():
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
    for d in ("rehearsal_val", "test_run"):
        p = rep / d / "run_info.json"
        if p.exists():
            err = json.loads(p.read_text()).get("errors", {})
            rows.append(("PASS" if not err else "FAIL", f"{d}/run_info.json", f"errors: {sorted(err) or 'none'}"))
            fails += bool(err)
    sha = hashlib.sha256((ROOT / "PREREGISTRATION.md").read_bytes()).hexdigest()
    frozen = json.loads((com / "test_run" / "run_info.json").read_text())["preregistration_sha256"]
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
