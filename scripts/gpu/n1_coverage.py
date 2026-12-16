"""(Cluster, GPU) N1 doctrine-mapped coverage, its placebo, and gate G2.

For each slice application i with claim-1 elements: candidates = its top-K retrieved documents
(parts/n1_candidates.parquet, already published before i's filing date and outside i's family);
s(e, d) = max over the document's passages (abstract + live claims) -> A1, A2, best document / pair,
D_emb (1 - cosine of the best pair's document vectors), D_ipc (1 - Jaccard of their IPC subclasses).
Placebo A2_placebo: i's elements against the candidate set of N_PLACEBO random applications of the same
subclass and filing year (fixed seed), restricted to documents published before i's filing date and outside
i's exclusion set; mean over draws (A1_placebo likewise).
G2 (train only): applications whose claim 1 got a §102 rejection at the first CTNF and whose cited §102
reference is a prior-art corpus document: the reference is forced into the candidate set and ranked by
A1-style coverage (softmin over elements) and by whole-document cosine (claim 1 vs document vector).
Outputs: parts/text_n1.parquet, results/gates/g2_gate.csv, results/gates/g2_ranks_train.parquet (per application).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402

from scripts.gpu.retrieve import days, exclusions, load_emb  # noqa: E402
from src.text.coverage import a1_a2, element_doc_scores, ipc_distance, softmin  # noqa: E402

N_PLACEBO = 5
SEED = 20261215


class PassageStore:
    def __init__(self, keys: pd.DataFrame, mat: np.ndarray, dev):
        order = np.argsort(keys.key.to_numpy(), kind="stable")
        k = keys.key.to_numpy()[order]
        m = torch.from_numpy(mat[order])
        self.dev = dev
        self.mat = m.to(dev) if m.numel() * 2 < 10e9 else m.pin_memory()   # fp16; large stores stay in host RAM
        uniq, start = np.unique(k, return_index=True)
        end = np.append(start[1:], len(k))
        self.span = {d: (s, e) for d, s, e in zip(uniq, start, end)}

    def gather(self, docs):
        """Passage matrix and owner index (position in `docs`) for the documents that have passages."""
        idx, own, kept = [], [], []
        for j, d in enumerate(docs):
            sp = self.span.get(d)
            if sp is None:
                continue
            idx.append(np.arange(*sp)); own.append(np.full(sp[1] - sp[0], len(kept))); kept.append(d)
        if not kept:
            return None, None, []
        idx = torch.from_numpy(np.concatenate(idx)).to(self.mat.device)
        return self.mat[idx].to(self.dev, non_blocking=True), torch.from_numpy(np.concatenate(own)), kept


def score(E, store, docs):
    Pm, own, kept = store.gather(docs)
    if not kept:
        return None, kept
    s = element_doc_scores((E @ Pm.T).float(), own, len(kept))
    return s, kept


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--emb", required=True)
    ap.add_argument("--dev", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    dev = "cuda"
    P = ROOT / "data/processed"
    tag = "_dev" if a.dev else ""
    sl = pd.read_parquet(P / ("slice_dev.parquet" if a.dev else "slice.parquet"),
                         columns=["app_id", "filing_date", "family_id", "ipc_main", "split"]).reset_index(drop=True)
    sl["fyear"] = pd.to_datetime(sl.filing_date).dt.year
    cand = pd.read_parquet(P / "parts" / f"n1_candidates{tag}.parquet")
    cand_by = {k: g.sort_values("rank").doc_id.tolist() for k, g in cand.groupby("app_id")}
    ek, ev = load_emb(Path(a.emb), "elements")
    ek["row"] = np.arange(len(ek))
    el_rows = {k: g.sort_values("elem").row.to_numpy() for k, g in ek.groupby("key")}
    EV = torch.from_numpy(ev).to(dev)
    pk, pv = load_emb(Path(a.emb), "passages")
    store = PassageStore(pk, pv, dev)
    dk, dv = load_emb(Path(a.emb), "docs")
    dpos = dict(zip(dk.key, range(len(dk))))
    fk, fv = load_emb(Path(a.emb), "focal")
    fpos = dict(zip(fk.key, range(len(fk))))
    corp = pd.read_parquet(P / "corpus.parquet", columns=["doc_id", "pub_date", "ipc_codes"]).set_index("doc_id")
    pubd = dict(zip(corp.index, days(corp.pub_date)))
    ipc = corp.ipc_codes.to_dict()
    excl = exclusions(sl, ROOT)
    print(f"loaded in {time.time()-t0:.0f}s; passages {len(pk):,}", flush=True)

    rng = np.random.default_rng(SEED)
    peers = {k: g.app_id.to_numpy() for k, g in sl.groupby(["ipc_main", "fyear"])}
    fil = dict(zip(sl.app_id, days(sl.filing_date)))
    out = []
    for n, r in enumerate(sl.itertuples()):
        row = {"app_id": r.app_id}
        er = el_rows.get(r.app_id)
        docs = cand_by.get(r.app_id, [])
        if er is None or not docs:
            out.append(row); continue
        E = EV[torch.from_numpy(er).to(dev)]
        row["n_elements"] = len(er)
        s, kept = score(E, store, docs)
        if s is not None:
            res = a1_a2(s)
            row.update(A1=res["A1"], A2=res["A2"], best_doc_id=kept[res["best_doc"]], n_candidates=len(kept))
            if res["best_pair"] is not None:
                d1, d2 = kept[res["best_pair"][0]], kept[res["best_pair"][1]]
                row["best_pair_ids"] = [d1, d2]
                v1, v2 = dv[dpos[d1]].astype(np.float32), dv[dpos[d2]].astype(np.float32)
                row["D_emb"] = float(1 - v1 @ v2)
                row["D_ipc"] = ipc_distance(ipc.get(d1), ipc.get(d2))
        # placebo
        pool = peers[(r.ipc_main, r.fyear)]
        pool = pool[pool != r.app_id]
        a1p, a2p = [], []
        for j in rng.choice(pool, size=min(N_PLACEBO, len(pool)), replace=False):
            pd_docs = [d for d in cand_by.get(j, []) if pubd.get(d, 10**9) < fil[r.app_id] and d not in excl[r.app_id]]
            if len(pd_docs) < 2:
                continue
            sp, kp = score(E, store, pd_docs)
            if sp is None or len(kp) < 2:
                continue
            rp = a1_a2(sp)
            a1p.append(rp["A1"]); a2p.append(rp["A2"])
        if a2p:
            row.update(A1_placebo=float(np.mean(a1p)), A2_placebo=float(np.mean(a2p)), n_placebo=len(a2p))
        out.append(row)
        if n % 2000 == 0:
            print(f"  N1 {n:,}/{len(sl):,} ({time.time()-t0:.0f}s)", flush=True)
    res = pd.DataFrame(out)
    res.to_parquet(P / "parts" / f"text_n1{tag}.parquet", index=False)
    print(res.describe().round(3).to_string(), flush=True)

    # ---- G2 on train
    lab = pd.read_parquet(P / "labels.parquet", columns=["app_id", "y_core", "split"])
    refs = pd.read_parquet(P / "parts" / "oa_refs.parquet")
    tr = set(lab[(lab.split == "train") & (lab.y_core == "102")].app_id) & set(sl.app_id)
    g = refs[(refs.action_type == "102") & refs.in_prior_art & refs.app_id.isin(tr)]
    ranks = []
    for app, gg in g.groupby("app_id"):
        er = el_rows.get(app)
        if er is None:
            continue
        E = EV[torch.from_numpy(er).to(dev)]
        base = cand_by.get(app, [])
        forced = [d for d in gg.doc_id.unique() if d in store.span]
        if not forced:
            continue
        docs = list(dict.fromkeys(base + forced))
        s, kept = score(E, store, docs)
        if s is None:
            continue
        cov = softmin(s, axis=0).cpu().numpy()
        v = fv[fpos[app]].astype(np.float32)
        cos = np.array([dv[dpos[d]].astype(np.float32) @ v for d in kept])
        n_c = len(kept)
        for d in forced:
            if d not in kept:
                continue
            j = kept.index(d)
            ranks.append({"app_id": app, "doc_id": d, "n_cand": n_c, "in_top_k": d in base,
                          "rank_cov": int((cov > cov[j]).sum() + 1), "rank_cos": int((cos > cos[j]).sum() + 1)})
    rk = pd.DataFrame(ranks)
    if len(rk):
        rk = rk.sort_values(["app_id", "rank_cov"]).drop_duplicates("app_id")     # best-ranked reference per app
        rk["pct_cov"] = (rk.rank_cov - 1) / (rk.n_cand - 1)
        rk["pct_cos"] = (rk.rank_cos - 1) / (rk.n_cand - 1)
        rk.to_parquet(ROOT / "results" / "gates" / f"g2_ranks_train{tag}.parquet", index=False)
        d = (rk.pct_cos - rk.pct_cov).to_numpy()
        boot = [rng.choice(d, len(d)).mean() for _ in range(2000)]
        summ = pd.DataFrame([{
            "n_apps": len(rk), "share_ref_in_top_k": rk.in_top_k.mean(),
            "top20_share_cov": (rk.pct_cov <= 0.2).mean(), "top20_share_cos": (rk.pct_cos <= 0.2).mean(),
            "median_pct_cov": rk.pct_cov.median(), "median_pct_cos": rk.pct_cos.median(),
            "mean_pct_gain_cov_vs_cos": d.mean(), "gain_ci_low": np.percentile(boot, 2.5),
            "gain_ci_high": np.percentile(boot, 97.5)}])
        summ.round(4).to_csv(ROOT / "results" / "gates" / f"g2_gate{tag}.csv", index=False)
        print("G2:", summ.round(3).T.to_string(), flush=True)
    print(f"done {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
