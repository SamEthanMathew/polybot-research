# Full historical searches for the 98 prior final-limit cases

This is a separate post-hoc **engineering check** planned on 28 December 2026 after observing the extension results. It was motivated by the concentration of late successes in cases that had previously reached their final limit despite the original checkpoint cutoffs. The earlier [five prespecified checks](validation-protocol.md) concern a different set. All five were Once receivers with 8 s borrowed playback and an empty first pool under the original cutoffs. They stay in their original ledger. This check adds no policies or late outcomes.

## Fixed scope

Take every member of the 385 historical no-cutoff timeouts whose corresponding row in the earlier cutoff ledger ended at the final limit. Use the existing six-part key and no-cutoff schedule order. Keep all 98 cases, regardless of whether the extension worked. There are 19 own and 42 borrowed cases at 3 s, then 11 own and 26 borrowed at 8 s. The track counts are 22 Desert 1, 7 Summer 5, 33 Summer 7, 13 Winter 3 and 23 Winter 5.

These rows include all 97 with every checkpoint already reached on time at the old limit. They include the Winter 3 exception (seed 10, worker 5, Standard receiver, 3 s borrowed), whose path without intermediate cutoffs passed its last checkpoint late. The set covers all 90 timeouts that yielded at least one late success, including all 78 paired successes. The 98 are selected using the **prior cutoff ending**, with the extension outcomes already known. This selection cannot validate all unselected timeout paths.

## Fresh search and exact comparison

Rerun the entire **no-intermediate-cutoff** search for each selected case, retaining the old final cap L = T + 300 ms. Load the original starting lap and both source recordings and start at tick zero in a fresh offline process. Supply only the original pair and playback assignment. The search receives no historical winner indices, candidate summaries, old endpoint, extension status or reconstructed tape. Use the original stream including skipped draws, the original width-one sweep and all its rollouts, scores, tie rules and commitments. Keep every mandatory checkpoint. Use the original five-layout worker and scoring code. End the rerun at the historical final cap. Do not rerun any extension or generate new candidate policies.

In another process, decode the corresponding private Phase A recording without simulation. Compare one control byte at every applied millisecond in memory. Check whole-input digests and lengths, the endpoint including exposed state and checkpoint, prefix and playback digests, all decisions (first frame, selected index, cumulative random draws and metered steps) and total steps. The original no-cutoff ledger implies 2,298 decisions and 1,089,226,744 metered ticks across these 98 runs. These are additional audit costs. The decoding process and original engine's internal setup have separate overhead. The earlier uninterrupted replays and successful late verifications stay in their original phases.

## Integrity and reporting

Fix this plan, both scripts, the selected jobs and primary outcome hashes in a new intent file before dispatch. After the first validation has finished, seal a separate local manifest over named inputs including private source data, prior phase manifests, ledgers, scripts, runtimes and recordings. Use at most two low-priority workers. Allow up to 90 minutes per full search and five minutes per decoding process. Halt new dispatch on any failure, preserve the record and document any recovery. Keep all raw controls in restricted directories. No browser, game service or leaderboard is contacted.

Report status, cases, decision and byte checks, mismatches, costs and all late cases covered. The result is a reproduction using the same worker and controller implementation. Agreement supports the reconstruction in the checked cases. It cannot recover an original full-input digest or turn these data into an independent replication.
