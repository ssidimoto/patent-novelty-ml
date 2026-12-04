# Team work plan: three parts, how to work individually, how to use agents, how to keep learning

*For the two-week plan in `PLAN.md` §8. Dates run Fri 4 Dec → Thu 17 Dec 2026; Fri 18 is buffer.*
*The method itself (labels, measures, hypotheses H1–H6, gates G1–G3) is specified in `PLAN.md`. This file covers **who does what, in which order, and how**.*

---

## 0. The big picture in one paragraph

We build one dataset of about 20k patent applications. Each application is described by one label (what happened to claim 1 at the first rejection) and by features from three families:
- **structural controls;**
- **classic novelty measures** from the social-science literature;
- **new text- and retrieval-based measures.**

We then compare models that use more and more of these features (the "ladder") and test hypotheses H1–H6.

The work splits naturally into three parts. They connect only through **three files with a fixed schema** (§2), so each person can work alone most of the time.

| Part | Person | One-line mission | Main hypotheses owned in week 2 |
|---|---|---|---|
| **P1 — Data, labels & evaluation** | ___ | "Turn USPTO data into a clean, leakage-free sample with correct labels, and build the judge (evaluation harness)." | Model ladder + primary comparisons; robustness; test-set run |
| **P2 — Classic novelty measures** | ___ | "Replicate what social scientists use to measure novelty (Fleming, Tan, Uzzi, Arts) and the examiner benchmark." | H2 (Tan replication + two-stage), H6 (text vs examiner) |
| **P3 — Text, retrieval & new measures** | ___ | "Build the simulated prior-art search and the new doctrine-mapped (A₁/A₂) and examiner-relative measures." | H1 (§102 vs §103 pattern), H5 (search vs judgment), H4 (if gate G3 passes) |

**Who gets the Max subscription.** P3 has the most complex new code and the GPU jobs, so we recommend P3 uses it. P1 and P2 work well on Pro with short, focused sessions (§5.5). Do not share accounts: each person uses their own.

---

## 1. Kick-off (first 2–3 hours, all together, Fri 4 Dec)

1. **Repo.** Create a private GitHub repo and add this folder (`PLAN.md`, this file, `notes/`; `references/` stays local unless the licence allows sharing). Protect `main`: merges go through a pull request reviewed by one teammate.
2. **Folder layout.**
   ```
   ml_prj/
     PLAN.md  TEAM_WORKPLAN.md  DECISIONS.md  CLAUDE.md
     data/raw/        (gitignored: downloads)
     data/interim/    (gitignored)
     data/processed/  (gitignored: the three contract files, §2)
     data/eval_only/  (gitignored: outcome-derived data, see §2.4)
     data/locked/     (gitignored: test-split labels, opened on D11 only)
     src/data/  src/eval/            ← P1
     src/features_classic/           ← P2
     src/features_text/              ← P3
     src/models/  src/analysis/      ← shared (week 2)
     tests/       slurm/      scripts/ (incl. run_test.py)      reports/figures/
     journal/<your_name>.md          ← personal learning journal (§6)
   ```
3. **`CLAUDE.md`.** Paste the template from Appendix A. Every agent session then starts from the same rules.
4. **`DECISIONS.md`.** A one-line log of every team decision: date, decision, why. Examples: subclasses chosen, gate outcomes, label changes. Agents and humans read it before changing anything shared.
5. **Accounts.** Each person creates: a USPTO Open Data Portal account and API key, a Hugging Face account, and Izar/SCITAS access (check that the course gives access). Then run one test job on Izar each, e.g. `nvidia-smi` via SLURM.
6. **Common reading.** About 90 minutes, *everyone*, before splitting up:
   - `PLAN.md` §0, §1 and §3.4 (the labels).
   - Foster, Shi & Evans (2021), §1–3 (pp. 1–15). You need the K/S framework and the configurational / structural / combinatorial taxonomy.
   - Tan (2023): Introduction, "Sample and Variables", and Figure 2.
   - **Schmitt & Denter (2024), *World Patent Information* 78:102283.** One person (suggested: P2) fetches it today through EPFL library access (if paywalled, the author's Bremen dissertation is open but must be downloaded in a browser) and summarizes it at the D2 stand-up. It may change our "what's new" claims.
7. **Agree the interface schemas in §2,** so that P2 and P3 can start building before P1's data is ready.

---

## 2. Interfaces: the only things that connect the three parts

Everything is keyed by **`app_id`**, the USPTO application number as a string of 8 digits, no slash (e.g. `"13123456"`). All dates use ISO format. Files are Parquet.

### 2.1 `data/processed/slice.parquet` (owner P1)

One row per focal application.

| column | type | notes |
|---|---|---|
| `app_id` | str | key |
| `filing_date` | date | **this is `as_of_date` for all novelty features** |
| `first_ctnf_date` | date | date of the earliest non-final rejection (as-of date for examiner-relative features) |
| `ipc_main` | str | `A61B` or `H04W` |
| `ipc_codes`, `cpc_codes` | list[str] | all codes at the chosen granularity; the Phase-0 decision is recorded in `DECISIONS.md` |
| `examiner_id`, `examiner_name` | str | from HUPD / PatEx |
| `art_unit` | str | from the **first office action** (Lu et al.), not PatEx |
| `family_id` | str | priority-family grouping |
| `split` | str | `train` / `val` / `test` (temporal, family-grouped) |
| `title`, `abstract`, `claims_text`, `claim1_text` | str | publication text from HUPD |
| R0 controls | num | `claim1_words`, `n_claims`, `n_indep_claims`, `n_codes`, `small_entity`, `foreign_priority`, `pct_371` |
| `pgpub_number`, `patent_number` | str | normalized like the cited-document IDs in Lu et al. (`citation_pat_pgpub_id`), so joins work |

Features are computed for **all** splits (train, val and test), because they never use labels.

### 2.2 `data/processed/labels.parquet` (owner P1)

| column | notes |
|---|---|
| `app_id` | key |
| `y_core` | `102` / `103only` / `noart` (claim 1 at the first non-final rejection) |
| `y102`, `y103` | binary, for H2 (`noart` counted as 0) |
| `y103_multi` | 1 if §103 relies on ≥ 2 references (approximate, see PLAN §3.4) |
| `granted` | from HUPD `decision_as_of_2020` |
| `oa_flag_*` | Lu et al. quality flags |
| `y_faom3` | upgrade label: only if gate G1 passes |

**Test lock.** `labels.parquet` contains train and val rows only. Test-split labels go to `data/locked/labels_test.parquet`, which nobody opens before the D11 run (`scripts/run_test.py` is the only reader).

### 2.3 Feature files (owners P2 and P3)

- **`features_classic.parquet` (P2).** Columns: `app_id`, `fleming_comp_fam_mg`, `fleming_comp_fam_sg`, `fleming_comb_fam_mg`, `fleming_comb_fam_sg`, `cum_comb_usage`, `atypicality`, `peculiarity`, `arts_new_word`, `arts_new_bigram`, `arts_new_word_comb`, `exam_loo_102`, `exam_loo_103`, `au_loo_102`, `au_loo_103`, and optionally `kelly_bs`.
- **`corpus.parquet` (P3).** One row per prior-art document: `doc_id`, `app_id` (if an application), `pgpub_number`, `patent_number`, `filing_date`, `pub_date`, `ipc_codes`, `abstract`, `claims_text`. The two number columns use **the same normalization as Lu et al.'s `citation_pat_pgpub_id`**, otherwise gate G2, H5 and the recall bound cannot find the examiner's references. HUPD metadata carries the publication and patent numbers; check their format on D1.
- **`features_text.parquet` (P3).** Columns: `app_id`, `maxsim`, `top10_mean`, `density`, `A1`, `A2`, `A2_placebo`, `D_emb`, `D_ipc`, `n_elements`, `exam_maxsim`, `exam_maxsim_placebo`, `best_doc_id`, `best_pair_ids`.

### 2.4 `data/eval_only/` (owner P1, read-only for the others)

This folder holds everything derived from examiner outcomes. It has three files:

| File | Owner, day | Contents |
|---|---|---|
| `citations.parquet` | P1, **D2** | Lu et al. `citations` rows for office actions in the slice: `app_id`, `mail_dt`, cited document ID, `form892` / `form1449`, `citation_in_oa`, rejection type where available |
| `oa_rows.parquet` | P1, D4 | The slice's office-action rows (flags, `claim_numbers`, art unit) |
| `examiner_history.parquet` | **P2, D5** | One row per non-final rejection (CTNF) mailed 2008–2015 by **any examiner who appears in our slice**, including applications from other years and subclasses: `app_id`, `examiner_key`, `art_unit` (from the office action), `mail_dt`, `is_first_ctnf`, `rej102`, `rej103` (office-action-level flags), and the examiner-cited (`form892`) document IDs |

**How the examiner is linked.** Lu et al. carry no examiner field. `examiner_key` is HUPD's `examiner_id` where it exists, otherwise the normalized PatEx `examiner_full_name`. Log the choice in `DECISIONS.md`. Remember the caveat that this is the examiner *of record*, not necessarily the one who wrote the first action (`PLAN.md` threat 11).

**Allowed uses.** Anything else is forbidden, and `CLAUDE.md` says so:
- **Evaluation:** `src/eval/`, gate G2, H5 and the corpus-recall bound (P1, P3).
- **N5, leave-one-out leniency** (P2): only office actions mailed **before the focal application's `first_ctnf_date`**, never the focal application's own.
- **N4, examiner experience set** (P3): the same time rule. The examiner's earlier docket and earlier cited references, all mailed before `first_ctnf_date`.

N4 and N5 are the only feature uses. Both are *examiner* features, not text features, and the ladder keeps them in separate rungs (M5, M7).

### 2.5 Dev subset, so nobody waits

By the **end of D2 (Sat 5)**, P1 publishes `slice_dev.parquet` and `labels_dev.parquet`:
- about 500 A61B applications filed in 2011, taken directly from HUPD;
- the labels may be rough.

Also by the end of D2, P1 publishes `data/processed/neighbourhood_v0.csv`. It lists the main-IPC subclasses that receive most examiner citations from the slice's office actions, computed from `citations.parquet` joined to HUPD metadata. It is provisional; the final version (≥ 90% of training-period citations) follows on D4.

P2 and P3 build and test everything on the dev subset first. The full slice replaces it on D4 with **the same schema**. If the schema must change, write it in `DECISIONS.md` and tell the others at stand-up.

---

## 3. Team rhythm

| When | What | Length |
|---|---|---|
| Every day, fixed time | **Stand-up.** Done / next / blocked / any interface change | 15 min |
| **Mon 7 (D4)** | **Gate G1** (P1 presents): can we rebuild first-action allowances? → 3-class or stay with core. Log the decision | 15 min |
| **Tue 8 (D5)** | **Teach-back #1**: each person explains their part with a hand-computed toy example (§6.3) | 3 × 15 min |
| **Wed 9 (D6)** | **Gate G2** (P3 presents): does element coverage find the examiner's reference? | 15 min |
| **Fri 11 (D8)** | **Gate G3** (P3, first 10 min): does examiner-relative novelty beat the colleague placebo on val? Then **integration and pre-registration.** Merge all features; the ladder runs on train/val; commit `PREREGISTRATION.md` (hypotheses, the 4 primary comparisons, final feature list, G3 outcome) | 1–2 h |
| **Sun 13 (D10)** | **Teach-back #2**: each person presents their *validation* results and interpretation | 3 × 15 min |
| **Mon 14 (D11)** | **Test-set run, all three present.** Run once and save the output. No changes afterwards | 1 h |
| Tue 15 – Thu 17 | Writing. Thu 17: **cross-quiz** (§6.4), then final read-through | — |

If you don't work weekends, shift the dates but keep the order and the gates.

---

## 4. The three parts in detail

### P1 — Data, labels & evaluation

**What you own:**
- downloads;
- the population and the slice;
- labels;
- family grouping and splits;
- R0 controls;
- R6-a (TF-IDF + logistic regression text baseline);
- leakage tests;
- the hand audit;
- the evaluation harness;
- gate G1;
- in week 2, the model ladder and the test-set run.

**Tiers** (`PLAN.md` §8.1). *Must:* everything above except the 3-class label. *Should:* the 3-class label (only if G1 passes), mixed-effects variance decomposition in week 2.

**Why it matters.** Every result in the project is only as good as the label and the split. Two errors here invalidate everything downstream: a leakage bug, or treating "no office-action row" as an allowance.

**Learn first.** About 3 hours, before writing code.
- `notes/01_data_dossier.md`, entirely. It is your bible.
- `PLAN.md` §3 (data, slice, labels, the threats table).
- Lu, Myers & Beliveau (2017), sections on data construction and Table 1. Download it with the dataset.
- How patent prosecution works: filing → publication at 18 months → first action → non-final rejection (CTNF) → response → final rejection (CTFR) → RCE → allowance or abandonment. Ask the agent to explain it, then draw the timeline yourself in your journal.
- Evaluation: AUROC vs AUPRC with imbalanced classes; why we bootstrap **clustered by examiner**; calibration and the Brier score.

**Explain-back questions.** Answer these without the agent before D5:
1. Why can't "this application has no row in the office-action data" be read as "allowed at first action"?
2. Why would a random train/test split inflate scores here? Give two separate reasons (continuation families; time).
3. What do the `claim_numbers` of a non-final rejection refer to? Can they differ from the published claims, and why?
4. If 5% of labels are wrong at random, what happens to AUROC, and to the estimated coefficients?
5. Why is the bootstrap clustered by examiner and not by application?

**Day-by-day.**

| Day | Tasks | Output / done when |
|---|---|---|
| D1 Fri 4 | Kick-off. Download in a **browser** from data.uspto.gov: PTOFFACT (Lu et al. CSVs, ~0.8 GB) and PatEx `application_data` + continuity files. Download from Hugging Face: the HUPD metadata (~1 GB) and the per-year archives 2011–2012 (the 2004–2010 archives are for P3; coordinate). Load the CSVs with **DuckDB**, never pandas on the full files. **Audit check:** open one 2013 non-final rejection in USPTO Patent Center (the public file wrapper of a published application). If you can't, tell the team today and we shrink or redesign the audit. | Raw files on Izar scratch; schemas printed into `notes/schemas.md`; audit source confirmed |
| D2 Sat 5 | **Phase-0 table** per IPC subclass × year: originals, office-action coverage, claim-1 class shares, §101 share, share of US-document citations. Present it at stand-up → **decide the subclasses** and log the decision. Publish `slice_dev` / `labels_dev`, `eval_only/citations.parquet` and `neighbourhood_v0.csv` (§2.4–2.5). | Phase-0 table in `reports/`; dev files, citations and neighbourhood shared |
| D3 Sun 6 | `claim_numbers` parser (ranges like `1-5, 7, 9-12`) with tests; earliest-CTNF logic and the "final rejection before the earliest non-final" sanity check; `y_core`, `y102`, `y103`, `y103_multi`; family grouping from continuity data; temporal split. | `labels.parquet` v1 + tests pass |
| D4 Mon 7 | Full `slice.parquet` + `labels.parquet`. **Gate G1:** filter PatEx `transactions` for our app_ids with DuckDB; can you identify allowance and restriction events (codes per Miller 2020)? Present at the gate meeting. Write `eval_only/oa_rows.parquet`, the final neighbourhood list, and test labels to `data/locked/`. | G1 decision logged |
| D5 Tue 8 | **Hand audit**: 50 first actions (25 per subclass), comparing the office-action document (Patent Center) with our label. Record the agreement rate. Teach-back #1. | `reports/audit.csv` + agreement % |
| D6–7 Wed 9–Thu 10 | Evaluation harness `src/eval/`: metrics (AUROC, AUPRC, log-loss, Brier, reliability plot), paired ΔAUROC with an examiner-clustered bootstrap. **Leakage tests**: no family in two splits; every feature file passes the `as_of` check; no column from `eval_only` in any feature file. R6-a TF-IDF + LR baseline. | `pytest` green; baseline AUROC on val |
| D8 Fri 11 | Integration: merge features, run M0–M4 on train/val, write `PREREGISTRATION.md` with the team. | Ladder table (val) |
| D9–10 Sat 12–Sun 13 | Robustness: random family-grouped split, dropping flagged office actions, application-level labels. Teach-back #2. | Robustness table (val) |
| D11 Mon 14 | **Test run** (with the team). | Frozen results in `reports/test_run/` |
| D12–14 | Write the **Data & threats-to-validity** and **Evaluation** sections; produce the ladder table and figure. | Report sections |

**Where agents help most:**
- DuckDB queries and parsers;
- the bootstrap code;
- plotting.

**Do these by hand:**
- the audit;
- the first read of each raw file (look at 20 rows yourself);
- the rules for the label definition.

---

### P2 — Classic novelty measures

**What you own:**
- code histories of US grants since 1976;
- R1 (Fleming component and combination familiarity, two granularities);
- R2 (atypicality, peculiarity);
- R3 (Arts et al. new word / bigram / keyword combination);
- optionally R4 (Kelly backward similarity);
- N5 (examiner and art-unit leave-one-out rates);
- **`eval_only/examiner_history.parquet`** (it feeds N5 and P3's N4);
- in week 2, H2 (Tan) and H6 (text vs examiner).

**Tiers.** *Must:* R1, R2, R3, examiner history, N5, H2, H6-simple. *Should:* R4. *Could:* obscurity and Hamming distance.

**Why it matters.** This part *is* the "replicate existing novelty measures" half of the supervisor's success criterion. Interpretation depends on doing it faithfully: say exactly where you had to deviate from the papers, and why.

**Learn first.** About 4 hours, before writing code.
- **Fleming (2001)**: theory section (pp. 117–121, hypotheses 1–5) and the measure construction (pp. 122–124, equations 1–4). Your PDF: `references/Fleming_2001_…pdf`.
- **Tan (2023)**: in full. In particular "Sample and Variables", the Unfamiliarity measure (PDF p. 9), Table 3, Table 4 and Figure 3 (the "false-negative bias" logic).
- **Foster, Shi & Evans (2021)** §3.4 and §4.1: atypicality, obscurity, peculiarity; footnote 17 for the z-score approximation.
- `notes/02_novelty_measures.md` §1–2 and §5 (weaknesses, leakage), plus the Arts et al. section, including their exact preprocessing.
- Concepts: configuration model / null model, z-scores of co-occurrence; linear probability models with fixed effects; leave-one-out leniency.

**Explain-back questions:**
1. What does τ = 5 years mean in Fleming's formula? What fraction of "knowledge" remains after 10 years?
2. Why is Fleming's combination familiarity more sensitive to code granularity than component familiarity?
3. What exactly did Tan find for §102 and for §103? Why can't we replicate his §103 result with our data, and what is the two-stage test instead?
4. Why is atypicality measured *relative to a null model* rather than as a raw count of co-occurrence?
5. Why must the examiner leave-one-out rate use only *earlier* first actions? What would go wrong otherwise?

**Hand-computed toy example (do it on paper first, then turn it into a test).**

The focal application, filed 2011-01-01, has codes {A, B}. Prior patents, dated by filing:
- k1 (2010-01-01) has {A};
- k2 (2006-01-01) has {A, B};
- k3 (2001-01-01) has {B}.

With τ = 5 years, compute I_A, I_B, F (with the square root), the combination familiarity R and the cumulative combination usage C. Answers are in Appendix C.

**Day-by-day.**

| Day | Tasks | Output / done when |
|---|---|---|
| D1 Fri 4 | Kick-off; fetch and summarize Schmitt & Denter (2024). Find the code source: PatentsView tables on the Open Data Portal, or BigQuery `patents-public-data.patents.publications` (US, kind, filing/publication dates, IPC, CPC). **Check what is actually available** before planning more. Also open the Arts et al. Zenodo record (10.5281/zenodo.3515985) and read its **file listing**: do the first-appearance files carry the patent ID and date? Tell the team, since this decides whether R3 is a true replication. | 10-line summary for stand-up; code source chosen; Arts file structure known |
| D2 Sat 5 | Download code histories 1976–2012 (codes + dates only: small). Toy test for Fleming (above). Phase-0 input: which classification scheme is consistent across focal and prior documents? Log the decision. | `tests/test_fleming.py` passes on the toy |
| D3 Sun 6 | R1 implementation (main group + subgroup), with an `as_of_date` assert; run on `slice_dev`. Sanity checks: familiarity is higher in crowded subclasses; distribution plots. | R1 on dev |
| D4 Mon 7 | R2: co-occurrence network on prior grants, configuration-model z-scores, 10th percentile → atypicality; peculiarity. Each with a toy test. | R2 on dev |
| D5 Tue 8 | R3: dated-vocabulary version or "windowed variant", depending on what D1 showed (log which). Reproduce their preprocessing (regex, stopwords + common-word list, Snowball). **Examiner history** (§2.4) with DuckDB: Lu et al. office actions ⋈ PatEx/HUPD examiner fields, restricted to the slice's examiners, 2008–2015. Share it with P3. Teach-back #1 (Fleming toy). | R3 decision logged; R3 on dev; `examiner_history.parquet` shared |
| D6–7 Wed 9–Thu 10 | Run R1–R3 on the full slice. N5: examiner and art-unit leave-one-out §102/§103 rates from `examiner_history.parquet`, using only office actions mailed before each focal `first_ctnf_date`. Optional R4. | `features_classic.parquet` complete |
| D8 Fri 11 | Integration + pre-registration. | — |
| D9–10 Sat 12–Sun 13 | **H2**: two binary outcomes `y102` and `y103` on Fleming unfamiliarity, as linear probability model + logit, with examiner fixed effects and examiner-clustered SEs; compare with Tan's −0.768 for §102. Two-stage: P(`granted` \| `y103`=1) on unfamiliarity. **H6-simple**: ΔAUROC / McFadden R² when `exam_loo_*` is added, for §102 vs §103. Teach-back #2. | Tan table + H6 chart (val) |
| D11 Mon 14 | Test run. | — |
| D12–14 | Write the **Literature review (social science)** and **Classic measures + H2/H6** sections. Draft the table of measures: formula, source, our deviations. | Report sections |

**Where agents help most:**
- vectorizing the decayed counts (sparse matrices, grouping by code);
- building the co-occurrence network;
- the regressions with fixed effects (`linearmodels` / `pyfixest`).

**Do these by hand:**
- reading the formulas *in the PDF* (page numbers in the docstrings);
- the toy examples;
- the comparison table with Tan.

---

### P3 — Text, retrieval & new measures

**What you own:**
- the prior-art text corpus (HUPD 2004–2012, domain neighbourhood);
- PaECTER embeddings on Izar;
- a date-filtered FAISS index;
- the claim-1 element splitter;
- R5 (max similarity), R6-b (embedding + LR);
- **N1 (A₁, A₂, D, placebo)**, gate G2;
- N4 (examiner-relative max similarity + colleague placebo), gate G3;
- in week 2, H1, H5 and H4 (if G3 passes).

**Tiers.** *Must:* corpus, embeddings, retrieval, splitter, R5, R6-b, N1 + placebo, G2, H1, H5-lite. *Should:* N4 + G3 + H4, N2. *Could:* KenLM surprisal, the small LLM-as-examiner demo.

**Why it matters.** This part carries the project's new contribution. It is the most likely to produce artefacts, so the gates and placebos are not optional.

**Learn first.** About 4 hours, before writing code.
- `PLAN.md` §4.2 (N1–N4), carefully, including the artefacts paragraph.
- The doctrine: MPEP 2131 (anticipation, the "all elements in one reference" rule) and MPEP 2141–2143 (obviousness, KSR). These are short web pages: read the first screen of each.
- Read **5 real claims** from `slice_dev`, 3 A61B and 2 H04W. Split them into elements **by hand**. Note where the semicolon heuristic would fail.
- The PaECTER paper (arXiv 2402.19411), abstract and §3: why citation-informed training makes similarity examiner-like.
- Foster et al. §5.2 (subjective / Bayesian surprise) and the Boudreau et al. (2016) summary in `notes/04` §1.1: what observer-relative novelty means and what Boudreau did *not* find.
- Concepts: bi-encoders vs cross-encoders; cosine similarity; FAISS flat vs IVF; why a maximum over many candidates is biased upward (selection); placebo / negative controls.

**Explain-back questions:**
1. Why can A₂ never be smaller than A₁? Why does that force us to enter them *jointly* rather than using G = A₂ − A₁?
2. What does the placebo A₂^π control for? Describe it in one sentence.
3. Why must gate G2 force the examiner's cited reference into the candidate set?
4. Why could the examiner-relative max similarity be higher for a harsh examiner even if observer-relative novelty did not exist? How does the colleague placebo help?
5. Why do we retrieve the top 200 and *then* drop documents dated after the filing date, instead of building a separate index for each date?

**Hand-computed toy example.** Similarities s(e, d) for 3 claim elements × 4 candidate documents:

```
        d1   d2   d3   d4
e1     0.9  0.2  0.8  0.3
e2     0.8  0.3  0.1  0.9
e3     0.2  0.9  0.3  0.4
```

softmin = the mean of the two weakest elements.
1. Compute A₁ and say which document attains it.
2. Compute A₂ and say which pair attains it.
3. What does this toy claim look like legally (§102 or §103)?

Answers are in Appendix C.

**Day-by-day.**

| Day | Tasks | Output / done when |
|---|---|---|
| D1 Fri 4 | Kick-off. Izar: environment (conda/venv with `torch`, `transformers`, `sentence-transformers`, `faiss`), test GPU job. Download PaECTER from Hugging Face (check its availability and licence; fallback: PatentSBERTa; log the choice). Start downloading HUPD 2004–2010 archives to scratch. | Test job runs; model loads |
| D2 Sat 5 | Hand-split 5 claims (see "Learn first"). Write the element-splitter spec, then implement it with tests built from your 5 hand splits. Toy test for A₁/A₂ (above). | Splitter + coverage tests pass |
| D3 Sun 6 | Build `corpus.parquet` (§2.3), **including `pgpub_number` / `patent_number` in Lu's ID format**. Use `neighbourhood_v0.csv` from P1; add subclasses on D4 if the final list grows. Embedding job (SLURM array, FP16): abstract + claim 1 per document. | Embeddings for the corpus |
| D4 Mon 7 | FAISS index; date-filtered retrieval (top 200 → keep those published before the filing date → top 50); R5 `maxsim`, `top10_mean`, `density` on dev. | R5 on dev |
| D5 Tue 8 | N1 on dev: embed claim passages of the candidates (abstract + each claim) and the claim-1 elements; compute s(e,d), A₁, A₂, D; placebo A₂^π (candidate set of a random same-subclass, same-year application; average over ~5 such draws, fixed seed). Teach-back #1 (A₁/A₂ toy). | N1 on dev |
| D6 Wed 9 | **Gate G2** on train: rank of the examiner-cited §102 reference (forced into the candidate set) by A₁-style coverage vs by whole-document cosine. Present; log the decision. Then submit the full-slice jobs for R5 and N1 (or the fallback). | G2 decision logged; jobs running |
| D7 Thu 10 | **N4 build** *(should)*: each examiner's experience set from `examiner_history.parquet` (earlier docket + earlier cited documents, mailed before `first_ctnf_date`). Embed the docket applications not already in the corpus. Compute `exam_maxsim` and the colleague placebo (same art unit, matched set size) on train/val. R6-b: embedding + LR. | `features_text.parquet` complete without N4; N4 on val |
| D8 Fri 11 | **Gate G3** at the start of the integration meeting. If GO: N4 on the full slice (an afternoon job). Integration + pre-registration. | G3 decision logged; N4 columns added if GO |
| D9–10 Sat 12–Sun 13 | **H1** pattern plot: effects of A₁, A₂, D and IPC-pair familiarity on §102 vs §103-only, and on single- vs multi-reference §103, by subclass. **H5**: recall@K of the examiner-cited references; model error by found / not found; **read 10 cases by hand** (claim, our best document, the examiner's reference). H4 if G3 passed. Teach-back #2. | H1/H5 figures (val) |
| D11 Mon 14 | Test run. | — |
| D12–14 | Write the **Literature review (CS/NLP)**, **New measures** and **H1/H4/H5** sections. Pick the 2–3 most telling hand-read cases for the report. | Report sections |

**Where agents help most:**
- SLURM array scripts;
- FAISS;
- batching and FP16;
- the vectorized max over pairs.

**Do these by hand:**
- splitting the 5 example claims;
- the toy coverage example;
- reading the 10 cases;
- deciding the gates.

---

## 5. How to work with the agents

### 5.1 The loop for every task: Understand → Spec → Test → Build → Verify → Explain

1. **Understand.** Read the source: the paper page, `PLAN.md` section or data file. You may use the agent as a *tutor* here (template T1), but the understanding has to end up in your head.
2. **Spec.** Write 5–15 lines *in your own words* in your journal: input columns, output columns, formula (with paper and page), edge cases, and the `as_of_date` rule.
3. **Test first.** Hand-compute a tiny example (3–5 rows), and only then ask the agent to turn it into a `pytest` test (template T2). The expected numbers come from *you*, not from the agent.
4. **Build.** Give the agent the spec, the schema and the test (template T3). Ask for small functions. Read every line of the diff. Ask "why" about any line you can't explain (template T4).
5. **Verify on real data.**
   - Predict what you expect before running: a sign, a rough distribution, a correlation with something known.
   - Run it. Spot-check 5 rows by hand.
   - If it surprises you, investigate before moving on.
6. **Explain.** Write a commit message that explains *what and why*, plus 3 lines in your journal. Be ready to explain it at stand-up.

### 5.2 Hard rules (also in `CLAUDE.md`)

- **No invented column names.** The agent must inspect the real file schema (`DESCRIBE` / `.schema`) before writing code against it.
- **No test-set access** before D11, and then only through the pre-registered script.
- **`data/eval_only/` is never a *text* feature input.** The only feature uses are N4 and N5, with the time rule in §2.4.
- **Test labels stay in `data/locked/`** until the D11 run.
- **Every feature function asserts that its inputs are dated before `as_of_date`.**
- **Agents never write numbers or citations into the report.** Humans copy them from results files and from the PDFs. Anything tagged `[verify]` in `PLAN.md` gets checked before use.
- **Pull requests are reviewed by a human teammate** (rotation: P1 reviews P2, P2 reviews P3, P3 reviews P1). The reviewer runs the tests and asks the author one "explain this" question.

### 5.3 What to delegate and what to keep

| Delegate to the agent | Keep for yourself |
|---|---|
| Boilerplate, I/O, DuckDB/SQL, SLURM scripts, plotting | Label definitions, gate decisions, interpretation |
| Vectorizing a formula you specified | Reading the formula in the paper; hand-computed toy values |
| Debugging stack traces | Deciding whether a surprising result is a bug or a finding |
| Writing tests from your toy values | Choosing the toy values |
| First draft of docstrings | The report text (agents can suggest structure, not content claims) |

### 5.4 Prompt templates

**T1 — Tutor (before you build):**
```
I'm a CS master's student new to patent analytics. Explain <concept, e.g. Fleming's
combination familiarity / §102 anticipation / clustered bootstrap> in 10 lines,
with one tiny numeric example. Then ask me 4 questions, one at a time, and tell me
what I got wrong. Do not write code.
```

**T2 — Test from my toy example:**
```
Here is my spec (pasted) and a toy example I computed by hand (pasted, with expected
values). Write pytest tests in tests/test_<name>.py that encode exactly these
expected values (tolerance 1e-4) plus 2 edge cases (empty input; input dated after
as_of_date must raise). Do not implement the function yet.
```

**T3 — Implement to spec:**
```
Read CLAUDE.md and PLAN.md §<x>. First print the schema of <file>. Then implement
<function> in src/<module>.py to satisfy tests/test_<name>.py. Constraints: small
typed functions; docstring states the formula with source (paper, page); assert
as_of_date; DuckDB/polars for files > 1 GB. Run the tests and show me the output.
Do not modify the tests.
```

**T4 — Explain the code:**
```
Explain this function line by line as if teaching it. Then list 3 ways it could
silently give wrong results on real data, and how I would detect each.
```

**T5 — Review a teammate's pull request:**
```
Review the diff of branch <x> against PLAN.md §<y> and CLAUDE.md. Check: leakage
(as_of_date, eval_only, test split), schema conformity with TEAM_WORKPLAN.md §2,
formula fidelity to the cited paper, missing tests. Report issues only; don't fix.
```

**T6 — Check a source:**
```
Open references/<pdf> (or the URL). Find the exact definition of <measure>. Quote
the sentence and give the page. If you cannot find it, say so; do not reconstruct
it from memory.
```

### 5.5 Session hygiene (matters a lot on Pro)

- **One task per session.** Start a new session for each task, and point the agent to the specific `PLAN.md` section instead of pasting whole documents.
- **Ask for plans before code on anything over about 50 lines** ("outline the steps, wait for my OK").
- **Batch small questions,** and avoid open-ended "explore the repo" requests on Pro.
- **Long cluster jobs** go in SLURM scripts that you submit yourself. Don't keep an agent session open waiting for them.
- **When the agent goes in circles twice,** stop. Re-read the error yourself, or ask a teammate at stand-up.

---

## 6. Learning protocol: so all three of you understand the whole project

### 6.1 Personal journal (`journal/<name>.md`, 5 minutes a day, no AI)

```
## D<n> — <date>
- Today I built:
- I can now explain (in my words):
- Still unclear:
- Question for the team:
```

Writing it *without* an agent is the point: it shows you what you actually understood.

### 6.2 Shared glossary (`notes/glossary.md`)

Each person adds 5 terms from their part, each with a one-line definition and an example. Suggested terms:
- **P1:** CTNF, CTFR, RCE, FAOM, continuation.
- **P2:** component familiarity, configuration model, leniency, LPM with FE, teach-away.
- **P3:** anticipation, PHOSITA, bi-encoder, recall@K, placebo.

### 6.3 Teach-backs (D5 and D10)

Each person has 15 minutes:
1. **D5:** explain your measure with your *hand-computed toy example*.
2. **D10:** present your validation result and what it means.

The two listeners must each ask one question. Anything nobody could answer goes into "Still unclear" in the journals.

### 6.4 Cross-quiz (Thu 17, 30 minutes)

Each person answers **two explain-back questions from each of the *other* parts** (§4), with no agent. If someone can't answer, the owner explains, and that question is likely to come up at the presentation. The goal is that **any one of you can defend the whole project.**

### 6.5 Reading rotation

Everyone reads one paper outside their own part, then summarizes it in 5 lines in the glossary file:
- **P1 reads** Frakes & Wasserman (2017) (via `notes/03`).
- **P2 reads** the PANORAMA summary (`notes/03`, A3).
- **P3 reads** the Fleming (2001) theory section.

---

## 7. Report: who writes what

| Section | Lead | Contributors |
|---|---|---|
| Introduction + research question + framing (Foster et al.) | P2 | all |
| Literature review: social science & patentability | P2 | — |
| Literature review: CS/NLP prediction | P3 | — |
| Data, sample, labels, threats to validity | P1 | — |
| Measures: classic (with a table of deviations from the original papers) | P2 | — |
| Measures: new (A₁/A₂, examiner-relative) | P3 | — |
| Evaluation protocol + model ladder results | P1 | — |
| H1 / H5 / H4 results | P3 | — |
| H2 / H6 results | P2 | — |
| Discussion: what this says about experts; peer-review bridge; limitations; next steps | all (one drafts, two edit) | — |

**Rule:** every number in the report is traceable to a file in `reports/`, and every citation to a PDF or a dossier entry marked as checked.

---

## Appendix A — `CLAUDE.md` template (paste into the repo root)

```markdown
# Project rules for AI agents

Project: predict claim-1 §102 vs §103 rejections at the first non-final rejection
(USPTO, filings 2011–12, IPC A61B + H04W). Method spec: PLAN.md. Team split and
interfaces: TEAM_WORKPLAN.md §2. Decisions log: DECISIONS.md (read before changing
anything shared).

## Data rules
- Key = app_id (8-digit string). Interfaces are fixed in TEAM_WORKPLAN.md §2; do not
  change a schema without a DECISIONS.md entry.
- Inspect real schemas before writing code against a file; never guess column names.
- Files > 1 GB: use DuckDB or polars, never pandas on the full file.
- data/eval_only/ contains outcome-derived data (examiner citations, office-action rows,
  examiner history). Allowed only in: src/eval/, gate G2/H5/recall scripts,
  src/features_classic/leniency.py (N5) and src/features_text/examiner_relative.py (N4).
  N4 and N5 may only use office actions mailed BEFORE the focal app's first_ctnf_date,
  never the focal app's own rows. Any other use is forbidden.
- Every feature function takes as_of_date and asserts all inputs are dated before it.
- Test-split labels live in data/locked/ and are read only by scripts/run_test.py
  (pre-registered run, D11). Never open them otherwise.

## Code rules
- Small typed functions; docstring states the formula and its source (paper + page).
- Every formula has a pytest test with hand-computed expected values; never edit a
  test to make it pass. Tell the human instead.
- Cluster jobs: SLURM scripts in slurm/, outputs on scratch; no GPU work on login nodes.

## Writing rules
- Never write numbers, results or citations into reports/ or the report draft;
  humans copy them from result files and PDFs.
- If you cannot find a definition in the source, say so; do not reconstruct from memory.
```

## Appendix B — Definition of done for each part (checked at the D8 integration)

- **P1**
  - Slice and labels match the §2 schema.
  - Phase-0 table and audit agreement rate are in `reports/`.
  - Leakage tests and harness tests pass.
  - G1 decision is logged.
  - Test labels are in `data/locked/` only.
- **P2**
  - `features_classic.parquet` is complete for all app_ids.
  - Each of R1–R3 has a toy test and the source page in its docstring.
  - Deviations from the papers are listed (code scheme, granularity, R3 dated vs windowed).
  - `examiner_history.parquet` is shared; N5 passes a test that a focal application's own office action is never counted.
- **P3**
  - `features_text.parquet` is complete.
  - Splitter and coverage toy tests pass.
  - G2 and G3 decisions are logged, with their numbers.
  - Retrieval recall@K is reported, using the joins in `corpus.parquet`'s number columns.
  - N4 uses only office actions dated before `first_ctnf_date` (with a test).

## Appendix C — Toy answers (check yourself after computing)

**P2 (Fleming), with τ = 5 years.**
- I_A = e^(−1/5) + e^(−5/5) = 0.8187 + 0.3679 = **1.1866**.
- I_B = e^(−5/5) + e^(−10/5) = 0.3679 + 0.1353 = **0.5032**.
- F = √((1.1866 + 0.5032)/2) = √0.8449 = **0.9192**.
- R (identical combination {A, B}: only k2) = e^(−1) = **0.3679**; C = **1**.

**P3 (coverage).**
- Per-document softmin:
  - d1: (0.9, 0.8, 0.2) → mean(0.2, 0.8) = 0.50
  - d2: (0.2, 0.3, 0.9) → 0.25
  - d3: (0.8, 0.1, 0.3) → 0.20
  - d4: (0.3, 0.9, 0.4) → 0.35
  - So **A₁ = 0.50 (d1)**.
- Pairs, taking the element-wise maximum:
  - d1+d2 → (0.9, 0.8, 0.9) → mean(0.8, 0.9) = **0.85**
  - d1+d4 → 0.65; d1+d3 → 0.55; d2+d3 → 0.55; d2+d4 → 0.60; d3+d4 → 0.60
  - So **A₂ = 0.85 (d1, d2)**.
- Reading: no single document covers e3 together with e1/e2, but d1 + d2 together cover everything. That is the §103 pattern (high A₂ given A₁). Whether it is *obvious* also depends on how far apart d1 and d2 are (D).
