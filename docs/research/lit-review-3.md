# Literature review 3 (2026-11-11): closing the gap to PolyTAS: search, trajectory optimisation, RL and TAS practice

Four parallel surveys (MCTS and tree search; sampling-based trajectory optimisation and minimum-time racing; RL with
search and demonstrations; TAS practitioner tools). Citations were checked by the survey agents against arXiv, proceedings or
publisher pages; items they could not confirm are marked. Re-verify any citation before it enters the paper.

## Motivating measurement (scratch diagnostic, not a declared test)

PolyTAS slower vs fastest lap on the same track (same racing line):

| Track | Gap | Frames differing | First input diff | Line separation (median / max) | Gain reached by 50% of lap |
| --- | --- | --- | --- | --- | --- |
| Summer 5 | 186 ms | 22% | 4.0 s | 0.30 / 4.1 m | 109 ms |
| winter-3 | 159 ms | 29% | 3.4 s | 0.30 / 2.2 m | 74 ms |
| winter-5 | 158 ms | 33% | 1.0 s | 0.64 / 4.3 m | 57 ms |
| desert-1 | 130 ms | 47% | 4.0 s | 0.72 / 2.9 m | 69 ms |
| summer-7 | 100 ms | 27% | 9.7 s | 0.20 / 4.3 m | 31 ms |

The gain accumulates roughly linearly from 20–40% of the lap onward (about 1–4 ms per second of lap). Most of it lies
before the measured chaos horizon (5–12 s remaining), where open-loop bruteforce gains nothing and M1 found 0 ms on
winter-3, winter-5 and summer-7 (A2). PolyTAS commit 3248130 (2026-10-26) describes its method only as "staged
re-planner + climber polish"; its engine replays from a fresh car (no savestates in the public tools).

## Convergent findings

1. **Closed loop inside the rollout.** All four surveys say the same thing:
   - Optimise feedforward plus a stabilising tracker or policy, not open-loop inputs. Sources: DIRTREL; ILC racing (Kapania & Gerdes 2015); Feedback-MPPI (arXiv 2506.14855); residual RL (arXiv 1812.06298, 1812.03201); Song et al. Sci. Robotics 2023 (arXiv 2310.10943).
   - Our A1 S1 result showed that index-aligned replay does *not* rescue edits, so a real feedback tracker is needed.
2. **Short-horizon intermediate objectives instead of finish time.**
   - TMInterface bruteforce triggers (distance/speed ratio), Speed Ladder (moving scoring window), Finetuner bounds, Incremental (tick-by-tick with constraint-triggered lookahead). Sai-Moen's guide advises against bruteforcing whole runs.
   - Academic counterparts: SHAC/AHAC truncation plus a terminal value (arXiv 2204.07137, 2405.17784); LMPC sampled safe set with time-to-go as terminal cost (arXiv 1610.06534, 1901.08184).
3. **Never commit greedily; keep a population of states.**
   - Dominance pruning inside progress buckets: SMB1OptBot; JaffarPlus.
   - Width/novelty: IW, Rollout IW (IJCAI 2015; arXiv 1801.03354).
   - Persistent futures: playfun (SIGBOVIK 2013).
   - Sequential halving: Gumbel MuZero (ICLR 2022).
4. **Correlated, low-dimensional parameterisation.**
   - Spline knots: Predictive Sampling (arXiv 2212.00541).
   - Coloured noise: iCEM (arXiv 2008.06389).
   - Arc-length rather than time indexing: Foehn et al. 2021 (arXiv 2108.04537).
   - Duty-cycle relaxation with sum-up rounding for binary keys: Sager 2012.
5. **Backward curriculum from savestates on a demonstration.** Salimans & Chen 2018 (arXiv 1812.03381), Backplay (arXiv
   1807.06919), Go-Explore robustification (arXiv 2004.12919), PSDP (NIPS 2003), DeepMimic reference-state init
   (arXiv 1804.02717). No racing or TAS application found.
6. **Priors and budget.** Grill 2020 (arXiv 2007.12509), Danihelka 2022, Jones 2021 (arXiv 2104.03113): prior value fades
   at high search budget, consistent with P4b and with the C-sweep question.
7. **Chaos and optimisation.** Metz 2021 (arXiv 2111.05803), PIPPS, Suh 2022 (arXiv 2202.00817), Wang 2023 fractal
   landscapes (arXiv 2310.15418): use zeroth-order estimates, short windows and closed loops.

## Gaps (none found in the surveys; re-check before claiming)

- No racing RL (GT Sophy, Fuchs 2021, Swift, Linesight) is measured against TAS precision on the same simulator.
- No controlled, compute-matched academic comparison of TAS practitioner heuristics exists: intermediate state targets, moving
  scoring windows, dominance pruning, simplification.
- No backward curriculum on a race lap with finish time as the objective, aiming to beat a near-optimal demonstration.
- No gate spacing or curriculum step set from a measured chaos horizon.
- No test of whether a closed-loop continuation extends edit survival (the horizon) in a chaotic contact simulator.
- **Known-gap recovery** as a benchmark protocol: start from a slower lap where a faster lap on the same line is known,
  and report the fraction of the gap recovered at equal ticks.
