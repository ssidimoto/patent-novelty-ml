"""Leakage checks on the REAL contract files. Skipped when the files are not built yet.

Feature files of P2/P3 (data/processed/features_*.parquet) are checked automatically as soon as they appear.
These tests never open data/locked/.
"""
from pathlib import Path

import pandas as pd
import pytest

from src.data.schema import SLICE_REQUIRED, SLICE_NOT_IN_REPLICATION, LABELS_REQUIRED, OUTCOME_PREFIXES
from src.eval.leakage import (check_family_split, check_label_lock, check_no_outcome_columns, check_as_of,
                              check_feature_keys, eval_only_columns)

ROOT = Path(__file__).resolve().parents[1]
P, E = ROOT / "data" / "processed", ROOT / "data" / "eval_only"
# the slim replication package (scripts/reproduction/make_replication_data.py, extracted by `make data`) instead of the full build
REPLICATION = (ROOT / "data" / "MANIFEST.sha256").exists()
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
    required = set(SLICE_REQUIRED) - (set(SLICE_NOT_IN_REPLICATION) if REPLICATION else set())
    assert required <= set(sl.columns)
    assert sl.app_id.is_unique and sl.app_id.str.fullmatch(r"\d{8}").all()
    assert set(sl.split) == {"train", "val", "test"}
    assert not [c for c in sl.columns if c.startswith(OUTCOME_PREFIXES)]


@need
@pytest.mark.skipif(not REPLICATION, reason="full build: no replication package")
def test_replication_package(sl):
    """Names are pseudonymised, and the shipped test labels cover test applications only."""
    assert not set(SLICE_NOT_IN_REPLICATION) & set(sl.columns)
    assert sl.examiner_key.dropna().str.fullmatch(r"E\d{4,}").all()
    t = pd.read_parquet(ROOT / "data" / "test_labels" / "labels_test.parquet", columns=["app_id"])
    assert set(t.app_id) <= set(sl.loc[sl.split == "test", "app_id"])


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
    assert set(lab.y_core.dropna()) <= {"102", "103only", "noart"}
    assert set(lab.y_faom3.dropna()) <= {"102", "103only", "none"}
    # rows without a core label are first actions with no CTNF in Lu (allowance / Quayle): they carry y_faom3
    assert (lab.y_core.notna() | lab.y_faom3.notna()).all()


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


@need
@pytest.mark.parametrize("target", ["core", "multi", pytest.param("faom_art", marks=pytest.mark.xfail(
    strict=True, reason="docs/DECISIONS.md, 2026-12-15: N4/N5 are dated by the first CTNF, so they are missing for "
    "first-action allowances; faom_art is not used (G1 = NO-GO) and is not in the test run"))])
def test_no_feature_is_missing_because_of_the_label(target):
    """Review finding: for faom_art, Lu-based fixed effects were 'NA' exactly for the first-action allowances
    (all y = 0). Every M0 / M6 design column and every fixed effect must be missing at the same rate in both
    classes (train + val; P2/P3 feature files included once they exist)."""
    from src.eval.leakage import missingness_by_class
    from src.models.frame import load_frame
    from src.models.ladder import FE, add_fixed_effects, available_rungs, design_columns, make_target
    df = load_frame(ROOT)
    y, keep = make_target(df, target)
    d = add_fixed_effects(df, target)
    cols = set(FE)
    for rung in available_rungs(d, rows=keep):
        cols |= set(design_columns(d, rung, rows=keep)[0])
    g = missingness_by_class(d[keep], sorted(cols), y[keep])
    bad = g[g.gap > 0.05]
    assert bad.empty, bad.to_string()
