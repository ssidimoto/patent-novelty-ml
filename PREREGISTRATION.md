# Pre-registration of the test-set run

Status: FROZEN

Frozen on 2026-12-15, before the single run of `scripts/run_test.py`. Supersedes `PREREGISTRATION_DRAFT.md`
(2026-12-08). The decision rows behind each item are in `DECISIONS.md` (2026-12-15).

## What was already seen when this was written (disclosure)

- **Every validation result:** ladder (LR and LightGBM, core / multi / faom_art), robustness table, variance shares,
  H1–H6 on train and validation. Several items below were chosen *after* seeing them; they are marked
  **[post-validation]**. Validation exists for this purpose, and the test split is untouched (`data/locked/` has been
  read by no code so far). Still, a reader should treat these items as less confirmatory than the original ones.
- **The dress rehearsal** of the test-run code on validation (`reports/rehearsal_val/`, same code, fit on train) was
  seen too. It reproduces the earlier validation numbers exactly, and adds two values not seen before: H6 difference of
  gains +0.018 [0.006, 0.031], and the subsets (claim 1 without §101, unflagged).
- **Gates G2 and G3** were decided on training rows only (`DECISIONS.md`), by the rules written in PLAN §4.2 before
  any result.
- **Who decided:** the PROPOSED rows of `DECISIONS.md` and the choices below were confirmed by P1 through a delegated
  AI agent (Claude), on P1's instruction, without a team stand-up. The teammates have not reviewed them.

## Data (fixed by P1)

- Slice: A61B + H04W (main IPC), original, pre-AIA utility applications filed 2011–2012 (26,810 after families).
  Temporal split grouped by family: train < 2012-04-01 ≤ val < 2012-07-01 ≤ test.
- Primary target `core`: claim 1 at the first non-final rejection (CTNF), §102 (1) vs §103 only (0); `noart` excluded.
- Secondary target `multi` (exploratory): within §103 only, `y103_multi` strict (1 if every §103 ground cites ≥ 2
  references, 0 if `cite103_max` = 1, NA if mixed).
- Test labels: `data/locked/labels_test.parquet`, read once by `src/eval/test_run.py`.
- No change to the label or the split since the 2026-12-08 draft.

## Protocol (fixed in code: `src/models/ladder.py`, `src/eval/test_run.py`)

- Logistic regression on standardised features (median imputation + missing indicators) and one-hot fixed effects;
  C by 5-fold CV grouped by family. **For the test run: refit on train + val**, score test.
- Fixed effects in every rung: subclass + art unit of the first CTNF + half-year of the first CTNF (additive;
  levels with < 5 training rows or unseen pooled as "infrequent").
- R6-a = TF-IDF (claim 1) + LR score; M6 = R0 + out-of-fold R6-a score + fixed effects; M6+M5 = M5 + the same score.
- Metrics: AUROC (primary), AUPRC vs base rate, log-loss, Brier, reliability plot.
- Paired ΔAUROC, 95% percentile CI from 2,000 bootstrap resamples clustered by examiner; two-sided bootstrap p.
- **Meaningful:** ΔAUROC ≥ +0.02 with the CI excluding 0, on the pooled test set (PLAN §5.4). Holm correction across
  the four primary comparisons is reported next to the raw p-values.

## Feature list per rung (column names; unchanged from validation)

| Rung | Adds |
|---|---|
| M0 | R0: `claim1_words, n_claims, n_indep_claims, n_codes, small_entity, foreign_priority, pct_371` + fixed effects |
| M1 | R1: `fleming_comp_fam_mg, fleming_comp_fam_sg, fleming_comb_fam_mg, fleming_comb_fam_sg, cum_comb_usage` |
| M2 | R2: `atypicality, peculiarity` (σ as printed in Foster et al. fn. 17); R3: `arts_new_word, arts_new_bigram, arts_new_word_comb` (raw counts, grants-only as-of variant). R4 absent |
| M3 | R5: `maxsim, top10_mean, density` (PaECTER, exact date-masked retrieval, K = 50) |
| M4 | N1: `A1, A2, D_emb, D_ipc` (N2 absent) |
| M5 | N4: `exam_maxsim` |
| M7 | N5: `exam_loo_102, exam_loo_103, au_loo_102, au_loo_103` |
| R6-a, M6, M6+M5 | text score `r6_text_score` as above |

The rung composition is the one validated. G2/G3 = NO-GO change the *status* of comparisons, not the models.

## Gate outcomes

- **G1 = NO-GO** (2026-12-08, scope choice): `faom_art` is not in the test run.
- **G2 = NO-GO** (train): element coverage ranks the examiner's §102 reference worse than whole-document cosine
  when the reference is retrieved. PLAN fallback: whole-claim maxsim; no H1 coverage claim.
- **G3 = NO-GO** (train, out-of-fold): own-examiner similarity does not beat the colleague placebo. PLAN: M5 is not
  added as a primary rung; H4 is reported as null.

## Primary comparisons (core target, pooled test set)

1. **M2 vs M0**: classic measures (R1–R3) over controls and fixed effects. *(original)*
2. **M3 vs M2**: whole-claim similarity (R5) over the classic measures. *(replaces M4 vs M3 under the G2 fallback)*
   **[post-validation]**
3. **M6+M5 vs M6**: all measures over the black-box text model. *(original)*
4. **M7 vs M5**: examiner and art-unit history (N5) over all measures. *(promoted from secondary)* **[post-validation]**

**Secondary (reported, not confirmatory):** M1 vs M0, M2 vs M1, M4 vs M3 (N1, G2 = NO-GO), M5 vs M4 (N4, G3 = NO-GO),
M6+M5 vs M5, M6 vs M0, M6 vs R6-a. Per-subclass and per-filing-quarter results from the same models are descriptive,
as are the two robustness subsets computed in the run: claim 1 without a §101 rejection, unflagged office actions.

**Directions expected** (stated after validation, so they are expectations, not blind predictions): M2 vs M0 ≈ 0;
M3 vs M2 and M6+M5 vs M6 small and positive (< +0.02); M7 vs M5 ≥ +0.02.

## Hypotheses: what the test run tests, and what stays descriptive

| # | On test | Expected sign |
|---|---|---|
| H1 | Not tested on test. G2 = NO-GO withdraws the coverage claims; train/val coefficients stay descriptive. M3 vs M2 is the prediction-side remnant | — |
| H2 (Tan) | LPM with examiner FE, unfamiliarity (−`fleming_comp_fam_mg`, 1 SD) on `y102`, `y103`, `y102_h2`, `y103_h2` | §102: negative (Tan −0.768). §103: no predicted sign |
| H3 | Full plan only; per-subclass comparisons are descriptive | — |
| H4 | Null by G3; M5 vs M4 reported as secondary | — |
| H5 | Not tested on test (needs the locked citations); train/val descriptive | — |
| H6 | ΔAUROC of R0+FE+N5 over R0+FE for `y102_h2` and `y103_h2`, and their difference on the common rows, one examiner-clustered bootstrap | gain(§103) − gain(§102) > 0 |

Test-set coefficients for H1/H4/H5 are not computed. Nothing beyond this list is reported as a test-set result;
any later analysis of the saved test predictions is labelled post hoc.

## Validation-only analyses (never run on test)

LightGBM; the `multi` and `faom_art` ladders beyond what the test run writes; random family-grouped split; no fixed
effects; art unit × half-year interaction; application-level labels; per-subclass refits; variance decomposition.
