# Ordinary scoring and the cost of stopping search

A secondary breakdown of the [checkpoint sensitivity](../transitions/report.md).
We chose to examine this breakdown after inspecting the earlier comparisons.
Align the two executions by scheduled decision time within each receiving
assignment. Both calls at a given tick need not visit identical states.
Each decision includes the evaluation of 129 candidates and, if one is
selected, playback of its commitment. An empty comparison still counts as
a decision. The final commitment may be partial.

| Play | s | Both | Off | On | Play Δ | Roll Δ | Act Δ | Later Δ | Share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Own | 3 | 7590 | 203 | 0 | 0 | 6241018 | 14000 | 90883233 | 93.56 |
| Borrowed | 3 | 6399 | 1406 | 0 | 0 | 11478236 | 65000 | 658671229 | 98.28 |
| Own | 8 | 6376 | 195 | 0 | 0 | 5424084 | 13000 | 87816440 | 94.17 |
| Borrowed | 8 | 1470 | 5173 | 0 | 6396 | 37402445 | 189000 | 2459855892 | 98.49 |

Both counts shared decision times. Off and On count decision times reached
only with cutoffs disabled and only with cutoffs enabled. The next four
entries are differences in simulated steps, disabled minus enabled.

* Play Δ is extra fixed playback. The reference costs cancel.
* Roll Δ is the net change in rollout work at shared times.
* Act Δ is the corresponding change in played commitments.
* Later Δ sums all work at decision times reached by only one policy, positive
  for Off, negative for On. Share is this last term as a percentage of all
  saved steps.

After eight borrowed seconds, 5,173 extra calls account
for 2,459,855,892 of 2,497,453,733 extra steps (98.49%).
The remaining difference includes any change in the candidates and state
as well as earlier termination of individual simulations. This accounting
cannot isolate a causal effect per simulated candidate.

In 7 of 976 assignments the two processes selected
different slot numbers when both made a choice at the same scheduled time.
An unfilled pool opposite a real choice is counted separately. Equal indices
alone do not establish equal simulated states or inputs. Editing uses the
unedited segment as a template, and early truncation can affect this template.
Step counts omit overhead and verification. No runtime speedup is inferred.

[One row per attempt](../../../../results/research/acg-followup/transitions/work-partition.csv)
and [summaries by track and stop type](../../../../results/research/acg-followup/transitions/work-partition.json)
retain full precision. Each row is required to balance before aggregation.
