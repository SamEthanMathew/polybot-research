# Early and late placement audit

**Completed audit, 28 December 2026.** Both the reduced and private checks passed on all 20 implementation controls and 488 mixed-window runs. Late borrowing (OB) finished in 176 of 244 receiving assignments, early borrowing (BO) in 23 of 244. The difference was 62.70 percentage points. In every mixed run the selected car executed all 4,000 ticks assigned to the borrowed block.

## Design and interpretation

The [protocol](protocol.md) defines O as the receiver's controls and B as its partner's. The letters refer to the first and second four-second blocks after the prefix cut b. I reconstructed the historical 488 original eight-second records (OO and BB), comprising both receiver directions from all 122 pairs. The new schedules contain 20 controls and two switched windows per receiver (BO and OB), with the same seed, worker, reference duration and release opportunity. The controls choose the lexicographically first seed and worker per track, four repeats per selected pair. The primary comparison uses all 244 receivers, including early exits. Repeated controls contribute no extra sample size.

The two mixed windows are exactly counterbalanced in the plan. Each pair contributes the same two planned tapes to each placement, with receiver prefixes interchanged. The following table identifies the sources at the original absolute ticks.

| Receiver prefix | Placement | First four seconds | Last four seconds |
|---|---|---|---|
| Standard | OB | Standard | Once |
| Once | BO | Standard | Once |
| Once | OB | Once | Standard |
| Standard | BO | Once | Standard |

The primary contrast compares OB and BO within receiver. The [supplementary rearrangement](additional-comparisons.md) was recorded during the implementation controls before dispatching the mixed windows. It compares the two prefixes on each identical planned mixed tape, using the row pairs above. I reconstructed both pairings from the digest fields and finish indicators. I checked that each comparison held the intended input fixed and included each of the 488 results once.

| Held fixed | Both finish | OB only | BO only | Neither |
|---|---:|---:|---:|---:|
| Receiving prefix | 18 | 158 | 5 | 63 |
| Planned mixed tape | 19 | 157 | 4 | 64 |

The same marginal difference follows by permutation. It supplies no second independent effect estimate. Summing finish indicators within each of the 122 generation pairs, OB had two more finishes in 51 pairs, one more in 51, and the same number in 20. None had a negative sum. There were still five BO-only finishes at the receiver level. Summing over directions can hide these differences.

The gap favored OB on each track and in both receiver directions. Equal weighting of the five track differences gave 56.67 points. The five leave-one-track-out differences ranged from 58.33 to 65.82 points. Against the archived OO replay, OB finished in 14 cases where OO failed and failed in 58 where OO finished. BO and BB both finished 23 times, with only 13 of those successes shared. Marginal counts can hide differences in which receivers finish.

The scheduled release always falls at b + 8 seconds. The prefix can be 1,000 or 2,000 ticks long. Swapping placement changes controls at different road segments and leads to different intervening states. The latest switch is at frame 6,000. Five BO attempts stopped before release, four at frame 7,796 on Winter 3 and one at 9,624 on Summer 5. In each case the full borrowed block had already been executed and the stop shortened the subsequent own block. No OB attempt stopped early. No mixed attempt finished during playback. The planned mixed tape is held fixed in the second pairing, while actual executed tape lengths can differ.

## Input changes and post hoc sensitivities

All 122 pairs had differences in both blocks. Restricting to such pairs leaves the entire panel intact. Count a tick once whenever any input differs from the receiver. Across the 122 pairs the early block had a median of 157.5 changed ticks (range 9 to 1,073) and the late block had a median of 249 (15 to 2,240). Across 244 assignments the executed totals were 42,828 changed ticks for BO and 87,816 for OB. Each condition had 976,000 borrowed ticks. The complete borrowed-block exposure allowed me to check the actual changed counts exactly against the planned counts, including the five BO early exits.

I independently grouped the raw ledger by which block had more changes and kept both receiving directions in each group. This grouping was added after inspection of the main results.

| More changed ticks | Pairs | Assignments | OB finishes | BO finishes | Gap (points) |
|---|---:|---:|---:|---:|---:|
| Late block | 83 | 166 | 120 | 20 | +60.24 |
| Early block | 38 | 76 | 55 | 3 | +68.42 |
| Same count | 1 | 2 | 1 | 0 | +50.00 |

The difference persisted both where late borrowing changed more ticks and where it changed fewer. A simple explanation that late borrowing commands fewer changes is inconsistent with these observations. The equal-count group contains just one pair. These comparisons cannot hold fixed the identity, sequence, importance or physical consequences of the changed inputs. They do not isolate the effect of time alone.

For the second post hoc sensitivity, I identified each Standard source by the tuple of track, prefix length and Standard prefix digest. Within each group both receivers from each pair remain in the denominator. The seven groups happen to coincide with seven track-and-cut combinations. Summer 5 and Summer 7 share the same one-second Standard input sequence, so there are six distinct input digests across tracks. The equal-weight calculation assigns one seventh to each **track-specific** group.

| Track | Cut (ms) | Assignments | OB finishes | BO finishes | Gap (points) |
|---|---:|---:|---:|---:|---:|
| Desert 1 | 1,000 | 56 | 44 | 6 | +67.86 |
| Desert 1 | 2,000 | 4 | 1 | 0 | +25.00 |
| Summer 5 | 1,000 | 74 | 59 | 5 | +72.97 |
| Summer 5 | 2,000 | 2 | 1 | 0 | +50.00 |
| Summer 7 | 1,000 | 48 | 35 | 11 | +50.00 |
| Winter 3 | 1,000 | 46 | 31 | 0 | +67.39 |
| Winter 5 | 1,000 | 14 | 5 | 1 | +28.57 |

The arithmetic mean of the seven unrounded differences is 51.68 percentage points. Giving the two- and four-assignment groups as much weight as the 74-assignment group changes the estimand. This sensitivity describes dependence on the repeated Standard prefixes and offers no estimate of how performance transfers to new tracks.

## Checks and caveats

Both local schedules were sealed before the first recorded control dispatch. Their 222 named input hashes agreed and matched the files at inspection. Both include the original ledger, the 122 private development inputs, the local drivers and tests, the game assets, five reference files and runtime executables. The recorded versions were Node 24.11.1 and Python 3.12.3. The controls completed before the mixed runs began. Neither dispatch recorded an interruption. Local hashes and timestamps cannot establish external registration or every runtime read.

| Phase | Local manifest SHA-256 |
|---|---|
| Controls | `e6cdf6cbe54d7f238973799e3ff705e7bf9ca599cc57cdd1f8b9dc410fb24d56` |
| Switches | `f428c234595e515e73e0fb18fc2151aa288c5f05964a6055498e28a366ad7a54` |

The [control ledger](../../../../results/research/acg-followup/placement/controls/results.json) has SHA-256 `465afded32b7f7acf65ee360feff672283fcf0ec92c4cd52f289eed1bd225883`. The [mixed-window ledger](../../../../results/research/acg-followup/placement/switches/results.json) has SHA-256 `767cb88a0bf00721152ad61a6f36d04679390e700ebfc9e8f1bdd5fa643202ba`. I checked the [summary](../../../../results/research/acg-followup/placement/summary.json) and all 244 rows of the [receiver table](../../../../results/research/acg-followup/placement/receivers.csv) against the controls, switches and archived outcomes.

The JavaScript driver copies each block at its original ticks, retaining the receiver prefix and filling the unused suffix from the common starting reference. It consumes all skipped proposal draws through the scheduled release, including when playback stops early. After release it calls the same width-one Standard search as the historical study. The meter covers reference, playback, all candidate rollouts and commitments. Reserving up to 129 full four-second rollouts and one one-second commitment per decision gives the driver's conservative upper bound of 21,772,763 ticks. Truncating each final rollout and commitment at T + 300 ms tightens the maximum to 20,514,334, below the 24M cap. Verification, setup, hashing and other costs remain outside that meter.

Legacy checkpoint polling checks the next pending checkpoint after each tick. A crossing one tick late can escape this rule. The shared planner replays selected commitments without the cutoff. A fresh successful-output replay checks strict crossing times from tick zero, including during playback. Unsuccessful rollouts lack an independent crossing audit. The release-state digest covers the exposed car record. No inference about complete hidden state or independent physics follows.

All ten finishes in the repeated controls and all 199 mixed finishes passed the fresh checks with zero strict crossing violations. The controls used 131,884,690 charged steps and the switches used 3,410,819,131. The mixed runs also used 7,139,854 immediate replay steps and 21,403,880 fresh-process replay steps outside the meter. The internal game verifier's cost is opaque. OB used 2,719,761,310 charged steps and BO used 691,057,821, a ratio of 3.94. Earlier terminations reduce the work actually consumed. The strong comparison here is completion under the same assigned duration, scheduled release and replanning rule. These data do not establish superior completion per unit of computation.

The [independent verifier](../../../../tools/acg_placement_audit.py) compares every available control against all common historical non-timing fields. It reconstructs proposal draw totals, checks per-decision charges, validates handoff scores and times, checks successful replay charges and recomputes strict crossing violations. It checks block consistency across directions, verifies repeated windows against the earlier trajectories, and compares the new change counts with the archived [opening measurements](../../../../results/research/acg-exchange/opening_measures.csv) and [reference comparisons](../../../../results/research/acg-exchange/reference_locks.csv). The latter two CSV files are supplementary audit inputs outside the placement acquisition seal. Their identities are fixed in the verifier. The first three seconds differ by at least four input ticks in every pair, so only a second block could be identical. Summed block differences must match each earlier eight-second total. For a truncated block the reduced records constrain the possible number of changed ticks but cannot establish their exact positions.

The three existing synthetic splice tests passed, as did three [additional audit checks](../../../../tests/test_acg_placement_audit.py) covering partial exposure, re-pairing and a possible playback finish. None executed a game run. Run `python3 tools/acg_placement_audit.py --details` from the repository or numerical archive root. On the original checkout, `--local` also checks private dispatch records, the order of the two phases and the seals. Run `python3 tools/acg_placement_report.py` for the report comparisons, including the two post hoc groupings.
