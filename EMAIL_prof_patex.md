**Subject: Project plan and a data request (PatEx)**

Dear Professor,

Here is a short summary of our plan, and one request: we need the USPTO PatEx dataset but cannot download it ourselves (details below). We would value your feedback on both.

**Framing.** Following Foster, Shi & Evans (2021), we treat novelty as surprise relative to an observer's prior knowledge. §102 (a single prior reference discloses every element of the claim) and §103 (the claim is a predictable combination of known elements) correspond to two different kinds of novelty. Our main hypothesis is that different families of measures predict them: closeness to a single prior document for §102, and familiarity of the combination for §103.

**Data.** We link the Office Action Research Dataset (Lu et al. 2017) to the HUPD text. The sample covers original utility applications filed in 2011–2012 (pre-AIA), in two IPC subclasses: A61B (medical devices) and H04W (wireless networks). That is about 27k applications. The label is the status of claim 1 at the first non-final rejection (§102 vs §103 only).

**Measures.** We replicate:
- Fleming's (2001) familiarity, including Tan's (2023) §102 result;
- atypicality;
- the Arts et al. (2021) text measures;
- an AISeer-style maximum similarity.

We add three things:
- how well the best single prior document covers the elements of claim 1, compared with the best pair of documents;
- novelty relative to the examiner's own past cases;
- how much of the variance comes from the text and how much from the examiner.

**Evaluation.** We use a temporal split grouped by patent family, a locked test set and pre-registered comparisons. We report AUROC/AUPRC with bootstrap intervals clustered by examiner. A hand audit of a sample of rejections will check the extracted labels, and we flag the dataset's issues: no allowances, possible extraction errors, continuations and non-random examiner assignment.

**A request: the PatEx dataset.** Since June 2026, the USPTO Open Data Portal (data.uspto.gov) requires a USPTO.gov account to download bulk data, and we are unable to create one. Could you provide us with PatEx (2022 release, product "ECOPAIR"), or ask someone in your group who has access? We need it for three parts of the project:
1. **Patent families for the train/test split.** The continuity files (continuations, CIPs, divisionals) let us keep each family in a single split, so that near-identical text cannot leak from training to test. For now we approximate families with identical or near-identical abstracts, which can miss related applications.
2. **A three-class label.** The office-action data contain only rejections, never allowances. The transaction records give the first action on the merits, including first-action allowances. With them we could predict allowed / §103 only / §102, instead of conditioning on a rejection.
3. **Two control variables:** foreign priority claims, which we currently approximate from HUPD metadata, and PCT national-stage entry, which we cannot identify reliably without PatEx.

We only need three files: `continuity_parents.csv`, `foreign_priority.csv` and `transactions.csv`, plus the small `event_codes.csv`. `transactions.csv` is large. If it is easier, we can send you our list of about 27k application numbers, so that only the matching rows need to be extracted. A download link or a copy on the EPFL cluster would both work for us.

**Three questions:**
1. Is claim 1 at the first action the right label for your purposes?
2. Are A61B and H04W acceptable subclasses?
3. Should the examiner-relative angle be the main contribution?

Best regards,
[Names]
