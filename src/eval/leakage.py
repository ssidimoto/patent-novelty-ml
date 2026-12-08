"""Leakage checks (TEAM_WORKPLAN P1 task 6; PLAN §3.5 threats 6-8 and §4 "rule for every measure").

1. No priority family in two splits.
2. labels.parquet holds no test-split application (test labels live in data/locked/ only).
3. No feature file carries an outcome column: no column of an eval_only/ file or of labels.parquet,
   and no name that looks outcome-derived (src.data.schema.OUTCOME_PREFIXES).
4. as_of: everything a feature used predates the focal filing date (examiner features: the first-CTNF date).
   Checked where the file makes it checkable:
   - `best_doc_id`, `best_pair_ids` (P3) against corpus.parquet `pub_date`;
   - provenance columns named `<feature>_max_input_date` (any owner may add them); columns starting with
     `exam_` / `au_` are examiner features and are bounded by `first_ctnf_date` instead.
   A file with no checkable column is reported as unverified: its owner's unit tests must cover as_of.
5. Feature keys: one row per app_id, every app_id in the slice.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.data.schema import OUTCOME_PREFIXES

EXAMINER_PREFIXES = ("exam_", "au_")


class LeakageError(AssertionError):
    pass


def check_family_split(sl: pd.DataFrame) -> None:
    n = sl.groupby("family_id")["split"].nunique()
    bad = n[n > 1]
    if len(bad):
        raise LeakageError(f"{len(bad)} family_id(s) appear in more than one split, e.g. {list(bad.index[:5])}")


def check_label_lock(labels: pd.DataFrame, sl: pd.DataFrame) -> None:
    test_ids = set(sl.loc[sl["split"] == "test", "app_id"])
    leaked = set(labels["app_id"]) & test_ids
    if leaked:
        raise LeakageError(f"labels.parquet contains {len(leaked)} test-split application(s)")
    unknown = set(labels["app_id"]) - set(sl["app_id"])
    if unknown:
        raise LeakageError(f"labels.parquet contains {len(unknown)} application(s) not in the slice")


def eval_only_columns(eval_dir) -> set[str]:
    import pyarrow.parquet as pq
    cols: set[str] = set()
    for f in Path(eval_dir).glob("*.parquet"):
        cols |= set(pq.read_schema(f).names)
    return cols


def check_no_outcome_columns(features: pd.DataFrame, eval_cols: set[str], label_cols: set[str]) -> None:
    forbidden = (set(eval_cols) | set(label_cols)) - {"app_id"}
    bad = [c for c in features.columns if c in forbidden or c.startswith(OUTCOME_PREFIXES)]
    if bad:
        raise LeakageError(f"outcome-derived column(s) in a feature file: {bad}")


def check_feature_keys(features: pd.DataFrame, sl: pd.DataFrame) -> None:
    if features["app_id"].duplicated().any():
        raise LeakageError(f"duplicate app_id in feature file ({int(features['app_id'].duplicated().sum())})")
    extra = set(features["app_id"]) - set(sl["app_id"])
    if extra:
        raise LeakageError(f"{len(extra)} app_id(s) not in the slice, e.g. {sorted(extra)[:3]}")


def _doc_dates(ids: pd.Series, corpus: pd.DataFrame) -> pd.Series:
    return ids.map(corpus.drop_duplicates("doc_id").set_index("doc_id")["pub_date"])


def check_as_of(features: pd.DataFrame, sl: pd.DataFrame, corpus: pd.DataFrame | None = None) -> dict:
    d = features.merge(sl[["app_id", "filing_date", "first_ctnf_date"]], on="app_id", how="left")
    verified: list[str] = []
    if corpus is not None and "best_doc_id" in d:
        has = d["best_doc_id"].notna()
        pub = _doc_dates(d.loc[has, "best_doc_id"], corpus)
        bad = pub.isna() | (pub >= d.loc[has, "filing_date"])
        if bad.any():
            raise LeakageError(f"best_doc_id: {int(bad.sum())} document(s) not published before the filing date "
                               f"(or absent from corpus.parquet)")
        verified.append("best_doc_id")
    if corpus is not None and "best_pair_ids" in d:
        ex = d[["app_id", "filing_date", "best_pair_ids"]].dropna(subset=["best_pair_ids"]).explode("best_pair_ids")
        ex = ex[ex["best_pair_ids"].notna()]
        pub = _doc_dates(ex["best_pair_ids"], corpus)
        bad = pub.isna() | (pub >= ex["filing_date"])
        if bad.any():
            raise LeakageError(f"best_pair_ids: {int(bad.sum())} document(s) not published before the filing date")
        verified.append("best_pair_ids")
    for c in [c for c in d.columns if c.endswith("_max_input_date")]:
        bound = d["first_ctnf_date"] if c.startswith(EXAMINER_PREFIXES) else d["filing_date"]
        v = pd.to_datetime(d[c])
        bad = v.notna() & (v >= bound)
        if bad.any():
            raise LeakageError(f"{c}: {int(bad.sum())} row(s) use input dated on/after the as-of date")
        verified.append(c)
    exam_cols = [c for c in d.columns if c.startswith(EXAMINER_PREFIXES) and not c.endswith("_max_input_date")]
    exam_prov = [c for c in d.columns if c.startswith(EXAMINER_PREFIXES) and c.endswith("_max_input_date")]
    if exam_cols and not exam_prov:
        raise LeakageError(f"examiner feature(s) {exam_cols[:4]} without provenance: add an `exam_*_max_input_date` "
                           f"column (latest office-action date used), checked against first_ctnf_date")
    return {"verified_columns": verified, "unverified": not verified}


def check_eval_only_lock(eval_dir, sl: pd.DataFrame) -> None:
    """No file in eval_only/ may hold a row of a test-split application (those rows live in data/locked/)."""
    import pyarrow.parquet as pq
    test_ids = set(sl.loc[sl["split"] == "test", "app_id"])
    for f in sorted(Path(eval_dir).glob("*.parquet")):
        if "app_id" not in pq.read_schema(f).names:
            continue
        ids = set(pd.read_parquet(f, columns=["app_id"])["app_id"])
        if ids & test_ids:
            raise LeakageError(f"{f.name}: {len(ids & test_ids)} test-split application(s) in eval_only/")


def missingness_by_class(df: pd.DataFrame, cols, y) -> pd.DataFrame:
    """Share of missing values (NaN, or the 'NA' level of a fixed effect) among y = 1 and y = 0 rows, per column.
    A large gap means that whether a feature exists depends on the label: the model can read y from it."""
    y = np.asarray(y).astype(int)
    rows = []
    for c in cols:
        v = df[c]
        miss = (v.isna() | (v.astype(str) == "NA")).to_numpy()
        pos, neg = miss[y == 1].mean() if (y == 1).any() else 0.0, miss[y == 0].mean() if (y == 0).any() else 0.0
        rows.append({"column": c, "missing_pos": pos, "missing_neg": neg, "gap": abs(pos - neg)})
    return pd.DataFrame(rows)
