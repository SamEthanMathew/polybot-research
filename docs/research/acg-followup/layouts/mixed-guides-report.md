# Do the two openings still accept a common block when guidance changes?

The [plan](mixed-guides-plan.md) followed inspection of the starting-guide
mixed outcomes. We keep all 54 qualifying pairs and 108 receiving assignments.
We combine 648 existing intact outcomes at eight seconds and 216 mixed ones
under the starting guide with 432 mixed outcomes under the solution guides.
The 1,296 assignments reuse these same openings throughout.
Three-second attempts are outside this calculation.

## Holding one guide fixed

Source uses the starting lap. Standard and Once use each saved solution as
the guide after the scheduled handoff. This affects the planner's proposed
edits, alignment and scores. Time limits and checkpoint cutoffs still refer
to the starting lap. O means own, B borrowed, in four-second blocks. Each
OO, OB, BO or BB column gives finishes for that order on N receivers.
Free, Both, First and Last are maxima for unrestricted choice, a common
window or a common first or last block. Low and High keep the first block
own and give the worst and best totals when choosing the last block per
pair. All comparisons use outcomes already measured, including playback
failures. Distinct restricts the comparison to the 22 pairs in which all
three guide recordings differ.

| Pairs | Guide | N | OO | OB | BO | BB | Free | Both | First | Last | Low | High |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | Source | 108 | 103 | 52 | 14 | 16 | 106 | 69 | 69 | 91 | 67 | 88 |
| All | Standard | 108 | 103 | 54 | 14 | 16 | 105 | 66 | 66 | 89 | 71 | 86 |
| All | Once | 108 | 99 | 49 | 14 | 17 | 102 | 67 | 69 | 86 | 64 | 84 |
| All | Any | 108 | 107 | 58 | 16 | 19 | 107 | 70 | 70 | 92 | 75 | 90 |
| Distinct | Source | 44 | 40 | 16 | 6 | 7 | 43 | 29 | 29 | 36 | 21 | 35 |
| Distinct | Standard | 44 | 40 | 18 | 6 | 7 | 42 | 26 | 26 | 34 | 25 | 33 |
| Distinct | Once | 44 | 36 | 13 | 8 | 8 | 39 | 27 | 28 | 31 | 19 | 30 |
| Distinct | Any | 44 | 43 | 19 | 8 | 8 | 43 | 29 | 29 | 36 | 27 | 35 |

The differences Last minus First for Source, Standard and Once are
22, 23 and 17 finishes. Picking the best guide separately
for every opening and assignment with hindsight gives 22. That last
row, Any, grants knowledge unavailable at decision time. It places no bound
on new input sequences or different random streams.

## Across layouts

Each cell gives First/Last. Gaps are Last minus First in finishes.

| Track | N | Source | Std | Once | Any | Source gap | Std gap | Once gap | Any gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D2 | 16 | 8/11 | 8/11 | 8/11 | 8/11 | 3 | 3 | 3 | 3 |
| D4 | 14 | 7/13 | 7/13 | 7/12 | 7/13 | 6 | 6 | 5 | 6 |
| D5 | 12 | 9/12 | 8/11 | 8/8 | 9/12 | 3 | 3 | 0 | 3 |
| S1 | 6 | 3/5 | 3/5 | 3/4 | 3/5 | 2 | 2 | 1 | 2 |
| S2 | 16 | 8/11 | 8/11 | 8/11 | 8/11 | 3 | 3 | 3 | 3 |
| S3 | 14 | 8/12 | 8/12 | 8/12 | 8/12 | 4 | 4 | 4 | 4 |
| S6 | 2 | 1/1 | 0/0 | 1/1 | 1/1 | 0 | 0 | 0 | 0 |
| W2 | 16 | 16/16 | 16/16 | 16/16 | 16/16 | 0 | 0 | 0 | 0 |
| W4 | 12 | 9/10 | 8/10 | 10/11 | 10/11 | 1 | 2 | 1 | 1 |
| All | 108 | 69/91 | 66/89 | 69/86 | 70/92 | 22 | 23 | 17 | 22 |

## Gains and losses for mixed windows

Compared with Source, Kept counts finishes under both guides, Gained only
under the replacement, Lost only under Source and Failed under neither.
Changed counts the two discordant groups. Across guides 21 of 216
mixed assignments changed outcome at least once. Each is counted once
even when both replacement guides change the starting outcome.

| Guide | Order | N | Kept | Gained | Lost | Failed | Changed |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard | OB | 108 | 51 | 3 | 1 | 53 | 4 |
| Standard | BO | 108 | 12 | 2 | 2 | 92 | 4 |
| Once | OB | 108 | 44 | 5 | 8 | 51 | 13 |
| Once | BO | 108 | 12 | 2 | 2 | 92 | 4 |

## Work and checks

The 432 new jobs took 1,505,533,066 measured simulation steps plus
12,597,998 explicit verification steps. This excludes setup and
opaque verifier work. Exit counts playback deadline failures. Fin counts
verified finishes. Late counts finishes with any checkpoint later than the
starting lap's corresponding tick plus 2,000, Miss counts all such
crossings and Calls counts verifier calls in acquisition and fresh replay.
Source gives the earlier mixed runs for comparison.

| Guide | Order | N | Exit | Fin | Late | Miss | Calls | Search | Replay |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Source | OB | 108 | 0 | 52 | 0 | 0 | 104 | 530,896,705 | 4,914,158 |
| Source | BO | 108 | 13 | 14 | 0 | 0 | 28 | 224,682,774 | 1,462,230 |
| Standard | OB | 108 | 0 | 54 | 0 | 0 | 108 | 527,413,858 | 5,147,291 |
| Standard | BO | 108 | 13 | 14 | 0 | 0 | 28 | 223,105,098 | 1,453,596 |
| Once | OB | 108 | 0 | 49 | 0 | 0 | 98 | 532,702,344 | 4,526,136 |
| Once | BO | 108 | 13 | 14 | 0 | 0 | 28 | 222,311,766 | 1,470,975 |

All 128 mixed and 128 intact comparisons with identical Standard and
starting guides agreed on decision histories, measured steps and outcomes.
The comparison deliberately reuses the same streams and prior observations.
The separate checker agrees on all pair, track and overall counts.

## One reversal on Desert 5

We selected replicate 1 after seeing the results. It was the only pair and fixed guide on which First
exceeded Last. For this pair the two openings were one second long. Each trial scheduled search after
another eight seconds. The middle columns list successful windows using absolute donors. The last two
columns give First/Last in total finishes across the 108 receivers and the 44 with distinct guides.

| Guide | From A | From B | Can share | All | Distinct |
| --- | --- | --- | --- | ---: | ---: |
| Start | AA, AB | AB, BB | Window AB | 69/91 | 29/36 |
| Standard | AA, AB | BA, BB | Last only | 66/89 | 26/34 |
| Once | AA | AB | First only | 69/86 | 28/31 |

The same eight assignments give a shared complete window under starting guidance, only a common ending
under Standard and only a common first block under Once. A dash means the trial never finished within
its assigned conditions. Times are milliseconds.

| Guide | Opening | AA | AB | BA | BB |
| --- | --- | ---: | ---: | ---: | ---: |
| Start | A | 29,098 | 29,049 | --- | --- |
| Start | B | --- | 28,976 | --- | 29,057 |
| Standard | A | 29,034 | 29,181 | --- | --- |
| Standard | B | --- | --- | 29,095 | 29,089 |
| Once | A | 28,998 | --- | --- | --- |
| Once | B | --- | 28,960 | --- | --- |

## Sensitivity to repeated prefixes

This further calculation followed inspection of the results. We weight pairs, tracks and distinct
track-specific Standard openings (cuts) equally in turn. Figures are Last minus First in percentage
points, first on the entire sample and then on pairs with three distinct guiding laps.

| Guide | 54 pairs | 9 tracks | 19 cuts | 22 pairs | 7 tracks | 16 cuts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Start | +20.37 | +19.51 | +15.57 | +15.91 | +12.14 | +11.46 |
| Standard | +21.30 | +20.44 | +17.98 | +18.18 | +19.29 | +16.93 |
| Once | +15.74 | +14.09 | +8.39 | +6.82 | +6.19 | +3.39 |
