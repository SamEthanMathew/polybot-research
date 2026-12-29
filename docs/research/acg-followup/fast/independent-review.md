# Independent review of the fastest-reference study

29 December 2026 UTC · Internal numerical and scientific review

**The primary prediction held. The proposed selection rule lost to the simpler baseline.** The distinction belongs in the paper. Even with hindsight, sharing the last block allowed 99 finishes, 23 fewer than keeping each opening's own window. The result supports a claim about the relative difficulty of sharing different parts of a plan. It gives no reason to replace two working plans merely to impose agreement.

## Prospective predictions

I checked the [protocol](protocol.md) against the four closed public ledgers, the [frozen decisions](../../../../results/research/acg-followup/fast/decisions.json) and the [report](report.md). The [independent auditor](../../../../tools/acg_fast_audit.py) reconstructed the labels from the 2,332 guarded starts, checked the schedules and eligibility, calculated both choices from pre-search observations and enumerated the possible assignments in absolute supplier coordinates. The projected winning sets and enumeration agreed.

| Question | Result on 69 pairs and 138 receiving openings | Assessment |
|---|---|---|
| Can more openings finish if the last block must agree than if the first must agree? | Last 99, First 75. Last gained in 24 pairs, tied in 45 and lost in zero. | Supported. The difference was +17.39 percentage points, +15.95 with equal layout weights and +17.57 with equal Standard-opening weights. |
| Will the two probes select a better ending than the faster saved lap? | Probe 82, Fast 88. They chose different endings in 36 pairs. Probe gained in 6 pairs, tied in 52 and lost in 11. | Reversed. The difference was −4.35 points, −4.94 with equal layout weights and −5.51 with equal opening weights. |
| Will a fair choice of ending after each own first block exceed the First ceiling in expectation? | Each fixed supplier gave 83 finishes. The expected total was 83 against 75. | Supported. The exact fair-coin distribution put 99.6637% of decision vectors above 75. This probability describes random choices on fixed cases. |

Both openings had at least one successful window in 59 pairs. Among those, 31 could share the last block, seven the first and seven the entire window. Free gave 127 finishes, Both 75. Every whole-window conflict was already present on the first block. Neither block was identical across the two saved laps in any eligible pair. Every early stop remained in its assigned cell.

## Selection and scope

Of 112 scheduled pairs, 70 produced two verified solutions. One Winter 5 pair had no disagreement. All 69 retained pairs were nearby without a proximity filter. Whole continuations gave 138 own finishes and zero exchanges by the starting time plus two seconds. The four shorter assignments followed by replanning used the tighter 300 ms allowance.

The 69 pairs span 12 of 14 familiar layouts and only 18 distinct track-specific Standard openings. Summer 7 and Winter 3 supplied no eligible pair. Last exceeded First on both original groups of tracks, 27 to 19 and 72 to 56. Probe trailed Fast in both, 19 to 24 and 63 to 64. Keep the [matched-layout comparison](coverage-note.md) supplementary. Its plan followed generation. References, deadlines, streams and eligibility changed together, precluding a causal attribution to reference speed.

## Work and verification

| Rule | Finishes | Faster than saved | Sum of positive gains, ms | Charged steps |
|---|---:|---:|---:|---:|
| Own | 122 | 33 | 1,547 | 984,590,861 |
| Fast | 88 | 14 | 1,049 | 862,346,274 |
| Probe | 82 | 21 | 1,133 | 851,743,180 |

I independently summed selected rows and direct checks. Probe includes 11,786,198 steps for its two measurements per pair, of which 1,360,000 were playback. The policy totals exclude acquisition. Probe produced more improvements than Fast despite fewer finishes. Work varied across assignments, so these counts cannot establish equal-budget efficiency.

The complete collection charged 5,091,914,809 steps, including 49,937,330 direct verification steps. The 171 generation, 138 whole-play and 179 replanning finishes each had two recorded verifier calls outside the step meter. No recorded finish violated a strict checkpoint bound. I checked the reduced records and their arithmetic. This review made no independent physics runs and assessed no separate runtime verification batches.

## Auditor correction after play closed

The original public checker additionally required an identical raw state-buffer digest whenever the same track and applied-input digest recurred across replicates. It stopped at Desert 1, replicate 1, Standard OO. Between 01:00 and 01:05 UTC on 29 December I investigated the closed records and revised that auxiliary check. No acquisition program, input, job, decision, outcome or prospective comparison changed.

The 552 play rows contain 509 distinct track and input histories. Thirteen histories recur in 56 rows, all Standard OO. Ten of those groups, containing 50 rows, have more than one raw state digest. Of 118 cross-replicate comparisons, 110 differ in this digest. Every comparison agrees on frame, checkpoint, exit flags, position digest, heading and the full score record against the common starting guide. The Standard guide bytes match in 98 comparisons, with matching scores in all 98. The remaining 20 Standard guides and all 118 Once guides differ between replicates, and their diagnostic scores differ.

The revised check still requires exact agreement within a pair for repeated input histories, including the raw digest. No two play assignments within a pair shared a full applied history here. All **138 independently recorded OB probes matched their play counterparts exactly**, including every handoff digest and all three score records. Across replicates every exposed handoff field and score against identical guide bytes must agree. The auditor returns each repeated history, job identity and raw digest under `playback_audit`. The public data cannot identify which bytes varied or establish their significance for future dynamics. Digest links establish internal consistency without certifying an external chronology.

All 18 [regression tests](../../../../tests/test_acg_fast_audit.py) passed, including deliberate within-pair digest changes and cross-replicate field and score changes.

| Reviewed file | SHA-256 |
|---|---|
| Protocol | `1f98e4bec46a47f1ffa6dddc573362ae266d696c389d99d8bc72de0e1d7c3df0` |
| Generation | `0cadb12f1a38f8b0b725e02f1dfb44cb838167dfc03aa542fdbe16ae9e0e93ff` |
| Qualification | `b6ffbf93afa5c0a04cb1b14a96c4dd515d5e046160bbb612266bbda272e8e48c` |
| Probes | `6f52b4fcf6fe207e15a10ca7678538cc87338354cc816f793cb5f8b820448ae5` |
| Decisions | `a90717359c382799a9401b092690e65165460755729e3fd408ed5bebaa6efacd` |
| Play | `32d911671a49a8376ae71cd186b454044aca5b6d082f2eb1944f5e5e0554ca22` |
| Earlier checker | `ceceb8bbdea0c2dae62e90bd85f6be836426ffdfd0d596736af073284aa68910` |
| Revised checker | `4503f962f9fc0f5df6ebf4c9e097532a50d29624c8b721dbdd108f4ae65f5fc5` |
| Revised tests | `3f2b177cbc067ac08f7c3420e734ec71124a07812661a6325a17b485182ccf8f` |
