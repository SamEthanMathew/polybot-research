# Independent check of the handoff guide selector

The [fixed selector](choice-plan.md) did **not improve completion** under the
primary eight-second borrowed assignment. It returned precisely the same 16
successful receivers, finish times and input digests as starting guidance.
The six assignments whose finish status changed across the three guides all
kept the starting guide under this rule.

## Reconstruction

I ran `python3 -B tools/acg_guide_audit.py` on the public records and checked
the [report](choice-report.md), per-condition policy counts and all 432
[recommendations](../../../../results/research/acg-followup/layouts/recommendations.csv).
The intent records a decision during generation, before qualification. The
prediction ledger is linked to the same generation and qualification records as
the completed recovery ledger. Every crossed branch reproduced the fixed inputs,
recorded frame, checkpoint, heading, position and car digests, and the same
choice and score components when search was reached.

For each guide I recalculated its matched checkpoint, temporal lag, distance,
positive speed deficit and absolute heading penalty using the reported match.
The selector adds the guide's total duration after the penalties. Ties favour
the starting lap, Standard, then Once. I compared the resulting branch with
the fastest stored lap, fixed guides and the playback donor, retaining the 11
pre-search exits. Each policy looks up one measured branch. The branch union
uses future outcomes.

| Assignment | Reached | Score picks Start / Standard / Once | Ties at minimum | Start | Fastest | Score | Any | Changed across guides |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Own 3 s | 108 | 97 / 3 / 8 | 61 | 100 | 100 | 100 | 107 | 12 |
| Own 8 s | 108 | 95 / 4 / 9 | 59 | 103 | 103 | 104 | 107 | 14 |
| Borrow 3 s | 108 | 99 / 3 / 6 | 61 | 61 | 61 | 60 | 70 | 20 |
| Borrow 8 s | 97 | 86 / 3 / 8 | 53 | 16 | 16 | 16 | 19 | 6 |

Every finish count has denominator 108. At eight borrowed seconds 89 receivers
failed with all guides, two finished with one, four with two and 13 with all
three. The selector differed from Fastest at ten reached handoffs. It switched
away from Start at eleven, but only two of those switches changed the logged
decision path. Both failed. The entire saving of 1,879,126 pass steps against
Start came from Desert 2 replicate 6, Standard receiving, where the selected
Once guide emptied the first pool instead of a later one. Score made at least
one new commitment in 44 cases versus 45 for Start. None beat T. Winter 2
accounted for ten of the 16 finishes.

On three-second borrowing the selector gained one finish over Start and lost
two. It gained one and lost none on own eight-second playback. The resulting
280 finishes across 432 assignments tie Start and Fastest, with different
individual outcomes. In 32 of 54 pairs the entire Standard solution duplicated
Start. This greatly limits the scope for changing the decision. The measured
ties provide little evidence about other state-based selectors.

## Costs and limitations

The eight-second borrowed selector used 215,795,872 pass steps and 1,617,521
direct replay steps. Start used 217,674,998 and the same replay charge. Across
all four conditions Score used 2,652,028,995 pass steps against 2,660,239,155
for Start. The 8,210,160 difference is smaller than the 19,974,672 steps for
the two extra traces that an implementation committed to Start could omit.
That omission is an accounting sensitivity only. No speedup was established.

The four phases of the crossed experiment, including the separate 33,008,620
prediction steps, used 9,717,841,283 steps before 98,538,709 additional direct
checks. Opaque verifier work is excluded. No policy pays to rediscover a
selected guide's already verified lap. The selector assumes all three laps
are available, uses the arbitrary first minimum and is evaluated on a
previously studied collection. The numerical audit cannot establish that the
logged nearest point really minimised distance, independently verify engine
state, or certify the external chronology of local records.

| Record | SHA-256 |
|---|---|
| Choice intent | `093d5bacb9c3c96befcc1589d37a4a5bf7a4e3f68cb829c6cfeef60b7cf4c883` |
| Prediction | `fa0ae3f44f7034b7990a8c9b9d56767224409d2fe90e9791b834ffc1711fdd93` |
| Recovery | `03d95a3cb0bdbbae178616dc76bbbdd57146d973f4a026c29c28195b6ad6d3cd` |
