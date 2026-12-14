# Data and threats to validity

*Draft by P1. Numbers: `reports/*.csv` (train + validation only; the test split is locked). Decisions: `DECISIONS.md`.*

## Sources

| Source | Role | Status |
|---|---|---|
| HUPD (Suzgun et al. 2023), metadata + 2011–2012 archives | Population, application text as **published** (claims, abstract), examiner, IPC, entity size | Loaded; all 26,934 applications found in the archives |
| USPTO Office Action Research Dataset (Lu et al. 2017) | Labels: grounds of rejection per claim at the first non-final rejection (CTNF); cited documents | Loaded with DuckDB |
| PatEx (USPTO OCE, Public PAIR), BigQuery copy `patents-public-data.uspto_oce_pair`, tables updated 2017-10-12 | Population checks, priority families, PCT national stage, foreign priority; Gate G1 (first action on the merits) | Loaded for our population (`data/raw/patex/SOURCE.md`). `transactions` effectively end in early March 2016. The 2022 release needs a USPTO account we cannot create |

## Population and slice

Utility applications filed 2011-01-01 to 2012-12-31, main IPC subclass A61B or H04W, original filings, pre-AIA. HUPD filters give 26,934 applications; PatEx `continuity_parents` removes 5 CIPs that HUPD's `continuation` flag missed: **26,929** (`population_yield.csv`). PatEx confirms pre-AIA and regular filing for all of them (9 are absent from PatEx and kept). 31.4% are national-stage PCT entries (`pct_371`).

**Split:** temporal, grouped by family.

| Split | Filing dates | Applications | Usable labels |
|---|---|---|---|
| train | before 2012-04-01 | 15,962 | 12,904 |
| validation | 2012-04-01 to 2012-06-30 | 3,296 | 2,752 |
| test | from 2012-07-01 | 7,552 | 6,314 (locked) |

- A family that spans splits goes to the split of its earliest member. Later members are dropped (119 applications).
- Families join PatEx continuity parents (mostly a shared provisional), PatEx foreign priorities, identical abstracts and near-duplicate abstracts (TF-IDF cosine ≥ 0.9): 567 multi-member families, 1,631 applications (text links alone found 238 and 606).

**Subclass choice.** Phase-0 criteria are computed on filings before 2012-07-01 only (`phase0_criteria.csv`).

- A61B and H04W pass size, label balance (§102 share among art rejections: 66.9% and 49.3%) and US-citation share (97%).
- They pass the §101 criterion only at claim-1 level: 6.0% and 3.0%. At the level of the office action the §101 share is 12.5% and 17.2%. Lu et al. code statutory double patenting under action type 101, which inflates this figure.
- H01L and A61K pass every criterion. Keeping A61B + H04W is a team decision (**PROPOSED** in `DECISIONS.md`).

## Labels

The unit is claim 1 of the application at the earliest CTNF. Claim 1 must be the text we see: it is excluded when cancelled in the publication, cancelled at the first CTNF, or not found by the claims parser.

- **Core label `y_core`:**
  - `102` if claim 1 carries a §102 rejection;
  - `103only` if it carries §103 and no §102;
  - `noart` otherwise.
- **Modelling target:** `102` vs `103only`; `noart` is not modelled in the core task.
- **Also shipped:** `y102`, `y103`, `y103_multi` (strict and lenient), application-level flags, and `granted` (PENDING → missing).
- **G1 label `y_faom3`** (PatEx `transactions`): claim 1 at the first action on the merits, the first of a non-final rejection, a notice of allowance or an Ex parte Quayle action. Values: `102`, `103only` (from Lu, when Lu's first-CTNF mail date equals the mailing event) or `none` (allowance, Quayle, or a CTNF without art on claim 1). Missing when a restriction precedes an allowance, claim 1 was not examined, or the dates disagree. Usable for 94.8% of train + val: §102 48.4%, §103 only 36.5%, none 9.9% (`g1_summary.csv`). The binary target `faom_art` (prior-art rejection vs none) also drops every application with a restriction before the first action (A61B 30%, H04W 6% of labels), so that the selection does not depend on the outcome; its fixed effects use the application-level art unit and the first-action date, never Lu's first CTNF, which allowances do not have.

| Exclusion step (`label_yield.csv`) | Applications left |
|---|---|
| Slice | 26,810 |
| With a CTNF in Lu et al. | 23,775 |
| Not two CTNFs on the earliest date | 23,717 |
| No final rejection before the first CTNF | 23,643 |
| First CTNF not before filing | 23,643 |
| Claim 1 not cancelled in the publication | 22,225 |
| Claim 1 not cancelled at the first CTNF | 22,003 |
| Claim 1 text found in the publication | **21,970** |
| Core contrast, §102 or §103 only (train + val only) | 14,229 (train 11,696, val 2,533) |

**Class shares.**

| | §102 | §103 only | no prior-art rejection |
|---|---|---|---|
| train | 52.0% | 38.7% | 9.4% |
| validation | 50.4% | 41.6% | 8.0% |
| A61B (train + val) | 60.0% | 29.4% | 10.6% |
| H04W (train + val) | 45.3% | 46.8% | 8.0% |

## Threats to validity (PLAN §3.5): what we did and what we measured

| # | Threat | Mitigation in the pipeline | Measured |
|---|---|---|---|
| 1 | No negatives in Lu et al. | Core label conditions on a CTNF; the yield is reported by step. **Gate G1:** PatEx `transactions` rebuild the first action on the merits, allowances included (`y_faom3`) | 88.7% of the slice has a CTNF in Lu et al. First action found for 99.8% of train + val; 5.8% are allowances and 0.4% Quayle actions, absent from Lu |
| 2 | Extraction noise | Flag `oa_flag_any` (header missing, form-paragraph missing or mismatch, closing missing); robustness run without flagged OAs; 50-case audit (`reports/audit.csv`, `src/data/audit.py` computes agreement and κ) | 13.2% of labelled train + val OAs flagged (Lu flags + OA-level §102/§103 with no claim row). Audit of 50 training first actions, **read by AI (Claude), not by hand**: the label as defined agrees 50/50 (κ 1.00); against what happened to the claim-1 text it agrees 47/49 (95.9%, κ 0.93). The 2 misses are `noart` rows whose claim-1 text was rejected under another claim number (1 more row, claim 1 withdrawn, is left out). This is threat 9 (claim 1 not examined), already handled; the core contrast drops `noart`. `y103_multi` agrees 14/15 (the miss: Lu counts 1 reference where the letter combines a journal article and a US publication). No human check of the readings is recorded |
| 3 | §103 dominates | Claim-1 contrast §102 vs §103-only; AUPRC against base rate | Base rate of §102 in the core task: 54.8% (val) |
| 4 | Truncation | 2011–12 filings, first-action target | — |
| 5 | Publication selection | Scope: published applications only | — |
| 6 | Continuations and families | Originals only (PatEx removes 5 CIPs); family-grouped split on PatEx priority links + text duplicates; `pytest` checks that no family crosses splits | 567 multi-member families; 119 later members dropped |
| 7 | Text version | Publication text only (HUPD); granted text, precomputed measures and forward citations are never used | Claim 1 is cancelled in the publication for 6.1% of the slice (1,421 applications at that exclusion step): excluded, because the office action's "claim 1" is not the text we see |
| 8 | Citation leakage | Cited documents and OA rows live in `data/eval_only/` (train + val) and `data/locked/` (test); leakage tests reject any `eval_only` file holding a test-split application (examiner history included), any feature file with an `eval_only` column, an outcome column or a key outside the slice, and examiner features without a date-provenance column | Tests green on the real files |
| 9 | Restriction requirements | `c1_listed` shipped; for H2, `noart` with claim 1 not named in any rejection is treated as missing; G1 flags written and telephonic restrictions on or before the first action, and `faom_art` drops those applications | 56.2% of `noart` claim 1s are named in no rejection row other than "cancelled"; `y102_h2` / `y103_h2` set them to missing |
| 10 | Legal shocks | Pre-AIA filter; first-CTNF year fixed effect; G06F/G06Q avoided (§101 share at the OA level: 34% / 61%) | — |
| 11 | Examiner effects | Art unit and half-year of the first CTNF as fixed effects in every rung; examiner-clustered bootstrap; variance decomposition (`reports/variance_shares_trainval.csv`) | 1,702 examiners in train + val; 296 with ≥ 20 applications cover 57.5% of labels; 348 art units |
| 12 | Workload | Examiner experience: P2 (H7) | — |
| 13 | Classification | Raw HUPD IPC codes are unpadded (`A61B50245`): the group/subgroup split is ambiguous without a scheme table | Caveat passed to P2 |
| 14 | Corpus recall | Neighbourhood built from **training** examiner citations only | Only 62.9% of examiner-cited documents match a HUPD 2004+ document with an IPC: an **upper bound** on corpus recall before date filtering |
| 15 | Drift | Temporal split; results per subclass in the robustness table | §102 share 52.0% (train) vs 50.5% (val); random-split vs temporal-split AUROC in the robustness table |

## Open items for the team

- Gate G1 = NO-GO (decided 2026-12-08): the checks passed (first action matched to Lu's date for 99.7%), but the project keeps §102 vs §103 as its only first-action target. `y_faom3` stays in the labels for exploration.
- The audit was read by AI. A human check of a sample is still open (PDFs from the USPTO Open Data Portal).
- Subclass decision: confirm A61B + H04W, given the office-action-level §101 share, or switch to H01L/A61K.
