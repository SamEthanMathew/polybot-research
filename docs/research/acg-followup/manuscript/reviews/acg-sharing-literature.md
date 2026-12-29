# Prior work on sharing a recorded block

28 December 2026 UTC. Internal review of §§2 and 5.3, the worked example and the [reference audit](../reference-audit.md). This targeted search cannot establish priority.

**One correction matters most.** [Gaina et al., §III-E, p. 6](https://rdgain.github.io/assets/pdf/papers/gaina2020rhea.pdf#page=6) describe shifting the population and appending random actions. Keeping only plans whose first action agreed with the executed move is a proposed extension. The current list of things planners do implies an implemented filter. Write “Gaina et al. suggest retaining only plans whose first action was played.”

## Closest precedent and defensible contribution

[Ginsberg, GIB, JAIR 14, 303–358 (2001)](https://doi.org/10.1613/jair.820) gives the closest game-search formulation I found. [§7.1, definitions 7.1.1–3](https://www.cs.cmu.edu/afs/cs/project/jair/pub/volume14/ginsberg01a.pdf#page=43) asks which situations one plan can win together and maximizes a payoff on those sets. [§7.3](https://www.cs.cmu.edu/afs/cs/project/jair/pub/volume14/ginsberg01a.pdf#page=48) evaluates the bridge player. [Cazenave and Ventos, pp. 4–5](https://www.lamsade.dauphine.fr/~cazenave/papers/AlphaMu.pdf#page=4) explain why treating hidden deals independently can overvalue a move. If swapping one citation, replace the generic Kakuro example with Ginsberg. One sentence suffices.

> Ginsberg asks which bridge deals one plan can win. Here both openings are known and we impose agreement on one timed block.

[Li, Walsh and Littman, Definition 3(5)](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/camera-ready-9.pdf#page=5) correctly motivates a common optimal action. A shared last block here can follow two different first blocks. The useful result is the measured cost of imposing agreement at different times, under separate replanning, with the same four timed windows assigned to both openings. The intersection argument is elementary.

[Murphy, §§3.5–3.6](https://tom7.org/mario/mario.pdf#page=9) already scores alternative game prefixes using common future inputs. [Ren et al., Appendix B.6, Fig. 19](https://arxiv.org/html/2610.02339) compare replay and policy takeover after imperfect joins. [Wang et al., §4.5 and Appendix D.1](https://arxiv.org/html/2611.41170) compare candidate action chunks under matched continuation conditions at restored states. Keep these citations. I found no direct first-versus-last agreement comparison in them.

## Interpretation

The current proof handles assigned controls and playback exits. Carry one sentence from the companion into the paper. “We asked about sharing after observing the mixed orders on both panels.” Each pair can choose separately, even when an opening recurs. The 234, 151 and 230 counts are hindsight ceilings for those assignments and streams. The faster-lap rule can be applied using saved times alone, but its selection was exploratory. Lead with its 202 finishes against 220 keeping both blocks own. Its comparison with the first-block ceiling answers a different question. Avoid claiming a speed gain, a universally profitable reuse rule or an optimal state abstraction.
