# Phase 3 full study design (draft, 2026-11-04)

Prerequisites: the V1d replication passes (log). Built on what the pilots measured:

| Pilot finding | Design consequence |
| --- | --- |
| Open-loop search only improves the last ~10 s (Phase 2, 51/53) | Pre-horizon search must repair downstream |
| Repair cost is compute-limited: median 353.5 → 92.5 → 3.5 ms at 32 → 128 → 512 candidates (V1d) | Repair works but is expensive (~1.2×10⁸ ticks per repair at 512) |
| Edits themselves are cheap (median own cost 1.5 ms before the horizon); repair dominates (V1) | Screen edits cheaply, repair only promising ones |
| Human section imports finish with repair (18/21), one is net faster (−26 ms, V2); transfer cost ~100–180 ms | Human sections are useful seeds only when their advantage is large |
| Improvements found so far come from different places (bruteforce: 38–48 s; V1d: sections 2–7; V2: section 7) | They might stack; the study must test composition |

## Compute

At 512 candidates a single repair costs about as much as half a Phase 2 seed. The study therefore uses
**B = 3×10⁹ ticks per seed** (≈ 1.2 h on 16 threads), 10× Phase 2, with **5 seeds per arm**, and
re-runs bruteforce at the same B for a compute-matched baseline. Budget for 4 arms: ≈ 24 h.

## Arms (ablation ladder)

| Arm | Description |
| --- | --- |
| A0 bruteforce | Phase 2 operators, open-loop remainder, budget B |
| A1 screened repair search | Sample an edit anywhere; **screen** by short-horizon gain (lag behind the current best at its position, 300 ms after the edit window, must be < 0); repair the survivors with an **escalating** budget (32 → 128 → 512 candidates, stopping when the repaired lap cannot beat the current best); accept verified faster finishes and continue from the new best |
| A2 A1 + human seeds | A1 plus V2-style imports of human sections with large split advantage, as alternative starting points |
| A3 A1 + learned repair | A1 with the learned closed-loop controller (`learned-repair.md`) as the repair proposal, falling back to search |

## Metrics

- Best verified lap per seed at B; median and bootstrap 95% CI per arm; improvement vs ticks curves.
- Location of accepted improvements along the lap (share before 38 s).
- Repair statistics: screened share, escalation level reached, ticks per accepted improvement.
- Stepping stones (for A2): share of the final best lap's gain traceable to imported human sections.

## Gates

- A1 beats A0 (median, non-overlapping CIs) at B **and** finds verified improvements before 38 s.
- A2 vs A1 and A3 vs A1 are the paper's diversity and learning questions; a null result is reported as such.

## Open design decisions (settle before running)

1. **Decided (pilot data, before the study):** screen = edit lag ≤ 2 ms, measured 300 ms after the edit window. In V1d@512,
   edits with lag < 3 ms (13/22) had a median final delta of 0 ms and contained all 6 faster finishes; the rest had a median of
   +124 ms and none faster. In V1b, Spearman(edit lag, final delta) = 0.34 (p = 1.2×10⁻⁴). A strict lag < 0 screen kept
   too few edits and worse ones (median +99 to +218 ms). Small samples: recheck on the V1d replication.
2. Escalation stop rule: abort a repair once its partial lap is behind the current best by more than its
   remaining-improvement potential (estimate from the V1d cost distribution).
3. Whether A1 keeps one current best (hill-climbing) or a small population. Start with one; the archive question belongs to A2.
