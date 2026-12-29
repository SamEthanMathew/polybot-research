# Playback of successful outputs in the original worker

All 1,021 requests at the recorded time were accepted. All 2,042
requests one millisecond earlier or later were rejected. The verifier ran offline in GJS with the
original game logic.

| Batch | Finishes | Distinct | Earlier | Targets | Offsets |
| --- | ---: | ---: | ---: | ---: | ---: |
| Short scoring | 36 | 12 | 1 | 12 | 24 |
| Fallback | 13 | 11 | 11 | 11 | 22 |
| Order | 209 | 209 | 10 | 209 | 418 |
| Other layouts | 1,062 | 597 | 6 | 597 | 1,194 |
| Retries | 84 | 84 | 23 | 84 | 168 |
| Extensions | 168 | 108 | 0 | 108 | 216 |
| Combined | 1,572 | 1,012 | 42 | 1,021 | 2,042 |

Finishes count successful outputs of the new executions, including reproducibility controls. Fallback
excludes carried results. The layout row includes pair generation, whole continuations and recovery.
Extensions include both policies following the original limit. They exclude the earlier reconstructions.
No extra outcomes are added to any experimental comparison.

Distinct counts identify a track, tick and digest of the controls through the finish. Earlier counts the
intersection with the 2,587 identities checked at the recorded time in the historical studies, excluding
the 37 source recordings. The combined row takes the union for both of these columns. The sum of the
distinct counts across batches is 1,021. The union adds 970 identities,
giving 3,557 across the historical and new output checks.

Targets and offsets count requests. Within each batch every distinct encoding of each identity was
checked, subject to the restricted input comparison. The same encoding can be tested again in a different
batch. Summed request counts do not imply different solutions. The public check recomputes identities,
coverage and Boolean responses from reduced records. It cannot repeat the comparison with the original
recordings.

Successful playback checks a claimed time. The same game code is used in both runtimes. The check gives
no evidence about whether any rejected proposal could succeed.
