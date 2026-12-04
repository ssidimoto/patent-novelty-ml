# 02 — Novelty measures dossier (baselines for predicting §102 / §103 rejections)

Status tags: **[P]** checked against primary full text in this session · **[S]** secondary source or abstract only · **[U]** unverified.
Usability tags: **EA** = computable ex ante at filing · **XP** = uses post-filing information (forward citations, reuse, future similarity), so it cannot be a predictor · **APP** = inputs exist for never-granted applications (as-filed text, applicant citations) · **EX** = depends on examiner-generated inputs (classification codes, examiner citations), so there is leakage or circularity risk.

## 0. Five takeaways for this project

- **§102 and §103 respond differently to novelty.** Tan (2023) [P] studies 1,102,236 claims from 38,067 USPTO applications filed 2001–02, with examiner fixed effects. Fleming-style *unfamiliarity* **raises** "teach-away" §103 rejections (coefficient 0.324\*), has no effect on other §103 rejections (0.072, n.s.), and **lowers** §102 rejections (−0.768\*). One model per outcome is therefore warranted.
- **Text beats classification and citations** at separating prize-winning patents from matched controls (Arts et al. 2021 [P]). The best novelty-at-filing measure, `new_word_comb`, reaches AUC 0.74 against 0.70 for `new_subclass_comb`. It also identifies 73% of award patents, compared with at most 65% for the traditional novelty measures. For granted-vs-EPO/JPO-rejected patents, every measure is weak (AUC 0.585–0.626).
- **LLMs cannot yet tell §102 from §103.** On PANORAMA's 3-way task (§102 / §103 / allow), the best score is 35.8 zero-shot and 45.4 with chain-of-thought, against a 32.3 random baseline. Fine-tuning Llama-3.1-8B lifts it from 15.7 to 49.4 [S].
- **Novelty is observer-relative.** Novelty is surprisal under the observer's model of prior knowledge K and search process S (Foster, Shi & Evans 2021 [P]). The examiner is that observer. Tan's hindsight mechanism is one concrete case.
- **Leakage hazards.** Many classic measures use examiner-assigned codes or examiner citations, or are ex post (`*_reuse`, Kelly et al.'s q, the Wang et al. reuse filter). Most released datasets (Arts/Zenodo, Whalen) contain **granted** text, which is post-amendment.

---

## 1. Assigned readings

### Fleming (2001), *Management Science* 47(1) [P]
- **Unit:** patent. **Inputs:** USPC subclasses (≈100k, "classifications in effect as of November 1996", i.e. retroactive) and application dates back to 1790. **EX, EA.**
- **Component familiarity of subclass j for patent i:**
  $I_{ij}=\sum_{k\ \text{granted before}\ i}\mathbb{1}[k\ \text{uses}\ j]\,\exp\!\big(-(t^{app}_i-t^{app}_k)/K\big)$, with $K=5$ years. Fleming: "approximately one-third of the knowledge remains after five years, or a yearly loss rate of 18%".
- **Average component familiarity:** $F_i=\sum_{j\in i}I_{ij}/\#\{j\in i\}$.
- **Cumulative combination usage:** $C_i=\sum_k\mathbb{1}[k\ \text{has the identical subclass combination}]$.
- **Combination familiarity:** $R_i=\sum_k\mathbb{1}[\text{identical combination}]\,e^{-(t_i-t_k)/K}$.
- All variables are square-root transformed. Controls: number of subclasses (and its square), a single-subclass dummy (8.1% of patents), newest subclass, and number of classes.
- **Data:** 17,264 patents granted May–June 1990. The outcome is citations received over 6 years 5 months, modelled with negative-binomial dispersion models.
- **Findings:**
  - Component familiarity raises mean citations (+11.3% per SD). Its effect on variance is non-monotonic: −9.6% at the 60th percentile, turning positive at the 96th.
  - Combination familiarity raises mean citations (+10.3% per SD) and lowers variance (−2.2% at the mean, −64% at the maximum).
  - Cumulative combination usage lowers citations (−5.6% per SD), i.e. it "exhausts recombinant potential".
  - Conclusion: new combinations are less useful on average but more variable.
- **Tan's replication** [P] uses the **grant** date of k in the exponent ($5\times365$ days), takes the square root of the average, and sets unfamiliarity = −component familiarity.

### Arts, Hou & Gomez (2021), *Research Policy* 50(2) 104144 [P]
- **Unit:** patent. **Inputs:** title + abstract + claims. **EA**, and **APP** if recomputed on as-filed text; the released data cover granted patents only, up to May 2018.
- **Preprocessing:**
  - Lowercase, then tokenize with the regex `[a-z0-9][a-z0-9-]*[a-z0-9]+|[a-z0-9]`.
  - Drop number-only tokens, 1-character tokens, NLTK stopwords, words that appear in only one patent, and a manual list of 32,255 common non-technical words.
  - Snowball stemming.
  - Result: 1,362,971 keywords, about 61 unique keywords per patent.
  - Corpus: patents granted March 1969–May 2018. Patents **filed before 1980** serve only as the baseline dictionary. Analysis covers patents filed 1980–Feb 2018 (n = 5,645,845).
- **Measures (by filing date, first appearance in the USPTO corpus):**
  - `new_word`: number of unique keywords used for the first time.
  - `new_bigram` / `new_trigram`: number of first-time consecutive pairs / triples.
  - `new_word_comb`: number of first-time unordered keyword pairs anywhere in the document. Mean 119, median 16; the mean is "driven by very long patents".
  - `*_reuse` (**XP**): $\sum_{i=1}^{n}(1+u_i)$ over the n new items, where $u_i$ is the number of later patents reusing item i.
  - `1−backward_cosine`: one minus the mean cosine similarity to all patents filed in the previous 5 years. Without a window the values were "extremely small".
  - `forward/backward_cosine` (**XP**).
  - Traditional baselines they computed: `new_subclass_comb`, `new_cit_comb`, originality, `new_tech_origins`.
- **Validation 1, awards:**
  - 259 award patents (Nobel, Lasker, Turing, National Inventors Hall of Fame, National Medal of Technology and Innovation, Franklin, Bower; filed ≥1980) vs 259 Jaccard text-matched controls.
  - Logit with controls for number of words, backward citations, classes, subclasses, primary class, and filing-year fixed effects.
  - AUC: `new_word` .70, `new_bigram` .73, `new_trigram` .68, `new_word_comb` .74, `1−bwd_cos` .68, `new_subclass_comb` .70, `new_word_comb_reuse` .79 (best overall), `forward_cit` .74.
- **Validation 2, "rejected":**
  - Triadic families. 651,478 USPTO-granted patents that the EPO and JPO also granted, vs 651,478 that **both EPO and JPO rejected** (this group may include withdrawals). Filed 1980–2010.
  - AUC: `new_word_comb` .625, `1−bwd_cos` .622, `new_bigram` .616, `new_subclass_comb` .585.
  - This is *not* a §102/§103 test.

### Foster, Shi & Evans (2021), "Surprise!", SocArXiv working paper [P]
- **Claim:** perceived novelty is $Nov=g(P(D\mid K,S))$ with $g'\le0$. In words, novelty is a decreasing function of the simulated probability of discovery D given prior knowledge K and search process S. One operationalization is surprisal, $-\log P$. Novelty is therefore "objectively subjective".
- **Survey:** existing measures are arranged by **search speed** and **search-space complexity**, unified as a continuous-time random walk on the component co-occurrence network: $P(X(t)=j\mid X(0)=i)=[e^{-Qt}]_{ij}$.
- **The working paper does not contain the hypergraph model**; that is Shi & Evans (2023).
- **Five measures**, computed on USPC subclasses for 157,595 patents granted in 2000 (prior art: 2.26M patents 1976–2000) and 90,421 granted in 1990:
  - Configurational: median Hamming distance to earlier patents in the same main class.
  - Structural: number of cross-community subclass links (Louvain communities) divided by the number of subclasses.
  - Atypicality: −(10th percentile of the configuration-model z-scores of subclass pairs), where $z=(w_{kl}-E[w_{kl}])/\sigma(w_{kl})$ and $E[w_{kl}]\approx s_ks_l/m$.
  - Obscurity: $-\sum_k\log w_k/n_X$.
  - Peculiarity (Fleming & Sorenson 2004): $n_X/\sum_k(d_k/p_k)$.
- **Findings:** novelty distributions differ by field, and which measure predicts citations (2000–2010) differs by technology center. Fields that cite each other show similar novelty–impact profiles. The authors conclude there is "no silver-bullet" measure.
- **§5.2 proposes observer-specific Bayesian surprise:** $S(D,M)=\mathrm{KL}(P(M\mid D)\,\|\,P(M))$, with reviewer-specific priors as in Teplitskiy et al. (2018).

### Shi & Evans (2023), *Nature Communications* 14:1641 [S: full text read through a summarizer; equation not rendered]
- **Expectation model:** a hypergraph embedding, which the authors call an extension of the mixed-membership SBM. Each node i has a latent vector $\theta_i$ (on the simplex) and a salience $r_i$. A combination h has rate $\lambda_h=\sum_d\prod_{i\in h}\theta_{id}\prod_{i\in h}r_i$ and count $\sim$ Poisson($\lambda_h$). Training uses SGD with negative sampling, fitting on data up to year T and predicting T+1.
- **Content and context are separate hypergraphs.** Contents: MeSH terms, PACS codes, or USPC subclasses for patents. Contexts: cited journals, or USPC classes for patents. Whether patent contexts are the patent's own classes or its cited classes is [U].
- **Novelty** = surprisal ($-\log$ model probability) of the paper's combination. Career novelty is $-\log\sum_d\prod_{i\in C}\theta_{id}$.
- **Data:** MEDLINE 19.9M papers, APS 541k papers, 6.49M USPTO patents (novelty analysis on 2.44M patents, 1976–2000). AUC for predicting next-year combinations, patents: contents 0.95, contexts 0.83.
- **Findings:** hit = top 10% cited in the same year.
  - In MEDLINE, the most surprising combinations are about 4× (context), 2× (content) and 5× (joint) as likely as random to be hits.
  - The most surprising patents are about 2× as likely.
  - Surprise comes from outsiders ("expeditions" from distant fields), but expedition novelty is n.s. for patents.
  - Nobel papers show high content novelty and low context novelty.
- **Related follow-up:** Sourati & Evans (2023, *Nature Human Behaviour*) add authors to the hypergraph ("human-aware" AI), which improves prediction of future discoveries and generates "alien" hypotheses.
- **No Shi/Evans novelty follow-ups after 2023 were found** in this search.

### Tan (2023), "The road not taken", *Organization Science* 34(1):156–175 [P]
- **Yes, the paper is about patent examination.** Its theory is that evaluating obviousness is backward-looking, so hindsight bias leads examiners to overlook counterfactuals ("teaching away"). The effect is larger in **unfamiliar** areas, where priors are weak.
- **Data:**
  - Hand-coded claim-level rejection and allowance letters from image file wrappers (PAIR) for applications numbered 10/000,001–10/099,999 (filed 2001–02); 73% were granted.
  - Each §103 rejection is matched to the examiner-cited U.S. patents (76% of §103 claims).
  - Applicant responses were searched for "teach away/against …" and read manually.
- **Base rates per claim:**
  - 71% initially rejected, although 54% are ultimately allowed. Obviousness is the most common basis.
  - §102 33.9%, §112 19.2%, §101 3.4%.
  - §103 "teach-away" 4.3% and §103 "no teach-away" 30.6%. These two cover only §103 claims matched to a U.S. patent (76% of them). The total §103 rate is not in Table 2; dividing by 0.76 implies about 46% (my calculation).
- **Results** (linear probability models, examiner fixed effects):
  - Unfamiliarity → allowed: +1.260\*\*.
  - Unfamiliarity → §103 teach-away: +0.324\* (≈ +6.8% of the mean per SD; my calculation from Tables 2–3).
  - Unfamiliarity → §103 other: n.s.
  - Unfamiliarity → §102: −0.768\* (≈ −2%/SD).
  - A teach-away objection raises ultimate allowance by 6.3 percentage points.

---

## 2. Citation- and classification-combination measures

- **Uzzi et al. (2013), *Science* [P, SOM].**
  - **Unit:** paper. **Inputs:** journal pairs among the paper's references.
  - $z_{ij}=(\text{obs}_{ij}-\mu_{ij})/\sigma_{ij}$, where μ and σ come from 10 randomized copies of the whole WoS (17.9M papers). The MCMC edge switching preserves each paper's in/out citation counts and citation timing.
  - Paper-level measures: **10th-percentile z** (tail novelty; "high" if < 0, per the SOM) and **median z** (conventionality; the "high" cutoff at the population median is [U]).
  - Hit = top 5% cited. Results are robust using the 1st–20th percentiles.
  - **For patents:** use subclass or cited-class pairs. **EX** if built on examiner codes.
- **Lee, Walsh & Wang (2015), *Research Policy* 44(3) [P].**
  - $\text{Commonness}_{ijt}=N_{ijt}N_t/(N_{it}N_{jt})$, using all journal pairs referenced by papers published in year t.
  - Paper novelty = $-\ln(\text{10th-percentile commonness})$.
  - Analytic null model, far cheaper than Uzzi's randomization.
- **Wang, Veugelers & Stephan (2017), *Research Policy* (NBER WP 22180) [P, Appendix I].**
  - A pair is **new** if it has never been co-cited since 1980.
  - $\text{Novelty}=\sum_{\text{new pairs}}(1-\cos_{ij})$, where cos is the cosine of the two journals' co-citation profiles over t−3..t−1. The main text says "weighted by cosine similarity"; use the appendix formula.
  - Excludes the 50% least-cited journals.
  - **Requires reuse within the next 3 years (XP).** Drop this filter for prediction.
  - Classes: non-novel (89%), moderately novel, highly novel (top 1% within subject category).
  - Highly novel papers have higher variance and a +36% odds of being top-1% cited over a long window, but are penalized in short windows.
- **Verhoeven, Bakker & Veugelers (2016), *Research Policy* 45(3) [P].**
  - **Unit:** DOCDB family (PATSTAT 1980–2011, EPO/USPTO/PCT).
  - **NR:** contains at least one pair of IPC **groups** (~8,000) never combined before.
  - **NTO:** a never-seen pair (focal IPC group × IPC group of a cited patent).
  - **NSO:** a never-seen pair (focal IPC × WoS subject category of cited non-patent literature).
  - About 25% of families score on at least one indicator.
  - **Validation:** 84 of 196 R&D 100 award winners (43%) score on at least one indicator, 3× the expected rate.
  - **EX:** both IPC and citations are partly examiner-generated.

## 3. Text and embedding measures

- **Kelly, Papanikolaou, Seru & Taddy (2021), *AER: Insights* 3(3) [P, NBER WP 25266 version].**
  - $\mathrm{BIDF}_{wt}=\log\frac{\#\text{patents before }t}{1+\#\text{docs before }t\text{ containing }w}$, a point-in-time IDF.
  - TF-BIDF uses the BIDF of the **earlier** patent's year. $\rho_{ij}$ is the cosine similarity, with values below 0.05 set to 0.
  - Backward similarity $BS_j=\sum_{i\in B_{j,5}}\rho_{ij}$ (**EA**: low means novel).
  - Forward similarity $FS_j^\tau$ for τ = 1, 5, 10 (**XP**). Importance $q_j^\tau=FS_j^\tau/BS_j$.
  - Breakthrough = "top fifth percentile" net of year fixed effects (WP wording). Coverage: about 9M US patents, 1840–2010.
- **Hain, Jurowetzki, Buchmann & Wolf (2022), *TFSC* 177 [P, arXiv v4].**
  - Word2Vec (300-d, window 8) trained on about 48M PATSTAT abstracts, with TF-IDF-weighted averaging and Annoy approximate nearest neighbours.
  - Pairs with cosine below 0.65 are discarded; the cutoff was chosen with domain experts.
  - $sim^{past}_i=\sum_j\mathbb{1}(-\lambda\le\Delta t_{ji}<-\tau)s_{ij}/m$ and $sim^{future}_i=\sum_j\mathbb{1}(\tau<\Delta t_{ji}\le\lambda)s_{ij}/m$, with τ = 1 (publication lag) and λ = 5. The strict bound at τ is as printed in the arXiv version.
  - Novelty = low $sim^{past}$ (**EA**).
  - Demonstrated on electric-vehicle patents. Validation is against citation and classification overlap, not expert novelty.
- **Whalen, Lungeanu, DeChurch & Contractor (2020), *JELS* 17(3) [P].**
  - Doc2Vec (300-d) on the description and independent claims of all US utility patents granted 1976–2019.
  - Released: the embeddings, cosine similarity for every citing–cited pair, the top-100 nearest neighbours of each patent, and the trained model (so new applications can be embedded).
  - Metrics, each the **minimum** cosine similarity:
    - prior-art proximity: focal patent vs each cited patent;
    - prior-art homogeneity: between pairs of co-cited patents;
    - impact proximity / impact homogeneity (**XP**).
  - Examiner citations are more similar to the citing patent than applicant citations are.
- **Shibayama, Yin & Matsumoto (2021), *PLOS ONE* 16(7) [S, PMC full text via summarizer].**
  - Each cited reference is the mean scispaCy (`en_core_sci_lg`, 200-d) vector of its title words.
  - $Novel_q$ = q-th percentile of the pairwise cosine distances among references, q ∈ {100, 99, 95, 90, 80, 50}.
  - **Validation:** a survey of 321 biomedical respondents. Title-based $Novel_{100}$ correlates r = .17 with self-reported "newness" (theory, phenomenon and material; not method) but not with "improvement". The measure also predicts top-1% citation, with an inverted U at low q.
- **Kaplan & Vakili (2015), *SMJ* 36(10) [S].**
  - LDA on abstracts of about 2,826 fullerene/nanotube patents (about 2,384 families). Reportedly, 100 topics were revised by experts.
  - A **cognitive breakthrough** is a patent among the first (within 12 months) to load above a weight threshold on a new topic. The threshold is [U].
  - Finding: topic-originating patents come from *local* search, while highly cited patents come from distant recombination.
- **Jeon, Ahn, Kim & Lee (2022), *TFSC* 174 [S, abstract only].** Doc2Vec followed by a Local Outlier Factor score on 1,877 medical-imaging patents. The score correlates with other indicators and with impact.
- **Claim-vs-prior-art and LLM methods (closest to examination).**
  - **Ikoma & Mitamura (2025)** [S]:
    - Data: 3,975 G06F applications from 2014–15 (in HUPD), taken from §102 non-final rejections. "Non-novel" = the rejected original claim; "novel" = the final allowed claim. Input = claim plus the cited paragraphs.
    - Results: few-shot GPT-4o 0.729 accuracy with the claim alone; Llama-3-70B 0.624 with the claim plus the cited text. Classifier heads are near chance on claim plus cited text.
    - **Length confound:** longer claims were more often labelled novel, so the authors resampled within length bins.
  - **PANORAMA (2025, NeurIPS D&B)** [S]: 8,143 USPTO records from 2015–24. GPT-4o-parsed first non-final rejections reach 92.5% claim-level accuracy against experts. Tasks: prior-art retrieval, paragraph identification, and 3-way §102 / §103 / allow classification. Models do better on §102 than on §103.
  - **FiNE-Patents (Knappich et al. 2026, SIGIR)** [S]: feature-level novelty from European search opinions. The authors argue that binary claim-level labels invite spurious correlations.
  - **PatentMatch (Risch et al.)** [S]: EPO search-report pairs of claim and cited paragraph, X (novelty-destroying) vs A (background); 6.26M pairs. A later study finds X and A differ in surface features.
  - **Schmitt & Denter (2024), *World Patent Information* 78:102283 (CC BY)** [S, abstract only]: tests whether *established novelty measures predict §102 rejections* and builds an ML indicator of statutory novelty. **Results were not retrieved. This is a must-read.**

## 4. Validation against expert judgment

- **Bornmann, Tekles, Zhang & Ye (2019), *J. Informetrics* 13(4) [S].** Tested against F1000Prime faculty tags ("new finding", "hypothesis"). Score U (Lee et al.'s variant of Uzzi) shows convergent validity: +1 SD gives +7.47% expected "new finding" tags. Score W (Wang et al.) does not. Sample size not retrieved.
- **Fontana, Iori, Montobbio & Sinatra (2020), *Research Policy* 49(7) [S].** 230,854 APS papers (1985–2005), validated against Nobel-linked papers and APS Milestones. Uzzi-type atypicality largely overlaps with **interdisciplinarity**. Wang-type first-appearance novelty mostly reflects citation-network structure and separates novel from non-novel papers poorly. Detailed scores [U].
- **Validation against examiner decisions is rare:** Tan 2023, Schmitt & Denter 2024, and the LLM benchmarks in §3. Expert-benchmark validations are covered with each measure above.
- **Label sources for the project:**
  - USPTO Office Action Research Dataset (Lu, Myers & Beliveau 2017): 4.4M office actions, 2008–mid-2017, about 2.2M applications [S]. Verified variables [P]: `rejection_102`, `rejection_103`, `cite102_gt1`, `cite103_eq1`, `cite103_max`, `claim_numbers` per action type, and citations flagged `citation_in_oa`, `form892`, `form1449`.
  - PANORAMA, PatentMatch, and HUPD (details [U]).

## 5. Known weaknesses

- **Circularity (EX):**
  - USPC/IPC/CPC codes are assigned by the patent office, and Fleming used *retroactive* 1996 classifications.
  - Examiner citations are the prior art the examiner relied on; Whalen shows they are systematically more similar to the citing patent.
  - Novelty built from these inputs partly encodes the examiner's own search. Use applicant citations and text instead; Tan controls for the number of subclasses in applicant citations.
- **Ex post contamination (XP):** `*_reuse`, $FS/BS$, $sim^{future}$, Wang's 3-year reuse filter, and every forward-citation construct.
- **Granted-only text:** granted claims are post-amendment. Use pre-grant publications (as-filed claims), because Ikoma's novel and non-novel labels are literally pre- and post-amendment versions of the same claim.
- **Time windows and baselines:**
  - Fleming K = 5 y; KPST τ = 5 y; Arts uses a 5-y cosine window and a pre-1980 dictionary; Wang uses 1980 and t−3..t−1; Lee uses 1 year (robust to 3).
  - The choice changes which items count as "new". Early years in any corpus are inflated.
- **Length and style:**
  - New-pair counts scale roughly with (number of keywords)², so control for word counts (Arts does).
  - Claim length predicts labels (Ikoma), and surface cues separate X from A (PatentMatch follow-up).
  - Drafting conventions by law firm and examiner matter; Tan controls for law-firm tiers.
- **Construct validity:** measures correlate weakly or even negatively and are field-specific (Foster, Shi & Evans; Fontana; Bornmann). Expect heterogeneity by art unit or technology center.

## 6. New measure ideas for §102 vs §103

1. **Single-reference anticipation score (§102).**
   - $A_i=\max_{d\in\text{prior}}\text{cov}(i,d)$, where cov is the share of claim elements disclosed by document d (decompose the claim into features, then retrieve passages).
   - Takes a **max over single documents**, unlike the sum-based $BS$ (Kelly et al.) or $sim^{past}$ (Hain).
   - Builds on Ikoma & Mitamura, FiNE-Patents, PatentMatch X citations, and Whalen's nearest-neighbour data.
   - Prediction: high A → §102. Coverage that is high only through the *union* of 2–3 documents → §103.
2. **Combination expectedness of the covering set (§103).**
   - Find the smallest set of references that covers the claim (k ≥ 2), then score how *expected* that combination is.
   - Expectedness can come from Fleming combination familiarity, Uzzi/Lee z or commonness, or Shi & Evans hypergraph probability over the references' text clusters.
   - Hypothesis: a familiar combination → §103; a surprising combination → allowance. This operationalizes "obvious = probable given K, S" (Foster, Shi & Evans).
   - The Office Action variables `cite103_eq1` and `cite103_max` give direct targets.
3. **Text-based Fleming familiarity (de-circularized).**
   - Fleming's $I_{ij}$ and $R_i$ with K = 5 y, computed over **text concepts** (Arts keywords, bigrams, or embedding clusters from as-filed applications) instead of examiner subclasses.
   - Test: does Tan's sign pattern replicate (§102 −, teach-away §103 +)?
4. **Examiner-relative (observer) surprise.**
   - Surprisal or Bayesian surprise (KL divergence) of the application under a model of the **examiner's or art unit's prior docket** (documents examined and cited before t).
   - Builds on Foster, Shi & Evans §5.2, Teplitskiy et al. reviewer priors, and Sourati & Evans "digital doubles".
   - Predicts hindsight-driven §103 when the application is unfamiliar to the examiner (Tan).
5. **Time-sliced language-model surprisal.**
   - Train or fine-tune a language model only on documents published before t (rolling).
   - Split claim surprisal into (a) out-of-vocabulary or new-term mass (analogous to `new_word`) and (b) in-vocabulary *arrangement* surprisal (analogous to `new_word_comb` or recombination).
   - **No patent precedent found.** The closest are KPST's point-in-time BIDF and the metaphor-novelty literature, which warns of frequency and training-stage confounds. Normalize by length.
6. **Content × context hypergraph surprise for applications.**
   - Following Shi & Evans: contents = claim concepts; contexts = classes of **applicant-cited** references (to avoid EX).
   - Joint surprise was their strongest hit predictor.

---

## References
- Arts, S., Hou, J., Gomez, J.C. (2021). Natural language processing to identify the creation and impact of new technologies in patent text: Code, data, and new measures. *Research Policy* 50(2):104144. https://doi.org/10.1016/j.respol.2020.104144 · data: https://doi.org/10.5281/zenodo.3515985
- Bornmann, L., Tekles, A., Zhang, H.H., Ye, F.Y. (2019). Do we measure novelty when we analyze unusual combinations of cited references? A validation study of bibliometric novelty indicators based on F1000Prime data. *J. Informetrics* 13(4). https://epub.ub.uni-muenchen.de/82164/
- Fleming, L. (2001). Recombinant uncertainty in technological search. *Management Science* 47(1):117–132. https://doi.org/10.1287/mnsc.47.1.117.10671
- Fontana, M., Iori, M., Montobbio, F., Sinatra, R. (2020). New and atypical combinations: An assessment of novelty and interdisciplinarity. *Research Policy* 49(7):104063. https://econpapers.repec.org/RePEc:eee:respol:v:49:y:2020:i:7:s0048733320301414
- Foster, J.G., Shi, F., Evans, J.A. (2021). Surprise! Measuring novelty as expectation violation. SocArXiv. https://doi.org/10.31235/osf.io/2t46f
- Hain, D.S., Jurowetzki, R., Buchmann, T., Wolf, P. (2022). A text-embedding-based approach to measuring patent-to-patent technological similarity. *Technological Forecasting & Social Change* 177:121559. https://doi.org/10.1016/j.techfore.2022.121559 · arXiv:2003.12303
- Ikoma, H., Mitamura, T. (2025). Can AI examine novelty of patents? Novelty evaluation based on the correspondence between patent claim and prior art. arXiv:2502.06316. https://arxiv.org/abs/2502.06316
- Jeon, D., Ahn, J.M., Kim, J., Lee, C. (2022). A doc2vec and local outlier factor approach to measuring the novelty of patents. *TFSC* 174:121294. https://doi.org/10.1016/j.techfore.2021.121294
- Kaplan, S., Vakili, K. (2015). The double-edged sword of recombination in breakthrough innovation. *Strategic Management Journal* 36(10):1435–1457. https://lbsresearch.london.edu/id/eprint/73
- Kelly, B., Papanikolaou, D., Seru, A., Taddy, M. (2021). Measuring technological innovation over the long run. *AER: Insights* 3(3):303–320. https://doi.org/10.1257/aeri.20190499 · NBER WP 25266
- Knappich, V. et al. (2026). Is it novel and why? Fine-grained patent novelty prediction based on passage retrieval (FiNE-Patents). SIGIR 2026. https://consensus.app/papers/details/w:387f35da-7ff1-497e-b1b8-ce281931a002/?utm_source=claude_code
- Lee, Y.-N., Walsh, J.P., Wang, J. (2015). Creativity in scientific teams: Unpacking novelty and impact. *Research Policy* 44(3):684–697. https://doi.org/10.1016/j.respol.2014.10.007
- Lu, Q., Myers, A., Beliveau, S. (2017). USPTO patent prosecution research data: Unlocking office action traits. USPTO Economic WP 2017-10. https://www.uspto.gov/ip-policy/economic-research/research-datasets/office-action-research-dataset-patents
- Lim, H., Nam, S., Na, S., Cho, J.Y., Yang, J.Y., Shin, H., Lee, Y., Kim, J., Lee, M., Hong, H. (2025). PANORAMA: A dataset and benchmarks capturing decision trails and rationales in patent examination. NeurIPS 2025 Datasets & Benchmarks. https://arxiv.org/abs/2510.24774
- Risch, J., Alder, N., Hewel, C., Krestel, R. (2020). PatentMatch: A dataset for matching patent claims & prior art. arXiv:2012.13919. https://arxiv.org/abs/2012.13919
- Schmitt, V.J., Denter, N.M. (2024). Modeling an indicator for statutory patent novelty. *World Patent Information* 78:102283. https://doi.org/10.1016/j.wpi.2024.102283
- Shi, F., Evans, J. (2023). Surprising combinations of research contents and contexts are related to impact and emerge with scientific outsiders from distant disciplines. *Nature Communications* 14:1641. https://doi.org/10.1038/s41467-023-36741-4
- Shibayama, S., Yin, D., Matsumoto, K. (2021). Measuring novelty in science with word embedding. *PLOS ONE* 16(7):e0254034. https://doi.org/10.1371/journal.pone.0254034
- Sourati, J., Evans, J.A. (2023). Accelerating science with human-aware artificial intelligence. *Nature Human Behaviour* 7:1682–1696. https://doi.org/10.1038/s41562-023-01648-z
- Tan, D. (2023). The road not taken: Technological uncertainty and the evaluation of innovations. *Organization Science* 34(1):156–175. https://doi.org/10.1287/orsc.2021.1567
- Uzzi, B., Mukherjee, S., Stringer, M., Jones, B. (2013). Atypical combinations and scientific impact. *Science* 342(6157):468–472. https://doi.org/10.1126/science.1240474
- Verhoeven, D., Bakker, J., Veugelers, R. (2016). Measuring technological novelty with patent-based indicators. *Research Policy* 45(3):707–723. https://doi.org/10.1016/j.respol.2015.11.010
- Wang, J., Veugelers, R., Stephan, P. (2017). Bias against novelty in science: A cautionary tale for users of bibliometric indicators. *Research Policy* 46(8). NBER WP 22180: https://www.nber.org/papers/w22180
- Whalen, R., Lungeanu, A., DeChurch, L., Contractor, N. (2020). Patent similarity data and innovation metrics. *Journal of Empirical Legal Studies* 17(3):615–639. https://doi.org/10.1111/jels.12261
- Zhao, Y., Zhang, C. (2025). A review on the novelty measurements of academic papers. *Scientometrics*. arXiv:2501.17456
- Cited in the body but not checked here:
  - Fleming & Sorenson (2004), peculiarity measure (via Foster, Shi & Evans).
  - Teplitskiy et al. (2018), reviewer priors (via Foster, Shi & Evans).
  - Suzgun et al., HUPD (via Ikoma & Mitamura).
  - PatentMatch follow-up, arXiv:2407.10351 (via search snippet).
