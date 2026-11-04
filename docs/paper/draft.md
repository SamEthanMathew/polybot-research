# Draft: The Chaos Horizon in Time-Optimal Game Control

Working draft, 2026-11-04. Every number here is traceable to `docs/research/log.md`.
Statements marked **[open]** are not yet supported and must not survive into a submission
unless later evidence supports them. Venue target and framing are revisited after pilot V1b
and the learned-repair experiment.

## Abstract (provisional)

Speedrun and time-trial problems look ideal for search: physics is deterministic, savestates
are cheap, and the objective (lap time) is exact and verifiable. We study a commercial
racing game, PolyTrack, whose physics we run headless from the game's own code. The top 50
human laps reproduce to the millisecond, giving exact human demonstrations. Tool-assisted-speedrun-style
bruteforce beats the human world record by 43 ms (49.772 s vs 49.815 s, verified by the game's
own verifier), but every improvement it finds lies in the final ~10 s of a 50 s lap.
Earlier input changes desynchronise the replayed remainder of the lap; we call the window that open-loop search can reach the *chaos horizon*.
Rolling search-based repair rescues 36% of pre-horizon edits (vs < 1% open-loop) but loses a median
294 ms per repair before the horizon (12 ms inside it), more than the time available in any single early section. **[open: whether
richer or learned repair closes this gap, and the efficiency of archive-based search once it does.]**

## 1. Introduction

- Deterministic simulators with savestates make exhaustive-looking search tempting; TAS
  communities (e.g. TMInterface bruteforce for Trackmania) rely on it, and RL systems such as
  Linesight reach world-record level on Trackmania.
- Gap: no measurement of *where along a trajectory* open-loop search can still improve it,
  or of what it costs to extend that reach.
- Contributions (supported so far):
  1. A headless, bit-exact reproduction of a commercial game's physics with savestates, with a
     fidelity oracle from 50 human leaderboard laps (Section 3).
  2. A per-tick mechanics analysis of elite human driving, including a causal test of air
     control by savestate intervention (Section 4).
  3. A measured chaos horizon: open-loop bruteforce improves the human WR by a median of 34–36 ms
     per 3×10⁸-tick budget, but only in the final ~10 s (Section 5).
  4. A repair study: zero-learning repair rescues pre-horizon edits but at a cost exceeding
     the available gain; repair cost, not edit quality, is the bottleneck (Section 6).
  5. Evidence that sufficiently strong downstream repair unlocks pre-horizon improvements: repair cost falls ~10× with
     16× search (pooled, p ≈ 10⁻⁵); verified pre-horizon WR improvements exist, and a cheap screen predicts them.
     **[open: efficiency at a matched budget]**
  6. **[open]** Amortising repair with learned (imitation-initialised) controllers, and archive-based search on top.

## 2. Related work

Go-Explore and descendants (return-then-explore with savestates); quality-diversity search
(MAP-Elites, CVT-MAP-Elites, CMA-ME); expert iteration / AlphaZero; TAS bruteforce
(TMInterface); racing RL (Linesight, GT Sophy, BeTAIL, DeltaZero); demonstration-augmented RL
(RLPD, IBRL, Rainbow-DemoRL); chaos and sensitivity in trajectory optimisation and shooting
methods (to be added: multiple shooting, Lyapunov-exponent estimates in control). Full notes in
`docs/research/literature-review.md`.

## 3. Setting

- **Game and physics.** PolyTrack 0.6.3; Bullet (`btRaycastVehicle`) compiled to WebAssembly;
  1 ms fixed tick; five binary keys. The game's `Math` is replaced by a WASM module for
  cross-platform determinism.
- **Headless simulator.** The game's own worker code runs in a Node `vm` context with a one-line
  patch exposing per-tick stepping. Savestate = copy of WASM linear memory (29.3 MB) plus a small
  JS record. Fidelity: 50/50 top Summer 5 laps finish at their exact leaderboard frame, both by
  direct stepping and through the game's own verification path; state streams are identical
  across independent instances; snapshot/restore is byte-exact. Throughput 90k ticks/s per thread
  (752k on 16 threads). Restore 1.4 ms.
- **Data.** Top-50 verified Summer 5 laps (49.815–50.508 s), exported read-only from the game's
  page; 2.49M ticks × 69 physics fields per lap after replay.
- **Verification protocol.** Every reported time passes full replay from frame 0 and the game's
  own `Verify` on the serialised recording. In-browser replay is pending **[open]**.
- **Ethics.** Local research only; no leaderboard submissions (the bridge blocks them); game files
  are never redistributed; nicknames are anonymised; developer permission is to be sought before submission.

## 4. Elite human driving, mechanic by mechanic

- Top laps spend 7.3 s airborne (15%) across 5 jumps, steer in 58 ms taps (34 turn episodes,
  continuity 0.91) and slide at small slip angles (p90 2.9°); "drift" is tyre sliding, not
  large-angle drifting.
- **Air control (causal, savestate intervention):** in the air only the down key changes attitude
  (nose-up); up, left and right do not. Humans' up+down is down for pitch with throttle pre-held
  (97.4% of up+down time is airborne). The WR's down timing is within ~7 ms of the best tested.
- Line choice (observational): after controlling for entry speed and pace elsewhere, lateral position
  predicts time over the next 100 m in 37 regions (|ρ| up to 0.89; permutation null ≈ 0). The
  WR sits on the slower side in 2 of the 8 strongest. Sum of best checkpoint splits: 49.546 s (−0.269 s).
- Figure: `docs/research/figures/phase1-lines-timeloss.png`.

## 5. Open-loop search and the chaos horizon

- Bruteforce (TMInterface-style edits to key toggles; rest of the lap replayed open-loop),
  2 window strategies × 5 seeds × 3×10⁸ ticks: median gains 34 ms (uniform windows, bootstrap 95%
  18–43) and 36 ms (end-weighted, 25–42); best 49.772 s; 33–36 ms per thread-hour; ≥ 90% of gain
  within the first half of the budget.
- **Chaos horizon:** with windows placed uniformly over the lap, 51 of 53 accepted improvements
  start after 38 s. Splicing other humans' sections into the WR finishes in 0/49 cases for each of
  sections 1–7.
- Mechanism (diagnostic): a 20 ms steering edit at 15 s keeps the car within 0.1 m of the
  WR for 7 s, then the replayed inputs crash it at the next large jump. Divergence is slow-burn.
- Figure: `docs/research/figures/phase2-bruteforce-trajectories.png`.

## 6. Can repair extend the horizon?

- Pilot V1 (pre-declared rule; 1,350 edits; paired R3 subset of 250): finish rates for section 1–7
  edits: open-loop 0.8%, position-aligned replay 0.9%, local repair right after the edit 3.5%,
  **rolling repair 36%** (median +302 ms). A no-edit control confirms rolling repair is neutral
  (45/45 at 0 ms).
- Decomposition (sections 1–7): the median edit costs 1.5 ms; the median **repair costs 294 ms** (quartiles
  107 / 294 / 816 ms), versus 12 ms in sections 8–9. Pre-horizon search therefore cannot profit unless repair
  becomes more than an order of magnitude cheaper.
- V1b (richer-state search repair: speed and heading terms, 1 s segments, 32 candidates; same 193 edits): finish
  rate 63%, median repair cost 159 ms (quartiles 69 / 159 / 399), and the **first verified pre-horizon improvement**
  (49.810 s from a 17 ms timing shift at 25.6 s). Repair cost grows with how far an edit pushes the car off the
  WR line (median 70 ms below 5 cm, 430 ms beyond 1 m).
- V1c (retrieval repair: track the nearest of the 50 human laps): the most robust (75% finish) but the most
  costly (median 352 ms; +146.5 ms paired vs V1b). Other human lines are not cheaper to rejoin than the WR's.
- Repair ladder, sections 1–7, same 193 edits:

  | Repair | Finish | Median repair cost (IQR) |
  | --- | --- | --- |
  | Open-loop replay | 0.8% | n/a |
  | Position-aligned replay | 0.9% | n/a |
  | Rolling search repair (V1) | 36% | 294 ms (107–816) |
  | + speed/heading scoring, finer segments (V1b) | 63% | 159 ms (69–399) |
  | Retrieval of nearest human lap (V1c) | 75% | 352 ms (223–546) |

- V1d (dose-response) plus a pre-declared replication on fresh edits (51 edits pooled): median repair cost falls from
  254 ms at 32 candidates per segment to 26 ms at 512 (paired n = 27, Wilcoxon p = 9.5×10⁻⁶). Repair cost is
  compute-limited, not a physical floor, though heavy-tailed (at 512: quartiles 1.5 / 56.5 / 223 ms). Six repaired
  pre-horizon edits beat the WR in the first sample (edits at 8.2–36.4 s; best 49.805 s from section 4), none in the
  replication. A cheap screen (the edit's own lag 300 ms after the edit ≤ 2 ms) separates promising edits: median
  final +3.5 ms with 7/20 faster than the WR, against +173 ms and 0/20.
- V2 (headroom): importing a human's section from the WR's state and repairing downstream finishes in 18/21 cases
  (open-loop splicing: 0/49 per early section). One import, run #3's section-7 line (117 ms split advantage), yields a
  verified **49.789 s (−26 ms)**. Transfer cost (finish delta + donor advantage) has median 176 ms, so only large human gains
  survive the move onto and off another line.

## 7. Discussion (to be written)

Why the chaos horizon matters for TAS practice, RL fine-tuning from demonstrations, and
savestate-based exploration methods; what a cheap repair would enable (archive search over the
whole lap).

## 8. Limitations

One track (Summer 5) so far; the Summer 1 replication is pending. Search budgets are modest. The
observational line-choice results need counterfactual confirmation. In-browser verification is
pending. The edit-count sampler in Phase 2 deviated slightly from its declaration (logged).

## Figures and tables to produce

1. Pipeline diagram: game → headless simulator → savestates → search/repair → verification.
2. Mechanics profile and line/time-loss map (exists).
3. Bruteforce trajectories plus histogram of accepted-improvement locations over the lap (chaos horizon).
4. Repair finish rate by section and method; repair-cost distribution (V1, V1b, learned).
5. Ghost-duel figure: WR vs best transcript time gap (exists as an artifact and video).
