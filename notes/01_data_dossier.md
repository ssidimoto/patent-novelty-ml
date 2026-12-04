# 01 — Data dossier: predicting §102/§103 rejections from patent text

Compiled 2026-12-03/04. This is planning material, not implementation. It covers the data side only.

**Evidence tags** (same as notes 03 and 04)
- **[V]** I read it in the primary document.
- **[abs]** From an abstract or landing page only.
- **[unv]** From a secondary source or search snippet. Check before citing.
- **[chk]** I checked it myself on 2026-12-03/04, with HTTP requests or by tabulating the HUPD metadata.

---

## 0. Key takeaways
- **No labelled negatives.** The Office Action (OA) dataset holds only rejection documents (CTNF/CTFR). "No OA row" is ambiguous, so build the denominator from PatEx.
- **§103 is close to the default label.** It appears in 77% of non-final rejections (§102: 47%). Better targets: (a) prior-art rejection vs. first-action allowance, (b) §102 given a rejection, (c) claim-level labels.
- **Extraction accuracy is unknown.** Lu et al. report 84% template coverage and 95% agreement between their two methods, but no precision or recall.
- **2011–12 filings are pre-AIA** (99.98%), and KSR predates them. Alice (June 2014) hits their first actions.
- **About 25% are continuations.** Split by family.
- **Restrict by IPC, not CPC.** HUPD's CPC field is empty for 88% of 2011–12 filings.
- **The old download and API sites are gone.** bulkdata.uspto.gov does not resolve and developer.uspto.gov redirects. Post-2017 OA data now lives on the Open Data Portal (ODP) and needs an API key.

---

## 1. USPTO Office Action Research Dataset (Lu, Myers & Beliveau 2017)

### Coverage [V: working paper, schema and variable tables]
- **Size:** 4,384,532 OAs (2,961,350 CTNF; 1,423,182 CTFR) for 2,188,039 applications.
- **Population:** application series 12–15 (filed about 2008–2017), mailed 2008 to mid-July 2017. Utility applications, plus a few plant and reissue. Design applications are excluded. Only published or publicly available applications are kept.
- **Document codes:** only CTNF (non-final rejection) and CTFR (final rejection). Lu's footnote 18 says "CTNR", which is a typo.
- **What is not in it:**
  - first-action allowances
  - Ex parte Quayle actions
  - Notices of Allowability
  - Advisory Actions
  - restriction-only actions (my inference: they are IFW code CTRS)
- **Status:** no longer updated.

### Tables and fields [V]
- **`office_actions`** (23 variables; key `ifw_number`):
  - `app_id`, `document_cd`, `mail_dt`, `art_unit`, `uspc_class`/`uspc_subclass` (no CPC)
  - rejection flags: `rejection_101`/`102`/`103`/`112`/`dp`; also `objection`, `allowed_claims`
  - citation counts: `cite102_gt1`, `cite103_eq1`, `cite103_gt3`, `cite103_max`
  - quality flags: `header_missing`, `fp_missing`, `rejection_fp_mismatch`, `closing_missing`
  - `signature_type`
- **`rejections`** (10,133,179 rows; document × action type/subtype): `action_type`, `action_subtype` (e.g., 102 with a/b/e), `claim_numbers` (gives claim-level labels), `alice_in`/`bilski_in`/`mayo_in`/`myriad_in`.
- **`citations`** (58,862,278 rows):
  - `citation_pat_pgpub_id`, `parsed`
  - `form892` (examiner-listed), `form1449` (applicant IDS)
  - `citation_in_oa`, linked to `ifw_number` and the specific rejection; about 21% of rows are cited in an OA
  - Mostly US documents. Non-patent literature (NPL) and foreign references are largely missing, so NPL-only §102/§103 rejections have no recorded prior art.

### How it was built [V]
- **Text source:** internal text versions of OAs from the Office Action Correspondence Subsystem (OACS). Lu describes no OCR step.
- **Step 1, segmentation:** each OA is split into heading, form paragraph and action sentence.
- **Step 2, template matching:**
  - The pre-labelled set has 76 headings and 37 form paragraphs.
  - Headings: Jaro-Winkler plus a modified Jaccard index, threshold 0.85.
  - Form paragraphs: first 600 characters, Jaro-Winkler plus cosine, threshold 0.80.
  - This step classifies about 84% of OAs.
- **Step 3, parsing the remaining OAs:** Stanford CoreNLP constituency parses, NER on author names, and entity resolution.
- **Validation:** the two methods agree on action type in 95% of cases; mismatches are flagged in `rejection_fp_mismatch`. No gold-standard precision or recall is reported.

### Base rates [V: Lu Table 1]

Shares of rejection documents, not first-action rates:

| Action | CTNF | CTFR |
|---|---|---|
| §103 | 76.9% | 84.0% |
| §102 | 46.8% | 31.8% |
| §112 | 37.8% | 28.8% |
| §101 | 12.7% | 7.3% |
| Double patenting | 12.0% | 8.1% |
| Allowable claim | 6.6% | 8.3% |

- **Subtypes (Table 2):** §102(b) is 65.2% of §102 rows, (a) 17.8%, (e) 15.8%. 103(a) is 86.2% of §103 rows and "blank" 13.8%. My unverified hypothesis: post-AIA §103 has no lettered paragraph, so it lands in "blank".
- **CTNF is not the first action:** RCEs produce new CTNFs. Take the earliest action, ideally from PatEx `transactions`.
- **First-action allowance:** 11.4% for 1996–2005 progenitor filings, ranging from 5.8% (Drugs & Medical) to 15.1% (Electrical) (Carley et al.) [V]. Outside the window; no 2011–12 figure found.
- **Rates by Technology Center (TC):** not published in Lu. One secondary source gives §102 in 42% of first final rejections in 2005–14, and about 49% in TC 2800/3700 [unv].

### Caveats the authors document [V]
- **Coverage:** more than 80% of published applications per cohort have at least one OA; more than 90% if first-action allowances are excluded. The 2010 cohort is the exception at 64% (72%), from processing failures concentrated in Q4 2010.
- **Volume:** about 250–300k published applications with OA data per filing year.
- **Timing:** median lag from filing to the 1st/2nd/3rd/4th OA is 1.7/2.2/2.8/3.3 years.
- **OAs per application:** 48% have one, 28% two, 11% three, 13% four or more.
- **Date errors:** fewer than 200 OAs are mailed before the filing date.
- **Missing context:** no filing date, amendments or status; these come from PatEx.
- **Incomplete IDS data:** `form1449` is incomplete for applications still pending in 2017.
- **`cite103_max`** overcounts when NPL or chemical codes are cited.
- **§101 subtypes** are "not authoritative".
- **AIA relabelling:** pre-AIA §102(a)/(b) correspond to AIA 102(a)(1). How AIA rejections are coded in `action_subtype` is unclear.

### Access
- **ODP bulk product PTOFFACT:** CSVs of 79.5 MB (`office_actions`), 99.3 MB (`rejections`) and 623 MB (`citations`) [V]. Downloads go through browser-signed URLs behind a WAF; plain `curl` returns an HTML shell [chk].
- **BigQuery:** `patents-public-data.uspto_oce_office_actions.office_actions` [unv: blog query].

---

## 2. Linkage data

### PatEx (Patent Examination Research Dataset) [V: USPTO page; 2019 technical documentation]
- **Release:** 2022 release, built from PEDS (sourced from Public PAIR) in June 2023. More than 13M applications plus more than 1M PCT. CSV is 12.1 GB on ODP (product "ecopair").
- **Files:**
  - `application_data`
  - `transactions` + `event_codes` (2019 release: 409.9M rows; events include CTNF, CTFR, CTRS, allowance)
  - `continuity_parents`/`continuity_children`
  - `foreign_priority`, inventors and applicants, PTA, `cms_documents`
- **`application_data` fields:**
  - `filing_date`, `examiner_full_name`, `examiner_art_unit`
  - `uspc_class`/`subclass`, `appl_status_desc`/`appl_status_date`
  - `earliest_pgpub_number`/`date`, `patent_number`/`patent_issue_date`
  - `small_entity_indicator`, `aia_first_to_file`
- **Examiner caveats:**
  - Since 2019 there is no numeric examiner ID.
  - The examiner is the one of record at download or disposal, not necessarily the first-action examiner.
  - The art unit is the one at the last OA.
- **Continuity types:** shares of parent-link rows, not of applications: provisional benefit 36.4%, CON about 27%, national stage about 16%, CIP+DIV about 20%.

### HUPD (Suzgun et al. 2023) [V: paper, HF card, loader; metadata [chk]]
- **Scope:** 4,518,263 utility applications filed 2004–2018. 2018 is truncated (31,966 rows [chk]). About 125 GB of text; the metadata `.feather` is 988 MB. Available on HuggingFace.
- **Text source:** the pre-grant publication XML. The authors call it "original" text, but 37 CFR 1.215(a) lets claim amendments filed early enough (before publication preparation, about 4 months ahead) enter the publication [V, Cornell LII]. Note 03 calls this text "as filed"; the more precise term is "as published".
- **Fields:** 34 in total. The loader exposes 14: claims/abstract/description/background/summary, main CPC/IPC, dates, `examiner_id`. The metadata also carries `examiner_full_name`, `examiner_art_unit`, `aia_first_to_file`, `continuation` and `decision_as_of_2020` [chk].
- **Labels:** ACCEPTED/REJECTED/PENDING, each with a CONT- variant. REJECTED means any rejection followed by abandonment; the ground (§101/§102/§103/§112) is not recorded.
- **Label problem [chk]:**
  - 28,720 of the 2011–12 rows are PENDING in metadata `decision`.
  - 99.2% of them have a patent number (85% "Patented Case"), and `decision_as_of_2020` labels 28,501 of them ACCEPTED.
  - Use `decision_as_of_2020` or derive labels from `appl_status_desc`.
  - I did not compare these with the JSON `decision` field that the HF loader returns.
- **Lengths:** claims average 1,272 tokens.
- **Baselines (acceptance):** filings 2011–16, balanced test sets, random 85/15 split. Best accuracy is at most 64%, and Naive Bayes is about as good as BERT. No AUC reported.
- **Licence:** the card is inconsistent (CC BY-SA 4.0 tag vs. BY-NC-SA 4.0 text).

### PatentsView
- **Status:** moved to ODP on 20 Mar 2026. The PatentSearch API and search are paused [V, USPTO notice].
- **Pre-grant text tables:** `pg_claims_{year}`, `pg_brf_sum_text_{year}`, `pg_detail_desc_text_{year}`, 2001 onwards [unv].
- **Use it for:** current CPC codes.

### Patent Claims Research Dataset (Marco, Sarnoff & deGrazia 2019) [V]
- **Coverage:** grants 1976–2014 and pre-grant publications 2001–2014, so it covers the 2011–12 publications.
- **Contents:** parsed claims with dependency structure, plus claim- and document-level scope statistics. The pgpub claims file is 3.79 GB.
- **Caveat:** OA `claim_numbers` refer to the claims pending at the time of each OA, which may differ from the published claims after amendments.

### Arts, Hou & Gomez 2021 (Zenodo 3515985) [V: data description PDF]
- **Granted patents only:** utility patents granted Mar 1969–May 2018 (n = 6,252,916), using title, abstract and granted claims.
- **Measures:** for patents filed 1980–Feb 2018 (n = 5,645,845): `new_word`/`bigram`/`trigram`/`word_comb`, each with a `_reuse` variant, plus `backward_cosine`/`forward_cosine`. Also files of keywords and the 100/1000 most similar patents.
- **Size and licence:** 65.6 GB, CC BY-NC.
- **Implications:**
  - Nothing for abandoned applications.
  - Computed on post-examination text.
  - `_reuse` and `forward_cosine` use future information.
  - Recompute on application text, using prior art available at the filing date, with their GitHub code.

### Other sources
- **Higham et al. (EPFL CDM WP 31, 2026):** about 850k OA citations, 265k of them scientific and linked to OpenAlex. Built from the Enriched Citation API (BigQuery `patents-public-data.uspto_office_actions_citations.enriched_citations`, OAs mailed since Oct 2017) [V]. It fills Lu's NPL gap.
- **PANORAMA (2025):** 8,143 full examination records with claim-level rationales [abs].

---

## 3. OA data after mid-2017 (status Dec 2026)
- **Old portals are gone.** developer.uspto.gov returns 301 to data.uspto.gov/home, and bulkdata.uspto.gov no longer resolves [chk]. pyUSPTO says the old API was decommissioned on 5 Jun 2026 [unv].
- **Legacy shutdowns:** PEDS retired (planned 14 Mar 2025; ODP launched 12 Feb 2025). Legacy OA API notices gave dates from Jan to Apr 2026 [unv].
- **ODP endpoints** (paths from the pyUSPTO source [unv]; free key at data.uspto.gov/apikey):
  - `api/v1/patent/oa/oa_rejections/v2`
  - `oa_actions/v1` (full text)
  - `oa_citations/v2`
  - `enriched_cited_reference_metadata/v3`
  - Rate limits: unverified.
- **Start of coverage conflicts across sources:**
  - Oct 2017 (developer.uspto.gov text)
  - Jun 2018 (data.gov)
  - "12-series applications onward" (pyUSPTO)
  - OAs mailed between mid-2017 and that start date may be in neither source.
- **Field compatibility** [unv, via the client model]:
  - Rejections v2 mirror Lu's tables: `hasRej101/102/103/112/DP`, `cite103*`, the quality flags, the case-law indicators, `allowedClaimIndicator`, `claimNumberArrayDocument`, `legacyDocumentCodeIdentifier`, art unit and USPC.
  - The client model has no `cite102GT1`.
  - Citations v2 carries examiner-cited, applicant-cited and OA-cited indicators.

---

## 4. Threats to validity (for a 2011–12, few-subclass slice)
1. **Extraction error.** No gold standard exists, and 5% of OAs show method disagreement. Report results with and without OAs flagged by the quality fields, and hand-audit a sample [V Lu].
2. **Missing negatives and coverage gaps.** First-action allowances are absent, and the 2010 cohort is only 64% covered. Take the population from PatEx and the first-action outcome from `transactions` [V Lu].
3. **Truncation and censoring.**
   - Right: the data stop in July 2017. First actions for 2011–12 filings are mostly covered, but late actions after RCEs are cut off.
   - Left: none for 2011–12 originals. Their pre-2008 parents have no OA history.
   - Final outcomes depend on the PatEx or HUPD snapshot used.
4. **Selection on publication.** Every source requires publication. About 7% of applicants opted out of pre-grant publication (Graham & Hegde 2015) [unv].
5. **Families and leakage.**
   - 25.1% of 2011–12 HUPD filings are continuations [chk].
   - Families share specifications, and double-patenting rejections (10.7% of OAs) mark such pairs.
   - Use family-grouped, temporal splits. HUPD's random split is not a template.
6. **Which claims a label refers to.** OA labels apply to the claims pending at that OA, while the input is the published text. Use the earliest CTNF. CTFR rates differ (§102: 31.8% vs. 46.8%) [V].
7. **Claim-level vs. application-level labels.** "Any §102" scales with the number of claims. Control for claim count, or use `claim_numbers`.
8. **Restriction requirements.** After a restriction (CTRS), the first CTNF examines only the elected claims. Flag CTRS before the first action, from PatEx.
9. **AIA.** First-inventor-to-file applies to claims with an effective filing date on or after 16 Mar 2013 (MPEP 2159) [V]. The 2011–12 originals are pre-AIA (`aia_first_to_file` "false" for 99.98% [chk]). Continuations filed after March 2013 can become AIA, and §102 subtypes change meaning across regimes.
10. **KSR (2007).** The §103 standard is constant within the window. It only bites if you compare with pre-2008 data.
11. **Alice (19 Jun 2014).**
    - In 33 Alice-affected areas, the probability of a §101 rejection at first OA rose 31%. It then fell 25% after the 2019 guidance on patent subject-matter eligibility (2019 PEG).
    - §102/§103/§112 rates at first action showed no significant change [V OCE 2020, fn 10].
    - 2012 G06Q and G06F filings straddle the decision. Add mail-date controls; `alice_in` is available.
    - The G06Q ratio of rejected to accepted (about 3 to 1 [chk]) is consistent with §101/Alice; HUPD labels carry no rejection ground.
12. **Examiner heterogeneity.**
    - Experienced examiners cite less prior art and grant more often (Lemley & Sampat 2012) [abs].
    - Noise across examiners in §102 decisions falls with experience, while §103 noise rises (Schuster 2023) [abs].
    - Assignment within art units is not random (Righi & Simcoe 2019) [abs]. Automated routing since Oct 2020 matters only for API-era data (Pairolero et al. 2026) [abs].
    - Use art unit × year fixed effects and examiner-leniency comparators.
13. **Workload and the count system.**
    - The count system was revised to give more credit to the first action and less to post-RCE actions [V USPTO page; FY2010, exact date unv].
    - Halving examination time (GS-7 to GS-14) raises grants 9–19 pp and lowers obviousness rejections (Frakes & Wasserman 2017) [V NBER WP].
14. **Citation leakage.**
    - Examiners added 63% of front-page citations, and 40% of 2001–03 patents had only examiner citations (Alcácer et al. 2009) [abs].
    - A reference cited by both applicant and examiner is marked examiner-cited [V Lu].
    - Never use post-filing citations (`form892`, `citation_in_oa`, front page) as features.
15. **Input text version.** Publication text vs. as-filed text vs. amended text. Granted text (Arts et al.; PatentsView grant claims) must not be the input.
16. **Base rate and heterogeneity across fields.** Report AUROC/AUPRC and calibration against a baseline using only class, art unit and year. First-action allowance ranged from 5.8% to 15.1% across fields (1996–2005) [V]. TC-level §102/§103 rates for 2011–12 are unverified.
17. **Drift across classes.** HUPD models transfer poorly across IPC subclasses and decay over time [V]. Evaluate within subclass, on a temporal hold-out.

---

## 5. Practical
- **Slice sizes:** see Appendix A. 2011–12 has 660,974 published applications. 3–4 mid-sized IPC subclasses give about 40–90k; about 30–65k remain after dropping continuations.
- **Izar** [V EPFL page]:
  - 70 nodes with 2× V100 PCIe 32 GB each, and 2 nodes with 4× V100 SXM2 32 GB each
  - per node: 2× Xeon Gold 2.1 GHz (40 cores), 192/384/768 GB RAM
  - The page's "136 GPUs" contradicts the per-node figures (148).
  - Education-only since 1 Nov 2024 [unv].
- **Kuma** [V]: 84 nodes with 4× H100 94 GB, 20 nodes with 8× L40S 48 GB, 384 GB RAM.
- **Context length:** claims average about 1.3k tokens, so 512-token encoders need chunking.

## 6. Settle in week 1
- §102/§103 rates at first action by TC and subclass for 2011–12.
- How AIA and "blank" subtypes are coded.
- ODP rate limits and the start date of v2 coverage.
- Whether Lu coverage of the 2011–12 cohort matches PatEx.

---

## References
- Alcácer, J., Gittelman, M., & Sampat, B. (2009). Applicant and examiner citations in U.S. patents: An overview and analysis. *Research Policy*. https://consensus.app/papers/details/w:1b8471c2-4906-49c3-9a5d-24240e11502a/
- Arts, S., Hou, J., & Gomez, J. C. (2021). Natural language processing to identify the creation and impact of new technologies in patent text: Code, data, and new measures. *Research Policy*, 104144. https://doi.org/10.1016/j.respol.2020.104144 ; data https://zenodo.org/record/3515985
- Carley, M., Hegde, D., & Marco, A. (2015). What is the probability of receiving a U.S. patent? *Yale Journal of Law & Technology*, 17. https://openyls.law.yale.edu/server/api/core/bitstreams/30916135-4c4f-4928-b272-b89c9f81f63e/content
- Frakes, M. D., & Wasserman, M. F. (2017). Is the time allocated to review patent applications inducing examiners to grant invalid patents? *Review of Economics and Statistics*. WP: https://www.nber.org/papers/w20337
- Graham, S. J. H., & Hegde, D. (2015). Disclosing patents' secrets. *Science*. https://doi.org/10.1126/science.1262080
- Graham, S. J. H., Marco, A. C., & Miller, R. (2015). The USPTO Patent Examination Research Dataset: A window on the process of patent examination. SSRN 2702637. https://www.uspto.gov/ip-policy/economic-research/research-datasets/patent-examination-research-dataset-public-pair
- Higham, K., Kotula, H., Scharfmann, E., Gong, S., & de Rassenfosse, G. (2026). A dataset of scientific citations in U.S. patent Office Actions. EPFL IIPP WP 31. https://cdm-repec.epfl.ch/iip-wpaper/WP31.pdf
- Lemley, M. A., & Sampat, B. (2012). Examiner characteristics and patent office outcomes. *Review of Economics and Statistics*. https://consensus.app/papers/details/w:c91d03e7-6709-446a-af1f-42c75c84a8cc/
- Lim, H., et al. (2025). PANORAMA: A dataset and benchmarks capturing decision trails and rationales in patent examination. arXiv:2510.24774. https://arxiv.org/abs/2510.24774
- Lu, Q., Myers, A. F., & Beliveau, S. (2017). USPTO patent prosecution research data: Unlocking office action traits. USPTO Economic Working Paper 2017-10, SSRN 3024621. https://www.uspto.gov/ip-policy/economic-research/research-datasets/office-action-research-dataset-patents
- Marco, A. C., Sarnoff, J. D., & deGrazia, C. A. W. (2019). Patent claims and patent scope. *Research Policy*. https://www.uspto.gov/ip-policy/economic-research/research-datasets/patent-claims-research-dataset
- Miller, R. D. (2020). Technical documentation for the 2019 PatEx release. USPTO Economic Working Paper 2020-4. https://www.uspto.gov/sites/default/files/documents/PatEx-2019-Technical-Doc.pdf
- Pairolero, N. A., et al. (2026). Automated routing, patent examiner specialization, and quasi-random assignment at the USPTO. *Research Policy*. https://consensus.app/papers/details/w:0ef429b5-cfe0-4746-9c6d-31db699adc0e/
- Righi, C., & Simcoe, T. (2019). Patent examiner specialization. *Research Policy*. https://consensus.app/papers/details/w:af945ad7-b5c5-4105-9ee0-62c90ab01e36/
- Schuster, W. M. (2023). The patent examiner sweepstakes. *American Business Law Journal*. https://consensus.app/papers/details/w:1f88e4ab-392c-4700-8e4d-6a5f22fca066/
- Suzgun, M., Melas-Kyriazi, L., Sarkar, S. K., Kominers, S. D., & Shieber, S. M. (2023). The Harvard USPTO Patent Dataset (HUPD). NeurIPS Datasets & Benchmarks. arXiv:2207.04043; https://huggingface.co/datasets/HUPD/hupd
- USPTO OCE (2020). Adjusting to Alice. IP Data Highlights No. 3. https://www.uspto.gov/sites/default/files/documents/OCE-DH_AdjustingtoAlice.pdf
- USPTO. MPEP § 2159. https://www.uspto.gov/web/offices/pac/mpep/s2159.html ; 37 CFR 1.215 (Cornell LII). https://www.law.cornell.edu/cfr/text/37/1.215
- USPTO (2026). PatentsView migrating to the USPTO Open Data Portal on March 20. https://www.uspto.gov/subscription-center/2026/patentsview-migrating-uspto-open-data-portal-march-20
- pyUSPTO v0.6.2 (third-party ODP client; used for endpoint paths only). https://github.com/DunlapCoddingPC/pyUSPTO
- EPFL SCITAS hardware pages: https://www.epfl.ch/research/facilities/scitas/hardware/izar ; https://www.epfl.ch/research/facilities/scitas/hardware/kuma
- KSR v. Teleflex, 550 U.S. 398 (2007); Alice Corp. v. CLS Bank, 573 U.S. 208 (2014).

---

## Appendix A — HUPD slice counts, filing years 2011–2012 [chk]

- **Source:** `hupd_metadata_2022-02-22.feather`.
- **Total:** 660,974 applications (316,045 filed in 2011 and 344,929 in 2012).
- **Labels under `decision_as_of_2020`:**
  - ACCEPTED 328,472
  - REJECTED 165,621
  - CONT-ACCEPTED 123,379
  - CONT-REJECTED 41,884
  - PENDING 1,223
  - CONT-PENDING 395
- **Labels under metadata `decision`:** ACCEPTED 302,030 and PENDING 28,720. Almost all of those PENDING rows are in fact granted (see section 2).

**Counts by main IPC subclass, under metadata `decision`.** ACC and REJ exclude CONT; the PEND column includes CONT-PENDING.

| IPC | n | ACC | REJ | CONT-ACC | CONT-REJ | PEND | Main TCs |
|---|---|---|---|---|---|---|---|
| G06F | 79,458 | 36,812 | 19,052 | 14,687 | 3,902 | 5,005 | 2100 (.50), 2400 (.22), 2600 (.13) |
| H01L | 38,813 | 17,889 | 7,804 | 8,528 | 2,110 | 2,482 | 2800 (.83), 1700 (.14) |
| A61K | 30,229 | 8,807 | 8,547 | 6,409 | 5,077 | 1,389 | 1600 (.97) |
| H04N | 20,368 | 9,406 | 5,216 | 3,436 | 1,057 | 1,253 | n/a |
| G06Q | 17,813 | 2,791 | 8,522 | 3,198 | 2,727 | 575 | 3600 (.92) |
| A61B | 17,330 | 6,329 | 4,116 | 4,282 | 1,564 | 1,039 | 3700 (.87) |
| H04L | 13,645 | 6,842 | 2,019 | 3,185 | 616 | 983 | 2400 (.76), 2600 (.18) |
| G01N | 9,594 | 4,287 | 2,274 | 1,722 | 744 | 567 | n/a |
| A61F | 7,261 | 2,399 | 1,665 | 1,967 | 809 | 421 | n/a |
| B65D | 6,282 | 2,419 | 2,351 | 763 | 456 | 293 | n/a |
| G06T | 3,832 | 1,918 | 1,084 | 452 | 155 | 223 | n/a |
| C12N | 3,754 | 1,090 | 891 | 1,020 | 557 | 196 | n/a |
| F16H | 2,603 | 1,585 | 486 | 274 | 72 | 186 | n/a |
| G06N | 1,136 | 615 | 203 | 176 | 55 | 87 | n/a |

**Other notes:**
- H04W (21,909) is a separate subclass from H04L. G06F spans 530 art units.
- `main_cpc_label` is empty for 88.0% of 2011–12 rows, roughly equally across labels. IPC is complete.
- Filing years are truncated at the end: 2018 has 31,966 rows and 2017 has 295,735.
