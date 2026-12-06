# Data and threats to validity

*Draft by P1. Numbers: `reports/*.csv` (train + validation only; the test split is locked). Decisions: `DECISIONS.md`.*

## Sources

| Source | Role | Status |
|---|---|---|
| HUPD (Suzgun et al. 2023), metadata + 2011–2012 archives | Population, application text as **published** (claims, abstract), examiner, IPC, entity size | Loaded; all 26,934 applications found in the archives |
| USPTO Office Action Research Dataset (Lu et al. 2017) | Labels: grounds of rejection per claim at the first non-final rejection (CTNF); cited documents | Loaded with DuckDB |
| PatEx 2022 (`continuity_parents`, `foreign_priority`, `transactions`) | Priority families, PCT national stage, foreign priority; Gate G1 (first action on the merits) | **Pending.** Code and tests ready; `scripts/build_p1.py` picks the files up from `data/raw/patex/` |

## Population and slice

Utility applications filed 2011-01-01 to 2012-12-31, main IPC subclass A61B or H04W, original filings (`continuation` = 0), pre-AIA: **26,934** applications (`population_yield.csv`).

**Split:** temporal, grouped by family.

| Split | Filing dates | Applications | Usable labels |
|---|---|---|---|
| train | before 2012-04-01 | 15,965 | 12,907 |
| validation | 2012-04-01 to 2012-06-30 | 3,320 | 2,771 |
| test | from 2012-07-01 | 7,630 | 6,376 (locked) |

- A family that spans splits goes to the split of its earliest member. Later members are dropped (19 applications).
- Until PatEx arrives, families are approximated by identical normalised abstracts plus near-duplicate abstracts (TF-IDF cosine ≥ 0.9): 238 multi-member families, 606 applications.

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

| Exclusion step (`label_yield.csv`) | Applications left |
|---|---|
| Slice | 26,915 |
| With a CTNF in Lu et al. | 23,866 |
| Not two CTNFs on the earliest date | 23,804 |
| No final rejection before the first CTNF | 23,730 |
| First CTNF not before filing | 23,730 |
| Claim 1 not cancelled in the publication | 22,309 |
| Claim 1 not cancelled at the first CTNF | 22,087 |
| Claim 1 text found in the publication | **22,054** |
| Core contrast, §102 or §103 only (train + val only) | 14,250 (train 11,699, val 2,551) |

**Class shares.**

| | §102 | §103 only | no prior-art rejection |
|---|---|---|---|
| train | 52.0% | 38.7% | 9.4% |
| validation | 50.5% | 41.6% | 7.9% |
| A61B (train + val) | 60.0% | 29.5% | 10.6% |
| H04W (train + val) | 45.3% | 46.7% | 8.0% |

## Threats to validity (PLAN §3.5): what we did and what we measured

| # | Threat | Mitigation in the pipeline | Measured |
|---|---|---|---|
| 1 | No negatives in Lu et al. | Core label conditions on a CTNF; the yield is reported by step | 88.7% of the slice has a CTNF in Lu et al. |
| 2 | Extraction noise | Flag `oa_flag_any` (header missing, form-paragraph missing or mismatch, closing missing); robustness run without flagged OAs; 50-case hand audit (`reports/audit.csv`, `src/data/audit.py` computes agreement and κ) | 13.2% of labelled train + val OAs flagged (Lu flags + OA-level §102/§103 with no claim row). **Audit not yet filled** |
| 3 | §103 dominates | Claim-1 contrast §102 vs §103-only; AUPRC against base rate | Base rate of §102 in the core task: 54.8% (val) |
| 4 | Truncation | 2011–12 filings, first-action target | — |
| 5 | Publication selection | Scope: published applications only | — |
| 6 | Continuations and families | Originals only; family-grouped split; test `pytest` checks that no family crosses splits | PatEx families pending; text-duplicate fallback in use |
| 7 | Text version | Publication text only (HUPD); granted text, precomputed measures and forward citations are never used | Claim 1 is cancelled in the publication for 6.1% of the slice (1,421 applications at that exclusion step): excluded, because the office action's "claim 1" is not the text we see |
| 8 | Citation leakage | Cited documents and OA rows live in `data/eval_only/` (train + val) and `data/locked/` (test); leakage tests reject any `eval_only` file holding a test-split application (examiner history included), any feature file with an `eval_only` column, an outcome column or a key outside the slice, and examiner features without a date-provenance column | Tests green on the real files |
| 9 | Restriction requirements | `c1_listed` shipped; for H2, `noart` with claim 1 not named in any rejection is treated as missing | 56.2% of `noart` claim 1s are named in no rejection row other than "cancelled"; `y102_h2` / `y103_h2` set them to missing |
| 10 | Legal shocks | Pre-AIA filter; first-CTNF year fixed effect; G06F/G06Q avoided (§101 share at the OA level: 34% / 61%) | — |
| 11 | Examiner effects | Art unit of the first CTNF × half-year fixed effects in every rung; examiner-clustered bootstrap; variance decomposition (`reports/variance_shares_trainval.csv`) | 1,704 examiners in train + val; 296 with ≥ 20 applications cover 57.5% of labels; 348 art units |
| 12 | Workload | Examiner experience: P2 (H7) | — |
| 13 | Classification | Raw HUPD IPC codes are unpadded (`A61B50245`): the group/subgroup split is ambiguous without a scheme table | Caveat passed to P2 |
| 14 | Corpus recall | Neighbourhood built from **training** examiner citations only | Only 62.9% of examiner-cited documents match a HUPD 2004+ document with an IPC: an **upper bound** on corpus recall before date filtering |
| 15 | Drift | Temporal split; results per subclass in the robustness table | §102 share 52.0% (train) vs 50.5% (val); random-split vs temporal-split AUROC in the robustness table |

## Open items for the team

- PatEx is still missing. When it arrives, rerun `build_p1.py` (families, `pct_371`, `foreign_priority`) and `run_g1.py` (Gate G1).
- The hand audit has to be filled by a person in Patent Center.
- Subclass decision: confirm A61B + H04W, given the office-action-level §101 share, or switch to H01L/A61K.
