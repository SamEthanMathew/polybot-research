# Ideas backlog

Ideas that are not yet justified by results. Each line names the result that
would justify building it. Move an idea into the roadmap only when that result
exists.

| Idea | Source | Build when |
| --- | --- | --- |
| ARGO group RL with gate-synchronised advantages | `argo-sft-rl.md` | A BC/ExIt proposer measurably improves archive search efficiency |
| Archive-anchored off-policy guidance (LUFFY/BREAD style) | `argo-sft-rl.md` §2.4 | Same as above; test as an ablation against plain ExIt |
| Descriptor-conditioned policy with hindsight relabelling (ARGO-M) | `mechanics-space-search.md` §7 | Archive search works and the policy's target-hitting error is small relative to section time differences |
| SPSA physics-space steering | `mechanics-space-search.md` §4.1 | A per-section smoothness test shows local linear models predict gate state well |
| Mechanics graph with shortest-path planning | `mechanics-space-search.md` §6 | Measured stitching error is small compared to the gains being sought |
| 17-track benchmark release | `argo-sft-rl.md` §3 | Written permission from the developer |
| Closed-loop PolyBot driver trained on archive data | `trace-architecture.md` §2.7 | After the paper's main results, for real-game demonstration |
| LLM-assisted anomaly triage (Intelligent Go-Explore style) | `literature-review.md` | Mechanic discovery produces more anomalies than can be reviewed manually |
| Jump 2 (s ≈ 1,300 m) down-timing search | Phase 1 air sweep (chaotic response) | Phase 2 bruteforce operators exist; try as first air-phase target |
| Left line at 2,460–2,700 m applied to the WR | Phase 1 deviations | Phase 2 section-7 bruteforce; seed with the left-line runs as alternative elites |
| Explore run #4's start route as a separate archive branch | Phase 1 off-route detection | Phase 3 archive (route as a descriptor) |
| Advantage-weighted SFT: keep only human differences from sections where the donor beat the WR | SFT prior result (log 2026-11-05) | P4b shows proposals matter online, and a pre-declared offline test is written first; it must not be a silent retry of S1 |
| Horizon-gated closed-loop beam search (gates inside the horizon, dominance-pruned savestate beam, tracker expansions, safe-set value, ExIt/backward-curriculum policy) | lit review 3, `direction-2026-11-16.md` | User picks direction A; S0 tracker gate passes |
| Known-gap recovery benchmark (start from slower PolyTAS laps; percentage of the known gap recovered at equal ticks) | gap diagnostic 2026-11-16 | Any new search arm is evaluated |
| Controlled study of TAS practitioner heuristics (gate objectives, Speed Ladder, dominance pruning, simplification) | lit review 3 (TAS practice) | Direction A (as S1) or D chosen |
| Backward-curriculum residual RL from savestates, measured against TAS precision | lit review 3 (RL + demos) | Direction C chosen, or S3 of A |
| Isolate the distance and heading penalties using the original alignment | [December directions §2](paper-directions-2026-12-17.md) | The [five-track intervention](../paper/acg2027/extension/development-review.md) cleared the [prospective gate](../../results/research/acg-extension/gate.json) on 17 December. The eleven-track comparison has separate, shorter budgets. |
| Event-conditioned edit survival | [December directions §3](paper-directions-2026-12-17.md) | Use mechanics events only if they improve held-out prediction over time remaining. |
| Rerank edits by downstream results | [December directions §4](paper-directions-2026-12-17.md) | Train only after matched continuations establish recoverable regret and useful state information. |
