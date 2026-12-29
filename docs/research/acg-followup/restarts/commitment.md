# Did retries need an initial move?

This [post-hoc calculation](commitment-check.md) uses the same four streams and direct check charges as
the [original budget study](report.md). We saw the complete original study before choosing this rule.

| Track | Base | Drop | New | Base cost | Drop cost | New cost | Fin |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D1 | 159 | 45 | 45 | 446.19 | 382.13 | 382.13 | 7 |
| S5 | 214 | 94 | 94 | 558.68 | 541.97 | 541.97 | 4 |
| S7 | 37 | 25 | 26 | 516.55 | 513.88 | 517.02 | 17 |
| W3 | 123 | 0 | 0 | 70.29 | 17.73 | 17.73 | 0 |
| W5 | 39 | 9 | 9 | 53.23 | 46.21 | 46.21 | 1 |
| All | 572 | 173 | 174 | 1644.94 | 1501.91 | 1505.05 | 29 |

Base, Drop and New count retries after all first attempts. Costs are millions of simulator steps
including all first attempts. The same receivers finished on the same streams with the same times
under all three rules (Fin).

Deleting previously admitted retries after an initial empty decision removed
399 calls costing 143,029,345 steps.
Of those, 16,711,080 steps were on receivers initially blocked during
the proposal and 126,318,265 on those blocked in the forecast.
This calculation freezes other admissions. Recalculating admissions from the remaining
balance used 1,505,047,322 steps. It saved 139,891,699 steps
(8.50% of all original spending).

With reallocation, independent track-level rotations and reversals gave 29 to 30
finishes. Across the six common orders of fresh streams there were 27
to 29. These are alternative counts on the same data. The initial stop is
observable before retrying, but the decision to study this rule used the same outcomes.
See the [ledger](../../../../results/research/acg-followup/restarts/commitment.json) for changes
to the schedule and the accounting at each round. Within a track, gains in ms are ordered
relative to the starting lap, the receiver and the fastest of both solutions and the start.
