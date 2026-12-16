"""R1: Fleming (2001) familiarity, adapted. Pure functions of code lists and dates; no labels.

For a focal application i filed at tᵢ (the as-of date) with distinct codes Jᵢ at one granularity:

    I_ij = Σ_k 1[k uses j] · exp(−(tᵢ − t_k)/τ)            component familiarity of code j
    F_i  = sqrt( (1/|Jᵢ|) Σ_{j∈Jᵢ} I_ij )                    `comp_fam` (Tan 2023: unfamiliarity = −F)
    R_i  = Σ_k 1[codes(k) = Jᵢ] · exp(−(tᵢ − t_k)/τ)         `comb_fam` (identical de-duplicated code set)
    C_i  = Σ_k 1[codes(k) = Jᵢ]                               `comb_count` (cumulative combination usage)

Prior set: documents k **published strictly before tᵢ** (pub_k < tᵢ); ages use their filing dates t_k
(Fleming dates both sides by application; Tan used the grant date of k). Ages in days / 365.25; τ = 5 years.
Codes never used before tᵢ contribute I_ij = 0 to the mean. R and C are not square-rooted (worked example in tests/test_classic_fleming.py:
R = 0.3679, C = 1); F is. The caller passes de-duplicated code lists at one granularity
(subgroup = full code, main group = `MainGroupParser.main_groups`).

As-of guarantee. `FamiliarityIndex` asserts at build time that filing ≤ publication for every prior document,
selects with `searchsorted(side="left")` on the publication day (so pub == tᵢ is excluded), and `compute`
asserts that the latest publication date of any document it used (`max_input_date`) is < tᵢ for every focal
application. Hence every input (publication and filing date) predates the as-of date.

Speed. Per granularity, (key, publication day) pairs are sorted once with a running sum of exp((t_k − t₀)/τ);
a query is two binary searches: I_ij = exp(−(tᵢ − t₀)/τ) · (cs[hi] − cs[lo]).
"""
from __future__ import annotations

from collections.abc import Sequence
from itertools import chain

import numpy as np
import pandas as pd

DAYS_PER_YEAR = 365.25
SHIFT = np.int64(1 << 20)          # day numbers (since 1970) must stay below this (~ year 4840)
COMB_SEP = "\x1f"


def to_days(dates) -> np.ndarray:
    d = pd.to_datetime(pd.Series(dates))
    if d.isna().any():
        raise ValueError("dates must not be missing")
    return d.to_numpy().astype("datetime64[D]").astype(np.int64)


def days_to_dates(days: np.ndarray) -> pd.Series:
    """Day numbers -> datetime64[ns]; negative values (the 'none' sentinel) -> NaT."""
    days = np.asarray(days, dtype=np.int64)
    out = pd.to_datetime(np.where(days >= 0, days, 0).astype("datetime64[D]")).astype("datetime64[ns]")
    return pd.Series(out).where(days >= 0)


def comb_key(codes) -> str:
    return COMB_SEP.join(sorted(set(codes)))


class DatedKeyIndex:
    """Sorted (key, publication day) with a running sum of exp((t_k − origin)/τ) for decayed window sums."""

    def __init__(self, key_ids: np.ndarray, pub_day: np.ndarray, filing_day: np.ndarray, tau_days: float,
                 origin_day: int):
        key_ids = np.asarray(key_ids, dtype=np.int64)
        pub_day = np.asarray(pub_day, dtype=np.int64)
        if len(pub_day) and (pub_day.min() < 0 or pub_day.max() >= SHIFT):
            raise ValueError("publication days out of range")
        comp = key_ids * SHIFT + pub_day
        order = np.argsort(comp, kind="stable")
        self.comp = comp[order]
        self.pub = pub_day[order]
        w = np.exp((np.asarray(filing_day, dtype=np.float64)[order] - origin_day) / tau_days)
        self.cs = np.concatenate([[0.0], np.cumsum(w)])
        self.tau_days, self.origin_day = float(tau_days), int(origin_day)

    def query(self, key_ids: np.ndarray, as_of_day: np.ndarray):
        """For each (key, as-of day): decayed sum and count over documents with pub < as-of, and the latest
        such publication day (-1 if none). Unknown keys (id < 0) give 0 / 0 / -1."""
        key_ids = np.asarray(key_ids, dtype=np.int64)
        as_of_day = np.asarray(as_of_day, dtype=np.int64)
        known = key_ids >= 0
        k = np.where(known, key_ids, 0)
        lo = np.searchsorted(self.comp, k * SHIFT, side="left")
        hi = np.searchsorted(self.comp, k * SHIFT + as_of_day, side="left")
        hi = np.where(known, hi, lo)
        count = hi - lo
        decay = np.exp(-(as_of_day - self.origin_day) / self.tau_days)
        decayed = (self.cs[hi] - self.cs[lo]) * decay
        max_pub = np.where(count > 0, self.pub[np.maximum(hi - 1, 0)], -1)
        return decayed, count, max_pub


class FamiliarityIndex:
    """Prior documents at one granularity: `prior_codes[k]` is the list of codes of document k."""

    def __init__(self, prior_codes: Sequence[Sequence[str]], prior_filing_date, prior_pub_date,
                 tau_years: float = 5.0):
        filing = to_days(prior_filing_date)
        pub = to_days(prior_pub_date)
        if not (len(prior_codes) == len(filing) == len(pub)):
            raise ValueError("prior_codes, prior_filing_date and prior_pub_date differ in length")
        if (filing > pub).any():
            raise AssertionError(f"{int((filing > pub).sum())} prior document(s) filed after their publication")
        codes = [list(dict.fromkeys(c)) for c in prior_codes]
        lengths = np.fromiter((len(c) for c in codes), dtype=np.int64, count=len(codes))
        has = lengths > 0                            # a document without codes uses no component
        flat = list(chain.from_iterable(codes))
        doc = np.repeat(np.arange(len(codes)), lengths)
        code_ids, code_uniques = pd.factorize(pd.Series(flat, dtype=object))
        self.code_index = pd.Index(code_uniques)
        self.tau_days = tau_years * DAYS_PER_YEAR
        self.origin_day = int(filing.min()) if len(filing) else 0
        self.comp = DatedKeyIndex(code_ids, pub[doc], filing[doc], self.tau_days, self.origin_day)
        combs = pd.Series([comb_key(c) for c in codes], dtype=object)[has]
        comb_ids, comb_uniques = pd.factorize(combs)
        self.comb_index = pd.Index(comb_uniques)
        self.comb = DatedKeyIndex(comb_ids, pub[has], filing[has], self.tau_days, self.origin_day)
        self.n_docs = int(has.sum())

    def compute(self, focal_codes: Sequence[Sequence[str]], as_of_date) -> pd.DataFrame:
        """One row per focal application: comp_fam, comb_fam, comb_count, n_codes, max_input_date."""
        as_of = to_days(as_of_date)
        if len(as_of) != len(focal_codes):
            raise ValueError("focal_codes and as_of_date differ in length")
        codes = [list(dict.fromkeys(c)) for c in focal_codes]
        n = np.fromiter((len(c) for c in codes), dtype=np.int64, count=len(codes))
        fid = np.repeat(np.arange(len(codes)), n)
        flat = pd.Index(list(chain.from_iterable(codes)), dtype=object)
        dec, _, mp = self.comp.query(self.code_index.get_indexer(flat), as_of[fid])
        sum_i = np.bincount(fid, weights=dec, minlength=len(codes))
        with np.errstate(invalid="ignore", divide="ignore"):
            comp_fam = np.sqrt(sum_i / n)
        comp_fam[n == 0] = np.nan
        max_pub = np.full(len(codes), -1, dtype=np.int64)
        np.maximum.at(max_pub, fid, mp)
        cids = self.comb_index.get_indexer(pd.Index([comb_key(c) for c in codes], dtype=object))
        cdec, ccount, cmp_ = self.comb.query(cids, as_of)
        max_pub = np.maximum(max_pub, cmp_)
        bad = (max_pub >= 0) & (max_pub >= as_of)
        assert not bad.any(), f"{int(bad.sum())} focal application(s) used a document published on/after as_of"
        out = pd.DataFrame({"comp_fam": comp_fam,
                            "comb_fam": np.where(n > 0, cdec, np.nan),
                            "comb_count": np.where(n > 0, ccount, np.nan),
                            "n_codes": n})
        out["max_input_date"] = days_to_dates(max_pub).to_numpy()
        return out


def familiarity_reference(focal_codes, as_of_date, prior_codes, prior_filing_date, prior_pub_date,
                          tau_years: float = 5.0) -> pd.DataFrame:
    """Naive loop with the same definitions: the oracle for the unit tests and the build-script cross-check."""
    as_of = to_days(as_of_date)
    filing, pub = to_days(prior_filing_date), to_days(prior_pub_date)
    tau = tau_years * DAYS_PER_YEAR
    prior_sets = [set(c) for c in prior_codes]
    rows = []
    for codes, t in zip(focal_codes, as_of):
        J = list(dict.fromkeys(codes))
        I = dict.fromkeys(J, 0.0)
        R, C, latest = 0.0, 0, -1
        for ks, tk, pk in zip(prior_sets, filing, pub):
            if pk >= t or not ks:
                continue
            assert tk <= pk < t                     # every input used predates the as-of date
            w = np.exp(-(t - tk) / tau)
            used = False
            for j in J:
                if j in ks:
                    I[j] += w
                    used = True
            if J and ks == set(J):
                R += w
                C += 1
                used = True
            if used:
                latest = max(latest, pk)
        rows.append({"comp_fam": np.sqrt(np.mean(list(I.values()))) if J else np.nan,
                     "comb_fam": R if J else np.nan, "comb_count": C if J else np.nan, "n_codes": len(J),
                     "max_input_date": latest})
    out = pd.DataFrame(rows, columns=["comp_fam", "comb_fam", "comb_count", "n_codes", "max_input_date"])
    out["max_input_date"] = days_to_dates(out["max_input_date"].to_numpy()).to_numpy()
    return out
