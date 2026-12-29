# Curated research results

See the [current ACG 2027 paper and evidence guide](../docs/research/acg-followup/README.md) and the [reduced follow-up results](research/acg-followup/). The [earlier conference draft](../docs/paper/acg2027/extension/README.md) used the [300-job comparison](research/acg2027/README.md) and [offline verification and intervention records](research/acg-audit/README.md). The historical snapshot follows.

A snapshot of the small, shareable outputs from `runs/research/` (which stays gitignored), taken 2026-12-03 on
branch `chaos-horizon`. The research log (`docs/research/log.md`) explains every directory: each declared test
names its output root, and the path under `results/research/` mirrors the path under `runs/research/`.

**17 December addendum.** The [evaluation](research/mech/eval/) contains the original scorer output and a compact audit of all 160 mechanism runs. The raw snapshot below still contains the 122 results available on 3 December. See the [report](../docs/research/mech-eval-report.md) for the distinction between frozen targets and records.

## What is here

| Folder | Contents |
| --- | --- |
| `research/phase0/` | Phase 0 gate report: headless simulator fidelity (50/50), determinism, savestates, throughput |
| `research/summer-5/phase1/` | Per-tick mechanics, splits, line regions, deviations; plots |
| `research/summer-5/phase2/` | Bruteforce and splicing baselines |
| `research/summer-5/phase3/` | Repair pilots (V1–V2), A1 vs A0 study, M1 forward search |
| `research/summer-5/phase4/` | Learned proposal (distilled ranker, SFT prior, capacity, seed-held-out) summaries |
| `research/summer-5/component-b/`, `seeds10/`, `e1/`, `e2/`, `a1/`, `m1sigma/`, `csweep/`, `lapquality/`, `tas-start/` | Declared studies from the chaos-horizon programme (see log) |
| `research/multitrack/` | A2 generalisation to four more tracks |
| `research/s0/`, `s1/`, `s2/` | Horizon-gated search stages: closed-loop tracker, pulse proposals, safe-set value |
| `research/mech/` | Mechanism round, partial raw snapshot plus complete [scores](research/mech/eval/score.json) and [replay checks](research/mech/eval/audit.csv) |
| `research/summer-5/inbrowser/m1-c128-seed3/` | Screenshots of our lap replayed in the browser game |
| `tas/` | PolyTAS base laps and fidelity checks on all 17 tracks (from github.com/nickita-khylkouski/polytrack-tas, MIT) |
| `../media/videos/` | In-game replay of our Summer 5 lap, and a ghost duel against the leaderboard lap |

## What is left out, and why

- Leaderboard exports (`runs/leaderboard/`): they contain player nicknames and user IDs (CLAUDE.md §6). No file
  here contains a top-50 nickname or user ID (checked by script before committing).
- Raw trajectories (`*.f32`, `*.npz`), savestates, job logs, and candidate logs for the learned rankers: large
  (about 3 GB) and reproducible from the code and seeds.
- Game bundles, WASM, tracks and assets: never redistributed (CLAUDE.md §6).
- Agent working files (orchestrator, watchdog, monitor instructions).

Every lap time here is a full headless replay from t = 0 plus the game's own Verify. No result was submitted to a leaderboard or claimed as a record. One Desert 1 run surpassed its frozen comparison time.
