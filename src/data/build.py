"""Assemble the P1 contract files (TEAM_WORKPLAN §2.1-2.2) from in-memory tables.

make_slice  : population (HUPD metadata) + HUPD text + Lu first-CTNF info + families -> slice
make_labels : Lu labels for slice applications, with the exclusions of PLAN §3.4 and a yield table
lock_test   : split labels into train/val (shareable) and test (data/locked/ only)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.data.claims import claim_stats
from src.data.ids import (normalize_pgpub, normalize_patent, normalize_examiner_id,
                          normalize_examiner_name, examiner_key)
from src.data.schema import SLICE_REQUIRED, SLICE_EXTRA, LABELS_REQUIRED, LABELS_EXTRA
from src.data.splits import family_split

_PCT371_RE = r"national\s+(?:phase|stage)|(?:U\.?\s?S\.?\s?C\.?|§)\s*§?\s*371"


def _codes(json_list, meta_str) -> list[str]:
    if json_list is not None and not (isinstance(json_list, float)) and len(json_list) > 0:
        codes = [str(c).strip() for c in json_list]
    elif isinstance(meta_str, str):
        codes = [c.strip() for c in meta_str.split(",")]
    else:
        codes = []
    return list(dict.fromkeys(c for c in codes if c))


def _json_name(last, first, middle) -> str | None:
    last = (last or "").strip() if isinstance(last, str) else ""
    rest = " ".join(x.strip() for x in (first, middle) if isinstance(x, str) and x.strip())
    if not last:
        return None
    return normalize_examiner_name(f"{last}, {rest}" if rest else last)


def _small_entity(x):
    s = str(x).upper() if x is not None else ""
    return 1 if s in ("SMALL", "MICRO") else (0 if s == "UNDISCOUNTED" else np.nan)


def make_slice(pop: pd.DataFrame, text: pd.DataFrame, lab: pd.DataFrame, families: dict[str, str],
               nst_apps: set[str] | None = None, foreign_priority_apps: set[str] | None = None,
               patex_apps: set[str] | None = None, patex_art_units: dict | None = None):
    """nst_apps / foreign_priority_apps: from PatEx when available (else HUPD proxy / null).
    patex_apps: applications present in PatEx application_data; the PatEx controls of the others are missing.
    patex_art_units: PatEx application-level art unit; `art_unit_app` falls back to the HUPD metadata."""
    df = pop.merge(text, on="app_id", how="left", suffixes=("", "_json"))
    st = pd.DataFrame([claim_stats(c) for c in df["claims"]], index=df.index)
    df = pd.concat([df, st], axis=1)
    first = lab[["app_id", "first_ctnf_date", "art_unit"]].drop_duplicates("app_id")
    df = df.merge(first, on="app_id", how="left")

    out = pd.DataFrame({"app_id": df["app_id"]})
    out["filing_date"] = pd.to_datetime(df["filing_date"]).astype("datetime64[ns]")
    out["first_ctnf_date"] = pd.to_datetime(df["first_ctnf_date"]).astype("datetime64[ns]")
    out["ipc_main"] = df["ipc_main"]
    json_ipc = df["ipcr_labels_json"] if "ipcr_labels_json" in df else pd.Series([None] * len(df))
    out["ipc_codes"] = [_codes(j, m) for j, m in zip(json_ipc, df["ipcr_labels"])]
    cpc_json = df["cpc_labels_json"] if "cpc_labels_json" in df else df.get("cpc_labels", pd.Series([None] * len(df)))
    out["cpc_codes"] = [_codes(j, None) for j in cpc_json]
    out["examiner_id"] = df["examiner_id"].map(normalize_examiner_id)
    json_names = [_json_name(a, b, c) for a, b, c in
                  zip(df["examiner_name_last"], df["examiner_name_first"], df["examiner_name_middle"])]
    meta_names = df["examiner_full_name"].map(normalize_examiner_name)
    out["examiner_name"] = [m if isinstance(m, str) else j for m, j in zip(meta_names, json_names)]
    out["art_unit"] = df["art_unit"].astype("string")
    hupd_au = (df["examiner_art_unit"] if "examiner_art_unit" in df else pd.Series(pd.NA, index=df.index))
    hupd_au = hupd_au.astype("string").str.replace(r"\.0$", "", regex=True)
    au = df["app_id"].map(patex_art_units or {}).astype("string").str.replace(r"\.0$", "", regex=True)
    out["art_unit_app"] = au.fillna(hupd_au).astype("string")
    out["family_id"] = df["app_id"].map(families).fillna("F" + df["app_id"])
    out["title"] = df["title"]
    out["abstract"] = df["abstract"]
    out["claims_text"] = df["claims"]
    out["claim1_text"] = df["claim1_text"]
    out["claim1_words"] = df["claim1_words"].astype("Float64")
    out["n_claims"] = df["n_claims"].astype("Int64")
    out["n_indep_claims"] = df["n_indep_claims"].astype("Int64")
    out["n_codes"] = out["ipc_codes"].map(len).astype("Int64")
    out["small_entity"] = df["small_entity_indicator"].map(_small_entity).astype("Float64")
    if foreign_priority_apps is not None:                                    # PatEx foreign_priority
        out["foreign_priority"] = df["app_id"].isin(foreign_priority_apps).astype(float).astype("Float64")
    else:                                                                    # HUPD `foreign` proxy
        out["foreign_priority"] = df["foreign"].map(lambda v: np.nan if v is None or pd.isna(v) else float(bool(v))).astype("Float64")
    if nst_apps is not None:                                                 # PatEx continuity type NST
        out["pct_371"] = df["app_id"].isin(nst_apps).astype(float).astype("Float64")
    else:
        out["pct_371"] = pd.Series([np.nan] * len(df), dtype="Float64")
    if patex_apps is not None:                                               # absent from PatEx: unknown, not 0
        for c, apps in (("pct_371", nst_apps), ("foreign_priority", foreign_priority_apps)):
            if apps is not None:
                out[c] = out[c].where(df["app_id"].isin(patex_apps), pd.NA)
    pg = df["earliest_pgpub_number"].map(normalize_pgpub)
    out["pgpub_number"] = pg.where(pg.notna(), df["publication_number"].map(normalize_pgpub))
    out["patent_number"] = df["patent_number"].map(normalize_patent)
    out["examiner_key"] = [examiner_key(n, i) for n, i in zip(out["examiner_name"], out["examiner_id"])]
    out["claim1_cancelled_in_pub"] = df["claim1_cancelled_in_pub"].astype(bool)
    out["claims_parse_ok"] = df["claims_parse_ok"].astype(bool)
    out["pct_371_text"] = df["description_head"].fillna("").str.contains(_PCT371_RE, case=False, regex=True).astype(int)

    sp = family_split(out[["app_id", "filing_date", "family_id"]])
    out["split"] = sp["split"].values
    conflict = sp["family_conflict"].values
    dropped = sp.loc[conflict, ["app_id", "family_id", "own_split", "split"]].reset_index(drop=True)
    sl = out.loc[~conflict, SLICE_REQUIRED + SLICE_EXTRA].reset_index(drop=True)
    return sl, dropped


G1_COLS = ["faom_type", "faom_date", "faom_mail_date", "restriction_before_faom", "g1_status"]


def make_labels(sl: pd.DataFrame, lab: pd.DataFrame, pop: pd.DataFrame, g1: pd.DataFrame | None = None):
    """Return (labels for all splits, yield table). Exclusions follow PLAN §3.4.

    g1: src.data.g1.faom_label output (PatEx transactions). When given, `y_faom3` is filled and applications whose
    first action on the merits is an allowance / Quayle action are added even without a CTNF in Lu (y_core NA).
    A usable y_faom3 needs g1_status 'ok', the claim-1 text, claim 1 not cancelled in the publication, and, for a
    CTNF first action, the application must have passed every core-label exclusion (its label comes from Lu)."""
    base = sl[["app_id", "split", "filing_date", "claim1_cancelled_in_pub"]].assign(
        has_claim1_text=sl["claim1_text"].notna().to_numpy())
    steps = []

    def step(name, d):
        row = {"step": name, "n": len(d)}
        for s in ("train", "val", "test"):
            row[f"n_{s}"] = int((d["split"] == s).sum())
        steps.append(row)

    step("slice applications", base)
    d = base.merge(lab, on="app_id", how="inner")
    step("with a non-final rejection (CTNF) in Lu et al.", d)
    d = d[~d["tie_first_ctnf"].astype(bool)]
    step("not two CTNFs on the earliest date", d)
    d = d[~d["ctfr_before_ctnf"].astype(bool)]
    step("no final rejection before the first CTNF", d)
    d = d[pd.to_datetime(d["first_ctnf_date"]) >= pd.to_datetime(d["filing_date"])]
    step("first CTNF not before filing", d)
    d = d[~d["claim1_cancelled_in_pub"].astype(bool)]
    step("claim 1 not cancelled in the publication", d)
    d = d[~d["c1_cancelled"].astype(bool)]        # the OA's claim 1 was cancelled: not the text we see
    step("claim 1 not cancelled at the first CTNF", d)
    d = d[d["has_claim1_text"].astype(bool)]      # parser found no claim 1 (unnumbered or odd format)
    step("claim 1 text found in the publication", d)

    dec = pop.set_index("app_id")["decision_as_of_2020"].astype(str).str.upper()
    granted = dec.map(lambda s: 1.0 if s.endswith("ACCEPTED") else (0.0 if s.endswith("REJECTED") else np.nan))
    d = d.assign(granted=d["app_id"].map(granted).astype("Float64"))
    flags = ["oa_flag_header_missing", "oa_flag_fp_missing", "oa_flag_fp_mismatch", "oa_flag_closing_missing",
             "oa_flag_102_no_rows", "oa_flag_103_no_rows"]
    d = d.assign(oa_flag_any=(d[flags].fillna(0).astype(int).sum(axis=1) > 0).astype(int),
                 y_faom3=pd.Series([pd.NA] * len(d), index=d.index, dtype="string"))
    for c in ("y102", "y103", "y102_app", "y103_app", "oa_flag_102_no_rows", "oa_flag_103_no_rows"):
        d[c] = d[c].astype("Int64")
    listed = d["c1_listed"].astype(bool)
    for c in ("y102", "y103"):                    # H2 versions: claim 1 not examined -> missing, not 0
        d[f"{c}_h2"] = d[c].where(listed, pd.NA).astype("Int64")
    for c in ("y103_multi", "y103_multi_lenient"):
        d[c] = pd.to_numeric(d[c], errors="coerce").astype("Int64")
    for c in G1_COLS:
        d[c] = pd.NA

    if g1 is not None:
        g = base.merge(g1, on="app_id", how="inner")
        step("G1: slice applications with PatEx transactions", g)
        first_merits = g["faom_type"].isin(["ctnf", "allowance", "quayle"])
        step("G1: first action on the merits is a CTNF, allowance or Quayle action", g[first_merits])
        ok = ((g["g1_status"] == "ok") & g["has_claim1_text"].astype(bool)
              & ~g["claim1_cancelled_in_pub"].astype(bool)
              & (g["faom_type"].isin(["allowance", "quayle"]) | g["app_id"].isin(set(d["app_id"]))))
        step("G1: usable first-action label y_faom3", g[ok])
        for r in steps[-2:]:              # test counts here would give the number of test 'none' labels
            r["n_test"] = np.nan
        gi = g.set_index("app_id")
        d["y_faom3"] = d["app_id"].map(gi.loc[ok.to_numpy(), "y_faom3"]).astype("string")
        for c in G1_COLS:
            d[c] = d["app_id"].map(gi[c]) if c in gi else pd.NA
        g = g.assign(**{c: pd.NA for c in G1_COLS if c not in g})
        extra = g[ok & ~g["app_id"].isin(set(d["app_id"]))][["app_id", "split", "y_faom3"] + G1_COLS]
        extra = extra.assign(granted=extra["app_id"].map(granted).astype("Float64"),
                             y_faom3=extra["y_faom3"].astype("string"))
        d = pd.concat([d, extra], ignore_index=True)
        for c in ("y102", "y103", "y102_app", "y103_app", "oa_flag_102_no_rows", "oa_flag_103_no_rows",
                  "y102_h2", "y103_h2", "y103_multi", "y103_multi_lenient", "oa_flag_any"):
            d[c] = d[c].astype("Int64")
    labels = d[LABELS_REQUIRED + LABELS_EXTRA].reset_index(drop=True)
    tv = d[d["split"] != "test"]                  # never count test labels
    core = tv["y_core"].isin(["102", "103only"])
    steps.append({"step": "core contrast: §102 or §103 only (train + val only)", "n": int(core.sum()),
                  "n_train": int((core & (tv["split"] == "train")).sum()),
                  "n_val": int((core & (tv["split"] == "val")).sum()), "n_test": np.nan})
    return labels, pd.DataFrame(steps)


def lock_test(labels: pd.DataFrame):
    test = labels["split"] == "test"
    return labels[~test].reset_index(drop=True), labels[test].reset_index(drop=True)
