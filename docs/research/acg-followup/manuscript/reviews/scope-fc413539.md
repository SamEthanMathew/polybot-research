# ACG scope review · fc413539

**Borderline on the 12 pages.** The [ACG call](https://icga.org/?page_id=4211) welcomes empirical game research. My concern is why a searcher with two verified laps would impose agreement. The opening sells replay fragility, §5 measures interaction, and §7 investigates pruning. The strongest contribution arrives on page 7. **If a search preserves separate choices for just half a continuation, which half should it preserve?** This tests the cost of discarding alternatives. The editor can still keep both laps.

**Suggested title** — *Which Half of a Racing Plan Can Two Search Branches Share?*

**Replace the second introductory paragraph** and let the abstract lead with this comparison.

> Suppose two search branches can choose different controls for only four of the next eight seconds. Should they differ immediately or just before replanning? We replay all four combinations of two saved laps’ first and last blocks from each opening. Either restriction permits eight joint assignments. With the same scheduled handoff and separate searches afterward, we measure how many verified finishes each restriction rules out, even with hindsight.

**Use Table 3 to answer in pairs.** On five and nine tracks respectively, both openings could finish separately in 113 and 52 pairs. Requiring one common eight-second window lost a finish in 86 and 37. Allowing only the first half to differ restored both finishes in **82/86 and 22/37**. Allowing only the second half to differ did so in **3/86 and 0/37** (S55, S60). All three were among the 82. This ordering is empirical. If A succeeds only with AA and B only with AB, only the first block can be shared.

**Replace the final advice** with a retrospective test of a rule that needs only saved times to choose a donor (S53, S61).

> Keeping each opening’s first block and sharing the faster saved lap’s ending produced two finishes in 60 and 14 pairs where no common first block could do so. Without a sharing requirement, keeping both blocks own yielded more finishes overall (220 versus 202 and 103 versus 76).

**Bound the novelty.** [Murphy, §§3.5–3.6](https://www.cs.cmu.edu/~tom7/mario/mario.pdf#page=9) evaluates moves with common futures. [Ginsberg, Def. 7.1.1](https://www.cs.cmu.edu/afs/cs/project/jair/pub/volume14/ginsberg01a.pdf#page=43) asks which situations one plan can win. Here both states are known and agreement moves between equal-length parts of a scheduled plan. A shifted [RHEA population](https://arxiv.org/pdf/2003.12331#page=6) can still evolve. These ceilings apply to four fixed windows and one recovery stream per pair. Equal assignment counts cannot establish simulator savings. Early substitutions also have longer to diverge before replanning.

**Make room.** Move §7 from “When to Skip Search” through the end, including Table 4, to the companion. Keep the cutoff check explicitly scoped to intact windows. Spend 40–60 words on the three fixed guides for the same 54 pairs and the 22 with distinct guides. Spend 80–120 on eligibility out of 112, Last minus First, pair wins/ties/losses and Probe versus Fast and Own with work. Report either direction. Both earlier panels informed the question. The fastest-recording check uses fresh streams on familiar layouts. Keep it separate.
