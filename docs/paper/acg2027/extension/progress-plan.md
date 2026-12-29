# Does a lead survive the next checkpoint?

**Exploratory diagnostic fixed at 22:45 UTC, 17 December 2026.** The earlier [matched-row test](../match-plan.md) established the finish outcomes. We now locate where leads disappear. This is a descriptive follow-up on the same states with known endpoints. It does not use outcomes of the eleven-track, late-cut or timing-intervention experiments. Those analyses and search budgets stay separate.

## Frozen inputs and controls

Take all 161 distinct leading forward-search prefixes in [the checkpoint records](../../../../results/research/acg-audit/match_cases.csv), each defined by starting lap, crossing tick and input prefix. These correspond to 176 outputs. For the successful continuation use the run already selected in [matches.json](../../../../results/research/acg-audit/matches.json), which is the first in lexicographic run-ID order for each prefix. There are 15 pairs of repeated prefixes. Treat the six unmodified starting laps separately as controls. Retain the Summer 5 TAS Single seed 11 example already used in the introduction.

Starting at tick zero, play the prefix to its own crossing, then take each of three continuations in turn. Play the successful output's own keys, the starting lap's keys once from Single's matched row, or repeated position alignment against the starting lap. The latter uses the original ±4 s initial window and ±60 ms subsequent window. Stop at the finish or the starting time plus two seconds. Do not enforce intermediate deadlines. Require agreement with the stored crossing, match, all known end times or failures, prefix bytes and control outcomes. Require the engine and input hashes. Verify every finish with the game offline. Report extra steps outside the search budgets.

## Outcomes

For each continuation, count how many of the same 161 outputs reach the very next mandatory checkpoint ahead of the starting lap, tied or behind, or fail to reach it before the final stop. Give the breakdown by start, keep all failed attempts and retain exact ties in the data. Use the original crossing as the comparison point. Report corresponding finish outcomes. The next checkpoint and its distance from the cut differ between starts.

At the cut, one second later and three seconds later, query Single on each branch without changing the inputs. Count eligible states (within 2 m and 30° of a starting row) and those with an eligible row and a projected finish strictly faster than the starting time. Use Single's elapsed time plus matched time to go and one-sided speed penalty. A miss remains in the denominator and contributes to neither count. Report how often applied suffix inputs so far still agree with the successful continuation. The one- and three-second offsets refer to the lengths of a segment and the extra lookahead. These snapshots start at a checkpoint rather than a planner decision. They do not replicate the planner's candidate comparison. A lost match can return.

The successful continuation is an outcome-selected positive control. Do not infer calibration, general survival, significance or the quality of an online decision from these snapshots. Do not tune a score or compare new searches. Release only derived times, match statistics, counts and integrity identifiers, with no positions, controls, player data or assets.
