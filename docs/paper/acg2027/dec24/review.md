# Can two nearby racing states share a continuation?

**ACG 2027 research review · 24 December 2026 · Prepared for Sam Ethan Mathew**

I reviewed [the public 17 December manuscript](https://github.com/SamEthanMathew/polybot-research/tree/c266ad84d6dd7190b2991ede1cf886a698a361ee/docs/paper/acg2027/dec17), audited the three experiments completed after its cutoff, and ran additional offline interventions. See the [illustrated results](results.pdf), [literature review](literature.md) and [numerical checks](reproduce.md). The manuscript and original protocol are unchanged.

## Recommendation

**Revise before submission.** The December 17 paper has an excellent opening example and a credible experimental infrastructure. I would rate the present argument borderline. Its headline compares a score with an outcome the score was never designed to guarantee, on cases selected for leading. Its algorithm comparisons leave several possible explanations for the gains. I would not carry over the earlier internal top-paper assessment.

The strongest contribution now is a controlled experiment in which **two searches each finish, yet neither can use the other’s remaining controls**. The recording, clock, game, track and later search rule are controlled. The exchange changes which of two nearby states receives a verified continuation. Pair that result with the separate eleven-track experiment on using recordings for evaluation. This gives a game-search reader a reason to care about the distinction between reusing a plan unchanged, using it to score progress and using it as a starting point for further search.

**Recommended title** — *Can Nearby Racing States Share a Continuation? Controlled Replay Exchanges in PolyTrack.*

## The strongest new experiment

The planner evaluates an unedited second and 128 proposed edits, looking three seconds further ahead. Standard penalizes distance, heading error and lost speed as well as delay. Relaxed uses the same matched reference row and waives the distance and heading terms within 2 m and 30°. Once makes the first disputed choice using Relaxed and follows Standard thereafter. Standard and Once start together and share a proposal stream. Once they disagree, they can see different states, inputs and later choices.

I recovered the two prefixes at the end of the disputed second in all 200 Standard/Once pairs. The disagreement was in the first second for 188 pairs and the second for 12. For each available finish, I played the remaining keys on both prefixes at exactly the same tick. I held the last control beyond the tape, applied no intermediate deadlines and stopped at the starting time plus two seconds. Every observed finish had to pass the offline verifier.

**In 122 pairs both searches finished.** At exchange the median distance between their cars was **1.25 cm**, with a median heading difference of **0.103°**. The remaining controls differed in every one of these pairs. Each column below fixes a particular continuation in each pair.

| First part of lap | Standard continuation | Once continuation |
|---|---:|---:|
| Standard | 122/122 finished | 0/122 finished |
| Once | 0/122 finished | 122/122 finished |

The 244 exchanges were distinct by track, exchange tick and full combined inputs including padding. I repeated them from the two saved recordings with no proposal regeneration or saved states. One nearest-row lookup changed the tick in 4/244. Repeated position alignment changed controls in 244/244. Neither rescued a finish. This does not cover arbitrary retiming or repair.

**Use the whole denominator too.** Of 400 searches in the 200 pairs, 178 Standard and 135 Once supplied a finishing tape. There were 56 Standard-only pairs, 13 Once-only pairs and nine with neither. All 313 tapes reproduced their own times. No transferred tape finished, including all 24 that improved on the start and all 264 whose remaining controls differed from the starting lap. The 87 unsuccessful searches supply no tape. There were seven distinct Standard prefixes and 200 distinct Once prefixes by track, tick and controls. These are repeated interventions on five tracks, not 313 independent trials.

At the end of the disputed segment the median separation across all 200 pairs was 3.56 cm. The subset with two finishes is closer than the full set. Giving each available tape one row weights pairs with two finishes twice. Keep the distances and denominators tied to their populations.

| Time under identical future controls | Pairs of cars within both tolerances, per available tape | Median separation |
|---|---:|---:|
| At exchange | 313/313 | 0.023 m |
| 1 s | 301/313 | 0.124 m |
| 3 s | 260/313 | 0.618 m |
| 5 s | 133/313 | 2.535 m |
| 8 s | 28/313 | 79.614 m |

This table compares cars at the same elapsed tick. It does not query the nearest stored row. The samples are snapshots and a car can re-enter the tolerances. The time points were chosen after seeing zero finishes on the first three completed tracks. At three seconds, 224 of the 264 genuinely changed continuations also remained close. These are the subsequent verified controls, which can differ from the planner’s initial three-second lookahead. The result illustrates delayed divergence, without measuring the planner’s forecast error directly.

**Strong reviewer objection.** The long remaining distance after an opening edit makes failure plausible. The physical state includes quantities beyond position and heading, including velocity and contact. Both searches succeeded only on a subset. The exchange measures the consequence of assigning a particular verified continuation to the other state. It cannot identify a unique physical cause, show that the common planner is necessary or rule out a better controller.

## Does the horizon result survive a new panel?

On the earlier 183 improved forward jobs a single matched replay kept a gain in 157 cases at two seconds remaining, 116 at three, 58 at four, one at eight and none at ten. At ten seconds all 183 matched and 177 had a positive projected gain. There are 36 outputs with at least one reversal of the overall trend across consecutive cuts. A hard switch at three or four seconds would be an unsupported extrapolation.

I fixed the two- and eight-second cuts before measuring them on the 47 improved outputs from the new panel. The search outcomes were already known. I also checked 11 intact starts. Here the match is Single’s whole-lap nearest qualifying row, a different rule from the fixed-window score comparison. Time remaining uses the original lap’s clock.

| Time left | Eligible matches | Projected gains | Matched finishes | Matched gains | Same-clock gains | Repeated alignment gains |
|---|---:|---:|---:|---:|---:|---:|
| 2 s | 42 | 40 | 41 | 38/47 | 34/47 | 44/47 |
| 8 s | 47 | 43 | 16 | 6/47 | 2/47 | 7/47 |

All 44 matched gains across these cuts used changed future controls. Counting distinct prefixes gives 38/47 and 6/45. Among 42 outputs eligible at both cuts, 35 kept a gain only at two seconds, seven had the same gain status and none gained only at eight. Misses count as no gain in the main table.

**Winter 2 is the exception the paper needs.** All six Winter 2 outputs kept gains at eight seconds, saving 18–72 ms. Only three qualified at two seconds, and all three kept a gain. Every other track contributed zero gains at eight seconds. Summer 2, Summer 3, Summer 6 and Winter 1 yielded no improved output and hence no case here. This is a retrospective intervention on improved laps. It cannot supply an online probability of success.

## What the scoring comparison establishes

The [17 December plan](../extension/protocol.md) fixed an eleven-track comparison before the new runs. It was locally documented, with no external registration. These tracks were held out from this score contrast. Their times and fidelity were known. Each track had five paired runs with distinct streams, a single sequential planner, and one fifth of the original lap-scaled tick budget. The two arms differ only in the joint waiver of the two penalties. A failed attempt leaves the best verified time intact.

| Outcome | Standard | Relaxed |
|---|---:|---:|
| Jobs with any verified gain | 17/55 | 30/55 |
| Mean retained gain per job | 3.36 ms | 21.75 ms |
| Completed attempts | 1,360 | 1,394 |
| Finishes | 1,201 | 918 |
| Exact copies of incumbent inputs | 735 | 3 |
| Same time with different inputs | 1 | 13 |
| Slower finishes | 434 | 781 |
| Strict updates to the incumbent | 31 | 121 |
| Failed attempts | 159 | 476 |

The copy analysis is new. I reconstructed the incumbent digest after every strict update and compared it with the hash of the applied inputs through each finish. Interrupted passes consumed budget but do not enter the completed-attempt denominator. Copies are an outcome of the intervention. Removing them and comparing only the remaining attempts would change the population. This pattern supports an explanation based on departures from the reference, but cannot quantify its causal share.

The prespecified difference in retained times favours Relaxed by **18.38 ms on average**, median +3 ms across 55 pairs, with 28 wins, 23 ties and four losses. The two-sided whole-track sign-flip test gives 64/2,048 assignments at least as extreme, **p = .03125** under independent sign symmetry. The 95% percentile interval from resampling pairs within fixed tracks is [15.85, 20.75] ms. Resampling whole tracks gives a descriptive [5.33, 34.80] ms. These represent different uncertainty questions. See [individual paired results](transfer.pdf) and [sensitivity by track](../../../../results/research/acg-dec24/transfer_sensitivity.csv).

Six tracks have positive means, four have all ties and one favours Standard by 0.6 ms. All four Desert tracks favour Relaxed. No Summer track does. Winter 2 contributes 411 of 1,011 net ms. All leave-one-out estimates remain positive, from 12.00 to 20.28 ms, but omitting any positive track raises the sign-flip p-value to .0625. With seven nonzero tracks, the sign-only two-sided binomial test gives .125. It asks about direction counts, while the planned test also uses magnitudes. Keep the prespecified test and show the dependence on track composition. Do not pool with the longer, asynchronous searches.

**Practical magnitude.** Four Relaxed jobs surpassed the best lap in the frozen TAS inputs. Two Desert 5 jobs saved 5 ms beyond that lap, one Winter 2 job saved 18 ms and one Winter 4 job saved 3 ms. No Standard job exceeded the frozen best. Targets were unavailable to the planner. These comparisons cover a historical snapshot, with no claim about current records.

## What the new controls failed to establish

At the first split, Standard chose unedited inputs in 398/400 passes and 200/200 in the paired subset. Relaxed always departed. In each archived pool I excluded duplicates and unchanged inputs and ranked eligible edits by Standard. This forced rule coincided with Relaxed in **0/400**. The median number of eligible changed inputs was 84. Uniform random selection would have matched Relaxed 5.36 times in expectation. This shows different preferences. It says nothing about which preference pays off.

To test realized value without selecting successful laps, I generated **44 fresh pools** from intact states on all eleven tracks, two streams at each of six and twelve seconds remaining. Each pool contained the original second and 128 Pulse proposals. I measured two playback policies on all 4,410 finite candidates after deduplication within each pool. Another 53 distinct proposals failed the evaluation horizon. The one-time match used the score’s nearest row within ±4 seconds. Repeated alignment continued the rollout. Neither rule produced a gain for any candidate.

Relaxed edited in 3/22 and 13/22 pools respectively. I evaluated Standard, Relaxed, forced Standard and one uniformly drawn eligible edit when Relaxed edited. These last two controls copied Relaxed when it kept the original. Replanning used the same stream within a pool, 16 edits plus the unedited continuation per remaining segment and the usual search deadline. There were 90 distinct downstream runs after sharing identical choices. No gain occurred. The exact uniform averages for playback were also zero. The playback policies used a more permissive deadline than the planner. The diagnostic supports no comparative claim about completion across these policies.

**Interpretation.** Even perfect hindsight among the measured candidates would gain nothing under either playback rule. We did not replan every candidate. The little search found no gain on its subset, leaving the mechanism unresolved. This should be a short negative control or a supplementary result. Giving these ties the same interpretation as a successful equivalence test would be a mistake.

## What I would change in the December 17 paper

| Draft section | Main risk | Revision |
|---|---|---|
| Abstract and opening | A predicted gain on a selected leader partly follows from the formula. | Lead with both continuations working on their own states and failing on exchange. Give the denominator of 200. |
| Related work | Numerous adjacent examples, thin treatment of the closest score and replay precedents. | Add the shift-buffer disagreement in Gaina, the single intervention in Brausen, historical mismatch in i2LQR and the practical N splice tool. See [source notes](literature.md). |
| `3 design | Readers must reconstruct several cohorts and clocks. | Give a compact cohort table with reference, sampling, budget, unit, outcome and prospective status. Define every use of “match” separately. |
| `4.1 probes | Later time alone outperformed the proposed sensitivity measure on both evaluable starts. | Move the sensitivity threshold and its failed transfer to the supplement. Keep a one-sentence disclosure. |
| `4.2 continuation | Selected successes and leads, uneven checkpoint spacing and a shift grid spanning hundreds of dependent trials. | Keep the single +29 ms exception, report 58 leaders among 101 reaching the next checkpoint out of 161, and show the new crossed comparison. |
| `5 algorithm tournament | Multi changes more than memory. The 19/25 result weakens under track-level analysis. | Report Multi vs Single at 12/5/8 and median zero. Label the Multi vs Standard whole-track p = .1875 sensitivity. Shorten the proposal comparison. |
| `6 penalties | First disagreements happen early and nearly always force departure. | Make the planned eleven-track test the main performance comparison. Show copies, actual updates, all tracks and negative controls. |
| Discussion | Precision of timing, dependence, and reproduction boundaries affect the scope. | State that a browser bridge diverged. The verifier shares the headless engine. Others can recompute statistics without redistributing private game files or controls. |

The clock-refinement experiment belongs in robustness checks. Among the 200 paired opportunities, 84 choices changed after refining the matched time, 80 raw outcomes changed, and only 12 retained times changed. Refined Once versus Once was 6/188/6 with −0.145 ms mean. This was chosen after observing clock sensitivity and reuses 116 identical outcomes. It does not show that interpolation throughout a search would have no effect.

## The one experiment worth funding next

**Test ranking against forced departure with the real downstream planner.** Reconstruct the existing 200 paired first disagreements from their archived streams. Select the best distinct, changed, eligible segment under Standard, commit it once, then use the original 128-proposal Standard sweep. Check common histories, ordered candidate digests, equivalence classes and post-pool random state before branching. Keep failures, record all costs and verify improvements from tick zero. Use the existing Once arm as the comparator. The 200 new passes should be on the order of 3.1 billion ticks given the observed Once costs. This is an estimate and the runs have not been made.

The primary descriptive outcome would be the per-opportunity retained milliseconds of Once minus forced Standard, retaining the starting time on failure. Report wins, ties and losses by track with the five recurring seeds visible. These particular pools and Once outcomes have already been inspected. Treat the result as exploratory. A fresh prospective comparison would need new streams and replication across tracks. If the ranking wins, the result supports how the first edit is chosen on these states. If it ties or loses, lead with the controlled exchange and describe the broader score result as an effect of the complete rule.

A more ambitious follow-up would spend a fixed repair budget on the same verified donor continuations. Compare the donor as a search seed, the original lap as seed and fresh proposals. Count all simulation work. This would test whether an unusable fixed continuation still contains reusable search information. It deserves its own design. A new neural agent or broader proposal tournament would leave the present causal question unresolved.

## ACG revision plan

The [official call](https://icga.org/?page_id=4211) and [EasyChair notice](https://easychair.org/cfp/acg2027) specify an identified LNCS PDF, at most 12 pages including references, due **15 January 2027 at 23:59 AoE** (16 January at 11:59 UTC). Video games and search are explicitly in scope. The on-site meeting is in Taipei on 14–15 May. The prior [ACG proceedings](https://link.springer.com/book/10.1007/978-3-032-23657-9) provide relevant examples. No one can certify an award outcome in advance.

- **By 28 December** decide whether to include the full first-edit control after recording its design and checking the simulations. Keep the current negative diagnostic regardless of its result.
- **By 4 January** rebuild the argument around the exchange, horizon counterexample and short-budget score test. Allocate two pages to the opening and related work, two to methods, three to exchange and horizon, two to scoring, one to limits and disclosures, and two to references.
- **By 9 January** have a fresh reader reproduce the counts, inspect the paired plot in grayscale, and check every citation and the author’s data and AI disclosures.
- **By 13 January** freeze the author-approved PDF and archive. Leave two days for submission issues. Keep the simulation assets private and keep every automated run off public leaderboards.
