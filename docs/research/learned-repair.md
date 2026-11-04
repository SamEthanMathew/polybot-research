# Learned closed-loop repair (design; next direction if V1c fails)

Status: design, 2026-11-04. Motivation: pilots V1, V1b and V1c measure the cost of returning a
perturbed car to a good line by *search* (random edits scored by a short lookahead). Search
repair halves its cost with better scoring (294 → 159 ms) but is still an order of magnitude
above the gains available before the chaos horizon. A controller that maps state to keys
every tick could correct small errors immediately and continuously, instead of every 1–1.5 s,
which is where search repair appears to lose time.

## Problem

Given the car's state at tick t and a reference lap (WR or the nearest human lap), output
the key bits for tick t so that the car rejoins the reference *without losing time*. The success metric is the
pilots' repair cost (finish delta minus the edit's own lag) on the same paired edits.

## Data (imitation)

- 50 human laps × ~50k ticks = 2.49M (state, keys) pairs, already recorded per tick
  (`runs/research/summer-5/states/`).
- **Problem:** human states are all *on* their own line, so a cloned policy never sees
  recovery situations (covariate shift). Two sources of off-line data:
  1. Search-labelled recoveries: every committed segment of R3b/R4 (V1b, V1c) is a recovery
     trajectory with a known outcome; keep segments from finished repairs.
  2. DAgger-style relabelling: run the learned policy, and at visited states query the search
     repair (R4 with a short horizon) for the key sequence it would commit; aggregate and retrain.

## Inputs (all relative to the reference)

Per tick, relative to the aligned reference state (index j on the tracked lap):

- lateral and vertical offset; along-track lag (ticks); heading, pitch and roll error;
  speed and lateral-velocity error; yaw, pitch and roll rate (ours and the reference's);
  wheel contacts, slide and suspension compression (4 each); airborne flag;
- the reference's upcoming keys over the next 200 ms (the controller corrects relative to
  what the human did next);
- the previous 50 ms of our own keys (actuator state).

## Output and architecture

- Four independent Bernoulli outputs (up, down, left, right) per tick, or a 16-way softmax over
  key combinations. Up+down is legal and must be representable.
- Small MLP (2 × 128) so it can run inside the Node simulator loop at ≥ 50k decisions/s, with
  weights exported to JSON and evaluated in plain JS. Training is in PyTorch (already a dependency
  of the repo's RL stack).
- Decisions every tick (1 ms) or every 5 ms with hold. Humans tap as short as 12–20 ms, so 5 ms is safe.

## Training stages

1. **BC** on human ticks (inputs computed against the human's *own* lap: offsets ≈ 0) plus
   search-repair segments (inputs against the tracked lap). Class-weight rare keys (down, short taps).
2. **DAgger**, 3–5 rounds: roll out the policy from the V1 edit states, label visited states
   with short-horizon R4 search, retrain.
3. Optional: **RL fine-tuning** with the repair cost as reward (the GRTQC/TQC stack in this repo can
   be adapted), only if DAgger plateaus.

## Evaluation (pre-declared for when this runs)

- R5 = learned controller (optionally with a light search wrapper: best of K perturbations of
  its output over the segment).
- Same paired 193 edits, same verification, same no-edit control. Report finish rate and repair
  cost per section, paired against R3, R3b and R4.
- PASS: median repair cost ≤ 20 ms on finished section 1–7 edits with finish rate ≥ 30%.

## Risks

- **Precision:** a 1 ms timing difference matters in chaotic sections; a stochastic policy may
  add noise. Use argmax decisions and evaluate determinism.
- **Distribution shift remains:** DAgger addresses it, at the cost of search labelling.
- **Compute:** search labelling is expensive (≈ V1c cost per round); limit rounds by budget.
- **Overfitting to one track:** inputs are reference-relative, so the controller should transfer to
  Summer 1. Test it there.

## Paper role

If it works, this is the imitation-learning component of the paper, in a precise and testable role:
learned demonstration-relative control as the repair operator that extends search past
the chaos horizon. If it fails, the repair-cost ladder (R3 → R3b → R4 → R5) is still a
quantitative result.
