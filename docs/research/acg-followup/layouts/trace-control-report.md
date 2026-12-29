# Do two unused guide traces affect the search?

We repeated every eight-second starting-guide assignment on the nine additional tracks.
The [diagnostic plan](trace-control-plan.md) followed the original outcomes and the
[review](independent-review.md) that found different record hashes within repeated histories.
One process repeated the original preparation of three traces and stopped at the handoff.
A second built just the starting trace and repeated the search, including any early exit.
Both decoded the two saved solutions. Neither evaluated alternative guide recommendations.

## Handoffs

Of 432 assignments, 432 reproduced the original handoff including
its full hash with three traces. With one trace 432 reproduced all the
original handoff fields except for the comparison of the full hash. The full hash itself
agreed in 0. The original assignments used 404 distinct
histories by track, frame and inputs actually played.

Each repeated history has one row. Cases and Raw count original assignments and distinct
raw hashes. The remaining cells compare the numbers of distinct hashes with three traces
and with one trace, in that order. Fields covers the byte span from after the four-byte
header through the control flags. Tail is the remaining part of the 227-byte record.
Values hashes the numeric decoder output. The JSON includes group membership counts.

| Track | Tick | Cases | Raw | Header | Fields | Tail | Values |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D2 | 10000 | 4 | 4 | 1/1 | 1/1 | 4/1 | 1/1 |
| D4 | 10000 | 7 | 4 | 1/1 | 1/1 | 4/1 | 1/1 |
| S1 | 9000 | 2 | 2 | 1/1 | 1/1 | 2/1 | 1/1 |
| S2 | 10000 | 8 | 5 | 1/1 | 1/1 | 5/1 | 1/1 |
| S3 | 9000 | 4 | 4 | 1/1 | 1/1 | 4/1 | 1/1 |
| W2 | 9000 | 5 | 3 | 1/1 | 1/1 | 3/1 | 1/1 |
| W4 | 9000 | 5 | 5 | 1/1 | 1/1 | 5/1 | 1/1 |

The four-byte header matched the car identifier in 432 cases with
three traces and 432 with one. Comparing those setups within assignment,
the header matched in 0, the byte span in 432, the
trailing bytes in 139 and decoded values in 432.

## Search after playback

The original and one-trace searches made 3,624 and 3,624 decisions.
On 432 assignments all decision times, selected indices, steps and draws agreed.
Including skipped draws, termination, input identities on finishes and checkpoint checks,
432 assignments agreed. Empty paths count as paths for this comparison.

| Termination | Original | One trace |
| --- | ---: | ---: |
| finish | 185 | 185 |
| no_candidate | 201 | 201 |
| limit | 22 | 22 |
| deadline | 24 | 24 |

Of 185 finishes in common, 185 had the same applied inputs
and 185 agreed on checkpoint times and the strict audit.
The one-trace runs produced 0 late crossings.
The JSON lists all differences by job, including changes to the header or full hash.
The first local report confused the number of matching lists of deadline violations
with the number of late crossings. The corrected counts distinguish them. A separate
calculation also counts lateness directly from candidate and reference checkpoint times.

## Resource use and interpretation

The three-trace plays took 34,077,604 simulator steps, the one-trace plays and searches
1,629,950,134, and verification a further 17,402,921. The total was 1,681,430,659 of
3,296,343,088 reserved steps, plus 370 opaque verifier calls.
These are diagnostic costs only. There is no new performance sample. Matching output fields
or decisions cannot certify equal hidden memory or scores for candidates the planner rejected.
