# Reproducing the results

Everything here runs on a laptop from the replication package, without a GPU or the raw data. The commands are in the
[README](../README.md#checking-the-results); this page gives the details.

The committed results were produced with Python 3.11.18 and the versions pinned in `requirements.txt`. With Python
3.12.3 and the same pins, a fresh clone installs, passes the tests, and the full re-run reproduces every number
exactly, confidence intervals included. We ran every target below on the replication package (16 cores): every
regenerated file equals the committed one, with a maximum difference of 0. That covers the 18 result files of the
validation and training analyses, and the 9 data files of the test run, including the per-application predictions.

On other setups, the solver can stop at a slightly different point for the models that include the TF-IDF score. On
macOS with Python 3.13, the model M5 + TF-IDF (code `M6+M5`) differs in its third decimal; step 3 of the
[notebook](../notebooks/check_test_results.ipynb) shows which numbers change.

## The replication package

The analyses read four processed tables: one row per application, labels, and two feature files. The GPU stage
(embeddings of claims and of 745,475 prior documents) and the 61 GB of raw data are not needed to re-run them.
`replication/data.tar.gz` (17 MB, built by `scripts/reproduction/make_replication_data.py`) contains the files below.
`make data` extracts it.

| File                                           | Content                                                                                                          |
| ---------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `data/processed/slice.parquet`               | 26,810 applications: dates, IPC subclass, art unit, family, split, claim-1 text, form controls, examiner key     |
| `data/processed/labels.parquet`              | train and validation labels (claim 1 at the first non-final rejection)                                           |
| `data/processed/features_classic.parquet`    | R1 Fleming familiarity, R2 atypicality and peculiarity, R3 Arts et al. new words, N5 examiner and art-unit rates |
| `data/processed/features_text.parquet`       | R5 PaECTER similarity, N1 element coverage, N4 examiner-relative familiarity (outputs of the GPU stage)          |
| `data/processed/parts/oa_refs.parquet`       | references the examiner cited in the first rejection (H5 recall)                                                 |
| `data/processed/parts/n1_candidates.parquet` | our 50 retrieved documents per application (H5 recall)                                                           |
| `data/test_labels/labels_test.parquet`       | test labels, used only by `scripts/reproduction/reproduce_test.py` and the notebook                            |
| `data/MANIFEST.sha256`                       | checksums, verified by `make data`                                                                             |

`slice.parquet` differs from our full build in two ways:

- **No full text.** It leaves out the title, abstract and full claims (57 of 66 MB), which no analysis reads.
- **No examiner names.** It leaves out the name columns and replaces the examiner key (a normalised name) by `E0001`,
  `E0002`, … in the sorted order of the names. The order is kept, so every bootstrap resample and fixed effect is
  unchanged.

## Make targets

`make help` lists them. Nothing is written into `results/`: re-runs go to `reproduction/`, which git ignores.

| Target                  | What it runs                                                                                                                                                                                                 | Time         |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------ |
| `make test`           | `pytest`: labels, claim parser, families and split, every feature (no use of future data), metrics, bootstrap, the test-run guard, and the leakage checks on the real files                                | about 1 min  |
| `make table1`         | the two post hoc runs behind Fig. 1 and the "Alone" column of Table I (validation and test) with 2,000 draws, then the exact check of their four files                                                       | about 3 min  |
| `make notebook`       | `notebooks/check_test_results.ipynb`: retrains the models, scores the test set and checks every test-set number of the report against `results/` and the report's text (into `reproduction/notebook/`) | about 10 min |
| `make -j4 quick`      | every analysis below with 200 bootstrap draws, then `check_reproduction.py --quick` (point estimates only)                                                                                                 | about 40 min |
| `make -j4 reproduce`  | every analysis below with the committed numbers of draws, then `check_reproduction.py` (everything)                                                                                                        | about 1 h    |
| `make reproduce-test` | the test run, re-executed into `reproduction/results/test_preregistered/`, then the check of its 9 files (see [The test run](#the-test-run))                                                                | about 1 h    |
| `make check`          | `check_reproduction.py` on `reproduction/results/` (after `reproduce` and/or `reproduce-test`)                                                                                                       | seconds      |
| `make tables`         | regenerates `report/generated/` and `report/figures/` from `results/`; afterwards `git status report/` should show no change                                                                         | seconds      |
| `make report`         | builds `report/report.pdf` (needs LaTeX; or upload `report/` to Overleaf and compile `report.tex`)                                                                                                     | seconds      |

Times are for 16 cores, except the notebook (one core of a laptop).

The analyses that `quick` and `reproduce` run are below. Each is one make target, so `-j` runs them in parallel.

| Make target      | Script (in `scripts/analysis/`)    | Result files (in `results/`)                                                                                        |
| ---------------- | ------------------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| `rehearsal`    | `rehearse_test_run.py`             | `validation_rehearsal/`: the test-run code fit on train and scored on validation                                    |
| `posthoc-val`  | `posthoc_groups.py --split val`    | `posthoc_groups/*_val.csv` (Fig. 1, validation)                                                                     |
| `posthoc-test` | `posthoc_groups.py --split test`   | `posthoc_groups/*_test.csv` (Fig. 1 and the "Alone" column of Table I; labels from the frozen test-run predictions) |
| `lgbm`         | `ladder.py --model lgbm --no-text` | `robustness/comparisons_val_core_lgbm.csv` (LightGBM check)                                                         |
| `robustness`   | `robustness.py`                    | `robustness/robustness_val.csv`, `robustness/robustness_comparisons_val.csv` (Table II, validation block)         |
| `variance`     | `variance.py`                      | `robustness/variance_shares_trainval.csv` (Fig. 2b)                                                                 |
| `hypotheses`   | `hypotheses.py`                    | `hypotheses/` (H1, H5)                                                                                              |
| `g3`           | `g3_r6b.py`                        | `gates/g3_gate_train.csv` (check of examiner familiarity, gate G3)                                                  |
| `g2`           | `g2_subsets.py`                    | `gates/g2_gate_subsets.csv` (check of element coverage, gate G2)                                                    |

## What the check compares

`scripts/reproduction/check_reproduction.py` takes each committed result file that the package can regenerate and
finds its re-run. It matches rows on their text columns (model, comparison, subset, …) and requires every number to
agree within 5e-4, which is below the 0.001 precision of the report. With `--quick` it skips the bootstrap columns
(CIs, p-values, draw counts), because 200 draws do not give the committed CIs. It also checks that no analysis
recorded an error and that the per-application predictions agree.

A few result files cannot be regenerated from the package, and the check lists them:

| File (in `results/`)                                               | Why it is not regenerated                                                                                                                           |
| -------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| `data_checks/label_yield.csv`, `data_checks/phase0_criteria.csv` | need the raw HUPD, office-action and PatEx files (`scripts/build_data/`)                                                                          |
| `robustness/r6b_val.csv`                                           | R6-b needs the 1,024-dimensional PaECTER claim embeddings (55 MB, GPU stage)                                                                        |
| `gates/g2_ranks_train.parquet`                                     | GPU stage output (`scripts/gpu/n1_coverage.py`). It is committed, and `gates/g2_gate_subsets.csv` is re-derived from it                         |
| `data_checks/audit_claude.csv`                                     | the label audit: five AI readers, who did not see our labels, read 50 office-action letters in the USPTO file wrappers (data section of the report) |

## Where each number of the report comes from

No number in the report is typed by hand, apart from design constants (the +0.02 bar, K = 50, …), figures quoted from
the literature, two rounded descriptions (about 350 art units; AUROC near 0.75 in the ethics appendix) and two corpus
counts. Those two counts are the 745,475 prior documents (`parts/corpus_ids.parquet`) and the 550,771 non-final
rejections in the examiner history (`eval_only/examiner_history.parquet`; N5 uses the 412,989 of them that are first
rejections), both in the full build only. Two scripts turn the result files into LaTeX:

- `scripts/report/make_ladder_numbers.py` writes `report/generated/numbers.tex` (ladder macros from
  `validation_rehearsal/` and `test_preregistered/`) and `r6b.tex`.
- `scripts/report/make_tables_figures.py` writes `short_numbers.tex`, the two tables (`tab_ladder.tex`,
  `tab_robust.tex`) and the two figures.

In the table, `test/` stands for `test_preregistered/used_in_report/`.

| In the report                                                  | Result file(s) in `results/`                                                                | Produced by                                                |
| -------------------------------------------------------------- | --------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| Abstract, Table I (the ladder: AUROC, steps)                   | `test/{metrics,comparisons}_test.csv`, `validation_rehearsal/…_val.csv`                  | `run_test.py` (once), `rehearse_test_run.py`           |
| Fig. 1, "Alone" column of Table I (groups vs M0)               | `posthoc_groups/{metrics,comparisons}_{val,test}.csv`                                       | `posthoc_groups.py`                                      |
| Checks of coverage and familiarity (gates G2, G3)              | `gates/g2_gate_subsets.csv`, `gates/g3_gate_train.csv`                                    | `g2_subsets.py`, `g3_r6b.py`                           |
| Table II (robustness)                                          | `test/comparisons_test.csv` (subsets), `robustness/robustness*_val.csv`                   | `run_test.py`, `robustness.py`                         |
| Fig. 2 (H6 gains, variance shares)                             | `validation_rehearsal/h6_*`, `test/h6_*`, `robustness/variance_shares_trainval.csv`     | `rehearse_test_run.py`, `run_test.py`, `variance.py` |
| H1 joint logit, multi-reference A2                             | `hypotheses/hypotheses_h1_*_train.csv`, `hypotheses/hypotheses_prediction_deltas_val.csv` | `hypotheses.py`                                          |
| Retrieval recall (47–52%, top 50)                             | `hypotheses/hypotheses_h5_recall.csv`                                                       | `hypotheses.py`                                          |
| LightGBM check                                                 | `robustness/comparisons_val_core_lgbm.csv`                                                  | `ladder.py --model lgbm --no-text`                       |
| PaECTER + logistic regression (R6-b)                           | `robustness/r6b_val.csv`                                                                    | `g3_r6b.py` (with embeddings)                            |
| Data section: yield, Phase-0 rule, audit                       | `data_checks/`                                                                              | `build_slice_labels.py`, `build_data_checks.py`, audit |
| Calibration (Brier, log-loss), subsets, multi-reference target | `test/metrics_test.csv`, `test/comparisons_test.csv`                                      | `run_test.py`                                            |

## The test run

- **Before the test.** Every modelling choice was made on train and validation only. The validity gates G1–G3 were
  decided on training data. The analysis plan was then frozen in `PREREGISTRATION.md` (commit `d5f6bd2`): models, primary comparisons with Holm
  correction, the +0.02 bar, subsets and hypotheses. The file was removed from the repository after the test run,
  because its file names are out of date. `run_info.json` records its SHA-256, so the frozen plan can still be
  checked: `git show d5f6bd2:PREREGISTRATION.md | shasum -a 256` gives `783ad756…`, the value in
  `results/test_preregistered/run_info.json`.
- **The test run.** `scripts/analysis/run_test.py` is the only code that reads `data/locked/`. It refused to run
  unless the plan said `Status: FROZEN`, and it refuses a second run. It ran once on 2026-12-15. Its outputs are
  frozen in `results/test_preregistered/`. All test numbers in the report come from that run, or from saved
  predictions of it. The run wrote its files into one folder (`reports/test_run/` at the time); they were later
  sorted, byte for byte unchanged, into `used_in_report/` and `not_in_report/`.
- **Reproduction for checking.** `make reproduce-test` and the notebook run the same code (`src/eval/test_run.py`)
  with the same settings, on the test labels shipped in the package. They write only into `reproduction/` or nothing
  at all. This re-executes the frozen analysis and changes no choice, so it is not a second test run.
- **Post hoc analyses.** The group comparisons of Fig. 1 (each group added to M0 alone, rather than the cumulative
  ladder) were added after the test run, for the report. They were declared in commit `3b71e32` (2026-12-16) before
  they were run, and the report labels them post hoc. They reuse the labels saved by the test run.
- **Pre-registered but not discussed in the report.** The replication of Tan (2023) (H2:
  `results/test_preregistered/not_in_report/h2_tan_test.csv`, specification in `scripts/analysis/h2_tan.py`).
- **Code changed since the test run.** The test-run code (`src/eval/test_run.py`, `src/models/`,
  `scripts/analysis/run_test.py`, `scripts/analysis/h2_tan.py`) changed only in file paths and comments, when the
  repository was reorganised. This command shows every change since the commit of the test results:
  ```bash
  git diff -M 2798e58 HEAD -- src/eval/test_run.py src/models scripts/run_test.py scripts/p2_run_h2.py \
      scripts/analysis/run_test.py scripts/analysis/h2_tan.py
  ```
- **Left out of the repository.** Exploratory work that the report does not use was removed: exploratory notebooks,
  literature notes, the long draft of the report, the exploratory first-action target (gate G1 = NO-GO). It remains
  in the git history up to commit `abbfebd`. The planning documents (research plan, team work plan, file schemas,
  audit protocol) remain in the history up to commit `27b3fc8`.

## Privacy

The replication package replaces examiner names by codes. This is pseudonymisation, not anonymisation: application
numbers are public, so the examiner of an application can be looked up. The two per-application prediction files of
the test run (`results/test_preregistered/`) still carry the examiner names as written by the frozen run.
