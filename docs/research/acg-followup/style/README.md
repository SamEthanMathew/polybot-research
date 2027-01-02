# How ACG papers explain a game search experiment

Sam Ethan Mathew’s PolyTrack article, editorial study of 2 January 2027

The most useful pattern in these papers is **a small game situation that teaches the comparison**. Readers can follow a die roll, a board transformation or an error in a search tree before they encounter the full experiment. For PolyTrack, one pair of Desert 1 laps can teach all three distinctions that matter. A lap supplies controls, an opening receives them, and an assignment chooses one sequence for each opening.

The [2027 call](https://icga.org/?page_id=4211) specifies an identified English LNCS PDF of at most 12 pages including references. Everything below is editorial evidence from a deliberately selected sample. Earlier proceedings include longer revised chapters. Their length and their publishers’ page furniture do not determine the 2027 submission layout.

## Evidence base

I compared **15 full, published Springer chapters** from seven Advances in Computer Games editions. The selection covers game search, sequence inference, optimization, a physics game and studies of player experience. Six come from the last two editions. I used the published chapters for consistent counting, even where open author manuscripts differ. Some require institutional access. All counts refer to the linked edition, with the meeting year shown. The chapters and their extracted text stay outside this repository.

- The [2011 Best Paper record](https://kishimoto1974.github.io/awards/) names Hashimoto et al. on accelerated UCT.
- [Paderborn’s award announcement](https://cs.uni-paderborn.de/en/ceg/news/news-single/best-paper-award-at-advances-in-computer-games-2015-1) names Graf and Platzner for 2015.
- The [2017 editors’ preface, p. v](https://link.springer.com/content/pdf/bfm:978-3-319-71649-7/1#page=5) identifies Bonnet and Viennot’s solving paper. I excluded their companion chapter because the two share introductory material. [Neller’s publication record](https://cs.gettysburg.edu/~tneller/papers/index.html) identifies the Farkle chapter as **second place**.
- I left award status unclassified for the other papers. This sample excludes the separate [Computers and Games series](https://icga.org/?page_id=3030). No rejected submissions or referee reports enter this comparison. The sample cannot estimate acceptance chances or identify what caused an award.

### Published layout and display counts

Figures count numbered captions. A figure with six panels counts once. A pair of separately numbered pictures on one line counts twice. The page of the first figure is relative to the start of that chapter. Algorithms count separately. The table below also links every paper used in the reading notes.

| ACG and published chapter | Pages | Sections | Figs. | First fig. p. | Tables | Algs. | Refs. |
|:---|---:|---:|---:|---:|---:|---:|---:|
| 2011 [Accelerated UCT and Its Application to Two-Player Games](https://doi.org/10.1007/978-3-642-31866-5_1) | 12 | 6 | 2 | 3 | 2 | 0 | 20 |
| 2015 [Adaptive Playouts in Monte-Carlo Tree Search with Policy-Gradient Reinforcement Learning](https://doi.org/10.1007/978-3-319-27992-3_1) | 11 | 6 | 3 | 6 | 1 | 1 | 18 |
| 2017 [Toward Solving “EinStein würfelt nicht!”](https://doi.org/10.1007/978-3-319-71649-7_2) | 13 | 5 | 11 | 2 | 3 | 0 | 16 |
| 2017 [Optimal Play of the Farkle Dice Game](https://doi.org/10.1007/978-3-319-71649-7_6) | 10 | 7 | 1 | 5 | 4 | 0 | 9 |
| 2017 [A Curling Agent Based on the Monte-Carlo Tree Search Considering the Similarity of the Best Action Among Similar States](https://doi.org/10.1007/978-3-319-71649-7_13) | 14 | 7 | 1 | 5 | 4 | 2 | 16 |
| 2019 [Improving Human Players’ T-Spin Skills in Tetris with Procedural Problem Generation](https://doi.org/10.1007/978-3-030-65883-0_4) | 12 | 5 | 9 | 3 | 1 | 0 | 19 |
| 2019 [Exploiting Game Decompositions in Monte Carlo Tree Search](https://doi.org/10.1007/978-3-030-65883-0_9) | 13 | 6 | 2 | 9 | 0 | 4 | 17 |
| 2021 [Sequential Halving Using Scores](https://doi.org/10.1007/978-3-031-11488-5_4) | 12 | 4 | 2 | 2 | 2 | 2 | 14 |
| 2021 [Optimised Playout Implementations for the Ludii General Game System](https://doi.org/10.1007/978-3-031-11488-5_20) | 12 | 9 | 3 | 3 | 1 | 2 | 22 |
| 2023 [Stockfish or Leela Chess Zero? A Comparison Against Endgame Tablebases](https://doi.org/10.1007/978-3-031-54968-7_3) | 10 | 6 | 3 | 7 | 2 | 0 | 19 |
| 2023 [Can We Infer Move Sequences in Go from Stone Arrangements?](https://doi.org/10.1007/978-3-031-54968-7_7) | 12 | 6 | 5 | 2 | 0 | 0 | 10 |
| 2023 [The Impact of Wind Simulation on Perceived Realism of Players](https://doi.org/10.1007/978-3-031-54968-7_9) | 10 | 4 | 4 | 4 | 2 | 0 | 13 |
| 2025 [Relevance-Zone Reduction in Game Solving](https://doi.org/10.1007/978-3-032-23657-9_1) | 10 | 5 | 5 | 4 | 2 | 0 | 13 |
| 2025 [Static and Intrinsic Diversity in Go Agents](https://doi.org/10.1007/978-3-032-23657-9_10) | 12 | 5 | 8 | 6 | 2 | 0 | 10 |
| 2025 [Evolutionary Tree Search for Turn-Based Strategy Games](https://doi.org/10.1007/978-3-032-23657-9_12) | 12 | 6 | 5 | 4 | 5 | 0 | 13 |
| **Draft 893573f** | 13 | 8 | 5 | 2 | 4 | 0 | 25 |

### Sentence length and allocation of space

The table follows the same chapter order. Each statistic on sentence length uses narrative prose from the introduction through the closing section, omitting the abstract. P90 is the word count at the 90th percentile. The closing count includes Farkle’s separate future work section. Counts are approximate, especially for equations, abbreviations and lists.

| Study | Abstract words | Sentences | Intro words | Closing words | Body words | Mean | Median | P90 | Under 10 (%) | 30+ (%) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| UCT | 103 | 4 | 616 | 155 | 3681 | 22.9 | 21 | 36 | 2.5 | 19.9 |
| Adaptive | 105 | 6 | 373 | 251 | 3175 | 20.8 | 18 | 31 | 12.4 | 14.4 |
| EinStein | 115 | 4 | 590 | 199 | 3221 | 20.9 | 19 | 35 | 7.8 | 20.1 |
| Farkle | 83 | 3 | 416 | 671 | 3316 | 24.4 | 22 | 39 | 6.6 | 27.9 |
| Curling | 89 | 6 | 329 | 126 | 3792 | 18.7 | 17 | 28 | 9.4 | 8.9 |
| Tetris | 145 | 7 | 459 | 223 | 3470 | 18.2 | 17 | 28 | 11 | 8.9 |
| Decomposition | 104 | 5 | 537 | 148 | 4070 | 20.5 | 18 | 34 | 6.5 | 14.6 |
| Halving | 77 | 4 | 456 | 230 | 3935 | 24.4 | 23 | 39 | 6.2 | 28.6 |
| Ludii | 99 | 4 | 464 | 113 | 3385 | 30.5 | 29 | 44 | 3.6 | 49.5 |
| Endgames | 145 | 5 | 360 | 184 | 2482 | 19.9 | 18 | 32 | 7.2 | 12 |
| Inference | 81 | 4 | 362 | 293 | 3948 | 20.5 | 19 | 34 | 12.4 | 14 |
| Wind | 234 | 10 | 654 | 491 | 2752 | 20.5 | 20 | 31 | 6.7 | 12.7 |
| Zones | 188 | 10 | 473 | 98 | 2913 | 19.2 | 19 | 27 | 2 | 5.9 |
| Diversity | 136 | 7 | 196 | 283 | 3504 | 22.9 | 22 | 35 | 3.3 | 23.5 |
| Turns | 211 | 8 | 511 | 282 | 3170 | 19.8 | 19.5 | 28 | 5 | 6.9 |
| Draft 893573f | 218 | 14 | 304 | 277 | 3534 | 13 | 12 | 21 | 33.9 | 1.1 |

### Language and evidence density

“We” is the number of occurrences per thousand body words. Numeric density counts written numerals per hundred body words, including section numbers in prose and game dimensions. Spelled-out quantities do not count. Caption length counts words per numbered figure, including plotting credits in our article. The two rightmost columns give words per sentence in each section.

| Study | Numbers in abstract | We / 1,000 | Numbers / 100 | Caption median | Intro mean | Closing mean |
|:---|---:|---:|---:|---:|---:|---:|
| UCT | 0 | 6.2 | 2.3 | 20 | 19.9 | 25.8 |
| Adaptive | 1 | 14.8 | 3.1 | 4 | 20.7 | 15.7 |
| EinStein | 6 | 14.9 | 5.5 | 25 | 19.7 | 24.9 |
| Farkle | 3 | 10.9 | 4.4 | 7 | 23.1 | 18.6 |
| Curling | 0 | 21.4 | 1.7 | 5 | 17.3 | 21 |
| Tetris | 0 | 0 | 2.7 | 17 | 17.7 | 15.9 |
| Decomposition | 2 | 7.1 | 1.9 | 43.5 | 17.9 | 24.7 |
| Halving | 0 | 10.9 | 3 | 46 | 22.8 | 20.9 |
| Ludii | 2 | 7.7 | 1.6 | 34 | 33.1 | 28.2 |
| Endgames | 0 | 18.1 | 1.7 | 12 | 17.1 | 36.8 |
| Inference | 0 | 15.7 | 3.3 | 14 | 15.1 | 22.5 |
| Wind | 0 | 0 | 2 | 12.5 | 20.4 | 22.3 |
| Zones | 3 | 8.2 | 1.6 | 3 | 19.7 | 19.6 |
| Diversity | 0 | 11.7 | 2.8 | 34 | 19.6 | 23.6 |
| Turns | 3 | 17 | 2.6 | 3 | 23.2 | 23.5 |
| Draft 893573f | 18 | 7.1 | 8.3 | 41 | 15.2 | 12 |

## How the sample reads

**Opening and voice.** The three award-winning abstracts occupy about 103, 105 and 115 words, in four, six and four sentences. Each establishes the game or the failure of a familiar approach before describing the intervention and what it achieved. Their body prose generally uses active first-person plural to describe decisions. Across all fifteen, thirteen use “we” somewhere in the body. The Tetris and wind studies show that an impersonal style also appears. Verbs such as *compare*, *compute*, *evaluate* and *measure* make the source of a result clear. Prefer “we predicted” for a recorded prediction and “we reconstructed” for a retrospective calculation. In the introduction use the present tense for the game and the question, then the past tense for what was actually run.

**Rhythm.** The median of the papers’ mean sentence lengths is about 20.5 words. The median sentence within a typical paper has 19 words. In the original racing draft the corresponding values were 13 and 12. The main problem with the short sentences was the missing connection between them. For instance, a reader needed to work out that the 31 joint finishes and 99 individual finishes came from precisely the same trials. A better sentence names the 68 pairs with at least one success and explains why a second success in 31 of those gives 99. Keep a short sentence when it delivers a counterexample or a limit. Longer sentences are useful where the condition and the conclusion belong together.

**Scope of the abstract.** The full sample’s median is 105 words in five sentences, while the six recent chapters have a median of 166.5 words. No sampled abstract uses a question mark, even though two titles do. The initial racing abstract asks a good title question again, gives 18 numeric tokens in fourteen sentences and jumps between units. Let the title ask the question. Use a single unit in the abstract, spell out what each run plays, give the held comparison and say what remains unknown. Keep the unsuccessful prediction in the main results.

**What to show.** The median chapter has six top-level sections, three figures, two tables and sixteen references. The six recent chapters have five figures at the median. The three winners have two, three and eleven figures. A diagram earns its place when it makes a decision checkable. A plot earns its place when readers can compare the same quantity across conditions. A table earns its place when readers need exact values. For PolyTrack the essential displays are a worked assignment, the counts by set, evidence that positions diverge under identical controls, the effect of playback duration and the trade-off between the allowed switches and search cost.

**Closing argument.** In the sample, the closing section usually recovers the question, states what changed and identifies a remaining obstacle. The award papers distinguish a useful technique from what still needs to be tuned or solved. The racing paper needs to answer its title, explain why a shared ending can work, say when to retain separate controls, and distinguish a per-pair allowance from total simulation cost.

## Reading notes for the revision

These notes refer to chapter-relative page numbers. Each row names something to borrow at the level of explanation, without reusing prose or artwork.

| Chapter | How the argument works | Consequence for PolyTrack |
|---|---|---|
| UCT, 2011 | A tiny tree on p. 3 makes the misleading choice calculable by hand. A second tree on p. 6 explains why a detail of the proposed update is needed. The conclusion identifies a parameter that still depends on the game. | Let the reader see why one shared block makes two finishes impossible on Desert 1. Return to the same example before generalizing. |
| Adaptive, 2015 | The opening names a specific failure of a fixed playout policy. Section 4 separates runtime and playing strength. The board and the results on p. 8 show what happens in a difficult position. | Separate a better attainable count from the work to find it. Show one exception even when the total favours the proposed choice. |
| EinStein, 2017 | A board on p. 2 anchors the rules. Two treatments of initial placement make “solving” precise. The same symbols reappear in transformations and strategy plots before the final summary table. | Fix the meaning of A and B. Define success and the available information before introducing a formula. Keep a consistent order for First and Last. |
| Farkle, 2017 | Readers meet a player’s decisions and a scoring table before the equations. The authors derive a simpler policy that a person could use and quantify its shortfall. | Separate what the best assignment could accomplish with all outcomes known from what a rule can choose in advance. |
| Curling, 2017 | An explicit game interface and a simple state tree precede two algorithm listings. The paper separates the choice at the root from choices during simulation. | Define a tick, a played input and a forecast. Describe exactly when a simulated success becomes a measured finish. |
| Tetris, 2019 | Small sequences on pp. 3–5 teach the action and example construction. The training study is separate from the preliminary ratings. | Keep discovery on Five and Nine separate from the predictions for Fresh. Make the demonstration show a real result. |
| Decomposition, 2019 | Four procedures explain where local and global choices interact. The second figure records times and trial counts, and the discussion describes difficult cases. | Explain the three nested choices in ordered search. A failed trial consumes its measured cost. |
| Halving, 2021 | The first figure disambiguates performance criteria. The authors qualify the result by the budget and sensitivity to pruning. | Explain why a limit on queries and a limit on simulation steps can yield different rankings. |
| Ludii, 2021 | An encoded game example supports three concrete optimizations. A summary table and distributions give complementary views. Individual anomalies get an explanation. | Give the pooled comparison, then the effect of track and opening weights. Discuss the faster lap’s recipient separately. |
| Endgames, 2023 | The introduction states concrete questions. The authors separate raw policies from limited search and use a pawn position to explain a difference in error rates. | Establish the target, compare with and without replanning, and keep lap-time changes distinct from completion. |
| Inference, 2023 | The board and candidate sequence appear together on p. 2. A diagram explains the possible changes on p. 4. A late example compares an inferred sequence with the observed one. | Show which lap supplies each block, then carry the same labels from two four-second blocks to four two-second blocks. |
| Wind, 2023 | The authors establish what the participant experiences before the paired comparisons and link the discussion to their questions. | Describe two runs of one car in ordinary language before the reader sees any search notation. An extra screenshot would add little to this control question. |
| Zones, 2025 | One workflow diagram is followed by results grouped by opening and by initial size. The paper examines both reducible and irreducible cases. | Explain what it means to reuse a strategy across states versus sharing inputs at selected times. Give an example where the usual ordering reverses. |
| Diversity, 2025 | Strength and the desired behaviour appear on different axes. Example moves help interpret the training curves. | Report the failed Probe prediction alongside the improvement in saved times. A fast improvement and a finish are different objectives. |
| Turns, 2025 | On pp. 4–5, one action and a whole turn are drawn separately. Repeated tables compare maps of increasing size, followed by explicit limitations. | A reader should see why four two-second positions permit more choices even when the shared duration is unchanged. |

## Reproducing the measurements

[Passage annotations](passages.csv) give the DOI, one-based inclusive line ranges for each chapter and a SHA-256 hash of its layout text. [Metrics](metrics.csv) contains the per-paper results. The [measuring script](../../../../tools/acg_writing_profile.py) works offline with Python 3.11+ and Poppler. The reference extraction used `pdftotext -layout` 24.02.0. Supply legally accessed chapter PDFs named for the first column in the annotations. For instance, the UCT file is `uct.pdf`. Generate the baseline from Git in the same private directory.

```sh
git show 893573f:docs/research/acg-followup/paper.pdf > "$PRIVATE_DIR/before.pdf"
python3 -B tools/acg_writing_profile.py --pdf-dir "$PRIVATE_DIR"
```

The script checks the exact layout-text hash first. A different chapter version or Poppler release can change line wrapping. Review the selections again in that case. The method joins line breaks, normalizes ligatures, drops selected run-in headings and numeric citations, protects common abbreviations and decimal points, then splits prose at sentence endings. It excludes running heads, declarations, bibliography, most footnotes, displayed mathematics, figure contents, captions and table bodies. Enumerations and inline notation can still affect token counts. It uses the same rules on the baseline and revision. Counts of sections, references and numbered displays were checked against the chapters. No caption or paragraph text is stored in the CSV files. Compute the medians above over the fifteen chapters with one vote per chapter.

Interpret small differences cautiously. Sentence boundaries near equations, abbreviations, hyphenated line breaks, names, list items and inline headings are approximate. A shorter abstract, more figures or longer sentences have no demonstrated effect on acceptance. Use the measurements to locate explanations worth revising, then test the result on readers.
