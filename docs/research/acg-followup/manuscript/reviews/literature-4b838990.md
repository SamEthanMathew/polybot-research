# How much of a plan must agree, and where?

Internal literature check, 29 December 2026 UTC, for the [12-page draft](../../snapshots/interim-4b838990.pdf), SHA-256 `4b838990b953f5a56043484f9f80aa022a218a45603b8cfbf6ece0fe6548a36d`.

## One swap on p. 2

**Replace the sentence citing Hyafil and Bacchus [12] and the two sentences following it with the following text.** Keep the four ACG citations and Ginsberg.

> Dyro et al. vary how long controls must agree initially across uncertain scenarios. For two known openings we hold the shared duration fixed and compare agreement on the first or last block.

Robert Dyro, James Harrison, Apoorva Sharma and Marco Pavone, [Particle MPC for Uncertain and Learning-Based Control](https://doi.org/10.1109/IROS51168.2021.9635967), IROS 2021, pp. 7127–7134. The [author PDF, §III-A and Eq. (2)](https://stanfordasl.github.io/wp-content/papercite-data/pdf/Dyro.Harrison.ea.IROS21.pdf#page=3) imposes identical controls over an initial interval, after which each scenario can have its own controls. [§IV-A and §V-A](https://stanfordasl.github.io/wp-content/papercite-data/pdf/Dyro.Harrison.ea.IROS21.pdf#page=4) explain the information assumption and compare three horizons on a quadrotor. [Hyafil and Bacchus, p. 205](https://cdn.aaai.org/ICAPS/2003/ICAPS03-021.pdf#page=1) accurately support the existing whole-sequence claim. Partial agreement is the closer precedent. For corroboration, [Echigo et al., Table II](https://arxiv.org/pdf/2404.16269#page=5) vary the initial agreement horizon and measure mean completion time. One citation suffices.

## What the game literature already covers

- [Ginsberg, §7.1, Definitions 7.1.1–3](https://www.cs.cmu.edu/afs/cs/project/jair/pub/volume14/ginsberg01a.pdf#page=43) asks which bridge deals one plan can win jointly and how to value that set. This is the closest game-search objective I found.
- Existing reference [5] offers a better motivation than the proposed filter alone. [Gaina et al., §III-A, Mutation](https://rdgain.github.io/assets/pdf/papers/gaina2020rhea.pdf#page=4) describe biasing mutation toward early moves because changing them alters the context of later moves. If space is tight, substitute “Gaina et al. [5, §III-A] bias one mutation operator towards early actions because these affect later play.” Early sensitivity alone cannot establish that two openings admit a common ending.
- [Lin et al., ACG 2025, pp. 3–12](https://doi.org/10.1007/978-3-032-23657-9_1) shrink the board pattern sufficient for reusing a solved Killall-Go position. A match can eliminate further search ([§§2.1, 3.1](https://arxiv.org/pdf/2510.00689#page=2)). This spatial analogy is weaker than Dyro’s temporal constraint. Leave Lin in the research notes.

## Why the finite comparison matters

Figure 3 and Table 3 answer different questions that a planner designer could easily conflate. For the same eight measured outcomes, choosing a legal assignment uniformly gives the same mean under either restriction. Yet in 24 of 69 fresh pairs, sharing the ending let both cars finish when **no** common beginning in the menu could. A rule using only saved times found such an ending in 17 of those 24. This separates what a restricted plan library can achieve from what a selector can recover before replanning. Keep the 122 Own finishes visible. The evidence concerns these recorded alternatives and this search. I found no matching equal-duration placement test in the works above. That supports a narrow empirical claim without asserting priority.
