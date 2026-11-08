# Component B: line archive and stepping stones (design, 2026-11-05)

Status: **code written (`search_m1.mjs --archive`, `archive.mjs`, `tools/export_families.py`, `tools/score_component_b.py`), pilot done (log 2026-11-07), study declared.** `tools/polysim/`
must not change while a queue runs (each job starts a fresh `node`). The declaration in force is the one in `log.md` (2026-11-07); §7 keeps its text. Extends `method-plan.md` §3.

## 1. What it must answer

Part (a) of the north-star question and the stepping-stone question: does keeping diverse lines improve search over M1, and do initially slower lines
contribute to the best lap? M1 keeps only its best lap, so it cannot answer either.

## 2. What the data already says

From the lap audit (log 2026-11-05, exploratory):

| Observation | Design consequence |
| --- | --- |
| Best section gains across laps sum to 183 ms, far more than any single lap | Section-level recombination has headroom |
| M1's section 4 gain trades against sections 5–6 (r = −0.94, n = 7): seed 2 gains 80 ms, then loses 84 ms | Section time alone rewards bad exits. Elites are scored on section *k* plus *k* + 1. With sections 4–6 taken as one block the independent bound is about 125 ms, not 183 ms; neither is a prediction |
| M1 gains a median 3 ms in sections 8–9, A0 21.5 ms | Separate cheap test: end-of-lap polish (requirements E1) |
| M1 laps stay close to the WR (median section mean offset at most 0.39 m; largest excursion 3.79 m) | M1 alone explores little across lines, so B tests something M1 does not do |
| About 130 full-lap-equivalent passes per 3×10⁹ ticks at c = 128 | Exploration is sparse. Switch passes must be cheap and few |
| V2: 18/21 human imports finish; transfer costs a median 176 ms | Most switches will lose, so at most a third of passes may switch |

## 3. Archive

- **Cells:** (section *k*, line family *f*), using the Phase 1 families (`phase1/section_lines.csv`): 18 cells over 9 sections, fixed before running.
- **Elite:** one per cell: the lap with the lowest time through sections *k* and *k* + 1 (*k* alone for section 9). A lap may be an elite however slow it
  is overall. This is what makes the archive diversity-preserving.
- **Seeding:** the human lap with the best elite score per cell, the same rule insertion uses. All 18 cells are occupied.
- **Insertion:** every finished lap is labelled per section by nearest Phase 1 k-means centroid of its offset profile (bins of 5 m, offset from the human median,
  against the WR line), then offered to its cells. This replaces the earlier "nearest family mean offset": in section 8 the two family means are 0.22 m apart and that
  rule agrees with the k-means on only 60% of humans. The centroid rule reproduces it on 50/50 humans, and the JS labels match Python on 450/450 section labels.
  Tracing a lap or a new elite's reference costs one lap of ticks, counted in the budget, and so does tracing the 50 human laps at the start.
- **Provenance:** each elite stores lap id, parent lap, source (human or search), overall lap time and insertion tick.

## 4. Search

Each worker's next pass is one of:

- **Ordinary pass (probability 2/3):** plain M1 on the incumbent, unchanged.
- **Switch pass (probability 1/3):** pick a section uniformly among those with an alternative, then a cell uniformly among those the incumbent does not use.
  Replay the incumbent to the start of that section (existing pass-start mechanism, ticks counted), track the elite through the section with `refSelector`
  (as in V2), then the incumbent. M1's segment search applies throughout, same c = 128. A switch pass may finish up to 3 s behind the incumbent (V2's limit), against
  300 ms for an ordinary pass, so that a slow lap can still become an elite.

A lap becomes the incumbent only on an exact, faster finish. All 128 candidates in a segment share a reference, so lag scores stay comparable within a
segment, and comparison across references uses exact lap times only. Starting at the section keeps the mean switch pass near half a lap's cost.

## 5. Arms

All at c = 128, B = 3×10⁹, 16 threads, seeds 8–12.

| Arm | Definition | Runs |
| --- | --- | --- |
| `m1` | Control: P4b's `m1` runs, paired by seed. No rerun | 0 |
| `m1-b` | Full archive | 5 |
| `m1-b-human` | Ablation: human elites only, no insertion | 5 |
| `m1-ab` | **Dropped:** no P4b proposer arm passed (log 2026-11-06) | 0 |

10 runs, about 12 h. **Pilot (exploratory):** `m1-b`, seed 13, one run. Checks that the code works and verifies, measures the switch-pass finish
rate, and is never pooled with the study. Tuning uses seed 13 only.

## 6. Stepping-stone attribution

Logged for every accepted lap, then computed by walking the final lap's lineage back to the WR:

- **Off-WR share:** share of the 9 sections whose family differs from the WR's.
- **Slower-stone contribution:** for each accepted *switch* pass in the lineage, the ms gained (incumbent before minus after) when its elite's lap was slower
  than the incumbent. Human and search-found stones are reported separately.

## 7. Declaration (in force, log 2026-11-07)

- **Primary:** `m1-b` vs `m1`: PASS if faster in ≥ 4/5 seed pairs AND median paired difference > 0.
- **Secondary:** `m1-b` vs `m1-b-human` (do search-found elites add?). Reported.
- **Efficiency:** median ticks to 49.740 s and 49.720 s, censored at B, ratio to `m1`.
- **Stepping stones contribute** only if the primary passes AND, in ≥ 3/5 `m1-b` seeds, the final lineage has a slower-stone gain totalling ≥ 10 ms. The threshold
  is set above M1's seed-to-seed SD (8.2 ms, seeds 2–6). Per-seed values are reported too.
- **Reported, not gated:** bootstrap CI (10,000 resamples, seed 0), exact Wilcoxon p, switch-pass finish rate, share of ticks in switch passes, cell occupancy.
- **Comparator.** Critique §7 decision point 3 names bruteforce, but M1 already beats it, so an archive on M1 would pass trivially. This uses the stricter
  comparator, M1 itself.
- **Kill rule:** if the primary fails, the archive adds nothing over M1 on this track. Log it as a negative result and do not build ARGO, under critique
  §7 decision point 3. If the primary passes without stepping stones, report the archive gain and say that slower stones were not shown to matter.

## 7a. Result (log 2026-11-07, "Component B result")

Primary PASSES as declared: `m1-b` faster than `m1` on 4/5 seeds, median 4 ms, bootstrap 95% CI [−2, 19], p = 0.1875; small and within M1's seed SD. Secondary:
`m1-b` vs `m1-b-human` 2/5, median −3 ms, so search-found elites add nothing. Stepping stones do **not** contribute: slower-stone gain 6, 1, 4, 4, 6 ms, 0/5 at 10 ms.
Ticks to 49.740 s 0.99× M1. Switch passes 90% finish, 9/287 faster, 17–25% of ticks, 18/18 cells. Switch passes took about the 20% of ticks §8 expected, and few beat the incumbent.

## 7b. Extension result, pooled n = 10 (log 2026-11-08, "Component B extension result")

Seeds 2–6 added under a separate declaration (commit 33a622a). Primary **FAILS**: `m1-b` faster than `m1` on 6/10 pairs, median 2.5 ms, CI [−17, 11], exact Wilcoxon p = 1.0
(rule ≥ 8/10 AND median > 0 AND p < 0.05). Fresh seeds 2–6 alone: 2/5, median −17 ms, so the §7a pass did not replicate. Search elites still add nothing (3/10 vs
`m1-b-human`, median −4.5 ms). Stepping stones: 1/10 seeds at 10 ms. By the kill rule above, the archive adds nothing measurable over M1 on this track; §7a stands as the
n = 5 result but is superseded as the headline.

## 8. Risks

| Risk | Handling |
| --- | --- |
| Too few passes for a third to be exploration | One third of passes at half cost puts about 20% of ticks at risk. Pilot (seed 13): 16.1% of ticks, 49/55 finished, 0/55 faster |
| Families from humans miss search's lines | Off-WR share and cell occupancy reveal it; family discovery from search laps goes to the backlog |
| Reusing `m1` as control adds correlation across comparisons | Disclosed. Seeds are paired by number only; search paths diverge at once |
| Section 4–6 coupling defeats recombination | Two-section elite score is the mitigation; the outcome is reported either way |
