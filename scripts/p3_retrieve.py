"""(Cluster, GPU) Date-filtered exact retrieval, R5, and N4 (examiner-relative novelty with colleague placebo).

Retrieval (PLAN §3.6, §4.1 R5): for each slice application i, cosine between its claim-1 PaECTER vector and every
prior-art corpus document (neighbourhood, filed 2004-2012) PUBLISHED STRICTLY BEFORE i's filing date, excluding
i itself, the slice applications of i's family and i's PatEx continuity parents. Exact (dense matmul on GPU),
the date mask applied before top-k, so every application keeps K candidates when K documents qualify.
  R5: maxsim, top10_mean, density_<tau> (count of qualifying documents with cos >= tau, several tau),
      n_prior_docs (size of K(t_i)); top-K list -> parts/n1_candidates.parquet (N1 input).
N4 (PLAN §4.2): examiner x's experience set E_x(t) = applications on x's docket with a CTNF mailed before t
  (t = i's first CTNF) + the form-892 references x cited in CTNFs mailed before t that are in the corpus;
  eval_only/examiner_history.parquet (no test-split application). exam_maxsim = max cos(v_i, v_d), d in E_x(t).
  Placebo: up to 3 colleagues of the same art unit (art unit of i's first office action) active before t; each
  colleague's set before t subsampled to |E_x(t)| (seeded); exam_maxsim_placebo = mean over colleagues.
Outputs: data/processed/parts/text_r5.parquet, parts/n1_candidates.parquet, parts/text_n4.parquet.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402

from src.data.ids import normalize_cited_id  # noqa: E402

TAUS = (0.90, 0.92, 0.94, 0.95, 0.96, 0.97, 0.98)
K = 50
SEED = 20261215


def load_emb(emb_dir: Path, what: str):
    keys, mats = [], []
    for f in sorted(emb_dir.glob(f"{what}_*.npy")):
        mats.append(np.load(f))
        keys.append(pd.read_parquet(str(f)[:-4] + ".parquet"))
    return pd.concat(keys, ignore_index=True), np.concatenate(mats)


def days(s) -> np.ndarray:
    return (pd.to_datetime(s).values.astype("datetime64[D]").astype("int64"))


def exclusions(sl: pd.DataFrame, root: Path) -> dict[str, set[str]]:
    """app_id -> doc_ids never used as its prior art: its family members in the slice, its continuity parents."""
    ex = {a: {a} for a in sl.app_id}
    for _, g in sl.groupby("family_id"):
        ids = set(g.app_id)
        if len(ids) > 1:
            for a in ids:
                ex[a] |= ids
    cp = pd.read_csv(root / "data/raw/patex/continuity_parents.csv", dtype=str)
    cp["child"] = cp.application_number.str.replace(r"\D", "", regex=True).str.zfill(8)
    par = cp.parent_application_number.fillna("")
    cp["parent"] = np.where(par.str.fullmatch(r"\d{6,8}"), par.str.zfill(8), None)
    for c, p in zip(cp.child, cp.parent):
        if p and c in ex:
            ex[c].add(p)
    return ex


def retrieve(sl, qv, corpus, cv, excl, dev, batch=256):
    """Returns R5 frame and candidate frame."""
    C = torch.from_numpy(cv).to(dev)                                  # (N, 768) fp16
    pub = torch.from_numpy(days(corpus.pub_date)).to(dev)
    pos = {d: i for i, d in enumerate(corpus.doc_id)}
    fil = days(sl.filing_date)
    r5, cand = [], []
    for b0 in range(0, len(sl), batch):
        idx = np.arange(b0, min(b0 + batch, len(sl)))
        Q = torch.from_numpy(qv[idx]).to(dev)
        S = (Q @ C.T).float()                                          # (b, N)
        valid = pub.unsqueeze(0) < torch.from_numpy(fil[idx]).to(dev).unsqueeze(1)
        for j, i in enumerate(idx):
            cols = [pos[d] for d in excl[sl.app_id.iat[i]] if d in pos]
            if cols:
                valid[j, cols] = False
        S = torch.where(valid, S, torch.tensor(float("-inf"), device=dev))
        n_valid = valid.sum(1)
        k = min(K, S.shape[1])
        top = torch.topk(S, k, dim=1)
        dens = torch.stack([(S >= t).sum(1) for t in TAUS], 1)
        tv, ti = top.values.cpu().numpy(), top.indices.cpu().numpy()
        nv, dn = n_valid.cpu().numpy(), dens.cpu().numpy()
        for j, i in enumerate(idx):
            ok = np.isfinite(tv[j])
            row = {"app_id": sl.app_id.iat[i], "n_prior_docs": int(nv[j]),
                   "maxsim": float(tv[j][0]) if ok[0] else np.nan,
                   "top10_mean": float(tv[j][:10][ok[:10]].mean()) if ok[:10].all() else np.nan}
            row.update({f"density_{int(t * 100)}": int(dn[j, q]) for q, t in enumerate(TAUS)})
            r5.append(row)
            docs = corpus.doc_id.to_numpy()[ti[j][ok]]
            cand.append(pd.DataFrame({"app_id": sl.app_id.iat[i], "rank": np.arange(1, ok.sum() + 1),
                                      "doc_id": docs, "sim": tv[j][ok]}))
        if b0 % (batch * 20) == 0:
            print(f"  retrieval {b0 + len(idx):,}/{len(sl):,}", flush=True)
    del C
    return pd.DataFrame(r5), pd.concat(cand, ignore_index=True)


def experience_events(hist: pd.DataFrame, corpus: pd.DataFrame) -> pd.DataFrame:
    """One row per (examiner, doc_id): the earliest CTNF date at which the doc entered x's experience set."""
    dk = hist[["examiner_key", "app_id", "mail_dt"]].rename(columns={"app_id": "doc_id"})
    ci = hist[["examiner_key", "mail_dt", "cited_892"]].explode("cited_892").dropna(subset=["cited_892"])
    ids = ci.cited_892.map(lambda x: normalize_cited_id(x))
    ci = ci.assign(cid=[i for i, _ in ids], kind=[k for _, k in ids])
    pg = corpus.dropna(subset=["pgpub_number"]).drop_duplicates("pgpub_number").set_index("pgpub_number").doc_id
    pt = corpus.dropna(subset=["patent_number"]).drop_duplicates("patent_number").set_index("patent_number").doc_id
    ci["doc_id"] = np.where(ci.kind == "pgpub", ci.cid.map(pg), np.where(ci.kind == "patent", ci.cid.map(pt), None))
    ev = pd.concat([dk, ci.dropna(subset=["doc_id"])[["examiner_key", "doc_id", "mail_dt"]]], ignore_index=True)
    ev = ev.sort_values("mail_dt").drop_duplicates(["examiner_key", "doc_id"])
    return ev.sort_values(["examiner_key", "mail_dt"]).reset_index(drop=True)


def n4(sl, qv, ev, hist, demb_pos, dv, dev, n_col=3):
    rng = np.random.default_rng(SEED)
    ev = ev[ev.doc_id.isin(demb_pos)].copy()
    ev["row"] = ev.doc_id.map(demb_pos).astype(int)
    by_ex = {k: (g.mail_dt.values, g.row.values, g.doc_id.values) for k, g in ev.groupby("examiner_key")}
    # colleagues: examiners with a CTNF in the art unit, and the date they first appear there
    au = hist.dropna(subset=["art_unit"]).groupby(["art_unit", "examiner_key"]).mail_dt.min().reset_index()
    au_ex = {a: g for a, g in au.groupby("art_unit")}
    D = torch.from_numpy(dv).to(dev)
    out = []
    f = sl[sl.first_ctnf_date.notna()]
    for n, (x, g) in enumerate(f.groupby("examiner_key")):
        for i in g.index:
            t = np.datetime64(pd.Timestamp(sl.at[i, "first_ctnf_date"]))
            v = torch.from_numpy(qv[i]).to(dev).float()
            row = {"app_id": sl.at[i, "app_id"]}
            own = by_ex.get(x)
            if own is None:
                row.update(exam_n_set=0); out.append(row); continue
            m = (own[0] < t) & (own[2] != sl.at[i, "app_id"])
            rows = own[1][m]
            row["exam_n_set"] = int(len(rows))
            if len(rows) == 0:
                out.append(row); continue
            s = (D[torch.from_numpy(rows).to(dev)].float() @ v)
            row["exam_maxsim"] = float(s.max())
            row["exam_maxsim_max_input_date"] = pd.Timestamp(own[0][m].max())
            # placebo
            cols = au_ex.get(str(sl.at[i, "art_unit"]))
            vals, maxd = [], []
            if cols is not None:
                cand = [c for c, d0 in zip(cols.examiner_key, cols.mail_dt) if c != x and d0 < t and c in by_ex]
                rng.shuffle(cand)
                sizes = []
                for c in cand:
                    ce = by_ex[c]
                    cm = (ce[0] < t) & (ce[2] != sl.at[i, "app_id"])
                    sizes.append((c, int(cm.sum())))
                big = [c for c, k in sizes if k >= len(rows)]
                pick = big[:n_col] if big else [c for c, _ in sorted(sizes, key=lambda z: -z[1])[:1] if _ > 0]
                for c in pick:
                    ce = by_ex[c]
                    cm = np.flatnonzero((ce[0] < t) & (ce[2] != sl.at[i, "app_id"]))
                    sub = rng.choice(cm, size=min(len(rows), len(cm)), replace=False)
                    sc = D[torch.from_numpy(ce[1][sub]).to(dev)].float() @ v
                    vals.append(float(sc.max())); maxd.append(ce[0][sub].max())
            if vals:
                row["exam_maxsim_placebo"] = float(np.mean(vals))
                row["exam_n_colleagues"] = len(vals)
                row["exam_placebo_max_input_date"] = pd.Timestamp(max(maxd))
            out.append(row)
        if n % 300 == 0:
            print(f"  N4 examiners {n:,}", flush=True)
    return pd.DataFrame(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--emb", required=True)
    ap.add_argument("--dev", action="store_true", help="slice_dev only")
    a = ap.parse_args()
    t0 = time.time()
    P = ROOT / "data/processed"
    dev = "cuda"
    sl = pd.read_parquet(P / ("slice_dev.parquet" if a.dev else "slice.parquet"),
                         columns=["app_id", "filing_date", "family_id", "first_ctnf_date", "examiner_key", "art_unit",
                                  "ipc_main", "split"]).reset_index(drop=True)
    fk, fv = load_emb(Path(a.emb), "focal")
    fpos = dict(zip(fk.key, range(len(fk))))
    qv = fv[[fpos[x] for x in sl.app_id]]
    dk, dv = load_emb(Path(a.emb), "docs")
    demb_pos = dict(zip(dk.key, range(len(dk))))
    corpus = pd.read_parquet(P / "corpus.parquet", columns=["doc_id", "pub_date", "pgpub_number", "patent_number",
                                                             "is_prior_art"])
    prior = corpus[corpus.is_prior_art & corpus.doc_id.isin(demb_pos)].reset_index(drop=True)
    cv = dv[prior.doc_id.map(demb_pos).to_numpy()]
    print(f"loaded in {time.time()-t0:.0f}s: focal {len(sl):,}, prior-art docs {len(prior):,}", flush=True)
    excl = exclusions(sl, ROOT)
    tag = "_dev" if a.dev else ""
    r5, cand = retrieve(sl, qv, prior, cv, excl, dev)
    r5.to_parquet(P / "parts" / f"text_r5{tag}.parquet", index=False)
    cand.to_parquet(P / "parts" / f"n1_candidates{tag}.parquet", index=False)
    print(f"retrieval done {time.time()-t0:.0f}s", r5[["maxsim", "top10_mean", "n_prior_docs"]].describe().round(3).to_string(),
          flush=True)
    hist = pd.read_parquet(ROOT / "data/eval_only/examiner_history.parquet")
    hist["art_unit"] = hist.art_unit.astype(str)
    sl["art_unit"] = sl.art_unit.astype(str)
    ev = experience_events(hist, corpus)
    print(f"experience events: {len(ev):,}", flush=True)
    res = n4(sl, qv, ev, hist, demb_pos, dv, dev)
    res.to_parquet(P / "parts" / f"text_n4{tag}.parquet", index=False)
    print(f"N4 done {time.time()-t0:.0f}s", res.describe().round(3).to_string(), flush=True)


if __name__ == "__main__":
    main()
