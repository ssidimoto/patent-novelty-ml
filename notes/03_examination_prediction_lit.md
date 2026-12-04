# 03 — Predicting §102/§103 rejections: ML/NLP work and the examiner-decision literature

Compiled 2026-12-03. This is planning material, not implementation.

**Evidence tags**
- **[V]** I checked the number against the full text or tables.
- **[abs]** The claim comes from the abstract or landing page only.
- **[unv]** The number comes from a secondary source. Check it before citing.

## 0. Takeaways

- **Text-only models are weak.**
  - HUPD grant prediction reaches at most about 64% on balanced test sets.
  - Claim-level §102 prediction reaches AUROC 0.62 with BERT and 0.64 with novelty features.
  - LLMs are close to chance on 3-way §102/§103/allow.
- **Assignment matters.**
  - Within an art unit and year, examiner leniency has an interquartile range of about 18 pp.
  - Examiner experience moves grant rates by about 11 pp, and time allotment by 9–19 pp.
  - Specialized examiners grant less (direction only; no size reported).
- **Gap:** I found no variance decomposition (examiner vs art unit vs text) for §102 or §103 rejections.
- **§103 is the noisier judgment.** It is the most frequent and most time-intensive ground, and the one where examiner disagreement concentrates.
- **Novelty is relative to filing date.** Labels look inconsistent unless the model sees only prior art that existed at filing, so splits must be temporal.

---

## A. ML/NLP on examination outcomes

### A1. Grant prediction

**HUPD (Suzgun et al., NeurIPS 2023 D&B) [V, arXiv Table 4]**
- **Corpus:** 4,518,263 utility applications filed 2004–2018, in their pre-grant-publication text (close to, but not exactly, as filed; see note 01). Each has 34 fields, including `examiner_id` and CPC/IPC codes.
- **Labels:** "Rejected" means abandoned after a rejection. Pending and continuation (CONT) applications are excluded. Test sets are balanced, so chance is 50%.
- **Results:**
  - Trained and tested on 2011–2016 filings in four IPC subclasses (G06F, H01L, A61B, G01N).
  - Naive Bayes, logistic regression, CNN, DistilBERT, BERT and RoBERTa all land at about 57–64%.
  - Claims beat abstracts in 3 of 4 subclasses, and Naive Bayes is about as good as BERT. In the authors' words, "None … went beyond 64%."
- **Drift:** Models transfer poorly across subclasses. A model trained on 2011–2013 decays over later years, fastest in H01L and H04W.

**AISeer (Gao et al., ACL 2022) [V], the closest prior work**
- **Labels:**
  - Claim-level §102 labels from USPTO rejections data: the Lu et al. legacy files plus the v2 API from mid-2018 on, merged with PEDS.
  - Each published claim is matched to the office action nearest its publication date minus 4 months.
- **Data:**
  - About 500K applications and 9.5M claims, split by date: train 04/16–02/17, validation 03/17–10/17, test 11/17–06/19.
  - Most labels therefore come from the v2 API, not the 2008–2017 Lu release.
  - 80–82% of claims are §102-"approved."
- **AUROC by model:**
  - Logistic regression on TF-IDF: 58.9
  - LSTM: 61.7
  - BERT: 61.8
  - Handcrafted features only: 60.5
  - BERT plus features: **64.1**
- **Key feature:** Maximum similarity to grants issued *before* the filing date.
- **Core argument:** Labels are intrinsically inconsistent over time. A similar later text gets the opposite label once the earlier one becomes prior art.

**Other grant-prediction work**
- **Gao et al. 2024 [abs]:** Prompted proprietary LLMs were "close to random guessing." Claim-dependency graphs did better.
- **Jiang, Fan, Zhang & Zhu 2023 [unv]:** Text plus network embeddings, about 75% accuracy on a different dataset.
- **Gerhardt et al. 2024 [abs]:** Grant prediction above 60%. Writing style mattered more than gender or topic.
- **Jiang & Goetz survey [V]:** Performance is "far from satisfactory" in every setting reported.
- **Stanford CS224N project (Gerena & Hackson 2024):** Reports 64.37%. It is not peer-reviewed, and the 57.96% "SOTA" it beats contradicts HUPD's table, so ignore it.
- **PatentEval (Zuo et al., NAACL 2024) [abs]:** About errors in *generated* patent text (abstracts and claims), not examination outcomes.

### A2. Encoders

- **PatentBERT (Lee & Hsiang 2020):** CPC classification. It is not Google's model.
- **BERT for Patents (Google, 2020) [abs]:** Trained on more than 100M patent publications.
- **PatentSBERTa (Bekamiri, Hain & Jurowetzki; *TFSC* 2024) [abs]:** SBERT on claims, used for distance and kNN CPC classification.
- **PaECTER (Ghosh et al. 2024) [abs]:**
  - BERT for Patents fine-tuned on examiner citations from EPO search reports, beating E5/GTE/BGE on citation prediction.
  - Because its similarity signal comes from examiners, it is the best-motivated choice for a "nearest prior art" feature.

### A3. Novelty benchmarks built from examiner decisions

**PANORAMA (Lim et al., NeurIPS 2025 D&B) [V]**
- **Data:** 8,143 USPTO records from 2015–2024. GPT-4o parsed the non-final rejections to claim level. Expert checks found the parse correct on 92.5% of claims (κ = 0.751).
- **NOC4PC task:** 2,884 claims, 3-way §102/§103/allow (834/1,453/597).
  - Best model is Claude 3.7 Sonnet: 35.8 zero-shot, 45.4 with chain-of-thought, against a random baseline of 32.3.
  - Supervised fine-tuning of 7–8B models reaches 48–52.
  - Models often collapse onto one label.
- **Retrieval task (PAR4PC):** Picking the cited prior art reaches 77.3, so retrieval is easier than the judgment.
- **Shortcut risk:** For allowed claims, the authors insert a paragraph that was cited against another claim.

**Ikoma & Mitamura 2025 [V]**
- **Data:** G06F filings from 2014–2015. "Non-novel" is the original claim and "novel" the final amended claim. 1,396/166/398 after preprocessing, balanced.
- **Results:**
  - Classifier heads are at chance (0.48–0.52) given claim plus cited text.
  - GPT-4o few-shot reaches 0.729 on the claim *alone*.
  - The human baseline is 0.60–0.65 (one annotator, 20 items).
- **Shortcut warning:** The authors had to filter by claim length. That the claim alone beats claim plus prior art signals a shortcut.

**FiNE-Patents (Knappich et al., SIGIR 2026) [abs]**
- 3,658 claims with feature-level prior-art passages.
- Argues that claim-level binary novelty labels invite spurious correlations.

**PEDANTIC (Knappich et al., 2025) [V]**
- About 14.5k claims labeled for §112(b) indefiniteness, extracted by an LLM from the *first* office action and paired with the latest claims filed before it.
- LLM agents barely match logistic regression. It is a reusable labeling template.

**Smaller and newer resources**
- **ClaimCompare (2024) [abs]:** Novelty-destroying pairs mined from §102 rejections. Small (1,045 base patents) and likely easy.
- **PatentMatch (2020) [abs]:** 25,340 EPO "X" (novelty-destroying) versus "A" (background) claim–paragraph pairs.
- **PatRe, PatEx-Gym and "The Patent Lottery" (2026 preprints) [abs]:**
  - LLMs over-apply §102/§103.
  - Decision accuracy alone misses examination quality.
  - Among 14 simulated LLM examiners, disagreement concentrates at §103.
- **Retrieval benchmarks:**
  - CLEF-IP and DAPFAM show examiner citations are an incomplete ground truth, and dense retrievers degrade out of domain.
  - BIGPATENT is a summarization corpus, not a novelty benchmark.
- **Other [unv]:**
  - Jang, Kim & Yoon 2023: explainable BERT novelty model, about 79% accuracy.
  - ACE-40k (Yoo et al. 2026): 40K claims with MPEP-grounded error labels.
  - Ascione & Sterzi 2024 [abs]: domain-adapted SBERT best on interference-case claim similarity.

### A4. Pitfalls reported

1. **The label is not the construct.**
   - Abandonment is not the same as a §102/§103 rejection.
   - 82% of *granted* applications had a non-final rejection (Lemley & Sampat 2012 [V]).
   - Final rejections are not terminal.
2. **Time.** HUPD shows drift, and AISeer shows labels flip as prior art accumulates. Random splits inflate scores.
3. **Version leakage.** Amended or granted claims encode the outcome (Ikoma's length artifact).
4. **Imbalance.** About 80% of claims are §102-approved, and §103 appears in 77% of non-final rejections. Balanced test sets flatter accuracy.
5. **Extraction noise.** Lu et al. parsed about 84% of actions by headings, with 95% agreement between their two methods. PANORAMA's parser was 92.5% correct.
6. **LLMs.** Label collapse, and possible contamination with public office actions.

---

## B. How examiners decide

### B1. The Office Action Research Dataset (Lu, Myers & Beliveau 2017) [V]

- **Coverage:** 4,384,532 non-final and final rejections for 2,188,039 published applications, mailed 2008 to mid-2017.
  - First-action allowances, Notices of Allowability and Advisory Actions are absent.
- **Files:** `rejections` has 10.1M action rows with **`claim_numbers`**. `citations` has 58.9M application-citation pairs.
- **Prevalence:**
  - §103 is on 79% of actions (77% of non-final, 84% of final rejections).
  - §102 is on about 42% (about half of non-final, 32% of final rejections).
- **Gaps:**
  - No status field, so you must merge PatEx/PEDS.
  - Only 64% coverage for 2010 filings.
  - Filing-to-action lag averages 2.2 years, so late cohorts are right-censored.
  - The AIA remapped §102 subtypes.
- **Users:**
  - Confirmed: AISeer (legacy files plus the v2 API).
  - Related office-action-text work whose use of these exact files is not confirmed [unv]:
    - Toole & Pairolero 2020 (USPTO chief economist): keyword-extracted §101 rejections; first-action §101 rejections +31% after Alice.
    - Schuster 2023.
    - Cotropia 2025.

### B2. Examiner heterogeneity

- **Cockburn, Kortum & Stern 2003 [abs]:** 182 patents litigated at the Federal Circuit. Examiners differ substantially. "There may be as many patent offices as there are patent examiners."
- **Lemley & Sampat 2012, *REStat* [V]:**
  - Nearly 10,000 applications filed in January 2001 (N = 9,846 in the grant regression). 72% were granted.
  - The most experienced examiners grant 11 pp more, and are 13 pp more likely to grant with no rejection.
  - Examiners supply 43.6% of citations to patents in issued patents.
  - Adding examiner fixed effects raises R² for the *number of examiner citations* from 0.219 to 0.694. That measures search behavior, not grant.
- **Lemley & Sampat 2010, "Examining Patent Examination":** Not verified.
- **Frakes & Wasserman 2017, *REStat* (WP numbers) [V]:**
  - 1.4M applications from 2002–2012. Shares receiving each ground: §102 56%, §103 72%.
  - Promotion from GS-7 to GS-14 cuts examination hours and raises grant rates by up to 19 pp.
  - With less time, examiners make fewer **obviousness** rejections, which are the most time-intensive.
  - If every examiner had GS-7 hours, the grant rate would fall by about 14 pp.
- **Frakes & Wasserman 2020 [abs]:** Examiners end-load work toward quota deadlines.
- **Righi & Simcoe 2019 [abs]:**
  - Assignment within art units is *not* random. Examiners specialize, especially in biotech and chemistry.
  - Specialists grant less and narrow claims more.
- **Farre-Mensa, Hegde & Ljungqvist 2020 [V, WP]:**
  - Within art unit and year, the leniency interquartile range is 17.6 pp.
  - Drawing a 75th- rather than 25th-percentile examiner adds 11.8 pp to approval probability.
  - Application characteristics do not predict which examiner is assigned.
- **Feng & Jaravel 2020 [abs]:** Examiners shape patent scope and value. Patent assertion entities buy lenient examiners' patents. Examiner effects are shrunk with empirical Bayes.
- **Sampat & Williams 2019 [abs]:** Use the leniency instrument. Gene patents had no measurable effect on follow-on innovation.
- **Schuster 2023 [abs]:**
  - Examiners lenient on §102/§103 issue broader, more valuable patents.
  - **Noise in novelty rejections falls with examiner experience, while noise in obviousness rejections rises.**
- **de Rassenfosse et al. 2021 [abs]:** Using twin applications across offices, mistaken grants are under 10% relative to each office's own standard. The offices' standards themselves differ.
- **Lei & Wright 2017 [abs]:** Examiners search *harder* on weak applications, so weak grants are not explained by ignorance.

### B3. Where the prior art comes from

- **Examiner-added citations:**
  - Alcácer & Gittelman 2006 [abs]: examiners add about two-thirds of citations, and all of them on 40% of patents.
  - Alcácer, Gittelman & Sampat 2009 [abs]: 63% examiner-added.
- **Sampat 2010 [abs]:** Applicants' search incentives vary by industry.
- **Cotropia, Lemley & Sampat 2013 [abs]:** Rejections rely almost exclusively on art the examiner found.
- **Kuhn, Younge & Marco 2020 [abs]:** Citations are concentrated in a few applications and drifting; prefer text similarity.
- **Implication:** The text does not contain the art the examiner will find, and applicant citations are a weak signal.

### B4. Claims and scope

- **Marco, Sarnoff & deGrazia 2019 [abs]:** Examination narrows independent claims. Narrower claims at publication are more likely to be granted.
- **Kuhn & Thompson 2019 [abs]:** First-claim word count measures scope (more words, narrower claim).
- **Carley, Hegde & Marco 2015 [unv]:** 55.8% of applications are granted without continuations, ranging from 42.8% in drugs and medical to 66.6% in electrical.
- **Implication:** Claim length is a mandatory baseline.

### B5. Recombination and obviousness

- **Doctrine:**
  - §102 requires every element in a *single* reference.
  - §103 asks what a person of ordinary skill would combine.
  - *KSR v. Teleflex* (2007) replaced the rigid teaching-suggestion-motivation test with a flexible inquiry. In paraphrase: combining familiar elements by known methods with predictable results is likely obvious.
  - Durie & Lemley 2008 [abs]: obviousness should track what practitioners would actually think.
  - In recombination terms, §102 asks "does this combination already exist" and §103 asks "is it a near, predictable recombination."
- **Ferguson & Carnabuci 2017, *Org. Sci.* [abs; EPO data]:** Domain-spanning applications are *less* likely to be granted. Correcting for this cuts the estimated effect of recombination on impact by about one-third.
- **Pedraza-Fariña & Whalen 2020 [abs]:** Propose a "network nonobviousness score" (distance between recombined fields) and argue law should reward distant recombination.
- **Measures:**
  - Verhoeven et al. 2016: new IPC pairings.
  - Kaplan & Vakili 2015: topic-model novelty.
  - Arts, Hou & Gomez 2021: text novelty validated on USPTO grants refused by both the EPO and JPO.
- **KSR at examination level:** I found no causal study. Litigation studies report more obviousness findings afterwards (Rantanen 2013; Holte & Sichelman 2019). The Lu data start in 2008, after KSR.

---

## Implications for the project design

- **Labels.**
  - Use first-action §102 and §103 as two binary targets, ideally at the level of independent claim 1 via `claim_numbers`.
  - Pair them with the claims as filed or published before the action.
  - Do not use HUPD accept/reject.
- **Negatives.** Recover first-action allowances by merging PatEx/PEDS.
- **Splits.**
  - Split by filing date, with continuation families kept within one split.
  - Exclude the 2010 coverage hole and censored late cohorts.
  - Check robustness across the AIA change.
- **Baseline to beat:**
  - art unit × year;
  - claim length and claim count;
  - applicant citations;
  - leave-one-out examiner §102/§103 rates computed on training years only (HUPD's `examiner_id` and PatEx support this).
  - Report text gains as *increments* over this baseline.
- **Headline analysis.** Decompose §102 versus §103 variance into examiner, art-unit/time and text shares. No existing paper does this, and it answers the "expert judgment" question directly.
- **Metrics.**
  - Use AUROC, PR-AUC against the base rate, Brier score and calibration, with bootstrap intervals clustered by examiner. Do not use accuracy.
  - Reference points:
    - AISeer claim-level §102 **AUROC**: BERT 0.62, BERT plus features 0.64.
    - HUPD grant **accuracy** on balanced sets: at most 0.64.
    - PANORAMA 3-way **accuracy**: 0.36–0.45 for LLMs, against chance at 0.32.
- **Meaningful gain:**
  - At least +2–3 AUROC points over the baseline, stable across test years.
  - It must survive removing claim length and CPC.
- **Features worth adding.**
  - Time-stamped similarity to the nearest *prior* art (PaECTER).
  - Recombination distance.
  - Test whether these predict §103 differently from §102.
- **LLMs.** Limit claim-versus-prior-art judgment by LLM to a small stratified side study.

---

## References

- Alcácer, J. & Gittelman, M. (2006). Patent citations as a measure of knowledge flows: the influence of examiner citations. *REStat* 88(4):774–779. https://ideas.repec.org/a/tpr/restat/v88y2006i4p774-779.html
- Alcácer, J., Gittelman, M. & Sampat, B. (2009). Applicant and examiner citations in U.S. patents. *Research Policy* 38(2):415–427. https://econpapers.repec.org/RePEc:eee:respol:v:38:y:2009:i:2:p:415-427
- Arts, S., Hou, J. & Gomez, J.C. (2021). Natural language processing to identify the creation and impact of new technologies in patent text. *Research Policy* 50(2):104144. https://consensus.app/papers/details/w:cb955287-e412-4986-8d75-ceb5f4a33e87/?utm_source=claude_code
- Ascione, G.S. & Sterzi, V. (2024). A comparative analysis of embedding models for patent similarity. arXiv:2403.16630. https://arxiv.org/abs/2403.16630
- Bekamiri, H., Hain, D.S. & Jurowetzki, R. (2024). PatentSBERTa. *Technological Forecasting & Social Change* 206. arXiv:2103.11933. https://ideas.repec.org/a/eee/tefoso/v206y2024ics0040162524003329.html
- Carley, M., Hegde, D. & Marco, A. (2015). What is the probability of receiving a U.S. patent? *Yale J.L. & Tech.* 17:203. https://yjolt.org/node/586
- Cockburn, I., Kortum, S. & Stern, S. (2003). Are all patent examiners equal? In Cohen & Merrill (eds.), *Patents in the Knowledge-Based Economy*. NBER WP 8980. https://www.nber.org/papers/w8980
- Cotropia, C., Lemley, M. & Sampat, B. (2013). Do applicant patent citations matter? *Research Policy* 42(4):844–854. https://econpapers.repec.org/RePEc:eee:respol:v:42:y:2013:i:4:p:844-854
- Cotropia, C. (2025). Patents used in patent office rejections as indicators of value. *JELS*. https://doi.org/10.1111/jels.12404
- DAPFAM (2025). A domain-aware family-level dataset to benchmark cross-domain patent retrieval. arXiv:2506.22141. https://arxiv.org/abs/2506.22141
- de Rassenfosse, G., Griffiths, W., Jaffe, A. & Webster, E. (2021). Low-quality patents in the eye of the beholder. *JLEO* 37(3):607–636. NBER WP 22244. https://www.nber.org/papers/w22244
- Durie, D. & Lemley, M. (2008). A realistic approach to the obviousness of inventions. *William & Mary L. Rev.* 50. https://law.stanford.edu/publications/a-realistic-approach-to-the-obviousness-of-inventions/
- Farre-Mensa, J., Hegde, D. & Ljungqvist, A. (2020). What is a patent worth? Evidence from the U.S. patent "lottery". *J. Finance* 75(2):639–682. https://doi.org/10.1111/jofi.12867
- Feng, J. & Jaravel, X. (2020). Crafting intellectual property rights. *AEJ: Applied* 12(1):140–181. https://doi.org/10.1257/app.20180361
- Ferguson, J.-P. & Carnabuci, G. (2017). Risky recombinations: institutional gatekeeping in the innovation process. *Organization Science* 28(1):133–151. https://doi.org/10.1287/orsc.2016.1106
- Frakes, M. & Wasserman, M. (2017). Is the time allocated to review patent applications inducing examiners to grant invalid patents? *REStat* 99(3):550–563. NBER WP 20337. https://www.nber.org/papers/w20337
- Frakes, M. & Wasserman, M. (2020). Procrastination at the Patent Office? *J. Public Econ.* 183. https://www.nber.org/papers/w22987
- Gao, X., Hou, Z., Ning, Y., Zhao, K., He, B., Shang, J. & Krishnan, V. (2022). Towards comprehensive patent approval predictions: beyond traditional document classification. *ACL 2022*, 349–372. https://par.nsf.gov/servlets/purl/10345523
- Gao, X.K. et al. (2024). Beyond scaling: predicting patent approval with domain-specific fine-grained claim dependency graph. arXiv:2404.14372. https://arxiv.org/abs/2404.14372
- Gerena, M. & Hackson, A. (2024). Patent acceptance prediction with large language models. Stanford CS224N project (not peer-reviewed). https://web.stanford.edu/class/archive/cs/cs224n/cs224n.1244/final-projects/MiguelGerenaRiveraakaylahackson.pdf
- Gerhardt, D. et al. (2024). Gendered words and grant rates. arXiv:2411.08526. https://arxiv.org/abs/2411.08526
- Ghosh, M., Erhardt, S., Rose, M., Buunk, E. & Harhoff, D. (2024). PaECTER. arXiv:2402.19411. https://arxiv.org/abs/2402.19411
- Holte, R. & Sichelman, T. (2019). Cycles of obviousness. *Iowa L. Rev.* 105:107. https://ilr.law.uiowa.edu/print/volume-105-issue-1/cycles-of-obviousness
- CLEF-IP: Roda, G. et al. (2010). CLEF-IP 2009: retrieval experiments in the intellectual property domain. CLEF 2009 Workshop, LNCS 6241. (Its citation-list caveats are reported in arXiv:0908.4413, https://arxiv.org/abs/0908.4413)
- Ikoma, H. & Mitamura, T. (2025). Can AI examine novelty of patents? arXiv:2502.06316. https://arxiv.org/abs/2502.06316
- Jang, H., Kim, S. & Yoon, B. (2023). An explainable AI model for text-based patent novelty analysis. *Expert Systems with Applications* 120839.
- Jang, Y. et al. (2026). The Patent Lottery: generating a structured judgment space from single-sample examination. arXiv:2611.40504. https://arxiv.org/abs/2611.40504
- Jiang, H., Fan, S., Zhang, N. & Zhu, B. (2023). Deep learning for predicting patent application outcome: the fusion of text and network embeddings. *J. Informetrics* 17(2):101402. https://ideas.repec.org/a/eee/infome/v17y2023i2s1751157723000275.html
- Jiang, L. & Goetz, S. (2024/2025). Natural language processing in the patent domain: a survey. arXiv:2403.04105. https://arxiv.org/abs/2403.04105
- Kaplan, S. & Vakili, K. (2015). The double-edged sword of recombination in breakthrough innovation. *SMJ* 36(10). https://consensus.app/papers/details/w:bbc19bdb-acf7-41d7-882b-cd981880ae3e/?utm_source=claude_code
- Knappich, V., Friedrich, A., Hätty, A. & Razniewski, S. (2025). PEDANTIC: a dataset for the automatic examination of definiteness in patent claims. PatentSemTech 2025 (CEUR Vol-4062). https://ceur-ws.org/Vol-4062/paper3.pdf
- Knappich, V., Hätty, A., Razniewski, S. & Friedrich, A. (2026). Is it novel and why? Fine-grained patent novelty prediction based on passage retrieval (FiNE-Patents). *SIGIR 2026*. arXiv:2605.02392. https://arxiv.org/abs/2605.02392
- KSR Int'l Co. v. Teleflex Inc., 550 U.S. 398 (2007). https://en.wikipedia.org/wiki/KSR_International_Co._v._Teleflex_Inc.
- Kuhn, J. & Thompson, N. (2019). How to measure and draw causal inferences with patent scope. *IJEB* 26(1):5–38. https://doi.org/10.1080/13571516.2018.1553284
- Kuhn, J., Younge, K. & Marco, A. (2020). Patent citations reexamined. *RAND J. Econ.* 51(1):109–132. https://doi.org/10.1111/1756-2171.12307
- Lee, J.-S. & Hsiang, J. (2020). Patent classification by fine-tuning BERT language model (PatentBERT). *World Patent Information* 61:101965.
- Lei, Z. & Wright, B. (2017). Why weak patents? Testing the examiner ignorance hypothesis. *J. Public Econ.* 148:43–56. https://doi.org/10.1016/j.jpubeco.2017.02.004
- Lemley, M. & Sampat, B. (2012). Examiner characteristics and patent office outcomes. *REStat* 94(3):817–827. https://law.stanford.edu/wp-content/uploads/2015/06/rest_a_00194.pdf
- Lemley, M. & Sampat, B. (2010). Examining patent examination. *Stanford Technology Law Review* (not verified).
- Lim, H. et al. (2025). PANORAMA: a dataset and benchmarks capturing decision trails and rationales in patent examination. *NeurIPS 2025 D&B*. arXiv:2510.24774. https://arxiv.org/abs/2510.24774
- Lu, Q., Myers, A. & Beliveau, S. (2017). USPTO patent prosecution research data: unlocking office action traits. USPTO Econ. WP 2017-10. https://patentlyo.com/media/2017/11/USPTO-Patent-Prosecution-Research-Data_Unlocking-Office-Action-Traits-1.pdf. Dataset: https://www.uspto.gov/ip-policy/economic-research/research-datasets/office-action-research-dataset-patents
- Marco, A., Sarnoff, J. & deGrazia, C. (2019). Patent claims and patent scope. *Research Policy* 48(9). https://econpapers.repec.org/RePEc:eee:respol:v:48:y:2019:i:9:26
- Parikh, A. & Dori-Hacohen, S. (2024). ClaimCompare: a data pipeline for evaluation of novelty destroying patent pairs. arXiv:2407.12193. https://arxiv.org/abs/2407.12193
- PatRe (2026). A full-stage office action and rebuttal generation benchmark for patent examination. arXiv:2605.03571. https://arxiv.org/abs/2605.03571
- Pedraza-Fariña, L. & Whalen, R. (2020). A network theory of patentability. *U. Chi. L. Rev.* 87(1):63–144. https://chicagounbound.uchicago.edu/uclrev/vol87/iss1/2
- Rantanen, J. (2013). The Federal Circuit's new obviousness jurisprudence: an empirical study. *Stan. Tech. L. Rev.* https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2210049
- Righi, C. & Simcoe, T. (2019). Patent examiner specialization. *Research Policy* 48(1):137–148. https://www.nber.org/papers/w23913
- Risch, J., Alder, N., Hewel, C. & Krestel, R. (2020). PatentMatch: a dataset for matching patent claims & prior art. arXiv:2012.13919. https://arxiv.org/abs/2012.13919
- Sampat, B. (2010). When do applicants search for prior art? *J. Law & Econ.* 53(2):399–416. https://doi.org/10.1086/651959
- Sampat, B. & Williams, H. (2019). How do patents affect follow-on innovation? *AER* 109(1):203–236. https://www.aeaweb.org/doi/10.1257/aer.20151398
- Schuster, W.M. (2023). The patent examiner sweepstakes. *American Business Law Journal* 60(3):599–650. https://doi.org/10.1111/ablj.12233
- Sharma, E., Li, C. & Wang, L. (2019). BIGPATENT: a large-scale dataset for abstractive and coherent summarization. *ACL 2019*. https://aclanthology.org/P19-1212
- Srebrovic, R. & Yonamine, J. (2020). Leveraging the BERT algorithm for patents with TensorFlow and BigQuery. Google white paper. https://cloud.google.com/blog/products/ai-machine-learning/how-ai-improves-patent-analysis/
- Suzgun, M., Melas-Kyriazi, L., Sarkar, S., Kominers, S.D. & Shieber, S. (2023). The Harvard USPTO Patent Dataset (HUPD). *NeurIPS 2023 D&B*. arXiv:2207.04043. https://arxiv.org/abs/2207.04043
- Toole, A. & Pairolero, N. (2020). Adjusting to Alice. USPTO OCE IP Data Highlights No. 3. https://www.uspto.gov/ip-policy/economic-research/publications/reports/adjusting-alice-uspto-patent-examination-outcomes
- Verhoeven, D., Bakker, J. & Veugelers, R. (2016). Measuring technological novelty with patent-based indicators. *Research Policy* 45(3). https://consensus.app/papers/details/w:80220445-af56-41ae-a68e-1c55c423931c/?utm_source=claude_code
- Wang, Q. et al. (2026). Novel or not? PatEx-Gym: agentic prior-art search for novelty assessment in patent examination. arXiv:2610.33503. https://arxiv.org/abs/2610.33503
- Yoo, Y. et al. (2026). Adaptive cost-efficient evaluation for reliable patent claim generation (ACE-40k). *Findings of EMNLP*. https://consensus.app/papers/details/w:10c902b6-d423-4a80-ac12-1770089b1a42/?utm_source=claude_code
- Zuo, Y., Gerdes, K., de La Clergerie, É. & Sagot, B. (2024). PatentEval: understanding errors in patent generation. *NAACL 2024*. https://aclanthology.org/2024.naacl-long.147
