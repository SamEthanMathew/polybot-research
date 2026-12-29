# Short-horizon final-pool stop diagnostic

27 December 2026. This follow-up was specified after all eight pruning-pilot outcomes and their aggregate step totals were inspected. It is a post-hoc diagnostic of those exact results, not a new prospective performance experiment, an independent sample or an external preregistration.

The earlier independent review found that, in each of the four selected cases, the short policy's final-pool **average** simulated stop frame matched the common original-pool stop frame. The reduced pilot records only total steps, so the average does not prove individual candidate stop frames. We will reconstruct and inspect all candidate slots in each final short-horizon pool.

## Fixed schedule and procedure

Rerun exactly the four already-observed short-policy jobs, in original order: Desert 1 / seed 7 / worker 0 / Once; Summer 7 / 8 / 1 / Standard; Winter 3 / 7 / 0 / Once; Winter 5 / 7 / 2 / Standard. Every job retains eight seconds of borrowed controls, the original reference, seed stream, `T+300 ms` cap, next-unpassed-checkpoint guard and 8,000,000-step budget. No job can be added, substituted or removed. Use the same simulator, planning code, proposal generation, scoring, snapshot and commitment behavior as the fixed pilot, adding observation only.

At every decision record the 129 candidate slots' stop frame, state checkpoint index, applicable original reference deadline when one is pending, observed exit category (finish, early checkpoint timeout, horizon reached, or horizon reached with a still-unpassed timeout), and finite/infinite score. Preserve only the final pool, which is already known to contain no finite candidate in every scheduled job. Record slot indices, not raw candidate controls or state bytes. A previously unseen technical failure is an error, not a scientific outcome.

For each job require all original pilot non-timing fields, including per-decision choices, step counts, random-draw counts and terminal status, to reproduce exactly; only additional diagnostic fields and nondeterministic CPU/wall timings may differ. If the reproduced path or final-pool data fail a check, record the affected job as a technical error and stop without selecting a replacement. Seal the local plan, schedule, original manifest and pilot, observation driver and dependency/runtime hashes before dispatch, and recheck them before each job and after completion. A local hash commitment is not external registration or proof of all runtime file accesses.

Results are reduced candidate-level observations from a post-hoc rerun of the same game engine and study code. They do not establish independent physics, validate all possible failure paths, or prove that another policy or a less restrictive deadline could not succeed. Keep all game assets, source recordings and controls in ignored local paths; no network game service or leaderboard is contacted.
