# How the ACG paper changed on 2 January

The [reviewed article](https://github.com/SamEthanMathew/polybot-research/blob/28ec148/docs/research/acg-followup/paper.pdf) keeps the author's question about reusing successful plans. A reader can work through the eight trials on Desert 1 before confronting the aggregate results. The article occupies 12 LNCS pages including references, within the [ACG 2027 limit](https://icga.org/?page_id=4211). The [96-page numerical companion](../../numerical-supplement.pdf) is separate. Nothing has been submitted.

These are internal reviews by OpenAI Codex agents. Several readers worked from the PDF before seeing the other readers' findings. They used the same project, records and software. No conference evaluation, independent human replication, prediction of acceptance or author approval is implied.

## What the readers changed

| Perspective | Where the reader could get lost | What to inspect in the revised article |
|---|---|---|
| Scientist outside game search | Both saved laps already finish. Why would a planner borrow controls at all? | On pp. 1–2, imposing a common block changes the task. A and B identify the suppliers. Each row fixes the opening. Neither car interacts with another driver. |
| Game search and control | A good continuation can fail when the first action, the point of exchange or the time to recover changes. | Sections 3–4 distinguish a forecast from executed input. They describe the edit sampler, cutoffs and the separate comparisons of playback duration and placement. |
| Results and graphics | Reusing one ending, exchanging two endings and optimising with hindsight can look identical. | Fig. 1 regroups the same eight trials. Fig. 4 separates constraints from choices made in advance. The order of Own, Coin, Fast and Probe agrees with Table 2. |
| Methods and statistics | A count of successful pairs can be mistaken for a count of finishes. Repeated openings can look like independent evidence. | On p. 8, 68 pairs with at least one finish and 31 with a second give 99 individual finishes. Fresh contains 69 qualifying pairs on familiar tracks. A previous Standard opening recurs in 57 pairs. |
| ACG editorial reader | The introduction and abstract required readers to switch units. A second figure could repeat the text without clarifying the comparison. | The abstract now uses pairs throughout. Fig. 5 separates more frequent switches from paying for a search. The last two positions lead narrowly on Nine, and that lead disappears without Summer 1. |
| Independent numerical reader | Four trials instead of eight could suggest half the work. A worst margin over three repeats could be confused with a result over all four rounds. | Section 6 gives the cost of both complete evaluation and early stopping. The worst-margin result includes the original round. The Summer 7 timing example on p. 11 belongs to Five. |

## Checkpoints on main

| Revision | What changed |
|---|---|
| [893573f](https://github.com/SamEthanMathew/polybot-research/commit/893573f) | Starting point after pulling the revised introduction. The compiled draft occupied 13 pages. |
| [ea30c9f](https://github.com/SamEthanMathew/polybot-research/commit/ea30c9f) | Compared 15 published ACG chapters with the starting draft. |
| [673da3f](https://github.com/SamEthanMathew/polybot-research/commit/673da3f) | Brought the article to 12 pages, with a worked case and figures separating the outcomes. |
| [7f61ff0](https://github.com/SamEthanMathew/polybot-research/commit/7f61ff0) | Added the four-trial calculation and a graphical comparison with choices made in advance. Kept the failed prediction visible. |
| [14d42db](https://github.com/SamEthanMathew/polybot-research/commit/14d42db) | Explained the constraint, the denominator of 31 and the limits of the claim about reuse. |
| [abb76b8](https://github.com/SamEthanMathew/polybot-research/commit/abb76b8) | Compared matched stopping orders, identified the set for Summer 7 and clarified the four-round calculation. |
| [28d6e56](https://github.com/SamEthanMathew/polybot-research/commit/28d6e56) | Added the 64-figure inventory and compared the two writing profiles. |
| [28ec148](https://github.com/SamEthanMathew/polybot-research/commit/28ec148) and [eea767c](https://github.com/SamEthanMathew/polybot-research/commit/eea767c) | Aligned the displays, explained optional switches, kept the sensitivity ranges and updated the [style comparison](../../style/README.md). |

## Why the cost result changed

[The analysis](../../layouts/joint-finishes.md) uses the same eight recorded outcomes per pair. The only new comparisons were computed from those records. The adjudication of a finish and its charge are assumed to remain unchanged when a search skips or reorders other trials. The calculations are retrospective.

For the original Fresh round, 59 pairs could finish twice with unrestricted choices. Of these, 31 allowed a common ending. Requiring each opening to keep its own first block retained 30 of those 31. Choosing only the faster saved lap's ending before replanning gave 22, and retaining separate controls gave 55. These are different information and agreement conditions.

| Procedure on Fresh | Trials | Steps | Pairs with both finishes |
|---|---:|---:|---:|
| Try all options for Last | 552 | 2,189,730,980 | 31 |
| Keep the starts and try both endings | 276 | 1,681,460,782 | 30 |
| Stop once Last is decided | 236 | 988,903,928 | 31 |
| Keep the starts and stop once decided | 149 | 865,240,294 | 30 |

The last two rows try the faster ending first and test the recipient before the donor. The restricted search uses 76.8% of the steps for complete evaluation and 87.5% in the illustrated stopping order. Across all eight matched orders the latter percentage ranges from 87.5 to 90.6. On an individual pair it can exceed 100%. Winter 2 replicate 3 in the [worked counterexample](../../layouts/joint-finishes.md#stopping-once-the-joint-decision-is-known) illustrates why.

The [pair ledger](../../../../../results/research/acg-followup/layouts/joint-finishes.csv) and [order ledger](../../../../../results/research/acg-followup/layouts/joint-orders.csv) are public reductions. An independent implementation checked all 3,616 rows in the order ledger. The accompanying tests exercise every one of the 256 binary outcome tables under both saved-speed rankings and all eight orders.

## What remains with the author

The edited article's SHA-256 is `7c3a36ed0917d32baf593e8f2578972e0e6f9f4cd971d791d39bf73ee6786421`. The [review bundle](../../author-review.zip) reproduces its text and page renders from an isolated source build. The [reader checklist](../../AUTHOR-REVIEW.md) covers the underlying claims, rights, declarations and final author decisions. The [assistance record](../../AI-USE.md) describes the extent of machine assistance. The published articles and their extracted text, game assets, correspondence and private recordings are excluded from the distributed materials.
