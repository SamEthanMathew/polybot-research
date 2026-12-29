# Direction A prior-art review

**17 December 2026.** This review covers the eleven original sources and the three additions in the revised bibliography. I searched research papers, workshop proceedings, author-maintained documentation and public project history for input editing, demonstration reuse, trajectory stitching, racing scores and game search, including work released in autumn 2026. Dates below are publication, preprint or identified revision dates. Web sources were checked on 17 December. This is a targeted review, with no priority claim.

## What survives a skeptical reading

Replay editing, branching, scoring by prior laps, testing for desynchronisation and improving strong traces all have precedents. The persuasive contribution is the **comparison of three measurements on the same game**. Hold a successful prefix fixed and test which continuations preserve a lead. Hold initial states and random streams fixed while changing scores before the search histories diverge. Then compare the best verified lap at matched nominal simulation budgets. The Winter 5 and Desert 1 reversals explain why completion and improvement both matter.

I found no study among the sources below that reports this combination on fast racing-game inputs. The study evaluates specific continuations on selected prefixes and complete search procedures on five starts. It cannot identify why each rollout failed, attribute a gain solely to relaxing tracking penalties, establish equivalence of one and many stored laps, or infer the value of a recording over planning from scratch.

## Closest overlaps and the three additions

- **Same game, replay branching.** [taco-jpg’s PolyTrack TAS](https://github.com/taco-jpg/polytrack-tas) added [checkpoint restoration and replay branching on 1 September 2026](https://github.com/taco-jpg/polytrack-tas/commit/74a23ffb5300edf6f1ffbdb15a441a42a5b31b15). The documentation targets 0.6.2 and user-saved states. The study on 0.6.3 splices the original continuation back into successful branches at a time cut and a race checkpoint. The userscript and the benchmark collection have different authors.
- **Same intervention idea.** [SaiMoen’s Incremental](https://sai-moen.github.io/TMInterface-AS-SaiMoen/distributions/incremental.html), [version 3.3.0 documented 30 June 2026](https://github.com/Sai-Moen/TMInterface-AS-SaiMoen/commit/cb498b51ae0f4e1c45b0ce179f6a8624af1a18cf), includes an input simplifier that looks ahead after edits to detect loss of synchrony. [Speed Ladder](https://sai-moen.github.io/TMInterface-AS-SaiMoen/distributions/speed_ladder.html) shifts an evaluation window. The paper measures verified finishes and retained gains following a forced change of continuation.
- **Same diagnostic question.** [Jia et al., 19 November 2026, preprint](https://arxiv.org/abs/2611.25347), execute candidates, score known solutions and compare predicted with actual outcomes to distinguish search and scoring failures. They study visual world models and retrieved demonstration windows. The racing study uses the game for both planning and evaluation. It tests score interventions while allowing subsequent proposals to diverge. It cannot classify individual failures in the same way.

All three additions merit keeping. If space tightens, retain them ahead of broad citations to whole-turn search and racing-line optimisation.

## The original eleven citations

| Source | Scope of overlap |
|---|---|
| [Botta et al., CIG 2012](https://doi.org/10.1109/CIG.2012.6374145) | Related task. Evolves a racing line. The PolyTrack decision variables are digital controls. |
| [donadigo, TMInterface guide](https://donadigo.com/tminterface/what-is-bf), undated | Direct predecessor of the A0 design. Modifies a finishing replay, restores simulation states and retains improvements. A0 adapts these ideas to this engine. |
| [Fujinuma et al., SpeedrunBench, 6 October 2026, Sect. 5.2](https://arxiv.org/pdf/2610.08076#page=9) | **Closest game paper.** A Super Mario Bros. case study reports three frames saved from one strong trace and 26 relative to the faster of two traces after merging. This establishes the strong-trace problem. Seeding with two external trajectories differs from varying how many internally found laps a fixed terminal score retains. |
| [Gaina et al., IEEE Transactions on Games 2022](https://arxiv.org/abs/2003.12331) | Rolling-horizon action search. Describe this study’s one-segment commits and width-one planning directly. No need to claim a new evolutionary method. |
| [Neller et al., ACG 2025, published May 2026](https://link.springer.com/chapter/10.1007/978-3-032-23657-9_12) | Thematic. Searches multi-action turns in a strategy game. It gives a venue example of decisions over action sequences. |
| [Pinneri et al., CoRL 2020, proceedings 2021](https://proceedings.mlr.press/v155/pinneri21a.html) | Temporally correlated action sampling. Coloured borrows that idea, with its own Brownian perturbation and requantisation. |
| [PolyTrack TAS contributors, snapshot 2 November 2026](https://github.com/nickita-khylkouski/polytrack-tas/commit/439b8e2900706a1cf65c934ca7898828f819648d) | Essential data credit. [The project](https://github.com/nickita-khylkouski/polytrack-tas) already verifies timed inputs using the game worker. All 37 imported entries identify engine input search as their method. Their times establish achieved opportunities, with no common search-budget evidence. |
| [Rosolia and Borrelli, IEEE TCST 2020](https://arxiv.org/pdf/1901.08184#page=5) | Direct racing precedent. Their controller constructs a local convex safe set and cost from completed laps, using two previous laps in the experiment. Nearest-row scoring here carries no feasibility guarantee. |
| [Song et al., Science Robotics 2023](https://arxiv.org/abs/2310.10943) | Direct objective-level precedent. Racing and reference tracking already diverge in drone racing. The new evidence concerns verified time and completion on fixed game inputs. |
| [SpideyZac, Polysim](https://github.com/SpideyZac/polysim), revision 28 August 2026 | Prior offline PolyTrack physics tooling. Avoid first-engine claims. These tools do not independently certify the paper’s recordings. |
| [Vlahov et al., IEEE RA-L 2024](https://arxiv.org/abs/2404.03094) | Related sampler. Low-frequency action variation in MPPI motivates temporal controls. Merely changing several adjacent keys is an established idea. |

## Further sources worth knowing

- [Cook et al., EXAG–INT 2025, p. 8](https://ceur-ws.org/Vol-4090/paper1.pdf#page=8) randomly generate and score TAS inputs on a modified Celeste Tech Training level to rediscover a spike jump. [Aytemiz et al., EXAG 2020](https://adamsmith.as/papers/exag20-smes.pdf) provide tools for people to edit and replay input traces. Useful workshop context if the introduction broadens beyond racing.
- [Hepburn and Montana, Machine Learning 2024](https://link.springer.com/article/10.1007/s10994-023-06392-z) generate improved demonstration data by connecting plausible transitions. [Ren et al., NEEDLEWORK, 1 October 2026, preprint](https://arxiv.org/abs/2610.02339) construct short action bridges for imitation learning. Both design connections. Here a failed direct reconnection is itself an observation. Cite one if making claims about trajectory stitching generally.
- [Gao et al., IMWM, 1 June 2026, preprint](https://arxiv.org/abs/2606.01626) pair retrieval of demonstrated actions with a hybrid cost and test finite-budget failure even with true dynamics. [Di Palo and Johns, CoRL proceedings 2022](https://proceedings.mlr.press/v164/palo22a.html) reach a learned pose and replay demonstrated actions. The former is relevant to search failure, the latter to the conditions for successful reuse.
- [Kataiser’s Radeline](https://github.com/Kataiser/radeline) (May 2025 revision) mutates Celeste TAS inputs. [JaffarPlus](https://github.com/ToolAssisted-run/jaffarPlus) (October 2026 revision) performs parallel, reward-guided TAS search. These are further practitioner precedents for optimisation and replay verification.

## Suggested wording

“Earlier tools let players branch from a saved state and detect divergence after edits. We ask whether the original continuation still works after search has found a faster prefix. We then measure how changing the score affects both the first pass and the best verified lap.”

For the November paper, use “Jia et al. diagnose search and scoring failures in visual planning. We compare score changes under the same game dynamics.” Keep the references to generated proposals and scored rollouts separate from any claim of a causal diagnosis.
