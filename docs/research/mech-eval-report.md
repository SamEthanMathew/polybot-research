# What improved search on the five PolyTrack tracks?

**17 December 2026 · Evaluation of the 26 November declaration**

The change to the score replicated on fresh seeds. The test for a further benefit from keeping multiple laps failed. Pulse edits beat random edits with matched key-selection probabilities. The tests for an advantage over coloured noise or a single block failed. These comparisons apply to the five fixed starts below.

[Declaration in the research log](log.md) · [Scorer](../../tools/score_mech.py) · [All contrasts, intervals, seed times and gap fractions](../../results/research/mech/eval/score.json) · [Per-run replay and budget checks](../../results/research/mech/eval/audit.csv)

## Design and verification

The queue ended on 5 December at 07:32 UTC. The 3 December snapshot contained 122 jobs. The local queue contains all 150 benchmark jobs (six methods × five tracks × seeds 7–11) and ten fixed-seed repeats. No search was rerun for this evaluation.

- All 160 command lines matched the queue. All runs used 16 workers, beam width 1, 128 candidates, Node 24.11.1 and PolyTrack 0.6.3. The game and track SHA-256 hashes match the local cache. The recorded trees were clean. **123 jobs used the declared commit `8e17de7` and 37 used `81522d3`**. This is a provenance deviation. The diff under `tools/`, `src/` and `tests/` is empty.
- Fresh offline replays in one new process per track reproduced **160/160** reported finish frames from frame zero and passed the game's Verify. These are headless results. The browser bridge remains a separate unresolved check.
- Each method had the same tick budget on a given track, from 1.10 to 3.00 billion ticks. The maximum overshoot was 0.843% rounded up. Every run's last accepted improvement was recorded by the nominal budget. Total recorded work was 313.21 billion ticks and 201.8 summed wall hours on a shared machine. Lookup computation is outside the tick metric.
- Bases and reference targets come from [PolyTAS at 439b8e2](https://github.com/nickita-khylkouski/polytrack-tas/tree/439b8e2900706a1cf65c934ca7898828f819648d). Only the slower base supplies inputs to search. The target is a demonstrated time. Desert 1, pulse seed 8, reached **25.004 s** from 25.139 s against the frozen 25.009 s target. Recovery was 135/130 = 103.8%. Keep the fraction uncapped. This is a single run and implies no record claim.

## Paired differences by track

Positive values favour the first method. Each cell is the median of five paired differences in milliseconds. Pulse uses duty-cycle and phase edits. The three proposal controls keep the standard score. Both scoring controls keep pulse edits. “Single” searches the current reference only. “Multi” searches stored finished laps including that reference.

| Tested vs reference | Summer 5 | Winter 3 | Winter 5 | Desert 1 | Summer 7 |
|---|---:|---:|---:|---:|---:|
| Pulse vs coloured noise | +16 | +21 | 0 | +3 | 0 |
| Pulse vs matched key mix | +13 | +21 | 0 | +24 | 0 |
| Pulse vs solid block | −11 | +21 | 0 | +4 | 0 |
| Multi vs standard | +13 | +58 | +35 | −36 | +27 |
| Multi vs single | +3 | +4 | −15 | +33 | 0 |
| Single vs standard | +4 | +84 | +54 | −38 | +27 |

![Paired differences in time saved and search pass finish rates for each scoring method relative to the standard score](figures/mech-scoring.png)

The single-reference comparison was specified for reporting only. It wins 5/5 on each of Winter 3, Winter 5 and Summer 7, loses 5/5 on Desert 1 and wins 3/5 on Summer 5. This contrast motivates a new test. It cannot establish a rule for choosing scores on new tracks.

## Decisions under the original rules

A pass requires ≥15 wins, a positive median and a within-family Holm-adjusted signed-rank p < 0.05. The 95% intervals resample the 25 paired differences as in the deposited scorer. They describe this set of pairs. The track column separately flips the signs of five track means.

| Family and comparison | W / L / tie | Median ms [95% CI] | Raw p | Holm p | Track p | Decision |
|---|---:|---:|---:|---:|---:|---|
| F1 pulse vs coloured | 14 / 4 / 7 | +2 [0, 16] | .03036 | .06073 | .0625 | Fail |
| F1 pulse vs key mix | 17 / 0 / 8 | +7 [0, 18] | .0000153 | .0000458 | .0625 | Pass |
| F1 pulse vs solid | 12 / 5 / 8 | 0 [0, 5] | .20689 | .20689 | .375 | Fail |
| F2 multi vs standard | 19 / 5 / 1 | +27 [4, 39] | .00792 | .01584 | .1875 | Pass |
| F2 multi vs single | 12 / 8 / 5 | 0 [0, 4] | .36828 | .36828 | .500 | Fail |
| Single vs standard | 18 / 7 / 0 | +13 [2, 39] | .09032 | — | .500 | Report only |

**Robustness.** The key-mix result survives removing each track in turn (largest raw p = .00049). Removing Winter 3 brings multi vs standard to .1134. The smallest attainable two-sided track sign-flip p with five nonzero track means is 2/32 = .0625. More seeds on these tracks cannot fix that limitation. The full leave-one-out results are in the score file.

**Tied ranks.** The original scorer drops zero differences then calls SciPy's Wilcoxon test in exact mode. Equal absolute differences can make that p-value inexact, as the [SciPy notes](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.wilcoxon.html) explain. A supplementary check assigned twice the average rank to each nonzero magnitude and counted the possible signed sums with their multiplicities under all sign flips. The two-sided tails use absolute sums at least as large as observed. In table order the resulting Holm p-values were .05521, .0000458, .19411, .01539 and .35341. The last row had raw p = .09026. **No decision changed.** The original outputs above remain primary.

## Why the interpretation matters

1. **Input structure.** Matching the probability of selecting each key and suppressing held-throttle removal did not close the gap. Realised edit sizes still differ (offline calibration means of 88 changed frames for key mix and 73 for pulse). Coloured noise and solid blocks were much closer at 74 and 72.8 frames. None of the failed comparisons establishes equivalence or a unique benefit from periodic switching.
2. **Terminal scoring.** The declaration attributes the observed F2 pattern to relaxed penalties near the reference. This is a plausible explanation. [The standard score](../../tools/polysim/search_g1.mjs) aligns within ±4 s and penalises distance and heading. [Both alternative scores](../../tools/polysim/safeset.mjs) can match anywhere in the stored lap within 2 m and 30°, drop those penalties on a hit, use the matched row's speed and remaining time, and fall back on a miss. Even single vs standard changes the matching rule. A penalty-only intervention remains necessary for causality. The failed multi vs single superiority test cannot establish equivalence.
3. **Repeatability.** Rerunning pulse seeds 2–6 gave identical final times on 2/5 Summer 5 and 3/5 Winter 3 pairs. Estimated within-seed SD, calculated as SD of rerun differences divided by √2, was 5.54 and 3.26 ms respectively. This measures search variability under worker scheduling. Exact replay of fixed recordings is a separate property.

## Pass and lookup diagnostics

Each entry is a median of five per-run percentages. Each method counts a pass as finished if its sweep produces a complete lap. The counters include incomplete passes at shutdown. The code increments the lookup denominator on every score call, including terminal and invalid candidates. For that reason the last two rows report fallback calls divided by score calls.

| Metric | Summer 5 | Winter 3 | Winter 5 | Desert 1 | Summer 7 |
|---|---:|---:|---:|---:|---:|
| Finished, pulse | 83.6 | 69.7 | 79.7 | 87.5 | 72.3 |
| Finished, coloured | 85.2 | 79.8 | 78.9 | 87.5 | 75.2 |
| Finished, key mix | 71.2 | 69.7 | 79.7 | 85.9 | 58.6 |
| Finished, solid | 83.6 | 66.9 | 82.0 | 87.5 | 66.4 |
| Finished, multi | 52.9 | 69.2 | 23.4 | 17.8 | 47.1 |
| Finished, single | 38.7 | 67.2 | 11.7 | 18.5 | 32.5 |
| Fallback, multi | 42.1 | 45.8 | 60.3 | 61.3 | 49.3 |
| Fallback, single | 51.9 | 50.2 | 64.3 | 64.6 | 56.5 |

## Reproduction

The compact CSV gives every run's input to the comparisons and audit outcome. The scorer additionally needs the original JSONs in the full local queue and the original S1 controls. The December 3 raw snapshot alone is incomplete. From the repository root with Node 24.11.1 on PATH, run the following offline with the cached engine present.

```bash
.venv/bin/python tools/score_mech.py
for track in summer-5 winter-3 winter-5 desert-1 summer-7; do
  node tools/polysim/lap_audit.mjs --track "$track" --export "runs/tas/$track.json" \
    --out "/tmp/audit-$track.json" \
    $(find runs/research/mech/bench runs/research/mech/replicate -path "*/$track/*.json" | sort)
done
```

Match each audit row to its path by track and run name. Seeds 2–6 are repeats. Require `frames == reported_frames` and `game_verify == true`. The original S1 times are also in the score file's `replicate` block.
