"""Robustness variants (PLAN §5.1). All of them stay inside train + val: test rows are never touched."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit


def random_family_split(df: pd.DataFrame, val_frac: float = 0.2, seed: int = 0) -> pd.DataFrame:
    """Random split of the train+val pool, grouped by priority family (instead of the temporal split)."""
    d = df[df["split"].isin(["train", "val"])].copy()
    gss = GroupShuffleSplit(n_splits=1, test_size=val_frac, random_state=seed)
    tr, va = next(gss.split(d, groups=d["family_id"]))
    split = np.empty(len(d), dtype=object)
    split[tr], split[va] = "train", "val"
    d["split"] = split
    return d


def drop_flagged(df: pd.DataFrame) -> pd.DataFrame:
    """Drop applications whose first CTNF carries a Lu et al. extraction-quality flag."""
    return df[df["oa_flag_any"].fillna(0).astype(int) == 0].copy()


def app_level_core(df: pd.DataFrame) -> pd.DataFrame:
    """Application-level analogue of y_core from the first CTNF's office-action flags (any claim)."""
    d = df.copy()
    a102 = pd.to_numeric(d["y102_app"], errors="coerce").astype(float).to_numpy()
    a103 = pd.to_numeric(d["y103_app"], errors="coerce").astype(float).to_numpy()
    y = np.where(a102 == 1, "102", np.where(a103 == 1, "103only", "noart")).astype(object)
    y[np.isnan(a102) | np.isnan(a103) | d["y_core"].isna().to_numpy()] = None   # unlabelled rows stay unlabelled
    d["y_core"] = y
    return d
