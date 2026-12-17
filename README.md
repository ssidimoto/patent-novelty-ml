# Predicting §102 and §103 rejections from patent text

**EPFL CS-433 (Machine Learning), project 2. Anas Sidi Mohamed, Vijay Soucramanien, Nolan Pradervand.**

US patent examiners reject a claim for lack of novelty in two ways: **§102** (anticipation: one earlier document
discloses every element) or **§103** (obviousness: a predictable combination of known elements). We ask whether the
novelty of an application's text predicts which of the two its first claim receives. The data are 19,912 US
applications filed in 2011–2012 in medical devices (IPC A61B) and wireless networks (H04W) whose claim 1 was rejected under §102 or under §103 only. Every choice was made on train and validation, and the test set was evaluated once.

The report is [`report/report.tex`](report/report.tex); `make report` builds the PDF.

## Main result

Test set: 5,683 applications, 56.1% of them §102. Each model adds one group of measures to the previous one (Table I of the report). Gains are in AUROC, with 95% confidence intervals from 2,000 bootstrap resamples clustered by examiner.

| Model | Adds                                                        | Test AUROC | Gain [95% CI]                   |
| ----- | ----------------------------------------------------------- | ---------- | ------------------------------- |
| M0    | form of the application; subclass, art unit and half-year   | 0.687      |                                 |
| M1    | Fleming familiarity of the IPC codes                        | 0.687      | +0.000 [−0.001, 0.002]         |
| M2    | atypicality, peculiarity, new words                         | 0.687      | −0.000 [−0.002, 0.002]        |
| M3    | similarity to the nearest earlier documents                 | 0.691      | +0.004 [−0.000, 0.008]         |
| M4    | coverage of claim 1's elements by earlier documents (new)   | 0.692      | +0.001 [−0.002, 0.004]         |
| M5    | examiner familiarity (new)                                  | 0.691      | −0.001 [−0.003, 0.000]        |
| M6    | past §102 and §103 rates of the examiner and the art unit | 0.753      | **+0.062 [0.048, 0.077]** |

- No novelty measure adds even 0.01 AUROC, and both new measures (M4, M5) fail their validity checks on training data.
- Only the examiner's history helps (Holm-adjusted p = 0.004), and more for §103 than for §102: the difference of the two gains is +0.027 [0.017, 0.037].

## Checking the results

You need Linux or macOS (on Windows, WSL), `make`, Python 3.11 or 3.12 and about 1 GB of disk. No GPU and no raw
data: the replication package (`replication/data.tar.gz`, 17 MB) holds the processed tables, including the features
computed on the GPU.

```bash
make setup            # .venv with the pinned packages (about 1 min)
make data             # extracts the replication package into data/ and verifies its checksums
make test             # unit tests and leakage checks (about 1 min)
make table1           # re-runs Fig. 1 (validation and test) and checks it exactly (about 3 min)
make notebook         # every test-set number of the report, recomputed step by step (about 10 min)
make -j4 reproduce    # every analysis, confidence intervals included (about 1 h)
make reproduce-test   # the test run itself, re-executed (about 1 h)
```

Each check marks every result PASS or FAIL against the committed one in `results/`. Re-runs are written to
`reproduction/`, which git ignores. The notebook, [`notebooks/check_test_results.ipynb`](notebooks/check_test_results.ipynb),
is saved with its outputs, so it can be read without running it.

With Python 3.11 or 3.12, every number is reproduced exactly. On other setups, one model (M5 + a TF-IDF score) can
differ in its third decimal; step 3 of the notebook shows which numbers change.

More details:

- [`docs/reproduction.md`](docs/reproduction.md): the package contents, every make target, what the checks compare,
  the result file behind each number of the report, and the test run.
- [`docs/pipeline.md`](docs/pipeline.md): building the data from the raw sources (61 GB, GPU).
- [`docs/DECISIONS.md`](docs/DECISIONS.md): the dated log of every design decision.

## Hardware

- **GPU stage** (embeddings, retrieval, element coverage): the EPFL Kuma cluster (SLURM, course account `cs-433`),
  whose nodes carry 4 NVIDIA H100 (94 GB) or 8 L40S (48 GB). Each job uses one GPU, by default a 24 GB MIG slice of an H100 (partition `mig24gb`), with 8 CPU cores and 46 GB of RAM. The embeddings of the prior documents and of their passages are split into 4 jobs each. Details per job: [`docs/pipeline.md`](docs/pipeline.md#hardware).
- **Storage:** about 70 GB on the cluster's scratch disk, mostly the 61 GB of raw data (HUPD archives of 2004–2015,
  PatEx, the office-action dataset).
- **Everything else** runs on CPUs: the features, the models and the analyses. The committed re-runs used 16 cores;
  the notebook takes ~10 minutes on one core of a laptop (Apple M4).

## The test set

- Every modelling choice was made on train and validation; each is dated in `docs/DECISIONS.md`.
- The analysis plan (models, the four primary comparisons, the +0.02 bar, subsets) was frozen before the test run in
  `PREREGISTRATION.md`, commit `d5f6bd2`. The test run recorded its SHA-256 in
  `results/test_preregistered/run_info.json`, and `git show d5f6bd2:PREREGISTRATION.md | shasum -a 256` gives the
  same value.
- The test run (`scripts/analysis/run_test.py`, the only code that read the test labels) ran once, on 2026-12-15. Its
  outputs are in `results/test_preregistered/`.
- The comparisons of each group of measures with M0 alone (Fig. 1) were added afterwards. They were declared before
  they were run, and the report labels them post hoc.

## Repository

```
├── report/        the report: report.tex, references.bib, generated tables and macros, figures
├── results/       committed results, one folder per part of the report
├── notebooks/     check_test_results.ipynb: the test-set numbers, recomputed step by step
├── src/           library code: data, measures, models, evaluation (tested)
├── scripts/       entry points, one folder per stage (build_data, features, gpu, analysis, report, reproduction)
├── tests/         pytest suite, including the leakage checks
├── replication/   the replication package, data.tar.gz
├── docs/          reproduction details, full pipeline, decision log
├── slurm/         the job used for the GPU stage on the EPFL cluster
└── Makefile, requirements.txt (analyses), requirements-notebook.txt (Jupyter), requirements-rebuild.txt (raw data)
```

The code names the measures R1–R6 and N1–N5, and the report's M6 is `M7` in the code. Appendix C of the report maps the names.

## Data sources, licences and privacy

| Source                                                                                             | Used for                                      | Licence / terms                                              |
| -------------------------------------------------------------------------------------------------- | --------------------------------------------- | ------------------------------------------------------------ |
| HUPD, Harvard USPTO Patent Dataset (Suzgun et al., 2023), Hugging Face `HUPD/hupd`               | text, IPC codes, examiner, dates              | CC BY-SA 4.0 (the package ships claim 1 of each application) |
| USPTO Office Action Research Dataset (Lu et al., 2017)                                             | rejection grounds per claim, cited references | USPTO public data                                            |
| PatEx, USPTO Patent Examination Research Dataset (BigQuery `patents-public-data.uspto_oce_pair`) | continuity, priority, transactions            | USPTO public data                                            |
| Arts, Hou & Gomez (2021), Zenodo record 3515985                                                    | R3 new-word measures                          | see the Zenodo record; only derived features are shipped     |
| PaECTER (`mpi-inno-comp/paecter`)                                                                | embeddings                                    | Apache 2.0                                                   |

Examiners are identifiable in public USPTO data, and our strongest predictor is the examiner's past rejection rate. We therefore report examiner effects only as pooled gains and variance shares, never per examiner (see the ethics appendix of the report).

The replication package replaces examiner names by codes. This is pseudonymisation, not anonymisation: application numbers are public, so the examiner of an application can be looked up. The two per-application prediction files of the test run (`results/test_preregistered/`) still carry the examiner key as written by the frozen run.
