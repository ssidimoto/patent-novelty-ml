"""R2: combinatorial novelty from Foster, Shi & Evans (2021) §4.1 (PLAN §4.1 R2). No labels used.

Network. Nodes are IPC main groups (`MainGroupParser`). Prior documents are those **published strictly before a
fixed cutoff** (default 2011-01-01, earlier than every focal filing date: the slice is filed 2011-01-01 ..
2012-12-31). Two main groups are linked with weight w_kl = number of prior documents carrying both (each
document is a clique over its distinct main groups; Foster et al. p. 17).
    s_k = Σ_l w_kl                    strength (weighted degree)
    m   = Σ_k s_k = 2 Σ_{k<l} w_kl    total strength of the network
    d_k = #{l : w_kl > 0}             unweighted degree
    p_k = #{prior documents carrying k}   (single-group documents included)

Atypicality (Uzzi et al. 2013, with Foster's configuration-model approximation, footnote 17):
    E[w_kl] ≈ s_k s_l / m
    σ(w_kl) ≈ (s_k s_l / m) / (1 − 2 s_k s_l / m²)     variance="foster" (default: footnote 17 as printed)
    σ(w_kl) ≈ sqrt(s_k s_l / m)                         variance="poisson" (alternative)
    z_kl = (w_kl − E[w_kl]) / σ(w_kl)
    atypicality = −(10th percentile of z over the focal's main-group pairs)   (numpy linear interpolation)
  The printed σ has no square root, so z ≈ w/E − 1 (close to Lee et al.'s commonness ratio, Foster's
  footnote 18) and every never-seen pair sits near −1 whatever its expected count. The Poisson σ keeps Uzzi's
  "a never-seen pair of two popular groups is more surprising" (z = −sqrt(E)). One argument flips it.
  A pair with E = 0 (a group with zero strength before the cutoff, or unseen) has no z and is skipped.

Peculiarity (Fleming & Sorenson 2004, as defined by Foster et al. p. 17):
    peculiarity = n_X / Σ_{k∈X} (d_k / p_k)
  over the focal's distinct main groups X seen before the cutoff (p_k > 0); n_X counts those groups. Unseen
  groups are dropped (d/p undefined). Σ d_k/p_k = 0 (only groups never combined) -> NaN (the value is +∞).

NaN rule (task spec): focal applications with < 2 distinct main groups get NaN for both measures (atypicality
needs a pair; peculiarity would be computable for one group, p_k / d_k, but is set to NaN for symmetry).

As-of guarantee: the network keeps only documents with pub < cutoff, and `r2_features` asserts that the
latest publication date used is < as_of_date for every focal application (and that cutoff ≤ as_of_date).
"""
from __future__ import annotations

from collections.abc import Sequence
from itertools import chain

import numpy as np
import pandas as pd

DEFAULT_CUTOFF = pd.Timestamp("2011-01-01")


class CooccurrenceNetwork:
    def __init__(self, doc_groups: Sequence[Sequence[str]], pub_date, cutoff=DEFAULT_CUTOFF):
        self.cutoff = pd.Timestamp(cutoff)
        pub = pd.to_datetime(pd.Series(pub_date)).reset_index(drop=True)
        if pub.isna().any():
            raise ValueError("publication dates must not be missing")
        keep = (pub < self.cutoff).to_numpy()
        groups = [list(dict.fromkeys(g)) for g, k in zip(doc_groups, keep) if k and len(g) > 0]
        kept_pub = pub[keep & np.array([len(g) > 0 for g in doc_groups])]
        assert (kept_pub < self.cutoff).all()
        self.max_input_date = kept_pub.max() if len(kept_pub) else pd.NaT
        self.n_docs = len(groups)
        lengths = np.fromiter((len(g) for g in groups), dtype=np.int64, count=len(groups))
        gid, uniques = pd.factorize(pd.Series(list(chain.from_iterable(groups)), dtype=object))
        self.index = pd.Index(uniques)
        G = len(uniques)
        self.G = G
        doc = np.repeat(np.arange(len(groups)), lengths)
        self.p = np.bincount(gid, minlength=G).astype(np.int64)
        order = np.lexsort((gid, doc))                       # groups sorted within each document
        gs = gid[order].astype(np.int64)
        starts = np.concatenate([[0], np.cumsum(lengths)[:-1]]) if len(lengths) else np.array([], np.int64)
        keys = []
        for n in np.unique(lengths[lengths >= 2]):
            st = starts[lengths == n]
            M = gs[st[:, None] + np.arange(n)[None, :]]
            iu, ju = np.triu_indices(n, 1)
            keys.append((M[:, iu] * G + M[:, ju]).ravel())
        keys = np.concatenate(keys) if keys else np.array([], np.int64)
        self.pair_keys, w = np.unique(keys, return_counts=True)
        self.w = w.astype(np.float64)
        k, l = self.pair_keys // G, self.pair_keys % G
        self.s = (np.bincount(k, weights=self.w, minlength=G) + np.bincount(l, weights=self.w, minlength=G))
        self.d = np.bincount(k, minlength=G) + np.bincount(l, minlength=G)
        self.m = float(self.s.sum())

    def weight(self, k: np.ndarray, l: np.ndarray) -> np.ndarray:
        """w_kl for pairs of group ids (0 if the pair never co-occurred)."""
        k, l = np.asarray(k, dtype=np.int64), np.asarray(l, dtype=np.int64)
        if len(self.pair_keys) == 0:
            return np.zeros(len(k))
        key = np.minimum(k, l) * self.G + np.maximum(k, l)
        pos = np.minimum(np.searchsorted(self.pair_keys, key), len(self.pair_keys) - 1)
        return np.where(self.pair_keys[pos] == key, self.w[pos], 0.0)

    def z(self, k: np.ndarray, l: np.ndarray, variance: str = "foster") -> np.ndarray:
        """z-scores of pairs of group ids (NaN where E = 0)."""
        sk, sl = self.s[k], self.s[l]
        E = sk * sl / self.m if self.m > 0 else np.zeros(len(k))
        if variance == "foster":
            sigma = E / (1.0 - 2.0 * sk * sl / self.m ** 2) if self.m > 0 else E
        elif variance == "poisson":
            sigma = np.sqrt(E)
        else:
            raise ValueError(variance)
        w = self.weight(k, l)
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(E > 0, (w - E) / sigma, np.nan)


def r2_features(focal_groups: Sequence[Sequence[str]], as_of_date, net: CooccurrenceNetwork,
                variance: str = "foster", q: float = 10.0) -> pd.DataFrame:
    """One row per focal application: atypicality, peculiarity and diagnostics
    (n_groups, n_pairs, n_pairs_z, has_unseen_pair = some pair never co-occurred, n_unseen_groups)."""
    as_of = pd.to_datetime(pd.Series(as_of_date)).reset_index(drop=True)
    if len(as_of) != len(focal_groups):
        raise ValueError("focal_groups and as_of_date differ in length")
    assert (as_of >= net.cutoff).all(), "the network cutoff must not be later than any as-of date"
    if pd.notna(net.max_input_date):
        assert (net.max_input_date < as_of).all(), "network uses a document published on/after as_of"
    rows = []
    for groups in focal_groups:
        X = list(dict.fromkeys(groups))
        ids = net.index.get_indexer(pd.Index(X, dtype=object))
        r = {"n_groups": len(X), "n_unseen_groups": int((ids < 0).sum()), "n_pairs": 0, "n_pairs_z": 0,
             "has_unseen_pair": np.nan, "atypicality": np.nan, "peculiarity": np.nan}
        if len(X) >= 2:
            iu, ju = np.triu_indices(len(X), 1)
            r["n_pairs"] = len(iu)
            seen = ids >= 0
            both = seen[iu] & seen[ju]
            k, l = ids[iu][both], ids[ju][both]
            z = net.z(k, l, variance)
            zv = z[~np.isnan(z)]
            r["n_pairs_z"] = int(len(zv))
            r["has_unseen_pair"] = float((~both).any() or (net.weight(k, l) == 0).any())
            if len(zv):
                r["atypicality"] = -float(np.percentile(zv, q))
            sid = ids[seen]
            if len(sid):
                denom = float(np.sum(net.d[sid] / net.p[sid]))
                if denom > 0:
                    r["peculiarity"] = len(sid) / denom
        rows.append(r)
    return pd.DataFrame(rows, columns=["atypicality", "peculiarity", "n_groups", "n_unseen_groups", "n_pairs",
                                       "n_pairs_z", "has_unseen_pair"])
