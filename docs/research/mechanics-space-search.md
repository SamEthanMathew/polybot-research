# Mechanics-space search: treating every game mechanic as a dimension

Status: proposal, 2026-11-03. Extends [TRACE](trace-architecture.md) and
[ARGO](argo-sft-rl.md). Nothing here is implemented.

## 1. Idea

A lap is a path through the car's **full physical state space**, not just
through 3D space. Position is three dimensions; speed, acceleration, braking,
yaw into a turn, slip (drift), suspension compression, air attitude and wall
contact are more. Each mechanic of the game is a direction in this space, and
lap time is a function of the whole path.

Searching that space exhaustively for the optimal time is infeasible: tens of
dimensions per state, about 50,000 states per lap, and chaotic sensitivity to 1 ms input
changes. **Randomised search with optimisation** is feasible, though, and it does
something exhaustive search would not: it **maps** which regions of the space
are reachable, which are fast, and where the dynamics change character. That
map is what discovers mechanics and exploits, and it feeds the optimiser
stepping stones that a lap-time-only search would discard.

Two objectives run side by side throughout:

- **Optimality**: the fastest verified lap.
- **Discovery**: coverage of the mechanics space (quality-diversity score,
  new modes, new transitions), kept even when not immediately faster.

## 2. The mechanics state space

### 2.1 Raw dimensions (per tick, from the 227-byte physics record)

These are already decoded by the bridge (`decodeState`) and represented in
`polybot.protocol.Telemetry`:

| Group | Dimensions | Count |
| --- | --- | --- |
| Position | x, y, z | 3 |
| Orientation | quaternion (3 DoF), up vector, pitch, roll | 3 |
| Linear velocity | car-local x (lateral), y (vertical), z (forward) | 3 |
| Linear acceleration | car-local, derived from consecutive transforms | 3 |
| Angular velocity | pitch, yaw, roll rates | 3 |
| Suspension | length per wheel, velocity per wheel | 8 |
| Tyres | contact per wheel, skid per wheel | 8 |
| Steering | actual wheel steering angle (lags input) | 1 |
| Inputs | up, right, down, left, reset (current and recent history) | 5+ |
| Progress | checkpoint index, elapsed time | 2 |

That is about 40 dimensions of instantaneous state, more with input history.

### 2.2 Derived "mechanic" dimensions

These make individual mechanics explicit and are what humans would recognise:

| Mechanic | Dimension | Definition |
| --- | --- | --- |
| Track position | s, d, h | arc length, lateral offset, height above reference line (TRACE §2.2) |
| Speed | v | ‖velocity‖ |
| Drift / slip | slip angle β | atan2(v_lateral, v_forward); plus mean wheel skid |
| Turning | yaw rate, curvature κ = yaw rate / v | how hard the car rotates |
| Braking / acceleration | longitudinal acceleration a_x | split by input (throttle, brake, both, none) |
| Grip use | friction utilisation | √(a_x² + a_y²) / measured grip limit at that state |
| Air | airborne flag, time airborne, pitch, roll at take-off and landing | from wheel contacts |
| Landing | landing efficiency | speed after / speed before touchdown; pitch mismatch with surface |
| Energy | E = ½v² + g·z, and dE/dt | where speed is gained or lost; unexplained dE > 0 is an anomaly signal |
| Walls | contact flag, contact duration, speed loss per contact | from collision impulses |
| Suspension | compression and rebound rate | possible launch or landing boost |
| Control style | tap rate, duty cycles, key overlaps (up+down, H1) | input-space dimensions |

**Drift note:** the physics has no drift key (only up, right, down, left,
reset are recorded). Drift is an emergent regime of high slip angle and skid,
so it appears as a region of this space, not as an action.

### 2.3 Modes: the space is a hybrid system

The dynamics change character between discrete **modes**: grip driving,
sliding (high skid), airborne, landing impact, wall contact, and checkpoint or
finish crossing. Most interesting mechanics are **mode transitions** (take-off
attitude, landing angle, slide entry and exit). We treat the mode as a discrete
dimension and catalogue transitions explicitly.

## 3. Making a 40-dimensional space searchable

A grid over 40 dimensions has astronomically many cells. Four layers keep it
tractable:

1. **Index by track position first.** Everything is conditioned on the section
   (s-bin or gate), as in TRACE. Within a section, the relevant variation is
   much lower-dimensional.
2. **Mode as a discrete key.** Different modes have different relevant
   dimensions: air uses pitch, roll and their rates; grip driving uses β, v, d.
3. **Low-dimensional descriptors per section and mode**, chosen three ways and
   compared experimentally:
   - **Hand-picked**: about 4–6 mechanic dimensions (e.g. d, v, β, yaw rate; or
     pitch, roll, v_vertical when airborne).
   - **Learned (AURORA-style)**: an autoencoder or PCA over the full state at that
     section, fitted on all rollouts so far and refitted periodically.
   - **Value-aware**: an embedding from the time-to-go critic's hidden layer, so
     states with the same future are merged (a bisimulation-like metric).
4. **Fixed-budget tessellation.** Use CVT-MAP-Elites (centroidal Voronoi cells),
   so cell count is a choice (e.g. 512 per section) regardless of descriptor
   dimension. Refine adaptively: split a cell where outcomes inside it vary a lot
   (time-to-go variance), merge where they don't.

## 4. Randomised search and optimisation toolbox

Each method is matched to a sub-problem. A bandit allocates compute between
them by recent archive improvement per simulator-second.

| Method | Searches over | Used for |
| --- | --- | --- |
| **SPSA** (simultaneous perturbation) | all event timings in a window, perturbed together with random ± signs | Estimates the **sensitivity map** ∂(gate state)/∂(event timings) in two rollouts per sample, whatever the number of events. Tells us which inputs move which mechanic dimensions |
| **CMA-ES** | continuous toggle times for a fixed event structure | Fine timing optimisation (TAS-grade millisecond refinement) |
| **Structural mutation** (evolutionary) | add/remove/merge taps, add key overlaps, swap keys | Changing *which* events exist; CMA-ES then retunes timings |
| **CMA-ME emitters** (quality-diversity) | descriptor-space directions | *Improvement* emitters push toward faster cells; **random-direction emitters** pick a random direction in mechanics space (e.g. +slip, −pitch, +speed) and push the archive that way. This is the "each mechanic is a dimension" search made concrete |
| **CEM with policy prior** | event chunks | Sampling distribution starts from the ARGO policy π and is refined; the result distils back into π |
| **Bayesian optimisation** | 1–4 parameters of a mechanic probe | Clean experiments, e.g. landing pitch vs retained speed, length of an up+down air hold (H1) |
| **Simulated annealing / random restarts** | whole sections | Escaping local optima around human lines |

### 4.1 Physics-space steering (new)

With a sensitivity map from SPSA, we can ask for a **target change in mechanics
space** at a gate (e.g. "+2 m/s exit speed, −3° landing pitch") and solve a
small least-squares problem for the event-timing change that best achieves it
at the lowest time cost. The result is verified by rollout and kept if it helps. This turns
random exploration into directed moves along chosen mechanic dimensions while
still using only black-box rollouts (no differentiable simulator).

### 4.2 Chaos map

The same perturbation data gives a per-section **sensitivity (Lyapunov-like)
estimate**: how fast nearby input sequences diverge. It sets the modification
window length per section (short in chaotic air sections, long on straights)
instead of one global window, which is the main TAS bruteforce failure mode.

## 5. Discovery outputs: the mechanics atlas

The searches above produce artefacts that are useful even before any lap
improves, and that are publishable on their own:

- **Reachability frontier per gate**: the set of mechanic states reachable at
  each gate, with the earliest arrival time for each.
- **Pareto fronts per section**: arrival time vs exit speed vs exit attitude.
  These are the trade-offs a slower-entry, faster-exit line exploits.
- **Mode-transition catalogue**: every observed transition (take-off, landing,
  slide entry or exit, wall touch) with its efficiency (speed or energy retained) and a
  reproducer (savestate plus events).
- **Anomaly list**: unexplained energy gains, position discontinuities,
  unusual contact sequences (TRACE §2.6), each with a reproducer.
- **Sensitivity and chaos maps** per section.

## 6. The mechanics graph: planning across gates

Turn the archive into a layered graph: one layer per gate, nodes are concrete
archived states at that gate, and edges are verified rollouts between consecutive
gates, weighted by exact elapsed time. The fastest lap is the **shortest path**
through the graph (dynamic programming over layers).

Caveat: an edge starts from one exact state, so a path can only chain edges
that share exact endpoint states. Cells are not states. Planning is therefore done
on cells (abstract graph: "from this region, that region is reachable in about t ms"),
then **verified concretely** by rolling out the stitched plan from t=0 and repaired
with local search where the abstraction was wrong. The gap between planned and
verified time measures the abstraction error. That gap is a metric in its own right and
a signal to refine the descriptors (§3).

## 7. Integration with ARGO (ARGO-M)

The mechanics space changes ARGO in four places:

1. **Descriptor-conditioned policy with hindsight relabelling.** π becomes
   `π(chunk | state, target descriptor at the next gate)`. Every rollout, human
   or generated, is relabelled with the descriptor it actually achieved (HER-style),
   so the SFT corpus teaches the policy to *hit requested mechanic states*:
   "arrive at gate 14 at 41 m/s, slip 6°, wheels down".
2. **Search moves to target space.** The outer search (CMA-ES, emitters, DP on
   the mechanics graph) chooses a sequence of gate targets (about 6–10 numbers per
   gate) instead of hundreds of event timings. The policy realises each target;
   the gate-synchronised group objective trains it to do so quickly. The
   dimension of the outer search drops by one to two orders of magnitude.
3. **Random-direction groups.** Some ARGO groups are conditioned on a target
   moved along a random mechanics direction from the incumbent's descriptor.
   Their advantage combines time and achieved movement in that direction, so the
   policy learns to explore mechanics deliberately. This is the learning
   counterpart of random-direction emitters.
4. **Vector novelty channel.** The single novelty advantage becomes a vector of
   per-mechanic novelty (slip, air attitude, energy, contacts), each group-normalised.
   A bandit weights the components by which has recently led to faster laps.

The ARGO loop is otherwise unchanged. The archive as teacher now holds diverse
elites across mechanics space, and the policy learns both to imitate them and to
reach new regions on request.

**Relation to prior work:** descriptor-conditioned RL inside MAP-Elites exists
(DCRL-MAP-Elites, 2024), as do learned descriptors (AURORA) and CMA-ME emitters.
The new elements are the time-indexed gates with exact same-state siblings,
hindsight relabelling from exact human demonstrations, physics-space steering
by SPSA, and planning over a verified mechanics graph for a minimum-time objective.

## 8. Experiments and metrics

**Comparisons (equal simulator compute):**
- Input-space search (TRACE operators) vs target-space search (ARGO-M).
- Hand-picked vs learned vs value-aware descriptors; grid vs CVT; with and
  without adaptive refinement.
- With and without random-direction emitters and groups.
- SPSA steering vs plain random perturbation.
- Mechanics-graph planning vs archive local search alone.

**Metrics:**
- Best verified lap and gap to the world record (optimality).
- QD score (sum of cell qualities), coverage per mode, new modes or transitions
  found (discovery).
- Fraction of the final best lap's sections that came from stepping stones
  that were slower when first archived. This directly tests whether discovery
  pays off.
- Planned vs verified time gap on the mechanics graph.
- Policy target-hitting error (requested vs achieved descriptor).

## 9. Compute budget (assumptions to measure in phase 0)

*Phase 0 measured 90k ticks/s per thread and 752k ticks/s on 16 threads, so the
figures below are conservative by roughly 2x per core.*

If the headless simulator reaches ~50k ticks/s per core *(assumption)*, a
2 s evaluation window costs ~40 ms of CPU. With 32 cores, that is ~800 evaluations/s,
or ~2.9M per hour. A 60-gate lap with 512 cells per gate is ~30k cells; filling and
improving them takes on the order of tens of millions of evaluations, i.e.
a few to tens of machine-hours per track. This is feasible but not cheap, which
is why compute allocation (bandit, chaos-aware windows, target-space search)
matters. Recompute these figures once throughput is known.

## 10. Risks

| Risk | Mitigation |
| --- | --- |
| Descriptors miss the dimension that matters (e.g. suspension phase at landing) | Learned and value-aware descriptors; adaptive splitting where outcome variance is high |
| Abstraction error makes graph plans unrealisable | Always verify concretely; report and refine on the gap |
| Novelty chases irrelevant regions (spinning in place) | Section-indexed archive; novelty weights tied by bandit to downstream time gains |
| Descriptor-conditioned policy cannot hit targets precisely | Target-hitting error is measured; fall back to input-space search for the last milliseconds |
| Too many methods to tune | Bandit allocation and fixed defaults; ablate one family at a time |

## References

CVT-MAP-Elites (Vassiliades, Chatzilygeroudis, Mouret, IEEE TEVC 2018);
CMA-ME (Fontaine et al., GECCO 2020); CMA-MAE (Fontaine & Nikolaidis, GECCO 2023);
AURORA unsupervised behaviour descriptors (Cully, GECCO 2019; Grillotti & Cully, 2022);
DCRL-MAP-Elites ([ACM TELO](https://dl.acm.org/doi/10.1145/3696426));
SPSA (Spall, IEEE TAC 1992); Hindsight Experience Replay (Andrychowicz et al., NeurIPS 2017);
Go-Explore ([arXiv:1901.10995](https://arxiv.org/abs/1901.10995)).
