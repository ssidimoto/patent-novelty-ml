**Subject: Project plan: predicting §102/§103 rejections and what they reveal about novelty judgments**

Dear Professor,

Below is a summary of our proposed plan. The full version, with references and a list of threats to validity, is attached as PLAN.md. We would value your feedback before we finalize the design.

**1. Framing**

Following Foster, Shi & Evans (2021), we treat novelty as surprise relative to an observer's model of prior knowledge. Patent law gives the examiner two explicit models of that kind:
- **§102 (anticipation):** a single prior reference discloses every claim element. This is a local, configurational notion of novelty.
- **§103 (obviousness):** known elements are combined with predictable results (KSR). This is a combinatorial notion.

Our central hypothesis is that the two grounds are predicted by different families of novelty measures. The test is informative either way. Either the same expert applies two models of novelty, or examiners in practice reduce both to a single "gist similarity" judgment.

**2. Data and sample**

We link three sources:
- the Office Action Research Dataset (Lu et al. 2017), for rejection grounds;
- PatEx, for application records;
- HUPD, for the text of the applications.

The sample covers original (non-continuation) utility applications filed in 2011–2012. This window is pre-AIA, falls well inside the 2008–2017 office-action data, and avoids the 2010 extraction gap.

We use two main-IPC subclasses with contrasting inventive processes, A61B (medical devices) and H04W (wireless networks), about 26k original applications before joining the datasets. We use IPC rather than CPC because HUPD's CPC field is empty for most 2011–12 filings. We avoid G06F and G06Q because of Alice, where §101 rejections can substitute for prior-art rejections.

Labels:
- **Core label:** the status of claim 1 at the first non-final rejection, coded as §102 or §103 only. We further split §103 into rejections based on one reference and on several references.
- **Upgrade (if feasible):** a three-class label at the first action on the merits (allowed, §103 only, §102). The allowances have to be rebuilt from PatEx transaction records.

**3. Dataset issues we flag** (each has a mitigation in the full plan)
- The office-action data contain no allowances.
- §103 appears in about 77% of non-final rejections.
- Extraction quality has no gold-standard measure, only 95% agreement between two methods. We will hand-audit a sample.
- About a quarter of filings are continuations, which leak near-duplicate text across splits.
- The HUPD text is the pre-grant publication, which is not always the as-filed version.
- References cited by the examiner are outcomes. We use them for evaluation only, never as features.
- Examiners are not assigned at random (Righi & Simcoe 2019).
- Our corpus lacks non-patent literature and foreign art. We will measure what share of examiner-cited references it actually covers.

**4. Measures**

Replications:
- **Fleming (2001) familiarity.** We use his formula, adapted to current classification codes. This includes Tan's (2023) within-examiner finding that unfamiliarity lowers §102 rejections. Tan's §103 result depends on "teach-away" arguments, which we cannot observe. Instead we scale up his two-stage hindsight test: unfamiliarity should raise both initial §103 rejections and later grants despite them.
- **Atypicality and peculiarity** (Foster et al.).
- **Arts et al. (2021) new words and new combinations.** Where their released files allow it, we check against a dated vocabulary of all prior US text. Otherwise we report this as a windowed variant.
- **AISeer-style maximum similarity to prior art** (Gao et al., ACL 2022), the closest ML work. It covers §102 only.

New measures:
- **(a) Doctrine-mapped coverage.** We split claim 1 into elements and measure how well the best single prior document covers them, and how well the best pair of documents does, against a placebo. A validity gate checks that the measure ranks the examiner's actual cited reference highly.
- **(b) Observer-relative novelty.** Familiarity of the claim relative to the examiner's own prior caseload and citations, compared against a placebo built from a colleague's caseload.
- **(c) Text versus examiner.** How much of the variance in §102 and §103 rejections the text explains, compared with who examines the application.

**5. Evaluation**

- **Split:** temporal, grouped by patent family. The test set stays locked and the primary comparisons are pre-registered.
- **Model ladder:** controls → literature measures → generic similarity → new measures → examiner benchmark.
- **Metrics:** AUROC/AUPRC and calibration, with bootstrap confidence intervals clustered by examiner.
- **Primary questions:**
  1. Do the literature measures predict?
  2. Do the doctrine-mapped measures beat generic similarity?
  3. Does observer-relative novelty add predictive power?

**6. Scope and generalization**

We have a two-week core version, run on the EPFL cluster. A longer version would add language-model surprisal, post-AIA data from the newer USPTO APIs, claim-level hindsight tests, and an external check on peer-review data. The peer-review analogy is: "already done in paper X" corresponds to §102, "incremental combination" to §103, and reviewer–submission distance to examiner familiarity.

Three questions for you:
1. Is claim 1 at the first action the right label for your purposes?
2. Are A61B and H04W acceptable subclasses?
3. Should the examiner-relative angle be the main contribution?

Best regards,
[Names]
