# Independent review of the handoff screens

I reviewed the [screen plan](screen-plan.md), flag generation, integration and
historical evidence before additional-panel qualification on 28 December 2026.
After all intact recoveries closed I rederived the saved flags from predictions,
checked links to the recovery ledger and verified both panels' counts and costs.
The [additional report](screen.md) agrees with the public checker.

## Original panel

I independently recomputed the Standard score from the recorded components in `release.json`. For each reached handoff I counted other scores strictly above it and equal scores with higher priority. Rank rejects a handoff if this count is below the number rejected by Lag on that layout, duration and assignment type. Both receivers enter one ranking. Equality with 300 ms passes either absolute screen. An exit during playback has no score or search to skip.

| Original assignment | Rule | Reached | Declined | Finishes lost | Improvements on T lost | Decision steps saved |
|---|---|---:|---:|---:|---:|---:|
| Borrowed 3 s | Lag | 244 | 3 | 0 | 0 | 8,164,123 |
| Borrowed 3 s | Score | 244 | 21 | 0 | 0 | 93,076,023 |
| Borrowed 3 s | Rank | 244 | 3 | 0 | 0 | 8,164,123 |
| Borrowed 8 s | Lag | 238 | 158 | 0 | 0 | 110,747,358 |
| Borrowed 8 s | Score | 238 | 192 | 5 | 0 | 271,652,349 |
| Borrowed 8 s | Rank | 238 | 158 | 0 | 0 | 103,852,373 |

No own assignment was declined. Across 976 assignments on the original 244 receivers, 970 reached search. Lag, Score and Rank would save 118,911,481, 364,728,372 and 112,016,496 steps respectively. These percentages of the guarded meter are 1.13%, 3.45% and 1.06%. Only decision work is avoidable. All three retain costs through playback.

After eight borrowed seconds Lag and Rank rejected 152 of the same cases and six others each. Four substitutions each way were on Desert 1 and two each way on Summer 5. Desert 1 accounted for the entire 6,894,985-step difference. No score tie straddled a rank boundary. The 80 assignments outside both rejection sets include six pre-handoff exits. Score necessarily includes all Lag rejections. Five of its 34 additional denials lost verified finishes, all 124–264 ms slower than T.

The two zero-loss results describe a selected panel with only 23 finishes in this condition. On Winter 3 there was no finish to lose. Equal rejection counts leave room for different search costs, and Rank requires other handoffs from the same batch. An alternative-guide success after a rejected starting-guide failure is evidence that the outcome depends on the planner. The best result across guides uses future outcomes.

## Nine additional layouts

All 108 receivers after eight borrowed seconds count. Eleven ended in playback
and could save no search work. Of 97 reached handoffs, Lag rejected 57 and
Score rejected 75. All 16 starting-guide finishes were preserved on this panel.
The two alternative fixed guides and [recorded selector](choice-independent-review.md)
likewise produced no finish on these 75. No skipped history matched a complete
verified prefix through handoff.

| Screen | Skipped | First empty | Later empty | Final limit | Lost finishes | Steps avoided | Fraction of full pass cost |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lag | 57 | 44 | 13 | 0 | 0 | 34,250,479 | 15.73% |
| Score | 75 | 52 | 22 | 1 | 0 | 62,862,826 | 28.88% |
| Rank | 57 | 44 | 13 | 0 | 0 | 34,250,479 | 15.73% |

Rank and Lag happened to reject exactly the same receivers here. The 18
additional Score rejections account for 28,612,347 steps. Using Lag, 13
skipped searches actually made a commitment and 44 emptied their first
pool. The 13 later failures account for 26,484,163 of the saved steps.
Four rejected handoffs matched at the alignment boundary and one differed
in checkpoint progress. No comparison equalled the 300 ms threshold and
no score tie crossed a rank boundary.

The denominator of 217,674,998 includes all three traces, actual prefixes and
playback. Excluding the two additional traces would raise the Lag percentage
to 16.10%. This is arithmetic on measured costs. No faster implementation
was tested. The screen would save much less across all four conditions.
Neither own condition lost a search and all three rules skipped only one
three-second borrowed assignment, an empty initial pool on Summer 1.
Across 432 assignments Lag and Rank each saved 34,521,508 steps (1.30%),
and Score saved 63,133,855 (2.37%).

Five layouts supplied no starting-guide finishes after eight borrowed seconds.
They contributed 15,250,062 of the 34,250,479 steps saved by Lag. Winter 2
supplied ten of the 16 observed successes. A zero-loss result here is weak
evidence for safety elsewhere. Score already lost five verified finishes on the
original panel. Neither estimated lag nor penalised score bounds how much time
a different continuation could recover.

## Checks and limits

[The independent verifier](../../../../tools/acg_screen_audit.py) uses only the standard library and public files. Run `python3 tools/acg_screen_audit.py --original` for the original panel and omit the flag for both. It checks the raw screening measurements, assignment coverage, case CSV and all aggregate results by layout and receiving direction. It computes the cost after screening from admitted passes plus the reference and playback charges of skipped passes. For the additional panel it reconstructs all flags from predictions before opening recovery outcomes, checks the recovery digest links and compares guide-dependent outcomes, checkpoint progress and prior input overlap.

The four unit tests passed. A separate in-memory fixture covered threshold equality, a boundary tie, a pre-handoff deadline, a playback finish and empty strata. Ten corrupted variants were rejected. These checks used no game calls. They cannot authenticate private controls, verify nearest-position matches, establish an external timestamp or show how the saved budget would be spent.

The first six digests identify the design-stage review. The two subsequent ledgers identify the completed additional check.

| Input | Digest |
|---|---|
| Screen plan | `a2cb47fe1a2e4cac0b796691bb8a3fa06c749e9353ad50d25e474fb358b90c7e` |
| Screen intent | `c069cf3ccb89d1ceeb620840665631355e6d17605b263141c4be86e28a2aa148` |
| Flag code | `690de4c37132f5cdc294ebb69bf177d9d97893923a8682f528f50ac64855b67f` |
| Recovery driver | `74c22785733344a005159f771236043dd8aee4126f2d29c960d0bfd854d9ce0f` |
| Reporting code | `4333c13dfdee66e636c7e6f4dfcf044bb99f7eff489c5fcc17247d43974d212d` |
| Original releases | `55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e` |
| Saved flags | `d5596ca9ebe635823a7dffdd8f5b1676035e1329264f8cc2536bfc9260f2d602` |
| Recovery | `03d95a3cb0bdbbae178616dc76bbbdd57146d973f4a026c29c28195b6ad6d3cd` |
