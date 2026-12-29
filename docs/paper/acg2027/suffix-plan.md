# Suffix replacement check

Written on 17 December 2026 after reproducing the archived finals and before running any splices. This is an additional exploratory diagnostic for Direction A. The archived optimisation experiments and their decisions stay fixed.

## Question and estimand

How often can a successful lap keep a time gain if, midway, it must rely on the original starting lap again? We expect that many prefixes will require a new continuation. For each prefix, replay that prefix from the start and replace its continuation. This changes the continuation on a fixed state. It cannot isolate which part of a search algorithm found that state, or estimate performance of an optimiser forced to use the replacement.

## Population

Take the entire replay-audit list of 300 outputs, including A0, all forward methods, unchanged results and repeats. The primary descriptive cohort comprises strictly improved outputs with at least one key bit different from the base before the cut. Report the whole population, all improvements, and this subset separately. Give per-start counts and a sensitivity with duplicates removed (same start, retained length and exact prefix bytes), showing A0 and forward methods separately. Do not interpret duplicate or related runs as independent trials. If no eligible examples exist, leave the ratio undefined.

## Interventions

1. Main cut after floor(T/2) ticks for the base time T. Keep the final lap's prefix. Switch to the starting lap's keys at that absolute tick. Also test position alignment against the starting lap using the forward planner's unedited continuation. Neither replacement performs further search.
2. Robustness cut at the intermediate checkpoint whose base crossing time is closest to half the base duration, breaking ties towards the earlier crossing. Retain the final lap through its own crossing. Start the base keys at the base crossing, granting one time correction. Repeat the position-aligned continuation starting from the same retained state. Record whether the prefix reached the checkpoint earlier than the base.
3. At both cuts replay the unmodified final as a positive control, and perform the same tests on each unmodified base. Require self-replay to agree exactly. The position-aligned policy may in principle pick a different key on tied positions. Show any such failures. Give all continuations the same limit of 2 s past the base finish, abandoning after an outstanding base checkpoint becomes more than 2 s late. Hold the last input beyond the end of a recording.

## Outcomes

Count finishes, ties with the base, faster finishes and slower finishes separately for each policy. Nonfinishes remain in the gain-rate denominator. Compare the two replacement policies on the same prefix, including discordant outcomes. Count the subset preserving at least the original improvement. Require every reported finish to pass the game's offline verification at its measured tick. Keep only counts, timings, hashes and study identifiers in the analytic outputs. Do not use p-values for this selected population or adjust the old study decisions.
