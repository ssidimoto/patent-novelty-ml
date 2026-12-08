"""Gate G1 (PLAN §3.4 upgrade label; §8.1): the first action on the merits (FAOM) from PatEx `transactions`.

Input: PatEx `transactions` (BigQuery 2017 snapshot; same header as the 2022 release:
`application_number,event_code,recorded_date`). Event codes checked against `event_codes.csv`.

FAOM = the earliest of: non-final rejection, notice of allowance, Ex parte Quayle action.
A final rejection first means the real first action is missing; a first-action-interview action is
kept apart ('fai'). Restriction requirements (written or telephonic) on or before the FAOM date are flagged.

Label y_faom3 in {'none', '103only', '102'} for claim 1:
- allowance / Quayle at the FAOM -> 'none' (missing if a restriction came first: claim 1 may be withdrawn)
- CTNF at the FAOM -> Lu's claim-1 label of the first CTNF, if Lu's first-CTNF mail date agrees with the
  transactions date (within a tolerance) and claim 1 was examined (c1_listed); 'noart' -> 'none'.
Everything else is missing, with a reason in `g1_status`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.data.ids import normalize_app_id

CODES = {
    "ctnf": {"CTNF", "MCTNF"},                      # Non-Final Rejection / Mail Non-Final Rejection
    "ctfr": {"CTFR", "MCTFR"},                      # Final Rejection / Mail Final Rejection
    "allowance": {"N/=.", "MN/=."},                 # Notice of Allowance data verification / Mail NOA
    "quayle": {"CTEQ", "MCTEQ", "EPQ."},            # Ex parte Quayle action
    "fai": {"FAIA", "MFAIA", "FAOO", "MFAOO", "PICO", "MPICO", "PFA", "MPFA"},   # first-action interview pilot
}
RESTRICTION = {"CTRS", "MCTRS", "CTRT"}           # CTRT: telephonic restriction (review finding)
# mailing events: Lu et al.'s mail_dt is the mailing date, which follows the internal event by days (median 6)
MAIL = {"ctnf": {"MCTNF"}, "ctfr": {"MCTFR"}, "allowance": {"MN/=."}, "quayle": {"MCTEQ", "EPQ."},
        "fai": {"MFAIA", "MFAOO", "MPFA", "MPICO"}}
# same-day precedence (a rejection outranks an allowance recorded the same day)
PRECEDENCE = ["ctfr", "ctnf", "fai", "quayle", "allowance"]


def first_action_on_merits(tx: pd.DataFrame) -> pd.DataFrame:
    t = tx.assign(app_id=tx["application_number"].map(normalize_app_id),
                  date=pd.to_datetime(tx["recorded_date"], errors="coerce"),
                  code=tx["event_code"].astype(str).str.strip())
    kind = pd.Series(pd.NA, index=t.index, dtype="object")
    for k, codes in CODES.items():
        kind[t["code"].isin(codes)] = k
    t["kind"] = kind
    merits = t[t["kind"].notna() & t["date"].notna()].copy()
    merits["prec"] = merits["kind"].map({k: i for i, k in enumerate(PRECEDENCE)})
    first = merits.sort_values(["app_id", "date", "prec"]).groupby("app_id").head(1)
    first = first.set_index("app_id")[["kind", "date"]].rename(columns={"kind": "faom_type", "date": "faom_date"})
    out = pd.DataFrame(index=pd.Index(sorted(t["app_id"].dropna().unique()), name="app_id")).join(first)
    out["faom_type"] = out["faom_type"].fillna("none_yet")
    mail = {}
    for k, codes in MAIL.items():
        mail[k] = t[t["code"].isin(codes) & t["date"].notna()].groupby("app_id")["date"].min()
    out["faom_mail_date"] = [mail[k].get(a, pd.NaT) if k in mail else pd.NaT
                             for a, k in zip(out.index, out["faom_type"])]
    out["faom_mail_date"] = pd.to_datetime(out["faom_mail_date"])
    restr = t[t["code"].isin(RESTRICTION)].groupby("app_id")["date"].min()
    out["restriction_before_faom"] = [bool(pd.notna(restr.get(a)) and pd.notna(d) and restr.get(a) <= d)
                                      for a, d in zip(out.index, out["faom_date"])]
    return out.reset_index()


def faom_label(f: pd.DataFrame, core: pd.DataFrame, date_tolerance_days: int = 7) -> pd.DataFrame:
    """f: first_action_on_merits output | core: app_id, y_core, first_ctnf_date, c1_listed (Lu labels)."""
    d = f.merge(core[["app_id", "y_core", "first_ctnf_date", "c1_listed"]], on="app_id", how="left")
    y, status = [], []
    for r in d.itertuples():
        if r.faom_type in ("allowance", "quayle"):
            if r.restriction_before_faom:          # claim 1 may have been withdrawn by the restriction
                y.append(np.nan); status.append("allowance_after_restriction")
            else:
                y.append("none"); status.append("ok")
        elif r.faom_type == "ctnf":
            if pd.isna(r.y_core):
                y.append(np.nan); status.append("ctnf_not_in_lu")
            elif abs((pd.Timestamp(r.first_ctnf_date) - pd.Timestamp(r.faom_mail_date if pd.notna(r.faom_mail_date)
                                                                     else r.faom_date)).days) > date_tolerance_days:
                y.append(np.nan); status.append("ctnf_date_mismatch")
            elif not bool(r.c1_listed):
                y.append(np.nan); status.append("claim1_not_examined")
            else:
                y.append("none" if r.y_core == "noart" else r.y_core); status.append("ok")
        else:
            y.append(np.nan)
            status.append({"ctfr": "final_rejection_first", "fai": "first_action_interview",
                           "none_yet": "no_merits_action"}[r.faom_type])
    d["y_faom3"], d["g1_status"] = y, status
    return d[["app_id", "faom_type", "faom_date", "faom_mail_date", "restriction_before_faom", "y_faom3", "g1_status"]]


def g1_summary(labels: pd.DataFrame, sl: pd.DataFrame) -> pd.DataFrame:
    """Gate-G1 table on train + val only (never test): counts and shares of faom_type, g1_status, y_faom3,
    restrictions, and the gap in days between the transactions' FAOM date and Lu's first-CTNF mail date
    (CTNF first actions with a Lu label). Long format: ipc_main, what, value, n, share."""
    d = labels[labels["split"].isin(["train", "val"])].merge(sl[["app_id", "ipc_main", "first_ctnf_date"]],
                                                            on="app_id", how="left")
    rows = []
    for sub, g in [("all", d)] + [(k, v) for k, v in d.groupby("ipc_main")]:
        for what in ("faom_type", "g1_status", "y_faom3", "restriction_before_faom"):
            vc = g[what].astype("string").fillna("NA").value_counts()
            for v, n in vc.items():
                rows.append({"ipc_main": sub, "what": what, "value": v, "n": int(n), "share": n / len(g)})
        m = (g["faom_type"] == "ctnf") & g["y_core"].notna() & g["first_ctnf_date"].notna()
        when = g["faom_mail_date"].fillna(g["faom_date"]) if "faom_mail_date" in g else g["faom_date"]
        gap = (pd.to_datetime(when[m]) - pd.to_datetime(g.loc[m, "first_ctnf_date"])).dt.days.abs()
        if len(gap):
            for v, x in [("median", gap.median()), ("share_within_7", (gap <= 7).mean()),
                         ("share_within_30", (gap <= 30).mean()), ("n_compared", len(gap))]:
                rows.append({"ipc_main": sub, "what": "ctnf_date_gap_days", "value": v, "n": float(x), "share": np.nan})
    return pd.DataFrame(rows)
