"""(Cluster) H5 hand-read cases: 10 validation applications with a claim-1 §102 rejection whose examiner reference is a
prior-art corpus document. For each: claim 1, our top-1 retrieved document, the examiner's reference and its rank
in our retrieval (NaN = not in the top 50). Seeded random choice: 5 where the reference was retrieved, 5 where not.
Writes reports/h5_cases.csv. Evaluation use of eval_only/ (TEAM_WORKPLAN §2.4).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402


def main():
    P = ROOT / "data/processed"
    lab = pd.read_parquet(P / "labels.parquet", columns=["app_id", "y_core", "split"])
    refs = pd.read_parquet(P / "parts/oa_refs.parquet")
    cand = pd.read_parquet(P / "parts/n1_candidates.parquet")
    sl = pd.read_parquet(P / "slice.parquet", columns=["app_id", "claim1_text", "ipc_main"])
    v = set(lab[(lab.split == "val") & (lab.y_core == "102")].app_id)
    r = refs[(refs.action_type == "102") & refs.in_prior_art & refs.app_id.isin(v)]
    r = r.merge(cand[["app_id", "doc_id", "rank", "sim"]], on=["app_id", "doc_id"], how="left")
    r = r.sort_values("rank").drop_duplicates("app_id")
    pick = pd.concat([r[r["rank"].notna()].sample(5, random_state=7), r[r["rank"].isna()].sample(5, random_state=7)])
    top1 = cand[cand["rank"] == 1][["app_id", "doc_id", "sim"]].rename(columns={"doc_id": "top1_doc", "sim": "top1_sim"})
    pick = pick.merge(top1, on="app_id").merge(sl, on="app_id")
    corp = pd.read_parquet(P / "corpus.parquet", columns=["doc_id", "title", "abstract", "claim1_text"])
    corp = corp[corp.doc_id.isin(set(pick.doc_id) | set(pick.top1_doc))].set_index("doc_id")
    for pre, col in [("ref", "doc_id"), ("top1", "top1_doc")]:
        for f in ["title", "abstract", "claim1_text"]:
            pick[f"{pre}_{f}"] = pick[col].map(corp[f])
    cols = ["app_id", "ipc_main", "claim1_text", "doc_id", "rank", "sim", "ref_title", "ref_abstract", "ref_claim1_text",
            "top1_doc", "top1_sim", "top1_title", "top1_abstract", "top1_claim1_text"]
    pick[cols].rename(columns={"doc_id": "examiner_ref", "rank": "ref_rank", "sim": "ref_sim"}).to_csv(
        ROOT / "reports/h5_cases.csv", index=False)
    print(pick[["app_id", "rank", "sim", "top1_sim"]].to_string())


if __name__ == "__main__":
    main()
