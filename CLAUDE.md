# Working rules for this repository

This repository is being used for a **research programme that should end in a
publishable paper**. The existing PolyBot code (GRTQC/TQC training, the
PolyModLoader bridge, the GUI) is the starting infrastructure, not the goal.
Read this file at the start of every session and follow it.

## 1. North star

The paper's central question (re-aimed 2026-11-09 by the user after the second literature
review; log entry "Literature review 2 and re-aim"):

> In an exact, chaotic contact simulator, does a directly measured sensitivity
> horizon predict where open-loop bruteforce fails and forward search succeeds,
> across tracks? Can search compute be allocated by it? And why do learned
> proposals fail to help at high search budgets?

The original question (critique §6: do (a) diversity-preserving archives and (b)
demonstration-trained proposals improve search over bruteforce, and do slower
stepping stones contribute?) is answered, negatively, by declared experiments.
Those results stay in the paper as measured negatives.

Prior art to respect: the public polytrack-tas board (github.com/nickita-khylkouski/polytrack-tas,
MIT) has faster verified TAS laps on all 17 tracks (Summer 5: 49.577 s). Never claim
"fastest" or "state of the art" lap times; credit it wherever its runs are used.

Secondary contribution: measured game mechanics (air control, key overlaps,
landing attitude, anomalies) with reproducers.

Primary track: **Summer 5** (leaderboard record 49.815 s on 2026-11-03). Other
official tracks are the generalisation check, with base laps and fidelity checks
from the polytrack-tas recordings (user decision 2026-11-09).

Every piece of work must serve this question, the infrastructure it needs, or
the paper itself. If it doesn't, it goes in the ideas backlog (§4), not into code.

## 2. Source of truth

| File | Role |
| --- | --- |
| `docs/research/roadmap.md` | Phases, gates and order of work. **Authoritative.** |
| `docs/research/critique.md` | Scope decisions, deferred/dropped components and kill criteria. Overrides the more ambitious design docs where they conflict |
| `docs/research/trace-architecture.md` | Design of the search system (archive, operators, critic) |
| `docs/research/argo-sft-rl.md`, `mechanics-space-search.md` | Longer-term designs. **Deferred**: build only after the gates in critique §7 pass |
| `docs/research/log.md` | Append-only dated research log |
| `docs/paper/outline.md` | Paper skeleton and claims-evidence table |
| `docs/research/ideas-backlog.md` | Ideas not yet justified by results |

## 3. How to work each session

1. **Orient.** Read `docs/research/log.md` (latest entries) and the roadmap.
   State which phase is current and which gate it is working toward.
2. **Do not skip gates.** Work belongs to the current phase. Do not start
   later-phase components (ARGO RL, descriptor-conditioned policies, the mechanics
   graph, the 17-track benchmark) until the gates and decision points in
   `critique.md` §7 say so. If the user asks for something out of order, say
   which gate it skips and ask before proceeding.
3. **Apply kill criteria honestly.** When a decision point is reached, write the
   measured outcome and the decision (continue, pivot or stop) in the log. Do
   not reinterpret a failed gate as a pass.
4. **Record everything.** At the end of any session that produced a result,
   append a log entry (§5) and update the claims-evidence table in
   `docs/paper/outline.md` if a claim gained or lost support.
5. **Keep design docs current.** If a result invalidates part of a design doc,
   edit that doc and note the change in the log. Do not leave stale claims.

## 4. Scope control

- New ideas, however promising, go to `docs/research/ideas-backlog.md` with
  one line on which result would justify building them.
- Prefer the simplest arm that answers the question. Every added component must
  have an ablation that can show whether it mattered.
- No component is built "because the design doc lists it". Build it when its
  phase starts.

## 5. Experimental standards

These exist so the paper survives review.

- **Fidelity first.** The headless simulator must reproduce all 50 human
  recordings at their exact finish tick. Re-run the fidelity check after any
  simulator change; a failure blocks all results.
- **Verified times only.** A lap time is claimed only after a full replay from
  t=0 without savestates. A time reported as a paper result must also be
  replayed in the real browser game through the bridge.
  *Pending (2026-11-05):* the bridge path is not tick-exact, so until the developer
  replies, headline times are "full headless replay from t=0 plus game Verify" and
  must not be called in-browser verified. See the log entry "Interim verification
  standard" (2026-11-05). This rule stands; only its check is pending.
- **Fixed compute metric.** Compare methods at equal budgets measured in
  simulator ticks, plus GPU-hours at a stated exchange rate. Declare the
  budget before running.
- **Seeds and uncertainty.** Search is randomised: run ≥ 5 seeds per arm and
  report medians with confidence intervals. No single-seed comparisons in the
  paper.
- **Negative results count.** Log failed gates, null effects and abandoned
  approaches with the same detail as successes; they belong in the paper or its
  appendix.
- **Reproducibility.** Every result records the commit, config, seed, game
  version and the SHA-256 of the game files used. Results live under
  gitignored `runs/research/`; the log entry links to them.
- **Baselines are implemented carefully.** In particular the TAS bruteforce
  baseline and any SFT-then-RL baseline get the same engineering care as the
  proposed method (see the bug study arXiv:2604.23747 cited in `argo-sft-rl.md`).

### Log entry format (`docs/research/log.md`)

```
## YYYY-MM-DD: <short title>
Phase: <n> | Gate: <gate being tested>
Question: <what we tried to find out>
Method: <commands, configs, commit>
Result: <numbers, with seeds and CIs where applicable>
Decision: <continue | pivot | stop>, and why
Paper impact: <claim supported or weakened, or none>
```

## 6. Ethics and legal (non-negotiable)

- Never submit anything to the PolyTrack leaderboard, profile or verification
  APIs. The bridge blocks these; do not weaken that.
- Leaderboard access is read-only, paced (≥ 0.75 s between requests) and made
  from the game's own page (`tools/export_leaderboard.js` or
  `tools/fetch_leaderboard.py`). Never spoof the `Origin` header.
- Never commit or redistribute the game's bundles, WASM, tracks or assets.
  Download them into a gitignored cache and record their hashes.
- Leaderboard exports contain player nicknames. Keep them in gitignored `runs/`
  and anonymise them in anything shared or published.
- Contact the developer (Kodub) for permission before submitting a paper or
  releasing any benchmark.

## 7. Code conventions

- Research code goes in `src/polybot/research/`; the headless simulator runner
  in `tools/polysim/` (Node.js). Keep existing PolyBot modules working.
- Add tests for any decoder, simulator wrapper or search operator. Use
  deterministic fixtures, not live game access, in tests.
- Before committing: `python -m pytest`, `python -m ruff check src tests tools`,
  `git diff --check`, and `python tools/validate_pml_mod.py` (the repository's
  existing checks).
- Work on feature branches and merge to `main` when a phase step is complete
  and its log entry is written.
