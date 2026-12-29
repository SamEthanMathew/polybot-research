# Pair-level differences under reciprocal playback

This exploratory analysis uses all 122 previously selected pairs and their three sets of planned windows.
No simulation was added. The [reduced counts](../../../../results/research/acg-followup/transitions/pairs.json)
give all 16 patterns by layout, including unobserved patterns.

For a given duration let Yij indicate a finish from prefix i with window j followed by the same replanning
rule. The two prefixes are A (Standard) and B (Once). The contrast for a pair in finish counts is

    C = (YAA + YBB) − (YAB + YBA).

In the rate gap each pair contributes C/2, with equal weight across pairs. Grouping by receiver gives
(YAA − YAB) + (YBB − YBA). Grouping by window gives (YAA − YBA) + (YBB − YAB). Each prefix and
each assigned window occurs on both sides. Terms additive in prefix and window cancel on the binary
outcome scale. This algebra describes the design. It supplies neither a causal physical mechanism nor
a test of independent, representative pairs. On early exits only the planned window is balanced.

| Duration | C = −2 | −1 | 0 | +1 | +2 | Mean gap in percentage points |
|---|---:|---:|---:|---:|---:|---:|
| 1 s | 4 | 12 | 94 | 11 | 1 | -2.9 |
| 3 s | 0 | 8 | 50 | 46 | 18 | +30.3 |
| 8 s | 0 | 0 | 6 | 35 | 81 | +80.7 |

The gap widened within 83 pairs, tied in 34, and narrowed in 5
between three and eight seconds. The average change was 50.41 percentage points.
At eight seconds each of the two borrowed-only finishes shares its pair with an own-only finish in
the opposite direction. A pair-level tie can hide such disagreement.

| Duration and fixed quantity | Both finish | Own only | Borrowed only | Neither |
|---|---:|---:|---:|---:|
| 1 s, fixed receiver | 188 | 18 | 25 | 13 |
| 1 s, fixed window | 190 | 16 | 23 | 15 |
| 3 s, fixed receiver | 123 | 88 | 14 | 19 |
| 3 s, fixed window | 126 | 85 | 11 | 22 |
| 8 s, fixed receiver | 21 | 199 | 2 | 22 |
| 8 s, fixed window | 21 | 199 | 2 | 22 |

Each row counts the same 244 comparisons regrouped in one of two ways. With a fixed receiver we switch
the assigned window. With a fixed window we switch the receiving prefix. At one second,
16 pairs have identical tapes in the window. They are deterministic checks
in the first comparison. No pair has identical windows at three or eight seconds. These data include six
eight-second borrowed attempts that stopped before the planned return to search.
