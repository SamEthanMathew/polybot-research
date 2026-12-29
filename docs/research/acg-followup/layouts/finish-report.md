# Playback before search on the additional layouts

[Local plan](finish-plan.md) · [State comparisons](finish-measurement.md) · [Numerical
summary](../../../../results/research/acg-followup/layouts/finish-summary.json)

The 432 starting-guide assignments yielded 280 original finishes and 135 stops
before the original limit. We retained these results and compared extensions of the other 17
assignments with histories fixed through T + 300 ms. Unlike the earlier diagnostic, the original search here used
checkpoint cutoffs. Changing the final time at the outset could change these histories.

## Primary comparison

Standard from the limit finished 9 more. The rule finished 9 more. On the same
timeouts 9 finished both, 0 only under the rule, 0 only under
Standard and 8 under neither. It saved 63.8% of post-limit steps. This becomes
51.5% if both pay for reconstructing every history and
0.1% when including the preceding search instead. With preceding search and direct
checks on all accepted outcomes the saving is 0.1%. The latter charges
T + 3F for each pre-limit finish and T + F for each late finish. Within the same screen, savings are
56.5% of Standard's extension work. A dash indicates no
denominator.

The screen requires all checkpoints crossed within the strict two-second allowances by the old limit. Play first
tries continuous aligned playback for 1,700 ms. If it fails, start a new Standard decision at the old limit.
Commit its first action and, if unfinished, follow the reference with fresh alignment for the remaining 700 ms.
The rule applies this procedure after screening. Standard can instead search a second time. Aligned alone makes no
edits. Every method uses the original starting guide.

| Policy | Tried | Finish | Faster | Same | Slower | Net ms | Steps | Check |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard | 17 | 9 | 0 | 9 | 0 | 0 | 3,712,033 | 431,499 |
| Aligned | 17 | 9 | 0 | 5 | 4 | 62 | 21,071 | 431,561 |
| Screen, Standard | 15 | 9 | 0 | 9 | 0 | 0 | 3,089,433 | 431,499 |
| Play first | 17 | 9 | 0 | 5 | 4 | 62 | 1,789,071 | 431,561 |
| Screen, play first | 15 | 9 | 0 | 5 | 4 | 62 | 1,343,671 | 431,561 |

Time comparisons use joint finishes against Standard. Net ms is the sum of policy minus Standard times on these
assignments. Steps count continuation work and Check charges replay of source and output for an accepted finish,
excluding opaque verifier work. Original search used 2,660,239,155 steps. Reconstruction cost
886,134. Measuring all policies used 6,387,238 steps including setup. Uninterrupted checks of
42 paths used 2,289,992 further steps with 18 calls to the
game verifier.

## Outcomes by layout

The screen admitted 15 histories. At the limit 2 still lacked a checkpoint and
0 had completed every checkpoint but crossed at least one late. The last checkpoint deadline
fell after the limit for 9 timeouts. On seven of the nine layouts the earlier guard
can eliminate an attempt before the limit for missing this checkpoint. Admissions here are conditioned on
surviving those checks.

N includes all assigned cases. Old counts the original finishes, Limit the original timeouts. Play and Extra
partition the rule's newly verified finishes, first by aligned playback and then by the additional decision. The
four comparison columns contrast the rule with Standard on all timeouts.

| Layout | N | Old | Limit | Tried | Play | Extra | Both | Only | S only | Neither | Saved % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Desert 2 | 64 | 43 | 3 | 3 | 3 | 0 | 3 | 0 | 0 | 0 | 99.4 |
| Desert 4 | 56 | 34 | 5 | 3 | 3 | 0 | 3 | 0 | 0 | 2 | 99.7 |
| Desert 5 | 48 | 23 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | --- |
| Summer 1 | 24 | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | --- |
| Summer 2 | 64 | 32 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 99.2 |
| Summer 3 | 56 | 41 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | --- |
| Summer 6 | 8 | 1 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 4 | 28.5 |
| Winter 2 | 64 | 58 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 99.2 |
| Winter 4 | 48 | 36 | 3 | 3 | 1 | 0 | 1 | 0 | 0 | 2 | 29.3 |

While the prior solver built three traces, only the starting trace was needed after the limit. All input and
decoded state fields agreed at the handoff and cutoff except the object identifier, excluded from the state
comparison. Full allocation hashes differed on 17 handoffs and
17 final-limit states. The full state is checked within the one-trace branches.

## Verification in two worker environments

Every successful immediate trial and every successful continuation branch from this additional study is sent at
its recorded time and one tick either side. Laps counts occurrences, including repeated successes. Distinct counts
unique triples of track, time and applied-input digest within the study. Accepted, Early and Late count positive
answers at the corresponding times. Differences are deviations from acceptance only at the claimed time. Neither
test runs the live game.

| Study | Worker | Laps | Distinct | Accepted | Early | Late | Differences |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| immediate | gjs | 101 | 82 | 101 | 0 | 0 | 0 |
| immediate | browser | 101 | 82 | 101 | 0 | 0 | 0 |
| finish | gjs | 18 | 13 | 18 | 0 | 0 | 0 |
| finish | browser | 18 | 13 | 18 | 0 | 0 | 0 |
