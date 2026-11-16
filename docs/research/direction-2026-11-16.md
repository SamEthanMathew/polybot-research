# Where we stand and which direction next (2026-11-16)

The chaos-horizon programme (items 9–15) is complete. The orchestrator stopped on 2026-11-12 after the C-sweep. This note
collects every result, the gap diagnostic against PolyTAS, the third literature review
(`docs/research/lit-review-3.md`) and the candidate directions, so the user can choose one. Nothing here is declared
or running.

## 1. Scoreboard: do our methods beat the baselines, and what already exists?

| Method | vs bruteforce (A0) | vs plain forward search (M1) | Result | Log entry |
| --- | --- | --- | --- | --- |
| **M1 forward receding-horizon search** | **Wins** on Summer 5, 10/10 seeds, median 39 ms, p = 0.002; desert-1 5/5, median 33 ms. Ties at 0 ms on winter-3, winter-5, summer-7 (A2 primary FAIL, 1/4) | — | Our only working method | Seeds-to-10 result; A2 result |
| E1 end-of-lap polish | — | Adds to M1 | Best lap **49.691 s** | E1 result |
| E2 small-edit bruteforce | Loses to M1 5/5 | — | — | E2 result |
| Learned ranker (P4b) | — | 0/5 at c = 128 | FAIL | P4b result |
| Learned ranker at small budgets (C-sweep) | — | 2/5 at c = 16 (−5 ms), 2/5 at c = 32 (−10 ms) | FAIL. The prior does not help at any budget | C-sweep result |
| Human-demonstration prior (SFT) | — | Failed offline gate | FAIL | SFT prior result |
| Line archive and stepping stones (Component B) | — | 6/10 at n = 10, p = 1.0 | FAIL | Component B extension result |
| Sensitivity-allocated M1 (m1-σ) | — | **Slower** 8/10, median −8.5 ms | FAIL | m1-σ result |
| Beat the best TAS (D) | — | 0/5 seeds improve 49.577 s | No gain | D result |
| **PolyTAS** (public board, method undisclosed) | — | — | **Beats all of ours**: Summer 5 49.577 s; 100–186 ms faster than its own slower laps, which our search cannot improve | — |

Measurement results:
- **Horizon location: holds.** The horizon sits at roughly constant remaining lap time:
  - 5.4–8.0 s on four further tracks (A1b-2 PASS 4/4);
  - 7.0–11.8 s on 18 Summer 5 laps (median 9.4 s);
  - 9.3 s on the Summer 5 record lap.
- **Bruteforce stops before the horizon: holds.** No effective open-loop edit survives earlier than that (0 of about 16,800 in sections 1–5).
- **Predictive horizon claims: failed.**
  - A1 P1: AUC 0.665.
  - A1b-1: 1/4 tracks.
  - The horizon does not move with lap quality: ρ = 0.27.
  - Allocating by sensitivity is worse than not allocating.
- **Fidelity: 37/37.** Every PolyTAS run on all 17 tracks finishes at exactly its claimed frame.

**Bottom line:**
- Forward search is the only method that beats bruteforce, and nothing we added beats forward search.
- PolyTAS beats everything we have.
- The current paper is a measurement paper (the horizon exists and is stable) plus a set of carefully declared negatives. That suits a workshop or game-AI venue.

## 2. The gap diagnostic: what PolyTAS's faster laps do differently

This is a scratch analysis, reproducible with the `tools/polysim/diagnostics/tasdiff.mjs` and `tassplit.mjs`. It is not a declared test. For each track it compares PolyTAS's slowest and fastest runs:

| Track | Gap | Input frames that differ | First input difference | Line separation, median / max | Gain already made by 50% of the lap |
| --- | --- | --- | --- | --- | --- |
| Summer 5 | 186 ms | 22% | 4.0 s | 0.30 / 4.1 m | 109 ms |
| winter-3 | 159 ms | 29% | 3.4 s | 0.30 / 2.2 m | 74 ms |
| winter-5 | 158 ms | 33% | 1.0 s | 0.64 / 4.3 m | 57 ms |
| desert-1 | 130 ms | 47% | 4.0 s | 0.72 / 2.9 m | 69 ms |
| summer-7 | 100 ms | 27% | 9.7 s | 0.20 / 4.3 m | 31 ms |

- **Same line, but a large share of the inputs rewritten.** The gain builds up roughly linearly, at about 1–4 ms per second of lap, from 20–40% of the way through the lap.
- **Most of it lies before the horizon**, which is exactly the region where:
  - open-loop bruteforce gains nothing;
  - M1 found 0 ms on three tracks starting from these same slower laps.
- **The real target is many small, coordinated gains spread over the lap**, not one trick.
- **PolyTAS's method** is described only as "staged re-planner + climber polish" (commit 3248130). Its public engine has no savestates.

## 3. What the literature and TAS practice say we are missing (details in lit-review-3.md)

| Missing piece | What others do | What we do |
| --- | --- | --- |
| Closed loop | A tracker or policy holds the line, so early changes don't break the rest of the lap (DIRTREL, ILC racing, residual RL, Song et al. 2023) | Index-aligned replay, which A1 S1 showed rescues nothing |
| Short, state-based targets | Score at a gate inside the horizon: arrival time plus speed, under bounds (TMInterface triggers, Speed Ladder, Finetuner; LMPC time-to-go; SHAC terminal value) | A 3 s lookahead score, then commit |
| A population of states | Beam search with dominance pruning per progress bucket (SMB1 bot, JaffarPlus), IW novelty, sequential halving (Gumbel) | Greedily commit the best of c candidates each second |
| Correlated changes | Coloured noise or spline knots along arc length (iCEM, Predictive Sampling, Foehn 2021) | Independent random flips and shifts |
| Learning from savestates | Backward curriculum along a demonstration (Salimans & Chen 2018, Backplay, Go-Explore robustification, PSDP) | Distilled ranker: offline only, no closed loop |

Gaps the surveys found no published work on (re-check before claiming any):
- No racing RL has been measured against TAS precision.
- No controlled, compute-matched study of TAS practitioner heuristics exists.
- No backward curriculum from savestates has been used on a race lap.
- No search has been designed from a measured chaos horizon.
- No benchmark protocol measures known-gap recovery.

## 4. Candidate directions

### A. Horizon-gated closed-loop search (proposed architecture) — recommended
A tree or beam search over savestates taken at gates along the lap. The novel part is the combination, not any single component.
1. **Gates.** Place gates along the track at spacing set by the measured horizon (about 1–2 s apart). This turns the existing measurement into a design input.
2. **Beam.** At each gate, keep a beam of savestates. Prune it by dominance on arrival time (sub-millisecond interpolation), speed, lateral offset and heading. Spread the budget with sequential halving. An MCTS/PUCT selection rule is an ablation.
3. **Closed-loop expansions.** A feedback tracker drives each beam state to the next gate. The search perturbs the tracker's targets (speed and lateral offset) with coloured noise or knots, not individual key flips. Each segment is short and evaluated exactly, so chaos never gets a long horizon to amplify an edit.
4. **Gate value.** Use the exact time-to-go from a "safe set" of all stored lap states: ours, plus PolyTAS's (credited). A learned value network corrects it.
5. **Learning (RL).** A residual policy learns from beam winners by Expert Iteration, plus a backward curriculum from savestates. It then takes over proposals and the continuation. This retests "does learning help" in a regime where search can actually reach early gains.

The evaluation is the **known-gap benchmark**: start from PolyTAS's slower lap on the five tracks above. Report the percentage of the known 100–186 ms gap recovered at equal ticks, at least 5 seeds per arm, against A0 and M1.

| Stage | What | Cost | Kill rule |
| --- | --- | --- | --- |
| S0 | Feedback tracker. Test (a): can it re-drive a reference lap within a few ms? Test (b): does it make early edits survive where open-loop replay fails? | ~1 day to build, a few CPU hours | If it can't hold the line, drop the closed loop and run S1 open-loop |
| S1 | Gated beam search without learning, vs M1 and A0 on the known-gap benchmark (5 tracks × 5 seeds), plus ablations: gate objective, dominance pruning, tracker on/off | ~2 days to build, ~1.5 days of runs | Must recover a significantly larger share of the gap than M1 |
| S2 | Add the safe-set value | ~0.5 day | Ablation |
| S3 | Add the RL policy and learned value (2 × RTX 4090) | ~3–4 days | Ablation against S2 at equal ticks |

Paper story: "Measure the chaos horizon, then design search around it." The current results become the first half.

Risks:
- PolyTAS's "staged re-planner" may already resemble S1. Our novelty would then be the closed loop, the gates set from the horizon, the controlled study and the benchmark, with PolyTAS credited.
- If S0 fails, the RL pillar weakens.

### B. Write up the measurement paper now
- **Content:** the horizon at 5–12 s remaining on 5 tracks and about 21 laps; open-loop failure before it; M1 beating bruteforce on Summer 5 and desert-1; fidelity; the declared negatives.
- **Cost:** about 2–3 days of writing, no compute.
- **Novelty:** modest. Likely a workshop or a game-AI venue such as IEEE Conference on Games or AIIDE.

### C. RL-first
- **What:** a residual policy trained by backward curriculum on the GPUs, measured against TAS precision ("how far is racing RL from TAS?").
- **Novelty:** high if it works. Nobody has reported the RL-vs-TAS gap.
- **Risk:** high. A 1 ms precision credit-assignment problem, with no search to fall back on.

### D. Controlled study of TAS practitioner heuristics
- **What:** gate objectives, a moving scoring window, dominance pruning and input simplification, compared at equal ticks on the known-gap benchmark.
- **Pros:** cheaper than A, and empirical novelty, since no academic study exists.
- **Overlap:** this is essentially A's S1 without the closed loop or learning.

Recommendation: **A**, run as declared stages. D falls out of S1, so even if the closed loop or RL fails, the
controlled heuristic study and the benchmark still stand. B can be written in parallel from the existing results.

## 5. Decisions needed from the user
1. Direction: A, B, C, D, or a combination.
2. Whether to write the measurement-paper draft (B) in parallel.
3. Whether the watchdog should keep running while nothing is queued. It is currently ticking every 30 min with nothing to do.
