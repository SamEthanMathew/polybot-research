# Draft: The Chaos Horizon in Time-Optimal Game Control

Working draft, updated 2026-11-09 (re-aimed: see `outline.md` and log 2026-11-09). Every number here is traceable to `docs/research/log.md`.
Statements marked **[open]** are not yet supported and must not survive into a submission
unless later evidence supports them. Venue target and framing are revisited after pilot V1b
and the learned-repair experiment.

## Abstract (provisional)

Speedrun and time-trial problems look ideal for search: physics is deterministic, savestates
are cheap, and the objective (lap time) is exact and verifiable. We study a commercial
racing game, PolyTrack, whose physics we run headless from the game's own code. The top 50
leaderboard laps reproduce to the millisecond, giving exact demonstrations. Tool-assisted-speedrun-style
bruteforce beats the human world record by a median 41 ms at 3×10⁹ simulator ticks, but it gains no time in the first 34 s of
a 50 s lap: earlier edits desynchronise the replayed remainder, a limit we call the *chaos horizon*.
Forward receding-horizon search re-optimises everything downstream and removes the limit: it beats compute-matched
bruteforce on 10/10 seed pairs (median 39 ms faster, bootstrap 95% CI [35, 49], Wilcoxon p = 0.002; best lap of that study 49.723 s against the 49.815 s human
record, by full headless replay and the game's own verifier). About 60% of that advantage comes from sections where bruteforce gains nothing. The two are complementary: a short bruteforce polish of forward search's final laps gains a median 16 ms more, for a best lap of 49.691 s. These times beat the in-game record but are not the fastest known: a public TAS board (PolyTAS) lists 49.577 s, and lap time is not our contribution.
A candidate ranker distilled from search logs ranks well offline, but as an edit prior: the car's state adds nothing, even
at high capacity. Online at equal ticks it does not help: it is slower than plain forward search on 5/5 seeds (median 9 ms, 95% CI [1, 15]). A prior trained only on human laps fails to rank search candidates.
A line archive of human and search-found lines, sampled into forward search, does not beat plain forward search over 10 seed pairs (faster on 6/10, median 2.5 ms, 95% CI [−17, 11], Wilcoxon p = 1.0); an initial 4/5 result on five seeds did not replicate on five fresh ones (2/5, median −17 ms). Search-found elites add nothing over human ones, and initially slower stepping stones reach 10 ms of the final lap on 1/10 seeds. **[open: Summer 1 replication.]**

## 1. Introduction

- Deterministic simulators with savestates make exhaustive-looking search tempting; TAS
  communities (e.g. TMInterface bruteforce for Trackmania) rely on it, and RL systems such as
  Linesight reach world-record level on Trackmania.
- Gap: no measurement of *where along a trajectory* open-loop search can still improve it, of
  what it costs to go further, or of how much exact demonstrations help a planner.
- Contributions (supported so far):
  1. A headless, bit-exact reproduction of a commercial game's physics with savestates, with a
     fidelity oracle from 50 human leaderboard laps (Section 3).
  2. A per-tick mechanics analysis of elite human driving, including a causal test of air
     control by savestate intervention (Section 4).
  3. A measured chaos horizon: bruteforce gains are confined to the end of the lap (Section 5).
  4. A repair study: repair rescues pre-horizon edits, its cost is compute-limited, and repair-based search still loses to
     bruteforce at matched compute (Section 6).
  5. Forward receding-horizon search beats matched bruteforce and gains where bruteforce cannot (Section 7).
  6. Measured limits of learned proposals on this task: search-distilled proposals are edit priors, and human-only
     priors fail to rank candidates (Section 8). Online, the distilled prior does not help at any tested search budget (c = 16, 32, 128).
  7. A declared test of a line archive and of slower stepping stones at n = 10: no gain over forward search, and no stepping-stone contribution (Section 9).

## 2. Related work

Keys refer to `references.md`, which records how each was checked.

- **Receding-horizon control and racing:** Liniger14, Brown16; sampling planners Williams17, Pinneri20.
- **Learned proposals for planners (closest prior work):** Sacks23 and Brud25 learn sampling distributions from a planner's own output. Our distilled ranker is
  an instance of that idea, not a new method. We add a controlled test of what such a model learns, with state-free and hand-tuned controls and exact verification.
- **Search distillation:** Anthony17, Silver17, Hubert21, Wang25, Liu26, Mhammedi26.
- **Archives and quality-diversity:** Mouret15, Ecoffet21, Lu25.
- **Demonstrations:** Salimans18, Wagenmaker25, Bhatt26, Jain25; in racing Weaver24; demonstrations plus emulator search Murphy13. We did not find a study of whether
  demonstrations help a sample-based planner.
- **Racing RL:** Wurman22, Linesight, DeltaZero. **TAS practice:** SaiMoen. **Speedrunning benchmarks:** SBench26.
- **Chaos and shooting methods:** Blonigan, Schoukens19 (from sensitivity analysis and system identification). A direct reference for control is still needed **[open]**.
- **Baseline care:** Limozin26, where two baseline bugs reversed a published comparison.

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
  own `Verify` on the serialised recording. We do not claim in-browser verification: the PolyModLoader build we can drive
  is not tick-exact with official 0.6.3 (even the human WR fails on it), and an official route is pending the developer's reply **[open]**.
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

## 7. Forward search removes the horizon

- **M1:** full-lap passes in 1 s segments; 128 sampled edits per segment, each scored by a 3 s lookahead that follows the current best lap, with a time score and
  line, speed and heading penalties; commit the winner and move on. Everything downstream is re-optimised.
- **Repair-first search loses:** A1 (bruteforce plus repair) reached −30 ms against A0's −49 ms on one seed, so we dropped it (negative result).
- **Confirmatory study** (declared in advance; seeds 2–6; 3×10⁹ ticks; 16 threads): M1 is faster in 5/5 pairs. Median laps 49.732 s vs 49.774 s, paired median 44 ms, bootstrap
  95% CI [26, 54], exact Wilcoxon p = 0.0625, the floor at n = 5. A0 never reaches 49.765 s within budget; M1 does on every seed (1.08–1.97×10⁹ ticks). A0 is ahead early.
- **Ten seeds** (declared; new A0 runs on seeds 8–12, paired with the P4b M1 control runs): M1 is faster in 10/10 pairs, median laps 49.735 s vs 49.774 s, paired median 39 ms, 95% CI [35, 49], exact Wilcoxon p = 0.002. A0 reaches 49.790 s first (median 1.5×10⁸ vs 4.0×10⁸ ticks) but never 49.765 s; M1 reaches it on all 10 seeds (median 1.13×10⁹ ticks). The M1 side of seeds 8–12 was known before the A0 runs.
- **Where the gain lands** (exploratory): A0's split times through the first six sections (0–34.2 s) equal the WR's on every seed. Its inputs first differ at 31.4–39.7 s, so the earliest changes gain nothing there. M1 gains a net 7–32 ms there (median 27), about 60% of its advantage.
- **Not all gains stack:** M1's section 4 gains are largely repaid in sections 5–6 (r = −0.94, n = 7). M1 also gains little in the last two sections (3 ms against A0's 21.5 ms).
- M1 is still improving at the budget's end (last improvements at 1.98–2.98×10⁹ ticks); A0 is nearly flat after 0.5×10⁹.
- **End-of-lap polish (E1, declared; seeds 2–6):** 0.3×10⁹ ticks of unchanged bruteforce from each M1 final lap gain 7–39 ms (median 16), more than M1 gained in its own last 0.3×10⁹ ticks on 5/5 seeds (median difference 10 ms, 95% CI [7, 39], p = 0.0625, the n = 5 floor). Gains are exactly 0 ms in sections 1–6 and a median 17 ms in sections 8–9, as the chaos horizon predicts. Polished laps have a median of 49.718 s and a best of 49.691 s (seed 5, 124 ms under the WR, 3.3×10⁹ ticks). The control is M1's last ticks, not further M1 ticks, so this shows a positive marginal gain, not an optimal split of the budget.
- **Small-edit bruteforce baseline (E2, declared; seeds 2–6):** P4a found Phase 2's operators too coarse for forward search, so we gave bruteforce the small operators too. M1 still wins on 5/5 seeds, median 49 ms, 95% CI [30, 59], p = 0.0625, the n = 5 floor. Small edits did not help bruteforce: 5/5 seeds slower than A0, median 4 ms. No small-edit run reaches 49.765 s within budget. The operators were set by hand, so this is one reasonable retune, not an optimal one.
- **Allocating M1 by measured sensitivity does not help (declared; n = 10):** spending M1's candidates per second in proportion to a cheap open-loop sensitivity profile of the base lap (profile ticks charged, 2.9% of the budget) made M1 slower: faster in 2/10 pairs, median paired difference −8.5 ms, 95% CI [−17, 0], exact Wilcoxon p = 0.039 against it. On winter-3 it found no gain on any seed (0/5). An offline check on M1's candidate logs had passed narrowly. The profile favours the late seconds, where bruteforce works, while most of M1's advantage comes from early sections; we did not test this explanation.
- Figures: `m1-vs-a0-gain-vs-ticks.png`, `m1-vs-a0-section-gains.png`.

## 8. What a proposal model learns

- **Distillation (offline):** a ranker trained on 6,027 segments × 129 scored candidates from one M1 run puts the best candidate in its top 16 of 128 in 47% of held-out segments
  (chance 12.5%), a median gain of 18.8 ms [17.0, 20.5].
- **It is an edit prior.** Removing the state does not hurt (51.5%, 21.1 ms). Larger models do not change this: in 30 fits up to 1024×4, state lost on median gain in 15/15
  pairs, and state-free gain stayed at 21.7–21.8 ms. Winners are shorter, smaller, single edits. A declared repeat on search seeds held out of training (5 folds, 90 fits, seeds 8–12) agrees: state loses on median
  gain in 15/15 fold-size pairs, and beats state-free on hit rate in at most 3/5 folds. Frozen seed-7 rankers score about as well on the unseen seeds (hit 44.5–48.4%, state-free 48.9–54.1%). Limit: these features, offline.
- **Human-only prior (offline, declared rules):** trained on 86,252 human differences from the WR against random edits, with no search data. It separates human from random edits
  (86% accuracy), but it fails the bar on search candidates (hit 14.5%; bar 18.75%; gain 2.5 ms), and pretraining adds nothing to distillation. State does help this
  prior (5/5), by small margins. Looking human is not what search rewards here. Untested explanation: most differences come from slower drivers.
- **Online (P4b, declared rules, seeds 8–12, 3×10⁹ ticks each):** the offline gain does not transfer. Median final laps: M1 49.736 s, M1+π 49.745 s, M1+π-statefree 49.733 s, M1-small 49.734 s. The primary rule fails: M1+π is faster than M1 on 0/5 seeds
  (median −9 ms, 95% CI [−15, −1], Wilcoxon p = 0.0625, the n = 5 floor), and reaches 49.765 s at 0.68× M1's rate. All four secondary rules fail: statefree vs M1 2/5, −1 ms; hand-set small edits vs M1 3/5, +6 ms; π vs statefree 1/5, −3 ms; π vs small 1/5, −8 ms.
  Proposer inference is negligible, about 30 ms per segment. Why the offline gain fails to transfer is untested. No harm rule was declared, so the 0/5 is a direction, not a test of harm.
- **Budget sweep (declared, log 2026-11-12 "C-sweep result"):** the literature predicts priors matter most when search is small. With the same ranker and mixture at c = 16 and c = 32 candidates per segment (seeds 8–12, 3×10⁹ ticks), M1+π is faster than M1 on 2/5 seeds at each (median −5 ms, CI [−26, 25]; median −10 ms, CI [−31, 8]). Both declared rules fail, and the median difference does not move toward the prior as c shrinks (−5, −10, −9 ms at c = 16, 32, 128). Plain M1's median lap is 49.757 s at c = 16 and 49.735–49.736 s at c = 32 and 128, so at equal ticks a small candidate set hurts M1 itself, and the prior does not recover the loss.

## 9. Archives and stepping stones

Design in `docs/research/component-b.md`; declared before any study run (log 2026-11-07). The archive keeps one line per family in 18 cells (10 human, the rest filled by search) and
about a third of passes are *switch passes*, which trace an elite's line into a section and run forward search from there. Arms, seeds 8–12, 3×10⁹ ticks each: `m1-b` (full archive), `m1-b-human` (human elites only),
`m1` (P4b's runs as control). A one-seed pilot (seed 13) set nothing and is not pooled. A declared extension (log 2026-11-08) added seeds 2–6 for both archive arms, with M1's
Phase 3 study runs on those seeds as control, and a pooled n = 10 rule (≥ 8/10 faster, median > 0, Wilcoxon p < 0.05). Five of the ten pairs were known when it was declared.

**Pooled n = 10 result (the headline for this section): the archive does not beat M1.** `m1-b` is faster than `m1` on 6/10 seeds, median 2.5 ms, bootstrap 95% CI [−17, 11], exact Wilcoxon
p = 1.0; the declared rule fails. On the five fresh seeds alone `m1-b` is faster on 2/5, median −17 ms, so the n = 5 result below did not replicate. Pooled median laps are 49.735 s for both `m1` and `m1-b`
(49.7345 s for `m1-b-human`). Search-found elites still add nothing (`m1-b` vs `m1-b-human` 3/10, median −4.5 ms). Slower-stone lineage gains reach 10 ms on 1/10 `m1-b` seeds (rule needs 6/10).
Median ticks to 49.740 s: 1.02× (`m1-b`) and 1.06× (`m1-b-human`) M1's, 3/10 censored in each arm. One `m1-b-human` lap (seed 4, 49.717 s) took 35 ms from a slower human stone, the only large case.

The first five seeds (8–12), as originally declared:

- **n = 5 primary (declared rule passed, small effect; not replicated):** median final laps `m1` 49.736 s, `m1-b` 49.723 s, `m1-b-human` 49.732 s. `m1-b` is faster than `m1` on 4/5 seeds, median 4 ms, bootstrap 95% CI [−2, 19],
  Wilcoxon p = 0.1875. The CI includes 0 and the gain is below M1's seed-to-seed SD (8.2 ms), so this is weak evidence, and on one track. Median ticks to 49.740 s are the same as M1's (0.99×).
- **Search-found elites do not add:** `m1-b` vs `m1-b-human` 2/5, median −3 ms. If the archive helps, the help comes from switching to human lines.
- **Stepping stones are not shown to matter:** gains from initially slower stones in the final lineage are 1–6 ms per seed, against 71–94 ms from ordinary passes; 0/5 seeds reach the declared 10 ms.
- **Behaviour:** 90% of switch passes finish, 9 of 287 beat the incumbent, they take 17–25% of ticks, and all 18 cells stay occupied.

Reading: on Summer 5 a diversity-preserving line archive adds nothing measurable to forward search at 10 seeds and 3×10⁹ ticks, and the stepping-stone story is not supported. The archive is not shown to be worse either (CI [−17, 11] ms), and M1 itself beats bruteforce, so archive search still beats bruteforce, but only through M1.

## 10. Discussion (to be written)

Why the chaos horizon matters for TAS practice, RL fine-tuning from demonstrations, and savestate-based exploration; why the search budget should be
spent on forward re-optimisation rather than cheaper repair; what it means that a planner's own logs teach more than expert demonstrations.

## 11. Limitations

The search comparisons are on one track (Summer 5). On four further tracks from PolyTAS base laps (A2, log 2026-11-10), M1 beat bruteforce on only one (desert-1, 5/5 seeds, median 33 ms); on winter-5 and summer-7 neither method improved the base lap on any seed and on winter-3 the gain was at most 8 ms, so the M1-over-bruteforce result is not shown to generalise. The measured horizon did transfer in location: 5.4–8.0 s of remaining lap time on all four tracks (Summer 5: 7.0–9.3 s on three profiles; 7.0–11.8 s, median 9.4 s, on 18 further laps of 49.76–50.51 s, with no declared trend in lap time: ρ = 0.27, p = 0.14, log 2026-11-11), but its value for predicting where bruteforce gains could be tested on only one of them. Budgets are modest and M1 has not saturated. The learned proposers were trained on data from at most five search seeds of one track, and the state-conditioning results are offline. The section analysis was exploratory. Five seeds cap exact Wilcoxon at p = 0.0625; only the M1-vs-A0 headline and the Component B archive test have 10 seeds. The observational line-choice results need counterfactual confirmation. The Component B control reuses M1 runs from earlier commits (P4b, Phase 3 study) rather than rerunning them alongside the archive arms.
Times are verified by headless replay and game Verify, not in-browser. The bruteforce baseline was retuned once, by hand, with small edits (Section 7); that is one reasonable retune, not an optimal bruteforce.
The edit-count sampler in Phase 2 deviated slightly from its declaration (logged).

## Figures and tables to produce

1. Pipeline diagram: game → headless simulator → savestates → search/repair → verification.
2. Mechanics profile and line/time-loss map (exists).
3. Bruteforce trajectories plus histogram of accepted-improvement locations over the lap (chaos horizon).
4. Repair finish rate by section and method; repair-cost distribution (V1, V1b, learned).
5. Ghost-duel figure: WR vs best transcript time gap (exists as an artifact and video).
6. M1 vs A0: gain vs ticks, and section gains (exist). 7. Edit-prior figure: winner rate by edit size and op. 8. Time-to-target curves. 9. Archive and lineage figure: per-seed laps by arm and slower-stone vs ordinary gain (data in `component_b_score.json`).
