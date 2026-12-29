# Which Part of a Racing Plan Can Two Branches Share?

Internal ACG scientific review, 29 December 2026 UTC. I read the 12-page [frozen paper](../../snapshots/interim-4edecb6e.pdf), SHA-256 `4edecb6e7555f992627e6f8e99979d5aff527215fc8b8dee26571e8abd5c6fb8`, and consulted its [companion](../../snapshots/interim-4edecb6e-companion.pdf). This is AI feedback for the author. I ran no experiments.

## Recommendation

**Accept on scientific merit, with a reservation about what transfers.** I would argue for this paper in discussion. I would hold off on a top-paper nomination until the reader can distinguish a stable choice of moves from an advantage found by looking back at eight particular searches.

The [ACG 2027 call](https://easychair.org/cfp/acg2027) covers video games, search, scientific findings from games and analysis of game data. The identified English LNCS paper uses all 12 pages including references. The deadline is 15 January 2027 at 23:59 AoE. The strongest reason to accept is the controlled question in the title. When a planner can preserve separate decisions for only four of eight seconds, **where should it spend that freedom?** Both constraints have eight assignments, use the same measured outcomes and hand off at the same tick. The advantage of keeping early moves specific survives a prospective test. The seemingly helpful rule for choosing the ending loses that test.

## Where a sceptical reviewer could say no

Why impose this restriction if Own already yields 122 finishes and even the best common ending yields only 99 on Fastest? A planner with both solutions in hand has no demonstrated reason to discard either. The useful contribution is a way to measure the loss a restricted plan library would incur, including which restriction harms it more. The paper establishes neither a memory saving in an implemented searcher nor a speedup. State that tradeoff in the abstract.

The other danger is reading a successful window as a property of the car states. Each cell includes one realisation of subsequent search. The maximum is exact for that grid. A different draw could change which choices work. Table 4 already supplies an excellent warning for a change of guide. Fastest changes starting lap, streams and eligibility together. It cannot isolate the contribution of search randomness.

The literature supports a narrow, interesting claim. [Ginsberg, Definition 7.1.1](https://www.cs.cmu.edu/afs/cs/project/jair/pub/volume14/ginsberg01a.pdf#page=43) asks which situations one plan can win. [Gaina et al., §III-E](https://rdgain.github.io/assets/pdf/papers/gaina2020rhea.pdf#page=6) suggest filtering retained plans by the action just played. Here two known states may disagree on part of a timed plan and replan separately. That distinction deserves more space than more citations. If swapping one generic example, [Lin et al. at ACG 2025](https://link.springer.com/book/10.1007/978-3-032-23657-9) ask how little of a board position must be retained for [reuse of a winning strategy](https://arxiv.org/pdf/2510.00689#page=2). This is a helpful spatial analogy. The racing evidence applies to a finite menu of tested temporal choices.

## The one additional experiment I would prioritise

Freeze all 69 eligible Fastest pairs and their eight outcomes each. For each pair and each constraint, save **all** joint assignments attaining that constraint’s first-stream maximum. Before any new results, fix a fresh recovery stream per pair shared across its eight cells. Keep the openings, windows, guide, cap and deadlines fixed. Repeat all 552 cells including failures.

1. Evaluate the saved assignments on the fresh stream, averaging uniformly over first-stream ties within each pair. Report the transferred First and Last totals, allowing fractions, and pair wins, ties and losses.
2. Separately report the maxima after looking at the fresh outcomes. If only these preserve the advantage, one can rediscover good endings but has weaker evidence for reusing the particular choices.

Keep both streams visible. Do not pool them into a best-of-two result. This would be a follow-up to Fastest, with the same repeated prefixes and only one additional draw. I would skip a timing sweep. Receiver-specific retiming changes what it means to share controls, and changing the handoff also changes the time available to recover. Neither directly tests the main reservation. The present finite conclusion can stand if another run is impractical.

## A useful result without another run

On p. 7, add this observation to the Desert 1 example.

> Each opening–window outcome occurs twice in either set of eight assignments, so uniform choice has the same mean finish count. Here First always finishes one car. Last finishes both twice, neither twice and one four times.

This explains how a higher ceiling can coexist with identical means. Coin retains each opening’s own first block and therefore samples a different distribution. If desired, the companion can count assignments finishing both cars by multiplying the two openings’ numbers of successful windows for each shared supplier and summing over suppliers. The intersection test only asks whether that count is positive.

## Spend the pages on the decision

- **Page 1.** Keep the title and opening example. Replace “restored two finishes” with “Of these 86 pairs, 82 could finish both cars with a common ending and three with a common beginning.” The gain over a common window is one per restored pair. After 99 versus 75 add “Keeping each original window gave 122.” Keep Probe’s 82 versus 88.
- **Pages 7–9.** Table 3 is the central exhibit. Figure 3 shows borrowing order, a different comparison. Give the prospective 24 wins, 45 ties and zero losses room beside Table 3. Retain the Summer 7 time penalty, Desert 5 guide reversal and repeated-prefix weighting.
- **Pages 9–10.** Move the search-skipping rule and Fig. 4’s cost panel to the companion first. Keep the finding that removing cutoffs let all 146 blocked cases act and rescued none, explicitly limited to intact borrowing on Five. If a figure can be replaced, show the two openings by four windows for Desert 1, marking how First and Last group the same eight cells. This would teach the reader to reconstruct the result the title promises.
