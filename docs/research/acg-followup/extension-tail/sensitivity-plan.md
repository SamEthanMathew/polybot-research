# How much could the continuation choice change the contrast?

This is an additional arithmetic check of the [originally specified paired outcomes](protocol.md). It was formulated during reconstruction, after seeing prior results and before running the extensions. It requires no extra simulation. It changes neither policy, the study population nor the reporting thresholds.

Let `O8`, `X8`, `O3` and `X3` denote finish counts for own and borrowed playback at 8 s and 3 s. The two duration-specific gaps have a common denominator of 244. The numerator of their difference, `D(8) − D(3)`, is

    N = O8 − X8 − O3 + X3.

Under the old allowance this is 220 − 23 − 211 + 137 = 123. Suppose an extension retains every earlier finish. To reach N ≤ 0, the sum of new X8 and O3 finishes must exceed or match 123 plus the sum of new O8 and X3 finishes. At most 33 O3 attempts can be rescued. Even under assumptions most favorable to removing the contrast, **at least 90 of the 221 X8 timeouts** must finish. This is a necessary count. It does not show that a different policy could or could not achieve it.

For each old timeout, allow a separate choice of either observed continuation after seeing both outcomes. At a fixed inclusive reporting threshold, `lo` for a cell is its old successes plus timeouts that both continuations finish by that threshold. Its `hi` adds all cases where either continuation finishes to the old successes. The exact minimum and maximum possible numerators under arbitrary case-by-case assignment are

    Nmin = lo(O8) − hi(X8) − hi(O3) + lo(X3)
    Nmax = hi(O8) − lo(X8) − lo(O3) + hi(X3).

These extremes follow from the independent choice allowed **for each case** in the calculation. There is no assumption of statistical independence. Equivalently, compute each timeout's two signed changes to N and sum its minimum and maximum separately. Report the full range at T + 300, 500, 1,000 and 2,000 ms and check that both common policies fall within it. Repeat descriptively by track and receiver type. Earlier thresholds relabel the same T + 2,000 trajectories.

This deliberately favorable or unfavorable selection uses hindsight. It supplies no executable routing policy, causal estimate, confidence interval, or guarantee for an unseen continuation, a controller knowing the extended deadline earlier, or another source panel. The counts are descriptive of a previously selected set of paired attempts.
