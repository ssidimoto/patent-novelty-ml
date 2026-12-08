# P1 pipeline — how to rebuild (one page)

```bash
.venv/bin/python -m pytest -q                       # ~200 tests; real-file leakage checks included
.venv/bin/python scripts/extract_hupd_text.py       # population + HUPD text  (~1 min)
.venv/bin/python scripts/patex_login.py --project <gcp-project>   # once: Google login (browser), cached
.venv/bin/python scripts/fetch_patex_bq.py --project <gcp-project> # PatEx from BigQuery -> data/raw/patex/ (~2 min, ~12 GB scanned)
.venv/bin/python scripts/build_p1.py                # slice, labels (+ G1), locked test files, eval_only, dev files (~45 s)
.venv/bin/python scripts/build_p1_reports.py        # Phase-0, neighbourhood, audit sheet, notes/schemas.md (~1 min)
.venv/bin/python scripts/run_ladder.py              # ladder on validation (+ --model lgbm, --target multi)
.venv/bin/python scripts/run_robustness.py          # robustness table (validation)
.venv/bin/python scripts/run_variance.py            # examiner / art-unit variance shares (train + val)
.venv/bin/python scripts/run_g1.py                  # Gate G1 summary (train + val) -> reports/g1_summary.csv
.venv/bin/python scripts/run_ladder.py --target faom_art   # exploratory only (G1 = NO-GO): prior-art rejection at the first action
# ONCE, with the team, after PREREGISTRATION.md says "Status: FROZEN":
.venv/bin/python scripts/run_test.py --confirm I-HAVE-PREREGISTERED-AND-RUN-THE-TEST-SET-ONCE
```

**PatEx** comes from BigQuery `patents-public-data.uspto_oce_pair` (2017 snapshot; see `data/raw/patex/SOURCE.md`).
`build_p1.py` uses it automatically: population checks (no CON/CIP/DIV, pre-AIA), families, `pct_371`,
`foreign_priority`, and the G1 label `y_faom3` (first action on the merits from `transactions`).

**Where things are:** labels `src/data/labels.py` · claims parser `src/data/claims.py` · slice/labels assembly
`src/data/build.py` · families/split `src/data/families.py`, `splits.py` · metrics/bootstrap/leakage `src/eval/` ·
ladder/text baseline/robustness `src/models/` · G1 `src/data/g1.py` · PatEx export `src/data/patex_bq.py` · decisions `DECISIONS.md`.
