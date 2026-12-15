"""P2: R1 (Fleming familiarity) and R2 (atypicality, peculiarity) for every slice application.

    .venv/bin/python scripts/p2_build_classic_codes.py [--n-check 200] [--no-write]

Reads HUPD metadata (application_number, filing_date, date_application_published, ipcr_labels) and the slice
(app_id, filing_date, ipc_codes, ipc_main). No labels. Runs on slice_dev.parquet first (prints only), then on
slice.parquet, and writes data/processed/parts/classic_r1r2.parquet:
    app_id, fleming_comp_fam_mg, fleming_comp_fam_sg, fleming_comb_fam_mg, fleming_comb_fam_sg,
    cum_comb_usage (main-group level), atypicality, peculiarity, fleming_max_input_date (provenance).
Definitions and the as-of guarantee: src/classic/{codes,fleming,atypicality}.py.
"""
from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from itertools import chain
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.feather as pf
import pyarrow.parquet as pq
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.classic.atypicality import CooccurrenceNetwork, r2_features  # noqa: E402
from src.classic.codes import MainGroupParser, split_codes  # noqa: E402
from src.classic.fleming import FamiliarityIndex, familiarity_reference  # noqa: E402
from src.eval.leakage import check_as_of, check_feature_keys, check_no_outcome_columns, eval_only_columns  # noqa: E402

HUPD = ROOT / "data" / "raw" / "hupd" / "hupd_metadata_2022-02-22.feather"
PROC = ROOT / "data" / "processed"
OUT = PROC / "parts" / "classic_r1r2.parquet"
R2_CUTOFF = pd.Timestamp("2011-01-01")
TAU_YEARS = 5.0
FEATURES = ["fleming_comp_fam_mg", "fleming_comp_fam_sg", "fleming_comb_fam_mg", "fleming_comb_fam_sg",
            "cum_comb_usage", "atypicality", "peculiarity"]
PROV = "fleming_max_input_date"

T0 = time.perf_counter()


def log(msg: str) -> None:
    print(f"[{time.perf_counter() - T0:7.1f}s] {msg}", flush=True)


def load_prior(max_as_of: pd.Timestamp) -> pd.DataFrame:
    df = pf.read_table(HUPD, columns=["application_number", "filing_date", "date_application_published",
                                      "ipcr_labels"]).to_pandas()
    df = df.rename(columns={"application_number": "doc_id", "date_application_published": "pub_date"})
    log(f"HUPD metadata: {len(df):,} applications")
    steps = [
        ("duplicate application_number", df["doc_id"].duplicated()),
        ("missing filing or publication date", df["filing_date"].isna() | df["pub_date"].isna()),
    ]
    for name, bad in steps:
        log(f"  drop {int(bad.sum()):,} ({name})")
        df = df[~bad]
    bad = df["filing_date"] > df["pub_date"]
    log(f"  drop {int(bad.sum()):,} (filed after publication: inconsistent dates)")
    df = df[~bad]
    empty = df["ipcr_labels"].fillna("").str.strip() == ""
    by_year = pd.DataFrame({"year": df["pub_date"].dt.year, "empty": empty}).groupby("year")["empty"].agg(["mean", "size"])
    print("  empty ipcr_labels share by publication year:\n" + by_year.round(4).to_string())
    log(f"  drop {int(empty.sum()):,} (no IPC code; all 2005 publications are empty in HUPD)")
    df = df[~empty]
    late = df["pub_date"] >= max_as_of
    log(f"  drop {int(late.sum()):,} (published on/after the last focal filing date {max_as_of.date()}: never usable)")
    df = df[~late].reset_index(drop=True)
    df["codes"] = [split_codes(x) for x in df["ipcr_labels"]]
    df = df.drop(columns=["ipcr_labels"])
    log(f"prior set: {len(df):,} documents, published {df['pub_date'].min().date()} .. {df['pub_date'].max().date()},"
        f" filed {df['filing_date'].min().date()} .. {df['filing_date'].max().date()}")
    return df


def load_focal(name: str) -> pd.DataFrame:
    sl = pd.read_parquet(PROC / name, columns=["app_id", "filing_date", "ipc_codes", "ipc_main", "split"])
    sl["codes"] = [split_codes(c) for c in sl["ipc_codes"]]
    return sl


def rule_shares(code_lists, parser: MainGroupParser) -> pd.Series:
    c = Counter(parser.parse(x)[2] for codes in code_lists for x in codes)
    s = pd.Series(c, dtype=float)
    return (s / s.sum()).reindex(["unique", "parent", "tie", "fallback", "malformed"]).fillna(0.0)


def cross_check(focal: pd.DataFrame, prior: pd.DataFrame, level: str, idx_out: pd.DataFrame, n: int, seed: int):
    """Fast path vs the naive reference on n random focal applications (prior restricted per focal to the
    documents sharing a code with it: the others contribute nothing to any quantity)."""
    rng = np.random.default_rng(seed)
    pick = rng.choice(len(focal), size=min(n, len(focal)), replace=False)
    need = set().union(*[set(focal[level].iloc[i]) for i in pick])
    lens = prior[level].map(len).to_numpy()
    long = pd.DataFrame({"doc": np.repeat(np.arange(len(prior)), lens),
                         "code": list(chain.from_iterable(prior[level]))})
    long = long[long["code"].isin(need)]
    inv = long.groupby("code")["doc"].apply(np.asarray).to_dict()
    worst = 0.0
    for i in pick:
        docs = np.unique(np.concatenate([inv.get(c, np.array([], int)) for c in focal[level].iloc[i]] or [np.array([], int)]))
        sub = prior.iloc[docs]
        ref = familiarity_reference([focal[level].iloc[i]], [focal["filing_date"].iloc[i]], sub[level].tolist(),
                                    sub["filing_date"], sub["pub_date"], TAU_YEARS).iloc[0]
        got = idx_out.iloc[i]
        for c in ["comp_fam", "comb_fam", "comb_count"]:
            a, b = float(got[c]), float(ref[c])
            if not (np.isnan(a) and np.isnan(b)):
                worst = max(worst, abs(a - b) / max(1.0, abs(b)))
        ga, gb = got["max_input_date"], ref["max_input_date"]
        assert (pd.isna(ga) and pd.isna(gb)) or ga == gb, (level, i, ga, gb)
    assert worst < 1e-8, f"fast path differs from the reference ({level}): {worst}"
    log(f"  cross-check {level}: {len(pick)} focal applications, max relative difference {worst:.2e}")


def compute(focal: pd.DataFrame, parser, idx_sg, idx_mg, idx_sc, net, prior, n_check: int, tag: str):
    log(f"--- {tag}: {len(focal):,} focal applications ---")
    focal = focal.copy()
    focal["mg"] = [parser.main_groups(c) for c in focal["codes"]]
    focal["sc"] = [list(dict.fromkeys(x[:4] for x in c)) for c in focal["codes"]]
    t = focal["filing_date"]
    sg = idx_sg.compute(focal["codes"].tolist(), t)
    mg = idx_mg.compute(focal["mg"].tolist(), t)
    sc = idx_sc.compute(focal["sc"].tolist(), t)
    log("  Fleming done")
    r2 = r2_features(focal["mg"].tolist(), t, net, variance="foster")
    r2p = r2_features(focal["mg"].tolist(), t, net, variance="poisson")
    log("  R2 done")
    out = pd.DataFrame({
        "app_id": focal["app_id"].to_numpy(),
        "fleming_comp_fam_mg": mg["comp_fam"].to_numpy(),
        "fleming_comp_fam_sg": sg["comp_fam"].to_numpy(),
        "fleming_comb_fam_mg": mg["comb_fam"].to_numpy(),
        "fleming_comb_fam_sg": sg["comb_fam"].to_numpy(),
        "cum_comb_usage": mg["comb_count"].to_numpy(),
        "atypicality": r2["atypicality"].to_numpy(),
        "peculiarity": r2["peculiarity"].to_numpy(),
    })
    out[PROV] = pd.concat([mg["max_input_date"], sg["max_input_date"]], axis=1).max(axis=1).to_numpy()
    assert (out[PROV].isna() | (out[PROV] < focal["filing_date"].to_numpy())).all()

    # ---- report ----
    print(f"\n  NaN share per column ({tag}):\n" + out[FEATURES + [PROV]].isna().mean().round(4).to_string())
    print(f"\n  distribution ({tag}):\n" + out[FEATURES].describe(percentiles=[.1, .25, .5, .75, .9]).T.round(4).to_string())
    print(f"\n  zero share: comb_count sg {float((sg['comb_count'] == 0).mean()):.3f}, "
          f"mg {float((mg['comb_count'] == 0).mean()):.3f}; comp_fam_sg == 0: {float((sg['comp_fam'] == 0).mean()):.3f}")
    ng = r2["n_groups"]
    print(f"  main groups per focal: {ng.value_counts().sort_index().head(8).to_dict()}")
    two = ng >= 2
    print(f"  R2: <2 main groups (NaN by rule) {float((~two).mean()):.3f}; >=2 groups but no defined z "
          f"{float((two & r2['atypicality'].isna()).mean()):.4f}; >=2 groups with a never-co-occurred pair "
          f"{float(r2.loc[two, 'has_unseen_pair'].mean()):.3f} (z ~ -1 under footnote-17 sigma); "
          f"with an unseen group {float((r2.loc[two, 'n_unseen_groups'] > 0).mean()):.4f}; "
          f"peculiarity NaN among >=2 groups {float(r2.loc[two, 'peculiarity'].isna().mean()):.4f}")
    ok = r2["atypicality"].notna() & r2p["atypicality"].notna()
    if ok.sum() > 2:
        print(f"  atypicality foster vs poisson sigma: Spearman {spearmanr(r2.loc[ok, 'atypicality'], r2p.loc[ok, 'atypicality'])[0]:.3f}"
              f" (n = {int(ok.sum())})")
    # sanity: familiarity is higher where the focal's subclasses are crowded
    crowd = sc["comp_fam"]
    for c in ["fleming_comp_fam_mg", "fleming_comp_fam_sg"]:
        rho = spearmanr(out[c], crowd, nan_policy="omit")[0]
        print(f"  sanity: Spearman({c}, subclass-level familiarity) = {rho:.3f}")
    q = pd.qcut(crowd.rank(method="first"), 5, labels=False)
    print("  mean fleming_comp_fam_mg by subclass-crowdedness quintile: "
          + ", ".join(f"{v:.2f}" for v in out.groupby(q.to_numpy())["fleming_comp_fam_mg"].mean()))
    if focal["ipc_main"].nunique() > 1:
        print("  by main subclass:\n" + out.groupby(focal["ipc_main"].to_numpy())[FEATURES].mean().round(3).to_string())
    print("  Spearman correlations:\n" + out[FEATURES].corr(method="spearman").round(2).to_string())

    if n_check:
        cross_check(focal.assign(sg=focal["codes"]), prior.assign(sg=prior["codes"]), "sg", sg, n_check, 1)
        cross_check(focal, prior, "mg", mg, n_check, 2)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-check", type=int, default=200)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()

    dev = load_focal("slice_dev.parquet")
    full = load_focal("slice.parquet")
    assert full["filing_date"].min() >= R2_CUTOFF and dev["filing_date"].min() >= R2_CUTOFF
    prior = load_prior(max(full["filing_date"].max(), dev["filing_date"].max()))

    vocab_docs = prior.loc[prior["pub_date"] < R2_CUTOFF, "codes"]
    vocab = {c for codes in vocab_docs for c in codes}
    parser = MainGroupParser(vocab)
    log(f"main-group parser: vocabulary of {len(vocab):,} codes from {len(vocab_docs):,} documents published before {R2_CUTOFF.date()}")
    prior["mg"] = [parser.main_groups(c) for c in prior["codes"]]
    print("  parse rule shares (code occurrences):")
    print(pd.DataFrame({"prior set": rule_shares(prior["codes"], parser),
                        "slice codes": rule_shares(full["codes"], parser)}).round(4).to_string())
    print(f"  distinct: {prior['codes'].explode().nunique():,} codes, {prior['mg'].explode().nunique():,} main groups")

    idx_sg = FamiliarityIndex(prior["codes"].tolist(), prior["filing_date"], prior["pub_date"], TAU_YEARS)
    idx_mg = FamiliarityIndex(prior["mg"].tolist(), prior["filing_date"], prior["pub_date"], TAU_YEARS)
    idx_sc = FamiliarityIndex([list(dict.fromkeys(x[:4] for x in c)) for c in prior["codes"]],
                              prior["filing_date"], prior["pub_date"], TAU_YEARS)
    log("Fleming indices built")
    net = CooccurrenceNetwork(prior["mg"].tolist(), prior["pub_date"], cutoff=R2_CUTOFF)
    log(f"R2 network: {net.n_docs:,} documents published before {R2_CUTOFF.date()} (latest {net.max_input_date.date()}), "
        f"{net.G:,} main groups, {len(net.pair_keys):,} linked pairs, m = {net.m:,.0f}")

    compute(dev, parser, idx_sg, idx_mg, idx_sc, net, prior, min(args.n_check, 100), "slice_dev")
    out = compute(full, parser, idx_sg, idx_mg, idx_sc, net, prior, args.n_check, "slice")
    print("\n  train-split summary:\n" + out[full["split"].to_numpy() == "train"][FEATURES].describe().T.round(4).to_string())

    # ---- contract and leakage checks ----
    out = out[["app_id"] + FEATURES + [PROV]]
    assert len(out) == len(full) == 26810 and set(out["app_id"]) == set(full["app_id"])
    sl = pd.read_parquet(PROC / "slice.parquet", columns=["app_id", "filing_date", "first_ctnf_date", "split"])
    check_feature_keys(out, sl)
    check_no_outcome_columns(out, eval_only_columns(ROOT / "data" / "eval_only"),
                             set(pq.read_schema(PROC / "labels.parquet").names))
    res = check_as_of(out, sl)
    log(f"leakage checks passed: as_of verified on {res['verified_columns']}")
    if not args.no_write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        out.to_parquet(OUT, index=False)
        log(f"wrote {OUT.relative_to(ROOT)} ({len(out):,} rows, columns {list(out.columns)})")


if __name__ == "__main__":
    main()
