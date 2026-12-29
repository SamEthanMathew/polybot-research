# Internal ACG manuscript review, round 2

**17 December 2026 UTC** · *When Can Search Reuse a Fast Racing Replay?* · 12 pages

Reviewed PDF SHA-256 `6d7b13d44ee6fac80d70b6139c1e8bd20fee65719d06acbaa10100859cdf710a`.

I read the PDF and inspected all twelve rendered pages before checking the manuscript sources, the preview numerical archive and the [first review](review-r1.md). I had previously advised on the design and requested a timing sensitivity. This is an internal scientific judgment by the conference-review agent. It carries no authority from ACG or Springer.

## Decision on this PDF

| Dimension | Verdict |
|---|---|
| Scientific merit | **Strong accept** as a controlled empirical game-search paper. |
| Top-paper potential | **Yes. I would shortlist it for top-paper consideration.** The controlled timing test, its informative exception, the scoring controls and the contrary track results together justify that judgment. I cannot rank it against unseen submissions or predict an award. |
| Venue and review-copy format | **Pass.** The topic, English, identified sole author, affiliation, corresponding email, LNCS presentation and 12 pages including references satisfy the published [ACG call](https://icga.org/?page_id=4211). The abstract is about 186 words. All plots and tables are legible. |
| Submission readiness | **Author draft.** The two additional audits are still pending in this version. The private package is a preview. The author must review, revise, verify and approve the final manuscript and disclosures before submission. |

## Why the recommendation changed

The central lesson is specific enough to test in another game. Keep the successful prefix fixed to test a continuation, compare scores before search histories diverge, then compare the best verified outcome at a matched simulation budget. This permits three different questions about a recording to be answered without treating pass completion as the objective.

The strongest result is on p. 7. A single restart at a checkpoint can fail for an arbitrary timing reason. The new study gives the original input stream **401 chances per retained prefix**, from 200 ms early to 200 ms late, removing intermediate checkpoint deadlines. Among the 161 distinct leading forward prefixes, exactly one offset for one prefix yielded any improvement. The Desert 1 exception saves 29 ms of a 91 ms gain. A0 retained some gain for all three of its eligible prefixes at the original absolute clock. The study makes a bounded claim about selected states and a specified family of continuations, and the exception makes that bound credible. There is no inference that searching the offsets online is economical.

The score experiment supplies a second, independent reason to care. Standard and Single yield 21 and 33 improvements in 400 first passes apiece even though the finish counts are 360 and 185. Their finishers are different populations. Table 4 retains failures and separates a batch of 16 workers from a full run. Winter 5 ties, Winter 3 slow finishes and the Desert 1 reversal distinguish outcomes that a single completion statistic misses. The replicated Multi versus Standard gain is appropriately separated from the failed test for a further benefit from retaining more laps.

The revision resolves the main objections in round 1. The abstract now names the tracking comparator. Tables 2–3 explain the shared control. Development choices, previous exposure to targets, control reuse, the grid approximation, timing allowance, shared worker streams and the failed predictions are explicit. Seed-level sensitivity is particularly important because the same stream indices recur across tracks. Both positive effects have positive means in all five seed groups. The two-sided sign-flip result of .0625 makes the limited resolution visible.

## Novelty and strongest remaining objection

[Incremental](https://sai-moen.github.io/TMInterface-AS-SaiMoen/distributions/incremental.html) already checks synchronization after a replay edit. [PolyTrack TAS tooling](https://github.com/taco-jpg/polytrack-tas) supports branching. [SpeedrunBench §5.2](https://arxiv.org/pdf/2610.08076#page=9) already tests improving and merging strong traces. [Jia et al.](https://arxiv.org/abs/2611.25347) diagnose search and scoring failures in visual world models. [Rosolia and Borrelli](https://arxiv.org/abs/1901.08184) exploit earlier laps in predictive control. These precedents rule out broad novelty claims for editing, stored-lap costs or questioning a score.

What I find distinctive is the joint test of continuation reuse and scoring on successful, replay-verified racing inputs, with direct evidence of how easily completion can mislead. The game engine evaluates both the search and the final input. The first-pass study changes the scoring rule and allows subsequent proposals to diverge. It cannot diagnose the cause of every failed candidate. The existing limits on causal interpretation are warranted.

A skeptical reader can still point to one game, five selected starts, repeated seed labels, state-dependent stopping and a large contribution from Winter 3. The evidence supports a diagnostic protocol and observations on the measured panel. A claim about typical performance on unseen tracks, a penalty-only mechanism or a benefit over reference-free search would require a different experiment. I would keep the paper within its present scope.

## Priorities for the final revision

1. **Make the Summer 5 overlap explicit.** The leaderboard and TAS starts have identical retained input hashes through checkpoint five at 26.441 s. A separate comparison of the decoded controls by the manuscript team places the first differing action at tick 31,570. Use that longer figure once captured in the evidence. Label the cohort by source, such as “leaderboard,” because replay verification establishes timing but cannot certify human play. This overlap leaves the 164 changed forward prefixes distinct. As a descriptive check, omitting Summer 5 leaves Multi versus Standard with 15 wins, one tie and four losses in 20 pairs, median +31 ms. Keep the less favorable omission of Winter 3 beside it.
2. **Define the unit of the timing comparison in the prose.** Specify that a distinct case fixes the start, checkpoint crossing tick and retained input bytes. The six intact controls use their own suffixes. Offset zero starts from the recorded checkpoint, while minus the lead recovers the original absolute clock. State that the grid was an exploratory follow-up to the two original replacements. There is no need for a p-value on 69,373 deterministic trials.
3. **Sharpen the conclusion.** Name the observed result in the last paragraph. Even with a timing choice made in hindsight, the original controls retained a gain on only one of 161 leading prefixes. A scoring rule using a recording could still improve budgeted times. The practical recommendation is to test continuation reuse, report completion and gain separately, and compare a memory against a single-reference control.
4. **Minor typesetting.** Table 4 interrupts a sentence across pp. 9–10, leaving a binomial coefficient at the head of the resumed prose. “252 assignments per track” is clearer. Several reference URLs wrap within names or identifiers. Prefer breaks at punctuation if practical. Keep the existing margins, type size and figure scale.

## What the two planned checks can add

Only add these statements after the corresponding checks match completely. On any mismatch, investigate and report its scope before reusing the affected finding.

- **Timing grid.** A second implementation without saved states reproduced all 69,373 outcomes from tick zero, including 69,359 failures to finish within the limit. The 14 finishes passed the game's offline checker. This tests false negatives from snapshot restoration. Count the original cases once.
- **First passes.** A reconstruction from the original seeds matched 800 Standard and Single outcomes, including 255 failures. All 545 returned laps passed fresh replay and offline verification. Multi's agreement in the logs remains a separate observation. The 800 worker passes form 400 matched pairs, with unequal step counts. Any measured reconstruction CPU time belongs outside the 300 main jobs.

## Evidence and publication checks

I checked the outer and internal SHA-256 manifests for the source and numerical ZIPs, matched the four table files and two figures across packages, and verified the offset program, plan and input hashes. From the archived outcomes I counted 173 continuation cases with 401 offsets each, six intact finishes, five A0 finishes and three forward finishes. I confirmed equality of all 612 original and unpruned replacement records. I recalculated the six fresh comparisons’ win, tie and loss counts, median intervals, signed-rank results and seed means. The 300 searches sum to 597,892,898,741 worker ticks and 376.68 summed job-hours. I did not simulate any trials during this review.

The private numerical ZIP's documented complete check requires `first_replay.json` and `offset_replay.json`, both absent from the preview as expected. Regenerate the package and run its complete strict verification on the packaged data before handoff. The package supports numerical reanalysis. Repeating the simulation requires the private recordings and game assets.

The manuscript identifies its use of Codex in §3 and the end declaration. The [publisher's guidance](https://group.springernature.com/gp/group/ai/ai-guidance-for-researchers-editors-reviewers) reserves scientific judgment and accountability for human authors. Sam Ethan Mathew must substantively assess and revise the argument, verify analyses and references, confirm the extent of AI assistance and add an accurate accountability statement once those actions are complete. Confirm originality and absence of simultaneous submission on the final copy. Research permission, no funding and no competing interests are recorded. No external communication or submission was made.
