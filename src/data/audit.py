"""Hand audit of first actions (PLAN §3.5 threat 2; TEAM_WORKPLAN P1 task 5).

`audit_sample` draws the sheet (training split only, 25 per subclass). A person opens each office
action in USPTO Patent Center, reads claim 1's status and fills the audit_* columns. `audit_agreement`
then gives the agreement rate and Cohen's kappa with our label.
"""
from __future__ import annotations

import pandas as pd
from sklearn.metrics import cohen_kappa_score

AUDIT_COLS = ["audit_oa_found", "audit_y_core", "audit_n_refs_103", "auditor", "audit_notes"]


def audit_sample(labels: pd.DataFrame, sl: pd.DataFrame, per_subclass: int = 25, seed: int = 0) -> pd.DataFrame:
    d = labels[(labels["split"] == "train") & labels["y_core"].notna()].merge(sl[["app_id", "ipc_main"]], on="app_id")
    parts = [g.sample(n=min(per_subclass, len(g)), random_state=seed) for _, g in d.groupby("ipc_main")]
    a = pd.concat(parts).sort_values(["ipc_main", "app_id"]).reset_index(drop=True)
    a["patent_center_url"] = "https://data.uspto.gov/patent-file-wrapper/search/details/" + a["app_id"] + "/documents"
    for c in AUDIT_COLS:
        a[c] = pd.Series([pd.NA] * len(a), dtype="string")
    return a


def audit_agreement(df: pd.DataFrame) -> dict:
    d = df[df["audit_y_core"].notna() & (df["audit_y_core"].astype(str).str.strip() != "")]
    ours, theirs = d["y_core"].astype(str), d["audit_y_core"].astype(str).str.strip()
    n = len(d)
    return {"n_audited": n,
            "agreement": float((ours == theirs).mean()) if n else float("nan"),
            "kappa": float(cohen_kappa_score(ours, theirs)) if n and ours.nunique() + theirs.nunique() > 2 else float("nan"),
            "confusion": pd.crosstab(ours.rename("ours"), theirs.rename("audit"))}
