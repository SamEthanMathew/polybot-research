# Independent check of the shared-window comparison

## Scope and method

The [analysis](sharing-plan.md) and [additional sensitivity](sharing-sensitivity.md)
followed inspection of the original outcomes and the additional mixed trials under
starting guidance. I completed the five-track check before consulting the further
intact outcomes. After all 1,296 intact trials closed I checked the second panel
separately. This review uses starting guidance for the four-window comparison.
The guide sensitivity here covers only intact windows.

Run `python3 -B tools/acg_sharing_audit.py --panel old` and repeat with `--panel new`. The checker reads the verified
development laps, original release ledger and 488 mixed assignments directly. It imports
no analysis or simulation code. I recovered 122 qualifying pairs, checked the receiver,
cut, stream, block and window identities, and reconciled recorded steps against the
trace, playback and decisions. Every scheduled exit counts. Reduced records cannot
independently establish the underlying physics.

The two rows are the Standard and Once openings. In **absolute** donor order AA, AB,
BA, BB the Standard row reads OO, OB, BO, BB and the Once row reads BB, BO, OB, OO.
I enumerated the 16 pairs of column choices and kept those agreeing on the required
blocks. Their best finish count equalled the unconstrained count minus one exactly
when both rows had successes but the projections of those successes had no common
choice. A randomised joint choice supported on the allowed assignments cannot exceed
their maximum. The same calculations passed all 256 synthetic binary tables and
all 16 intact-window tables.

## Five original layouts

First, Last and Both are ceilings with the specified blocks shared. Own uses each
receiver's own two blocks. The range keeps the first block own and shares either
last block per pair. Fast uses the corresponding block from the faster saved lap
and keeps the other block own. There were no ties in saved times.

| Layout | Receivers | Own | Free | First | Last | Both | Own first, shared last | Fast first | Fast last |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Desert 1 | 60 | 60 | 60 | 37 | 59 | 37 | 46–59 | 33 | 53 |
| Summer 5 | 76 | 76 | 76 | 43 | 75 | 43 | 61–75 | 39 | 68 |
| Summer 7 | 48 | 39 | 46 | 40 | 46 | 37 | 29–45 | 25 | 37 |
| Winter 3 | 46 | 38 | 42 | 23 | 40 | 23 | 29–40 | 18 | 34 |
| Winter 5 | 14 | 7 | 10 | 8 | 10 | 8 | 2–10 | 7 | 10 |
| All | 244 | 220 | 234 | 151 | 230 | 148 | 167–229 | 122 | 202 |

Sharing only the first, only the last and both blocks lost one finish in 83, 4
and 86 pairs respectively. The Last ceiling exceeded First in 79 pairs and tied
in 43. For intact windows alone the free and shared ceilings were 231 and 226 at
one second, 225 and 207 at three seconds, and 222 and 141 at eight seconds. The
5, 18 and 81 conflicts matched the absolute two-finish reciprocal contrasts.

Under the added restriction of an own first block, the two possible counts per
pair are OO on A plus OB on B, or OB on A plus OO on B. Summing the smaller
count over pairs gives **167**, above the best shared-first total of **151**.
Summer 7 and Winter 5 reverse this inequality. Fast last beat, tied or lost to the
shared-first ceiling in 60, 54 and 8 pairs. The pooled comparison cannot promise
an advantage on every pair.

| Choice | Faster than receiver | Same time | Slower | Failed | Positive gain (ms) | Search steps | Standardised direct checks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fast first | 35 | 13 | 74 | 122 | 662 | 1,864,277,600 | 17,200,048 |
| Fast last | 78 | 13 | 111 | 42 | 3,222 | 2,922,121,561 | 28,915,270 |

Search steps include constructing the starting trace. Direct checks use T + 3F
per successful time F as a common accounting convention. The original searches
had different verification arrangements. Gains presume offline retention of the
receiver's saved lap at the cut. Retaining it without new search gives all 244
finishes and zero improvement. There is no equal-work comparison.

## Nine additional layouts

I joined the verified generation times to the closed 216 source-guided mixed
assignments and the intact outcomes, using receiver, layout and replicate.
I checked every per-pair entry in the [four-window](../../../../results/research/acg-followup/layouts/sharing-cases.csv)
and [intact](../../../../results/research/acg-followup/layouts/sharing-intact.csv)
tables on both panels. The 176 four-window and 798 intact rows agreed with
the independent calculation. All nine-layout pairs had different controls on
both blocks. None tied in the saved lap times.

| Layout | Receivers | Own | Free | First | Last | Both | Own first, shared last | Fast first | Fast last |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Desert 2 | 16 | 16 | 16 | 8 | 11 | 8 | 9–11 | 8 | 10 |
| Desert 4 | 14 | 14 | 14 | 7 | 13 | 7 | 12–13 | 7 | 12 |
| Desert 5 | 12 | 9 | 12 | 9 | 12 | 9 | 4–12 | 6 | 9 |
| Summer 1 | 6 | 6 | 6 | 3 | 5 | 3 | 4–5 | 3 | 4 |
| Summer 2 | 16 | 16 | 16 | 8 | 11 | 8 | 9–11 | 8 | 9 |
| Summer 3 | 14 | 14 | 14 | 8 | 12 | 8 | 8–11 | 8 | 10 |
| Summer 6 | 2 | 1 | 1 | 1 | 1 | 1 | 0–1 | 0 | 0 |
| Winter 2 | 16 | 16 | 16 | 16 | 16 | 16 | 14–15 | 14 | 14 |
| Winter 4 | 12 | 11 | 11 | 9 | 10 | 9 | 7–9 | 6 | 8 |
| All | 108 | 103 | 106 | 69 | 91 | 69 | 67–88 | 60 | 76 |

All 37 conflicts on the full window were already conflicts on the first
block. Fifteen were also conflicts on the last. The Last ceiling beat First
in 22 pairs and tied in 32. The stronger historical separation **did not
carry over**. Keeping each first block own gave a worst shared-last total
of 67, below the best shared-first total of 69. The faster-lap last block
gave 76, beating that ceiling in 14 pairs, tying in 33 and losing in seven.
It trailed keeping both blocks own by 27 receivers. It improved 14 times
over the saved receiver, tied 29, lost time on 33 and failed on 32.
Positive gains totalled 341 ms, compared with 1,074 ms for Own. The two
faster-lap rules used 444,815,422 and 585,435,870 recorded steps respectively,
plus 5,564,849 and 7,039,754 direct verification steps.

At eight seconds, restricting the menu to the two intact windows gave free
and shared ceilings of 104 and 67 with the starting guide, 103 and 65 with
Standard, 100 and 66 with Once. Giving each window and receiver its best
guide in hindsight raised the counts to 107 and 69. The number of conflicts
can increase under more choice because the free ceiling can rise faster.

## Interpreting the denominator

Many pairs with no loss under sharing lack two individually successful
openings. Among the original 122 pairs, 113 had a successful alternative
on each opening, eight on exactly one and one on neither. On the further
layouts 52 of 54 pairs had both openings individually solvable and two had
only one. The counts below instead ask when both can finish, given the two
individual successes.

| Panel | Eligible pairs for this description | Common first | Common last | Common full window |
|---|---:|---:|---:|---:|
| Original | 113 | 30 | 109 | 27 |
| Additional | 52 | 15 | 37 | 15 |

This conditional description leaves all primary denominators unchanged.
In three original pairs, all on Summer 7, each block could be shared
separately but no common two-block sequence worked on both openings.
No such joint-only conflicts occurred on the additional panel.

I recalculated the [weighting checks](sharing-weights-report.md) as exact
fractions using the executed Standard opening digest, cut and layout.
Last minus First was +32.4 and +20.4 percentage points under pair weighting,
+28.5 and +19.5 under equal layouts, and +31.2 and +15.6 under equal distinct
Standard openings. The minimum leave-one-track-out differences were +28.0
and +17.0. In contrast, even the original lower-bound advantage of +6.6 points
reversed under equal tracks (−2.8) or Standard openings (−1.8).
All omission and weight calculations matched the numerical record.

## Interpretation for the paper

The reproducible contrast identifies which part of a recorded plan can be shared by two
openings under a fixed controller. [Li, Walsh and Littman, Definition 3, item 5](https://thomasjwalsh.net/pub/aima06Towards.pdf#page=5)
already give a common-optimal-action condition for state abstraction. Here each
row's binary payoff for a shared block maximises over its permitted private block.
The two searches after release remain separate. This calculation establishes no
state equivalence, speedup, unrestricted action bound or protection on unseen
streams. The faster-lap control provides one feasible choice. No arbitrary ending
is guaranteed to outperform a shared first block, even on these records.

The nine-layout intact ledger had SHA-256
`03d95a3cb0bdbbae178616dc76bbbdd57146d973f4a026c29c28195b6ad6d3cd`.
The starting-guide mixed ledger had SHA-256
`4b7e038b280a99e2b3bcb5705d9ad0bd7a2f657515fd7459aa0c88648162e84b`.
