# Paper outline (working draft)

Working title: *The Chaos Horizon: Measuring Where Open-Loop Search Fails in an Exact Game Simulator*
(re-aimed 2026-11-09; the earlier title "Stepping Stones and Human Priors" no longer fits the results).

## Working claim (2026-11-09)

In an exact, chaotic contact simulator, open-loop bruteforce over input transcripts can only improve the part of a
trajectory after a *chaos horizon*: earlier edits are amplified until they break the replayed remainder. The paper
(1) measures that horizon directly, by perturbation, along the lap and on several tracks; (2) tests whether it predicts
where bruteforce fails and where forward receding-horizon search (M1) wins at equal simulator ticks; (3) tests whether
search compute can be allocated by it; and (4) reports, as declared negatives, that learned proposals, demonstration
priors, line archives and stepping stones do not improve on plain forward search, and a budget sweep finds no support
for the literature's explanation (priors help only at small budgets) at c = 16, 32 or 128.

Not a contribution: beating the human record. A public TAS board (PolyTAS, `references.md`) has faster verified laps
on all 17 tracks. Never claim fastest or state of the art.

## Abstract (to be written last)

## 1. Introduction
- Time-trial racing as a clean testbed: deterministic physics, exact verifiable
  objective, top leaderboard laps reproduced at millisecond resolution.
- Question (CLAUDE.md §1): does a measured sensitivity horizon predict where open-loop
  bruteforce fails and forward search succeeds, can compute be allocated by it, and why
  do learned proposals not help at high budget?
- Contributions (only those supported by evidence by submission time).

## 2. Related work
Go-Explore and descendants; quality-diversity (MAP-Elites, CVT, CMA-ME);
Expert Iteration / AlphaZero; TAS bruteforce (TMInterface); racing RL
(Linesight, GT Sophy, BeTAIL, DeltaZero); learning from demonstrations
(RLPD, IBRL, PostBC). Sources in `docs/research/literature-review.md`.

## 3. Setting
- Headless simulator, savestates, fidelity oracle (all human runs reproduced).
- Data: top-k human recordings; decoding; per-tick state.
- Compute metric and verification protocol.

## 4. Methods
- Baseline: bruteforce from the WR, with and without human-run splicing.
- Time-indexed QD archive (TRACE core).
- Proposers: BC on human laps; ExIt-updated on archive elites.

## 5. Experiments
- Search efficiency curves (improvement vs simulator ticks), ≥ 5 seeds, CIs.
- Stepping-stone attribution.
- Ablations: descriptors, selection terms, operators, proposer.
- Generalisation: four further tracks from PolyTAS base laps (A2; Summer 1 export superseded, user decision 2026-11-09). M1 > bruteforce held on 1/4 (desert-1); horizon location held on 4/4.

## 6. Mechanics findings
H1 (up+down in the air), landing attitude, other measured mechanics and anomalies.

## 7. Limitations, ethics
Proprietary game; no submissions; data handling; permission from developer.

## Remaining work

See [`requirements.md`](requirements.md) for everything the paper still needs.

## Claims-evidence table

Update whenever a result changes support for a claim.

| Claim | Evidence so far | Status |
| --- | --- | --- |
| The headless simulator reproduces recorded runs exactly | 50/50 Summer 5 top-50 leaderboard laps exact to the ms (direct and via the game's Verify); byte-identical across 4 instances; savestates byte-exact (log 2026-11-03). 37/37 PolyTAS recordings on 17/17 tracks finish at their claimed frame and pass Verify (log 2026-11-09 "All 17 tracks captured"). PolyModLoader build not tick-exact (log 2026-11-05) | **supported** (Summer 5 leaderboard laps; all 17 tracks via PolyTAS). Draft §3.2 |
| Human section strategies can be recombined once repair exists | V2: 18/21 donor imports finish (vs 0/49 open-loop); run #3's section 7 → verified 49.789 s (−26 ms); median transfer cost 176 ms | supported, one positive case |
| Repair-based search (A1) beats bruteforce at matched compute | Seed 1, 3×10⁹ ticks: A1 −30 ms (5 pre-horizon improvements) vs A0 −49 ms (0 pre-horizon) | **not supported** (one seed) |
| Forward receding-horizon search (M1) beats bruteforce at matched compute | 6 seeds (1 exploratory + 5 confirmatory) @ 3×10⁹ ticks, all same direction: seed 1 M1 49.755 s vs A0 49.766 s (+11 ms); seeds 2–6 M1 faster in 5/5 pairs, median diff (A0−M1) 44 ms, bootstrap 95% CI [26, 54] ms, exact Wilcoxon p = 0.0625 (n = 5 ceiling). **n = 10** (seeds 2–6 and 8–12, declared, log 2026-11-07 "Seeds-to-10 result"): M1 faster in 10/10 pairs, median 39 ms, CI [35, 49], p = 0.002; A0 never reaches 49.765 s (10/10 censored), M1 median 1.13×10⁹ ticks. E2, same seeds and budget, bruteforce with small edits: M1 faster in 5/5 pairs, median 49 ms, CI [30, 59], p = 0.0625 (one hand-set retune, log 2026-11-06) | **supported** (headline standard: headless replay + game Verify, see log 2026-11-05) |
| Forward search escapes the chaos horizon | Lap audit, seeds 2–6: A0 gains 0 ms in sections 1–6 on every seed, M1 a net 7–32 ms (median 27), about 60% of its advantage; 13/13 laps re-verified. Section 4 gains are largely repaid in 5–6 (r = −0.94) (log 2026-11-05) | supported (exploratory analysis) |
| Archive search beats bruteforce per simulator tick | Tested against the stricter comparator M1, which already beats bruteforce. **Pooled n = 10 (log 2026-11-08, "Component B extension result"):** line archive `m1-b` vs `m1`, seeds 2–6 and 8–12, 3×10⁹ ticks: faster on 6/10 pairs, median 2.5 ms, bootstrap 95% CI [−17, 11], Wilcoxon p = 1.0; declared rule FAILS. Fresh seeds 2–6 alone: 2/5, median −17 ms (n = 5 pass on seeds 8–12, 4/5, median 4 ms, log 2026-11-07, did not replicate). Ticks to 49.740 s 1.02× M1. Search-found elites add nothing (`m1-b` vs `m1-b-human` 3/10, median −4.5 ms). Headless replay + game Verify | **not supported** over M1 at n = 10 (archive search beats bruteforce only through M1) |
| Demonstration-trained proposer improves archive search | Two separate proposers, both negative. **Human-trained:** SFT prior fails the declared offline bar (hit 14.5% vs 18.75%; gain 2.5 ms vs 20–22 ms distilled) and adds nothing to distillation (log 2026-11-05), so no online arm. **Distilled from search logs (not human demonstrations):** offline P4a passes (top-16 hit 47% vs 12.5% chance, gain 18.8 ms [17.0, 20.5]; state-free does as well, at any capacity up to 1024×4, and on search seeds held out of training: state loses on gain in 15/15 fold-size pairs, log 2026-11-06), but online P4b **fails** (log 2026-11-06): M1+π vs M1 0/5 seeds faster, median −9 ms, CI [−15, −1], Wilcoxon p = 0.0625 (n = 5 floor); ticks to 49.765 s ratio 0.68×, 49.740 s not reached in the median (4/5 censored). All four secondary rules fail too: statefree 2/5, −1 ms; hand-set small edits 3/5, +6 ms; state vs statefree 1/5, −3 ms; π vs small 1/5, −8 ms. Equal budget 3×10⁹ ticks, seeds 8–12, headless replay + game Verify | **not supported**: fails offline (human-trained) and online (distilled) |
| Slower stepping stones contribute to the best laps | Component B, pooled n = 10 (logs 2026-11-07, 2026-11-08): slower-stone gain in the final lineage per `m1-b` seed 3, 0, 0, 12, 0, 6, 1, 4, 4, 6 ms; 1/10 reach 10 ms (rule needs 6/10, and the primary to pass); ordinary passes give 46–94 ms. One `m1-b-human` lap (seed 4) took 35 ms from a human stone, not gated | **not supported** on Summer 5 |
| Up+down in the air is a useful mechanic (H1) | Causal (savestates): only down acts in the air (nose-up); up/left/right do not change attitude; 97.4% of human up+down time is airborne; WR down timing within ≤ 7 ms of best tested | refined: down = air pitch control |
| Drivers' line choices matter beyond pace | 37 regions with partial ρ up to 0.89 after controlling for entry speed and pace (permutation null ~0); 9 runs gained 0.06–0.15 s with a left line at 2,460–2,700 m | association; needs counterfactual |
| Best found lap time (context only; never claimed as a record) | Headless + game Verify: 49.691 s (−124 ms) from M1 plus polish (seed 5, 3.3×10⁹ ticks); 49.721 s from M1 alone; 49.772 s from bruteforce alone; 49.812 s from splicing. The public PolyTAS board already has 49.577 s (2026-10-26), so this is **not a contribution** (log 2026-11-09) | supported headless, demoted to context; in-browser check pending |
| Forward search and open-loop polish are complementary | E1, seeds 2–6: polish gains more than M1's last 0.3×10⁹ ticks on 5/5 (median difference 10 ms, CI [7, 39], p = 0.0625); gains 0 ms in sections 1–6, median 17 ms in sections 8–9 (log 2026-11-06) | supported as a positive marginal gain (modest declared bar); best budget split not measured |
| Repair extends search beyond the chaos horizon | Pilot V1: zero-learning rolling repair finishes 36% of section 1–7 edits (open-loop < 1%) but at median +302 ms; before the horizon repair itself costs a median 294 ms while edits cost 1.5 ms (12 ms repair cost in sections 8–9) | **not supported (cheap repair)**; rescue supported |
| Repair cost is compute-limited, and strong repair yields pre-horizon gains | Pooled V1d + replication: paired 254 → 26 ms (p = 9.5×10⁻⁶); typical cost at 512 is 56.5 ms (heavy tail); 6 pre-horizon WR improvements in sample 1, 0 in sample 2; lag screen (≤ 2 ms) → median +3.5 ms, 7/20 faster | supported (compute-limited); pre-horizon gains sample-dependent |
| Repair cost is the bottleneck for pre-horizon search | V1 decomposition, sections 1–7 (repair 294 ms vs edit 1.5 ms median) | supported (one track, zero-learning repair) |
| Open-loop search is limited to a chaos horizon | 51/53 bruteforce improvements start after 38 s despite uniform windows; splices of sections 1–7 never finish. A1 profile (log 2026-11-09 "A1 result", survival statistic post hoc): 0 of ~16,800 effective open-loop edits in sections 1–5 finish; 49% / 65% in sections 8 / 9; all 167 A0 accepted edits (10 seeds) in sections 6–8. E1 polish gains exactly 0 ms in sections 1–6 on 5/5 seeds (log 2026-11-06) | supported on Summer 5 (descriptive). Draft §4.2, §5.2 |
| A directly measured sensitivity horizon predicts where open-loop bruteforce gains | A1 (log 2026-11-09 "A1 result"): declared statistic (L_open) **fails**, AUC 0.665 [0.642, 0.684] vs 0.75; aligned replay rescues nothing (S1 fails). Descriptive, exploratory: effective open-loop edits that still finish are 0/~16,800 in sections 1–5, 0.2% in 6, 3.6% in 7, 49% in 8, 65% in 9; λ ≈ 0.8–1.0 s⁻¹ along the lap. Survival statistic re-declared (A1b) and tested on 4 fresh tracks (log 2026-11-10 "A2 and A1b result"): A1b-1 **fails**, 1/4 (desert-1 AUC 0.790 [0.782, 0.792]; the other three tracks have 0 A0 gains, AUC undefined) | **not supported** (predictive claim dropped; horizon reported descriptively) |
| M1 beats bruteforce on other tracks | Fidelity: 37/37 PolyTAS recordings exact on all 17 tracks. A2 (log 2026-11-10), PolyTAS base laps, 5 seeds, budget scaled to lap length: M1 ≥ 4/5 on **1/4** tracks (desert-1 5/5, median 33 ms, CI [21, 69]; winter-3 2/5, median 0; winter-5 and summer-7 neither arm gains on any seed). Declared primary **fails** | **not supported** (headline limited to Summer 5; floor effect on 3 tracks) |
| The horizon sits at a similar remaining lap time across tracks | A1b-2 (log 2026-11-10): survival horizon within 4.66–13.97 s remaining on **4/4** tracks (winter-3 7.98, winter-5 6.21, desert-1 6.24, summer-7 5.43 s); Summer 5 profiles 9.32 / 7.69 / 6.98 s. Laps 18–50 s | **supported** (declared, 4/4) |
| The horizon moves with lap quality (earlier on slower laps; constant divergence budget) | Lap-quality test (log 2026-11-11 "Lap-quality horizon result"): 18 Summer 5 laps (leaderboard positions 2–50, PolyTAS pos 2; 49.76–50.51 s): ρ(lap time, R) = 0.27, p = 0.136 (bar ρ ≥ 0.5, p < 0.05); H2 not tested. R median 9.42 s (6.96–11.83 s); λ nearly constant (0.87–1.01 s⁻¹). Pooled n = 21: ρ = 0.43 | **not supported** (H1 fails; no mechanism claimed). Within-track support for a roughly constant remaining-time horizon |
| Search compute can be allocated by measured sensitivity | Offline gate passes narrowly (log 2026-11-09): σ recovers 51.3% of an in-sample oracle reallocation gain (bar 50%) in lookahead-score units. Online `m1-σ` (log 2026-11-11 "m1-σ result"; n = 10, profile ticks charged, 2.9% of B): m1-σ faster in **2/10** pairs, median −8.5 ms (slower), CI [−17, 0]; winter-3 0/5. Declared primary and secondary **fail** | **not supported** (offline gate passed; online allocation hurts) |
| Learned priors help only at small search budgets | C-sweep (log 2026-11-12 "C-sweep result"), seeds 8–12, 3×10⁹ ticks: M1+π vs M1 at c = 16: 2/5 faster, median −5 ms, CI [−26, 25]; c = 32: 2/5, median −10 ms, CI [−31, 8]; c = 128 (P4b): 0/5, −9 ms. Declared primary and secondary **fail**; no trend toward small c. M1's own median lap: 49.757 / 49.735 / 49.736 s at c = 16 / 32 / 128 | **not supported** (the prior does not help at any tested budget) |
| The gap to PolyTAS's faster laps lies mostly before the horizon (motivation for draft §X) | Scratch diagnostic, not declared (direction-2026-11-16 §2): PolyTAS slow vs fast on 5 tracks, gaps 100–186 ms, same line (median separation 0.20–0.72 m), 22–47% of input frames differ, 31–109 ms of the gap already made by mid-lap | exploratory; motivation only, not a claim |
| A closed-loop feedback tracker extends the horizon usefully (S0) | S0 declared test (log 2026-11-16 "S0 result"): early-perturbation finish share tracker/open 1.39 (Summer 5 record lap) and 1.51 (winter-3 slow PolyTAS lap), bar 2; median rescue cost +60 / +437 ms, bar 20 ms; improvements 22 vs 2 and 0 vs 0. FAIL on both laps | **not supported** (declared negative; tracker dropped). Draft §X.2 |
| Forward search with pulse-pattern proposals (G1) recovers more of a known gap than M1 at equal ticks (S1) | S1 declared test (log 2026-11-19 "S1 result"), 5 tracks × seeds 2–6, PolyTAS slower base laps, budgets 1.1–3.0×10⁹ ticks: G1 faster in **17/25** pairs, median +8 ms, CI [0, 14], exact Wilcoxon p = 7.6×10⁻⁵. Per track 5/5, 4/5, 3/5, 5/5, 0/5 (summer-5, winter-3, winter-5, desert-1, summer-7). Gap recovered, pooled median G1 0.18 vs M1 0.00 (summer-5 0.22/0.15, winter-3 0.24/0, desert-1 0.48/0.28, winter-5 0.006/0, summer-7 0/0). 50/50 final laps independently re-replayed + Verify. Exploratory: both arms gain before the horizon (G1 827 vs M1 493 ms summed). Declared ablation (log 2026-11-21 "S1 ablation result"): g1-pulse beats the same loop with M1's random edits in **17/25** pairs, median +5 ms, CI [0, 18], p = 1.4×10⁻⁴, PASS; 25/25 g1-random laps re-replayed + Verify. Exploratory: g1-random reproduces M1 (byte-identical lap on 16/25 pairs, 5 vs 4 on the rest) | **supported** (declared, headless replay + game Verify), and attributed to the pulse proposals by the declared ablation; partial (18% of gap) and 2/5 tracks barely or not moved. Draft §X.3 |
| A sampled safe-set terminal value makes G1 faster at equal ticks (S2) | S2 declared test (log 2026-11-23 "S2 result"), same benchmark and rule as S1, g1-pulse-ss vs g1-pulse: faster in **18/25** pairs, median +11 ms, CI [3, 37], exact Wilcoxon p = 0.030. Per track 1/5, 5/5, 4/5, 3/5, 5/5 (summer-5, winter-3, winter-5, desert-1, summer-7). Gap recovered, pooled median (exploratory) 0.28 vs 0.18. 25/25 final laps re-replayed + Verify. Lookup misses 42–64%; finished share of passes falls on 4/5 tracks | **supported as declared, uneven** (no improvement shown on summer-5: median −10 ms, CI [−29, 11]; desert-1 has two 60 ms losses). Draft §X.4 |
| Forward search can improve the best known TAS lap | D (log 2026-11-09 "D result"): M1 + polish from PolyTAS 49.577 s, seeds 2–6, 3.3×10⁹ ticks: 0/5 seeds faster, every final lap 49.577 s (replay + Verify). Horizon of that lap 6.98 s remaining (reported) | **not supported** (demonstration, negative) |
