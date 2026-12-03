# 04 — How experts assess novelty: dossier for the patent-examiner project

Research question: can patent text predict USPTO §102 (anticipation) and §103 (obviousness) rejections, and what does that say about how experts judge novelty?

Evidence tags:
- **[FT]**: full text (or the relevant section of it) was read.
- **[AB]**: abstract, landing page or official summary only.
- **[SEC]**: secondary source or search summary, not checked against the original. Treat as unverified.

---

## 0. Framing: two different dependent variables

- **Detection ("is it new?")** covers §102/§103 rejections and a reviewer's "not novel" comment.
- **Valuation ("is new good?")** is what most of the grant and peer-review literature studies: how evaluators score or fund novel work.
- **The findings do not transfer automatically.** A funding inverted-U or "novelty penalty" does not imply that examiners misclassify novel claims. The interesting question is *where* valuation-type biases leak into a detection task.
- **Ferguson & Carnabuci (2017) are the bridge.** Domain-spanning applications are granted *less* often [AB], even though spanning should make a single anticipating reference harder to find. Which rejection ground absorbs the penalty is unknown, so it is tested in H3.

## 1. Evaluators, novelty and distance

### 1.1 Grant and project selection (valuation)

- **Boudreau, Guinan, Lakhani & Riedl (2016) [FT]**
  - *Design:* evaluators were randomly assigned to proposals, giving 2,130 evaluator–proposal pairs.
  - *Distance (observer-relative):* the cosine between the proposal's MeSH vector and the evaluator's publication MeSH vector, as a percentile.
  - *Novelty (world-relative):* the share of the proposal's MeSH-term *pairs* never seen before in PubMed, as a percentile.
  - *Distance result:* closer evaluators give systematically *lower* scores. The relationship is linear: about 1 point on a 10-point scale across the whole distance range (score s.d. 2.6).
  - *Novelty result:* the relationship is non-monotonic. Scores *rise* at low novelty, and the penalty is driven by the top novelty quintile.
  - *Interaction:* the authors report "no interaction between distance and novelty". Observer-relative and world-relative novelty enter additively. This paper does **not** show that perceived novelty depends on the evaluator's knowledge.
  - *Interpretation:* bounded rationality. Close experts apply more tests and find more flaws, and established mental models are "brittle" when faced with large departures.
- **Criscuolo, Dahlander, Grohsjean & Salter (2017) [AB]:** R&D projects in a professional-services firm.
  - Funding follows an inverted-U in novelty.
  - Panel workload lowers the preference for novelty.
  - Diverse panel expertise and co-location with the applicant raise it.
- **Lane, Teplitskiy, Gray, Ranu, Menietti, Guinan & Lakhani (2022) [AB]:** two field experiments, 369 evaluators, 97 projects, 761 pairs.
  - Evaluators lowered their scores more after seeing harsher peer scores than they raised them after seeing kinder ones (a negativity bias).
  - Lower-score exposure shifted attention towards weaknesses.
  - The abstract reports no moderation by project novelty.
- **Funder-level evidence on novelty track records [AB]:**
  - *Veugelers, Wang & Stephan (ERC; NBER w30320):* applicants with a track record of highly novel work are less likely to be funded, especially early-career applicants.
  - *Ayoubi, Pezzoni & Visentin (2021):* at a Swiss funder (probably SNSF; not confirmed), novel scientists apply more often but receive lower ratings.
- **Wang, Veugelers & Stephan (2017) [AB]:** about *bibliometric indicators*, not reviewer decisions.
  - Novel papers are measured as new journal pairings, weighted by difficulty.
  - They have higher variance and more top-1% outcomes in the long run.
  - Their recognition is delayed, they appear in lower-Impact-Factor journals, and their impact falls mostly outside their home field.
- **Interdisciplinarity and category spanning:**
  - *Bromham, Dinnage & Hua (2016) [AB]:* in Australian Research Council data, the degree of interdisciplinarity correlates negatively with funding success. The mechanism was not identified.
  - *Zuckerman (1999) [AB]:* the "illegitimacy discount" for category-spanning firms. Goldfarb & Yan (2021) failed to reproduce 2 of its 3 result sets.
  - *Leahey, Beckman & Stanko (2017) [AB]:* interdisciplinarity raises visibility but lowers productivity. Secondary summaries say it is *not* mainly a review-stage penalty [SEC].

### 1.2 Journal review (mixed evidence)

- **Teplitskiy, Peng, Blasco & Lakhani (2022) [AB]: counter-evidence.** In about 20.5k *Cell* / *Cell Reports* and 6.8k IOP manuscripts, the more novel ones (atypical journal combinations) were *more* likely to be accepted. Reviewers did not disagree more about them. Caveat: late-stage selection.
- **Siler, Lee & Bero (2015) [AB]:** 946 of 1,008 submissions were rejected. The 14 most-cited were all rejected, 12 at the desk.
- **Li (2017) [AB]:** NIH reviewers in the applicant's area are *both* biased towards it *and* better informed. Expertise weakly outweighs the bias.
- **Teplitskiy, Acuna, Elamrani-Raoult, Körding & Evans (2018) [AB]:** co-authorship-network distance between author and reviewer shapes recommendations ("schools of thought").

### 1.3 Psychology of judging new ideas

- **Mueller, Melwani & Goncalo (2012) [AB]:** salient uncertainty triggers an implicit anti-creativity bias and impairs recognition of creative ideas.
- **Berg (2016) [AB]:** creators forecast others' novel ideas better than managers, who rely on convergent, experience-based judgment.
- **Guetzkow, Lamont & Mallard (2004) [AB]:** for panelists, "originality" spans approach, theory, method, data, topic, understudied area and findings. Expert novelty is a bundle of criteria, not a scalar.

### 1.4 Patent examiners specifically

- **Ferguson & Carnabuci (2017) [AB]:** domain-spanning applications are less likely to be granted. Correcting for this selection shrinks the estimated recombination→impact effect by about a third.
- **Kovács, Carnabuci & Wezel (2021) [AB]:** inventions in *high-contrast* technology categories attract more attention and citations.
  - The evidence includes minute-level USPTO **examiner search logs**, so examiner search is category-structured.
  - The outcome is attention and citations, not rejections.
- **Examiners rely on their own search:**
  - *Alcácer, Gittelman & Sampat (2009) [AB]:* examiners add about 63% of the citations on the average patent, and all of the citations on 40% of patents.
  - *Cotropia, Lemley & Sampat (2013) [AB]:* rejections rely almost exclusively on art the examiner found.
  - Rejections are therefore conditional on the examiner's search and knowledge.
- **Lemley & Sampat (2012) [AB]:** more experienced examiners cite less prior art and grant more.
- **Frakes & Wasserman (2017; NBER WP version) [FT]**
  - Less examination time leads to less search, *fewer obviousness rejections* and more grants.
  - §103 is described as "especially time intensive… even relative to novelty rejections", because the examiner must piece together several references or rely on ordinary skill.
  - The obviousness *share* of rejections falls after promotions that cut the hours available.
  - Base rates in *their WP sample*: 56% of applications get at least one §102 rejection and 72% get at least one §103 rejection.
- **Righi & Simcoe (2019) [AB]:** examiners specialise by technology even within art units, so assignment is **not random**. More specialised examiners grant less. This undermines examiner-based instrumental variables.

## 2. Novelty as expectation violation; world vs observer

- **Bavato (2022) [FT]:** a survey of novelty constructs.
  - *Two families:* **proximity** (distance to prior instances) and **frequency** (rarity of elements or combinations).
  - *Context and time:* both are defined only relative to a reference set and a point in time.
  - *Similarity is not a metric:* perceived dissimilarity violates metric axioms (Tversky), and people over-weight the *nearest exemplar* or category.
  - *Subjective vs feature-based:* only modest agreement between subjective novelty ratings and feature-based proximity.
  - *Proposal:* model novelty against "the personal frame of reference and domain knowledge of an individual evaluator". This is an open direction, citing Boudreau's distance measure.
- **Novelty vs surprise:**
  - *Barto, Mirolli & Baldassarre (2013) [AB]:* novelty means "not previously experienced"; surprise means "unexpected". They are routinely conflated.
  - *Modirshanechi et al. (2022, 2023; EPFL) [AB]:* a taxonomy of 18 surprise definitions in 4 classes: prediction, change-point, confidence-corrected and information-gain.
- **Foster, Shi & Evans (2021, SocArXiv) [AB]**
  - Things seem novel when they are *improbable given prior knowledge and the inventive search process*, so novelty is "objectively subjective".
  - Data: about 158k USPTO patents granted in 2000 and about 90k granted in 1990.
  - Fields differ in their novelty distributions and in how novelty relates to impact, so measures must be field-specific.
- **Shi & Evans (2023) [FT]**
  - *Model:* a dynamic hypergraph embedding predicts which combinations of **contents** (MeSH, PACS, USPC subclasses) and **contexts** (journals, classes) will appear.
  - *Surprise:* $-\log$ of the predicted propensity.
  - Contents and contexts are nearly uncorrelated (r < 0.1).
  - Surprising work is far likelier to be a top-10% "hit". It comes mostly from outsiders ("expedition novelty").
  - Expert F1000-type tags link content novelty to "New finding".
  - *Patents:* the most surprising patents are about 2× as likely to be hits. However, **context and expedition novelty are weaker or non-significant**, because technology fields have weak boundaries.
- **Itti & Baldi (2005, 2009) [AB]:** Bayesian surprise is $D_{\mathrm{KL}}(P(M\mid D)\,\|\,P(M))$, the belief change of a *specific observer*. It is observer-relative by construction, unlike Shannon surprisal $-\log p(D)$ under a population model.
- **Kuhn (1970), via Bavato:** novelty "emerges only for the man who, knowing with precision what he should expect, is able to recognize that something has gone wrong".
- **Operational mapping:**
  - *World-relative novelty:* surprisal under a model fitted to the whole date-restricted corpus.
  - *Observer-relative novelty:* surprisal or distance under a model fitted to the *examiner's own docket* or the art-unit corpus (the Boudreau analogue).

## 3. LLM and NLP novelty assessment (2023–2026)

### 3.1 Experts judging LLM ideas

- **Si, Yang & Hashimoto (ICLR 2025) [AB]:** blind expert reviews rated LLM ideas *more novel* than expert ideas (p < 0.05) but slightly less feasible. About 79 reviewers wrote about 300 reviews.
- **Si, Hashimoto & Yang (2025) "Ideation–Execution Gap" [AB]:** after 43 experts *executed* the ideas, the LLM ideas' scores (including novelty) fell significantly more than the human ideas' scores, and the ranking flipped.
- **Gupta & Pruthi (ACL 2025) [AB]:** experts hunting for overlap flagged about 24% of 50 LLM-generated research documents as substantially plagiarised, confirmed with the original authors.
- **Lesson:** expert novelty ratings are bounded by what the rater *recalls or retrieves*, which is observer-relative.

### 3.2 Automated novelty checking

- **SchNovel / RAG-Novelty (Lin, Peng & Fang 2024) [AB]:** 15k arXiv pairs. Heuristic: novel papers retrieve more *recent* neighbours.
- **Idea Novelty Checker (Shahid et al. 2025) [AB]:** retrieve, then facet-rerank. About 13% higher agreement with experts.
- **Afzal, Nakov, Hope & Gurevych (2025) [AB]:** 75.3% agreement with human novelty conclusions on 182 ICLR-2025 submissions.
- **Mostafa, Nguyen & Ahmadi (2026) [AB]:** 102k ICLR/NeurIPS reviews with novelty statements and scores, a ready target for H9.
- **Liang et al. (2024) [AB]:** GPT-4–human comment overlap is comparable to human–human overlap (30.9% vs 28.6% at Nature journals).

### 3.3 Patents

- **PANORAMA (Lim et al. 2025) [FT, partial]**
  - *Data:* 8,143 USPTO examination trails from 2015–2024, available on Hugging Face.
  - *Task NOC4PC:* given the claim plus the cited prior-art paragraphs, predict **§102 / §103 / allowed**.
  - *Results:* the best model reached 45.4% accuracy (Claude 3.7 Sonnet, chain-of-thought) against a 32.3% random baseline. Several models collapse onto a single label.
  - LLMs do much better at retrieving prior art and locating the relevant paragraph than at the judgment itself.
- **Ikoma & Mitamura (2025) [AB]:** claim-vs-cited-art novelty classification. Classifiers struggle; generative LLMs reach "reasonable" accuracy and give useful explanations.
- **Takeaway for the project:**
  - Humans and LLMs both work by *retrieve, then compare*.
  - The hard, norm-laden step is deciding whether the remaining differences matter.
  - That residual is where an expert's own model of novelty lives.

## 4. Legal doctrine as an explicit expert model of novelty

### 4.1 §102 anticipation

- **The rule (MPEP 2131, citing *Verdegaal Bros.*, 814 F.2d 628, Fed. Cir. 1987) [AB]:** "each and every element as set forth in the claim" must be found, "either expressly or inherently", in a **single** prior-art reference.
- **Arrangement:** the elements must be arranged as claimed (*In re Bond*). Identical wording is not required.
- **Cognitive form:** asymmetric **containment** (claim ⊆ one reference), which is nearest-neighbour proximity. It is *not* symmetric document similarity: a long reference can anticipate a short claim.

### 4.2 §103 obviousness

- **Graham v. John Deere (1966) inquiries (MPEP 2141) [AB]:**
  1. Scope and content of the prior art.
  2. Differences between the prior art and the claims.
  3. Level of ordinary skill (the PHOSITA).
  4. Secondary considerations.
- **KSR v. Teleflex (2007) [FT, quotes verified]:**
  - "The combination of familiar elements according to known methods is likely to be obvious when it does no more than yield predictable results."
  - "If a person of ordinary skill can implement a predictable variation, §103 likely bars its patentability."
  - The PHOSITA is "a person of ordinary creativity, not an automaton".
  - Teaching-suggestion-motivation (TSM) is not to be applied rigidly. "Obvious to try" can suffice.
  - Factfinders should beware "the distortion caused by hindsight bias" and "ex post reasoning".
- **Cognitive form:** **recombination familiarity plus outcome predictability.** It is an explicitly *expectation-based* standard: a combination is obvious when its result would not surprise a PHOSITA.
  - Secondary considerations act as ex-post evidence of surprise: unexpected results, long-felt need, failure of others. (Standard MPEP 716 content; not re-fetched here.)
  - §103 can rest on **one reference plus ordinary skill**, so it is not the same as "multi-reference".

### 4.3 Hindsight

- **Mandel (2006; 2007) [AB]:** mock-juror experiments, not examiners.
  - Hindsight strongly inflates obviousness judgments.
  - Jury instructions and secondary-consideration evidence do not cure it.
  - Neither TSM nor Graham resolves it.
- **Lunney & Johnson (2012) [AB]:** they re-ran the method and dispute how serious the problem is.

### 4.4 Mapping to novelty theories

| Doctrine | Novelty construct (Bavato) | Computable proxy |
|---|---|---|
| §102 | Proximity to the nearest prior instance (containment) | Maximum single-reference element coverage of an independent claim |
| §103 | Frequency or familiarity of the *combination*, plus predictability | Coverage by the union of k ≤ 3 references; co-occurrence surprisal of claim elements or CPC pairs |
| Allowed | Low coverage *and* surprising combination | Both of the above are low |

## 5. Testable hypotheses for the patent-examiner setting

Unit of analysis: **independent claim at first office action.** Application-level labels are coarse: in the Frakes & Wasserman sample, 56% of applications got a §102 and 72% got a §103 rejection, and many got both. They also mix claims of very different scope.

- **H1. §102 is a containment test** (from doctrine and Bavato's proximity family).
  - *Features:* (a) maximum single-reference claim-element coverage against date-restricted prior art; (b) symmetric whole-document cosine similarity.
  - *Support:* (a) predicts §102 well beyond (b).
  - *Refute:* symmetric similarity predicts as well or better, meaning examiners act on gist similarity rather than the legal rule.
- **H2. §103 tracks combination familiarity, not element novelty** (from KSR, Fleming 2001, Uzzi et al. 2013, Shi & Evans 2023).
  - *Prediction:* among claims without a strong single-reference match, P(§103) *falls* with the surprisal of their element or CPC-pair combinations, controlling for how novel the individual elements are.
  - *Refute:* combination surprisal adds nothing once element-level novelty is controlled.
- **H3. The spanning penalty sits in §103** (from Ferguson & Carnabuci 2017, Zuckerman 1999, Bromham et al. 2016).
  - *Prediction:* the number of, or distance between, spanned CPC sections *raises* P(§103) conditional on content surprisal, while it *lowers* P(§102), because no single reference covers the claim.
  - *Alternative:* the penalty sits in §112 or §101, which would point to a legibility problem rather than a novelty judgment.
- **H4. Examiners detect rather than value** (from Boudreau et al. 2016 and Criscuolo et al. 2017).
  - *Detection prediction:* P(any art rejection) is monotone decreasing in global novelty.
  - *Valuation-bias prediction:* an uptick in the top novelty quintile, with more §103 or §112 rejections. This would mirror the reviewer pattern (brittle mental models).
- **H5. Examiner-relative novelty** (from Boudreau et al. 2016, Bavato 2022, Itti & Baldi, Cotropia et al. 2013).
  - *Measure:* distance or surprisal of the claim relative to the examiner's prior docket, holding global novelty fixed.
  - *Prediction:* closer examiners issue *more* art rejections (they know or find the art, as close reviewers are harsher).
  - *Interaction:* the novelty × distance interaction distinguishes additive effects (as in Boudreau) from genuinely observer-relative perception.
  - *Threat:* non-random assignment (Righi & Simcoe 2019). Use art-unit × filing-year fixed effects and compare examiners within a sub-technology.
- **H6. Time and experience change the mix** (from Frakes & Wasserman 2017, Lemley & Sampat 2012).
  - *Prediction:* with less time per application (higher GS grade, just after a promotion), combination features predict §103 less well and the §103 share drops. §102 is less affected.
  - *Support:* §103 judgments are effort-limited syntheses, whereas §102 is a lookup.
- **H7. Claim scope is a rival explanation** (from Marco, Sarnoff & deGrazia 2019).
  - *Measure:* the length and count of independent claims, as scope proxies.
  - *Risk:* broad, short claims attract §102 whatever the invention's novelty.
  - *Refute "novelty":* text-novelty features add nothing beyond scope.
- **H8. Hindsight proxy** (from Mandel 2006 and the KSR warning).
  - *Prediction:* the *post-filing* diffusion of a claim's element combination (its frequency in the 1–3 years between filing and first action) predicts §103 beyond the *pre-filing* frequency.
  - *Identification is weak:* examiner search and legally valid art are confounded, so report it as suggestive only.
- **H9. Transfer to peer review** (from Teplitskiy et al. 2022, Afzal et al. 2025, Mostafa et al. 2026, Shi & Evans 2023).
  - *Prediction:* a §102/§103 decomposition learned on patents separates OpenReview "not novel: prior paper X" comments (proximity) from "incremental combination" comments (familiarity).
  - *Expected weak spot:* context and outsider features transfer *worst*, because Shi & Evans find they behave differently in patents and in science.
- **H10. Interpretable features vs LLMs** (from PANORAMA and Ikoma & Mitamura 2025).
  - *Prediction:* coverage plus surprisal features match zero-shot LLMs on the 3-way §102/§103/allowed task (LLM best is about 45%), and the LLM errors concentrate on §103.

### Design threats, applying to all hypotheses

- **Leakage:** references cited in the office action reveal the label. Build features from your *own* date-restricted retrieval.
- **No rejection ≠ novel:** a missing rejection may only mean the examiner's search missed the art.
- **Assignment:** examiners are not randomly matched to applications.
- **Data:** the USPTO Office Action Research Dataset (Lu, Myers & Beliveau 2017) covers 4.4M office actions from 2008 to mid-2017, with rejection grounds and cited art. It is no longer updated, and newer data are available through USPTO APIs.

---

## References

- Afzal, O.M., Nakov, P., Hope, T., Gurevych, I. (2025). Beyond "Not Novel Enough": Enriching Scholarly Critique with LLM-Assisted Feedback. arXiv:2508.10795. https://arxiv.org/abs/2508.10795
- Alcácer, J., Gittelman, M., Sampat, B. (2009). Applicant and examiner citations in U.S. patents. *Research Policy* 38(2):415–427. https://ideas.repec.org/a/eee/respol/v38y2009i2p415-427.html
- Ayoubi, C., Pezzoni, M., Visentin, F. (2021). Does it pay to do novel science? *Science and Public Policy* 48(5):635–648. doi:10.1093/scipol/scab031
- Barto, A., Mirolli, M., Baldassarre, G. (2013). Novelty or surprise? *Frontiers in Psychology* 4:907. doi:10.3389/fpsyg.2013.00907
- Bavato, D. (2022). Nothing new under the sun: Novelty constructs and measures in social studies. *Research in the Sociology of Organizations* 77:27–49. doi:10.1108/S0733-558X20220000077006
- Berg, J.M. (2016). Balancing on the creative highwire. *Administrative Science Quarterly* 61(3):433–468. doi:10.1177/0001839216642211
- Boudreau, K.J., Guinan, E.C., Lakhani, K.R., Riedl, C. (2016). Looking across and looking beyond the knowledge frontier. *Management Science* 62(10):2765–2783. doi:10.1287/mnsc.2015.2285
- Bromham, L., Dinnage, R., Hua, X. (2016). Interdisciplinary research has consistently lower funding success. *Nature* 534:684–687. doi:10.1038/nature18315
- Cotropia, C.A., Lemley, M.A., Sampat, B. (2013). Do applicant patent citations matter? *Research Policy* 42(4):844–854. doi:10.1016/j.respol.2013.01.003
- Criscuolo, P., Dahlander, L., Grohsjean, T., Salter, A. (2017). Evaluating novelty: The role of panels in the selection of R&D projects. *Academy of Management Journal* 60(2):433–460. doi:10.5465/amj.2014.0861
- Ferguson, J.-P., Carnabuci, G. (2017). Risky recombinations: Institutional gatekeeping in the innovation process. *Organization Science* 28(1):133–151. doi:10.1287/orsc.2016.1106
- Fleming, L. (2001). Recombinant uncertainty in technological search. *Management Science* 47(1):117–132. doi:10.1287/mnsc.47.1.117.10671
- Foster, J.G., Shi, F., Evans, J. (2021). Surprise! Measuring novelty as expectation violation. SocArXiv. doi:10.31235/osf.io/2t46f
- Frakes, M.D., Wasserman, M.F. (2017). Is the time allocated to review patent applications inducing examiners to grant invalid patents? *Review of Economics and Statistics* 99(3):550–563. NBER WP 20337: https://www.nber.org/papers/w20337
- Goldfarb, B., Yan, L. (2021). Revisiting Zuckerman's (1999) categorical imperative. *Strategic Management Journal* 42(11):1963–1992. https://ideas.repec.org/a/bla/stratm/v42y2021i11p1963-1992.html
- Guetzkow, J., Lamont, M., Mallard, G. (2004). What is originality in the humanities and the social sciences? *American Sociological Review* 69(2):190–212. https://scholar.harvard.edu/files/lamont/files/guetzkow._lamont._mallard._2004.pdf
- Gupta, T., Pruthi, D. (2025). All that glitters is not novel: Plagiarism in AI generated research. ACL 2025. https://aclanthology.org/2025.acl-long.1249
- Ikoma, H., Mitamura, T. (2025). Can AI examine novelty of patents? arXiv:2502.06316. https://arxiv.org/abs/2502.06316
- Itti, L., Baldi, P. (2009). Bayesian surprise attracts human attention. *Vision Research* 49(10):1295–1306. https://pmc.ncbi.nlm.nih.gov/articles/PMC2860069 (NeurIPS 2005 version: https://proceedings.neurips.cc/paper_files/paper/2005/file/0172d289da48c48de8c5ebf3de9f7ee1-Paper.pdf)
- KSR Int'l Co. v. Teleflex Inc., 550 U.S. 398 (2007). https://www.law.cornell.edu/supct/html/04-1350.ZO.html
- Kovács, B., Carnabuci, G., Wezel, F.C. (2021). Categories, attention, and the impact of inventions. *Strategic Management Journal* 42(5):992–1023. doi:10.1002/smj.3271
- Lane, J.N., Teplitskiy, M., Gray, G., Ranu, H., Menietti, M., Guinan, E.C., Lakhani, K.R. (2022). Conservatism gets funded? *Management Science* 68(6):4478–4495. doi:10.1287/mnsc.2021.4107
- Leahey, E., Beckman, C.M., Stanko, T.L. (2017). Prominent but less productive. *Administrative Science Quarterly* 62(1):105–139. doi:10.1177/0001839216665364
- Lemley, M.A., Sampat, B. (2012). Examiner characteristics and patent office outcomes. *Review of Economics and Statistics* 94(3):817–827. https://ideas.repec.org/a/tpr/restat/v94y2012i3p817-827.html
- Li, D. (2017). Expertise versus bias in evaluation: Evidence from the NIH. *AEJ: Applied Economics* 9(2):60–92. https://ideas.repec.org/a/aea/aejapp/v9y2017i2p60-92.html
- Liang, W. et al. (2024). Can large language models provide useful feedback on research papers? *NEJM AI* 1(8). doi:10.1056/AIoa2400196
- Lim, H. et al. (2025). PANORAMA: A dataset and benchmarks capturing decision trails and rationales in patent examination. arXiv:2510.24774. https://arxiv.org/abs/2510.24774
- Lin, E., Peng, Z., Fang, Y. (2024/2025). Evaluating and enhancing LLMs for novelty assessment in scholarly publications (SchNovel). arXiv:2409.16605; AISD 2025. https://aclanthology.org/2025.aisd-main.5
- Lu, Q., Myers, A.F., Beliveau, S. (2017). USPTO patent prosecution research data: Unlocking office action traits. USPTO Economic WP 2017-10. https://www.uspto.gov/ip-policy/economic-research/research-datasets/office-action-research-dataset-patents
- Lunney, G.S., Johnson, C. (2012). Not so obvious after all: Patent law's nonobviousness requirement, KSR, and the fear of hindsight bias. *Georgia Law Review* 47(1). https://digitalcommons.law.uga.edu/glr/vol47/iss1/3 (title from memory, not fetched; venue confirmed)
- Mandel, G.N. (2006). Patently non-obvious: Empirical demonstration that the hindsight bias renders patent decisions irrational. *Ohio State Law Journal* 67:1391. https://consensus.app/papers/details/w:c6343b17-ee91-4497-af0a-af3ff9dd0ec6/?utm_source=claude_code
- Mandel, G.N. (2007). Patently non-obvious II. *Yale Journal of Law & Technology* 9:1. https://yjolt.org/node/391
- Marco, A.C., Sarnoff, J.D., deGrazia, C.A.W. (2019). Patent claims and patent scope. *Research Policy* 48(9). https://econpapers.repec.org/RePEc:eee:respol:v:48:y:2019:i:9:26
- Modirshanechi, A., Becker, S., Brea, J., Gerstner, W. (2023). Surprise and novelty in the brain. *Current Opinion in Neurobiology* 82:102758. doi:10.1016/j.conb.2023.102758. Taxonomy: Modirshanechi, Brea & Gerstner (2022), *J. Math. Psych.*, arXiv:2209.01034
- Mostafa, A., Nguyen, T.H., Ahmadi, Z. (2026). What is novel? A knowledge-driven framework for bias-aware literature originality evaluation. arXiv:2602.06054. https://arxiv.org/abs/2602.06054
- MPEP §2131 (Anticipation). https://www.uspto.gov/web/offices/pac/mpep/s2131.html ; MPEP §2141 (Graham framework). https://www.uspto.gov/web/offices/pac/mpep/s2141.html
- Mueller, J.S., Melwani, S., Goncalo, J.A. (2012). The bias against creativity. *Psychological Science* 23(1):13–17. doi:10.1177/0956797611421018
- Righi, C., Simcoe, T. (2019). Patent examiner specialization. *Research Policy* 48(1):137–148. https://www.nber.org/papers/w23913
- Shahid, S., Radensky, M., Fok, R., Siangliulue, P., Weld, D.S., Hope, T. (2025). Literature-grounded novelty assessment of scientific ideas. arXiv:2506.22026. https://arxiv.org/abs/2506.22026
- Shi, F., Evans, J. (2023). Surprising combinations of research contents and contexts are related to impact and emerge with scientific outsiders from distant disciplines. *Nature Communications* 14:1641. doi:10.1038/s41467-023-36741-4
- Si, C., Yang, D., Hashimoto, T. (2025). Can LLMs generate novel research ideas? ICLR 2025. arXiv:2409.04109
- Si, C., Hashimoto, T., Yang, D. (2025). The ideation–execution gap. arXiv:2506.20803 (ICLR 2026 poster)
- Siler, K., Lee, K., Bero, L. (2015). Measuring the effectiveness of scientific gatekeeping. *PNAS* 112(2):360–365. https://pmc.ncbi.nlm.nih.gov/articles/PMC4299220
- Teplitskiy, M., Acuna, D., Elamrani-Raoult, A., Körding, K., Evans, J. (2018). The sociology of scientific validity. *Research Policy* 47(9):1825–1841. doi:10.1016/j.respol.2018.06.014
- Teplitskiy, M., Peng, H., Blasco, A., Lakhani, K.R. (2022). Is novel research worth doing? Evidence from peer review at 49 journals. *PNAS* 119(47):e2118046119. https://pmc.ncbi.nlm.nih.gov/articles/PMC9704701
- Uzzi, B., Mukherjee, S., Stringer, M., Jones, B. (2013). Atypical combinations and scientific impact. *Science* 342:468–472. doi:10.1126/science.1240474
- Veugelers, R., Wang, J., Stephan, P. (2022). Do funding agencies select and enable risky research: Evidence from ERC. NBER WP 30320. https://www.nber.org/papers/w30320
- Wang, J., Veugelers, R., Stephan, P. (2017). Bias against novelty in science. *Research Policy* 46(8):1416–1436. doi:10.1016/j.respol.2017.06.006
- Zuckerman, E.W. (1999). The categorical imperative. *American Journal of Sociology* 104(5):1398–1438. doi:10.1086/210178

Unverified bibliographic details:
- Siler et al.: page range.
- Uzzi et al.: DOI.
- Frakes & Wasserman: issue and pages.
- Lunney & Johnson: exact title.

These were completed from memory and should be checked before citing.
