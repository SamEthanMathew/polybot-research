# TRACE: Time-indexed Return-to-state Archive with Chunked Expert proposals

Status: design proposal, 2026-11-03. Nothing here is implemented yet except the
leaderboard decoder. Numbers marked *(assumption)* must be measured in roadmap
phase 0 before they are relied on.

## 1. Problem framing

- The start state, track and physics are fixed and deterministic. The result we
  want is the **input transcript** with the smallest finish time. Inputs are
  five keys (up, right, down, left, reset) on a 1 ms tick grid, and any key
  combination is legal.
- The search space is enormous (5 binary keys × ~50,000 ticks), but good
  solutions are sparse in *events*: human laps use about 200–380 key toggles.
  **We search over toggle events, not ticks.**
- Small input changes have delayed, chaotic effects (a landing 1 s later, a wall
  touch 3 s later). Search must therefore modify a short window but **evaluate
  later**, and it needs a learned estimate of the remaining lap time so that a
  short search optimises the whole lap.
- Time-optimal driving trades time now against state quality later: a slightly
  later arrival with more speed can win. A single "best so far" trajectory
  falls into local optima. We need **diverse elites per track section**.

The answer is open-loop (a transcript). A closed-loop policy is still valuable
as a proposal prior, for the real-game PolyBot driver, and for other tracks,
but it is not required to set a time.

## 2. Components

```
           ┌────────────── human recordings (top-N) ───────────────┐
           ▼                                                      ▼
  ┌─────────────────┐   seeds    ┌──────────────────────┐   BC   ┌─────────────────────┐
  │ Headless sim    │──────────▶│ Time-indexed archive  │──────▶│ Chunk proposer π     │
  │ farm (Bullet    │◀──────────│ (cells: progress ×    │◀──────│ (event tokens)       │
  │ WASM, savestate)│  rollouts  │  descriptor)          │ expert └─────────────────────┘
  └─────────────────┘            └──────────────────────┘ iteration       ▲
        ▲   │ anomalies                 │  ▲                               │
        │   ▼                           ▼  │ targets                       │
  ┌─────────────────┐            ┌──────────────────────┐                  │
  │ Mechanic finder │──macros──▶ │ Search operators      │──candidates─────┘
  │ (novelty arch.) │            │ (shift/insert/splice/ │
  └─────────────────┘            │  sample) + critic V   │
                                 └──────────────────────┘
                                          │ best transcripts
                                          ▼
                       verify: full headless replay → real game via bridge
                                          │
                                          ▼
                         optional: closed-loop policy (GRTQC/TQC + RLPD)
```

### 2.1 Headless simulator farm (`polysim`)

- Runs the game's `polytrack_physics.wasm` and the Math-replacement WASM in
  Node.js worker processes, with a minimal re-implementation of the worker's car
  bookkeeping (create car, start, per-tick `updateCarModel`, state decode).
  The track comes from the official track data in the client bundle.
- **Savestate**: copy WASM linear memory (about 16 MB) plus the JS car record.
  To keep thousands of states, store a base image after track load and
  **dirty-page deltas** per savestate (expected to be small, since the track BVH
  dominates memory and is static *(assumption)*). Fall back to sparse full
  snapshots (one per ~1 s of each lineage) plus short replays.
- **Fidelity oracle**: replay all 50 human recordings from t=0; each must
  finish at exactly its recorded millisecond. Repeat after every snapshot and
  restore cycle. Any mismatch blocks all downstream use.
- **Interface**: a small JSON or binary RPC exposing
  `load_track, reset, snapshot, restore, step_events(chunk), rollout(transcript)`.
  It also implements PolyBot protocol v2 (`hello/reset/step`), so the existing
  `PolyTrackEnv` and learners can run headless without code changes.
- Throughput: measured 90k ticks/s per thread (1.8 laps/s) and 752k ticks/s on
  16 threads of a Ryzen 7 7700X (Phase 0, 2026-11-03). Restore 1.4 ms; full
  snapshot copy 14–20 ms of 29.3 MB, of which about 1% of pages change per 5 s.

### 2.2 Track coordinates and the time-loss map

- Replay the 50 human runs to get per-tick state. Fit a **reference
  centreline** as the mean of the aligned human paths, and define arc length *s*
  and signed lateral offset *d*.
- Build split times per *s* bin for each run. "Sum of best" across runs, as in
  speedrunning, bounds what recombining human sections could gain. The
  per-bin spread of the top 50 marks **where time is won and lost** and
  allocates search compute.
- These coordinates also give PolyBot's observation features (progress,
  lateral offset, lookahead) without a loaded ghost.

### 2.3 Time-indexed quality-diversity archive

- **Cell key** = (s-bin, descriptor). Initial descriptor: lateral offset bin,
  speed bin, airborne flag, pitch bin (when airborne). s-bins about every 2–5 m;
  descriptor bins chosen so a top-50 lap covers roughly 1–3 cells per s-bin.
- **Cell content**: the lineage (parent cell plus input events since the parent),
  arrival tick, full state summary, and a savestate handle.
- **Quality** = estimated total lap time
  `T̂ = t_arrive + V̂(state)`, where `V̂` is the time-to-go critic (2.5). Before
  the critic exists, use a calibrated heuristic: human time-to-go at the same
  *s*, adjusted by the speed difference.
- **Insertion**: a candidate enters a cell if the cell is empty or if its `T̂`
  beats the incumbent. Each s-bin also keeps a small Pareto front over
  (arrival time ↓, speed ↑) so a slow-but-fast-exit state survives.
- **Seeding**: every human run inserts its states at every s-bin. The archive
  starts with 50 complete laps, and every cell has a known-feasible path to
  the finish.

### 2.4 Search operators (chunked, event-based)

A chunk is the list of key-toggle events within a modification window starting
at a selected cell (window 100–1500 ms). Operators:

| Operator | Change |
| --- | --- |
| Shift | Move one or more toggle times by ±1–50 ms (TAS timing refinement) |
| Insert / delete tap | Add or remove a press of a key (steer taps, brake taps) |
| Overlap | Add or extend simultaneous up+down (H1) or other key overlaps |
| Air macro | Insert a pitch or roll pattern while airborne, from the mechanic library |
| Splice | Replace the window with the inputs another elite or human used from a nearby cell |
| Propose | Sample a chunk from the learned proposer π |
| Resample | Fresh random events, with rates matched to human statistics |

**Evaluation** happens at a later point (`s + Δ`, Δ chosen so that landings and wall
effects after the window are observed, typically 0.5–2 s after the window ends)
with `T̂` at that point. The candidate's states along the way are offered to every cell
they pass, not only the endpoint, so one rollout can improve many cells.

A finished lap is always an exact time and needs no estimate. When a candidate
reaches the finish faster than the incumbent best, it immediately becomes the new
best transcript.

### 2.5 Learned guides

**Time-to-go critic `V̂(state) → distribution of remaining ticks`.**
- Features: decoded 227-byte car state, track coordinates (s, d, heading
  error), lookahead geometry, airborne/contact flags.
- Targets: exact Monte-Carlo time-to-go from every complete lap in the archive
  (deterministic, so no variance from the environment), plus TD/bootstrapped
  targets from partial branches.
- Quantile head (as in Linesight/TQC) and an ensemble of 5. **Ensemble
  disagreement** marks states the critic does not understand, which are the
  candidates for exploration.

**Chunk proposer `π(events | state)`.**
- Autoregressive transformer (or factorised categorical, following IGP) over
  event tokens `(key, Δt from window start, duration)` conditioned on state
  features. Discrete event outputs align the policy's support with search
  candidates.
- Stage 1, imitation: behaviour cloning on the 50 human transcripts, which
  capture several distinct lines.
- Stage 2, expert iteration: retrain on archive elites weighted by their `T̂`
  improvement over the parent (advantage-weighted). As search improves, the
  proposer improves and proposes better candidates. Keep the human data in
  every batch (RLPD-style symmetric sampling) to avoid collapse.

**Cell selection** (where to search next). Score each cell by:
- the rank of its `T̂` (exploit),
- critic ensemble disagreement (explore: UGTS-style uncertainty guidance),
- `1/√(visits+1)` and time since its last improvement (Go-Explore count bonus),
- the human time-loss spread at its s-bin (time is likely to be won there),
- coverage bias toward empty neighbouring descriptor bins (Voronoi-style
  frontier bias, as in BVER).

Weights are tuned by bandit: track which selection term produced recent
archive improvements and shift probability toward it.

### 2.6 Mechanic and anomaly discovery

A separate novelty search, so that rare physics behaviour is not discarded for
being slow at first:

- **Per-tick anomaly signals**: kinetic-energy gain beyond what throttle explains;
  position change inconsistent with velocity × dt (clip or teleport); spikes in
  angular velocity or suspension; unusual contact sequences; landing attitude
  versus resulting speed; checkpoint or finish trigger reached from unusual
  positions.
- **Novelty archive**: MAP-Elites over physics-event descriptors (contact
  pattern, landing pitch, roll, energy delta, wall contact duration), filled
  by random and proposer rollouts from many cells. No time objective.
- **Triage**: every anomaly is stored as a minimal reproducer (savestate plus a short
  event chunk). Those that change `T̂` favourably are generalised into **macro
  operators** (e.g. "nose-down landing", "up+down air hold for k ms") and added
  to 2.4. Reports go to `runs/research/mechanics/`.
- **Probe list to start**: up/down/both in the air (H1), left/right roll in the
  air, landing pitch versus speed retention, wall riding, ramp-edge launches,
  seams between track parts (BVH edges), suspension compression on landing,
  the reset key (respawn semantics; may never help, but must be measured),
  frame-perfect toggles, and checkpoint trigger geometry. Runs must still pass
  every checkpoint in order, since the game enforces this.

### 2.7 Closed-loop policy (optional track)

For real-game driving and for other tracks:
- Extend PolyBot's action space so overlapping keys and 1–10 ms resolution are
  possible (an event or chunk action head; removes the throttle and brake
  overlap restriction).
- Train with the existing GRTQC/TQC learners through the headless protocol
  backend. Initialise by behaviour cloning on human and archive transcripts, put
  demonstrations in replay with symmetric sampling, act in chunks (Q-chunking),
  and run a backward curriculum that resets to archive savestates near the
  finish and moves the start back (Salimans & Chen; reverse-forward curriculum).
- Validate in the real game via the bridge as today: five deterministic laps.

## 3. Main loop

```
seed archive from human runs; train V̂ and π on them
repeat:
    cell   ← select(archive)                       # 2.5 selection
    state  ← restore(cell.savestate)
    chunks ← operators(cell, π, mechanic macros)   # 2.4, batch of K
    for chunk in chunks (parallel on farm):
        traj ← rollout(state, chunk, until s+Δ or finish)
        offer every state in traj to archive        # 2.3 insertion
        log anomalies to novelty archive            # 2.6
    every N iterations:
        refit V̂ on new complete laps / branches
        expert-iterate π on improved elites
        re-verify best transcript from t=0 (fidelity)
```

## 4. Verification of a claimed time

1. Full headless replay from t=0 with no savestates, which must finish at the claimed
   tick.
2. Encode as a game recording (`polybot.leaderboard.encode_recording`) and
   replay it in the real browser game through the bridge (a new bridge op
   that plays a transcript, built on the existing `buildReferenceFromControls`).
   The bridge already reconstructs runs from per-tick controls.
3. The record is kept locally with its transcript, hash and fidelity log. It is
   never submitted.

## 5. Why this should beat the parts alone

- Bruteforce alone gets stuck near one base run; the archive keeps alternatives
  and splices between 50 human strategies.
- RL alone spends most samples relearning what humans already do; seeding and
  imitation remove that, and savestates make exploration targeted instead of
  from-the-start.
- Search alone has a horizon problem; the time-to-go critic turns short windows
  into whole-lap decisions, and the proposer makes candidates human-plausible
  first and better than human later.
- Exploit discovery is explicit, so mechanics humans have not found can enter
  the search as operators instead of depending on lucky noise.

## 6. Mapping to this repository

| Need | Existing piece | Change |
| --- | --- | --- |
| Recording codec | `src/polybot/leaderboard.py` | done |
| State decode (227 bytes) | bridge `decodeState` | port to `polysim` |
| Replay controls | bridge `buildReferenceFromControls` | add a playback op for verification |
| Gym environment | `environment/env.py` + protocol v2 | headless transport backend |
| Learners | `algorithms/grtqc.py`, `tqc.py` | chunk/event action head, overlap allowed |
| Replay storage | `training/replay_storage.py` | archive-sourced demonstrations |
| Visual replays / HUD | `replay_swarm`, bridge renderer | visualise archive elites in game |

New code would live under `src/polybot/research/` (archive, operators, critic,
proposer) and `tools/polysim/` (Node runner, not shipping game files).
