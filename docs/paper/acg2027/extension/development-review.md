# Independent Part I audit · 17 December 2026

**The first change came early.** Standard and Relaxed chose different
one-second segments on all 400 development opportunities. They first differed
at the opening decision in 375 cases and at the next decision in 25. Every
split analysis therefore has the same denominator as its corresponding
all-case analysis. The five tracks share 80 random streams.

At 398 first disputes Standard chose candidate 0, the unedited aligned
continuation. This includes all 200 controlled pairs. Ties favour the earlier
candidate, so Relaxed strictly preferred an edit to candidate 0 in these 398.
In the other two it chose a lower-index edit than Standard. A tie under
Relaxed remains possible there. The records contain no score margins.

## What changed the choice?

Each row covers 80 first disputes. The two middle columns count switches
away from Standard when dropping just one penalty on the same matched row.
The last column counts exact matches to the joint intervention.

| Track | First segment | Drop distance | Drop heading | Drop distance chose Relaxed |
|---|---:|---:|---:|---:|
| Desert 1 | 57 | 80 | 1 | 74 |
| Summer 5 | 79 | 79 | 0 | 22 |
| Summer 7 | 80 | 80 | 0 | 5 |
| Winter 3 | 80 | 0 | 0 | 0 |
| Winter 5 | 79 | 80 | 0 | 63 |
| Total | 375 | 319 | 1 | 164 |

On Winter 3 either penalty alone kept Standard's choice in all 80 cases.
Removing both changed every choice. The separate scores were evaluated on
fixed pools, so these comparisons say nothing about their individual effects
on lap times.

Across 12,468 pools visited by Relaxed, Standard would change 8,338 choices.
Dropping only distance or only heading changed Standard's choice 7,819 and
523 times respectively. The denominator includes 34 pools with no finite
candidate. Candidate indices and representatives of identical segment bytes
gave the same counts throughout.

Single agreed with Relaxed at all 400 first disputes and in 12,431 pools.
It agreed at every decision on 373 paths, **including all 32 Relaxed
improvements**. Archived Single outcomes matched Relaxed in 392 cases
including failures. Retained gains matched in 399. On Summer 7, seed 7,
worker 1, the first disagreement with Single came at 25 s. Single saved
39 ms and Relaxed finished 98 ms slower than the start.

## First-pass outcomes

Each opportunity retains the starting time unless the pass beats it. Copies
repeat every starting input. The last column divides total gain by total
charged steps in billions.

| Arm | Opportunities | Finishes | Copies | Improved | Gain (ms) | Steps | ms per billion |
|---|---:|---:|---:|---:|---:|---:|---:|
| Archived Standard | 400 | 360 | 108 | 21 | 283 | 6,160,094,186 | 45.94 |
| Archived Single | 400 | 185 | 0 | 33 | 612 | 6,023,121,096 | 101.61 |
| Relaxed | 400 | 187 | 0 | 32 | 573 | 6,059,916,174 | 94.56 |
| Repeated Standard | 200 | 178 | 49 | 10 | 88 | 3,091,446,275 | 28.47 |
| Once | 200 | 135 | 0 | 14 | 182 | 3,069,945,083 | 59.28 |

Relaxed won 31, tied 349 and lost 20 against Standard. Mean gain increased
by 0.725 ms per opportunity, with a descriptive 95% interval of [0.100, 1.350].
In table order the track effects were −0.850, +1.200, +0.9875, +1.625
and +0.6625 ms. Once won 14, tied 177 and lost nine, averaging +0.470 ms
[−0.035, 1.100]. All 3,125 ordered resamples of five seed labels shared
across tracks gave the same percentile limits as 20,000 draws at seed zero.

Of the 49 exact copies under repeated Standard, Once produced 30 failures
and 19 slower finishes. Its 14 wins came from 13 slower Standard finishes
and one improvement. Only two of those 14 also beat Standard under continuous
relaxation on the same 200 opportunities.

## Checks and limits

I independently joined the [development records](../../../../results/research/acg-extension/development.json)
to [archived controls](../../../../results/research/acg-audit/first_replay.json)
by track, seed and worker. All 200 repeated Standard results matched the
archived finish or failure, ticks and input-change counters. All three branches
agreed through each first dispute on pool digests, logged choices and draw
counts. I checked the frozen source hashes and reviewed the first-finite-minimum
rule against the width-one search. I ran no simulations. The reduced records
support consistency checks but omit individual scores and physical states.

The [gate](../../../../results/research/acg-extension/gate.json) agrees with
the [protocol](protocol.md). The 800 new passes account for 500 verified
finishes and 12,221,307,532 steps. The 31 retained wins span all five tracks.
This clears the feasibility criteria. Part I is exploratory and compares equal
opportunity counts at different costs.
