# Evaluation

*Draft by P1. Validation numbers only: the test set is locked until `PREREGISTRATION.md` is frozen.*

*Sources: `reports/ladder_val_core_lr*.csv`, `comparisons_val_core_lr*.csv`, `robustness_val.csv`, `robustness_comparisons_val.csv`, `variance_shares_trainval.csv`. Figures: `reports/figures/`.*

## Protocol

**Task.** Claim 1 at the first non-final rejection: §102 (1) vs §103 only (0).

**Splits.** Temporal and grouped by family:

| Split | Filed | Applications in the core task |
|---|---|---|
| train | before 2012-04-01 | 11,699 |
| validation | 2012-04-01 to 2012-06-30 | 2,551 |
| test | from 2012-07-01 | locked |

**Model.**
- Logistic regression on standardised numeric features (median imputation plus missing indicators) and one-hot fixed effects.
- Fixed effects in every rung: IPC subclass + art unit of the first office action + half-year of the first office action. Levels with fewer than 5 training rows, or unseen in training, share one "infrequent" column. This covers 2.9% of validation rows for art unit.
- PLAN's art unit × half-year interaction is a robustness variant. It has 915 levels, and 5.5% of validation rows hit a level never seen in training.
- The regularisation strength C is chosen by 5-fold cross-validation on the training rows, grouped by family. Validation rows are never used for fitting or tuning.
- A rung runs only if its feature families have values in the training rows.
- LightGBM on the same features is a secondary check.

**Text.**
- **R6-a:** TF-IDF on claim 1 (1–2-grams, vocabulary fit on training rows) + logistic regression. This is the bare text score.
- **M6:** R0 + the R6-a score + the fixed effects. Training rows use out-of-fold scores (5 folds grouped by family).
- **M6+M5:** M5 + the same score. M6+M5 vs M6 therefore isolates the measures, and M6 vs M0 isolates the text.

**Metrics.**
- AUROC (primary), AUPRC against the base rate, log-loss, Brier, and reliability plots.
- 95% CIs come from 2,000 bootstrap resamples **clustered by examiner** (690 examiners in validation).
- Paired ΔAUROC: both models are scored on the same resample.
- Meaningful: ΔAUROC ≥ +0.02 with a CI that excludes 0 (PLAN §5.4).
- Hypothesis coefficients: logit with examiner-clustered SEs and joint cluster-robust Wald tests (`src/eval/inference.py`). The Wald test replaces the LR test, which has no chi-square reference under clustering.

**Leakage and test lock (in `pytest`, also on the real files).**
- No family in two splits.
- No `eval_only` file holds a test-split application.
- No feature file has an outcome column or an `eval_only` column.
- Feature keys must be slice applications.
- `as_of` dates are checked; examiner features must carry a date-provenance column.
- Test labels are absent from `labels.parquet`.
- Only `src/eval/test_run.py` reads `data/locked/`. It needs a frozen pre-registration and the confirmation phrase. It writes a marker before the first locked read and refuses any second run.
- It produces every pre-registered analysis in one call: targets core and multi; pooled, per subclass and per filing quarter.
- Permuting the evaluation labels changes no prediction (`tests/test_models.py`, run on the current code).

## Results on validation (core task, n = 2,551, base rate 54.8%)

| Model | AUROC [95% CI] | AUPRC (lift) | Log-loss | Brier |
|---|---|---|---|---|
| R6-a, text alone | 0.634 [0.609, 0.658] | 0.669 (1.22) | 0.663 | 0.235 |
| M0, controls + fixed effects | 0.674 [0.648, 0.699] | 0.698 (1.27) | 0.643 | 0.226 |
| M6 = M0 + text | 0.681 [0.654, 0.706] | 0.707 (1.29) | 0.640 | 0.224 |

**Paired comparisons.**
- **ΔAUROC M6 − M0 = +0.006 [−0.001, 0.014].** Claim-1 TF-IDF adds little once claim scope, art unit and period are controlled. The gain is below the +0.02 bar in every robustness variant.
- **ΔAUROC M6 − R6-a = +0.047 [0.029, 0.065].** The controls add to the text.
- **Fixed effects matter.** Without them, M0 falls from 0.674 to 0.603 [0.580, 0.625], and the text then adds +0.050 [0.030, 0.071] (M6 vs M0). Much of what text "knows" is art unit and period (threat 11).

**Per subclass (same pooled models).**

| | R6-a | M0 | M6 |
|---|---|---|---|
| A61B (n = 1,061) | 0.632 | 0.665 | 0.679 |
| H04W (n = 1,490) | 0.580 | 0.637 | 0.639 |

**Other checks.**
- **LightGBM M0:** 0.664, below the logistic model.
- **Reference points:** R6-a is in the range of comparable text models (AISeer AUROC about 0.62–0.64; Arts et al. 0.59–0.63).
- **Calibration:** reliability is close to the diagonal (`figures/reliability_val_core_lr.png`). The ladder figure is `figures/ladder_val_core_lr.png`.

M1–M5 wait for the P2/P3 feature files. The primary comparisons M2 vs M0, M4 vs M3, M5 vs M4 and M6+M5 vs M6 run automatically once `features_classic.parquet` and `features_text.parquet` exist.

**Multi-reference target (`y103_multi`, within §103 only).** n = 1,082, base rate 95.2%. M0 reaches AUROC 0.602 [0.500, 0.693]. Single-reference §103 rejections are rare, so H1's multi-reference test is under-powered on this slice.

## Robustness (validation; `robustness_val.csv`, paired deltas in `robustness_comparisons_val.csv`)

| Variant | n | R6-a | M0 | M6 | Δ M6 − M0 [95% CI] |
|---|---|---|---|---|---|
| Temporal split (reference) | 2,551 | 0.634 | 0.674 | 0.681 | +0.006 [−0.001, 0.014] |
| Art unit × half-year interaction FE | 2,551 | 0.634 | 0.665 | 0.671 | +0.006 [−0.003, 0.016] |
| No fixed effects | 2,551 | 0.634 | 0.603 | 0.652 | +0.050 [0.030, 0.071] |
| Random family-grouped split | 2,863 | 0.643 | 0.678 | 0.682 | +0.004 [−0.003, 0.011] |
| Drop flagged office actions | 2,220 | 0.638 | 0.681 | 0.687 | +0.005 [−0.001, 0.012] |
| Application-level labels | 2,693 | 0.633 | 0.662 | 0.671 | +0.009 [0.003, 0.016] |
| A61B only (refit) | 1,061 | 0.626 | 0.666 | 0.676 | +0.010 [−0.003, 0.025] |
| H04W only (refit) | 1,490 | 0.590 | 0.632 | 0.637 | +0.005 [−0.003, 0.012] |

- **Conclusions:** the ranking and the small text gain are stable.
- **Fixed effects:** the additive version beats the sparse interaction by about 0.01 AUROC.
- **Flagged office actions:** dropping them changes nothing (threat 2).

## Examiner and art-unit variance (train + val; `variance_shares_trainval.csv`)

**Model.**
- A mixed logit with crossed random intercepts for examiner and art unit.
- Fit on examiners with ≥ 20 applications: 273 examiners, 8,138 applications.
- For this analysis, claim 1 counts as missing when it was not examined.
- Shares are on the latent scale, without CIs: VB posterior SDs are overconfident.

| Outcome | Examiner, pooled | Art unit, pooled | Examiner, A61B | Examiner, H04W |
|---|---|---|---|---|
| §102 on claim 1 | 11.4% | 5.8% | 5.8% | 20.8% |
| §103 on claim 1 | 20.0% | 0.1% | 8.2% | 24.2% |

Who examines explains a sizeable share of the variance, especially in H04W, where the text is also weakest. Together with the small text gain, this is the reading PLAN §5.4 anticipates: a null text result is informative when the examiner share dominates.

## Pending

- P2/P3 feature files, for rungs M1–M5, M7 and M6+M5.
- PatEx, for Gate G1, PatEx families, `pct_371` and the PatEx `foreign_priority` flag.
- The filled hand audit.
- Freezing `PREREGISTRATION.md`, then one run of `scripts/run_test.py`.
