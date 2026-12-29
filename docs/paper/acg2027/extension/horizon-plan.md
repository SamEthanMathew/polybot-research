# How late in a lap can a recorded continuation still save time?

**Exploratory design, 17 December 2026, 22:12 UTC.** The [checkpoint experiment](../match-plan.md) found no finishes at the matched rows of 161 distinct leading prefixes. A fixed checkpoint leaves different amounts of driving on different tracks. A reader needs to know what happens closer to the finish. The original outcomes, the checkpoint results and the five-track first-pass study are known. This diagnostic uses the original searches only. It makes no change to the ongoing eleven-track comparison, whose outcomes have not been inspected.

## A common clock

Take every improved forward output in the [unpruned study](../../../../results/research/acg-audit/suffix_unpruned.json) once, including those with a late first change or no lead. There are 183 out of 270 search jobs. Show the 13 improved A0 outputs separately, and use the six intact starts as controls. No screening on distinctness, position, match quality, score, finishing or time gain at the new cuts.

If the starting time is T, keep the output's first T − h milliseconds of inputs for h in **0.5, 1, 2, 3, 4, 5, 6, 8, 10, 12, 14 and 16 seconds**. This grid covers the original segment, lookahead and a longer range up to nearly the shortest start (18.306 s). All observed gains are at most 138 ms, so every output reaches each cut before finishing. This is time remaining on the starting clock. The improved lap could be ahead or behind at the cut. This sampling holds the panel fixed and avoids a cut set retrospectively by the improved finish or an inferred race lead.

## Three continuations

Run from tick zero without restoring a saved state. Check that the original inputs reproduce each recorded finish and that each intervention consumes precisely its own prefix. Keep the two-second final allowance, no intermediate deadlines, and hold the last key state beyond the recording. Always use the starting lap as reference.

1. **Matched row.** At the cut, query Single with the original 2 m and 30° gate, using the nearest qualifying position and breaking ties by less time to go. Play the subsequent inputs from this row unchanged. If no row matches, count a miss and no usable gain. Report misses separately. Also record the implied score, including the one-sided speed penalty, for matches.
2. **Original clock.** Play the starting lap's remaining inputs from the same elapsed time without adjustment.
3. **Repeated alignment.** Use the existing position-aligned replay, looking up the nearest position at each tick, initially within ±4 s and then within ±60 ms of the next expected row.

Check every finish using the game's offline verifier. Compare the applied suffix with the successful output's own suffix up to the earlier end. If there is no change at all, the time must also be unchanged. Log simulation work outside search budgets, separately from the game verifier. Do not retain keys, coordinates or identities in the numerical export. The private original reports, plans, source files and engine inputs must agree with their recorded hashes.

## Reporting

At each cut the main number is the share of the **same 183 outputs** whose matched continuation beats the starting time. Include misses in the denominator. Report the two other curves, all finishes, exact ties with the start, strict gains, gains at least as large as the original and the number of retained gains with genuinely different suffix inputs. Keep an explicit count of any gains larger than the original. These are post-search interventions. Never replace the search results or count a derived lap in a budgeted comparison.

Show per-start counts, prefix multiplicities and a sensitivity view giving each distinct prefix equal weight (starting lap, cut and exact input bytes). Report coverage and the fraction of optimistic matches yielding gains. Check the six controls at every cut. Verify numerical consistency with the old studies for shared prefixes. Do not treat observations across cuts, jobs, tracks or methods as independent or use additional hypothesis tests. The curves describe these selected outputs. They establish neither an optimal switching time nor a safe online rule.
