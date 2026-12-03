# PolyTrack Search Research: Progress and Direction

*Status as of 3 December 2026 · Code, results and videos: [github.com/SamEthanMathew/polybot-research](https://github.com/SamEthanMathew/polybot-research/tree/chaos-horizon) (branch `chaos-horizon`)*

> **In one sentence:** I run the racing game PolyTrack's own physics engine outside the browser, exactly, and use it to
> study a question that tool-assisted speedrunners care about but nobody has measured under controlled conditions:
> *why does trial-and-error input search stall, and what kind of search gets past it?*

---

## 1. What I want to do

**The goal is a publishable paper**, not a faster lap. PolyTrack is a good research setting because it is:

- **Exact.** Physics is deterministic, so a list of key presses always produces the same lap, to the millisecond.
- **Chaotic.** A one-frame change early in a lap grows until the car crashes or misses a checkpoint many seconds later.
- **Cheap to simulate.** Headless, the engine runs about 90,000 physics ticks per second per CPU core, with savestates.

Speedrunners improve laps by **open-loop bruteforce**: change a few inputs, replay the rest unchanged, keep the change
if the lap is faster. My central question:

> **In an exact, chaotic contact simulator, does a directly measured *sensitivity horizon* predict where open-loop
> bruteforce fails and forward search succeeds, across tracks? Can search compute be allocated by it? And why do
> learned proposals fail to help at high search budgets?**

The intended paper is an **exact-engine benchmark plus a controlled, compute-matched study of TAS-style search**.

### How I work: rules that make it publishable

- **Declare before running.** Every experiment gets a dated log entry with its arms, budget, seeds and pass/fail rule
  *before* any data exists. A failed rule is reported as a failure, never reinterpreted.
- **Equal compute.** Methods are compared at equal budgets in simulator ticks.
- **At least 5 seeds per arm**, with medians, confidence intervals and exact tests.
- **Verified laps only.** Every reported lap is replayed from t = 0 with no savestates and passes the game's own Verify.
- **Negative results count.** They go into the paper with the same detail as positive ones.
- **Ethics.** Nothing is ever submitted to the PolyTrack leaderboard. Leaderboard data stays local and anonymised.
  The game's files are never redistributed. The developer (Kodub) is asked for permission before publication.

**Prior art.** The public [polytrack-tas board](https://github.com/nickita-khylkouski/polytrack-tas) (PolyTAS, MIT) has
faster verified laps on all 17 tracks (Summer 5: 49.577 s). I never claim "fastest". I use its laps as base laps
and as known reachable targets, with credit.

---

## 2. What I built

| Piece | What it does |
| --- | --- |
| **Headless simulator** (`tools/polysim/`) | Runs the game's own physics worker and Bullet WASM in Node.js. It reproduces **50/50** top Summer 5 leaderboard laps and **37/37** PolyTAS laps on **all 17 tracks** at their exact finish frame. Savestates are byte-exact and throughput is about 750k ticks/s on 16 threads. |
| **Search methods** | Bruteforce (A0, the TAS baseline), forward receding-horizon search (M1), pulse-pattern forward search (G1), repair, line archive, safe-set value, learned rankers |
| **Measurement tools** | Per-tick mechanics, sensitivity (chaos) profiles, lap audits that show where on the lap each gain comes from |
| **Declared scorers** (`tools/score_*.py`) | Exact Wilcoxon, sign tests, bootstrap CIs, Holm correction, track-level sign-flip tests |
| **Autonomous research agents** | A detached orchestrator runs the declared job queue, and a watchdog checks health and runs tests every 6 hours |

![Phase 1 mechanics profile](https://raw.githubusercontent.com/SamEthanMathew/polybot-research/chaos-horizon/docs/research/figures/phase1-mechanics-profile.png)

---

## 3. What I tried, and what happened

The research went through three programmes. Each row is a declared test with a pre-stated rule.

### Programme 1: baselines and the chaos horizon (3–8 Nov)

| Test | Result | Verdict |
| --- | --- | --- |
| Phase 0: can the engine run headless, exactly? | 50/50 human laps exact, byte-identical across instances, savestates exact | ✅ Pass |
| Phase 1: game mechanics | In the air, only *down* changes pitch (nose-up). Line choice matters beyond pace (partial ρ up to 0.89). | ✅ Measured |
| Phase 2: bruteforce baseline | 51 of 53 bruteforce improvements start after 38 s of a 50 s lap. Early edits never survive. | First sign of the **horizon** |
| Repair-based search (A1) vs bruteforce | A1 is slower. Repair rescues early edits but costs about 0.1–0.3 s. | ❌ Fail |
| **Forward search (M1) vs bruteforce** | M1 faster in **10/10 seed pairs**, median 39 ms, 95% CI [35, 49], p = 0.002 | ✅ **Pass** |
| Lap audit: where does M1 win? | About 60% of M1's advantage comes from sections where bruteforce gains **exactly 0 ms** | ✅ Supports the horizon story |
| Learned proposal ranker (distilled from search) | Picks better candidates offline, but does **not** help online | ❌ Fail |
| Human-demonstration prior (SFT) | Fails the offline bar, so no online arm | ❌ Fail |
| End-of-lap polish (E1) | Adds to M1. Best lap **49.691 s** (headless replay plus Verify) | ✅ Pass |
| Line archive / slower stepping stones | Not better than M1 at n = 10 | ❌ Fail |

![The chaos horizon](https://raw.githubusercontent.com/SamEthanMathew/polybot-research/chaos-horizon/docs/research/figures/chaos-horizon.png)

![M1 vs bruteforce: gain vs ticks](https://raw.githubusercontent.com/SamEthanMathew/polybot-research/chaos-horizon/docs/research/figures/m1-vs-a0-gain-vs-ticks.png)

![Where each method gains, by section](https://raw.githubusercontent.com/SamEthanMathew/polybot-research/chaos-horizon/docs/research/figures/m1-vs-a0-section-gains.png)

### Programme 2: measure the horizon directly, test it across tracks (9–16 Nov)

| Test | Result | Verdict |
| --- | --- | --- |
| Sensitivity profile of Summer 5 | Of about 16,800 outcome-changing edits in sections 1–5, **none** still finishes. 49–65% do in the last two sections. | Sharp horizon (descriptive) |
| Does the horizon *predict* bruteforce gains? | AUC 0.665 against a declared bar of 0.75 | ❌ Fail |
| Horizon location across tracks | 5.4–11.8 s of remaining lap on every track tested. Local divergence rate λ ≈ 0.8–1.0 s⁻¹ (a Lyapunov predictability time). | ✅ Pass (4/4) |
| M1 vs bruteforce on 4 more tracks | Wins on 1/4. Neither method improves near-optimal base laps. | ❌ Fail |
| Allocate compute by sensitivity (m1-σ) | Slower than plain M1 (2/10) | ❌ Fail |
| Learned prior at small budgets | No help at c = 16, 32 or 128 | ❌ Fail |
| Does the horizon move with lap quality? | No (ρ = 0.27, p = 0.14) | ❌ Fail |
| Start from the best known TAS lap (49.577 s) | 0/5 seeds improve it | ❌ Fail (it is near-optimal) |

### Programme 3: horizon-gated search on a known-gap benchmark (16 Nov – now)

**Benchmark:** five tracks. Each starts from a *slower* PolyTAS lap, with the *faster* PolyTAS lap as a known reachable
target. PolyTAS's faster laps follow the same racing line but rewrite 22–47% of input frames, mostly *before* the
horizon. That is exactly where open-loop search fails.

| Stage | Result | Verdict |
| --- | --- | --- |
| S0: closed-loop steering tracker | Does not extend the horizon usefully | ❌ Fail |
| **S1: pulse-pattern proposals (G1) vs M1** | **17/25** (track, seed) pairs faster, p = 7.6×10⁻⁵. The ablation shows the proposals, not the loop, are why. | ✅ **Pass** |
| **S2: safe-set terminal value** | **18/25**, median +11 ms, p = 0.030, but only on 3 of 5 tracks | ✅ Pass (narrow) |
| Independent critique (5 critic agents) | S1 is robust, but *why* is confounded by key mix. S2 is probably "dropped penalties", not the safe-set value. | Claims narrowed |

---

## 4. The story so far

1. **Exact replica:** the game's physics, run headless, matches every recorded lap to the frame on all 17 tracks.
2. **Why bruteforce stalls:** open-loop edits stop surviving at a sharp sensitivity horizon, about 5–12 s before the
   finish on every track. That is a predictability time, consistent with chaos theory.
3. **Re-planning escapes it:** forward search from savestates beats bruteforce, mostly in the part of the lap that
   bruteforce cannot reach.
4. **What limits forward search is the edit vocabulary, not learning.** Every learned or structural add-on failed.
   Changing *what kind of edits* are proposed (pulse patterns) helped. Working hypothesis: learned proposals fail
   because they only re-rank edits from a vocabulary that cannot express the useful changes.

---

## 5. Where it is going

### Now: the mechanism round (running, 122/160 jobs done)

Declared on 26 Nov, before any data. It asks **what, exactly, makes S1 and S2 work**, on fresh seeds 7–11:

- **Pulse vs coloured noise** (frames-matched): is pulse structure special, or is it just correlated noise?
- **Pulse vs key-mix-matched random edits:** is the gain only from touching throttle and brake less?
- **Pulse vs solid blocks:** does the pulse train itself matter?
- **S2 replication**, plus a **tube control** that keeps only the reference lap: does the multi-lap safe set matter,
  or only dropping penalties near the reference?
- **Replicate noise:** how much do 16-thread runs vary at a fixed seed?

Each comparison has a fixed pass rule with Holm correction, and the interpretation of each outcome was written in
advance. *Results are not scored yet.*

### Next

- **Score the mechanism round** and narrow or strengthen the S1 and S2 claims to match.
- **Finish the paper draft** (`docs/paper/draft.md`). Framing: exact-engine benchmark, measured chaos horizon,
  compute-matched TAS search study, and declared negatives.
- **Contact Kodub** (the developer) for permission before submitting or releasing the benchmark. The draft request is
  in `docs/paper/kodub-permission-request.md`.
- **Deferred until results justify them:** RL fine-tuning (ARGO), descriptor-conditioned policies, a mechanics graph,
  and a full 17-track benchmark. Ideas wait in `docs/research/ideas-backlog.md` until a result justifies them.

---

## 6. Videos

All videos are headless-found laps replayed in the real game. Game visuals © Kodub.

- **Our Summer 5 lap, in-game replay:** [web version, 12 MB](https://github.com/SamEthanMathew/polybot-research/raw/chaos-horizon/media/videos/summer5-ingame-replay-web.mp4) · [full quality, 30 MB](https://github.com/SamEthanMathew/polybot-research/raw/chaos-horizon/media/videos/summer5-ingame-replay.mp4)
- **Ghost duel against the leaderboard lap:** [summer5-ghost-duel.mp4](https://github.com/SamEthanMathew/polybot-research/raw/chaos-horizon/media/videos/summer5-ghost-duel.mp4)

---

## 7. Where to look in the repo

| What | Path |
| --- | --- |
| Dated research log: every declaration and result | [`docs/research/log.md`](https://github.com/SamEthanMathew/polybot-research/blob/chaos-horizon/docs/research/log.md) |
| Paper draft | [`docs/paper/draft.md`](https://github.com/SamEthanMathew/polybot-research/blob/chaos-horizon/docs/paper/draft.md) |
| Claims-evidence table | [`docs/paper/outline.md`](https://github.com/SamEthanMathew/polybot-research/blob/chaos-horizon/docs/paper/outline.md) |
| Roadmap and scope decisions | [`docs/research/roadmap.md`](https://github.com/SamEthanMathew/polybot-research/blob/chaos-horizon/docs/research/roadmap.md), [`critique.md`](https://github.com/SamEthanMathew/polybot-research/blob/chaos-horizon/docs/research/critique.md) |
| S1 and S2 evaluation reports | [`s1-eval-report.md`](https://github.com/SamEthanMathew/polybot-research/blob/chaos-horizon/docs/research/s1-eval-report.md), [`s2-eval-report.md`](https://github.com/SamEthanMathew/polybot-research/blob/chaos-horizon/docs/research/s2-eval-report.md) |
| Curated results (scores, summaries, plots) | [`results/`](https://github.com/SamEthanMathew/polybot-research/tree/chaos-horizon/results) |
| Headless simulator and search code | [`tools/polysim/`](https://github.com/SamEthanMathew/polybot-research/tree/chaos-horizon/tools/polysim) |
