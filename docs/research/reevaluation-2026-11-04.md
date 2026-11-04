# Re-evaluation of the research direction (2026-11-04)

Written after Phase 3 pilots V1–V2, the V1d replication and the first A1 vs A0 study seed (A0 still
running at the time of writing). The question: is "edit + repair the downstream lap, then amortise
repair with a learned controller" the right thing to keep building?

## What is solid and should be kept

| Asset | Status |
| --- | --- |
| Headless, bit-exact simulator with savestates and game-native verification | Done; high leverage for any direction |
| Exact human demonstrations (top 50) with per-tick mechanics | Done |
| Chaos horizon: open-loop search only improves the last ~10 s (51/53; splices 0/49) | Robust finding |
| Repair is compute-limited (pooled 254 → 26 ms paired, p ≈ 10⁻⁵) and can carry pre-horizon gains | Supported, sample-dependent |
| Process: pre-declared gates, verification, logged corrections | Working |

Together these already make an honest empirical paper (simulator, mechanics, chaos horizon, repair cost).

## What the evidence says about the current method

1. **A1 loses to bruteforce at matched compute (one seed so far).** A1 reached −30 ms in 3×10⁹ ticks.
   A0 passed −35 ms in 1×10⁸ ticks and −45 ms by 1.2×10⁹. A1's distinctive value (5 pre-horizon
   improvements) is real but small per improvement (a few ms each).
2. **The repair framing has a built-in cost.** Repair forces the car back to the *old* reference line,
   so every early improvement pays a "return to the WR" toll (median ~56 ms at 512 candidates)
   before any downstream gain is possible. TAS practice does not do this. Runners re-optimise forward
   section by section and never return to the old run.
3. **Micro-edits are a small-headroom search space.** Accepted edits are 5–40 ms key-timing changes
   that each gain 1–10 ms. Larger headroom is structural: human line choices (sum of best splits
   −0.269 s; one imported section-7 line −26 ms), route alternatives (run #4), landing technique. Edit
   operators on the WR transcript are unlikely to find these.
4. **A learned repair controller would make A1 cheaper, not better targeted.** Even a perfect, free repair
   still searches micro-edits around one human line. It also needs millisecond-precise control and
   DAgger rounds costing ~10⁹–10¹⁰ ticks each. It is a sound engineering investment, but it may not
   change the paper's main result.

## The simpler alternative we have not tested

Rolling repair is already a receding-horizon search (1 s segments, many candidates, 3 s lookahead),
but with a *tracking* objective: being ahead of the reference earns nothing. Used **forward from the
start of the lap with a time-optimising objective** (being ahead counts; line deviation and speed still
penalised for safety), it becomes MPC-style TAS: it improves the whole lap in one pass, has no
repair toll, and has no chaos horizon by construction, because everything downstream is re-optimised.
An early version failed (1.5 s lookahead, weak deviation penalty, ahead rewarded), which is why the
tracking objective was adopted. The current scoring (3 s lookahead covering the longest flight,
100 ms/m, speed and heading terms, up to 512 candidates) has not been tried with time-optimisation.
One pass costs ~1×10⁸ ticks per thread, so a test is cheap.

## Recommendation

1. **Pause the learned-repair build (A3).** Keep the code; do not generate data or train yet.
2. **Run one decisive experiment: forward receding-horizon search (call it M1)** from the WR at frame 0,
   time-optimising objective, 128 and 512 candidates, 3 seeds each, then compare verified lap time per tick
   with A0 (and with A1 on the same seed). Declare the rule before running: M1 becomes the backbone if it
   beats A0's gain per tick at matched budget; otherwise return to A1 + learned repair.
3. **If M1 works, the learning question changes shape and becomes closer to the original goal:**
   - an **imitation-initialised proposal policy** (human laps + search results) replaces random candidates
     in M1, which is exactly the SFT → search → distill (expert-iteration) loop, measured by candidates
     needed per ms gained;
   - an **archive over lines/routes** (human line families, run #4's route, the section-7 left line) gives M1
     diverse starting points: the stepping-stone question, now with a search that can exploit them.
4. **Paper:** the empirical core stands either way. The method contribution depends on M1 (or A1 + learned
   repair) beating compute-matched bruteforce over 5 seeds. Without that, the paper is an analysis paper
   (benchmark + chaos horizon + repair), which is still publishable at a workshop or datasets track.

## Risks noted

- The comparisons so far are single-seed (A1 vs A0); the full study must use 5 seeds.
- Many exploratory pilots (V1b, V1c, V1d) mean a garden of forking paths; the confirmatory study must be
  fully pre-declared, and pilots reported as exploratory.
- Still one track; Summer 1 replication is pending.
- Developer permission is still needed before submission.
