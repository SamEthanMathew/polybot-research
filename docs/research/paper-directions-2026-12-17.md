# When should search depart from a fast demonstration?

**Paper directions · 17 December 2026 · Based on `chaos-horizon` at `81522d3` and the completed local runs**

I would write a controlled study of improving an existing tool-assisted speedrun (TAS). The central question is **when a fast reference lap helps search and when following it too closely costs time**. We have two ways to ask it. Do early edits survive if we keep replaying the original inputs? Once we re-plan the rest of the lap, how strongly should we reward returning to the original line?

The most telling comparison is Winter 5 and Desert 1. On Winter 5, relaxing the score near the current reference cut the median fraction of finished passes from 80% to 12%, yet the best verified lap was faster in all five pairs. On Desert 1 the same change cut that fraction from 88% to 18% and lost all five pairs. These are descriptive comparisons from the [completed experiment](mech-eval-report.md). They show why a paper about optimising **the best result within a budget** should measure both how often search finishes and what it gains when it does.

![Search can finish fewer passes and either gain or lose time, depending on the track](figures/mech-scoring.png)

## What the branches contribute

I compared the local heads with both remotes. All seven heads on `origin` match the local history. Upstream has only `main`. At review time the three local experiment worktrees were clean and their tips are ancestors of `chaos-horizon`. Branches here are mostly milestones in one programme.

| Branch and tip | What to carry into the paper |
|---|---|
| `main` · `c1065e9` | Inherited PolyBot trains TQC, GRTQC and PPO driving policies via a browser bridge. The training, replay and GUI work explains the infrastructure. Training a Summer 1 driver serves a different goal from improving a fixed sequence of inputs. |
| `research-setup` · `e263e4a` | Leaderboard data access, recording provenance and the shift to time trials. Keep human data anonymous. |
| `phase0-headless-sim` · `39a1997` | [Engine and savestates](../../tools/polysim/polysim.mjs). Exact finish frame on 50/50 Summer 5 human laps. Later, 37/37 public TAS laps over 17 tracks. The mod bridge failed the same fidelity standard. |
| `phase1-mechanics` · `91794aa` | [Tick-level mechanics, splits and racing lines](phase1-mechanics.md). Air control, landings and alternate lines give physical events for a follow-up study. |
| `phase2-bruteforce` · `3a7a580` | [Open-loop baseline](../../tools/polysim/bruteforce.mjs) and section splicing. The method edits an input window, restores a savestate and replays the original suffix. |
| `phase3-pilots` · `0c801f5` | Repair pilots, [receding-horizon search](../../tools/polysim/search_m1.mjs), offline and online rankers and negative controls. M1 evaluates each one-second segment with three more seconds of lookahead, then commits the segment. With equal ticks it beat the open-loop baseline in 10/10 Summer 5 pairs, median +39 ms [35, 49]. |
| `component-b` · `27b8ab1` and `e2-prep` · `ea2eae8` | The line archive's initial advantage failed on extension to ten pairs. Retuning the baseline for small edits still left M1 ahead 5/5 on Summer 5. |
| `m1-sigma` · `b0360d8` | Allocating candidates by sensitivity with profiling charged produced 2 wins, 7 losses and 1 tie against uniform M1 on Summer 5. |
| `chaos-horizon` · `81522d3` | [Perturbation measurements](../../tools/score_sensitivity.py), multi-track transfer, a benchmark with achievable reference times, [proposal and terminal score controls](../../tools/polysim/search_g1.mjs), [paper draft](../paper/draft.md) and the 160-job mechanism study. |

### Evidence to lead with

- **Determinism and sensitivity coexist.** In the first five sections of the Summer 5 human base lap, 16,780 sampled edits changed the input sequence. Of those, 1,208 finished within the rollout limits, all at the original time. Zero produced a different finish time. This corrects the ambiguous denominator in earlier prose. It says nothing about all possible edits.
- **Measurement and prediction came apart.** The first two-second window averaging at least 5% changed-time finishes occurred with 5.4–11.8 s remaining across the profiles. The statistic was devised after inspecting Summer 5. Its frozen location criterion passed on four other tracks, but its accepted-edit prediction passed on only one. Similarly, M1 passed its superiority rule on only one of four additional tracks. Avoid universal claims about chaos or re-planning.
- **The new controls matter.** The initial pulse result was 17/25 versus M1. On fresh seeds pulse beat a random edit control with matched key probabilities, yet did not establish an advantage over coloured noise or a solid block. Changing the terminal score improved 18/25 pairs in S2 and 19/25 in the new round. Multiple stored laps beat the current-reference-only score in 12/25. The [full comparison table](mech-eval-report.md) preserves the original decision rules and the track-level uncertainty.
- **Learning had a real negative result.** The distilled ranker found the best short-window candidate in its top 16 about 47% of the time against 12.5% by chance. Removing state was competitive. Online, the state-conditioned ranker lost all five original pairs and failed at both smaller candidate counts. The [training labels](../../tools/phase4_ranker.py) are relative window scores. A better local ranking need not yield a better final lap. These tests concern this ranker, operator family and scoring rule.

## What similar work already does

This is a targeted literature review of seeded speedrunning, planning, racing and contact dynamics. The projects and manuals supply practitioner baselines. The papers supply comparisons and mechanisms. Priority claims would require a broader systematic review.

| Closest work and what it establishes | Consequence for this paper |
|---|---|
| The [PolyTAS project](https://github.com/nickita-khylkouski/polytrack-tas) already checks recordings in the game engine. [TMInterface's manual](https://donadigo.com/tminterface/what-is-bf) describes mutating a replay and restoring earlier states. [JaffarPlus](https://github.com/ToolAssisted-run/jaffarPlus) implements parallel TAS optimisation. | Credit practitioner work explicitly. Our contribution is measuring those choices with frozen starts, budgets, counterfactual edits and replay audits. |
| [SpeedrunBench, §5.2](https://arxiv.org/pdf/2610.08076#page=9) already evaluates improving and merging near-optimal traces. [Groß et al.](https://arxiv.org/abs/2106.01182) study route selection. [OfflineMania](https://arxiv.org/abs/2407.09415) benchmarks learning from racing datasets. | Seeded improvement itself has precedent. Here search gets one slower recording, the evaluator reserves the faster target, and we compare search decisions at equal simulator ticks. There is no need to infer an optimal route or train a reusable driver. |
| [Gaina et al.](https://arxiv.org/abs/2003.12331) study rolling-horizon evolution in games. [Liu et al.](https://www.cs.ubc.ca/~van/papers/2010-TOG-sampControl/2010-TOG-samcon.pdf) sample forward simulations to reconstruct control under contact. | Place M1 near these methods. The measured consequence of committing a segment and revising the suffix is more interesting than the search loop alone. |
| [Chung and Pollard](https://www.ri.cmu.edu/app/uploads/2017/12/ChungCAVW2016.pdf) study predictability under small changes in contact simulators including Bullet. [Georgiev et al.](https://proceedings.mlr.press/v235/georgiev24a.html) shorten gradient horizons near stiff dynamics. | Our quantity is behavioural survival under discrete input edits, termination limits and a specific replay policy. The measured slope of log distance is insufficient to identify a Lyapunov exponent or prove chaos. |
| [iCEM](https://proceedings.mlr.press/v155/pinneri21a.html) uses temporal correlation and memory. [Low Frequency Sampling in MPPI](https://arxiv.org/abs/2404.03094) changes the spectrum of perturbations. [Nam et al.](https://arxiv.org/abs/2601.21027) use wavelets and Bayesian optimisation for full racing trajectories. | A good control preserves input bandwidth or average duty. Our Brownian edit is one comparison inside G1. It does not implement the complete iCEM or MPPI planners. |
| [Rosolia and Borrelli](https://arxiv.org/abs/1901.08184) build terminal sets and costs from previous laps. [Liniger et al.](https://arxiv.org/abs/1711.07300) optimise track progress. [Zone tracking in economic MPC, §4](https://skoge.folk.ntnu.no/prost/proceedings/adchem-2021/ADCHEM20/0030_FI.pdf) allows the tracking cost to vanish inside a region. | S2 combines a stored time estimate with freedom to move near a trajectory. The single-lap control makes zone tracking a serious alternative explanation. A nearest-neighbour match gives no recursive feasibility or safety guarantee. |
| [Song et al.](https://arxiv.org/abs/2310.10943) isolate the role of tracking versus a task-level objective in drone racing. | This is the best framing for a causal extension. Can a tracking penalty impede improvement even with an exact simulator and the same search algorithm? Our test would remove model error as an explanation. |
| [Sacks and Boots](https://proceedings.mlr.press/v205/sacks23a.html) learn sampling distributions for MPC. [Generative Models From and For Sampling-Based MPC](https://arxiv.org/abs/2510.14643) learns proposals from planner outputs. | Revisit learning only if there is evidence that ranking the existing candidate set by a better target would change outcomes. Learning a distribution and reranking a finite pool are distinct interventions. |

## Ranked directions

### 1. Write the controlled study now

**Working title** — *Improving a Fast Replay Under a Fixed Simulation Budget*

The contribution is a reproducible way to distinguish three failure modes. An input edit may fail when followed by the old suffix. The sampler may rarely propose a useful change. A short-window score may reject a promising departure. The current experiments directly measure the first, compare interventions on the second and third, and leave their detailed causes open.

Use the five frozen base/target pairs as a test of improvement under a known opportunity. Their gaps are 100–186 ms. Keep absolute paired millisecond effects primary. Show the gap fraction uncapped. One Desert 1 run recovered 135 ms against a frozen 130 ms gap. Separate track coverage for fidelity (17), method comparisons (5) and the ten-seed human-base result (1).

**First paper figures.** Show edit survival and accepted changes by section on the same axis, best verified time versus ticks, then the paired time and completion plot above. Put the other failed gates in a compact table. Use the [draft](../paper/draft.md) as source material and shorten the historical narrative. IEEE Conference on Games or AIIDE would fit this audience. This route needs no new search queue.

**What could weaken it?** A reviewer could reasonably ask if the results are specific to these starts or an artefact of tuning on Summer 5. Present it as a controlled case study. Add direction 2 if a stronger causal paper is the goal.

### 2. Isolate the cost of tracking, then test transfer

**Hypothesis.** Penalising small deviations from a reference suppresses useful alternatives on some tracks. Currently a 10 cm deviation costs 10 ms and a 2° heading error another 10 ms. Either is comparable with many observed improvements. That scale motivates the test. It does not establish the mechanism.

**First, isolate one change.** Keep the normal ±4 s nearest-position match, progress, speed deficit, finish handling, fallback, lookahead and proposal stream fixed. Set only the distance and heading terms to zero when that same matched row is within 2 m and 30°. The existing `tube` method changes how a row is found too. It scans the whole lap after filtering by heading. Reusing it would leave the central question unresolved.

**Low-cost diagnostic.** On the five development tracks, score identical candidate pools both ways at fixed savestates. At disagreements, continue each winner under the same downstream planner and matched random streams. Count failures, time saved against the starting lap and gain per allotted tick. Keep a random sample of agreements to estimate how often the ranking changes. Never condition the main outcome on finishing. If the two scores almost never disagree or if there is no evidence of recoverable time in the disagreements, stop at direction 1.

**Proposed confirmation.** Hold out the 11 tracks outside the five-track benchmark and Summer 4, which was used for score development. All have prior fidelity checks. They are held out for this comparison only. Use the slowest frozen verified base on each, including position 3 on Summer 3. The resulting gaps are just 5–85 ms, so report zero-gain tracks and never select tracks by response. Fix the budget, five fresh seeds, interleaved run order, and exactly two arms before collecting data.

- The primary outcome would be the equal-weight mean of the 11 within-track mean paired differences in best verified time, standard minus relaxed. Predeclare a two-sided track sign-flip test under sign symmetry, show each track, uncertainty and leave-one-track-out sensitivity. Include ties. Report finish fraction, probability of any improvement, time to first gain and wall cost as diagnostics.
- Use identical scheduling or deterministic barriers where practical. Record CPU time, worker count, and ticks including any extra simulator calls. The original five-track experiments use nominal seed pairing. Five of ten repeat runs differed.
- **Planning estimate** — 110 jobs, 154.4 billion nominal ticks, about 100 summed wall hours extrapolating the last queue's throughput. Power and floor effects should be assessed before committing to that cost. A weak or inconsistent result supports a conditional account. No post hoc track split should become a confirmatory claim.

The [prospective follow-up](../paper/acg2027/extension/protocol.md) fixes one fifth of this nominal budget per arm, 30.88 billion ticks in total, and a sequential planner per job. The upper end of the demonstrated gaps has been corrected from 84 to 85 ms (Winter 2).

This is the extension I would prioritise. It tests a transferable mechanism with one code change, while directly addressing the strongest objection to the present result.

### 3. Test whether contact events predict loss of control better than time remaining

**Hypothesis.** A small edit made just before a landing or loss of wheel contact is less likely to preserve a changed finish than one made at comparable time-to-go on steady ground. This would explain variation hidden by the single horizon per lap.

Reuse [mechanics extraction](../../src/polybot/research/mechanics.py) and the existing position-divergence traces. Define events from the unperturbed lap to avoid conditioning on the outcome. Match perturbations by key, duration, speed and time remaining. Separate unchanged finishes, changed finishes and failures under the rollout limits. Compare a time-only model with time plus event features on unseen tracks using held-out log loss and track-level uncertainty. Use shifted event times as a negative control. If the added features do not improve prediction, retain the descriptive horizon and drop the event mechanism. This is a separate measurement paper if it transfers.

### 4. Diagnose the ranker's target before training another model

**Hypothesis.** The learned ranker may reproduce the proxy score well while discarding edits with better eventual outcomes. First measure top-k regret on fixed pools by completing a sampled set of alternatives with identical continuation budgets. Compare the current score, an edit-only ranker, a state-conditioned ranker and random selection. Keep a held-out set of tracks. An oracle over the sampled, equally evaluated continuations estimates the available headroom, with independent repeats to check selection bias.

Existing candidate logs store local scores, not all counterfactual finishes. New rollouts are necessary for this test. Proceed to learned proposals only if there is recoverable regret and a state-aware method improves on the edit-only control on held-out tracks. Charge the additional training and inference costs. The existing evidence gives little reason to start a larger RL or learned-value programme now.

## Publication checks

- Keep the original declarations and failed gates, including the failed four-track transfer test. Label all new diagnostics exploratory. Complete the CPU cost comparison and make the seed and tie handling explicit.
- The repository's [permission draft](../paper/kodub-permission-request.md) is marked unsent. Resolve developer permission before submission or benchmark release under the project's rules. Keep proprietary assets and identifiable leaderboard exports out of the artifact.
- Freeze the PolyTAS snapshot, acknowledge it, document how to reproduce the replay checks and distinguish locally verified times from browser verification. No submission or contact was made in this review.
