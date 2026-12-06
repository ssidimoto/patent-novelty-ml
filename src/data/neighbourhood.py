"""Domain neighbourhood of the prior-art corpus (PLAN §3.6, TEAM_WORKPLAN §2.5).

The main-IPC subclasses that receive the examiner citations of the slice's TRAINING-period office
actions, taken in decreasing order until `coverage` (default 90%) of the matched citations is reached.
Examiner-cited = on the examiner's form PTO-892 or cited in an office action. Each (application,
document) pair counts once. Cited documents are matched to a subclass through HUPD metadata
(applications filed 2004+), so pre-2004 grants are unmatched: the match rate is reported.
"""
from __future__ import annotations

import pandas as pd


def neighbourhood_table(cites: pd.DataFrame, doc_ipc: pd.DataFrame, coverage: float = 0.9) -> pd.DataFrame:
    """cites: app_id, split, cited_doc_id, form892, citation_in_oa | doc_ipc: doc_id, ipc_main."""
    c = cites[(cites["split"] == "train") &
              ((cites["form892"].fillna(0) == 1) | (cites["citation_in_oa"].fillna(0) == 1)) &
              cites["cited_doc_id"].notna()]
    pairs = c[["app_id", "cited_doc_id"]].drop_duplicates()
    m = pairs.merge(doc_ipc.drop_duplicates("doc_id"), left_on="cited_doc_id", right_on="doc_id", how="inner")
    t = (m.groupby("ipc_main").size().rename("n_cites").reset_index()
         .sort_values(["n_cites", "ipc_main"], ascending=[False, True]).reset_index(drop=True))
    t["share"] = t["n_cites"] / t["n_cites"].sum()
    t["cum_share"] = t["share"].cumsum()
    t["in_neighbourhood"] = (t["cum_share"] - t["share"]) < coverage - 1e-12
    t.attrs.update(n_examiner_cites_train=len(pairs), n_matched=len(m),
                   match_rate=len(m) / len(pairs) if len(pairs) else float("nan"), coverage=coverage)
    return t
