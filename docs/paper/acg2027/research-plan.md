# Direction A publication plan

**17 December 2026 UTC · ACG 2027 · Post-mechanism analysis**

The decision for the next draft is whether the existing records support a controlled comparison of replay editing and re-planning. The primary contribution is the experiment under a fixed simulation budget. A faster reference time establishes an opportunity for improvement. It gives no guarantee of reaching that time by local search.

## Order of work

| Priority | Work | Evidence needed for completion |
|---|---|---|
| 1 | Freeze the questions, starts and comparators. Separate the leaderboard comparison, transfer to four TAS bases, the five-base proposal and score studies, and the repeat jobs. | Resolve each arm to unique run IDs, seeds, binary and track hashes, and a declaration in the [research log](../../research/log.md). Identify reused controls explicitly. |
| 2 | Check how the engine, savestates, stopping rules, edits, alignment and scoring actually work. | Match source at the experimental commits to current source. Reconcile terminology and cost claims with the implementation. |
| 3 | Recompute reported outcomes from the final verified times. Recheck the diagnostic's denominator and event boundaries. | Agreement with the original scorers, per-track contrasts and declaration outcomes. Keep any extra tests exploratory and report failed tests. |
| 4 | Audit the budget and reproducibility boundaries. | Per-run tick totals, actual overshoot, seed repeatability, headless verification and known browser limitation. Separate simulator work from wall time. |
| 5 | Prepare a compact methods section and submit it to independent conference review. | The section must let an informed reader reconstruct the two search strategies, identify the changing factor in each comparison and understand how a finish is verified. Keep policy, formatting and anonymous-data checks coordinated with the conference brief. |
| 6 | Final author review before external use. | Reconcile PDF and tables with evidence, review permissions, authorship and AI disclosure, and check the submitted version of the paper. |

No new method training or search queue is part of Direction A. Escalate a run only if an essential comparison cannot be verified from the existing evidence. Keep conference submission separate from local preparation.

**Authorship and permission.** The author confirmed sole authorship by Sam Ethan Mathew, Carnegie Mellon University, Pittsburgh, and provided a corresponding email address. The author reports that on 13 December 2026 Kodub authorised research use of PolyTrack on condition that automated runs are never uploaded to the leaderboard. Kodub provides no official agent interface. The project’s research-contact condition has been met. The permission provides no basis for redistributing game assets.

## Evidence map and audit

**The question for the paper.** When search starts with a fast verified recording, which changes to the way it continues, perturbs and scores that recording buy verified time under a fixed simulation budget? Treat a run's final verified time as the outcome. Finishing a search pass and changing the input are intermediate observations.

The [dated decisions](../../research/log.md) and [venue brief](conference-brief.md) govern scope. The following counts come from the underlying JSON reports in `runs/research` at project revision `81522d3`. Count each job once even when its output supplies multiple controls.

| Comparison | Seeds and starts | New jobs | Source under `runs/research` |
|---|---|---:|---|
| A0 fixed continuation against M1 forward search | Summer 5 leaderboard, 2–6 and 8–12 | 20 | `summer-5/phase3/study`, `summer-5/phase4/p4b`, `summer-5/seeds10` |
| Transfer of A0 against M1 | Four other tracks, slower TAS starts, 2–6 | 40 | `multitrack` |
| S1 proposal comparison and random-edit control | Five TAS starts, 2–6 | 55 | `s1/bench` supplies 25 Pulse, 25 G1 random and 5 Summer 5 M1. Reuse the 20 transfer M1 controls. |
| S2 stored-lap score | Same starts and seeds | 25 | `s2/bench` supplies Multi. Reuse 25 S1 Pulse controls. |
| Fresh comparison of proposal and score changes | Same starts, 7–11 | 150 | `mech/bench`, six arms per track and seed |
| Repeated Pulse searches | Summer 5 and Winter 3 TAS, 2–6 | 10 | `mech/replicate` paired with S1 |

The experiment on the leaderboard start is partly retrospective. The ten-pair extension reused all ten M1 outcomes and the original five A0 controls. Its five additional A0 runs supply a separate check. For transfer, the four largest spreads outside Summer 5 were fixed before that comparison. Summer 5 returns in the proposal study with a different finishing time. The [decoded controls](../../../results/research/acg-audit/start_overlap.json) for the two starts agree through the first 31,570 ms, including the checkpoint used for the timing test. Neither the source nor a replay proves who drove the leaderboard lap or how. The historical data label `human` denotes the leaderboard source only. Some parameter development used the leaderboard start on that track and a Summer 4 TAS recording. Fresh seeds on the same tracks test sensitivity to search randomness. They provide no new tracks.

**Starts and targets.** The [PolyTAS collection](https://github.com/nickita-khylkouski/polytrack-tas) is pinned in the imported metadata to revision `439b8e2900706a1cf65c934ca7898828f819648d`. The table uses the independently checked slowest and fastest recordings in `runs/tas`. Keep the positive denominator fixed when measuring the fraction of the gap closed. Allow values above one. The target never supplies controls, reference states or a cutoff to search.

| Track | Base, ms | Target, ms | Gap, ms | Nominal billion ticks |
|---|---:|---:|---:|---:|
| Summer 5, leaderboard | 49,815 | — | — | 3.00 |
| Summer 5, TAS | 49,763 | 49,577 | 186 | 3.00 |
| Winter 3 | 34,378 | 34,219 | 159 | 2.07 |
| Winter 5 | 18,306 | 18,148 | 158 | 1.10 |
| Desert 1 | 25,139 | 25,009 | 130 | 1.51 |
| Summer 7 | 31,129 | 31,029 | 100 | 1.87 |

**Verification and cost.** All 300 reports agree on final frame, final trajectory time, replay frame and successful game verification. All record 16 workers and the intended nominal budget. Final tick counts overshoot by 0.0067–0.8424% (median 0.4399%). No accepted improvement has a recorded tick above budget. Batched accounting cannot reconstruct the exact cross-worker order. The sum is 597,892,898,741 worker ticks and 376.68 job-hours. Summed job-hours are neither elapsed calendar time nor CPU time. Exclude setup, snapshots, score arithmetic and coordinator verification from tick claims.

Of 300 jobs, 285 record clean commits and one common set of game hashes, with one track hash per track. The first 15 leaderboard jobs predate embedded provenance. Use saved metadata only where present. A fresh replay can validate a recording but cannot recover the original job environment. The two commits in the fresh comparison and repeats (`8e17de7` and `81522d3`) have identical search and scoring code. G1 with random edits and M1 reach byte-identical recordings in 16 of 25 paired runs. The implementation control is useful for interpreting the proposal contrast. It adds no independent set of tracks.

## Measurement checks

1. In [the diagnostic](../../../tools/polysim/sensitivity.mjs), take a 1,000 ms window every 100 ms while leaving at least 50 ms. Draw 64 candidates per window with M1's edit count. Exclude unchanged inputs, single-tick probes and aligned continuations from the open-loop survival denominator. The simulator holds the final base keys past the recording. Abort while an outstanding checkpoint is more than 2,000 ms late and cap the finish at base time plus 2,000 ms. Among input-changing candidates count the fraction finishing within these bounds with **any nonzero time difference**. A faster finish is a subset.
2. The Summer 5 leaderboard profile at `summer-5/a1/wr.json` has 30,880 such inputs, 4,179 finishes, 2,554 ties and 60 improvements. Of 16,780 with window start before checkpoint five (26,441 ms), all 1,208 finishes tie. As an exploratory boundary check, requiring the full window to precede that checkpoint gives 1,157 finishes among 16,149 inputs, again all ties. There are overlapping windows and repeated base states. Avoid binomial precision claims.
3. [The scorer](../../../tools/score_sensitivity.py) identifies the first start whose following 2 s of grid-point survival rates average at least 5%. This statistic was chosen after the initial predictor failed on Summer 5. The time-location criterion passed on four further starts. Prediction of accepted A0 edits passed on one. The other three had no accepted edits, so their AUCs are undefined. Keep both decisions.
4. [Fixed continuation](../../../tools/polysim/bruteforce.mjs) and [forward search](../../../tools/polysim/search_m1.mjs) differ in window placement, stopping, slack and mutation count as well as continuation. The A0 loop redraws its Poisson variate every comparison. The [shared edit function](../../../tools/polysim/edits.mjs) draws once. Compare complete strategies. For the transfer rule only Desert 1 passes (five wins, median 33 ms). Winter 3 gives two wins and three ties. Winter 5 and Summer 7 give five ties each.
5. The [proposal calibration](../../../tools/polysim/diagnostics/calibrate_colored.mjs) samples 4,000 proposals per variant per base, seed 7. A fresh local check with Node v24.11.1 gives mean changed ticks of 73.0 Pulse, 73.5 Solid, 74.0 Coloured, 88.2 Key mix and 114.1 random. The November log says 72.8 for Solid. Use the reproducible script estimate and preserve the historical log. About 19% of Pulse and Solid proposals leave all input keys unchanged, compared with under 1% for Coloured. Matching mean size leaves differing tails and no-op rates.
6. [The terminal score](../../../tools/polysim/safeset.mjs) changes alignment, admissible matches and penalties. On a miss the fallback adds reference duration plus one millisecond. Multi keeps the references a worker has seen and its own replayable completed passes, incurring additional trace-building cost. Single uses the current reference. Neither ensures future feasibility. A null contrast between them cannot isolate the cost of tracking.
7. For the bounded exploratory splice analysis, fix cuts and denominator in advance. Match the half-time and checkpoint conventions explicitly. Verify each unmodified base and each finalist's own continuation. Distinguish all runs, strictly improved finalists and those with changed prefixes. Report by track, allow duplicate finals to be visible, and limit interpretation to the selected prefixes. This diagnostic requires no new search.

## Statistical and reporting decisions

Use positive paired differences in ms for faster tested arms. Check the original decisions with [the ten-pair scorer](../../../tools/score_seeds10.py), [transfer scorer](../../../tools/score_multitrack.py), [S1](../../../tools/score_s1.py), [S2](../../../tools/score_s2.py) and [fresh comparisons](../../../tools/score_mech.py). Preserve all failures. Keep the two Holm families separate. The declared SciPy procedure drops zeros and requests the exact distribution, which can differ from conditional enumeration when absolute differences tie. A separate calculation doubled average ranks and enumerated their signed sums, preserving all decisions.

| Fresh tested arm against control | Wins / ties / losses | Median, ms | Recorded Holm p | Tie-aware Holm p | Two-sided track sign-flip p |
|---|---|---:|---:|---:|---:|
| Pulse vs Coloured | 14 / 7 / 4 | 2 | .06073 | .05521 | .0625 |
| Pulse vs Key mix | 17 / 8 / 0 | 7 | .000046 | .000046 | .0625 |
| Pulse vs Solid | 12 / 8 / 5 | 0 | .20689 | .19411 | .3750 |
| Multi vs standard | 19 / 1 / 5 | 27 | .01584 | .01539 | .1875 |
| Multi vs Single | 12 / 5 / 8 | 0 | .36828 | .35341 | .5000 |

Track-level sign flips operate on the five within-track means. Twenty-five run pairs support claims conditional on these selected starts. A two-sided enumeration with five tracks has minimum attainable p of .0625. Single against standard was descriptive. Avoid treating that comparison as a third declared success. Display the track reversals and absolute gains before pooled statistics.

## Readiness checklist

- [x] Reconcile job counts, base times, targets, control reuse, parameter settings, run integrity, budgets and analytical decisions from records and code.
- [x] Draft [the methods](methods.tex) around a concrete, reproducible comparison, following the [conference brief](conference-brief.md). Attribute the [replay-editing precedent](https://donadigo.com/tminterface/what-is-bf), [correlated proposal precedent](https://arxiv.org/abs/2008.06389) and [lap-based terminal cost precedent](https://arxiv.org/abs/1610.06534). The controls borrow specific ideas from these systems.
- [x] Check the [headless replay audit](../../../results/research/acg-audit/replay.json) of 50 leaderboard laps, 37 PolyTAS laps and 300 search outputs and the [30 separate development outputs](../../../results/research/acg-audit/development.json). Under Node.js 24.11.1 all matched the recorded finish and passed the PolyTrack 0.6.3 game check. A browser bridge previously diverged. The leaderboard source alone does not establish how a lap was driven.
- [x] Check the [two suffix cuts](../../../results/research/acg-audit/suffix.json) against [replay without checkpoint pruning](../../../results/research/acg-audit/suffix_unpruned.json). All 612 rows agree. The 300 outputs and six starts reproduce their own times at both cuts. The six unedited starts also reproduce their times under both replacement rules.
- [x] Check the historical controls, calibration, scoring rules, logged costs and the 14 [related-work sources](related-work-audit.md) for the second draft. The 30 controls use 90.22 billion additional ticks including the allocation profiles. The 25 separate probe profiles use 13.32 billion logged ticks including single-tick probes and, for seven profiles, aligned replay.
- [x] Reconcile [first-pass records](../../../results/research/acg-audit/initial.csv) on the fresh seeds. The 400 paired Single and Multi outcomes agree. Standard has 360 finishes and 21 gains, Single 185 finishes and 33 gains.
- [x] Check [the 69,373 replays from tick zero](../../../results/research/acg-audit/offset_replay.json) against the saved-state timing grid. At 07:28 UTC all outcomes agreed, including all 69,359 failures within the final allowance.
- [x] Check the [retrospective matched scores](../../../results/research/acg-audit/match_counts.csv) and the reference at the last accepted update. Both scoring rules selected the same row for 161 distinct leaders. There were 157 projected gains with Single and 99 with tracking. All those rows correspond to offsets already in the grid. No matched row supplied a finishing continuation. See [the independent score check](offset-review.md).
- [x] [Reconstruct all 800 Standard and Single first passes](../../../results/research/acg-audit/first_replay_summary.csv). All 545 finishes and 255 failures matched. All finishes passed additional replay and offline verification. Standard copied the inputs on 108 of 111 ties. The exact step counts, summed reconstruction time and process CPU time are in [the audit notes](../../../results/research/acg-audit/README.md#reconstructing-the-first-pass).
- [x] **17 December 2026 · R3 factual review.** Checked all 12 pages of the [author draft](paper.pdf), SHA-256 `7425dec4a014f29c19e69af80b60409d74445b9c12b1f48a3aa589e7f4354b38`. Reconciled the comparisons, tables, captions, references, disclosures and availability statements with the evidence and packages. Independently checked the 31,570 shared Summer 5 inputs, all 800 reconstructed passes, 69,373 direct replays, matched scores and last-pass references from archived records. No new simulations were run. No material discrepancy was found.
- [x] **17 December 2026 · Final wording review.** The [revised draft](paper.pdf), SHA-256 `dd4efdd933bc81f29721dbcf3c13429a77c2cc9eb609dfb9a3937ce157743564`, accurately specifies the finish deadline on page 1 and counts distinct leading prefixes on page 7, with no other text or data changes.
- [x] Record sole authorship, contact details supplied to the manuscript lead and the developer's research authorisation as reported by the author.
- [x] Record the author's report of no funding or competing interests, and defer ORCID until supplied.
- [ ] Before external submission, complete the [author's scientific review](author-review.md), revise the text, confirm the disclosures and any planned sharing, and approve the exact version. Keep game files, player identifiers and leaderboard recordings private.
