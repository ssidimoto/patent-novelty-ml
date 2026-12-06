"""Priority-family grouping (PLAN §3.5 threat 6; TEAM_WORKPLAN §2.1 `family_id`).

Two focal applications are in one family if they are connected by any link:
- PatEx `continuity_parents` (2022 header: application_number, parent_application_number,
  parent_filing_date, continuation_type). Types used: CON, CIP, DIV, PRO (shared provisional),
  NST (national stage of the same PCT). REI/REX/SER/SUB/'?' are not priority links.
- PatEx `foreign_priority` (application_number, foreign_parent_id, foreign_parent_date, parent_country):
  the same foreign priority application.
- Fallback while PatEx is missing: identical normalised text (e.g. abstract), which catches
  near-duplicate filings. It cannot see families whose texts differ.

Links may pass through applications outside the population (parents, PCTs, foreign filings).
`family_id` = 'F' + the smallest focal app_id in the component (deterministic).
"""
from __future__ import annotations

import hashlib
import re
from typing import Iterable

import pandas as pd

from src.data.ids import normalize_app_id

PRIORITY_TYPES = ("CON", "CIP", "DIV", "PRO", "NST")


class _UnionFind:
    def __init__(self):
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != root:          # path compression
            self.parent[x], x = root, self.parent[x]
        return root

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def _parent_node(raw) -> str | None:
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return None
    s = str(raw).strip().upper()
    if not s or s == "NAN":
        return None
    if s.startswith("PCT"):
        body = re.sub(r"^PCT\s*/?", "", s).strip("/ ")
        return f"PCT:{body}" if body else None
    a = normalize_app_id(s)
    return a


def continuity_links(cont: pd.DataFrame, types=PRIORITY_TYPES) -> list[tuple[str, str]]:
    df = cont[cont["continuation_type"].astype(str).str.strip().isin(types)]
    out = []
    for a, p in zip(df["application_number"], df["parent_application_number"]):
        a, p = normalize_app_id(a), _parent_node(p)
        if a and p:
            out.append((a, p))
    return out


def foreign_priority_links(fp: pd.DataFrame) -> list[tuple[str, str]]:
    out = []
    for a, fid, c in zip(fp["application_number"], fp["foreign_parent_id"], fp["parent_country"]):
        a = normalize_app_id(a)
        fid = re.sub(r"[^0-9A-Z]", "", str(fid).upper()) if fid is not None and not pd.isna(fid) else ""
        if a and fid:
            out.append((a, f"FP:{str(c).strip().upper()}:{fid}"))
    return out


def _norm_text(s) -> str:
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return ""
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def duplicate_text_links(df: pd.DataFrame, col: str, min_chars: int = 100) -> list[tuple[str, str]]:
    """Link applications whose normalised `col` text is identical (and at least `min_chars` long)."""
    out = []
    for a, t in zip(df["app_id"], df[col]):
        n = _norm_text(t)
        if len(n) >= min_chars:
            out.append((a, f"TXT:{col}:{hashlib.sha1(n.encode()).hexdigest()}"))
    return out


def assign_families(app_ids: Iterable[str], *link_sets: Iterable[tuple[str, str]]) -> dict[str, str]:
    apps = list(app_ids)
    uf = _UnionFind()
    for a in apps:
        uf.find(a)
    for links in link_sets:
        for a, b in links:
            uf.union(a, b)
    comp_min: dict[str, str] = {}
    for a in apps:
        r = uf.find(a)
        comp_min[r] = min(comp_min.get(r, a), a)
    return {a: "F" + comp_min[uf.find(a)] for a in apps}


def nst_applications(cont: pd.DataFrame) -> set[str]:
    """Applications that are national-stage entries of a PCT application (R0 `pct_371`)."""
    d = cont[cont["continuation_type"].astype(str).str.strip() == "NST"]
    return {a for a in d["application_number"].map(normalize_app_id) if a}


def foreign_priority_applications(fp: pd.DataFrame) -> set[str]:
    """Applications with at least one foreign priority claim (R0 `foreign_priority`)."""
    return {a for a in fp["application_number"].map(normalize_app_id) if a}


def near_duplicate_text_links(df: pd.DataFrame, col: str, threshold: float = 0.9, min_chars: int = 100,
                              block: int = 2000) -> list[tuple[str, str]]:
    """Links between applications whose texts have TF-IDF cosine >= threshold (sibling filings with reworded
    abstracts). Unsupervised: uses text only, never labels. Pairs are linked through a shared key."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    d = df[["app_id", col]].copy()
    d = d[d[col].fillna("").str.strip().str.len() >= min_chars].reset_index(drop=True)
    if len(d) < 2:
        return []
    X = TfidfVectorizer(sublinear_tf=True, min_df=1, ngram_range=(1, 2)).fit_transform(d[col])
    ids = d["app_id"].map(normalize_app_id).to_numpy()
    links = []
    for i in range(0, X.shape[0], block):
        S = (X[i:i + block] @ X.T).tocoo()
        m = (S.data >= threshold) & (S.row + i < S.col)
        for a, b in zip(S.row[m] + i, S.col[m]):
            key = "NEAR:" + ids[a]
            links += [(ids[a], key), (ids[b], key)]
    return links
