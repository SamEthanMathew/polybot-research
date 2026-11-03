# Critique of ARGO and ARGO-M (2026-11-03)

An adversarial review of [argo-sft-rl.md](argo-sft-rl.md) and
[mechanics-space-search.md](mechanics-space-search.md), written as a
reviewer would. Conclusion first: **the problem is worth researching, but the
proposals as written are too broad, partly mis-framed, and overstate their
novelty.** A narrower version (§6) has a good chance of producing a solid,
publishable result.

## 1. The framing problem: why learn a policy at all?

The task is one fixed start, one fixed track and deterministic physics. The answer
is **one input transcript**. That is a trajectory-optimisation (tool-assisted
speedrun) problem, and pure search with savestates is the natural tool. A policy
is only justified if it does one of these:

1. Makes search measurably more efficient (as a proposal prior or a value
   estimate), or
2. Amortises across many states or tracks (a general driver, few-shot on new
   tracks).

ARGO presents RL fine-tuning of a transformer as the main engine, but on a
single track nothing in it guarantees that learning beats spending the same
compute on search. A reviewer will ask: "Did the RL matter, or did the search?"
The proposal recognises this risk (§6 of ARGO) but the method is not designed
around answering it.

**Consequence:** the core scientific question should be stated as *does a
learned prior from human demonstrations make search for time-optimal control
more efficient, and by how much?* SFT+RL is one way to build that prior, not
the goal.

## 2. Novelty is weaker than claimed

| Claimed contribution | Closest existing work | Honest assessment |
| --- | --- | --- |
| Archive as teacher (improving off-policy guidance) | Expert Iteration (Anthony et al., 2017), AlphaZero (search improves policy, policy improves search), Go-Explore phase 2 (imitate archive trajectories), self-imitation learning | Substantially the ExIt/AlphaZero loop with an archive in place of a tree. LUFFY/BREAD-style anchoring is a variation, not a new principle. **Incremental.** |
| Gate-synchronised group advantages | Progress- and checkpoint-based rewards in racing RL (Linesight, GT Sophy); fixed-distance horizons; snapshot branching (BPO, SPROUT, Tree-GRPO) | Comparing siblings at a common spatial cut is sensible engineering. The "removes critic location bias" claim is overstated: the critic still has to rank different speeds and attitudes at the gate, which is exactly the hard part. **Minor.** |
| Event-token driving model | Behaviour transformers (BeTAIL), action chunking (ACT, Q-chunking), TAS input representations | Event tokens on a 1 ms grid fit this game well, but representation choice alone is not a contribution. **Minor.** |
| Mechanics-space QD (ARGO-M) | CVT-MAP-Elites, CMA-ME, AURORA, DCRL-MAP-Elites, HER | Application of known QD tools with domain descriptors. Physics-space steering via SPSA is the most original piece but has a validity problem (§4.1). **Incremental to moderate.** |
| Benchmark | Trackmania RL/TAS ecosystems, Gran Turismo | Genuinely valuable *if* it can be released, which is doubtful (§5). |

A reviewer will likely summarise ARGO as "ExIt + Go-Explore + GRPO with
racing-specific engineering". That is publishable only with very strong
empirical results or a crisp new finding.

The LLM post-training framing (SFT+RL, GRPO, LUFFY, BREAD) is fashionable,
but RL reviewers will map it back to AlphaZero/ExIt and Go-Explore. Leaning on
the LLM vocabulary risks looking like rebranding. Cite and frame against
ExIt/AlphaZero first.

## 3. Technical concerns with ARGO

1. **Gates impose the human route.** Gates and s-bins defined along a human
   centreline encode the human route topology. Any shortcut or route skip,
   the most valuable kind of exploit, bypasses the gates and is invisible or
   penalised. This directly contradicts the discovery goal. Use the game's own
   mandatory checkpoints as the only hard structure, and allow states far from
   the centreline.
2. **On-policy group RL over event tokens is high variance.** Discrete key, Δt
   and duration tokens at millisecond resolution make an enormous action
   space; policy-gradient signal from G siblings is noisy. Cheap simulation
   helps but GPU time for a transformer does not scale like CPU rollouts.
3. **Off-policy anchoring is fragile.** Elite trajectories come from search,
   not from π; their likelihood under π can be tiny, so importance weights
   explode or vanish. LUFFY's shaping was designed for LLM tokens whose experts
   are near the policy's support. Here the elite may be far outside it.
4. **SFT data is small and homogeneous on one track.** Fifty near-identical
   world-class laps (0.69 s spread) give little diversity. A transformer is
   overkill; posterior BC cannot invent coverage that is not in the data.
   Multi-track data helps but brings the release problem (§5).
5. **Precision mismatch.** The decisive differences are milliseconds of key
   timing. A learned stochastic policy is unlikely to be that precise; the last
   gains will come from local search (CMA-ES or bruteforce) regardless. ARGO
   should be explicitly *coarse policy, fine search*.
6. **Mixed methods may not beat SFT-then-RL.** The 2026 bug study
   (arXiv:2604.23747) found mixed-policy gains in LLMs vanished once
   implementation bugs were fixed. The same could happen here. That is a fine
   result to report, but the paper's main claim should not depend on it.
7. **Equal-compute comparisons are ill-defined.** Search uses CPU rollouts;
   learning uses GPU training plus rollouts. The paper must fix a compute
   metric (simulator ticks plus GPU-hours at a stated exchange rate) up front,
   or the comparison will be contested.

## 4. Technical concerns with ARGO-M

1. **SPSA steering assumes smoothness that is absent where it matters.** Inputs
   are binary toggles on a 1 ms grid; contact, landing and wall events make
   the gate state a discontinuous function of timing. Finite-difference
   Jacobians are meaningful on straights and in smooth grip driving, and
   close to meaningless in air and contact sections, where most gains are
   expected. This needs an explicit validity test (local linear-prediction error
   per section) before relying on it.
2. **The mechanics graph will be dominated by stitching error.** Edges start
   from exact states; cells contain many states. In chaotic sections the
   planned-vs-verified gap may be as large as the gains being sought, and
   "repair by local search" then collapses back into ordinary archive search.
   Likely low value relative to its complexity.
3. **The descriptor-conditioned policy may not hit targets precisely enough.**
   Target-hitting error at a gate (speed, slip, attitude) could exceed the
   differences that separate good from great. Search in target space may then
   find "plans" the policy cannot execute.
4. **Forty dimensions, three descriptor families, seven optimisers and a bandit
   is too many moving parts.** Each needs tuning; ablations multiply. The
   result risks being unattributable: if it works, nobody can tell why.
5. **The interesting hypothesis is good and testable**: that slower-but-different
   stepping stones end up in the best lap. That should be kept and made central
   (§6).

## 5. Practical and ethical blockers

- **Everything depends on Phase 0** (headless physics with exact savestates).
  This is unproven. If it fails, search capacity drops by orders of magnitude and
  most of both proposals is infeasible.
- **Release and permission.** PolyTrack is proprietary. The physics WASM,
  tracks and recordings cannot be redistributed, and the leaderboard API is
  origin-locked. A benchmark that others must reconstruct from a commercial
  game's client, under unclear terms, will be weak at a datasets track and
  risky to publish without the developer's written permission. **Contact
  Kodub before investing in the benchmark angle.**
- **Moving target.** A game update changes track IDs and possibly physics,
  breaking reproducibility. Pinning 0.6.3 helps only while it remains
  downloadable.
- **Ceiling uncertainty.** If simple bruteforce beats the world record by a large
  margin quickly (common in Trackmania TAS), "beats WR" stops being impressive
  and method differences may be small. Deterministic evaluation makes small
  differences measurable, but search randomness still needs multiple seeds and
  confidence intervals.

## 6. Is it worth researching? Yes, if refocused

What is genuinely valuable and achievable:

1. **Infrastructure (Phase 0–1):** exact headless simulation, savestates, a
   fidelity oracle from human recordings, and mechanics analysis. Low novelty
   but high leverage, and needed for everything else.
2. **One crisp empirical paper.** Suggested question:
   *For time-optimal control in a deterministic simulator with exact human
   demonstrations, how much do (a) diversity-preserving archives and (b)
   demonstration-trained proposal models improve search efficiency over
   TAS-style bruteforce, and do slower stepping stones contribute to the best
   solutions?*
   - Arms at a fixed compute metric: bruteforce from the WR; bruteforce with
     human-run splicing; time-indexed QD archive (TRACE core); archive plus a BC
     proposer; archive plus an ExIt-updated proposer.
   - Measurements: improvement per simulator-hour with seeds and confidence intervals;
     stepping-stone attribution (fraction of the best lap traced to initially
     slower archive entries); mechanics discovered.
   - This is falsifiable, cheap relative to ARGO, and each arm is simple enough
     to attribute effects.
3. **Mechanics discovery as a secondary contribution:** measured effects of
   air control, key overlaps, landing attitude and any anomalies, with
   reproducers. Interesting to the community even without novelty claims.

What to defer or drop:

| Component | Recommendation | Reason |
| --- | --- | --- |
| GRPO fine-tuning of a transformer (ARGO core RL) | **Defer** until a BC/ExIt proposer is shown to help search | Expensive, high variance, unclear benefit on one track |
| Gate-synchronised advantages | **Keep as an implementation detail**, with checkpoint-based gates | Sensible, not a headline |
| Archive-as-teacher anchoring | **Reframe as ExIt** with an archive; test LUFFY-style anchoring only as an ablation | Novelty claim not defensible as stated |
| Event tokens | **Keep** (practical) | Fits the data |
| SPSA physics-space steering | **Pilot only**, with a smoothness validity test per section | Likely invalid in contact/air sections |
| Mechanics graph + DP | **Drop** for now | Stitching error likely dominates |
| Descriptor-conditioned policy (ARGO-M core) | **Defer to a second paper** | Precision risk; depends on everything above |
| 17-track benchmark | **Only with developer permission** | Release and terms risks |

## 7. Decision points

1. **After Phase 0:** if exact headless replay or savestates fail, stop ARGO and
   ARGO-M entirely; keep bridge-based section bruteforce and mechanics analysis.
2. **After Phase 2 (bruteforce):** if bruteforce gains are large and still
   rising, the learning question has headroom. If they saturate within minutes,
   report the WR-gap result and reconsider whether learned priors can matter.
3. **After the archive-vs-bruteforce comparison:** if the archive does not beat
   bruteforce per simulator-hour, the QD premise fails on this task. Write it up
   as a negative result and do not build ARGO.
4. **After the BC/ExIt proposer test:** only if the proposer improves search
   efficiency is the full ARGO RL loop worth building.

## 8. Bottom line

- **Does it make sense?** The direction does: exact demonstrations, deterministic
  savestates and a verifiable objective form a rare, clean testbed for imitation
  plus search. The specific ARGO/ARGO-M designs are over-engineered for the
  question and claim more novelty than they have.
- **Is it worth researching?** Yes, as a staged programme with kill criteria,
  starting with the headless simulator and a focused search-efficiency study.
  The full ARGO-M system should be earned by results from the simpler stages,
  not built up front.
