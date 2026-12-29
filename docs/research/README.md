# Exploration research: toward optimal PolyTrack laps

**December 17 update** — [Paper directions and related work](paper-directions-2026-12-17.md) · [Completed mechanism study](mech-eval-report.md) · [Current claims](../paper/outline.md)

**The current ACG 2027 manuscript is [Can Nearby Racing States Share a Continuation?](acg-followup/README.md)** The [research record](acg-followup/work-log-28.md) tracks the new comparisons. The [earlier paper](../paper/acg2027/extension/README.md) used the [300-job comparison](../../results/research/acg2027/) and [offline checks](../../results/research/acg-audit/).

## Original programme

Started 2026-11-03. Target track: **Summer 5** (world record 49.815 s, top-50
spread 0.69 s, 1,644,842 leaderboard entries on export day).

The goal is a system that finds the fastest possible input sequence for a
track, using every mechanic the physics allows (air control, landings, overlapping
keys and any exploitable physics behaviour), by combining imitation of the best
human runs with exploration-heavy search and RL.

| Document | Contents |
| --- | --- |
| [summer-5-data-findings.md](summer-5-data-findings.md) | What the top-50 leaderboard recordings show, and what we learned about the game's simulator |
| [phase1-mechanics.md](phase1-mechanics.md) | Phase 1 results: every mechanic per tick, splits, time-loss map, line choice, air-control experiments |
| [phase2-bruteforce.md](phase2-bruteforce.md) | Phase 2 baselines: bruteforce (−43 ms best), splicing, the chaos horizon |
| [literature-review.md](literature-review.md) | Papers and systems surveyed, and what each contributes |
| [trace-architecture.md](trace-architecture.md) | The proposed architecture (TRACE) in detail |
| [argo-sft-rl.md](argo-sft-rl.md) | SFT + RL evidence and the ARGO training method proposed for publication |
| [mechanics-space-search.md](mechanics-space-search.md) | Each mechanic as a search dimension: randomised QD search, physics-space steering, mechanics graph, ARGO-M |
| [method-plan.md](method-plan.md) | The publishable method built on the M1 search backbone: proposal policy (SFT + distillation) and line archive |
| [reevaluation-2026-11-04.md](reevaluation-2026-11-04.md) | Why we moved from edit + repair to forward receding-horizon search |
| [phase3-study.md](phase3-study.md) | Full Phase 3 study design after the pilots (budgets, arms A0–A3, gates) |
| [learned-repair.md](learned-repair.md) | Design of the learned closed-loop repair controller |
| [critique.md](critique.md) | Adversarial review of ARGO and ARGO-M, a refocused study and kill criteria |
| [roadmap.md](roadmap.md) | Phased experiments, success gates, risks and open questions |
| [log.md](log.md) | Append-only research log |
| [ideas-backlog.md](ideas-backlog.md) | Deferred ideas and the results that would justify them |
| [../paper/outline.md](../paper/outline.md) | Paper skeleton and claims-evidence table |
| [../leaderboard-data.md](../leaderboard-data.md) | How to fetch and decode leaderboard recordings |

## Summary of the idea

PolyTrack is deterministic, the track and start are fixed, and the leaderboard
gives us exact input transcripts of the best human laps. That makes the problem
closer to a **tool-assisted speedrun** than to ordinary RL: the end product is
an input sequence, and the strongest tools are savestates plus search. Learning
earns its place by making the search smarter, not by replacing it.

TRACE (**T**ime-indexed **R**eturn-to-state **A**rchive with **C**hunked
**E**xpert proposals) has five parts:

1. **Headless simulator farm.** Run the game's own physics WebAssembly module
   outside the browser, with savestates taken by copying its 16 MB linear
   memory. Every human recording becomes an exact verification oracle.
2. **Demo-seeded, time-indexed archive.** A Go-Explore / MAP-Elites archive keyed
   by track progress and a small physical descriptor (lateral offset, speed,
   airborne/pitch). Each cell keeps the earliest arrival plus diverse
   alternatives, seeded from all 50 human runs.
3. **Chunked search operators.** TAS-style local search on an event (key
   toggle) representation: shift, insert and delete taps; splice human runs at
   matching states; optimise over short modification windows with a separate,
   later evaluation window.
4. **Learned guides.** A distributional time-to-go critic scores chunk
   endpoints (so short searches optimise the whole lap), an ensemble
   disagreement signal picks where to explore, and a generative action-chunk
   model trained on human and archive elites proposes candidates (expert
   iteration).
5. **Mechanic and anomaly discovery.** A separate novelty archive over physics
   events (energy gain, contact pattern, landing attitude, position
   discontinuities) to find air-control tricks and physics bugs, which are then
   fed back as search operators.

The existing PolyBot learner (GRTQC) remains useful as a closed-loop policy that
can be trained on archive data and validated in the real game through the
bridge. See the roadmap for how the pieces are introduced and tested.

## Ground rules

- Local research only. Nothing is ever submitted to the leaderboard; the bridge
  already blocks submissions and multiplayer.
- The game's bundles and WASM are downloaded for local use and never committed
  or redistributed (same policy as `pml-mod/`).
- Leaderboard exports contain player nicknames and stay under gitignored
  `runs/`.
- Every claimed lap time must reproduce in the real browser game, not only in
  the headless simulator.
