# Independent replay checks

**Both phases complete, 28 December 2026.** All 18,060 reconstructed candidates in the 140 originally empty first pools stopped at the recorded checkpoint, deadline plus one tick, and absolute frame. Every one received a nonfinite score. The 40 short-scoring replications reproduced every recorded choice and outcome. Both reduced and private checks passed. The [design](protocol.md) was fixed locally after inspection of the original failures, the earlier sensitivity studies and part of the short-scoring panel. The 140 original misses are a selected group. This audit adds no new tracks or independent performance observations.

## Rejected proposals

The [reduced ledger](../../../../results/research/acg-followup/slot-replay/first-recheck/results.json) and [summary](../../../../results/research/acg-followup/slot-replay/first-recheck/summary.json) distinguish candidate slots from distinct inputs. The planned column sums the number of distinct first-second control sequences separately within each pool, including its unedited baseline. The last column repeats this count using only the part of the first second that the candidate actually simulated. It excludes the subsequent reference-following forecast. All times are milliseconds. H is the time of handoff and the checkpoint index starts at zero.

| Track | H | Pending | Deadline | Expiry after H | Pools | Slots | Planned | Simulated |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Summer 5 | 9,000 | 0 | 9,623 | 624 | 40 | 5,160 | 4,215 | 3,484 |
| Summer 7 | 9,000 | 0 | 10,415 | 1,416 | 11 | 1,419 | 942 | 942 |
| Winter 5 | 9,000 | 0 | 10,603 | 1,604 | 10 | 1,290 | 895 | 895 |
| Desert 1 | 10,000 | 0 | 12,728 | 2,729 | 4 | 516 | 347 | 347 |
| Winter 3 | 9,000 | 1 | 11,975 | 2,976 | 41 | 5,289 | 3,743 | 3,743 |
| Desert 1 | 9,000 | 0 | 12,728 | 3,729 | 34 | 4,386 | 2,950 | 2,950 |
| Total | | | | | 140 | 18,060 | 13,092 | 12,361 |

All 40 within-proposal expiries were on Summer 5. They left 376 ms of the first second unplayed. Of 5,120 edited slots in those pools, 906 matched the baseline over the entire second. Another 706 (13.8%) differed from the baseline only during the unplayed tail. Each of these pools contained 58 to 107 distinct executed sequences. The decrease of 731 in the summed distinct counts also includes edits that became identical to other edits. This count and the 706 slots use different units.

In the other 100 pools the expiry fell during the forecast. Their 12,900 slots represented 8,877 distinct proposed segments counted within pools. All proposals reached the end of their first second before rejection. Across both groups the observed range was 56 to 116 distinct simulated segments per pool. Equal inputs or expiry times cannot establish that other candidate generators, horizons or cutoff rules would fail.

## Controls and cost

The ten positive controls reproduced all original first choices, draws and first-decision charges. Their 1,290 slots included 1,250 finite scores, with eight edited winners, two baseline winners and two pools with tied minima. Each winner was executed separately from tick zero through the selected commitment. The six borrowed pre-handoff exits reproduced five stops at tick 7,796 on Winter 3, before H = 9,000, and one at tick 9,624 on Summer 5, before H = 10,000. Those six exits contribute no candidate slots.

The completed run charged 208,738,705 simulation ticks for the rejected pools, 17,170,566 for the ten positive controls and 270,257 for the early exits. The total was 226,179,528. The guards and charge equations in the [checker](../../../../tools/acg_slot_replay_verify.py) account for every reference build, every fresh prefix, the simulated candidate steps and the positive-control commitments. For each empty pool the replay charge exceeded its archived charge by exactly 128H because the independent run rebuilt the prefix for each slot. The 156 completed jobs reported 5,482,113,145 microseconds of internal CPU time, 9,341,914 milliseconds of internal elapsed time and 9,366,129 milliseconds summed across coordinator timers. Timings exclude the earlier attempts described below. These are additional validation costs and do not measure the original planner's efficiency.

## What can be compared

The [fresh-car worker](../../../../tools/acg_slot_replay_recheck.mjs) reconstructs the reference, decisions and observations without reading the original outcomes. The [common routines](../../../../tools/acg_slot_replay_core.mjs) independently implement the state decoding needed for planning, next-pending-checkpoint rule, alignment, scoring, timing and first finite minimum. The original low-level simulator, transcript interface, random stream and Pulse mutations are shared. This can identify errors in implementation or restoration. It cannot establish the accuracy of the game's physics.

Each first-pool candidate receives its own car and runs from tick zero. Any call to save or restore the simulator raises an error in this phase. Numerical comparisons cover the historical initial observation, every recorded stop category, charge, stream and selected action where applicable. The historical first-pool archive groups stops that agree. It contains no complete vector of candidate inputs or numerical scores. The audit can check a common outcome for every new slot without establishing byte-for-byte identity with an unrecorded historical slot. An expiry is a failure projected by that candidate under the chosen timeout rule.

The first slot generates a template by following the reference. If the guard interrupts it during the proposal, only the executed part overwrites the reference template. The unused tail of the first second stays intact for mutation. Within each pool the implementation compares planned proposal segments byte by byte. It separately compares the parts of those proposals the rollout actually used, up to one second. Counts summed across pools refer to within-pool diversity. Equivalence of executed proposals does not imply that the corresponding planned segments are interchangeable in a different starting state.

## First technical stop and correction

The initial phase stopped on its second positive control. The first control had completed. Both came from Desert 1. Two freshly created cars with the Standard prefix reached the scheduled handoff with identical checkpoint, lag, distance, heading and speed measurements. Their hashes over the entire allocated state buffer after the four-byte car identifier differed. The aborted run recorded no accepted or rejected result for the second control.

The [separate diagnostic](diagnostic-plan.md) compared 129 fresh-car handoffs on that control, including the first as a reference. Every record occupied 208 bytes through the last decoded control field, leaving 19 trailing bytes in a 227-byte allocation. All 128 repeat handoffs agreed byte for byte from the end of the identifier through that final field. In 126 the trailing bytes differed. Field length varies with flags, contacts and the number of impulses. The 208-byte length pertains to this observation only.

The [restart](restart.md) retained the original schedule and repeated all controls. The [record-length code](../../../../tools/acg_slot_replay_payload.mjs) compares every byte after the identifier through the last decoded control field. This describes exposed observations only. The engine may maintain additional unobserved state. The first completed control reproduced all recorded fields except timing. The interrupted Standard control then matched the original selected action and charge. Its additional direct commitment replay raised the number of repeated handoffs to 129, of which 127 differed in the trailing bytes.

Across the completed phase, all 19,210 repeated handoffs agreed through the last decoded control field. There were 2,906 differences in the trailing bytes. There are 128 comparisons against the first fresh car per attempted pool and one additional comparison for each executed positive control.

| Private record | SHA-256 |
|---|---|
| First manifest | `42a6b22b1773e1fe00705d4f00de8ddd82f357ccbef51bdd36dfb7912b7b543d` |
| Interrupted dispatch | `77c3a97529ad3e9b8cd75d135b12b00f1994963345af83000cfe018e30252720` |
| Diagnostic manifest | `cde2672b83ba100a23dc61a76f3e9b0ce9f106e972d25b5d2cf0139e56f619d5` |
| Repetition manifest | `54234eb821b2f4e94dfd29ff602b6f366dac1bfa980369515688c4e49de49788` |

The completed reduced ledger has SHA-256 `bb627c794bb7980064f1506ac2432ccff15858149d71f3b3dcae15aa883df781`. All 236 named file hashes matched the repetition manifest. The first control and diagnostic used 1,709,158 and 1,696,448 steps. The interrupted control has no recoverable exact charge and was bounded by 1,712,139 steps. Including prior attempts, the measured phase-one work was 229,585,134 ticks plus at most 1,712,139 for that interrupted attempt. The revised maximum across both planned phases, the diagnostic and prior attempts is 550,835,527. The plan, schedules, input files and runtimes are hashed locally. Such evidence supplies no external timestamp and cannot prove every runtime read.

## Phase two. Independent short-scoring checks

The second schedule used the first (seed, worker) pair on each of the five tracks from the original release cohort. Both receivers, both eight-second windows and both cutoff settings gave 40 jobs. The exact schedule had been recorded with the first phase. The complete [short panel](../../../../results/research/acg-followup/short-panel/results.json) was then bound as a comparison input. The [replication worker](../../../../tools/acg_slot_replay_short.mjs) received only the source recordings and design settings. The coordinator compared the returned measurements with the recorded outcomes. All 240 named inputs matched the second manifest. No phase-two job was interrupted.

| Track | Jobs | Decisions | Candidate slots | Validation ticks |
|---|---:|---:|---:|---:|
| Desert 1 | 8 | 101 | 13,029 | 34,706,724 |
| Summer 5 | 8 | 192 | 24,768 | 58,255,236 |
| Summer 7 | 8 | 128 | 16,512 | 41,973,998 |
| Winter 3 | 8 | 154 | 19,866 | 49,120,410 |
| Winter 5 | 8 | 64 | 8,256 | 25,142,668 |
| Total | 40 | 639 | 82,431 | 209,199,036 |

The worker used one saved state at the start of each decision and restored it for each candidate. It scored all 129 slots before choosing the first finite minimum. The private check sorted the retained numerical scores and slot indices independently. Across 639 decisions it confirmed 622 commitments and 17 empty pools. In 83 decisions more than one slot shared the minimum. All decision starts, selected indices, cumulative draws, finite and endpoint counts, charges and empty-pool details matched the original records. The original 976-job ledger lacks individual score vectors. Score-vector comparisons below use the new replications.

After each search the worker disabled all save and restore calls. A new car replayed the selected inputs directly from tick zero through the actual stop. In all 40 jobs the direct car agreed with the reconstructed end frame, finish status, committed checkpoint crossings and exposed record through its last decoded control field after the car identifier. The 33 post-handoff crossings and the completed input hashes where available matched the original ledger. Seventeen attempts stopped at an empty pool, nineteen reached the final limit and four finished. The four finishes came from the two Winter 5 own-window assignments, each with both cutoff settings. An empty pool leaves no selected action to execute beyond its start.

The worker then rebuilt each last attempted decision from zero, with a separate new car for every slot and without restoring any state. All 5,160 final-pool slots matched the saved-state reconstruction on scores, input digests, projected crossings, terminal observations and stop times. These include every slot at the 17 empty stops and the decisions ending at the 19 unsuccessful time limits. The 5,160 are repeated checks of slots already counted above.

### What the paired runs show

All 20 cutoff pairs reached release. Eighteen pairs had at least one shared accepted decision. The private records agreed across cutoff settings on all score vectors, segment and exposed-record digests and crossing observations in the 150 jointly accepted pools, covering 19,350 slots. Seventeen pairs reached a decision with an empty guarded pool opposite a cutoff-free choice. Three pairs had the same number of accepted decisions and matched on direct replay endpoints.

The [full-panel audit](../short-panel/independent-review.md) distinguishes that detailed subset check from the 4,193 jointly accepted decisions in the complete 976-job archive. Each of the latter had 129 finite slots and identical logged choices, counts, timing and work across cutoff settings. All 413 other shared decision times had zero guarded finite slots. The [numerical summary](../../../../results/research/acg-followup/slot-replay/short/summary.json) also separates a post hoc check of those 413 empty pools from the planned diagnostic on 140 original long-scoring misses. No claim of identical full-panel numerical scores or hidden trajectories follows from equal recorded decisions.

### Work and provenance

Reconstructing the searches used 82,014,378 steps. Direct execution of the selected sequences added 968,754 steps and the final-pool checks added 126,215,904. The 40 jobs reported 5,945,975,692 microseconds of internal CPU time, 11,407,150 milliseconds of internal elapsed time and 11,415,624 milliseconds summed across coordinator timers. These are validation costs in the same physics engine. Neither method tests an independent implementation of that engine.

Both phases together used 438,784,170 measured steps, including the original completed control and diagnostic. The total including the abandoned attempt was at most 440,496,309. The phase-two manifest has SHA-256 `eecb814c542db0539d37db513ae0e0ebdf1ce2782569a676bd8b62b9239576a0`. The [40-job ledger](../../../../results/research/acg-followup/slot-replay/short/results.json) has SHA-256 `f8418f3f598f58e80f393601e4af74e54764150e3a845a4c846164b7189b3e05`.

## Reproduction and limits

The [numerical checker](../../../../tools/acg_slot_replay_verify.py) uses the Python standard library and two local numerical modules. It reconstructs the fixed schedules from historical ledgers, checks checkpoint offsets, grouping and charge identities, reproduces Pulse draw counts, and verifies reported counts against the available observations. It cannot derive distinct proposal counts or private scores from the released digests alone. The optional local mode also checks sealed inputs, private per-slot records, independent score orderings and the technical stop. Private game inputs, recordings and state bytes do not enter the numerical package.

Run `python3 tools/acg_slot_replay_verify.py` from the repository or extracted numerical archive root to check both complete ledgers and summaries. Add `--local` on the original checkout for the private checks. Run `python3 tools/acg_slot_replay_test.py` for numerical and rejection tests and `node --test tools/acg_slot_replay_test.mjs` for synthetic state, endpoint, tie, Pulse indexing and template checks. These commands do not run the simulator.
