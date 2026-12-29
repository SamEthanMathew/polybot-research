# Final internal ACG review, round 3

**17 December 2026 UTC** · *When Can Search Reuse a Fast Racing Replay?* · Sam Ethan Mathew

The [final sign-off](#final-sign-off-on-the-wording-revision) covers the current [12-page PDF](paper.pdf) and its packages. The detailed review below covers the previous round 3 PDF with SHA-256 `7425dec4a014f29c19e69af80b60409d74445b9c12b1f48a3aa589e7f4354b38`. I read and visually inspected every page, then examined the manuscript source, numerical evidence and underlying reports. I previously advised on the controls and reviewed the [first](review-r1.md) and [second](review-r2.md) drafts.

| Previous revision archive | SHA-256 |
|---|---|
| `paper-source.zip` | `7a30b5222669aa914e94c96b00afd79f129ea780d50544de0d220145623c44ef` |
| `replication.zip` | `3772c18eb901834b80ba6e5338eaf812a81a98ca9bc7b29672aedd576182ff55` |

I rechecked both archives after the source package moved the spare bibliography and figure descriptions into `generated/`. This leaves the active bibliography to be regenerated during an edit. The packaged TeX, BibTeX, class, style and figure files match the manuscript directory. The reviewed PDF and numerical archive are unchanged.

## Verdict on the reviewed file

| Question | Judgment |
|---|---|
| Scientific recommendation | **Strong accept.** The study supports a specific, useful conclusion about evaluating replay-based game search. I found no scientific issue requiring another experiment or blocking the paper's central claims. |
| Top-paper consideration | **Yes. I would shortlist this exact manuscript for a top-paper award on scientific merit.** Its strongest features are the directly tested gap between a favorable match and usable controls, the genuine counterexample after retiming, and the comparison of scoring methods before and after search histories diverge. |
| Conference fit and presentation | **Pass.** The paper fits ACG's game-search and empirical game-analysis topics. The English PDF identifies the author, uses the LNCS format and stays within 12 pages including the 14 references, as required by the [ACG call](https://icga.org/?page_id=4211). The abstract is about 197 words. I saw no clipping or unresolved citations. Fonts are embedded, the four tables and two grayscale figures are legible, and both figures have descriptions in the source. |
| Author and submission status | **Human approval pending.** This is an internal recommendation by the conference-review agent. It cannot represent an ACG review, establish a ranking against unseen papers, guarantee acceptance or authorize submission. |

## Why the evidence warrants the shortlist

The paper asks a practical question that extends beyond racing. A stored trajectory can suggest an attractive outcome from a nearby state. Does it also give the actions needed to realize that outcome? Replay editing, trajectory branching, and prior-lap costs have precedents, including [Incremental](https://sai-moen.github.io/TMInterface-AS-SaiMoen/distributions/incremental.html), [SpeedrunBench §5.2](https://arxiv.org/pdf/2610.08076#page=9) and [Rosolia and Borrelli](https://arxiv.org/abs/1901.08184). This paper's distinctive contribution is the controlled test of both uses of a replay, followed by a comparison of the best verified times under a simulation budget.

**Matched rows.** I recomputed the scores on all 161 distinct leading prefixes from [the checkpoint records](../../../results/research/acg-audit/matches.json). Tracking and Single selected the same row in every case. The row was within 1 ms of the original checkpoint time. Single projected an improvement in 157 cases and tracking in 99. Following the matched controls unchanged never finished by the original finish time plus 2 s. The opening example also checks out. At a distance of 0.407 m, the two projected gains round to 59 and 17 ms. Dynamic position alignment lost 1,799 ms, while the successful continuation gained 30 ms. The paper correctly separates this retrospective diagnostic from calibration on actual candidate endpoints. Selecting prefixes that are ahead favors low projected times by construction.

**Alternative timing.** I joined the two independently generated outcome arrays by prefix identifier and checked all 401 offsets per case. The 173 cases comprise 164 distinct improved forward prefixes, three changed fixed-editor prefixes and six intact controls. The saved-state and full-from-start results agree on **69,373 of 69,373** trials, including 69,359 nonfinishes. Of the 14 finishes, only three came from forward prefixes. Each was on Desert 1. The −10 and +7 ms offsets lost 383 and 351 ms respectively. A +20 ms offset saved 29 of the original 91 ms. This exception yields one partial gain among 161 distinct leading prefixes. The repeated evaluation checks the same observations and adds no independent search trials.

**Reference actually used by search.** A serious alternative explanation was that the intervention restored an obsolete reference. I checked the final accepted update, prior incumbent times and the corresponding worker-pass records for the 179 changed forward outputs at the checkpoint. Among leading outputs, 37 used the original start as that pass's reference, covering 28 distinct prefixes. Across the grid these yielded one finish, 383 ms slower. The more restrictive subset with only one accepted update covered 23 distinct prefixes and had no finishes. These nested checks address reference drift directly. The larger cohort still measures reuse of the starting lap.

**Initial passes and full searches.** All 800 [reconstructed Standard and Single outcomes](../../../results/research/acg-audit/first_replay.json) agree with their logs, including 545 verified finishes and 255 failures. Multi agrees with Single in all 400 initial logged outcomes. Multi was not independently reconstructed in this check. Standard copied the starting inputs in 108 of its 111 tied finishes, including all 70 ties on Winter 5. This makes the danger of optimizing completion concrete. At equal initial pass counts the two methods consumed 6.16 and 6.02 billion ticks. The full-budget comparisons answer a separate question. Multi beat Standard in 19 of 25 pairs by a median 27 ms, while superiority over Single was unestablished. The Desert 1 reversal and the weaker elapsed-time result for the proposal comparison are both preserved.

## Robustness and remaining limits

I verified all four [delivery checksums](SHA256SUMS), both ZIP integrity checks and both internal manifests. The table and figure files match across archives. I compared the hashes and final verification records of all 300 main jobs with the local reports. Their total was 597,892,898,741 worker ticks. I recalculated the six fresh contrasts' pair differences, median intervals, original signed-rank results and the two Holm families, and checked the seed and track sign flips. I also checked the program hashes for the added diagnostics. I reviewed completed simulations from their records and did not run new simulations.

The source-based labels, 31,570 shared Summer 5 inputs, exposure to targets, failed transfer and limits on causal interpretation address my previous concerns. Five selected tracks and five recurring seeds remain the main limit on inference. Omitting Summer 5 leaves a +31 ms median for Multi over Standard. Omitting Winter 3 weakens the original unadjusted test to .113. The whole-track sign flip gives .1875. The evidence supports the fixed-panel result and a reusable evaluation method. The study cannot establish general superiority, isolate a penalty-only mechanism, or guarantee browser equivalence.

## Before submission

No further scientific revision is essential to this recommendation. My suggestion to clarify the abstract's time allowance was addressed in the revision below. If the author chooses to share the numerical evidence, update the availability paragraph with the actual access route and preserve the exclusions for recordings, player identities and proprietary assets.

The human author must substantively assess and revise the paper, verify the analysis and references, review the extent of AI assistance, and approve the exact final submission. The [author checklist](author-review.md) and [Springer Nature guidance](https://group.springernature.com/gp/group/ai/ai-guidance-for-researchers-editors-reviewers) address these responsibilities. Add an accurate accountability statement only after completing that work. Confirm originality and absence of simultaneous submission. No paper was submitted and no external communication was made during this review.

## Final sign-off on the wording revision

**Scientific recommendation — strong accept. I would shortlist this exact manuscript for a top-paper award.** Both changes improve precision and leave the evidence, interpretation and limits intact. The 12-page PDF continues to pass my format and presentation checks.

| Current file | SHA-256 |
|---|---|
| [paper.pdf](paper.pdf) | `dd4efdd933bc81f29721dbcf3c13429a77c2cc9eb609dfb9a3937ce157743564` |
| [paper-source.zip](paper-source.zip) | `0c0988e31e700ff299280de32a108fbad559b2440a1a807b07a45310e4c69902` |
| [replication.zip](replication.zip) | `3772c18eb901834b80ba6e5338eaf812a81a98ca9bc7b29672aedd576182ff55` |
| `submission.txt` | `45d5897cbaf6a1ad637aa51f0808d632cb14c01c596021ee35c87040c86d0aeb` |
| [SHA256SUMS](SHA256SUMS) | `9e07d69d41cfb6eb4adde1d86745bccebc296ec2c2e5a9a53444d08d55c48357` |

I compared all 12 rendered pages and visually inspected the only two that changed. The 200-word abstract on page 1 sets the deadline at the starting lap's time plus two seconds. Page 7 now makes clear that the counts concern distinct leading prefixes. I verified the revised submission abstract, all four delivery checksums, both ZIPs and their internal manifests. The numerical archive remains byte-identical to the previous version.

*Signed off by the internal conference review agent, 17 December 2026 UTC.* Human author review and approval remain pending. This internal judgment carries no authority to submit or decide on behalf of ACG.
