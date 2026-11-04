# Phase 2: bruteforce and splicing baselines (2026-11-04)

Baselines that TRACE must beat. The design and budgets were declared in the log
before any run. Raw results are under gitignored `runs/research/summer-5/phase2/`.

## Results

| Arm | Seeds | Gain vs WR (ms), per seed | Median (bootstrap 95%) | Best lap | Thread-hours | ms per thread-hour |
| --- | --- | --- | --- | --- | --- | --- |
| Splice (exhaustive, 441 splices) | – | 3 | – | 49.812 s | 0.05 | – |
| `bf-uniform` | 5 | 18, 43, 34, 22, 37 | **34 (18–43)** | **49.772 s** | 4.63 | 33 |
| `bf-late` | 5 | 37, 25, 29, 36, 42 | **36 (25–42)** | 49.773 s | 4.63 | 36 |

Every reported time was re-verified by a full replay from frame 0 and the game's
own `Verify` on the serialised recording (all 10 final transcripts pass). Budget:
3×10⁸ ticks per seed, about 7–9 min on 16 threads.

**Gate passed:** the best verified transcript is **49.772 s, 43 ms under the
world record** (49.815 s), found by `bf-uniform` seed 2. It has not yet been
checked in the browser (that happens in phase 6).

![Bruteforce trajectories](figures/phase2-bruteforce-trajectories.png)

## Findings

1. **Bruteforce only improves the last ~10 s of the lap.** Window starts were
   sampled uniformly across the whole lap in `bf-uniform`, yet 51 of its 53 accepted
   improvements started after 38 s (median 42.5 s), i.e. in sections 7–9. The
   two exceptions started at 21.5 s and 32.8 s. Changes earlier in the lap break the replayed
   remaining inputs (chaos), so they almost never finish faster. Phase 1 found the
   WR's largest deficits in sections 4 (0.091 s) and 7 (0.118 s); naive
   bruteforce cannot reach section 4.
2. **Window placement barely matters.** `bf-late`, with window density rising
   toward the finish, reaches the same median (36 vs 34 ms; intervals overlap) with
   a lower prune rate (77% vs 84%) and slightly more improvements per 10k
   candidates (3.3 vs 3.1). Its accepted windows also cluster after 41 s.
3. **Gains plateau.** More than 90% of each arm's gain arrives within the first half of the budget
   (uniform 93%, late 90%). Doubling the budget would add only a few ms.
4. **Seed variance is large.** Results range from 18 to 43 ms on identical budgets. Single-seed
   comparisons would be misleading, which confirms the ≥ 5-seed rule.
5. **Winning edits are small steering changes.** They are flips of 25–40 ms left or right segments and
   shifts of press edges by 5–15 ms, near 38–48 s into the lap.
6. **Splicing (recombining human sections) fails except at the very end.** Sections 1–7: 0 of 49
   splices finish; section 8: 21/49 finish and 2 are faster (best −3 ms, run #27's section
   8); section 9: 46/49 finish, none faster. The 0.269 s "sum of best splits" from phase 1 is
   not reachable by recombination plus open-loop replay.

## Interpretation for the paper

The baseline exposes a **chaos horizon**: any open-loop method that keeps
the remaining inputs fixed can only optimise the final seconds of a lap. Every
earlier improvement needs the downstream inputs re-optimised. This is the
concrete gap that a time-indexed archive with downstream repair (TRACE) is
designed to close. The phase 3 claim to test is that TRACE improves earlier
sections (4 and 7 especially) and beats 33–36 ms per thread-hour on the same
compute metric.

## Reproduce

```text
node tools/polysim/splice.mjs --export runs/leaderboard/summer-5-top50.json
node tools/polysim/bruteforce.mjs --export runs/leaderboard/summer-5-top50.json \
     --seed 1 --budget 3e8 --threads 16 --windows uniform --out runs/research/summer-5/phase2/bf-uniform-seed1.json
python tools/phase2_report.py
```

Parameters are recorded in each run's JSON (`params`). Thread-hours use the
measured 90k ticks/s per thread.

## Limitations

- The base is the WR only; other human runs as bases were not tried.
- The edit operators and their probabilities were fixed a priori, not tuned.
- The 200 ms checkpoint pruning slack can reject candidates that would recover later.
- No in-browser verification yet.
