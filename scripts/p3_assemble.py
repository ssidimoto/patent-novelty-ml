"""Assemble data/processed/features_text.parquet (P3 contract, TEAM_WORKPLAN §2.3) from the cluster parts.

Inputs (data/processed/parts/): text_r5.parquet, text_n1.parquet, text_n4.parquet.
density: the R5 count of qualifying prior documents with cosine >= tau, where tau is the grid value closest to
the median `top10_mean` of TRAINING rows (the similarity of a typical 10th neighbour) (no validation data used); stored as log(1 + count), raw count in
`density_count`. Runs the leakage checks (src/eval/leakage.py) on the result.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.eval.leakage import check_as_of, check_feature_keys, check_no_outcome_columns, eval_only_columns  # noqa: E402

COLS = ["app_id", "maxsim", "top10_mean", "density", "A1", "A2", "A2_placebo", "D_emb", "D_ipc", "n_elements",
        "exam_maxsim", "exam_maxsim_placebo", "best_doc_id", "best_pair_ids"]
EXTRA = ["density_count", "density_tau", "n_prior_docs", "A1_placebo", "n_candidates", "exam_n_set",
         "exam_n_colleagues", "exam_maxsim_max_input_date", "exam_placebo_max_input_date"]


def main():
    P = ROOT / "data/processed"
    sl = pd.read_parquet(P / "slice.parquet", columns=["app_id", "filing_date", "first_ctnf_date", "split",
                                                       "claim1_text"])
    r5 = pd.read_parquet(P / "parts/text_r5.parquet")
    n1 = pd.read_parquet(P / "parts/text_n1.parquet")
    n4 = pd.read_parquet(P / "parts/text_n4.parquet")
    d = sl[["app_id"]].merge(r5, on="app_id", how="left").merge(n1, on="app_id", how="left") \
        .merge(n4, on="app_id", how="left")
    train = d.app_id.isin(set(sl.loc[sl.split == "train", "app_id"]))
    grid = sorted(int(c.split("_")[1]) for c in d.columns if c.startswith("density_") and c[8:].isdigit())
    med = d.loc[train, "top10_mean"].median()
    tau = min(grid, key=lambda g: abs(g / 100 - med))
    d["density_count"] = d[f"density_{tau}"]
    d["density"] = np.log1p(d["density_count"])
    d["density_tau"] = tau / 100
    print(f"density threshold: {tau/100} (train median top10_mean {med:.3f})")
    # no claim-1 text (cancelled in the publication or unparsed; none of these rows has a label): the claim-1
    # vector was embedded from an empty string, so the claim-1 based measures are set to missing
    no_c1 = d.app_id.map(sl.set_index("app_id").claim1_text.fillna("").str.strip().eq("")).to_numpy()
    for c in ["maxsim", "top10_mean", "density", "density_count", "exam_maxsim", "exam_maxsim_placebo",
              "exam_maxsim_max_input_date", "exam_placebo_max_input_date"]:
        d.loc[no_c1, c] = np.nan if not c.endswith("_date") else pd.NaT
    print(f"claim-1 measures set to missing for {int(no_c1.sum())} rows without claim-1 text")
    out = d[COLS + [c for c in EXTRA if c in d.columns]]
    corpus = pd.read_parquet(P / "corpus.parquet", columns=["doc_id", "pub_date"]) if (P / "corpus.parquet").exists() \
        else pd.read_parquet(P / "parts/corpus_ids.parquet", columns=["doc_id", "pub_date"])
    lab = pd.read_parquet(P / "labels.parquet")
    check_feature_keys(out, sl)
    check_no_outcome_columns(out, eval_only_columns(ROOT / "data/eval_only"), set(lab.columns))
    print("as_of:", check_as_of(out, sl, corpus))
    out.to_parquet(P / "features_text.parquet", index=False)
    s = out.merge(sl[["app_id", "split"]], on="app_id")
    num = [c for c in COLS[1:] if c not in ("best_doc_id", "best_pair_ids")]
    print(s.groupby("split")[num].agg(["mean", lambda x: x.isna().mean()]).round(3).T.to_string())


if __name__ == "__main__":
    main()
