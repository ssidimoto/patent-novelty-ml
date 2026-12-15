"""N1 doctrine-mapped coverage (PLAN §4.2) on unit-normalised embeddings.

s(e, d)   = max over passages p of d of cos(v_e, v_p)                      (element x document)
softmin_e = mean of the two weakest elements (the single element if there is only one)
A1        = max_d softmin_e s(e, d)                                         single-reference coverage (§102 proxy)
A2        = max_{d != d'} softmin_e max(s(e, d), s(e, d'))                  two-reference coverage (§103 proxy)
Works with numpy arrays or torch tensors (same code path via the `xp` helpers below).
"""
from __future__ import annotations

import numpy as np

try:
    import torch
except ImportError:  # pragma: no cover - local machine without torch
    torch = None


def _is_torch(x) -> bool:
    return torch is not None and isinstance(x, torch.Tensor)


def element_doc_scores(sims, doc_of_passage, n_docs: int):
    """sims: (m, P) element x passage cosine; doc_of_passage: (P,) int in [0, n_docs). Returns (m, n_docs);
    a document with no passage gets -inf."""
    m = sims.shape[0]
    if _is_torch(sims):
        out = torch.full((m, n_docs), float("-inf"), dtype=sims.dtype, device=sims.device)
        idx = doc_of_passage.to(sims.device).long().unsqueeze(0).expand(m, -1)
        return out.scatter_reduce(1, idx, sims, reduce="amax", include_self=True)
    out = np.full((m, n_docs), -np.inf, dtype=float)
    for j in range(n_docs):
        cols = np.flatnonzero(np.asarray(doc_of_passage) == j)
        if len(cols):
            out[:, j] = np.asarray(sims)[:, cols].max(axis=1)
    return out


def softmin(x, axis: int = 0):
    """Mean of the two smallest values along `axis` (the minimum if the axis has length 1)."""
    k = min(2, x.shape[axis])
    if _is_torch(x):
        return torch.topk(x, k, dim=axis, largest=False).values.mean(dim=axis)
    return np.sort(np.asarray(x), axis=axis).take(range(k), axis=axis).mean(axis=axis)


def a1_a2(s):
    """s: (m, K) element x document scores. Returns dict A1, A2, best_doc (int), best_pair (i, j), per_doc (K,)."""
    per_doc = softmin(s, axis=0)                                     # (K,)
    K = s.shape[1]
    if _is_torch(s):
        pair = torch.maximum(s.unsqueeze(2), s.unsqueeze(1))         # (m, K, K)
        pm = softmin(pair, axis=0)
        pm.fill_diagonal_(float("-inf"))
        a1, bd = per_doc.max(0)
        if K < 2:
            return {"A1": float(a1), "A2": float("nan"), "best_doc": int(bd), "best_pair": None, "per_doc": per_doc}
        flat = int(torch.argmax(pm))
        return {"A1": float(a1), "A2": float(pm.flatten()[flat]), "best_doc": int(bd),
                "best_pair": (flat // K, flat % K), "per_doc": per_doc}
    s = np.asarray(s, dtype=float)
    pair = np.maximum(s[:, :, None], s[:, None, :])
    pm = softmin(pair, axis=0)
    np.fill_diagonal(pm, -np.inf)
    bd = int(np.argmax(per_doc))
    if K < 2:
        return {"A1": float(per_doc[bd]), "A2": float("nan"), "best_doc": bd, "best_pair": None, "per_doc": per_doc}
    flat = int(np.argmax(pm))
    return {"A1": float(per_doc[bd]), "A2": float(pm.flat[flat]), "best_doc": bd,
            "best_pair": (flat // K, flat % K), "per_doc": per_doc}


def ipc_distance(codes_a, codes_b) -> float:
    """1 - Jaccard similarity of the two documents' IPC subclass sets (4-character codes); NaN if either is empty."""
    a = {c[:4] for c in (codes_a if codes_a is not None else []) if c}
    b = {c[:4] for c in (codes_b if codes_b is not None else []) if c}
    if not a or not b:
        return float("nan")
    return 1.0 - len(a & b) / len(a | b)
