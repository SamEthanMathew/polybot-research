# Research log

Append-only. Newest entries at the bottom. Format is defined in `CLAUDE.md` §5.

## 2026-11-03: Leaderboard data acquired for Summer 5
Phase: pre-0 | Gate: none
Question: Can exact human demonstrations be obtained for a target track?
Method: `tools/fetch_leaderboard.py` (headless Chromium on the game page), then
`python -m polybot.leaderboard convert runs/leaderboard/summer-5-top50.json`.
Result: top 50 verified Summer 5 entries with recordings, all decoded. WR
49.815 s, 50th 50.508 s. Median 302 key toggles per lap; steering taps 12–100 ms;
top-six runs hold up+down for about 1.3–1.4 s from about 4 s (hypothesis H1: air pitch
control). Details in `summer-5-data-findings.md`.
Decision: continue.
Paper impact: enables exact demonstrations; supports the mechanics study (H1).

## 2026-11-03: Game physics identified
Phase: pre-0 | Gate: none
Question: Can the simulator run headless with savestates?
Method: inspected the public 0.6.3 `simulation_worker.bundle.js`,
`lib/polytrack_physics.js` and `polytrack_physics.wasm` (not committed).
Result: Bullet (`btRaycastVehicle`) compiled with Emscripten; API `createCarModel`,
`updateCarModel` (1 ms tick, 227-byte state), `testDeterminism`; about 16 MB linear
memory; `Math` replaced by a Rust WASM module for determinism. Headless
execution and memory-copy savestates look plausible but are untested.
Decision: Phase 0 is the next step.
Paper impact: none yet.

## 2026-11-03: Research direction set
Phase: planning | Gate: none
Question: Which research question to pursue?
Method: literature review, ARGO / ARGO-M proposals, adversarial critique.
Result: ARGO and ARGO-M deferred; the paper question is search efficiency of
QD archives and demonstration-trained proposers versus bruteforce, plus
stepping-stone attribution (`critique.md` §6). Working rules in `CLAUDE.md`.
Decision: continue with Phase 0.
Paper impact: defines the paper.

## 2026-11-03: Phase 0 gate: headless simulator, determinism, savestates, throughput
Phase: 0 | Gate: ≥ 48/50 human recordings exact; byte-exact snapshot/restore; throughput recorded
Question: Can the game's physics run outside the browser, deterministically, with savestates, fast enough for search?
Method: branch `phase0-headless-sim` (base e263e4a). Game 0.6.3 files fetched with
`node tools/polysim/fetch_game.mjs` (SHA-256: worker `f9b0d88d…`, physics loader `42815d83…`, WASM `d4ef0267…`;
full hashes in the report). Track init and per-track terrain captured from the real game in headless
Chromium with `tools/polysim/capture_tracks.py`. `tools/polysim/polysim.mjs` runs the game's own worker
bundle in a Node `vm` context with a one-line patch that exposes its internals; savestate = copy of the
WASM linear memory plus the JS car record. Tests: `node tools/polysim/phase0.mjs --export
runs/leaderboard/summer-5-top50.json --track summer-5`. Host: Ryzen 7 7700X (8 cores / 16 threads),
Node v24.11.1. Report: `runs/research/phase0/phase0-summer-5-2026-11-03T22-20-29-177Z.json`.
Result:
- T1 fidelity: **50/50** Summer 5 recordings finish at exactly their leaderboard frame (WR 49,815),
  by direct stepping and by the game's own `Verify` path (which also rejects a wrong frame count).
  The game's built-in `testDeterminism` returns true.
- T2 determinism: per-tick state streams of the WR lap are byte-identical (same hash) across 4
  independent instances (main thread plus 3 worker threads).
- T3 savestates at 4.5 s (during the early airborne window), 20 s, 35 s and 45 s: replay after restore is
  byte-identical for 5,000 ticks; after 3,000 ticks of divergent input (hard left plus brake) and a restore,
  the lap still finishes at exactly 49,815. Linear memory is 29.3 MB (7,152 pages of 4 KB); only 66–84
  pages change over 5,000 ticks (about 1%). Full snapshot copy 14–20 ms; restore 1.4 ms on average (100 repeats).
- T4 throughput: 89–90k ticks/s on one thread (about 1.8 laps/s); 178k (2 threads), 346k (4), 650k (8),
  752k (16 threads, 15.1 laps/s). Scaling is near-linear to 8 physical cores; SMT adds about 16%.
- Engine load 77 ms per instance.
Decision: **continue to Phase 1.** Gate passed on every criterion. Critique decision point 1 (stop if
headless replay or savestates fail) does not trigger. Noted limitations: fidelity is tested on one
track (Summer 5) and 50 runs, on one machine and Node version. In-browser parity of *new* transcripts is
still checked at Phase 6. Snapshots copy all 29 MB; dirty-page deltas (~1% of pages) should make them
about 100x smaller and faster, which matters once the archive holds many states.
Paper impact: supports "the headless simulator reproduces human runs exactly". Measured throughput
replaces the design assumption (50k ticks/s per core assumed; 90k measured).

## 2026-11-03: Phase 1: full per-tick mechanics, splits, line choice and air-control experiments
Phase: 1 | Gate: documented mechanics with measured effects; time-loss map showing where human runs differ most
Question: What do top Summer 5 laps do, mechanic by mechanic (turns, drifts/slides, air time, landings,
key use, contacts, lines), where is time won, do drivers' path differences pay off, and what does
up+down in the air actually do (H1)?
Method: branch `phase1-mechanics`. `node tools/polysim/record_states.mjs` replayed all 50 runs and wrote every
1 ms tick (69 decoded physics fields; 2.49M ticks; each run re-checked to finish at its exact frame).
`python tools/phase1_analysis.py` derives physics per tick (`src/polybot/research/mechanics.py`), extracts
13,671 events and projects laps onto the WR path (`src/polybot/research/lines.py`). Line choice is a partial
Spearman of lateral offset vs time over the next 100 m, controlling for entry speed and pace elsewhere,
with BH-FDR and a 10-permutation null. `node tools/polysim/air_control.mjs` runs savestate experiments at
the WR's 5 jumps. Full write-up: `docs/research/phase1-mechanics.md`; data under `runs/research/summer-5/`.
Result:
- Conventions verified: car +x = left; wheels FL, FR, RL, RR; the "skid" field is Bullet's traction factor
  (slide = 1 − skid, r = 0.55–0.67 with slip angle); 9 sections (8 checkpoints + finish).
- Per top lap (median): 5 jumps and 7.3 s airborne (15% of lap); 34 turn episodes, 2 taps each, 58 ms taps,
  continuity 0.91; ~8 s of tyre sliding but small slip angles (p90 2.9°); 97.4% of up+down time is airborne.
- **H1 (causal): in the air only DOWN acts** (nose-up rotation); up, left and right do not change attitude.
  "Up+down" = down for pitch with throttle pre-held. Down-duration sweep: the WR's timing is within
  0.00–0.31 m (≤ ~7 ms total) of the best tested at each jump; jump 2 responds chaotically.
  Replaying recorded inputs after any air change almost always fails to finish (chaos), so open-loop splicing
  is invalid.
- Splits: sum of best checkpoint splits 49.546 s (0.269 s under WR); the WR holds the best split in 2/9 sections;
  biggest WR deficits are section 7 (0.118 s) and section 4 (0.091 s); sections 8–9 correlate most with rank (ρ ≈ 0.75).
- Time-loss map: runs differ most at 1,050–1,200 m (heavy sliding), around 1,400 m (jump 2 landing) and
  2,430–2,620 m (start of section 7).
- Line choice: 424/790 bins significant (null: 0 in 9/10 permutations, 9 in 1), forming 37 regions; the strongest
  has |ρ| = 0.84–0.89. In 2 of the 8 strongest regions the WR sits on the slower side (295–370 m, 1,580–1,680 m).
  Beneficial path changes: a line 3.6–8.5 m further left at 2,460–2,700 m gained 0.06–0.15 s for 9 different
  runs. Section 7 line family incl. WR is 0.049 s faster (p = 0.019). Run #4 takes an alternative route
  (72 m right, 5.1 s) before checkpoint 1, 0.14 s slower there.
- Recurring events: at jumps 3–5, landing efficiency vs next-200 m time ρ = −0.93 to −0.98; the slide at
  2,417 m is the only one where longer sliding goes with faster time (ρ = −0.73).
Decision: **gate passed; continue to Phase 2** (bruteforce baseline). Bug found and fixed during the work:
nearest-point projection jumped run #4's progress from 42 m to 3,865 m (track passes near the finish);
replaced with a windowed search and a regression test. Limitations: observational results are associations;
reference = WR path; thresholds documented in code; outcome of air sweep is short-horizon.
Paper impact: mechanics section gains a causal finding (down-only air control) and quantified
human-line structure; motivates archive cells for route and line families (stepping-stone question).

## 2026-11-03: Phase 2 declaration (before running): bruteforce baseline design and budgets
Phase: 2 | Gate: a verified headless transcript faster than 49.815 s, or a measured "no improvement after X CPU-hours"
Declared before any bruteforce run (CLAUDE.md §5):
- Compute metric: simulator ticks (1 ms physics steps), counted across all threads, including savestate setup
  and pruned candidates. Host: Ryzen 7 7700X, 16 threads (~0.7M ticks/s aggregate).
- Base transcript: the WR (#1, 49.815 s) for every arm, so arms are comparable. The splice result is a separate arm.
- Arm `bf-uniform`: window start uniform over the lap; `bf-late`: window start density rising linearly toward
  the finish (TAS practice of working from the end). Both: window 100–1500 ms; 300 candidates per window;
  1 + Poisson(1) edits per candidate (shift an edge ±1–20 ms 50%, flip a 5–100 ms segment 35%, remove a
  press 15%; key weights left .3, right .3, down .3, up .1); rest of transcript replayed unchanged; accept
  only strictly faster finishes; prune if any later checkpoint is reached > 200 ms behind the current best.
- Budget: **3×10⁸ ticks per seed, 5 seeds per arm** (seeds 1–5), 16 threads. About 7 min per seed.
- Every acceptance is re-verified by full replay from frame 0 and the game's own `Verify` before it counts.
- Reported per arm: final improvement (median, range over seeds), improvement-vs-ticks trajectories,
  candidates, prune rate, acceptance locations.
- Splice arm (already run, exhaustive, deterministic): every other top-50 run's inputs for one checkpoint
  section spliced into the WR at the section start, remaining WR inputs shifted. 441 splices.

## 2026-11-04: Phase 2: bruteforce and splicing baselines
Phase: 2 | Gate: a verified headless transcript faster than 49.815 s, or a measured "no improvement after X CPU-hours"
Question: How much can TAS-style bruteforce and human-section splicing improve the WR at a fixed compute budget,
and where on the lap do improvements come from?
Method: branch `phase2-bruteforce`, design declared in the previous entry. Tools: `tools/polysim/transcript.mjs`
(per-frame key transcripts, serialisation with the game's own encoder, verification),
`tools/polysim/splice.mjs`, `tools/polysim/bruteforce.mjs` (16 worker threads, shared best, main-thread
verification), `tools/phase2_report.py`. 10 runs × 3×10⁸ ticks = 3.0×10⁹ ticks (9.3 thread-hours) plus
1.5×10⁷ ticks for splicing. Write-up: `docs/research/phase2-bruteforce.md`; data under `runs/research/summer-5/phase2/`.
Result:
- **Gate passed: best verified lap 49.772 s (−43 ms vs WR)**, `bf-uniform` seed 2. All 10 final transcripts pass a full
  replay from frame 0 and the game's own Verify. Not yet checked in-browser (phase 6).
- bf-uniform gains 18, 43, 34, 22, 37 ms (median 34, bootstrap 95% 18–43); bf-late 37, 25, 29, 36, 42 ms (median 36, 25–42).
  33 vs 36 ms per thread-hour; no significant difference between window strategies.
- Chaos horizon: even with uniform window placement, 52/53 accepted improvements start after 38 s (sections 7–9).
  Earlier edits break the replayed remainder. Prune rates 84% (uniform) and 77% (late).
- Plateau: ≥ 90% of each arm's gain is reached by half the budget.
- Splicing: sections 1–7 0/49 finish each; section 8 21/49 finish, 2 faster (best −3 ms); section 9 46/49, 0 faster.
  Sum-of-best (−0.269 s) is not reachable by recombination with open-loop replay.
Decision: **continue to Phase 3** (archive and critic). The baseline to beat is 33–36 ms per thread-hour and a
median of 34–36 ms at 3×10⁸ ticks. The key question for TRACE is whether downstream re-optimisation
(archive cells along the lap) unlocks the earlier sections (Phase 1 found WR deficits of 0.091 s in section 4 and 0.118 s
in section 7) that bruteforce cannot reach.
Paper impact: supports a "chaos horizon" motivation for the method; "best found lap beats the human WR" now has
headless evidence (−43 ms).

## 2026-11-04: Phase 3 plan: validate the repair mechanism, then the ablation ladder
Phase: 3 (planning) | Gate: pilots V1/V2 decide whether the full Phase 3 study runs
Question: After Phase 2's chaos horizon, what must be true for the paper's claim to hold, and how do we check it cheaply?
Method: decision only (no runs).
Result: The paper's working claim becomes: *open-loop search is confined to a chaos horizon (last ~10 s on Summer 5);
search that repairs the downstream inputs reaches earlier sections where time is available; diversity (stepping
stones) and human-trained priors make that search more efficient.* It rests on two untested assumptions, which the pilots test first:
- **V1 repairability.** Random edits (same operators as Phase 2) in every section, each followed by three repair
  methods: R0 open-loop replay (Phase 2 baseline), R1 position-aligned replay (play the WR key state recorded at the
  car's current track position, not at the same time), R2 local repair (bruteforce a short window after the edit,
  then continue with R1). Pre-declared rule: **PASS** if, pooled over sections 1–7 and excluding edits that leave
  the state unchanged, some method finishes ≥ 30% of edits with median finish ≤ WR + 10 ms. **STRONG PASS** if any
  method also produces ≥ 1 verified finish faster than the WR from an edit in sections 1–7 (something bruteforce never found).
  **FAIL** otherwise.
- **V2 headroom** (runs only after V1 passes). Splice known early gains (run #13's section 4, the left line at
  2,460–2,700 m, the other best splits) into the WR and repair downstream with V1's best method. PASS if ≥ 1 yields a
  verified lap faster than the WR.
- **V3 generality** (optional). Summer 1 top-50 replay fidelity plus one bruteforce seed: is the chaos horizon general?
Then, only if V1 and V2 pass, the results ladder at a fixed budget (3×10⁸ ticks/seed, 5 seeds): bruteforce (done) →
+repair → archive+repair (human runs seeded as separate cells) → +imitation proposer → +critic, with parent
links on every archive entry for stepping-stone attribution, then Summer 1 and in-browser verification.
If V1 fails: the paper becomes a measured negative result on the chaos horizon, and the method pivots to closed-loop control (a learned
tracking controller as the repair operator).
Decision: build and run V1 next.
Paper impact: fixes the paper's central claim and its falsification test.

## 2026-11-04: Pilot V1 amendments before the run (cross-check findings)
Phase: 3 pilot V1 | Gate: unchanged (PASS / STRONG PASS rule from the plan entry, now applied to R0–R3)
Question: Is the V1 setup valid and sufficient to test the proof of concept?
Method: code review plus diagnostics on 6 hand-picked edits and 4 tiny smoke runs (seeds 97–99; not counted as data).
Result (findings and fixes, all made before the pilot run):
1. **Phase 2 correction:** `bruteforce.mjs` re-drew the Poisson sample in its loop condition, so edits per candidate were
   not exactly 1 + Poisson(1) (P(2 edits) ≈ 0.47 instead of 0.37; mean slightly < 2). Phase 2 code is left unchanged for
   reproducibility; the deviation is noted here. Pilots use the corrected sampler in `tools/polysim/edits.mjs`.
2. **Two-car bug fixed:** the first pilot worker kept two physics cars alive (runner + test car) and stepped the runner's
   body without restoring it. Fixed to exactly one car per worker (as in every earlier phase), restored after each task.
3. **Validity checks built in:** with no edit, R0 and R1 must reproduce the WR exactly (same keys, 49,815 frames) from
   frames 0, 1, 7,622, 25,000 and 44,000, or the pilot refuses to run. R2's candidate 0 must equal R1. Every faster-than-WR
   finish and a 5% sample of all finishes are re-verified by full replay and the game's Verify.
4. **Design flaw found, R3 added:** a diagnostic showed divergence is *slow-burn*. A 20 ms steer edit at 15 s stays
   within 0.1 m for 7 s, then crashes around 23 s (jump 2), so R1 cannot correct it and R2's 1.5 s window after the edit
   cannot reach it. Added **R3 rolling repair**: R1 in 1.5 s segments, 16 edited variants per segment, scored 3 s ahead
   (covering the 2.45 s jump-2 flight) by max(0, lag behind the WR at the car's position) + 100 ms per metre off the WR
   line; commit the best and continue. An earlier R3 variant (1.5 s lookahead, 10 ms/m, rewarding being "ahead")
   chose risky off-line paths and crashed after jump 2; the tracking objective repaired the same case to a 49.860 s
   finish (+45 ms, max 0.9 m off line).
5. **Attribution control added:** R3 optimises finishing time inside its last segments (end-game search like Phase 2).
   A no-edit R3 control (5 per section) measures what R3 gains on its own, so a faster-than-WR result after an early edit
   is attributed to the edit only beyond the control.
Pilot parameters: 150 edits per section (R0, R1), first 40 also R2 (40 candidates, 1.5 s window), first 30 also R3
(16 candidates); 5 controls per section; finish counts if ≤ WR + 3 s; abort if a checkpoint is reached > 2 s late; seed 1;
16 threads. Estimated ~9×10⁸ ticks.
Decision: run the pilot.
Paper impact: none yet; the cross-check findings belong in the methods/appendix.

## 2026-11-04: Pilot V1 result: FAIL. Repair rescues laps but costs ~0.1–0.3 s
Phase: 3 pilot V1 | Gate: PASS needs a method finishing ≥ 30% of non-null section 1–7 edits at median ≤ WR + 10 ms
Question: Can downstream repair rescue edits made before the chaos horizon cheaply enough for search to profit?
Method: `node tools/polysim/pilot_v1.mjs` (parameters in the amendment entry), 3.7×10⁸ ticks, 789 s;
follow-up `node tools/polysim/pilot_v1_decompose.mjs`. Data: `runs/research/summer-5/phase3/pilot_v1.json`, `pilot_v1_decompose.json`.
Result:
- Validity: all 5 no-edit checks reproduced the WR exactly (R0 and R1, identical keys); 93/93 shipped transcripts verified
  (full replay + game Verify); 0 R2 consistency errors; 107 null edits excluded.
- Pooled sections 1–7: R0 finishes 0.8% (median +9 ms), R1 0.9% (+16 ms), R2 3.5% (+28 ms, 1 verified −2 ms finish),
  **R3 36% (median +302 ms, best +5 ms)**. No method meets both thresholds → **FAIL**.
- R3 no-edit control: 45/45 finish at exactly 0 ms, so R3 adds no end-game gain of its own (no attribution confound).
- Decomposition of R3 (250 edits, 108 finished, all sections): median edit cost (lag 300 ms after the window) **3 ms**;
  median **repair cost 130 ms** (quartiles 17 / 129 / 465 ms). Edits with ≤ 10 ms cost still pay a 101 ms median repair cost.
- All 6 verified faster-than-WR finishes start after 42.7 s: still inside the chaos horizon.
Decision: **V1 fails as pre-declared; V2 does not run. The full ablation ladder is on hold.** The bottleneck is no longer
whether a lap can be rescued (36% vs < 1%) but the **cost of repair**: tracking the WR with random-edit candidates loses
~0.1 s, more than the early-lap gains (section 4: 0.091 s). Next: (a) write up the supported findings (simulator,
mechanics, chaos horizon, repair cost) as the paper's empirical core; (b) attack repair cost directly. The first test
is a richer-state, more precise search repair (V1b); the planned learned closed-loop controller (imitation on 2.5M human
ticks) is next if V1b falls short.
Paper impact: "Repair extends search beyond the chaos horizon" is **not supported** with zero-learning repair (rescue yes,
cheaply no). It is replaced by a measured finding: chaos horizon plus repair cost; open question whether learned repair
closes the gap.

## 2026-11-04: Pilot V1b declaration: can a richer-state search repair be cheap?
Phase: 3 pilot V1b | Gate: median repair cost ≤ 20 ms on finished section 1–7 edits AND finish rate ≥ 30%
Question: Is V1's ~130 ms repair cost a property of search-based repair, or of R3's coarse scoring and resolution?
Method: same pilot runner and the **same edits** as V1's R3 subset (seed 1, generation unchanged: 150 edits and 5 controls
per section generated; R3 on the first 30; sections 1–7 only; R2 off). R3b changes only the repair: 1 s segments, 32
candidates, score = max(0, lag) + 100 ms/m off-line + 20 ms per m/s speed deficit + 5 ms per degree heading error,
3 s lookahead. Repair cost from `pilot_v1_decompose.mjs` (paired with V1 per edit).
Decision rule: pass → repair is solvable by search and V2 runs with R3b; fail → the learned closed-loop repair
controller (imitation on human ticks) becomes the next direction.

## 2026-11-04: Correction to the Phase 2 entry
Phase: 2 | Gate: n/a
Question: n/a (error found while building the chaos-horizon figure).
Method: recount of accepted-improvement window starts in `runs/research/summer-5/phase2/bf-uniform-seed*.json`.
Result: **51 of 53** (not 52 of 53) `bf-uniform` improvements start after 38 s; the two exceptions start at 21.5 s and
32.8 s. Fixed in `phase2-bruteforce.md`, the paper outline and the draft; the Phase 2 log entry above is left as written.
Decision: none; the chaos-horizon conclusion is unchanged.
Paper impact: use 51/53.

## 2026-11-04: Precision note on the V1 decomposition
Phase: 3 pilot V1 | Gate: n/a
Question: What is the repair cost before the chaos horizon specifically?
Method: `runs/research/summer-5/phase3/pilot_v1_decompose.json` split by section.
Result: The 130 ms median in the V1 entry pooled all sections. **Sections 1–7: 193 R3 edits, 70 finished, median edit
cost 1.5 ms, median repair cost 294 ms (quartiles 107 / 294 / 816).** Sections 8–9: 57 edits, 38 finished, median
repair cost 12 ms (quartiles 1 / 12 / 41). Repair is cheap only inside the chaos horizon.
Decision: use the per-region numbers from here on; V1b's criterion ("median repair cost ≤ 20 ms on finished section 1–7
edits") already refers to sections 1–7.
Paper impact: strengthens the result: repair cost rises ~25× before the horizon.

## 2026-11-04: Pilot V1b result: FAIL, but repair cost halves; first pre-horizon improvement
Phase: 3 pilot V1b | Gate: median repair cost ≤ 20 ms on finished section 1–7 edits AND finish rate ≥ 30%
Question: Is repair cost a property of search repair, or of R3's coarse scoring?
Method: as declared (same 193 edits as V1's R3 set, sections 1–7; 1 s segments, 32 candidates, speed and heading
penalties). 7.2×10⁸ ticks, 1,537 s. Data: `pilot_v1b.json`, `pilot_v1b_decompose.json`.
Result:
- Validity: no-edit checks pass; 54/54 transcripts verified; no-edit R3b controls all 0 ms (35/35).
- Finish rate **63%** (V1: 36%); median repair cost **159 ms** (quartiles 69 / 159 / 399; V1: 294). Paired: on the 63
  edits both finished, V1b ends a median 133 ms faster; 58 edits finish only with V1b, 7 only with V1.
- **First verified pre-horizon improvement:** a +17 ms shift of a left-press edge at 25.6 s (section 5), repaired over 25
  segments, finishes at **49.810 s (−5 ms vs WR)**; full replay and game Verify pass. The no-edit controls rule out
  repair-only gains.
- Repair cost rises with how far the edit moved the car from the WR line (Spearman 0.44, p = 6×10⁻⁷): median 70 ms below
  5 cm, 151 ms at 5–30 cm, 198 ms at 0.3–1 m, 430 ms beyond 1 m.
Decision: **V1b fails the rule** (159 ≫ 20 ms). Repair cost is clearly *tunable* (halved by better scoring), and
pre-horizon gains can survive repair (one case). The cost–deviation relation suggests the repair wastes time forcing the
car back onto the single WR line, while Phase 1 found several good human lines metres apart. **Next: V1c retrieval repair**
(imitation by retrieval): at each segment, replay-track the nearest of all 50 human laps (8 nearest, by position and
speed), then search around the best one. Equal compute to V1b (32 rollouts per segment), same 193 edits (paired).
Pre-declared: PASS if median repair cost ≤ 20 ms with finish ≥ 30%; also reported: paired change vs V1b. If V1c
fails, the learned closed-loop controller is next.
Paper impact: repair cost becomes a quantity the paper can push down across methods (294 → 159 ms so far), and the first
pre-horizon gain exists.

## 2026-11-04: Pilot V1c result: FAIL. Retrieval repair is more robust but costlier
Phase: 3 pilot V1c | Gate: median repair cost ≤ 20 ms on finished section 1–7 edits AND finish rate ≥ 30%
Question: Does tracking the nearest of 50 human laps (instead of only the WR) make repair cheaper?
Method: as declared; same 193 edits; 7.5×10⁸ ticks, 1,651 s. Data: `pilot_v1c.json`, `pilot_v1c_decompose_r4.json`.
Result:
- Validity: 59/59 transcripts verified; R4 no-edit controls 35/35 at 0 ms.
- Finish rate **75%** (V1b 63%, V1 36%), but median repair cost **352 ms** (quartiles 223 / 352 / 546). Paired with V1b
  on the 110 edits both finished: **+146.5 ms worse**; 34 edits finish only with V1c, 11 only with V1b. No faster-than-WR finish.
- The WR was the tracked lap in only 14% of segments; tracking slower human laps trades time for robustness.
  Cost still rises with edit deviation (270 → 540 ms).
Decision: **FAIL; the retrieval hypothesis is refuted** (other human lines are not cheaper to rejoin than the WR line). The
three pilots now form a repair ladder (R3 294 ms → R3b 159 ms → R4 352 ms median repair cost, sections 1–7). Before
investing in the learned controller, test whether repair cost is compute-limited or a physical floor (V1d below).
Paper impact: adds a negative result on retrieval repair and the robustness/cost trade-off.

## 2026-11-04: Pilot V1d declaration: is repair cost compute-limited or a physical floor?
Phase: 3 pilot V1d | Gate: decision rule below (no pass/fail on the paper claim)
Question: Does the best search repair (R3b scoring) get much cheaper with more search?
Method: R3b settings (1 s segments, 3 s lookahead, speed and heading penalties) at 32, 128 and 512 candidates per segment
(1×, 4×, 16× compute) on the same first 4 R3 edits per section 1–7 (28 edits; seed 1 generation unchanged).
Decision rule (declared): **compute-limited** if the median repair cost of edits finished at all levels at 16× ≤ 0.5× the 1×
value and falls monotonically → build the learned controller / proposer (learning can amortise search). **Floor** if
16× ≥ 0.8× the 1× value → repair is physically expensive before the horizon; reframe the method toward whole-lap
coordinated re-optimisation rather than local repair. In between → report as partial and run a larger sample.

## 2026-11-04: Pilot V1d result: repair cost is compute-limited; pre-horizon improvements exist
Phase: 3 pilot V1d | Gate: declared decision rule (compute-limited vs floor)
Question: Does the best search repair get much cheaper with more search?
Method: as declared; R3b at 32 / 128 / 512 candidates per segment on 27 edits (the 28th was a null edit) from sections 1–7.
2.4×10⁸ / 8.6×10⁸ / 3.3×10⁹ ticks (571 / 1,849 / 5,427 s). Data: `pilot_v1d_c{32,128,512}.json` and `_decompose.json`.
Result:
- Validity: c=32 reproduces V1b **exactly** on 27/27 edits; 48 + 51 + 55 transcripts verified, 0 failures; all no-edit
  controls 0 ms.
- Finished: 16 / 22 / 22 of 27. Median repair cost on the 16 edits finished at all levels: **353.5 → 92.5 → 3.5 ms**
  (16×/1× ratio 0.0099). Over all finished edits at 512: median repair cost 4.5 ms, median finish delta +5 ms.
- **Six verified faster-than-WR finishes from pre-horizon edits at 512** (sections 2, 3, 4, 5, 7, 7; best **49.805 s, −10 ms,
  from a section 4 edit**) plus two at 128 (sections 6 and 7; best 49.809 s).
- Per-edit costs fall unevenly (some stay > 100 ms even at 512), so the median hides a heavy tail.
Decision (declared rule): **compute-limited**. More search makes pre-horizon repair cheap and pre-horizon gains appear. On this
27-edit sample, R3b@512 also meets the original V1 bar (81% finish, median finish +5 ms) and the STRONG bar; this must be
replicated on the full 193-edit set before it is claimed. Consequences: (1) continue with **V2 headroom** using R3b@512;
(2) the learned controller/proposer is now motivated as **amortising** this search (≈1.2×10⁸ ticks per repair), not as a
missing capability.
Paper impact: the central mechanism is supported in principle: search with sufficient downstream repair reaches beyond
the chaos horizon (first pre-horizon WR improvements); the open question becomes efficiency.

## 2026-11-04: Pilot V2 declaration (headroom with strong repair)
Phase: 3 pilot V2 | Gate: PASS if ≥ 1 verified finish faster than the WR from a section 1–7 donor
Question: Can real human early-section gains (Phase 1 sum of best: 0.269 s) reach the finish once downstream inputs are
repaired with the compute-limited repair from V1d?
Method: `tools/polysim/pilot_v2.mjs`. For sections 1–7, donors = the 3 non-WR runs with the fastest split in that section
(advantages vs the WR from −4 to +118 ms). From the WR's state at the section start, R3b-style rolling repair with 512
candidates per segment (1 s segments, 3 s lookahead, speed/heading penalties) tracks the **donor's** lap while inside the
section and the **WR** afterwards. Controls: the same repair tracking only the WR from the starts of sections 1 and 4. Every
finish is verified (full replay + game Verify). A smoke run (2 candidates) failed all donor tasks, as expected at that budget; a
diagnostic showed plain donor tracking holds the donor line within 0.6–6 m through section 4.
Reported: per task the finish delta vs WR, versus the donor's split advantage (how much of the human gain survives).

## 2026-11-04: Pilot V2 result: PASS. A human section-7 line carried to a verified 49.789 s
Phase: 3 pilot V2 | Gate: ≥ 1 verified finish faster than the WR from a section 1–7 donor
Question: Can real human early-section gains reach the finish once downstream inputs are repaired?
Method: as declared; 21 donor tasks + 2 controls; 1.28×10⁹ ticks, 2,442 s. Data: `runs/research/summer-5/phase3/pilot_v2.json`.
Result:
- **PASS: run #3's section 7 (split advantage 117 ms; the left line at 2,460–2,700 m from Phase 1), tracked from the WR's
  section-7 start and repaired downstream, finishes at 49.789 s (−26 ms vs WR)**; full replay and game Verify pass.
  Controls (no donor, sections 1 and 4) finish at exactly 0 ms.
- 18/21 donor tasks finish (open-loop splicing of sections 1–7 in Phase 2: 0/49 each); 1/21 is net faster. Median finish
  delta +138 ms. Transfer cost (finish delta + donor advantage) has median 176 ms over all finished tasks, and 109 ms over the 5
  donors with ≥ 50 ms advantage (section 7 #2: +99 ms from a 118 ms advantage; section 4 #13: +11 ms from 91 ms; section 4 #8:
  +44 ms from 65 ms; section 4 #20: +627 ms).
Decision: the pilots pass overall: V1 family (repair is compute-limited; pre-horizon edits can beat the WR) and V2 (human
headroom can reach the finish). Moving onto and off a donor's line currently costs ~100+ ms, so headroom is captured only when
the donor's gain is large. Next: (1) replicate V1d@512 on a fresh edit sample (seed 2) before claims; (2) design the full
Phase 3 study (repair-enabled search, archive, learned amortisation) at fixed budgets.
Paper impact: adds "human strategies from other runs can be recombined once repair exists" (one verified case) and a
quantified transfer cost.

## 2026-11-04: V1d replication declaration (fresh sample)
Phase: 3 pilot V1d-rep | Gate: REPLICATES if the paired median repair cost at 512 candidates ≤ 0.5× that at 32 AND ≥ 1 verified
faster-than-WR finish from a section 1–7 edit at 512
Question: Do V1d's findings (compute-limited repair; pre-horizon WR improvements) hold on an independent edit sample?
Method: identical settings to V1d at 32 and 512 candidates, but task generation seed 2 (fresh edits), 4 edits per section,
sections 1–7. Same verification and no-edit controls.

## 2026-11-04: Phase 3 study design decision: edit screening
Phase: 3 (design) | Gate: n/a
Question: Can a cheap measurement decide which edits deserve an expensive repair?
Method: pilot data only (`pilot_v1b_decompose.json`, `pilot_v1d_c512_decompose.json`, sections 1–7, finished edits).
Result: edit lag (300 ms after the window) predicts the final delta (V1b Spearman 0.34, p = 1.2×10⁻⁴; V1d@512 0.55, p = 0.008).
At 512 candidates, lag < 3 ms: 13 edits, median final 0 ms, all 6 faster finishes; lag ≥ 3 ms: median +124 ms, none faster.
Decision: the study's A1 screen is "edit lag ≤ 2 ms", fixed now (before the study). Recheck on the replication sample.
Paper impact: a cheap screen makes repair-enabled search affordable; to report with its small-sample caveat.

## 2026-11-04: V1d replication result: replicates (as declared), with smaller effects
Phase: 3 pilot V1d-rep | Gate: paired median repair cost at 512 ≤ 0.5× at 32 AND ≥ 1 verified faster-than-WR finish from a section 1–7 edit at 512
Question: Do V1d's findings hold on a fresh edit sample (seed 2)?
Method: as declared; 24 non-null edits; 2.2×10⁸ + 3.2×10⁹ ticks. Data: `pilot_v1d_rep_c{32,512}.json` and `_decompose.json`.
Result:
- Replication sample: paired median repair cost **254 → 31 ms** (n = 11, ratio 0.12); R3 at 512 gives one verified faster finish
  (section 7, edit at 39.29 s, 49.813 s). Criterion met **as written**, but that finish is just inside the chaos horizon
  (> 38 s); **no repaired pre-horizon improvement in this sample** (original sample: 6, edits at 8.2–36.4 s). Median repair cost
  over all finished at 512: 136 ms (original sample 4.5 ms). Validity: 47 + 47 transcripts verified, controls 0 ms.
  An open-loop R1 finish from a section-6 edit at 31.94 s was also 3 ms faster (verified).
- **Pooled (both samples, 51 edits):** paired median repair cost 254 → 26 ms (n = 27, Wilcoxon p = 9.5×10⁻⁶);
  median repair cost at 512 over all 40 finished edits **56.5 ms** (quartiles 1.5 / 56.5 / 223): heavy-tailed.
- **Screen validated on pooled data:** Spearman(edit lag, final delta) 0.47 (p = 0.002); lag ≤ 2 ms → median final
  **+3.5 ms**, 7/20 faster than WR; lag > 2 ms → median +173 ms, 0/20 faster.
Decision: **replicates as declared, with the effect size revised.** "Repair cost is compute-limited" is supported (pooled
p = 9.5×10⁻⁶); typical repair cost at 512 is ~56 ms, not ~4 ms; pre-horizon gains occur but are sample-dependent. The
screened subset is where repair pays off. Proceed to the Phase 3 study, starting with a one-seed pilot of arm A1
(screened, escalating repair) before committing ~12 h of compute to the full A0/A1 comparison.
Paper impact: use the pooled numbers; report the first sample's 6 pre-horizon improvements alongside the replication's 0.

## 2026-11-04: Phase 3 study pilot declaration: A1 (screened repair search) vs A0 (bruteforce), one seed
Phase: 3 study pilot | Gate (to start the 5-seed study): A1 finds ≥ 1 verified improvement from an edit before 38 s AND its final
gain ≥ A0's on the same seed and budget
Question: Does repair-enabled search work as a search algorithm at a realistic budget, and is it competitive with bruteforce?
Method: `tools/polysim/search_a1.mjs` (design in `phase3-study.md`; screen lag ≤ 2 ms fixed from pilot data; escalating repair
32 → 128 → 512 with escalation margins 150 / 60 ms; tracking the current best) vs `tools/polysim/bruteforce.mjs` (A0, Phase 2
operators), both from the WR, seed 1, **B = 3×10⁹ ticks**, 16 threads. Budget accounting reports repair ticks per segment;
overshoot is bounded by one repair segment per worker (~1% of B), reported as measured. Smoke runs (seeds 97–99, 4×10⁷ ticks)
found verified improvements via 128-candidate repair, including one from an edit at 37.04 s; these are not counted.

## 2026-11-04: Direction re-evaluation (requested)
Phase: 3 | Gate: n/a
Question: Is edit + repair (+ learned repair) the right direction to keep building?
Method: review of all Phase 3 evidence; write-up in `docs/research/reevaluation-2026-11-04.md`.
Result: Infrastructure, mechanics, chaos horizon and repair findings are solid. The current *method* is doubtful: A1 trails
compute-matched bruteforce on seed 1 (−30 ms at 3×10⁹ ticks vs A0's −45 ms by 1.2×10⁹); repair pays a "return to the old line"
toll (~56 ms median) that forward TAS-style re-optimisation avoids; micro-edits around the WR line target small headroom.
A learned repair controller would make A1 cheaper but not better targeted.
Decision (proposed): pause the A3 learned-repair build; test forward receding-horizon search with a time-optimising objective
(M1) against A0 at matched compute first; learning then enters as a proposal policy (SFT → search → distill) and an archive
over human lines/routes. Awaiting the user's confirmation.
Paper impact: the analysis core stands; the method contribution hinges on beating compute-matched bruteforce.

## 2026-11-04: M1 declaration: forward receding-horizon search vs bruteforce (user approved the re-evaluation)
Phase: 3 (method backbone) | Gate: M1 becomes the backbone if, on seed 1 at B = 3×10⁹ ticks, its final verified gain exceeds A0's AND
its best-lap-vs-ticks curve is at or below A0's at ≥ 50% of the checkpoints 0.5, 1.0, 1.5, 2.0, 2.5, 3.0 ×10⁹; if so, seeds 2–3 for the
best M1 configuration and for A0 follow (confirmatory, declared separately).
Question: Does forward, time-optimising receding-horizon search (no repair toll, no fixed remainder) beat compute-matched bruteforce?
Method: `tools/polysim/search_m1.mjs`: full-lap passes from frame 0 on the current best; 1 s segments; candidates = edits of the
continuation (Phase 2 operators); 3 s lookahead following the best lap; score = time relative to the best lap at the car's position
(ahead counts) + 100 ms/m off-line + 20 ms per m/s speed deficit + 5 ms/deg heading error; commit best; verified acceptance.
Configs c = 32, 128, 512 candidates per segment (dose-response), seed 1, 16 threads, B = 3×10⁹ each, run sequentially after A0 seed 1
finishes. Comparison: A0 seed 1 (`study/a0-seed1.json`). A smoke run (8 candidates, 2 threads, 3×10⁷ ticks) reached a verified 49.797 s
in 7×10⁶ ticks; not counted.

## 2026-11-04: Study pilot result: A1 vs A0, seed 1. Gate FAILS (A1 slower than bruteforce)
Phase: 3 study pilot | Gate: A1 ≥ 1 verified pre-38 s improvement AND A1 final gain ≥ A0's (same seed and budget)
Question: Is screened repair search competitive with bruteforce at a realistic budget?
Method: as declared; both 3.0×10⁹ ticks, seed 1, 16 threads. Data: `runs/research/summer-5/phase3/study/{a0,a1}-seed1.json`.
Result:
- A1: 49.785 s (−30 ms), 15 accepted improvements, **5 from edits before 38 s** (10.8–33.7 s); verified.
- A0: **49.766 s (−49 ms)**, 18 improvements, **0 before 38 s**; verified. A0 is ahead at every checkpoint
  (0.5×10⁹: 49.773 vs 49.811; 3×10⁹: 49.766 vs 49.785) and plateaus after 1.5×10⁹ ticks.
- Compute-matched bruteforce at 10× the Phase 2 budget gains only 5 ms more than Phase 2's best seed (−43), consistent with the plateau.
Decision: **gate fails** (A1 reaches pre-horizon improvements but loses on lap time). A1 is not the method backbone. As agreed after the
re-evaluation, M1 (forward receding-horizon search) is tested next (declared; queued to start now).
Paper impact: an informative negative comparison (repair-based search reaches new regions but loses on lap time at matched compute) and
a stronger A0 baseline: 49.766 s.

## 2026-11-04: M1 result: forward receding-horizon search vs A0 bruteforce, seed 1. Rule PASSES (c = 128 and c = 512)
Phase: 3 (method backbone) | Gate: as declared in "M1 declaration": final verified gain > A0's AND best lap ≤ A0's at ≥ 50% (≥ 3/6) of
the checkpoints 0.5, 1.0, 1.5, 2.0, 2.5, 3.0 ×10⁹ ticks
Question: Does forward, time-optimising receding-horizon search beat compute-matched bruteforce?
Method: `tools/polysim/search_m1.mjs` (commit d5aea22; schema polybot.search-m1.v1; segment 1000, horizon 3000, penalties 100 ms/m,
20 ms per m/s, 5 ms/deg; start frame 0), seed 1, 16 threads, B = 3×10⁹, c = 32/128/512 run sequentially by `study/m1_supervisor.sh`.
Data: `runs/research/summer-5/phase3/study/m1-c{32,128,512}-seed1.json` (SHA-256 21ae935c…, 0fd64df7…, f3eced9f…). Comparison: A0 seed 1
(`study/a0-seed1.json`, verified 49.766 s, gain 49 ms). Checkpoint value = best frames among trajectory entries with ticks ≤ checkpoint.
Result (all final laps verified: full replay from t=0 and game Verify both true):

| Config | Final (verified) | Gain | Ticks | Wall | Best at 0.5 / 1.0 / 1.5 / 2.0 / 2.5 / 3.0 ×10⁹ | ≤ A0 | Rule |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A0 bruteforce | 49.766 s | 49 ms | 3.00×10⁹ | — | 49773 / 49771 / 49766 / 49766 / 49766 / 49766 | — | — |
| M1 c = 32 | 49.763 s | 52 ms | 3.00×10⁹ | 5064 s | 49787 / 49776 / 49776 / 49776 / 49773 / 49763 | 1/6 | fail |
| M1 c = 128 | **49.755 s** | **60 ms** | 3.01×10⁹ | 5286 s | 49784 / 49777 / 49762 / 49762 / 49755 / 49755 | 4/6 | **pass** |
| M1 c = 512 | 49.757 s | 58 ms | 3.03×10⁹ | 4732 s | 49815 / 49815 / 49815 / 49757 / 49757 / 49757 | 3/6 | **pass** (exactly at threshold) |

- Pass statistics (passes / finished / faster / aborted): c = 32: 481/421/15/60; c = 128: 130/87/6/43; c = 512: 34/9/3/25.
- All three M1 configs end below A0; M1 is behind A0 at 0.5 and 1.0×10⁹ in every config (A0 is faster early), and ahead from 1.5×10⁹ (c = 128)
  or 2.0×10⁹ (c = 512). c = 512 made no improvement until its first pass finished (~1.58×10⁹ ticks); its 3/6 consists of the last three checkpoints only.
- Dose-response is not monotone: 128 > 512 > 32 in final gain (single seed; differences of 2–8 ms).
Decision: **continue: M1 becomes the method backbone** under the declared rule (c = 128 passes 4/6 with +11 ms over A0; c = 512 also passes, at the
threshold). Caveat: one seed; per the declaration, confirmatory seeds 2–3 for M1 c = 128 and for A0 follow, declared separately before running.
Next step from `docs/research/method-plan.md`: behaviour-neutral per-segment candidate logging in M1 (state features, candidate edit descriptors and
scores, winner) as distillation data for the proposal policy (component A), added as a declared change.
Paper impact: supports (seed 1 only) the claim that forward receding-horizon search beats compute-matched TAS-style bruteforce at 3×10⁹ ticks
(49.755 s vs 49.766 s, 60 vs 49 ms gain), with bruteforce faster early; not yet a paper result (needs ≥ 5 seeds with CIs and an in-browser replay).

## 2026-11-04: Confirmatory declaration: M1 (c = 128) vs A0 on seeds 2–6; candidate logging for Phase 4
Phase: 3 → 4 transition | Gate: **M1 confirmed as backbone** if, over seeds 2–6 at B = 3×10⁹ ticks, M1's final verified lap is faster than A0's in
≥ 4 of 5 seed pairs AND the median paired difference (A0 − M1) > 0. Phase 4 (proposal policy) formally starts only if this passes.
Question: Does M1's seed-1 advantage over compute-matched bruteforce hold on fresh seeds?
Method: overnight queue `runs/research/summer-5/phase3/study/queue.txt`, run by `queue_supervisor.sh` in tmux `polybot-queue`, alternating
M1 c = 128 and A0 (Phase 2 bruteforce operators, uniform windows) for seeds 2, 3, 4, 5, 6 (seed 1 chose c = 128 and stays exploratory), each
16 threads, B = 3×10⁹ ticks; outputs `study/{m1-c128,a0}-seed{2..6}.json`. Reported: per-seed table; medians; bootstrap 95% CI of the median paired
difference (10,000 resamples); exact Wilcoxon signed-rank p; secondary: ticks to first reach 49.790 s and 49.765 s (WR − 25 / − 50 ms), censored at B.
A dedicated Claude monitor (tmux `polybot-monitor`, instructions `study/MONITOR_INSTRUCTIONS.md`) keeps the queue alive, records status, and on
completion scores exactly this rule and logs it.
Also queued (not part of the confirmation): **M1 c = 128 seed 7 with candidate logging** (`--log-candidates runs/research/summer-5/phase4/
m1_candidates_seed7`): per segment, 55 state features (controller feature v1), every candidate's edit descriptors and score, and the winner;
the distillation data for the proposal policy. Behaviour neutrality checked before queueing: with vs without logging, single-thread seed 77,
1.5×10⁷ ticks: identical passes (9/9), ticks (15,061,071) and final recording.
Estimated queue length ~15 h (M1 ~88 min, A0 ~77 min per run).

## 2026-11-05: Confirmatory result: M1 (c = 128) beats A0 bruteforce on seeds 2–6. Rule PASSES
Phase: 3 → 4 transition | Gate: as declared in "Confirmatory declaration": M1 confirmed as backbone if, over seeds 2–6 at B = 3×10⁹ ticks,
M1's final verified lap is faster than A0's in ≥ 4 of 5 seed pairs AND the median paired difference (A0 − M1) > 0
Question: Does M1's seed-1 advantage over compute-matched bruteforce hold on fresh seeds?
Method: as declared; overnight queue `study/queue_supervisor.sh` in tmux `polybot-queue`, monitored by `polybot-monitor`
(`study/MONITOR_INSTRUCTIONS.md`); M1 c = 128 and A0 alternating for seeds 2–6, each 16 threads, B = 3×10⁹ ticks. Data:
`runs/research/summer-5/phase3/study/{m1-c128,a0}-seed{2..6}.json`. Scoring: `.venv/bin/python` (scipy 1.18.1), bootstrap 10,000
resamples seed 0, exact Wilcoxon signed-rank.
Result (all final laps verified: full replay from t=0 and game Verify both true):

| Seed | M1 (c=128) | A0 bruteforce | Diff (A0−M1) | M1 ticks→49.790 s | M1 ticks→49.765 s | A0 ticks→49.790 s | A0 ticks→49.765 s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | 49.745 s | 49.771 s | 26 ms | 677M | 1076M | 129M | censored (budget) |
| 3 | 49.723 s | 49.777 s | 54 ms | 795M | 1606M | 143M | censored (budget) |
| 4 | 49.737 s | 49.772 s | 35 ms | 394M | 1187M | 89M | censored (budget) |
| 5 | 49.730 s | 49.774 s | 44 ms | 397M | 1972M | 37M | censored (budget) |
| 6 | 49.732 s | 49.778 s | 46 ms | 397M | 1194M | 261M | censored (budget) |

- M1 faster in **5/5** seed pairs. Median lap: M1 49.732 s, A0 49.774 s. Median paired difference (A0 − M1) = **44 ms**.
- Bootstrap 95% CI of the median paired difference (10,000 resamples, seed 0): **[26, 54] ms** (does not cross zero).
- Exact Wilcoxon signed-rank (two-sided): W = 0, p = **0.0625** (n = 5; smallest possible p at this sample size is 0.0625, so this is the
  maximum significance obtainable with 5 pairs despite all 5 favoring M1).
- Secondary: A0 never reaches 49.765 s (WR − 50 ms) within the 3×10⁹-tick budget in any of the 5 seeds (all censored); M1 reaches it in
  every seed, between 1.08×10⁹ and 1.97×10⁹ ticks. Both reach 49.790 s (WR − 25 ms) well inside budget, A0 consistently earlier (37–261M
  ticks) than M1 (394–795M ticks) — consistent with the seed-1 finding that A0 is faster early and M1 overtakes later.
- Seed 1 (exploratory, not part of the confirmatory set): M1 49.755 s vs A0 49.766 s, diff 11 ms — smallest margin of the six seeds, but
  same direction.
Decision: **continue: M1 is confirmed as the method backbone.** Phase 4 (proposal policy, per `docs/research/method-plan.md`) formally
starts. The rule passes on both legs (5/5 pairs, median diff 44 ms > 0); the Wilcoxon p (0.0625) reflects the n = 5 ceiling, not a weak
effect — the bootstrap CI excludes zero and every seed agrees in direction and magnitude (26–54 ms).
Paper impact: **supports** the claim "forward receding-horizon search (M1) beats compute-matched TAS-style bruteforce" — now with 6 seeds
total (1 exploratory + 5 confirmatory), all in the same direction, median gain 44 ms, bootstrap CI excluding zero. Still needs an in-browser
replay of the best M1 lap before being cited as a paper result (per CLAUDE.md §5, "verified times only").

## 2026-11-05: Phase 4 data collected: M1 (c = 128, seed 7) candidate logging for the proposal policy
Phase: 4 (proposal policy) | Gate: none (data collection, not a decision point)
Question: Does the queued, behaviour-neutral candidate logging (declared in "Confirmatory declaration") produce usable distillation data?
Method: as declared; `m1-c128-seed7-logged` ran to completion as the last queue job, `--log-candidates runs/research/summer-5/phase4/m1_candidates_seed7`
(16 worker JSONL files: state features, every candidate's edit descriptors and score, and the winner, per segment).
Result: final verified lap 49.729 s (full replay + game Verify both true). Candidate log: 6,027 segment records across 16 worker files,
37 MB total (38,322,434 bytes). Winner is not candidate 0 (the no-edit baseline) in 2,627/6,027 segments (43.6%) — a substantial share of
segments accept an edit over holding course, consistent with the log data being informative for a proposal policy rather than
dominated by the no-op case.
Decision: continue — data is usable; proceed to Phase 4 proposal-policy work per `docs/research/method-plan.md`.
Paper impact: none directly (infrastructure/data for Phase 4); supports feasibility of the distillation approach (43.6% non-trivial winners).

## 2026-11-05: In-browser replay through the bridge: blocked. The bridge path is not tick-exact (fails on the human WR too)
Phase: 3 → 4 (paper requirement, CLAUDE.md §5 "verified times only") | Gate: a headline lap replayed in the real browser game must finish at
the same tick as in the headless simulator
Question: Does the best verified lap (M1 c = 128 seed 3, 49.723 s) finish at 49,723 ticks when replayed in the browser game through the bridge?
Method: new `tools/inbrowser_replay.py` (commit after fad7a7b): serves the repo's `pml-mod/` (bridge 0.1.51) on loopback, loads it into the
PolyModLoader web build (v0.6.3-3) in headless Chromium (GPU), enters Summer 5, then `hello` (the lap's own controls as the saved racing line, for
observations only) → `reset` → `step` with `action_sequence`, 250 ticks per request, the exact per-tick controls. Left+right together (122 ticks)
is sent as no steering; checked headless first: this remap gives the identical finish (49,723) and game Verify true. Per-step positions are
compared with the headless trace. Control: the human WR recording (49,815 ticks) through the same path.
Result: **neither lap finishes.** Both trajectories match headless to ~1e-9 m for the first 1,000 ticks, then drift identically (5.5e-5 m at tick
5,000, 1 mm at 10,750, 0.16 m at 20,000, metres by 25,000); our lap stalls at checkpoint 5/8. Headless itself is exact (50/50 human recordings at
their finish tick, game Verify). Diagnosis so far: the physics WASM served by PolyModLoader is byte-identical to the official 0.6.3 file
(sha256 d4ef0267…), the PML `simulation_worker.bundle.js` is not (8ba0cd41…, 649 KB vs the official 323 KB), and running extra cars in the
same headless world does not change results. So the drift comes from PML's repackaged worker/track set-up, not from our inputs or the bridge's
action encoding. Outputs: `runs/research/summer-5/inbrowser/{m1-c128-seed3,wr}/` (report.json, trace.json, screenshots).
Decision: **pivot the in-browser check.** The PML bridge path cannot serve as the in-browser verification for any lap (it fails the WR control),
so it gives no evidence either way. Needed instead: a replay in the official game build. Options and the choice go to the user; until then
headline times remain "verified headless + game Verify", and the paper must not call them in-browser verified.
Paper impact: the in-browser requirement is unmet for all headline times. New infrastructure finding for the reproducibility appendix: the
PolyModLoader build is not tick-exact with official 0.6.3, so bridge-based training/evaluation (the repo's original PolyBot path) does not
transfer bit-exactly to the official game.

## 2026-11-05: Phase 4 declaration: learned proposal (search distillation) for M1
Phase: 4 (proposal policy) | Gates (roadmap Phase 4; critique §7 decision point 4: "only if the proposer improves search efficiency"):
- **P4a (offline, cheap, first):** a proposal ranker trained on M1 seed-7 candidate logs must pick better candidates than chance on held-out
  segments: on held-out workers, (i) the median per-segment gain of best-of-16 ranked vs best-of-16 random (expected over 200 random draws) is
  > 0 ms with a segment-bootstrap 95% CI excluding 0, AND (ii) the true winner is in the ranker's top 16 of 128 edited candidates in ≥ 1.5× the
  chance rate (≥ 18.75%; chance 12.5%). Fail → one declared retry (state-independent ranker, to separate "edit prior" from "state
  conditioning"); a second fail stops component A (logged as a negative result) and moves to component B (route archive).
- **P4b (online, only if P4a passes):** M1+π vs M1 at c = 128, seeds 8–12, B = 3×10⁹ ticks, 16 threads. **PASS** if M1+π's final verified lap is
  faster in ≥ 4 of 5 seed pairs AND the median paired difference (M1 − M1+π) > 0. Secondary (roadmap "improvement rate by a measured factor"):
  ratio of median ticks to first reach 49.765 s (WR − 50 ms) and 49.740 s (WR − 75 ms), censored at B; bootstrap CI and exact Wilcoxon p reported.
Question: Does a proposal model distilled from M1's own scored candidates make forward search more compute-efficient?
Method: data `runs/research/summer-5/phase4/m1_candidates_seed7/` (6,027 segments × 129 scored candidates; 131 first-segment records without
state features are dropped). Split by worker: 0–11 train, 12–15 held out (different RNG streams, same run, so held-out is optimistic; P4b on fresh
seeds is the real test). Ranker f(state, edit) = small MLP predicting the candidate's score relative to the no-edit candidate (clipped to
[−100, 400] ms; aborted candidates = 400). Inputs: the 55 controller-v1 state features, segment progress, and an edit descriptor (edit count; for
the first 3 edits: op one-hot, key one-hot, position in segment, length/shift). Tool: `tools/phase4_ranker.py` (train + P4a evaluation + JSON export
for the Node workers). Use in M1+π (P4b): per segment draw 512 random edits with the Phase 2 operators (generation is free; only lookahead costs
ticks), keep the no-edit candidate, the top 64 by f and 63 of the remaining at random (exploration mixture), so the evaluated candidate count
stays 128 and the tick budget is matched exactly. Ranker inference is not simulator ticks: its CPU time per segment and total wall-clock are
reported for both arms. The M1 arm reruns c = 128 on seeds 8–12 (no reuse of seeds 2–6). Ablations deferred until P4b passes (method plan §2):
SFT-on-human-laps prior, distillation only, both.

## 2026-11-05: P4a result: the distilled ranker picks better candidates offline. PASS, but the gain is an edit prior, not state conditioning
Phase: 4 | Gate: P4a as declared ("Phase 4 declaration"): held-out median best-of-16 gain > 0 with 95% CI excluding 0 AND winner hit rate ≥ 18.75%
Question: Can a model trained on M1's scored candidates rank new candidates better than chance?
Method: `.venv/bin/python tools/phase4_ranker.py --data runs/research/summer-5/phase4/m1_candidates_seed7 --out runs/research/summer-5/phase4/ranker_v1`
(seed 0, 8 epochs, MLP 84→128→128→1, Huber loss); train workers 0–11 (4,420 segments, 565,760 candidates), held out 12–15 (1,460 segments).
Result: **PASS.** Median per-segment gain of ranked vs random best-of-16 = **18.8 ms** (bootstrap 95% CI [17.0, 20.5]; mean 28.8 ms); the best
edited candidate is in the ranker's top 16 in **47.3%** of held-out segments (chance 12.5%, 3.8×).
Exploratory diagnostic (not the declared retry, run because the effect was large): the **state-free** ranker (state features zeroed) does as
well or better: median gain 21.1 ms [19.1, 22.5], hit rate 51.5%. So the offline gain comes from an **edit prior**, not from conditioning on the
car's state. Descriptive (all segments, winner rate relative to chance): short flips (≤ 20 ms) 2.2×, small shifts (|Δ| ≤ 5 ms) 1.8×, single edits
1.3×, removals 0.39×; only 3.9% of edited candidates beat the no-edit candidate. M1 inherits Phase 2's bruteforce operators, which are too
coarse for forward search.
Decision: **continue to P4b, with a design question for the user before queueing.** The state-conditioned π passed as declared. But a reviewer will
ask whether a hand-retuned random operator distribution does as well, and whether state conditioning adds anything online. Recommended P4b
arms (to be declared before running): M1 (Phase 2 operators), M1+π (state), M1+π (state-free), and optionally M1 with a hand-set small-edit
operator distribution; 5 seeds each at B = 3×10⁹.
Paper impact: supports that search distillation finds a better proposal distribution than the inherited operators (offline only so far). Weakens
any claim that the proposal model uses state; the paper must report the state-free control.

## 2026-11-05: Interim verification standard for headline times
Phase: 4 | Gate: none (standard change, recorded by user decision, 14:55 UTC)
Question: How are headline times verified while the in-browser path is blocked?
Method: user decision after "In-browser replay through the bridge: blocked". The user will ask the developer about an official replay or
verification route. No other way of getting recordings into the official game is to be tried, and the game's leaderboard or recording network
responses are never to be intercepted or rewritten.
Result: until further notice a headline time means a **full headless replay from t = 0 plus the game's own Verify**, both true. No time may be
called "in-browser verified". CLAUDE.md §5 keeps the in-browser rule, marked pending, with a pointer to this entry.
Decision: continue on this interim standard; revisit when the developer replies.
Paper impact: the paper must state this standard and report the PolyModLoader non-exactness finding. The claims-table notes that say "needs
in-browser replay" stay open.

## 2026-11-05: P4b declaration (amends "Phase 4 declaration"), written before any P4b run
Phase: 4 | Gate: P4b (roadmap Phase 4; critique §7 decision point 4)
Question: Does the learned proposal make M1 more compute-efficient online, is any gain due to state conditioning, and does it beat a
hand-tuned edit distribution?
Method: 4 arms × seeds 8–12, all c = 128, B = 3×10⁹ ticks, 16 threads. No reuse of seeds 2–6. Queue `runs/research/summer-5/phase4/p4b/`, jobs
interleaved by seed. Rankers were frozen before this entry (trained on seed 7 only).
- `m1`: Phase 2 operators.
- `m1-pi`: `--ranker runs/research/summer-5/phase4/ranker_v1/ranker.json` (state-conditioned; the arm declared earlier).
- `m1-pi-statefree`: `--ranker runs/research/summer-5/phase4/ranker_v1_statefree/ranker.json`.
- `m1-small`: `--edit-params small` (hand-set from the P4a descriptive statistics, no model; `SMALL_EDIT_PARAMS` in `tools/polysim/edits.mjs`).

Corrections to the earlier declaration: the mixture is **top 64 + 64 random** edited candidates plus the no-edit candidate, matching plain M1's
1 + 128 (the earlier text said 64 + 63). Segments with no start state (frame 0) use plain random edits.
Addition: every arm runs with `--log-candidates` (`p4b/logs/<job>/`), to collect multi-seed distillation data with a split by seed. Logging was
checked neutral on the new arms (seed 78, c = 8, pool 32, top 4, 1 thread, 1.5×10⁷ ticks, with vs without logging): the 8 completed passes are
identical in both arms; the only difference is where the final aborted π pass stopped (15,081,896 vs 15,044,896 ticks), which comes from the
500 ms wall-clock budget timer, not from logging. Consequence: a run's total ticks overshoot B slightly and non-deterministically.
Rules, each scored per seed pair in the same form as before (≥ 4/5 pairs faster AND median paired difference > 0), by `tools/score_p4b.py`:
- **Primary:** M1+π vs M1.
- **Secondary, declared:** M1+π-statefree vs M1; M1-small vs M1; M1+π vs M1+π-statefree (does state help?); M1+π vs M1-small (does learning
  beat hand-tuning?). All are reported, with no multiplicity spin.
- **Efficiency:** median ticks to first reach 49.765 s and 49.740 s, censored at B, and the ratio to M1 (roadmap: "improvement rate by a
  measured factor").
- **Reported, not gated:** bootstrap CI (10,000 resamples, seed 0), exact Wilcoxon p, `proposer_ms`, wall-clock time.

Smoke (seed 77, c = 128, 3×10⁷ ticks, 1 thread; not evidence): π 49.788 s and small 49.815 s, both verified; proposer 13.8 ms per segment against
about 5.7 s of rollouts per segment. Tests: `tests/test_proposer.mjs`, `tests/test_phase4_ranker.py`, `tests/test_score_p4b.py`.
Decision: continue; run as declared.
Paper impact: none yet.

## 2026-11-05: P4a capacity check declaration (exploratory, offline, GPU): is "state adds nothing" a model-capacity artefact?
Phase: 4 | Gate: none (offline follow-up to P4a; touches neither P4b nor its frozen rankers)
Question: With much larger models trained on the GPU, does state conditioning beat the state-free edit prior on held-out segments?
Method: `tools/phase4_capacity.py`, data `m1_candidates_seed7`. Workers 0–9 train, 10–11 validation (early stopping, patience 5, max 40 epochs),
12–15 test, as in P4a. Grid: {128×2, 512×3, 1024×4} × {state, state-free} × 5 model seeds = 30 fits. Metrics as P4a: top-16 hit rate, median
per-segment gain against random best-of-16. CUDA torch lives in `.venv-gpu` (`.venv` is CPU-only).
Rule, fixed before running: state conditioning **matters offline** only if, at some capacity, state beats state-free on both mean hit rate and mean
median gain, with all 5 paired model seeds in the same direction. Otherwise the P4a reading (edit prior) stands. Offline only: held-out workers share a
run with the training data, so this cannot show online value. P4b's secondary comparison and a seed-held-out repeat on P4b logs remain the real tests.

## 2026-11-05: P4a capacity check result: larger models do not rescue state conditioning. Rule not met
Phase: 4 | Gate: none (exploratory, rule in "P4a capacity check declaration")
Question: With much larger models, does state conditioning beat the state-free edit prior on held-out segments?
Method: as declared; `tools/phase4_capacity.py`, CUDA torch in `.venv-gpu`, 2 × RTX 4090, 30 fits in about 3 min. Outputs
`runs/research/summer-5/phase4/capacity/all_results.json`. Seed 7 logs; test workers 12–15 (1,460 segments).
Result (mean ± SD over 5 model seeds; "better" counts paired seeds where state beats state-free):

| Model | Hit rate, state | Hit rate, state-free | Better | Median gain, state (ms) | Median gain, state-free (ms) | Better |
| --- | --- | --- | --- | --- | --- | --- |
| 128×2 | 0.490 ± 0.010 | 0.518 ± 0.008 | 0/5 | 19.9 ± 0.4 | 21.7 ± 0.2 | 0/5 |
| 512×3 | 0.529 ± 0.013 | 0.526 ± 0.009 | 2/5 | 20.6 ± 0.4 | 21.7 ± 0.1 | 0/5 |
| 1024×4 | 0.533 ± 0.011 | 0.537 ± 0.013 | 2/5 | 20.6 ± 0.4 | 21.8 ± 0.1 | 0/5 |

State-free gain is flat with capacity (21.7–21.8 ms), so the edit prior is saturated by the smallest model. State never wins on median gain in any
of the 15 pairs. Early stopping used validation workers only; the first GPU 1 launch died in a transient CUDA initialisation race and was rerun
unchanged.
Decision: **continue; the rule is not met, so the P4a reading stands: offline, the gain is an edit prior.** P4b's frozen arms are unaffected. The
result covers these 55 features and one run's data, with held-out workers from that same run. It does not show that no state signal exists.
The seed-held-out repeat on P4b logs is the better test.
Paper impact: strengthens "the proposal gain is an edit prior"; weakens any claim of state-conditioned proposals.

## 2026-11-05: SFT prior declaration (offline, GPU): do human demonstrations rank M1's candidates?
Phase: 4 | Gate: none online. The Phase 4 declaration deferred this until P4b passes; the user approved starting early (15:41 UTC), **offline only**.
No online arm runs before P4b reports, and P4b and its frozen rankers are untouched.
Question: Part (b) of the north star asks about a *demonstration-trained* proposer, and ranker_v1 is distilled from search logs. Can a prior trained
only on human laps rank search candidates, does it use state, and does it add anything to distillation?
Method: method-plan §2 SFT. Reference = WR. For each other top-50 human run and each anchor every 100 ms, replay to the anchor (exact finish tick
asserted), align to the WR (skip if > 5 m off the WR line), and take the WR's keys from the aligned index as the base segment and the human's next 1 s as
the target. The per-key differences are expressed in M1's edit grammar (`tools/polysim/human_edits.mjs`), **kept only inside the Phase 2 operator
support** (same shift and flip sizes), so the classifier cannot separate on range alone. Each anchor gives 4 positives (a random subset of the human's
edits, count 1 + Poisson(1) as in Phase 2) and 4 negatives (random Phase 2 edits of the same base). Model: f(state, edit) with the P4b ranker's inputs,
trained by binary cross-entropy (noise-contrastive), so -f ranks candidates. No search data in SFT-only training. Human runs at positions 41–50 are
held out for early stopping. Test: the same 1,460 held-out seed-7 segments (workers 12–15), same metrics as P4a.
Arms, 128×2 (the size of the frozen online ranker), 5 model seeds, each with and without state:
- `sft`: human data only.
- `both`: `sft` body, last layer reset, fine-tuned on workers 0–9 with early stopping on workers 10–11.
- `distill`: the 128×2 rows already measured in the capacity check (same split, seeds and metrics).

Rules, fixed before any data is generated:
- **S1 (prior works):** `sft` with state has mean hit rate ≥ 18.75% and median gain > 0 on all 5 model seeds.
- **S2 (demonstrations supply state information):** `sft` with state beats `sft` state-free on both mean hit rate and mean median gain, 5/5 paired seeds.
- **S3 (prior adds to distillation):** `both` beats `distill` at the same state setting on both means, 5/5 paired seeds.

Decision rule: S1 fails → a demonstration prior does not rank search candidates offline; log it and do not build an online SFT arm. S1 passes but
S2 and S3 fail → it is another edit prior, with no case for extra online arms beyond reporting it. S3 passes → an online SFT arm is justified, to be declared after
P4b reports. Limit: seed 7 candidates only, and the positive/negative mix is not the online candidate distribution.

## 2026-11-05: SFT prior result: human-only prior fails S1; no online SFT arm
Phase: 4 | Gate: S1–S3 as in "SFT prior declaration" (offline, no gate skipped online)
Question: Can a prior trained only on human laps rank M1's candidates, does it use state, and does it add to distillation?
Method: as declared. `node tools/polysim/sft_dataset.mjs --out runs/research/summer-5/phase4/sft/dataset` (seed 0, PolyTrack 0.6.3, physics WASM sha256
d4ef0267…); `.venv-gpu/bin/python tools/phase4_sft.py train` then `score`, 2 × RTX 4090, 20 fits in under 2 min. Outputs `runs/research/summer-5/phase4/sft/`
(`score.json`, `results_*.json`). All 49 runs replayed to their exact finish tick. 24,105 anchors, 1,280 skipped as > 5 m off the WR line, 1,262 with no
in-support edit; 86,252 positives plus 86,252 negatives. Positive ops: 64% flips, 22% removes, 15% shifts. Commit: the one containing this entry.
Result (test = 1,460 held-out segments, chance hit 12.5%; mean over 5 model seeds; distill = capacity-check 128×2):

| Arm | Hit rate | Median gain (ms) | Mean gain (ms) |
| --- | --- | --- | --- |
| sft, state | 14.5% (13.4–15.2) | 2.5 (2.0–2.9) | −6.5 |
| sft, state-free | 10.1% (8.8–11.0) | 0.02 (0.00–0.04) | −21.4 |
| both, state | 47.2% | 19.9 | 29.9 |
| both, state-free | 50.7% | 21.6 | 32.1 |
| distill, state | 49.0% | 19.9 | — |
| distill, state-free | 51.8% | 21.7 | — |

- **S1: FAIL.** Median gain was positive on all 5 seeds, but the mean hit rate is 14.5%, below the 18.75% bar.
- **S2: PASS** (5/5 paired on both metrics). State beats state-free, by small margins, on a prior that failed S1.
- **S3: FAIL** at both state settings. Fine-tuning from the prior does not beat distillation (hit wins 1/5 in both; median gain wins 3/5 and 2/5).

The models did learn their training task: 86% accuracy separating held-out human edits from random edits with state, 79% without. So "looks like a human
difference" is learnable but is not what search rewards. Negative mean gain means the prior prefers some candidates much worse than random picks. A likely but
**untested** reason is that most positives are slower drivers' differences from the WR, with no advantage weighting. Early-stopping epochs hit the 40 cap
for sft state-free (39–40), so that row may be slightly under-trained; it does not affect S1, which is on the state arm, whose stops were 18–30.
Decision: **stop the SFT arm under the declared rule (S1 fails): no online SFT arm.** S2 does not override that. No retry was run; the advantage-weighted variant
goes to the backlog and would need its own declaration. P4b continues unchanged.
Paper impact: weakens part (b) as written: a demonstration-trained proposal as specified does not rank search candidates offline, and search logs are far more
informative than 2.49M human ticks for this purpose. Limits: one encoding of "human difference", one run's candidates, offline only. Human laps still supply
M1's starting lap, and that role is untested here. S2 is the only place state has helped so far; report it as a side observation.

## 2026-11-05: Lap audit: M1 gains before the chaos horizon; bruteforce gains nothing there
Phase: 4 (paper analysis) | Gate: none (exploratory; no rule declared, no search budget used)
Question: Where on the lap do M1 and A0 gain time, and does M1 really escape the chaos horizon?
Method: `node tools/polysim/lap_audit.mjs` on the 13 final laps (M1 c = 128 seeds 1–7, A0 seeds 1–6): fresh process, full replay from t = 0, game Verify,
per-section splits against the WR, distance from the WR line. Output `runs/research/summer-5/paper/lap_audit.json`. Also `tools/paper_figures_search.py`
(figures `m1-vs-a0-gain-vs-ticks.png`, `m1-vs-a0-section-gains.png`) and `tools/make_manifest.py` (`runs/research/summer-5/paper/manifest.json`: game and
result hashes; it also fails if a search source changed since the P4b queue started).
Result:
- **Audit:** 13/13 laps reproduce their reported frames and pass game Verify.
- **Chaos horizon, confirmatory seeds 2–6:** A0's split times through the first six sections (0–34.2 s) equal the WR's on every seed, 0 ms. Its inputs are not always identical there: the first differing frame is 31.4–39.7 s over seeds 1–6, before 34.2 s on seeds 5 and 6, with no time gained in those sections. M1 gains a net **7–32 ms** there (median
  27). Sections 7–9: M1 median 56 ms, A0 41 ms. So about 60% of M1's 44 ms median advantage comes from where A0 gains exactly nothing.
- **Median section gains, seeds 2–6 (ms):** M1 0, 0, 14, 35, −11, −13, 53, 3, 0; A0 0, 0, 0, 0, 0, 0, 20, 18, 4.
- **Trade-off:** across 7 M1 laps, section 4 gain and sections 5–6 gain correlate at r = −0.94. Seed 2 gains 80 ms in section 4, then loses 84 ms in 5–6. Gains
  there are mostly repaid. Cause untested (it may be lookahead myopia).
- **M1 weakness:** median 3 ms in sections 8–9 against A0's 21.5 ms (all seeds). A simple M1-then-bruteforce polish could recover some of that; untested.
- **Headroom:** best per-section gains across all 13 laps sum to 183 ms (49.632 s), but this ignores the coupling. With sections 4–6 as one block, about 125 ms
  (49.690 s). Both are bounds, not predictions.
- **Saturation:** median M1 lap 49.777 (0.5×10⁹), 49.763 (1.5×10⁹), 49.742 (2.5×10⁹), 49.732 s (3×10⁹), last improvements at 1.98–2.98×10⁹ ticks. M1 is budget-limited, while A0 is
  nearly flat after 0.5×10⁹ (49.780 → 49.774 s). M1 c = 128 stays within 3.79 m of the WR line at all times.
- **Provenance gap:** result JSONs record neither commit nor game hashes, against CLAUDE.md §5. The manifest fixes this retrospectively, and seed 1 runs are marked pre-queue.
  Search code gets the fields after the P4b queue ends, because it must not change during the study.
Decision: continue. Component B designed around these findings (`docs/research/component-b.md`, draft declaration, not in force). Two cheap follow-ups go into
`docs/paper/requirements.md`: end-of-lap polish and a small-edit bruteforce baseline.
Paper impact: **supports** "forward search escapes the chaos horizon", now with a direct measurement. Exploratory: the section analysis was not declared in advance, though the
A0 = 0 result needs no statistics, since those split times equal the WR's on every seed. The trade-off weakens any reading of M1's large section gains as net improvement.

## 2026-11-06: P4b result: the distilled proposer does not help online. Primary rule FAILS, all secondary rules FAIL
Phase: 4 | Gate: P4b (roadmap Phase 4 "improves the improvement rate by a measured factor"; critique §7 decision point 4)
Question: Does the learned proposal make M1 more compute-efficient online, is any gain due to state conditioning, and does it beat a hand-tuned edit distribution?
Method: as declared ("P4b declaration"), no deviation. 4 arms × seeds 8–12, c = 128, B = 3×10⁹ ticks, 16 threads. Commit 97cf395 (queue started 3 s after it; `git diff 97cf395 HEAD -- tools/polysim`
shows only new files, `human_edits.mjs`, `lap_audit.mjs`, `sft_dataset.mjs`, no search source). PolyTrack 0.6.3, hashes in `runs/research/summer-5/paper/manifest.json` (retrospective; result JSONs have no
provenance fields yet). Data `runs/research/summer-5/phase4/p4b/`. Scored with `.venv/bin/python tools/score_p4b.py`, used as is.
Result: all 20 jobs finished on attempt 1 with `final_verification.ok` true. All times are headless replay + game Verify; a separate fresh-process audit (`node tools/polysim/lap_audit.mjs`, output
`runs/research/summer-5/paper/lap_audit_p4b.json`) reproduces 20/20 laps at their reported frames, 20/20 game Verify true.

Final lap (s):

| Seed | M1 | M1+π | M1+π-statefree | M1-small |
| --- | --- | --- | --- | --- |
| 8 | 49.736 | 49.745 | 49.758 | 49.741 |
| 9 | 49.741 | 49.745 | 49.730 | 49.731 |
| 10 | 49.741 | 49.742 | 49.742 | 49.734 |
| 11 | 49.721 | 49.736 | 49.733 | 49.754 |
| 12 | 49.734 | 49.745 | 49.731 | 49.728 |
| Median | 49.736 | 49.745 | 49.733 | 49.734 |

Comparisons (rule: first arm faster in ≥ 4/5 pairs AND median paired difference > 0; positive difference = first arm faster):

| Role | Comparison | Faster pairs | Median diff (ms) | Bootstrap 95% CI | Wilcoxon p | Rule |
| --- | --- | --- | --- | --- | --- | --- |
| Primary | M1+π vs M1 | 0/5 | −9 | [−15, −1] | 0.0625 | **FAIL** |
| Secondary | M1+π-statefree vs M1 | 2/5 | −1 | [−22, 11] | 0.625 | **FAIL** |
| Secondary | M1-small vs M1 | 3/5 | +6 | [−33, 10] | 0.8125 | **FAIL** |
| Secondary | M1+π vs M1+π-statefree | 1/5 (1 tie) | −3 | [−15, 13] | 0.375 | **FAIL** |
| Secondary | M1+π vs M1-small | 1/5 | −8 | [−17, 18] | 0.625 | **FAIL** |

The primary comparison is not merely null in direction: M1+π is slower than M1 on all five seeds. p = 0.0625 is the n = 5 floor, and no rule was declared for harm, so this is reported as a direction, not as a test of harm.

Median ticks to first reach a target, censored at B (ratio = M1 ticks / arm ticks, so > 1 means faster than M1):

| Target | M1 | M1+π | M1+π-statefree | M1-small |
| --- | --- | --- | --- | --- |
| 49.765 s | 0.813×10⁹ (0 censored) | 1.196×10⁹, 0.68× (0) | 0.814×10⁹, 1.00× (0) | 1.193×10⁹, 0.68× (0) |
| 49.740 s | 2.390×10⁹ (2 censored) | not reached in the median (4 censored) | 2.378×10⁹, 1.01× (2) | 2.004×10⁹, 1.19× (2) |

Compute: ticks 3.008–3.009×10⁹ on every job, so the budget is matched. Proposer cost 27.6–31.2 ms per segment (M1+π), 28.8–31.3 ms (statefree); total proposer time on seed 8 is 162 s of about 64,000 thread-seconds, so
inference cost does not explain the loss, and the arms are compared in ticks in any case. Wall-clock per arm 5.97 h (M1), 5.92 h (M1+π), 5.98 h (statefree), 5.90 h (small); 23.77 h in total.
New best lap: **49.721 s** (M1 seed 11, plain M1, 94 ms under the 49.815 s WR), replacing 49.723 s (M1 seed 3). It comes from the control arm, so it is no evidence for any learned component.
Decision: **stop the distilled-proposer line as a claimed improvement; critique §7 decision point 4 is not met, so the full ARGO RL loop is not justified by this result.** The Phase 4 gate fails on the declared rule, and M1
stays the reference search. The offline P4a pass did not transfer online. Why it did not is untested here, and the seed-held-out ranker repeat (requirements item 5) is an offline measure, so it cannot reverse this. Any
further design choice is left to the user (`orchestrator/NEEDS_USER.md`). Remaining listed steps that do not depend on the proposer continue.
Paper impact: **weakens** north-star part (b) further. Neither proposer kind helps: the human-only prior failed offline and the search-distilled proposer failed online, at equal ticks. Claim row updated. Note this proposer is
distilled from search logs, not trained on human demonstrations, so the two negatives are separate results. Supports reporting P4a as an offline-only effect that does not predict online gain.

## 2026-11-06: Provenance in result JSONs
Phase: 4 (infrastructure) | Gate: CLAUDE.md §5 reproducibility
Question: Can new results record commit, config, seed, game version and game SHA-256 without changing search?
Method: `tools/polysim/provenance.mjs`, called once in the main thread before workers start; adds a `provenance` field to `search_m1.mjs` and `bruteforce.mjs` reports. Tests `tests/test_provenance.mjs`. `tools/make_manifest.py` loses its P4b-only
"sources unchanged" check, which applied while that study ran, and prefers a report's own commit. Earlier results keep the manifest's retrospective commits.
Result: neutrality, before vs after on the same seed: `search_m1.mjs` (seed 78, c = 8, 1 thread, 1.5×10⁷ ticks) same ticks (15,054,406) and same finished passes; `bruteforce.mjs` (seed 78, 1 thread, 10⁷ ticks) same ticks (10,023,044), same candidate stats and same recording.
The only difference is the added field plus wall-clock times. Simulator files are unchanged, so no fidelity re-run is needed. Commit b3d41dc.
Decision: continue.
Paper impact: none on claims; closes the provenance gap for new results.

## 2026-11-06: E1 declaration: end-of-lap polish of M1's final laps, written before any E1 run
Phase: 4 follow-up (requirements item 3) | Gate: none in critique §7; own rule below
Question: M1 leaves about 18 ms in sections 8–9 against A0 (lap audit, exploratory). Is a short bruteforce polish of M1's final lap a better use of the last ticks than more M1?
Arm: `e1-polish`: `tools/polysim/bruteforce.mjs` with A0's operators and uniform windows, unchanged, from M1 c = 128's verified final lap. One run for each of seeds 2–6, each starting from that seed's lap and using that seed, B = 0.3×10⁹ ticks, 16 threads. Queue `runs/research/summer-5/e1/`.
Control, reused and already known at declaration time: M1's own gain over its last 0.3×10⁹ ticks on the same seeds, from `phase3/study/m1-c128-seed{2..6}.json`: best lap at 2.7×10⁹ minus final lap = 6, 0, 0, 0, 0 ms. This is an equal-tick marginal comparison at no extra compute. Limits: M1's improvements are lumpy, and its last 0.3×10⁹
ticks are not the same as a further 0.3×10⁹ after it, which was not measured. Requirements item 3 asks for reporting at the total budget, so polished laps are reported at 3.3×10⁹.
**Primary rule** (`tools/score_e1.py`, tests `tests/test_score_e1.py`): per seed, polish gain over 0.3×10⁹ ticks against M1's gain over its last 0.3×10⁹ ticks. PASS if polish gains more on ≥ 4/5 seeds AND the median paired difference > 0. Polish cannot lose time (it accepts only faster laps), and the control is mostly 0 ms, so this bar is deliberately modest; a pass shows a positive marginal gain, not that it is large.
Reported, not gated: polish gain per seed and median, bootstrap CI (10,000 resamples, seed 0), exact Wilcoxon p, polished lap at 3.3×10⁹ vs A0 at 3×10⁹ (unequal budget, stated as such, so no pass/fail), section gains from `lap_audit.mjs`.
Kill rule: on FAIL, polish is reported as a negative and not repeated on other seeds. Any polished lap failing replay or Verify goes to `NEEDS_USER.md`. No rerun with a different budget or windows under this declaration.
Tooling: `--base-json` in `bruteforce.mjs` (`tools/polysim/base_lap.mjs`, tests `tests/test_base_lap.mjs`); the default export path gives the same ticks, stats and recording as before (seed 78, 10⁷ ticks). Smoke, not evidence: seed 99, 3×10⁶ ticks, base 49.723 s, verified.
Decision: continue; run as declared.
Paper impact: none yet.

## 2026-11-06: E1 result: end-of-lap polish passes; new best lap 49.691 s
Phase: 4 follow-up (requirements item 3) | Gate: E1's own declared rule
Question: Is a short bruteforce polish of M1's final lap a better use of the last ticks than more M1?
Method: as declared (log "E1 declaration"), 5 jobs in `runs/research/summer-5/e1/`, all finished on attempt 1. `.venv/bin/python tools/score_e1.py` unchanged, output `e1/e1_score.json`. Fresh-process audit `node tools/polysim/lap_audit.mjs`, output `e1/lap_audit_e1.json`.
Seed 2 ran at 71236d9, seeds 3–6 at 5a05eee; the only difference is `tools/score_e1.py`, so the search code is the same. PolyTrack 0.6.3; commit, config, seed and game hashes are in each JSON's `provenance`.
Result: **primary rule PASS.** Polish gains more than M1's last 0.3×10⁹ ticks on 5/5 seeds, median paired difference 10 ms, 95% CI [7, 39], exact Wilcoxon p = 0.0625 (the n = 5 floor). The bar was deliberately modest (declaration), since polish cannot lose time and the control is mostly 0 ms.

| Seed | M1 lap (3×10⁹) | Polished (3.3×10⁹) | Polish gain, ms | M1 gain in last 0.3×10⁹, ms | A0 lap (3×10⁹) | Section 7 / 8 / 9 gain, ms |
| --- | --- | --- | --- | --- | --- | --- |
| 2 | 49.745 | 49.729 | 16 | 6 | 49.771 | −1 / 14 / 3 |
| 3 | 49.723 | 49.716 | 7 | 0 | 49.777 | 1 / 5 / 1 |
| 4 | 49.737 | 49.718 | 19 | 0 | 49.772 | 2 / 14 / 3 |
| 5 | 49.730 | 49.691 | 39 | 0 | 49.774 | 21 / 15 / 3 |
| 6 | 49.732 | 49.722 | 10 | 0 | 49.778 | 5 / 4 / 1 |

Median polish gain 16 ms; median polished lap 49.718 s. Reported, unequal budget and so not a test: polished at 3.3×10⁹ vs A0 at 3×10⁹, faster on 5/5, median 56 ms, CI [42, 83], p = 0.0625.
Sections: polish gains exactly 0 ms in sections 1–6 on every seed, which matches the chaos horizon. Sections 8–9 give a median 17 ms, matching the roughly 18 ms the lap audit said M1 leaves there; section 7 gives a median 2 ms, with seed 5's 21 ms the exception.
Audit: 5/5 polished laps and their 5 M1 parents reproduce at their reported frames in a fresh process, with game Verify true. Seed 5's section gains sum to the full 124 ms under the WR.
Compute: ticks 300.2–300.4×10⁶ per job, wall-clock 385–401 s, about 32.5 min in total.
New best lap: **49.691 s** (seed 5, M1 then polish, 124 ms under the 49.815 s WR), replacing 49.721 s, by headless replay + game Verify, not in-browser. It is the best of the runs, not a typical result, and uses 3.3×10⁹ ticks.
Limits: the control is M1's last 0.3×10⁹ ticks, not a further 0.3×10⁹ after them, and M1's gains are lumpy. So this shows that polish has a positive marginal gain at the end of a run, not that the 3:0.3 split is the best one. No claim about the optimal split is made.
Decision: continue. The pass needs no further E1 run under this declaration. Next is E2.
Paper impact: supports a new claim that forward search and open-loop polish are complementary, with M1 gaining before the horizon and polish after it. The best-lap claim is updated; no earlier comparison changes, since M1 vs A0 stays at equal ticks.
## 2026-11-06: E2 declaration: small-edit bruteforce baseline, written before any E2 run
Phase: 4 follow-up (requirements item 4) | Gate: none in critique §7; own rule below
Question: A0 keeps Phase 2's operators, which P4a found too coarse for forward search. Does M1 still beat bruteforce when bruteforce gets the small operators too? This tests the headline M1-over-bruteforce claim against the baseline-care standard (CLAUDE.md §5).
Arm: `e2-small`: `tools/polysim/bruteforce.mjs --edit-params small` (`SMALL_EDIT_PARAMS`: shift 5 ms, flip 5–20 ms, ops 0.55/0.40/0.05, extra edits Poisson 0.3), otherwise as A0: uniform windows of 100–1500 ms, 300 candidates per window, base = leaderboard position 1 (49.815 s), seeds 2–6, B = 3×10⁹ ticks, 16 threads. Queue `runs/research/summer-5/e2/`, about 6.5 h.
Controls, reused and already known at declaration time, same seeds and budget: M1 c = 128 and A0 from `phase3/study/`. Laps: M1 49.745, 49.723, 49.737, 49.730, 49.732 s; A0 49.771, 49.777, 49.772, 49.774, 49.778 s. The default bruteforce path was checked as below. Limit: `SMALL_EDIT_PARAMS` was set by hand on 2026-11-05 from forward-search statistics, so it is one reasonable retune for bruteforce, not an optimal one. No further retuning under this declaration.
**Primary rule** (`tools/score_e2.py`, tests `tests/test_score_e2.py`): M1's final verified lap is faster than `e2-small`'s in ≥ 4 of 5 seed pairs AND the median paired difference (`e2-small` − M1) > 0. PASS means the headline claim survives the retuned baseline. FAIL means it does not, as stated.
Reported, not gated: per-seed table, medians, bootstrap 95% CI of the median paired difference (10,000 resamples, seed 0), exact Wilcoxon p, `e2-small` vs A0 with the same statistics, and ticks to first reach 49.790 s and 49.765 s, censored at B.
Kill rule: no rerun with other parameters, budget or seeds under this declaration. On FAIL, the paper's headline claim changes, so the outcome goes to `NEEDS_USER.md` before any paper text claims M1 beats bruteforce beyond the inherited operators. Any headline lap failing replay or Verify also goes to `NEEDS_USER.md`.
Tooling: `--edit-params` in `bruteforce.mjs`, `editOverrides` in `tools/polysim/edits.mjs`, tests `tests/test_edit_overrides.mjs`. Default-path check, not evidence: seed 78, 1 thread, 3×10⁶ ticks, old and new code give identical ticks, stats, params, trajectory and recording. Smoke, not evidence: `--edit-params small`, seed 79, 3×10⁶ ticks, no improvement, verified.
Decision: continue; run as declared after E1 is scored.
Paper impact: none yet.

## 2026-11-06: Seed-held-out ranker declaration (offline, GPU), written before any fit
Phase: 4 follow-up (requirements item 5) | Gate: none in critique §7; own rule below. It cannot reverse P4b, which failed online
Question: P4a's state-free reading and hit rates came from workers of one seed-7 run. On a search seed the model never saw, does state conditioning beat the state-free edit prior? And how well do the frozen P4b rankers rank unseen seeds?
Data: `p4b/logs/m1-seed{8..12}` only: about 6,000 segments per seed, each with 128 candidates, scored by M1 without any filter. The `m1-pi*` and `m1-small` logs are excluded, since their candidates are already chosen by a proposer. Only counts and schema were read before this entry.
Method: `tools/phase4_seed_heldout.py`, `.venv-gpu`, outputs `runs/research/summer-5/phase4/seed_heldout/`. Leave one seed out, 5 folds: train on workers 0–13 of the other four seeds, early stopping on their workers 14–15, test on all workers of the held-out seed. Models and training as the capacity check (`capacity.run`): {128×2, 512×3, 1024×4} × {state, state-free} × 3 model seeds × 5 folds = 90 fits. Metrics as P4a: top-16-of-128 hit rate, median per-segment gain against random best-of-16.
**Rule** (`score` in the tool, tests `tests/test_phase4_seed_heldout.py`), as in the capacity check, with the held-out seed as the unit: average over model seeds within each fold. State conditioning **matters offline** only if, at some capacity, state beats state-free on both hit rate and median gain in 5/5 folds. Otherwise the edit-prior reading stands. Ties count as not better.
Reported, not gated: per-fold table; the P4a bars on each arm's fold means (hit ≥ 18.75%, gain > 0); frozen `ranker_v1` and `ranker_v1_statefree` (trained on seed 7) on each seed's whole log, against their P4a results. Any reading of why P4b failed offline-vs-online is exploratory.
Kill rule: no rerun with other features, sizes, splits or logs under this declaration. A job that dies on an environmental cause is rerun unchanged. It runs alongside E2 on one CPU thread per process and touches neither E2 nor `tools/polysim/`.
Decision: continue; run as declared.
Paper impact: none yet.

## 2026-11-06: Seed-held-out ranker result: state conditioning does not help on unseen seeds. Rule not met
Phase: 4 follow-up (requirements item 5) | Gate: own declared rule (log "Seed-held-out ranker declaration"); cannot reverse P4b
Question: On a search seed the model never saw, does state conditioning beat the state-free edit prior? How well do the frozen P4b rankers rank unseen seeds?
Method: as declared, commit 2e3d819, `.venv-gpu`, 90 fits on cuda:0 (folds 8, 9, 10) and cuda:1 (folds 11, 12), 16:27–16:55Z, alongside E2. `tools/phase4_seed_heldout.py score` unchanged, output `runs/research/summer-5/phase4/seed_heldout/seed_heldout_score.json`. The first launch on GPU 1 died in a CUDA driver initialisation race before any fit (`fit_gpu1_attempt1_cuda_init.log`) and was rerun unchanged, as the kill rule allows.
Result: **rule not met.** State does not beat state-free on both metrics in 5/5 folds at any capacity. On median gain it loses in all 15 fold-size pairs. Fold means over 3 model seeds, held-out seeds 8–12:

| Size | Hit rate, state | Hit rate, state-free | Folds state better | Median gain ms, state | Median gain ms, state-free | Folds state better |
| --- | --- | --- | --- | --- | --- | --- |
| 128×2 | 48.5–53.9% | 51.6–56.8% | 0/5 | 19.2–22.1 | 20.3–23.0 | 0/5 |
| 512×3 | 52.2–59.4% | 52.3–57.9% | 2/5 | 19.8–22.5 | 20.4–23.1 | 0/5 |
| 1024×4 | 53.0–59.8% | 52.3–58.5% | 3/5 | 19.9–22.6 | 20.4–23.1 | 0/5 |

Median paired difference, state minus state-free: gain −0.90, −0.63, −0.54 ms; hit rate −2.8, −0.06, +0.73 points. Every arm clears the P4a bars in every fold (hit ≥ 18.75%, gain > 0).
Frozen rankers, reported and not gated, trained on seed 7 and tested on each seed's whole log. `ranker_v1`: hit 44.5–48.4%, gain 18.0–20.7 ms (P4a 47%, 18.8 ms). `ranker_v1_statefree`: hit 48.9–54.1%, gain 20.1–22.5 ms (P4a 51.5%, 21.1 ms). So the P4a figures carry over to unseen seeds, and state-free stays ahead of state on every seed.
Exploratory, not a finding: these numbers make it harder to explain the P4b failure as a ranker that does not generalise across seeds. The filter ranks unseen seeds about as well as it ranked seed 7, and still loses online.
Limits: same features as P4a, offline, M1 segment logs only.
Decision: continue. The edit-prior reading stands, and no rerun under this declaration. P4b stays failed and decision point 4 is unchanged.
Paper impact: removes the "one run" limit on the edit-prior claim. Outline, draft and requirements updated.

## 2026-11-06: E2 result: M1 still beats bruteforce with small edits. Primary rule PASSES
Phase: 4 follow-up (requirements item 4) | Gate: own declared rule (log "E2 declaration"); none in critique §7
Question: Does M1 still beat bruteforce when bruteforce gets the small operators too?
Method: as declared, `tools/polysim/bruteforce.mjs --edit-params small`, seeds 2–6, B = 3×10⁹ ticks, 16 threads, queue `runs/research/summer-5/e2/` (`queue_supervisor.log` ends `QUEUE DONE`, 16:22–22:43Z, wall 6.4 h, 65–93 min per job, later jobs slowed by other users). Provenance: seed 2 commit 8a06f61, seeds 3–6 commit 51693be, all clean trees; `tools/polysim/` is identical between the two commits. `tools/score_e2.py` unchanged, output `runs/research/summer-5/e2/e2_score.json`. No job failed or was rerun. All five laps pass full headless replay from t=0 and game Verify. M1 and A0 are the declared reused controls.
Result: **primary rule PASSES.** M1 faster than `e2-small` in 5/5 pairs, median paired difference (`e2-small` − M1) 49 ms, bootstrap 95% CI [30, 59], exact Wilcoxon p = 0.0625 (the n = 5 floor).

| Seed | M1 s | `e2-small` s | A0 s | `e2-small` − M1 ms | `e2-small` − A0 ms |
| --- | --- | --- | --- | --- | --- |
| 2 | 49.745 | 49.775 | 49.771 | 30 | +4 |
| 3 | 49.723 | 49.782 | 49.777 | 59 | +5 |
| 4 | 49.737 | 49.792 | 49.772 | 55 | +20 |
| 5 | 49.730 | 49.776 | 49.774 | 46 | +2 |
| 6 | 49.732 | 49.781 | 49.778 | 49 | +3 |

Medians: M1 49.732 s, `e2-small` 49.781 s, A0 49.774 s. Reported, not gated: `e2-small` is slower than A0 on 5/5 seeds, median 4 ms, CI [2, 20], p = 0.0625, so the small operators did not help bruteforce. Ticks to 49.790 s: median 3.19×10⁸ with 1 of 5 censored at B (seed 4 ends at 49.792 s). No `e2-small` run reaches 49.765 s within B; M1 does on every seed. Ticks spent: 3.0003–3.0005×10⁹.
Limits: `SMALL_EDIT_PARAMS` was set by hand from forward-search statistics, so this is one reasonable retune, not an optimal bruteforce. The M1 and A0 controls were already known at declaration. Same track, same five seeds. Why small edits lose to A0 was not tested here.
Decision: continue. The rule passed, so the kill rule's `NEEDS_USER.md` step does not apply and there is no rerun under this declaration. Next is Component B.
Paper impact: the headline M1-over-bruteforce claim survives the one declared retune of bruteforce's operators. Outline, draft and requirements updated.

## 2026-11-07: Component B pilot (exploratory, seed 13): works and verifies; no switch pass was faster
Phase: 4 follow-up (requirements item 6) | Gate: none; pilot for critique §7 decision point 3. Exploratory, one seed, never pooled with the study
Question: Does `--archive` run end to end and verify, and what are the switch-pass finish rate, share of ticks in switch passes and cell occupancy (`component-b.md` §5, §8)?
Method: `node tools/polysim/search_m1.mjs --seed 13 --candidates 128 --budget 3e9 --threads 16 --archive runs/research/summer-5/component-b/families.json`, commit a1976da (clean), game 0.6.3, 22:51–00:28Z, wall 5818 s under load from other users. Output `runs/research/summer-5/component-b/pilot/m1-b-seed13.json`, supervisor log ends `QUEUE DONE`. Metrics from the functions in `tools/score_component_b.py`, unchanged. Per-pass deficits were tabulated by hand from the `passes` list.
Result: lap 49.815 → 49.739 s (76 ms), 3.008×10⁹ ticks, `final_verification.ok` true (replay 49.739 s + game Verify). 163 passes: 108 ordinary (75 finished; all 6 faster passes) and 55 switch (33.7%).

| Measure | Pilot | Design expectation |
| --- | --- | --- |
| Switch-pass finish rate | 49/55 (89%) | V2: 18/21 |
| Switch passes faster than the incumbent | **0/55** | Most lose (median transfer cost 176 ms in V2) |
| Median switch-pass deficit (finished) | 35 ms; 10 exact ties, 22 within 5 ms, largest 1677 ms | n/a |
| Share of ticks in switch passes | 16.1% | about 20% |
| Mean switch-pass cost | 8.8×10⁶ ticks; ordinary pass 23.2×10⁶ | near half a lap; measured about 0.38 of an ordinary pass |
| Share of ticks tracing laps | 0.28% | small |
| Cell occupancy | 18/18; 8 elites from search, 10 human | all occupied |
| Elite insertions from search | 17 (15 laps): 11 from ordinary passes, 6 from switch passes | n/a |
| Final lineage | 3 accepted laps, all ordinary; slower-stone gain 0 ms; off-WR share 2/9 | n/a |

Switch passes by section (finished median deficit): section 2, 5 passes, 72 ms; 3, 4, 81 ms; 4, 9, 924 ms; 5, 6, 86 ms; 6, 3, 133 ms; 7, 7, 252 ms; 8, 12, 1.5 ms; 9, 9, 0 ms. Section 1 has only one family, so it has no switch. Sections 8–9 took 21 of 55 passes but only 28×10⁶ ticks. All 10 ties and 20 of the 22 passes within 5 ms are there: those tails are 1.6–5.4 s long and start from the incumbent, so they cost little and move the lap little. The two tails are therefore cheap but unlikely to contribute. That is a reading of one seed, not a tested effect.
Limits: one seed, so 0/55 says nothing about the study outcome. Labels of switch laps that were not inserted are not logged, so how often a switch pass reached its target family is unknown; of the 6 inserted, 3 entered the targeted cell. A 49.739 s lap is not comparable to the `m1` control from one seed.
Decision: continue. The code runs, verifies and measures in line with the design. No parameter is retuned: §5 lets seed 13 inform tuning but does not require it, and the pilot gives no failure to fix. Whether switch passes help is the study's question. The declaration follows unchanged from `component-b.md` §7.
Paper impact: none. Exploratory; not evidence for part (a) or stepping stones.

## 2026-11-07: Component B declaration: line archive and stepping stones, written before any study run
Phase: 4 follow-up (requirements item 6) | Gate: critique §7 decision point 3
Question: Part (a) of the north-star question and the stepping-stone question: does keeping diverse lines improve search over M1, and do initially slower lines contribute to the best lap?
Arms: all c = 128, B = 3×10⁹ ticks, 16 threads, seeds 8–12, base = leaderboard position 1 (49.815 s), `tools/polysim/search_m1.mjs --archive runs/research/summer-5/component-b/families.json` (sha256 97cdcda7…1a94). `m1-b`: full archive. `m1-b-human`: the same plus `--archive-human-only` (human elites, no insertion). `m1`: control, P4b's `m1` runs paired by seed, no rerun. `m1-ab` is dropped: no P4b proposer arm passed. 10 runs, queue `runs/research/summer-5/component-b/study/`, about 12–16 h at current load. Design: `docs/research/component-b.md`, §§3–4 and 6 apply as written.
Already known at declaration: control laps for seeds 8–12 are 49.736, 49.741, 49.741, 49.721, 49.734 s (median 49.736 s; those JSONs predate provenance fields), and the seed 13 pilot above. The rule text below is the draft of `component-b.md` §7, unchanged by the pilot.
**Primary rule** (`tools/score_component_b.py`, unchanged since merge a1976da): `m1-b` vs `m1`: PASS if faster in ≥ 4/5 seed pairs AND median paired difference > 0.
Secondary: `m1-b` vs `m1-b-human` (do search-found elites add?). Reported.
Efficiency: median ticks to 49.740 s and 49.720 s, censored at B, ratio to `m1`.
Stepping stones contribute only if the primary passes AND, in ≥ 3/5 `m1-b` seeds, the final lineage has a slower-stone gain totalling ≥ 10 ms. The threshold is set above M1's seed-to-seed SD (8.2 ms, seeds 2–6). Per-seed values are reported too.
Reported, not gated: bootstrap CI (10,000 resamples, seed 0), exact Wilcoxon p, switch-pass finish rate, share of ticks in switch passes, cell occupancy.
Comparator: critique §7 decision point 3 names bruteforce, but M1 already beats it, so an archive on M1 would pass trivially. This uses the stricter comparator, M1 itself.
Kill rule: if the primary fails, the archive adds nothing over M1 on this track. Log it as a negative result and do not build ARGO, under critique §7 decision point 3. If the primary passes without stepping stones, report the archive gain and say that slower stones were not shown to matter. No rerun with other parameters, budget or seeds under this declaration. Any headline lap failing replay or Verify goes to `NEEDS_USER.md`.
Decision: continue; run as declared.
Paper impact: none yet.

## 2026-11-07: Component B result: the archive passes its primary rule by a small margin; slower stepping stones not shown to matter
Phase: 4 follow-up (requirements item 6) | Gate: critique §7 decision point 3 (stricter comparator M1, as declared)
Question: As declared (log "Component B declaration"): does a line archive improve M1 on Summer 5 at equal ticks, and do initially slower lines contribute to the best lap?
Method: as declared, `tools/polysim/search_m1.mjs --archive runs/research/summer-5/component-b/families.json` (`m1-b`) and the same plus `--archive-human-only` (`m1-b-human`), seeds 8–12, c = 128, B = 3×10⁹ ticks, 16 threads. Queue `runs/research/summer-5/component-b/study/` (`queue_supervisor.log` ends `QUEUE DONE`, 2026-11-07 00:41–14:47Z, 69–107 min per job, slower early runs from other users' load). All 10 JSONs record commit 02d8ed2, dirty false, game 0.6.3 with the game-file SHA-256s, track sha256 6bcbb91e…. No job failed or was rerun. Control `m1` = P4b's `m1` runs, seeds 8–12, reused as declared. Scorer `tools/score_component_b.py` unchanged since 27b8ab1 (merged a1976da), run once with defaults, output `study/component_b_score.json` (sha256 2f9324a1…). All 10 final laps pass full headless replay from t=0 and game Verify.
Result:

| Seed | `m1` (control) | `m1-b` | `m1-b-human` | `m1` − `m1-b` |
| --- | --- | --- | --- | --- |
| 8 | 49.736 | 49.723 | 49.734 | +13 ms |
| 9 | 49.741 | 49.722 | 49.717 | +19 ms |
| 10 | 49.741 | 49.740 | 49.747 | +1 ms |
| 11 | 49.721 | 49.717 | 49.714 | +4 ms |
| 12 | 49.734 | 49.736 | 49.732 | −2 ms |
| Median | 49.736 | 49.723 | 49.732 | +4 ms |

- **Primary (`m1-b` vs `m1`): PASS.** Faster on 4/5 seed pairs, median paired difference 4 ms > 0. Reported, not gated: bootstrap 95% CI [−2, 19] ms, exact Wilcoxon p = 0.1875. The CI includes 0 and the median gain is below M1's seed-to-seed SD (8.2 ms, seeds 2–6), so the rule passes but the effect is small and not separated from noise at n = 5.
- **Secondary (`m1-b` vs `m1-b-human`, reported):** `m1-b` faster on 2/5, median −3 ms, CI [−5, 11], p = 0.8125. Elites found by search did not add over the 10 human elites. Descriptive only, not a declared comparison: `m1-b-human` vs `m1` per seed is +2, +24, −6, +7, +2 ms (4/5, median 2 ms).
- **Stepping stones: do not contribute** under the declared rule. Slower-stone gain in the final lineage per `m1-b` seed: 6, 1, 4, 4, 6 ms; 0/5 seeds reach 10 ms (rule needs 3/5). Of that, human stones 6, 0, 1, 4, 6 ms and search stones 0, 1, 3, 0, 0 ms; ordinary-pass gain 86, 92, 71, 94, 73 ms. `m1-b-human`: 10, 0, 0, 4, 2 ms (1/5 at 10 ms).
- **Efficiency:** median ticks to 49.740 s: `m1` 2.39×10⁹ (2/5 censored), `m1-b` 2.42×10⁹ (0 censored), ratio 0.99×; `m1-b-human` 1.93×10⁹ (1 censored), 1.24×. 49.720 s censored in 5/5 `m1`, 4/5 `m1-b`, 3/5 `m1-b-human` seeds, so no ratio.
- **Archive behaviour:** `m1-b` switch passes 287 (257 finished, 90%), 9 faster than the incumbent; switch tick share 17–25%; cells 18/18 on every seed; 8–10 search elites. `m1-b-human` 275 switch passes (253 finished), 7 faster.
- Wall time `m1-b` 4171–6379 s vs `m1` 4101–4403 s, under different load; not a compute measure (budgets are ticks).
Limits: the control runs are P4b's (an earlier commit and a different time); the tick budget is equal, and `--archive` is off by default, but the controls were not rerun at 02d8ed2. n = 5 sets the Wilcoxon floor at 0.0625. One track. The best study lap (49.714 s) does not beat the E1 best (49.691 s).
Decision: continue, as the declaration fixes. The primary passes, so the kill rule is not triggered and critique §7 decision point 3 is met (against M1, hence also against bruteforce). Stepping stones did not pass, so the paper says slower stones were not shown to matter on this track. ARGO is still not built: decision point 4 failed (P4b). No rerun with other parameters, budget or seeds under this declaration; more seeds for Component B would need a new declaration (left to the user, NEEDS_USER).
Paper impact: part (a) gets weak positive support (the declared rule passes; CI includes 0, below seed SD); the gain is not attributable to search-found elites. Stepping-stone claim: not supported.

## 2026-11-07: Seeds-to-10 declaration: M1 vs A0 bruteforce at n = 10, written before any new run
Phase: 3 headline, strengthened (requirements item 8) | Gate: none in critique §7; own rule below
Question: At n = 5 the exact Wilcoxon floor is p = 0.0625, so the headline "M1 beats compute-matched bruteforce" cannot reach p < 0.05. Does it hold, with p < 0.05, over 10 seed pairs?
Arm (new runs): `a0` on seeds 8–12: `tools/polysim/bruteforce.mjs --export runs/leaderboard/summer-5-top50.json --seed <s> --budget 3e9 --threads 16 --windows uniform`, the exact phase3 A0 command (Phase 2 operators, uniform windows, base = leaderboard position 1, 49.815 s). Queue `runs/research/summer-5/seeds10/`, 5 jobs, about 6.5 h. Seed 7 is not used (its M1 run was Phase 4 data collection), seeds 1 and 13 stay exploratory.
Reused, already known at declaration time: seeds 2–6, M1 c = 128 and A0 from `phase3/study/` (confirmatory set; M1 49.745, 49.723, 49.737, 49.730, 49.732 s; A0 49.771, 49.777, 49.772, 49.774, 49.778 s); seeds 8–12, M1 from the P4b `m1` arm (`phase4/p4b/m1-seed{8..12}.json`, c = 128, B = 3×10⁹, 16 threads, Phase 2 operators, behaviour-neutral candidate logging; laps 49.736, 49.741, 49.741, 49.721, 49.734 s). Limit: the M1 side of all 10 pairs is known before the new A0 runs.
Default-path checks, not evidence (seed 78, 1 thread): M1 at `dc88add` (phase3 study code) and `97cf395` (P4b code), 1.5×10⁷ ticks: identical ticks (15,528,346), trajectory, passes and recording. A0 at `dc88add` and at `e6445a5` (current), 3×10⁶ ticks: identical params, trajectory and recording; candidate count differs by one at the stop boundary (976 vs 975), which also differs between two runs of the old code (976, 975), so it is stop-flag timing, not behaviour. `tools/polysim/bruteforce.mjs` is unchanged since E2's default-path check.
**Primary rule** (`tools/score_seeds10.py`, tests `tests/test_score_seeds10.py`, written before any new run): over the 10 pairs (seeds 2–6 and 8–12), M1's final verified lap is faster than A0's in ≥ 8 of 10 pairs AND the median paired difference (A0 − M1) > 0 AND exact two-sided Wilcoxon signed-rank p < 0.05. PASS means the headline claim holds at n = 10 with p < 0.05.
**Secondary, declared:** seeds 8–12 alone, in the earlier form (≥ 4 of 5 pairs AND median > 0), as a replication on fresh A0 seeds.
Reported, not gated: per-seed table, medians, bootstrap 95% CI of the median paired difference (10,000 resamples, seed 0), ticks to first reach 49.790 s and 49.765 s for both arms (censored at B), A0 ticks and wall time.
Kill rule: no rerun with other parameters, budget or seeds under this declaration. On primary FAIL the headline claim's strength changes, so the outcome goes to `NEEDS_USER.md` before any paper text cites n = 10. Any headline lap failing replay or Verify goes to `NEEDS_USER.md`.
Decision: continue; run as declared.
Paper impact: none yet.

## 2026-11-07: Seeds-to-10 result: M1 beats A0 bruteforce on 10/10 seed pairs, p = 0.002. Primary rule PASSES
Phase: 3 headline, strengthened (requirements item 8) | Gate: none in critique §7; own rule (log "Seeds-to-10 declaration")
Question: As declared: does "M1 beats compute-matched bruteforce" hold with p < 0.05 over 10 seed pairs?
Method: as declared, `tools/polysim/bruteforce.mjs --export runs/leaderboard/summer-5-top50.json --seed <s> --budget 3e9 --threads 16 --windows uniform`, seeds 8–12. Queue `runs/research/summer-5/seeds10/` (`queue_supervisor.log` ends `QUEUE DONE`, 2026-11-07 15:25–21:07Z, 65–75 min per job). All 5 JSONs record commit ac24f35, dirty false, node v24.11.1, game 0.6.3 with game-file SHA-256s, track sha256 6bcbb91e…; no job failed or was rerun; ticks 3.0003–3.0004×10⁹ each. Reused as declared: seeds 2–6 M1 and A0 (`phase3/study/`), seeds 8–12 M1 (`phase4/p4b/m1-seed*.json`). Scorer `tools/score_seeds10.py` unchanged since ac24f35, run once with defaults, output `seeds10/seeds10_score.json` (sha256 cc62246a…). All 5 new A0 final laps pass full headless replay from t=0 (49774, 49774, 49778, 49783, 49774 frames) and game Verify.
Result:

| Seed | M1 | A0 | A0 − M1 |
| --- | --- | --- | --- |
| 2 | 49.745 | 49.771 | +26 ms |
| 3 | 49.723 | 49.777 | +54 ms |
| 4 | 49.737 | 49.772 | +35 ms |
| 5 | 49.730 | 49.774 | +44 ms |
| 6 | 49.732 | 49.778 | +46 ms |
| 8 | 49.736 | 49.774 | +38 ms |
| 9 | 49.741 | 49.774 | +33 ms |
| 10 | 49.741 | 49.778 | +37 ms |
| 11 | 49.721 | 49.783 | +62 ms |
| 12 | 49.734 | 49.774 | +40 ms |
| Median | 49.735 | 49.774 | +39 ms |

- **Primary (n = 10): PASS.** M1 faster in 10/10 pairs (rule ≥ 8), median paired difference 39 ms > 0, exact two-sided Wilcoxon p = 0.00195 < 0.05. Reported: bootstrap 95% CI [35, 49] ms.
- **Secondary (seeds 8–12 only, fresh A0 runs): PASS.** 5/5 pairs, median 38 ms, CI [33, 62], p = 0.0625 (n = 5 floor).
- **Ticks to target (median over 10 seeds, censored at B):** 49.790 s: A0 1.46×10⁸, M1 3.99×10⁸ (none censored); A0 is ahead early, as at n = 5. 49.765 s: M1 1.13×10⁹ (0/10 censored); A0 never reaches it (10/10 censored).
- New A0 laps 49.774–49.783 s match the seeds 2–6 A0 spread (49.771–49.778 s): bruteforce from the WR plateaus near 49.774 s.
- A0 wall time 3882–4519 s per job (not a compute measure).
Limits: the M1 side of all 10 pairs was known before the A0 runs; the M1 seeds 8–12 runs come from P4b (commit 97cf395) and the A0 runs from ac24f35, at different times (default-path checks in the declaration showed identical behaviour). One track. No rerun under this declaration.
Decision: continue. The headline claim now holds at n = 10 with p < 0.05; kill rule not triggered. This was the last tick-runnable item in `requirements.md`; what remains (Summer 1 export, more Component B seeds, framing, decision point 4) is with the user.
Paper impact: headline "M1 beats compute-matched bruteforce" strengthened: 10/10 pairs, median 39 ms, CI [35, 49], p = 0.002 (replaces the n = 5 p = 0.0625 floor as the main statistic; the declared n = 5 confirmatory result stands as reported).

## 2026-11-08: Component B extension declaration: seeds 2–6 added, pooled n = 10, written before any new run
Phase: 4 follow-up (requirements item 6b, user-approved 2026-11-08) | Gate: critique §7 decision point 3 (stricter comparator M1, as in the Component B declaration)
Question: At n = 5 Component B's primary passed narrowly (4/5, median 4 ms, CI [−2, 19], p = 0.19, floor 0.0625). Does the line archive beat M1 with p < 0.05 over 10 seed pairs, and does the gain replicate on fresh seeds?
Arms (new runs): `m1-b` and `m1-b-human` on seeds 2–6, the exact study commands: `tools/polysim/search_m1.mjs --seed <s> --candidates 128 --budget 3e9 --threads 16 --archive runs/research/summer-5/component-b/families.json` (`m1-b`), the same plus `--archive-human-only` (`m1-b-human`). Families file sha256 97cdcda7…1a94, checked unchanged at declaration; base = leaderboard position 1 (49.815 s). 10 jobs, queue `runs/research/summer-5/component-b/seeds2-6/`, about 12–16 h. `tools/polysim/` is unchanged since 02d8ed2 (the study's commit).
Control, reused, no rerun: M1 c = 128 seeds 2–6 from `phase3/study/` (49.745, 49.723, 49.737, 49.730, 49.732 s), which the seeds-to-10 declaration's default-path checks showed matches the current default path; seeds 8–12 pairs are the Component B study's `m1-b`/`m1-b-human` and P4b `m1` runs. Seeds 7 and 13 stay out.
Already known at declaration: the control laps above, and all 5 seeds 8–12 pairs (`m1-b` faster on 4/5, median 4 ms). So the pooled test is a declared extension, not a fresh test; the fresh-seed secondary below is the replication.
**Primary rule** (`tools/score_component_b_n10.py`, tests `tests/test_score_component_b_n10.py`, written before any new run): over 10 pairs (seeds 2–6 and 8–12), `m1-b` faster than `m1` in ≥ 8/10 pairs AND median paired difference (`m1` − `m1-b`) > 0 AND exact two-sided Wilcoxon signed-rank p < 0.05.
**Secondary, declared:** seeds 2–6 alone in the original form (≥ 4/5 faster AND median > 0), as a replication on fresh seeds. `m1-b` vs `m1-b-human` pooled over 10 (do search-found elites add?), reported.
**Stepping stones, pooled:** contribute only if the primary passes AND ≥ 6/10 `m1-b` seeds have a slower-stone lineage gain ≥ 10 ms (same lineage definition as `tools/score_component_b.py`). Per-seed values reported.
Reported, not gated: per-seed table, medians, bootstrap 95% CI of the median paired difference (10,000 resamples, seed 0), ticks to 49.740 and 49.720 s (censored at B), switch-pass stats, wall time.
The seeds 8–12 rule and its result (log "Component B result", `tools/score_component_b.py`) are unchanged.
Kill rule: no rerun with other parameters, budget or seeds under this declaration. Primary FAIL means part (a) is not supported at n = 10: log it as a negative result and put the outcome in `NEEDS_USER.md`. Any headline lap failing replay or Verify goes to `NEEDS_USER.md`.
Decision: continue; run as declared.
Paper impact: none yet.

## 2026-11-08: Component B extension result: the line archive does not beat M1 at n = 10. Primary rule FAILS
Phase: 4 follow-up (requirements item 6b) | Gate: critique §7 decision point 3 (stricter comparator M1), extension declared 2026-11-08 (commit 33a622a)
Question: As declared (log "Component B extension declaration"): over 10 seed pairs (seeds 2–6 new, 8–12 from the study), does the line archive `m1-b` beat M1 with p < 0.05, and does the n = 5 gain replicate on fresh seeds 2–6?
Method: as declared, `tools/polysim/search_m1.mjs --seed <s> --candidates 128 --budget 3e9 --threads 16 --archive runs/research/summer-5/component-b/families.json` (`m1-b`) and the same plus `--archive-human-only` (`m1-b-human`), seeds 2–6. Queue `runs/research/summer-5/component-b/seeds2-6/` (`queue_supervisor.log` ends `QUEUE DONE`, 2026-11-08 09:32–23:08Z); no job failed or was rerun. Families file sha256 97cdcda7…1a94 (unchanged). All 10 JSONs record commit 33a622a, dirty false, game 0.6.3 with the game-file SHA-256s, track sha256 6bcbb91e…. Control M1 c = 128 seeds 2–6 from `phase3/study/` and seeds 8–12 pairs reused as declared. Scorer `tools/score_component_b_n10.py` (committed with the declaration, unchanged), run once with defaults, output `seeds2-6/component_b_n10_score.json` (sha256 30eb8af3…). All 10 new final laps pass full headless replay from t=0 and game Verify.
Result:

| Seed | `m1` (control) | `m1-b` | `m1-b-human` | `m1` − `m1-b` |
| --- | --- | --- | --- | --- |
| 2 | 49.745 | 49.734 | 49.755 | +11 ms |
| 3 | 49.723 | 49.768 | 49.735 | −45 ms |
| 4 | 49.737 | 49.733 | 49.717 | +4 ms |
| 5 | 49.730 | 49.757 | 49.744 | −27 ms |
| 6 | 49.732 | 49.749 | 49.737 | −17 ms |
| 8 | 49.736 | 49.723 | 49.734 | +13 ms |
| 9 | 49.741 | 49.722 | 49.717 | +19 ms |
| 10 | 49.741 | 49.740 | 49.747 | +1 ms |
| 11 | 49.721 | 49.717 | 49.714 | +4 ms |
| 12 | 49.734 | 49.736 | 49.732 | −2 ms |
| Median (n = 10) | 49.735 | 49.735 | 49.7345 | +2.5 ms |

- **Primary (pooled n = 10, `m1-b` vs `m1`): FAIL.** Faster on 6/10 pairs (rule needs ≥ 8), median paired difference +2.5 ms (> 0), bootstrap 95% CI [−17, 11] ms, exact two-sided Wilcoxon p = 1.0 (rule needs < 0.05). Two of the three conditions fail.
- **Secondary, fresh seeds 2–6 (original n = 5 form): FAIL.** `m1-b` faster on 2/5 (needs ≥ 4), median −17 ms, CI [−45, 11], p = 0.3125. The n = 5 study gain does not replicate; on the fresh seeds the archive is slower in the median, and seeds 3 and 5 are the two largest differences in either direction.
- **Secondary, `m1-b` vs `m1-b-human` pooled (reported):** `m1-b` faster on 3/10, median −4.5 ms, CI [−14, 7], p = 0.375. Search-found elites still add nothing over human-only elites.
- **Stepping stones: do not contribute.** The rule needs the primary to pass, which it does not; separately, 1/10 `m1-b` seeds reach a 10 ms slower-stone lineage gain (needs 6/10). Per seed (2–6, 8–12): 3, 0, 0, 12, 0, 6, 1, 4, 4, 6 ms (seed 5's 12 ms is from a search stone); ordinary-pass gain 46–94 ms. `m1-b-human` (not gated): 7, 3, 35, 1, 2, 10, 0, 0, 4, 2 ms; its seed 4 lap (49.717 s) took 35 ms from a slower human stone, the one large stepping-stone case seen, in an arm the rule does not gate.
- **Efficiency (reported):** median ticks to 49.740 s over 10 seeds: `m1` 2.51×10⁹, `m1-b` 2.45×10⁹ (1.02×), `m1-b-human` 2.36×10⁹ (1.06×), 3/10 censored in each arm. 49.720 s censored in 10/10 `m1`, 9/10 `m1-b`, 7/10 `m1-b-human`, so no ratio.
- **Archive behaviour, seeds 2–6:** `m1-b` 273 switch passes (248 finished), 5 faster than the incumbent, switch tick share 17–20%, cells 18/18, 7–10 search elites; `m1-b-human` 269 (252 finished), 9 faster.
- Wall time seeds 2–6: `m1-b` 4680–5728 s, `m1-b-human` 4515–5199 s, vs control 4059–4155 s at an earlier time and load; not a compute measure (budgets are ticks).
- Best new lap 49.717 s (`m1-b-human` seed 4); the overall best stays 49.691 s (E1).
Limits: 5 of the 10 pairs were known at declaration (stated there); controls are reused from earlier commits (`phase3/study/`, P4b), not rerun at 33a622a, at equal tick budget with `--archive` off by default. One track.
Decision: **stop** for part (a) of Component B under this design. As the kill rule fixes: part (a) is not supported at n = 10; this is logged as a negative result, with no rerun under other parameters, budget or seeds. The n = 5 pass (log 2026-11-07) stands as logged but did not replicate, so critique §7 decision point 3 is no longer supported by the pooled evidence; how the paper treats that is a framing choice for the user (NEEDS_USER, with the open framing / decision point 4 item). Stepping stones: not supported.
Paper impact: claim "archive search beats bruteforce per tick" (against M1): weak support → **not supported** at n = 10 (6/10, median 2.5 ms, CI [−17, 11], p = 1.0; fresh-seed replication 2/5, −17 ms). Stepping-stone claim: still not supported. M1 beating A0 bruteforce (10/10, p = 0.002) is unaffected.

## 2026-11-09: Literature review 2 and re-aim of the paper
Phase: post-Phase 4 | Gate: none (direction change approved by the user)
Question: With parts (a), (b) and stepping stones all negative, which direction is novel and testable with this setup?
Method: three web literature sweeps (chaos and shooting in optimisation; game time-trial AI, TAS and benchmarks; learned priors for planners), each checked against `docs/paper/references.md`. New sources are listed in `references.md` under "Added 2026-11-09".
Result:
- **Prior art on our track:** github.com/nickita-khylkouski/polytrack-tas (MIT, not peer-reviewed) is a CI-verified TAS board for all 17 official 0.6.3 tracks. It uses the same kind of headless replay of the official worker and WASM, and its self-test replays 170/170 in-game top-10 runs frame-exact. Summer 5 record 49.577 s, dated 2026-10-26, described as "input search over the official engine": 114 ms faster than our best (49.691 s). It beats the in-game record on all 17 tracks (2.221 s in total). Its in-game WR column includes entries such as "yf savestate", so some top leaderboard laps may be tool-assisted: "exact human demonstrations" is reworded as "top leaderboard laps" unless shown otherwise.
- **Known:** chaos breaks long-horizon optimisation and short windows help (Metz21, PIPPS, Suh22, SHAC); horizons adapted to stiffness in gradient methods (AHAC24); learned proposals for sampling MPC (Sacks23, Power & Berenson 24, Brud25); priors matter most at small search budgets (Grill20, Danihelka22, Snell25).
- **Not found:** a directly measured chaos/predictability horizon in a real game or physics engine shown to decide which gradient-free optimiser wins at equal compute. The name "chaos horizon" is unused. Allocation of gradient-free search compute across time segments by measured sensitivity is not found (partial precedents: AHAC, adaptive-horizon MPC). An online, compute-matched failure of an offline-passing planner proposal is not reported. No compute-matched search vs bruteforce comparison exists for TAS.
Decision: **pivot** (user, 2026-11-09). New north-star question in CLAUDE.md §1: does a directly measured sensitivity horizon predict where open-loop bruteforce fails and forward search succeeds, across tracks; can compute be allocated by it; why do learned proposals fail at high budget. Plan, in order:
1. A1: direct sensitivity profile on Summer 5.
2. Offline gate for sensitivity allocation.
3. Beat-the-best-TAS demonstration from 49.577 s.
4. A2: multi-track generalisation using polytrack-tas recordings as base laps and fidelity checks. The user decided to use them with credit and not to contact the author.
5. Online sensitivity allocation, only if its gate passes.
6. A budget sweep (c = 16, 32) for the learned prior.

One machine (16 cores). Each step is declared in this log before data. Nothing is submitted anywhere: no leaderboard upload, no PR to polytrack-tas.
Paper impact: "Best found lap beats the human WR" stays true but is no longer a contribution; the paper never claims fastest or state of the art. The headline becomes the chaos-horizon measurement and its predictive power. Earlier negatives (P4b, SFT, state-free, Component B, stepping stones) stay as declared, measured results. Working title: "The Chaos Horizon: Measuring Where Open-Loop Search Fails in an Exact Game Simulator".

## 2026-11-09: A1 declaration: direct sensitivity profile of Summer 5, written before the profile run
Phase: chaos-horizon programme, item 9 | Gate: none in critique §7; own rule below
Question: Measured directly by perturbation, is there a chaos horizon along the lap, and does it predict where open-loop bruteforce (A0) finds its accepted improvements?
Method: `tools/polysim/sensitivity.mjs` (tests `tests/test_sensitivity.mjs`) on the WR base lap (leaderboard position 1, 49.815 s, the base of every A0 run), seed 1, 16 threads.
- **Grid:** every 100 ms (t + 1000 + 50 ≤ 49,815, so 488 points).
- **Perturbations per point:** 64 edits from the Phase 2 operators (`EDIT_PARAMS`, the ones A0 and M1 use) inside [t, t + 1 s); 16 one-tick flips (4 keys × offsets 0–3 ms).
- **Rollouts:** each perturbed transcript runs to the finish twice. *Open* replays the unchanged remainder at the same frame numbers, as bruteforce does. *Aligned* uses position-aligned replay of the base lap after the perturbation, the continuation M1 uses. Finish limit is base + 2,000 ms; the checkpoint limit is base crossing + 2,000 ms.
- **Recorded per rollout:** finished, Δfinish, and distance to the base lap at the same frame +0.25/0.5/1/2/3 s after the perturbation ends.
- **Cost:** about 1×10⁹ ticks, under 1 h.
- **Second profile, reported only:** same settings on the 49.691 s lap (`runs/research/summer-5/e1/e1-polish-seed5.json`).

Scorer: `tools/score_sensitivity.py` (tests `tests/test_score_sensitivity.py`), written before the run. Definitions are in its docstring:
- **L_open(t):** share of changed edit rollouts that finish open-loop within ±20 ms.
- **F_open, F_aligned:** finish rates.
- **D_d(t):** median flip distance (aborted counts as ∞).
- **λ(t):** slope of ln D_d per second.
- **h(t):** first offset with D_d ≥ 1 m.

Events: the window starts of all accepted improvements in the 10 A0 runs (seeds 2–6 `phase3/study/`, 8–12 `seeds10/`), 167 events in total. All 10 runs start from 49,815 with windows of 100–1,500 ms. Counts were read before this entry; locations were not analysed beyond the Phase 2 summary (52/53 after 38 s).
- **Primary (P1):** AUC of L_open at the event times against A0's own window-start distribution (uniform start, uniform window length, ties half). PASS if AUC ≥ 0.75 AND the lower end of the 95% cluster-bootstrap CI (resampling A0 seeds, 10,000 resamples, seed 0) > 0.5. With ties, an all-controlled event set against a profile that is uncontrolled in sections 1–6 gives about 0.85–0.9, so 0.75 is a strong but reachable bar.
- **Secondary (S1):** over sections 1–6, F_aligned ≥ 2 × F_open, i.e. feedback continuation rescues edits that the open-loop remainder loses.
- **Reported, not gated:**
    - the per-section table (L, F, P_improve for both modes, median λ, median h, share beyond 3 s, A0 events);
    - Spearman ρ between section L_open and A0's median section gain (lap audit, exploratory);
    - M1's median section gain against median h;
    - the 49.691 s profile.

Already known at declaration: the Phase 2 summary (accepted bruteforce improvements start after 38 s), the lap-audit section gains (A0 0 ms in sections 1–6), event counts per seed. Tool checks run before this entry, rows not analysed: a 3-point smoke run at 45.0–45.2 s (4 edits, 4 flips; thread invariance test) and a 16-point timing run at 5.0–6.5 s (2.0×10⁶ ticks per point; only ticks and wall time read).
Kill rule: if P1 fails, the claim "a directly measured horizon predicts where bruteforce gains" is not supported on Summer 5. Log it, and put the outcome in `NEEDS_USER.md` before A2 starts, since the paper's central claim would change. No rerun with other thresholds, grids or seeds under this declaration.
Decision: continue; run as declared.
Paper impact: none yet.

## 2026-11-09: PolyTAS import and fidelity; D declaration (start from the best known TAS lap), written before any D run
Phase: chaos-horizon programme, item 11 | Gate: none (demonstration, not a comparison)
Import and fidelity (tooling, not evidence):
- `tools/import_tas_runs.py` (tests `tests/test_import_tas_runs.py`) converts the polytrack-tas run files into export-format JSONs. Source: clone of github.com/nickita-khylkouski/polytrack-tas, MIT, cited as PolyTAS. Output in gitignored `runs/tas/<track>.json`, position 1 = fastest. Only its run files (recording strings and claimed frames) are used, not its tools or game copies.
- The repo's first commit is 2026-10-25, before our programme began (2026-11-02). It holds 2–3 accepted runs per track on all 17 tracks, all faster than the in-game record.
- `tools/polysim/tas_fidelity.mjs` replays each recording from t = 0 without savestates and runs the game's Verify. Result: **11/11 recordings on Summer 1–5 finish at exactly their claimed frame and pass Verify** (`runs/tas/fidelity-summer-{1..5}.json`), including Summer 5 at 49,577 and 49,763.
- Smoke, not evidence: M1 (c = 8, 2×10⁶ ticks, 1 thread, seed 99) and bruteforce polish load the 49.577 s lap from `runs/tas/summer-5.json` and re-verify it unchanged.

Question: Starting from the best known TAS lap (PolyTAS, 49.577 s), can forward search plus end-of-lap polish find a verified faster lap at our standard budget? And does the chaos horizon still show near the optimum?
Arms: `m1` = `tools/polysim/search_m1.mjs --export runs/tas/summer-5.json --base 1 --candidates 128 --budget 3e9 --threads 16`, seeds 2–6. Then `polish` = `tools/polysim/bruteforce.mjs --base-json <that seed's m1 JSON> --budget 3e8 --windows uniform`, as in E1. Queue `runs/research/summer-5/tas-start/` (10 jobs, about 6.5 h), plus a reported A1 profile of the 49.577 s lap (A1 settings, seed 1). The queue starts when A1 ends.
Declared outcome (no pass/fail; a demonstration, not a paired comparison): the number of seeds whose verified lap at 3.3×10⁹ ticks is faster than 49,577, the best such lap, the M1-only number at 3×10⁹, and the section gains against 49.577 s (`lap_audit.mjs --export runs/tas/summer-5.json`). Zero improving seeds is reported as such: forward search did not improve the best known lap at this budget.
Rules: any faster lap must pass a fresh-process replay and game Verify before it is mentioned. Results stay local. Nothing is submitted to the leaderboard or to polytrack-tas.
Decision: continue; run as declared.
Paper impact: none yet.

## 2026-11-09: Allocation gate declaration (item 10, offline), written before the A1 profile is read
Phase: chaos-horizon programme, item 10 | Gate: decides whether `m1-σ` (item 13) is built
Question: Is there value in reallocating M1's candidates across the lap, and does the measured sensitivity profile capture it?
Method: `tools/score_alloc.py` (tests `tests/test_score_alloc.py`), offline and CPU-only.
- **Data:** M1 candidate logs of P4b `m1` seeds 8–12 (`phase4/p4b/logs/m1-seed{8..12}`) and the seed 7 logged run (`phase4/m1_candidates_seed7`). These are the logs used in P4a, P4b and the held-out repeat; their per-position gains were not analysed before this entry. Only 1 s segments starting on whole seconds with 128 candidates plus the base are used.
- **Per segment:** improvement of each candidate = max(0, base lookahead score − candidate score). E_k is the exact expected best improvement of k of the 128 candidates, drawn without replacement. G_i(k) is the mean over segments at position i (s0 = 1000·i).
- **Budget:** fixed at a mean of k = 64 per position, each k_i in [16, 128]. The logs give 128 candidates, so no extrapolation is needed.
- **Three allocations:**
    - *uniform:* k_i = 64;
    - *oracle:* greedy on G, in-sample, an upper bound;
    - *σ:* k_i ∝ w_i = (wins + 1)/(n + 2), where wins are A1 aligned edit rollouts in that second that finish faster than the WR and n those that changed the transcript, clipped and rescaled by bisection.
- Values are per-pass sums of G_i(k_i), in lookahead-score ms, a proxy for lap time.

**Gate:** PASS if oracle − uniform ≥ 8.2 ms (M1 seed SD, seeds 2–6) AND σ − uniform ≥ 0.5 × (oracle − uniform). Reported: Spearman ρ between w_i and G_i(128), both allocations, and segments per position.
Kill rule: on FAIL, `m1-σ` is not built; log it as a negative. If the oracle part fails, reallocating candidates across the lap is not worth it at this budget. If only σ fails, the sensitivity profile does not locate the value. No other weight function, budget or bound is tried under this declaration.
Limits: lookahead scores are not lap times; the logs come from evolving best laps, while the A1 profile is of the WR lap; the oracle is in-sample.
Decision: continue; score after A1 finishes (A1's own P1 scoring is independent).
Paper impact: none yet.

## 2026-11-09: All 17 tracks captured; PolyTAS fidelity 37/37; A2 declaration (multi-track generalisation), written before any A2 run
Phase: chaos-horizon programme, item 12 | Gate: own rule below; runs only if A1's P1 passes (A1 kill rule)
Tooling (not evidence):
- `tools/polysim/capture_tracks.py` now covers all 17 official tracks and never overwrites cached files. A re-capture of `init.json` and Summer 1–5 was byte-identical, so earlier provenance hashes stand; Summer 6–7, Winter 1–5 and Desert 1–5 were added.
- `tools/polysim/tas_fidelity.mjs` on every PolyTAS recording: **37/37 recordings on 17/17 tracks finish at exactly their claimed frame and pass the game's Verify** (`runs/tas/fidelity-*.json`). The simulator is exact on every official track, and track labels are right, since a recording does not finish on the wrong track.

Question: Does the Summer 5 picture hold on other tracks? (a) Does M1 beat compute-matched bruteforce? (b) Does the measured profile predict where bruteforce gains? (c) Does the share of the lap before the horizon go with M1's advantage?
Tracks, fixed by rule before any A2 data: the four tracks other than Summer 5 with the largest gap between their slowest and fastest PolyTAS run. These are winter-3 (159 ms), winter-5 (158), desert-1 (130) and summer-7 (100). Lap lengths are 18–34 s.
Base lap: the slowest PolyTAS run of each track, for the most headroom: winter-3 position 2 (34.378 s), winter-5 position 3 (18.306 s), desert-1 position 2 (25.139 s), summer-7 position 3 (31.129 s).
Arms, seeds 2–6, budget per track B = 3×10⁹ × base / 49,815, rounded to 10⁷:
- **Budgets:** winter-3 2.07×10⁹; winter-5 1.10×10⁹; desert-1 1.51×10⁹; summer-7 1.87×10⁹.
- **A0:** `bruteforce.mjs --export runs/tas/<t>.json --track <t> --base <pos> --windows uniform`, unchanged Phase 2 operators.
- **M1:** `search_m1.mjs` with the same base, c = 128, unchanged `M1_PARAMS` (tuned on Summer 5 and not retuned).
- **Profile:** an A1 sensitivity profile per base lap, with A1's settings.

Queue: `runs/research/multitrack/` (44 jobs, about 25 h), after D.
Scorer: `tools/score_multitrack.py` (tests `tests/test_score_multitrack.py`), written before the runs.
- **Primary:** per track, M1 faster than A0 in ≥ 4/5 pairs AND median > 0; PASS on ≥ 3 of 4 tracks.
- **Secondary:** A1's P1 (AUC ≥ 0.75, CI lower > 0.5) per track, using that track's A0 accepted edits; PASS on ≥ 3 of 4.
- **Reported:**
    - per-track CI and Wilcoxon p;
    - Spearman ρ over 5 tracks (these 4 plus Summer 5 seeds 2–6) between the pre-horizon fraction (share of grid points with L_open < 0.05) and M1's median advantage per second of lap.
Kill rule: no rerun with other tracks, budgets, bases or seeds under this declaration. On primary FAIL the headline "forward search beats bruteforce" is limited to Summer 5; that goes to `NEEDS_USER.md` before paper text generalises. Any reported lap must pass replay and Verify.
Decision: continue; queue after D, only if A1 P1 passes.
Paper impact: none yet.

## 2026-11-09: C-sweep declaration (item 14): does the learned prior help at small search budgets? Written before any run
Phase: chaos-horizon programme, item 14 (cut first if compute runs short) | Gate: own rule below
Question: The literature (Grill20, Danihelka22, Snell25) predicts priors matter most when search is small. P4b tested the distilled ranker only at c = 128, where it lost (0/5, median −9 ms). Does it help at c = 16 or 32?
Arms: seeds 8–12, B = 3×10⁹ ticks, 16 threads, base WR position 1, 20 runs, queue `runs/research/summer-5/csweep/` (about 23 h, after A2 and any `m1-σ` run).
- `m1-c16` / `m1-c32`: `search_m1.mjs --candidates <c>`.
- `m1-pi-c16` / `m1-pi-c32`: the same plus `--ranker runs/research/summer-5/phase4/ranker_v1/ranker.json --pool 512 --top <c/2>`. This keeps P4b's 50% ranked / 50% random mixture; the ranker is unchanged and not retrained.
- c = 128 is P4b (`phase4/p4b/m1-*`, `m1-pi-*`), already known.

Scorer: `tools/score_csweep.py` (tests `tests/test_score_csweep.py`).
- **Primary:** `m1-pi-c16` faster than `m1-c16` in ≥ 4/5 pairs AND median > 0.
- **Secondary:** the same at c = 32.
- **Reported:** CI, Wilcoxon p, the trend of the median difference over c = 16, 32, 128, and plain M1's lap at each c (M1's own budget scaling).

Kill rule: no rerun with other mixtures, pools or seeds. A PASS supports "the prior helps only at small budgets". A FAIL at both c strengthens the P4b negative: the distilled prior does not help at any tested budget.
Decision: continue; queue as above.
Paper impact: none yet.

## 2026-11-09: A1 result: declared primary and secondary FAIL; the profile itself shows a sharp horizon (exploratory)
Phase: chaos-horizon programme, item 9 | Gate: A1 declaration (P1, S1)
Question: as declared ("A1 declaration").
Method: as declared. `node tools/polysim/sensitivity.mjs --seed 1 --threads 16 --out runs/research/summer-5/a1/wr.json`, commit 0e51505: 488 points, 0.95×10⁹ ticks, 1,777 s. Scored once: `tools/score_sensitivity.py` → `runs/research/summer-5/a1/score.json`, events = 167 accepted A0 edits from 10 seeds.
Result (declared):
- **P1 FAIL:** AUC 0.665, 95% cluster-bootstrap CI [0.642, 0.684] (bar 0.75 AND CI lower > 0.5; the CI part holds, the AUC part fails).
- **S1 FAIL:** over sections 1–6, F_open 0.092 and F_aligned 0.092 (ratio 1.00, bar 2). Position-aligned replay of the base lap rescues no edit that the open-loop remainder loses. This agrees with V1, where only rolling repair rescued pre-horizon edits.
- **Reported:** Spearman ρ between section L_open and A0 section gain = 0.44. λ is about 0.8–1.0 s⁻¹ in sections 1–8 (1.2 in 7, 1.8 in 9, which has 5 points). h(t), the first flip offset where the median distance reaches 1 m, is mostly beyond 3 s. The 1 m bar is too coarse for one-tick flips.

| Section | Points | L_open | F_open | F_aligned | P_improve (open) | Median λ (s⁻¹) | A0 events |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 77 | 0.094 | 0.094 | 0.094 | 0 | 0.84 | 0 |
| 2 | 56 | 0.005 | 0.005 | 0.005 | 0 | 0.96 | 0 |
| 3 | 41 | 0.005 | 0.005 | 0.005 | 0 | 0.90 | 0 |
| 4 | 59 | 0.179 | 0.178 | 0.178 | 0 | 0.82 | 0 |
| 5 | 32 | 0.030 | 0.030 | 0.030 | 0 | 1.02 | 0 |
| 6 | 78 | 0.160 | 0.161 | 0.160 | 0.001 | 0.91 | 6 |
| 7 | 102 | 0.036 | 0.051 | 0.063 | 0.009 | 1.20 | 121 |
| 8 | 38 | 0.321 | 0.640 | 0.671 | 0.001 | 0.81 | 40 |
| 9 | 5 | 0.812 | 0.997 | 0.994 | 0 | 1.76 | 0 |

Why P1 failed: L_open counts edits with no physical effect (Δ = 0, e.g. a key change that does nothing at that moment) as "controlled". Those are 9–18% of edits in sections 1, 4 and 6, and they inflate L_open exactly where A0 finds nothing. The declared statistic measured "no effect or small effect", not "an effect that survives".
**Exploratory, defined after seeing the data, not a test:** open-loop edits that change the outcome (Δ ≠ 0) and still finish:

| Section | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Finish with Δ ≠ 0 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.2% | 3.6% | 49% | 65% |

There are about 16,800 changed edits in sections 1–5, and none whose effect survives to the finish. With that statistic, the AUC at A0's accepted edits is 0.84. Because local λ is roughly flat, the horizon looks set by the remaining lap time over which a perturbation grows, rather than by locally higher chaos. That is a hypothesis for a new declaration, not a finding.
Decision: per the kill rule, the declared claim "a directly measured horizon predicts where bruteforce gains" is **not supported as declared** on Summer 5, with no rerun under this declaration. A2 is held and the outcome goes to `NEEDS_USER.md`. D runs as declared (independent of P1). The allocation gate (item 10) uses the profile as declared and is scored as declared.
Paper impact: the claim row "directly measured sensitivity horizon predicts where open-loop bruteforce gains" → declared test failed. The profile is strong descriptive evidence for the chaos horizon (0/16,800 surviving effective edits before section 6), reported as exploratory. Any predictive claim needs a new declaration with the survival statistic, tested on fresh data (other tracks or the 49.691 / 49.577 s laps).

## 2026-11-09: Allocation gate result (item 10): PASS, narrowly
Phase: chaos-horizon programme, item 10 | Gate: "Allocation gate declaration"
Question: as declared.
Method: as declared. `tools/score_alloc.py --profile runs/research/summer-5/a1/wr.json` on `phase4/p4b/logs/m1-seed{8..12}` and `phase4/m1_candidates_seed7` → `runs/research/summer-5/a1/alloc_score.json`. That covers 51 positions (0–50 s) and 133–785 segments per position. Before the run, `expected_best` was vectorised (precomputed best-of-k weight matrix; identical maths, enumeration test unchanged and passing).
Result (lookahead-score ms per pass at a mean of 64 candidates per position):
- **Values:** uniform 3,145.8, oracle 3,572.9, σ 3,364.7.
- **Oracle gain** = 427.1 (bar ≥ 8.2): passes. Reallocating candidates across the lap is worth a lot in this proxy. The proxy includes the 100 ms/m line penalty, so its scale is not lap time.
- **σ gain** = 218.9 = **51.3% of the oracle** (bar ≥ 50%): passes, by 1.3 points.
- **Reported:** Spearman ρ(w_i, G_i(128)) = 0.29.
- **Where the budget goes:** σ puts the maximum (128) at seconds 32, 38–44 and 49–50, 94 at second 34, and about 47 elsewhere. The oracle puts the maximum at seconds 18–24 and 41–44, high values over 31–40, and the minimum (16) over 0–12 and at 49–50.

So the A1 profile captures about half the in-sample value. It misses the oracle's 18–24 s block, which lies before the measured horizon: M1's pre-horizon gains (lap audit, section 4) that open-loop rollouts cannot see.
Decision: **continue**: the gate passes, so item 13 (`m1-σ` online) is built under its own declaration. The margin is small, the proxy is not lap time, and the oracle is in-sample, so the online test decides.
Paper impact: none yet (offline gate only).

## 2026-11-09: A1b declaration (survival statistic, tested on fresh tracks); A2 secondary amended before any A2 data
Phase: chaos-horizon programme, items 9 and 12 | Gate: own rule below. User decision 2026-11-09: "New declaration, then A2".
Question: Does the survival form of the horizon (effective edits that still finish open-loop) predict where bruteforce gains, on tracks whose data does not exist yet? And does the horizon sit at a similar remaining lap time across tracks?
Statistic, defined post hoc on Summer 5 (log "A1 result"), now fixed:
- S_open(t) = share of changed edit rollouts that finish open-loop with Δ ≠ 0.
- Horizon = remaining lap time at the first grid t whose next 2 s of points average S_open ≥ 5% (`score_sensitivity.horizon_remaining_s`).
- Summer 5 values, already known and not evidence: AUC 0.84; horizon 9.3 s remaining (t* = 40.5 s).

Test data, all not yet generated: the four A2 tracks (winter-3, winter-5, desert-1, summer-7), each with its A1 profile and 5 A0 runs, as in "A2 declaration".
Rules (`tools/score_multitrack.py`, `score_sensitivity.score_survival`, tests updated):
- **A1b-1 (replaces A2's secondary):** per track, AUC of S_open at A0's accepted window starts ≥ 0.75 AND 95% cluster-bootstrap CI lower > 0.5; PASS on ≥ 3 of 4 tracks.
- **A1b-2 (horizon location):** the horizon lies within ±50% of 9.3 s remaining (4.66–13.97 s); PASS on ≥ 3 of 4 tracks. The tracks are 18–34 s long, so this says the horizon is a remaining-time property, not a fraction of the lap. On winter-5 (18.3 s) it predicts a horizon near mid-lap.
- **Unchanged:** A2's primary (M1 vs A0, ≥ 4/5 on ≥ 3/4 tracks). The old A1 statistic is reported only.
- **Reported:** horizons of the 49.691 s (M1) and 49.577 s (PolyTAS) Summer 5 profiles. They have no A0 events, so no AUC.

Kill rule: no other threshold, window or statistic under this declaration. If A1b-1 fails, the predictive claim is dropped and the paper reports the horizon descriptively. If A1b-2 fails, the paper does not claim a track-independent horizon.
Decision: continue. A2 is released; it runs after D.
Paper impact: none yet.

## 2026-11-09: m1-σ declaration (item 13): sensitivity-allocated forward search, written before any run
Phase: chaos-horizon programme, item 13 | Gate: allocation gate passed (log). User decision 2026-11-09: cheap profile, fully charged.
Question: At equal simulator ticks, including the cost of measuring sensitivity, does allocating M1's candidates across the lap by a measured sensitivity profile beat plain M1?
Method (code merged as b0360d8 before D's first job, so D, A2 and this study run on the same code):
- `search_m1.mjs --alloc <file>` sets per-second candidate counts; the default path is identical (seed 78, c = 128, 1.5×10⁷ ticks: same ticks 15,528,346, trajectory, passes, stats and recording).
- Per seed, the cheap profile is `sensitivity.mjs --modes aligned --edits 16 --flips 0 --seed <s>`, on the base lap; on Summer 5 it costs about 0.086×10⁹ ticks (2.9% of B), measured with seed 99.
- `tools/make_alloc.py` applies the gate's weight function, w = (wins + 1)/(n + 2), where wins are aligned edits that finish faster than the base. Seconds without profile points get w = 0.5, as in the gate. Counts are proportional and clipped to [32, 256] with mean 128, the gate's [16, 128] at mean 64 scaled.
- The profile's ticks are added to the run's tick counter at start, so total ticks including the profile equal B.
- Smoke, not evidence: seed 77, B = 10⁸, arm `m1-c128-sigma`, charged 86,373,320 ticks, verified. The seed-99 allocation is 109–113 in most seconds and 218–256 at seconds 38–39, 41–44 and 49.

Arms:
- **Summer 5:** `m1-sigma`, seeds 2–6 and 8–12, B = 3×10⁹, base WR position 1.
- **winter-3** (secondary): seeds 2–6, base PolyTAS position 2, B = 2.07×10⁹, as in A2.
- **Controls, reused:** plain M1 c = 128, seeds 2–6 `phase3/study/`, 8–12 `phase4/p4b/m1-*` (laps 49.745, .723, .737, .730, .732, .736, .741, .741, .721, .734 s, known), and A2's winter-3 M1 runs (not yet run).

Queue `runs/research/summer-5/m1sigma/` (45 jobs: profile, alloc, search per seed; about 18 h), after A2.
Scorer `tools/score_m1sigma.py` (tests `tests/test_score_m1sigma.py`):
- **Primary:** Summer 5, m1-σ faster than M1 in ≥ 8/10 pairs AND median > 0 AND exact Wilcoxon p < 0.05.
- **Secondary:** winter-3, ≥ 4/5 AND median > 0.
- **Reported:** CI, profile ticks per run, allocations.

Kill rule: no other weights, bounds, profile size or budget under this declaration. On primary FAIL the method claim is dropped and the paper reports sensitivity-allocated search as a negative (the gate passed offline; the online test did not). Any reported lap must pass replay and Verify.
Limits: the controls ran at earlier commits (default path shown identical); the profile is of the base lap, not of later best laps.
Decision: continue; queue after A2.
Paper impact: none yet.

## 2026-11-09: D result: forward search and polish do not improve the best known TAS lap (0/5 seeds)
Phase: chaos-horizon programme, item 11 | Gate: none (demonstration, as declared)
Question: as declared ("PolyTAS import and fidelity; D declaration").
Method: as declared, queue `runs/research/summer-5/tas-start/` (11 jobs, QUEUE DONE 13:35Z), code b0360d8 (default M1 path, no `--alloc`). Base = PolyTAS position 1 in `runs/tas/summer-5.json` (49,577 frames). M1 c = 128, B = 3×10⁹, seeds 2–6 (68–72 min each), then bruteforce polish B = 3×10⁸ uniform windows (6–7 min each). Plus the reported A1 profile of the 49.577 s lap (A1 settings, seed 1): 486 points, 0.91×10⁹ ticks, 1,452 s.
Result (declared outcome):
- **Seeds with a verified lap faster than 49,577 at 3.3×10⁹ ticks: 0/5.** Every final lap is 49,577 frames (fresh replay 49,577 and game Verify true on all 10 final laps). Best lap: 49.577 s, unchanged.
- **M1-only at 3×10⁹: 0/5** improving seeds (improvement 0 ms on every seed). Polish adds 0 ms on every seed.
- **Section gains against 49.577 s:** none to audit. `lap_audit.mjs` is declared for laps faster than 49,577 and there are none.
- **Reported (A1b names this profile):** survival horizon of the 49.577 s lap = 6.98 s remaining (t* = 42.6 s), by `score_sensitivity.horizon_remaining_s`. For comparison, also already reported or known: 49.691 s (M1) profile 7.69 s, 49.815 s (WR) profile 9.32 s. No A0 events on this lap, so no AUC.
Forward search did not improve the best known lap at this budget. The measured horizon is present near the optimum but starts later in absolute terms (about 7 s remaining rather than 9 s) on the faster laps. That is a descriptive observation from three profiles of one track, not a test.
Decision: continue. D is complete as declared. A2 (`runs/research/multitrack/`, 44 jobs) started 13:37Z per the queue order.
Paper impact: claim "forward search finds gains beyond the best known TAS lap" → not supported (0/5 at 3.3×10⁹ ticks). Results stay local; PolyTAS is credited for the base lap.

## 2026-11-09: Lap-quality horizon declaration (item 15): does the horizon move with lap quality, and is it a constant divergence budget?
Phase: chaos-horizon programme, item 15 | Gate: own rules below. User decision 2026-11-09 ("yes do that"), after D showed the horizon moving with lap time on three profiles.
Question: On one track, does the horizon sit at more remaining lap time on slower laps? And is it explained by a fixed number of divergence e-folds (horizon = constant / λ)? Motivation: the three Summer 5 profiles seen so far (not evidence, reused only as a reported pool) give R = 9.32 / 7.69 / 6.98 s remaining for laps of 49.815 / 49.691 / 49.577 s, with median λ = 0.92 / 0.93 / 1.27 s⁻¹ and E = λR = 8.56 / 7.12 / 8.89.
Laps, fixed by rule, none profiled before: Summer 5 leaderboard top-50 positions 2, 5, 8, …, 50 (17 laps, 49.872–50.508 s; 50/50 fidelity) and PolyTAS Summer 5 position 2 (49.763 s). 18 laps. They take different lines, so this tests lap quality across lines, not along one line.
Method: `tools/polysim/sensitivity.mjs` with the A1 settings (grid 100 ms, 64 edits, 16 flips, window 1 s, seed 1) and `--modes open`. A check on WR points t = 41.0–41.1 s (2 threads) gave rows identical to the open rows of `a1/wr.json`, so open-only gives the same horizon and λ inputs at about half the cost. Queue `runs/research/summer-5/lapquality/` (queue.txt sha256 5787e8c2…, 18 jobs, about 12–15 min each, about 4–5 h). Runs after m1-σ and before the C-sweep.
Statistics (`tools/score_lapquality.py`, tests `tests/test_score_lapquality.py`):
- R = `score_sensitivity.horizon_remaining_s` (0 if survival never reaches 5%); λ = median per-point divergence rate over the lap (`point_metrics` "lambda"); E = λR.
- **H1 (primary):** Spearman ρ(lap frames, R) ≥ 0.5 AND one-sided permutation p < 0.05 (100,000 permutations, seed 0), over the 18 new laps.
- **H2 (mechanism, tested only if H1 passes):** CV(E) < CV(R) AND CV(E) ≤ 0.25, so a fixed divergence budget explains the horizon better than remaining time alone.
- **Reported:** ρ(frames, λ); the same statistics pooled with the three earlier profiles (n = 21).
Kill rule: no other laps, settings or statistics under this declaration. If H1 fails, the D trend is not claimed as general, and the paper says the horizon sits at roughly constant remaining time across laps (which A1b-2 tests across tracks). If H1 passes and H2 fails, the paper says the horizon tracks lap quality, with no mechanism claimed.
Decision: continue; queued after m1-σ.
Paper impact: none yet.

## 2026-11-10: A2 and A1b result: M1 beats bruteforce on 1 of 4 further tracks (primary FAILS); survival AUC FAILS; horizon location PASSES (4/4)
Phase: chaos-horizon programme, item 12 (with A1b) | Gate: A2 primary, A1b-1, A1b-2 as declared
Question: as declared ("A2 declaration"; "A1b declaration").
Method: queue `runs/research/multitrack/` (44 jobs, 13:37Z 2026-11-09 to QUEUE DONE 18:17Z 2026-11-10), code 943105b (search code b0360d8, default M1 path). Scorer `tools/score_multitrack.py --summer5-advantage-ms 44` at 943105b, unchanged since declaration; output `runs/research/multitrack/score.json`. All 40 final laps pass fresh headless replay and game Verify (`final_verification` true). Ticks: A0 at B; M1 overshoots B by 0.4–0.7% (last pass finishes), as on Summer 5.
Result (declared outcomes):
- **Primary (M1 vs A0, ≥ 4/5 AND median > 0, on ≥ 3/4 tracks): FAIL, 1/4 tracks.**
    - winter-3 (base 34.378 s, B = 2.07×10⁹): 2/5 faster, diffs 0, 0, 8, 5, 0 ms, median 0, CI [0, 8], p = 0.5. A0 0 ms on all seeds; M1 34.370 and 34.373 s on seeds 4, 5.
    - winter-5 (18.306 s, 1.10×10⁹): 0/5, both arms 0 ms on every seed.
    - desert-1 (25.139 s, 1.51×10⁹): **5/5**, diffs 21, 24, 33, 36, 69 ms, median 33, CI [21, 69], p = 0.0625 (n = 5 floor). A0 0–16 ms; M1 24–79 ms, best 25.060 s (seed 6).
    - summer-7 (31.129 s, 1.87×10⁹): 0/5, both arms 0 ms on every seed (A0 seed 2: 0 of 259,412 candidates finished faster).
- **A1b-1 (survival AUC ≥ 0.75, CI lower > 0.5, on ≥ 3/4): FAIL, 1/4.** desert-1 AUC 0.790 [0.782, 0.792], 16 events, PASS. winter-3, winter-5 and summer-7 have 0 A0 accepted edits, so the AUC is undefined and the track fails as scored.
- **A1b-2 (horizon within 4.66–13.97 s remaining, on ≥ 3/4): PASS, 4/4.** Horizons: winter-3 7.98 s, winter-5 6.21 s, desert-1 6.24 s, summer-7 5.43 s remaining. With Summer 5 (9.32, 7.69, 6.98 s on its three profiles), all seven profiles fall at 5.4–9.3 s remaining on laps of 18–50 s.
- **Reported:** old P1 statistic: desert-1 AUC 0.797 [0.755, 0.852] (would pass), others undefined (0 events). Spearman ρ over 5 tracks between pre-horizon fraction and M1 advantage per second = −0.78 (points: winter-3 0.82/0.00, winter-5 0.77/0.00, desert-1 0.69/1.31, summer-7 0.83/0.00, Summer 5 0.65/0.88 ms/s); with three ties at 0 and n = 5 this is descriptive only.
Observation (not a test, not a reinterpretation): on three of four tracks neither arm found anything at these budgets from PolyTAS base laps, so the failures there are floor effects, not M1 losing to A0. The track where any gain exists (desert-1) reproduces the Summer 5 pattern: M1 5/5 over A0, and A0's few gains sit where survival is high. The declared rules do not distinguish "no gain available to either arm" from "M1 not better"; both count as FAIL, and that stands. desert-1's 25.060 s is slower than the fastest PolyTAS desert-1 run, so it is not a lap-time result.
Decision: continue, per the kill rules. (1) Primary FAIL: the headline "forward search beats bruteforce" is limited to Summer 5 (and is consistent on desert-1); paper text must not generalise it. Written to `NEEDS_USER.md` as declared. (2) A1b-1 FAIL: the predictive claim for the horizon is dropped; the paper reports the horizon descriptively. (3) A1b-2 PASS: the paper may claim the horizon sits at a similar remaining lap time (about 5–10 s) across tracks of different length. m1-σ (item 13) queue started 18:20Z as ordered; its winter-3 secondary uses these M1 runs as controls.
Paper impact: "M1 beats bruteforce" stays Summer 5 only (generalisation not supported, 1/4); "horizon predicts where bruteforce gains" not supported (A1b-1); "horizon at a track-independent remaining time" supported (A1b-2, 4/4).

## 2026-11-11: m1-σ result (item 13): sensitivity-allocated M1 is slower than plain M1. Primary FAILS (2/10), secondary FAILS (0/5)
Phase: chaos-horizon programme, item 13 | Gate: m1-σ primary and secondary as declared ("m1-σ declaration", 2026-11-09)
Question: as declared. At equal simulator ticks, with the profile's ticks charged, does allocating M1's candidates by a cheap measured sensitivity profile beat plain M1?
Method: queue `runs/research/summer-5/m1sigma/` (45 jobs, 18:20Z 2026-11-10 to QUEUE DONE 10:39Z 2026-11-11), code 7890e28 (search code b0360d8), game 0.6.3. Scorer `tools/score_m1sigma.py` unchanged since the declaration (40f5161); output `runs/research/summer-5/m1sigma/score.json`. All 15 final laps pass fresh headless replay and game Verify (`final_verification.ok`). Ticks per Summer 5 run, profile included: 3.008–3.012×10⁹ (the last pass overshoots B by ≤ 0.4%, as for M1). Profile ticks 86.5–88.6×10⁶ per run (2.9% of B). Allocations: 104–113 candidates per second at minimum, 256 (the cap) at maximum.
Result (declared outcomes; diff = M1 lap − m1-σ lap, positive means m1-σ faster):
- **Primary (Summer 5, n = 10; ≥ 8/10 AND median > 0 AND p < 0.05): FAIL.** m1-σ faster in **2/10** pairs. Diffs (seeds 2–6, 8–12): 0, −19, −3, 3, 4, −19, −13, −9, −8, −17 ms. Median **−8.5 ms**, bootstrap 95% CI [−17, 0], exact two-sided Wilcoxon p = 0.039. m1-σ laps 49.727–49.755 s (median 49.7435 s) vs M1 49.721–49.745 s (median 49.735 s). The p-value is in the direction of m1-σ being *slower*.
- **Secondary (winter-3, n = 5; ≥ 4/5 AND median > 0): FAIL.** m1-σ found no gain on any seed (34.378 s, 0 ms, at 2.078–2.079×10⁹ ticks). Diffs vs A2's M1: 0, 0, −8, −5, 0 ms; 0/5 faster, median 0, CI [−8, 0], p = 0.5.
- **Reported:** no m1-σ lap improves the best found lap (49.691 s, E1) or the PolyTAS 49.577 s.
Observation (not a test): the profile moves candidates toward the late, high-survival seconds (most seconds get 104–113 candidates, a few late seconds the 256 cap). The forward-search results (draft §7) put about 60% of M1's advantage over bruteforce in the early sections, where the open-loop profile rates edits as useless. A plausible reading is that the open-loop sensitivity profile measures where *bruteforce* can gain, not where forward search can, so it moves M1's budget the wrong way. This was not declared and is not tested here.
Decision: continue, per the kill rule. The method claim "search compute can be allocated by measured sensitivity" is dropped; the paper reports sensitivity-allocated search as a negative (offline gate passed narrowly; the online test failed, with m1-σ slower on 8/10 seeds). No other weights, bounds, profile size or budget will be tried under this declaration. Lap-quality horizon (item 15) queue started 10:45Z as ordered.
Paper impact: "Search compute can be allocated by measured sensitivity" → **not supported** (online test fails; offline gate only).

## 2026-11-11: Lap-quality horizon result (item 15): the horizon does not move with lap time. H1 FAILS; H2 not tested
Phase: chaos-horizon programme, item 15 | Gate: H1 (primary) and H2 as declared ("Lap-quality horizon declaration", 2026-11-09)
Question: as declared. Across 18 Summer 5 laps of different quality, is the horizon at more remaining lap time on slower laps, and is it a constant divergence budget (E = λR)?
Method: queue `runs/research/summer-5/lapquality/` (queue.txt sha256 5787e8c2…, 18 jobs, 10:45Z to QUEUE DONE 14:47Z 2026-11-11), `tools/polysim/sensitivity.mjs --modes open` with the A1 settings, code 7890e28 (job 1) and 3e663be (jobs 2–18); `tools/polysim/` and the scorers are unchanged between those commits and since the declaration (943105b). Scorer `tools/score_lapquality.py` unchanged since the declaration; output `runs/research/summer-5/lapquality/score.json`. Game 0.6.3. No lap times are produced, so no replay or Verify applies.
Result (declared outcomes, n = 18 new laps, 49.763–50.508 s):
- **H1 (Spearman ρ(frames, R) ≥ 0.5 AND one-sided permutation p < 0.05): FAIL.** ρ = **0.27**, p = 0.136 (100,000 permutations, seed 0).
- **H2:** not tested (H1 failed), as declared. Its statistics, reported only: CV(R) = 0.142, CV(E) = 0.132.
- Per lap R (s remaining): median **9.42 s**, range 6.96–11.83 s (lb-pos2 8.47, pos5 9.75, pos8 9.11, pos11 9.39, pos14 9.24, pos17 9.59, pos20 11.83, pos23 9.44, pos26 11.67, pos29 7.79, pos32 7.61, pos35 10.15, pos38 7.59, pos41 8.21, pos44 9.85, pos47 9.78, pos50 10.01, tas-pos2 6.96). Median λ 0.937 s⁻¹ (range 0.871–1.009); E median 8.69 (6.96–10.87).
- **Reported:** ρ(frames, λ) = −0.01. Pooled with the three earlier profiles (n = 21): ρ(frames, R) = 0.43, p = 0.027 (below the 0.5 bar, so it would also fail), CV(R) 0.149, CV(E) 0.128.
Observation (not a test): λ is nearly constant across laps (CV about 4%), so E and R carry the same information here; the fastest two laps in the pool (PolyTAS 49.577 and 49.763 s) have the two earliest-ending horizons (6.98, 6.96 s), which is what produced the D trend, but across the leaderboard laps (49.87–50.51 s) R varies by ±2 s with no order in lap time.
Decision: continue, per the kill rule. The D trend (horizon later on faster laps) is not claimed as general; the paper says the horizon sits at a roughly constant remaining lap time across laps of one track (median 9.4 s, range 7.0–11.8 s on 18 laps), alongside A1b-2 across tracks. No mechanism (constant divergence budget) is claimed. No other laps, settings or statistics under this declaration. C-sweep (item 14) queue started 14:51Z as ordered.
Paper impact: "The horizon moves with lap quality" → **not supported** (H1 fails, ρ = 0.27). "The horizon sits at roughly constant remaining lap time" gains within-track support (18 laps, 7.0–11.8 s remaining). "Constant divergence budget" → not tested, not claimed.

## 2026-11-12: C-sweep result (item 14): the learned prior does not help at small budgets either. Primary and secondary FAIL
Phase: chaos-horizon programme, item 14 | Gate: primary (c = 16) and secondary (c = 32) as declared ("C-sweep declaration", 2026-11-09)
Question: as declared. The literature predicts that priors matter most when search is small. Does P4b's distilled ranker (ranker_v1, pool 512, top c/2) beat plain M1 at c = 16 or c = 32?
Method: queue `runs/research/summer-5/csweep/` (queue.txt sha256 10d3ea4c…, 20 jobs, 2026-11-11 14:51Z to QUEUE DONE 2026-11-12 16:35Z; 60.0×10⁹ ticks, 25.7 h wall in total), `tools/polysim/search_m1.mjs`, seeds 8–12, B = 3×10⁹, 16 threads. The jobs ran at commits 3e663be (job 1), 2244059 (jobs 2–4) and ee4bdb6 (jobs 5–20), all with clean trees. `tools/polysim/` is identical across those commits. Since the declaration (2036926), `search_m1.mjs` has changed only by adding the `--alloc` flag (m1-σ, b0360d8), and this queue never passes that flag, so its code path is unchanged. Scorer `tools/score_csweep.py`, unchanged since the declaration, output in `runs/research/summer-5/csweep/score.json`. c = 128 is P4b's runs, as declared. Game 0.6.3. All 20 final laps pass full headless replay from t=0 plus game Verify (`final_verification.ok`, `game_verify` true).
Result (declared outcomes; diff = M1 lap − M1+π lap, positive means the prior is faster):
- **Primary (c = 16: ≥ 4/5 AND median > 0): FAIL.** M1+π faster in **2/5** pairs. Diffs (seeds 8–12): −26, 7, −5, 25, −7 ms. Median **−5 ms**, bootstrap 95% CI [−26, 25], Wilcoxon p = 1.0. Laps: M1 49.733–49.766 s (median 49.757 s), M1+π 49.732–49.771 s (median 49.759 s).
- **Secondary (c = 32): FAIL.** M1+π faster in **2/5** pairs. Diffs: −14, 3, 8, −10, −31 ms. Median **−10 ms**, CI [−31, 8], p = 0.31. Laps: M1 49.728–49.752 s (median 49.735 s), M1+π 49.732–49.761 s (median 49.744 s).
- **Reported:** median-difference trend over c = 16, 32 and 128: −5, −10 and −9 ms (P4b at c = 128: 0/5, CI [−15, −1]). There is no sign of the prior helping more as c shrinks. M1's own scaling in median laps: c = 16 49.757 s, c = 32 49.735 s, c = 128 49.736 s. At equal ticks, c = 16 is about 22 ms worse and c = 32 is no different from c = 128.
- No lap improves on the best found lap (49.691 s, E1) or on PolyTAS's 49.577 s. The best C-sweep lap is 49.728 s.
Decision: continue, per the kill rule. FAIL at both c strengthens the P4b negative: **the distilled prior does not help at any tested budget (c = 16, 32 or 128)**. The literature's explanation (priors help only at small budgets) is not supported here. No rerun with other mixtures, pools or seeds. This was the last declared item in the chaos-horizon programme. Nothing else is declared, so the orchestrator stops.
Paper impact: "Learned priors help only at small search budgets" → **not supported** (0 of 2 budgets; median −5 and −10 ms). The learned-proposals negative now covers c = 16 to 128.

## 2026-11-16: Programme complete; literature review 3 and direction options
Phase: after the chaos-horizon programme | Gate: none (planning)
Question: Our added methods do not beat plain forward search, and PolyTAS beats all of them. What direction gives a novel paper?
Method:
- Four parallel literature surveys (`docs/research/lit-review-3.md`): tree search, trajectory optimisation, RL with search and demonstrations, TAS practice.
- A scratch diagnostic comparing PolyTAS slow and fast laps on five tracks (`tools/polysim/diagnostics/`).
Result:
- PolyTAS's faster laps follow the same line as its slower ones (median 0.2–0.7 m apart) but rewrite 22–47% of the input frames.
- Their gain builds up about linearly, from 20–40% into the lap, mostly before the horizon. That is where open-loop search fails, and where M1 found 0 ms on three tracks.
- The literature and TAS practice point to four things we lack: a closed loop, short state-based gate targets, a population of states with dominance pruning, and correlated perturbations.
- The full scoreboard, the candidate directions (A: horizon-gated closed-loop search, B: write up now, C: RL-first, D: TAS-heuristics study) and a staged plan with kill rules are in `docs/research/direction-2026-11-16.md`.
Decision: pending the user's choice of direction. Nothing is declared or running.
Paper impact: none yet. If A is chosen, the paper becomes "measure the horizon, then design search around it", evaluated on a known-gap benchmark.

## 2026-11-16: User decision: direction A (horizon-gated closed-loop search), paper draft in parallel
Phase: new programme "horizon-gated search" | Gate: S0 (tracker), to be declared before any data
Decision (user, 2026-11-16):
- Take direction A from `docs/research/direction-2026-11-16.md` as declared stages S0 → S3, each with its own declaration and kill rule, evaluated on the known-gap benchmark.
- Draft the measurement paper (direction B) in parallel, as the first half or a fallback.
- Pause the watchdog until new runs start.
Next: the S0 declaration (feedback tracker; edit survival under closed-loop vs open-loop continuation), written and committed before any S0 data.

## 2026-11-16: S0 development (exploratory, not declared): a steering feedback tracker does not rescue early edits
Phase: horizon-gated search, S0 development | Gate: none. These are development runs on a dev lap that no test uses, written before any S0 declaration.
Question: Can a simple closed-loop tracker keep the car finishing after early-lap edits, where open-loop and index-aligned replay fail?
Method:
- `tools/polysim/tracker.mjs`: feedforward is the position-aligned reference keys (R1). Feedback is a bang-bang steering override from e = lateral offset − g · heading error, with deadband d. Signs come from a probe: LEFT moves the car to negative offset and raises its heading.
- `sensitivity.mjs --modes tracker` adds the tracker continuation. The default modes are unchanged (end-to-end thread-equivalence test passes).
- Dev lap: Summer 5 leaderboard position 3; grid 500 ms, t = 2–20 s, seed 1. Runs in `runs/research/s0/dev/`.
Result (dev lap, exploratory):
- **Random edits** (16 per point, A1 operators; 568 effective edits): finish rate F is 0.067 aligned vs 0.067–0.095 tracker over g ∈ {0, 0.05, 0.15, 0.3, 0.6, 1.2} and d ∈ {0.05, 0.1, 0.15, 0.4, 0.5}. 0 improvements in every setting.
- **One-tick flips** (16 per point; 576 effective): F is 0.128 open, 0.130 aligned and 0.238 tracker. The tracker gets 63 effective flips (Δ ≠ 0) to the finish where open-loop gets 0, but every one is slower, by Δ 22 to 1,908 ms (median 343 ms). 0 improvements.
- **Failure traces:** a 15 ms steering pulse leaves the car 1–3 m off the line and 2–20 ms behind. A few seconds later it hits something and its speed collapses to about 0, with or without the tracker.
- **Reference inputs:** they leave room to steer (neither steering key is held 35–56% of the time). TAS laps steer by pulsing, with 34–63 steering changes per second (human lap: 5.8).
Interpretation (untested): the lap runs at the limit with a tolerance far below what a binary-input feedback tracker can hold. The tracker turns crashes into slow recoveries (about 0.3 s lost), so it does not make early edits measurable. Per the plan's S0 kill rule, the closed-loop tracker pillar is dropped unless a declared test says otherwise. Gains before the horizon need re-planning from savestates (search), not tracking.
Decision: pending the user. Option 1: declare S0 as a cheap confirmatory test on fresh laps (the WR lap and winter-3) so the negative is paper-grade. Option 2: go straight to S1 open-loop gated beam search.
Paper impact: candidate negative: "closed-loop tracking does not extend the horizon; even one-tick flips crash or cost about 0.3 s". Not yet a claim (exploratory).

## 2026-11-16: S0 declaration: does closed-loop tracking extend the horizon usefully? Written before any S0 test data
Phase: horizon-gated search, S0 | Gate: S0 rule below. User decision 2026-11-16: "Declare S0 confirmatory, then S1"; S1 proposals will be pulse-pattern edits.
Question: On laps that no S0 development run used, does the frozen feedback tracker make early-lap perturbations finish more often, at a small cost, and produce improvements that open-loop replay cannot?
Data:
- **Laps:** the Summer 5 leaderboard record (position 1, 49.815 s), grid t ∈ [2, 40) s; the slower PolyTAS winter-3 lap (position 2, 34.378 s), t ∈ [2, 26) s. Both windows end before each lap's measured horizon (40.5 s and 26.4 s).
- **Profile settings:** `sensitivity.mjs --modes open,aligned,tracker`, seed 1, grid 250 ms, 16 edits (A1 operators) + 16 one-tick flips per point.
- **Tracker:** frozen from development at headingGain 0.3, deadband 0.5 (best dev finish rate; log "S0 development").
- **Queue:** `runs/research/s0/confirm/`, queue.txt sha256 aceb29364e13c90b…, 2 jobs, about 1 h.
Rule (`tools/score_s0.py`, tests `tests/test_score_s0.py`): per lap, over effective perturbations (edits and flips pooled):
- F = finish share;
- I = number of finishes faster than the base lap;
- cost = median Δ of tracker finishers with Δ ≠ 0.

**PASS** iff on both laps: F_tracker ≥ 2 F_open AND cost ≤ 20 ms AND I_tracker > I_open. Otherwise FAIL. Reported: the aligned mode; edits and flips separately; S per mode.
Kill rule: no other tracker parameters, laps or windows under this declaration.
- **FAIL:** the paper reports that closed-loop tracking of this form does not extend the horizon, and the tracker is not used in S1.
- **PASS:** S1 gets a tracker-continuation arm.
Decision: run now. S1 (gated beam search with pulse-pattern proposals) is designed in parallel and declared separately.
Paper impact: none yet.

## 2026-11-16: S0 result: closed-loop tracking does not extend the horizon usefully. FAIL on both laps
Phase: horizon-gated search, S0 | Gate: S0 rule as declared ("S0 declaration")
Question: as declared.
Method: queue `runs/research/s0/confirm/` (2 jobs, 20:16–20:30Z), code 265889d, `tools/score_s0.py` unchanged since the declaration; output `runs/research/s0/confirm/score.json`. Game 0.6.3. No lap times are produced, so no replay or Verify applies.
Result (declared; effective perturbations, edits and flips pooled):
- **Summer 5 record lap** (t = 2–40 s, n = 4,834): finish share F open 0.146 / aligned 0.146 / tracker 0.202 (ratio 1.39, bar 2). Cost: median Δ of tracker finishers with Δ ≠ 0 is +59.5 ms (bar ≤ 20 ms). Improvements I: open 2, aligned 8, tracker 22 (check passes). **FAIL** (2 of 3 checks fail).
- **winter-3 slow lap** (t = 2–26 s, n = 3,054): F open 0.041 / aligned 0.039 / tracker 0.063 (ratio 1.51). Cost +437 ms. I: 0 / 0 / 0. **FAIL** (all 3 checks fail).
- **Overall: FAIL.**
- **Reported by kind:**
    - Summer 5 flips: F 0.202 open → 0.278 tracker; cost +22 ms; I 2 → 19.
    - Summer 5 edits: F 0.089 → 0.125; cost +335 ms; I 0 → 3.
    - winter-3 edits: F 0.009 → 0.022; cost +461 ms.
Observation (not a test): on the Summer 5 record lap the tracker turned 22 early perturbations (19 of them one-tick flips) into faster finishes where open-loop replay gave 2. So closed-loop continuation does expose some early gains on a human-limit lap. On the TAS lap (winter-3) it exposes none, and its rescues cost hundreds of milliseconds.
Decision: continue, per the kill rule. The paper reports that closed-loop tracking of this form does not extend the horizon usefully. The tracker is not used in S1. S1 (gated beam search with pulse-pattern proposals) is built (`tools/polysim/search_g1.mjs`, `pulse.mjs`, with tests) and moves to development tuning on a track outside the benchmark (summer-4), then its declaration.
Paper impact: new declared negative: "a feedback tracker does not make pre-horizon perturbations survive at low cost (F ratio 1.4–1.5, cost 60–437 ms)". Supports the reading that the horizon is a property of laps run at the limit, not only of open-loop replay.

## 2026-11-16: S1 development round 1 (exploratory): summer-4 at 5×10⁸ ticks does not discriminate
Phase: horizon-gated search, S1 development | Gate: none (development, not declared)
Method: `runs/research/s1/dev/`, summer-4 PolyTAS position 2 (34.044 s; the faster run is 33.992 s), seed 1, B = 5×10⁸, 16 threads, code f15caf6.
Result (gain in ms; passes finished / total):
- M1 c = 128: 0 (11/32)
- G1 beam 1 pulse: **3** (16/35; verified)
- G1 beam 1 random: 0 (11/32)
- G1 beam 8 pulse: 0 (16/32)
- G1 beam 8 random: 0 (16/32)
- G1 beam 16 pulse: 0 (16/32)

Every final lap verifies.
Reading: M1 also finds nothing here, so this setting cannot rank the arms. The only gain came from pulse proposals with beam 1 (one seed; a hint only).
Next: round 2 on the Summer 5 record lap (M1 gains reliably there), at the same budget: M1, G1 beam 1/4/8 pulse and beam 1 random (`runs/research/s1/dev2/`).

## 2026-11-16: S1 development round 2 (exploratory): beam width does not help; beam 1 frozen
Phase: horizon-gated search, S1 development | Gate: none (development, not declared)
Method: `runs/research/s1/dev2/`, Summer 5 leaderboard record (49.815 s, not in the S1 benchmark), seed 1, B = 5×10⁸, 16 threads, code 9449c10.
Result (gain in ms; every final lap verifies):
- M1 c = 128: 31 (11/32 passes finished)
- G1 beam 1 pulse: **34** (16/32)
- G1 beam 1 random: 31 (11/32)
- G1 beam 4 pulse: 31 (16/32)
- G1 beam 8 pulse: 20 (16/32)

Reading: on one seed every arm is within M1's seed SD (8.2 ms) of M1. A wider beam does not help and beam 8 is the worst, so the beam is dropped from the tested arm (simplest arm, CLAUDE.md §4). The beam stays a backlog item. Pulse proposals finish more passes (16 vs 11 of 32) but do not show a clear gain here.
Decision: freeze G1 at beam 1 with pulse proposals and declare S1 on the known-gap benchmark.

## 2026-11-16: S1 declaration: do pulse-pattern proposals beat M1 on the known-gap benchmark? Written before any benchmark data
Phase: horizon-gated search, S1 | Gate: S1 (direction-2026-11-16.md)
Question: does forward search with pulse-pattern proposals (G1, beam 1, `tools/polysim/pulse.mjs`) close more of the known gap to the fastest PolyTAS lap than M1 at equal ticks?
Benchmark (known gap): per track, start from a slower PolyTAS lap; the fastest PolyTAS lap on that track shows how much is reachable (PolyTAS: github.com/nickita-khylkouski/polytrack-tas, MIT, credited):

| track | base (PolyTAS position) | base ms | fastest PolyTAS ms | gap ms | budget ticks |
| --- | --- | --- | --- | --- | --- |
| summer-5 | 2 | 49,763 | 49,577 | 186 | 3.00e9 |
| winter-3 | 2 | 34,378 | 34,219 | 159 | 2.07e9 |
| winter-5 | 3 | 18,306 | 18,148 | 158 | 1.10e9 |
| desert-1 | 2 | 25,139 | 25,009 | 130 | 1.51e9 |
| summer-7 | 3 | 31,129 | 31,029 | 100 | 1.87e9 |

Budget per track: `score_multitrack.budget` (3×10⁹ × base frames / 49,815, rounded to 1e7), equal for every arm. Seeds 2–6. 16 threads.
Arms:
- **g1-pulse** (tested): `search_g1.mjs --beam 1 --proposals pulse --candidates 128`, parameters frozen in G1_PARAMS and PULSE_PARAMS at this commit.
- **m1** (control): `search_m1.mjs --candidates 128`. The four A2 tracks reuse the A2 M1 runs (same base, budget, seeds and code path); summer-5 position 2 gets 5 new runs.
- **g1-random** (ablation, pulse vs the existing edit operators inside the same search): run only if the primary passes.

Primary rule: over the 25 (track, seed) pairs, g1-pulse's verified final lap is faster than m1's in ≥ 15 pairs AND median paired difference > 0 AND exact Wilcoxon p < 0.05 (ties count as not faster). PASS or FAIL as written.
Ablation (only if run): the same rule for g1-pulse vs g1-random. Reported, not gated: per-track paired comparisons with bootstrap CI, and the fraction of the known gap recovered per arm, (base − lap) / (base − fastest PolyTAS).
Note before data: in A2, M1 found 0 ms on three of the four tracks (winter-3, winter-5, summer-7), so passing needs g1-pulse to find gains where M1 found none.
Kill rule: if the primary fails, S1 stops; no beam or S2 work follows from it. Log the negative and report the gap-recovered table in the paper.
Scorer: `tools/score_s1.py`, tests `tests/test_score_s1.py`. Queue: `runs/research/s1/bench/queue.txt` (30 jobs, about 35 h at the dev2 throughput); the ablation queue is written only after a pass.
Every reported lap: full headless replay from t=0 plus game Verify. Nothing is submitted anywhere.

## 2026-11-19: S1 result: PASS. Pulse-pattern forward search (G1) beats M1 on the known-gap benchmark (17/25, p = 7.6×10⁻⁵)
Phase: horizon-gated search, S1 | Gate: S1 primary rule as declared ("S1 declaration", 2026-11-16)
Question: as declared. At equal ticks, does G1 (beam 1, pulse proposals) close more of the known gap to the fastest PolyTAS lap than M1?
Method:
- Queue `runs/research/s1/bench/` (30 jobs, done 2026-11-19 19:18Z; a reboot stall was resumed 11-19) at code 628f635. The four non-summer-5 tracks reuse the A2 M1 runs, as declared.
- Integrity check (`runs/research/s1/eval/integrity.json`): 50/50 runs verified, as declared, clean commits, one game-file hash set, game 0.6.3.
- Independent audit: `lap_audit.mjs` in fresh processes re-replayed **all 50** final laps from t = 0. 50/50 finish at their reported frame and pass the game's Verify (`eval/audit.json`).
- Scorer: `tools/score_s1.py`, unchanged since the declaration (`eval/score.json`). Full write-up: `docs/research/s1-eval-report.md`.
- Base laps and gaps: PolyTAS (github.com/nickita-khylkouski/polytrack-tas, MIT).
Result (declared):
- **Primary:** g1-pulse faster in **17/25** pairs (bar 15). Median paired difference **+8 ms**, bootstrap CI [0, 14]. Exact Wilcoxon on the 18 non-zero pairs, **p = 7.6×10⁻⁵**. **PASS.**
- **Per track (m1 − g1, ms):**
    - summer-5: 40, 13, 6, 14, 42 (5/5);
    - winter-3: 39, 8, −7, 33, 60 (4/5);
    - winter-5: 0, 3, 5, 1, 0 (3/5);
    - desert-1: 13, 41, 14, 24, 13 (5/5);
    - summer-7: all 0 (neither arm gains).
- **Gap recovered, median g1 / m1:**
    - summer-5 0.22 / 0.15;
    - winter-3 0.24 / 0.00;
    - winter-5 0.006 / 0;
    - desert-1 0.48 / 0.28;
    - summer-7 0 / 0;
    - pooled 0.18 / 0.00.
- **Best laps** (headless replay from t = 0 plus game Verify; context only, PolyTAS is faster on every track):
    - summer-5 49.689 s from the PolyTAS 49.763 s base;
    - winter-3 34.318 s;
    - winter-5 18.301 s;
    - desert-1 25.047 s.
Exploratory (not declared, gates nothing; `eval/4*.json`):
- **Gain vs ticks:** G1 gains sooner. Median at 50% of budget: summer-5 25 vs 14 ms, desert-1 32 vs 11, winter-3 15 vs 0. Both arms are still improving at the budget's end.
- **Search health:** G1 finishes 72–87% of passes (no abort rule), M1 55–88%. G1's edge is in faster passes, not finished ones (winter-3: 25 vs 2 faster passes).
- **Gain location vs the horizon** (new `tools/polysim/diagnostics/gainsplit.mjs`): both arms make their gains before the measured horizon and give a little back after it. Cumulative gain at the horizon ÷ total gain, pooled: g1 1.14, m1 1.35. G1 gains **more** before the horizon (827 vs 493 ms summed), not somewhere else. The task's premise that M1 never gains before the horizon does not hold on these bases (it did not hold on Summer 5 either; lap audit 2026-11-05). Exception: G1's 1–5 ms winter-5 gains come after the horizon.
- **Edits** (`diagnostics/editdiff.mjs`; operator types are not logged): the first edit is at 4–13 s for both arms, and 83–98% of changed frames involve steering.
- **Compute:** equal ticks. Same-queue throughput is equal (summer-5: 486k vs 481k ticks/s).
Decision: **continue.** The primary passed, so the declared ablation (g1-pulse vs g1-random, same rule) is launched as authorised (queue `runs/research/s1/ablation/`, about 26 h). S2 (safe-set terminal value) design starts in a separate worktree while it runs.
Paper impact: new declared positive, "forward search with pulse-pattern proposals recovers more of a known gap than M1 at equal ticks (17/25, p = 7.6×10⁻⁵)". The claim is bounded: the pass rests on 3 of 5 tracks, the pooled median recovery is 18% of the gap, and summer-7 is unmoved. Whether the pulse operators or the G1 loop cause the gain awaits the ablation. Draft §X now reports S0 and S1. Claims table updated.

## 2026-11-21: S1 ablation result: PASS. Pulse proposals, not the G1 loop, are why G1 beats M1 (pulse vs random 17/25, p = 1.4×10⁻⁴)
Phase: horizon-gated search, S1 ablation | Gate: S1 ablation rule as declared ("S1 declaration", 2026-11-16): same rule as the primary, g1-pulse vs g1-random. Does not gate S2.
Question: inside the same G1 loop (beam 1), do pulse-pattern proposals beat M1's random edits at equal ticks?
Method:
- Queue `runs/research/s1/ablation/` (25 g1-random jobs, `search_g1.mjs --beam 1 --proposals random`, everything else as the bench). Ran 2026-11-19 19:26Z to 2026-11-21 21:45Z at commit 826b894 (two reboot resumes). The search code is identical to the declared 628f635.
- Integrity (`runs/research/s1/eval/ablation/integrity.json`): 25/25 verified, as declared, clean commit, same game-file hash set as the g1-pulse bench, game 0.6.3.
- Audit: `lap_audit.mjs` in fresh processes re-replayed all 25 final laps from t = 0. 25/25 finish at the reported frame and pass the game's Verify (`eval/ablation/audit.json`).
- Scorer: `tools/score_s1.py`, unchanged (`eval/score_ablation.json`). The primary block is identical to the 2026-11-19 score. Full write-up: `docs/research/s1-eval-report.md` §6.
- Base laps and gaps: PolyTAS (github.com/nickita-khylkouski/polytrack-tas, MIT).
Result (declared):
- **Ablation:** g1-pulse faster than g1-random in **17/25** pairs (bar 15). Median paired difference **+5 ms**, bootstrap CI [0, 18]. Exact Wilcoxon on the 18 non-zero pairs, **p = 1.4×10⁻⁴**. **PASS.**
- **Per track (random − pulse, ms):**
    - summer-5: 46, 17, 6, 2, 34 (5/5);
    - winter-3: 39, 8, −7, 33, 60 (4/5);
    - winter-5: 0, 3, 5, 1, 0 (3/5);
    - desert-1: 19, 14, 5, 18, 47 (5/5);
    - summer-7: all 0.
- **Gap recovered, median g1-random:** summer-5 0.15, winter-3 0, winter-5 0, desert-1 0.35, summer-7 0, pooled 0.00 (g1-pulse 0.18, m1 0.00).
Exploratory (not declared, gates nothing; `eval/ablation/`):
- **Identity with M1:** "beam = 1 with random edits is M1's sweep" (`search_g1.mjs` header). 16/25 g1-random final recordings are byte-identical to the same-seed M1 lap. 13 of these stay at the base lap; 3 are identical improved laps (summer-5 s4, winter-3 s4, s5). On the other 9 pairs g1-random is faster in 5 and M1 in 4. With random edits, the two other G1 loop changes (the unedited continuation always competes; no aborts) make no visible difference.
- **Gain location vs the horizon:** total / before-horizon gain summed over tracks and seeds: g1-pulse 727 / 827 ms, g1-random 377 / 516, m1 365 / 493. All arms gain before the horizon, and random edits gain what M1 gains, in the same place.
- **Gain vs ticks / health:** g1-random first gains later than pulse (summer-5 at 26% vs 13% of the budget). It has fewer faster passes (summer-5 19 vs 36, winter-3 2 vs 25) and never gains on winter-5 or summer-7.
- **Compute:** 49.3 h wall for the 25 runs; 255–443k ticks/s per track on the shared machine; every run reached its declared tick budget.
Decision: **continue to S2** (tasks 9–11), built on g1-pulse as declared. The ablation passed, so the paper wording is the declared one: "pulse-pattern proposals are why G1 beats M1". The S1 bounds still hold: 3 of 5 tracks carry the effect, the pooled median recovery is 18% of the known gap, and summer-7 is unmoved.
Paper impact: the S1 claim gains its attribution. Forward search with pulse-pattern proposals beats both M1 and the same loop with random edits (each 17/25). The identity check (exploratory) shows the G1 loop with random edits is M1 in effect. Draft §X.3 and the claims table are updated.

## 2026-11-21: S2 dev round 1 (exploratory): safe-set value at r = 2 m, heading tol 20°
Phase: horizon-gated search, S2 development (task 9d) | Gate: none (exploratory, at most 3 dev rounds, laps outside the benchmark)
Question: with the default knobs, does `--value safeset` behave sensibly, and is any knob clearly wrong before freezing?
Method: queue `runs/research/s2/dev1/` at 4823e1e, `search_g1.mjs --beam 1 --proposals pulse --value safeset`, seed 1, 5e8 ticks, 16 threads. Bases: the Summer 5 leaderboard record (`--base 1`, default export) and summer-4 PolyTAS position 2. References for `--value none` (same code path, proven unchanged by the 4823e1e golden test): `runs/research/s1/dev2/g1-b1-pulse.json` and `runs/research/s1/dev/g1-b1-pulse.json`.
Result (single seed, dev only; the Summer 5 M1 seed SD is 8.2 ms):
- **Summer 5 record:** +97 ms (49.815 → 49.718 s, headless replay plus Verify). The `none` reference is +34 ms. Passes 32, finished 12 (none: 16), faster 1 (none: 3). Safe set: 41 laps, 2.04 M rows, **48.5%** of 129,774 lookups missed (fallback score).
- **summer-4 pos 2:** +0 ms (`none`: +3 ms). Passes 45, finished 8 (none: 16 of 35), faster 0. Safe set: 24 laps, 0.82 M rows, **57.8%** of 130,032 lookups missed.
- Both runs used their full budget (5.09e8 / 5.08e8 ticks) and verified from t = 0.
Decision: **continue to dev round 2** with one knob changed: radius 2 → 4 m (heading tol stays 20°). Half the lookups fall back to M1's score, so the value is off for half the candidates. Lower finished shares mean the safe-set score sometimes prefers windows that do not finish. That is worth watching, but it is not yet a reason to change the scoring rule. The +97 ms is one seed and does not count as evidence.
Paper impact: none (exploratory development).

## 2026-11-21: S2 dev round 2 (exploratory): safe-set value at r = 4 m, heading tol 20°
Phase: horizon-gated search, S2 development (task 9d) | Gate: none (exploratory, at most 3 dev rounds, laps outside the benchmark)
Question: does doubling the lookup radius (2 → 4 m) cut the ~50% lookup misses from round 1 without hurting the result?
Method: queue `runs/research/s2/dev2/` at 3de1624, otherwise identical to round 1 (seed 1, 5e8 ticks, 16 threads, Summer 5 record `--base 1` and summer-4 PolyTAS position 2, `--beam 1 --proposals pulse --value safeset`).
Result (single seed, dev only):
- **Summer 5 record:** +0 ms (round 1: +97; `none`: +34). Passes 41, **finished 2** (round 1: 12 of 32; none: 16 of 32), faster 0. Safe set 18 laps, 0.90 M rows, misses **47.4%** of 129,258 (round 1: 48.5%).
- **summer-4 pos 2:** +0 ms (round 1: 0; none: +3). Passes 40, finished 10, faster 0. Safe set 26 laps, 0.89 M rows, misses **51.0%** of 130,548 (round 1: 57.8%).
- Both runs used their full budget (5.09e8 ticks) and verified from t = 0.
Decision: **r = 4 is rejected.** It is no better on either lap, and misses barely fall (−1 and −7 points), so radius is not what drives the misses. **Last dev round (3):** r = 2 m, heading tol 20° → 30°, to test whether heading drives the misses. **Freeze rule, stated before round 3 data:** freeze the setting from rounds 1 and 3 with the larger summed dev improvement over the two laps; on a tie, round 1 (r 2, tol 20°). These are single seeds with differences inside seed noise, so the choice is a convenience, not evidence. The low finished shares under safeset (2 of 41 and 10 of 40, against 16 of 32 and 16 of 35 for `none`) are a real warning: on these laps the safe-set score often prefers windows that do not finish. That goes into the declaration as a known risk. The scoring rule is unchanged, because S2 tests the value as designed.
Paper impact: none (exploratory development).

## 2026-11-22: S2 dev round 3 (exploratory, last): safe-set value at r = 2 m, heading tol 30°; knobs frozen
Phase: horizon-gated search, S2 development (task 9d) | Gate: none (exploratory, at most 3 dev rounds, laps outside the benchmark)
Question: does widening the heading tolerance (20° → 30°) cut the lookup misses, and which setting does the pre-stated freeze rule pick?
Method: queue `runs/research/s2/dev3/` at a273194, otherwise identical to rounds 1–2 (seed 1, 5e8 ticks, 16 threads, Summer 5 record `--base 1` and summer-4 PolyTAS position 2, `--beam 1 --proposals pulse --value safeset`).
Result (single seed, dev only):
- **Summer 5 record:** +101 ms (49.815 → 49.714 s, headless replay plus Verify; round 1: +97; `none`: +34). Passes 32, finished 13 (round 1: 12; none: 16), faster 4. Safe set 35 laps, 1.74 M rows, misses **47.3%** of 129,774 (round 1: 48.5%).
- **summer-4 pos 2:** +0 ms (round 1: 0; none: +3). Passes 45, finished 7 (round 1: 8 of 45; none: 16 of 35), faster 0. Safe set 23 laps, 0.78 M rows, misses **57.6%** of 129,645 (round 1: 57.8%).
- Both runs used their full budget (5.09e8 / 5.08e8 ticks) and verified from t = 0; provenance clean.
Decision: **freeze r = 2 m, heading tol 30°** (round 3). By the freeze rule written before this data, round 3 sums to +101 ms over the two laps and round 1 to +97 ms. The 4 ms difference is far inside seed noise, so the choice is a convenience, not evidence. Heading tolerance barely moves the misses (−1.2 and −0.2 points). About half the lookups fall outside every stored lap's 2 m tube whichever knob is used, so the misses come from the candidates leaving the tube, not from the knob settings. `SAFESET_PARAMS` gets a "frozen for S2" comment, and `tests/test_safeset.mjs` now asserts the frozen values. Development is closed; next is the S2 declaration.
Paper impact: none (exploratory development).

## 2026-11-22: S2 declaration: does a sampled safe-set terminal value improve G1 on the known-gap benchmark? Written before any benchmark data
Phase: horizon-gated search, S2 | Gate: S2 (direction-2026-11-16.md, "Gate value"; evaluator task 10)
Question: at equal ticks, does scoring G1's candidate windows by a sampled safe set (LMPC, arXiv 1610.06534 / 1901.08184) instead of M1's projected-finish score give faster verified laps?
Benchmark: the S1 known-gap benchmark unchanged (same five tracks, PolyTAS base positions, budgets and seeds 2–6; table in "S1 declaration", 2026-11-16; PolyTAS: github.com/nickita-khylkouski/polytrack-tas, MIT, credited). 16 threads.
Arms:
- **g1-pulse-ss** (tested): `search_g1.mjs --beam 1 --proposals pulse --candidates 128 --value safeset`, with `SAFESET_PARAMS` frozen at r = 2 m and heading tol 30° (dev rounds 1–3 on the Summer 5 record and summer-4 PolyTAS position 2, both outside the benchmark).
- **g1-pulse** (control): the 25 S1 bench runs (`runs/research/s1/bench/<track>/g1-pulse-seed*.json`, 826b894 code). They are reused only because `tests/test_search_g1.mjs` proves that `--value none` reproduces the S1 code exactly (ticks, lap and per-step input hash). No other code path changed since. If one had, the control would be rerun.
Safe-set content (fixed): per worker, the rows (position, speed, heading, time-to-go) of the base lap, every shared best lap and every lap that worker itself finished during the run. It never contains the faster PolyTAS lap or any lap from outside the run, since that would leak the benchmark's answer. Tracing a worker's own finished laps is charged to the tick budget; lookups cost no ticks. Score = elapsed ms at window end + nearest in-range row's time-to-go + the speed-deficit penalty. When no row is in range, the score falls back to M1's projected finish.
Primary rule (identical to S1): over the 25 (track, seed) pairs, g1-pulse-ss's verified final lap is faster than g1-pulse's in ≥ 15 pairs AND median paired difference > 0 AND exact Wilcoxon p < 0.05 (ties count as not faster). PASS or FAIL as written.
Reported, not gated: per-track paired comparisons, gap recovered per arm, the finished share of passes per arm, the lookup-miss rate, and gain location vs the measured horizon (gainsplit, as S1 task 4d).
Known risk, stated before data: on all three dev rounds, safeset finished fewer passes than `none` (7–13 of 32–45 against 16 of 32–35), and about half the lookups missed. The value can prefer windows that do not finish. A FAIL from this cause is still a FAIL.
Kill rule: if the primary fails, S2 stops and S3 does not follow from it (S3 is outside the evaluator's remit in any case). Log the negative and report it in the paper.
Scorer: `tools/score_s2.py` (reuses score_s1), tests `tests/test_score_s2.py`. Queue: `runs/research/s2/bench/queue.txt` (25 jobs, about 30 h at the dev throughput), output root `runs/research/s2/bench`.
Every reported lap: full headless replay from t = 0 plus game Verify. Nothing is submitted anywhere.

## 2026-11-23: S2 result: PASS. A sampled safe-set terminal value improves G1 on the known-gap benchmark (18/25, p = 0.030), unevenly by track
Phase: horizon-gated search, S2 | Gate: S2 primary rule as declared ("S2 declaration", 2026-11-22)
Question: as declared. At equal ticks, does scoring G1's windows by a sampled safe set give faster verified laps than M1's projected-finish score?
Method:
- Queue `runs/research/s2/bench/` (25 g1-pulse-ss jobs, 2026-11-22 00:31Z to 2026-11-23 11:27Z) at commit 3f2bba8. Control: the 25 S1 g1-pulse runs (provenance commit 628f635, clean; the declaration wrote "826b894 code", whose search code is identical). The default path is unchanged (`tests/test_search_g1.mjs`, rerun today: 5/5).
- Integrity (`runs/research/s2/eval/integrity.json`): 25/25 verified and as declared (budget, seed, base, frozen safe-set knobs, clean commit 3f2bba8), same game-file hashes as the control, game 0.6.3.
- Audit: `lap_audit.mjs` in a fresh process per track re-replayed all 25 final laps from t = 0. 25/25 finish at the reported frame and pass the game's Verify (`eval/audit.json`).
- Scorer: `tools/score_s2.py`, unchanged since the declaration (`eval/score.json`). Full write-up: `docs/research/s2-eval-report.md`.
- Base laps and gaps: PolyTAS (github.com/nickita-khylkouski/polytrack-tas, MIT).
Result (declared):
- **Primary:** g1-pulse-ss faster than g1-pulse in **18/25** pairs (bar 15; 5 losses, 2 ties). Median paired difference **+11 ms**, bootstrap CI [3, 37]. Exact Wilcoxon on the 23 non-zero pairs, **p = 0.030**. **PASS.**
- **Per track (control − ss, ms):**
    - summer-5: −29, −11, −10, 11, 0 (1/5, median −10);
    - winter-3: 45, 50, 81, 39, 37 (5/5);
    - winter-5: 11, 15, 6, 10, 0 (4/5);
    - desert-1: 47, 3, 8, −60, −61 (3/5; seed 5 stays at the base lap);
    - summer-7: 37, 38, 21, 24, 35 (5/5; the control never gains here).
- **Gap recovered, median ss / control:** summer-5 0.24 / 0.22; winter-3 0.52 / 0.24; winter-5 0.07 / 0.006; desert-1 0.52 / 0.48; summer-7 0.35 / 0. Pooled 0.28 / 0.18 (the pooled median is from the exploratory script).
- **Finished share of passes, median ss / control:** summer-5 0.54 / 0.85; winter-3 0.74 / 0.71; winter-5 0.11 / 0.79; desert-1 0.29 / 0.88; summer-7 0.40 / 0.71. The risk stated in the declaration is real: the value often prefers windows that do not finish.
- **Best laps** (headless replay from t = 0 plus game Verify; context only, PolyTAS is faster on every track): summer-5 49.704 s, winter-3 34.281 s, winter-5 18.288 s, desert-1 25.048 s, summer-7 31.091 s.
Exploratory or reported, not gated (`runs/research/s2/eval/4*.json`):
- **Lookup misses** (declared as reported): 42–64% per track (summer-5 42%, winter-3 46%, winter-5 64%, desert-1 61%, summer-7 48%).
- **Gain location vs the horizon** (declared as reported): total / before-horizon gain summed over tracks and seeds is 1074 / 1281 ms for ss and 727 / 827 ms for the control. On summer-5 and desert-1 ss has more pre-horizon gain (397 vs 310; 306 vs 292) but less total (209 vs 248; 261 vs 324). On summer-5 it gives back 188 ms after the horizon, against 62.
- **Gain vs ticks:** first gain at 13% of budget on summer-7 and winter-3; the control first gains later (winter-3) or never (summer-7). On summer-5 and desert-1 ss first gains later (26% vs 13%), and on winter-5 too (63% vs 39%).
- **Compute:** equal ticks (max overshoot under 0.8%); 34.9 h wall against 31.6 h (the machine is shared, so wall times are not a fair comparison).
Erratum to the S2 declaration: its risk note gives the dev safeset finished counts as "7–13 of 32–45" on all three rounds. Round 2 was 2 of 41 and 10 of 40, so the range was 2–13. This does not touch the arms, rule or scorer.
Decision: **continue is allowed by the rule; the evaluator stops here.** S2 passes as declared. S3 (learned policy or value) is outside the remit and needs the user's approval.
Paper impact: new declared positive, "a sampled safe-set value makes G1 faster on the known-gap benchmark (18/25, p = 0.030)". Bounds: it rests on winter-3, summer-7 and winter-5; desert-1 is 3/5 with two large losses, summer-5 (the primary track) is 1/5 with median −10 ms (CI [−29, 11], p = 0.625), so no improvement is shown there. Per-track n = 5 comparisons cannot be significant (floor p = 0.0625). Why S2 helps some tracks is untested. Safe-set finishes fewer passes on four of five tracks. Draft §X, abstract, conclusion and claims table updated.

## 2026-11-26: Direction critique after S1, ablation and S2 (five independent critic agents)
Phase: horizon-gated search, after S2 | Gate: none (review; no new data, no CPU queue use)
Question: are the direction and the S1/ablation/S2 claims still sound enough to build S3 on or to write up as they stand?
Method: five critic agents (statistics; novelty with web search; narrative and venue; code confound hunt; strategy) read the log, eval reports, draft, code and run JSONs independently. Full record: `docs/research/critique-2026-11-26.md`.
Result (offline reanalysis by the critics, exploratory):
- S1 result is robust on these five tracks: sign test p = 1.4e-4, track-stratified permutation p = 2e-4, survives dropping any single track. With the track as the unit (n = 5), sign-flip p = 0.125.
- The S1 attribution ("pulse patterns are why") is confounded by key mix. Random edits flip throttle and brake about half the time, including removing held UP; pulse edits are about 88% steering and smaller (65–85 vs 107–118 frames). No coloured-noise baseline exists. The ablation shares its effective control with S1 (g1-random = M1's code at beam 1; r = 0.86 with the S1 differences), so it is attribution, not replication.
- The S2 explanation is probably wrong. The safe-set score drops M1's line and heading penalties inside a 2 m / 30° tube (`safeset.mjs:84`). On summer-7 and winter-3 every seed's first gain came while the safe set held only the base lap. With the track as the unit, sign-flip p = 0.375; leave-one-track-out p = 0.20–0.27; Holm over the S family gives 0.06.
- Seeds do not pin 16-thread runs (shared Atomics), and the replicate SD has never been measured. Gap recovered has a floor (summer-7, winter-5) and an undefined ceiling.
- Novelty: the replica, the compute-matched TAS study, the known-gap protocol and the declared negatives are new. G1 belongs to the RHEA family, pulse is coloured-noise-adjacent, S2 is LMPC, and the horizon is a Lyapunov predictability time.
Decision: **no S3 now** (all five critics agree). Re-frame the paper as an exact-engine benchmark plus a controlled, compute-matched study of TAS-style search. Any further method claim needs a declared mechanism round first: coloured-noise and key-mix-matched baselines for S1, a tube-M1 control for S2, a fixed-seed replicate SD, on fresh seeds 7–11. Its size is the user's choice. Contact Kodub now. Until then the paper wording is restricted:
  - "the pulse operator distribution beats the random-edit operators on these five tracks";
  - "an end score that drops line and heading penalties near stored laps helps on three tracks; the sampled-value mechanism is untested".
Paper impact: S1 claim narrowed (result kept, attribution pending). S2 explanation withdrawn pending the tube control. Statistics are to be reported per track and with the track as the unit. Draft fixes listed in the critique file (§6.9, §X title, conclusion, horizon wording). Citations to add are listed there too.

## 2026-11-26: Mechanism round declaration: what in S1 and S2 actually helps? Written before any mechanism-round data
Phase: horizon-gated search, mechanism round | Gate: attribution of the S1 and S2 positives (critique 2026-11-26; user chose the full round, 2026-11-26)
Question: (F1) does the *structure* of pulse proposals matter, beyond changing fewer frames and leaving the throttle alone? (F2) does S2's gain replicate on fresh seeds, and does it come from the multi-lap sampled safe set or only from dropping M1's line and heading penalties near the reference lap?
Benchmark: the S1 known-gap benchmark, unchanged (five tracks, PolyTAS base positions, `score_multitrack.budget` budgets; PolyTAS: github.com/nickita-khylkouski/polytrack-tas, MIT, credited). **Fresh seeds 7–11.** 16 threads. All arms: `search_g1.mjs --beam 1 --candidates 128`, at the commit of this declaration.
Arms (new operators in `tools/polysim/mechanism.mjs`, `--value tube` in `search_g1.mjs`):
- **g1-pulse**: `--proposals pulse` (the S1 tested arm, rerun on the fresh seeds).
- **g1-colored**: iCEM-style coloured noise. Unit-variance Brownian (1/f²) noise × σ is added to the per-frame steering value or pedal and quantised back. Window lengths, op count and op mix (steer 0.7 / brake 0.15 / throttle 0.15) are as pulse. **σ = 0.43**, set offline before any search run so that mean frames changed per candidate matches pulse: 74.0 vs 73.0 over one-segment windows on the five base laps (`tools/polysim/diagnostics/calibrate_colored.mjs`).
- **g1-keymix**: M1's Phase 2 random edits with the key mix matched to pulse (LEFT 0.35, RIGHT 0.35, DOWN 0.15, UP 0.15). A "remove" drawn on UP becomes a flip, so held throttle is never deleted.
- **g1-solid**: pulse with the PWM period equal to the window, so each op writes one block. Mean frames changed 72.8 vs 73.0.
- **g1-pulse-ss**: `--proposals pulse --value safeset` (the S2 tested arm, knobs frozen as in the S2 declaration).
- **g1-pulse-tube**: `--proposals pulse --value tube`. The same safe-set score (`safeSetScore`, r = 2 m, heading 30°), but the set holds only the current reference lap and is rebuilt when it changes. No multi-lap content.
Offline key-mix facts, measured before data (mean changed frames per candidate, five-lap average): pulse 73.0 (steer 62.5, UP 5.1, DOWN 5.9); random 114 (UP 36, DOWN 28); keymix 88 (UP 13, DOWN 15); colored 74 (steer 58, UP 9, DOWN 9); solid 72.8.
Rules (per comparison: tested arm faster in ≥ 15/25 (track, seed) pairs AND median paired difference > 0 AND Holm-adjusted exact Wilcoxon p < 0.05; ties count as not faster):
- **Family F1** (Holm over 3): g1-pulse vs g1-colored; g1-pulse vs g1-keymix; g1-pulse vs g1-solid.
- **Family F2** (Holm over 2): g1-pulse-ss vs g1-pulse (S2 replication on fresh seeds); g1-pulse-ss vs g1-pulse-tube (does multi-lap content matter?).
Interpretation, fixed now:
- **vs colored passes:** pulse structure beats frames-matched coloured noise. Fails: "pulse = coloured noise" cannot be rejected.
- **vs keymix passes:** the S1 gain is more than key mix. Fails: the S1 attribution is narrowed to key mix and edit size.
- **vs solid passes:** the pulse train itself matters. Fails: duty and window changes suffice.
- **F2 replication fails:** S2 is "passed once, not replicated".
- **F2 replication passes and ss vs tube fails:** S2's gain is attributed to penalty removal near the reference, not the sampled multi-lap value.
- **Both F2 comparisons pass:** the multi-lap value matters.
Reported, not gated:
- g1-pulse-tube vs g1-pulse;
- per-track paired comparisons in absolute ms (primary presentation);
- exact sign-flip over the five track means (track as the unit);
- leave-one-track-out p;
- gap recovered (descriptive; floor tracks flagged);
- finished share and lookup misses;
- **fixed-seed replicate SD**: g1-pulse seeds 2–6 rerun on summer-5 and winter-3, against the S1 bench runs, and how many are identical (16-thread runs are not pinned by the seed).
Kill rules: no rerun with other parameters, seeds or budgets under this declaration. A failed comparison is reported as written. S3 stays outside scope.
Scorer: `tools/score_mech.py` (Holm, track sign-flip, leave-one-out, replicate SD; asserts each run's arm parameters, budget, seed, base, verification and clean provenance), tests `tests/test_score_mech.py`. Operator tests: `tests/test_mechanism.mjs`. The default path is unchanged: `tests/test_search_g1.mjs` golden sweeps pass for pulse and random through the new `proposalFor`.
Queue: `runs/research/mech/queue.txt`, 160 jobs (150 bench + 10 replicate), interleaved seed → track → arm so a partial queue still pairs. Output root `runs/research/mech`. About 224 h (~9.3 days) at the S2 bench throughput.
Every reported lap: full headless replay from t=0 plus game Verify. Nothing is submitted anywhere.

## 2026-12-17 — Mechanism round evaluated and paper directions reviewed

Phase | Mechanism round after S2, using the original 26 November declaration.
Question | Which proposal and terminal-score effects survive matched controls?
Method | Evaluated the completed 5 December queue with the unchanged `tools/score_mech.py`. Ran `lap_audit.mjs` from t = 0 per track against the local PolyTrack 0.6.3 cache. No additional search. The 123 jobs at `8e17de7` and 37 at `81522d3` use identical search and scoring code. All 160 final frames and game Verify checks passed. See [evaluation and per-track diagnostics](mech-eval-report.md), [score](../../results/research/mech/eval/score.json) and [audit](../../results/research/mech/eval/audit.csv).
Result | Fresh seeds 7–11, 25 pairs per contrast. F1 pulse vs key mix passes (17 wins, +7 ms [0, 18], Holm p = .000046). Pulse vs coloured (14 wins, +2 [0, 16], .06073) and solid (12 wins, 0 [0, 5], .20689) fail. F2 multi vs standard replicates (19 wins, +27 [4, 39], .01584). Multi vs current lap fails (12 wins, 0 [0, 4], .36828). Only 5/10 fixed-seed repeats matched the original time. Replicate SD was 5.54 ms and 3.26 ms on Summer 5 and Winter 3. One Desert 1 run passed the frozen target by 5 ms. No record claim.
Decision | Close the declared round. Its interpretation favours relaxed tracking penalties. The single-reference control also changes alignment, so a direct penalty-only test would be needed for causal attribution. No evidence for a unique pulse-train or multi-lap advantage. No S3 work.
Paper impact | Updated claims. Recounted the Summer 5 A1 raw profile using the scorer's changed-input denominator (open edits before crossing 5). Of 16,780 changes, 1,208 finished within the bounds, all at the original time. The survival numerator remains zero. [Research directions and related work](paper-directions-2026-12-17.md) are proposals only. No new experiment declared, permission request sent or artifact released.

## 2026-12-17 — Direction A, controlled study and offline verification for ACG 2027

Phase | Analysis and manuscript after the declared mechanism round, using branch `chaos-horizon` at `81522d3` and the complete private reports. No later search phase started.
Question | Can a planner use a fast lap as a continuation and as a scoring reference when optimising the best verified time under a fixed simulation budget?
Decision | The user selected the controlled study and ACG. See [the plan](../paper/acg2027/PLAN.md), [conference research](../paper/acg2027/conference-brief.md) and [decision history](../../results/research/acg2027/decisions.md). Kodub's 13 December reply, supplied by the author, permits research and bars automated leaderboard uploads. [Permission summary](../paper/kodub-permission-request.md). The work stays offline. The author retains sole responsibility for scientific review, revision, disclosure and submission.
Provenance | The private records contain all 300 jobs. `tools/acg_evidence.py` reconstructs 11 comparisons comprising 255 pairs with shared controls. `tools/acg_audit.py` checks all original reports, including the 38 mechanism jobs missing from the 3 December snapshot, against [runs.csv](../../results/research/acg2027/runs.csv). Fifteen earlier jobs use retrospective provenance. The other 285 record the source revision, game and track hashes. Total main search cost 597,892,898,741 ticks, 376.68 summed elapsed job-hours. Maximum overrun below 0.843%. All accepted improvements appear within nominal budgets. Removing 8,272,000 ticks from every budget changes one human M1 result by 3 ms and no decision.
Replay | `tools/polysim/acg_audit.mjs` reproduced 50 human and 37 TAS recordings on the 17-track set and 300 search outputs, each from zero without snapshots and with offline game verification. `tools/polysim/acg_development.mjs` separately verified 30 human Summer 5 development outputs against the same engine. These cover E2 small edits, P4b ranking, the line archive and sensitivity allocation, sharing existing M1 controls. The 30 jobs cost 90,224,445,234 ticks and 37.59 summed hours. None entered the 300-job panel. The browser discrepancy remains. Runtime Node.js 24.11.1, PolyTrack 0.6.3. [Reduced evidence](../../results/research/acg-audit/README.md) excludes recordings, player names and game assets.
Profiles | Recounted 25 sensitivity profiles. Of 97,369 changed-input open-loop probe trials on the five TAS starts, 8,978 finished, 4,485 tied and 4,493 lost time. The other 88,391 did not finish within the allowances. No improvement. The initial human AUC criterion failed (.665). The revised score's transfer AUC was measurable on only one of four tracks, so this test failed too. On the human and Desert 1 starts, ranking by lateness outperformed the revised score (.872 versus .838 and .828 versus .790). Exact discrete placement preserves the ordering. This is an explanatory sensitivity check. The separate broad horizon-location test passed on all four tracks.
Continuation | [Replacement design](../paper/acg2027/suffix-plan.md), written after the initial results and before the interventions. `tools/polysim/acg_suffix.mjs` tested both cuts on 300 outputs plus six intact starts. For 179 improved forward outputs with changed first halves, original fixed controls gave zero finishes and position alignment two slower finishes from one repeated prefix. Of 179 changed and improved checkpoint outputs, 176 led their start, representing 161 distinct leading prefixes. Original checkpoint controls produced no finishes for these 176. Position alignment finished twice, losing 1,069 and 1,799 ms. All own continuations and intact bases passed. Removing the intermediate checkpoint cutoff left all 612 case records unchanged. These are observations conditional on the selected prefixes.
Robustness | The same stream labels recur across tracks. Both fresh positive contrasts had positive mean gains at every seed. Flipping whole seed blocks gives p = .0625 in each case. The Multi vs Standard whole-track p is .1875. Tied-rank and within-track label tests retain both positive decisions under their assumptions. At a common observed elapsed-time cutoff per track, Multi won 18/25 versus Standard (median +25 ms) and Pulse won 13/25 versus Key mix (+2 ms). The latter misses the original win threshold. These checks retain the primary tick-matched decisions and limit the scope of inference to the fixed panel.
Next | Complete the [timing sensitivity](../paper/acg2027/offset-plan.md) and [initial pass reconstruction](../paper/acg2027/pass-plan.md). Treat both as exploratory diagnostics. No leaderboard access, new optimiser or benchmark release.

## 2026-12-17 — Can a single timing correction preserve a lead?

Phase | ACG revision after [internal review](../paper/acg2027/review-r1.md). Exploratory, no new optimiser or selection rule.
Question | Can restarting the recorded controls at a better time preserve a gain that is lost when the checkpoint crossings are synchronised?
Method | The [timing plan](../paper/acg2027/offset-plan.md) covers every integer offset from −200 to +200 ms, with a nested ±100 ms analysis. `tools/polysim/acg_offsets.mjs` ran the original engine from the saved checkpoint state without intermediate deadlines. For each distinct start, crossing tick and prefix byte string, count all 401 offsets including failures. The final allowance remains the original duration plus two seconds. Node.js 24.11.1 and PolyTrack 0.6.3, search commits and game hashes as above. [Program, plan and input hashes plus the full outcome array](../../results/research/acg-audit/offsets.json). The grid consumed 1,337,926,222 simulated suffix ticks, separate from the 300 searches.
Result | 173 cases, 69,373 trials and [14 finishes](../../results/research/acg-audit/offset_finishes.csv). All 14 passed replay from zero and offline verification. Each intact start only finished at zero offset. All three changed A0 controls saved time at the original absolute clock. Three of the 164 distinct forward prefixes finished, each at one offset, all leading on Desert 1. Two finished 351 and 383 ms slower. Only Multi seed 2 saved time with a +20 ms offset (25,110 ms versus 25,139 ms, original 25,048 ms). None of the 161 leading prefixes retained the full gain. Both grid widths agree. See the [independent audit](../paper/acg2027/offset-review.md).
Revisions | The [input comparison](../../results/research/acg-audit/start_overlap.json) confirms that the Summer 5 leaderboard and TAS starts share their first 31,570 ticks including checkpoint five. Historical `human` labels identify the leaderboard source only. The two start and prefix combinations count separately because the suffixes differ. All 164 changed forward prefixes have distinct retained bytes. Excluding Summer 5 from Multi versus Standard leaves 15 wins, one tie and four losses (median +31 ms). Omitting Winter 3 instead reduces the mean from 20.72 to 11.50 ms (unadjusted p = .113).
Decision | Report a bounded test of reusing inputs on selected prefixes. This is an optimistic choice of timing with hindsight, outside the simulation budget. It says nothing about the value of searching these shifts online. Check failures as well as finishes with the separate [direct replay design](../paper/acg2027/offset-replay-plan.md).

## 2026-12-17 — Can a state used for scoring supply its own continuation?

Phase | ACG revision, independent reading after round two. Retrospective analysis of the [same checkpoint cases](../paper/acg2027/match-plan.md), with earlier offset outcomes known.
Question | Does the nearest eligible row of the starting lap also give a usable suffix on a leading prefix? Does the timing result persist when the recorded pass still used the starting reference?
Method | `node tools/polysim/acg_match.mjs` followed by `python tools/acg_robustness.py` and `python tools/acg_verify.py --strict`. PolyTrack 0.6.3 and Node.js 24.11.1. The [raw reduced record](../../results/research/acg-audit/matches.json) includes source file, plan, helper and parent report hashes. For each of 173 prefix and start combinations, reconstruct the crossing from tick zero, call the real end scores with only the starting lap stored, verify the output's own finish, then from a new car play the prefix and the controls from the matched row. Crossing, trace and continuation simulations totalled 12,854,624 ticks before additional verification. All matches fell within the earlier offset grid. Compare the last accepted reference of 179 improved forward outputs with prior incumbents and the corresponding pass. Retain all 176 leading outputs and their 161 distinct states by the prefix rule above.
Result | [Counts](../../results/research/acg-audit/match_counts.csv) and [per-case records](../../results/research/acg-audit/match_cases.csv). The two scores chose exactly the same reference row on all 161 distinct leads, within one tick of the starting lap's checkpoint. Single assigned a cost below the starting time to 157 states. Tracking on the same elapsed-plus-remaining-time scale assigned it to 99. On a common row the difference is exactly the distance and heading penalties. No matched continuation finished. The six intact controls all finished exactly. In actual fresh searches, fallback occurred on 7,101,306 of 12,695,019 calls with Single and 6,319,498 of 12,675,669 with Multi. The denominator includes finishes and truncated rollouts.
Reference | For 37 leading outputs, representing 28 distinct prefixes, the successful pass used the original starting lap as reference. The 401 shifts yielded only one finish in this subset, 383 ms slower. For 29 outputs with only one accepted update, representing 23 distinct cases, none finished at any shift. These are overlapping subsets. The single partial recovery on Desert 1 arose in a later pass using an improved reference.
Decision | The initial controls can fail after a good spatial match. This concerns observed successful outputs and a specific timing correction. These rescored states need not have been scored during planning. Do not claim calibration, a unique mechanism for the score gains, or a test of the parent suffix when a worker used a different reference.

## 2026-12-17 — Full timing grid independently replayed from tick zero

Phase | ACG verification after the timing study, completed 07:28 UTC.
Question | Did the use of saved states produce false failures on the grid?
Method | `node tools/polysim/acg_offset_replay.mjs 5` on the same PolyTrack 0.6.3 and Node.js 24.11.1 files. Per [plan](../paper/acg2027/offset-replay-plan.md), create a new car from the start, build the whole input array before play, compare crossing and final ticks, and apply no intermediate deadline. See [the separate array with program and input hashes](../../results/research/acg-audit/offset_replay.json). It records 2,608,940,233 ticks.
Result | All 173 keys and 69,373 outcomes matched the saved-state implementation, including 69,359 nonfinishes within the allowance and all 14 finish times. Checked by full array equality and the reduced-data verifier.
Decision | Treat this as verification of the original grid. No new trials enter the result. The agreement holds on this engine and these inputs. It does not establish browser parity.

## 2026-12-17 — Reconstruction of matched initial passes

Phase | ACG verification, completed 09:09 UTC.
Question | Before worker histories diverge, which passes finish by reproducing the base inputs, which change them, and which save time?
Method | [Exploratory plan](../paper/acg2027/pass-plan.md) set after viewing the first-pass logs. `python tools/acg_passes.py --replay --jobs 10` called `tools/polysim/acg_first_pass.mjs` offline for workers 0–15 and seeds 7–11 on five TAS starts. Node.js 24.11.1, PolyTrack 0.6.3, deterministic streams 1000 times the seed plus worker index. [Reduced outcomes, source and plan hashes](../../results/research/acg-audit/first_replay.json). Replayed Standard and Single only. Multi's 400 first results agree with Single in the logs. Workers share a base within track. Treat them as paired diagnostics within runs.
Result | All 800 results matched the archived logs, including 255 failures. All 545 returned laps passed replay from the start and the game's offline verifier. [By track and score](../../results/research/acg-audit/first_replay_summary.csv), Standard had 360 finishes and 21 improvements. Of its 111 tied times, 108 exactly copied all inputs. On Winter 5 every one of its 70 ties did so. On Winter 3 all 62 finishes were slower. Single had 185 finishes and 33 improvements. Its one tied time used changed inputs. On Winter 5 and Winter 3 Single improved two and twelve times respectively. On Desert 1 it improved five times versus 13 for Standard.
Cost | Standard 6,160,094,186 steps and Single 6,023,121,096. These diagnostic passes totalled 71.31 process CPU hours and 71.19 summed elapsed hours across concurrent processes. Timing covers the reference and sweep only. It cannot recover the original wall cost. The checks are outside the 300 historical jobs.
Decision | Retain both the first-pass and matched-budget results. A high completion rate can arise through repeating the base exactly. The direction of the difference in gains depends on the track. The first passes are paired by initial stream and count, with unequal costs. They do not isolate any single penalty or provide extra independent seeds.

## 2026-12-17 — Direction A author draft for ACG 2027

Phase | Conference preparation concluded at 09:17 UTC. The [working plan](../paper/acg2027/PLAN.md) distinguishes this session from the conference deadline.
Method | Rebuild [When Can Search Reuse a Fast Racing Replay?](../paper/acg2027/paper.pdf) via `python tools/acg_package.py` with the [pinned analysis packages](../paper/acg2027/requirements.txt). Two environments independently produced identical delivery hashes. The [source ZIP](../paper/acg2027/paper-source.zip) rebuilt the PDF, bibliography and figure descriptions in an empty directory. A test edit of the bibliography changed the PDF and undo restored its exact bytes. The separate [numerical ZIP](../paper/acg2027/replication.zip) regenerated all four tables, both figures and 20 diagnostic summaries. Its 23 tests passed outside the repository with no simulator files. The full project checks passed with pytest 8.4.2 (600 CPU tests plus five CUDA checks), Node.js 24.11.1 (102 tests), Ruff, PML manifest validation and Git's whitespace check. The package uses pytest 9.2.0 for the isolated numerical tests.
Result | The exact 12-page PDF has SHA-256 `dd4efdd933bc81f29721dbcf3c13429a77c2cc9eb609dfb9a3937ce157743564`. See [all hashes](../paper/acg2027/SHA256SUMS), [research checks](../paper/acg2027/research-plan.md#readiness-checklist), [numerical audit](../paper/acg2027/offset-review.md) and [final internal verdict](../paper/acg2027/review-r3.md#final-sign-off-on-the-wording-revision). The conference-style reviewer rated the draft strong accept and recommended a top-paper shortlist. A separate reader rated the revised study accept. These judgments are internal.
Decision | Hand over to the sole author, Sam Ethan Mathew, Carnegie Mellon University. The [author guide](../paper/acg2027/author-review.md) records substantial AI assistance and the need for author-led scientific assessment, revision, verification and approval. No public uploads, external messages or conference submission. Kodub authorised research use with no automated leaderboard uploads. ORCID remains deferred. The author reported no funding or competing interests.

## 2026-12-17 — Direction A prospective scoring experiment

Phase | Follow-up to Phase 6, planned at 13:27 UTC before new simulations, with the prior study frozen on `chaos-horizon` at `81522d3` plus its existing paper and audit files.
Question | Holding the reference match fixed, does relaxing distance and heading penalties change effective commitments, retained gains and performance away from the original tracks?
Method | [Prospective plan](../paper/acg2027/extension/protocol.md) with SHA-256 `554a62fef53f483684c53ec2e7cd47e2b59416669014dabb19b3ba5c41760fa9`. The frozen control reconstruction has SHA-256 `c0467a57c00bbde5d0b5a5941e48c9b3660b081165afbbda31cf68b3ada0c69b`. Compare 400 continuous first passes to existing controls and run 200 new pairs with one disputed commitment each, including unsplit cases. At most 12,659,179,200 worker steps. The controllers record code, input and schedule digests privately under `runs/research/acg-extension`. Local engine only. No leaderboard activity.
Decision | Proceed to all eleven remaining eligible tracks at 30,880,000,000 worker steps total only after validation, 40 or more split streams and five or more strict retained wins on two or more tracks. The planned transfer statistic is a two-sided sign test on the mean paired difference with whole-track flips. Retain all outcomes, including an inconclusive result. No new result has been examined.

## 2026-12-17 — Reject the first scoring launch on the simulator identity check

Phase | Direction A at 13:43 UTC. The [prospective design](../paper/acg2027/extension/protocol.md) is unchanged.
Method | The first controller sealed conditions `5f2905bd26e3679f517e0af88d7b353dd0161785a4111ff6eb21c21cd92cae4e` at 13:29:30 UTC. Winter 5, seed 7, worker 0 failed the full-byte prefix check. Stop before collecting any accepted record. Reproduce the first pool alone. The first candidate's 227-byte endpoint differed at byte 0, with low bytes 233, 235 and 237 for IDs 1001, 1003 and 1005. The simulator starts `nextCarId` at 1000 and increments it with each car it constructs. Input choices, step counts and random draw counts agreed across copies of the first pool.
Decision | Reject this entire launch, including all 15 unfinished jobs terminated at 13:43:06 UTC, and preserve the failed check and conditions privately in `runs/research/acg-extension/preflight/`. Runtime before rejection was about 14 minutes with 16 processes. That work and two one-pool integrity reproductions are development overhead outside the study counts. Initialise a fresh engine per arm. Keep the full-state hash and the same 400 streams, orders, budgets, gates and outcomes. Report an error immediately in future and retain a rejected raw record for diagnosis.

## 2026-12-17 — Launch after the car identifier check

Phase | Direction A at 13:43:53 UTC. Reproduction of the first Winter 5 pool gave identical hashes in all three worlds, each at 535,306 steps. See the [independent checks](../paper/acg2027/extension/checks.md).
Method | Use the same [prospective protocol](../paper/acg2027/extension/protocol.md). The new private conditions digest is `9ef474e2996b6356eead430bf70793f33cbaac49fec7b57ce57db3bfec259dae`. Invoke `python tools/acg_penalty_runs.py --jobs 16` with Node 24.11.1 on the path.
Decision | Continue only with verified full-state agreement. Retain separate records of debugging and validation overhead. No successful development outcome was inspected for the repair.

## 2026-12-17 — Penalty experiment passes its feasibility rule

Phase | Direction A, 18:56 UTC. [Prespecified plan](../paper/acg2027/extension/protocol.md). [Complete gate](../../results/research/acg-extension/gate.json) SHA-256 `da447b9876a7b3f578dac26c8deb1bce051fb86671889112666e66e0212931b5`.
Method | All 800 new first passes consumed 12,221,307,532 steps. Reconstructed controls matched the archive, all paired prefixes agreed through the first effective disagreement and all 500 finishes passed fresh checks. Rebuild the [stream records](../../results/research/acg-extension/development_pairs.csv) with `python tools/acg_penalty_analysis.py --dev-only`.
Result | At 400/400 first disagreements, 375 at 0 ms and 25 at 1,000 ms, the old score kept the unedited segment 398 times. Relaxed retained a better outcome 31 times, tied 349 and lost 20. It improved on 32/400 passes with 187 finishes, versus 21/400 with 360 finishes. Once had 135 finishes and 14 improvements, paired Standard 178 and ten. The two-sided descriptive intervals in [the summary](../../results/research/acg-extension/development_summary.json) resample five seed blocks. All observations including failures are retained.
Decision | Criteria met. At 18:56:40 UTC launch all 110 fresh, shorter searches on the eleven other eligible tracks via `python tools/acg_transfer_runs.py --jobs 16`. Transfer manifest digest `0059d0c90dd6ffb95a17597b0d87282a0b3341a21aac5a6d84b6df90b2cc8eab`. Independently pursue the [exploratory first-split audit](../paper/acg2027/extension/split-plan.md) prompted by the 398 unedited controls. It has no effect on transfer, scheduling rules, eligibility or inference.

## 2026-12-17 — Physical and score reconstruction

Phase | Direction A exploratory audit, completed at 20:41 UTC. [Protocol](../paper/acg2027/extension/split-plan.md) and [400 first-split records](../../results/research/acg-extension/splits.json), data digest `a8614b2f21f838f69a44a7c8cedbccb6b85ebda813d7591f92d28ddaf610fed0`.
Method | Reproduce every pool through the split, compare all prior digests and replay both commitments from the start without saved states. Additional cost 233,272,200 steps. See the [analysis](../../tools/acg_split_analysis.py).
Result | Every pair had different positions after the committed second, with median separation 0.034421 m. All 400 ranking reversals were strict. At lookahead the original score put the Relaxed choice behind by median 42.609 ms. Under Relaxed it led by median 1 ms. The lead in matched time before the speed term was exactly one tick in 311/400.
Decision | This raises a rounding concern. Check the two rankings using [local interpolation of matched time](../paper/acg2027/extension/timing-plan.md), with the other terms unchanged. This is post hoc and addresses ranking sensitivity only. The planned transfer comparison is underway with no result inspected.

## 2026-12-17 — Timing sensitivity at the first disputed edit

Phase | Direction A exploratory replay, completed at 22:25 UTC. [Plan](../paper/acg2027/extension/timing-plan.md) and [time refinements](../../results/research/acg-extension/timing.json), data digest `775ada5fa9e3fd059781d5b8983affdd0c1f6fe8443bb592351728667509f6b7`.
Method | Check the 51,600 original candidate evaluations and all pool hashes. Replace only the recorded match time by a local projection, correcting at most 0.5 ms. Added cost 232,422,200 steps. Run `python tools/acg_time_analysis.py`.
Result | The original two candidates kept opposing strict rankings in 399 of 400 pools. After reranking whole pools, all 400 pairs still chose different controls. Standard kept 400 choices and Relaxed kept 238. See the [individual comparisons](../../results/research/acg-extension/timing_cases.csv).
Decision | Separate the existence of a switch from sensitivity of the specific edit. Inspect [intermediate weights](../paper/acg2027/extension/weight-plan.md) on the same pools, with no new simulated time. At 22:14 UTC a [separate exploratory reconstruction](../paper/acg2027/extension/horizon-plan.md) began on the 196 improved original outputs and six intact controls. The prospectively planned comparison is unchanged. No outcome from it has been used.

## 2026-12-17 — Sensitivity of edited controls to the scoring rule

Phase | Direction A, post hoc. The [weight analysis](../paper/acg2027/extension/weight-plan.md) evaluates the original pools without more simulation. The prospective transfer analysis stays separate.
Method | Solve the lower envelope of the 129 score lines per opportunity using exact rational arithmetic on the stored scores, with tie order preserved.
Result | With half of the original gated penalties, 382 choices matched Standard, 11 matched Relaxed and seven were different. Across all weights, 274 pools chose at least one additional input over an interval of positive width. The timing correction changed 162 of 400 Relaxed choices, including 79 that switched between tied inputs. See the [independent check](../paper/acg2027/extension/diagnostic-review.md).
Decision | Among 200 Once opportunities, 84 had different timing-corrected choices and these included nine of the 14 original wins. The [Refined Once study](../paper/acg2027/extension/refined-plan.md) was chosen after inspecting this breakdown. From 22:31 UTC run those 84 branches and five unchanged controls. Reuse the original outcomes of all 116 unchanged opportunities.

## 2026-12-17 — Locate failures after the checkpoint

Phase | Explanatory analysis for the results companion, 22:45 UTC. See [the plan](../paper/acg2027/extension/progress-plan.md).
Method | Reproduce the 161 matched failures, successful original continuations and repeated alignment from tick zero, plus the six intact starts. Measure local scores after one and three seconds and time to the next mandatory checkpoint, with no intermediate pruning. Retain every failure.
Decision | These are known endpoints with new intermediate measurements. They may explain what a close match means. They cannot validate a predictor or change the 11-track design.

## 2026-12-17 — Checkpoint progress and paper cutoff

The [progress measurement](../../results/research/acg-extension/progress_summary.json) completed at 22:56 UTC. All 501 branches and 18,807,589 additional steps passed validation. Of 161 leaders replaying the matched controls, 123 projected a gain after three seconds. Exactly 101 reached the next checkpoint, with 58 ahead, one tied and 42 behind. None finished. Repeated alignment yielded 67 leads at that checkpoint and two late finishes. The successful continuations yielded 160 leads and 161 improvements by selection.

The [December author draft](../paper/acg2027/extension/README.md) includes these results. The [public snapshot](https://github.com/SamEthanMathew/polybot-research/tree/c266ad84d6dd7190b2991ede1cf886a698a361ee/docs/paper/acg2027/dec17) omits private correspondence, contact details, source recordings, private archives and any unfinished outcomes. See the [handoff](../paper/acg2027/extension/handoff.md) for the ongoing local experiments and revision checks.
