"""The modelling table: slice + labels + whatever feature files exist, one row per application.

This module never reads data/locked: the test labels are read by src/eval/test_run.py only, which passes
them in as `extra_labels`.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

FEATURE_FILES = ("features_classic.parquet", "features_text.parquet")


def load_frame(root, extra_labels: pd.DataFrame | None = None, feature_files=FEATURE_FILES) -> pd.DataFrame:
    root = Path(root)
    p = root / "data" / "processed"
    sl = pd.read_parquet(p / "slice.parquet")
    lab = pd.read_parquet(p / "labels.parquet")
    if extra_labels is not None:
        lab = pd.concat([lab, extra_labels], ignore_index=True)
    df = sl.merge(lab.drop(columns=["split"], errors="ignore"), on="app_id", how="left")
    for name in feature_files:
        f = p / name
        if f.exists():
            feats = pd.read_parquet(f)
            clash = (set(feats.columns) & set(df.columns)) - {"app_id"}
            if clash:
                raise ValueError(f"{name}: columns already in the frame: {sorted(clash)}")
            df = df.merge(feats, on="app_id", how="left")
    return df
