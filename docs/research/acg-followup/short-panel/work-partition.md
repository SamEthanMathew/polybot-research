# One-second scoring and the cost of stopping search

A secondary breakdown of the [checkpoint sensitivity](../transitions/report.md).
We chose to examine this breakdown after inspecting the earlier comparisons.
Align the two executions by scheduled decision time within each receiving
assignment. Both calls at a given tick need not visit identical states.
Each decision includes the evaluation of 129 candidates and, if one is
selected, playback of its commitment. An empty comparison still counts as
a decision. The final commitment may be partial.

| Play | s | Both | Off | On | Play Δ | Roll Δ | Act Δ | Later Δ | Share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Own | 8 | 3299 | 3347 | 0 | 0 | 14325966 | 183000 | 419151720 | 96.65 |
| Borrowed | 8 | 1307 | 5339 | 0 | 6396 | 11218743 | 230000 | 674772280 | 98.33 |

Both counts shared decision times. Off and On count decision times reached
only with cutoffs disabled and only with cutoffs enabled. The next four
entries are differences in simulated steps, disabled minus enabled.

* Play Δ is extra fixed playback. The reference costs cancel.
* Roll Δ is the net change in rollout work at shared times.
* Act Δ is the corresponding change in played commitments.
* Later Δ sums all work at decision times reached by only one policy, positive
  for Off, negative for On. Share is this last term as a percentage of all
  saved steps.

After eight borrowed seconds, 5,339 extra calls account
for 674,772,280 of 686,227,419 extra steps (98.33%).
The remaining difference includes any change in the candidates and state
as well as earlier termination of individual simulations. This accounting
cannot isolate a causal effect per simulated candidate.

In 0 of 488 assignments the two processes selected
different slot numbers when both made a choice at the same scheduled time.
An unfilled pool opposite a real choice is counted separately. Equal indices
alone do not establish equal simulated states or inputs. Editing uses the
unedited segment as a template, and early truncation can affect this template.
Step counts omit overhead and verification. No runtime speedup is inferred.

[One row per attempt](../../../../results/research/acg-followup/short-panel/work-partition.csv)
and [summaries by track and stop type](../../../../results/research/acg-followup/short-panel/work-partition.json)
retain full precision. Each row is required to balance before aggregation.
