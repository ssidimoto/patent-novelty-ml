"""Gate G2 by subset (Table II of the report): element coverage vs whole-document cosine for ranking the examiner's
§102 reference.

Input: results/gates/g2_ranks_train.parquet (written by scripts/gpu/n1_coverage.py on the GPU cluster; one row per training
application whose claim-1 §102 reference is a prior-art corpus document; `pct_cov` / `pct_cos` = percentile rank of
the forced reference among the candidates by A1-style coverage / by cosine, 0 = best; `in_top_k` = the reference was
already among our top-50 retrieved documents).
Output: g2_gate_subsets.csv into results/gates/ (or $RESULTS_DIR/gates/). Bootstrap over applications, 2,000 draws, seed 0.
This is the computation that produced the committed file (it was first run as an inline command, 2026-12-15).

  python scripts/analysis/g2_subsets.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.paths import frozen, results_dir  # noqa: E402


def main():
    r = pd.read_parquet(frozen(ROOT, "gates", "g2_ranks_train.parquet"))
    rng = np.random.default_rng(0)

    def summ(x, name):
        d = (x.pct_cos - x.pct_cov).to_numpy()
        b = [rng.choice(d, len(d)).mean() for _ in range(2000)]
        return {"subset": name, "n_apps": len(x), "top20_share_cov": (x.pct_cov <= 0.2).mean(),
                "top20_share_cos": (x.pct_cos <= 0.2).mean(), "median_pct_cov": x.pct_cov.median(),
                "median_pct_cos": x.pct_cos.median(), "mean_gain_cov_vs_cos": d.mean(),
                "ci_low": np.percentile(b, 2.5), "ci_high": np.percentile(b, 97.5)}

    t = pd.DataFrame([summ(r, "all forced refs (original definition)"), summ(r[r.in_top_k], "ref already in top 50 (fair)"),
                      summ(r[~r.in_top_k], "ref outside top 50")])
    t.round(4).to_csv(results_dir(ROOT, "gates") / "g2_gate_subsets.csv", index=False)
    print(t.round(3).T.to_string())


if __name__ == "__main__":
    main()
