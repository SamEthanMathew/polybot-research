# Repeated handoffs on the faster starting laps

This [post-hoc check](record-plan.md) followed an [audit failure](independent-review.md).
We grouped 552 assignments by track, endpoint tick and the digest of the actual inputs.
Of 509 histories, 13 occurred more than once. Each repeated case
used both blocks from the Standard lap on its own opening. A fresh process built the same
three reference traces and played each case up to the same handoff.

Full original handoffs matched in 56 of 56 checks.
The header matched the allocated car identifier
in 56 checks. Execution used 4,685,533 of 4,685,533
reserved steps, including 56,000 follow-up steps and 0
finishes during that interval.

Each row is one repeated history. After Cases, cells count distinct digests. Head is the
four-byte header, Fields the span read by the decoder, Tail the rest of the 227-byte record
and Values the numerical row. Next covers all field spans over up to 1,000 further starting
inputs applied in order, stopping on a finish. We did no new planning.

| Track | Tick | Cases | Raw | Head | Fields | Tail | Values | Next |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D1 | 9000 | 6 | 6 | 1 | 1 | 6 | 1 | 1 |
| D2 | 10000 | 4 | 4 | 1 | 1 | 4 | 1 | 1 |
| D4 | 10000 | 7 | 5 | 1 | 1 | 5 | 1 | 1 |
| S1 | 9000 | 3 | 3 | 1 | 1 | 3 | 1 | 1 |
| S2 | 10000 | 8 | 6 | 1 | 1 | 6 | 1 | 1 |
| S3 | 9000 | 5 | 5 | 1 | 1 | 5 | 1 | 1 |
| S5 | 9000 | 6 | 6 | 1 | 1 | 6 | 1 | 1 |
| W2 | 9000 | 5 | 5 | 1 | 1 | 5 | 1 | 1 |
| W4 | 9000 | 2 | 1 | 1 | 1 | 1 | 1 | 1 |
| W4 | 13000 | 2 | 1 | 1 | 1 | 1 | 1 | 1 |
| W4 | 11000 | 2 | 1 | 1 | 1 | 1 | 1 | 1 |
| W5 | 9000 | 2 | 2 | 1 | 1 | 2 | 1 | 1 |
| W5 | 13000 | 4 | 4 | 1 | 1 | 4 | 1 | 1 |

Of 118 within-history comparisons, 110 differed on the full hash,
0 on the header, 0 on the field span, 110 on the remaining bytes
and 0 on numerical values. The next inputs, step count, finish flag or field sequence
differed in 0 comparisons. These comparisons reuse the same assignments.
The record split describes where differences occur. It cannot establish the meaning of
unread bytes or agreement under other future controls. A separate diagnostic on the
[nine earlier layouts](../layouts/trace-control-plan.md) varies trace preparation directly.
