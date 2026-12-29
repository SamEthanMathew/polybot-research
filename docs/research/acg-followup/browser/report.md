# Offline verification in a native Chrome worker

[Plan](protocol.md)

The local harness obtained 10,944 Boolean responses from 211 fresh Chrome
workers. Each entry has three requests. Accepted counts positive responses at the reported
tick. Earlier and Later count negative responses one millisecond before and after.
There were 0 discrepancies with this pattern.

| Batch | Entries | Accepted | Earlier | Later |
| --- | ---: | ---: | ---: | ---: |
| Source laps | 37 | 37 | 37 | 37 |
| Earlier outputs | 2,587 | 2,587 | 2,587 | 2,587 |
| Bridge controls | 3 | 3 | 3 | 3 |
| Short scoring | 12 | 12 | 12 | 12 |
| Fallback | 11 | 11 | 11 | 11 |
| Order | 209 | 209 | 209 | 209 |
| Other layouts | 597 | 597 | 597 | 597 |
| Retries | 84 | 84 | 84 | 84 |
| Extensions | 108 | 108 | 108 | 108 |
| All | 3,648 | 3,648 | 3,648 | 3,648 |

Earlier outputs group the 3,733 earlier records by track, tick and applied control digest.
The last six batches use the same within-batch encoding inventory as the separate GJS
checks. Across earlier outputs and the six batches the union comprises
3,557 distinct output identities. The 37 source entries and
three diagnostic controls are counted separately. Do not add the Chrome and GJS checks
as if they supplied more experimental successes.

The two original Summer 5 bridge trials failed through 300 ms after the target. We used
the 49,815-tick reference and 49,723-tick generated recording, plus the generated recording
with left and right both cleared at 122 ticks that originally pressed both. The reference
had no such ticks. This checks the interface used to verify recordings. It does not locate
the source of the old discrepancy or show that playback through the bridge works.

The controller code runs in Node. Chrome and Node both use V8. GJS supplies a second
engine. All checks use the same game logic. Only explicit verification requests are
counted. They are outside the step budgets of the search experiments.
