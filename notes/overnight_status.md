# Overnight run, 15 Dec 2026 (branch `p2p3-claude`)

Built from `origin/main`. It has no teammate P3 code: the teammate's P3 is on `origin/p3` and is **not used** here.
Nothing pushed. No test-set run (`scripts/run_test.py` never called, `data/locked/` never read; the locked test
part of the examiner history was only *written* there). All new choices are **PROPOSED** in `DECISIONS.md`.

## Where things ran
- **Kuma (SCITAS)**, account `cs-433`, partition `mig24gb` (H100 slices, 24 GB). The `h100` partition is
  refused for this QoS, and `l40s` was full. Work dir `/scratch/sidimoha/patent` (chmod 700):
  - `hupd/`: archives 2004–2015, 51 GB
  - `code/`: rsync of the repo, without `data/locked/`
  - `emb/`: PaECTER embeddings
  - `logs/`
  - GPU time used: about 1.5 h.
- **Local:** examiner history, N5, R1–R3, assembly, gates, hypotheses, ladder.

## What was built
| Part | File | Notes |
|---|---|---|
| Examiner history (P2) | `data/eval_only/examiner_history.parquet` | 550,771 CTNFs 2008–15, slice examiners; test-split rows in `data/locked/` |
| N5 | in `features_classic.parquet` | leave-one-out §102/§103 rates (examiner, art unit) before the first CTNF |
| R1 Fleming, R2 atypicality/peculiarity | in `features_classic.parquet` | IPC, HUPD 2006–2012 publications (windowed variant). R2 is missing for 73%: most applications have one main group |
| R3 Arts | in `features_classic.parquet` | as-of grants-only variant; preprocessing identical to Arts (2,100/2,100 keyword sets) |
| Corpus | `corpus.parquet` (cluster only, ~3 GB) | 973,902 HUPD docs; 745,475 prior art (neighbourhood, 2004–12) |
| R5, N1 (+ placebo), N4 (+ colleague placebo) | `features_text.parquet` | exact date-masked retrieval, K = 50 |
| R6-b | `reports/r6b_val.csv` | PaECTER claim-1 embedding + LR |

The leakage checks pass on both feature files (`tests/test_leakage_real.py` now runs on them).

## Results (validation unless stated)
**Ladder, core §102 vs §103-only, logistic regression** (`reports/ladder_val_core_lr.csv`, n = 2,533)
| Comparison | ΔAUROC | 95% CI | Reading |
|---|---|---|---|
| M2 vs M0 (classic R1–R3) | −0.001 | −0.005, 0.003 | no gain |
| M3 vs M2 (generic similarity R5) | +0.008 | 0.003, 0.015 | small gain |
| M4 vs M3 (N1 coverage) | +0.004 | 0.000, 0.008 | borderline (p 0.051) |
| M5 vs M4 (N4 examiner-relative) | +0.001 | −0.000, 0.003 | none |
| M6+M5 vs M6 (measures over text) | +0.011 | 0.004, 0.019 | yes |
| M7 vs M5 (N5 examiner rates) | +0.057 | 0.040, 0.076 | large |

Absolute AUROC: M0 0.674 → M5 0.687, M7 0.744; R6-a TF-IDF 0.633, R6-b PaECTER 0.671. LightGBM gives the same picture.
The multi-reference target has only 52 single-reference cases in validation, so its CIs span 0.50–0.70.

**Gates (train)**
- **G2 = NO-GO (proposed).** When the examiner's §102 reference is already in our top 50, element coverage ranks it *worse* than whole-document cosine (top-20% share 46% vs 54%). The "coverage beats cosine" figure on all references is mechanical (`reports/g2_gate_subsets.csv`).
- **G3 = NO-GO (proposed).** The own-examiner similarity does not beat the colleague placebo (Δ −0.001).

**Hypotheses** (`reports/hypotheses_*.csv`)
- **H1 core (train):** A1 → §102, +0.14 per SD (p 0.048); A2 ≈ 0 when entered jointly; generic maxsim +0.13 (p < 0.001). On validation, A1 does not beat maxsim (Δ 0.001).
- **H1 multi (train):** given A1, A2 → multi-reference §103 (+0.80, p 0.003); the net-of-placebo version is not significant.
- **H2 (Tan):** the §102 sign agrees with −0.768, but the LPM with examiner fixed effects is not significant (train −1.0 pp, p 0.09).
- **H4:** not supported (G3).
- **H5:** recall@50 of examiner references is 13% for §102 and 8% for §103 (19–28% among references in the corpus). Model error does not change when the reference is found. Not supported. Ten hand-read cases are in `reports/h5_cases.csv`.
- **H6:** the examiner rates add more for §103 (+0.070) than for §102 (+0.051). The direction is as predicted, but the CIs overlap.
- **Recall bound (threat 14):** 47–52% of first-action references are in the prior-art corpus.

## Open items for the team
1. Confirm or reject the PROPOSED rows (DECISIONS.md, 2026-12-15), including G2 and G3 = NO-GO.
2. `test_no_feature_is_missing_because_of_the_label[faom_art]` fails (N4/N5 are dated by the first CTNF). This only matters for `faom_art`, which G1 dropped. The fix needs FAOM dates that sit in `data/locked/` for test rows.
3. R3 counts are heavy-tailed. The agent suggests log1p; not applied.
4. R3 uses grants only. Application text is available on the cluster (`corpus.parquet`) but was not added.
5. Preregistration and the test run are still to do, with all three present.

## Robustness (validation, core LR; `reports/robustness_*_val.csv`)
| variant | M3 vs M2 | M4 vs M3 | M6+M5 vs M6 | M7 vs M5 |
|---|---|---|---|---|
| temporal split (reference) | +0.009 | +0.004 | +0.011 | +0.057 |
| no fixed effects | +0.012 | +0.003 (ns) | +0.014 | +0.098 |
| art unit × half-year FE | +0.009 | +0.005 | +0.013 | +0.062 |
| drop flagged OAs | +0.006 (ns) | +0.003 (ns) | +0.007 (ns) | +0.054 |
| application-level labels | +0.007 | +0.003 (ns) | +0.008 | +0.057 |
| A61B only | +0.017 | +0.008 | +0.019 | +0.025 |
| H04W only | +0.012 | +0.004 (ns) | +0.018 | +0.090 |
| random family-grouped split | −0.001 (ns) | +0.001 (ns) | +0.000 (ns) | +0.051 |

- N5 (M7) holds in every variant.
- The text gains are small, and under a random split they disappear completely. With a random split, the fixed effects already reach 0.687 at M0, so the text signal seems to overlap with time and art-unit information. Discuss before claiming anything about text.
- N1 (M4 vs M3) is significant only in the reference split, art unit × half-year, and A61B.
