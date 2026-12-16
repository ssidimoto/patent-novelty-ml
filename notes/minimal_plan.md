* [ ] Minimal plan: whole project (report due Thu 17 Dec 2026, 16:00)

**Report: 4 pages max** (IEEE two-column, `tex/report.tex`). Everything below is sized for that.
Terms (H1, M4, G2, R5, …): see the [Glossary](#glossary) at the end.

**Question:** can patent text predict whether claim 1 gets a §102 ("not new") or a §103 ("obvious") rejection, and which kind of novelty measure tracks it?

## What the report contains

| # | Item                                                                                                      | From                          |
| - | --------------------------------------------------------------------------------------------------------- | ----------------------------- |
| 1 | Ladder table on **test**: M0, M1, M2, M3, M4, M6, M6+M4, with ΔAUROC for the 3 primary comparisons | P1 (runs), P2 + P3 (features) |
| 2 | H1 figure: effects of A₁, A₂, D on §102 vs §103                                                       | P3                            |
| 3 | H2: Fleming unfamiliarity → §102 coefficient, vs Tan's −0.768                                          | P2                            |
| 4 | H6: examiner share of variance, §103 20% vs §102 11%                                                    | P1 ✓ done                    |
| 5 | Numbers: label audit agreement, G2 result, corpus recall bound, recall@50                                 | P1, P3                        |
| 6 | Ethics + AI usage sections (template)                                                                     | all                           |

## Ladder after the cuts

| Rung    | Adds                          | Status         |
| ------- | ----------------------------- | -------------- |
| M0      | R0 controls + context         | ✓ (val 0.674) |
| M1      | R1 Fleming                    | P2             |
| M2      | R2 atypicality, ~~R3 Arts~~  | P2             |
| M3      | R5 similarity                 | P3             |
| M4      | N1 A₁, A₂, D                | P3             |
| ~~M5~~ | ~~N4 examiner-relative~~     | dropped        |
| M6      | R6-a text score               | ✓ (val 0.680) |
| M6+M4   | M6 + the measures (was M6+M5) | code change    |
| ~~M7~~ | ~~N5 examiner rates~~        | dropped        |

**Primary comparisons (3):** M2 vs M0 (classic measures) · **M4 vs M3 (H1)** · M6+M4 vs M6 (measures vs black box)

## Keep, by part

| Part          | Task                                                                                                   | Output                          | Status                     |
| ------------- | ------------------------------------------------------------------------------------------------------ | ------------------------------- | -------------------------- |
| **P1**  | **Share data** (slice, neighbourhood, citations; not `locked/`) with P2 and P3                 | files on Izar                   | **blocks P3**        |
| ~~P1~~       | ~~Hand audit: 50 labels checked in Patent Center~~                                                    | ~~agreement %~~                | ~~not started (~2–3 h)~~ |
| P1            | Ladder code changes (see below)                                                                        | `ladder.py`                   | 30 min                     |
| P1            | Ladder on val, robustness re-run, test run once                                                        | tables 1, `reports/test_run/` | scripts exist              |
| P1            | Sections: data and threats, evaluation + results                                                       | report                          | drafts exist; cut to fit   |
| **P2**  | R1 Fleming familiarity (component + combination), one granularity                                      | `features_classic.parquet`    | not in repo                |
| P2            | R2 atypicality (+ peculiarity)                                                                         | same file                       | not in repo                |
| P2            | H2: §102 on unfamiliarity, examiner fixed effects (`src/eval/inference.py`)                         | result 3                        | —                         |
| P2            | Sections: intro, social-science literature, classic measures (with deviations), H2                     | report                          | —                         |
| **P3**  | Corpus, embeddings, search + R5                                                                        | M3 inputs                       | code ready, run on Izar    |
| P3            | N1 (A₁, A₂, D, placebo) → `features_text.parquet`                                                 | M4 inputs                       | script to write            |
| P3            | G2 on ~500 training applications                                                                       | result 5                        | script to write            |
| P3            | H1 plot, recall@50                                                                                     | results 2, 5                    | to write                   |
| P3            | Sections: CS/NLP literature, new measures, H1/H5                                                       | report                          | —                         |
| **All** | Log the cuts in `DECISIONS.md`; freeze `PREREGISTRATION.md` before the test run; ethics + AI usage | —                              | —                         |

**Ladder code changes (P1):**

- `R3` becomes optional, so M2–M4 run without it.
- M6+M5 → M6+M4.
- Primary list = the 3 comparisons above.

## Schedule

| Day              | P1                                                                              | P2                           | P3                                                          |
| ---------------- | ------------------------------------------------------------------------------- | ---------------------------- | ----------------------------------------------------------- |
| **Mon 14** | Share data; ladder code changes                                                 | R1 (+ R2) on the full slice  | Izar setup, corpus, start embeddings; write N1 / G2 scripts |
| **Tue 15** | Hand audit                                                                      | `features_classic.parquet` | R5, N1, G2 → `features_text.parquet`                     |
| **Wed 16** | Ladder on val → **freeze pre-registration (noon)** → **test run** | H2 regression                | H1 plot, recall@50                                          |
| **Thu 17** | Write, cut to 4 pages, ethics + AI usage, **submit by 16:00**             | ← all                       | ← all                                                      |

## Fallbacks

| If                       | Then                                                                                            |
| ------------------------ | ----------------------------------------------------------------------------------------------- |
| P2 not ready by Wed noon | Pre-register **M0 + R5 vs M0 + R5 + N1** instead; classic measures become "not completed" |
| GPU too slow             | 20 candidates instead of 50, or corpus from 2006; log it                                        |
| G2 = NO-GO               | M4 uses `maxsim` only; report the failure as a finding                                        |
| Hand audit not done      | Report labels as unaudited (limitation) <- On va faire ça hein mdr                             |

## Glossary

### Labels and data

| Term               | Meaning                                                                                                  |
| ------------------ | -------------------------------------------------------------------------------------------------------- |
| §102              | "Not new": one earlier document contains every part of the claim                                         |
| §103              | "Obvious": two or more earlier documents together cover the claim                                        |
| Claim 1            | The first claim: the invention reduced to its essential parts                                            |
| CTNF               | The examiner's first non-final rejection                                                                 |
| `y_core`         | Claim 1 at the first CTNF: `102`, `103only` or `noart`. Model target: `102` = 1, `103only` = 0 |
| Train / val / test | Filed 2011-01 → 2012-03 / 2012-04 → 2012-06 / 2012-07 → 2012-12; patent families never split          |
| HUPD / PatEx       | Application texts (Harvard) / examination records (USPTO)                                                |
| Art unit           | The examiner's team; used as a fixed effect                                                              |
| Neighbourhood      | The 15 IPC subclasses related to our slice (H04W, A61B, G06F, …)                                        |
| Corpus             | Earlier HUPD applications in the neighbourhood (filed 2004–2012), the search runs over them             |
| Recall bound       | Share of the examiner's cited documents present in the corpus (expect ≤ ~57%)                           |
| Recall@50          | Share of applications where our top 50 search results include the examiner's cited document              |
| PaECTER            | Patent text embedding model: text → vector; cosine = similarity                                         |
| `eval_only/`     | Outcome data (examiner citations): evaluation only, never a feature                                      |
| `data/locked/`   | Test labels: opened once, by the test run                                                                |
| Izar               | EPFL GPU cluster: corpus, embeddings, search                                                             |

### Hypotheses

| Term         | Meaning                                                                           | Status              |
| ------------ | --------------------------------------------------------------------------------- | ------------------- |
| **H1** | §102 follows A₁ (one document), §103 follows A₂ (two documents)               | **Core: P3**  |
| H2           | Replicates Tan (2023): unfamiliar inventions get fewer §102 rejections (−0.768) | P2                  |
| ~~H3~~      | ~~The best measure family differs by field~~                                     | Full plan only      |
| ~~H4~~      | ~~The examiner's own experience matters~~                                        | Dropped             |
| H5           | Does our search find the document the examiner cited?                             | P3: recall@50 only  |
| H6           | §103 depends more on the examiner than §102                                     | ✓ Done: 20% vs 11% |
| ~~H7~~      | ~~Busy or experienced examiners use combinations less~~                          | Full plan only      |

### Measures (feature groups)

| Term          | Meaning                                                                                                         | Owner          |
| ------------- | --------------------------------------------------------------------------------------------------------------- | -------------- |
| R0            | Controls: claim length, number of claims, entity size, priority, PCT                                            | P1 ✓          |
| R1            | Fleming familiarity of the IPC code combination                                                                 | P2             |
| R2            | Atypicality, peculiarity of the IPC code pairs (Foster et al.)                                                  | P2             |
| ~~R3~~       | ~~Arts et al.: new words, bigrams, word combinations~~                                                         | Dropped        |
| ~~R4~~       | ~~Kelly et al.: backward text similarity~~                                                                     | Dropped        |
| **R5**  | Plain similarity to earlier documents: `maxsim` (best), `top10_mean`, `density` (count above a threshold) | **P3**   |
| R6-a          | Black-box text model (TF-IDF + logistic regression on claim 1)                                                  | P1 ✓          |
| ~~R6-b~~     | ~~Embedding + logistic regression~~                                                                            | Dropped        |
| **N1**  | Coverage of claim 1's parts: `A1`, `A2`, `D_emb`, `D_ipc`                                               | **P3**   |
| A₁           | How well the best *single* document covers claim 1's weakest parts                                            | P3             |
| A₂           | The same for the best *pair* of documents (always ≥ A₁)                                                     | P3             |
| D_emb / D_ipc | Distance between the two documents of the best pair (text / IPC level 0–3)                                     | P3             |
| A2_placebo    | A₂ against another application's candidates: the level reached by chance                                       | P3             |
| softmin       | Mean of the 2 weakest element scores                                                                            | P3             |
| ~~N2~~       | ~~Element-level atypicality~~                                                                                  | Dropped        |
| ~~N3~~       | ~~Language-model surprisal~~                                                                                   | Full plan only |
| ~~N4~~       | ~~Similarity to the examiner's past cases~~                                                                    | Dropped        |
| ~~N5~~       | ~~Examiner's past §102 / §103 rates~~                                                                        | Dropped        |

### Models and scores

TermMeaningLadderThe same logistic regression refit with more feature groups at each rungContextFixed effects in every rung: IPC subclass, art unit, half-year of the first CTNFM0R0 + contextM1 / M2+ R1 / + R2**M3**+ R5**M4**+ N1~~M5~~~~+ N4~~ (dropped)M6R0 + R6-a text score + contextM6+M4M6 + the measures of M4 (replaces M6+M5)~~M7~~~~+ N5~~ (dropped)AUROCRanking quality: 0.5 = chance, 1 = perfect. M0 = 0.674 on valΔAUROCGain between two rungs; "meaningful" = ≥ +0.02 with a CI excluding 0, on testClustered bootstrapConfidence intervals that resample examiners, not applicationsPrimary comparisonsM2 vs M0, **M4 vs M3**, M6+M4 vs M6 (fixed before the test run)

### Gates (go / no-go checks)

| Term         | Question                                                                                         | Outcome                                           |
| ------------ | ------------------------------------------------------------------------------------------------ | ------------------------------------------------- |
| G1           | Add "accepted at first try" as a third class?                                                    | NO-GO (2026-12-08)                                |
| **G2** | Does A₁ rank the examiner's cited §102 reference in the top 20%, and better than plain cosine? | **To do.** NO-GO → M4 uses `maxsim` only |
| ~~G3~~      | ~~Does examiner-relative similarity beat a colleague placebo?~~                                 | Dropped                                           |

### Process

| Term             | Meaning                                                                                      |
| ---------------- | -------------------------------------------------------------------------------------------- |
| P1 / P2 / P3     | Data, labels and evaluation / classic measures / text, search and new measures               |
| `DECISIONS.md` | Log of every choice and cut, with the date                                                   |
| Pre-registration | `PREREGISTRATION.md`: the comparisons and thresholds, frozen **before** the test run |
| Test run         | `scripts/run_test.py`: the only code that opens `data/locked/`, run once                 |
| Hand audit       | 50 labels checked by hand in Patent Center                                                   |
