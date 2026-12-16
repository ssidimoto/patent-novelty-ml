"""Build data/eval_only/examiner_history.parquet (+ test rows in data/locked/) and the N5 features.

Writes data/processed/parts/examiner_n5.parquet (app_id + exam_loo_* / au_loo_*) and
data/processed/parts/docket_ids.csv (app_ids of the examiners' earlier dockets, for the N4 text extraction).
Never reads data/locked/ (it only writes the locked history there).
Usage: .venv/bin/python scripts/features/examiner_rates.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402
import pandas as pd  # noqa: E402
import pyarrow.feather as feather  # noqa: E402

from src.examiner.history import app_examiner_table, build_history, lock_history, n5_features  # noqa: E402


def main():
    P, E, L, LU = ROOT / "data/processed", ROOT / "data/eval_only", ROOT / "data/locked", ROOT / "data/raw/lu"
    (P / "parts").mkdir(exist_ok=True)
    sl = pd.read_parquet(P / "slice.parquet", columns=["app_id", "examiner_key", "art_unit", "first_ctnf_date", "split"])
    meta = feather.read_table(ROOT / "data/raw/hupd/hupd_metadata_2022-02-22.feather",
                              columns=["application_number", "examiner_full_name"]).to_pandas()
    ae = app_examiner_table(meta, set(sl["examiner_key"].dropna()))
    print(f"HUPD applications of slice examiners: {len(ae):,}", flush=True)
    con = duckdb.connect()
    con.sql(f"CREATE VIEW office_actions AS SELECT * FROM read_csv_auto('{LU / 'office_actions.csv'}', all_varchar=true)")
    con.sql(f"CREATE VIEW citations AS SELECT * FROM read_csv_auto('{LU / 'citations.csv'}', all_varchar=true)")
    h = build_history(con, ae)
    unlocked, locked = lock_history(h, sl)
    unlocked.to_parquet(E / "examiner_history.parquet", index=False)
    locked.to_parquet(L / "examiner_history_test.parquet", index=False)
    print(f"history CTNFs: {len(h):,} (unlocked {len(unlocked):,}, locked test rows {len(locked):,}); "
          f"applications {h.app_id.nunique():,}; first CTNFs {int(h.is_first_ctnf.sum()):,}")
    slice_ids = set(sl.app_id)
    print(f"slice first CTNFs found in history: {unlocked[unlocked.is_first_ctnf].app_id.isin(slice_ids).sum():,} "
          f"of {sl[sl.split != 'test'].first_ctnf_date.notna().sum():,} non-test slice apps with a CTNF")
    n5 = n5_features(unlocked, sl)
    n5.to_parquet(P / "parts" / "examiner_n5.parquet", index=False)
    d = n5.merge(sl[["app_id", "split"]], on="app_id")
    print(d.groupby("split")[["exam_loo_102", "exam_loo_103", "au_loo_102", "au_loo_103", "exam_loo_n", "au_loo_n"]]
          .agg(["mean", lambda s: s.isna().mean()]).round(3).T.to_string())
    pd.Series(sorted(set(unlocked.app_id) - slice_ids), name="app_id").to_csv(P / "parts" / "docket_ids.csv", index=False)
    print("docket applications (non-slice):", len(set(unlocked.app_id) - slice_ids))


if __name__ == "__main__":
    main()
