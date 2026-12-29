# Repeated handoffs on the faster starting laps

This is a post-hoc integrity check, 29 December 2026 UTC. The 552 assignments had finished before this check was designed. Their [play ledger](../../../../results/research/acg-followup/fast/play/results.json) has SHA-256 `32d911671a49a8376ae71cd186b454044aca5b6d082f2eb1944f5e5e0554ca22`. The acquisition checks passed. A separate auditor then rejected the first repeated playback on Desert 1 because it assumed equality of full record hashes across replicates. Those replicates can build different traces before using identical controls. No simulation result, target, diagnostic selection or decision in the original protocol is to be replaced.

## Known results and selection

Group the 552 original play assignments by track, actual playback end frame and applied-input digest through that frame. Of 509 distinct histories, 13 recur across 56 assignments. All are Standard openings playing both blocks own. All 56 previously finished, and the 13 groups each agree on all exposed handoff fields other than the raw record hash. Ten groups vary on the latter. Include all 56 cases, including the three constant groups.

## Check before interpreting the difference

In the original order run one fresh offline Node process per assignment. Load the same starting lap and both generation recordings and build all three traces in the original order. Use the existing mixing function with the Standard opening and OO, and play through the same scheduled endpoint with the starting deadlines. Compare each record to that exact play job, including the full hash. Count and retain any differences. Use the same decoder and region measurement as the separate [trace diagnostic](../layouts/trace-control-plan.md).

Then, without replanning, apply the next 1,000 ticks of the **starting** recording at their original times. Stop at a finish if earlier. Apply no further checkpoint cutoff. Compare the applied-input hashes, number of ticks, finish flags and a digest of all consecutive field-span digests within each repeated group. These 1,000-tick observations are a reproducibility check, with no new solution or performance claim. They do not use the original searches' random streams or scores. No equality of hidden memory is assumed. We have not inspected the in-progress trace diagnostic.

Preserve the three trace lengths, handoff data, region digests and lengths, continuation digests and work. Within each group count distinct record, header, field, unused-by-decoder tail, numeric row and continuation hashes. If field spans or continuation traces differ, report the affected histories. Do not infer the purpose of any unread bytes. Require original and probe handoffs to stay fully matched under the assignment-level checks in the play protocol.

Only cached, offline simulation, no service calls or uploads. No publication of game assets, inputs, recording data or raw state bytes. Seal the jobs, inputs and scripts and use at most two low-priority workers with five minutes per replay. The total reserve from actual reference lengths, each scheduled handoff and 1,000 further steps is 4,685,533, at most 159,136 in any one process. Preserve original entries and stop on technical error.
