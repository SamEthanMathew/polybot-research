# What the paper still needs (2026-11-05)

Checked against `outline.md` and `draft.md`. North-star question (CLAUDE.md §1): how much do (a) diversity-preserving archives and (b)
demonstration-trained proposal models improve search efficiency over TAS bruteforce, and do slower stepping stones contribute?

## Evidence in hand

| Phase | Result |
| --- | --- |
| 0 | Exact headless simulator: 50/50 human laps at their exact finish tick, byte-exact savestates, 90k ticks/s per thread |
| 1 | Measured mechanics: only down acts in the air, key-overlap semantics, 37 line-choice regions |
| 2 | Bruteforce baseline; chaos horizon (bruteforce gains concentrate in the last ~10 s) |
| 3 | Repair cost is compute-limited; A1 repair search loses to bruteforce (negative); M1 beats bruteforce on 5/5 confirmatory seeds (median 44 ms, CI [26, 54]), plus 1 exploratory seed in the same direction |
| 4 | P4a offline ranker passes, but the gain is an edit prior: state adds nothing, even at 1024×4 capacity. Human-only SFT prior fails offline (hit 14.5%, gain 2.5 ms) |

Best lap: 49.723 s (WR 49.815 s), headless replay + game Verify.

## Gaps against the north-star question

These two matter most. Neither is closed by P4b alone.

1. **Part (b) asks about a *demonstration-trained* proposer, and the first test is negative.** A prior trained only on human laps failed its declared offline
   bar and added nothing to distillation (log 2026-11-05, "SFT prior result"), so no online SFT arm is built. ranker_v1 is distilled from search logs,
   which P4b tests. The paper must report the negative and separate the two kinds of proposer. Human laps still supply M1's starting lap.
2. **Part (a) and the stepping-stone question have no evidence yet.** M1 keeps no archive. Component B (route/line archive) is the only planned test of
   them, and critique §7 decision point 3 applies to it.

## Experiments still to run

| # | Item | Depends on | Compute |
| --- | --- | --- | --- |
| 1 | **P4b**: 4 arms × seeds 8–12 | running; about 23 h | 16 cores |
| 2 | **Component B** (method-plan §3): needs its own declaration; arms M1+B and M1+A+B, 5 seeds; stepping-stone attribution (share of the final lap's sections from a non-WR line family) | not started; A+B arm depends on P4b | 16 cores, about 12 h per 10 runs |
| 3 | ~~SFT-on-human-laps prior~~ **Done offline: failed S1; no online arm** | closed unless a backlog idea is justified | none |
| 4 | **Seed-held-out ranker repeat** on P4b logs (train on some seeds, test on others) | P4b logs | GPU, minutes |
| 5 | **Summer 1 replication**: A0 vs M1 plus the best Phase 4 arm, ≥ 5 seeds. Needs a read-only, paced export (`tools/fetch_leaderboard.py`) and a fidelity re-check on those recordings | after 1–3 | 16 cores, about 12 h or more |
| 6 | **Optional: seeds to n = 10** for the headline A0 vs M1 comparison. At n = 5 the exact Wilcoxon floor is p = 0.0625 | reviewer risk | 16 cores, about 12 h |

The search is CPU-only WASM and uses all 16 cores, so experiments 1, 2, 5 and 6 run one at a time. GPUs help only model training, which takes minutes at
this scale, so GPU capacity is not the constraint on this paper.

## Reporting

1. **Compute:** tick budget per arm, wall-clock, CPU/GPU hours at a stated exchange rate, ranker training cost, proposer inference cost.
2. **Verification statement:** headless replay + game Verify for every reported time; in-browser status depends on the developer's reply. The
   PolyModLoader non-exactness finding goes in the reproducibility appendix.
3. **Statistics:** per-seed tables, medians, bootstrap CIs, exact Wilcoxon with the n = 5 floor stated, censored time-to-target curves
   (Kaplan–Meier style).
4. **Figures:** improvement vs ticks per arm (`tools/paper_figures.py`); chaos horizon; edit prior (winner rate by edit size and op); best lap vs WR
   overlay (`tools/render_ghost_video.py`, headless render).
5. **Negative results appendix:** A1 repair search, pilot V1/V2 bars, bridge non-exactness, the state-free finding, the capacity check and the SFT prior.
6. **Related work:** add MPC / receding-horizon control and search distillation to the outline's list, plus the baseline-bug study arXiv:2604.23747.

## Draft and outline upkeep

- **`draft.md` predates M1.** Its contributions, abstract and Sections 6–7 stop at the repair study. The story is now: chaos horizon → repair is too
  costly → forward search beats bruteforce → proposal priors. Rewrite once P4b reports.
- The outline's working title and claim centre on repair and archives; revisit after Component B.
- `draft.md` says in-browser replay is pending; replace with the interim standard (log 2026-11-05).

## Before submission

- **Permission:** the developer's permission before submitting or releasing any benchmark (the user is contacting them).
- **Data handling:** anonymise player nicknames; ship no game files (hashes only); never submit to the leaderboard.
- **Reproducibility package:** commit, configs, seeds, game version, SHA-256 of game files, run outputs (decide what can be released without game
  assets).
