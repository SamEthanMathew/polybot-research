# Where can the two openings agree?

The [prediction](segments-plan.md) **passed**. Requiring agreement at positions 3 and 4
allowed both openings to finish in 42 of 54 pairs. The largest count among the other
choices was 40, for 24. A tie for first fails. The earlier four-window results
on these same pairs were known before we ran the twelve additional windows per opening.

## Six ways to share four seconds

Positions 1 to 4 are consecutive two-second periods in the original eight seconds.
For example, 13 requires the same suppliers at positions 1 and 3. At the other two
positions the openings can choose independently. Each restriction allows 64 labelled
joint assignments. All 32 opening and window combinations on a pair were measured.
We kept every assignment including any that stopped before the scheduled handoff.

| Share | Pairs | Tracks | Prefixes | Win | Tie | Loss | Fin | Fast | Two |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | 17 | 27.2 | 33.8 | 25 | 29 | 0 | 71 | 60 | 8 |
| 13 | 19 | 30.7 | 40.4 | 23 | 31 | 0 | 73 | 56 | 4 |
| 14 | 19 | 30.7 | 40.4 | 23 | 31 | 0 | 73 | 57 | 5 |
| 23 | 39 | 61.6 | 67.0 | 3 | 51 | 0 | 93 | 76 | 23 |
| 24 | 40 | 63.0 | 68.1 | 3 | 50 | 1 | 94 | 70 | 17 |
| 34 | 42 | 70.4 | 71.6 | 0 | 54 | 0 | 96 | 76 | 23 |

Pairs counts cases permitting two finishes. Tracks and Prefixes report this percentage
with equal weight on each of nine tracks and 19 Standard prefixes respectively.
Win, Tie and Loss compare 34 with the row on the same pairs. Fin counts the maximum
individual finishes out of 108. Fast and Two count finishes and joint successes when
both use the faster saved lap at the required positions and their own inputs elsewhere.
Standard supplies a tie. The same choices at 12 and 34 were already measured.

| Track | Pairs | 12 | 13 | 14 | 23 | 24 | 34 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D2 | 8 | 0 | 0 | 0 | 4 | 5 | 5 |
| D4 | 7 | 0 | 0 | 0 | 7 | 7 | 7 |
| D5 | 6 | 3 | 4 | 4 | 6 | 6 | 6 |
| S1 | 3 | 0 | 0 | 0 | 0 | 0 | 2 |
| S2 | 8 | 0 | 0 | 0 | 4 | 4 | 4 |
| S3 | 7 | 2 | 3 | 3 | 5 | 5 | 5 |
| S6 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| W2 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| W4 | 6 | 4 | 4 | 4 | 5 | 5 | 5 |
| All | 54 | 17 | 19 | 19 | 39 | 40 | 42 |

Cells count pairs allowing two finishes under the required agreement. The same pair
can contribute to several columns. The tracks, prefixes and columns are dependent.

## What the extra choices changed

| Share | Fin 4 | Fin 16 | Joint 4 | Joint 16 | Gain |
| --- | ---: | ---: | ---: | ---: | ---: |
| None | 106 | 106 | 52 | 52 | 0 |
| 12 | 69 | 71 | 15 | 17 | 2 |
| 34 | 91 | 96 | 37 | 42 | 5 |
| 1234 | 69 | 71 | 15 | 17 | 2 |

Fin and Joint count individual finishes and pairs that permit both. Columns 4 and 16
refer to numbers of available windows per opening. Gain counts additional joint successes.
The four older windows were AAAA, AABB, BBAA and BBBB in two-second notation.

| From | N | Common | Either | 12 only | 34 only | Neither | Short |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Common | 15 | 15 | 0 | 0 | 0 | 0 | 0 |
| Ending | 22 | 1 | 0 | 0 | 21 | 0 | 0 |
| Neither | 15 | 1 | 0 | 0 | 4 | 10 | 0 |
| Short | 2 | 0 | 0 | 0 | 0 | 0 | 2 |

A new common window solved 2 of the 37 original conflicts. The rows separate pairs
which originally permitted one window for both, only a common ending, neither half
despite two individual successes, or too few successes even without agreement (Short).
Read across for the new partition. Common takes precedence. Either then means each
half can be shared separately but the entire window cannot. Neither still permits
two finishes without either of these constraints.

## How much must differ?

The minimum number of different positions and its frequency were 0 (17), 1 (21), 2 (5), 3 (5), 4 (4).
On 2 pairs no choice finished both. Mandatory position counts were 1 (33), 2 (12), 3 (10), 4 (4).
In 2 pairs some position had to differ but none in particular.

| Differ | Mandatory | Minimal | Shortest | Sufficient |
| --- | ---: | ---: | ---: | ---: |
| None | 19 | 17 | 17 | 17 |
| 1 | 20 | 21 | 21 | 38 |
| 2 | 0 | 2 | 2 | 19 |
| 3 | 0 | 0 | 0 | 17 |
| 4 | 0 | 0 | 0 | 17 |
| 12 | 3 | 4 | 4 | 42 |
| 13 | 1 | 2 | 2 | 40 |
| 14 | 0 | 1 | 1 | 39 |
| 23 | 0 | 0 | 0 | 19 |
| 24 | 0 | 0 | 0 | 19 |
| 34 | 0 | 0 | 0 | 17 |
| 123 | 5 | 5 | 5 | 48 |
| 124 | 0 | 0 | 0 | 42 |
| 134 | 0 | 0 | 0 | 40 |
| 234 | 0 | 0 | 0 | 19 |
| 1234 | 4 | 4 | 4 | 52 |

Among pairs allowing two finishes, Mandatory counts the exact set of positions where
all successful joint choices differ. Minimal counts pairs in which the indicated set
works and no proper subset works. Shortest counts those where its cardinality is also
minimum. Sufficient counts cases allowing differences confined to these positions.
For example, if one success differs only in 1 and another only in 23, both may be minimal
even though only the first is shortest. Each pair can appear in multiple rows for the
last three columns. None denotes the empty set.

## All restrictions

| Share | Choices | Two | Zero | Joint | Best | Fast | Joint fast | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| None | 13824 | 1877 | 6933 | 52 | 106 | 103 | 49 | 686.08 |
| 1 | 6912 | 619 | 3147 | 19 | 73 | 57 | 5 | 447.88 |
| 2 | 6912 | 872 | 3400 | 40 | 94 | 74 | 21 | 593.09 |
| 3 | 6912 | 925 | 3453 | 42 | 96 | 78 | 25 | 614.28 |
| 4 | 6912 | 932 | 3460 | 48 | 102 | 88 | 35 | 651.50 |
| 12 | 3456 | 298 | 1562 | 17 | 71 | 60 | 8 | 450.38 |
| 13 | 3456 | 313 | 1577 | 19 | 73 | 56 | 4 | 444.33 |
| 14 | 3456 | 312 | 1576 | 19 | 73 | 57 | 5 | 446.13 |
| 23 | 3456 | 441 | 1705 | 39 | 93 | 76 | 23 | 602.71 |
| 24 | 3456 | 436 | 1700 | 40 | 94 | 70 | 17 | 585.38 |
| 34 | 3456 | 465 | 1729 | 42 | 96 | 76 | 23 | 592.48 |
| 123 | 1728 | 152 | 784 | 17 | 71 | 59 | 7 | 449.15 |
| 124 | 1728 | 153 | 785 | 17 | 71 | 59 | 7 | 452.82 |
| 134 | 1728 | 159 | 791 | 19 | 73 | 57 | 5 | 448.50 |
| 234 | 1728 | 222 | 854 | 38 | 92 | 76 | 23 | 601.64 |
| 1234 | 864 | 79 | 395 | 17 | 71 | 60 | 8 | 452.31 |

Choices counts ordered joint assignments. Two and Zero count those finishing both and
neither. Joint counts pairs permitting two finishes. Best counts the maximum individual
finishes. Fast and Joint fast use the rule based on the faster saved lap. With no
restrictions this rule is Own. Cost charges only those two choices per pair, in millions
of steps including direct checks. Finding a hindsight optimum has no charge here.

For each opening group its successful windows by their suppliers at shared positions.
The groups represented on both openings permit two finishes. Multiply the two success
counts in each group and sum to count choices finishing both. With a uniform choice each
opening sees every window equally often, irrespective of the required agreement. A separate
enumeration of all 256 assignments checked each optimum, count, witness and minimal set.

Pairs by number of distinct planned windows per opening were 54 with 16.
Across openings there were 0 unordered pairs of labels with identical
planned controls and 0 further pairs with the same played history.
Collapse equal supplier blocks to one representative at each position. Label multiplicity
is constant within pair and restriction, so neither the best result nor the proportion of
joint choices finishing both within a pair changes. Dividing pooled distinct counts can
give pairs unequal weights and change the ranking. The prediction counts every pair once.

| Share | Labelled | Two | Zero | Distinct | Two | Zero |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| None | 13824 | 1877 | 6933 | 13824 | 1877 | 6933 |
| 1 | 6912 | 619 | 3147 | 6912 | 619 | 3147 |
| 2 | 6912 | 872 | 3400 | 6912 | 872 | 3400 |
| 3 | 6912 | 925 | 3453 | 6912 | 925 | 3453 |
| 4 | 6912 | 932 | 3460 | 6912 | 932 | 3460 |
| 12 | 3456 | 298 | 1562 | 3456 | 298 | 1562 |
| 13 | 3456 | 313 | 1577 | 3456 | 313 | 1577 |
| 14 | 3456 | 312 | 1576 | 3456 | 312 | 1576 |
| 23 | 3456 | 441 | 1705 | 3456 | 441 | 1705 |
| 24 | 3456 | 436 | 1700 | 3456 | 436 | 1700 |
| 34 | 3456 | 465 | 1729 | 3456 | 465 | 1729 |
| 123 | 1728 | 152 | 784 | 1728 | 152 | 784 |
| 124 | 1728 | 153 | 785 | 1728 | 153 | 785 |
| 134 | 1728 | 159 | 791 | 1728 | 159 | 791 |
| 234 | 1728 | 222 | 854 | 1728 | 222 | 854 |
| 1234 | 864 | 79 | 395 | 864 | 79 | 395 |

## Descriptive checks after inspection

The mandatory-position counts above were planned. We then checked their direction.
At such a position either both openings need their own inputs, or both need the other's.

| Position | Own | Crossed |
| --- | ---: | ---: |
| 1 | 33 | 0 |
| 2 | 12 | 0 |
| 3 | 10 | 0 |
| 4 | 4 | 0 |

A 1 marks a pair where both can finish under that restriction. The six digits are in order
12, 13, 14, 23, 24 and 34. Each pair contributes once.

| Pattern | Pairs |
| --- | ---: |
| 000000 | 11 |
| 000001 | 3 |
| 000010 | 1 |
| 000111 | 20 |
| 011111 | 2 |
| 111111 | 17 |

The first five rows compare 34 with the indicated requirement. The free1 row compares
the worst of 23, 24 and 34 on each pair against the best of 12, 13 and 14 on that pair.
These six rows score the possibility of two finishes. For the two fast rows we compare
individual finishes when using the faster lap under 34 with using it under 23 or 234.
Only the recipient changes, so these differences are at most one in magnitude.

| Against | Win | Tie | Loss | Low | High | Omit low | Omit high |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | 25 | 29 | 0 | 4 | 10 | 18 | 25 |
| 13 | 23 | 31 | 0 | 3 | 9 | 16 | 23 |
| 14 | 23 | 31 | 0 | 3 | 9 | 16 | 23 |
| 23 | 3 | 51 | 0 | 0 | 2 | 1 | 3 |
| 24 | 3 | 50 | 1 | -1 | 2 | 0 | 2 |
| free1 | 20 | 34 | 0 | 3 | 8 | 13 | 20 |
| fast_23 | 7 | 40 | 7 | -5 | 3 | -2 | 2 |
| fast_234 | 7 | 40 | 7 | -4 | 3 | -2 | 2 |

Low and High sum the minimum and maximum within each of the 19 Standard prefix groups,
covering all choices of one pair per group. Omit low and high omit one track at a time
and retain all other pairs. The numerical summary gives every track omission separately.

## Acquisition work

| Order | N | Fin | Early | Late | Search | Checks | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AAAA | 108 | 57 | 11 | 0 | 431.34 | 5.29 | 436.63 |
| AAAB | 108 | 45 | 11 | 0 | 423.21 | 4.18 | 427.39 |
| AABA | 108 | 35 | 11 | 0 | 381.82 | 3.41 | 385.23 |
| AABB | 108 | 37 | 11 | 0 | 372.51 | 3.56 | 376.08 |
| ABAA | 108 | 26 | 10 | 0 | 322.80 | 2.57 | 325.37 |
| ABAB | 108 | 21 | 10 | 0 | 313.88 | 2.16 | 316.04 |
| ABBA | 108 | 29 | 13 | 0 | 334.07 | 2.91 | 336.98 |
| ABBB | 108 | 27 | 13 | 0 | 333.13 | 2.76 | 335.88 |
| BAAA | 108 | 27 | 0 | 0 | 380.23 | 2.52 | 382.74 |
| BAAB | 108 | 27 | 0 | 0 | 356.24 | 2.49 | 358.73 |
| BABA | 108 | 23 | 1 | 0 | 354.63 | 2.18 | 356.81 |
| BABB | 108 | 28 | 1 | 0 | 366.81 | 2.72 | 369.53 |
| BBAA | 108 | 29 | 2 | 0 | 383.06 | 2.82 | 385.88 |
| BBAB | 108 | 29 | 2 | 0 | 390.86 | 2.86 | 393.73 |
| BBBA | 108 | 46 | 0 | 0 | 420.72 | 4.37 | 425.10 |
| BBBB | 108 | 62 | 0 | 0 | 463.01 | 5.73 | 468.74 |
| Earlier | 432 | 185 | 24 | 0 | 1,649.92 | 17.40 | 1,667.33 |
| Added | 1296 | 363 | 72 | 0 | 4,378.40 | 35.14 | 4,413.53 |

Each row includes both openings. Earlier and Added are subtotals. Early counts checkpoint
exits during playback. Late counts individual checkpoint violations discovered on finishes.
Search includes reference traces and playback. Checks adds T + 3F on each finish at F.
The last three columns are in millions of steps. Game verifier internals are outside the meter.

Of the 1,296 added trials 363 finished. The total charge was 4,413,533,796
of 9,815,965,872 reserved steps. Late crossings totalled 0.
They affected 0 of 363 finishes. These results use only
one fixed search stream per pair. The calculation does not estimate general game performance.

The [reduced files](../../../../results/research/acg-followup/layouts/) include
segments-cells.csv, segments-pairs.csv, segments-choices.csv, segments-minimal.csv and
segments-summary.json. In the CSV files None means an empty set and a blank means
unavailable. In the JSON summary the empty string represents an empty subset.
