# Glossary

State of branch `p2p3-claude` on 16 Dec 2026.

- Sources: `PLAN.md`, `DECISIONS.md`, `PREREGISTRATION.md`, `src/models/ladder.py`, `reports/test_run/`, and the final report `tex2/report.tex` (short version).
- Results are on the **test set** (run once, 15 Dec 2026) unless marked *train* or *val*.
- "ns" = the 95% CI includes 0.
- ~~Struck~~ = not used in the **final report** (`tex2/report.tex` and its tables): never built, full plan only, dropped, or computed but left out of the final report. Some struck items still exist in the repo, the test run or the long report (`tex/report.tex`). Items that were tested and came out null (H1, H4, G2, G3) are kept. The Process section describes how the project ran and is not struck.

## 1. Patent terms

| Term | Meaning |
|---|---|
| §101 | Rejection: not patentable at all (abstract idea, law of nature) or no utility. Does not use earlier documents |
| §102 | "Not new": **one** earlier document contains every part of the claim |
| §103 | "Obvious": earlier documents, usually **two or more combined**, make the claim obvious |
| ~~§112~~ | ~~Rejection for unclear or unsupported wording~~ |
| Claim 1 | The first claim, usually the broadest statement of the invention. Our unit of analysis |
| Preamble | Opening of claim 1 before "comprising" ("A smartwatch …"). Not an element |
| Element | One part of claim 1 after splitting ("a sensor that measures heart rate") |
| Office action (OA) | A letter from the examiner |
| CTNF | Non-final rejection. We use the **first** one |
| ~~First action on the merits (FAOM)~~ | ~~The examiner's first substantive decision: a CTNF, an allowance or a Quayle action~~ (only for G1) |
| ~~Quayle action~~ | ~~Claims are allowable; only formal issues remain~~ (only for G1) |
| ~~Restriction~~ | ~~The examiner makes the applicant choose between several inventions before examining~~ (only for G1) |
| Examiner / art unit | The person who decides / their team (one technology area) |
| Form 892 | The examiner's list of cited references |
| Prior art | Documents published before the filing date |
| IPC | International Patent Classification: section `A` → class `A61` → subclass `A61B` → main group `A61B 5/00` → subgroup `A61B 5/02` |
| Family | Applications linked by priority (continuations, divisionals). Never split across train / val / test |
| Continuity parent | The earlier application a continuation descends from. Excluded from its prior art |
| Double patenting | Claiming the same invention twice. Lu et al. code the statutory kind as §101 |

## 2. Data

| Term | Meaning |
|---|---|
| HUPD | Harvard USPTO Patent Dataset: application text and metadata |
| PatEx | USPTO examination records (Public PAIR, BigQuery snapshot 2017): transactions, continuity, entity size |
| Lu et al. | Office-action dataset: rejection types, rejected claims and cited references per office action |
| Arts corpus | Raw text of US grants 1969 – May 2018 (Arts, Hou & Gomez). Used for R3 |
| PaECTER | Patent text embedding model (`mpi-inno-comp/paecter`, 1024 dimensions). Cosine of two vectors = similarity |
| Slice | Our population: 26,810 US applications filed 2011–2012 with main IPC subclass A61B or H04W |
| A61B / H04W | Medical diagnosis and surgery / wireless networks: our two fields |
| Neighbourhood | 15 IPC subclasses related to A61B and H04W, where the examiners' citations come from |
| Corpus | 745,475 HUPD applications filed 2004–2012 in the neighbourhood: the documents our search runs over |
| tᵢ (as-of date) | Filing date of application *i*. Every feature uses only information from before tᵢ |
| K(tᵢ) | The corpus documents published before tᵢ, minus *i*'s family and continuity parents |
| Candidates | The 50 documents of K(tᵢ) most similar to claim 1 (exact search) |
| Recall bound | Share of examiner-cited references that are in the corpus: 47–52% |
| Train / val / test | Filed 2011-01 → 2012-03 / 2012-04 → 2012-06 / 2012-07 → 2012-12 (`src/data/splits.py`) |
| `data/eval_only/` | Data derived from examiner decisions (citations, examiner history). Used for evaluation, and for N4 / N5 only with strict as-of dates |
| `data/locked/` | Test labels and test-period examiner history. Read only by the test run |
| `family_id` / `examiner_key` | Family (groups the cross-validation folds) / examiner (bootstrap clusters, fixed effects) |

## 3. Labels

| Term | Meaning |
|---|---|
| `y_core` | Claim 1 at the first CTNF: `102` (has a §102), `103only` (§103, no §102), `noart` (neither) |
| Core target | `102` = 1 vs `103only` = 0; `noart` dropped. Val 2,533 claims (54.8% §102), test 5,683 (56.1%) |
| `y102` / `y103` | Claim 1 has a §102 / any §103 at the first CTNF (used for H6) |
| `y103_multi` | Within `103only`: 1 if every §103 ground cites ≥ 2 references, 0 if all cite 1, empty if mixed |
| ~~`y103_multi_lenient`~~ | ~~1 if any §103 ground cites ≥ 2 references. Same zeros~~ (strict version kept) |
| `cite103_max` / `cite103_eq1` | Lu columns: most references in any §103 ground / some §103 ground cites exactly 1 |
| Multi target | `y103_multi`. **Exploratory**: only 52 single-reference cases in val |
| ~~`y_faom3`~~ | ~~Claim 1 at the first action on the merits: `102` / `103only` / `none`~~ (only for G1) |
| ~~`faom_art`~~ | ~~Prior-art rejection vs none at the first action~~ (validation only; not in the test run, G1 = NO-GO) |
| `c1_101` / `oa_has_101` | Claim 1 has a §101 / the office action has any §101. `c1_101` defines a test robustness subset |
| Label audit | 50 first actions read by **AI (Claude)** against the letters: agreement 50/50 and 47/49, reported with Cohen's κ. Not a human gold standard |

## 4. Hypotheses

| Code | Statement | Result |
|---|---|---|
| **H1** | §102 follows single-document coverage (A₁); §103 follows two-document coverage (A₂) and combination familiarity | **Not claimed**: G2 = NO-GO. M4 vs M3 +0.001 ns |
| ~~H2~~ | ~~Replication of Tan (2023): unfamiliar inventions (Fleming) get fewer §102~~ | Run on test (−1.8 points per SD with examiner FE, p 0.025; sign agrees with Tan's −0.768), but not in the final report. Tan is cited only as background |
| ~~H3~~ | ~~The best measure family differs by field~~ | Full plan only, not tested (one descriptive line in the report) |
| H4 | Novelty relative to the examiner's own experience (N4) adds beyond global novelty | Null: G3 = NO-GO |
| ~~H5~~ | ~~Examiners are limited by search: the model errs less when our search finds the cited reference~~ | Not supported (val); not in the final report. Only the recall@50 figure survives, in the G2 discussion |
| H6 | §103 depends more on the examiner than §102 | **Supported.** Examiner share of variance 20% vs 11% (train + val). On test, examiner rates add +0.027 more AUROC for §103 [0.017, 0.037] |
| ~~H7~~ | ~~Busy or experienced examiners rely less on combination features~~ | Full plan only, not tested |

## 5. Gates (go / no-go checks, decided on train)

| Code | Question | Outcome |
|---|---|---|
| ~~G1~~ | ~~Add first-action allowances as a third class ("none")?~~ | NO-GO (8 Dec): the target stays §102 vs §103-only. The report only says G1 "concerned an extra target we did not keep" |
| G2 | Does element coverage (A₁) rank the examiner's cited §102 reference in the top 20% of candidates, and better than plain cosine? | **NO-GO**: when the reference is in our top 50, coverage ranks it worse (46% vs 54%). No H1 claim; M3 vs M2 replaces M4 vs M3 as primary |
| G3 | Does similarity to the examiner's own experience (N4) beat a colleague placebo? | NO-GO (Δ −0.001): H4 reported as null |

## 6. Measures

### R0: controls and fixed effects

| Column | Meaning |
|---|---|
| `claim1_words` | Words in claim 1 |
| `n_claims` / `n_indep_claims` | Number of claims / independent claims |
| `n_codes` | Number of IPC codes |
| `small_entity` | Applicant pays reduced (small-entity) fees |
| `foreign_priority` | Claims priority from an earlier application |
| `pct_371` | Entered the US through the international (PCT) route |
| `ipc_main` | Main subclass, A61B or H04W. Fixed effect |
| `art_unit_fe` | Art unit of the first CTNF. Fixed effect |
| `half_year` | Half-year of the first CTNF. Fixed effect |
| ~~`au_half`~~ | ~~Art unit × half-year~~. Robustness variant on val, not in the final report |

### Classic measures

| Code / column | Meaning |
|---|---|
| R1 | Fleming (2001) familiarity of IPC codes, windowed variant (prior = HUPD publications before tᵢ), time decay τ = 5 years |
| `fleming_comp_fam_mg` / `_sg` | Component familiarity F: how much each code was used recently, averaged over the codes (main group / subgroup). Low = unfamiliar; Tan's unfamiliarity = −F |
| `fleming_comb_fam_mg` / `_sg` | Combination familiarity R: time-discounted count of earlier documents with exactly the same code set |
| `cum_comb_usage` | C: plain count of earlier documents with the same main-group set. Nearly identical to R |
| R2 | Foster et al. measures on the pre-2011 network of IPC main groups that appear together. Missing for 73% (needs ≥ 2 main groups) |
| `atypicality` | How unusual the application's code pairs are: −(10th percentile of the pairs' z-scores) |
| `peculiarity` | How specialised the codes are (Fleming & Sorenson 2004) |
| R3 | Arts et al. text novelty, "as-of grants-only variant": new relative to US grants issued before tᵢ |
| `arts_new_word` / `arts_new_bigram` / `arts_new_word_comb` | Number of words / two-word sequences / keyword pairs never seen in an earlier grant |
| ~~R4 `kelly_bs`~~ | ~~Kelly et al. backward similarity~~. Not built (optional) |

### Text and search

| Code / column | Meaning |
|---|---|
| R5 | Generic similarity of claim 1 to earlier documents |
| `maxsim` | Cosine to the closest earlier document |
| `top10_mean` | Mean cosine of the 10 closest |
| `density` | log(1 + number of earlier documents with cosine ≥ 0.96) |
| R6-a `r6_text_score` | Black-box text model: TF-IDF of claim 1 + logistic regression (out-of-fold score) |
| R6-b | PaECTER embedding of claim 1 + logistic regression. Val AUROC 0.671. Not in the ladder |
| **N1** | **Coverage of claim 1's elements**: the project's main new measure |
| s(e, d) | Score of element e against document d: best cosine over d's passages (abstract and each claim, up to 30) |
| softmin | Mean of the 2 lowest element scores: how well the weakest parts are covered |
| `A1` (A₁) | Softmin of the best single document. Single-reference coverage, the §102 proxy |
| `A2` (A₂) | Softmin of the best pair, each element taking the better of the two documents. The §103 proxy. Always ≥ A₁ |
| ~~G = A₂ − A₁~~ | ~~Gain from combining two documents~~. Planned as descriptive, not in the report |
| `D_emb` | 1 − cosine between the two documents of the best pair |
| `D_ipc` | 1 − Jaccard overlap of the best pair's IPC subclass sets |
| `A2_placebo` (A₂^π) | A₂ of claim 1 against the candidates of 5 random applications (same subclass, same filing year): the level reached by chance |
| `A2_net` | A₂ − A₂^π (robustness) |
| ~~N2 `elem_atypicality`~~ | ~~Element-level atypicality~~. Not built |
| ~~N3~~ | ~~Language-model surprisal~~. Full plan only |
| N4 `exam_maxsim` | Max similarity of claim 1 to the examiner's earlier docket and cited documents. Placebo = the same for a colleague in the same art unit |
| N5 | Examiner benchmark (not a text measure): §102 / §103 rates in earlier first CTNFs (at least 5), leaving the application itself out |
| `exam_loo_102` / `exam_loo_103` | The examiner's earlier share of first CTNFs with a §102 / §103 |
| `au_loo_102` / `au_loo_103` | The same for the art unit |
| `*_max_input_date` | Latest date of any input used. Must be before tᵢ (leakage check) |

## 7. Models (the ladder)

Each rung is the same logistic regression with one more feature family. Every rung has the same fixed effects.

| Rung | Features | Test AUROC |
|---|---|---|
| R6-a | Text score alone | 0.641 |
| M0 | R0 + fixed effects | 0.687 |
| M1 | + R1 | 0.687 |
| M2 | + R2, R3 ~~(+ R4 if present)~~ | 0.687 |
| M3 | + R5 | 0.691 |
| M4 | + N1 ~~(+ N2 if present)~~ | 0.692 |
| M5 | + N4 | 0.691 |
| ~~M6~~ | ~~R0 + R6-a score + fixed effects~~ (run, not in the final report) | 0.689 |
| ~~M6+M5~~ | ~~M5 + R6-a score~~ (run, not in the final report) | 0.693 |
| M7 | M5 + N5 | **0.753** |

| Term | Meaning |
|---|---|
| C | Regularisation strength, chosen from {0.01, 0.1, 1, 10} by 5-fold cross-validation on train, grouped by family |
| Missing values | Filled with the training median, plus a 0/1 "was missing" column |
| `MIN_LEVEL` = 5 | Fixed-effect levels with fewer than 5 training rows share one "infrequent" column |
| LightGBM | Gradient-boosted trees. Robustness model on val; same picture |

## 8. Comparisons

| Term | Meaning | Test result |
|---|---|---|
| Primary (frozen 15 Dec) | M2 vs M0: classic measures | +0.000 ns |
| | M3 vs M2: generic similarity (replaces M4 vs M3 after G2) | +0.004 [−0.000, 0.008], p 0.057, ns |
| | ~~M6+M5 vs M6: measures on top of the black-box text model~~ (run, not in the final report) | +0.003 ns |
| | M7 vs M5: examiner rates (promoted after val, disclosed) | **+0.062 [0.048, 0.077]** |
| Secondary | M4 vs M3 (N1 over similarity), M5 vs M4 (N4) | +0.001 ns / −0.001 ns |
| | ~~M1 vs M0, M2 vs M1, M6+M5 vs M5, M6 vs M0, M6 vs R6-a~~ | — |
| **Group comparisons** (post hoc) | Each group added to **M0 alone** (not cumulative). Defined after the test run, computed once, not corrected for the 7 comparisons. The headline table and figure of the final report | Classic R1–R3 +0.000 · R5 +0.005 · N1 +0.003 ns · R5 + N1 +0.005 ns · N4 +0.001 ns · **N5 +0.064 [0.050, 0.080]** · **N4 + N5 +0.065** |
| Robustness subsets | Test subsets fixed before the run: by field (A61B, H04W), by filing quarter (2012 Q3, Q4), claim 1 without §101 (`c1_101`), office actions without extraction flags. Val only: random family-grouped split, no fixed effects | N5 gain positive in every subset; R5 gain unstable |
| Meaningful | ΔAUROC ≥ +0.02 with the CI excluding 0, on the pooled test set | Only M7 vs M5 |
| Holm correction | Adjusts the p-values for testing the 4 primary comparisons together | — |

## 9. Metrics and statistics

| Term | Meaning |
|---|---|
| AUROC | Probability that a random §102 claim scores higher than a random §103-only claim. 0.5 = chance, 1 = perfect |
| ΔAUROC | AUROC difference between two models on the same claims (paired) |
| Base rate | Share of §102 among the evaluated claims |
| ~~AUPRC / AUPRC lift~~ | ~~Area under the precision-recall curve / the same divided by the base rate~~ |
| Log-loss, Brier | Quality of the predicted probabilities (lower is better). M0 → M7 improves both |
| ~~Reliability plot~~ | ~~Predicted probability vs observed frequency~~ |
| Examiner-clustered bootstrap | Confidence intervals from 2,000 resamples of *examiners*, because one examiner's decisions are correlated |
| Per SD | Effect of a one-standard-deviation increase in a feature |
| ~~LPM~~ | ~~Linear probability model: linear regression on a 0/1 outcome~~ (only for H2) |
| ~~Examiner FE~~ | ~~One fixed effect per examiner: compares claims handled by the same examiner~~ (only for H2) |
| Clustered SE | Standard errors that allow correlated decisions within an examiner (used in the descriptive H1 logit) |
| Cohen's κ | Agreement between two labelings beyond what chance would give (label audit) |
| ~~McFadden R²~~ | ~~Pseudo-R² of a logistic model~~ (planned for H6; the final H6 uses ΔAUROC) |
| Mixed logit | Logistic model with crossed random intercepts for examiner and art unit (train + val, examiners with ≥ 20 applications) |
| Variance share | From the mixed logit: share of the latent variance of a §102 / §103 due to the examiner or the art unit (examiner: 11% vs 20%) |
| Recall@50 | Share of applications whose examiner-cited reference is among our 50 candidates |

## 10. Process

| Term | Meaning |
|---|---|
| `DECISIONS.md` | Dated log of every choice. PROPOSED = suggested, confirmed at the freeze on 15 Dec by a delegated AI agent (disclosed in the report); OPEN = unresolved |
| `PREREGISTRATION.md` | Comparisons, rungs and rules frozen before the test run. Its hash is stored in `reports/test_run/run_info.json` |
| Test run | `scripts/run_test.py`, run once on 15 Dec 2026 at 18:25. Results in `reports/test_run/` |
| Leakage tests | `tests/test_leakage_real.py`: every feature predates tᵢ, and no feature is missing more often for one label than the other |
| Threats 1–15 | Numbered threats to validity in `reports/sections/data_threats.md` |
| Kuma / ~~Izar~~ | EPFL GPU clusters (SCITAS). The embeddings ran on Kuma; Izar was not used |
