# Independent review of the first disagreements · 17 December 2026

I joined the three completed records by track, seed and worker and checked
the plans, source hashes and common prefix digests. I recalculated rankings
from all 51,600 finite score pairs, breaking ties by earlier candidate index
and comparing committed input bytes by their recorded equivalence classes.
Duplicate inputs always had identical scores and time corrections.

## First different controls

The [split reconstruction](split-plan.md) covers all 400 original disputes.
At commitment, the two cars differed in position every time. Median separation
was 3.44 cm (quartiles 0.97 and 5.60 cm). The median number of changed input
ticks was 62. Scoring occurred three seconds later.

I reconstructed the scores of the unedited candidate and both winners from
their endpoint components. For Standard winner a and Relaxed winner b, both
preferences were strict. The median Standard disadvantage of b was 42.61 ms,
and its median Relaxed advantage was 1.00 ms. Their sum in each pool equalled
the extra penalty waived for b over a. The maximum was 337.50 ms, within
the 350 ms bound. In 311 pools b matched a row one tick ahead. Only 119
projected exactly 1 ms of gain after the speed penalty.

## Correcting the matched time

For residual r from the nearest sampled point and displacement v to a neighbour,
nearest-point selection gives 2r·v ≤ v·v. The projection therefore moves the
matched clock by at most 0.5 ms. The [implementation](../../../../tools/polysim/acg_time_check.mjs)
skips zero-length segments and changes only the clock. The largest recorded
absolute shift was 0.499955 ms. A score gap above 1 ms survives any such pair
of corrections. Against the other original winner, 400 Standard and 89 Relaxed
gaps exceeded 1 ms. Against every different input, just 34 and 64 did.

**Both original pairwise preferences survived in 399 pools.** On Summer 5,
seed 11, worker 4, the corrected Relaxed score preferred candidate 0 to 88
by 0.335 ms, but candidate 21 beat both. Ranking the entire pool kept all
400 Standard choices and 238 Relaxed choices. The rules still chose different
inputs in all 400 pools. Standard chose the unedited continuation 398 times
and Relaxed never did.

Of the 162 Relaxed changes, 79 switched to another input originally tied for
best and 83 displaced a unique best. Changes occurred in 160 of the 311 pools
with a one-tick lead and two of the other 89. The [timing analysis](timing-plan.md)
leaves earlier decisions untouched, including the 25 common opening segments.

## Varying both penalties on the original pools

For the [retrospective weight analysis](weight-plan.md), I solved each
candidate's inequalities against every other score line using exact binary
rationals and checked both endpoint intersections. All nine weights and all
six summaries agreed. At half weight 382 choices matched Standard, 11 matched
Relaxed and seven matched neither.

| Track (80 pools each) | Relaxed kept after timing correction | Standard at half weight | Other input over a positive-width interval |
|---|---:|---:|---:|
| Desert 1 | 69 | 63 | 18 |
| Summer 5 | 54 | 80 | 61 |
| Summer 7 | 10 | 80 | 75 |
| Winter 3 | 35 | 80 | 54 |
| Winter 5 | 70 | 79 | 66 |
| **Total** | **238** | **382** | **274** |

Different inputs tied for best in four Standard and 104 Relaxed pools. Of those
104, the chosen input won only at zero weight in 89. The median first boundary
leaving Relaxed was 0.85% of the original penalties. The median last boundary
entering Standard was 7.46%. Point ties alone never counted as intervals.

The split and timing audits charged 233,272,200 and 232,422,200 steps
respectively. The weight analysis required none. I ran no simulations.
The reduced records omit coordinates, so I could check the projection code
and apply the recorded shifts but could not independently reconstruct them.
These selected pools cannot establish a change in final lap time.
