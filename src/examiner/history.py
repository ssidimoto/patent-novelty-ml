"""Examiner history (TEAM_WORKPLAN §2.4, owner P2) and the N5 benchmark (PLAN §4.2).

examiner_history: one row per non-final rejection (CTNF) in Lu et al., mailed 2008-2015, of any application
whose examiner of record is an examiner of the slice. The examiner of record comes from the HUPD metadata
(`examiner_full_name`, normalised with `src.data.ids.examiner_key`, the slice's own key), so the history covers
applications filed 2004-2018 only (HUPD); earlier filings with a CTNF in 2008+ are missing (logged).

Test lock (DECISIONS 2026-12-07): rows of test-split slice applications are returned apart, for data/locked/.
Features are computed from the unlocked history only, so a test application's outcome never feeds a feature.

N5 (leave-one-out, time-respecting): for a focal application with first CTNF at t, the examiner's (art unit's)
share of earlier first CTNFs with a §102 (§103) rejection, over first CTNFs mailed strictly before t of OTHER
applications. Art unit = the art unit printed on the office action (Lu), as for the focal application.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.data.ids import examiner_key

_APP = "lpad(regexp_replace({c}, '[^0-9]', '', 'g'), 8, '0')"

HISTORY_SQL = f"""
WITH oa AS (
    SELECT {_APP.format(c='app_id')} AS app_id, ifw_number, try_cast(mail_dt AS DATE) AS mail_dt,
           cast(art_unit AS VARCHAR) AS art_unit,
           try_cast(rejection_102 AS INTEGER) AS rej102, try_cast(rejection_103 AS INTEGER) AS rej103,
           try_cast(rejection_101 AS INTEGER) AS rej101, try_cast(rejection_112 AS INTEGER) AS rej112
    FROM office_actions WHERE document_cd = 'CTNF'
),
first AS (SELECT app_id, min(mail_dt) AS first_ctnf FROM oa GROUP BY app_id)
SELECT o.app_id, e.examiner_key, o.ifw_number, o.mail_dt, o.art_unit,
       (o.mail_dt = f.first_ctnf) AS is_first_ctnf, o.rej102, o.rej103, o.rej101, o.rej112
FROM oa o
JOIN app_examiner e ON e.app_id = o.app_id
JOIN first f ON f.app_id = o.app_id
WHERE o.mail_dt >= DATE '2008-01-01' AND o.mail_dt < DATE '2016-01-01'
"""

CITED_SQL = """
SELECT h.ifw_number, list(DISTINCT c.parsed) AS cited_892
FROM hist_ifw h JOIN citations c ON c.ifw_number = h.ifw_number
WHERE try_cast(c.form892 AS INTEGER) = 1 AND c.parsed IS NOT NULL
GROUP BY h.ifw_number
"""


def app_examiner_table(meta: pd.DataFrame, slice_keys: set[str]) -> pd.DataFrame:
    """HUPD metadata (application_number, examiner_full_name) -> app_id, examiner_key, restricted to slice examiners."""
    d = pd.DataFrame({"app_id": meta["application_number"].astype(str).str.replace(r"\D", "", regex=True).str.zfill(8),
                      "examiner_key": [examiner_key(n) for n in meta["examiner_full_name"]]})
    d = d.dropna().drop_duplicates("app_id")
    return d[d["examiner_key"].isin(slice_keys)].reset_index(drop=True)


def build_history(con, app_exam: pd.DataFrame, with_citations: bool = True) -> pd.DataFrame:
    con.register("app_examiner", app_exam)
    h = con.sql(HISTORY_SQL).df()
    h["mail_dt"] = pd.to_datetime(h["mail_dt"])
    h = h.drop_duplicates("ifw_number").sort_values(["examiner_key", "mail_dt", "app_id"]).reset_index(drop=True)
    if with_citations:
        con.register("hist_ifw", h[["ifw_number"]])
        cit = con.sql(CITED_SQL).df()
        h = h.merge(cit, on="ifw_number", how="left")
    return h


def lock_history(h: pd.DataFrame, slice_split: pd.DataFrame):
    """(unlocked, locked): rows of test-split slice applications go to data/locked/."""
    test = set(slice_split.loc[slice_split["split"] == "test", "app_id"])
    is_test = h["app_id"].isin(test)
    return h[~is_test].reset_index(drop=True), h[is_test].reset_index(drop=True)


def _loo_rates(hist: pd.DataFrame, focal: pd.DataFrame, key: str, prefix: str, min_n: int) -> pd.DataFrame:
    """For each focal row: rates over history first-CTNFs with the same `key`, mailed strictly before the focal
    first CTNF, excluding the focal application. Returns {prefix}_102, {prefix}_103, {prefix}_n, {prefix}_max_input_date."""
    h = hist[hist["is_first_ctnf"]].dropna(subset=[key, "mail_dt"])
    h = h.sort_values([key, "mail_dt", "app_id"])
    out = pd.DataFrame(index=focal.index, columns=[f"{prefix}_102", f"{prefix}_103", f"{prefix}_n",
                                                   f"{prefix}_max_input_date"], dtype=object)
    groups = {k: g for k, g in h.groupby(key, sort=False)}
    for k, fg in focal.groupby(key, sort=False):
        g = groups.get(k)
        if g is None:
            out.loc[fg.index, f"{prefix}_n"] = 0
            continue
        dates = g["mail_dt"].to_numpy()
        c102 = np.concatenate([[0], np.cumsum(g["rej102"].fillna(0).to_numpy())])
        c103 = np.concatenate([[0], np.cumsum(g["rej103"].fillna(0).to_numpy())])
        pos = np.searchsorted(dates, fg["first_ctnf_date"].to_numpy(), side="left")   # strictly before t
        n, s102, s103 = pos.astype(float), c102[pos].astype(float), c103[pos].astype(float)
        maxd = np.where(pos > 0, dates[np.maximum(pos - 1, 0)], np.datetime64("NaT"))
        # leave-one-out: the focal application's own first CTNF is never strictly before its own t, so it is
        # already excluded; another CTNF of the same application at an earlier date cannot be a first CTNF.
        own = g.set_index("app_id")
        for j, (i, row) in enumerate(fg.iterrows()):
            if row["app_id"] in own.index:
                r = own.loc[[row["app_id"]]]
                r = r[r["mail_dt"] < row["first_ctnf_date"]]
                if len(r):
                    n[j] -= len(r); s102[j] -= r["rej102"].fillna(0).sum(); s103[j] -= r["rej103"].fillna(0).sum()
        with np.errstate(invalid="ignore", divide="ignore"):
            r102 = np.where(n >= min_n, s102 / np.maximum(n, 1), np.nan)
            r103 = np.where(n >= min_n, s103 / np.maximum(n, 1), np.nan)
        out.loc[fg.index, f"{prefix}_102"] = r102
        out.loc[fg.index, f"{prefix}_103"] = r103
        out.loc[fg.index, f"{prefix}_n"] = n
        out.loc[fg.index, f"{prefix}_max_input_date"] = maxd
    for c in (f"{prefix}_102", f"{prefix}_103", f"{prefix}_n"):
        out[c] = pd.to_numeric(out[c])
    out[f"{prefix}_max_input_date"] = pd.to_datetime(out[f"{prefix}_max_input_date"])
    return out


def n5_features(hist_unlocked: pd.DataFrame, focal: pd.DataFrame, min_n: int = 5) -> pd.DataFrame:
    """focal: app_id, examiner_key, art_unit, first_ctnf_date. Returns app_id + exam_loo_102/103, au_loo_102/103,
    their history sizes and `exam_loo_max_input_date` / `au_loo_max_input_date` (latest office action used)."""
    f = focal[["app_id", "examiner_key", "art_unit", "first_ctnf_date"]].copy()
    f["first_ctnf_date"] = pd.to_datetime(f["first_ctnf_date"])
    f["art_unit"] = f["art_unit"].astype("string")
    h = hist_unlocked.copy()
    h["art_unit"] = h["art_unit"].astype("string")
    has = f["first_ctnf_date"].notna()
    ex = _loo_rates(h, f[has & f["examiner_key"].notna()], "examiner_key", "exam_loo", min_n)
    au = _loo_rates(h, f[has & f["art_unit"].notna()], "art_unit", "au_loo", min_n)
    res = f[["app_id"]].join(ex).join(au)
    return res
