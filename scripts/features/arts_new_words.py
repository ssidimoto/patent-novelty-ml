"""P2 / R3: Arts, Hou & Gomez (2021) new word, new bigram, new keyword combination for the slice applications.

    .venv/bin/python scripts/features/arts_new_words.py --slice data/processed/slice_dev.parquet --out data/interim/arts/classic_r3_dev.parquet
    .venv/bin/python scripts/features/arts_new_words.py            # full slice, grants only -> data/processed/parts/classic_r3.parquet
    .venv/bin/python scripts/features/arts_new_words.py --corpus data/processed/corpus.parquet   # + prior application text

Prior corpus = US utility patents (Arts' Zenodo raw text, title + abstract + claims) issued before the filing date,
plus, only when --corpus is given, prior application text (pub_date before the filing date). Issue dates come from
the monotone patent-number -> issue-date map built on HUPD metadata (src.classic.arts.GrantDateMap).

One-time setup (Zenodo 10.5281/zenodo.3515985, CC BY-NC; ~7.4 GB download, ~44 GB extracted; all git-ignored):
    mkdir -p data/raw/arts && cd data/raw/arts
    for f in 0_Data_Description_Zenodo.pdf stopwords.txt symbols.txt greek.txt keywords.zip new_keywords.zip \\
             new_bigrams.zip patent_text_measures.zip; do
        curl -sL -o "$f" "https://zenodo.org/records/3515985/files/$f?download=1"; done
    curl -sL -o patent_txt_raw.zip "https://zenodo.org/records/3515985/files/patent%20txt%20raw.zip?download=1"
    mkdir -p x && unzip -q patent_txt_raw.zip -d x && mv "x/patent txt raw.csv" x/patent_txt_raw.txt
    unzip -q patent_text_measures.zip -d x            # only for the scale comparison printed at the end
    uv pip install --python .venv/bin/python nltk     # Snowball stemmer
Only stopwords/symbols/greek.txt and x/patent_txt_raw.txt feed the features; the other files serve validation.

Caches in data/interim/arts/ (git-ignored): focal terms of the full slice, and the encoded prior grants. The term
vocabulary is always the full slice's, so the dev run and the full run share one pass over the 40 GB raw text
(about 7.5 min on 14 workers).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.classic import arts  # noqa: E402
from src.eval import leakage  # noqa: E402

ARTS_DIR = ROOT / "data/raw/arts"
RAW_TXT = ARTS_DIR / "x" / "patent_txt_raw.txt"
CACHE = ROOT / "data/interim/arts"
FULL_SLICE = ROOT / "data/processed/slice.parquet"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def focal_terms(pp: arts.ArtsPreprocessor) -> pd.DataFrame:
    """app_id, filing_date, split, keywords, bigrams for the full slice (cached)."""
    f = CACHE / "focal_terms.pkl"
    if f.exists() and f.stat().st_mtime > FULL_SLICE.stat().st_mtime:
        return pd.read_pickle(f)
    s = pd.read_parquet(FULL_SLICE, columns=["app_id", "filing_date", "split", "title", "abstract", "claims_text"])
    terms = [pp.doc_terms(r.title, r.abstract, r.claims_text) for r in s.itertuples()]
    out = s[["app_id", "filing_date", "split"]].assign(keywords=[k for k, _ in terms], bigrams=[b for _, b in terms])
    out.to_pickle(f)
    return out


def encoded_grants(pp, vocab, gmap: arts.GrantDateMap, max_number: int, n_jobs: int) -> dict:
    """Arts' raw text of patents numbered <= max_number, encoded on the focal vocabulary (cached)."""
    f = CACHE / f"grants_le{max_number}_v{vocab.n_words}_b{len(vocab.bigrams)}.npz"
    if f.exists():
        z = np.load(f)
        out = {k: z[k] for k in z.files}
        out["dates"] = gmap.upper(out["numbers"])  # always from the current map, never from the cache
        return out
    log(f"scanning {RAW_TXT.name} (patents <= {max_number}) with {n_jobs} workers")
    numbers, wcsr, bcsr, stats = arts.scan_arts_raw(RAW_TXT, pp, vocab, max_number, n_jobs=n_jobs)
    log(f"scanned: {stats}")
    order = np.argsort(numbers, kind="stable")
    numbers = numbers[order]
    assert (np.diff(numbers) > 0).all(), "duplicate patent numbers in Arts' raw text"
    wcsr, bcsr = arts.reorder_csr(wcsr, order), arts.reorder_csr(bcsr, order)
    out = dict(numbers=numbers, dates=gmap.upper(numbers), w_indptr=wcsr[0], w_indices=wcsr[1],
               b_indptr=bcsr[0], b_indices=bcsr[1])
    np.savez(f, **out)
    return out


def encoded_apps(pp, vocab, corpus_path: Path, valid_until, n_jobs: int, batch_rows: int = 5_000) -> dict:
    """Prior US applications from corpus.parquet (P3), streamed in batches: rows with text, `is_prior_art` if that
    flag exists (the examiner-independent neighbourhood corpus; `is_docket`-only rows are examiner-selected), and
    pub_date before the latest filing date. Dated by publication."""
    import pyarrow.parquet as pq
    pf = pq.ParquetFile(corpus_path)
    names = set(pf.schema_arrow.names)
    text_cols = [c for c in ("title", "abstract", "claims_text") if c in names]
    flags = [c for c in ("is_prior_art", "has_text") if c in names]
    t_max = pd.Timestamp(valid_until)
    dates = []

    def batches():
        for b in pf.iter_batches(batch_size=batch_rows, columns=["pub_date"] + text_cols + flags):
            d = b.to_pandas()
            keep = d["pub_date"].notna() & (d["pub_date"] < t_max)
            for c in flags:
                keep &= d[c].fillna(False).astype(bool)
            d = d[keep]
            if len(d) == 0:
                continue
            dates.append(d["pub_date"].to_numpy().astype("datetime64[D]"))
            cols = [d[c].tolist() if c in d else [None] * len(d) for c in ("title", "abstract", "claims_text")]
            yield list(zip(*cols))

    wcsr, bcsr = arts.encode_texts(batches(), pp, vocab, n_jobs=n_jobs)
    dts = np.concatenate(dates) if dates else np.zeros(0, "datetime64[D]")
    assert len(dts) == len(wcsr[0]) - 1
    return dict(dates=dts, w_indptr=wcsr[0], w_indices=wcsr[1], b_indptr=bcsr[0], b_indices=bcsr[1])


def describe(df: pd.DataFrame, cols, by="split") -> pd.DataFrame:
    rows = []
    for g, d in df.groupby(by):
        for c in cols:
            v = d[c]
            rows.append({by: g, "column": c, "n": len(v), "mean": v.mean(), "median": v.median(),
                         "p90": v.quantile(0.9), "max": v.max(), "share_zero": (v == 0).mean(),
                         "share_nan": v.isna().mean()})
    return pd.DataFrame(rows)


def arts_reference_scale(sl_ids: set) -> pd.DataFrame:
    """Arts' own measures for granted patents *filed* 2011-2012 (HUPD filing dates), slice applications excluded.
    Aggregates only, for scale: never joined to the feature file."""
    import pyarrow.feather as feather
    m = feather.read_table(ROOT / "data/raw/hupd/hupd_metadata_2022-02-22.feather",
                           columns=["application_number", "patent_number", "filing_date"]).to_pandas()
    m = m[(m["filing_date"] >= "2011-01-01") & (m["filing_date"] < "2013-01-01") & m["patent_number"].notna()]
    m = m[~m["application_number"].astype(str).isin(sl_ids)]
    nums = set(pd.to_numeric(m["patent_number"], errors="coerce").dropna().astype(np.int64))
    ptm = pd.read_csv(ARTS_DIR / "x" / "patent_text_measures.txt",
                      usecols=["patent", "new_word", "new_bigram", "new_word_comb"])
    ptm = ptm[pd.to_numeric(ptm["patent"], errors="coerce").isin(nums)]
    return ptm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slice", type=Path, default=FULL_SLICE)
    ap.add_argument("--out", type=Path, default=ROOT / "data/processed/parts/classic_r3.parquet")
    ap.add_argument("--corpus", type=Path, default=None,
                    help="add prior application text from this corpus.parquet (default: grants only)")
    ap.add_argument("--n-jobs", type=int, default=12)
    args = ap.parse_args()
    t0 = time.time()
    CACHE.mkdir(parents=True, exist_ok=True)

    pp = arts.ArtsPreprocessor.from_arts_dir(ARTS_DIR)
    ft = focal_terms(pp)
    log(f"focal terms: {len(ft)} applications")
    vocab = arts.Vocab.from_terms(zip(ft["keywords"], ft["bigrams"]))
    log(f"focal vocabulary: {vocab.n_words} keywords, {len(vocab.bigrams)} bigrams")

    target = pd.read_parquet(args.slice, columns=["app_id", "filing_date"])
    sl = pd.read_parquet(FULL_SLICE, columns=["app_id", "filing_date", "first_ctnf_date", "split"])
    assert target["app_id"].isin(ft["app_id"]).all(), "target applications must belong to the full slice"
    ft_t = ft[ft["app_id"].isin(target["app_id"])].reset_index(drop=True)
    exact_from, valid_until = ft["filing_date"].min(), ft["filing_date"].max()

    gmap = arts.GrantDateMap.from_hupd(ROOT / "data/raw/hupd/hupd_metadata_2022-02-22.feather")
    log(f"grant-date map: {len(gmap.numbers)} known numbers, {gmap.monotonicity_violations} monotonicity violation(s)")
    max_number = gmap.cutoff_number(valid_until)
    g = encoded_grants(pp, vocab, gmap, max_number, args.n_jobs)
    keep = g["dates"] < np.datetime64(valid_until, "D")
    assert keep.all(), "every encoded grant must predate the latest filing date"
    apps = None
    if args.corpus is not None:
        assert args.corpus.exists(), f"{args.corpus} not found"
        apps = encoded_apps(pp, vocab, args.corpus, valid_until, n_jobs=args.n_jobs)
    elif (ROOT / "data/processed/corpus.parquet").exists():
        log("note: data/processed/corpus.parquet exists but --corpus was not given: grants only")
    sources = "grants" + (" + applications" if apps is not None else " only")
    log(f"prior corpus: {len(g['numbers'])} grants" + (f" + {len(apps['dates'])} applications" if apps else ""))

    dates, wcsr, bcsr = g["dates"], (g["w_indptr"], g["w_indices"]), (g["b_indptr"], g["b_indices"])
    if apps is not None:
        dates, wcsr, bcsr = arts.merge_prior_parts([
            (dates, wcsr, bcsr),
            (apps["dates"], (apps["w_indptr"], apps["w_indices"]), (apps["b_indptr"], apps["b_indices"]))])

    keys = np.unique(np.concatenate([vocab.pair_keys(vocab.word_ids(k, strict=True)) for k in ft_t["keywords"]]))
    log(f"focal keyword pairs to resolve: {len(keys)}")
    idx = arts.build_first_seen_index(vocab, keys, dates, wcsr, bcsr, exact_from=exact_from, valid_until=valid_until,
                                      n_jobs=args.n_jobs)
    log("first-seen index built")

    rows = [dict(app_id=r.app_id, **idx.count_new(r.keywords, r.bigrams, r.filing_date)) for r in ft_t.itertuples()]
    out = pd.DataFrame(rows)
    out["arts_max_input_date"] = pd.to_datetime(out["arts_max_input_date"])
    out = out[["app_id"] + arts.ARTS_COLUMNS + ["arts_max_input_date"]]
    for c in arts.ARTS_COLUMNS:
        out[c] = out[c].astype(np.int64)

    # leakage checks (src/eval/leakage.py)
    label_cols = set(pd.read_parquet(ROOT / "data/processed/labels.parquet").columns)
    eval_cols = leakage.eval_only_columns(ROOT / "data/eval_only")
    leakage.check_no_outcome_columns(out, eval_cols, label_cols)
    leakage.check_feature_keys(out, sl)
    res = leakage.check_as_of(out, sl)
    log(f"leakage checks passed; as_of verified on {res['verified_columns']}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(args.out, index=False)
    log(f"wrote {args.out} ({len(out)} rows; prior = {sources})")

    rep = out.merge(sl[["app_id", "split"]], on="app_id")
    pd.set_option("display.width", 200)
    print(describe(rep, arts.ARTS_COLUMNS).round(3).to_string(index=False))
    lag = (pd.to_datetime(rep["app_id"].map(sl.set_index("app_id")["filing_date"])) - rep["arts_max_input_date"]).dt.days
    print(f"filing date - arts_max_input_date (days): min {lag.min()}, median {lag.median()}, max {lag.max()}")
    ref = arts_reference_scale(set(sl["app_id"].astype(str)))
    print(f"Arts' own measures, granted patents filed 2011-2012 (n={len(ref)}, aggregates only):")
    print(ref[["new_word", "new_bigram", "new_word_comb"]].describe(percentiles=[.5, .9]).round(2).to_string())
    print("share zero:", (ref[["new_word", "new_bigram", "new_word_comb"]] == 0).mean().round(3).to_dict())
    log(f"done in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
