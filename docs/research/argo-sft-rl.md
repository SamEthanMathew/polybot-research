# ARGO: combining SFT and RL for time-optimal control (publication proposal)

Status: proposal, 2026-11-03. Builds on the TRACE infrastructure
([trace-architecture.md](trace-architecture.md)): headless savestate simulator,
time-indexed archive and time-to-go critic. Nothing here is implemented.

## 1. Does SFT + RL help? What the evidence says

The question has been studied most heavily in LLM post-training since 2025.
Those results transfer unusually well here, because a lap time is a *verifiable
reward* (exact, cheap and ungameable once replayed), like a checked maths answer.

| Finding | Source | Consequence for us |
| --- | --- | --- |
| SFT (behaviour cloning) stabilises and formats behaviour; RL on outcome reward generalises beyond the demonstrations | Chu et al., *SFT Memorizes, RL Generalizes*, ICML 2025 | Use both: SFT for a competent prior, RL to exceed humans |
| Plain BC loses coverage of the demonstrator's alternatives, which starves RL fine-tuning; modelling the posterior over demonstrator actions fixes it | Wagenmaker et al., *Posterior Behavioral Cloning*, 2025 | Pretrain a broad (posterior/ensemble) proposer, not a sharp one |
| Mixing expert traces into on-policy groups (LUFFY), or inserting expert prefixes when all rollouts fail (BREAD), solves problems that SFT-then-RL cannot and trains about 3x faster | LUFFY (NeurIPS 2025); BREAD (NeurIPS 2025); SRFT, UFT, ReLIFT (2025) | Anchor rollouts on expert prefixes and include expert members in groups |
| With implementation bugs fixed (dropped micro-batches in gradient accumulation), **SFT-then-RL beat the mixed-policy methods** on maths reasoning | Limozin et al., 2026 (arXiv:2604.23747) | A strong, correctly implemented SFT-then-RL baseline is mandatory; mixed methods must win on our task, not by assumption |
| Critic-free GRPO underperforms PPO on long-horizon control; smaller, same-state groups work better | de Oliveira et al., 2025 (arXiv:2511.03527) | Keep horizons short (start from savestates) and keep a critic for bootstrapping |
| Snapshot-and-branch RL (fork K actions from saved sandbox states, compare siblings) improves long-horizon agent RL | BPO (2026), SPROUT (2026), Tree-GRPO (2025) | Branching from savestates is established for LLM agents; our novelty must lie elsewhere (§3) |
| Imitation from human racing replays then online fine-tuning works in racing games | BeTAIL (GT Sport, 2024); DeltaZero (Trackmania, headless physics + BC + PPO) | Confirms feasibility; neither uses an improving archive teacher or exact millisecond demonstrations |

**Answer:** yes, SFT and RL together should beat either alone, provided (a)
the SFT prior keeps coverage, (b) RL horizons are short and comparisons are
fair, and (c) the "expert" can keep improving past the human demonstrations.
Existing recipes satisfy (a)–(b) in parts; none satisfies (c). That gap is
where we aim the paper.

## 2. The method: ARGO

**A**rchive-guided **R**elative **G**ate **O**ptimization.

### 2.1 Policy: a driving event model

- Decoder-only transformer over an interleaved token stream: *state tokens*
  (compressed physics state every k ms: car-relative velocity, attitude,
  contacts, track coordinates, lookahead) and *event tokens* (key, Δt,
  duration) on the 1 ms grid. Overlapping keys (up+down, H1) are ordinary
  events.
- Leaderboard recordings contain only inputs; **state tokens come from
  replaying them in the headless simulator** (simulator-grounded
  tokenisation). One forward pass proposes a chunk of events (100–1500 ms).
- SFT corpus: the top-k exact human laps per official track (17 tracks; 1.6M
  entries exist on Summer 5 alone, so the corpus is limited only by polite
  export pacing). Train as PostBC: an ensemble or posterior head so samples
  cover the different human lines.

### 2.2 Prompts are savestates

A "prompt" is a savestate drawn from the TRACE archive (cell selection by
estimated total time, critic uncertainty, visit count and human time-loss
spread). The curriculum starts with cells near the finish and moves backward
(Salimans & Chen), but cell selection, not a fixed schedule, controls it.

### 2.3 Gate-synchronised group advantages (new)

For a prompt state `s` in section `j`, sample G event chunks from π and roll
each until it crosses a fixed downstream **gate** (a plane across the track, at
distance Δ past the chunk window), or until a budget runs out.

- Siblings that reach the gate are compared by **exact gate arrival time**
  plus the critic at the gate: `R_i = −(t_i + V̂(x_i^gate))`. Every sibling is
  evaluated at the same location, so the critic only has to rank *states at one
  place*, which removes most of its location bias (a control-variate effect).
- Siblings that crash or miss the gate get `R_i = −(t_budget + V̂(x_i^end))`,
  with the ensemble upper quantile penalising uncertainty.
- Advantages are group-normalised as in GRPO: `A_i = (R_i − mean R) / std R`.
- Short horizon and exact same-state siblings address the documented
  long-horizon weakness of critic-free GRPO without discarding the critic.

### 2.4 Archive-as-teacher off-policy anchoring (new)

- Each group also contains the cell's **incumbent elite** continuation `e`
  (human or previously discovered). It enters the advantage computation as an
  off-policy member with regularised importance weighting (LUFFY-style policy
  shaping). When on-policy siblings beat it, they become the new elite: **the
  teacher improves during training**, unlike the fixed experts in LUFFY,
  BREAD and SRFT.
- If no sibling beats the incumbent, **branch from an anchor** (BREAD for
  control): replay the elite's first `k` events, then sample. `k` adapts per
  cell (grow on failure, shrink on success), which unifies BREAD's adaptive hints
  with a backward curriculum *within* each section.

### 2.5 Objective

```
L(θ) = L_group(on-policy siblings + anchored elite; clipped ratio, A_i)
     + λ_t · NLL_θ(chunks from archive elites ∪ human laps)      # SFT term
     + β · KL(π_θ || π_SFT)                                      # optional
```

`λ_t` follows SRFT-style entropy-aware weighting: more SFT when policy entropy
on elite chunks is high (the teacher's behaviour is not yet absorbed), less
when the RL term dominates. A separate group-normalised **novelty channel**
(kNN distance in physics-event space, TRACE §2.6) gives a second advantage
stream. Its weight anneals, so exploit discovery is rewarded without
corrupting the time objective.

### 2.6 Closing the loop

```
pretrain π on human laps (PostBC), fit V̂ on human laps
loop:
    prompts ← select cells from archive
    for each prompt (parallel on sim farm):
        group ← G samples from π  (+ anchored branches if needed)
        roll to gate; offer all visited states to archive (TRACE)
        compute gate-synchronised advantages (+ elite member)
    update π with L(θ); refit V̂ on new complete laps and gate data
    periodically: full-lap test-time search with π proposals + V̂ leaves
                  → verify best transcript from t=0 → archive
```

Search improves the archive. The archive improves the teacher, the teacher
improves π through anchoring and the SFT term, and π improves search proposals.
This is expert iteration in which the expert starts as the human leaderboard and
becomes superhuman.

### 2.7 Test-time compute

At inference, ARGO runs chunk-level beam or best-of-N search with π as proposer and
V̂ as leaf evaluator (TRACE operators included). Reporting lap time as a
function of test-time compute, at several training-compute budgets, is a
headline result ("test-time scaling for time trials").

### 2.8 Mechanics-space extension (ARGO-M)

[mechanics-space-search.md](mechanics-space-search.md) §7 makes the policy
descriptor-conditioned (hindsight-relabelled target mechanic state at the next
gate), moves the outer search from event timings to gate targets, adds
random-direction groups, and turns the novelty channel into a per-mechanic vector.

## 3. Claimed novelty (to defend in review)

1. **Archive-as-teacher**: off-policy guidance and expert prefixes drawn from a
   quality-diversity archive that improves during training, instead of a fixed
   expert. Bridges Go-Explore (search) and LUFFY/BREAD (SFT+RL).
2. **Gate-synchronised group advantages**: exact same-state siblings compared
   at a common spatial gate, with a critic only at the gate. Gives a short-horizon,
   low-bias advantage for minimum-time objectives. BPO/SPROUT branch on
   snapshots but compare terminal returns; they do not synchronise at a gate.
3. **Simulator-grounded event tokenisation** of exact human inputs, at
   millisecond precision, with key overlaps as first-class actions.
4. **Search in mechanics space**: a descriptor-conditioned policy realises
   gate targets chosen by randomised quality-diversity search, with SPSA
   physics-space steering and a verified mechanics graph (ARGO-M).
5. **Benchmark**: deterministic time-trial tasks with exact expert
   demonstrations and verified world records across 17 tracks. Human skill is
   measured to the millisecond, a rare setting for comparing SFT, RL and search
   against true experts.

Expected reviewer objection: "a combination of known pieces". The answer is
ablations showing each new piece matters (§4), plus the benchmark.

## 4. Experimental plan for the paper

**Tasks.** All 17 official 0.6.3 tracks. Main result: per-track best verified
lap vs world record. Generalisation: train on 14, evaluate few-shot on 3 held
out.

**Baselines (equal simulator steps and GPU hours):**
1. BC / PostBC only (+ best-of-N at test time)
2. SFT-then-RL (BC init, then PPO/GRPO), implemented carefully; check the
   gradient-accumulation bug class reported in arXiv:2604.23747
3. RLPD-style off-policy RL with demonstrations in replay (TQC/GRTQC from this repo)
4. From-scratch distributional RL (Linesight-style IQN)
5. LUFFY / BREAD with a fixed human expert, same savestate prompts
6. BPO-style snapshot branching without archive or gates
7. TMInterface-style bruteforce from the world-record run
8. TRACE search only (no learning)

**Ablations:** gate synchronisation vs terminal-return grouping vs critic-only;
archive teacher vs fixed human teacher; adaptive anchor length vs fixed vs none;
event tokens vs fixed 10/30 ms actions; PostBC vs BC init; novelty channel on or off;
SFT weight schedule; group size G; chunk length.

**Metrics:** best verified lap (in-browser replay), gap to WR, fraction of
tracks beaten, improvement per simulator-hour, test-time scaling curves,
critic calibration, mechanics discovered (with reproducers).

## 5. Publication logistics

- **Venue**: NeurIPS / ICLR / ICML main track for the method; the benchmark could
  go to a datasets-and-benchmarks track separately. RLC is an alternative.
- **Permission and ethics**: contact the game's developer (Kodub) before
  publishing. Never submit to leaderboards. Do not redistribute game code or
  WASM; release tools that fetch from the official client locally. Release
  leaderboard entry IDs and fetch scripts rather than raw recordings; anonymise
  nicknames.
- **Reproducibility**: pin game version and file hashes; publish fidelity
  logs (all human runs reproduced exactly) and transcripts of reported times.
- **Rough timeline** (after TRACE phase 0 passes): data and SFT corpus 2–3 weeks;
  ARGO core 4–6 weeks; Summer 5 results and ablations 4 weeks; 17-track
  benchmark and write-up 4–6 weeks.

## 6. Risks specific to ARGO

| Risk | Mitigation |
| --- | --- |
| Gains come from search, not learning | Report test-time compute separately; compare at zero test-time search |
| Mixed-policy gains are implementation artefacts (as in arXiv:2604.23747) | Shared training code for all methods; gradient-accumulation unit tests; strong SFT-then-RL baseline |
| Critic at the gate is exploited | Exact times dominate; ensemble upper quantile; periodic full-lap verification |
| Transformer too slow for millions of rollouts | Proposer runs once per chunk (not per tick); batch across farm; distil to a small model for search |
| Game update invalidates results | Pin 0.6.3; release fetch-by-hash tooling |
