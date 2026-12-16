"""(Cluster, GPU) PaECTER embeddings, unit-normalised, float16.

--what docs      corpus documents with text: "title. abstract claim-1" (first live claim), 512 tokens
--what focal     slice claim 1 (R5, R6-b, N4), 512 tokens
--what elements  slice claim-1 elements (src.text.splitter), 128 tokens
--what passages  candidate documents of N1 (data/processed/parts/n1_candidates.parquet): abstract + each live
                 claim (at most MAX_CLAIMS), 256 tokens
Output: <out>/<what>_<shard>.npy and <out>/<what>_<shard>.parquet (row keys), skipped if present.
Usage: python scripts/gpu/embed.py --what docs --shard 0 --nshards 4 --out /scratch/.../emb
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.data.claims import parse_claims  # noqa: E402
from src.text.splitter import split_claim  # noqa: E402

MODEL = "mpi-inno-comp/paecter"
MAX_CLAIMS = 30


def rows(what: str, shard: int = 0, nshards: int = 1) -> pd.DataFrame:
    P = ROOT / "data/processed"
    if what == "docs":
        c = pd.read_parquet(P / "corpus.parquet", columns=["doc_id", "title", "abstract", "claim1_text", "has_text"])
        c = c[c.has_text]
        txt = (c.title.fillna("") + ". " + c.abstract.fillna("") + " " + c.claim1_text.fillna("")).str.strip()
        return pd.DataFrame({"key": c.doc_id.values, "text": txt.values})
    if what == "focal":
        s = pd.read_parquet(P / "slice.parquet", columns=["app_id", "claim1_text"])
        return pd.DataFrame({"key": s.app_id.values, "text": s.claim1_text.fillna("").values})
    if what == "elements":
        s = pd.read_parquet(P / "slice.parquet", columns=["app_id", "claim1_text"])
        out = [(a, i, e) for a, t in zip(s.app_id, s.claim1_text) for i, e in enumerate(split_claim(t))]
        return pd.DataFrame(out, columns=["key", "elem", "text"])
    if what == "passages":
        cand = pd.read_parquet(P / "parts" / "n1_candidates.parquet", columns=["doc_id"])
        if (P / "parts" / "oa_refs.parquet").exists():          # G2 forces the examiner's reference in
            refs = pd.read_parquet(P / "parts" / "oa_refs.parquet")
            cand = pd.concat([cand, refs.loc[refs.in_prior_art, ["doc_id"]]])
        docs = sorted(set(cand.doc_id))[shard::nshards]          # shard by document, so a doc stays in one shard
        c = pd.read_parquet(P / "corpus.parquet", columns=["doc_id", "abstract", "claims_text"])
        c = c[c.doc_id.isin(set(docs))]
        out = []
        for d, ab, cl in zip(c.doc_id, c.abstract, c.claims_text):
            if isinstance(ab, str) and ab.strip():
                out.append((d, 0, ab))
            live = [x.text for x in parse_claims(cl) if not x.cancelled and x.text][:MAX_CLAIMS]
            out += [(d, i + 1, t) for i, t in enumerate(live)]
        return pd.DataFrame(out, columns=["key", "passage", "text"])
    raise ValueError(what)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--what", required=True, choices=["docs", "focal", "elements", "passages"])
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshards", type=int, default=1)
    ap.add_argument("--out", required=True)
    ap.add_argument("--batch", type=int, default=256)
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    stem = out / f"{a.what}_{a.shard}"
    if Path(str(stem) + ".npy").exists():
        print("exists:", stem); return
    t0 = time.time()
    if a.what == "passages":
        df = rows(a.what, a.shard, a.nshards)
    else:
        df = rows(a.what).iloc[a.shard::a.nshards].reset_index(drop=True)
    print(f"{a.what} shard {a.shard}/{a.nshards}: {len(df):,} texts (prepared in {time.time()-t0:.0f}s)", flush=True)
    import torch
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(MODEL, device="cuda")
    m.half()
    m.max_seq_length = {"docs": 512, "focal": 512, "elements": 128, "passages": 256}[a.what]
    # sort by length for speed, restore order afterwards
    order = np.argsort(df.text.str.len().to_numpy())
    texts = df.text.to_numpy()[order].tolist()
    t1 = time.time()
    with torch.inference_mode():
        emb = m.encode(texts, batch_size=a.batch, convert_to_numpy=True, normalize_embeddings=True,
                       show_progress_bar=False)
    E = np.empty_like(emb, dtype=np.float16)
    E[order] = emb.astype(np.float16)
    np.save(str(stem) + ".tmp.npy", E)
    df.drop(columns=["text"]).to_parquet(str(stem) + ".parquet", index=False)
    os.replace(str(stem) + ".tmp.npy", str(stem) + ".npy")
    print(f"done {len(df):,} in {time.time()-t1:.0f}s ({len(df)/max(time.time()-t1,1):.0f}/s) -> {stem}.npy", flush=True)


if __name__ == "__main__":
    main()
