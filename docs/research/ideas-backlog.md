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
