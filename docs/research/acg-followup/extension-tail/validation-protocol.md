# Additional validation of reconstructed timeouts and new finishes

Specified locally on 28 December 2026 while the first reconstruction jobs were running and before any extension outcomes. The original historical decisions, cost counts and final statuses are known. This is a separate engineering check of the [fixed-trajectory extension](protocol.md). It introduces no new primary conditions. The original acquisition files and their seals remain unchanged.

## Five complete historical search reruns

The archived no-intermediate-cutoff study did not preserve the final applied tapes for the 385 attempts that reached the time limit. The main reconstruction uses the logged winning indices. To test that shortcut, rerun the original search on **the lexicographically first 8 s exchange timeout per track** in ascending (seed, worker, receiver) order. This fixes all five checks on Once receivers. It deliberately samples the most difficult playback condition and does not cover other durations, modes or receiver types.

| Track | Seed | Worker | Receiver | Previously charged simulator steps |
|---|---:|---:|---|---:|
| Desert 1 | 7 | 0 | Once | 7,759,102 |
| Summer 5 | 7 | 1 | Once | 20,514,334 |
| Summer 7 | 7 | 0 | Once | 10,861,922 |
| Winter 3 | 7 | 0 | Once | 12,544,904 |
| Winter 5 | 7 | 2 | Once | 4,219,608 |

For each selected case, use the original no-intermediate-cutoff implementation of the whole post-playback sweep with the original pre-limit stream, source, deadlines, options, score and fresh local worker. The controller gets no archived winners or reconstruction tape. Capture the final control and exposed-state digests in a separate wrapper. Compare every decision (frame, selected index, random draws and step charges), end status, final frame, total work and prefix/lock digests with the historical row. The applied whole-tape digest, exposed terminal state, endpoint checkpoint and time must match the Phase A reconstruction. The five historical charges sum to 55,899,870 ticks. Preserve any discrepancy as an integrity event and investigate before reporting the comparison. This sample repeats the same stored code and engine. Agreement cannot recover an original digest for an unrecorded trajectory or validate unselected paths.

## Second JavaScript runtime

After both study phases, group all verified late finishes by (track, finish frame, applied control digest). Check every distinct recording in the unmodified PolyTrack worker bundle under the existing offline GJS harness. Require acceptance at its observed finish. Test the same recording at one frame earlier and later as negative timing controls. Record exact-time and wrong-time verdicts separately, investigate discrepancies and retain every track, including any without a successful extension. These checks share the game's logic and physics. They do not turn a timeout into a verified negative.

## Provenance

Record this plan, the validation scripts, the fixed track and replay schedule, the historical and reconstruction-manifest digests and the selected runtime identities locally before inspecting extension outcomes. Recheck that commitment, then seal all available stage records and named dependencies before dispatch of these checks. Run only after both main phases have completed with at most two low-priority jobs at once. Record full-sweep ticks, opaque verifier requests and elapsed times separately. A technical stop, including any correction or reissue, must be disclosed. Use local files and anonymous pipes only. Keep all recordings and game assets private and offline. No leaderboard uploads.
