# Does preparing two unused guide traces change the result?

Post-hoc reproducibility diagnostic, 28 December 2026 UTC. The outcomes to reproduce are already known. The separate study on faster starting laps is still generating solutions. No output from it enters this diagnostic.

## Why check

The [review](independent-review.md) found seven groups of repeated Standard histories in the additional layouts. Within each group the track, applied inputs and playback endpoint agree, as do all reported handoff fields except the 227-byte record digest. All 35 of those searches finished. They used different recovery streams across replicates. An equality test on just those 35 would give no information about failures. The first five layouts used only a starting trace, while the nine additional layouts prepared two more traces to compare guides.

## Fixed comparison

Use **all** 432 starting-guide eight-second assignments of the 54 eligible pairs on the nine additional layouts. The original ledgers give 185 finishes, 201 empty candidate sets, 22 time limits and 24 playback exits. New replays do not add pairs, attempts or evidence about new tracks. For each original case retain the two generation records, opening, choice of supplier for each block, cut, starting recording, starting-reference deadlines, pulse generator and recovery stream. Use the existing decision schedule including skipped draws. Never pass the previous trajectory or outcome to a simulation.

1. In a fresh local Node process prepare the three references as before (starting, Standard, Once), play the assigned inputs to the handoff or earlier exit and stop. Compare with the original handoff, including the full record hash.
2. In a separate fresh process decode both saved laps but build **only the starting reference**. Reapply the assignment and repeat the entire search or early exit. Both replay workers omit the unused guide recommendation. Use the exact underlying search routine, 128 proposals plus the reference, the same absolute draw schedule, checkpoint rule, and T + 300 ms limit. Compare initial draw count and every absolute decision time, selected index, step count and draw count, as well as the terminal reason and frame. Compare the full applied-input digest on every finish. Recheck each finish in process and in a separate fresh process including checkpoint times. Compare to the original verification. Include every discrepancy. A difference is a result and must not trigger a new seed or exclusion.
3. In both replays partition the raw handoff record into the four-byte header, bytes spanned by the existing field decoder, and bytes after its last control flag. Retain hashes of each region, the full record, the decoded numeric row, and the lengths, without exporting any bytes. Check the field span against the earlier implementation. Test whether the header represents the allocated car identifier. Report the evidence even if this interpretation fails. Group by track, playback endpoint and digest of inputs actually applied. For each repeated group count distinct digests by region and compare single versus three traces across all cases.

Report agreement counts and steps, separating verification. Equality of exposed fields is not an identity test on the solver's hidden memory. Agreement on selected candidates does not imply equality of all candidate scores. This comparison tests the concrete change in reference preparation and associated bookkeeping on these fixed jobs. It does not isolate effects of byte regions by editing simulator memory.

## Execution

Use only the local offline worker and recorded inputs. No network, live bridge, public leaderboard, game assets or raw controls in the numerical package. Seal programs, protocol, dependency identities and ordered jobs before any of these replays. Use two low-priority workers (+8) while eight generation or search workers are active, at most four if capacity later permits. Allow 90 minutes for any one search process and five minutes per direct check. Stop new dispatch on technical error and retain original jobs without replacement.

For L = T + 300 and s = cut + 8,000 reserve 9L + 2s + 517,000 times the ceiling of (L − s) / 1,000 simulator steps per paired diagnostic. This covers four reference traces, two playbacks, the search and T + 3F direct verification steps on a success at F. The ninth L is slack. Opaque verifier calls are counted separately. The 432 reserves sum to 3,296,343,088 steps, with maximum 13,801,385 under a 20,000,000 cap. Do not add these costs to a policy that would not run the diagnostic.
