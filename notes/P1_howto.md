# P1 pipeline — how to rebuild (one page)

```bash
.venv/bin/python -m pytest -q                       # ~200 tests; real-file leakage checks included
.venv/bin/python scripts/extract_hupd_text.py       # population + HUPD text  (~1 min)
.venv/bin/python scripts/build_p1.py                # slice, labels, locked test files, eval_only, dev files (~30 s)
.venv/bin/python scripts/build_p1_reports.py        # Phase-0, neighbourhood, audit sheet, notes/schemas.md (~1 min)
.venv/bin/python scripts/run_ladder.py              # ladder on validation (+ --model lgbm, --target multi)
.venv/bin/python scripts/run_robustness.py          # robustness table (validation)
.venv/bin/python scripts/run_variance.py            # examiner / art-unit variance shares (train + val)
.venv/bin/python scripts/run_g1.py                  # Gate G1, once data/raw/patex/transactions.csv exists
# ONCE, with the team, after PREREGISTRATION.md says "Status: FROZEN":
.venv/bin/python scripts/run_test.py --confirm I-HAVE-PREREGISTERED-AND-RUN-THE-TEST-SET-ONCE
```

**When PatEx arrives:** put `continuity_parents.csv`, `foreign_priority.csv`, `transactions.csv` in `data/raw/patex/`,
rerun `build_p1.py` (families switch to PatEx automatically) and `run_g1.py`. Then fill `pct_371` from the `NST`
continuity rows (`src/data/build.py`, currently null) and check `foreign_priority` against PatEx.

**Where things are:** labels `src/data/labels.py` · claims parser `src/data/claims.py` · slice/labels assembly
`src/data/build.py` · families/split `src/data/families.py`, `splits.py` · metrics/bootstrap/leakage `src/eval/` ·
ladder/text baseline/robustness `src/models/` · decisions `DECISIONS.md`.
