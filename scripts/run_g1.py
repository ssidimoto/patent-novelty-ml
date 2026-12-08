"""Gate G1 summary (train + val only): can PatEx transactions rebuild the first action on the merits?

Needs labels built with PatEx (scripts/build_p1.py with data/raw/patex/transactions.csv present).
Writes reports/g1_summary.csv. The GO / NO-GO decision is the team's: log it in DECISIONS.md.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from src.data.g1 import g1_summary  # noqa: E402


def main():
    lab = pd.read_parquet(ROOT / "data" / "processed" / "labels.parquet")
    if lab["g1_status"].isna().all():
        sys.exit("labels.parquet has no G1 columns filled: put PatEx transactions.csv in data/raw/patex/ and rerun build_p1.py")
    sl = pd.read_parquet(ROOT / "data" / "processed" / "slice.parquet", columns=["app_id", "ipc_main", "first_ctnf_date"])
    s = g1_summary(lab, sl)
    s.to_csv(ROOT / "reports" / "g1_summary.csv", index=False)
    for what in ("faom_type", "g1_status", "y_faom3", "restriction_before_faom", "ctnf_date_gap_days"):
        t = s[s.what == what].pivot_table(index="value", columns="ipc_main", values="share" if what != "ctnf_date_gap_days" else "n")
        print(f"\n== {what}\n" + t.round(3).to_string())


if __name__ == "__main__":
    main()
