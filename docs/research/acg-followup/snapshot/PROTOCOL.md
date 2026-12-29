# Snapshot and restore: multi-track engineering check

Specified 27 December 2026 after the previous one-case snapshot check, but before collecting this fixed schedule. This is a simulator-integrity diagnostic, not a new driving-performance result, an independent physics implementation, or an external preregistration. All tracks and their source recordings were used in the project before this check.

For each of the five original development tracks, use the project's existing slowest verified TAS reference and fixed cuts at 1,000, 5,000 and 10,000 ms. All 15 track/cut cases are included. Start a new car from tick zero, replay the reference controls through the cut, and capture a normal in-process snapshot. Then:

1. Follow the same reference controls for 1,000 further ticks and retain a private in-memory copy of the full state bytes and finish flag after each tick.
2. Restore the cut snapshot, replay the same 1,000 controls and compare every returned state byte, frame and finish flag with the corresponding reference tick.
3. Restore the cut snapshot, perturb the first 100 controls by toggling the left bit, then restore the original snapshot again. Replay the original 1,000 controls and compare every returned state byte, frame and finish flag again. Record whether the perturbation changed any state during those first 100 ticks; a non-divergent perturbation is not itself a restore error.

Run each whole track in two fresh Node processes and compare all deterministic reduced measurements between processes. A missing track, early finish, state mismatch, runtime mismatch, input hash change or process error is a technical failure and stops the check; no result is dropped. Record all 15 cases, their frame counts, success flags and state-trace digests, but no raw controls, game assets or state bytes. Runtime and case fingerprints are sealed before acquisition and rechecked afterwards. The source recordings and raw local assets remain private. No game or leaderboard service is contacted.

Passing demonstrates equality on these specific trajectories and perturbations under this worker and engine. It does not independently validate the physics, all possible branch states, browser gameplay, failed candidate searches or the correctness of the search policy. The loaded worker is instrumented in memory to expose stepping and snapshots; the separate game verifier described in the paper uses the original worker under its compatibility harness.
