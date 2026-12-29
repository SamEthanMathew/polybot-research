# Does another search beat a known successful lap?

## Exploratory plan

Recorded locally on 28 December 2026 before computing these comparisons. The historical completion results and the selection of 122 pairs were already known. This is a retrospective analysis of existing observations.

* Keep both receiving directions in all 122 pairs. Count the seven original search conditions separately, excluding replay controls. For each condition compare each verified finish with the receiver’s saved lap, counting strictly faster finishes, ties, slower finishes and failures. Keep failures in every denominator. Credit only positive gains in milliseconds when the original lap can be kept. Separate ties reproducing the same recorded inputs from other ties.
* The receiver’s saved lap agrees through the cut. After a fixed window it remains available only if the window matches the saved inputs. Distinguish a comparison made at the cut from a fallback at handoff. Also compare against the fastest of the starting lap and both saved laps if free to restart. Count each pair once when combining both receiving directions.
* Show the best observed outcome among the same seven searches for each receiver, and across both receivers for each pair. These are retrospective limits for the observed searches. They do not describe a deployable selection rule. Keep any editing comparisons separate.
* Reconcile receiver identities, recorded finishes, cut and playback hashes across reduced files. Report reference, playback and search work, including failures. Keep the cost of obtaining the original pairs separate where the reduced records support it. Describe omitted work and avoid claims of equal-cost performance.

## What did a single pass improve?

After eight seconds of own playback, 220 searches
finished. Only 88 beat the receiver's saved lap and
13 beat the fastest of the three earlier laps available
if restarting. With eight borrowed seconds the corresponding counts were
23, 3
and 0.

The receiver already had a verified finish with the correct opening controls up to cut b. Each row includes
all 244 receiving cases. A faster new finish earns the difference in milliseconds. A tie, slower
finish or failure earns zero because a researcher could keep the saved lap before choosing a new branch.
Figures in parentheses count ties with identical recorded inputs. Search work includes failed attempts.

| Condition | Faster | Ties (same input) | Slower | Failed | Total ms | Mean ms | Search steps (billions) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Immediate | 78 | 10 (9) | 124 | 32 | 3,629 | 14.87 | 4.068 |
| Own 1 s | 76 | 10 (9) | 120 | 38 | 4,004 | 16.41 | 3.934 |
| Borrowed 1 s | 93 | 1 (0) | 119 | 31 | 4,860 | 19.92 | 3.940 |
| Own 3 s | 82 | 9 (9) | 120 | 33 | 4,086 | 16.75 | 3.683 |
| Borrowed 3 s | 48 | 3 (0) | 86 | 107 | 2,533 | 10.38 | 3.117 |
| Own 8 s | 88 | 18 (13) | 114 | 24 | 3,706 | 15.19 | 3.056 |
| Borrowed 8 s | 3 | 0 (0) | 20 | 221 | 49 | 0.20 | 0.669 |

The saved receiver lap beat the starting time T in 22 cases, tied it in 23 and was
slower in 199. Beating that lap can have little value if the starting lap is still available.

## Which earlier laps can the researcher keep?

At the cut, compare against the fastest prior lap with the same executed prefix among the starting lap and
the pair's two verified laps. All 122 Standard prefixes matched the starting lap. None of the Once prefixes
did. The partner's opening always differed. At handoff require a match through the entire playback window
as well. The handoff column gives wins out of cases with a matching earlier lap at a reached handoff.
The other columns include all cases, including exits before handoff.

If a restart is allowed, the benchmark is the fastest of T, Standard and Once. The receiver columns count
one new search per receiver. The pair columns keep the better new result across both receivers and count
each pair's gain once. Both use the same three prior laps for that pair.

| Condition | Cut / 244 | Handoff / available | Restart / 244 | Receiver ms | Restart / 122 | Pair ms |
|---|---:|---:|---:|---:|---:|---:|
| Immediate | 42 | 42/244 | 9 | 84 | 9 | 84 |
| Own 1 s | 39 | 39/244 | 8 | 69 | 7 | 67 |
| Borrowed 1 s | 58 | 6/33 | 10 | 146 | 9 | 135 |
| Own 3 s | 46 | 46/244 | 8 | 72 | 8 | 72 |
| Borrowed 3 s | 33 | No match | 8 | 107 | 8 | 107 |
| Own 8 s | 51 | 69/244 | 13 | 84 | 12 | 79 |
| Borrowed 8 s | 2 | No match | 0 | 0 | 0 | 0 |

After eight own seconds, some receivers lost the option to keep a faster starting lap. This weaker
benchmark explains the higher count of improvements at handoff than at the cut.
After one borrowed second, 32 cases still match the receiver's
own lap and one more matches only the starting lap. After three or eight borrowed seconds, no earlier lap
from the pair or starting lap matches the entire applied prefix at a reached handoff. The eight-second
condition also includes 6 exits before handoff. Keeping an old
lap in these comparisons requires preserving an earlier branch or restarting.

## What if all recorded outcomes were available?

Each receiver contributes four searches without borrowing and three with borrowing. Each pair contributes
twice as many. These retrospective maxima use observed outcomes to choose among the searches. A single
new pass cannot assume access to this choice.

| Searches | Attempts | Beat own / 244 | Cut / 244 | Restart / 244 | Restart / 122 | Pair ms | Total steps (billions) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Immediate and own | 976 | 132 | 84 | 23 | 22 | 217 | 14.780 |
| Borrowed | 732 | 106 | 70 | 17 | 16 | 240 | 7.756 |
| All seven | 1,708 | 151 | 100 | 36 | 33 | 391 | 22.536 |

Both sets beat the pair benchmark in 5 pairs. Only the immediate or own set did so in
17, only the borrowed set in 11, and neither in 89.
Adding every borrowed outcome increased the retained total by 174 ms across
122 pairs. With all searches available the mean gain was 3.205 ms per pair, including
zeros. The search sets cost different amounts. This comparison cannot establish an equal-cost advantage.

### Sensitivity to keeping earlier laps across a whole layout

As an additional exploratory check, pool T and the saved laps from all selected pairs on each layout.
Compare this single prior minimum with all original release attempts on that layout. The first numeric
column still uses the pair-specific benchmark for contrast. All times are milliseconds.

| Layout | Pair wins | Prior minimum | Best new time | Attempts beating prior minimum | Layout gain |
|---|---:|---:|---:|---:|---:|
| Desert 1 | 9/30 | 25,102 | 25,105 | 0/420 | 0 |
| Summer 5 | 20/38 | 49,742 | 49,727 | 5/532 | 15 |
| Summer 7 | 0/24 | 31,129 | 31,129 | 0/336 | 0 |
| Winter 3 | 4/23 | 34,356 | 34,359 | 0/322 | 0 |
| Winter 5 | 0/7 | 18,306 | 18,306 | 0/98 | 0 |

Only Summer 5 improved its prior minimum. Its fastest new lap followed three borrowed seconds.
This inventory covers the selected panel only. It supplies no evidence of a game record.
The 244 receiving cases contain 129 distinct layout and prefix
combinations, and reuse both the starting laps and streams within pairs. Treat all counts as descriptive.

## Separate editing controls

For 64 of 128 edited proposals, Clock uses starting-lap controls at the current tick and Partner uses the
other solution at that tick. Both retain the aligned proposal and 64 ordinary edits. Each row uses all
244 matched receivers. None of these searches enters the seven-condition comparisons above.

| Playback | Edit template | Beat own | Beat restart benchmark | Total restart ms saved | Search steps (billions) |
|---|---|---:|---:|---:|---:|
| Immediate | Clock | 90 | 9 | 80 | 4.065 |
| Immediate | Partner | 86 | 11 | 124 | 4.034 |
| Borrowed 3 s | Clock | 53 | 5 | 61 | 3.152 |
| Borrowed 3 s | Partner | 44 | 5 | 83 | 3.102 |

At each duration the receivers beating the restart benchmark under Clock and Partner were disjoint.
The small numbers and repeated cases limit any comparison between editing strategies.

## Cost and checks

The seven conditions used 22,536,123,830 simulation steps including 60,355,344 to construct
starting-lap references and 7,599,604 to replay fixed controls from tick zero. The search part
consisted of 22,422,899,515 candidate rollout steps and 45,269,367 commitment steps.
There were 5,976,699 candidate slots, including repetitions. The acquisition check and
fresh verification imply another 88,925,420 explicit replay steps,
counting two full replays of each successful output. Opaque game verifier work, loading, hashing and
nonphysics costs are excluded. A lower step count can reflect earlier failure.

The original 400 Standard and Once generation passes for 200 candidate pairs cost
6,161,391,358 metered steps, including reference construction and unsuccessful
attempts. The 244 generation passes retained after selection account for
4,287,797,130 of these. This shared prior work is counted separately.
Other development arms, qualification replays, ten excluded historical controls and editing comparisons
are outside the seven-condition totals.

Run `python3 tools/acg_incumbent_audit.py` to check both outputs or add `--write` to regenerate them.
The [summary](../../../../results/research/acg-followup/incumbent/summary.json) gives all input hashes and
work components. The [checker](../../../../tools/acg_incumbent_audit.py) matches generation, swap and replay
records by layout, seed, worker and direction. It verifies saved times, input digests, original cut hashes,
scheduled window hashes and draw counts. To identify a starting-lap window it uses a saved lap whose first
control difference comes after the window or never occurs, then compares the window digests. The checker
uses reduced evidence only. It cannot independently replay the physics or authenticate the raw controls.
