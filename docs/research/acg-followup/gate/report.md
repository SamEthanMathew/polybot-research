# Matched-cap gate pilot: four selected receiving cases

This feasibility pilot found no evidence of a useful gate. The predeclared score gate rejected all four donor prefixes, so its finishes and failures exactly matched immediate replanning. Its two three-second validation rollouts cost 6,000 additional measured simulator ticks in every case. The pilot is too small and selected to establish how a gate would perform generally; its main value is identifying the control and accounting needed for a larger test. This is not a result from the paper's 128-proposal planner.

## Cases and outcomes

The lexicographically first eligible pair on each of two tracks was selected before these runs. Each pair supplied both receiving directions. All methods had the same starting state, reference, checkpoint deadlines, final limit, and per-track simulation-work cap. The gate and the replanners used only two random proposals per segment, rather than the original 128. As in the earlier study, donor and own tapes were obtained from already successful earlier searches; their generation and retrieval costs were not included. The four cases are not independent samples of tracks or games.

| Track and receiver | Own continuation | Immediate replan | Always donor, then replan | Score gate, then replan |
|---|---:|---:|---:|---:|
| desert-1, seed 7, worker 0, Standard | finish 25,161 ms | finish 25,139 ms | limit | finish 25,139 ms; reject |
| desert-1, seed 7, worker 0, Once | finish 25,216 ms | no candidate | no candidate | no candidate; reject |
| winter-5, seed 7, worker 2, Standard | finish 18,306 ms | finish 18,306 ms | no candidate | finish 18,306 ms; reject |
| winter-5, seed 7, worker 2, Once | finish 18,418 ms | no candidate | no candidate | no candidate; reject |
| **Total finishes** | **4/4** | **2/4** | **0/4** | **2/4** |

The starting-lap times were 25,139 ms for desert-1 and 18,306 ms for winter-5. The nonnegative retained gain relative to those starting laps was zero in every case, counting failure as zero. No case exhausted the cap. The own-continuation outcomes are expected: the cohort was selected to have successful own tapes. No inference about population rates or significance is warranted.

Each policy had access to the same supplied information, but the policy definitions intentionally differ in how they use it: the immediate, donor and gate arms do not fall back to the available successful own tape. A practical system allowed to retain that tape would already have a successful completion available. This experiment therefore does not demonstrate a practically useful controller, and the own baseline is an information-advantaged diagnostic, not a realistic equal-information baseline for a system that cannot obtain its own successful future.

## Work and verification

Measured simulator calls include reference construction, reconstruction of the receiver's prefix, gate validation rollouts, committed donor or own playback, search, and the fresh full replay used to verify a successful result. The game verifier is a separate opaque call: its actual internal work was **not measured**. We reserve and add one nominal tick per finish frame as a proxy for that call and report it separately; this proxy is not a measurement of CPU instructions or elapsed work. The caps were 532,780 tick-equivalents on desert-1 and 396,120 on winter-5. Equal caps do not imply equal work consumed or equal clock time. Output timing includes the game-verifier call for finishes but depends on machine load.

| Arm | Measured ticks, range | Nominal verifier charge, range | Total charged tick-equivalents, range |
|---|---:|---:|---:|
| Own | 54,918–75,571 | 18,306–25,216 | 73,224–100,787 |
| Immediate | 158,627–347,755 | 0–25,139 | 158,627–372,894 |
| Donor | 72,118–289,846 | 0 | 72,118–289,846 |
| Gate | 164,627–353,755 | 0–25,139 | 164,627–378,894 |

These ranges should not be interpreted as cross-track paired contrasts. For each individual case, rejected gate and immediate arms have the same result, same searched output digest when successful, and same search work; their 6,000-tick difference is gate validation. Failed runs remain in the counts, and successful outputs receive both replay and game verification. The first collection used three local workers; its elapsed times are not isolated single-worker benchmarks. The independent sequential rerun repeated all 16 cases in fresh Node processes and matched every non-timing field, including gate decisions, output digests, failure states and accounting. This is a reproducibility check using the same implementation, not an independent implementation or a new sample; elapsed and CPU timings remain subject to shared-machine load. See [audit results](../../../../results/research/acg-followup/gate/audit.json).

An independent reviewer found that the legacy checkpoint guard checks the next *still-unpassed* checkpoint after advancing the car. A checkpoint crossed on the first tick after its nominal limit can therefore avoid that guard, even though the pilot protocol describes a stricter crossing-time deadline. An independent unpruned replay of the six distinct successful transcripts, accounting for all eight successful rows, found no strict crossing violation: the largest observed delay was 71 ms against a 2,000 ms allowance. This does not reveal whether any discarded candidate rollout encountered the one-tick boundary. The legacy guard must not be described as a strict crossing-time guarantee for unobserved candidates. The redacted [boundary-audit results](../../../../results/research/acg-followup/gate/boundary-audit.json) include per-case margins and a synthetic regression; the [audit script](../../../../tools/acg_gate_boundary_audit.py) requires the private inputs and local game cache and does not publish recordings.

The per-decision search phase reserves work before running a candidate pool. Reference construction, prefix playback, gate rollouts and fixed playback run before phase-specific cap checks; the final assertions confirmed that all 16 observed cases remained under their caps. This implementation should not be generalized as an enforceable hard cap for arbitrary future inputs without checking each phase before it starts.

The locally predeclared [protocol](protocol.md), [pilot outputs](../../../../results/research/acg-followup/gate/pilot.json), and [runner](../../../../tools/acg_gate_run.py) record the design and source seal. A sequential rerun script is [available](../../../../tools/acg_gate_audit.py). The pilot seal inadvertently omitted the imported `acg_penalty.mjs` and `acg_penalty_runs.py` modules. Their present SHA-256 digests are `65553e4036f2dd9514dbf598e6e82c0f680c7a4f09f5ee65dfc906ab212f6ec9` and `ba5108ecff022bb6e3079b91e56d89615a082ef067fd90ed811b970b15809742`, respectively; both match earlier development provenance, but the pilot's own seal does not independently establish their first-run hashes. Original game inputs and recordings remain in private ignored directories; no automated run was uploaded to a server or leaderboard.

## What this does and does not establish

This rules out a positive result for this gate on these four cases, not for other gates or other states. It does not compare against generation cost for the donor, expose a causal mechanism for the failures, or test a quality improvement when retaining a feasible incumbent. Its successful own-tape control highlights a stronger design for later work: compare each strategy under a common budget while allowing all strategies to preserve and return the same known feasible incumbent; measure improvements over that incumbent and charge donor acquisition where appropriate. This will require a prospectively specified acquisition setting and substantially more cases and tracks. Since the earlier observations were already known before this pilot, any revised gate should be assessed on held-out pairs or new tracks, not selected and confirmed on these four cases.
