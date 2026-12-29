# Independent numerical review of shared controls under three guides

**Finding.** On nine PolyTrack layouts, the best assignments sharing the last four seconds yielded 22, 23 and 17 more finishes out of 108 than those sharing the first four seconds under starting, Standard and Once guidance, respectively. The advantage fell to **three finishes out of 44** under Once on pairs with three different guides. One pair reversed direction. The evidence supports keeping the early choice specific to each branch when imposing agreement on one block in this search.

## Which trials enter

Eight paired attempts per layout gave 72 pairs. Both searches finished in 54, only Standard in eight, only Once in four and neither in six. All 54 joint finishes qualified. Both laps had distinct openings, timely checkpoints and more than eight seconds remaining after the disputed second ended at tick b. Selection imposed no proximity threshold. The cut fell at one, two, three or four seconds in 26, 24, three and one pairs respectively. The 108 receivers include 19 distinct Standard openings and 54 Once openings by track, cut and input digest.

The eight-second grid contains 648 intact trials, 216 mixed trials under starting guidance and 432 additional mixed trials. That gives 54 pairs × two receivers × four windows × three guides. The 648 three-second trials are excluded. The guide changes alignment, proposals and scoring together. Each pair keeps its recovery stream, scheduled handoff at b + 8 s, starting-lap checkpoint limits and finish cap of the starting time plus 300 ms. Playback exits count as failures.

In 32 pairs the Standard and starting laps matched in time and full input digest. All 128 intact and 128 mixed comparisons there matched on paths, work and outcomes. The remaining 22 pairs span seven layouts. They form a subset of the original 54.

## What each sharing constraint costs

I identified the absolute donors A (Standard) and B (Once) from the window and block digests. For each pair I enumerated all 16 assignments of AA, AB, BA or BB to two openings. Free maximises finishes over all 16. First and Last each retain eight assignments agreeing on the named block. Both retains four agreeing on the whole window. Replanning is separate. Projecting successful windows onto the required blocks and testing for intersection gave the same maxima. A conflict costs one finish relative to Free.

Counts are finishes out of N receivers. Conflicts count pairs in Both / First / Last order. The adjacent column counts pairs according to which ceiling is higher. The gap is Last minus First in percentage points. Any allows a separate successful guide for every receiver and window with hindsight.

| Pairs | Guide | N | Free | Both | First | Last | Conflicts | Last wins / ties / First wins | Gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | ---: |
| 54 | Starting | 108 | 106 | 69 | 69 | 91 | 37/37/15 | 22/32/0 | 20.37 |
| 54 | Standard | 108 | 105 | 66 | 66 | 89 | 39/39/16 | 23/31/0 | 21.30 |
| 54 | Once | 108 | 102 | 67 | 69 | 86 | 35/33/16 | 18/35/1 | 15.74 |
| 54 | Any | 108 | 107 | 70 | 70 | 92 | 37/37/15 | 22/32/0 | 20.37 |
| 22 | Starting | 44 | 43 | 29 | 29 | 36 | 14/14/7 | 7/15/0 | 15.91 |
| 22 | Standard | 44 | 42 | 26 | 26 | 34 | 16/16/8 | 8/14/0 | 18.18 |
| 22 | Once | 44 | 39 | 27 | 28 | 31 | 12/11/8 | 4/17/1 | 6.82 |
| 22 | Any | 44 | 43 | 29 | 29 | 36 | 14/14/7 | 7/15/0 | 15.91 |

Across the three fixed guides, 18 pairs always favoured Last, 30 always tied and six varied. Four of the 22 distinct-guide pairs always favoured Last. Equal weighting of the 19 Standard openings gave gaps of 15.57, 17.98 and 8.39 points in guide order.

Starting with Both, allowing only the first block to differ restored the missing finish in 22/37, 23/39 and 19/35 conflicting pairs. Allowing only the ending to differ did so in 0/37, 0/39 and 2/35. Two examples selected after inspection explain the Once counts.

- On Desert 5, replicate 1, under Once, A finished only with AA and B only with AB. This favours First. Under Standard only Last served both. Under starting guidance AB worked on both.
- On Summer 3, replicate 3, under Once, A finished only with AA and B with AB, BA or BB. Either restriction alone allowed two finishes. Requiring both lost one. This pair contributes to both restoration counts.

## Choosing an ending before replanning

Keep each first block own. Fast shares the faster saved lap’s ending. Probe gives the lower-scoring of the two potential borrowers the other lap’s ending. I recomputed the unrounded starting-lap score at handoff as lag in ms plus 100 times distance in metres, 20 times positive speed deficit in m/s and five times absolute heading difference in degrees. The 54 recomputed choices matched the recorded choices, with 35 changes of donor versus Fast and no score ties. I held these decisions fixed across guides. Coin is the expected finish count for one fair choice per pair. Own keeps both blocks own and then replans.

| Pairs | Guide | Own | Fast | Probe | Coin | Probe wins / ties / losses vs Fast | Probe gains / losses vs Own | Extra steps vs Fast |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- | ---: |
| 54 | Starting | 103 | 76 | 83 | 77.5 | 10/42/2 | 2/22 | 7.35% |
| 54 | Standard | 103 | 76 | 83 | 78.5 | 9/43/2 | 0/20 | 8.02% |
| 54 | Once | 99 | 69 | 78 | 74 | 9/45/0 | 1/22 | 8.03% |
| 22 | Starting | 40 | 28 | 31 | 28 | 5/16/1 | 2/11 | 11.77% |
| 22 | Standard | 40 | 28 | 31 | 29 | 4/17/1 | 0/9 | 13.23% |
| 22 | Once | 36 | 21 | 26 | 24.5 | 5/17/0 | 1/11 | 15.53% |

Charges include both selected searches, direct checks and both Probe drives from zero, reusing the starting trace. Search work varies. Probe exceeded Fast in aggregate under every fixed guide but finished less often than Own. With distinct guides under Once, Probe and Coin both fell below First (28). Even across all 54 pairs, weighting Standard openings equally put Coin **5.17 points below First** under Once. The ceiling comparison is stronger evidence than a claim for arbitrary endings. An offline editor can retain either verified solution.

## Checks and limits

Of 216 mixed assignments, 21 changed outcome across guides, 15 borrowing late and six borrowing early. Compared with starting guidance, Standard gained five and lost three. Once gained seven and lost ten. All 432 new attempts played 4,000 borrowed ticks. There were 131 finishes, 26 playback exits, 237 attempts ending at an empty candidate pool and 38 timeouts. The finishes had no strict checkpoint violations. Recorded work was 1,505,533,066 simulation steps plus 12,597,998 explicit replay steps, excluding opaque verifier work.

Within each assignment the recorded handoff matched across guides. Across replicates, seven of 404 groups defined by track, frame and applied input digest varied in car-state digest despite matching exposed pose and checkpoint. These checks cannot establish full state identity.

I checked the reduced ledgers against their receipts, then compared the reconstruction with `acg_mixed_guides_audit.py`, the nine-track branch of `acg_ending_audit.py`, `mixed-guides-summary.json`, `ending-choices.json` and `ending-summary.json`. Pair, track, subset and overall comparisons agreed. This is a numerical check of recorded trials. No game simulation was repeated.

The mixed-guide plan followed inspection of the starting-guide mixed results. Its local seal preceded completion of intact recovery. The ending rule was formulated while the additional mixed trials were under way. These are exploratory comparisons on selected, previously studied layouts. Local receipts establish file consistency without independently certifying the timeline. Shared streams and repeated openings preclude treating guide rows as independent replications. The ceilings apply only to the four scheduled windows and observed searches. They establish neither a computation saving nor a general law about when racing controls transfer.
