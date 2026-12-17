# Not a Surprise! Predicting §102 and §103 rejections from patent text

EPFL CS-433 (Machine Learning), project 2. Anas Sidi Mohamed, Vijay Soucramanien, Nolan Pradervand.

US patent examiners reject a claim for lack of novelty in two legally distinct ways: **§102** (anticipation: one earlier
document discloses every element) or **§103** (obviousness: a predictable combination of known elements). We ask
whether the novelty of an application's text, measured before the first office action, predicts which of the two its
first claim receives. The data are 26,810 US utility applications filed in 2011–2012 in medical devices (IPC A61B) and
wireless networks (H04W). For 19,912 of them, claim 1 was rejected under §102 or under §103 only, and this is our
binary label. The analysis was pre-registered, and the held-out test set was evaluated once.

The report is [`tex/report.tex`](tex/report.tex). This README explains how to check its numbers.

**Contents**

1. [Main result](#main-result)
2. [Quick start (about 5 minutes)](#quick-start-about-5-minutes)
3. [Reproducing the results](#reproducing-the-results)
4. [Where each number of the report comes from](#where-each-number-of-the-report-comes-from)
5. [Repository structure](#repository-structure)
6. [Full pipeline from the raw data](#full-pipeline-from-the-raw-data)
7. [Pre-registration, test set and post hoc analyses](#pre-registration-test-set-and-post-hoc-analyses)
8. [Data sources, licences and privacy](#data-sources-licences-and-privacy)

## Main result

The test set has 5,683 applications, 56.1% of them §102. Each row adds one group of measures to the baseline M0. M0 is
a logistic regression on the form of the application (claim-1 length, claim counts, IPC codes, entity size,
priority) with fixed effects for subclass, art unit and half-year. The first group is classic novelty (R1–R3). The
next are measures aimed at the two legal tests: generic PaECTER similarity to dated prior art (R5) and a new
element-by-element coverage (N1). The last are measures of the examiner: a new examiner-relative familiarity (N4) and
the examiner's past rejection rates (N5). Each model is compared with M0 by ΔAUROC, with a 95% CI from a bootstrap
clustered by examiner (2,000 draws). The file is `reports/posthoc_groups/comparisons_test.csv`, which is Table I of
the report.

| Model (each is M0 + one group) | Test AUROC | ΔAUROC vs M0 [95% CI]     |
| ------------------------------ | ---------- | -------------------------- |
| M0 baseline                    | 0.687      |                            |
| + classic novelty (R1–R3)      | 0.687      | +0.000 [−0.003, +0.003]    |
| + generic similarity (R5)      | 0.691      | +0.005 [+0.000, +0.009]    |
| + element coverage (N1)        | 0.690      | +0.003 [−0.002, +0.008]    |
| + R5 + N1                      | 0.692      | +0.005 [−0.000, +0.011]    |
| + examiner familiarity (N4)    | 0.687      | +0.001 [−0.001, +0.002]    |
| + examiner history (N5)        | 0.751      | **+0.064 [+0.050, +0.080]** |

- **Novelty measures:** no novelty measure adds even 0.01 AUROC. Both new measures (N1 and N4) failed the validity
  gates we set on training data (G2 and G3).
- **Examiner history:** only the examiner's history helps. In the pre-registered ladder it adds +0.062 [+0.048,
  +0.077] over all the other measures (Holm-adjusted p = 0.004).
- **§103 vs §102:** the examiner's history helps more for §103 than for §102. The difference of gains is +0.027
  [+0.017, +0.037].

## Quick start (about 5 minutes)

You need Linux or macOS (on Windows, use WSL), `make`, `tar`, Python 3.11 or 3.12 and about 1 GB of disk space. The
committed results were produced with Python 3.11.18 and the versions pinned in `requirements.txt`. A fresh clone with
Python 3.12.3 and the same pins installs, passes the tests and reproduces the point estimates exactly.

```bash
git clone <this repository> && cd <repository folder>
make setup     # .venv + pinned packages, about 1 min (PYTHON=python3.11 make setup to choose the interpreter)
make data      # extracts replication/data.tar.gz (17 MB) into data/ and verifies the SHA-256 checksums
make test      # unit tests and leakage checks, including the checks on the real data, about 1 min
make table1    # re-runs Table I (validation and test, 2,000 draws) and checks it exactly, about 3 min
```

`make table1` ends with a table that marks every result file PASS or FAIL against the committed one (see
[below](#what-the-check-compares)). To check everything else:

- `make -j4 quick` (about 40 min) re-runs every analysis with 200 bootstrap draws and compares the point estimates.
- `make -j4 reproduce` (about 1 h) re-runs them with the committed numbers of draws and compares everything,
  confidence intervals included.
- `make reproduce-test` (about 1 h) re-executes the test run and compares its 9 files with the frozen ones.

`make help` lists every target. Nothing is written into `reports/`: re-runs go to `reproduction/`, which git ignores.

## Reproducing the results

We ran every target below on the replication package (16 cores). Every regenerated file equals the committed one, with
a maximum difference of 0: 24 result files of the validation and training analyses, and the 9 files of the test run,
including the per-application predictions.

### What the replication package contains

The analyses read four processed tables: one row per application, labels, and two feature files. The GPU stage
(embeddings of claims and of 745,475 prior documents) and the 61 GB of raw data are not needed to re-run them.
`replication/data.tar.gz` (17 MB, built by `scripts/make_replication_data.py`) contains the files below. `make data`
extracts it.

| File                                         | Content                                                                    |
| -------------------------------------------- | -------------------------------------------------------------------------- |
| `data/processed/slice.parquet`               | 26,810 applications: dates, IPC subclass, art unit, family, split, claim-1 text, form controls, examiner key |
| `data/processed/labels.parquet`              | train and validation labels (claim 1 at the first non-final rejection)     |
| `data/processed/features_classic.parquet`    | R1 Fleming familiarity, R2 atypicality and peculiarity, R3 Arts et al. new words, N5 examiner and art-unit rates |
| `data/processed/features_text.parquet`       | R5 PaECTER similarity, N1 element coverage, N4 examiner-relative familiarity (outputs of the GPU stage) |
| `data/processed/parts/oa_refs.parquet`       | references the examiner cited in the first rejection (H5 recall)           |
| `data/processed/parts/n1_candidates.parquet` | our 50 retrieved documents per application (H5 recall)                     |
| `data/test_labels/labels_test.parquet`       | test labels, used only by `scripts/reproduce_test.py`                      |
| `data/MANIFEST.sha256`                       | checksums, verified by `make data`                                         |

`slice.parquet` differs from our full build in two ways:

- **No full text.** It leaves out the title, abstract and full claims (57 of 66 MB), which no analysis reads.
- **No examiner names.** It leaves out the name columns and replaces the examiner key (a normalised name) by `E0001`,
  `E0002`, … in the sorted order of the names. The order is kept, so every bootstrap resample and fixed effect is
  unchanged.

We checked that both re-runs below reproduce the committed numbers on this package, CIs included.

### Make targets

| Target                | What it runs                                                                                                     | Time on 16 cores |
| --------------------- | ---------------------------------------------------------------------------------------------------------------- | ---------------- |
| `make test`           | `pytest`: labels, claim parser, families and split, every feature (no use of future data), metrics, bootstrap, the test-run guard, and the leakage checks on the real files | about 1 min |
| `make table1`         | the two post hoc runs behind Table I (validation and test) with 2,000 draws, then the exact check of their four files | about 3 min |
| `make -j4 quick`      | every analysis below with 200 bootstrap draws, then `check_reproduction.py --quick` (point estimates only)       | about 40 min     |
| `make -j4 reproduce`  | every analysis below with the committed numbers of draws, then `check_reproduction.py` (everything)            | about 1 h        |
| `make reproduce-test` | the pre-registered test run, re-executed into `reproduction/reports/test_run/`, then the check of its 9 files (see [Pre-registration](#pre-registration-test-set-and-post-hoc-analyses)) | about 1 h |
| `make check`          | `check_reproduction.py` on `reproduction/reports/` (after `reproduce` and/or `reproduce-test`)                 | seconds          |
| `make tables`         | regenerates `tex/generated/` and `tex/figures/` from `reports/`; afterwards `git status tex/` should show no change | seconds     |
| `make report`         | builds `tex/report.pdf` (needs LaTeX; or upload `tex/` to Overleaf and compile `report.tex`)                    | seconds          |

The analyses that `quick` and `reproduce` run are below. Each is one make target, so `-j` runs them in parallel.

| Make target    | Script                                  | Result files (in `reports/`)                                                          |
| -------------- | --------------------------------------- | ------------------------------------------------------------------------------------- |
| `rehearsal`    | `scripts/rehearse_test_run.py`          | `rehearsal_val/`: the test-run code fit on train and scored on validation             |
| `posthoc-val`  | `scripts/posthoc_groups.py --split val` | `posthoc_groups/*_val.csv` (Table I, validation)                                      |
| `posthoc-test` | `scripts/posthoc_groups.py --split test`| `posthoc_groups/*_test.csv` (Table I, test; labels from the frozen test-run predictions) |
| `lgbm`         | `scripts/run_ladder.py --model lgbm --no-text` | `ladder_val_core_lgbm.csv`, `comparisons_val_core_lgbm.csv` (LightGBM check)          |
| `robustness`   | `scripts/run_robustness.py`             | `robustness_val.csv`, `robustness_comparisons_val.csv` (Table III, validation block)  |
| `variance`     | `scripts/run_variance.py`               | `variance_shares_trainval.csv` (Fig. 2b)                                              |
| `hypotheses`   | `scripts/p23_hypotheses.py`             | `hypotheses_h1_*`, `hypotheses_h5_recall.csv`, `hypotheses_prediction_deltas_val.csv` (H1, H5) |
| `g3`           | `scripts/p3_g3_r6b.py`                  | `g3_gate_train.csv` (gate G3, Table II)                                                |
| `g2`           | `scripts/g2_subsets.py`                 | `g2_gate_subsets.csv` (gate G2, Table II)                                              |

### What the check compares

`scripts/check_reproduction.py` takes each committed result file that the package can regenerate and finds its re-run.
It matches rows on their text columns (model, comparison, subset, …) and requires every number to agree within 5e-4,
which is below the 0.001 precision of the report. With `--quick` it skips the bootstrap columns (CIs, p-values, draw
counts), because 200 draws do not give the committed CIs. It also checks three things:

- no analysis recorded an error;
- the per-application predictions agree;
- the SHA-256 of `PREREGISTRATION.md` equals the one recorded by the test run.

A few result files cannot be regenerated from the package, and the check lists them:

| File                        | Why it is not regenerated                                                                     |
| --------------------------- | --------------------------------------------------------------------------------------------- |
| `label_yield.csv`, `phase0_criteria.csv`, `neighbourhood_summary.csv` | need the raw HUPD, office-action and PatEx files (`scripts/build_p1.py`, `build_p1_reports.py`) |
| `r6b_val.csv`               | R6-b needs the 768-dimensional PaECTER claim embeddings (55 MB, GPU stage)                     |
| `g2_ranks_train.parquet`    | GPU stage output (`scripts/p3_n1.py`). It is committed, and `g2_gate_subsets.csv` is re-derived from it |
| `audit_claude.csv`          | the label audit. Five AI readers checked 50 office-action letters ([docs/audit_protocol.md](docs/audit_protocol.md)); their reasons are in `audit_claude_grounds.json` |

## Where each number of the report comes from

No number in the report is typed by hand, apart from design constants (the +0.02 bar, K = 50, …), figures quoted from
the literature, two rounded descriptions (about 350 art units; AUROC near 0.75 in the ethics appendix) and two corpus
counts. Those two counts are the 745,475 prior documents (`parts/corpus_ids.parquet`)
and the 550,771 non-final rejections in the examiner history (`eval_only/examiner_history.parquet`; N5 uses the
412,989 of them that are first rejections), both in the full build only. Two
scripts turn the result files into LaTeX:

- `scripts/make_report_tables.py` writes `tex/generated/numbers.tex` (ladder macros from `rehearsal_val/` and
  `test_run/`) and `r6b.tex`.
- `scripts/make_short_report.py` writes `short_numbers.tex`, the two tables (`tab_ladder.tex`, `tab_robust.tex`)
  and the two figures.

| In the report                                    | Result file(s) in `reports/`                                                  | Produced by |
| ------------------------------------------------ | ----------------------------------------------------------------------------- | ----------- |
| Abstract, ladder numbers (`\t…`, `\v…` macros)   | `test_run/{metrics,comparisons}_test.csv`, `rehearsal_val/…_val.csv`         | `run_test.py` (once), `rehearse_test_run.py` |
| Table I, Fig. 1 (groups vs M0)                   | `posthoc_groups/{metrics,comparisons}_{val,test}.csv`                         | `posthoc_groups.py` |
| Table II (gates G2, G3)                          | `g2_gate_subsets.csv`, `g3_gate_train.csv`                                    | `g2_subsets.py`, `p3_g3_r6b.py` |
| Table III (robustness)                           | `test_run/comparisons_test.csv` (subsets), `robustness*_val.csv`              | `run_test.py`, `run_robustness.py` |
| Fig. 2 (H6 gains, variance shares)               | `rehearsal_val/h6_*`, `test_run/h6_*`, `variance_shares_trainval.csv`         | `rehearse_test_run.py`, `run_test.py`, `run_variance.py` |
| H1 joint logit, multi-reference A2               | `hypotheses_h1_core_train.csv`, `hypotheses_h1_multi_train.csv`, `hypotheses_prediction_deltas_val.csv` | `p23_hypotheses.py` |
| Retrieval recall (47–52%, top 50)                | `hypotheses_h5_recall.csv`                                                    | `p23_hypotheses.py` |
| LightGBM check                                   | `comparisons_val_core_lgbm.csv`                                               | `run_ladder.py --model lgbm --no-text` |
| PaECTER + logistic regression (R6-b)             | `r6b_val.csv`                                                                 | `p3_g3_r6b.py` (with embeddings) |
| Data section: yield, Phase-0 rule, audit         | `label_yield.csv`, `phase0_criteria.csv`, `audit_claude.csv`                  | `build_p1.py`, `build_p1_reports.py`, audit |
| Calibration (Brier, log-loss), subsets, multi-reference target | `test_run/metrics_test.csv`, `test_run/comparisons_test.csv`    | `run_test.py` |

## Repository structure

```
├── README.md                 this file
├── PREREGISTRATION.md        frozen analysis plan (its SHA-256 is recorded in reports/test_run/run_info.json)
├── DECISIONS.md              dated log of every design decision, gate outcome and post hoc analysis
├── Makefile                  setup, data, test, quick, reproduce, reproduce-test, check, tables, report
├── requirements.txt          pinned packages for the analyses and tests (Python 3.11)
├── requirements-rebuild.txt  extra packages to rebuild the data from raw (BigQuery; GPU stage)
├── replication/data.tar.gz   replication package (17 MB), extracted by `make data`
├── src/                      library code (tested)
│   ├── data/                 population, claim parser, labels, families and temporal split, Phase-0, audit sheet
│   ├── classic/              R1 Fleming familiarity, R2 atypicality/peculiarity, R3 Arts et al. new words
│   ├── examiner/             examiner history and N5 leave-one-out rejection rates
│   ├── text/                 claim-1 element splitter and N1 doctrine-mapped coverage
│   ├── models/               modelling table, model ladder (M0–M7, R6-a, M6), TF-IDF baseline, robustness variants
│   ├── eval/                 metrics, examiner-clustered bootstrap, clustered inference, leakage checks, test run
│   ├── analysis/             examiner / art-unit variance shares (mixed-effects logit)
│   └── paths.py              output folder (reports/ or $REPORTS_DIR)
├── scripts/                  entry points, in pipeline order below
├── slurm/gpu.sbatch          SLURM job used for the GPU stage on the EPFL cluster
├── tests/                    pytest suite
├── reports/                  committed results cited in the report
│   ├── test_run/             the single pre-registered test run (frozen)
│   ├── rehearsal_val/        the same code run train → validation
│   ├── posthoc_groups/       declared post hoc group comparisons (Table I)
│   └── *.csv                 validation, train-only gates and hypotheses, data statistics
├── tex/                      the report: report.tex, references.bib, generated/ (tables and macros), figures/
└── docs/                     planning documents: PLAN.md (research plan), TEAM_WORKPLAN.md (data contract),
                              schemas.md (columns of every file), audit_protocol.md
```

Scripts, by stage:

| Stage | Scripts |
| ----- | ------- |
| Raw data | `download_hupd.sh`, `patex_login.py`, `fetch_patex_bq.py` |
| Labels and slice (P1) | `extract_hupd_text.py`, `build_p1.py`, `build_p1_reports.py` |
| Classic and examiner features (P2) | `p2_build_classic_codes.py` (R1, R2), `p2_build_arts.py` (R3), `p2_build_examiner.py` (N5), `p2_assemble.py`, `p2_run_h2.py` (Tan's specification, loaded by the test run) |
| Text features, GPU (P3) | `p3_corpus_ids.py`, `p3_extract_corpus.py`, `p3_embed.py`, `p3_retrieve.py` (R5, N4), `p3_g2_refs.py`, `p3_n1.py` (N1, G2), `p3_assemble.py` |
| Analyses | `run_ladder.py`, `rehearse_test_run.py`, `run_test.py`, `posthoc_groups.py`, `run_robustness.py`, `run_variance.py`, `p23_hypotheses.py`, `p3_g3_r6b.py`, `g2_subsets.py` |
| Reproduction | `make_replication_data.py`, `reproduce_test.py`, `check_reproduction.py` |
| Report | `make_report_tables.py`, `make_short_report.py` |

## Full pipeline from the raw data

You do not need this to check the results: the replication package starts after step 4. It needs about 70 GB of
disk, a Google Cloud project (the free BigQuery sandbox is enough), and a GPU for step 4. Run everything from the
repository root with `.venv/bin/python` after `pip install -r requirements-rebuild.txt`.

1. **Raw data** (into `data/raw/`, git-ignored):
   - HUPD metadata and the 2011–2012 archives (about 10 GB): `scripts/download_hupd.sh`.
   - The other year archives for step 4 (prior-art corpus filed 2004–2012, examiner dockets up to 2015):
     `scripts/download_hupd.sh -d <cluster folder> -y "2004 2005 … 2015"`.
   - The USPTO Office Action Research Dataset (Lu et al.: `office_actions.csv`, `rejections.csv`, `citations.csv`)
     into `data/raw/lu/`.
   - PatEx from BigQuery: `scripts/patex_login.py --project <gcp-project>` once, then
     `scripts/fetch_patex_bq.py --project <gcp-project>` into `data/raw/patex/`.
   - For R3, the Arts et al. data from Zenodo (record 3515985). The commands are in the docstring of
     `scripts/p2_build_arts.py`.
2. **Slice and labels:** run `scripts/extract_hupd_text.py`, then `scripts/build_p1.py` and
   `scripts/build_p1_reports.py`. They write:
   - `data/processed/slice.parquet` and `labels.parquet`;
   - the test labels into `data/locked/`, which nothing but the test run reads;
   - the outcome files used for evaluation only into `data/eval_only/`;
   - the yield, Phase-0 and audit sheet into `reports/`.
3. **Classic and examiner features:** run `scripts/p2_build_classic_codes.py`, then `scripts/p2_build_arts.py`,
   `scripts/p2_build_examiner.py` and `scripts/p2_assemble.py`. The result is
   `data/processed/features_classic.parquet`.
4. **Text features (GPU).**
   - Locally: run `scripts/p3_corpus_ids.py` and `scripts/p3_g2_refs.py`.
   - Copy the repository and `data/processed/` to the cluster. **Never copy `data/locked/`.**
   - On the cluster, with `PROJECT` set as in `slurm/gpu.sbatch`, run these jobs in order. Time, memory and CPU
     flags are indicative and depend on the partition:
     ```bash
     sbatch -J extract --partition=l40s --cpus-per-task=24 --mem=180G --time=03:00:00 \
            slurm/gpu.sbatch scripts/p3_extract_corpus.py --hupd $PROJECT/hupd --workers 24
     sbatch -J emb-focal slurm/gpu.sbatch scripts/p3_embed.py --what focal    --out $PROJECT/emb
     sbatch -J emb-elem  slurm/gpu.sbatch scripts/p3_embed.py --what elements --out $PROJECT/emb
     for s in 0 1 2 3; do sbatch -J emb-docs$s slurm/gpu.sbatch scripts/p3_embed.py --what docs --shard $s --nshards 4 --out $PROJECT/emb; done
     sbatch -J retrieve --time=03:00:00 slurm/gpu.sbatch scripts/p3_retrieve.py --emb $PROJECT/emb      # R5, N4, top-50 candidates
     for s in 0 1 2 3; do sbatch -J emb-pass$s --time=04:00:00 slurm/gpu.sbatch scripts/p3_embed.py --what passages --shard $s --nshards 4 --out $PROJECT/emb --batch 512; done
     sbatch -J n1 --time=08:00:00 --cpus-per-task=16 --mem=92G slurm/gpu.sbatch scripts/p3_n1.py --emb $PROJECT/emb   # N1, G2
     ```
     Chain the jobs with `--dependency=afterok:<job id>`.
   - Copy `data/processed/parts/` back, plus `reports/g2_ranks_train.parquet`.
   - Run `scripts/p3_assemble.py`, which writes `data/processed/features_text.parquet`.
5. **Analyses:** run the scripts of the analysis table above without `REPORTS_DIR`, so they write into `reports/`. Also
   run `scripts/p3_g3_r6b.py` (G3, and R6-b with the claim embeddings) and `scripts/run_ladder.py` (the validation
   ladder). `posthoc_groups.py --split test` refuses to run once its committed result exists.
6. **Test run (done once, 2026-12-15):**
   `scripts/run_test.py --confirm I-HAVE-PREREGISTERED-AND-RUN-THE-TEST-SET-ONCE`. It refuses to run if
   `reports/test_run/` exists.
7. **Report:** `make tables`, then `make report`.

`scripts/make_replication_data.py --source <full checkout>` packs the outputs of steps 2–4 into the replication
package.

## Pre-registration, test set and post hoc analyses

- **Before the test.** Every modelling choice was made on train and validation only. The validity gates G1–G3 were
  decided on training data, and every decision is logged with its date in `DECISIONS.md`. The analysis plan was then
  frozen in `PREREGISTRATION.md`: models, primary comparisons with Holm correction, the +0.02 bar, subsets and
  hypotheses.
- **The test run.** `scripts/run_test.py` is the only code that reads `data/locked/`. It refuses to run unless the
  plan says `Status: FROZEN`, and it refuses a second run. It ran once on 2026-12-15. Its outputs are frozen in
  `reports/test_run/`, and `run_info.json` records the SHA-256 of the plan. All test numbers in the report come from
  that run, or from saved predictions of it.
- **Reproduction for checking.** `make reproduce-test` runs the same function (`src/eval/test_run.py::evaluate`)
  with the same settings, on the test labels shipped in the package. It writes only into `reproduction/` and
  `check_reproduction.py` compares the result with the frozen run. This re-executes the frozen analysis and changes
  no choice, so it is not a second test run.
- **Post hoc analyses.** The group comparisons of Table I (each group added to M0 alone, rather than the cumulative
  ladder) were added after the test run, for the report. They were declared in `DECISIONS.md` before they were run
  (2026-12-16), and the report labels them post hoc. They reuse the labels saved by the test run.
- **Pre-registered but not discussed in the report.** Two analyses are in `reports/test_run/` but not in the report:
  - the replication of Tan (2023) (H2: `h2_tan_test.csv`, specification in `scripts/p2_run_h2.py`);
  - the primary comparison M6+M5 vs M6 (all measures on top of the TF-IDF text model: +0.003 [−0.001, +0.008],
    `comparisons_test.csv`).
- **Left out of the repository.** Exploratory work that the report does not use was removed: notebooks, literature
  notes, the long draft of the report, the exploratory first-action target (gate G1 = NO-GO). It remains in the git
  history up to commit `abbfebd`.

## Data sources, licences and privacy

| Source | Used for | Licence / terms |
| ------ | -------- | --------------- |
| HUPD, Harvard USPTO Patent Dataset (Suzgun et al., 2023), Hugging Face `HUPD/hupd` | text, IPC codes, examiner, dates | CC BY-SA 4.0 (the package ships claim 1 of each application) |
| USPTO Office Action Research Dataset (Lu et al., 2017) | rejection grounds per claim, cited references | USPTO public data |
| PatEx, USPTO Patent Examination Research Dataset (BigQuery `patents-public-data.uspto_oce_pair`) | continuity, priority, transactions | USPTO public data |
| Arts, Hou & Gomez (2021), Zenodo record 3515985 | R3 new-word measures | see the Zenodo record; only derived features are shipped |
| PaECTER (`mpi-inno-comp/paecter`) | embeddings | Apache 2.0 |

Examiners are identifiable in public USPTO data, and our strongest predictor is the examiner's past rejection rate. We
therefore report examiner effects only as pooled gains and variance shares, never per examiner (see the ethics
appendix of the report).

The replication package replaces examiner names by codes. This is pseudonymisation, not anonymisation: application
numbers are public, so the examiner of an application can be looked up. The committed per-application predictions in
`reports/test_run/` and `reports/rehearsal_val/` still carry the examiner key as written by the frozen run.
