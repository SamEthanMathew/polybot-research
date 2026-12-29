# What remains open in racing replay search?

**Research note for Sam Ethan Mathew · 24 December 2026**

The clearest question for an ACG reader is whether two partial plays can safely share a continuation after their search policies disagree once. A useful second question is whether the same reference still helps a planner choose edits. The controlled exchange below is the most distinctive part of the study I found. A targeted search cannot establish priority.

## What the closest work already does

### Action sequences in game search

[Gaina et al., `IV-E, p. 6](https://rdgain.github.io/assets/pdf/papers/gaina2020rhea.pdf#page=6) describe shifting a population of action sequences forward after executing the chosen first action. Some surviving sequences had a different first action. They explicitly discuss retaining only sequences that agreed with the executed action. This gives the experiment a precise game-search motivation. We measure what survives an earlier disagreement when the remaining controls are fixed. Their shifted sequences can undergo further evolution. A failed direct transfer leaves open the value of that sequence as a starting point for repair.

[Cazenave, Monte-Carlo Kakuro, ACG 2009](https://www.lamsade.dauphine.fr/~cazenave/papers/kakuro.pdf#page=4) uses a best sequence to guide later decisions. [Ohto and Tanaka, ACG 2017](https://doi.org/10.1007/978-3-319-71649-7_13) study good actions in similar Digital Curling states. Borrow the distinction between reusing **one action** and reusing **the entire future**. A transferred lap failing after 30 seconds says little about how reasonable the next steering action was.

[Go-Explore](https://arxiv.org/abs/2004.12919) uses a return to a known state before exploring beyond it. In this deterministic game we can replay exactly to the original state. Our intervention deliberately changes that state. The diagonal checks on each pair establish that the recorded future still works at its own state. This rules out a broken donor recording as a general explanation of failed transfers.

### Speedrunning practice and research

[TMInterface](https://donadigo.com/tminterface/what-is-bf) already supports systematic input modification in Trackmania. [Incremental](https://sai-moen.github.io/TMInterface-AS-SaiMoen/distributions/incremental.html) explicitly tests whether modifications lead to loss of synchrony using a lookahead. [PolyTrack TAS](https://github.com/taco-jpg/polytrack-tas/blob/main/README.md) provides replay and frame-level tools. Treat the simulator and edit operators as infrastructure.

The especially close practical precedent is [Perdu’s N v1.4 optimizer, pinned documentation](https://github.com/Perdu/nv14_TAS/blob/657a3e1ff0890409939bbc55c603d91354f3aa1d/optimiser/docs/RANDOM_SPLICE.md). It targets earlier waypoint arrivals, checks physical compatibility including velocity and contact, tries a direct join and spends more search on difficult continuations. This is software documentation. It establishes that joining, detecting and repairing a replay was already an engineering objective. It supplies no estimate of transfer in PolyTrack. It also suggests a stronger future comparator based on contact and velocity.

[Fujinuma et al., SpeedrunBench, `5.2](https://arxiv.org/pdf/2610.08076#page=9) report improving a strong Mario trace by three frames and merging two traces for a 26-frame gain over the better input. It is a recent preprint and a constructive example. The paper should acknowledge that merging can succeed. Our contribution is measuring the survival of actual, already verified continuations in both directions under a controlled change, including those that fail.

### Historical trajectories, racing and controller objectives

[Rosolia and Borrelli](https://arxiv.org/abs/1901.08184) derive a terminal set and approximate value from earlier laps. [Zeng et al., i2LQR, Eq. 4](https://hybrid-robotics.berkeley.edu/publications/CDC2023_iterative_iLQR.pdf#page=4) rank open-loop solutions using a historical cost-to-go plus a state-mismatch cost. [IteraOptiRacing](https://arxiv.org/abs/2507.09714) takes the latter approach into competitive racing simulation. Add the i2LQR citation where the score is introduced. The historical score idea has clear precedents. Our nearest-row rule uses a few physical features and supplies no reachability guarantee.

[Song et al., Science Robotics](https://arxiv.org/abs/2310.10943) separate the racing objective from the intermediate problem of following a trajectory in drone racing. This motivates testing the weight given to line and heading. Our narrower evidence comes from selecting on an unchanged match, recording exact copies of the incumbent, and measuring verified improvements with a fixed simulator budget. The pair of penalties was changed jointly. Neither term has an isolated full-budget effect estimate.

### Stitching and evaluating trajectories

[PALMER](https://palmer.epfl.ch/) retrieves and joins trajectory segments. [BATS](https://arxiv.org/abs/2204.12026) plans short transitions with learned dynamics between recorded states. [NEEDLEWORK](https://arxiv.org/abs/2610.02339) adds short action bridges to demonstrations, while [Targeted Trajectory Repair](https://arxiv.org/abs/2612.32777) generates successful continuations from recoverable states for retraining. These last two are recent robotics manuscripts. They address repair or dataset construction. Our exchange measures the cost of using a verified continuation unchanged. Local repair with an explicit budget would be a meaningful next step.

[Jia et al., Search or Scoring?](https://arxiv.org/abs/2611.25347) already diagnose whether a good sequence was absent from an optimizer’s candidates or was ranked poorly. That distinction needs to appear in our paper. If even the best measured continuation in a pool cannot gain, a tied comparison tells us little about ranking. Use the best observed option as a diagnostic upper bound for the evaluated candidates under each playback policy. It is unavailable to the planner. In particular we did not evaluate expensive replanning for every proposal.

## What to borrow from ACG

The [ACG 2025 proceedings](https://link.springer.com/book/10.1007/978-3-032-23657-9) include a Learning and Tree Search section and [Neller, Huang and Cho on evolving full action sequences](https://doi.org/10.1007/978-3-032-23657-9_12). They establish a relevant audience. They give no basis to predict acceptance or a best-paper award. The following examples are selected for methodological relevance.

| Paper | How to use it here |
|---|---|
| [Brausen et al., Blunder Cost in Go and Hex, `3, ACG 2011](https://sites.ualberta.ca/~hayward/papers/blunder.pdf#page=3) | They perturb one move at a chosen stage and then continue play. Show the stage, remaining population and baseline. Our first observed disagreement occurs in the first two seconds. |
| [Fabiano and Cazenave, Sequential Halving Using Scores, ACG 2021](https://icga.org/wp-content/uploads/2021/11/ACG_2021_paper_1.pdf#page=10) | Separate the decision being evaluated from the policy used afterward. The common continuation planner makes the two-by-two exchange interpretable. |
| [Hsueh and Ikeda, move reconstruction, ACG 2023](https://dspace.jaist.ac.jp/dspace/bitstream/10119/19676/1/K-IKEDA-T-0318-9.pdf#page=7) | Compare changes to initial solutions and search operators separately. Plot paired differences against a visible zero line. |
| [Ji and Thielscher, MCTS with Dynamic Depth Minimax, `4, ACG 2023](https://cgi.cse.unsw.edu.au/~mit/Papers/ACG23.pdf#page=9) | Follow the diagnostic with tests against strong baselines. The exchange diagnoses a failure. The eleven-track experiment measures an actual search outcome. |

**Citation budget.** Keep Gaina, Brausen, Ohto and Tanaka, one closely related ACG search paper, SpeedrunBench, the relevant tools, Rosolia and Borrelli, i2LQR, Song and Jia. Introduce each where it changes the question or interpretation. Use one stitching example if space permits. The broader robotics reading belongs in the research notes.

## Scope and search method

I searched the ICGA call and proceedings, Springer records, full manuscripts, arXiv including full-text search, and public TAS documentation. Search terms covered action-sequence shift buffers, similar-state action transfer, single-move interventions, automated speedrunning and desynchronisation, replay splicing, trajectory stitching and repair, historical cost-to-go, racing objectives, and candidate ranking. I used primary papers and pinned code documentation where available. The search is targeted and current to this review. Preprints and software guides have different evidential status from peer-reviewed comparisons. A result in another game motivates a control here. It cannot verify PolyTrack performance.
