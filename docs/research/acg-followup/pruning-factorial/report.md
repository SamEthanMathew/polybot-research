# Adaptive four-case pruning and checkpoint-cutoff follow-up

This exploratory 2 × 2 follow-up reuses four deliberately selected prior failure cases. Its schedule was
fixed locally after the prior pilot and historical cutoff results were known. Every arm is shown below.
Original and short policies differ in score endpoint as well as horizon. A within-horizon comparison
changes the cutoff. The disabled-cutoff arms retain mandatory game checkpoints and the T+300 ms finish
cap. Legacy cutoff polling retains its one-tick crossing ambiguity.

![All arms with censors hatched](../../../../results/research/acg-followup/pruning-factorial/factorial.png)

[Vector figure](../../../../results/research/acg-followup/pruning-factorial/factorial.pdf)
[Complete reduced ledger](../../../../results/research/acg-followup/pruning-factorial/factorial.json)
[Locally sealed protocol](protocol.md)

| Case | Scoring policy | Cutoff | First finite slots | Committed actions | Stop | Final frame | Metered steps |
|---|---|---|---:|---:|---|---:|---:|
| desert-1 / once (7,0) | original | legacy | 0 | 0 | no_candidate | 9,000 | 515,180 |
| desert-1 / once (7,0) | short | legacy | 129 | 3 | no_candidate | 12,000 | 518,180 |
| desert-1 / once (7,0) | original | disabled | 129 | 17 | limit | 25,439 | 7,759,102 |
| desert-1 / once (7,0) | short | disabled | 129 | 17 | limit | 25,439 | 2,171,209 |
| summer-7 / standard (8,1) | original | legacy | 0 | 0 | no_candidate | 9,000 | 222,793 |
| summer-7 / standard (8,1) | short | legacy | 129 | 1 | no_candidate | 10,000 | 223,793 |
| summer-7 / standard (8,1) | original | disabled | 129 | 15 | budget | 24,000 | 7,795,129 |
| summer-7 / standard (8,1) | short | disabled | 129 | 23 | limit | 31,429 | 2,955,899 |
| winter-3 / once (7,0) | original | legacy | 0 | 0 | no_candidate | 9,000 | 427,282 |
| winter-3 / once (7,0) | short | legacy | 129 | 2 | no_candidate | 11,000 | 429,282 |
| winter-3 / once (7,0) | original | disabled | 129 | 15 | budget | 24,000 | 7,798,378 |
| winter-3 / once (7,0) | short | disabled | 129 | 26 | limit | 34,678 | 3,381,518 |
| winter-5 / standard (7,2) | original | legacy | 0 | 0 | no_candidate | 9,000 | 234,222 |
| winter-5 / standard (7,2) | short | legacy | 129 | 1 | no_candidate | 10,000 | 235,222 |
| winter-5 / standard (7,2) | original | disabled | 129 | 10 | limit | 18,606 | 4,219,608 |
| winter-5 / standard (7,2) | short | disabled | 129 | 10 | limit | 18,606 | 1,276,086 |

Across the 16 scheduled arms there were 0 observed finishes, 8
empty pools, 6 finish-time-limit stops, and 2 budget censors. Both
budget-censored observations remain unresolved in this run. Finite counts refer to candidate slots,
which may contain duplicate actions. The 8-million-step cap includes reference construction, fixed
playback, candidate rollouts and committed actions. Conservative reservation can censor before the cap
is consumed. Actual total work differs by policy. Replay, game verification and other overhead fall
outside the meter.

All 8 legacy cells reproduced the pilot's recorded fields other than timing. The four
original+disabled cells matched 4 historical decision prefixes, including 2 complete
recorded paths. These same-engine checks cannot establish equality of unrecorded physics states. No arm
returned a finished recording for a separate verifier or strict crossing check.

The 27 December pause left nine completed rows and an interrupted short-horizon legacy run on Winter 3
with no completed outcome. We preserved the pause ledger, verified those nine rows, and repeated the
interrupted attempt before completing the schedule on 28 December. See the [independent
checks](independent-review.md). Step totals exclude the partial attempt.

The result describes these four outcome-selected cases and the particular implementations. It cannot
estimate generalization or show a pure horizon effect, a physically impossible recovery, or superiority
over retaining an incumbent. The manifest is a local commitment. All computation was offline. No
automated leaderboard runs were uploaded.
