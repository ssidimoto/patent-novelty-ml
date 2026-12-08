"""Build P1's contract files from the raw data (run scripts/extract_hupd_text.py first).

Writes
  data/processed/slice.parquet, labels.parquet (train+val), slice_dev.parquet, labels_dev.parquet
  data/locked/labels_test.parquet, oa_rows_test.parquet, citations_test.parquet   (never opened before the test run)
  data/eval_only/oa_rows.parquet, citations.parquet                               (train+val)
  reports/population_yield.csv, reports/label_yield.csv, reports/family_stats.csv

PatEx: if data/raw/patex/continuity_parents.csv (and optionally foreign_priority.csv) exist, families use
them; otherwise the fallback (identical normalised abstracts) is used. The choice is printed and saved.

Prints counts only: no label value of a test-split application is ever printed.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402
import pandas as pd  # noqa: E402

from src.data.build import make_slice, make_labels, lock_test  # noqa: E402
from src.data.eval_only import build_oa_rows, build_citations, split_lock  # noqa: E402
from src.data.families import (assign_families, continuity_links, duplicate_text_links,  # noqa: E402
                               foreign_priority_applications, foreign_priority_links, near_duplicate_text_links,
                               nst_applications)
from src.data.g1 import faom_label, first_action_on_merits  # noqa: E402
from src.data.labels import build_labels  # noqa: E402
from src.data.population import patex_exclusions  # noqa: E402
from src.data.ids import normalize_app_id  # noqa: E402

RAW, INTERIM = ROOT / "data" / "raw", ROOT / "data" / "interim"
# same rule as src.data.ids.normalize_app_id: drop a trailing ".0", keep digits, pad to 8
APP_SQL = "lpad(regexp_replace(regexp_replace(trim({c}), '\\.0+$', ''), '[^0-9]', '', 'g'), 8, '0')"
PROCESSED, LOCKED, EVAL = ROOT / "data" / "processed", ROOT / "data" / "locked", ROOT / "data" / "eval_only"
REPORTS = ROOT / "reports"
DEV_N, DEV_SEED = 500, 20261206


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_lu_cached(con):
    cache = INTERIM / "lu"
    cache.mkdir(parents=True, exist_ok=True)
    for name in ("office_actions", "rejections"):
        pq = cache / f"{name}.parquet"
        if not pq.exists():
            con.sql(f"COPY (SELECT * FROM read_csv('{RAW / 'lu' / (name + '.csv')}', all_varchar=true, header=true)) "
                    f"TO '{pq}' (FORMAT parquet)")
        con.sql(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM read_parquet('{pq}')")
    con.sql(f"CREATE OR REPLACE VIEW citations AS SELECT * FROM read_csv('{RAW / 'lu' / 'citations.csv'}', "
            f"all_varchar=true, header=true)")


def read_patex(con, name: str, pop: pd.DataFrame) -> pd.DataFrame | None:
    """Rows of data/raw/patex/<name>.csv for population applications (None if the file is absent)."""
    f = RAW / "patex" / f"{name}.csv"
    if not f.exists():
        return None
    con.register("pop_ids", pop[["app_id"]])
    df = con.sql(f"SELECT x.* FROM read_csv('{f}', all_varchar=true, header=true) x "
                 f"JOIN pop_ids p ON {APP_SQL.format(c='x.application_number')} = p.app_id").df()
    assert len(df), f"PatEx {name} joined 0 rows: check the application_number format"
    return df


def family_links(con, pop: pd.DataFrame, text: pd.DataFrame):
    """Returns (link sets, description, nst_apps or None, foreign_priority_apps or None)."""
    patex = RAW / "patex"
    links, source = [], []
    nst, fpa = None, None
    cont = patex / "continuity_parents.csv"
    if cont.exists():
        con.register("pop_ids", pop[["app_id"]])
        df = con.sql(f"SELECT c.* FROM read_csv('{cont}', all_varchar=true, header=true) c "
                     f"JOIN pop_ids p ON {APP_SQL.format(c='c.application_number')} = p.app_id").df()
        assert len(df), "PatEx continuity_parents joined 0 rows: check the application_number format"
        links.append(continuity_links(df))
        nst = nst_applications(df)
        source.append(f"PatEx continuity_parents ({len(df)} rows)")
        fp = patex / "foreign_priority.csv"
        if fp.exists():
            df = con.sql(f"SELECT f.* FROM read_csv('{fp}', all_varchar=true, header=true) f "
                         f"JOIN pop_ids p ON {APP_SQL.format(c='f.application_number')} = p.app_id").df()
            assert len(df), "PatEx foreign_priority joined 0 rows: check the application_number format"
            links.append(foreign_priority_links(df))
            fpa = foreign_priority_applications(df)
            source.append(f"PatEx foreign_priority ({len(df)} rows)")
    # kept even when PatEx is present (conservative: more grouping can only remove cross-split near-duplicates)
    links.append(duplicate_text_links(text, "abstract", min_chars=100))
    links.append(near_duplicate_text_links(text, "abstract", threshold=0.9, min_chars=100))
    source.append("identical normalised abstract (>= 100 chars) + abstract TF-IDF cosine >= 0.9")
    return links, "; ".join(source), nst, fpa


def main():
    for d in (PROCESSED, LOCKED, EVAL, REPORTS):
        d.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.sql("SET threads=12")
    log("loading Lu et al. tables")
    load_lu_cached(con)
    build_labels(con)
    pop = pd.read_parquet(INTERIM / "population.parquet")
    text = pd.read_parquet(INTERIM / "hupd_text.parquet")
    pop_yield = pd.read_csv(INTERIM / "population_yield.csv")
    cont_df, ad_df = read_patex(con, "continuity_parents", pop), read_patex(con, "application_data", pop)
    if cont_df is not None and ad_df is not None:            # PLAN §3.4: population rules checked on PatEx
        pop, steps = patex_exclusions(pop, cont_df, ad_df)
        pop_yield = pd.concat([pop_yield, steps.iloc[1:]], ignore_index=True)
        log("PatEx population checks: " + " | ".join(f"{a}: {b}" for a, b in zip(steps.step, steps.n)))
    con.register("pop_ids", pop[["app_id"]])
    lab = con.sql("SELECT l.* FROM labels_core l JOIN pop_ids USING (app_id)").df()
    log(f"population {len(pop)} | with a CTNF in Lu {len(lab)}")

    links, fam_source, nst, fpa = family_links(con, pop, text)
    fam = assign_families(pop.app_id, *links)
    sizes = pd.Series(fam).value_counts()
    log(f"families from: {fam_source} | families {len(sizes)} | multi-member {int((sizes > 1).sum())} "
        f"| apps in multi-member families {int(sizes[sizes > 1].sum())}")

    patex_apps, patex_au = None, None
    if ad_df is not None:                                    # application-level art unit (not Lu's first CTNF)
        ad = ad_df.assign(app_id=ad_df["application_number"].map(normalize_app_id))
        patex_apps = set(ad["app_id"])
        patex_au = ad.dropna(subset=["examiner_art_unit"]).set_index("app_id")["examiner_art_unit"].to_dict()
    sl, dropped = make_slice(pop, text, lab, fam, nst_apps=nst, foreign_priority_apps=fpa,
                             patex_apps=patex_apps, patex_art_units=patex_au)
    g1 = None
    tx = read_patex(con, "transactions", sl)
    if tx is not None:                                       # Gate G1: first action on the merits
        f = first_action_on_merits(tx)
        core = lab.assign(first_ctnf_date=pd.to_datetime(lab["first_ctnf_date"]))
        g1 = faom_label(f, core)
        log(f"G1: transactions for {f.app_id.nunique()} slice applications")
    labels, yld = make_labels(sl, lab, pop, g1=g1)
    trainval, test = lock_test(labels)
    assert not set(trainval.app_id) & set(test.app_id)
    assert set(trainval.split) <= {"train", "val"}

    sl.to_parquet(PROCESSED / "slice.parquet", index=False)
    trainval.to_parquet(PROCESSED / "labels.parquet", index=False)
    test.to_parquet(LOCKED / "labels_test.parquet", index=False)
    log(f"slice {len(sl)} (dropped for family conflicts: {len(dropped)}) | labels train+val {len(trainval)} "
        f"| locked test labels written")             # no count: minus the core test count it gives the test 'none's

    # dev subset (TEAM_WORKPLAN §2.5): ~500 A61B applications filed in 2011, with a label
    cand = sl[(sl.ipc_main == "A61B") & (sl.filing_date.dt.year == 2011) & sl.app_id.isin(trainval.app_id)]
    dev = cand.sample(n=min(DEV_N, len(cand)), random_state=DEV_SEED).sort_values("app_id")
    dev.to_parquet(PROCESSED / "slice_dev.parquet", index=False)
    trainval[trainval.app_id.isin(dev.app_id)].to_parquet(PROCESSED / "labels_dev.parquet", index=False)
    log(f"dev subset {len(dev)}")

    log("eval_only: office-action rows")
    ids = sl[["app_id", "split"]]
    oa_tv, oa_test = split_lock(build_oa_rows(con, ids))
    oa_tv.to_parquet(EVAL / "oa_rows.parquet", index=False)
    oa_test.to_parquet(LOCKED / "oa_rows_test.parquet", index=False)
    log(f"oa_rows train+val {len(oa_tv)} | locked {len(oa_test)}")
    log("eval_only: citations (scans the 2.4 GB CSV once)")
    ci_tv, ci_test = split_lock(build_citations(con, ids))
    ci_tv.to_parquet(EVAL / "citations.parquet", index=False)
    ci_test.to_parquet(LOCKED / "citations_test.parquet", index=False)
    log(f"citations train+val {len(ci_tv)} | locked {len(ci_test)}")

    pop_yield.to_csv(REPORTS / "population_yield.csv", index=False)
    yld.to_csv(REPORTS / "label_yield.csv", index=False)
    pd.DataFrame([{"source": fam_source, "families": len(sizes), "multi_member_families": int((sizes > 1).sum()),
                   "apps_in_multi_member": int(sizes[sizes > 1].sum()), "dropped_family_conflicts": len(dropped)}]
                 ).to_csv(REPORTS / "family_stats.csv", index=False)
    print(yld.to_string(index=False))


if __name__ == "__main__":
    main()
