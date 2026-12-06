"""Temporal split by filing date, grouped by priority family (PLAN §5.1).

train: 2011-01 .. 2012-03 | val: 2012-04 .. 2012-06 | test: 2012-07 .. 2012-12.
A family whose members fall in different periods is assigned to the split of its earliest-filed
member; members filed in a later period are flagged `family_conflict` and dropped from the slice
(moving them earlier would put later-filed text into training).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TRAIN_END = "2012-04-01"   # first day of validation
VAL_END = "2012-07-01"     # first day of test
SPLITS = ("train", "val", "test")


def temporal_split(filing_date: pd.Series) -> pd.Series:
    d = pd.to_datetime(filing_date)
    out = np.where(d < pd.Timestamp(TRAIN_END), "train", np.where(d < pd.Timestamp(VAL_END), "val", "test"))
    return pd.Series(out, index=filing_date.index)


def family_split(df: pd.DataFrame) -> pd.DataFrame:
    """df: app_id, filing_date, family_id -> adds own_split, split, family_conflict."""
    out = df.copy()
    out["own_split"] = temporal_split(out["filing_date"])
    first = out.groupby("family_id")["filing_date"].transform("min")
    out["split"] = temporal_split(first)
    out["family_conflict"] = out["own_split"] != out["split"]
    return out
