# Decision record for the replay-search experiments

Compiled 17 December 2026 for private review. Dates are in 2026 UTC. Each declaration
ID identifies the first Git revision containing its heading in `docs/research/log.md`.
Line numbers refer to that log at
`81522d328dadf1003bddf2a1678400949f2de0d9` (3 December).
Git records the sequence of entries. There was no formal preregistration. These dates
have no independent certification. Several rules reused known outcomes, as detailed below.

## Eleven comparisons

For each starting lap and seed, subtract the tested method's final verified time from the
reference time in ms. A positive difference is a win. Ties count toward the denominator and
median. Every superiority rule requires a positive median in addition to the conditions below.

- **Five pairs** require at least four wins. For A2 this applies separately on each track.
- **Ten pairs** require at least eight wins and raw p < .05.
- **Twenty-five pairs** require at least 15 wins and p < .05. S1, its ablation and S2 use raw
  p. F1 and F2 use separate Holm adjustments over three and two tests respectively.
- The original two-sided Wilcoxon signed-rank calculation omitted zeros and used the untied
  null distribution even with tied absolute differences. The 95% percentile intervals from
  10,000 paired resamples did not determine these decisions.

The six final rows share the 26 November mechanism declaration.

| ID and tested vs reference | Rule in November | Result entry | Observed outcome and decision |
| --- | --- | --- | --- |
| human · M1 vs A0 | 7 Nov `ac24f35` L978 | 7 Nov `5a55619` | 10/10 wins, +39 ms, pass |
| A2 · M1 vs A0 | 9 Nov `9d2b15e` L1152 | 10 Nov `7890e28` | Desert 1 alone passed, required 3/4 tracks, fail |
| S1 · Pulse vs M1 | 16 Nov `628f635` L1470 | 19 Nov `826b894` | 17/25, +8 ms, pass |
| ablation · Pulse vs random edits in G1 | 16 Nov `628f635` L1470 | 21 Nov `0f9f594` | 17/25, +5 ms, pass |
| S2 · Multi vs Standard | 22 Nov `3f2bba8` L1593 | 23 Nov `260cfeb` | 18/25, +11 ms, pass |
| F1-colored · Pulse vs Coloured | 26 Nov `8e17de7` L1652 | 17 Dec, local | 14/25, +2 ms, adjusted p .06073, fail |
| F1-keymix · Pulse vs Key mix | 26 Nov `8e17de7` | 17 Dec, local | 17/25, +7 ms, adjusted p .000046, pass |
| F1-solid · Pulse vs Solid | 26 Nov `8e17de7` | 17 Dec, local | 12/25, 0 ms, adjusted p .20689, fail |
| F2-standard · Multi vs Standard | 26 Nov `8e17de7` | 17 Dec, local | 19/25, +27 ms, adjusted p .01584, pass |
| F2-single · Multi vs Single | 26 Nov `8e17de7` | 17 Dec, local | 12/25, 0 ms, adjusted p .36828, fail |
| single-standard · Single vs Standard | 26 Nov `8e17de7` | 17 Dec, local | 18/25, +13 ms, descriptive only |

**Starts and reuse.** All runs used 16 workers and the same nominal budget per start,
3 billion ticks × base time / 49,815 rounded to 10 million ticks. A0 uses fixed continuation.
M1 plans forward with 128 edits per segment. Standard is Pulse with the tracking score.
Single scores against one reference and Multi against the worker's collection of completed laps.

- The 4 Nov seed-1 pilot (`d5aea22` → `211e04d`) informed the choice of 128 edits. The
  five-pair rule on the 49,815 ms Summer 5 human start was recorded on 4 Nov (`dc88add`,
  L478) and passed on 5 Nov (`93101c7`, 5/5, +44 ms). The ten-pair extension reused these
  seeds 2–6 and the five P4b M1 results. Only A0 seeds 8–12 were new. This latter subset
  also passed the five-pair rule, 5/5, +38 ms. Seeds 1, 7 and 13 are outside this comparison.
- A2 took the largest four demonstrated gaps outside Summer 5. Seeds 2–6 started from the
  slowest available TAS on Winter 3, Winter 5, Desert 1 and Summer 7. S1 added Summer 5
  TAS at 49,763 ms. Its M1 controls included 20 known A2 runs and five new runs. S1 passing
  triggered the random-edit ablation. Both it and S2 reused the same 25 S1 Pulse runs.
  Pulse reports identify `628f635`. S2's declaration cites `826b894`, the subsequent
  result revision with the same Pulse search code.
- Beam width one was chosen after exploratory work on Summer 4 TAS and Summer 5 human
  starts (16 Nov `9449c10`, `628f635`). The same development starts informed the choice
  of 2 m and 30° for Multi. The 21 Nov rule (`a273194`) preferred the larger summed gain
  between rounds one and three, breaking ties for round one. Round three won 101 to 97 ms.
  Its result and the S2 rule share `3f2bba8`.
- F1 and F2 shared six arms on the same five TAS starts, using fresh seeds 7–11. The
  declaration also specified track sign flips, leave-one-track-out tests and ten Standard
  repeats on Summer 5 TAS and Winter 3, seeds 2–6. Five repeat times matched. Repeats
  enter no superiority test. The 300 distinct searches comprise 20 human, 40 transfer,
  55 additional proposal, 25 initial Multi, 150 fresh and ten repeat runs.

## Profile tests and changes of plan

**9 Nov, 05:49 UTC.** A1 (`0e51505`, L1086) used 64 edits per 100 ms grid point in a
one-second window on the human start. It ranked the 167 previously recorded A0 acceptances
against a grid approximation to random placement, giving ties half weight. The score was the
fraction of input changes finishing within ±20 ms of baseline. Required AUC ≥ .75 with a
95% lower limit > .5 from 10,000 seed-bootstrap resamples. At 06:20, `8362030` recorded
failure, .665 [.642, .684]. The separate requirement to double the finish share via
alignment in sections 1–6 also failed (ratio 1.00).

**9 Nov, 06:24 UTC.** A2 originally depended on A1 passing. A1b (`3222501`, L1242)
allowed A2 to proceed after that failure and replaced its secondary score before the transfer runs.
The new score S counted changed inputs finishing at a different time. It was chosen after
inspecting Summer 5, where its .838 AUC was exploratory. Transfer required the same AUC
and lower-limit thresholds on ≥3/4 tracks. Only Desert 1 had acceptances (16, .790).
The other three AUCs were undefined. The location test required ≥3/4 within ±50% of
9.315 s remaining at the first forward two-second mean of S ≥5%. All four qualified
(10 Nov `7890e28`). The A2 search rule stayed unchanged.
The 17 Dec recount refined the original estimate of 16,800 changed inputs before the fifth
checkpoint to 16,780. The count finishing at a different time remained zero.

**9 Nov, 21:15 UTC.** The lap-quality test (`943105b`, L1300) excluded three inspected
laps. It used 17 further human Summer 5 laps and the Summer 5 TAS start, requiring
Spearman ρ ≥ .5 and one-sided p < .05 over 100,000 permutations. On 11 Nov `2244059`
reported ρ .273 and p .136. The conditional divergence-budget test was skipped.

**16 Nov.** A separate feedback tracker (`265889d` L1406 → `f15caf6`) had to double the
open-loop finish rate, increase the count of improvements and keep median time loss among
changed-time finishes ≤20 ms on both the human start and Winter 3 TAS. It failed on both,
so S1 omitted that arm.

## Additional Summer 5 development comparisons

These comparisons reuse M1 controls. The five- and ten-pair rules above apply.

| Comparison | Rule and outcome revisions | Decision |
| --- | --- | --- |
| E2, M1 vs retuned A0 | 6 Nov `ea2eae8` L854, merged `8a06f61` → `c873e97` | Shifts up to 5 ms, flips up to 20 ms, fewer extra edits. Known M1 seeds 2–6. 5/5, +49 ms, pass. |
| P4b, learned proposer vs M1 | 5 Nov `97cf395` L615 → 6 Nov `660c471` | New seeds 8–12. 0/5, −9 ms, fail. |
| Component B, line archive vs M1 | 7 Nov `02d8ed2` L938 → `e6445a5`. Extension 8 Nov `33a622a` L1020 → `0c801f5` | Known P4b controls. 4/5, +4 ms, pass. Adding seeds 2–6 yielded 2/5, −17 ms on that subset and 6/10, +2.5 ms pooled. Both failed. |
| Sensitivity allocation vs M1 | 9 Nov `40f5161` L1261 → 11 Nov `3e663be` | Charged profile cost, reused all ten human M1 controls. 2/10, −8.5 ms, fail. |

The P4a offline rule and result share the 5 Nov commit `e820c4c` (L562, L584).
There is no separate timestamp for that rule. Held-out workers from seed 7 gave a top-16
hit rate of 47.3% against an 18.75% threshold and positive best-of-16 gain with a 95%
interval excluding zero. The state-free check (51.5%) was exploratory. The archive's
slower-line attribution required a pooled pass plus ≥10 ms contribution in ≥6/10 lineages.
Only one qualified. The allocation proxy passed on 9 Nov (`3f19f16` → `afa76b1`).
It required ≥8.2 ms oracle gain in lookahead score and ≥50% recovered, observing
427.1 ms and 51.3%. These proxy results did not establish faster laps.

## Validation and limits of the record

- The 3 Nov roadmap (`e263e4a`) required exact finish ticks on ≥48/50 human recordings
  and byte-exact restoration. Phase 0 (`39a1997`) reported 50/50 and successful restoration.
  Browser replay diverged (5 Nov `e820c4c`). The interim standard (`97cf395`, L603) required
  replay from zero plus the game's offline verification. The 9 Nov log (`9d2b15e`) records
  37/37 TAS matches across 17 tracks. No browser verification is claimed.
- Inline provenance began 6 Nov (`b3d41dc`). The first 15 human-comparison jobs have
  retrospective manifest entries. The other 285 main jobs record provenance directly.
  The fresh round specified one revision. Of 160 jobs, 123 used `8e17de7` and 37 used
  `81522d3`, with identical search and scoring code. The 3 Dec snapshot includes 122
  fresh reports. The complete round's 17 Dec evaluation has no separate result commit
  in that snapshot.
- The 26 Nov interpretation anticipated attributing a replicated Multi gain and failed
  Multi–Single contrast to penalty removal. The manuscript narrows that inference because
  matching and fallback also changed. Failed superiority tests cannot establish equivalence.
  Exact tied ranks, label permutations, seed blocks, alternative pairings, clock and tick
  truncation, alternative probe thresholds and ranking by time are retrospective checks.
  The 17 Dec continuation, offset and first-pass plans concern archived outcomes. Their
  ordering relative to the new simulations has no independent Git timestamp here.
