# Checkpoint-boundary audit of successful release runs

The preserved release phase contains 1,708 experimental jobs and 10 historical
controls. Of those, 1,222 experimental jobs and all 10 controls finished. After
deduplicating by track, applied-input SHA-256 and finish frame, the 1,232 logged
finishes correspond to 903 distinct transcripts. Every scheduled private job
matched the sealed schedule, manifest, published reduced row and release row
verifier. Each distinct transcript decoded to its recorded hash and reproduced
its recorded finish offline. Game assets and recordings remain private.

Each actual checkpoint crossing frame was compared against the corresponding
starting-reference crossing frame plus 2,000 ms. The maximum below is over all
checkpoint crossings in each track's distinct successful recordings; negative
numbers mean the actual crossing came before its deadline.

| Track | Distinct transcripts | Successful job observations, including controls | Latest crossing minus deadline |
|---|---:|---:|---:|
| desert-1 | 229 | 335 | −1,730 ms |
| summer-5 | 336 | 443 | −1,756 ms |
| summer-7 | 169 | 218 | −1,803 ms |
| winter-3 | 155 | 195 | −1,804 ms |
| winter-5 | 14 | 41 | −1,852 ms |
| Total | 903 | 1,232 | −1,730 ms |

No audited successful transcript crossed any checkpoint exactly at or after its
strict deadline. The closest still had 1,730 ms of slack. The result concerns
only the recorded successful committed trajectories and the original reference
deadlines; it does **not** show that the one-tick distinction was irrelevant to
the search. Rejected candidate rollouts and failed attempts were not covered,
and a changed cutoff can alter future search choices. The audit does not rerun
the search counterfactually.

The distinction is real: the original driver checks whether the current *next
unpassed* checkpoint is overdue after stepping. A synthetic test confirms that a
checkpoint crossed one tick after its deadline is no longer the next checkpoint
when the test runs and therefore escapes this particular check. This differs
from requiring each crossing to occur by its individual deadline. Some committed
segments are also replayed without enforcing checkpoint limits, so the audit
checks for any positive crossing lateness, not only one tick.

The audit code and provenance hashes, per-crossing frames, and job identities
are in `tools/acg_boundary_audit.py`, `tools/acg_boundary_replay.mjs`, and
`results/research/acg-followup/boundary/full.json`. The acquisition code and
study outputs were left unchanged. The original game runs and data were
offline; no leaderboard upload was performed.

The independent parser's reference crossing frames also match the original
`referenceTrace` output on all five tracks (`tools/acg_boundary_refcheck.mjs`).

## Timing-control finishes

The same audit was extended to the Clock timing-control phase, which uses the
same starting-reference deadlines. All 488 jobs matched their sealed schedule,
manifest, published rows and Clock row verifier. The 350 successful observations
comprised 340 distinct transcripts; 338 were newly replayed and two exactly
matched primary-study replays by track, input hash and finish frame.

| Track | Distinct transcripts | Successful observations | Latest crossing minus deadline |
|---|---:|---:|---:|
| desert-1 | 90 | 90 | −1,773 ms |
| summer-5 | 134 | 134 | −1,712 ms |
| summer-7 | 59 | 64 | −1,746 ms |
| winter-3 | 55 | 55 | −1,765 ms |
| winter-5 | 2 | 7 | −1,995 ms |
| Total | 340 | 350 | −1,712 ms |

No audited Clock finish crossed exactly at or after its strict deadline. Its
closest crossing was 1,712 ms early. The same limitations apply to rejected
candidates and unsuccessful runs. See `tools/acg_boundary_clock.py` and
`results/research/acg-followup/boundary/clock.json` for the method, source
hashes, exact frames and observation identities.
