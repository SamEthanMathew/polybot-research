# S1 evaluation report: pulse-pattern forward search (G1) vs M1 on the known-gap benchmark

Written 2026-11-19 (S1 primary) and 2026-11-21 (ablation, §6) by the detached evaluator (`runs/research/s1/evaluator/`). Declaration: log "S1 declaration"
(2026-11-16, commit 628f635). Base laps and known gaps come from PolyTAS (github.com/nickita-khylkouski/polytrack-tas,
MIT), credited. Every lap below is a full headless replay from t = 0 plus the game's own Verify (game 0.6.3). None is
in-browser verified, and none is a record: PolyTAS has the faster lap on every track.

Data: `runs/research/s1/eval/` (gitignored). Code: G1 runs at 628f635 (clean); summer-5 M1 at 628f635 (clean); the
other four tracks reuse the A2 M1 runs (943105b ×16 and 2ef76f0 ×4, clean, same base, budget, seeds and code path,
as declared).

## 1. Integrity (task 1): PASS

`integrity.json`: all 50 runs (25 g1-pulse, 25 m1) have `final_verification.ok` and game Verify true. Budget, seed,
base position and frames, track, candidates = 128, beam 1 / pulse for G1, and game 0.6.3 are as declared. Every
provenance commit is recorded and not dirty, ticks ≥ budget everywhere, and all runs share one set of game-file hashes.

## 2. Independent audit (task 2): 50/50 OK

`audit.json`, `audit/<track>.{json,log}`. In a fresh Node process per track, `lap_audit.mjs` replayed **every** final
lap (not just the best ones the instructions require) from t = 0. Each lap finished at exactly its reported frame and
passed the game's Verify.

| track | best g1-pulse lap | best m1 lap | base (PolyTAS pos.) | fastest PolyTAS |
| --- | --- | --- | --- | --- |
| summer-5 | 49.689 s (seed 2) | 49.729 s (seed 2) | 49.763 s (2) | 49.577 s |
| winter-3 | 34.318 s (seed 6) | 34.370 s (seed 4) | 34.378 s (2) | 34.219 s |
| winter-5 | 18.301 s (seed 4) | 18.306 s (no gain) | 18.306 s (3) | 18.148 s |
| desert-1 | 25.047 s (seed 6) | 25.060 s (seed 6) | 25.139 s (2) | 25.009 s |
| summer-7 | 31.129 s (no gain) | 31.129 s (no gain) | 31.129 s (3) | 31.029 s |

## 3. Declared score (task 3): primary PASS

`score.json`, from `tools/score_s1.py` unchanged since 628f635:

- **Primary, g1-pulse vs m1 (25 pairs):** g1-pulse faster in **17/25** (bar ≥ 15). Median paired difference
  **+8 ms** (bar > 0), bootstrap 95% CI [0, 14] ms. Exact Wilcoxon on the 18 non-zero pairs, **p = 7.6×10⁻⁵**
  (bar < 0.05). **PASS.**
- Paired differences (m1 − g1, ms), seeds 2–6:

| track | diffs | faster | median | 95% CI | Wilcoxon p (n = 5 floor 0.0625) |
| --- | --- | --- | --- | --- | --- |
| summer-5 | 40, 13, 6, 14, 42 | 5/5 | 14 | [6, 42] | 0.0625 |
| winter-3 | 39, 8, −7, 33, 60 | 4/5 | 33 | [−7, 60] | 0.125 |
| winter-5 | 0, 3, 5, 1, 0 | 3/5 | 1 | [0, 5] | 0.25 |
| desert-1 | 13, 41, 14, 24, 13 | 5/5 | 14 | [13, 41] | 0.0625 |
| summer-7 | 0, 0, 0, 0, 0 | 0/5 | 0 | [0, 0] | 1.0 |

The single loss is winter-3 seed 4 (g1 34.377 s vs m1 34.370 s). On summer-7 neither arm gains on any seed.

## 4. Exploratory analyses (task 4). Not declared; they gate nothing.

### 4a. Gap recovered, (base − lap) / (base − fastest PolyTAS) (`4a_gap.json`)

| track | gap ms | g1-pulse median [range] | m1 median [range] |
| --- | --- | --- | --- |
| summer-5 | 186 | 0.220 [0.183, 0.398] | 0.145 [0.091, 0.183] |
| winter-3 | 159 | 0.239 [0.006, 0.377] | 0.000 [0.000, 0.050] |
| winter-5 | 158 | 0.006 [0.000, 0.032] | 0.000 [0.000, 0.000] |
| desert-1 | 130 | 0.485 [0.338, 0.708] | 0.277 [0.185, 0.608] |
| summer-7 | 100 | 0.000 | 0.000 |
| pooled (25 laps) | | 0.183 | 0.000 |

G1 recovers a larger share on three tracks. Neither arm gets beyond 0.71 of any gap, and summer-7 stays at 0.

### 4b. Gain vs ticks, medians over seeds (`4b_gain_vs_ticks.json`)

| track | arm | seeds with gain | first gain (budget share) | gain at 25 / 50 / 75 / 100% (ms) |
| --- | --- | --- | --- | --- |
| summer-5 | g1-pulse | 5 | 0.13 | 7 / 25 / 33 / 41 |
| summer-5 | m1 | 5 | 0.26 | 0 / 14 / 21 / 27 |
| winter-3 | g1-pulse | 5 | 0.26 | 0 / 15 / 21 / 38 |
| winter-3 | m1 | 2 | 0.27 | 0 / 0 / 0 / 0 |
| winter-5 | g1-pulse | 3 | 0.39 | 0 / 0 / 0 / 1 |
| winter-5 | m1 | 0 | — | 0 / 0 / 0 / 0 |
| desert-1 | g1-pulse | 5 | 0.13 | 11 / 32 / 60 / 63 |
| desert-1 | m1 | 5 | 0.13 | 2 / 11 / 28 / 36 |
| summer-7 | both | 0 | — | 0 |

Both arms are still improving at the end of the budget on summer-5, winter-3 and desert-1.

### 4c. Search health, summed over 5 seeds (`4c_health.json`)

| track | arm | passes | finished | faster | aborted |
| --- | --- | --- | --- | --- | --- |
| summer-5 | g1-pulse | 641 | 535 (83%) | 36 | — |
| summer-5 | m1 | 648 | 439 (68%) | 16 | 209 |
| winter-3 | g1-pulse | 663 | 475 (72%) | 25 | — |
| winter-3 | m1 | 652 | 476 (73%) | 2 | 176 |
| winter-5 | g1-pulse | 640 | 501 (78%) | 4 | — |
| winter-5 | m1 | 640 | 525 (82%) | 0 | 115 |
| desert-1 | g1-pulse | 640 | 559 (87%) | 40 | — |
| desert-1 | m1 | 640 | 560 (88%) | 38 | 80 |
| summer-7 | g1-pulse | 687 | 496 (72%) | 0 | — |
| summer-7 | m1 | 693 | 381 (55%) | 0 | 312 |

G1 has no abort rule (it finishes every pass). Its advantage is in faster passes (winter-3: 25 vs 2), not in finishing
more passes.

### 4d. Gain location vs the measured horizon (`4d_gain_location.json`, `gainsplit/`)

Method: `tools/polysim/diagnostics/gainsplit.mjs` (adapted from `tassplit.mjs`). For each base-lap frame, the nearest
point of the final lap (a windowed search that follows the lap) gives the cumulative gain at matched position. Here
"before the horizon" means the cumulative gain at the base-lap time where `score_sensitivity.horizon_remaining_s`
puts the horizon (profiles `multitrack/<t>/a1-profile.json`; summer-5 `summer-5/lapquality/tas-pos2.json`). The
horizon falls at 42.8 / 26.4 / 12.1 / 18.9 / 25.7 s on summer-5 / winter-3 / winter-5 / desert-1 / summer-7.
The final lines stay within 1.3–2.2 m of the base line on summer-5.

| track | arm | Σ gain ms | Σ cumulative gain at horizon ms |
| --- | --- | --- | --- |
| summer-5 | g1-pulse | 248 | 310 |
| summer-5 | m1 | 133 | 172 |
| winter-3 | g1-pulse | 146 | 225 |
| winter-3 | m1 | 13 | 59 |
| winter-5 | g1-pulse | 9 | 0 |
| desert-1 | g1-pulse | 324 | 292 |
| desert-1 | m1 | 219 | 262 |
| pooled | g1-pulse | 727 | 827 (share 1.14; per-lap median 1.13, 18 laps with gain) |
| pooled | m1 | 365 | 493 (share 1.35; per-lap median 1.37, 12 laps with gain) |

Answer to the task question ("does pulse search gain before the horizon, where M1 and A0 never did?"): **both arms
gain before the horizon on these PolyTAS bases**, and each gives a little back after it (share > 1). G1's advantage
is **more** pre-horizon gain (827 vs 493 ms summed), not gain in a different place. The premise that M1 never gains
before the horizon does not hold here. M1 already did on Summer 5 (log 2026-11-05 lap audit). M1 and A0 differ there;
M1 and G1 do not. One exception: G1's few winter-5 gains (1–5 ms) all come after the horizon (edits from 15.0 s,
horizon 12.1 s).

### 4e. Where the edits are (`4e_edits.json`, `editdiff/`)

The reports do not record pulse operator types, so an index-aligned input diff against the base lap
(`tools/polysim/diagnostics/editdiff.mjs`) is the closest proxy. Changed-frame counts after the first edit include the
index shifts of position-aligned continuations, so only the first changed frame is a clean location measure.
- First changed frame (s), g1 / m1: summer-5 8.2–13.1 / 8.4–18.2; winter-3 7.2–8.6 / 8.6–8.8 (2 laps); desert-1
  4.4–5.2 / 4.2–5.5; winter-5 15.0–15.4 / none.
- Of the changed frames, 83–98% involve a steering key in both arms. G1 is slightly higher on summer-5 (0.83–0.87 vs
  0.72–0.85).
- Per-operator shares (steer / phase / down / up) cannot be recovered without logging them. That logging is a
  reporting change for future runs and does not alter S1.

### 4f. Compute (`4f_compute.json`)

Every run used its declared budget (ticks ≥ B). Wall time totals 31.6 h for g1-pulse and 23.0 h for m1. Throughput was
the same when both arms ran in the same queue (summer-5: 486k vs 481k ticks/s, 8.4 vs 8.5 h). On the other tracks
the M1 runs are the older A2 runs, made under different machine load (575–654k vs 379–435k ticks/s), so those wall
times are not comparable. The comparison is at equal simulator ticks, as declared.

## 5. Decision

- **Primary PASS → per the instructions, the S1 ablation (g1-pulse vs g1-random, declared 2026-11-16) is launched**
  (queue `runs/research/s1/ablation/`, 25 jobs, about 26 h). Its outcome decides how the paper words the claim. It does
  not gate S2.
- The pass rests on three tracks (summer-5, desert-1, winter-3). winter-5 gives at most 5 ms, and summer-7 gives
  nothing to either arm. The paper should say so: G1 recovers 18% of the known gap pooled (median), not the gap.
- S2 (safe-set terminal value) is next in the remit. Its design and build may start during the ablation, in a
  separate git worktree, because the queue runs the code in the main checkout and dirty provenance would void its runs.

## 6. S1 ablation: pulse vs random proposals inside the same G1 loop (task 8, 2026-11-21)

Declared with S1 (log "S1 declaration", 2026-11-16, commit 628f635): g1-random = `search_g1.mjs --beam 1 --proposals
random` (M1's random edits), the same five tracks, bases, budgets and seeds 2–6, and the same rule as the primary
(≥ 15/25 pairs faster AND median paired difference > 0 AND exact Wilcoxon p < 0.05) for g1-pulse vs g1-random. Queue
`runs/research/s1/ablation/` (25 jobs, 2026-11-19 19:26Z to 2026-11-21 21:45Z, two reboot resumes) at commit 826b894. The
search code is identical to 628f635 (`git diff 628f635 826b894 -- tools/polysim ':!tools/polysim/diagnostics'` is
empty). Data: `runs/research/s1/eval/ablation/` (gitignored).

### 6.1 Integrity: PASS, 25/25 (`ablation/integrity.json`)

Every run has `final_verification.ok`, game Verify, replay frames = reported frames, declared budget, seed, base,
export and track, candidates 128, beam 1 / random, ticks ≥ budget, game 0.6.3, a clean commit (826b894), and the same
game-file hash set as the g1-pulse bench.

### 6.2 Independent audit: 25/25 OK (`ablation/audit.json`, `ablation/audit/`)

`lap_audit.mjs` re-replayed every g1-random final lap from t = 0 in a fresh process per track. All 25 finish at exactly
the reported frame and pass the game's Verify.

### 6.3 Declared score: ablation PASS (`score_ablation.json`)

`tools/score_s1.py` (unchanged) rerun with the g1-random runs present. The primary result is unchanged (identical
`primary_g1_pulse_vs_m1` block).

| | value |
| --- | --- |
| g1-pulse faster than g1-random | **17/25** (bar 15) |
| median paired difference (random − pulse) | **+5 ms**, bootstrap 95% CI [0, 18] |
| exact Wilcoxon (18 non-zero pairs) | **p = 1.4×10⁻⁴** |
| rule | **PASS** |

Per track, random − pulse in ms (seeds 2–6):

| track | diffs | pulse faster | median |
| --- | --- | --- | --- |
| summer-5 | 46, 17, 6, 2, 34 | 5/5 | 17 |
| winter-3 | 39, 8, −7, 33, 60 | 4/5 | 33 |
| winter-5 | 0, 3, 5, 1, 0 | 3/5 | 1 |
| desert-1 | 19, 14, 5, 18, 47 | 5/5 | 18 |
| summer-7 | 0, 0, 0, 0, 0 | 0/5 | 0 |

Best g1-random laps (context only): summer-5 49.724 s, winter-3 34.370 s, desert-1 25.081 s; winter-5 and summer-7 stay
at the base lap.

### 6.4 Exploratory analyses (not declared; they gate nothing)

**4a. Gap recovered**, median [min, max] (`ablation/4a_gap.json`):

| track | g1-pulse | g1-random | m1 |
| --- | --- | --- | --- |
| summer-5 | 0.220 [0.183, 0.398] | 0.151 [0.124, 0.210] | 0.145 [0.091, 0.183] |
| winter-3 | 0.239 [0.006, 0.377] | 0.000 [0.000, 0.050] | 0.000 [0.000, 0.050] |
| winter-5 | 0.006 [0.000, 0.032] | 0 | 0 |
| desert-1 | 0.485 [0.338, 0.708] | 0.346 [0.192, 0.446] | 0.277 [0.185, 0.608] |
| summer-7 | 0 | 0 | 0 |
| pooled median | 0.18 | 0.00 | 0.00 |

**4b. Gain vs ticks**, g1-random medians in ms (`ablation/4b_gain_vs_ticks.json`): summer-5 first gain at 26% of the
budget, 0/14/21/28 at 25/50/75/100% (g1-pulse: 13%, 7/25/33/41); desert-1 13%, 2/22/29/45; winter-3 gains on 2/5 seeds
only, median 0 throughout (g1-pulse 15 ms at 50%); winter-5 and summer-7 never gain.

**4c. Search health**, summed over 5 seeds (`ablation/4c_health.json`): faster passes summer-5 19 (pulse 36),
winter-3 2 (pulse 25), winter-5 0, desert-1 35, summer-7 0. Finished share 59–87%, no aborts (G1 has no abort rule).

**4d. Gain location vs the horizon** (`ablation/4d_gain_location.json`, `ablation/gainsplit/`): summed over tracks and
seeds, total / before-horizon gain is g1-pulse 727 / 827 ms, g1-random 377 / 516 ms, m1 365 / 493 ms. All three arms
gain before the horizon and give some back after it. Random edits in the G1 loop gain almost exactly what M1 gains, in
the same place.

**Identity with M1** (`ablation/identity_vs_m1.json`). `search_g1.mjs` documents that "beam = 1 with random edits is
M1's sweep". On 16/25 (track, seed) pairs the g1-random final recording is byte-identical to the M1 lap of the same
seed. 13 of these are pairs where neither arm left the base lap (winter-3 seeds 2, 3, 6; all of winter-5 and summer-7).
3 are identical improved laps (summer-5 seed 4, winter-3 seeds 4 and 5). On the 9 differing pairs g1-random is faster
in 5, M1 in 4. The two loop changes G1 adds to M1 (the unedited continuation always competes; no abort rule) therefore
make no visible difference with random edits on this benchmark. This comparison was not declared.

**4f. Compute** (`ablation/4f_compute.json`): 49.3 h wall for the 25 runs; mean throughput 255–443k ticks/s per track
(machine shared, two reboots), all at ≥ the declared tick budget.

### 6.5 Decision and wording

- **Ablation PASS → the paper's wording (per the instructions): "pulse-pattern proposals are why G1 beats M1".** The
  exploratory identity check supports this: with random edits, the G1 loop reproduces M1 (same lap on 16/25 pairs,
  5 vs 4 on the rest).
- The bounds of S1 still apply. The effect rests on three tracks (summer-5, winter-3, desert-1), winter-5 gives
  ≤ 5 ms, summer-7 gives nothing, and pulse recovers a median 18% of the known gap.
- The ablation does not gate S2. S2 builds on g1-pulse, as declared (tasks 9–11).
