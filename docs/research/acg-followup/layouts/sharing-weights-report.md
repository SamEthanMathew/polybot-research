# Dependence on repeated openings

This [descriptive check](sharing-weights.md) concerns the starting guide.
Each pair contributes two receivers. There are seven distinct Standard
prefixes by track, cut and inputs on the original panel, and 19 on
the further one. Every contrast is calculated within one panel.

## Can both openings finish?

The first three columns count pairs in which neither, one or both
openings have at least one successful choice. The last three count pairs
in that last group with two finishes when assigning a common whole
window, first block or last block. We can retain the maximum in some
pairs simply because one opening had no successful alternative.

| Tracks | Neither | One | Two | Window | First | Last |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 1 | 8 | 113 | 27 | 30 | 109 |
| Nine | 0 | 2 | 52 | 15 | 15 | 37 |

## Which parts disagree?

Loss counts pairs for which agreement on a whole eight-second window
reduces the attainable number of finishes by one. Among those pairs,
First alone and Last alone count conflicts confined to that block.
Overlap counts conflicts on both. Whole only means that each position
can be shared separately, but there is no common successful sequence.
No loss includes pairs in which one or both receivers have no successful window.

| Tracks | Pairs | Any loss | First alone | Last alone | Overlap | Whole only | No loss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 122 | 86 | 79 | 0 | 4 | 3 | 36 |
| Nine | 54 | 37 | 22 | 0 | 15 | 0 | 17 |

## Reweighting the contrasts

Differences in percentage points. Last and First allow the other block
to vary by receiver. Low gives both openings their own first block and
takes the worse shared last block for each pair. Fast last instead
takes the faster saved lap's last block, breaking ties for Standard. Own
keeps both assigned blocks own. Each choice permits a new search after
eight seconds. All counts include pre-search exits.

| Tracks | Weighting | Last minus First | Low minus First | Fast last minus Own |
| --- | --- | ---: | ---: | ---: |
| Five | Pairs | +32.4 | +6.6 | -7.4 |
| Five | Tracks | +28.5 | -2.8 | -2.7 |
| Five | Prefixes | +31.2 | -1.8 | -15.7 |
| Five | Omit low | +28.0 | -1.2 | -9.1 |
| Five | Omit high | +37.2 | +13.8 | -6.0 |
| Nine | Pairs | +20.4 | -1.9 | -25.0 |
| Nine | Tracks | +19.5 | -6.2 | -27.2 |
| Nine | Prefixes | +15.6 | -10.4 | -32.0 |
| Nine | Omit low | +17.0 | -7.4 | -28.1 |
| Nine | Omit high | +23.9 | +3.1 | -21.7 |

The first three rows per panel weight each pair, track or Standard
prefix equally. Within a group all pairs have the same weight. Omit
low and high give the minimum and maximum after excluding one track
at a time and returning to equal pair weights. The omitted track may
differ across columns. These are sensitivity checks on the observed
outcomes. They provide no interval for future layouts. Exact rational
values and every track omission are in the numerical record.
