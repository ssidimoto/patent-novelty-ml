"""Examiner-cited references for gate G2 and H5 (evaluation use of eval_only/, TEAM_WORKPLAN §2.4).

For every train/val slice application: the references cited in its FIRST CTNF under §102 or §103
(Lu `citations` rows with citation_in_oa), mapped to corpus documents through pgpub / patent numbers.
Writes data/processed/parts/oa_refs.parquet: app_id, split, action_type, cited_doc_id, cited_kind, doc_id
(corpus doc or NaN), in_prior_art (a prior-art corpus doc published before the focal filing date).
Never reads data/locked/ (test rows are not in eval_only/).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402


def main():
    P = ROOT / "data/processed"
    c = pd.read_parquet(ROOT / "data/eval_only/citations.parquet")
    c = c[c.is_first_ctnf & c.citation_in_oa.eq(1) & c.action_type.isin(["102", "103"])]
    c = c[["app_id", "split", "action_type", "cited_doc_id", "cited_kind"]].drop_duplicates()
    corp = pd.read_parquet(P / "parts" / "corpus_ids.parquet",
                           columns=["doc_id", "pgpub_number", "patent_number", "pub_date", "is_prior_art"])
    pg = corp.dropna(subset=["pgpub_number"]).drop_duplicates("pgpub_number").set_index("pgpub_number").doc_id
    pt = corp.dropna(subset=["patent_number"]).drop_duplicates("patent_number").set_index("patent_number").doc_id
    c["doc_id"] = c.cited_doc_id.map(pg).where(c.cited_kind.eq("pgpub"), c.cited_doc_id.map(pt))
    c.loc[~c.cited_kind.isin(["pgpub", "patent"]), "doc_id"] = None
    sl = pd.read_parquet(P / "slice.parquet", columns=["app_id", "filing_date"])
    c = c.merge(sl, on="app_id").merge(corp[["doc_id", "pub_date", "is_prior_art"]], on="doc_id", how="left")
    c["in_prior_art"] = c.is_prior_art.fillna(False).astype(bool) & (c.pub_date < c.filing_date)
    c = c.drop(columns=["filing_date", "pub_date", "is_prior_art"])
    c.to_parquet(P / "parts" / "oa_refs.parquet", index=False)
    print(len(c), "refs;", c.groupby(["split", "action_type"]).agg(n=("app_id", "size"), in_corpus=("doc_id", lambda s: s.notna().mean()),
                                                                   in_prior_art=("in_prior_art", "mean")).round(3).to_string())


if __name__ == "__main__":
    main()
