# Short scoring at every eight-second release

This exploratory study includes both directions of all 122 original double finishes.
For each of the 244 receiving prefixes, we ran four short-scoring conditions in fresh offline
processes, and compared them to 976 recorded long-scoring attempts. Only the 976 short
runs are new. Four selected failures had already been probed in the pilot. All four
reproduce the pilot's logged path. The [local design](protocol.md) fixed the cohort and
schedule. The sealed receiver order was Standard then Once within ascending track, seed
and worker, with borrowed before own and cutoff on before off.

## Did the car actually reach the threatened checkpoint?

Rows below follow the original 140 empty first pools through both short-scoring runs.
Proposal means expiry within the first proposed second, forecast means later expiry.
Act records at least one executed replanning action. Pass is an observed crossing of
the original pending checkpoint after control returns. In time requires crossing by its
original deadline. Empty counts any terminal empty pool. Same counts the subset whose
129 final slots all expired at the original tick, checkpoint and deadline. Columns
overlap. Empty, Limit and Finish partition each row.

| Old miss | Cut | N | Act | Pass | In time | Empty | Same | Limit | Finish |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Forecast | On | 100 | 100 | 0 | 0 | 100 | 100 | 0 | 0 |
| Forecast | Off | 100 | 100 | 7 | 0 | 0 | 0 | 100 | 0 |
| Proposal | On | 40 | 0 | 0 | 0 | 40 | 40 | 0 | 0 |
| Proposal | Off | 40 | 40 | 1 | 0 | 0 | 0 | 40 | 0 |

The forecast group committed the following numbers of actions with short scoring and
cutoffs on, shown as actions (attempts) in the distribution 1 (21), 2 (45), 3 (34).
The long and short variants respectively charged 41,376,345 and
41,589,345 steps in that group. The [accounting check](accounting-note.md)
was added during acquisition. It applies to 100 of the 100 cases,
for which the difference of 213,000 steps equals the number of
commitment ticks replayed. A common expiry time can follow directly from the fixed
crossing rule. It does not imply identical physical states or a proven impossibility.
A pool expiry is a projected miss. The executed car may already have stopped.

See [all 280 diagnostic rows](../../../../results/research/acg-followup/short-panel/diagnostic.csv)
for the original pending checkpoint, actual crossings and exceptions, and
[summary counts](../../../../results/research/acg-followup/short-panel/summary.json) for all distributions.
The [complete new ledger](../../../../results/research/acg-followup/short-panel/results.json)
retains every measured post-handoff checkpoint crossing, final slot and decision record.

## Completion, work and improvements

Long scores at the end of the one-second proposal and up to three seconds of reference
following. Short scores at the end of the proposal. A change in horizon thus also changes
ranking. Cut controls the next-pending-checkpoint timeouts, including during playback.
The finish cap remains T + 300 ms and each game checkpoint is mandatory. Early means
stopped during playback. First and Later distinguish empty candidate pools at the first
decision and after a commitment. Limit is an unfinished attempt at the final cap.
Faster counts verified improvements over the starting lap. Gain sums improvements
in milliseconds with a zero for every failure, tie and slower finish.

| Score | Window | Cut | N | Early | First | Later | Limit | Finish | Faster | Gain (ms) | Ticks |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Long | Own | On | 244 | 0 | 0 | 13 | 11 | 220 | 16 | 122 | 3,066,523,167 |
| Long | Own | Off | 244 | 0 | 0 | 0 | 24 | 220 | 16 | 122 | 3,159,776,691 |
| Long | Borrowed | On | 244 | 6 | 140 | 49 | 26 | 23 | 0 | 0 | 680,296,344 |
| Long | Borrowed | Off | 244 | 0 | 0 | 0 | 221 | 23 | 0 | 0 | 3,177,750,077 |
| Short | Own | On | 244 | 0 | 0 | 183 | 44 | 17 | 0 | 0 | 420,865,833 |
| Short | Own | Off | 244 | 0 | 0 | 0 | 227 | 17 | 0 | 0 | 854,526,519 |
| Short | Borrowed | On | 244 | 6 | 40 | 190 | 7 | 1 | 0 | 0 | 168,736,566 |
| Short | Borrowed | Off | 244 | 0 | 0 | 0 | 243 | 1 | 0 | 0 | 854,963,985 |

## Paired transitions with exactly one setting changed

Both, First only, Second only and Neither refer to finishing. The last two columns
compare finish times and input hashes among the attempts that both finished.

| Comparison | Both | First only | Second only | Neither | Same time | Same tape |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Long to Short / Own / On | 12 | 208 | 5 | 19 | 7 | 7 |
| Long to Short / Borrowed / On | 1 | 22 | 0 | 221 | 0 | 0 |
| Long to Short / Own / Off | 12 | 208 | 5 | 19 | 7 | 7 |
| Long to Short / Borrowed / Off | 1 | 22 | 0 | 221 | 0 | 0 |
| Long / Own to Borrowed / On | 21 | 199 | 2 | 22 | 1 | 0 |
| Long / Own to Borrowed / Off | 21 | 199 | 2 | 22 | 1 | 0 |
| Short / Own to Borrowed / On | 1 | 16 | 0 | 227 | 0 | 0 |
| Short / Own to Borrowed / Off | 1 | 16 | 0 | 227 | 0 | 0 |
| Long / Own / On to Off | 220 | 0 | 0 | 24 | 220 | 220 |
| Long / Borrowed / On to Off | 23 | 0 | 0 | 221 | 23 | 23 |
| Short / Borrowed / On to Off | 1 | 0 | 0 | 243 | 1 | 1 |
| Short / Own / On to Off | 17 | 0 | 0 | 227 | 17 | 17 |

## Tracks

| Track | Score | Window | Cut | N | Early | First | Later | Limit | Finish | Faster | Gain (ms) | Ticks |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Desert 1 | Long | Own | On | 60 | 0 | 0 | 0 | 0 | 60 | 7 | 54 | 457,896,707 |
| Desert 1 | Long | Own | Off | 60 | 0 | 0 | 0 | 0 | 60 | 7 | 54 | 458,658,705 |
| Desert 1 | Long | Borrowed | On | 60 | 0 | 38 | 6 | 9 | 7 | 0 | 0 | 153,169,346 |
| Desert 1 | Long | Borrowed | Off | 60 | 0 | 0 | 0 | 53 | 7 | 0 | 0 | 463,154,196 |
| Desert 1 | Short | Own | On | 60 | 0 | 0 | 34 | 26 | 0 | 0 | 0 | 100,974,172 |
| Desert 1 | Short | Own | Off | 60 | 0 | 0 | 0 | 60 | 0 | 0 | 0 | 129,756,540 |
| Desert 1 | Short | Borrowed | On | 60 | 0 | 0 | 55 | 5 | 0 | 0 | 0 | 46,220,599 |
| Desert 1 | Short | Borrowed | Off | 60 | 0 | 0 | 0 | 60 | 0 | 0 | 0 | 129,756,540 |
| Summer 5 | Long | Own | On | 76 | 0 | 0 | 0 | 0 | 76 | 8 | 59 | 1,547,428,646 |
| Summer 5 | Long | Own | Off | 76 | 0 | 0 | 0 | 0 | 76 | 8 | 59 | 1,550,247,608 |
| Summer 5 | Long | Borrowed | On | 76 | 1 | 40 | 29 | 3 | 3 | 0 | 0 | 186,422,090 |
| Summer 5 | Long | Borrowed | Off | 76 | 0 | 0 | 0 | 73 | 3 | 0 | 0 | 1,557,776,095 |
| Summer 5 | Short | Own | On | 76 | 0 | 0 | 76 | 0 | 0 | 0 | 0 | 112,081,149 |
| Summer 5 | Short | Own | Off | 76 | 0 | 0 | 0 | 76 | 0 | 0 | 0 | 409,910,428 |
| Summer 5 | Short | Borrowed | On | 76 | 1 | 40 | 35 | 0 | 0 | 0 | 0 | 39,156,770 |
| Summer 5 | Short | Borrowed | Off | 76 | 0 | 0 | 0 | 76 | 0 | 0 | 0 | 409,910,428 |
| Summer 7 | Long | Own | On | 48 | 0 | 0 | 6 | 3 | 39 | 0 | 0 | 472,441,272 |
| Summer 7 | Long | Own | Off | 48 | 0 | 0 | 0 | 9 | 39 | 0 | 0 | 518,989,161 |
| Summer 7 | Long | Borrowed | On | 48 | 0 | 11 | 13 | 12 | 12 | 0 | 0 | 306,542,141 |
| Summer 7 | Long | Borrowed | Off | 48 | 0 | 0 | 0 | 36 | 12 | 0 | 0 | 520,706,829 |
| Summer 7 | Short | Own | On | 48 | 0 | 0 | 36 | 8 | 4 | 0 | 0 | 97,293,826 |
| Summer 7 | Short | Own | Off | 48 | 0 | 0 | 0 | 44 | 4 | 0 | 0 | 141,829,610 |
| Summer 7 | Short | Borrowed | On | 48 | 0 | 0 | 47 | 1 | 0 | 0 | 0 | 59,262,322 |
| Summer 7 | Short | Borrowed | Off | 48 | 0 | 0 | 0 | 48 | 0 | 0 | 0 | 141,883,152 |
| Winter 3 | Long | Own | On | 46 | 0 | 0 | 7 | 1 | 38 | 1 | 9 | 530,259,506 |
| Winter 3 | Long | Own | Off | 46 | 0 | 0 | 0 | 8 | 38 | 1 | 9 | 573,369,000 |
| Winter 3 | Long | Borrowed | On | 46 | 5 | 41 | 0 | 0 | 0 | 0 | 0 | 17,729,432 |
| Winter 3 | Long | Borrowed | Off | 46 | 0 | 0 | 0 | 46 | 0 | 0 | 0 | 577,065,584 |
| Winter 3 | Short | Own | On | 46 | 0 | 0 | 37 | 8 | 1 | 0 | 0 | 93,026,261 |
| Winter 3 | Short | Own | Off | 46 | 0 | 0 | 0 | 45 | 1 | 0 | 0 | 155,539,516 |
| Winter 3 | Short | Borrowed | On | 46 | 5 | 0 | 41 | 0 | 0 | 0 | 0 | 17,811,432 |
| Winter 3 | Short | Borrowed | Off | 46 | 0 | 0 | 0 | 46 | 0 | 0 | 0 | 155,549,828 |
| Winter 5 | Long | Own | On | 14 | 0 | 0 | 0 | 7 | 7 | 0 | 0 | 58,497,036 |
| Winter 5 | Long | Own | Off | 14 | 0 | 0 | 0 | 7 | 7 | 0 | 0 | 58,512,217 |
| Winter 5 | Long | Borrowed | On | 14 | 0 | 10 | 1 | 2 | 1 | 0 | 0 | 16,433,335 |
| Winter 5 | Long | Borrowed | Off | 14 | 0 | 0 | 0 | 13 | 1 | 0 | 0 | 59,047,373 |
| Winter 5 | Short | Own | On | 14 | 0 | 0 | 0 | 2 | 12 | 0 | 0 | 17,490,425 |
| Winter 5 | Short | Own | Off | 14 | 0 | 0 | 0 | 2 | 12 | 0 | 0 | 17,490,425 |
| Winter 5 | Short | Borrowed | On | 14 | 0 | 0 | 12 | 1 | 1 | 0 | 0 | 6,285,443 |
| Winter 5 | Short | Borrowed | Off | 14 | 0 | 0 | 0 | 13 | 1 | 0 | 0 | 17,864,037 |

## Verification and use of resources

Before starting a decision, the short planner reserved its full worst-case charge.
The eight-million-step cap exceeded the full-pass bound. These comparisons use different total work. Ticks
include building the reference, fixed playback, proposals and commitments. They omit
setup, generation of the two solutions, decoding and verification. Across all new runs
there were 36 immediate successful-output checks and
36 fresh-process verifier calls. The corresponding replay
counts were 796,204 and 2,386,152 steps.
Internal game-verifier work is opaque. A timeout on a crossing step can evade the cutoff.
We checked the recorded crossings of successful laps separately against strict deadlines.
With cutoffs on/off the numbers of successful laps with a violation were
0/0.
Slots that expired exactly at the scoring endpoint numbered
0/0, of which
0/0 received a finite score.

The 28 December coordinator interruption left 122 completed jobs and six attempts without
atomic records. We preserved the dispatch ledger, checked the files and seal, then repeated
only those incomplete jobs and continued the schedule. Totals exclude those partial attempts.
All inputs and simulation stayed offline. No automated runs were uploaded to the leaderboard.
