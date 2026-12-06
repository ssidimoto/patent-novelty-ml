"""Phase-0 table (PLAN §3.3; TEAM_WORKPLAN P1 task 2): per main-IPC subclass x filing period.

Periods: 2011, 2012H1 (train/val window) and 2012H2-test. For the test window only counts that use no
label value are shown (originals, applications with a CTNF); every label-derived share is left empty,
so choosing subclasses never looks at test labels.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.data.splits import VAL_END

LABEL_COLS = ["usable", "pct_102", "pct_103only", "pct_noart", "pct_102_among_art", "pct_103only_among_art",
              "pct_101_oa", "pct_101_claim1", "pct_us_cites"]


def period_of(filing_date: pd.Series) -> pd.Series:
    d = pd.to_datetime(filing_date)
    out = np.where(d.dt.year == 2011, "2011", np.where(d < pd.Timestamp(VAL_END), "2012H1", "2012H2-test"))
    return pd.Series(out, index=filing_date.index)


def _pct(num, den):
    return 100.0 * num / den if den else np.nan


def phase0_table(pop: pd.DataFrame, lab: pd.DataFrame, cites: pd.DataFrame, min_per_year: int = 4000) -> pd.DataFrame:
    """pop: app_id, filing_date, ipc_main | lab: labels_core rows | cites: app_id, cited_kind, is_first_ctnf, citation_in_oa."""
    p = pop.assign(period=period_of(pop["filing_date"]))
    lab = lab.set_index("app_id")
    first_cites = cites[cites["is_first_ctnf"].astype(bool) & (cites["citation_in_oa"] == 1)]
    rows = []
    for (sub, per), g in p.groupby(["ipc_main", "period"]):
        l = lab.reindex(g["app_id"]).dropna(subset=["y_core"])
        r = {"ipc_main": sub, "period": per, "originals": len(g), "with_ctnf": len(l),
             "pct_with_ctnf": _pct(len(l), len(g))}
        if per != "2012H2-test":
            u = l[~l["tie_first_ctnf"].astype(bool) & ~l["ctfr_before_ctnf"].astype(bool)]
            n, art = len(u), int((u["y_core"] != "noart").sum())
            fc = first_cites[first_cites["app_id"].isin(u.index)]
            r.update(usable=n,
                     pct_102=_pct((u["y_core"] == "102").sum(), n),
                     pct_103only=_pct((u["y_core"] == "103only").sum(), n),
                     pct_noart=_pct((u["y_core"] == "noart").sum(), n),
                     pct_102_among_art=_pct((u["y_core"] == "102").sum(), art),
                     pct_103only_among_art=_pct((u["y_core"] == "103only").sum(), art),
                     pct_101_oa=_pct(pd.to_numeric(u["oa_has_101"]).fillna(0).sum(), n),
                     pct_101_claim1=_pct(u["c1_101"].astype(bool).sum(), n),
                     pct_us_cites=_pct(fc["cited_kind"].isin(["pgpub", "patent"]).sum(), len(fc)))
        else:
            r.update({c: np.nan for c in LABEL_COLS})
        rows.append(r)
    t = pd.DataFrame(rows)
    t.attrs["min_per_year"] = min_per_year
    return t


def phase0_criteria(t: pd.DataFrame, min_per_year: int = 4000) -> pd.DataFrame:
    """PLAN §3.3 criteria per subclass. Shares pool 2011 + 2012H1 (weighted by usable rows)."""
    out = []
    for sub, g in t.groupby("ipc_main"):
        g = g.set_index("period")
        pre = g.drop(index="2012H2-test", errors="ignore")
        w = pre["usable"].fillna(0)
        wavg = lambda c: float(np.average(pre[c].fillna(0), weights=w)) if w.sum() else np.nan  # noqa: E731
        ctnf_2011 = g["with_ctnf"].get("2011", 0)
        ctnf_2012 = g["with_ctnf"].get("2012H1", 0) + g["with_ctnf"].get("2012H2-test", 0)
        r = {"ipc_main": sub, "with_ctnf_2011": ctnf_2011, "with_ctnf_2012": ctnf_2012,
             "pct_102_among_art": wavg("pct_102_among_art"), "pct_103only_among_art": wavg("pct_103only_among_art"),
             "pct_101_oa": wavg("pct_101_oa"), "pct_101_claim1": wavg("pct_101_claim1"),
             "pct_us_cites": wavg("pct_us_cites")}
        r["ok_size"] = min(ctnf_2011, ctnf_2012) >= min_per_year
        r["ok_not_degenerate"] = r["pct_102_among_art"] >= 15 and r["pct_103only_among_art"] >= 15
        r["ok_101_oa"] = r["pct_101_oa"] < 10
        r["ok_101_claim1"] = r["pct_101_claim1"] < 10
        r["ok_us_cites"] = r["pct_us_cites"] >= 75
        out.append(r)
    return pd.DataFrame(out)
