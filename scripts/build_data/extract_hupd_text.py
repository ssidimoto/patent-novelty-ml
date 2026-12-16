"""Select the focal population from HUPD metadata and extract its text from the year archives.

Writes:
  data/interim/population.parquet       population rows (metadata columns)
  data/interim/population_yield.csv     rows left after each population filter
  data/interim/hupd_text.parquet        one row per population application found in the archives

Usage: .venv/bin/python scripts/build_data/extract_hupd_text.py [--years 2011 2012]
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from src.data.hupd import extract_archive  # noqa: E402
from src.data.population import load_metadata, select_population  # noqa: E402

RAW = ROOT / "data" / "raw" / "hupd"
INTERIM = ROOT / "data" / "interim"


def _one(year: int, ids: set[str]) -> pd.DataFrame:
    t = time.time()
    df = extract_archive(RAW / f"{year}.tar.gz", ids)
    print(f"[{year}] {len(df)} applications extracted in {time.time() - t:.0f}s", flush=True)
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", nargs="+", type=int, default=[2011, 2012])
    a = ap.parse_args()
    INTERIM.mkdir(parents=True, exist_ok=True)
    meta = load_metadata(RAW / "hupd_metadata_2022-02-22.feather")
    pop, yld = select_population(meta)
    pop.to_parquet(INTERIM / "population.parquet", index=False)
    yld.to_csv(INTERIM / "population_yield.csv", index=False)
    print(yld.to_string(index=False), flush=True)
    ids = set(pop.app_id)
    with ProcessPoolExecutor(max_workers=len(a.years)) as ex:
        parts = list(ex.map(_one, a.years, [ids] * len(a.years)))
    text = pd.concat(parts, ignore_index=True)
    dup = text.app_id.duplicated().sum()
    text = text.drop_duplicates("app_id")
    text.to_parquet(INTERIM / "hupd_text.parquet", index=False)
    print(f"population {len(ids)} | text rows {len(text)} | duplicates dropped {dup} | "
          f"missing {len(ids - set(text.app_id))}", flush=True)


if __name__ == "__main__":
    main()
