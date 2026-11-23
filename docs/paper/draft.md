# The Chaos Horizon: Measuring Where Open-Loop Search Fails in an Exact Game Simulator

First full draft, 2026-11-16 (measurement half). Every number comes from `docs/research/log.md`. The log entry title is given
in brackets where a number first appears. Analyses marked **(exploratory)** or **(post hoc)** were not declared before
the data was seen. Citations marked **[verify]** come from `docs/research/lit-review-3.md` and have not yet been
checked to the standard of `references.md`. Items marked **[open]** are unresolved and must be settled before submission.
Section X holds the method half (direction A, log 2026-11-16). S0 (failed), S1 (passed) and the S1 ablation (passed)
are reported there; S2 (safe-set value, passed, uneven across tracks) is reported there too.

Wording rules for this document (CLAUDE.md §1, §5, §6):
- Lap times are not a contribution. PolyTAS (github.com/nickita-khylkouski/polytrack-tas) has faster laps on every track.
- Every time is a full headless replay from t = 0 plus the game's own Verify. None is in-browser verified.
- Leaderboard laps are named by position only.

---

## Abstract

Deterministic game simulators with savestates look ideal for search. Physics replays exactly, states can be copied,
and the objective, finish time, can be verified exactly. Tool-assisted speedrun (TAS) practice often uses open-loop
bruteforce: perturb a few inputs of a known trajectory, replay the rest unchanged, and keep the change if it is faster.

We measure where that approach stops working, using PolyTrack, a racing game whose Bullet-based physics we run headless
from the game's own code. The setup is exact:
- 50/50 top Summer 5 leaderboard recordings finish at their exact frame;
- 37/37 runs from a public TAS board finish at their exact frame on all 17 official tracks.

Perturbing a lap every 100 ms shows a sharp *chaos horizon*. On Summer 5, none of about 16,800 effective open-loop edits
in the first five sections still finishes the lap. Behind the horizon, 49–65% do. The horizon sits at a similar
*remaining* lap time across tracks and laps:
- 5.4–8.0 s on four further tracks (declared test, 4/4);
- 7.0–11.8 s on 18 Summer 5 laps of different quality;
- a local divergence rate that is nearly flat along the lap (λ ≈ 0.8–1.0 s⁻¹).

At equal simulator ticks, forward receding-horizon search beats open-loop bruteforce on Summer 5 in 10/10 seed pairs
(median 39 ms, 95% CI [35, 49], p = 0.002). About 60% of its advantage comes from sections where bruteforce gains
exactly nothing.

Our declared tests of the horizon's wider value mostly fail:
- **Prediction.** Its predictive value for bruteforce gains (AUC 0.665 against a 0.75 bar; on fresh tracks, 1/4).
- **Generalisation.** Forward search beats bruteforce on only 1/4 further tracks; on three, neither method finds any gain.
- **Lap quality.** The horizon does not move with lap quality (ρ = 0.27).
- **Allocation.** Allocating search by measured sensitivity makes search slower (2/10).

Learned proposals do not help at any tested budget (c = 16, 32, 128). Neither do a demonstration-trained prior, a line
archive or slower stepping stones.

A diagnostic of the public TAS board's faster laps shows they gain mostly *before* the horizon, on the same line, by
rewriting 22–47% of the inputs. Our forward search reaches that region only partly, which motivates closed-loop search
designed around the measured horizon. A closed-loop tracker does not extend the horizon (declared negative), but
forward search with pulse-pattern proposals recovers more of a known gap than plain forward search on 17 of 25
track-seed pairs, and a sampled safe-set terminal value (S2) improves that search on 18 of 25, with no improvement
shown on the primary track (Section X).

---

## 1. Introduction

Deterministic games are an attractive testbed for search and learning. On a fixed binary the physics is reproducible,
savestates are cheap, and the objective (finish time) is exact. Tool-assisted speedrun communities exploit this with
bruteforce. TMInterface for Trackmania is the best-known example (SaiMoen): sample small changes to a trajectory's
inputs, replay the remainder unchanged, keep the change if it finishes faster. Racing RL has reached or surpassed top
human level in several simulators (Wurman22, Fuchs21, Linesight).

Contact-rich physics engines are chaotic. Small differences grow until the replayed remainder no longer fits the
car's state (Chung16 documents this "butterfly effect" in Bullet). Chaos is known to break long-horizon
gradient-based optimisation (Metz21, Parmas18, Suh22), and short windows are a standard remedy (Xu22, Georgiev24).
We did not find a direct measurement, in a real game engine, of *where along a trajectory* gradient-free open-loop
search stops working, nor a test of whether such a measurement predicts which search method wins at equal compute.

This paper makes that measurement and tests what it explains. Our question (CLAUDE.md §1) is:

> In an exact, chaotic contact simulator, does a directly measured sensitivity horizon predict where open-loop
> bruteforce fails and forward search succeeds, across tracks? Can search compute be allocated by it? And why do
> learned proposals fail to help at high search budgets?

Contributions:
1. **An exact simulator and verification protocol** (Section 3). It reproduces 50/50 top leaderboard laps and 37/37
   public TAS runs on all 17 tracks at their exact frame. We also find that a community mod build of the same game is
   *not* tick-exact with the official build.
2. **A direct measurement of the chaos horizon** (Section 4): a perturbation profile every 100 ms along the lap, on
   five tracks and 21 Summer 5 laps. The horizon sits at roughly constant remaining lap time. This location claim
   passed its declared test on 4/4 fresh tracks. Our declared *predictive* tests failed.
3. **A compute-matched comparison of open-loop bruteforce and forward receding-horizon search** (Section 5), with a
   lap audit locating where each gains. Forward search wins on Summer 5 (10/10 seeds) but does not generalise as
   declared (1/4 further tracks).
4. **Declared negative results** (Section 6) on eight additions: learned proposals at three budgets, a
   demonstration-trained prior, a line archive, stepping stones, sensitivity-allocated search, two predictive horizon
   statistics, lap-quality dependence, and improving the best known lap.
5. **A gap diagnostic** (Section 7) against faster public TAS laps. It locates the missing gains before the horizon
   and motivates the method half of the paper (Section X).

We never claim fastest or state-of-the-art lap times. PolyTAS (github.com/nickita-khylkouski/polytrack-tas, MIT) lists
faster verified TAS laps on all 17 official tracks, including 49.577 s on Summer 5. We use its recordings, with credit,
as fidelity checks and base laps.

---

## 2. Related work

Keys refer to `docs/paper/references.md`.

**Chaos and optimisation.**
- Long-horizon gradients through chaotic dynamics are unreliable (Metz21; Parmas18, the "curse of chaos"; Suh22 on
  stiffness and discontinuities; Wang23 on fractal objective landscapes).
- Short truncated windows with a terminal value (Xu22) and horizons adapted to stiffness (Georgiev24) address this in
  gradient-based policy learning.
- Adaptive-horizon MPC adapts the planning horizon in control (Krener16, Bohn21).
- Finite-time Lyapunov exponents have been used to analyse planners (Krishna23) and robustness in physics simulators
  (Young24). Shadowing and multiple shooting address divergence in sensitivity analysis and system identification
  (Blonigan, Schoukens19).
- Bullet, the engine under PolyTrack, is known to be sensitive to tiny perturbations (Chung16). Determinism holds only
  per binary (Chance22).

Our contribution here is empirical and gradient-free. We measure the horizon for open-loop *input-transcript* search
and test whether it decides which search method wins at equal ticks. Georgiev24 and Krener16 partly anticipate
sensitivity-adapted horizons, so we claim only the measured, gradient-free, across-segment version, and that version
failed its online test (Section 6.5).

**Receding-horizon control and racing.**
- Lap-time MPC and learning MPC (Liniger14, Brown16).
- Sampling planners (Williams17 MPPI; Pinneri20 iCEM; Howell22, Predictive Sampling, a simple sampler that is
  competitive).
- Our forward search M1 is a plain sampling receding-horizon planner over discrete key edits.

**TAS practice and game benchmarks.**
- TMInterface bruteforce (SaiMoen) is our baseline's template.
- Demonstrations combined with emulator search have a long informal history (Murphy13). Speedrunning is used as a
  benchmark for LLM agents (SBench26).
- Superhuman time-trial RL exists (Fuchs21, Wurman22, Linesight), but we found no RL measured against TAS precision on
  the same simulator (lit-review-3 [verify]).
- Human world records as baselines are discussed in Toromanoff19.

**Learned proposals and priors for search.**
- Learning sampling distributions from a planner's own output is established (Ichter18, Sacks23, Power24, Kurtz25,
  Brud25), so our distilled ranker is an instance of a known idea, not a new method.
- Search distillation (Anthony17, Silver17, Hubert21, Wang25, Liu26) motivates it.
- Several works predict that a prior's value fades as the search budget grows (Grill20, Danihelka22, Snell25, Jones21).
  Our budget sweep tests that prediction.
- Offline proxies that fail to predict control performance are documented (Lambert20).
- State-free action priors (Bagatella22) and imitators that copy previous actions (Wen20) are relevant to our
  state-free finding.
- Demonstrations for planners need care (Hansen23b, Jain25, Salimans18, Wagenmaker25, Bhatt26, Weaver24).

**Archives and stepping stones.**
- Quality-diversity and Go-Explore keep archives of diverse states or solutions (Mouret15, Ecoffet21, Lu25).
- Gaier19 asks whether QD produces better stepping stones than objective search. Boldi23 and Cuccu11 report cases where
  diversity or novelty does not help.

**Baseline care.** Limozin26 shows that baseline bugs can reverse a published comparison. We give bruteforce the same
care as our own method (Section 5.3).

**Closed-loop and population methods, cited only as motivation for Section X.** All are from lit-review-3:
- feedback trackers inside trajectory optimisation: DIRTREL [verify]; iterative learning control for racing, Kapania &
  Gerdes 2015 [verify]; Feedback-MPPI, arXiv 2506.14855 [verify];
- residual RL, arXiv 1812.06298 and 1812.03201 [verify];
- learning MPC with a sampled safe set and time-to-go, arXiv 1901.08184 [verify];
- beam search with dominance pruning in TAS bots: SMB1OptBot [verify], JaffarPlus [verify];
- width-based planning: IW and Rollout IW, arXiv 1801.03354 [verify];
- backward curricula from savestates: Backplay, arXiv 1807.06919 [verify]; PSDP [verify]; together with Salimans18 and
  Ecoffet21.

---

## 3. Setup

### 3.1 Game and headless simulator

PolyTrack 0.6.3 runs Bullet (`btRaycastVehicle`) compiled to WebAssembly, at a fixed 1 ms physics tick, with five
binary keys. The game's own simulation worker runs in a Node `vm` context with a one-line patch that exposes per-tick
stepping. A savestate is a copy of the WASM linear memory (29.3 MB) plus a small JavaScript record. A restore takes
1.4 ms on average. Throughput is 89–90k ticks/s on one thread and 752k ticks/s on 16 threads (Ryzen 7 7700X)
["Phase 0 gate"].

Game files are downloaded into a gitignored cache and identified by SHA-256 (worker `f9b0d88d…`, physics loader
`42815d83…`, WASM `d4ef0267…`). They are never redistributed.

### 3.2 Fidelity

- **Summer 5 leaderboard laps** ["Phase 0 gate"]: **50/50** of the top 50 recordings (49.815–50.508 s) finish at
  exactly their leaderboard frame. This holds both by direct stepping and through the game's own Verify path, which
  also rejects a wrong frame count.
  - Per-tick state streams are byte-identical across 4 independent instances.
  - After a restore, replay is byte-identical, and a lap still finishes at exactly 49,815 frames after 3,000 ticks of
    divergent input followed by a restore.
  - These laps were submitted as human laps. The PolyTAS README lists some in-game records as "savestate" runs, so we
    call them *top leaderboard laps*, not certified human demonstrations ["Literature review 2 and re-aim"].
- **PolyTAS runs** ["All 17 tracks captured; PolyTAS fidelity 37/37"]: **37/37** recordings on **17/17** official
  tracks finish at exactly their claimed frame and pass the game's Verify. This also confirms our track captures,
  since a recording does not finish on the wrong track.
- **A negative infrastructure finding** ["In-browser replay through the bridge: blocked"]. The PolyModLoader web build
  serves the official physics WASM byte-for-byte, but its repackaged worker is not tick-exact with official 0.6.3. Both
  the leaderboard position 1 lap and our own lap matched headless to about 1e-9 m for the first 1,000 ticks, then drifted
  identically: 5.5e-5 m at tick 5,000, 1 mm at 10,750, metres by 25,000. Neither finished. Bridge-based evaluation in
  the mod build therefore does not transfer bit-exactly to the official game.

### 3.3 Verification standard

Every lap time reported here passes **a full headless replay from t = 0 without savestates, plus the game's own
Verify** on the serialised recording ["Interim verification standard for headline times"]. We do not call any time
in-browser verified. The only browser route we can drive is the mod build above, and it fails even on the leaderboard
position 1 lap. An official route is pending the developer's reply **[open]**.

Independent fresh-process audits reproduced every audited lap at its reported frame:
- 13/13 laps in the lap audit;
- 20/20 laps in P4b;
- 5/5 polished laps and their 5 parents in E1.

### 3.4 Compute metric and statistics

- **Budgets.** Methods are compared at equal budgets in **simulator ticks**, declared before each run. The Summer 5
  standard is B = 3×10⁹ ticks per run, about 9.3 thread-hours, on 16 threads.
- **Other tracks.** On other tracks B is scaled by base-lap length, B = 3×10⁹ × base / 49,815, rounded to 10⁷.
- **What counts as a tick.** Every rollout tick counts, including lookahead, repair and sensitivity profiling (the
  latter is charged in m1-σ).
- **Overshoot.** M1 runs overshoot B by at most about 0.7%, because the last pass finishes.
- **GPU training.** Ranker training is not counted in ticks. Its wall time on 2 × RTX 4090 is small:
  - 30 capacity fits in about 3 min;
  - 20 SFT fits in under 2 min;
  - 90 seed-held-out fits in about 28 min.
  - The tick-to-GPU-hour exchange rate required by CLAUDE.md §5 has not been fixed **[open]**.

Statistics:
- Search is randomised. Each comparison is paired by seed (both arms run with the same seed).
- We report per-seed results, medians, a bootstrap 95% CI of the median paired difference (10,000 resamples, seed 0),
  and an exact two-sided Wilcoxon signed-rank p.
- With n = 5 pairs the smallest attainable p is 0.0625, so declared n = 5 rules use "≥ 4/5 pairs faster AND median
  difference > 0". Declared n = 10 rules add p < 0.05.
- Times to target are censored at B.

Every result JSON from 2026-11-06 on records commit, configuration, seed, game version and game-file SHA-256s. Earlier
results are covered by a retrospective manifest ["Provenance in result JSONs"].

### 3.5 Methods compared

- **A0, open-loop bruteforce.** Starts from a base lap. Samples a window of 100–1,500 ms uniformly over the lap and
  300 candidate edits per window, using flips, shifts and removals of key presses (the Phase 2 operators). Replays the
  unchanged remainder at the same frame numbers and accepts any verified faster finish. This is TMInterface-style
  bruteforce (SaiMoen).
- **M1, forward receding-horizon search** ["M1 declaration"]. Full-lap passes from frame 0 on the current best lap, in
  1 s segments.
  - Per segment, it scores the no-edit candidate plus c sampled edits (default c = 128, the same operators) by a 3 s
    lookahead that follows the current best lap.
  - Score = time relative to the best lap at the car's position, plus 100 ms/m off-line, 20 ms per m/s of speed
    deficit and 5 ms/deg of heading error.
  - It commits the winner and moves on, so everything downstream is re-optimised. Passes are accepted only if verified.
  - `M1_PARAMS` were set on Summer 5 and never retuned.

---

## 4. The chaos horizon

### 4.1 Measurement (A1)

`tools/polysim/sensitivity.mjs` ["A1 declaration"] profiles a base lap every 100 ms (488 points on the 49.815 s
Summer 5 lap, leaderboard position 1). At each point t it applies:
- 64 edits drawn from the Phase 2 operators inside [t, t + 1 s);
- 16 one-tick flips (4 keys × offsets 0–3 ms).

Each perturbed transcript runs to the finish twice:
- **open:** the unchanged remainder replayed at the same frame numbers, as bruteforce does;
- **aligned:** position-aligned replay of the base lap, the continuation M1's lookahead uses.

The profile cost 0.95×10⁹ ticks and 1,777 s ["A1 result"].

We define, per point:
- the **survival rate** S_open(t): the share of edits that *change* the outcome (Δfinish ≠ 0) and still finish open-loop;
- the **horizon**: the remaining lap time at the first grid point whose next 2 s average S_open ≥ 5%;
- the **local divergence rate** λ(t): the slope of the log median flip distance per second.

The survival form and the horizon rule were defined **post hoc** on Summer 5. They were then frozen and tested on fresh
tracks ["A1b declaration"].

### 4.2 Summer 5

Per section, Summer 5, leaderboard position 1 lap ["A1 result"]:

| Section | Points | Effective edits that still finish (S_open, post hoc) | F_open | F_aligned | Median λ (s⁻¹) | A0 accepted edits (10 seeds) |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 77 | 0.0% | 0.094 | 0.094 | 0.84 | 0 |
| 2 | 56 | 0.0% | 0.005 | 0.005 | 0.96 | 0 |
| 3 | 41 | 0.0% | 0.005 | 0.005 | 0.90 | 0 |
| 4 | 59 | 0.0% | 0.178 | 0.178 | 0.82 | 0 |
| 5 | 32 | 0.0% | 0.030 | 0.030 | 1.02 | 0 |
| 6 | 78 | 0.2% | 0.161 | 0.160 | 0.91 | 6 |
| 7 | 102 | 3.6% | 0.051 | 0.063 | 1.20 | 121 |
| 8 | 38 | 49% | 0.640 | 0.671 | 0.81 | 40 |
| 9 | 5 | 65% | 0.997 | 0.994 | 1.76 | 0 |

The horizon is sharp:
- **Before it.** Of about 16,800 edits in sections 1–5 that changed the outcome, **none** still finished open-loop. The
  non-zero finish rates there (up to 0.18) are edits with no physical effect, such as a key change that does nothing at
  that moment.
- **After it.** Effective edits finish 49% of the time in section 8 and 65% in section 9.
- **Location.** The survival horizon is **9.32 s remaining** (t* = 40.5 s).
- **Consistency with the search runs.** All 167 accepted bruteforce improvements in 10 A0 runs fall in sections 6–8.
  An earlier Phase 2 count found 51 of 53 accepted improvements starting after 38 s, even with windows placed uniformly
  ["Correction to the Phase 2 entry"].
- **Aligned replay does not help.** Position-aligned replay rescues nothing: over sections 1–6 F_open and F_aligned
  are both 0.092 (declared S1, Section 6.6).

**The local divergence rate is nearly flat.** λ is about 0.8–1.0 s⁻¹ in sections 1–8. Sections 7 (1.2) and 9 (1.8,
5 points) are higher. Early perturbations do not die because the early lap is locally more chaotic. They die because
they have more remaining lap over which to grow. This reading is a hypothesis, not a tested mechanism (Section 6.7).

### 4.3 Across tracks (A2 profiles)

Four further tracks were fixed by rule before any data: those with the largest gap between their slowest and fastest
PolyTAS runs. Each was profiled on its slowest PolyTAS run ["A2 and A1b result"].

**Declared test A1b-2:** the horizon falls within ±50% of Summer 5's 9.3 s (4.66–13.97 s remaining). **PASS, 4/4.**

| Track | Base lap (PolyTAS position) | Horizon (s remaining) |
| --- | --- | --- |
| winter-3 | 34.378 s (2) | 7.98 |
| winter-5 | 18.306 s (3) | 6.21 |
| desert-1 | 25.139 s (2) | 6.24 |
| summer-7 | 31.129 s (3) | 5.43 |
| Summer 5 (for reference) | 49.815 s (leaderboard 1) / 49.691 s (M1 + polish) / 49.577 s (PolyTAS 1) | 9.32 / 7.69 / 6.98 |

Across laps of 18–50 s, all seven profiles fall at 5.4–9.3 s remaining. On winter-5 (18.3 s) that puts the horizon
near mid-lap, so the horizon is not a fixed fraction of the lap.

The ±50% band is wide, and a pass shows consistency, not precision.

### 4.4 Across laps of one track (lap-quality profiles)

To test whether the horizon moves with lap quality, we profiled 18 further Summer 5 laps in open mode only, with the
A1 settings ["Lap-quality horizon result"]:
- leaderboard positions 2, 5, 8, …, 50;
- PolyTAS position 2.

These laps run from 49.763 to 50.508 s and take different lines.

- **Horizon.** Median **9.42 s remaining**, range **6.96–11.83 s**.
- **Divergence rate.** Median λ 0.937 s⁻¹ (range 0.871–1.009), so CV ≈ 4%.
- **Lap quality.** The declared test that slower laps have horizons at more remaining time (H1) **fails**:
  ρ(lap time, R) = 0.27, p = 0.136 (bar ρ ≥ 0.5, p < 0.05). See Section 6.7.

Taken together, the horizon sits at roughly constant remaining lap time:
- 7.0–11.8 s within one track over 18 laps;
- 5.4–9.3 s across five tracks on seven profiles.

That is the strongest claim the data supports.

---

## 5. Open-loop bruteforce versus forward search

### 5.1 Summer 5, compute-matched

Both arms start from leaderboard position 1 (49.815 s), with B = 3×10⁹ ticks and 16 threads.

- **Seed 1 (exploratory)** ["M1 result"]: a dose-response pilot at c = 32, 128 and 512. c = 128 reached 49.755 s
  against A0's 49.766 s and passed the declared single-seed rule (4/6 checkpoints); c = 512 passed at the threshold
  (3/6); c = 32 failed (1/6). A0 is ahead early in every configuration.
- **Confirmatory, seeds 2–6** ["Confirmatory result"]: M1 (c = 128) is faster in **5/5** pairs, median paired
  difference **44 ms**, 95% CI **[26, 54]**, exact Wilcoxon p = 0.0625 (the n = 5 floor). Declared rule passes.
- **Seeds to 10** ["Seeds-to-10 result"]: new A0 runs on seeds 8–12 are paired with the M1 control runs from P4b. M1
  is faster in **10/10** pairs, median laps 49.735 s vs 49.774 s, median paired difference **39 ms**, 95% CI
  **[35, 49]**, exact two-sided Wilcoxon **p = 0.002** (0.00195). The declared rule (≥ 8/10, median > 0, p < 0.05)
  passes. Seeds 8–12 alone: 5/5, median 38 ms, CI [33, 62].
  - Limit: the M1 side of all 10 pairs was known before the A0 runs.

| Seed | 2 | 3 | 4 | 5 | 6 | 8 | 9 | 10 | 11 | 12 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M1 (s) | 49.745 | 49.723 | 49.737 | 49.730 | 49.732 | 49.736 | 49.741 | 49.741 | 49.721 | 49.734 |
| A0 (s) | 49.771 | 49.777 | 49.772 | 49.774 | 49.778 | 49.774 | 49.774 | 49.778 | 49.783 | 49.774 |
| A0 − M1 (ms) | 26 | 54 | 35 | 44 | 46 | 38 | 33 | 37 | 62 | 40 |

**Time to target.** Bruteforce is faster early and then plateaus:
- 49.790 s: median A0 1.46×10⁸ ticks vs M1 3.99×10⁸.
- 49.765 s: A0 never reaches it within budget (10/10 censored); M1 does on every seed (median 1.13×10⁹).
- Bruteforce from the position 1 lap plateaus near 49.774 s, consistent with what remains reachable behind the horizon.

### 5.2 Where each method gains (lap audit, exploratory)

A fresh-process audit of 13 final laps split each one by section against the base lap ["Lap audit"]:

- **Bruteforce gains exactly nothing before the horizon.** On every confirmatory seed (2–6), A0's split times through
  sections 1–6 (0–34.2 s) equal the base lap's. Its first changed input is at 31.4–39.7 s.
- **Forward search does gain there.** M1 gains a net **7–32 ms** in sections 1–6 (median 27). That is about **60%**
  of its 44 ms median advantage on these seeds.
- **Median section gains, seeds 2–6 (ms):**
  - M1: 0, 0, 14, 35, −11, −13, 53, 3, 0;
  - A0: 0, 0, 0, 0, 0, 0, 20, 18, 4.
- **Early gains are partly repaid.** Over 7 M1 laps, section 4 gain and section 5–6 gain correlate at r = −0.94. Seed 2
  gains 80 ms in section 4 and loses 84 ms in sections 5–6. The cause is untested.
- **The two methods are complementary.** M1 is weak at the end of the lap (median 3 ms in sections 8–9 against A0's
  21.5 ms). A declared follow-up, E1 ["E1 result"], ran 0.3×10⁹ ticks of unchanged bruteforce on each M1 final lap
  (seeds 2–6).
  - Polish gained more than M1's own last 0.3×10⁹ ticks on 5/5 seeds (median difference 10 ms, CI [7, 39],
    p = 0.0625). The bar was deliberately modest, since polish cannot lose time and the control is mostly 0 ms.
  - Polish gains were **exactly 0 ms in sections 1–6 on every seed** and a median 17 ms in sections 8–9, as the horizon
    implies.
  - The best polished lap is 49.691 s (seed 5, 3.3×10⁹ ticks), 124 ms faster than its base lap. It is a best case, not
    typical, and it is 114 ms slower than PolyTAS's 49.577 s.

The section analysis was not declared in advance. The A0 = 0 ms result needs no statistics, because those split times
equal the base lap's on every seed.

### 5.3 Baseline care (E2)

P4a (Section 6.1) found that the inherited bruteforce operators are coarse. So we gave bruteforce the small-edit
operators too, as a declared check ["E2 result"].

- M1 is still faster in **5/5** pairs, median 49 ms, CI [30, 59], p = 0.0625.
- Small edits did not help bruteforce: they were slower than A0 on 5/5 seeds (median 4 ms, CI [2, 20]), and no
  small-edit run reached 49.765 s.

The retune was set by hand, so it is one reasonable variant, not an optimal bruteforce.

### 5.4 Other tracks (A2): the declared generalisation fails

We repeated A0 vs M1 on the four A2 tracks, 5 seeds each, from the slowest PolyTAS run, with B scaled to lap length
and `M1_PARAMS` unchanged ["A2 and A1b result"].

**Declared primary:** M1 ≥ 4/5 and median > 0 on ≥ 3/4 tracks. **FAIL, 1/4.**

| Track | B (ticks) | M1 faster | Diffs A0 − M1 (ms) | Median | 95% CI | p |
| --- | --- | --- | --- | --- | --- | --- |
| desert-1 | 1.51×10⁹ | **5/5** | 21, 24, 33, 36, 69 | 33 | [21, 69] | 0.0625 |
| winter-3 | 2.07×10⁹ | 2/5 | 0, 0, 8, 5, 0 | 0 | [0, 8] | 0.5 |
| winter-5 | 1.10×10⁹ | 0/5 | 0 on every seed (neither arm gains) | 0 | — | — |
| summer-7 | 1.87×10⁹ | 0/5 | 0 on every seed (neither arm gains) | 0 | — | — |

- **Floor effects.** On three tracks neither method found anything from these base laps. For example, A0 seed 2 on
  summer-7 found 0 faster finishes among 259,412 candidates. The declared rule counts "no gain available to either
  arm" as a failure, and we keep it so.
- **desert-1.** The one track where gains exist reproduces the Summer 5 pattern. Its best M1 lap (25.060 s) is slower
  than the fastest PolyTAS desert-1 run.
- **Headline scope.** The claim "forward search beats bruteforce" is therefore **limited to Summer 5**, and it is
  consistent with desert-1.
- **Descriptive only.** Over five tracks, the Spearman correlation between the pre-horizon fraction of the lap and M1's
  advantage per second is −0.78. With n = 5 and three ties at zero, it supports nothing.

### 5.5 What the horizon does and does not explain

On Summer 5 the measured horizon matches the data in three ways:
- bruteforce's gains (all after it);
- E1 polish's gains (none before it);
- M1's advantage (mostly before it).

That is a descriptive fit on one track. The declared tests of the horizon as a *predictor*, of bruteforce gains on
fresh tracks or of a better compute allocation, all failed (Sections 6.5–6.7).

---

## 6. Declared negative results

Each test below was declared in the log, with its rule and kill rule, before its data existed. Failed rules are
reported as failed.

### 6.1 Learned proposals at c = 128 (P4a, P4b)

**Offline (P4a)** ["P4a result"]. An MLP ranker was trained on 6,027 M1 segments × 129 scored candidates from one run
(seed 7). It puts the best edited candidate in its top 16 of 128 in **47.3%** of held-out segments (chance 12.5%). Its
median per-segment gain over random best-of-16 is **18.8 ms** [17.0, 20.5]. The declared gate passed.

The gain is an **edit prior**, not state conditioning:
- **(exploratory)** A state-free ranker does as well: 51.5%, 21.1 ms [19.1, 22.5].
- **Capacity check** ["P4a capacity check result"]: models up to 1024×4 do not change this. State never beats
  state-free on median gain in any of 15 paired fits.
- **Seed-held-out repeat, declared** ["Seed-held-out ranker result"]: state loses on median gain in **15/15**
  fold-size pairs on seeds never seen in training.

**Online (P4b, declared)** ["P4b result"]. Four arms, seeds 8–12, c = 128, B = 3×10⁹. Each ranked arm evaluates the
top 64 of 512 drawn edits plus 64 random ones plus the no-edit candidate, so the evaluated candidate count matches
plain M1.

| Comparison | Faster pairs | Median diff (ms) | 95% CI | p | Rule |
| --- | --- | --- | --- | --- | --- |
| **Primary:** M1+π vs M1 | **0/5** | −9 | [−15, −1] | 0.0625 | **FAIL** |
| M1+π-statefree vs M1 | 2/5 | −1 | [−22, 11] | 0.625 | FAIL |
| M1-small (hand-set) vs M1 | 3/5 | +6 | [−33, 10] | 0.8125 | FAIL |
| M1+π vs M1+π-statefree | 1/5 (1 tie) | −3 | [−15, 13] | 0.375 | FAIL |
| M1+π vs M1-small | 1/5 | −8 | [−17, 18] | 0.625 | FAIL |

- **Direction and speed.** M1+π was slower than M1 on all five seeds and reached 49.765 s at 0.68× M1's rate. No rule
  for harm was declared, so we report this as a direction, not as a test of harm.
- **Inference cost does not explain it.** Proposer inference took about 30 ms per segment, 162 s of about 64,000
  thread-seconds on seed 8.
- **Offline success does not predict online value.** The offline gain did not transfer online, which echoes Lambert20.

### 6.2 Learned proposals at small budgets (C-sweep)

The literature predicts that priors matter most when search is small (Grill20, Danihelka22, Snell25). We tested the
same frozen ranker and mixture at c = 16 and c = 32 (seeds 8–12, B = 3×10⁹) ["C-sweep result"].

| c | M1+π faster | Median diff (ms) | 95% CI | p | Rule |
| --- | --- | --- | --- | --- | --- |
| 16 (primary) | 2/5 | −5 | [−26, 25] | 1.0 | **FAIL** |
| 32 (secondary) | 2/5 | −10 | [−31, 8] | 0.31 | **FAIL** |
| 128 (P4b) | 0/5 | −9 | [−15, −1] | 0.0625 | FAIL |

- **No budget trend.** The median difference does not move toward the prior as c shrinks: −5, −10 and −9 ms.
- **Plain M1's own scaling.** Median laps are 49.757 s (c = 16), 49.735 s (c = 32) and 49.736 s (c = 128). At equal
  ticks, a small candidate set costs M1 itself about 22 ms at c = 16, and the prior does not recover that.
- **Conclusion.** The distilled prior does not help at any tested budget. The "priors help at small budgets"
  explanation is not supported here.

### 6.3 A demonstration-trained prior (SFT)

This tests a prior trained only on top leaderboard laps, with no search data ["SFT prior result"], offline only. Its
positives were 86,252 differences between other top laps and leaderboard position 1, expressed in M1's edit grammar,
against an equal number of random edits.

- **S1, the prior works: FAIL.** The model learned its task (86% accuracy separating held-out human from random
  edits). On search candidates its hit rate was **14.5%**, below the 18.75% bar, with a median gain of 2.5 ms.
- **S2, demonstrations supply state information: PASS** (5/5, small margins). This is the only place state helped. It
  is reported as a side observation, since S1 failed.
- **S3, the prior adds to distillation: FAIL** at both state settings.

Under the declared rule, no online SFT arm was built. One untested explanation is that most positives are slower
drivers' differences, with no advantage weighting.

### 6.4 Line archive and stepping stones (Component B)

Component B keeps a line archive of 18 cells: 10 human elites, with the rest filled by search. About a third of M1's
passes trace an elite's line into a section and search forward from there. The comparator is M1 itself, which is
stricter than bruteforce.

- **n = 5 (seeds 8–12)** ["Component B result"]: `m1-b` was faster than M1 in 4/5 pairs, median 4 ms, CI [−2, 19],
  p = 0.1875. The declared rule passed narrowly. The CI includes 0, and the effect is below M1's seed SD (8.2 ms).
- **Declared extension to n = 10** ["Component B extension result"]:
  - 6/10 pairs faster, median 2.5 ms, CI [−17, 11], **p = 1.0**. The rule (≥ 8/10, p < 0.05) **FAILS**.
  - On the five fresh seeds alone: 2/5, median −17 ms, CI [−45, 11], p = 0.3125. **The n = 5 pass did not replicate.**
  - Five of the ten pairs were known at declaration, which the declaration states.
- **Search-found elites add nothing** over human-only elites: 3/10, median −4.5 ms, CI [−14, 7], p = 0.375.
- **Stepping stones do not contribute.** Slower-stone lineage gains reach 10 ms on 1/10 seeds (the rule needs 6/10,
  and the primary to pass), against 46–94 ms from ordinary passes. One human-only-archive lap took 35 ms from a slower
  human stone. That arm is not gated, and this is the only large case.

### 6.5 Allocating search by measured sensitivity (m1-σ)

**Offline gate** ["Allocation gate result"], on M1's candidate logs, in lookahead-score units (not lap time):
- uniform allocation 3,145.8;
- in-sample oracle 3,572.9;
- σ-weighted 3,364.7.

σ recovers **51.3%** of the oracle gain (bar 50%), a narrow pass. Its budget sits late in the lap. The oracle's sits at
18–24 s and 41–44 s.

**Online (declared, n = 10)** ["m1-σ result"]. Per seed, a cheap aligned profile of the base lap set candidates per
second (clipped to [32, 256], mean 128). Its 86.5–88.6×10⁶ ticks (2.9% of B) were charged to the run.

| Test | m1-σ faster | Median diff (ms) | 95% CI | p | Rule |
| --- | --- | --- | --- | --- | --- |
| Primary, Summer 5 (n = 10) | **2/10** | **−8.5** | [−17, 0] | 0.039 | **FAIL** |
| Secondary, winter-3 (n = 5) | 0/5 | 0 | [−8, 0] | 0.5 | **FAIL** |

The p = 0.039 points toward m1-σ being **slower**. **(Post hoc, untested)** The open-loop profile measures where
*bruteforce* can gain, which is late in the lap, while most of M1's advantage is early. So the allocation may move M1's
budget the wrong way.

### 6.6 The horizon as a predictor (A1 P1, S1; A1b-1)

- **A1 P1, declared** ["A1 result"]. The AUC of the declared controllability statistic L_open at A0's 167 accepted
  edits was **0.665** [0.642, 0.684], against a bar of 0.75. **FAIL.**
  - Cause: L_open counted edits with no physical effect as "controlled", which inflates it exactly where A0 finds
    nothing.
  - **(post hoc)** The survival statistic of Section 4.1 gives AUC 0.84 on the same Summer 5 data, which is why it was
    re-declared and tested on fresh tracks.
- **A1 S1, declared:** position-aligned continuation should finish at least twice as many sections 1–6 edits as open
  replay. F_aligned = F_open = 0.092. **FAIL.** Index- or position-aligned replay is not a feedback loop.
- **A1b-1, declared on fresh tracks** ["A2 and A1b result"]. Survival AUC ≥ 0.75 on ≥ 3/4 tracks: **FAIL, 1/4.**
  - desert-1 passes (AUC 0.790 [0.782, 0.792], 16 events).
  - The other three tracks have no accepted A0 edits, so the AUC is undefined and they fail as scored.

The predictive claim is dropped. The horizon is reported descriptively (Section 4).

### 6.7 Does the horizon move with lap quality? (H1)

This was motivated by three Summer 5 profiles (9.32 / 7.69 / 6.98 s for laps of 49.815 / 49.691 / 49.577 s) and
declared on 18 new laps ["Lap-quality horizon result"].

- **H1:** ρ(lap time, R) = **0.27**, p = 0.136 (bar ρ ≥ 0.5, p < 0.05). **FAIL.**
- **H2** (a constant divergence budget, E = λR) was not tested, as declared. CV(R) = 0.142 and CV(E) = 0.132 are
  reported only.
- **Pooled n = 21 (reported):** ρ = 0.43, p = 0.027. That is still below the 0.5 bar.
- **Where the apparent trend came from.** The two fastest laps in the pool (PolyTAS 49.577 and 49.763 s) have the two
  earliest horizons (6.98, 6.96 s remaining). Across leaderboard laps of 49.87–50.51 s, R varies by about ±2 s with no
  order in lap time.

### 6.8 Improving the best known lap (D)

Starting from PolyTAS's 49.577 s Summer 5 lap, we ran M1 (c = 128, 3×10⁹) and then polish (3×10⁸), seeds 2–6
["D result"]. **0/5 seeds improved it.** Every final lap is 49,577 frames, by replay and Verify. The horizon is present
on this lap at 6.98 s remaining (t* = 42.6 s).

### 6.9 What the negatives have in common (interpretation, untested)

Every addition we tested changes *which* open-loop edits forward search proposes, or *where* it spends them:
- learned rankers at three budgets;
- a human prior;
- an archive of other lines;
- a sensitivity-weighted allocation.

None changes the fact that each candidate is evaluated by open-loop or aligned replay against a horizon of a few
seconds. In the one regime where M1 beats bruteforce, its gains before the horizon are partly repaid downstream
(r = −0.94). From near-optimal base laps, it finds nothing on three of four tracks. Section 7 measures what it misses.

---

## 7. The gap to PolyTAS

PolyTAS has two or three verified runs per track. On five tracks we compared its slowest and fastest runs, which follow
the same racing line (`direction-2026-11-16.md` §2).

This is a **scratch diagnostic, not a declared test**. It is reproducible with
`tools/polysim/diagnostics/tasdiff.mjs` and `tassplit.mjs`.

| Track | Gap (slow − fast) | Input frames that differ | First input difference | Line separation, median / max | Gain already made by 50% of lap |
| --- | --- | --- | --- | --- | --- |
| Summer 5 | 186 ms | 22% | 4.0 s | 0.30 / 4.1 m | 109 ms |
| winter-3 | 159 ms | 29% | 3.4 s | 0.30 / 2.2 m | 74 ms |
| winter-5 | 158 ms | 33% | 1.0 s | 0.64 / 4.3 m | 57 ms |
| desert-1 | 130 ms | 47% | 4.0 s | 0.72 / 2.9 m | 69 ms |
| summer-7 | 100 ms | 27% | 9.7 s | 0.20 / 4.3 m | 31 ms |

- **Same line, many rewritten inputs.** The faster laps stay within a median 0.2–0.7 m of the slower ones but change
  22–47% of input frames.
- **The gain builds up gradually.** It grows roughly linearly, at about 1–4 ms per second of lap, from 20–40% of the
  way through the lap.
- **Most of it lies before the measured horizon.** Our open-loop bruteforce gains nothing there on Summer 5 (Section
  5.2). Starting from these same slower laps, M1 found nothing at all on winter-5 and summer-7 and at most 8 ms on
  winter-3 (Section 5.4).

The missing improvement is therefore **many small, coordinated changes spread over the pre-horizon lap**, not one
trick. Faster laps on the same line exist, so these five tracks give a *known gap*: a measured amount of improvement
that is achievable from a given start.

PolyTAS describes its method only as "staged re-planner + climber polish" (commit 3248130), and its public engine has
no savestates. We do not know how its laps were found and make no claim about its method.

---

## X. Horizon-gated search: closed-loop tracking fails, pulse-pattern forward search helps, a safe-set value helps unevenly

> **Status (2026-11-23).** Three stages have been declared and run: S0 (tracker) failed, S1 (pulse-pattern search) passed
> and its ablation (pulse vs random proposals inside the same loop) passed, and S2 (safe-set terminal value) passed.
> S3 (learned policy) has not been started. Every number below comes from the log entries named in brackets. Laps are full headless replays
> from t = 0 plus the game's own Verify, not in-browser verified. Base laps and known gaps come from PolyTAS
> (github.com/nickita-khylkouski/polytrack-tas, MIT); PolyTAS has the faster lap on every track.

**Motivation from Sections 4–7:**
- the horizon has a measured location, about 5–12 s of remaining lap;
- open-loop and aligned continuations do not survive across it;
- the known gap to PolyTAS lies mostly before it.

The plan (`docs/research/direction-2026-11-16.md` §4A) uses the measurement as a design input, in declared stages, each
with a kill rule.

### X.1 The known-gap benchmark

On five tracks, search starts from a slower PolyTAS lap. The fastest PolyTAS lap on the same track shows how much is
reachable from there:

| track | base (PolyTAS position) | gap to fastest PolyTAS | budget (ticks) |
| --- | --- | --- | --- |
| summer-5 | 49.763 s (2) | 186 ms | 3.00×10⁹ |
| winter-3 | 34.378 s (2) | 159 ms | 2.07×10⁹ |
| winter-5 | 18.306 s (3) | 158 ms | 1.10×10⁹ |
| desert-1 | 25.139 s (2) | 130 ms | 1.51×10⁹ |
| summer-7 | 31.129 s (3) | 100 ms | 1.87×10⁹ |

Budgets scale with lap length. Seeds 2–6. Arms are compared at equal simulator ticks.

### X.2 S0: closed-loop tracking does not extend the horizon usefully (declared negative)

- **Setup.** Feedforward reference keys plus a bang-bang steering feedback on lateral offset and heading error, frozen
  from development runs on another lap.
- **Declared test** [S0 result, 2026-11-16]:
    - Summer 5 leaderboard record lap: finish share of early perturbations 0.146 (open loop) → 0.202 (tracker), ratio
      1.39 (bar 2). Median cost of a rescued perturbation +60 ms (bar 20 ms).
    - winter-3 slow PolyTAS lap: ratio 1.51, cost +437 ms, 0 improvements.
    - **FAIL** on both laps, so the closed-loop tracker was dropped from the design.
- **Interpretation.** These laps run at the limit, with a tolerance tighter than a binary-input tracker can hold. A
  15 ms steering pulse leaves the car 1–3 m off line, and the tracker turns the resulting crash into a slow recovery.
  Pre-horizon gains have to be *re-planned* from savestates, not tracked.

### X.3 S1: forward search with pulse-pattern proposals (declared positive)

- **Pulse proposals.** TAS laps steer by pulsing, with 34–63 steering changes per second against 5.8 for a human lap.
  G1's proposals therefore change pulse patterns rather than single key runs:
    - re-modulate the steering duty in a 50–500 ms window, as PWM with a 4–40 ms period;
    - shift the pulse phase;
    - re-modulate brake or throttle duty.

  Each operator changes many frames while keeping the window's average input close to the original
  (`tools/polysim/pulse.mjs`).
- **The search (G1, beam 1).** M1's receding-horizon sweep: 1 s segments, 128 rollouts per segment, a 3 s
  position-aligned lookahead, and M1's time score. G1 differs from M1 in three ways:
    - the proposals;
    - the unedited continuation always competes;
    - passes are not aborted.

  A beam of states per segment was tried in development and did not help (beam 8 was worst), so it was dropped
  [S1 development round 2].
- **Declared result** [S1 result, 2026-11-19]:
    - Over 25 (track, seed) pairs, G1 is faster than M1 in **17/25**. Median paired difference **+8 ms**, bootstrap 95%
      CI [0, 14]. Exact Wilcoxon on the non-zero pairs, **p = 7.6×10⁻⁵**. **PASS.**
    - All 50 final laps were independently re-replayed from t = 0 in fresh processes and pass Verify.

| track | G1 faster | median m1 − g1 | gap recovered, median G1 | gap recovered, median M1 |
| --- | --- | --- | --- | --- |
| summer-5 | 5/5 | 14 ms | 0.22 | 0.15 |
| winter-3 | 4/5 | 33 ms | 0.24 | 0.00 |
| winter-5 | 3/5 | 1 ms | 0.006 | 0 |
| desert-1 | 5/5 | 14 ms | 0.48 | 0.28 |
| summer-7 | 0/5 | 0 | 0 | 0 |
| pooled | 17/25 | 8 ms | 0.18 | 0.00 |

**What the result does and does not show.**
- **The gains are real but partial.** G1 recovers a median 18% of the known gap. It never recovers more than 71% on
  any track, finds ≤ 5 ms on winter-5, and finds nothing on summer-7 (neither does M1).
- **Where the gain is (exploratory).** Matched-position splits of every final lap against its base
  (`diagnostics/gainsplit.mjs`) put both arms' gains before the measured horizon, with a little given back after it.
  G1 makes more pre-horizon gain (827 vs 493 ms summed over seeds and tracks), not gain in a different place.
- **This sharpens Section 5.** The horizon separates open-loop bruteforce, which gains only after it, from forward
  search, which re-plans from savestates and gains before it. It does not separate forward-search variants from each
  other.
- **Why G1 wins (exploratory).** G1 gains sooner (median gain at half budget: summer-5 25 vs 14 ms, desert-1 32 vs
  11 ms, winter-3 15 vs 0 ms) and finds more faster passes (winter-3: 25 vs 2).
- **The pulse operators are the cause (declared ablation)** [S1 ablation result, 2026-11-21]. The same G1 loop with
  M1's random edits (g1-random) was run on the same tracks, bases, budgets and seeds, and all 25 final laps were
  re-replayed in fresh processes and passed Verify. Under the same rule, g1-pulse beats g1-random in **17/25** pairs,
  median **+5 ms**, CI [0, 18], exact Wilcoxon **p = 1.4×10⁻⁴**. **PASS.** Per track, pulse is faster in 5/5
  (summer-5), 4/5 (winter-3), 3/5 (winter-5), 5/5 (desert-1) and 0/5 (summer-7). The pooled median gap recovered by
  g1-random is 0.00, as for M1.
- **The rest of the loop does nothing measurable here (exploratory).** With random edits and beam 1, G1 is M1's sweep
  plus two changes: the unedited continuation always competes, and passes are not aborted. On 16/25 pairs the g1-random
  final lap is byte-identical to the same-seed M1 lap: 13 of them stay at the base lap, and 3 are identical improved
  laps. On the other 9 pairs g1-random is faster in 5 and M1 in 4. Its gains sit where M1's do (377 vs 365 ms total,
  516 vs 493 ms before the horizon). So the gain G1 adds over M1 comes from the proposals: steering re-planned as pulse
  patterns.

### X.4 S2: safe-set terminal value (declared positive, uneven)

- **The value.** In the spirit of LMPC (arXiv 1610.06534, 1901.08184 [verify]), a candidate window's end state is scored
  by elapsed time plus the time-to-go of the nearest stored state of a finished lap (within 2 m and 30° of heading), plus
  a speed-deficit penalty. It falls back to M1's score when nothing is in range. The stored laps are the base lap, the
  run's shared best laps and the laps that worker finished itself. They never include the faster PolyTAS lap. Both knobs
  were frozen on laps outside the benchmark (three single-seed development rounds; the 4 ms between the two best is inside seed noise).
- **Declared result** [S2 result, 2026-11-23]. Same benchmark, seeds and rule as S1. The safe-set arm is faster than G1
  in **18/25** pairs (5 losses, 2 ties), median **+11 ms**, bootstrap 95% CI [3, 37], exact Wilcoxon **p = 0.030**.
  **PASS.** All 25 final laps were re-replayed in fresh processes and pass Verify.

| track | safe-set faster | median control − ss | gap recovered, median ss | gap recovered, median G1 | finished share of passes, ss / G1 |
| --- | --- | --- | --- | --- | --- |
| summer-5 | 1/5 | −10 ms | 0.24 | 0.22 | 0.54 / 0.85 |
| winter-3 | 5/5 | 45 ms | 0.52 | 0.24 | 0.74 / 0.71 |
| winter-5 | 4/5 | 10 ms | 0.07 | 0.006 | 0.11 / 0.79 |
| desert-1 | 3/5 | 3 ms | 0.52 | 0.48 | 0.29 / 0.88 |
| summer-7 | 5/5 | 35 ms | 0.35 | 0 | 0.40 / 0.71 |
| pooled (exploratory for gap) | 18/25 | 11 ms | 0.28 | 0.18 | |

**What the result does and does not show.**
- **Uneven.** It is clear on winter-3 (5/5, 37–81 ms) and summer-7 (5/5; G1 never gains there), smaller on winter-5. On
  the primary track, summer-5, it is 1/5 with median −10 ms (CI [−29, 11]), so no improvement is shown. On desert-1 it is 3/5 with two losses of about 60 ms.
- **It finishes fewer passes** on four of five tracks (winter-5: 11% against 79%), a risk stated before the data. The
  lookup misses on 42–64% of candidate windows, so the value is inactive for many of them.
- **Location of gain (exploratory).** Total / before-horizon gain summed over tracks and seeds is 1074 / 1281 ms against
  727 / 827 ms for G1. On summer-5 the value gains more before the horizon (397 vs 310 ms) but gives back 188 ms
  after it (G1: 62). Desert-1 shows the same pattern more weakly (306 vs 292 before; 261 vs 324 total).
- **Not shown.** S2 tests this value inside this loop on this benchmark. Which part of the score matters is not
  ablated, and why it helps some tracks and not others is untested. One development lap was also on summer-5 (the
  leaderboard record, not the benchmark base).

### X.5 Remaining stages

- **S3, learned policy or value.** Not started. It needs a separate decision.

**Risk.** PolyTAS's "staged re-planner" may already resemble G1. The contribution would then be the controlled study,
the known-gap benchmark and the link to the measured horizon, with PolyTAS credited.

---

## 8. Limitations

- **One primary track.** The forward-vs-bruteforce result holds on Summer 5 (n = 10) and desert-1 (n = 5). It failed
  its declared generalisation test (1/4 tracks). On three tracks the failure is a floor effect from near-optimal PolyTAS
  base laps, which the rule does not distinguish from M1 losing. Budgets were scaled by lap length and `M1_PARAMS`
  were not retuned.
- **The horizon is descriptive.**
  - Its location is consistent across 5 tracks and 21 Summer 5 laps, and the cross-track test passed against a wide
    (±50%) band.
  - The survival statistic and horizon rule were defined post hoc on Summer 5. They were then tested on fresh tracks,
    where location passed and prediction failed.
  - The horizon is measured for the Phase 2 edit operators. A different perturbation family could give a different
    horizon.
  - The flat-λ reading of *why* the horizon sits at constant remaining time is untested.
- **Exploratory analyses.** These were not declared in advance:
  - the lap audit's section split and the 60% figure;
  - the post hoc survival AUC on Summer 5;
  - the five-track ρ = −0.78;
  - the gap diagnostic.
- **Sample sizes.** n = 5 caps the exact Wilcoxon p at 0.0625. Only M1 vs A0, Component B and m1-σ have 10 seeds.
  Several controls were reused from earlier commits, with default paths checked identical. In the n = 10 M1 vs A0 test,
  the M1 side was known before the A0 runs.
- **Budgets.** M1 is still improving at 3×10⁹ ticks (last improvements at 1.98–2.98×10⁹), so longer budgets could
  change margins. Bruteforce had plateaued.
- **Learned components.**
  - The rankers use one hand-chosen 55-feature state description and one edit encoding.
  - The SFT prior used one encoding of "human difference", with no advantage weighting.
  - The state-free findings are offline.
- **Baselines.** Bruteforce was retuned once, by hand (E2). That is one reasonable retune, not an optimal bruteforce.
- **Verification.** Times are headless replay plus game Verify, not in-browser. The in-browser route is blocked
  (Section 3.2) and pending the developer **[open]**.
- **Data and legal.**
  - PolyTrack is proprietary. Its files are cached locally by hash and never redistributed.
  - Nothing was submitted to the leaderboard or to PolyTAS.
  - Leaderboard laps are referred to by position only.
  - The developer's permission is required before submission **[open]**.
- **Compute reporting.** The tick-to-GPU-hour exchange rate is not yet fixed **[open]**.

---

## 9. Conclusion

In an exact replay of a chaotic contact simulator, open-loop input search has a sharp, directly measurable limit.
Perturbations that change the outcome stop surviving to the finish at a horizon that sits at roughly constant remaining
lap time:
- 5.4–9.3 s across five tracks;
- 7.0–11.8 s across 18 laps of one track.

Bruteforce gains only behind that horizon. Forward receding-horizon search gains in front of it and beats bruteforce
at equal ticks on Summer 5 (10/10 seeds, median 39 ms, p = 0.002).

Most of what we hoped the horizon would do, it did not:
- it did not predict bruteforce gains on fresh tracks;
- forward search's advantage did not generalise as declared;
- the horizon did not move with lap quality;
- allocating compute by it made search slower.

Learned proposals, a demonstration prior, a line archive and stepping stones added nothing to plain forward search.
These are declared negatives, and we report them as such.

Faster public TAS laps on the same lines gain mostly before the horizon, through many small coordinated input changes.
The measured horizon therefore points to what is missing: a closed loop whose segments are short relative to the
horizon. Section X tests that: tracking fails, and pulse-pattern re-planning from savestates recovers a median 18% of
the known gap where plain forward search recovers 0% (pooled median; 17/25 pairs faster, p = 7.6×10⁻⁵). A safe-set
terminal value raises this to 28% (18/25 pairs faster, p = 0.030), but unevenly, with no improvement
shown on the primary track.

---

## Appendix plan (not yet written)

- **A. Measured mechanics** (secondary contribution, CLAUDE.md §1): air control by savestate intervention, key overlaps,
  landing attitude. Numbers in the log, "Phase 1".
- **B. Repair study:** pilots V1–V2 and the repair-search pilot that lost to bruteforce on one seed (−30 vs −49 ms;
  "Study pilot result"). It is named "A1" in the log but is unrelated to the A1 sensitivity profile.
- **C. Reproducibility:** commits, configs, seeds, game hashes, manifests, and the PolyModLoader non-exactness finding.
- **D. Per-seed tables** for every declared test.

## Figures to produce

1. Survival rate S_open(t) along the Summer 5 lap, with A0 accepted-edit locations and the horizon marked.
2. Horizon (s remaining) for all profiles: 5 tracks and 21 Summer 5 laps, against lap length and lap time.
3. M1 vs A0 best lap against ticks (n = 10), with time-to-target curves (exists for seeds 2–6:
   `m1-vs-a0-gain-vs-ticks.png`).
4. Section gains of M1, A0 and E1 polish against the horizon (exists in part: `m1-vs-a0-section-gains.png`).
5. Forest plot of every declared comparison: median paired difference with CI, coloured by pass or fail.
6. Gap diagnostic: cumulative time difference along the lap for the five PolyTAS pairs, with each track's horizon.

## References used

From `references.md`: SaiMoen, Wurman22, Fuchs21, Linesight, Chung16, Chance22, Metz21, Parmas18, Suh22, Wang23,
Xu22, Georgiev24, Krener16, Bohn21 (partial), Krishna23, Young24, Blonigan (partial), Schoukens19 (partial), Liniger14,
Brown16 (partial), Williams17 (partial), Pinneri20 (partial), Howell22, Murphy13 (partial), SBench26, Toromanoff19,
Ichter18, Sacks23 (partial), Power24 (partial), Kurtz25, Brud25, Anthony17, Silver17, Hubert21, Wang25, Liu26, Grill20
(partial), Danihelka22 (partial), Snell25, Jones21, Lambert20, Bagatella22, Wen20, Hansen23b, Jain25, Salimans18,
Wagenmaker25, Bhatt26, Weaver24, Mouret15, Ecoffet21, Lu25, Gaier19 (partial), Boldi23, Cuccu11 (partial), Limozin26,
PolyTAS.

From `lit-review-3.md`, all [verify]: DIRTREL; Kapania & Gerdes 2015; Feedback-MPPI (arXiv 2506.14855); residual RL
(arXiv 1812.06298, 1812.03201); LMPC (arXiv 1901.08184); SMB1OptBot; JaffarPlus; IW and Rollout IW
(arXiv 1801.03354); Backplay (arXiv 1807.06919); PSDP.

Entries marked "partial" in `references.md` must be read before submission.
