# Exact calculation for the original 40 labels

This is a [post-hoc numerical check](uncertainty-plan.md). The weighted finish-gap change was
50.410 percentage points. The original 20,000 draws (NumPy default generator,
seed 0) gave [42.400, 58.333]. The discrete 2.5th and 97.5th percentiles with all
40 ordered draws enumerated by multiplicity are **[42.400, 58.203]** points. This removes
Monte Carlo error in the conditional percentile calculation. It adds no independent evidence.

For each label i retain its signed total xᵢ and its number nᵢ of receiving cases, keeping both
directions and all qualifying layouts. Start with one way to obtain (0, 0). For each of 40 draws
add the count at every (x, n) to (x + xᵢ, n + nᵢ) for each of the 40 labels. There are
26,540 reachable final pairs, 19,421 distinct values
of 100x/n and exactly 40⁴⁰ equiprobable ordered samples. Use the smallest value attaining the
target cumulative probability. Numerators and denominators stay together until the last draw.

## Dependence and weighting

| Unit | Groups | Min. cases | Max. cases | Equal weight | Omit one, low | High |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Label | 40 | 2 | 10 | 51.94 | 49.15 | 52.10 |
| Seed | 5 | 36 | 56 | 50.91 | 48.44 | 53.06 |
| Worker | 8 | 28 | 34 | 50.69 | 49.07 | 52.38 |
| Track | 5 | 14 | 76 | 38.17 | 36.90 | 54.35 |
| Standard prefix | 7 | 2 | 74 | 41.88 | 37.65 | 54.35 |

Equal weight averages each group's rate change. Omission ranges delete each group in turn, then
pool the remaining receivers as in the main analysis. Each row regroups the same observations.
The analysis is conditional on five chosen tracks and two successful original runs. Neither the
interval nor the deletion check describes uncertainty on unobserved layouts or all starts.

## Shared pseudorandom draws

Standard and Once repeat each generation label across tracks. All original playback and cutoff
conditions for one pair share a recovery stream. For those specified uses we found 162
distinct starting labels. The largest consumed index, including skipped draws, was
58,108. The smallest circular separation of starting positions was
640,911 draws. Distinct intervals overlapping in the additive
Mulberry32 counter numbered 0. We locate starts by multiplying by the inverse of
the odd increment modulo 2³². A counter-position comparison cannot establish independence of
outputs or comparability of tracks. Other experiments fall outside this scan.

[Label totals](../../../../results/research/acg-followup/transitions/labels.csv) ·
[Exact calculation](../../../../results/research/acg-followup/transitions/resampling.json)
