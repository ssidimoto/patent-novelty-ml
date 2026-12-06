"""Leakage checks on the REAL contract files. Skipped when the files are not built yet.

Feature files of P2/P3 (data/processed/features_*.parquet) are checked automatically as soon as they appear.
These tests never open data/locked/.
"""
from pathlib import Path

import pandas as pd
import pytest

from src.data.schema import SLICE_REQUIRED, LABELS_REQUIRED, OUTCOME_PREFIXES
from src.eval.leakage import (check_family_split, check_label_lock, check_no_outcome_columns, check_as_of,
                              check_feature_keys, eval_only_columns)

ROOT = Path(__file__).resolve().parents[1]
P, E = ROOT / "data" / "processed", ROOT / "data" / "eval_only"
need = pytest.mark.skipif(not (P / "slice.parquet").exists() or not (P / "labels.parquet").exists(),
                          reason="contract files not built")


@pytest.fixture(scope="module")
def sl():
    return pd.read_parquet(P / "slice.parquet", columns=None)


@pytest.fixture(scope="module")
def lab():
    return pd.read_parquet(P / "labels.parquet")


@need
def test_slice_contract(sl):
    assert set(SLICE_REQUIRED) <= set(sl.columns)
    assert sl.app_id.is_unique and sl.app_id.str.fullmatch(r"\d{8}").all()
    assert set(sl.split) == {"train", "val", "test"}
    assert not [c for c in sl.columns if c.startswith(OUTCOME_PREFIXES)]


@need
def test_no_family_in_two_splits(sl):
    check_family_split(sl)


@need
def test_split_dates(sl):
    assert sl[sl.split == "train"].filing_date.max() < pd.Timestamp("2012-04-01")
    v = sl[sl.split == "val"].filing_date
    assert v.min() >= pd.Timestamp("2012-04-01") and v.max() < pd.Timestamp("2012-07-01")
    assert sl[sl.split == "test"].filing_date.min() >= pd.Timestamp("2012-07-01")


@need
def test_labels_contract_and_lock(sl, lab):
    assert set(LABELS_REQUIRED) <= set(lab.columns)
    assert lab.app_id.is_unique
    check_label_lock(lab, sl)
    assert set(lab.y_core) <= {"102", "103only", "noart"}


@need
def test_eval_only_has_no_test_rows(sl):
    from src.eval.leakage import check_eval_only_lock
    check_eval_only_lock(E, sl)          # every eval_only/*.parquet with an app_id column


@need
def test_dev_files_are_a_train_subset(sl):
    if (P / "slice_dev.parquet").exists():
        dev = pd.read_parquet(P / "slice_dev.parquet")
        assert list(dev.columns) == list(sl.columns)
        assert set(dev.split) == {"train"}


FEATURE_FILES = sorted(P.glob("features_*.parquet"))


@need
@pytest.mark.parametrize("path", FEATURE_FILES, ids=[p.name for p in FEATURE_FILES])
def test_feature_file(path, sl, lab):
    f = pd.read_parquet(path)
    check_feature_keys(f, sl)
    check_no_outcome_columns(f, eval_only_columns(E), set(lab.columns))
    corpus = pd.read_parquet(P / "corpus.parquet") if (P / "corpus.parquet").exists() else None
    check_as_of(f, sl, corpus)
