# The four selected checkpoint failures with two step limits

Every cell was run afresh at 16 million steps after two original runs were budget-censored.
The [local plan](protocol.md) superseded an [earlier unsealed proposal](draft-dec27.md).
Increasing the cap affects the work reservation check. It cannot extend the game's final
limit of T + 300 ms. These cases were selected after the original failures were known.

With the larger cap, the two previously censored runs reached the final time limit without
finishing. Both were long forecasts with the intermediate cutoffs disabled. Each reproduced
all 15 decisions observed at 8M before continuing. All 14 other cells reproduced every
recorded field except timing and the cap. The original two censors remain visible.

| Track | Prefix | Score | Cut | Slots | 8M acts | End | Ticks | 16M acts | End | Ticks |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D1 | Once | Long | On | 0 | 0 | E | 515,180 | 0 | E | 515,180 |
| D1 | Once | Short | On | 129 | 3 | E | 518,180 | 3 | E | 518,180 |
| D1 | Once | Long | Off | 129 | 17 | L | 7,759,102 | 17 | L | 7,759,102 |
| D1 | Once | Short | Off | 129 | 17 | L | 2,171,209 | 17 | L | 2,171,209 |
| S7 | Standard | Long | On | 0 | 0 | E | 222,793 | 0 | E | 222,793 |
| S7 | Standard | Short | On | 129 | 1 | E | 223,793 | 1 | E | 223,793 |
| S7 | Standard | Long | Off | 129 | 15 | C | 7,795,129 | 23 | L | 10,861,922 |
| S7 | Standard | Short | Off | 129 | 23 | L | 2,955,899 | 23 | L | 2,955,899 |
| W3 | Once | Long | On | 0 | 0 | E | 427,282 | 0 | E | 427,282 |
| W3 | Once | Short | On | 129 | 2 | E | 429,282 | 2 | E | 429,282 |
| W3 | Once | Long | Off | 129 | 15 | C | 7,798,378 | 26 | L | 12,544,904 |
| W3 | Once | Short | Off | 129 | 26 | L | 3,381,518 | 26 | L | 3,381,518 |
| W5 | Standard | Long | On | 0 | 0 | E | 234,222 | 0 | E | 234,222 |
| W5 | Standard | Short | On | 129 | 1 | E | 235,222 | 1 | E | 235,222 |
| W5 | Standard | Long | Off | 129 | 10 | L | 4,219,608 | 10 | L | 4,219,608 |
| W5 | Standard | Short | Off | 129 | 10 | L | 1,276,086 | 10 | L | 1,276,086 |

Letters denote an empty pool (E), final limit (L), budget censor (C) or finish (F).
Slots count the first pool's finite entries, including duplicates. Acts count commitments.
Cut denotes the intermediate checkpoint cutoff. Long scores after the commitment and
up to three seconds of reference following. Short scores at the commitment endpoint.
The final time limit can shorten the action and the forecast. The step cap can prevent a decision from starting.

D1 is Desert 1 (seed 7, worker 0), S7 Summer 7 (8, 1), W3 Winter 3 (7, 0) and W5 Winter 5 (7, 2).
The [32 rows](../../../../results/research/acg-followup/pruning-factorial-16m/grid.csv) also give final frames and stream
and decision counts for the [8M](../pruning-factorial/report.md) and
[16M](../../../../results/research/acg-followup/pruning-factorial-16m/results.json)
runs. The [summary](../../../../results/research/acg-followup/pruning-factorial-16m/summary.json) includes both charge totals.

All eight runs with cutoffs ended with an empty pool at 16M. All eight without them reached
the final time limit. The four long, cutoff-free paths agree with the recorded choices and
charges in the earlier full searches. No expiry landed on a scoring endpoint. There was
no successful output requiring a crossing audit. The repeated records do not establish
identity of unrecorded physical states or provide an independent sample.

The first grid used 40,162,883 metered ticks and the second 47,976,202.
A tick is a physics step including reference construction, fixed playback, rollouts and
commitments. The totals omit earlier acquisition and verification, setup, overhead and
interrupted work. The 8M pause is documented in its report. The 16M coordinator was
interrupted after 10 completed jobs, leaving one attempt without an atomic result.
We saved the dispatch record, verified the completed rows and inputs, and repeated
that same Winter 3 attempt under the existing seal. No new cases were substituted.
