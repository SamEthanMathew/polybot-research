# Component B: line archive and stepping stones (design, 2026-11-05)

Status: **design and draft declaration only. No code, no runs.** Runs start only after P4b reports, because `tools/polysim/` must not change while the
queue runs (each job starts a fresh `node`). Code goes in a separate worktree. The declaration below takes effect when it is copied into `log.md` and
committed, after P4b reports and the pilot is done. Extends `method-plan.md` §3.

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
- **Seeding:** the fastest human lap per cell.
- **Insertion:** every finished lap is labelled per section by nearest family mean offset, then offered to its cells. Tracing a new elite's reference
  costs one lap of ticks, counted in the budget.
- **Provenance:** each elite stores lap id, parent lap, source (human or search), overall lap time and insertion tick.

## 4. Search

Each worker's next pass is one of:

- **Ordinary pass (probability 2/3):** plain M1 on the incumbent, unchanged.
- **Switch pass (probability 1/3):** pick a section uniformly among those with an alternative, then a cell uniformly among those the incumbent does not use.
  Replay the incumbent to the start of that section (existing pass-start mechanism, ticks counted), track the elite through the section with `refSelector`
  (as in V2), then the incumbent. M1's segment search applies throughout, same c = 128.

A lap becomes the incumbent only on an exact, faster finish. All 128 candidates in a segment share a reference, so lag scores stay comparable within a
segment, and comparison across references uses exact lap times only. Starting at the section keeps the mean switch pass near half a lap's cost.

## 5. Arms

All at c = 128, B = 3×10⁹, 16 threads, seeds 8–12.

| Arm | Definition | Runs |
| --- | --- | --- |
| `m1` | Control: P4b's `m1` runs, paired by seed. No rerun | 0 |
| `m1-b` | Full archive | 5 |
| `m1-b-human` | Ablation: human elites only, no insertion | 5 |
| `m1-ab` | `m1-b` plus the P4b proposer arm with the largest median gain over `m1` among those passing. Dropped if none pass | 5 or 0 |

10–15 runs, about 12–18 h. **Pilot (exploratory):** `m1-b`, seed 13, one run. Checks that the code works and verifies, measures the switch-pass finish
rate, and is never pooled with the study. Tuning uses seed 13 only.

## 6. Stepping-stone attribution

Logged for every accepted lap, then computed by walking the final lap's lineage back to the WR:

- **Off-WR share:** share of the 9 sections whose family differs from the WR's.
- **Slower-stone contribution:** for each accepted *switch* pass in the lineage, the ms gained (incumbent before minus after) when its elite's lap was slower
  than the incumbent. Human and search-found stones are reported separately.

## 7. Draft declaration (not in force)

- **Primary:** `m1-b` vs `m1`: PASS if faster in ≥ 4/5 seed pairs AND median paired difference > 0.
- **Secondary:** `m1-b` vs `m1-b-human` (do search-found elites add?); `m1-ab` vs `m1-b`; `m1-ab` vs the proposer arm alone. All reported.
- **Efficiency:** median ticks to 49.740 s and 49.720 s, censored at B, ratio to `m1`.
- **Stepping stones contribute** only if the primary passes AND, in ≥ 3/5 `m1-b` seeds, the final lineage has a slower-stone gain totalling ≥ 10 ms. The threshold
  is set above M1's seed-to-seed SD (8.2 ms, seeds 2–6). Per-seed values are reported too.
- **Reported, not gated:** bootstrap CI (10,000 resamples, seed 0), exact Wilcoxon p, switch-pass finish rate, share of ticks in switch passes, cell occupancy.
- **Comparator.** Critique §7 decision point 3 names bruteforce, but M1 already beats it, so an archive on M1 would pass trivially. This uses the stricter
  comparator, M1 itself.
- **Kill rule:** if the primary fails, the archive adds nothing over M1 on this track. Log it as a negative result and do not build ARGO, under critique
  §7 decision point 3. If the primary passes without stepping stones, report the archive gain and say that slower stones were not shown to matter.

## 8. Risks

| Risk | Handling |
| --- | --- |
| Too few passes for a third to be exploration | One third of passes at half cost puts about 20% of ticks at risk. The pilot measures it |
| Families from humans miss search's lines | Off-WR share and cell occupancy reveal it; family discovery from search laps goes to the backlog |
| Reusing `m1` as control adds correlation across comparisons | Disclosed. Seeds are paired by number only; search paths diverge at once |
| Section 4–6 coupling defeats recombination | Two-section elite score is the mitigation; the outcome is reported either way |
