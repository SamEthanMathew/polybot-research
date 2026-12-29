# Budget and sign sensitivity · 17 December 2026

**Feasibility check before new runs.** I used only the historical
[runs](../../../../results/research/acg2027/runs.csv) and
[updates](../../../../results/research/acg-audit/updates.csv) for the five TAS
starts in the fresh round (`mechanism`, seeds 7–11). Standard is `g1-pulse`.
Single is `g1-pulse-tube` and also changes matching. These data cannot estimate
the effect of relaxing penalties on the same row or performance on the 11
remaining tracks. Historical demonstrated gaps were 100–186 ms, versus 5–85 ms
in the [proposed comparison](protocol.md).

For a fraction 1/d I retained the lowest time with `d × ticks ≤ budget_ticks`,
including the start at zero. Gains beat the start strictly. W/T/L compares
Single with Standard across 25 pairs. Positive differences in ms favour Single.

| Budget | Standard gains | Single gains | Neither gains | W/T/L | Mean difference |
|---|---:|---:|---:|---:|---:|
| 1/8 | 0 | 0 | 25 | 0/25/0 | 0.00 |
| 1/6 | 9 | 18 | 5 | 16/5/4 | +11.20 |
| 1/5 | 9 | 18 | 5 | 16/5/4 | +11.20 |
| 1/4 | 9 | 18 | 5 | 16/5/4 | +11.20 |
| 1/3 | 11 | 23 | 2 | 17/2/6 | +13.40 |
| Full | 17 | 25 | 0 | 18/0/7 | +15.04 |

The first 37 updates occurred at 12.55–13.43% of nominal ticks. None followed
until 25.51%. The middle three cuts agree job by job. At one third, track means
were +2.0, +42.4, +13.0, −10.4 and +20.0 ms for Summer 5, Winter 3, Winter 5,
Desert 1 and Summer 7. **Prefer one third if retaining this worker schedule.**
It reaches a second cluster of improvements. Truncating logs cannot predict
shutdown behaviour or the floor under a different number of workers.

## Eleven tracks with five pairs each

Retain zero effects in the equal-weight mean. Under independent sign symmetry,
flip whole track means and count absolute means at least as large as observed.
With m nonzero tracks the smallest two-sided p is 2/2ᵐ for m ≥ 1. It is
0.000977 at 11, 0.03125 at six and 0.0625 at five. Six zero tracks therefore
preclude rejection at 5%. All zeros give p = 1. Use separate streams across
tracks and match seeds within each track.

Magnitude matters. Ten +1 ms effects and one −1 ms give p = .0117. Changing
only the loss to −2 ms gives .0557. For illustration, assign each track an
independent 80% chance of a positive effect. Enumerate 2,048 sign patterns
and sum probabilities for those with p ≤ .05. This gives 32% power with equal
magnitudes and 42% with magnitudes 1 through 11 ms. A separate Gaussian paired-t
approximation with 10 degrees of freedom needs a mean about 0.94 times the
SD of track means for 80% power. That SD includes seed noise. These scenarios
support reporting individual effects and leave-one-track-out estimates even
when the overall test is inconclusive.
