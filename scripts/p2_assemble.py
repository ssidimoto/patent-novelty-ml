"""Assemble data/processed/features_classic.parquet (P2 contract, TEAM_WORKPLAN §2.3) from the parts:
parts/classic_r1r2.parquet (R1, R2), parts/classic_r3.parquet (R3), parts/examiner_n5.parquet (N5).
Runs the leakage checks on the result.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from src.eval.leakage import check_as_of, check_feature_keys, check_no_outcome_columns, eval_only_columns  # noqa: E402

PARTS = ["classic_r1r2.parquet", "classic_r3.parquet", "examiner_n5.parquet"]


def main():
    P = ROOT / "data/processed"
    sl = pd.read_parquet(P / "slice.parquet", columns=["app_id", "filing_date", "first_ctnf_date", "split"])
    d = sl[["app_id"]]
    for f in PARTS:
        if (P / "parts" / f).exists():
            d = d.merge(pd.read_parquet(P / "parts" / f), on="app_id", how="left")
        else:
            print("missing part:", f)
    lab = pd.read_parquet(P / "labels.parquet")
    check_feature_keys(d, sl)
    check_no_outcome_columns(d, eval_only_columns(ROOT / "data/eval_only"), set(lab.columns))
    print("as_of:", check_as_of(d, sl))
    d.to_parquet(P / "features_classic.parquet", index=False)
    s = d.merge(sl[["app_id", "split"]], on="app_id")
    num = [c for c in d.columns if c != "app_id" and pd.api.types.is_numeric_dtype(d[c])]
    print(s.groupby("split")[num].apply(lambda g: g.isna().mean()).round(3).T.to_string())


if __name__ == "__main__":
    main()
