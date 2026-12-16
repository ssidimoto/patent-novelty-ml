# P3 minimal plan (report due Thu 17 Dec 2026 16:00)

**Goal:** predict whether claim 1 gets a §102 or a §103 rejection, and show whether "one document covers it" (A₁) vs "two documents cover it" (A₂) adds to plain text similarity (**M4 vs M3**).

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
| Corpus             | Earlier HUPD applications (filed 2004–2012, 15 related IPC subclasses) the search runs over             |
| Recall bound       | Share of the examiner's cited documents present in the corpus (expect ≤ ~57%)                           |
| PaECTER            | Patent text embedding model: text → vector; cosine = similarity                                         |
| `eval_only/`     | Outcome data (examiner citations): evaluation only, never a feature                                      |
| `data/locked/`   | Test labels: opened once, by the test run                                                                |

### Hypotheses

| Term         | Meaning                                                             | Status             |
| ------------ | ------------------------------------------------------------------- | ------------------ |
| **H1** | §102 follows A₁ (one document), §103 follows A₂ (two documents) | **Core: P3** |
| H2           | Replicates Tan: unfamiliar inventions get fewer §102 rejections    | P2                 |
| ~~H4~~      | ~~The examiner's own experience matters ("layer 2")~~              | Dropped            |
| H5           | Does our search find the document the examiner cited?               | P3: recall only    |
| H6           | §103 depends more on the examiner than §102                       | Done: 20% vs 11%   |

### Measures (feature groups)

| Term          | Meaning                                                                                                         | Owner        |
| ------------- | --------------------------------------------------------------------------------------------------------------- | ------------ |
| R0            | Controls: claim length, number of claims, entity size, priority, PCT                                            | P1 ✓        |
| R1            | Fleming familiarity of the IPC code combination                                                                 | P2           |
| R2            | Atypicality, peculiarity (Foster et al.)                                                                        | P2           |
| R3            | Arts et al.: new words, bigrams, word combinations                                                              | P2           |
| **R5**  | Plain similarity to earlier documents: `maxsim` (best), `top10_mean`, `density` (count above a threshold) | **P3** |
| R6-a          | Black-box text model (TF-IDF + logistic regression on claim 1)                                                  | P1 ✓        |
| **N1**  | Coverage of claim 1's parts: `A1`, `A2`, `D_emb`, `D_ipc`                                               | **P3** |
| A₁           | How well the best *single* document covers claim 1's weakest parts                                            | P3           |
| A₂           | The same for the best *pair* of documents (always ≥ A₁)                                                     | P3           |
| D_emb / D_ipc | Distance between the two documents of the best pair (text / IPC level 0–3)                                     | P3           |
| A2_placebo    | A₂ against another application's candidates: the level reached by chance                                       | P3           |
| softmin       | Mean of the 2 weakest element scores                                                                            | P3           |
| ~~N4~~       | ~~Similarity to the examiner's past cases~~                                                                    | Dropped      |
| N5            | Examiner's past §102 / §103 rates                                                                             | P2           |

### Models and scores

| Term                | Meaning                                                                        |
| ------------------- | ------------------------------------------------------------------------------ |
| Ladder              | The same logistic regression refit with more feature groups each rung M0-7     |
| M0                  | R0 + context (subclass, art unit, half-year)                                   |
| M1 / M2             | + R1 / + R2, R3                                                                |
| **M3**        | + R5                                                                           |
| **M4**        | + N1                                                                           |
| ~~M5~~             | ~~+ N4~~ (dropped)                                                            |
| M6                  | R0 + R6-a text score + context; M6+M5 = M6 plus the measures                   |
| M7                  | + N5 (examiner benchmark)                                                      |
| AUROC               | Ranking quality: 0.5 = chance, 1 = perfect. Today M0 = 0.674 on val            |
| ΔAUROC             | Gain between two rungs; "meaningful" = ≥ +0.02 with a CI excluding 0, on test |
| Primary comparisons | M2 vs M0, **M4 vs M3**, ~~M5 vs M4~~, M6+M5 vs M6                       |

### Gates (go / no-go checks)

| Term         | Question                                                                                         | Outcome                                           |
| ------------ | ------------------------------------------------------------------------------------------------ | ------------------------------------------------- |
| G1           | Add "accepted at first try" as a third class?                                                    | NO-GO (2026-12-08)                                |
| **G2** | Does A₁ rank the examiner's cited §102 reference in the top 20%, and better than plain cosine? | **To do.** NO-GO → M4 uses `maxsim` only |
| ~~G3~~      | ~~Does examiner-relative similarity beat a colleague placebo?~~                                 | Dropped                                           |

## What the report needs from P3

1. M3, M4 and **ΔAUROC M4 vs M3** (val, then test)
2. One H1 figure: effects of A₁, A₂, D on §102 vs §103
3. Three numbers: G2 result, corpus recall bound, recall@50
4. 2–3 example cases
5. Sections: methods, CS/NLP literature review, limitations

## Minimal path

| # | Task                                              | Output                                                   | Status                    |
| - | ------------------------------------------------- | -------------------------------------------------------- | ------------------------- |
| 1 | Izar setup, corpus, embeddings, search + R5       |  `corpus.parquet`, vectors, `candidates.parquet`, R5 | Code ready, needs running |
| 2 | N1 for every application (+ placebo)              | A₁, A₂, D, A2_placebo                                  | Script to write           |
| 3 | Assemble `features_text.parquet` + leakage test | P3 deliverable                                           | Script to write           |
| 4 | G2 on ~500 training applications                  | GO / NO-GO in `DECISIONS.md`                           | Script to write           |
| 5 | Ladder on val, then test run once                 | Main table                                               | Exists                    |
| 6 | H1 coefficient plot                               | Main figure                                              | Plot to write             |
| 7 | Recall@50 + recall bound                          | H5 paragraph                                             | Recall bound done         |
| 8 | Write the sections                                | Report                                                   | —                        |

## Risks

- **P2 late:** no M3 / M4. Fallback: pre-register M0 + R5 vs M0 + R5 + N1 **before** the test run.
- **GPU too slow:** 20 candidates instead of 50, or corpus from 2006; log the change.

## Week

| Day | Do                                                                 |
| --- | ------------------------------------------------------------------ |
| Mon | Izar setup, download, build corpus; write N1, assembly, G2 scripts |
| Tue | Embeddings → search + R5 → N1 → `features_text.parquet`; G2   |
| Wed | Ladder on val, H1 plot, recall; freeze pre-registration; test run  |
| Thu | Write sections and figures                                         |
| Fri | Buffer, submit                                                     |
