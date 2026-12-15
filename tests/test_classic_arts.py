"""R3 (Arts, Hou & Gomez 2021) toy tests: every expected value below is computed by hand in the comments."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.classic.arts import (
    ArtsPreprocessor, Doc, FirstSeenIndex, GrantDateMap, NLTK_ENGLISH_STOPWORDS, Vocab, arts_measures,
    build_first_seen_index, is_roman, keyword_pairs, new_bigrams, new_word_combs, new_words, select_prior, to_csr,
)

ARTS_DIR = Path(__file__).resolve().parents[1] / "data" / "raw" / "arts"


class PluralStemmer:
    """Hand-checkable stand-in for Snowball: drop one trailing 's'."""

    def stem(self, w):
        return w[:-1] if w.endswith("s") else w


def toy_pp():
    return ArtsPreprocessor(stopwords=frozenset({"a", "the", "of", "and", "said", "comprising"}),
                            replacements=[(".alpha.", "alpha")], stemmer=PluralStemmer())


# ---------------------------------------------------------------- preprocessing (Arts' step_02, by hand)

def test_tokens_regex_and_cleaning():
    pp = toy_pp()
    # lower -> '.alpha.' -> 'alpha'; '.sub.' removed; regex keeps inner hyphens, drops punctuation
    assert pp.tokens("A Wall-Mounted .alpha.-valve, CO.sub.2 and 3-D!") == \
        ["a", "wall-mounted", "alpha-valve", "co2", "and", "3-d"]


def test_keywords_by_hand():
    pp = toy_pp()
    toks = ["the", "valves", "valve", "12", "3-4", "x", "springs", "mix", "of"]
    # drop stopwords (the, of), numeric-after-hyphen-removal (12, 3-4), 1-char (x);
    # stem: valves->valve, springs->spring; then drop roman 'mix' ([mdcxvi]+[a-z])
    assert pp.keywords_from_tokens(toks) == {"valve", "spring"}


def test_bigrams_need_adjacent_keywords():
    pp = toy_pp()
    toks = pp.tokens("said rotating shafts of the motor, comprising 2 gear wheels")
    # 'said'/'of'/'the'/'comprising'/'2' break adjacency: only (rotating, shafts) and (gear, wheels) survive
    assert pp.bigrams_from_tokens(toks) == {("rotating", "shaft"), ("gear", "wheel")}


def test_roman_check_is_arts_quirk():
    assert is_roman("mix") and is_roman("civil") and is_roman("xi")
    assert not is_roman("valve") and not is_roman("x")


def test_doc_terms_concatenates_title_abstract_claims():
    pp = toy_pp()
    kw, bg = pp.doc_terms("Laser valves", "A laser", "1. The valve of claim 1")
    assert kw == {"laser", "valve", "claim"}
    assert bg == {("laser", "valve")}   # no bigram across the title/abstract boundary: 'valves' 'a' 'laser'


def test_keyword_pairs():
    assert keyword_pairs({"b", "a", "c"}) == {("a", "b"), ("a", "c"), ("b", "c")}


# ---------------------------------------------------------------- the three measures on a 4-document corpus

D = [
    Doc(pd.Timestamp("2009-01-06"), frozenset({"valv", "spring"}), frozenset({("valv", "spring")})),
    Doc(pd.Timestamp("2010-03-02"), frozenset({"valv", "piston", "seal"}), frozenset({("piston", "seal")})),
    Doc(pd.Timestamp("2011-05-03"), frozenset({"laser", "valv"}), frozenset({("laser", "valv")})),
    Doc(pd.Timestamp("2011-06-07"), frozenset({"graphen", "seal"}), frozenset({("graphen", "seal")})),
]
FOCAL_KW = {"valv", "piston", "laser", "graphen"}
FOCAL_BG = {("laser", "valv"), ("valv", "piston"), ("graphen", "laser")}


def test_measures_by_hand():
    t = "2011-06-07"                     # filing date = D4's date: D4 is NOT prior
    prior = select_prior(D, t)
    assert [d.date for d in prior] == [D[0].date, D[1].date, D[2].date]
    # words seen before t: valv, spring, piston, seal, laser -> new: graphen
    assert new_words(FOCAL_KW, prior, t) == 1
    # 6 focal pairs; seen together before t: (piston, valv) in D2, (laser, valv) in D3 -> 4 new
    assert new_word_combs(FOCAL_KW, prior, t) == 4
    # bigrams are ordered: (laser, valv) seen in D3; (valv, piston) never ((piston, seal) differs); (graphen, laser) never
    assert new_bigrams(FOCAL_BG, prior, t) == 2
    m = arts_measures(FOCAL_KW, FOCAL_BG, prior, t)
    assert m["arts_max_input_date"] == pd.Timestamp("2011-05-03")


def test_as_of_term_first_seen_on_or_after_t_is_new():
    # 'graphen' first appears in D4 (2011-06-07). Filed that same day: new. Filed a day later: old.
    assert new_words(FOCAL_KW, select_prior(D, "2011-06-07"), "2011-06-07") == 1
    assert new_words(FOCAL_KW, select_prior(D, "2011-06-08"), "2011-06-08") == 0
    # the words are all old a day later, but D4 holds no focal pair: still 4 new combinations
    assert new_word_combs(FOCAL_KW, select_prior(D, "2011-06-08"), "2011-06-08") == 4
    # filed on D3's date: laser is new too (2 new words), only (piston, valv) is old (5 new pairs), 3 new bigrams
    m = arts_measures(FOCAL_KW, FOCAL_BG, select_prior(D, "2011-05-03"), "2011-05-03")
    assert (m["arts_new_word"], m["arts_new_word_comb"], m["arts_new_bigram"]) == (2, 5, 3)


def test_as_of_assertion_rejects_future_input():
    with pytest.raises(AssertionError):
        new_words(FOCAL_KW, D, "2011-06-07")          # D4 is dated on t
    with pytest.raises(AssertionError):
        arts_measures(FOCAL_KW, FOCAL_BG, D[:3], "2011-05-03")   # D3 is dated on t


# ---------------------------------------------------------------- scaled index == reference

def _scaled(docs, focal, as_ofs, chunk_rows, n_jobs=1):
    vocab = Vocab.from_terms([(kw, bg) for kw, bg in focal])
    docs = sorted(docs, key=lambda d: d.date)
    dates = np.array([d.date for d in docs], dtype="datetime64[D]")
    wcsr = to_csr([vocab.word_ids(d.keywords) for d in docs])
    bcsr = to_csr([vocab.bigram_ids(d.bigrams) for d in docs])
    keys = np.concatenate([vocab.pair_keys(vocab.word_ids(kw)) for kw, _ in focal])
    valid_until = max(pd.Timestamp(t) for t in as_ofs)
    keep = dates < np.datetime64(valid_until, "D")
    wcsr = (wcsr[0][: keep.sum() + 1], wcsr[1][: wcsr[0][keep.sum()]])
    bcsr = (bcsr[0][: keep.sum() + 1], bcsr[1][: bcsr[0][keep.sum()]])
    idx = build_first_seen_index(vocab, keys, dates[keep], wcsr, bcsr, exact_from=min(pd.Timestamp(t) for t in as_ofs),
                                 valid_until=valid_until, chunk_rows=chunk_rows, n_jobs=n_jobs)
    return idx


@pytest.mark.parametrize("chunk_rows", [1, 2, 50])
def test_scaled_index_matches_reference_on_toy(chunk_rows):
    as_ofs = ["2011-05-03", "2011-06-07", "2011-06-08"]
    idx = _scaled(D, [(FOCAL_KW, FOCAL_BG)], as_ofs, chunk_rows)
    assert isinstance(idx, FirstSeenIndex)
    for t in as_ofs:
        ref = arts_measures(FOCAL_KW, FOCAL_BG, select_prior(D, t), t)
        assert idx.count_new(FOCAL_KW, FOCAL_BG, t) == ref


def test_scaled_index_matches_reference_random():
    rng = np.random.default_rng(0)
    alphabet = [f"w{i}" for i in range(12)]

    def rand_doc(date):
        kw = frozenset(rng.choice(alphabet, size=rng.integers(1, 6), replace=False))
        seq = list(rng.choice(sorted(kw), size=3))
        return Doc(pd.Timestamp(date), kw, frozenset(zip(seq, seq[1:])))

    days = pd.date_range("2010-12-01", "2011-02-01", freq="D")
    docs = [rand_doc(days[i]) for i in rng.integers(0, len(days), 40)]
    focal = [(set(d.keywords), set(d.bigrams)) for d in (rand_doc(days[0]) for _ in range(8))]
    as_ofs = [days[i] for i in rng.integers(20, len(days), 8)]
    for chunk_rows in (1, 3, 7):
        idx = _scaled(docs, focal, as_ofs, chunk_rows)
        for (kw, bg), t in zip(focal, as_ofs):
            assert idx.count_new(kw, bg, t) == arts_measures(kw, bg, select_prior(docs, t), t)


def test_index_refuses_as_of_outside_validity():
    idx = _scaled(D, [(FOCAL_KW, FOCAL_BG)], ["2011-06-07"], 2)
    with pytest.raises(AssertionError):
        idx.count_new(FOCAL_KW, FOCAL_BG, "2011-06-08")   # documents dated 2011-06-07 were not indexed
    with pytest.raises(AssertionError):
        build_first_seen_index(Vocab.from_terms([(FOCAL_KW, FOCAL_BG)]), np.zeros(0, np.int64),
                               np.array(["2011-06-07"], dtype="datetime64[D]"), to_csr([np.zeros(0, np.int32)]),
                               to_csr([np.zeros(0, np.int32)]), "2011-06-07", "2011-06-07")


# ---------------------------------------------------------------- patent number -> issue date

def test_grant_date_map_monotone_upper_bound():
    m = GrantDateMap([100, 110, 120], ["2010-01-05", "2010-01-12", "2010-01-19"])
    assert m.monotonicity_violations == 0
    up = m.upper([95, 100, 105, 120, 121])
    # 95 and 100 issued no later than 2010-01-05; 105 between 100 and 110 -> no later than 110's date
    assert list(up[:4]) == list(np.array(["2010-01-05", "2010-01-05", "2010-01-12", "2010-01-19"],
                                         dtype="datetime64[D]"))
    assert np.isnat(up[4])
    assert m.cutoff_number("2010-01-12") == 100 and m.cutoff_number("2010-01-13") == 110
    assert m.cutoff_number("2010-01-01") == 0


def test_grant_date_map_counts_and_absorbs_a_bad_record():
    # 115 dated before 110: a data error. The repair may only move dates later, never earlier (no leakage):
    # upper(n) >= the recorded date of every known number, and upper() stays non-decreasing.
    nums, recorded = [100, 110, 115, 120], ["2010-01-05", "2010-01-12", "2010-01-03", "2010-01-19"]
    m = GrantDateMap(nums, recorded)
    assert m.monotonicity_violations == 1
    up = m.upper(nums)
    assert (up >= np.array(recorded, dtype="datetime64[D]")).all()
    assert (np.diff(up.astype(np.int64)) >= 0).all()
    # 115 is lifted to 110's date (2010-01-12); 110 keeps its own date instead of being pulled down to 01-03
    assert list(up) == list(np.array(["2010-01-05", "2010-01-12", "2010-01-12", "2010-01-19"], dtype="datetime64[D]"))


# ---------------------------------------------------------------- Arts' files (skipped when not downloaded)

@pytest.mark.skipif(not (ARTS_DIR / "stopwords.txt").exists(), reason="Arts Zenodo files not downloaded")
def test_arts_files_load():
    pp = ArtsPreprocessor.from_arts_dir(ARTS_DIR)
    assert len(pp.stopwords) > 32_000 and "claim" in pp.stopwords and "the" in pp.stopwords
    assert ("&agr;", "alpha") in pp.replacements and ("&deg;", " ") in pp.replacements


def test_embedded_nltk_stopwords_match_nltk():
    corpus = pytest.importorskip("nltk.corpus")
    try:
        words = corpus.stopwords.words("english")
    except LookupError:
        pytest.skip("NLTK stopwords corpus not downloaded")
    assert {w for w in words if "'" not in w} == set(NLTK_ENGLISH_STOPWORDS)


# ---------------------------------------------------------------- scanning Arts' raw CSV in byte ranges

def test_scan_arts_raw_byte_ranges(tmp_path):
    from src.classic.arts import scan_arts_raw
    pp = toy_pp()
    csv = tmp_path / "raw.csv"
    csv.write_bytes(b"patent,title,abstract,claims\r\n"
                    b"100,LASER VALVES,\"A laser, valve\",\r\n"
                    b"101,Gear wheels,the spring,\"1. A gear wheel, said spring\"\r\n"
                    b"250,Graphene seals,x,y\r\n")
    vocab = Vocab.from_terms([({"laser", "valve", "spring", "gear"}, {("laser", "valve"), ("gear", "wheel")})])
    for n_tasks in (1, 3, 17, 60):              # many tasks -> most boundaries fall inside lines
        nums, (wp, wi), (bp, bi), st = scan_arts_raw(csv, pp, vocab, max_number=200, n_jobs=2, n_tasks=n_tasks)
        assert list(nums) == [100, 101] and st["above_max"] == 1 and st["non_numeric_id"] == 1
        w = [sorted(k for k, v in vocab.words.items() if v in wi[wp[i]:wp[i + 1]]) for i in range(2)]
        b = [sorted(k for k, v in vocab.bigrams.items() if v in bi[bp[i]:bp[i + 1]]) for i in range(2)]
        assert w == [["laser", "valve"], ["gear", "spring"]]
        # tokens 'laser valves a laser valve': (laser, valves) and (laser, valve) both stem to (laser, valve);
        # in record 101 '1', 'a', 'said' break adjacency, so (wheel, said) and (said, spring) are not bigrams
        assert b == [[("laser", "valve")], [("gear", "wheel")]]


# ---------------------------------------------------------------- grants + applications merged by date

def test_two_prior_sources_merged_by_date_match_reference():
    from src.classic.arts import encode_texts, merge_prior_parts
    pp = toy_pp()
    # source 1 ("grants"): D1..D4 above. Source 2 ("applications", dated by publication), raw text:
    apps = [("2011-01-04", ("Graphen", "graphen seals", "")),           # graphen before every focal date
            ("2011-06-07", ("Laser pistons", "", "1. A laser piston"))]  # published on the focal date: not prior
    focal = [(FOCAL_KW, FOCAL_BG)]
    vocab = Vocab.from_terms(focal)
    g_dates = np.array([d.date for d in D], dtype="datetime64[D]")
    g = (g_dates, to_csr([vocab.word_ids(d.keywords) for d in D]), to_csr([vocab.bigram_ids(d.bigrams) for d in D]))
    a_w, a_b = encode_texts([[r for _, r in apps]], pp, vocab)
    a = (np.array([d for d, _ in apps], dtype="datetime64[D]"), a_w, a_b)
    dates, wcsr, bcsr = merge_prior_parts([g, a])
    assert (np.diff(dates.astype(np.int64)) >= 0).all()
    t = "2011-06-07"
    keep = int((dates < np.datetime64(t)).sum())
    idx = build_first_seen_index(vocab, vocab.pair_keys(vocab.word_ids(FOCAL_KW)), dates[:keep],
                                 (wcsr[0][:keep + 1], wcsr[1][:wcsr[0][keep]]),
                                 (bcsr[0][:keep + 1], bcsr[1][:bcsr[0][keep]]), t, t)
    app_docs = [Doc(pd.Timestamp(d), frozenset(pp.doc_terms(*r)[0]), frozenset(pp.doc_terms(*r)[1])) for d, r in apps]
    ref = arts_measures(FOCAL_KW, FOCAL_BG, select_prior(D + app_docs, t), t)
    # by hand: the 2011-01-04 application makes 'graphen' old -> 0 new words (was 1 with grants only);
    # it holds no other focal word, so pairs stay 4 new; bigrams unchanged (2)
    assert (ref["arts_new_word"], ref["arts_new_word_comb"], ref["arts_new_bigram"]) == (0, 4, 2)
    assert idx.count_new(FOCAL_KW, FOCAL_BG, t) == ref
