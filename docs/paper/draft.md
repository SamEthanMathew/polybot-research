# Where Open-Loop Search Fails: A Known-Gap Benchmark and a Compute-Matched Study of TAS-Style Search in an Exact Game Simulator

## Changelog

- **2026-11-26: reframe per `docs/research/critique-2026-11-26.md` (user-approved).**
  - New title, abstract and contributions. The paper is now an exact-engine replica plus verification protocol, a
    known-gap benchmark and a controlled, compute-matched study of TAS-style search. It is no longer framed as
    "horizon-gated search".
  - Sections reordered: simulator and verification (§3); horizon, measured descriptively as a Lyapunov
    predictability time (§4); bruteforce vs forward search (§5); known-gap benchmark and PolyTAS diagnostic (§6);
    proposal structure, S1 plus ablation (§7); terminal value, S2 (§8); declared negatives in one table (§9);
    limitations and ethics (§10).
  - S1 and S2 claims narrowed to the wording in the 2026-11-26 log entry. The ablation is reported as attribution
    that shares its effective control with S1, not as a replication. Per-track absolute ms are primary; gap recovered
    is descriptive, with the floor tracks flagged. Track-as-unit statistics and the Holm adjustment are added.
  - Fixed stale text: old §6.9 ("proposal changes cannot help", contradicted by S1); the "horizon-gated" §X title;
    the conclusion's closed-loop pointer; "roughly constant remaining lap time"; "gains mostly before the horizon"
    (the diagnostic measures at mid-lap); the unlabelled 60% figure; the G1 naming (G1 at beam 1 with random edits is
    M1's sweep).
  - Added the citations from the critique's Novelty section (`references.md`, "Added 2026-11-26"). Corrected the
    1610.06534 authors (Rosolia, Carvalho, Borrelli; key `Rosolia17`, formerly `Brown16`).
  - Placeholders `[pending mechanism round: ...]` mark where the undecided mechanism round's results will go.
- 2026-11-16 to 2026-11-23: first full draft (measurement half), then §X (S0, S1, ablation, S2).

## Conventions

- Every number comes from `docs/research/log.md`, `docs/research/s1-eval-report.md`, `docs/research/s2-eval-report.md` or
  `docs/research/critique-2026-11-26.md`. The log entry title is given in brackets where a number first appears.
- Analyses marked **(exploratory)** or **(post hoc)** were not declared before the data was seen. Numbers marked
  **(critic reanalysis)** come from the 2026-11-26 offline reanalysis and are exploratory.
- **[verify]** marks a citation not yet checked to the standard of `references.md`. **[open]** marks an unresolved
  item that must be settled before submission. **[pending mechanism round: ...]** marks a result that does not exist
  yet; the round is proposed but not declared, and its size is the user's decision.

Wording rules (CLAUDE.md §1, §5, §6):
- Lap times are not a contribution. PolyTAS (github.com/nickita-khylkouski/polytrack-tas, MIT) has faster laps on every
  track. Never "fastest" or "state of the art".
- Every time is a full headless replay from t = 0 plus the game's own Verify. None is in-browser verified.
- Leaderboard laps are named by position only.
- Claims about S1/S2 are per track and "on these five tracks". The S1 attribution and the S2 mechanism are untested.

---

## Abstract

Tool-assisted speedrun (TAS) communities improve game trajectories by open-loop bruteforce: perturb a few inputs,
replay the rest unchanged, keep the change if it finishes faster. Deterministic game engines with savestates make
this look like an ideal search setting, but the practice has not been studied under controlled, compute-matched
conditions. We provide that study for PolyTrack, a racing game whose Bullet-based physics we run headless from the
game's own code.

**Replica and verification.** The headless engine reproduces 50/50 top Summer 5 leaderboard recordings and 37/37 runs
from a public TAS board (PolyTAS) on all 17 official tracks at their exact finish frame. Every reported lap is a full
replay from t = 0 that passes the game's own Verify. Every test was declared, with its rule, in a dated log before its
data existed.

**Why bruteforce stalls.** Perturbation profiles every 100 ms show a sharp horizon of open-loop predictability: on
Summer 5, none of about 16,800 outcome-changing edits in the first five sections still finishes, while 49–65% do in
the last two. Across 25 profiles on five tracks it falls at 5.4–11.8 s of remaining lap, with a nearly flat local
divergence rate (λ ≈ 0.8–1.0 s⁻¹). This is what a Lyapunov predictability time predicts, and we report it as a
measurement, not a discovery. Its declared *predictive* uses failed.

**Re-planning escapes it.** At equal simulator ticks, forward receding-horizon search from savestates beats open-loop
bruteforce on Summer 5 in 10/10 seed pairs (median 39 ms, 95% CI [35, 49], p = 0.002); in an exploratory lap audit
about 60% of its advantage comes from sections where bruteforce gains exactly nothing. The declared generalisation
failed (1/4 further tracks), mostly because neither method improves near-optimal base laps.

**What limits forward search.** On a known-gap benchmark (five tracks, slower PolyTAS laps as bases, the faster PolyTAS
lap as a known reachable target), the edit vocabulary matters. A pulse-pattern operator distribution beats the
random-edit operators at equal ticks on these five tracks (17/25 pairs, p = 7.6×10⁻⁵; with the track as the unit,
p = 0.125). Whether the pulse *structure* or only a better key mix is responsible is untested. An end score that drops
line and heading penalties near stored laps helps on three tracks (18/25, p = 0.030; track as unit p = 0.375; Holm over
its family 0.06); whether its sampled safe-set value matters is untested. Every learned or structural addition we
declared failed: distilled and demonstration-trained proposal rankers at three budgets, a line archive, stepping
stones, sensitivity-allocated compute, a closed-loop tracker. We state, as an untested hypothesis, that learned
proposals fail because they rank inside a vocabulary that cannot express the useful edits.

---

## 1. Introduction

Deterministic games are an attractive testbed for search. On a fixed binary the physics is reproducible, savestates are
cheap and the objective, finish time, is exact. TAS communities exploit this with bruteforce. TMInterface for
Trackmania is the best-known example (SaiMoen): sample small changes to a trajectory's inputs, replay the remainder
unchanged, keep the change if it finishes faster. Exploiting determinism with open-loop action sequences is also known
to be strong in Atari, which is why sticky actions were introduced (Machado18, "Brute"). Racing RL has reached or
surpassed top human level in several simulators (Wurman22, Fuchs21, Linesight).

Contact-rich engines are chaotic (Chung16 documents Bullet's "butterfly effect"). An open-loop edit early in a lap is
amplified until the replayed remainder no longer fits the car's state. Chaos theory predicts this limit: an initial
error δ grows as δ·e^{λt}, so a replayed remainder stays within tolerance for about T ≈ (1/λ)·ln(tol/δ), the
predictability time (Strogatz15, Boffetta02). Its consequences for gradient-based optimisation are well studied
(Metz21, Parmas18, Suh22, Antonova22). Its consequences for the gradient-free, input-transcript search that TAS practice
uses have not been measured in a real game engine, and TAS methods have not been compared under declared,
compute-matched conditions.

This paper does that, in three steps:
1. **Where and why open-loop bruteforce stalls.** We measure the predictability horizon directly by perturbation and
   show it matches where bruteforce gains on Summer 5 (§4, §5).
2. **Whether re-planning escapes it.** Forward receding-horizon search from savestates, at equal ticks (§5).
3. **What then limits forward search.** On a known-gap benchmark built from public TAS laps (§6), we vary the proposal
   distribution (§7), the end score (§8) and a series of learned and structural additions (§9).

The answer to step 3, on these five tracks, is the edit vocabulary: structured proposals help, and every learned or
structural addition failed its declared test. The mechanism behind both findings is not yet established
(§7.4, §8.4).

Contributions:
1. **An exact game-engine replica and a verification protocol** (§3): 50/50 top leaderboard laps and 37/37 public TAS
   runs on 17/17 tracks at their exact frame; full replay from t = 0 plus the game's own Verify for every lap; a
   negative finding that a community mod build of the same game is *not* tick-exact; and commit-timestamped
   declarations for every test.
2. **A known-gap benchmark** (§6): five tracks where a faster public TAS lap on the same line bounds what is reachable
   from a slower one, with its floor and ceiling stated.
3. **A controlled, compute-matched study of TAS-style search** (§4–§8): the measured open-loop predictability horizon
   explains where bruteforce gains; forward re-planning beats bruteforce at equal ticks on Summer 5; within forward
   search, the proposal distribution and the end score matter on some tracks.
4. **A record of declared negatives** (§9): fifteen of the 28 declared results in the log failed, and all are reported
   with their rules.

We do not introduce the predictability horizon; it is a standard quantity, and we measure it. We do not claim a novel
operator; the pulse distribution is a structured, temporally correlated perturbation related to coloured noise (§7.5).
We never claim fastest or state-of-the-art lap times. PolyTAS (github.com/nickita-khylkouski/polytrack-tas, MIT) lists
faster verified TAS laps on all 17 official tracks, including 49.577 s on Summer 5. We use its recordings, with credit,
as fidelity checks, base laps and known targets.

---

## 2. Related work

Keys refer to `docs/paper/references.md`.

**Predictability and chaos in optimisation.**
- The predictability time T ≈ (1/λ)·ln(tol/δ) is textbook (Strogatz15; Boffetta02 for a review). Our horizon (§4) is
  an empirical instance of it for one engine and one perturbation family.
- Long-horizon gradients through chaotic dynamics are unreliable (Metz21; Parmas18, the "curse of chaos"; Suh22 on
  stiffness and discontinuities; Wang23 on fractal landscapes; Antonova22 on the global landscape of differentiable
  simulation). Short windows with a terminal value (Xu22) and stiffness-adapted horizons (Georgiev24) are gradient-based
  remedies; adaptive-horizon MPC (Krener16, Bohn21) is the control analogue. Finite-time Lyapunov exponents have been
  used to analyse planners (Krishna23) and robustness (Young24); shadowing and multiple shooting address divergence in
  sensitivity analysis (Blonigan, Schoukens19).
- Bullet is sensitive to tiny perturbations (Chung16); determinism holds only per binary (Chance22).

**Open-loop exploitation of determinism.** Machado18 show that a simple open-loop search ("Brute") over action
sequences is strong in deterministic Atari games, and introduce sticky actions to defeat it. TMInterface bruteforce
(SaiMoen) is the racing-TAS form of the same idea and our baseline's template. Our horizon says where along a trajectory
such open-loop exploitation stops working in a chaotic contact engine.

**Rolling-horizon search.** Our forward search (M1, and G1 in §7) re-plans fixed-length segments from savestates with a
short lookahead. It belongs to the rolling-horizon family: rolling horizon evolution in real-time games
(PerezLiebana13) and its general-video-game variants (Gaina20, a survey of RHEA modifications), and receding-horizon
sampling planners in control (Williams17 MPPI; Pinneri20 iCEM; Howell22 Predictive Sampling, a simple sampler that is
competitive). We claim no new planner; the contribution is the controlled comparison against TAS bruteforce.

**Structured and temporally correlated perturbations.** iCEM (Pinneri20) samples coloured noise; pink noise is a strong
default for action exploration (Eberhard23); SMPPI (Kim22) is a contrasting approach that smooths the control sequence
without smoothing the samples. Pulse-width modulation of binary inputs is also how continuous controls are realised
under integer constraints: sum-up rounding gives binary controls whose integral tracks a relaxed control with a bounded
loss (Sager12), and optimal controls can chatter, switching infinitely often in finite time (Fuller phenomenon;
ZelikinBorisov94). TAS laps steer by pulsing (§7.1), but pulsing may also be an artefact of randomised bruteforce, which
over time fills inputs with small, redundant changes (SaiMoen-simplifier). Our pulse operators sit in this space (§7.5).

**Learning MPC and trajectory libraries.** Scoring a candidate's end state by the time-to-go of stored states from
earlier laps is learning MPC (Rosolia18 LMPC, 1609.01387; Rosolia17 racing, 1610.06534; Rosolia20, 1901.08184), and
storing trajectories as a global policy is a trajectory library (Stolle06). Our S2 score (§8) borrows the time-to-go
idea; whether the sampled value is what helps is untested.

**TAS practice and game benchmarks.**
- Demonstrations combined with emulator search have a long informal history (Murphy13). Speedrun routing has been
  framed as an optimisation problem (Gross22). Speedrunning is used as a benchmark for LLM agents (SBench26).
- Superhuman time-trial RL exists (Fuchs21, Wurman22, Linesight), but we found no study of TAS methods under declared,
  compute-matched conditions. Human records as baselines are discussed in Toromanoff19.

**Learned proposals and priors for search.**
- Learning sampling distributions from a planner's own output is established (Ichter18, Sacks23, Power24, Kurtz25,
  Brud25), so our distilled ranker is an instance of a known idea. Search distillation (Anthony17, Silver17, Hubert21,
  Wang25, Liu26) motivates it.
- Several works predict that a prior's value fades as the search budget grows (Grill20, Danihelka22, Snell25, Jones21).
  Our budget sweep tests that prediction (§9).
- Offline proxies that fail to predict control performance are documented (Lambert20). State-free action priors
  (Bagatella22) and imitators that copy previous actions (Wen20) relate to our state-free finding. Demonstrations for
  planners need care (Hansen23b, Jain25, Salimans18, Wagenmaker25, Bhatt26, Weaver24).

**Archives and stepping stones.** Quality-diversity and Go-Explore keep archives of diverse states or solutions
(Mouret15, Ecoffet21, Lu25). Gaier19 asks whether QD produces better stepping stones than objective search; Boldi23 and
Cuccu11 report cases where diversity or novelty does not help.

**Closed-loop tracking** (context for S0, §5.6; all from `lit-review-3.md`, [verify]): DIRTREL; iterative learning
control for racing, Kapania and Gerdes 2015; Feedback-MPPI, arXiv 2506.14855; residual RL, arXiv 1812.06298 and
1812.03201. Beam search with dominance pruning in TAS bots (SMB1OptBot, JaffarPlus [verify]) and width-based planning
(IW, Rollout IW, arXiv 1801.03354 [verify]) are related search designs we did not test.

**Baseline care.** Limozin26 shows that baseline bugs can reverse a published comparison. We give bruteforce the same
care as forward search (§5.3).

---

## 3. Simulator and verification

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
  exactly their leaderboard frame, both by direct stepping and through the game's own Verify path, which also rejects a
  wrong frame count.
  - Per-tick state streams are byte-identical across 4 independent instances.
  - After a restore, replay is byte-identical; a lap still finishes at exactly 49,815 frames after 3,000 ticks of
    divergent input followed by a restore.
  - The PolyTAS README lists some in-game records as "savestate" runs, so we call these *top leaderboard laps*, not
    certified human demonstrations ["Literature review 2 and re-aim"].
- **PolyTAS runs** ["All 17 tracks captured; PolyTAS fidelity 37/37"]: **37/37** recordings on **17/17** official tracks
  finish at exactly their claimed frame and pass the game's Verify. This also confirms our track captures, since a
  recording does not finish on the wrong track.
- **A negative infrastructure finding** ["In-browser replay through the bridge: blocked"]. The PolyModLoader web build
  serves the official physics WASM byte-for-byte, but its repackaged worker is not tick-exact with official 0.6.3. The
  leaderboard position 1 lap and our own lap matched headless to about 1e-9 m for the first 1,000 ticks, then drifted
  identically: 5.5e-5 m at tick 5,000, 1 mm at 10,750, metres by 25,000. Neither finished. Bridge-based evaluation in the
  mod build therefore does not transfer bit-exactly to the official game.

### 3.3 Verification standard

Every lap time reported here passes **a full headless replay from t = 0 without savestates, plus the game's own
Verify** on the serialised recording ["Interim verification standard for headline times"]. We do not call any time
in-browser verified. The only browser route we can drive is the mod build above, which fails even on the leaderboard
position 1 lap. An official route is pending the developer's reply **[open]**.

Independent fresh-process audits reproduced every audited lap at its reported frame: 13/13 in the lap audit, 20/20 in
P4b, 5/5 polished laps and their 5 parents in E1, 50/50 in S1, 25/25 in the S1 ablation and 25/25 in S2.

### 3.4 Declarations, compute metric and statistics

- **Declarations.** Every test in this paper was declared in the dated, append-only research log (with commit) before
  its data existed, with a pass rule and a kill rule. Development rounds are labelled exploratory. The log holds 28
  declared results, 15 FAIL and 13 PASS (critique 2026-11-26).
- **Budgets.** Methods are compared at equal budgets in **simulator ticks**, declared before each run. Summer 5 uses
  B = 3×10⁹ ticks per run (about 9.3 thread-hours on 16 threads). Other tracks scale B by base-lap length,
  B = 3×10⁹ × base / 49,815, rounded to 10⁷.
- **What counts.** Every rollout tick counts, including lookahead, repair and sensitivity profiling (charged in m1-σ).
  Runs overshoot B by under 0.8% because the last pass finishes. Safe-set lookups in S2 cost CPU time that is not a
  tick; CPU time per tick is to be reported per arm **[open]** (S2: 34.9 h vs 31.6 h wall for the control, on a shared
  machine).
- **GPU training** is not counted in ticks; its wall time on 2 × RTX 4090 is small (30 capacity fits in about 3 min;
  20 SFT fits in under 2 min; 90 seed-held-out fits in about 28 min). The tick-to-GPU-hour exchange rate required by
  CLAUDE.md §5 is not fixed **[open]**.

Statistics:
- Comparisons are paired by seed. Per-seed results, medians, a bootstrap 95% CI of the median paired difference (10,000
  resamples, seed 0) and an exact two-sided Wilcoxon signed-rank p are reported.
- **Seed pairing is nominal.** Sixteen workers share the best lap and the tick counter through Atomics, so a fixed seed
  does not fix a run, and controls ran at different commits under different machine load. This does not inflate
  significance, but pairing removes less variance than it would with pinned runs. The replicate SD at a fixed seed has
  not been measured. [pending mechanism round: coloured-noise, key-mix-matched, solid-block, tube-M1, fixed-seed
  replicate SD]
- With n = 5 pairs the smallest exact p is 0.0625, so declared n = 5 rules use "≥ 4/5 pairs faster AND median
  difference > 0". Declared n = 10 rules add p < 0.05. The 25-pair benchmark rules (§7, §8) use ≥ 15/25, median > 0 and
  p < 0.05.
- **Multi-track results** are also reported with the track as the unit (exact sign-flip test over five track
  medians; random-effects estimate), because pooled pair counts generalise only to "these five tracks".
- **Multiplicity.** We report the families and Holm-adjusted p within the S family (S0, S1, ablation, S2). S1 survives
  any correction; S2 does not survive Holm (0.06). Family-wise adjustment for the remaining families is **[open]**.
- Times to target are censored at B.

Every result JSON from 2026-11-06 on records commit, configuration, seed, game version and game-file SHA-256s. Earlier
results are covered by a retrospective manifest ["Provenance in result JSONs"].

### 3.5 Methods compared

- **A0, open-loop bruteforce.** Starts from a base lap. Samples a window of 100–1,500 ms uniformly over the lap and 300
  candidate edits per window, using flips, shifts and removals of key presses (the "random-edit operators"). Replays the
  unchanged remainder at the same frame numbers and accepts any verified faster finish. This is TMInterface-style
  bruteforce (SaiMoen).
- **M1, forward receding-horizon search** ["M1 declaration"]. Full-lap passes from frame 0 on the current best lap, in
  1 s segments.
  - Per segment it scores the no-edit candidate plus c sampled edits (default c = 128, the random-edit operators) by a
    3 s lookahead that follows the current best lap.
  - Score = time relative to the best lap at the car's position, plus 100 ms/m off-line, 20 ms per m/s of speed deficit
    and 5 ms/deg of heading error.
  - It commits the winner and moves on, so everything downstream is re-optimised from a savestate. Passes are accepted
    only if verified. `M1_PARAMS` were set on Summer 5 and never retuned.
- **G1** (§7) is the loop in `search_g1.mjs`. At beam 1, which is the only setting tested, **G1 with random edits is
  M1's sweep**, apart from two loop changes (the unedited continuation always competes; passes are not aborted) that
  made no visible difference (§7.3). "g1-pulse" therefore means M1's sweep with the pulse operator distribution, and
  "g1-random" means M1's sweep with M1's own operators.

---

## 4. The open-loop predictability horizon

### 4.1 Measurement (A1)

`tools/polysim/sensitivity.mjs` ["A1 declaration"] profiles a base lap every 100 ms (488 points on the 49.815 s
Summer 5 lap, leaderboard position 1). At each point t it applies 64 edits drawn from the random-edit operators inside
[t, t + 1 s) and 16 one-tick flips (4 keys × offsets 0–3 ms). Each perturbed transcript runs to the finish twice:
- **open:** the unchanged remainder replayed at the same frame numbers, as bruteforce does;
- **aligned:** position-aligned replay of the base lap, the continuation M1's lookahead uses.

The profile cost 0.95×10⁹ ticks and 1,777 s ["A1 result"]. Per point we define:
- the **survival rate** S_open(t): the share of edits that *change* the outcome (Δfinish ≠ 0) and still finish
  open-loop;
- the **horizon**: the remaining lap time at the first grid point whose next 2 s average S_open ≥ 5%;
- the **local divergence rate** λ(t): the slope of the log median flip distance per second.

The survival form and the horizon rule were defined **post hoc** on Summer 5, then frozen and tested on fresh tracks
["A1b declaration"]. The horizon is a property of the lap *and of the perturbation family and threshold*: a different
operator set or survival threshold could move it.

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

- **Before the horizon.** Of about 16,800 edits in sections 1–5 that changed the outcome, **none** still finished
  open-loop. The non-zero finish rates there (up to 0.18) are edits with no physical effect.
- **After it.** Effective edits finish 49% of the time in section 8 and 65% in section 9.
- **Location.** The survival horizon is **9.32 s remaining** (t* = 40.5 s).
- **Consistency with the search runs.** All 167 accepted bruteforce improvements in 10 A0 runs fall in sections 6–8.
  An earlier count found 51 of 53 accepted improvements starting after 38 s, with windows placed uniformly
  ["Correction to the Phase 2 entry"].
- **Aligned replay does not help.** Over sections 1–6 F_open and F_aligned are both 0.092 (declared A1 S1, §9).
- **The local divergence rate is nearly flat**: about 0.8–1.0 s⁻¹ in sections 1–8; sections 7 (1.2) and 9 (1.8,
  5 points) are higher.

### 4.3 Across tracks (A2 profiles)

Four further tracks were fixed by rule before any data: those with the largest gap between their slowest and fastest
PolyTAS runs. Each was profiled on its slowest PolyTAS run ["A2 and A1b result"].

**Declared test A1b-2:** the horizon falls within ±50% of Summer 5's 9.3 s (4.66–13.97 s remaining). **PASS, 4/4.**
The band is wide; a pass shows consistency, not precision.

| Track | Base lap (PolyTAS position) | Horizon (s remaining) |
| --- | --- | --- |
| winter-3 | 34.378 s (2) | 7.98 |
| winter-5 | 18.306 s (3) | 6.21 |
| desert-1 | 25.139 s (2) | 6.24 |
| summer-7 | 31.129 s (3) | 5.43 |
| Summer 5 (for reference) | 49.815 s (leaderboard 1) / 49.691 s (M1 + polish) / 49.577 s (PolyTAS 1) | 9.32 / 7.69 / 6.98 |

On winter-5 (18.3 s) the horizon is near mid-lap, so it is not a fixed fraction of the lap.

### 4.4 Across laps of one track (lap-quality profiles)

Eighteen further Summer 5 laps (leaderboard positions 2, 5, 8, …, 50 and PolyTAS position 2; 49.763–50.508 s, on
different lines) were profiled in open mode with the A1 settings ["Lap-quality horizon result"]:
- **Horizon:** median **9.42 s remaining**, range **6.96–11.83 s**.
- **Divergence rate:** median λ 0.937 s⁻¹ (range 0.871–1.009; CV ≈ 4%).
- **Lap quality:** the declared test that slower laps have horizons at more remaining time (H1) **fails**
  (ρ = 0.27, p = 0.136; §9).

Over all profiles the horizon falls at **5.4–11.8 s of remaining lap**: 5.4–9.3 s across five tracks (seven profiles)
and 7.0–11.8 s across 18 laps of one track. It is not constant; within Summer 5 it varies by about ±2 s with no order in
lap time.

### 4.5 Reading: a Lyapunov predictability time

With a perturbation of size δ, a nearly constant divergence rate λ and a tolerance tol beyond which the replayed
remainder no longer finishes, the predictability time T ≈ (1/λ)·ln(tol/δ) (Strogatz15, Boffetta02) predicts a horizon
at roughly constant *remaining* time, independent of where in the lap the edit is made. Our measurements fit that
reading: λ is nearly flat along the lap and across laps, and the horizon sits at a few to about twelve seconds of
remaining lap on every profile. We therefore present the horizon as a measured predictability time of this engine
under these operators, not as a new phenomenon. Two consequences are untested: the declared H2 (a constant divergence
budget E = λR) was not run (CV(R) = 0.142, CV(E) = 0.132 reported only), and no test isolates δ or tol.

The horizon's declared *predictive* uses failed (§9): the declared controllability statistic did not predict
bruteforce gains (AUC 0.665 against a 0.75 bar), the frozen survival statistic predicted them on 1/4 fresh tracks,
the horizon does not move with lap quality, and allocating compute by measured sensitivity made search slower. What
remains is descriptive: on Summer 5 the horizon marks where bruteforce can and cannot gain (§5).

---

## 5. Open-loop bruteforce versus forward re-planning

### 5.1 Summer 5, compute-matched

Both arms start from leaderboard position 1 (49.815 s), with B = 3×10⁹ ticks and 16 threads.

- **Seed 1 (exploratory)** ["M1 result"]: a dose-response pilot at c = 32, 128 and 512. c = 128 reached 49.755 s
  against A0's 49.766 s (declared single-seed rule, 4/6 checkpoints); c = 512 passed at the threshold (3/6); c = 32
  failed (1/6). A0 is ahead early in every configuration.
- **Confirmatory, seeds 2–6** ["Confirmatory result"]: M1 (c = 128) faster in **5/5** pairs, median paired difference
  **44 ms**, 95% CI **[26, 54]**, exact Wilcoxon p = 0.0625 (the n = 5 floor). Declared rule passes.
- **Seeds to 10** ["Seeds-to-10 result"]: new A0 runs on seeds 8–12 paired with the M1 controls from P4b. M1 faster in
  **10/10** pairs, median laps 49.735 s vs 49.774 s, median paired difference **39 ms**, 95% CI **[35, 49]**, exact
  two-sided Wilcoxon **p = 0.002** (0.00195). Declared rule (≥ 8/10, median > 0, p < 0.05) passes. Seeds 8–12 alone:
  5/5, median 38 ms, CI [33, 62]. Limit: the M1 side of all 10 pairs was known before the A0 runs.

| Seed | 2 | 3 | 4 | 5 | 6 | 8 | 9 | 10 | 11 | 12 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M1 (s) | 49.745 | 49.723 | 49.737 | 49.730 | 49.732 | 49.736 | 49.741 | 49.741 | 49.721 | 49.734 |
| A0 (s) | 49.771 | 49.777 | 49.772 | 49.774 | 49.778 | 49.774 | 49.774 | 49.778 | 49.783 | 49.774 |
| A0 − M1 (ms) | 26 | 54 | 35 | 44 | 46 | 38 | 33 | 37 | 62 | 40 |

**Time to target.** Bruteforce is faster early and then plateaus: 49.790 s at a median 1.46×10⁸ ticks (A0) vs
3.99×10⁸ (M1); 49.765 s never within budget for A0 (10/10 censored), on every seed for M1 (median 1.13×10⁹).
Bruteforce plateaus near 49.774 s, consistent with what remains reachable behind the horizon.

### 5.2 Where each method gains (lap audit, exploratory)

A fresh-process audit of 13 final laps split each one by section against the base lap ["Lap audit"]. This analysis was
not declared:
- **Bruteforce gains exactly nothing before the horizon.** On every confirmatory seed (2–6), A0's split times through
  sections 1–6 (0–34.2 s) equal the base lap's; its first changed input is at 31.4–39.7 s. This needs no statistics.
- **Forward search does gain there.** M1 gains a net **7–32 ms** in sections 1–6 (median 27), about **60%** of its
  44 ms median advantage on these seeds **(exploratory)**.
- **Median section gains, seeds 2–6 (ms):** M1 0, 0, 14, 35, −11, −13, 53, 3, 0; A0 0, 0, 0, 0, 0, 0, 20, 18, 4.
- **Early gains are partly repaid.** Over 7 M1 laps, section 4 gain and section 5–6 gain correlate at r = −0.94 (seed 2
  gains 80 ms in section 4 and loses 84 ms in sections 5–6). The cause is untested.
- **The methods are complementary.** M1 is weak at the end of the lap (median 3 ms in sections 8–9 against A0's
  21.5 ms). Declared E1 ["E1 result"] ran 0.3×10⁹ ticks of unchanged bruteforce on each M1 final lap (seeds 2–6): polish
  gained more than M1's own last 0.3×10⁹ ticks on 5/5 seeds (median difference 10 ms, CI [7, 39], p = 0.0625; the bar
  was deliberately modest). Polish gains were **exactly 0 ms in sections 1–6 on every seed** and a median 17 ms in
  sections 8–9. The best polished lap, 49.691 s (seed 5, 3.3×10⁹ ticks), is a best case and 114 ms slower than PolyTAS's
  49.577 s.

### 5.3 Baseline care (E2)

P4a (§9) found the inherited bruteforce operators coarse, so bruteforce was also given small-edit operators, as a
declared check ["E2 result"]: M1 still faster in **5/5** pairs, median 49 ms, CI [30, 59], p = 0.0625. Small edits were
slower than A0 on 5/5 seeds (median 4 ms, CI [2, 20]); no small-edit run reached 49.765 s. The retune was set by hand,
so it is one reasonable variant, not an optimal bruteforce.

### 5.4 Other tracks (A2): the declared generalisation fails

A0 vs M1 on the four A2 tracks, 5 seeds each, from the slowest PolyTAS run, with B scaled to lap length and
`M1_PARAMS` unchanged ["A2 and A1b result"]. **Declared primary:** M1 ≥ 4/5 and median > 0 on ≥ 3/4 tracks.
**FAIL, 1/4.**

| Track | B (ticks) | M1 faster | Diffs A0 − M1 (ms) | Median | 95% CI | p |
| --- | --- | --- | --- | --- | --- | --- |
| desert-1 | 1.51×10⁹ | **5/5** | 21, 24, 33, 36, 69 | 33 | [21, 69] | 0.0625 |
| winter-3 | 2.07×10⁹ | 2/5 | 0, 0, 8, 5, 0 | 0 | [0, 8] | 0.5 |
| winter-5 | 1.10×10⁹ | 0/5 | 0 on every seed (neither arm gains) | 0 | — | — |
| summer-7 | 1.87×10⁹ | 0/5 | 0 on every seed (neither arm gains) | 0 | — | — |

- **Floor effects.** On three tracks neither method found anything from these base laps (A0 seed 2 on summer-7: 0
  faster finishes among 259,412 candidates). The declared rule counts "no gain available to either arm" as a failure,
  and we keep it so.
- **Scope.** "Forward search beats bruteforce" is a Summer 5 result, consistent with desert-1, the one further track
  where gains exist.
- **Descriptive only.** The five-track Spearman correlation between the pre-horizon fraction of the lap and M1's
  advantage per second is −0.78; with n = 5 and three ties at zero it supports nothing.

### 5.5 What the horizon does and does not explain

On Summer 5 the horizon matches where bruteforce gains (all after it) and where E1 polish gains (none before it), and,
in the exploratory audit, where most of M1's advantage comes from (before it). That is a descriptive fit on one track.
It separates open-loop bruteforce from forward re-planning; it does not separate forward-search variants from each other.
On the PolyTAS bases of §6, all forward-search arms gain before the horizon (§7.3).

### 5.6 Tracking is not re-planning (S0, declared negative)

If the horizon limits open-loop replay, a feedback tracker that holds the base line might extend it. S0 tested a
feedforward-plus-bang-bang steering tracker on lateral offset and heading error, frozen on development runs
["S0 result"]. On the Summer 5 record lap the finish share of early perturbations rose from 0.146 to 0.202 (ratio 1.39,
bar 2), with a median rescue cost of +60 ms (bar 20 ms); on the winter-3 slow PolyTAS lap the ratio was 1.51 and the
cost +437 ms, with 0 improvements. **FAIL** on both laps. These laps run at a tolerance tighter than a binary-input
tracker can hold: a 15 ms steering pulse leaves the car 1–3 m off line. Pre-horizon gains have to be re-planned from
savestates, not tracked.

---

## 6. The known-gap benchmark

### 6.1 Definition

Improvement from a near-optimal lap has no known ceiling, so "no gain" cannot be distinguished from "nothing to gain"
(the floor effects of §5.4). The benchmark uses PolyTAS's two or three verified runs per track: search starts from a
slower PolyTAS lap, and the fastest PolyTAS lap on the same track, on the same line, shows that a faster lap exists.

| track | base (PolyTAS position) | gap to fastest PolyTAS | budget (ticks) | horizon on base (s into lap) |
| --- | --- | --- | --- | --- |
| summer-5 | 49.763 s (2) | 186 ms | 3.00×10⁹ | 42.8 |
| winter-3 | 34.378 s (2) | 159 ms | 2.07×10⁹ | 26.4 |
| winter-5 | 18.306 s (3) | 158 ms | 1.10×10⁹ | 12.1 |
| desert-1 | 25.139 s (2) | 130 ms | 1.51×10⁹ | 18.9 |
| summer-7 | 31.129 s (3) | 100 ms | 1.87×10⁹ | 25.7 |

Budgets scale with lap length; seeds 2–6; arms compared at equal simulator ticks. Base laps and targets are PolyTAS
recordings, credited; the faster lap is never loaded by any search arm.

**Primary measure: absolute ms per track.** "Gap recovered", (base − lap)/(base − fastest PolyTAS), is reported as a
descriptive secondary only, because the benchmark has
- **a floor:** on summer-7 neither M1, g1-random nor g1-pulse gains on any seed, so it carries no information for S1
  (only the S2 arm moves it); winter-5 moves 0–5 ms in S1;
- **an undefined ceiling:** nothing shows that the faster PolyTAS lap is reachable by local edits from the slower one.

### 6.2 What the faster laps differ in (PolyTAS diagnostic)

A scratch diagnostic, **not a declared test** (`direction-2026-11-16.md` §2; `tools/polysim/diagnostics/tasdiff.mjs`,
`tassplit.mjs`), compared each slower base with its faster PolyTAS lap:

| Track | Gap (slow − fast) | Input frames that differ | First input difference | Line separation, median / max | Gain already made by 50% of lap |
| --- | --- | --- | --- | --- | --- |
| Summer 5 | 186 ms | 22% | 4.0 s | 0.30 / 4.1 m | 109 ms |
| winter-3 | 159 ms | 29% | 3.4 s | 0.30 / 2.2 m | 74 ms |
| winter-5 | 158 ms | 33% | 1.0 s | 0.64 / 4.3 m | 57 ms |
| desert-1 | 130 ms | 47% | 4.0 s | 0.72 / 2.9 m | 69 ms |
| summer-7 | 100 ms | 27% | 9.7 s | 0.20 / 4.3 m | 31 ms |

- **Same line, many rewritten inputs.** The faster laps stay within a median 0.2–0.7 m of the slower ones but change
  22–47% of input frames.
- **The gain builds gradually,** roughly linearly at about 1–4 ms per second of lap, from 20–40% of the way through.
- **A substantial part is made early.** By mid-lap, 31–109 ms of the 100–186 ms gaps is already made. This was measured
  at mid-lap, not at the horizon (which lies later, at 5–10 s remaining), so it bounds the pre-horizon share from below
  rather than measuring it.

The faster laps differ by many small, coordinated input changes spread over the lap, not by one trick. PolyTAS describes
its method only as "staged re-planner + climber polish" (commit 3248130), and its public engine has no savestates. We
do not know how its laps were found and make no claim about its method. Its staged re-planner may resemble our forward
search; if so, our contribution is the controlled comparison, with PolyTAS credited.

---

## 7. Proposal structure (S1 and its ablation)

### 7.1 Pulse proposals

TAS laps steer by pulsing, with 34–63 steering changes per second against 5.8 for a human lap. The pulse operator
distribution (`tools/polysim/pulse.mjs`) changes pulse patterns rather than single key runs:
- re-modulate the steering duty in a 50–500 ms window, as PWM with a 4–40 ms period;
- shift the pulse phase;
- re-modulate brake or throttle duty.

Each operator changes many frames while keeping the window's average input close to the original. G1 runs these inside
M1's sweep (§3.5): 1 s segments, 128 rollouts per segment, a 3 s position-aligned lookahead and M1's score. A beam of
states per segment was tried in development and did not help (beam 8 was worst), so the tested arm is beam 1
["S1 development round 2", exploratory, on the Summer 5 record lap].

### 7.2 Declared result (S1: g1-pulse vs M1)

["S1 result", 2026-11-19; declaration commit 628f635.] Over 25 (track, seed) pairs g1-pulse is faster than M1 in
**17/25**; median paired difference **+8 ms**, bootstrap 95% CI [0, 14]; exact Wilcoxon on the non-zero pairs
**p = 7.6×10⁻⁵**. **PASS.** All 50 final laps were re-replayed from t = 0 in fresh processes and pass Verify.

| track | paired diffs m1 − g1 (ms), seeds 2–6 | g1 faster | median [95% CI] (ms) | gap recovered, median g1 / m1 (descriptive) |
| --- | --- | --- | --- | --- |
| summer-5 | 40, 13, 6, 14, 42 | 5/5 | 14 [6, 42] | 0.22 / 0.15 |
| winter-3 | 39, 8, −7, 33, 60 | 4/5 | 33 [−7, 60] | 0.24 / 0.00 |
| winter-5 (floor) | 0, 3, 5, 1, 0 | 3/5 | 1 [0, 5] | 0.006 / 0 |
| desert-1 | 13, 41, 14, 24, 13 | 5/5 | 14 [13, 41] | 0.48 / 0.28 |
| summer-7 (floor) | 0, 0, 0, 0, 0 | 0/5 | 0 [0, 0] | 0 / 0 |
| pooled | | 17/25 | 8 [0, 14] | 0.18 / 0.00 |

**Robustness and scope (critic reanalysis).** The pooled result holds under a sign test (p = 1.4×10⁻⁴), a permutation
test stratified by track (p = 2×10⁻⁴) and dropping any one track (all p ≤ 0.0025). With the **track as the unit**, the
exact sign-flip test gives **p = 0.125**; the random-effects estimate is 6.3 ± 4.7 ms with I² = 0.87, and the
cluster-bootstrap CI of the median is [0, 33] ms. The effect rests on three tracks (summer-5, winter-3, desert-1). It
generalises to these five tracks, not to tracks in general.

**Claim (narrowed).** *The pulse operator distribution beats the random-edit operators at equal ticks on these five
tracks (17/25, p = 7.6×10⁻⁵; track-as-unit sign-flip p = 0.125).*

### 7.3 The ablation is attribution, not replication

["S1 ablation result", 2026-11-21; declared with S1.] The same G1 loop with M1's random edits (g1-random) on the same
tracks, bases, budgets and seeds: g1-pulse beats g1-random in **17/25** pairs, median **+5 ms**, CI [0, 18], exact
Wilcoxon **p = 1.4×10⁻⁴**. **PASS.** All 25 g1-random laps re-replayed and pass Verify. Per track, random − pulse
medians are 17, 33, 1, 18 and 0 ms (summer-5, winter-3, winter-5, desert-1, summer-7; pulse faster 5/5, 4/5, 3/5, 5/5,
0/5).

This is **not independent evidence** for S1. At beam 1, g1-random runs M1's code: 16/25 final laps are byte-identical
to the same-seed M1 lap (13 never leave the base lap; 3 are identical improved laps; on winter-3, winter-5 and summer-7
all 15 are identical), and on the other 9 pairs g1-random is faster in 5 and M1 in 4 (exploratory). Its differences
correlate with the S1 differences at r = 0.86 (critic reanalysis). The ablation and S1 therefore share their effective
control. We report them as one finding, *the proposal distribution is what differs*, plus an identity check showing
that G1's two loop changes did nothing visible with random edits.

**Where the gain is (exploratory).** Matched-position splits (`diagnostics/gainsplit.mjs`) put every forward-search
arm's gain before the measured horizon, with a little given back after it: total / before-horizon gain summed over
tracks and seeds is g1-pulse 727 / 827 ms, g1-random 377 / 516 ms, M1 365 / 493 ms. Pulse makes *more* pre-horizon
gain, not gain in a different place. g1-pulse also gains sooner (median gain at half budget: summer-5 25 vs 14 ms,
desert-1 32 vs 11 ms, winter-3 15 vs 0 ms) and finds more faster passes (winter-3: 25 vs 2).

### 7.4 What is not yet attributed

An offline sample of 20,000 proposals per arm (critic reanalysis) shows the two distributions differ in more than
pulse structure:
- **Edit size.** Pulse edits are smaller: 65–85 against 107–118 frames changed. Pulse also produces 16–21% no-ops.
- **Key mix.** Pulse edits are about 88% steering. Random edits spend about half their flips on throttle and brake,
  including `remove` deleting up to 1 s of held throttle, on laps that hold throttle 93–100% of the time.

So "pulse beats random" may only mean "pulse does not waste candidates on lifting the throttle". Whether the PWM
structure itself matters is untested.

[pending mechanism round: coloured-noise, key-mix-matched, solid-block, tube-M1, fixed-seed replicate SD]
*(For this section: g1-pulse against coloured-noise edits matched on frames changed (iCEM-style); random edits limited to
the pulse key mix (no throttle removal); pulse with period = window (solid block). Fresh seeds 7–11. An offline
pre-check of the share of candidates that beat the unedited continuation comes first.)*

### 7.5 Positioning

The pulse distribution is a structured, temporally correlated perturbation of binary inputs. It is related to coloured
noise in sampling planners (Pinneri20, iCEM) and in exploration (Eberhard23), contrasts with smoothing the sequence
(Kim22, SMPPI), and resembles sum-up rounding of a relaxed control into binary PWM (Sager12); chattering optimal
controls (Fuller phenomenon; ZelikinBorisov94) are a reason binary controls might pulse at all. TAS pulsing itself may
partly be an artefact of randomised bruteforce (SaiMoen-simplifier). Until the coloured-noise and key-mix-matched arms
run, the claim is the narrowed one in §7.2, and we do not call the operator novel.

---

## 8. Terminal value (S2)

### 8.1 The end score

In the spirit of learning MPC (Rosolia18, Rosolia17, Rosolia20) and trajectory libraries (Stolle06), a candidate
window's end state is scored by elapsed time plus the time-to-go of the nearest stored state of a finished lap (within
2 m and 30° of heading), plus a speed-deficit penalty; it falls back to M1's score when nothing is in range. The stored
laps are the base lap, the run's shared best laps and the laps that worker finished itself; tracing a worker's own laps
is charged to the budget, and the faster PolyTAS lap is never loaded. The two knobs were frozen after three
single-seed development rounds (exploratory) on development laps that are not benchmark base laps but include the
Summer 5 record lap, on a benchmark track; the 4 ms between the two best settings is inside seed noise.

### 8.2 Declared result (S2: g1-pulse-ss vs g1-pulse)

["S2 result", 2026-11-23; declaration commit 3f2bba8.] Same benchmark, seeds and rule as S1. The safe-set arm is faster
in **18/25** pairs (5 losses, 2 ties); median **+11 ms**, bootstrap 95% CI [3, 37]; exact Wilcoxon on 23 non-zero pairs
**p = 0.030**. **PASS.** All 25 final laps re-replayed and pass Verify.

| track | paired diffs control − ss (ms), seeds 2–6 | ss faster | median [95% CI] (ms) | gap recovered, median ss / G1 (descriptive) | finished share of passes, ss / G1 |
| --- | --- | --- | --- | --- | --- |
| summer-5 | −29, −11, −10, 11, 0 | 1/5 | −10 [−29, 11] | 0.24 / 0.22 | 0.54 / 0.85 |
| winter-3 | 45, 50, 81, 39, 37 | 5/5 | 45 [37, 81] | 0.52 / 0.24 | 0.74 / 0.71 |
| winter-5 (floor for S1) | 11, 15, 6, 10, 0 | 4/5 | 10 [0, 15] | 0.07 / 0.006 | 0.11 / 0.79 |
| desert-1 | 47, 3, 8, −60, −61 | 3/5 | 3 [−61, 47] | 0.52 / 0.48 | 0.29 / 0.88 |
| summer-7 (floor for S1) | 37, 38, 21, 24, 35 | 5/5 | 35 [21, 38] | 0.35 / 0 | 0.40 / 0.71 |
| pooled | | 18/25 | 11 [3, 37] | 0.28 / 0.18 | |

- **Uneven.** Clear on winter-3 and summer-7, small on winter-5. No improvement is shown on summer-5, the primary track
  (1/5). desert-1 is mixed, with two losses of about 60 ms.
- **Fewer finished passes** on four of five tracks (winter-5: 11% against 79%), a risk stated before the data. The
  lookup misses on 42–64% of candidate windows.
- **Where the gain is (exploratory).** Total / before-horizon gain summed over tracks and seeds: 1074 / 1281 ms against
  727 / 827 ms for G1. On summer-5 the value gains more before the horizon (397 vs 310 ms) but gives back 188 ms after
  it (G1: 62).

**Statistics with the track as the unit (critic reanalysis).** Exact sign-flip **p = 0.375**; random effects
16.6 ± 18.0 ms. Leaving out winter-3 gives p = 0.27, leaving out summer-7 p = 0.20. With Holm over the S family (S0, S1,
ablation, S2), S2's p becomes **0.06**.

**Not declared (exploratory).** S2 against M1 is the strongest comparison in the set: 21/25 faster, positive on all five
tracks, cluster CI [11, 72] ms. It was not declared and gates nothing.

### 8.3 What the score probably does

The matched-window score is `frames + time-to-go + speed penalty` (`safeset.mjs:84`). It drops M1's line penalty
(100 ms/m) and heading penalty (5 ms/°), so inside a 2 m / 30° tube line and heading cost nothing. On summer-7 and
winter-3 all five seeds made their first gain on the worker's first pass, while the safe set held only the base lap;
on summer-7 seeds 4–6 that was the whole final gain (critic reanalysis). Where S2 wins, the multi-lap sampled value was
therefore not involved, and the lower finished share fits rollouts drifting to the tube edge. The likeliest reading is
penalty removal, not a learned value.

**Claim (narrowed).** *An end score that drops line and heading penalties near stored laps helps on three tracks (18/25,
p = 0.030; track-as-unit p = 0.375; Holm over the S family 0.06). Whether the sampled safe-set value matters is
untested.*

### 8.4 Pending control

[pending mechanism round: coloured-noise, key-mix-matched, solid-block, tube-M1, fixed-seed replicate SD]
*(For this section: g1-pulse; g1-pulse-ss (frozen); tube-M1, i.e. M1's score with line and heading penalties zeroed
within 2 m / 30° and no safe set. If tube-M1 matches g1-pulse-ss, S2 is penalty removal, not LMPC.)*

Equal ticks do not charge safe-set lookups; CPU time per tick is to be reported **[open]**. S3 (a learned policy or
value) is not started; all five critics advised against it until the S2 value is shown to beat the tube control.

---

## 9. Declared negatives

Each test below was declared in the log, with its rule and kill rule, before its data existed. Failed rules are
reported as failed. All laps are headless replay plus game Verify.

| Test (log entry) | Question | Arms, n | Result | Rule |
| --- | --- | --- | --- | --- |
| P4a ["P4a result"] | Does a ranker distilled from M1's logs rank candidates offline? | 6,027 segments, seed 7 | top-16 hit 47.3% (chance 12.5%); gain 18.8 ms [17.0, 20.5]; state-free as good (51.5%, 21.1 ms; exploratory) | pass (offline only) |
| Seed-held-out ranker ["Seed-held-out ranker result"] | Does state help on unseen seeds? | 15 fold-size pairs | state loses on median gain in 15/15 | not met |
| P4b primary ["P4b result"] | Does the ranker help M1 online at c = 128? | M1+π vs M1, seeds 8–12 | 0/5 faster, −9 ms [−15, −1], p = 0.0625 | **FAIL** |
| P4b secondaries | statefree, hand-set small edits, π vs statefree, π vs small | n = 5 each | 2/5, −1; 3/5, +6; 1/5, −3; 1/5, −8 ms | **FAIL** ×4 |
| C-sweep ["C-sweep result"] | Do priors help at small budgets? | M1+π vs M1 at c = 16 / 32 | 2/5, −5 ms [−26, 25]; 2/5, −10 ms [−31, 8] | **FAIL** ×2 |
| SFT prior ["SFT prior result"] | Does a prior trained on top leaderboard laps rank search candidates? | offline | hit 14.5% (bar 18.75%), gain 2.5 ms; adds nothing to distillation | **FAIL** (S1, S3) |
| Component B ["Component B extension result"] | Does a line archive help M1? | m1-b vs M1, n = 10 | 6/10, 2.5 ms [−17, 11], p = 1.0; fresh seeds 2/5, −17 ms | **FAIL** (n = 5 pass did not replicate) |
| Search-found elites | Do they add to human elites? | m1-b vs m1-b-human, n = 10 | 3/10, −4.5 ms [−14, 7], p = 0.375 | not supported |
| Stepping stones | Do slower stones contribute ≥ 10 ms? | n = 10 | 1/10 seeds (bar 6/10) | **FAIL** |
| m1-σ ["m1-σ result"] | Does sensitivity-allocated compute help? | Summer 5 n = 10; winter-3 n = 5 | 2/10, −8.5 ms [−17, 0], p = 0.039 (slower); 0/5, 0 ms | **FAIL** ×2 |
| A1 P1 ["A1 result"] | Does the controllability statistic predict bruteforce gains? | 167 A0 edits | AUC 0.665 [0.642, 0.684] (bar 0.75) | **FAIL** |
| A1 S1 | Does aligned replay finish ≥ 2× more early edits? | sections 1–6 | F_aligned = F_open = 0.092 | **FAIL** |
| A1b-1 ["A2 and A1b result"] | Does the frozen survival statistic predict on fresh tracks? | 4 tracks | AUC ≥ 0.75 on 1/4 (desert-1 0.790); three undefined | **FAIL** |
| A2 primary | Does M1 beat A0 on further tracks? | 4 tracks × 5 seeds | 1/4 tracks (§5.4) | **FAIL** |
| H1 ["Lap-quality horizon result"] | Does the horizon move with lap quality? | 18 laps | ρ = 0.27, p = 0.136 (bar ρ ≥ 0.5, p < 0.05) | **FAIL** |
| S0 ["S0 result"] | Does a closed-loop tracker extend the horizon? | 2 laps | ratio 1.39 / 1.51 (bar 2); cost +60 / +437 ms (bar 20) | **FAIL** |
| D ["D result"] | Can forward search improve the best known lap? | M1 + polish from PolyTAS 49.577 s, seeds 2–6 | 0/5 improved | **FAIL** |

**Figure 5 (placeholder): forest plot of every declared comparison**, median paired difference with 95% CI, coloured by
pass or fail, with the S family marked and Holm-adjusted p shown. [open: to be produced from the per-test score JSONs]

Notes that the table cannot carry:
- **The distilled prior is an edit prior.** State never beat state-free on median gain in any of 15 paired capacity
  fits up to 1024×4 ["P4a capacity check result"] or on held-out seeds. Offline success did not transfer online
  (Lambert20). Proposer inference took about 30 ms per segment (162 s of about 64,000 thread-seconds on seed 8), so cost
  does not explain the P4b failure.
- **No budget trend.** The prior's median difference is −5, −10 and −9 ms at c = 16, 32 and 128; the "priors help at
  small budgets" explanation (Grill20, Danihelka22, Snell25) is not supported here. Plain M1's own median laps are
  49.757 / 49.735 / 49.736 s.
- **m1-σ moves budget the wrong way (post hoc, untested).** The open-loop profile measures where *bruteforce* can gain,
  late in the lap, while forward search gains early.
- **Lap quality.** The apparent trend came from the two fastest laps (PolyTAS 49.577 and 49.763 s), which have the two
  earliest horizons (6.98, 6.96 s remaining); pooled n = 21 gives ρ = 0.43, p = 0.027, still below the bar.
- **A0 / E1 / E2 / M1 vs A0 and S1, ablation, S2** are the declared passes (§5, §7, §8).

**What the negatives have in common (interpretation, untested).** Every learned or structural addition we tested,
rankers at three budgets, a demonstration prior, a line archive and sensitivity-weighted allocation, re-weights or
relocates candidates drawn from the same random-edit operators. The one change that helped on these five tracks
replaced the operators themselves (§7). **Hypothesis, untested:** learned proposals fail here because they rank inside
a vocabulary that cannot express the useful edits; a ranker can only choose among candidates the operators generate.
A test would train the same ranker over the pulse (or a coloured-noise) vocabulary; it has not been run and is not
planned until the mechanism round reports.

---

## 10. Limitations and ethics

- **Scope of the method results.** S1 and S2 generalise to these five tracks, not to tracks in general (track-as-unit
  p = 0.125 and 0.375). S2 shows no improvement on the primary track. The S1 attribution (pulse structure vs key mix or
  edit size) and the S2 mechanism (sampled value vs penalty removal) are untested. A reviewer may read roughly 10 ms
  medians from game-specific operators at unconverged budgets as tuning for one game; what we expect to transfer is the
  measurement protocol and the controlled record.
- **Seeds.** Seeds do not pin 16-thread runs; pairing is nominal; the fixed-seed replicate SD is unmeasured. Several
  controls were reused from earlier commits under different machine load (same code path checked). In the n = 10 M1 vs
  A0 test the M1 side was known before the A0 runs.
- **Benchmark.** The known gap has a floor (summer-7, winter-5) and an undefined ceiling. Development rounds for S1 and
  S2 used the Summer 5 record lap: not a benchmark base, but a benchmark track.
- **Forward vs bruteforce** holds on Summer 5 (n = 10) and desert-1 (n = 5) and failed its declared generalisation test
  (1/4), mostly as a floor effect the rule does not distinguish from M1 losing. Budgets were scaled by lap length and
  `M1_PARAMS` were not retuned. M1 is still improving at 3×10⁹ ticks; bruteforce had plateaued. Bruteforce was retuned
  once, by hand (E2).
- **The horizon is descriptive.** Its survival statistic and rule were defined post hoc on Summer 5, then tested on
  fresh tracks (location passed against a wide band; prediction failed). It is measured for one perturbation family and
  threshold. The Lyapunov reading (§4.5) is consistent with the data but no test isolates δ or tol.
- **Exploratory analyses**, not declared: the lap-audit section split and the 60% figure; the post hoc survival AUC;
  the five-track ρ = −0.78; the PolyTAS diagnostic; gain location; S2 vs M1; every critic reanalysis.
- **Compute reporting.** Safe-set lookups are uncharged by the tick metric; CPU time per tick and the tick-to-GPU-hour
  exchange rate are not yet reported **[open]**.
- **Learned components.** One hand-chosen 55-feature state description and one edit encoding; the SFT prior used one
  encoding of "human difference" with no advantage weighting; the state-free findings are offline.
- **Verification.** Times are headless replay plus game Verify, not in-browser; the in-browser route is blocked
  (§3.2) and pending the developer **[open]**.
- **Ethics and legal.**
  - PolyTrack is proprietary. Its files are cached locally by hash and never redistributed; a benchmark release needs
    the developer's permission, and a datasets-track submission is gated on it.
  - Nothing was submitted to the leaderboard, profile or verification APIs, or to PolyTAS. Leaderboard access was
    read-only and paced. Leaderboard laps are referred to by position only; nicknames are not published.
  - PolyTAS recordings (MIT) are used with credit as fidelity checks, base laps and targets.
  - The developer's permission is required before submission **[open]**.

---

## 11. Conclusion

In an exact replica of a chaotic contact engine, open-loop input search has a sharp, directly measurable limit: edits
that change the outcome stop surviving to the finish at 5.4–11.8 s of remaining lap on every profile, as a Lyapunov
predictability time with a nearly flat divergence rate would predict. On Summer 5 bruteforce gains only behind that
horizon, and forward re-planning from savestates, which gains in front of it, beats bruteforce at equal ticks (10/10
seeds, median 39 ms, p = 0.002). The declared generalisation failed, mostly because neither method improves
near-optimal laps; the known-gap benchmark addresses that by giving each start a faster lap known to exist.

On that benchmark, what limits forward search is the edit vocabulary. The pulse operator distribution beats the
random-edit operators at equal ticks on these five tracks (17/25, p = 7.6×10⁻⁵; track as unit p = 0.125), and an end
score that drops line and heading penalties near stored laps helps on three tracks (18/25, p = 0.030; Holm 0.06). Every
learned or structural addition we declared failed. Why pulse helps, whether the sampled value matters and whether
learned proposals fail because of the vocabulary they rank within are open; the mechanism round (§7.4, §8.4) is designed
to answer the first two.

---

## Appendix plan (not yet written)

- **A. Measured mechanics** (secondary contribution, CLAUDE.md §1): air control by savestate intervention, key overlaps,
  landing attitude. Numbers in the log, "Phase 1".
- **B. Repair study:** pilots V1–V2 and the repair-search pilot that lost to bruteforce on one seed (−30 vs −49 ms;
  "Study pilot result"). It is named "A1" in the log but is unrelated to the A1 sensitivity profile.
- **C. Reproducibility:** commits, configs, seeds, game hashes, manifests, declaration timestamps, and the
  PolyModLoader non-exactness finding.
- **D. Per-seed tables** for every declared test, and the full declared-test list with families and adjusted p.

## Figures to produce

1. Survival rate S_open(t) along the Summer 5 lap, with A0 accepted-edit locations and the horizon marked.
2. Horizon (s remaining) for all profiles against lap length and lap time, with λ.
3. M1 vs A0 best lap against ticks (n = 10), with time-to-target curves (exists for seeds 2–6:
   `m1-vs-a0-gain-vs-ticks.png`).
4. Section gains of M1, A0 and E1 polish against the horizon (exists in part: `m1-vs-a0-section-gains.png`).
5. **Forest plot of every declared comparison** (§9): median paired difference with CI, coloured by pass or fail.
6. Known-gap benchmark: cumulative time difference along the lap for the five PolyTAS pairs, with each track's horizon.
7. Per-track absolute-ms effects for S1, ablation and S2 (and, when run, the mechanism-round arms).

## References used

From `references.md`: SaiMoen, SaiMoen-simplifier, Machado18, Wurman22, Fuchs21, Linesight, Chung16, Chance22,
Strogatz15, Boffetta02, Metz21, Parmas18, Suh22, Wang23, Antonova22, Xu22, Georgiev24, Krener16, Bohn21 (partial),
Krishna23, Young24, Blonigan (partial), Schoukens19 (partial), PerezLiebana13, Gaina20, Liniger14, Rosolia17, Rosolia18,
Rosolia20, Stolle06, Williams17 (partial), Pinneri20 (partial), Eberhard23, Kim22, Sager12, ZelikinBorisov94, Howell22,
Murphy13 (partial), Gross22, SBench26, Toromanoff19, Ichter18, Sacks23 (partial), Power24 (partial), Kurtz25, Brud25,
Anthony17, Silver17, Hubert21, Wang25, Liu26, Grill20 (partial), Danihelka22 (partial), Snell25, Jones21, Lambert20,
Bagatella22, Wen20, Hansen23b, Jain25, Salimans18, Wagenmaker25, Bhatt26, Weaver24, Mouret15, Ecoffet21, Lu25, Gaier19
(partial), Boldi23, Cuccu11 (partial), Limozin26, PolyTAS.

From `lit-review-3.md`, all [verify]: DIRTREL; Kapania & Gerdes 2015; Feedback-MPPI (arXiv 2506.14855); residual RL
(arXiv 1812.06298, 1812.03201); SMB1OptBot; JaffarPlus; IW and Rollout IW (arXiv 1801.03354). Backplay and PSDP are
no longer cited (the closed-loop/curriculum design they motivated was not built).

Entries marked "partial" or [verify] in `references.md` must be read before submission.
