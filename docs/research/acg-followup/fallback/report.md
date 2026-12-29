# Selective scoring after the original pool empties

The [policy and schedules](protocol.md) were fixed locally after the original recovery and pilot results were known.
The planner kept any ordinary winner. If all 129 long scores were unavailable, it took the best finite
commitment score on those same rollouts, if one existed. Ordinary scoring had priority again at the next decision.

## All previously empty pools

Across 281 previous stops, the fallback added **0 finishes** by T + 300 ms.
The original and cutoff-free algorithms had zero finishes in these same cases. The fallback gave at least one
additional action in 241 cases, as expected from the archived expiry records.
An ordinary pool subsequently had a finite choice in 1 of these cases.
The [Summer 5 timeline](../manuscript/figures/replanned-crossing.pdf) shows how a new decision
led to a timely crossing after every forecast had predicted a miss. That attempt later stopped
at a different checkpoint. These measurements cannot establish physical impossibility.

| Group | Cases | Act | Long | Moves | Empty | Limit | Finish | Gain | Extra |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 281 | 241 | 1 | 642 | 281 | 0 | 0 | 0 | 127.58 |
| First | 140 | 100 | 0 | 213 | 140 | 0 | 0 | 0 | 41.21 |
| Within action | 40 | 0 | 0 | 0 | 40 | 0 | 0 | 0 | 0.00 |
| In prediction | 100 | 100 | 0 | 213 | 100 | 0 | 0 | 0 | 41.21 |
| Later | 141 | 141 | 1 | 429 | 141 | 0 | 0 | 0 | 86.36 |
| Own 3 s | 14 | 14 | 0 | 42 | 14 | 0 | 0 | 0 | 9.12 |
| Borrowed 3 s | 65 | 65 | 1 | 201 | 65 | 0 | 0 | 0 | 42.53 |
| Own 8 s | 13 | 13 | 0 | 39 | 13 | 0 | 0 | 0 | 8.16 |
| Borrowed 8 s | 189 | 149 | 0 | 360 | 189 | 0 | 0 | 0 | 67.77 |
| Standard | 140 | 114 | 0 | 306 | 140 | 0 | 0 | 0 | 61.40 |
| Once | 141 | 127 | 1 | 336 | 141 | 0 | 0 | 0 | 66.17 |
| D1 | 60 | 60 | 0 | 176 | 60 | 0 | 0 | 0 | 36.64 |
| S5 | 81 | 41 | 1 | 129 | 81 | 0 | 0 | 0 | 23.32 |
| S7 | 46 | 46 | 0 | 116 | 46 | 0 | 0 | 0 | 26.68 |
| W3 | 79 | 79 | 0 | 196 | 79 | 0 | 0 | 0 | 37.60 |
| W5 | 15 | 15 | 0 | 25 | 15 | 0 | 0 | 0 | 3.33 |

The first five rows describe all 281 stops, the 140 initial stops, the two strata of initial stops,
and the 141 later stops. Subsequent rows partition the 281 separately by assignment and duration, receiving
arm and track. Act counts cases with a new action. Long counts cases with a later finite ordinary pool.
Moves sums all additional actions. Empty, Limit and Finish partition every case. Gain sums positive
improvements over the starting lap in ms, assigning zero on failure. Extra is additional work in millions
of simulation steps, including actions and subsequent pools. The original empty pool is charged only once.

## Did the threat materialise?

| Group | Choice | N | Timely | Late | Absent | Timely | Late | Absent |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | First | 241 | 11 | 0 | 230 | 1 | 0 | 240 |
| All | All | 637 | 11 | 0 | 626 | 1 | 0 | 636 |
| First | First | 100 | 0 | 0 | 100 | 0 | 0 | 100 |
| First | All | 213 | 0 | 0 | 213 | 0 | 0 | 213 |
| Within action | First | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Within action | All | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| In prediction | First | 100 | 0 | 0 | 100 | 0 | 0 | 100 |
| In prediction | All | 213 | 0 | 0 | 213 | 0 | 0 | 213 |
| Later | First | 141 | 11 | 0 | 130 | 1 | 0 | 140 |
| Later | All | 424 | 11 | 0 | 413 | 1 | 0 | 423 |

First uses one chosen fallback per original stop that obtained a new action. All counts every new fallback
choice. N is the number of such choices. The first triple describes the checkpoint pending at the choice.
The second describes the checkpoint at the predicted stop of the chosen candidate. Timely means crossed
by the deadline. Late means crossed afterwards. Absent means unvisited before the pass stopped. These are
observations on the committed car. The two checkpoint indices differ in
10 of 637 choices. A single pass can
contribute several choices about the same checkpoint. We found 0 late
crossings during fixed playback and 0 during replanning across all
306 newly executed passes.

In the 281 original empty pools, 31,058 of 36,249 slots had a commitment
score. They represent 22,339 distinct planned segments out of
26,585, summing within-pool counts. Across 918 empty pools
including subsequent ones, 6 pools had more than one predicted
checkpoint. Duplicate planned inputs need not yield the same forecast if one is the unedited slot.
See [all empty decisions](../../../../results/research/acg-followup/fallback/events.csv) and
[case outcomes](../../../../results/research/acg-followup/fallback/trials.csv).

On the 140 first failures, short scoring at every decision and fallback scoring both finished in
0 cases. Short scoring alone finished in 0, selective fallback
alone in 0 and neither in 140. The first choices under these
two policies use the same short scores. Later choices can differ.

## Reconstructing a policy comparison

| Playback | Cases | Original | Fallback | Off | Original | Fallback | Off |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Own 3 s | 244 | 211 | 211 | 211 | 3.6929 | 3.7020 | 3.7900 |
| Borrowed 3 s | 244 | 137 | 137 | 137 | 3.1269 | 3.1694 | 3.7971 |
| Own 8 s | 244 | 220 | 220 | 220 | 3.0665 | 3.0747 | 3.1598 |
| Borrowed 8 s | 244 | 23 | 23 | 23 | 0.6803 | 0.7481 | 3.1778 |
| All | 976 | 591 | 591 | 591 | 10.5666 | 10.6942 | 13.9246 |

The first three policy columns count finishes. The last three give billions of measured steps.
Off disables intermediate cutoffs. Original and Off are the original two runs per condition.
The fallback column combines 306 fresh executions and 670 unchanged archived finish or final-limit rows.
Of the 306 executions, six ended during playback and 19 were reproduction checks (13 finishes and
six final limits). Winter 3 had no matching finish or final-limit control after eight borrowed seconds.
Each case occurs once in these combined counts.

The fresh executions cost 986,045,247 steps compared with 858,468,795 for their original counterparts.
The increment was 127,576,452 steps. Adding these scores within an original rollout also costs
bookkeeping. No conclusion about elapsed-time speedups follows. The preservation argument applies under
deterministic replay, matched streams and a nonbinding cap. It would not justify carrying these outcomes
forward under a shared binding budget. Separate verification charged 1,645,327
replay steps and made 26 opaque game-verifier calls before the stock worker check.

See the [numerical summary](../../../../results/research/acg-followup/fallback/summary.json) and
[independent assessment](independent-review.md). The five tracks and 122 generating pairs are unchanged.
