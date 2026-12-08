"""The focal population (PLAN §3.4), selected from HUPD metadata.

Utility applications, originals (`continuation` = 0: no CON/CIP/DIV), pre-AIA
(`aia_first_to_file` == 'false'), main IPC subclass in the chosen set, filed 2011-01-01..2012-12-31.
PCT national-stage entries are kept (flagged later, `pct_371`).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.data.ids import normalize_app_id

DEFAULT_SUBCLASSES = ("A61B", "H04W")
START, END = "2011-01-01", "2012-12-31"

META_COLUMNS = [
    "application_number", "filing_date", "application_invention_type", "examiner_full_name",
    "examiner_art_unit", "small_entity_indicator", "aia_first_to_file", "publication_number",
    "earliest_pgpub_number", "earliest_pgpub_date", "patent_number", "patent_issue_date",
    "main_cpc_label", "cpc_labels", "main_ipcr_label", "ipcr_labels", "foreign", "continuation",
    "decision", "decision_as_of_2020", "appl_status_desc",
]


def load_metadata(path, columns=META_COLUMNS) -> pd.DataFrame:
    import pyarrow.feather as feather
    return feather.read_table(Path(path), columns=columns).to_pandas()


def select_population(meta: pd.DataFrame, subclasses=DEFAULT_SUBCLASSES, start=START, end=END):
    """Return (population, yield_table). The yield table counts rows left after each filter."""
    df = meta.copy()
    steps = [("all metadata rows", len(df))]
    fd = pd.to_datetime(df["filing_date"])
    df = df[(fd >= pd.Timestamp(start)) & (fd <= pd.Timestamp(end))]
    steps.append((f"filed {start}..{end}", len(df)))
    df = df[df["application_invention_type"].astype(str).str.lower() == "utility"]
    steps.append(("utility", len(df)))
    df = df[df["main_ipcr_label"].astype(str).str[:4].isin(subclasses)]
    steps.append((f"main IPC in {','.join(subclasses)}", len(df)))
    df = df[pd.to_numeric(df["continuation"], errors="coerce") == 0]
    steps.append(("original (continuation = 0)", len(df)))
    df = df[df["aia_first_to_file"].astype(str).str.lower() == "false"]
    steps.append(("pre-AIA (aia_first_to_file = false)", len(df)))
    df = df.assign(app_id=df["application_number"].map(normalize_app_id))
    df = df[df.app_id.notna()].drop_duplicates("app_id")
    steps.append(("valid, unique app_id", len(df)))
    df = df.assign(filing_date=pd.to_datetime(df["filing_date"]).astype("datetime64[ns]"),
                   ipc_main=df["main_ipcr_label"].astype(str).str[:4])
    return df.reset_index(drop=True), pd.DataFrame(steps, columns=["step", "n"])


def patex_exclusions(pop: pd.DataFrame, cont: pd.DataFrame, app_data: pd.DataFrame):
    """PLAN §3.4 population rules checked against PatEx: no CON/CIP/DIV parent, pre-AIA, regular utility.
    Applications absent from PatEx application_data are kept (cannot be checked) and counted.
    Returns (kept population, yield rows)."""
    from src.data.ids import normalize_app_id
    c = cont.assign(app=cont["application_number"].map(normalize_app_id))
    cont_apps = set(c.loc[c["continuation_type"].astype(str).str.strip().isin(["CON", "CIP", "DIV"]), "app"])
    a = app_data.assign(app=app_data["application_number"].map(normalize_app_id)).drop_duplicates("app").set_index("app")
    steps = [{"step": "population (HUPD filters)", "n": len(pop)}]
    d = pop[~pop["app_id"].isin(cont_apps)]
    steps.append({"step": "not a continuation, CIP or divisional in PatEx", "n": len(d)})
    aia = d["app_id"].map(a["aia_first_to_file"]).astype("string").str.strip().str.lower()
    d = d[~aia.isin(["1", "true", "y", "yes"]).to_numpy()]
    steps.append({"step": "pre-AIA in PatEx", "n": len(d)})
    typ = d["app_id"].map(a["application_type"]).astype("string").str.strip().str.upper()
    d = d[(typ.isna() | (typ == "REGULAR")).to_numpy()]
    steps.append({"step": "regular (non-provisional) application in PatEx", "n": len(d)})
    steps.append({"step": "of which not found in PatEx application_data", "n": int((~d["app_id"].isin(a.index)).sum())})
    return d.reset_index(drop=True), pd.DataFrame(steps)
