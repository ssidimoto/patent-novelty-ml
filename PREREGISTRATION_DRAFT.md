# Pre-registration — DRAFT (rename to PREREGISTRATION.md and set Status: FROZEN at the integration meeting)

Status: DRAFT

## Data (fixed by P1; see DECISIONS.md)
- Slice: A61B + H04W originals, pre-AIA, filed 2011–2012. Split: train < 2012-04-01 ≤ val < 2012-07-01 ≤ test.
- Primary target: claim 1 at the first non-final rejection, §102 (1) vs §103-only (0); `noart` excluded.
- Test labels: `data/locked/` only, read once by `scripts/run_test.py`.

## Protocol (fixed in code: `src/models/ladder.py`, `src/eval/`)
- Logistic regression; C by 5-fold CV on the training rows, grouped by family. For the test run, refit on train + val.
- R6-a = bare TF-IDF + LR score on claim 1. M6 = R0 + out-of-fold R6-a score + fixed effects; M6+M5 = M5 + the same score.
- Fixed effects in every rung: subclass + art unit of the first CTNF + half-year of the first CTNF (additive; levels with < 5 training rows or unseen pooled as "infrequent"). Art unit × half-year is a robustness variant.
- Metrics: AUROC (primary), AUPRC vs base rate, log-loss, Brier, reliability plot.
- Paired ΔAUROC, 95% percentile CI from 2,000 bootstrap resamples clustered by examiner.
- Meaningful: ΔAUROC ≥ +0.02 with CI excluding 0, on the pooled test set (PLAN §5.4). Per-subclass and per-filing-quarter results (same models) are descriptive.
- Hypothesis coefficients: logit with examiner-clustered SEs, cluster-robust Wald tests (`src/eval/inference.py`).

## Primary comparisons (PLAN §5.3)
1. M2 vs M0 — classic measures over controls
2. M4 vs M3 — doctrine-mapped coverage (A₁, A₂, D) over generic max-similarity (H1, prediction side)
3. M5 vs M4 — examiner-relative novelty (H4; only if Gate G3 = GO)
4. M6+M5 vs M6 — measures over the black-box text model

## To fill at the integration meeting
- Final feature list per rung (column names): TODO
- Gate outcomes: G1 NO-GO (scope choice, 2026-12-08; checks passed, see DECISIONS.md) · G2 TODO · G3 TODO
- Hypotheses H1–H6 with the sign expected for each coefficient: TODO
- Any change to the label or the split since this draft: TODO
