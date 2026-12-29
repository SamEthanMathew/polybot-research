# What the paper still needs (2026-11-09)

> **Historical plan.** See [ACG 2027](acg2027/README.md) and the [current evidence table](outline.md#claims-evidence-table) for the 17 December decisions. [Kodub confirmed research use](kodub-permission-request.md). The automated runs stay offline. The browser bridge still diverges, so timing claims rely on replay from the start and the game's own offline verification.

Checked against `outline.md` and `draft.md`. North-star question (CLAUDE.md §1, re-aimed 2026-11-09): does a directly measured sensitivity horizon predict where open-loop bruteforce
fails and forward search succeeds, across tracks; can compute be allocated by it; why do learned proposals fail at high budget? The earlier
question (archives, demonstration-trained proposals, stepping stones) is answered negatively by the declared experiments below.

## Evidence in hand

| Phase | Result |
| --- | --- |
| 0 | Exact headless simulator: 50/50 human laps at their exact finish tick, byte-exact savestates, 90k ticks/s per thread |
| 1 | Measured mechanics: only down acts in the air, key-overlap semantics, 37 line-choice regions |
| 2 | Bruteforce baseline; chaos horizon (bruteforce gains concentrate in the last ~10 s) |
| 3 | Repair cost is compute-limited; A1 repair search loses to bruteforce (negative); M1 beats bruteforce on 5/5 confirmatory seeds (median 44 ms, CI [26, 54]), plus 1 exploratory seed in the same direction; **at n = 10: 10/10 pairs, median 39 ms, CI [35, 49], p = 0.002** (log 2026-11-07) |
| 4 | P4a offline ranker passes, but the gain is an edit prior: state adds nothing, even at 1024×4 capacity. Human-only SFT prior fails offline (hit 14.5%, gain 2.5 ms). **P4b fails online:** M1+π vs M1 0/5 seeds faster, median −9 ms, CI [−15, −1]; all four secondary rules fail. **E1 polish passes:** 0.3×10⁹ ticks of bruteforce on M1's final laps gains a median 16 ms, nearly all in sections 7–9 and none in sections 1–6. **E2 passes:** M1 beats small-edit bruteforce on 5/5 seeds, median 49 ms, CI [30, 59]. **Component B fails at n = 10:** line archive vs M1 6/10 seeds, median 2.5 ms, CI [−17, 11], p = 1.0 (the n = 5 pass, 4/5, median 4 ms, did not replicate: fresh seeds 2/5, median −17 ms); search elites add nothing over human ones; stepping stones 1/10 seeds at the 10 ms bar |

Best lap: 49.691 s (WR 49.815 s; M1 seed 5 plus E1 polish, 3.3×10⁹ ticks), headless replay + game Verify; best without polish 49.721 s (plain M1, seed 11). Lap audit: 38/38 laps reproduce (13 earlier, 20 P4b, 5 E1); A0 gains 0 ms in sections 1–6 on every seed, M1 a net median 27 ms (seeds 2–6).

## Gaps against the north-star question

The first is answered in the negative. The second now has weak evidence.

1. **Part (b) asks about a *demonstration-trained* proposer, and the first test is negative.** A prior trained only on human laps failed its declared offline
   bar and added nothing to distillation (log 2026-11-05, "SFT prior result"), so no online SFT arm is built. ranker_v1 is distilled from search logs,
   and P4b tested it: it passed offline and failed online (log 2026-11-06). The paper must report both negatives and separate the two kinds of proposer. Human laps still supply M1's starting lap.
2. **Part (a) is not supported at n = 10; stepping stones are not supported.** Component B passed its n = 5 rule narrowly (log 2026-11-07, 4/5, median 4 ms), but the
   declared n = 10 extension fails (log 2026-11-08): 6/10, median 2.5 ms, CI [−17, 11], p = 1.0, and fresh seeds 2–6 go the other way (2/5, median −17 ms). Search-found
   elites add nothing. Slower-stone gains reach 10 ms on 1/10 seeds. Archive search beats bruteforce only through M1. How the paper frames this is with the user (NEEDS_USER).

## Experiments still to run, in recommended order

Running order matters because the search takes all 16 cores. P4b has ended, so `tools/polysim/` search code may change between queues, not during one.

| # | Item | Why | Compute |
| --- | --- | --- | --- |
| 1 | **P4b**: 4 arms × seeds 8–12 | **Done: all rules fail** (log 2026-11-06) | 23.8 h |
| 2 | **Provenance:** add commit and game hashes to result JSONs | CLAUDE.md §5, after P4b only | none |
| 3 | **E1: end-of-lap polish** | **Done: passes** (log 2026-11-06): polish gains more than M1's last 0.3×10⁹ ticks on 5/5 seeds, median polish gain 16 ms, new best 49.691 s | 33 min |
| 4 | **E2: small-edit bruteforce baseline** | **Done: passes** (log 2026-11-06): M1 beats A0 with `SMALL_EDIT_PARAMS` on 5/5 seeds, median 49 ms, CI [30, 59]; small edits did not help bruteforce (5/5 slower than A0, median 4 ms) | 6.4 h |
| 5 | **Seed-held-out ranker repeat** on P4b logs | **Done: rule not met** (log 2026-11-06): state loses on gain in 15/15 fold-size pairs, so the edit-prior reading stands on unseen seeds | GPU, 28 min |
| 6 | **Component B** (`docs/research/component-b.md`) | **Done: primary passes narrowly, stepping stones fail** (log 2026-11-07): `m1-b` vs `m1` 4/5, median 4 ms, CI [−2, 19]; slower-stone gain ≥ 10 ms in 0/5 seeds | 14.1 h |
| 6b | **Component B extension:** `m1-b`, `m1-b-human` seeds 2–6, pooled n = 10 (user-approved 2026-11-08) | **Done: primary fails** (log 2026-11-08, "Component B extension result"): `m1-b` vs `m1` 6/10, median 2.5 ms, CI [−17, 11], p = 1.0 (rule ≥ 8/10, p < 0.05); fresh seeds 2/5, median −17 ms; stepping stones 1/10 | 13.6 h |
| 7 | **Summer 1 replication**: A0 vs M1 plus the best Phase 4 arm, ≥ 5 seeds. Needs a read-only, paced export and a fidelity re-check | Generalisation; required by the paper's design | 12 h or more |
| 8 | **Optional: seeds to n = 10** for A0 vs M1 | At n = 5 the Wilcoxon floor is p = 0.0625. **Done: passes** (log 2026-11-07, "Seeds-to-10 result"): M1 faster in 10/10 pairs, median 39 ms, CI [35, 49], p = 0.002; seeds 8–12 alone 5/5 | 6.5 h |

Item 7 (Summer 1 from a leaderboard export) is replaced by A2 below, which uses PolyTAS recordings instead of a leaderboard export (user decision 2026-11-09).

## Chaos-horizon programme (2026-11-09), in order

Plan: log entry "Literature review 2 and re-aim". Each item is declared in the log before data. One machine, one 16-thread search at a time.

| # | Item | Why | Compute |
| --- | --- | --- | --- |
| 9 | **A1: direct sensitivity profile, Summer 5** (`tools/polysim/sensitivity.mjs`): open-loop and position-aligned rollouts of M1-style edits, plus one-tick flips, every 100 ms | The paper's central measurement; tests P1–P3 | about 1–2 h |
| 10 | **Allocation offline gate** on existing M1 candidate logs | Decides whether `m1-σ` is built | minutes |
| 11 | **D: beat-the-best-TAS demonstration** from PolyTAS 49.577 s (fidelity first) | Is there still a horizon, and gain, near the best known lap | about 7 h |
| 12 | **A2: four further tracks** (PolyTAS base laps; fidelity on every PolyTAS run of the track; A1 profile; A0 vs M1, 5 seeds, budget scaled to lap length) | Generalisation; does the horizon predict the M1 advantage. **Done: primary fails 1/4, A1b-1 fails 1/4, A1b-2 passes 4/4** (log 2026-11-10 "A2 and A1b result") | about 30 h |
| 13 | **`m1-σ` online**, only if item 10 passes: Summer 5 n = 10, one A2 track | Method contribution. **Done: primary fails 2/10 (median −8.5 ms, m1-σ slower), secondary fails 0/5** (log 2026-11-11 "m1-σ result") | about 12 h |
| 14 | **Budget sweep:** `m1` vs `m1-pi` at c = 16, 32 (seeds 8–12) | Tests the literature explanation of the P4b failure. **Done: primary fails (c = 16: 2/5, median −5 ms), secondary fails (c = 32: 2/5, median −10 ms)** (log 2026-11-12 "C-sweep result") | about 23 h (cut first) |
| 15 | **Lap-quality horizon** (declared 2026-11-09): open-loop A1 profiles of 18 Summer 5 laps (leaderboard positions 2, 5, …, 50 and PolyTAS position 2); does the horizon move with lap time, and is it a constant divergence budget (λR)? | Turns the horizon from a description into a predictive model. **Done: H1 fails (ρ = 0.27, p = 0.14), H2 not tested; horizon at 7.0–11.8 s remaining on all 18 laps** (log 2026-11-11 "Lap-quality horizon result") | about 4–5 h; runs after item 13, before item 14 |

## Reporting

1. **Compute:** tick budget per arm, wall-clock, CPU/GPU hours at a stated exchange rate, ranker training cost, proposer inference cost.
2. **Verification statement.** Headless replay plus game Verify for every reported search result. Describe the PolyModLoader discrepancy and limit verification claims to the headless engine.
3. **Statistics:** per-seed tables, medians, bootstrap CIs, exact Wilcoxon with the n = 5 floor stated, censored time-to-target curves
   (Kaplan–Meier style).
4. **Figures:** improvement vs ticks per arm (`tools/paper_figures.py`); chaos horizon; edit prior (winner rate by edit size and op); best lap vs WR
   overlay (`tools/render_ghost_video.py`, headless render).
5. **Negative results appendix:** A1 repair search, pilot V1/V2 bars, bridge non-exactness, the state-free finding, the capacity check and the SFT prior.
6. **Related work:** verified list in [`references.md`](references.md). Still needed: a direct reference on chaos limits in control. Do not claim learned proposals as new (Sacks23, Brud25).

## Draft and outline upkeep

- `draft.md` covers M1, the lap audit, P4a, the SFT prior, P4b and Component B; `[open]` markers remain for Summer 1 and the bridge.
- The outline's working title ("Stepping Stones and Human Priors") is not supported by the results: stepping stones, the line archive (at n = 10) and human-trained priors all fail. Retitling is a framing decision for the user (NEEDS_USER). Likely framing: the chaos horizon, then forward search, then what learning adds.

## Before submission

- **Permission.** The 13 December reply permits research and prohibits uploading automated runs to the leaderboard. The author has not authorised public distribution of the project materials.
- **Data handling:** anonymise player nicknames; ship no game files (hashes only); never submit to the leaderboard.
- **Reproducibility package:** commit, configs, seeds, game version, SHA-256 of game files, run outputs (decide what can be released without game
  assets).
