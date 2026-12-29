# Can two openings share one block?

This [analysis](sharing-plan.md) reuses existing outcomes. Each pair has two
recorded solutions A and B, Standard and Once. For each prefix we evaluated
AA, AB, BA and BB. For example, BA plays the first four seconds of B after
the cut, then the last four of the assigned eight seconds from A. Both
blocks keep their original ticks. The starting lap guides replanning at the
same scheduled time. Failures during playback remain in the comparison.

## A bound on sharing

Allow the required shared block to depend on the pair. After inspecting the
outcomes, keep the set of block choices leading to at least one finish from
each opening, allowing different choices for any unshared part. If the two
sets intersect, a common choice serves both. If each is nonempty but they
are disjoint, exactly one must lose a finish. If at most one is nonempty,
agreement costs nothing. This also follows by enumerating every permissible
pair of assignments. An expected count under randomisation cannot exceed the
maximum over this finite list.

Free means each opening can use any of the four windows independently.
Both, First and Last respectively require the same whole window, first block
or last block. Own uses each car's two original blocks and then replans.
F1 and F2 take the first or last block from the faster verified lap and
keep the other block own. Standard wins a tie in the saved times.
For the [extra sensitivity](sharing-sensitivity.md) Low and High allow
the worse or better last block for each pair, keeping the first own.
Compare both F2 and Low with First under the recorded outcomes.

| Panel | Track | N | Own | Free | Both | First | Last | F1 | F2 | Low | High |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | D1 | 60 | 60 | 60 | 37 | 37 | 59 | 33 | 53 | 46 | 59 |
| Five | S5 | 76 | 76 | 76 | 43 | 43 | 75 | 39 | 68 | 61 | 75 |
| Five | S7 | 48 | 39 | 46 | 37 | 40 | 46 | 25 | 37 | 29 | 45 |
| Five | W3 | 46 | 38 | 42 | 23 | 23 | 40 | 18 | 34 | 29 | 40 |
| Five | W5 | 14 | 7 | 10 | 8 | 8 | 10 | 7 | 10 | 2 | 10 |
| Five | All | 244 | 220 | 234 | 148 | 151 | 230 | 122 | 202 | 167 | 229 |
| Nine | D2 | 16 | 16 | 16 | 8 | 8 | 11 | 8 | 10 | 9 | 11 |
| Nine | D4 | 14 | 14 | 14 | 7 | 7 | 13 | 7 | 12 | 12 | 13 |
| Nine | D5 | 12 | 9 | 12 | 9 | 9 | 12 | 6 | 9 | 4 | 12 |
| Nine | S1 | 6 | 6 | 6 | 3 | 3 | 5 | 3 | 4 | 4 | 5 |
| Nine | S2 | 16 | 16 | 16 | 8 | 8 | 11 | 8 | 9 | 9 | 11 |
| Nine | S3 | 14 | 14 | 14 | 8 | 8 | 12 | 8 | 10 | 8 | 11 |
| Nine | S6 | 2 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 1 |
| Nine | W2 | 16 | 16 | 16 | 16 | 16 | 16 | 14 | 14 | 14 | 15 |
| Nine | W4 | 12 | 11 | 11 | 9 | 9 | 10 | 6 | 8 | 7 | 9 |
| Nine | All | 108 | 103 | 106 | 69 | 69 | 91 | 60 | 76 | 67 | 88 |

The first pair on Desert 1 gives a concrete pattern. Only AA and AB finished
on prefix A. Only BA and BB finished on B. Either last block can serve both
while neither first block can. This exact pattern occurred in
39 of 122 original pairs and 10
of 54 additional pairs. We chose this illustration after seeing the outcomes.

## Cost and comparison with retaining a solution

Both proposed choices can be made using only times available before the new
attempt. They are evaluated by looking up one search per receiver in the
recorded alternatives. Keeping the original solution takes no new search
and already gives a finish for each receiver. Better, Equal and Slower compare
the attempted time with that solution. Failed means the attempt did not
finish. Gain sums positive improvements in ms if the receiver may keep its
old time. Search and Replay are millions of measured search steps and
standardised direct verification steps (T + 3F per finish). The earlier
experiments used one guide trace and the later ones built three. Acquiring
all outcomes, the original laps and internal verifier work are separate.

| Panel | Choice | Fin | Better | Equal | Slower | Failed | Gain | Search | Replay |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | Own | 220 | 88 | 18 | 114 | 24 | 3706 | 3066.52 | 31.79 |
| Five | F1 | 122 | 35 | 13 | 74 | 122 | 662 | 1864.28 | 17.20 |
| Five | F2 | 202 | 78 | 13 | 111 | 42 | 3222 | 2922.12 | 28.92 |
| Nine | Own | 103 | 40 | 29 | 34 | 5 | 1074 | 676.67 | 9.41 |
| Nine | F1 | 60 | 10 | 28 | 22 | 48 | 164 | 444.82 | 5.56 |
| Nine | F2 | 76 | 14 | 29 | 33 | 32 | 341 | 585.44 | 7.04 |

## Without recombining controls

Restrict each decision to one of the two intact recorded windows. Free
allows the two openings to use different windows. Shared requires the
same window. Lost counts pairs with nonempty disjoint sets. For this binary
two-column case those pairs have exactly the two own successes or exactly
the two borrowed successes. The absolute reciprocal count contrast is two.

| Panel | Seconds | Guide | N | Own | Borrow | Free | Shared | Lost |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 1 | Source | 244 | 206 | 213 | 231 | 226 | 5 |
| Five | 3 | Source | 244 | 211 | 137 | 225 | 207 | 18 |
| Five | 8 | Source | 244 | 220 | 23 | 222 | 141 | 81 |
| Nine | 3 | Source | 108 | 100 | 61 | 104 | 91 | 13 |
| Nine | 3 | Standard | 108 | 103 | 60 | 106 | 91 | 15 |
| Nine | 3 | Once | 108 | 99 | 57 | 102 | 85 | 17 |
| Nine | 3 | Any | 108 | 107 | 70 | 108 | 97 | 11 |
| Nine | 8 | Source | 108 | 103 | 16 | 104 | 67 | 37 |
| Nine | 8 | Standard | 108 | 103 | 16 | 103 | 65 | 38 |
| Nine | 8 | Once | 108 | 99 | 17 | 100 | 66 | 34 |
| Nine | 8 | Any | 108 | 107 | 19 | 107 | 69 | 38 |

Any grants each assigned window and receiver its best guide with hindsight.
All other rows fix one guide. The three-guide comparison is available
on the further panel. An [additional comparison](mixed-guides-report.md)
extends it to mixed windows. These are ceilings
over the recorded outcomes with fixed streams and deadlines. They do not
constrain a search with new actions, other streams or an earlier takeover.

The per-pair records in the numerical archive give all four finish times
for each receiver in absolute donor order. Blank times denote failures.
Both computations use the same observations. There is no independent
sample of controls or assumption of independence between directions.
