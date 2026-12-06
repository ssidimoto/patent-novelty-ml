"""Gate G1: rebuild the first action on the merits from PatEx `transactions` (needs data/raw/patex/transactions.csv).

Writes data/interim/g1_faom_trainval.parquet, data/locked/g1_faom_test.parquet and reports/g1_summary.csv
(status shares per subclass, train + val only). The GO/NO-GO decision is the team's: log it in DECISIONS.md.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402
import pandas as pd  # noqa: E402

from src.data.g1 import faom_label, first_action_on_merits  # noqa: E402
from src.data.labels import build_labels  # noqa: E402

TX = ROOT / "data" / "raw" / "patex" / "transactions.csv"


def main():
    if not TX.exists():
        sys.exit(f"PatEx transactions not found at {TX}: Gate G1 stays pending.")
    sl = pd.read_parquet(ROOT / "data" / "processed" / "slice.parquet", columns=["app_id", "split", "ipc_main"])
    con = duckdb.connect()
    con.register("ids", sl[["app_id"]])
    tx = con.sql(f"SELECT t.* FROM read_csv('{TX}', all_varchar=true, header=true) t "
                 f"JOIN ids ON lpad(t.application_number, 8, '0') = ids.app_id").df()
    for name in ("office_actions", "rejections"):
        con.sql(f"CREATE TABLE {name} AS SELECT * FROM read_parquet('{ROOT / 'data' / 'interim' / 'lu' / (name + '.parquet')}')")
    build_labels(con)
    core = con.sql("SELECT l.app_id, y_core, first_ctnf_date, c1_listed FROM labels_core l JOIN ids USING (app_id)").df()
    g = faom_label(first_action_on_merits(tx), core).merge(sl, on="app_id")
    g[g.split != "test"].to_parquet(ROOT / "data" / "interim" / "g1_faom_trainval.parquet", index=False)
    g[g.split == "test"].to_parquet(ROOT / "data" / "locked" / "g1_faom_test.parquet", index=False)
    tv = g[g.split != "test"]
    summ = pd.concat([
        tv.groupby("ipc_main").g1_status.value_counts(normalize=True).rename("share").reset_index().assign(what="g1_status"),
        tv.groupby("ipc_main").y_faom3.value_counts(normalize=True, dropna=False).rename("share").reset_index().assign(what="y_faom3"),
        tv.groupby("ipc_main").restriction_before_faom.mean().rename("share").reset_index().assign(what="restriction_before_faom"),
    ])
    summ.to_csv(ROOT / "reports" / "g1_summary.csv", index=False)
    print(summ.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
