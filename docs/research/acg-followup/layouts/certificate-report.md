# Finding out whether a common block works

The [ordered search calculation](certificate-note.md) is retrospective. All the outcomes from
the six two-block sets were already known. This analysis changes no simulator job, limit or
trial order. It reconstructs an ordered procedure by looking up queries in recorded tables,
assuming that calling them in this order or omitting a query leaves later outcomes unchanged.
Only the fact and cost of an attempted finish are revealed. All searches use the starting guide.
R0 through R3 share the same 69 pairs.

## Deciding the question

Can both openings finish with one common supplier for the specified four seconds?
Try the faster saved lap as supplier first, breaking ties in favour of A. Test the recipient
before the donor. Try the opening's own inputs in the free block first, the other lap's only
on failure. Stop a supplier at the first opening for which neither trial succeeds. Stop the
search at the first supplier for which both openings finish. If necessary try the opposite
supplier with the same procedure. A negative decision rules out a joint success only among
the eight measured trials. A positive decision need not minimise either finish time.

| Set | Block | Yes | No | Trials | Yes cost | No cost | Share (%) | Mean | Random |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | First | 30 | 92 | 476 | 927.14 | 486.57 | 19.6 | 11.59 | 22.93 |
| Five | Last | 109 | 13 | 330 | 3,192.38 | 229.93 | 47.4 | 28.05 | 31.02 |
| Nine | First | 15 | 39 | 201 | 267.15 | 136.89 | 24.2 | 7.48 | 12.99 |
| Nine | Last | 37 | 17 | 171 | 587.17 | 112.95 | 42.0 | 12.97 | 15.42 |
| R0 | First | 7 | 62 | 271 | 150.06 | 340.04 | 22.4 | 7.10 | 14.50 |
| R0 | Last | 31 | 38 | 236 | 608.90 | 380.00 | 45.2 | 14.33 | 18.67 |
| R1 | First | 6 | 63 | 270 | 128.81 | 358.28 | 21.5 | 7.06 | 14.64 |
| R1 | Last | 30 | 39 | 242 | 680.48 | 357.69 | 45.8 | 15.05 | 18.61 |
| R2 | First | 7 | 62 | 269 | 131.39 | 336.33 | 20.7 | 6.78 | 14.48 |
| R2 | Last | 31 | 38 | 235 | 635.28 | 336.79 | 43.1 | 14.09 | 18.32 |
| R3 | First | 6 | 63 | 273 | 128.96 | 381.06 | 23.0 | 7.39 | 15.04 |
| R3 | Last | 27 | 42 | 246 | 573.64 | 411.82 | 44.4 | 14.28 | 18.76 |

Yes and No count pairs. Trials counts queries through the decision. Yes cost and No cost sum
the work used in each case, including all failed queries. Share divides the combined cost by
the cost of testing every window on both openings. Mean and Random give work per pair under
the stated order and uniform order. Costs here are in millions of steps. In the next table
the two work totals are exact simulator steps with direct checks. Each trial costs its
measured steps for traces, playback and replanning plus T + 3F on a finish at F. Verifier
internals, extra runtimes, original solutions and scheduling overhead are outside the charge.

| Set | Share | Yes trials | No trials | Mean trials | Random trials | Steps | Full |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | First | 107 | 369 | 3.902 | 4.747 | 1413714911 | 7220851828 |
| Five | Last | 273 | 57 | 2.705 | 3.701 | 3422314659 | 7220851828 |
| Nine | First | 45 | 156 | 3.722 | 4.727 | 404041580 | 1667327727 |
| Nine | Last | 103 | 68 | 3.167 | 4.076 | 700124008 | 1667327727 |
| R0 | First | 23 | 248 | 3.928 | 5.056 | 490095172 | 2189730980 |
| R0 | Last | 81 | 155 | 3.420 | 4.674 | 988903928 | 2189730980 |
| R1 | First | 17 | 253 | 3.913 | 5.071 | 487091760 | 2267169842 |
| R1 | Last | 82 | 160 | 3.507 | 4.630 | 1038166314 | 2267169842 |
| R2 | First | 21 | 248 | 3.899 | 5.047 | 467719305 | 2256576604 |
| R2 | Last | 79 | 156 | 3.406 | 4.591 | 972065652 | 2256576604 |
| R3 | First | 21 | 252 | 3.957 | 5.105 | 510025874 | 2218428422 |
| R3 | Last | 76 | 170 | 3.565 | 4.743 | 985463397 | 2218428422 |

The [per-pair file](../../../../results/research/acg-followup/layouts/certificate-queries.csv)
gives each trace in query order. B/BA- means a failed attempt on B with B's first block and
A's second. A plus marks success. The columns ending in sum count work over all 128 orders.
Min and max allow choosing a different order for each pair.

For arbitrary binary cell outcomes, a positive certificate consists of one success on each
opening with the same shared supplier. For a negative certificate each supplier needs an
opening on which both queries failed. With fewer observations the missing entries might
allow the opposite answer. The cheapest positive or negative certificate prices only the
necessary cells. A suitable order attains it but may need to know the answers first.

## Applying one order to a whole set

The 128 orders use seven bits. The first chooses which shared supplier to try first.
The next two set the order of openings for shared suppliers 0 and 1. The last four set the
first free supplier for each (shared supplier, opening) in lexicographic order. The binary
index counts from 0 with the first decision as the high bit. Unreached choices still count.

We first checked the stated order, uniform order and the wider range allowing the order to
change on every pair. After seeing those results we fixed one order across pairs for each
constraint, comparing all 128 by 128 combinations. Number the two openings and their recorded
suppliers by A and B, or by faster and slower saved times (Speed, A first on a tie). The
chosen initial policy uses Speed bits 0100101. Use the same convention for both restrictions.
An order receives no information about which queries would succeed before trying them.

| Set | A/B | Speed | Same | Worst | Pairs | Trials | Select | Equal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 10864 | 11304 | 100 | -2 | -9 | 9472 | -1 | 0.00 |
| Nine | 16384 | 16384 | 128 | 0 | 0 | 10240 | -3 | 0.00 |
| R0 | 16384 | 16384 | 128 | 0 | -1 | 10240 | 0 | 0.00 |
| R1 | 16384 | 16384 | 128 | 0 | 0 | 10240 | -1 | 0.00 |
| R2 | 16384 | 16384 | 128 | 0 | -1 | 10496 | -1 | -0.69 |
| R3 | 16384 | 16384 | 128 | 0 | -1 | 11520 | -1 | -0.69 |

A/B and Speed count combinations out of 16,384 in which Last finds at least as many pairs
as First at **every** per-pair step cap. Same counts the 128 comparisons using identical
Speed orders. Worst is the minimum Last minus First count across all caps and all fixed
Speed combinations. Pairs permits the most expensive Last order and cheapest First order on
every pair. Trials repeats the Speed count at every cap on the number of queries instead.
Select gives the smallest count difference across caps and selections of one pair per
Standard prefix under the stated policy. Equal gives the minimum percentage point difference
if each prefix gets equal weight. These changes of weights also followed the original analysis.

### Fixed orders with equal group weights

| Set | Tracks | Orders T | Low T | Prefixes | Orders P | Low P |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 5 | 12000 | -2.86 | 7 | 12000 | -2.04 |
| Nine | 9 | 14976 | -1.39 | 19 | 14944 | -1.10 |
| R0 | 12 | 16384 | 0.00 | 18 | 15616 | -1.39 |
| R1 | 12 | 16384 | 0.00 | 18 | 16384 | 0.00 |
| R2 | 12 | 15616 | -0.35 | 18 | 10496 | -2.08 |
| R3 | 12 | 15616 | -0.35 | 18 | 10368 | -2.08 |

This further check followed the equal-pair result. Give each track or Standard prefix the
same weight, then distribute it equally among its pairs. Orders counts the qualifying Speed
combinations out of 16,384 over all step caps. Low gives the smallest weighted difference
in percentage points at any step cap across all combinations. Groups with no double success
remain in the denominator. The strict comparisons use exact weights before rounding.

### Range across integer step allowances

| Set | Low | High | U low | U high | Loose min | Loose max | A/B min | Speed min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 0 | 82 | 0 | 79 | -9 | 98 | -3 | -2 |
| Nine | 0 | 22 | 0 | 705/32 | 0 | 32 | 0 | 0 |
| R0 | 0 | 25 | 0 | 24 | -1 | 26 | 0 | 0 |
| R1 | 0 | 24 | 0 | 24 | 0 | 25 | 0 | 0 |
| R2 | 0 | 24 | 0 | 24 | -1 | 24 | 0 | 0 |
| R3 | 0 | 21 | 0 | 21 | -1 | 23 | 0 | 0 |

### Range across query allowances

| Set | Low | High | U low | U high | Loose min | Loose max | A/B min | Speed min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 0 | 82 | 0 | 79 | -29 | 108 | -10 | -11 |
| Nine | 0 | 22 | 0 | 22 | -14 | 36 | -7 | -5 |
| R0 | 0 | 25 | 0 | 24 | -6 | 30 | -4 | -4 |
| R1 | 0 | 24 | 0 | 24 | -6 | 30 | -3 | -3 |
| R2 | 0 | 24 | 0 | 24 | -7 | 31 | -4 | -4 |
| R3 | 0 | 22 | 0 | 21 | -6 | 27 | -4 | -4 |

Low and High use the stated policy. U uses the uniform mean over all orders. Loose compares
arbitrarily different orders on every pair. The last two minima fix one order per constraint
and panel. Only successes completed within the cap count. Each pair gets a fresh allowance.
Finding one finish, exhausting the cap and returning a negative decision all give zero credit.

The [curves](../../../../results/research/acg-followup/layouts/certificate-caps.csv) contain
every breakpoint, including cap zero. The uniform entries are integer numerators over 128.
Columns ending in min and max use each pair's least and greatest work, respectively.
The numeric [summary](../../../../results/research/acg-followup/layouts/certificate-summary.json)
gives exact means, reversal intervals and order witnesses. Costs alone cannot show elapsed
time or prove that sharing is useful when both original solutions are available.

## Independent checks

One program enumerates the orders, recording only queried cells, and sweeps the cap
breakpoints. A separate program combines the cost distributions at the three levels of
the decision tree. It compares fixed orders by sorting the positive costs. For every rank
reached by First, Last must reach at least that rank at the same or a smaller cost. This
is equivalent to the count comparison at every cap. A third check uses the earlier
[minimum costs](sharing-work-report.md) on successes with full knowledge of the table.
