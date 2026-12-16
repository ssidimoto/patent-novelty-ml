"""Select the documents whose text the cluster extracts from the HUPD archives (P3 corpus + N4 dockets).

Writes data/processed/parts/corpus_ids.parquet: one row per application with
  doc_id (= app_id), app_id, filing_date, pub_date, pgpub_number, patent_number, ipc_codes, ipc_main,
  is_prior_art  (main IPC subclass in the citation neighbourhood, filed 2004-2012: candidates for retrieval),
  is_docket     (on an examiner's earlier docket in eval_only/examiner_history.parquet: N4 only),
  is_slice.
Never reads data/locked/.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import pyarrow.feather as feather  # noqa: E402

from src.data.ids import normalize_patent, normalize_pgpub  # noqa: E402


def main():
    P = ROOT / "data/processed"
    meta = feather.read_table(ROOT / "data/raw/hupd/hupd_metadata_2022-02-22.feather", columns=[
        "application_number", "filing_date", "date_application_published", "earliest_pgpub_number",
        "patent_number", "main_ipcr_label", "ipcr_labels"]).to_pandas()
    meta["app_id"] = meta["application_number"].astype(str).str.replace(r"\D", "", regex=True).str.zfill(8)
    meta = meta.drop_duplicates("app_id")
    nb = set(pd.read_csv(P / "neighbourhood.csv")["ipc_main"])
    sl = pd.read_parquet(P / "slice.parquet", columns=["app_id"])
    hist = pd.read_parquet(ROOT / "data/eval_only/examiner_history.parquet", columns=["app_id"])
    main_sub = meta["main_ipcr_label"].fillna("").astype(str).str[:4]
    fy = meta["filing_date"].dt.year
    meta["is_prior_art"] = main_sub.isin(nb) & fy.between(2004, 2012)
    meta["is_docket"] = meta["app_id"].isin(set(hist["app_id"]))
    meta["is_slice"] = meta["app_id"].isin(set(sl["app_id"]))
    c = meta[meta.is_prior_art | meta.is_docket | meta.is_slice].copy()
    out = pd.DataFrame({
        "doc_id": c["app_id"], "app_id": c["app_id"], "filing_date": c["filing_date"],
        "pub_date": pd.to_datetime(c["date_application_published"]),
        "pgpub_number": c["earliest_pgpub_number"].map(normalize_pgpub),
        "patent_number": c["patent_number"].map(normalize_patent),
        "ipc_codes": c["ipcr_labels"].fillna("").astype(str).map(lambda s: [x.strip() for x in s.split(",") if x.strip()]),
        "ipc_main": main_sub.loc[c.index], "file_year": fy.loc[c.index].astype("Int64"),
        "is_prior_art": c["is_prior_art"], "is_docket": c["is_docket"], "is_slice": c["is_slice"]})
    (P / "parts").mkdir(exist_ok=True)
    out.to_parquet(P / "parts" / "corpus_ids.parquet", index=False)
    print(len(out), out[["is_prior_art", "is_docket", "is_slice"]].sum().to_dict())
    print(out.groupby("file_year").size().to_dict())
    print("slice found:", out.is_slice.sum(), "of", len(sl), "| pub_date missing:", out.pub_date.isna().sum())
    print(out.head(3).to_string())


if __name__ == "__main__":
    main()
