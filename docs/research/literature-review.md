# Literature review: imitation, exploration and search for time-optimal driving

Surveyed 2026-11-03. Each entry says what we take from it. Dates and claims are
from the papers' abstracts or project pages; verify details before relying on
them.

## Closest prior systems

**Linesight (Trackmania RL, 2023–2024).** IQN (distributional value learning)
agents trained on Trackmania Nations Forever with game instances running much
faster than real time. In May 2024 it beat 10 of 12 world records on official
campaign tracks. Exploration comes partly from randomly sampled quantiles at
each decision. *Take:* distributional critics and fast parallel simulation can
reach WR level in a deterministic racing game; reference-line progress
is an effective dense signal. [project](https://github.com/Linesight-RL/linesight),
[docs](https://linesight-rl.github.io/linesight/build/html/)

**TMInterface bruteforce (Trackmania TAS).** Local search from a base replay:
randomly perturb a fraction of inputs (timings and steering) inside a
modification window, evaluate a goal (finish time, reaching a trigger, or
speed/distance at a point) inside a separate evaluation window, and accept
improvements. Practitioners keep modification windows short (a few seconds)
because of the butterfly effect, and stress that a good base run matters most.
It finds local optima. *Take:* this is the baseline search operator, and the
separate modify/evaluate windows are essential.
[bruteforce intuition](https://sai-moen.github.io/TMInterface-AS-SaiMoen/blog/bf_intuition/),
[wiki](https://www.trackmania.wiki/wiki/Bruteforce)

**Gran Turismo Sophy (Sony AI, 2022–2025).** Model-free deep RL reaching
superhuman racing; 2025 follow-ups cover vision-based agents and LLM-generated
reward design. *Take:* time-optimal driving is learnable with dense progress
rewards; reward design is a major lever.
[Sony AI](https://ai.sony/blog/gran-turismo-sophy-five-years-on-from-nature-cover-to-open-frontier),
[vision agent](https://arxiv.org/abs/2406.12563),
[automated reward design](https://arxiv.org/abs/2511.02094)

## Exploration by returning to states

**Go-Explore (Ecoffet et al., 2019/2021).** Archive visited states as cells,
return to promising cells without exploring (by restoring a savestate in
deterministic simulators), explore from there, then robustify the best
trajectories with imitation. *Take:* the overall loop; our simulator is
deterministic and supports savestates, which is the setting where Go-Explore
is strongest. [arXiv:1901.10995](https://arxiv.org/abs/1901.10995),
[First return, then explore](https://arxiv.org/abs/2004.12919)

**Intelligent Go-Explore (Lu, Hu, Clune; ICLR 2025).** Replaces hand-made
cell and selection heuristics with foundation-model judgements of
"interestingness". *Take:* a learned or model-based judgement for which cells
to expand. We plan a learned critic and uncertainty signal rather than an LLM,
but an LLM-assisted anomaly review is an optional extension.
[arXiv:2405.15143](https://arxiv.org/abs/2405.15143)

**Uncertainty Guided Tree Search (Mhammedi & Cohan, 2026).** Decouples
exploration from policy optimisation: an uncertainty-guided tree search in the
style of Go-With-The-Winners explores, then supervised backward learning turns
discovered trajectories into policies. Reports about 10x more efficient exploration
than intrinsic-motivation baselines and state of the art on Montezuma,
Pitfall and Venture. *Take:* explore with search first, learn second; use
uncertainty to allocate search. [arXiv:2603.22273](https://arxiv.org/abs/2603.22273)

**Learning Montezuma's Revenge from a single demonstration (Salimans & Chen,
2018); Reverse Forward Curriculum (Tao et al., ICLR 2024); DemoStart (DeepMind,
2024).** Reset episodes to demonstration states, starting near the end and
moving the start backwards as the agent succeeds. *Take:* backward curricula
along human runs for the closed-loop policy, and per-section optimisation.
[arXiv:1812.03381](https://arxiv.org/abs/1812.03381),
[arXiv:2405.03379](https://arxiv.org/abs/2405.03379),
[arXiv:2409.06613](https://arxiv.org/abs/2409.06613)

**Bidirectional Voronoi-biased Exploration Curriculum (Pfammatter et al.,
2026).** Grows start states outward from the goal and goals outward from the
start simultaneously, biased toward unexplored regions. *Take:* cell selection
should be biased toward under-covered regions of the descriptor space,
from both ends of a section. [arXiv:2610.03395](https://arxiv.org/abs/2610.03395)

## Learning from demonstrations, then RL

**RLPD / IBRL and Rainbow-DemoRL (Bhatt, Chou, Atanasov, 2026).** A systematic
comparison found that directly reusing demonstration transitions in the replay
buffer and initialising with behaviour cloning beat more complex offline-RL
pretraining for online sample efficiency. *Take:* keep imitation simple:
behaviour-cloning initialisation plus demonstrations in replay (symmetric
sampling), not elaborate offline RL.
[arXiv:2603.27400](https://arxiv.org/abs/2603.27400)

**Q-chunking: RL with action chunking (Li, Zhou, Levine; NeurIPS 2025).** Treat a
chunk of h future actions as one action for both actor and critic. This
gives temporally coherent exploration seeded by offline data and unbiased n-step
backups. Adaptive-chunk follow-ups appeared in 2026. *Take:* the policy and critic
should act in chunks; chunks map naturally onto TAS-style input segments.
[arXiv:2507.07969](https://arxiv.org/abs/2507.07969),
[adaptive Q-chunking](https://arxiv.org/abs/2605.05544)

**Diffusion and flow policies with RL fine-tuning (DPPO and successors,
2024–2026).** Expressive generative policies trained by behaviour cloning, then improved
with RL; the multimodality helps represent different human lines. *Take:* a
generative chunk proposer can capture the several distinct strategies in the
top-50 runs. Candidates: D²PPO [arXiv:2508.02644](https://arxiv.org/abs/2508.02644),
DIPOLE [arXiv:2601.00898](https://arxiv.org/abs/2601.00898).

**SAILOR: robust imitation via learning to search (2025).** Learns a world
model and a reward model from demonstrations and plans at test time to match
expert outcomes and recover from mistakes; beats behaviour-cloned diffusion
policies. *Take:* imitation plus search beats imitation alone; we have the true
simulator, so no learned world model is needed for search.
[arXiv:2506.05294](https://arxiv.org/abs/2506.05294)

## Search with learned guidance

**TD-MPC2 and successors.** MPPI/CEM planning over short horizons with a
learned terminal value and a policy prior that seeds part of the samples.
*Take:* short-horizon sampling with a learned value at the leaves is how a
window-limited search can still optimise whole-lap time.
[arXiv:2310.16828](https://arxiv.org/abs/2310.16828),
[BMPC](https://arxiv.org/abs/2503.18871)

**Sampled / Gumbel MuZero, EfficientZero V2, Iterative Gumbel Planning (2021–2026).**
Planning as a policy-improvement operator with sampled candidate actions;
IGP uses a factorised categorical policy aligned with search candidates to
avoid projection error when distilling search into a policy. *Take:* our
proposal model should output discrete events (key, offset, duration), which
aligns policy support with search candidates; expert iteration distils search
results back into the proposer.
[EfficientZero V2](https://arxiv.org/abs/2403.00564),
[IGP](https://arxiv.org/abs/2611.02236)

## Quality-diversity

**MAP-Elites, PGA-MAP-Elites, DCRL-MAP-Elites.** Keep the best solution per
behaviour-descriptor cell; gradient-informed variation operators speed this up.
*Take:* the archive should keep diverse elites per track section (different
lines, speeds, air attitudes), not only the single fastest, because a slower
entry can enable a faster exit or later shortcut.
[PGA-MAP-Elites](https://dl.acm.org/doi/10.1145/3449639.3459304),
[DCRL-MAP-Elites](https://dl.acm.org/doi/10.1145/3696426)

## Classical racing-line optimisation

**Minimum-time / minimum-curvature trajectory optimisation (TUM FTM and
others).** Optimal control over a known vehicle model. *Take:* useful only as an
initial line on flat sections; the Bullet raycast vehicle, jumps and air
control make an analytic model impractical, so sampling against the true
simulator is preferred. [TUMFTM](https://github.com/TUMFTM/global_racetrajectory_optimization)

## Gaps in the literature, where TRACE is new

No surveyed work combines (1) exact human demonstrations from a leaderboard,
(2) a deterministic savestate simulator, (3) a time-indexed quality-diversity
archive, (4) event-based action-chunk proposals distilled by expert iteration,
and (5) explicit discovery of physics exploits as new search operators, aimed at
**minimum time** rather than task success. Go-Explore and UGTS address sparse
reward (reaching states), while TAS bruteforce has no learning. Linesight and GT Sophy
learn but do not exploit savestates or human transcripts. The combination and
the time-indexed archive objective are the research contribution.

## SFT + RL (added 2026-11-03)

Detailed in [argo-sft-rl.md](argo-sft-rl.md) §1. Key sources:
[SFT Memorizes, RL Generalizes](https://arxiv.org/abs/2501.17161),
[Posterior Behavioral Cloning](https://arxiv.org/abs/2512.16911),
[LUFFY](https://arxiv.org/abs/2504.14945),
[BREAD](https://arxiv.org/abs/2506.17211),
[SRFT](https://arxiv.org/abs/2506.19767),
[UFT](https://arxiv.org/abs/2505.16984),
[SFT-then-RL outperforms mixed-policy methods](https://arxiv.org/abs/2604.23747),
[GRPO in classical RL](https://arxiv.org/abs/2511.03527),
[GR2PO](https://arxiv.org/abs/2609.19850),
[Branching Policy Optimization](https://arxiv.org/abs/2607.14171),
[SPROUT](https://arxiv.org/abs/2610.14405),
[BeTAIL](https://arxiv.org/abs/2402.14194),
[DeltaZero (Trackmania)](https://github.com/cheatoskar/DeltaZero).

Correction to the "gaps" section above: snapshot-and-branch group RL is
established for LLM agents (BPO, SPROUT), and headless-physics BC + PPO exists
for Trackmania (DeltaZero). Novelty must come from archive-as-teacher guidance,
gate-synchronised advantages, exact millisecond demonstrations and the
benchmark, not from branching on savestates itself.
