# Full pipeline from the raw data

You do not need this to check the results: the replication package starts after step 4 (see
[reproduction.md](reproduction.md)). The full build needs about 70 GB of disk, a Google Cloud project (the free
BigQuery sandbox is enough), and a GPU for step 4. Run everything from the repository root with `.venv/bin/python`
after `pip install -r requirements-rebuild.txt`.

1. **Raw data** (into `data/raw/`, git-ignored):
   - HUPD metadata and the 2011–2012 archives (about 10 GB): `scripts/build_data/download_hupd.sh`.
   - The other year archives for step 4 (prior-art corpus filed 2004–2012, examiner dockets up to 2015):
     `scripts/build_data/download_hupd.sh -d <cluster folder> -y "2004 2005 … 2015"`.
   - The USPTO Office Action Research Dataset (Lu et al.: `office_actions.csv`, `rejections.csv`, `citations.csv`)
     into `data/raw/lu/`.
   - PatEx from BigQuery: `scripts/build_data/patex_login.py --project <gcp-project>` once, then
     `scripts/build_data/fetch_patex_bq.py --project <gcp-project>` into `data/raw/patex/`.
   - For R3, the Arts et al. data from Zenodo (record 3515985). The commands are in the docstring of
     `scripts/features/arts_new_words.py`.
2. **Slice and labels:** run `scripts/build_data/extract_hupd_text.py`, then `scripts/build_data/build_slice_labels.py`
   and `scripts/build_data/build_data_checks.py`. They write:
   - `data/processed/slice.parquet` and `labels.parquet`;
   - the test labels into `data/locked/`, which nothing but the test run reads;
   - the outcome files used for evaluation only into `data/eval_only/`;
   - the yield, Phase-0 and audit sheet into `results/data_checks/`.
3. **Classic and examiner features:** run `scripts/features/classic_codes.py`, then
   `scripts/features/arts_new_words.py`, `scripts/features/examiner_rates.py` and
   `scripts/features/assemble_classic.py`. The result is `data/processed/features_classic.parquet`.
4. **Text features (GPU).**
   - Locally: run `scripts/gpu/corpus_ids.py` and `scripts/gpu/g2_refs.py`.
   - Copy the repository and `data/processed/` to the cluster. **Never copy `data/locked/`.**
   - On the cluster, with `PROJECT` set as in `slurm/gpu.sbatch`, run these jobs in order. Time, memory and CPU
     flags are indicative and depend on the partition:

     ```bash
     sbatch -J extract --partition=l40s --cpus-per-task=24 --mem=180G --time=03:00:00 \
            slurm/gpu.sbatch scripts/gpu/extract_corpus.py --hupd $PROJECT/hupd --workers 24
     sbatch -J emb-focal slurm/gpu.sbatch scripts/gpu/embed.py --what focal    --out $PROJECT/emb
     sbatch -J emb-elem  slurm/gpu.sbatch scripts/gpu/embed.py --what elements --out $PROJECT/emb
     for s in 0 1 2 3; do sbatch -J emb-docs$s slurm/gpu.sbatch scripts/gpu/embed.py --what docs --shard $s --nshards 4 --out $PROJECT/emb; done
     sbatch -J retrieve --time=03:00:00 slurm/gpu.sbatch scripts/gpu/retrieve.py --emb $PROJECT/emb      # R5, N4, top-50 candidates
     for s in 0 1 2 3; do sbatch -J emb-pass$s --time=04:00:00 slurm/gpu.sbatch scripts/gpu/embed.py --what passages --shard $s --nshards 4 --out $PROJECT/emb --batch 512; done
     sbatch -J n1 --time=08:00:00 --cpus-per-task=16 --mem=92G slurm/gpu.sbatch scripts/gpu/n1_coverage.py --emb $PROJECT/emb   # N1, G2
     ```

     Chain the jobs with `--dependency=afterok:<job id>`.
   - Copy `data/processed/parts/` back, plus `results/gates/g2_ranks_train.parquet`.
   - Run `scripts/gpu/assemble_text.py`, which writes `data/processed/features_text.parquet`.
5. **Analyses:** run the scripts of the analysis table in [reproduction.md](reproduction.md#make-targets) without
   `RESULTS_DIR`, so they write into `results/`. Also run `scripts/analysis/g3_r6b.py` (G3, and R6-b with the claim
   embeddings) and `scripts/analysis/ladder.py` (the validation ladder). `posthoc_groups.py --split test` refuses to
   run once its committed result exists.
6. **Test run (done once, 2026-12-15):**
   `scripts/analysis/run_test.py --confirm I-HAVE-PREREGISTERED-AND-RUN-THE-TEST-SET-ONCE`. It refuses to run if
   `results/test_preregistered/` exists. It writes all its files into that folder. `src.paths.split_test_run` then
   sorts them into `used_in_report/` and `not_in_report/`, which the report scripts and `posthoc_groups.py --split test`
   read.
7. **Report:** `make tables`, then `make report`.

`scripts/reproduction/make_replication_data.py --source <full checkout>` packs the outputs of steps 2–4 into the
replication package.

## Hardware

The GPU stage ran on the EPFL Kuma cluster (SLURM, course account `cs-433`). Kuma's GPU nodes carry 4 NVIDIA H100 (94 GB) or 8 L40S (48 GB), with 384 GB of RAM. `slurm/gpu.sbatch` requests one GPU per job, by default a 24 GB MIG slice of an H100 (partition `mig24gb`), with 8 CPU cores, 46 GB of RAM and a 6-hour limit. The jobs of step 4 change these defaults as follows:

| Job                                                                 | GPU                         | CPU cores | RAM    | Time limit |
| ------------------------------------------------------------------- | --------------------------- | --------- | ------ | ---------- |
| `extract` (text of the 745,475 prior documents)                   | 1 L40S (partition `l40s`) | 24        | 180 GB | 3 h        |
| `emb-focal`, `emb-elem` (claims and their elements)             | 1 MIG slice, 24 GB          | 8         | 46 GB  | 6 h        |
| `emb-docs0`–`emb-docs3` (prior documents, 4 shards)            | 1 MIG slice each            | 8         | 46 GB  | 6 h        |
| `retrieve` (R5, N4, top-50 candidates)                            | 1 MIG slice                 | 8         | 46 GB  | 3 h        |
| `emb-pass0`–`emb-pass3` (passages of the candidates, 4 shards) | 1 MIG slice each            | 8         | 46 GB  | 4 h        |
| `n1` (element coverage, gate G2)                                  | 1 MIG slice                 | 16        | 92 GB  | 8 h        |

The time limits are upper bounds: the job logs were not kept, so the GPU time actually used is not recorded. The
embeddings are PaECTER vectors (1,024 dimensions, float16). Storage on the cluster's scratch disk was about 70 GB,
mostly the raw data. Steps 1–3 and 5–7 run on CPUs.

## Scripts, one folder per stage

| Folder                    | Scripts                                                                                                                                                                                                                               |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `scripts/build_data/`   | `download_hupd.sh`, `patex_login.py`, `fetch_patex_bq.py` (raw data); `extract_hupd_text.py`, `build_slice_labels.py` (slice, labels, test lock), `build_data_checks.py` (Phase-0, audit sheet, column schemas)           |
| `scripts/features/`     | `classic_codes.py` (R1, R2), `arts_new_words.py` (R3), `examiner_rates.py` (N5), `assemble_classic.py`                                                                                                                        |
| `scripts/gpu/`          | `corpus_ids.py`, `extract_corpus.py`, `embed.py`, `retrieve.py` (R5, N4), `g2_refs.py`, `n1_coverage.py` (N1, G2), `assemble_text.py`                                                                                   |
| `scripts/analysis/`     | `ladder.py`, `rehearse_test_run.py`, `run_test.py`, `posthoc_groups.py`, `robustness.py`, `variance.py`, `hypotheses.py`, `g3_r6b.py`, `g2_subsets.py`, `h2_tan.py` (Tan's specification, loaded by the test run) |
| `scripts/report/`       | `make_ladder_numbers.py`, `make_tables_figures.py`                                                                                                                                                                                |
| `scripts/reproduction/` | `make_replication_data.py`, `reproduce_test.py`, `check_reproduction.py`                                                                                                                                                        |

The measures carry the code names of the repository (R1–R6, N1–N5); the report's Appendix C maps them to the
report's models M0–M6.
