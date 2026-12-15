# Overnight run, 15–16 Dec 2026 (branch `p2p3-claude`)

Kept up to date during the run. Built from `origin/main` (no teammate P3 code there; their P3 code is on
`origin/p3` and is not used here). Nothing pushed.

## Where things run
- Kuma (SCITAS), account `cs-433`, partition `mig24gb` (H100 slices, 24 GB; `h100` is refused for this QoS,
  `l40s` was full). Work dir `/scratch/sidimoha/patent` (chmod 700): `hupd/` (2004–2015 archives),
  `code/` (rsync of the repo, no `data/locked/`), `emb/` (embeddings), `logs/`.
- Local: examiner history, N5, R1–R3, assembly, ladder.

## Pipeline and status
| Step | Where | Output | Status |
|---|---|---|---|
| Examiner history (P2) | local | `data/eval_only/examiner_history.parquet` (550,771 CTNFs; test-split rows in `data/locked/`) | done |
| N5 examiner / art-unit leave-one-out rates | local | `parts/examiner_n5.parquet` | done |
| Corpus selection | local | `parts/corpus_ids.parquet`: 973,902 docs (745,475 prior art = neighbourhood subclasses, filed 2004–2012; 403,665 docket) | done |
| Corpus text | Kuma CPU | `data/processed/corpus.parquet` (cluster) | done, 3 min |
| PaECTER embeddings: claim 1, elements, docs | Kuma GPU | `emb/` | running |
| Retrieval + R5 + N4 | Kuma GPU | `parts/text_r5`, `n1_candidates`, `text_n4` | queued |
| Passages + N1 + placebo + G2 | Kuma GPU | `parts/text_n1`, `reports/g2_gate.csv` | queued |
| R1/R2 (Fleming, Foster) | local agent | `parts/classic_r1r2.parquet` | running |
| R3 (Arts) | local agent | `parts/classic_r3.parquet` | running |
| Assembly + leakage checks | local | `features_text.parquet`, `features_classic.parquet` | to do |
| G3, R6-b | local | `reports/g3_gate_train.csv`, `reports/r6b_val.csv` | to do |
| Ladder on validation | local | `reports/ladder_val_*` | to do |

## Facts found on the way
- Recall bound (threat 14): of the references cited in first CTNFs, 55–60% are corpus documents and
  47–52% are prior-art corpus documents published before the filing date (`parts/oa_refs.parquet`).
- CPC is ~0% before 2012 in HUPD; PatentsView bulk downloads return 403 → IPC used (R1/R2).

## Waiting for the team (all PROPOSED)
- Every new measure choice is logged as PROPOSED (see DECISIONS.md once merged from the draft notes).
- No test-set run. `scripts/run_test.py` never called.
