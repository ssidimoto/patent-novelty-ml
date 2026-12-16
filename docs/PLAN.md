# Predicting §102 / §103 rejections from patent text — research plan & strategy

*Team plan, v2 (2026-12-04). This is a plan only; nothing is implemented yet.*
*Background notes with evidence tags: `notes/01_data_dossier.md`, `notes/02_novelty_measures.md`, `notes/03_examination_prediction_lit.md`, `notes/04_expert_novelty_assessment.md`. The assigned PDFs are in `references/`.*

**Evidence tags.**
- **`[verify]`**: the number comes from a secondary source or a dossier. Check it against the primary document before it goes into the report.
- **`[P]`**: we checked it against the primary PDF ourselves (Foster et al., Fleming, Tan, Suzgun et al.).

---

## 0. TL;DR

### The question and our angle
**Question.** Can patent text predict §102 (novelty) and §103 (obviousness) rejections? What does that say about how experts judge novelty?

**Framing.** Foster, Shi & Evans (2021) [P] argue that novelty is *surprise relative to an observer's model of prior knowledge K and of the inventive search process S*. They conclude that no single novelty measure fits every context. Patent law gives each examiner two explicit expert models:

| Ground | Legal test | Novelty measure family |
|---|---|---|
| §102 (anticipation) | Every claim element appears in **one** prior reference | Local, *configurational* proximity |
| §103 (obviousness) | Known elements are **combined** with predictable results (KSR) | *Combinatorial* familiarity |

### Central hypothesis (H1)
§102 and §103 are predicted by **different measure families**:
- **§102:** single-reference coverage of claim 1.
- **§103:** two-reference coverage and familiarity of the combination.

The test is informative whichever way it comes out:
- **If H1 holds:** one expert applies two distinct models of novelty, depending on the legal question. This extends Foster et al.'s "no single measure" result from *fields* to *questions*.
- **If H1 fails:** in practice, examiners collapse both doctrines into a single "gist similarity" judgment.

### What is new compared with prior work

**Relative to prior work:**
- **AISeer** (Gao et al., ACL 2022) predicts §102 only, using generic similarity.
- **Tan (2023)** [P] uses only Fleming's measure.
- **Schmitt & Denter (2024)** test established measures against statutory novelty. We have not retrieved their results yet; reading the paper is a team must-read.

**Our new elements:**
1. **Doctrine-mapped measures.** Element-by-element coverage of claim 1 by one prior reference (A₁) versus two (A₂).
2. **Observer-relative novelty.** Familiarity of the application relative to *the examiner's own* prior docket and citations. This is the "subjective surprise" programme of Foster et al. §5.2, which has not been run on examiners.
3. **Search vs judgment.** Does our simulated prior-art search find the reference the examiner actually cited?
4. **Text vs examiner variance.** How much of each rejection type is explained by the text, and how much by who examines it.

**Replicated:**
- Fleming (2001) familiarity. The formula is exact; the classification codes are adapted (see R1). This includes Tan's [P] verified finding that *unfamiliarity lowers §102 rejections* within examiner.
- Atypicality and peculiarity (Foster et al.).
- Arts, Hou & Gomez (2021) new-word and new-combination measures.
- AISeer-style maximum similarity.

### Slice and label
- **Applications.** Original (non-continuation), pre-AIA utility applications **filed 2011–2012**.
- **Fields.** Two main-**IPC** subclasses: **A61B** (medical devices) and **H04W** (wireless networks). We use IPC because HUPD's CPC field is empty for 88% of 2011–12 filings.
- **Size.** About 26k originals before joins (Appendix A).

| | Label | Needs |
|---|---|---|
| **Core** | **Claim 1 at the first non-final rejection:** §102 vs §103-only. §103 is split into single-reference vs multi-reference | Office-action data alone |
| **Upgrade** (behind a gate) | **Claim 1 at the first action on the merits (FAOM):** none / §103-only / §102 | Allowances rebuilt from PatEx transactions |

### Two versions of the plan
- **§7, full plan:** the "best possible" version.
- **§8, two-week plan:** a strict subset, organised as must / should / could, with go/no-go gates.

---

## 1. Research questions and hypotheses

### RQ1 — Prediction

How well can information available before the first office action predict claim 1's rejection type?

We measure the incremental gain over three references:
- structural controls;
- replicated literature measures;
- a pure-text classifier.

### RQ2 — Expert novelty

Which conception of novelty tracks examiner judgments best: configurational, structural, combinatorial, or observer-relative? Does the answer differ between §102 and §103, and between fields?

### Hypotheses

Scope tags: **S** = in the two-week plan; **F** = full plan only. (S) means the two-week version is reduced.

| # | Hypothesis | Grounded in | Supported if… |
|---|---|---|---|
| **H1** (S) | §102 tracks *single-reference coverage*. §103 tracks *two-reference coverage* and combination familiarity. | MPEP 2131; KSR v. Teleflex; Foster et al. 2021 (configurational vs combinatorial); Bavato 2022 (proximity vs frequency) | **Core:** A₁ is the strongest predictor of §102 vs §103-only, and beats generic max-similarity (AISeer). Within §103-only, A₂, together with IPC-pair familiarity, predicts *multi-reference* rejections. A₂ is entered *jointly* with A₁ and net of a placebo; see N1. **Upgrade:** A₂ and combination familiarity raise P(§103 vs none). |
| **H2** (S) | *Replication:* Fleming unfamiliarity **lowers** §102 rejections. *Extension:* Tan's hindsight signature for §103. | Tan 2023 [P]. With examiner FE, unfamiliarity → §102: −0.768*. → §103 with teach-away: +0.324*. → other §103: 0.072 (n.s.). → ultimate allowance: +1.260**. These are *unconditional* claim-level outcomes. | Estimated as **two separate binary outcomes** on claim 1 at the first non-final rejection: "has §102" and "has any §103". Claim 1s with no art rejection count as zeros. The binary core contrast is not used here, because in it the two outcomes are the same coefficient with the sign flipped. *Replication:* the §102 coefficient is negative with examiner FE. It becomes fully unconditional, like Tan's, only once Gate G1 adds first-action allowances. *Extension:* teach-away cannot be observed in the Lu et al. data, so the sign for aggregate §103 is **indeterminate**. The testable analogue is Tan's "false-negative bias" signature: unfamiliarity raises **both** P(initial §103 on claim 1) **and** P(eventual grant \| initial §103). |
| **H3** (F) | The best-predicting measure family differs by field. | Foster et al. 2021 [P]: "impact profiles" differ by Technology Center | ΔAUROC by measure family differs significantly between subclasses. |
| **H4** (S, gated) | *Observer-relative* familiarity adds predictive power beyond global novelty. | Foster et al. §5.2 (Bayesian surprise); Boudreau et al. 2016; Cotropia, Lemley & Sampat 2013 | Examiner-relative max-similarity beats a size-matched placebo (a colleague in the same art unit) and adds ΔAUROC beyond global measures. A novelty × distance interaction separates an *additive* story (as in Boudreau) from genuine observer-relativity. |
| **H5** (S, light) | Examiner judgment is *search-bounded*. | Alcácer et al. 2009; Cotropia et al. 2013; PANORAMA (retrieval easier than judgment) | Model error is much lower where our retrieval recovers the examiner's cited reference. |
| **H6** (S, simple) | §103 has a larger *examiner* share of variance than §102. | Frakes & Wasserman 2017 (§103 is time-intensive) `[verify]`; Schuster 2023 (§103 noise rises with experience) `[verify]` | Examiner features or effects add more for §103 than for §102. |
| **H7** (F) | With less time or more experience, combination features predict §103 less well. | Frakes & Wasserman 2017; Lemley & Sampat 2012 | Negative interaction between examiner experience and A₂ / combination familiarity. |

---

## 2. Mini literature review: structure and the facts we rely on

The review has three short sections, as the supervisor asked.

### 2.1 Measuring novelty

**Foster, Shi & Evans (2021) [P]: novelty as surprise.**
- Novelty is a decreasing function of P(D | K, S): what is improbable given prior knowledge and the search process is surprising, hence novel.
- They organise measures along *search speed*:
  - **Configurational:** distance in feature space, e.g. median Hamming distance between subclass vectors.
  - **Structural:** links that bridge communities.
  - **Combinatorial:** peculiarity (Fleming & Sorenson 2004), atypicality (Uzzi et al. 2013, configuration-model z-scores), and obscurity.
- Their data are USPC subclasses of patents granted in 1990 and 2000. Which measure predicts impact differs by Technology Center.
- §5.2 proposes *observer-specific* Bayesian surprise.
- Footnote 2 states that examiners' judgments are "conditioned on implicit mental models of invention".
- The hypergraph expectation model is **not** in this paper. It appears in Shi & Evans (2023, *Nat. Commun.*).

**Fleming (2001) [P]: familiarity measures.**
- *Component familiarity:* for each subclass, a time-decayed count of prior patents that used it (K = 5 years, i.e. about one-third of the "knowledge" remains after 5 years), averaged over the patent's subclasses.
- *Combination familiarity:* the same count, but over patents with the identical combination of subclasses.
- *Cumulative combination usage:* the same count without decay.
- All variables are square-root transformed.

**Tan (2023) [P]: unfamiliarity and examiner rejections.**
- **Data:** 38,067 applications filed 2001–02, coded at claim level (1.1M claims). 71% of claims were initially rejected.
- **Method:** linear probability models with examiner fixed effects.
- **Unfamiliarity (−Fleming familiarity) raises:**
  - allowance;
  - §103 rejections whose cited art "teaches away" (hindsight bias).
- **It does not raise:** other §103 rejections, §101, or §112.
- **It lowers §102 rejections** (Table 4).

**Arts, Hou & Gomez (2021) `[verify]` via dossier 02.**
- Measures: `new_word`, `new_bigram`, `new_trigram`, `new_word_comb`, plus their `_reuse` variants (which are ex post).
- Validation against award-winning patents: AUC up to 0.74.
- Patents granted by the USPTO but rejected by both the EPO and JPO: AUC only 0.585–0.626. So *text novelty is a weak predictor of examination outcomes*, which is a useful benchmark for us.
- The Zenodo data cover **granted patents only**, computed on granted text.

**Other measures:**
- Kelly et al. (2021): backward/forward similarity on TF-BIDF.
- Lee, Walsh & Wang (2015): commonness.
- Wang, Veugelers & Stephan (2017).
- Verhoeven, Bakker & Veugelers (2016).
- Shi & Evans (2023): hypergraph surprise.
- **Validation studies:** Bornmann et al. (2019) and Fontana et al. (2020) show that the measures disagree with each other, consistent with Foster et al.

**Schmitt & Denter (2024, *World Patent Information* 78:102283).**
- Models a statutory-novelty indicator from established measures.
- This is the closest social-science precedent. **Read it first; the results have not been retrieved yet.**

### 2.2 Predicting examination outcomes (CS / NLP)

**HUPD (Suzgun et al. 2023) [P].**
- 4.5M applications filed 2004–18. The text is the *publication* version.
- Acceptance prediction: at most about 64% accuracy on balanced test sets.
- Naive Bayes performs about as well as BERT.
- No prior-art information is used.
- "Rejected" means abandoned, so it says nothing specific about §102 or §103.

**AISeer (Gao et al., ACL 2022): the closest ML work.**
- Claim-level §102 labels, mostly from the post-2018 office-action API.
- Split: train 04/2016–02/2017, test 11/2017–06/2019.
- AUROC:
  - TF-IDF + LR: 0.589
  - BERT: 0.618
  - BERT + time-dependent novelty features: 0.641
- `[verify]`
- Main argument: labels are inconsistent across time unless prior art is restricted to what existed at the filing date.

**Benchmarks.**
- **PANORAMA (Lim et al. 2025).** 3-way task: §102 / §103 / allowed.
  - Best prompted LLM: 45.4% with chain-of-thought, against a random baseline of 32.3%.
  - Fine-tuned 7–8B models: about 48–52%.
  - Models do better on §102 than on §103.
  - Retrieving the cited art is easier than making the judgment.
  - `[verify]`
- **Ikoma & Mitamura (2025):** a length shortcut warning.
- **FiNE-Patents (SIGIR 2026):** feature-level novelty passages.
- **PatentMatch.**

**Encoders.**
- **PaECTER** (Ghosh et al. 2024): trained on EPO examiner citations, so its notion of similarity comes from examiners.
- **PatentSBERTa.**

### 2.3 Patentability and examiner behaviour

**Doctrine.**
- §102: all elements must appear in a single reference (MPEP 2131).
- §103: the Graham factors, and *KSR v. Teleflex* (2007): "combination of familiar elements according to known methods is likely to be obvious when it does no more than yield predictable results".
- KSR also warns about hindsight bias. Mandel's experiments (2006, 2007) show it.

**Examiners differ.**
- Cockburn, Kortum & Stern 2003.
- Lemley & Sampat 2012: experienced examiners grant more.
- Frakes & Wasserman 2017: less time → fewer §103 rejections, which take the most effort.
- Righi & Simcoe 2019: examiners specialise, so assignment is not random.
- Farre-Mensa, Hegde & Ljungqvist 2020: the interquartile range of leniency is about 18 pp `[verify]`.

**Where the prior art comes from.**
- Examiners add most citations (Alcácer, Gittelman & Sampat 2009).
- Rejections rely almost exclusively on art the examiner found (Cotropia, Lemley & Sampat 2013).

**Scope controls.**
- First-claim length (Kuhn & Thompson 2019).
- Claims narrow during examination (Marco, Sarnoff & deGrazia 2019).

**Recombination at the patent office.**
- Ferguson & Carnabuci 2017: domain-spanning applications are granted less often.
- Pedraza-Fariña & Whalen 2020: a "network nonobviousness" score.

### 2.4 Bridge to peer review

**Evaluator distance and novelty.**
- Boudreau et al. 2016: closer evaluators give lower scores, and very novel proposals are penalised. The two effects are *additive*.
- Lane et al. 2022, Wang et al. 2017, and Teplitskiy et al. 2022: mixed evidence on whether reviewers penalise novelty.

**Retrieve, then compare.** Since 2024, LLM-based novelty checkers and reviewers work like examiners: they retrieve prior work, then compare.

**Detection vs valuation.** §102/§103 are *detection* judgments ("is this new?"), whereas most peer-review studies measure *valuation* ("is new good?"). Keep the two apart in the report (dossier 04).

---

## 3. Data: sources, linkage, slice, labels

### 3.1 Sources and roles

| Source | Role | Key facts and caveats |
|---|---|---|
| **Office Action Research Dataset** (Lu, Myers & Beliveau 2017) | Labels. Art unit at each office action | See details below. |
| **PatEx** (2022 release) | Core: `application_data` (filing date, status, examiner name, `aia_first_to_file`) and continuity files. Upgrade: `transactions` (first-action allowances, restriction requirements) | 12 GB in total. `transactions` had about 410M rows in the 2019 release. The examiner is the examiner *of record*, not necessarily the one who wrote the first office action. |
| **HUPD** (Suzgun et al. 2023) | Focal text (abstract, claims, description); IPC; `examiner_id`; continuation flag; `decision_as_of_2020`. Also the corpus of 2004+ applications | Text is the **pre-grant-publication** version. CPC is **empty for 88% of 2011–12 rows**, but IPC is complete. **Label trap:** 28,720 rows from 2011–12 are "PENDING" in `decision` but granted in `decision_as_of_2020`, so use the latter. |
| **IPC/CPC of US grants since 1976** (PatentsView tables, now on the Open Data Portal (ODP), or BigQuery `patents-public-data`) | Fleming and combinatorial measures | Phase 0 decides which scheme is primary (see R1). **Current CPC** for both the focal applications and the prior grants is retroactively consistent, like Fleming's 1996 USPC. **IPC as issued** is complete in HUPD but shifts between editions. |
| **Arts et al. Zenodo** (first appearances of words, bigrams, keyword pairs; granted patents 1969–2018) | A *dated vocabulary* that makes R3 a real replication (see 4.1) | 65.6 GB, CC BY-NC. **Never use** its `_reuse` or forward measures as features. |
| **Patent Claims Research Dataset** (Marco et al. 2019; publications up to 2014) | Optional help for parsing claims | — |

**Office Action Research Dataset — details:**
- About 4.4M non-final (CTNF) and final (CTFR) rejections, mailed 2008 to mid-2017.
- `office_actions`: rejection flags, art unit, `cite103_eq1` / `cite103_max`, quality flags.
- `rejections`: action type and subtype, **`claim_numbers`**.
- `citations`: `form892` (examiner-cited), `form1449` (applicant-cited), `citation_in_oa`.
- **No allowances.**
- Extraction quality: the two extraction methods agree 95% of the time; no precision or recall is reported.

**Access (December 2026).**
- `developer.uspto.gov` now redirects to the Open Data Portal (`data.uspto.gov`). `bulkdata.uspto.gov` is gone.
- Bulk products ("PTOFFACT" for office actions, "ecopair" for PatEx) must be downloaded **in a browser**; plain `curl` hits a web firewall.
- The post-2017 office-action APIs need a free key, and their start date varies by source (Oct 2017 or Jun 2018).
- Fallback: BigQuery mirrors `[verify]`.

### 3.2 Why applications filed in 2011–2012

**Single legal regime.**
- 99.98% of 2011–12 filings are pre-AIA (`aia_first_to_file`).
- KSR (2007) predates the window, so the §103 standard is constant.

**Inside the office-action window.**
- The median lag from filing to first office action is about 1.7 years, so first actions fall roughly in 2012–15, well before the data end (mid-2017).
- Avoid **2010** filings: extraction coverage for that cohort is only 64%.
- Avoid filings from **2014 on**: their prosecution histories are truncated.

**Alice (June 2014) falls inside the first-action window.**
- Avoid G06F and G06Q, where §101 rejections can substitute for prior-art rejections.
- In HUPD, G06Q has about 3 rejected-and-abandoned applications per grant.
- The USPTO's Office of the Chief Economist found no change in first-action §102/§103 rates after Alice `[verify]`.

### 3.3 Which subclasses: a decision rule (Phase 0 confirms it)

A subclass qualifies if all of the following hold:
1. It has **≥ 4–5k original applications per filing year** with a first non-final rejection in the Lu et al. data.
2. The claim-1 label is not degenerate: §102 and §103-only each make up ≥ 15%.
3. §101 accounts for **< 10%** of first actions.
4. **≥ 75%** of examiner-cited references are US patent documents, so our corpus *can* contain them.
5. Together, the chosen subclasses have **contrasting inventive processes**.

**Default choice** (sizes from HUPD metadata, Appendix A):

| Subclass | Field | Total 2011–12 filings | Originals (est.) | Technology Center | Why |
|---|---|---|---|---|---|
| **A61B** | Diagnosis/surgery devices | 17,330 | ≈ 11k | TC 3700 (87%) | Mechanical recombination, classic KSR territory; a HUPD baseline subclass |
| **H04W** | Wireless networks | 21,909 | ≈ 15k `[verify]` | TC 2400/2600 | Protocol and system claims; Foster et al. find configurational measures dominate in computing and communications; little Alice exposure |

**The full plan adds:**
- **H01L** (semiconductors): 38,813 filings, TC 2800. Reportedly a high §102 share `[verify]`.
- **A61K** (pharmaceuticals): 30,229 filings, TC 1600. A deliberate stress test, since examiners there rely heavily on non-patent literature; Foster et al. find "obscurity" predicts best in biotech.

### 3.4 Unit and labels

**Population.**
- Built from HUPD metadata and PatEx `application_data`.
- Utility applications, `continuation` = false (no CON, CIP or DIV), pre-AIA, main IPC ∈ {A61B, H04W}, filed 2011-01-01 to 2012-12-31.
- National-stage PCT entries are kept, with a flag.

**Core label (no PatEx `transactions` needed).**
1. For each application, take the **earliest non-final rejection** (CTNF) by mail date in Lu et al.
2. Read claim 1's status from the `claim_numbers` ranges in that office action:
   - **§102** if claim 1 appears in any §102 row. A §102/§103 rejection in the alternative counts as §102.
   - **§103-only** if claim 1 appears in a §103 row but in no §102 row.
   - **No-art** otherwise: claim 1 has no prior-art rejection, so it was rejected under §112/§101, objected to, allowable, or withdrawn by a restriction. These cases are dropped from the core §102-vs-§103 contrast (their share is reported). For H2 they are kept as zeros, with a caveat: some were withdrawn by a restriction rather than examined.
   - **Sanity check:** if Lu et al. show a *final* rejection mailed before the application's earliest non-final one, the true first action is missing. Drop those applications.
3. Split §103-only into **single-reference** and **multi-reference** using the office-action-level `cite103_eq1` / `cite103_max`. The citations file links references to rejection types, not to individual claims, so this is approximate `[verify definitions]`.

**Upgrade label (Gate G1).**
- Use PatEx `transactions`, filtered to the slice with DuckDB, to find the first action on the merits.
- The FAOM is the first of: a non-final rejection, a notice of allowance, or an Ex parte Quayle action.
- Restriction requirements (CTRS) are flagged, and claim-1 cases withdrawn by a restriction are excluded.
- Label Y ∈ {none, §103-only, §102}.
- Check the event codes against Miller (2020).

**Final outcome (for H2).**
- Use HUPD `decision_as_of_2020` or the PatEx status.
- Caveat: this is application-level grant, not claim 1's fate; Tan used claim-level allowance.

**Why claim 1 at the first action.**
- The first action is the examiner's first judgment on (nearly) the text we observe; later actions judge *amended* claims.
- Application-level "any §102" mostly counts claims.
- Claim 1 aligns the label with the text our features are computed on.

### 3.5 Threats to validity (the supervisor's item 2)

| # | Threat | Why it matters | Mitigation |
|---|---|---|---|
| 1 | **No negatives in Lu et al.** | A missing office-action row can mean allowed, an extraction failure, or no action yet | Core label conditions on a rejection; the upgrade rebuilds the first action from PatEx; report join yield by subclass and year |
| 2 | **Extraction noise** (95% agreement, no gold standard) | Attenuates effects | Rerun without flagged office actions (`rejection_fp_mismatch`, `header_missing`, `fp_missing`); **hand-audit 50 first actions** against the office-action text |
| 3 | **§103 dominates** (77% of non-final rejections) | A binary any-§103 label has little variance | Claim-1 contrast §102 vs §103-only; AUPRC per class |
| 4 | **Truncation** | The data start in 2008 and end in mid-2017 | 2011–12 filings; first-action targets |
| 5 | **Publication selection** | Unpublished applications are absent (≈7% opt out `[verify]`) | State the scope: published applications only |
| 6 | **Continuations and families** | About 25% of 2011–12 filings are continuations; near-duplicate text; double-patenting rejections | Originals only; split grouped by priority family; temporal split |
| 7 | **Text version** | HUPD text is as published, not as filed; granted text encodes the outcome | Use publication text only; never use granted claims, Arts et al.'s precomputed values, or forward measures |
| 8 | **Citation leakage** | Examiner-cited references, references cited in the office action, and front-page citations are *outcomes* | Use them only to *evaluate* retrieval (H5) and to define the corpus neighbourhood from training data; never as features |
| 9 | **Restriction requirements** | The first action examines only the elected claims | Core: drop claim 1 if it carries no prior-art rejection. Upgrade: flag restriction requirements |
| 10 | **Legal shocks** | AIA (16 Mar 2013); Alice (June 2014) | Pre-AIA filter; avoid G06F/G06Q; control for office-action mail date; `alice_in` flag |
| 11 | **Examiner effects; non-random assignment** | Leniency IQR ≈ 18 pp; specialisation within art units; the examiner of record ≠ the first-action examiner | Art unit (from the office action itself, in Lu et al.) × half-year fixed effects; examiner variables are kept as a *benchmark*, outside the text model; examiner analyses only for examiners with ≥ 20 applications in the slice |
| 12 | **Workload / count system** | Labels partly encode examiner time | Control for examiner experience (number of earlier office actions since 2008); H7 |
| 13 | **Classification is endogenous or anachronistic** | The USPTO assigns the codes. Current CPC is reassigned retroactively, and IPC editions shift over time | Use one consistent scheme for focal and prior documents (decided in Phase 0); run two granularities; state the caveat |
| 14 | **Corpus recall** | No non-patent literature or foreign art; the two-week corpus has no grants before 2004 | **Measure it.** The share of examiner-cited references present in our corpus is an *upper bound* on what text novelty can explain |
| 15 | **Drift** | HUPD shows decay over time and across subclasses | Temporal split; results reported per subclass |

### 3.6 Prior-art corpus K(t)

**Definition.** For a focal application filed at tᵢ, the corpus is all US documents **published before tᵢ**.
- This matches Foster's "prior knowledge" and §102(b), which accounts for 65% of §102 rejection subtypes.
- **Robustness check:** "filed before tᵢ and published before the first action", i.e. art that is citable under pre-AIA §102(e).

**Two-week corpus.**
- *Text:* HUPD applications filed from 2004 up to tᵢ, restricted to the *domain neighbourhood*: the IPC subclasses that receive ≥ 90% of examiner citations in training-period office actions.
- *Codes:* all US grants since 1976 (codes only).
- *Report:* the recall bound from threat 14.

**Full plan.** Add the text of grants from 1976–2003 (abstract + claims).

---

## 4. Measures

**Rule for every measure.** It uses only information dated before tᵢ (or before the first-action date, for examiner-relative measures).
- The feature function takes an `as_of_date` argument and **asserts** that every input predates it.
- Each measure gets a unit test that a person computes by hand on a toy corpus of about 5 documents.

### 4.1 Baselines to replicate (the supervisor's item 3)

**R0 — Structural controls.**
- Claim-1 word count (Kuhn & Thompson); number of claims; number of independent claims; number of IPC codes.
- Small entity; foreign priority; PCT national stage.
- Art unit × half-year fixed effects; first-action mail year.

**R1 — Fleming (2001) [P]: an *adaptation*, not an exact replication.**
- *What is exact:* the formula.
- *What differs:* the components. Fleming used about 100k USPC subclasses from a *retroactively consistent* 1996 scheme. Our candidate code systems are coarser and differ.
- *Phase-0 check:* can we get **one consistent scheme for both focal applications and prior grants**?
  - First choice: current CPC for both, from PatentsView/ODP or BigQuery. It is retroactively consistent, which is Fleming's logic.
  - Fallback: IPC as published. It is complete in HUPD, but its editions shift within the look-back window.
- *Granularity:* run at **two levels** (main group and subgroup). Combination familiarity is the most sensitive to granularity.
- *Time constant:* τ = 5 years.
- *Component familiarity:*
  - $I_{ij}=\sum_{k:\,t_k<t_i}\mathbb 1[k\text{ uses }j]\,e^{-(t_i-t_k)/\tau}$
  - $F_i=\sqrt{\tfrac{1}{|J_i|}\sum_{j\in J_i}I_{ij}}$
- *Combination familiarity* $R_i$: the same sum, but only over k with an *identical* code combination.
- *Cumulative combination usage:* the same count without decay.
- *Number of codes.*
- Tan's *unfamiliarity* is $-F_i$, used for H2.

**R2 — Combinatorial measures from Foster et al.** These use the weighted network of code co-occurrence in prior grants.
- *Atypicality:* −(10th percentile of the configuration-model z-scores of the code pairs), with the mean-field approximation $E[w_{kl}]\approx s_k s_l/m$.
- *Peculiarity:* $n/\sum_k(d_k/p_k)$.
- *Full plan only:* obscurity, configurational Hamming distance, and structural (Louvain) bridging.

**R3 — Arts, Hou & Gomez (2021): new word, new bigram, new keyword combination.**
- Use their exact preprocessing:
  - token regex;
  - NLTK stopwords plus their list of 32,255 common words;
  - Snowball stemming.
- Apply it to the *publication text* (title + abstract + claims).
- **Making it a real replication:** "new" must mean absent from *all* prior US text. We therefore look up each term in Arts' **dated first-appearance files** (granted patents back to 1976) *and* in HUPD applications published before tᵢ.
- Check first that the Zenodo files carry the patent ID and date `[verify]`.
- **If they do not:** label the result a *windowed variant* and do not count it as a replication.

**R4 — Kelly et al. (2021)-style backward similarity.**
- TF-BIDF cosine similarity, summed over documents filed in the previous 5 years, with values below 0.05 set to 0.
- On our application corpus this is a **variant**, not a replication.

**R5 — AISeer-style generic similarity.**
- Main: $\text{maxsim}_i=\max_{d\in K(t_i)}\cos(v_i,v_d)$, where $v$ is the **PaECTER** embedding of claim 1. PatentSBERTa is the fallback; we use only one model.
- Also: the mean of the top-10 similarities, and a density count (number of documents above a threshold).

**R6 — Pure-text classifiers.**
- TF-IDF + logistic regression on claim 1.
- Frozen PaECTER embedding + logistic regression.
- *Full plan:* a fine-tuned encoder.

### 4.2 New measures

#### N1 — Doctrine-mapped coverage (H1): the core contribution

**Setup.**
- Split claim 1 into elements $e_1,\dots,e_m$ at semicolons and at "wherein" / "comprising" boundaries.
- Retrieve the top-K documents (K = 50) by whole-claim similarity from $K(t_i)$.
- Candidate passages are the abstract plus each claim (the full plan adds description paragraphs).
- Score each element against each candidate: $s(e,d)=\max_{p\in d}\cos(v_e,v_p)$.

**Measures.**
- **$A_1=\max_d \operatorname{softmin}_e s(e,d)$: single-reference coverage, the §102 proxy.** The soft minimum is the mean of the two weakest elements.
- **$A_2=\max_{d\ne d'}\operatorname{softmin}_e \max(s(e,d),s(e,d'))$: two-reference coverage, the §103 proxy.** The search is over K(K−1)/2 = 1,225 pairs, which is cheap.
- **$D$:** the embedding distance and the IPC distance between the best pair $(d^*,d'^*)$. This operationalises *analogous art* and *distant recombination* (KSR; Ferguson & Carnabuci 2017; Pedraza-Fariña & Whalen 2020).

**Guarding against artefacts.**
1. By construction $A_2\ge A_1$, and $A_2 - A_1\le 1-A_1$. So "high gain → §103" could arise mechanically from a low $A_1$.
   - We therefore **enter $A_1$ and $A_2$ jointly**.
   - $G=A_2-A_1$ is used only descriptively.
2. A maximum over 1,225 pairs is inflated by selection. Add a **size-matched placebo**: $A_2^{\pi}$, the focal claim scored against the candidate set of a random application in the same subclass and year. Use $A_2-A_2^{\pi}$ as a robustness check. To reduce the luck of a single draw, average $A_2^{\pi}$ over several placebo applications (e.g. 5, fixed seed); the extra cost is only 5× the pair scoring on already-embedded passages.
3. §103 rejections that rest on a single reference break the "second reference" logic. Test the combination prediction on **multi-reference** §103 (see the core label).

**Gate G2 (day 6), a validity check on the training data.**
- Take training applications with a claim-1 §102 rejection whose cited reference is in our corpus.
- **Force that reference into the candidate set**, so the gate tests the coverage measure itself, not only the cases our retrieval already found.
- That reference should rank in the **top 20% of the top-K candidates by A₁-style coverage**, and **better than by whole-document cosine**.
- **GO:** keep N1 and the H1 coverage claims.
- **NO-GO:** fall back to whole-claim maxsim; report the element-segmentation failure as a finding.

**Related work.** The closest is FiNE-Patents (feature-level novelty passages), which covers §102 only. We found no study contrasting single-reference and combination coverage to separate §102 from §103, so the novelty claim stays modest.

#### N2 — Element-level atypicality (should-have)

- Apply Uzzi's pairwise logic to claim elements instead of codes.
- Support sets come from top-N retrieval (N ≈ 1,000): $S_a=\{d:s(e_a,d)>\theta\}$.
- $\mathrm{PMI}_{ab}=\log\frac{|S_a\cap S_b|\,|K|}{|S_a||S_b|}$.
- Score: the 10th percentile of PMI over element pairs.

#### N3 — Language-model surprisal (full plan; n-gram version is a could-have)

- This is Foster's $-\log P(D\mid K)$ taken literally.
- Use a small causal language model trained **only on claims published before 2011** in the neighbourhood.
- Score: the mean token surprisal of claim 1 under that model, minus its surprisal under a general model (this removes writing-style effects).
- Cheap version: a KenLM 5-gram model.

#### N4 — Observer-relative (examiner) novelty (H4; should-have, Gate G3)

**Examiner's experience set** $E_x(t)$ contains:
- the applications on which examiner x acted before t (text from HUPD);
- the references x cited in office actions before t (Lu et al. `citations`).

The Lu et al. data start in 2008, so we have at least 3 years of history; control for history length.

**Features.**
- $\text{maxsim}^x_i=\max_{d\in E_x(t)}\cos(v_i,v_d)$.
- Examiner-specific Fleming familiarity, computed over $E_x(t)$ only.
- Full plan: Bayesian surprise as a topic-model KL divergence (Murdock et al. 2015; Foster et al. §5.2).

**Placebo (Gate G3).** Two confounds:
- the maximum over a larger set is mechanically higher;
- harsh examiners cite more.

So compute the same measure against **a colleague's experience set of matched size, in the same art unit**. H4 is supported only if the own-examiner measure beats the placebo.

**Status of the claim.** Assignment is not random, so H4 is a *predictive and descriptive* result, not a causal one.

#### N5 — Examiner benchmark (not a text feature)

- Time-respecting leave-one-out rates of earlier §102/§103 outcomes, for the examiner and for the art unit.
- Used for H6 and for the M7 "ceiling" model.

---

## 5. Analysis plan

### 5.1 Splits and protocol

**Temporal split by filing date.**
- Train: 2011-01 → 2012-03.
- Validation: 2012-04 → 2012-06.
- Test: 2012-07 → 2012-12.
- Grouped by priority family.

**Locked test set.**
- Before touching the test set, pre-register the hypotheses and the 4 primary comparisons (dated commit, or an email to the supervisor).
- Then evaluate on the test set **once**.
- This responds to Foster et al.'s warning against cherry-picking measures.

**Statistical power.** A six-month test set per subclass may be too small to resolve ΔAUROC ≈ 0.02. The **pooled test set (both subclasses) is primary**; per-subclass results are descriptive.

**Robustness.**
- Random split grouped by family.
- Per-subclass vs pooled models.
- Application-level labels.
- Dropping flagged office actions.

### 5.2 Models

- **Logistic regression** (binary core; multinomial for the upgrade) with standardised features and fixed effects. Interpretation via average marginal effects.
- **LightGBM** on the same features, for non-linearities. Interpretation via SHAP.
- **Stacking:** R6 combined with the measures.
- **H6, simple version:** compare ΔAUROC and McFadden R² as we move from text features to text features + the examiner's leave-one-out rate.
- **H6, should-have:** mixed-effects logits with random intercepts for examiner and art unit; report variance shares on the latent scale.

### 5.3 Model ladder: how "performance improves"

| Model | Adds | Answers |
|---|---|---|
| M0 | R0 controls | How far do claim scope and context go? |
| M1 | + R1 Fleming | Replication: does Fleming/Tan predict? |
| M2 | + R2 + R3 (+ R4) | Do the classic measure families predict, and which ones? |
| M3 | + R5 generic max-similarity | The closest CS baseline (AISeer) |
| M4 | + N1 (A₁, A₂, D) (+ N2) | Do doctrine-mapped measures beat generic similarity? |
| M5 | + N4 examiner-relative | Does observer-relative novelty add anything? |
| M6 | R6 text model, alone and stacked with M5 | Do the measures add to a black-box text model? |
| M7 | M5 + N5 examiner benchmark | Interpretive ceiling: text vs who examines |

**Pre-registered primary comparisons:**
1. M2 vs M0.
2. **M4 vs M3** (H1, prediction side).
3. M5 vs M4 (H4).
4. M6+M5 vs M6.

**Further levers** (tuned on validation only):
- per-field weights (subclass × measure interactions), motivated by Foster et al.;
- swapping the embedding model, as a robustness check only.

### 5.4 Metrics, statistics, expectations

**Metrics.**
- AUROC (one-vs-rest for the upgrade).
- AUPRC against the base rate.
- Log-loss and Brier score.
- Reliability plots.
- **Not accuracy.**

**Statistics.**
- Paired ΔAUROC with 95% confidence intervals from a **bootstrap clustered by examiner**.
- Likelihood-ratio tests with examiner-clustered standard errors for the hypothesis coefficients.

**Expectations from the literature.** Absolute performance will be modest:
- HUPD: at most 64% accuracy on balanced sets.
- AISeer: AUROC about 0.62–0.64.
- Arts et al.'s text measures on EPO/JPO rejection: AUC about 0.59–0.63.

**What counts as a result.**
- **ΔAUROC ≥ +0.02** that holds across subclasses and test months is meaningful; we say this up front.
- A null result is still informative if the variance analysis shows the examiner's share dominates.

### 5.5 Insight analyses (what the supervisor values most)

1. **H1 pattern plot.** Standardised effects of each measure family on §102 vs §103-only, and on multi- vs single-reference §103, per subclass.
2. **Tan table (H2).** Unfamiliarity → §102 (replication; compare with Tan's −0.768). Unfamiliarity → initial §103, and → grant | initial §103 (the two-stage extension).
3. **Global vs examiner-relative (H4).** Coefficients, ΔAUROC against the placebo, and an interaction plot.
4. **Search vs judgment (H5).**
   - Rank of the examiner-cited reference in our retrieval.
   - Model error stratified by whether that reference was found.
   - About 10 cases read by hand: claim, our best document, the examiner's reference.
5. **Text vs examiner shares (H6).** One chart comparing §102 and §103.
6. **Field dependence (H3, full plan).** The best measure family per subclass, i.e. Foster et al.'s logic with *examiner decisions* as the outcome instead of citations.

---

## 6. What this says about experts, and the bridge to peer review

**Candidate answers to "what does this tell us about experts' novelty assessment?":**
- **(a) Two models of novelty inside one expert.** Configurational for "has this been done?" and combinatorial for "is this an obvious combination?" (H1).
- **(b) Novelty is relative to the observer.** Quantitative evidence for Foster et al.'s "objectively subjective" novelty (H4).
- **(c) Judgment is bounded by search.** Part of "lack of novelty" just means "the examiner found the art" (H5).
- **(d) Novelty in the eye of the beholder.** The examiner's share of variance against the text's share (H6).
- **(e) Hindsight.** Does unfamiliar work get "obvious" rejections that are later reversed (Tan's mechanism, H2)?

**Mapping to peer review:**

| Patent examination | Peer review |
|---|---|
| §102: a single anticipating reference | "This has been done in [paper X]" |
| §103: an obvious combination | "Incremental / straightforward combination of A and B" |
| PHOSITA; examiner-relative familiarity | The reviewer's prior; reviewer–submission distance (Boudreau et al. 2016; Teplitskiy et al. 2018) |
| Search-bounded rejection | The reviewer's knowledge of the literature; LLM novelty checkers (Shahid et al. 2025; Afzal et al. 2025) |
| Hindsight-driven §103 reversals | "Obvious in hindsight" reviews of unfamiliar work |

**Full-plan check.** Compute A₁ and G for OpenReview submissions against earlier arXiv papers, and correlate them with reviewers' novelty scores and statements. Candidate data: ICLR novelty sub-scores `[verify]`, and the 102k ICLR/NeurIPS reviews with novelty statements in Mostafa et al. (2026) `[verify]`.

---

## 7. The full plan ("best possible")

Everything in §3–§6, plus the following.

**Coverage.**
- 3–4 subclasses (add H01L and A61K).
- Text of grants 1976–2003 in the corpus.
- Description passages in N1.
- A₃ (triples).

**Labels.**
- The 3-class label at the first action on the merits, as the main label.
- Claim-level outcomes for all independent claims.

**Measures and models.**
- N3 (language-model surprisal).
- The Bayesian-surprise variant of N4.
- Full set of Foster et al. measures.
- Mixed-effects variance decomposition.
- Fine-tuned encoder (R6).

**Further analyses.**
- **Tan's two-stage test, claim by claim:** map each claim from its first office action to its allowance, using later office actions plus the Claims Research Dataset.
- **H7.**
- **Out-of-period test:** post-AIA filings from 2016–17, using the newer office-action rejection API (v2) and enriched citations. Question: does the H1 pattern survive under the AIA version of §102?
- **LLM-as-examiner side study.**
  - About 300 stratified claims, each given with its top-3 retrieved documents.
  - Use an open 7–8B instruct model on the cluster.
  - Compare with PANORAMA's ≈45%.
  - Test whether the errors concentrate on §103.
  - Flag contamination risk.
- **External check on peer-review data** (§6).
- **Hand audit of about 300 office actions,** with agreement measured between two annotators.

**Horizon.** About 6–10 weeks for 3 people.

---

## 8. The two-week plan (derived from the full plan)

### 8.1 Scope

**Must**
- A61B + H04W; filed 2011–12; originals; pre-AIA.
- **Core claim-1 label** from the earliest non-final rejection, with the single- vs multi-reference §103 split.
- PatEx: only `application_data` and the continuity files.
- Measures:
  - R0, R1, R2 (atypicality + peculiarity), R3 (dated vocabulary if available), R5, R6 (TF-IDF+LR, frozen embedding+LR);
  - **N1 (A₁, A₂, D, with placebo)**.
- **One embedding model** (PaECTER).
- Corpus: HUPD 2004–2012 neighbourhood; candidate passages = abstract + each claim.
- Models: logistic regression + LightGBM; ladder M0–M4, plus M6 (simple version).
- Analyses:
  - H1;
  - H2 (the §102 replication, plus the two-stage extension at application level);
  - H5-lite (retrieval recall, corpus-recall bound);
  - H6-simple (examiner leave-one-out rate added).
- Hand audit of 50 first actions.

**Should**, each behind a gate:
- **G1, by day 4:** PatEx `transactions` filtered with DuckDB gives a clean first action and allowance flag → move to the 3-class upgrade label.
- **G3:** N4 examiner-relative max-similarity beats its placebo on validation → add M5 and H4.
- Also: N2; mixed-effects variance decomposition; R4.

**Could**
- KenLM surprisal.
- A small LLM-as-examiner demo (about 100 claims).
- Obscurity, Hamming and structural measures.

**Won't (yet)**
- Pre-2004 grant text; the fine-tuned encoder; claim-level Tan two-stage; post-2017 data; the external peer-review check.
- These go into "next steps" in the report.

### 8.2 Roles

The detailed split, interfaces, daily procedure, agent workflow and learning protocol are in `TEAM_WORKPLAN.md`.

| Person | Owns | Deliverables |
|---|---|---|
| **P1 — Data and evaluation** | Downloads (Open Data Portal in a browser, PatEx, HUPD); population; core label (`claim_numbers` parser); splits; **leakage tests**; hand audit; evaluation harness (metrics, clustered bootstrap); R6-a TF-IDF baseline; Gate G1 | `slice.parquet`, `labels.parquet`, Phase-0 table, `eval.py` |
| **P2 — Classic measures** | Code history 1976–2012; co-occurrence network; R1, R2; R3 with Arts' preprocessing; examiner leave-one-out rates (N5) | `features_classic.parquet`, with a unit test per formula |
| **P3 — Text and retrieval** | Cluster jobs: PaECTER embeddings; date-filtered FAISS index; claim splitter; N1 + placebo; Gate G2; R5, R6-b (embedding + LR); N4 and Gate G3 | `features_text.parquet`, retrieval recall@K |

In week 2 all three share modelling and writing; each writes their own section.

### 8.3 Timeline (Fri 4 Dec → Fri 18 Dec)

| Days | Milestone |
|---|---|
| **D1–2 (Fri 4–Sat 5)** | Set up access (Open Data Portal account and key, Hugging Face, cluster). Download PTOFFACT, PatEx (`application_data`, continuity), HUPD 2004–2012 and the metadata. **Phase-0 table** per IPC subclass × year: originals, office-action coverage, claim-1 class shares, §101 share, share of US-document citations. **Fix the subclasses. Send `PLAN_email_short.md` to the supervisor.** |
| D3–5 (Sun 6–Tue 8) | Labels + audit + **Gate G1** (P1). Code history + R1/R2 (P2). Corpus, embedding jobs, claim splitter (P3). |
| D6–8 (Wed 9–Fri 11) | **Gate G2** (N1 validity). R3, R5, R6, N1 complete; N4 + **Gate G3**. Evaluation harness and leakage tests pass. **Pre-register (dated commit).** |
| D9–11 (Sat 12–Mon 14) | Ladder on validation; robustness; H1/H2/H5/H6. **Run the test set once.** Read about 10 cases by hand. |
| D12–14 (Tue 15–Thu 17) | Figures (H1 pattern plot, ladder table, recall plot, Tan table); report writing; buffer. |

### 8.4 Compute (EPFL)

**Hardware.**
- **Izar:** 2 × V100 32 GB per node (FP16, no BF16). Reportedly reserved for teaching since November 2024 `[verify]`, which suits a course project.
- **Kuma:** the research cluster (H100/L40S).

**Estimates.**
- The slice is about 26k focal applications; the neighbourhood corpus is about 0.5–1M documents.
- *Embeddings:* abstract + claim 1, ≤ 512 tokens, with a BERT-large-size model (PaECTER): ≈ 1–3 V100-hours.
- *Candidate claim passages:* a few million short texts, a few GPU-hours. Run as SLURM array jobs.
- *FAISS index:* 1M × 768 float32 ≈ 3 GB on a CPU node. Retrieve 200, drop documents dated ≥ tᵢ, keep 50.
- *Code-network measures:* CPU, minutes.
- *Storage:* HUPD 2004–2012 ≈ 35–40 GB compressed; PatEx ≈ 12 GB; Lu et al. 0.8 GB. Use scratch.

### 8.5 Using AI agents safely (1 Max + 2 Pro subscriptions)

**Delegate to agents:**
- parsers (`claim_numbers` ranges, claim splitting);
- SLURM scripts;
- feature code written to this spec;
- toy-corpus tests;
- plots.

**Rules:**
1. Every formula has a test that a human computed by hand.
2. Every feature function asserts `as_of_date`.
3. A human checks every number and citation in the report against the PDF; the `[verify]` tags list what remains.
4. The test set stays locked until the pre-registered run.

**Roles:** the Max subscription drives the pipeline build; the Pro subscriptions do review and reading.

### 8.6 Risks and fallbacks

| Risk | Fallback |
|---|---|
| G1 fails (first action cannot be rebuilt) | Stay with the core label, which already supports H1 and H2 |
| G2 fails (element coverage does not find the examiner's art) | Use whole-claim maxsim; report the result |
| G3 fails (no effect beyond the placebo) | Report a null H4 result: observer-relativity is not detectable with these proxies |
| Low corpus recall | Report it as a finding (bounded search); restrict H1 to cases whose cited reference we retrieve |
| `claim_numbers` mapping is noisy | Application-level labels |
| Jobs too slow | Abstract + claim 1 only; K = 20 |
| No predictive signal | Report the replications, recall and variance shares. "Novelty judgments are bounded by search and by the examiner" is itself an insight |

---

## 9. Verification checklist (before numbers go into the report)

- [ ] Schmitt & Denter (2024): data, measures, results. **Read first.**
- [ ] AISeer AUROCs and setup (Gao et al. 2022, tables).
- [ ] Lu et al.:
  - Table 1 base rates;
  - definitions of `cite103_eq1` / `cite103_max`;
  - how `claim_numbers` is formatted.
- [ ] PatEx:
  - event codes (Miller 2020);
  - the `aia_first_to_file` field in the 2022 release.
- [ ] Arts et al. Zenodo: do the first-appearance files carry the patent ID and date? Is their preprocessing code available?
- [ ] HUPD:
  - fields returned by the Hugging Face loader vs the metadata (the decision trap);
  - H04W originals count;
  - licence.
- [ ] PaECTER on Hugging Face (availability, licence).
- [ ] Frakes & Wasserman base rates; Farre-Mensa et al. IQR; Schuster 2023; PANORAMA numbers.
- [ ] Izar access for this course; storage quota.

---

## 10. Core references

**Read in full by us:** Foster, Shi & Evans 2021; Fleming 2001; Tan 2023; Suzgun et al. 2023.

**All other references** come from the dossiers in `notes/`, which tag each one with how it was checked. Treat their numbers as `[verify]` unless a dossier marks them [P]/[V].

- Alcácer, J., Gittelman, M., & Sampat, B. (2009). Applicant and examiner citations in U.S. patents. *Research Policy* 38(2), 415–427.
- Arts, S., Hou, J., & Gomez, J. C. (2021). Natural language processing to identify the creation and impact of new technologies in patent text. *Research Policy* 50(2), 104144. https://doi.org/10.1016/j.respol.2020.104144 — data https://doi.org/10.5281/zenodo.3515985
- Bavato, D. (2022). Nothing new under the sun: Novelty constructs and measures in social studies. *Research in the Sociology of Organizations* 77, 27–49.
- Boudreau, K. J., Guinan, E. C., Lakhani, K. R., & Riedl, C. (2016). Looking across and looking beyond the knowledge frontier. *Management Science* 62(10), 2765–2783. https://doi.org/10.1287/mnsc.2015.2285
- Cotropia, C. A., Lemley, M. A., & Sampat, B. (2013). Do applicant patent citations matter? *Research Policy* 42(4), 844–854.
- Farre-Mensa, J., Hegde, D., & Ljungqvist, A. (2020). What is a patent worth? Evidence from the U.S. patent "lottery". *Journal of Finance* 75(2), 639–682.
- Ferguson, J.-P., & Carnabuci, G. (2017). Risky recombinations: Institutional gatekeeping in the innovation process. *Organization Science* 28(1), 133–151. https://doi.org/10.1287/orsc.2016.1106
- Fleming, L. (2001). Recombinant uncertainty in technological search. *Management Science* 47(1), 117–132. https://doi.org/10.1287/mnsc.47.1.117.10671
- Fleming, L., & Sorenson, O. (2004). Science as a map in technological search. *Strategic Management Journal* 25(8–9), 909–928. `[verify]`
- Foster, J. G., Shi, F., & Evans, J. A. (2021). Surprise! Measuring novelty as expectation violation. SocArXiv. https://doi.org/10.31235/osf.io/2t46f
- Frakes, M. D., & Wasserman, M. F. (2017). Is the time allocated to review patent applications inducing examiners to grant invalid patents? *Review of Economics and Statistics* 99(3), 550–563. NBER WP 20337.
- Gao, X., et al. (2022). Towards comprehensive patent approval predictions: Beyond traditional document classification. *ACL 2022*, 349–372. https://aclanthology.org/2022.acl-long.28
- Ghosh, M., et al. (2024). PaECTER: Patent-level representation learning using citation-informed transformers. arXiv:2402.19411.
- Graham, S. J. H., Marco, A. C., & Miller, R. (2018). The USPTO Patent Examination Research Dataset. *Journal of Economics & Management Strategy* 27(3), 554–578.
- Kelly, B., Papanikolaou, D., Seru, A., & Taddy, M. (2021). Measuring technological innovation over the long run. *AER: Insights* 3(3), 303–320. https://doi.org/10.1257/aeri.20190499
- Kuhn, J., & Thompson, N. (2019). How to measure and draw causal inferences with patent scope. *International Journal of the Economics of Business* 26(1), 5–38.
- KSR Int'l Co. v. Teleflex Inc., 550 U.S. 398 (2007).
- Lee, Y.-N., Walsh, J. P., & Wang, J. (2015). Creativity in scientific teams: Unpacking novelty and impact. *Research Policy* 44(3), 684–697. https://doi.org/10.1016/j.respol.2014.10.007
- Lemley, M. A., & Sampat, B. (2012). Examiner characteristics and patent office outcomes. *Review of Economics and Statistics* 94(3), 817–827.
- Lim, H., et al. (2025). PANORAMA: A dataset and benchmarks capturing decision trails and rationales in patent examination. NeurIPS 2025 D&B. arXiv:2510.24774.
- Lu, Q., Myers, A. F., & Beliveau, S. (2017). USPTO patent prosecution research data: Unlocking office action traits. USPTO Economic WP 2017-10; SSRN 3024621.
- Marco, A. C., Sarnoff, J. D., & deGrazia, C. A. W. (2019). Patent claims and patent scope. *Research Policy* 48(9), 103790.
- Miller, R. D. (2020). Technical documentation for the 2019 PatEx release. USPTO Economic WP 2020-4.
- Righi, C., & Simcoe, T. (2019). Patent examiner specialization. *Research Policy* 48(1), 137–148.
- Schmitt, V. J., & Denter, N. M. (2024). Modeling an indicator for statutory patent novelty. *World Patent Information* 78, 102283. https://doi.org/10.1016/j.wpi.2024.102283 `[results not yet read]`
- Shi, F., & Evans, J. (2023). Surprising combinations of research contents and contexts are related to impact and emerge with scientific outsiders from distant disciplines. *Nature Communications* 14, 1641. https://doi.org/10.1038/s41467-023-36741-4
- Suzgun, M., et al. (2023). The Harvard USPTO Patent Dataset (HUPD). NeurIPS D&B; arXiv:2207.04043.
- Tan, D. (2023). The road not taken: Technological uncertainty and the evaluation of innovations. *Organization Science* 34(1), 156–175. https://doi.org/10.1287/orsc.2021.1567
- Uzzi, B., Mukherjee, S., Stringer, M., & Jones, B. (2013). Atypical combinations and scientific impact. *Science* 342(6157), 468–472. https://doi.org/10.1126/science.1240474
- Verhoeven, D., Bakker, J., & Veugelers, R. (2016). Measuring technological novelty with patent-based indicators. *Research Policy* 45(3), 707–723. https://doi.org/10.1016/j.respol.2015.11.010

---

## Appendix A — Slice sizes

Source: HUPD metadata (`hupd_metadata_2022-02-22.feather`), main IPC subclass, filing years 2011–2012. We tabulated these counts during planning; they are recorded in `notes/01` (Appendix A).

| IPC | Total | ACC (orig.) | REJ (orig.) | CONT-ACC | CONT-REJ | PEND* | Main Technology Centers |
|---|---|---|---|---|---|---|---|
| G06F | 79,458 | 36,812 | 19,052 | 14,687 | 3,902 | 5,005 | 2100/2400/2600 |
| H01L | 38,813 | 17,889 | 7,804 | 8,528 | 2,110 | 2,482 | 2800 (.83) |
| A61K | 30,229 | 8,807 | 8,547 | 6,409 | 5,077 | 1,389 | 1600 (.97) |
| H04W | 21,909 | — | — | — | — | — | 2400/2600 |
| H04N | 20,368 | 9,406 | 5,216 | 3,436 | 1,057 | 1,253 | — |
| G06Q | 17,813 | 2,791 | 8,522 | 3,198 | 2,727 | 575 | 3600 (.92) |
| A61B | 17,330 | 6,329 | 4,116 | 4,282 | 1,564 | 1,039 | 3700 (.87) |
| H04L | 13,645 | 6,842 | 2,019 | 3,185 | 616 | 983 | 2400 (.76) |

\*PEND counts pending applications in the metadata `decision` field, including continuation-pending ones. Most were in fact granted, so use `decision_as_of_2020`. The H04W breakdown is not tabulated yet; this is a Phase-0 task.
