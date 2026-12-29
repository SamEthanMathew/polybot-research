# The least work that permits both cars to finish

Supplementary analysis recorded while the new starting-lap generation was in progress, 28 December 2026 UTC. We already knew the two earlier panels, including their costs in aggregate and their eight-cell outcomes. No job in this analysis changes an acquisition, outcome or rule. This is an addition to the [sharing analysis](sharing-plan.md). All [fastest-lap study](../fast/protocol.md) comparisons and predictions remain as written. We have not used its outcomes to select this analysis.

## Question

A failed rollout can be cheap. When the aim is to finish on both openings, what does each sharing constraint allow within the same amount of work? Analyse the five and nine earlier panels separately, then the fastest starting laps as a separate third set. Use all qualified pairs under starting guidance. Restrict attention to the same planning stream, eight-second playback, four absolute windows per opening and fixed limits. Count a pair only if both openings can finish under that constraint and budget. Allow separate choices for each unrestricted block and separate replanning.

## Calculation

Charge one successful branch the steps recorded through its search, including references, replay, candidate rollouts and commitments, plus a uniform direct check of T + 3F steps at finish time F. A failed branch cannot supply a finish at any budget. For Free, First, Last and Both find the minimum combined charge of one successful branch per opening satisfying the agreement requirement. Record absence separately if no such assignment exists. Include exact ties. Check each minimum both by adding the least eligible costs within each common choice and by enumerating all 16 assignments. Require the same number of possible double finishes without a budget as in the original ceilings.

For each panel record every positive change in the numbers of feasible pairs at a common cap in simulator steps. Also express the cap as a multiple of each pair's own minimum under Free to compare work across tracks of unequal length. Calculate exact fractions, insert ties together and count equality as within budget. Omit pairs without two feasible finishes from ratio denominators and report their number separately. In both profiles, tabulate all changes, the range of Last minus First including zero before any successes, and every interval favouring First. Among pairs feasible under both single-block constraints count cheaper First, ties and cheaper Last. Record how often an opening pair can meet the constraint at no extra cost over Free. As secondary context also compare with a cap of the measured work of the two Own branches per pair, including its failed runs, charging direct checks only on success.

## Fixed choices within a pair

Check the two previously specified ending choices Fast and Probe. Each leaves both first blocks own. Count pairs on which the rule actually finishes both branches. Of those, how often would even the best choice requiring a common first block fail to finish both for the same measured work on that pair? Split cases where First is impossible at any budget from those where First requires strictly more. Include both probe plays again through their observed stopping ticks, reusing the starting trace as specified for the earlier panels, charging all additional traces in the fastest-lap study. Retain all attempts in the denominators.

## Scope

The budget is for the sum of the two selected assignments on a pair. There is no transfer of unused steps across pairs. This comparison gives hindsight the outcomes for free. It charges neither acquisition of the original solutions nor training or selection costs beyond the measured probes. Opaque verifier work, instrumentation and extra runtime audits are separate. A plan outside the menu, a change to the controller, a new stream or an earlier decision could give other results. These curves measure what was possible with the recorded runs. They cannot establish equal-budget performance of a deployed planner or savings over simply keeping two verified laps.
