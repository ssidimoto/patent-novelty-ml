"""R3: Arts, Hou & Gomez (2021) "new word", "new bigram", "new keyword combination" (PLAN §4.1 R3).

Source. Arts S., Hou J., Gomez J.C. (2021), Natural language processing to identify the creation and impact
of new technologies in patent text: code, data, and new measures. Research Policy 50(2) 104144, §3.
Data description (Zenodo 10.5281/zenodo.3515985, `0_Data_Description_Zenodo.pdf`, pp. 1-4) and code
(github.com/sam-arts/respol_patents_code: `step_01_concatenate_patents.py`,
`new_word/step_02_clean_concatenated_patents.py`, `new_ngram/step_02_clean_concatenated_patents_extract_n_gram.py`,
`new_*/step_05_*.py`).

What is copied exactly from their code
- Text = ' ' + title + ' ' + abstract + ' ' + claims, stripped and lowercased.
- Greek-letter variants (`greek.txt`, columns 2..n-1 -> last column) and symbols (`symbols.txt` -> ' ') are
  replaced *after* lowercasing, in file order (so their upper-case patterns never fire: kept as in their code);
  then '.sub.' and '.sup.' are deleted.
- Tokens: regex ``[a-z0-9][a-z0-9-]*[a-z0-9]+|[a-z0-9]``.
- Keywords (unigrams): unique tokens; drop 1-character tokens, stopwords (NLTK English + their 32k common-word
  list `stopwords.txt`) and tokens that are numeric once hyphens are removed; Snowball-stem (NLTK, English);
  then drop stems that are 1 character long, stopwords, or "roman numerals" (``[mdcxvi]+[a-z]`` full match).
- Bigrams: consecutive *raw* tokens (stopwords and numbers break adjacency), both passing `checkword`
  (len > 1, not a stopword, not numeric, not roman on the raw token); then both words are stemmed.
- Keyword combinations: all unordered pairs of the patent's keywords, wherever they occur.

What differs, and why (see the R3 rows of DECISIONS.md, 2026-12-15)
- "New" = absent from every prior document dated strictly before the focal filing date t_i (`as_of_date`).
  Prior grants are dated by their *issue* date (text public on that day), not ordered by filing date as in Arts.
- No corpus-wide "appears in only one patent" filter: Arts computed it over 1969-2018, i.e. with future patents
  and the focal application's own later grant, which would make the feature depend on the outcome.
- The focal text is the application as published (HUPD), not the granted text.

Every measure function takes `as_of_date` and asserts that every dated input it uses predates it.
"""
from __future__ import annotations

import itertools as it
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9-]*[a-z0-9]+|[a-z0-9]")
ROMAN_RE = re.compile(r"[mdcxvi]+[a-z]")

# NLTK English stopwords. NLTK 3.5 (2020, used by Arts) had 179 entries, NLTK 3.10 has 198; every entry that
# differs contains an apostrophe, which the token regex can never produce. The effective set is therefore the
# apostrophe-free entries below, identical in both versions (checked in tests when NLTK data is installed).
NLTK_ENGLISH_STOPWORDS = frozenset("""
a about above after again against ain all am an and any are aren as at be because been before being below
between both but by can couldn d did didn do does doesn doing don down during each few for from further had
hadn has hasn have haven having he her here hers herself him himself his how i if in into is isn it its itself
just ll m ma me mightn more most mustn my myself needn no nor not now o of off on once only or other our ours
ourselves out over own re s same shan she should shouldn so some such t than that the their theirs them
themselves then there these they this those through to too under until up ve very was wasn we were weren what
when where which while who whom why will with won wouldn y you your yours yourself yourselves
""".split())

ARTS_COLUMNS = ["arts_new_word", "arts_new_bigram", "arts_new_word_comb"]


def is_roman(token: str) -> bool:
    """Arts' `checkRoman`: full match of ``[mdcxvi]+[a-z]`` (note: also true for e.g. 'mix', 'civil')."""
    return ROMAN_RE.fullmatch(token) is not None


def _is_numeric(token: str) -> bool:
    return token.replace("-", "").isnumeric()


def load_replacements(arts_dir: Path | str) -> list[tuple[str, str]]:
    """Greek-letter and symbol replacements, parsed exactly as in Arts' step_02 (greek first, then symbols)."""
    arts_dir = Path(arts_dir)
    out: list[tuple[str, str]] = []
    with open(arts_dir / "greek.txt", encoding="utf-8") as fh:
        fh.readline()
        for line in fh:
            toks = line.strip().split(",")
            for tok in toks[1:-1]:
                if tok != "-":
                    out.append((tok, toks[-1]))
    with open(arts_dir / "symbols.txt", encoding="utf-8") as fh:
        for line in fh:
            for tok in line.strip().split(","):
                out.append((tok, " "))
    if any(src == "" for src, _ in out):  # str.replace('', ' ') would space out every character
        raise ValueError("empty replacement pattern in greek.txt/symbols.txt")
    return out


def load_common_words(arts_dir: Path | str) -> list[str]:
    """Arts' manual list of very common non-technical words (`stopwords.txt`, 32,253 lines in the Zenodo file)."""
    with open(Path(arts_dir) / "stopwords.txt", encoding="utf-8") as fh:
        return [line.strip() for line in fh]


@dataclass
class ArtsPreprocessor:
    """Arts' cleaning pipeline. `stem` defaults to NLTK's Snowball (English) stemmer, memoized."""

    stopwords: frozenset
    replacements: list[tuple[str, str]] = field(default_factory=list)
    stemmer: object | None = None
    _cache: dict = field(default_factory=dict, repr=False)
    max_cache: int = 2_000_000  # stem-cache bound (worker memory on the 40 GB corpus)

    @classmethod
    def from_arts_dir(cls, arts_dir: Path | str = "data/raw/arts") -> "ArtsPreprocessor":
        stop = frozenset(NLTK_ENGLISH_STOPWORDS | set(load_common_words(arts_dir)))
        return cls(stopwords=stop, replacements=load_replacements(arts_dir))

    def stem(self, token: str) -> str:
        s = self._cache.get(token)
        if s is None:
            if self.stemmer is None:
                from nltk.stem.snowball import SnowballStemmer
                self.stemmer = SnowballStemmer("english")
            s = self.stemmer.stem(token)
            if len(self._cache) >= self.max_cache:  # bound worker memory on the 40 GB corpus
                self._cache.clear()
            self._cache[token] = s
        return s

    def clean(self, text: str) -> str:
        line = text.strip().lower()
        for src, dst in self.replacements:
            line = line.replace(src, dst)
        return line.replace(".sub.", "").replace(".sup.", "")

    def tokens(self, text: str) -> list[str]:
        return TOKEN_RE.findall(self.clean(text))

    def checkword(self, w: str) -> bool:
        return len(w) > 1 and w not in self.stopwords and not _is_numeric(w) and not is_roman(w)

    def keywords_from_tokens(self, tokens: Iterable[str]) -> set[str]:
        stop = self.stopwords
        raw = {t for t in set(tokens) if len(t) > 1 and t not in stop and not _is_numeric(t)}
        stems = {self.stem(t) for t in raw}
        return {s for s in stems if len(s) > 1 and s not in stop and not is_roman(s)}

    def bigrams_from_tokens(self, tokens: list[str]) -> set[tuple[str, str]]:
        ok = [self.checkword(t) for t in tokens]
        grams = {(a, b) for a, b, oa, ob in zip(tokens, tokens[1:], ok, ok[1:]) if oa and ob}
        return {(self.stem(a), self.stem(b)) for a, b in grams}

    def doc_terms(self, title: str | None, abstract: str | None, claims: str | None):
        """(keyword set, bigram set) of one document; text concatenated as in Arts' step_01."""
        text = " ".join(" " + x for x in (title, abstract, claims) if isinstance(x, str) and x)
        toks = self.tokens(text)
        return self.keywords_from_tokens(toks), self.bigrams_from_tokens(toks)


def keyword_pairs(keywords: Iterable[str]) -> set[tuple[str, str]]:
    """Unordered keyword pairs, each stored as (smaller, larger)."""
    return set(it.combinations(sorted(set(keywords)), 2))


# ---------------------------------------------------------------------------------------------------------------
# Reference implementation: exact set logic on a small dated corpus (toy tests, spot checks of the scaled path).
# ---------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Doc:
    """One prior document: its date (grant: issue date; application: publication date) and its terms."""

    date: pd.Timestamp
    keywords: frozenset
    bigrams: frozenset = frozenset()


def select_prior(docs: Iterable[Doc], as_of_date) -> list[Doc]:
    """The caller's filter: documents dated strictly before `as_of_date`. The measures assert it again."""
    t = pd.Timestamp(as_of_date)
    return [d for d in docs if pd.Timestamp(d.date) < t]


def _assert_before(dates, as_of_date, what: str) -> None:
    """Every non-missing date must be strictly before as_of_date."""
    t = np.datetime64(pd.Timestamp(as_of_date), "D")
    if isinstance(dates, np.ndarray) and np.issubdtype(dates.dtype, np.datetime64):
        d = dates.astype("datetime64[D]")
    else:
        d = pd.to_datetime(pd.Series(list(dates), dtype=object)).to_numpy().astype("datetime64[D]")
    bad = d[~np.isnat(d) & (d >= t)]
    assert len(bad) == 0, f"{what}: {len(bad)} input(s) dated on/after as_of_date {t} (e.g. {bad[0]})"


def new_words(focal_keywords, prior_docs: list[Doc], as_of_date) -> int:
    """Number of the focal keywords that appear in no prior document."""
    _assert_before([d.date for d in prior_docs], as_of_date, "new_words")
    seen = set().union(*(d.keywords for d in prior_docs)) if prior_docs else set()
    return len(set(focal_keywords) - seen)


def new_bigrams(focal_bigrams, prior_docs: list[Doc], as_of_date) -> int:
    """Number of the focal bigrams (consecutive keywords) that appear in no prior document."""
    _assert_before([d.date for d in prior_docs], as_of_date, "new_bigrams")
    seen = set().union(*(d.bigrams for d in prior_docs)) if prior_docs else set()
    return len(set(focal_bigrams) - seen)


def new_word_combs(focal_keywords, prior_docs: list[Doc], as_of_date) -> int:
    """Number of unordered pairs of focal keywords that no prior document contains together."""
    _assert_before([d.date for d in prior_docs], as_of_date, "new_word_combs")
    focal = set(focal_keywords)
    seen: set = set()
    for d in prior_docs:
        seen |= keyword_pairs(focal & set(d.keywords))
    return len(keyword_pairs(focal) - seen)


def arts_measures(focal_keywords, focal_bigrams, prior_docs: list[Doc], as_of_date) -> dict:
    """The three R3 measures plus provenance (`arts_max_input_date` = latest prior document date)."""
    _assert_before([d.date for d in prior_docs], as_of_date, "arts_measures")
    return {
        "arts_new_word": new_words(focal_keywords, prior_docs, as_of_date),
        "arts_new_bigram": new_bigrams(focal_bigrams, prior_docs, as_of_date),
        "arts_new_word_comb": new_word_combs(focal_keywords, prior_docs, as_of_date),
        "arts_max_input_date": max((pd.Timestamp(d.date) for d in prior_docs), default=pd.NaT),
    }


# ---------------------------------------------------------------------------------------------------------------
# Grant dates: US utility patent numbers are issued in order, so number -> issue date is monotone.
# ---------------------------------------------------------------------------------------------------------------
class GrantDateMap:
    """Upper bound on a utility patent's issue date from its number, using known (number, issue date) pairs.

    upper(n) = issue date of the smallest known number >= n. Numbers are issued in increasing order, so patent n
    was issued on or before that date. Equivalently, n counts as prior to t iff n <= N(t), the largest known number
    issued before t. A record that breaks monotonicity is a data error: it is counted, and the dates are replaced by
    their forward cumulative maximum. That repair only ever moves a date *later*, so a patent can be treated as
    issued later than it was (it then drops out of the prior corpus) but never earlier (no leakage).
    Numbers above the largest known number get NaT (unknown).
    """

    def __init__(self, numbers, dates):
        d = pd.DataFrame({"n": np.asarray(numbers, dtype=np.int64), "d": pd.to_datetime(dates)})
        d = d.dropna().sort_values(["n", "d"]).drop_duplicates("n")
        n, dt = d["n"].to_numpy(), d["d"].to_numpy().astype("datetime64[D]")
        self.monotonicity_violations = int((np.diff(dt.astype(np.int64)) < 0).sum())
        self.numbers, self.dates = n, np.maximum.accumulate(dt.astype(np.int64)).astype("datetime64[D]")

    @classmethod
    def from_hupd(cls, path="data/raw/hupd/hupd_metadata_2022-02-22.feather") -> "GrantDateMap":
        import pyarrow.feather as feather
        m = feather.read_table(path, columns=["patent_number", "patent_issue_date"]).to_pandas()
        num = pd.to_numeric(m["patent_number"], errors="coerce")  # drops 'H...' (SIR) numbers
        ok = num.notna() & m["patent_issue_date"].notna()
        return cls(num[ok].astype(np.int64), m.loc[ok, "patent_issue_date"])

    def upper(self, numbers) -> np.ndarray:
        pos = np.searchsorted(self.numbers, np.asarray(numbers, dtype=np.int64), side="left")
        out = np.full(len(pos), np.datetime64("NaT"), dtype="datetime64[D]")
        ok = pos < len(self.numbers)
        out[ok] = self.dates[pos[ok]]
        return out

    def cutoff_number(self, as_of_date) -> int:
        """N(t): the largest known number whose (bounded) issue date is before t; 0 if none."""
        i = np.searchsorted(self.dates, np.datetime64(pd.Timestamp(as_of_date), "D"), side="left")
        return int(self.numbers[i - 1]) if i > 0 else 0


# ---------------------------------------------------------------------------------------------------------------
# Scaled implementation: first-seen dates of the focal terms in a large dated prior corpus.
# ---------------------------------------------------------------------------------------------------------------
@dataclass
class Vocab:
    """Integer ids for the focal keywords and bigrams. Only focal terms need tracking in the prior corpus."""

    words: dict
    bigrams: dict

    @classmethod
    def from_terms(cls, terms: Iterable[tuple[set, set]]) -> "Vocab":
        w: set = set()
        b: set = set()
        for kw, bg in terms:
            w |= kw
            b |= bg
        return cls({x: i for i, x in enumerate(sorted(w))}, {x: i for i, x in enumerate(sorted(b))})

    @property
    def n_words(self) -> int:
        return len(self.words)

    def word_ids(self, keywords, strict: bool = False) -> np.ndarray:
        if strict:
            return np.array(sorted(self.words[x] for x in keywords), dtype=np.int32)
        return np.array(sorted(self.words[x] for x in keywords if x in self.words), dtype=np.int32)

    def bigram_ids(self, bigrams, strict: bool = False) -> np.ndarray:
        if strict:
            return np.array(sorted(self.bigrams[x] for x in bigrams), dtype=np.int32)
        return np.array(sorted(self.bigrams[x] for x in bigrams if x in self.bigrams), dtype=np.int32)

    def pair_keys(self, word_ids: np.ndarray) -> np.ndarray:
        """Keys a * n_words + b (a < b) of all pairs of the given (sorted, unique) word ids."""
        ids = np.asarray(word_ids, dtype=np.int64)
        i, j = np.triu_indices(len(ids), 1)
        return ids[i] * self.n_words + ids[j]


def to_csr(id_lists: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    indptr = np.zeros(len(id_lists) + 1, dtype=np.int64)
    indptr[1:] = np.cumsum([len(x) for x in id_lists])
    indices = np.concatenate(id_lists).astype(np.int32) if id_lists else np.zeros(0, np.int32)
    return indptr, indices


def _first_rows(indptr: np.ndarray, indices: np.ndarray, n_terms: int) -> np.ndarray:
    """For each term id, the first row (rows are date-sorted) that contains it; -1 if none."""
    first = np.full(n_terms, -1, dtype=np.int64)
    if len(indices) == 0:
        return first
    ids, pos = np.unique(indices, return_index=True)
    first[ids] = np.searchsorted(indptr, pos, side="right") - 1
    return first


_PAIR_G: dict = {}


def _pair_task(chunk_ids: list[int]) -> np.ndarray:
    import scipy.sparse as sp
    g = _PAIR_G
    indptr, indices, bounds, keys, nv = g["indptr"], g["indices"], g["bounds"], g["keys"], g["nv"]
    first = np.full(len(keys), np.iinfo(np.int32).max, dtype=np.int32)
    for c in chunk_ids:
        s, e = bounds[c], bounds[c + 1]
        a, b = indptr[s], indptr[e]
        if b - a == 0:
            continue
        x = sp.csr_matrix((np.ones(b - a, dtype=np.int32), indices[a:b], indptr[s:e + 1] - a), shape=(e - s, nv))
        co = (x.T @ x).tocoo()
        up = co.row < co.col
        k = co.row[up].astype(np.int64) * nv + co.col[up]
        k = k[np.isin(k, keys, assume_unique=True)]
        pos = np.searchsorted(keys, k)
        first[pos] = np.minimum(first[pos], c)
    return first


def _chunk_bounds(dates: np.ndarray, exact_from, chunk_rows: int) -> np.ndarray:
    """Row boundaries of date-sorted rows. Before `exact_from` chunks are plain blocks of `chunk_rows`; from it on
    a chunk never mixes two dates, so a pair first seen in such a chunk has an exact first date."""
    n = len(dates)
    t0 = np.datetime64(pd.Timestamp(exact_from), "D")
    split = int(np.searchsorted(dates, t0, side="left"))
    b = list(range(0, split, chunk_rows))
    if split < n:
        starts = np.flatnonzero(np.r_[True, dates[split + 1:] != dates[split:-1]]) + split
        for s, e in zip(starts, list(starts[1:]) + [n]):
            b.extend(range(int(s), int(e), chunk_rows))
    b.append(n)
    return np.array(sorted(set(b)), dtype=np.int64)


@dataclass
class FirstSeenIndex:
    """Earliest prior date of every focal keyword, bigram and keyword pair (NaT: not seen in the prior corpus).

    Valid for as_of dates in [exact_from, valid_until]: the corpus holds every prior document dated before
    `valid_until`, and pair dates are exact from `exact_from` on (before it they are only known to be earlier).
    """

    vocab: Vocab
    word_first: np.ndarray
    bigram_first: np.ndarray
    pair_keys: np.ndarray
    pair_first: np.ndarray
    doc_dates: np.ndarray  # sorted unique dates of the prior documents
    exact_from: pd.Timestamp
    valid_until: pd.Timestamp

    def count_new(self, keywords, bigrams, as_of_date) -> dict:
        t = pd.Timestamp(as_of_date)
        assert self.exact_from <= t <= self.valid_until, f"as_of {t.date()} outside the index's validity range"
        t64 = np.datetime64(t, "D")
        wid = self.vocab.word_ids(keywords, strict=True)
        bid = self.vocab.bigram_ids(bigrams, strict=True)
        keys = self.vocab.pair_keys(wid)
        pos = np.searchsorted(self.pair_keys, keys)
        assert len(keys) == 0 or (pos.max() < len(self.pair_keys) and (self.pair_keys[pos] == keys).all()), \
            "focal pair missing from the index"
        out = {}
        for name, d in (("arts_new_word", self.word_first[wid]), ("arts_new_bigram", self.bigram_first[bid]),
                        ("arts_new_word_comb", self.pair_first[pos])):
            seen = ~np.isnat(d) & (d < t64)
            # Restates the filter above, so it cannot fire. The real as-of guards are the build-time assertion
            # (no indexed document dated on/after valid_until) and the validity-range assertion at the top.
            _assert_before(d[seen], t, name)
            out[name] = int((~seen).sum())
        prior = self.doc_dates[self.doc_dates < t64]
        out["arts_max_input_date"] = pd.Timestamp(prior.max()) if len(prior) else pd.NaT
        _assert_before([out["arts_max_input_date"]], t, "arts_max_input_date")
        return out


def build_first_seen_index(vocab: Vocab, focal_pair_keys: np.ndarray, dates: np.ndarray,
                           word_csr: tuple[np.ndarray, np.ndarray], bigram_csr: tuple[np.ndarray, np.ndarray],
                           exact_from, valid_until, chunk_rows: int = 20_000, n_jobs: int = 1) -> FirstSeenIndex:
    """First-seen dates of the focal terms in a prior corpus given as date-sorted rows (one row per document).

    `dates` must be sorted ascending and strictly before `valid_until` (asserted): the index never holds a document
    dated on/after the latest as_of date it will serve.
    """
    dates = np.asarray(dates).astype("datetime64[D]")
    assert not np.isnat(dates).any(), "prior documents need a date"
    assert (np.diff(dates.astype(np.int64)) >= 0).all(), "rows must be sorted by date"
    _assert_before(dates[-1:], valid_until, "build_first_seen_index")
    keys = np.unique(np.asarray(focal_pair_keys, dtype=np.int64))

    def to_dates(rows):
        out = np.full(len(rows), np.datetime64("NaT"), dtype="datetime64[D]")
        out[rows >= 0] = dates[rows[rows >= 0]]
        return out

    word_first = to_dates(_first_rows(*word_csr, vocab.n_words))
    bigram_first = to_dates(_first_rows(*bigram_csr, len(vocab.bigrams)))

    bounds = _chunk_bounds(dates, exact_from, chunk_rows)
    n_chunks = len(bounds) - 1
    _PAIR_G.update(indptr=word_csr[0], indices=word_csr[1], bounds=bounds, keys=keys, nv=vocab.n_words)
    tasks = [list(x) for x in np.array_split(np.arange(n_chunks), max(1, min(n_chunks, 4 * n_jobs)))]
    first = np.full(len(keys), np.iinfo(np.int32).max, dtype=np.int32)
    try:
        if n_jobs > 1:
            import multiprocessing as mp
            with mp.get_context("fork").Pool(n_jobs) as pool:
                for f in pool.imap_unordered(_pair_task, tasks):
                    np.minimum(first, f, out=first)
        else:
            for t in tasks:
                np.minimum(first, _pair_task(t), out=first)
    finally:
        _PAIR_G.clear()
    pair_first = np.full(len(keys), np.datetime64("NaT"), dtype="datetime64[D]")
    hit = first < np.iinfo(np.int32).max
    pair_first[hit] = dates[bounds[first[hit] + 1] - 1]  # the chunk's last (= latest) date
    return FirstSeenIndex(vocab, word_first, bigram_first, keys, pair_first, np.unique(dates),
                          pd.Timestamp(exact_from), pd.Timestamp(valid_until))


def reorder_csr(csr: tuple[np.ndarray, np.ndarray], order: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Rows of a CSR (indptr, indices) taken in the given order."""
    indptr, indices = csr
    lens = np.diff(indptr)[order]
    new_ptr = np.zeros(len(order) + 1, dtype=np.int64)
    new_ptr[1:] = np.cumsum(lens)
    starts = indptr[:-1][order]
    # gather: for each new row, its old start offset repeated over its length, plus 0..len-1
    rep = np.repeat(starts - new_ptr[:-1], lens)
    return new_ptr, indices[np.arange(new_ptr[-1], dtype=np.int64) + rep]


# ---------------------------------------------------------------------------------------------------------------
# Arts' raw text (Zenodo `patent txt raw.zip` -> CSV `patent,title,abstract,claims`, one record per line).
# Quotes and commas are not token characters, so tokenizing the line after "number," yields exactly the tokens of
# Arts' ' ' + title + ' ' + abstract + ' ' + claims: no CSV parsing is needed.
# ---------------------------------------------------------------------------------------------------------------
_SCAN_G: dict = {}


def _scan_task(task: tuple[str, int, int, int]):
    path, start, end, max_number = task
    pp, vocab = _SCAN_G["pp"], _SCAN_G["vocab"]
    words, bigrams = vocab.words, vocab.bigrams
    nums, wrows, brows = [], [], []
    st = {"lines": 0, "kept": 0, "above_max": 0, "non_numeric_id": 0}
    with open(path, "rb") as fh:
        if start > 0:
            fh.seek(start - 1)
            fh.readline()  # finish the line that straddles `start` (it belongs to the previous task)
        pos = fh.tell()
        while pos < end:
            line = fh.readline()
            if not line:
                break
            pos += len(line)
            st["lines"] += 1
            comma = line.find(b",")
            num = line[:comma]
            if not num.isdigit():
                st["non_numeric_id"] += 1  # header line
                continue
            n = int(num)
            if n > max_number:
                st["above_max"] += 1
                continue
            toks = pp.tokens(line[comma + 1:].decode("utf-8", errors="replace"))
            kw = pp.keywords_from_tokens(toks)
            bg = pp.bigrams_from_tokens(toks)
            nums.append(n)
            wrows.append(np.array(sorted(words[w] for w in kw if w in words), dtype=np.int32))
            brows.append(np.array(sorted(bigrams[b] for b in bg if b in bigrams), dtype=np.int32))
            st["kept"] += 1
    return np.array(nums, dtype=np.int64), to_csr(wrows), to_csr(brows), st


def scan_arts_raw(path, pp: ArtsPreprocessor, vocab: Vocab, max_number: int, n_jobs: int = 8, n_tasks: int = 96):
    """Encode every patent numbered <= max_number in Arts' raw text on the focal vocabulary.

    Returns (patent numbers, word-id CSR, bigram-id CSR, line statistics). Rows are in file order.
    """
    import multiprocessing as mp
    size = Path(path).stat().st_size
    cuts = np.linspace(0, size, n_tasks + 1).astype(np.int64)
    tasks = [(str(path), int(a), int(b), int(max_number)) for a, b in zip(cuts[:-1], cuts[1:])]
    _SCAN_G.update(pp=pp, vocab=vocab)
    results = {}
    try:
        with mp.get_context("fork").Pool(n_jobs) as pool:
            for i, r in enumerate(pool.imap(_scan_task, tasks)):
                results[i] = r
    finally:
        _SCAN_G.clear()
    parts = [results[i] for i in range(len(tasks))]
    numbers = np.concatenate([p[0] for p in parts])
    stats = {k: sum(p[3][k] for p in parts) for k in parts[0][3]}

    def cat(j):
        ptrs, inds, off = [np.zeros(1, np.int64)], [], 0
        for p in parts:
            ip, ix = p[j]
            ptrs.append(ip[1:] + off)
            inds.append(ix)
            off += len(ix)
        return np.concatenate(ptrs), np.concatenate(inds)

    return numbers, cat(1), cat(2), stats


# ---------------------------------------------------------------------------------------------------------------
# Other dated prior text (e.g. HUPD applications, dated by publication) and merging prior sources by date.
# ---------------------------------------------------------------------------------------------------------------
_ENC_G: dict = {}


def _encode_task(records: list[tuple]):
    pp, vocab = _ENC_G["pp"], _ENC_G["vocab"]
    w, b = [], []
    for title, abstract, claims in records:
        kw, bg = pp.doc_terms(title, abstract, claims)
        w.append(vocab.word_ids(kw))
        b.append(vocab.bigram_ids(bg))
    return to_csr(w), to_csr(b)


def concat_csr(parts: list[tuple[np.ndarray, np.ndarray]]) -> tuple[np.ndarray, np.ndarray]:
    ptrs, inds, off = [np.zeros(1, np.int64)], [], 0
    for ip, ix in parts:
        ptrs.append(np.asarray(ip[1:], dtype=np.int64) + off)
        inds.append(np.asarray(ix, dtype=np.int32))
        off += len(ix)
    return np.concatenate(ptrs), (np.concatenate(inds) if inds else np.zeros(0, np.int32))


def encode_texts(batches: Iterable[list[tuple]], pp: ArtsPreprocessor, vocab: Vocab, n_jobs: int = 1):
    """Encode (title, abstract, claims) records on the focal vocabulary. Returns (word CSR, bigram CSR) in input
    order. `batches` is an iterable of record lists, so a large corpus can be streamed."""
    _ENC_G.update(pp=pp, vocab=vocab)
    try:
        if n_jobs > 1:
            import multiprocessing as mp
            with mp.get_context("fork").Pool(n_jobs) as pool:
                res = list(pool.imap(_encode_task, batches))
        else:
            res = [_encode_task(b) for b in batches]
    finally:
        _ENC_G.clear()
    return concat_csr([r[0] for r in res]), concat_csr([r[1] for r in res])


def merge_prior_parts(parts: list[tuple[np.ndarray, tuple, tuple]]):
    """Merge several dated prior sources, each (dates, word CSR, bigram CSR), into one date-sorted corpus."""
    dates = np.concatenate([np.asarray(p[0]).astype("datetime64[D]") for p in parts])
    wcsr = concat_csr([p[1] for p in parts])
    bcsr = concat_csr([p[2] for p in parts])
    order = np.argsort(dates, kind="stable")
    return dates[order], reorder_csr(wcsr, order), reorder_csr(bcsr, order)
