# Internal ACG manuscript review, round 1

**17 December 2026 UTC** · *When Can Search Reuse a Fast Racing Replay?* · 12 pages

Reviewed PDF SHA-256 `f7085e8d67fbd72afe930cb78491c0a9ae858b4ca39eb86708898e836b4ff7b6`.

I read the rendered manuscript and inspected all twelve pages before opening the corresponding sources. I had previously advised on the study design and venue. This is an internal assessment by the conference-review agent. It does not represent the organizers, referees or award committee.

## Verdict

| Question | Assessment of this version |
|---|---|
| Scientific recommendation | **Weak accept for a controlled empirical ACG paper.** The intervention, controls and reversals teach something useful about evaluating search. I would revise before submission. |
| Top-paper candidate | **Withheld in round 1.** The most interesting negative result still invites a synchronization objection. The abstract blurs the control arms, and the uncertainty discussion overlooks reuse of streams across tracks. These issues are tractable within Direction A. |
| Format and fit | **Pass for the review-copy format.** English, single blind with the author's identity and affiliation, the cited LNCS template, the expected abstract length, readable figures and twelve pages including references. |
| Publication readiness | **Revision needed.** State how the scientific record can be checked, make the declarations complete after author review, and resolve the points below. The current ongoing first-pass reconstruction has no bearing on my verification of the stored final results. |
| Author approval | The project records confirm sole authorship, affiliation, developer permission, no funding and no competing interests. The author still has to assess the scientific interpretation and wording, verify the cited work and disclosures, approve the exact submission and accept accountability. No upload or external contact occurred in this review. |

## What earns the positive recommendation

The first paragraph is unusually effective. One car reaches the same checkpoint 59 ms ahead, and three continuations yield failure, a 1.799 s loss, or a 30 ms gain. This example is traceable to [the splice records](../../../results/research/acg-audit/suffix.json). The fixed-state intervention on selected successful prefixes is stronger than an indirect argument from random perturbations. The self-replays and six unmodified bases address implementation error.

The second strong result is the difference between reaching the finish and producing an improvement under a budget. Winter 5 and Winter 3 explain two ways to finish without gaining time. Desert 1 supplies an adverse case. The single-reference control makes the paper interesting even to a reader who already knows rolling-horizon search or lap-based value functions. Keep the failed transfer, the negative memory test and the reversal.

## Strongest grounds for rejection and repairs

### 1. A real search lesson must go beyond showing that replaying old controls is fragile

Existing tools already mutate replays and restore earlier states, as the [TMInterface guide](https://donadigo.com/tminterface/what-is-bf) illustrates. [SpeedrunBench, §5.2](https://arxiv.org/pdf/2610.08076#page=9) also studies improving and merging strong traces. The manuscript needs a sharper sentence near the end of the introduction explaining what the controlled study adds. A reader can hold a successful prefix fixed to test the continuation, hold the start and worker stream fixed to test the score before memory diverges, and evaluate the eventual best result at a matched budget. This is a reusable experimental design. The paper has no comparison against an entirely reference-free planner and cannot estimate the absolute benefit of having a recording.

The strongest objection to §4.3 is that a checkpoint alignment can miss a useful constant time correction. I recommend a bounded search over integer offsets around the original checkpoint crossing, specified before execution and presented as an exploratory diagnostic. Keep the actual state and clock fixed. An interval of ±125 ms covers all observed leads up to 112 ms. A ±100 ms window is also informative with that limitation explained. Include δ = 0, retain all failures, and tabulate distinct prefixes with any finish, any gain over the base and full gain preserved. Count a prefix once even when many offsets work. Two identical-prefix groups have different original final gains (23 and 27 ms in one group, 36 and 42 ms in the other). Report full-gain retention per output or give an explicit rule for choosing the comparator. Show counterexamples if found. A best-case continuation test cannot establish the efficiency of an optimizer that would have to find that offset.

The no-intermediate-pruning audit now available in [the second splice file](../../../results/research/acg-audit/suffix_unpruned.json) leaves the central counts unchanged. Add a short sentence to rule out the checkpoint guard as an explanation. Preserve the 2 s final allowance. The two aligned half-time finishes come from one distinct prefix. At the checkpoint both slower aligned finishes are distinct. Use one consistent output denominator, then give distinct-prefix sensitivity. Explain explicitly that the splice uses the original starting lap even after a worker has updated its incumbent.

### 2. The abstract can be read as attributing a result to the wrong contrast

On p. 1, the sentence beginning “The latter” follows a comparison of multiple laps against one lap. The three five-win tracks and one five-loss track compare **Single against Standard**, a descriptive comparison. The 19/25 result compares **Multi against Standard**, the declared replication. State those comparators directly. Refer to the median completion rate and identify the same five starts under fresh seeds. The failure of Multi to beat Single leaves benefits of memory uncertain. It cannot isolate the penalty change because alignment, admissible matches and the fallback also change.

On pp. 7–9 use one name for the shared Pulse with Standard arm, or print “Pulse = Standard” in Table 2 and its caption. The heading for Pulse edits currently spans only the Single and Multi columns even though the Pulse column also uses Pulse. Say “Single improved the starting time in all 25 runs on the five starts.” State that the 135/130 result is from **Pulse with Standard, Desert 1, seed 8**. As placed, a reader could assign this to Single. Define the ratio explicitly and keep the single-run qualification.

In §5.2, a short quantitative explanation would help. Of 400 initial passes per arm, Standard finished 360 with 21 improvements and Single finished 185 with 33. Among finishes, the descriptive improvement fractions are 5.8% and 17.8%. The overall fractions are 21/400 and 33/400. Retain failures in the overall denominator and refrain from causal inference on the selected finishers. A count of initial improvements cannot predict the best eventual result on its own.

### 3. Five starts and five nominal seeds are crossed

The same worker streams, initialized as 1000 times the run seed plus the worker index, recur across tracks. See [the G1 worker initialization](../../../tools/polysim/search_g1.mjs). Pair resampling and independent within-track label permutations rely on assumptions about run-level variation. The track check is valuable, but shared streams are another possible dependence. Give the seed mapping and a concise sensitivity check. I obtained the following from [the archived pairs](../../../results/research/acg2027/pairs.csv) by averaging over the five tracks within each nominal seed.

| Mean advantage in ms | 7 | 8 | 9 | 10 | 11 |
|---|---:|---:|---:|---:|---:|
| Pulse over Key mix | 7.0 | 37.4 | 13.2 | 24.8 | 8.4 |
| Multi over Standard | 23.0 | 15.0 | 20.0 | 28.2 | 17.4 |

Both contrasts remain positive across all five seeds. A two-sided whole-seed sign flip gives .0625 for each under sign symmetry. This is an exploratory sensitivity check with five blocks. Preserve the declared decision rules. Limit the conclusion to this panel and distinguish replication over seeds from independent track replication. Keep the omitted-Winter-3 finding and the clock result, including the weaker Pulse finding.

### 4. A reader needs to see what was tuned and what can be checked

- **Pp. 3–5.** The [development log](../../research/log.md) records parameter pilots on the Summer 5 human start and a Summer 4 TAS recording. Explain how beam width and the 2 m and 30° choice were selected before the relevant benchmark. The Summer 5 track returns with a different recording. Target times informed track selection but supplied no inputs, states or stopping rule to the searches.
- **P. 5.** Clarify accounting. The 20 human jobs are separate. Of the 40 transfer jobs, 20 M1 results recur in the proposal study. The next 80 jobs comprise 55 for the proposal study and 25 for Multi. The 150 fresh runs and ten repeats complete the 300. The 25 initial Pulse controls are reused. Distinguish recorded budget ticks from worker batches still in progress when an update was logged.
- **P. 6.** Call the random-window comparator the original grid approximation to A0's sampling distribution. [The original scorer](../../../tools/score_sensitivity.py) includes 1500 ms in its length range and approximates placement on the 100 ms grid. A0 actually samples 100–1499 ms. Accepted starts are rounded and clipped, including three of the sixteen Desert 1 starts beyond the final probe point. My check with the true length range and identical rounding of the starting-lap null gave survival/lateness areas .833/.866 on human Summer 5 and .784/.819 on Desert 1. The ordering survives. Preserve the declared values and describe the approximation. Specify the lower-bound confidence level.
- **Pp. 8–9.** Initial passes in R1 are logged simulation outcomes. Only claim independent reconstruction after it completes. Give coverage, mismatches, replay checks, and any divergence if this check enters the paper. Differences in ticks per pass matter. In the full-budget comparison the denominator includes shutdown passes. Keep this distinction.
- **P. 11.** Add a truthful availability statement. Identify which numerical rows, scripts and provenance are accessible, what requires a private cache and why independent analysis and fresh simulation have different requirements. Avoid promising a public artifact unless one exists. Make clear the 15 early jobs have reconstructed provenance. The separate development results on p. 10 have very little method context. Give the training target and development setting briefly or compress those results to make room for the principal evidence.

## Readability and venue checks

The [ACG call](https://icga.org/?page_id=4211) and [linked template](https://www.overleaf.com/latex/templates/springer-lecture-notes-in-computer-science/kzwwpvhwnvfj) match the paper's central requirements. The source uses LLNCS 2.25 with T1 and the template's Times fonts. The PDF has embedded fonts, grayscale figures, captions in the expected positions, and an abstract of about 190 words. Both figures have source-level descriptions. No clipped content, unresolved citations or missing glyphs were visible. Some markers in Fig. 2a touch, particularly near +54 ms on Winter 5. Slightly greater vertical separation would help. Tables 2–3 and Fig. 2 with Table 4 interrupt sentences across pages 7–9. Reflow those sentences if possible. Page 12 currently has roughly half a page free, so substantive additions can fit without shrinking text.

The [publisher's AI guidance](https://group.springernature.com/gp/group/ai/ai-guidance-for-researchers-editors-reviewers) asks authors to describe research assistance in Methods and connect the end declaration to that section. The existing declaration is candid. Explain the analysis role in §3 more specifically and cross-reference it. The author should substantively review and revise the work, verify the evidence and confirm accountability before the final declaration is made. The [documented developer permission](../kodub-permission-request.md) addresses the project's research condition. Continue keeping automated runs off the leaderboard and game assets and private recordings out of distribution.

## Basis for this review

I inspected the PDF, source, figures, captions and evidence, compared all 300 indexed rows with local JSON reports, checked the final verification flags and update budgets, and recalculated the six fresh contrasts' counts, medians, original signed-rank values, tied-rank tails and track sign flips. The totals agree at 597,892,898,741 worker ticks and 376.68 summed job-hours. I checked the splice outcomes, initial worker records, proposal and scoring logic, and sampled the cited literature. I did not rerun the full optimization, independently replay every recording, or rely on an unfinished first-pass reconstruction. The evidence supports a focused revision. I would reassess the scientific recommendation on the revised PDF and completed checks.
