# How ACG papers explain a game search experiment

Sam Ethan Mathew’s PolyTrack article, editorial study of 2 January 2027

[Download the offline comparison](https://github.com/SamEthanMathew/polybot-research/raw/main/docs/research/acg-followup/style/explore.html) and open it in a browser. Select **Best Papers** to see the three award winners, **2023 & 2025** to see the six recent chapters, or **All 15**. Compare 26 measures and select any chapter to read how it frames its results. The [local copy](explore.html) includes every figure note. Publisher links require a connection.

The most useful pattern in these papers is **a small game situation that teaches the comparison**. Readers can follow a die roll, a board transformation or an error in a search tree before they encounter the full experiment. For PolyTrack, one pair of Desert 1 laps can teach all three distinctions that matter. A lap supplies controls, an opening receives them, and an assignment chooses one sequence for each opening.

The [2027 call](https://icga.org/?page_id=4211) specifies an identified English LNCS PDF of at most 12 pages including references. Everything below is editorial evidence from a deliberately selected sample. Earlier proceedings include longer revised chapters. Their length and their publishers’ page furniture do not determine the 2027 submission layout.

## What changed in the paper

Compare the [original introduction and article](https://github.com/SamEthanMathew/polybot-research/blob/893573f/docs/research/acg-followup/paper.pdf) with the [revised 12-page article](https://github.com/SamEthanMathew/polybot-research/blob/28ec148/docs/research/acg-followup/paper.pdf). In the revision the first example shows the same eight trials grouped in two ways. A later figure puts the choices made in advance beside what is feasible if all outcomes are known. The final section returns to a case where the preferred restriction costs time.

![The abstract fell from 217 to 151 words and from 18 to six numerals. Average sentence length rose from 12.9 to 16.9 words. ACG chapters had a median mean of 20.5.](comparison.svg)

| Reader's question | Decision in the revision | Evidence still worth checking |
|---|---|---|
| Why reuse controls if both laps finish already? | The opening states a constraint on plans that branch. The title asks which part they can share. | No end-to-end saving in time or storage has been established for a larger planner. |
| Which car drives which controls? | On p. 2 the row fixes the opening. Each letter names a supplier. The reader can count the two successful ways of sharing an ending on Desert 1. | Both panels show the same trials. Sharing means both cars use A’s ending or both use B’s. Exchanging endings still uses two different endings. |
| Which count belongs in the abstract? | Use pairs throughout. Give 31 versus seven, then distinguish checking both endings, choosing one and keeping separate controls. | All 69 qualifying pairs came from searches on familiar tracks. Most of their Standard openings occurred earlier. |
| How can 31 pairs yield 99 individual finishes? | The results add a second finish on 31 pairs to 68 first finishes. The table and figure say which unit they count. | First and Last are optimised with access to all eight outcomes. Choosing the faster lap’s ending in advance gave two finishes in 22 pairs. |
| Does halving the trial count halve the work? | Report the full cost in §6.1 and the cost of deciding whether a pair can finish in §6.3. Explain the difference with cheap failures. | The four-trial restriction retained 30 of 31 shared-ending pairs, costing 76.8% with complete evaluation and 87.5–90.6% with both searches allowed to stop early. |
| Where does the conclusion fail? | Revisit the lost pair on Winter 4 and the time penalty on Summer 7. Include the unsuccessful prediction for Probe. | The four-trial calculation and matched order analysis are retrospective. The predictions used in the paper are identified separately. |

The [opening and closing analysis](framing.md) follows every chapter from question to claim. The [figure inventory](figures/README.md) explains the coding and lists alternative readings. The [reading notes](#reading-notes-for-the-revision) connect individual examples to decisions about the article.

## Evidence base

I compared **15 full, published Springer chapters** from seven Advances in Computer Games editions. The selection covers game search, sequence inference, optimization, a physics game and studies of player experience. Six come from the last two editions. I used the published chapters for consistent counting, even where open author manuscripts differ. Some require institutional access. All counts refer to the linked edition, with the meeting year shown. The chapters and their extracted text stay outside this repository.

- The [2011 Best Paper record](https://kishimoto1974.github.io/awards/) names Hashimoto et al. on accelerated UCT.
- [Paderborn’s award announcement](https://cs.uni-paderborn.de/en/ceg/news/news-single/best-paper-award-at-advances-in-computer-games-2015-1) names Graf and Platzner for 2015.
- The [2017 editors’ preface, p. v](https://link.springer.com/content/pdf/bfm:978-3-319-71649-7/1#page=5) identifies Bonnet and Viennot’s solving paper. I excluded their companion chapter because the two share introductory material. [Neller’s publication record](https://cs.gettysburg.edu/~tneller/papers/index.html) identifies the Farkle chapter as **second place**.
- I left award status unclassified for the other papers. This sample excludes the separate [Computers and Games series](https://icga.org/?page_id=3030). No rejected submissions or referee reports enter this comparison. The sample cannot estimate acceptance chances or identify what caused an award.

Across **175 pages**, the sample contains **64 numbered figures, 31 tables and 11 algorithms**. The selected body passages contain an estimated **50,569 words in 2,386 sentences**. Statistics below give each published chapter one vote, regardless of length. The drafts play no part in the published medians.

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
| **Revised 28ec148** | 12 | 7 | 5 | 2 | 2 | 0 | 18 |

![Figure purposes by chapter. Nine of the 15 begin with a worked case or method. All three award winners include a case.](figures/sequence.svg)

The first numbered figure typically appears on page four. In the ten chapters that show measured outcomes in figures, the first such figure typically appears on page seven. Three winners use two, three and eleven figures respectively. A worked case occurs in each of the three, at different points in the argument. Of 64 figures, 20 illustrate cases and 20 report measurements under the primary coding. Another reading is plausible for 22 figures, so the tie should receive little weight. The [coding notes](figures/README.md) include a sensitivity check.

### Sentence length and allocation of space

The table follows the same chapter order. Each statistic on sentence length uses narrative prose from the introduction through the closing section, omitting the abstract. P90 is the word count at the 90th percentile. The closing count includes Farkle’s separate future work section. Counts are approximate, especially for equations, abbreviations and lists.

| Study | Abstract words | Abstract sentences | Intro words | Closing words | Body words | Mean | Median | P90 | Under 10 (%) | 30+ (%) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| UCT | 103 | 4 | 616 | 155 | 3662 | 22.7 | 21 | 36 | 3.1 | 19.9 |
| Adaptive | 105 | 6 | 373 | 251 | 3170 | 20.7 | 18 | 31 | 12.4 | 13.7 |
| EinStein | 115 | 4 | 590 | 199 | 3209 | 20.8 | 19 | 35 | 8.4 | 20.1 |
| Farkle | 82 | 3 | 416 | 667 | 3299 | 24.3 | 21.5 | 39 | 6.6 | 27.2 |
| Curling | 89 | 6 | 329 | 126 | 3770 | 18.6 | 17 | 28 | 9.9 | 8.4 |
| Tetris | 145 | 7 | 459 | 223 | 3430 | 18 | 17 | 28 | 11 | 7.9 |
| Decomposition | 104 | 5 | 537 | 148 | 4064 | 20.4 | 18 | 34 | 6.5 | 14.6 |
| Halving | 77 | 4 | 456 | 228 | 3920 | 24.3 | 23 | 39 | 6.2 | 28.6 |
| Ludii | 98 | 4 | 464 | 110 | 3367 | 30.3 | 29 | 44 | 3.6 | 48.6 |
| Endgames | 145 | 5 | 360 | 184 | 2469 | 19.8 | 18 | 31 | 7.2 | 12 |
| Inference | 81 | 4 | 362 | 293 | 3905 | 20.2 | 19 | 34 | 12.4 | 13 |
| Wind | 234 | 10 | 654 | 491 | 2741 | 20.5 | 20 | 31 | 6.7 | 12.7 |
| Zones | 187 | 10 | 472 | 97 | 2906 | 19.1 | 19 | 27 | 2 | 5.9 |
| Diversity | 136 | 7 | 196 | 281 | 3490 | 22.8 | 22 | 35 | 3.9 | 23.5 |
| Turns | 211 | 8 | 511 | 282 | 3167 | 19.8 | 19.5 | 28 | 5 | 6.9 |
| Draft 893573f | 217 | 14 | 297 | 277 | 3489 | 12.9 | 12 | 20 | 34.7 | 1.1 |
| Revised 28ec148 | 151 | 8 | 367 | 353 | 3934 | 16.9 | 17 | 25 | 9 | 3 |

### Language and evidence density

“We” is the number of occurrences per thousand body words. Numeric density counts written numerals per hundred body words, including section numbers in prose and game dimensions. Spelled-out quantities do not count. Caption length counts words per numbered figure, including plotting credits in our article. The two rightmost columns give words per sentence in each section.

| Study | Numbers in abstract | We / 1,000 | Numbers / 100 | Caption median | Intro mean | Closing mean |
|:---|---:|---:|---:|---:|---:|---:|
| UCT | 0 | 6.3 | 2.3 | 20 | 19.9 | 25.8 |
| Adaptive | 1 | 14.8 | 3.2 | 4 | 20.7 | 15.7 |
| EinStein | 6 | 15 | 5.5 | 25 | 19.7 | 24.9 |
| Farkle | 3 | 10.9 | 4.5 | 7 | 23.1 | 18.5 |
| Curling | 0 | 21.5 | 1.7 | 5 | 17.3 | 21 |
| Tetris | 0 | 0 | 2.7 | 17 | 17.7 | 15.9 |
| Decomposition | 2 | 7.1 | 1.9 | 43.5 | 17.9 | 24.7 |
| Halving | 0 | 11 | 3 | 46 | 22.8 | 20.7 |
| Ludii | 2 | 7.7 | 1.6 | 34 | 33.1 | 27.5 |
| Endgames | 0 | 18.2 | 1.7 | 12 | 17.1 | 36.8 |
| Inference | 0 | 15.9 | 3.3 | 14 | 15.1 | 22.5 |
| Wind | 0 | 0 | 2 | 12.5 | 20.4 | 22.3 |
| Zones | 3 | 8.3 | 1.7 | 3 | 19.7 | 19.4 |
| Diversity | 0 | 11.7 | 2.8 | 34 | 19.6 | 23.4 |
| Turns | 3 | 17.1 | 2.6 | 3 | 23.2 | 23.5 |
| Draft 893573f | 18 | 7.2 | 8.4 | 41 | 14.8 | 12 |
| Revised 28ec148 | 6 | 17.3 | 5.8 | 37 | 17.5 | 16.8 |

## How the sample reads

**What the averages conceal.** The share of sentences under ten words dropped from 34.7% to 9.0%, within the published range of 2.0–12.4%. The revision still has fewer long sentences than any chapter. Sentences of 30 words or more account for 3.0% against a median of 13.7%. The middle of the revision now carries most of the explanation, with 63.1% of sentences in the 10–19 word range and 24.9% in the 20–29 word range. Preserve a short counterexample when the underlying comparison is difficult to hold in memory.

**Numbers and attribution.** The share of body sentences containing a numeral fell from 47.6% to 46.8%, against 27.6% at the median. The number of numerals per 100 words fell from 8.4 to 5.8, still above the sampled range of 1.6–5.5. One reason to keep the pairs figure is that the reader can consult individual counts without remembering each one in the paragraph. Another is that the figure distinguishes a choice in advance from the best attainable choice. The revision keeps longer captions than the typical ACG chapter, partly to identify units and credit the plotting code.

**Who did what.** A median 8.1% of body sentences start with “We” in the full sample and 11.1% in the six recent chapters. In the racing paper that figure rose from 5.5% to 14.6%. Use the first person to identify who made predictions, chose selection rules or performed a retrospective analysis. A claim about a lap can usually start with the lap or the car instead. The words *can*, *could*, *may* and *might* occur 7.9 times per 1,000 body words in the revision, compared with 5.6 at the median. In game search these words often express feasibility under a constraint. A count of these verbs alone cannot tell whether a paper sounds cautious.

**Opening and voice.** The three award-winning abstracts occupy about 103, 105 and 115 words, in four, six and four sentences. Each establishes the game or the failure of a familiar approach before describing the intervention and what it achieved. Their body prose generally uses active first-person plural to describe decisions. Across all fifteen, thirteen use “we” somewhere in the body. The Tetris and wind studies show that an impersonal style also appears. Verbs such as *compare*, *compute*, *evaluate* and *measure* make the source of a result clear. Prefer “we predicted” for a recorded prediction and “we reconstructed” for a retrospective calculation. In the introduction use the present tense for the game and the question, then the past tense for what was actually run.

**Rhythm.** The median of the papers’ mean sentence lengths is about 20.5 words. The median sentence within a typical paper has 19 words. In the original racing draft the corresponding values were 12.9 and 12. They are now 16.9 and 17. The main problem with the short sentences was the missing connection between them. For instance, a reader needed to work out that the 31 joint finishes and 99 individual finishes came from precisely the same trials. A better sentence names the 68 pairs with at least one success and explains why a second success in 31 of those gives 99. Keep a short sentence when it delivers a counterexample or a limit. Longer sentences are useful where the condition and the conclusion belong together.

**Scope of the abstract.** The full sample’s median is 105 words in five sentences, while the six recent chapters have a median of 166 words. No sampled abstract uses a question mark, even though two titles do. The initial racing abstract asks a good title question again, gives 18 numeric tokens in fourteen sentences and jumps between units. Let the title ask the question. Use a single unit in the abstract, spell out what each run plays, report the result on new searches of the same tracks and say what remains unknown. Keep the unsuccessful prediction in the main results. The revision uses 151 words and eight sentences. Its six numerals are at the upper end of the sample.

**What to show.** The median chapter has six top-level sections, three figures, two tables and sixteen references. The six recent chapters have five figures at the median. The three winners have two, three and eleven figures. A diagram earns its place when it makes a decision checkable. A plot earns its place when readers can compare the same quantity across conditions. A table earns its place when readers need exact values. For PolyTrack the essential displays are a worked assignment, the counts by set, evidence that positions diverge under identical controls, the effect of playback duration and the trade-off between the allowed switches and search cost.

**Closing argument.** In the sample, the closing section usually recovers the question, states what changed and identifies a remaining obstacle. The award papers distinguish a useful technique from what still needs to be tuned or solved. The racing paper answers its title question, distinguishes a per-pair allowance from total simulation cost and states when separate controls do better. It leaves open how much this helps in a larger search.

### What an editor can do with these counts

- **Name the choice before the result.** First ask which four seconds must be shared. Explain when the planner can choose. Then introduce the set of allowed assignments. A reader can reconstruct the ordering from the demonstration without learning the notation in advance.
- **Give each paragraph one comparison.** Put the observation and the condition that makes it true together. Separate which trials finish, which choice a planner could make beforehand, and how much checking costs. Preserve the case where a reader would otherwise infer too much.
- **Use numbers at the point of decision.** In the text, give the result, denominator and a reason to care. Put further counts in an aligned display with the same left-to-right order throughout. Retain enough text that a reader can follow the scientific claim without colour.
- **State what a negative result means.** On Fresh, Probe improved more saved lap times than Fast (21 versus 14) but finished fewer runs (82 versus 88). The distinction is about the search objective and belongs in the article. Details of the verification runs belong in the companion.
- **End with the boundary of the evidence.** The two saved laps already solved the original task. The experiment studies a further constraint. It does not establish generalisation to new tracks or a practical saving in a larger planner.

## Reading notes for the revision

These notes refer to chapter-relative page numbers. Each row names something to borrow at the level of explanation, without reusing prose or artwork.

| Chapter | How the argument works | Consequence for PolyTrack |
|---|---|---|
| UCT, 2011 | A tiny tree on p. 3 makes the misleading choice calculable by hand. A second tree on p. 6 explains why a detail of the proposed update is needed. The conclusion identifies a parameter that still depends on the game. | Show why the cars on Desert 1 can share the last block but fail to finish together if they share the first. Return to the same example before generalizing. |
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
| Diversity, 2025 | Strength and the desired behaviour appear on different axes. Example moves help interpret the training curves. | Report the failed Probe prediction alongside the improvement in saved times. Beating the saved time and finishing are different objectives. |
| Turns, 2025 | On pp. 4–5, one action and a whole turn are drawn separately. Repeated tables compare maps of increasing size, followed by explicit limitations. | A reader should see why four two-second positions permit more choices even when the shared duration is unchanged. |

## Reproducing the measurements

[Passage annotations](passages.csv) give the DOI, one-based inclusive line ranges for each chapter and a SHA-256 hash of its layout text. [Metrics](metrics.csv) contains the per-paper results. The [measuring script](../../../../tools/acg_writing_profile.py) works offline with Python 3.11+ and Poppler. The reference extraction used `pdftotext -layout` 24.02.0. Supply legally accessed chapter PDFs named for the first column in the annotations. For instance, the UCT file is `uct.pdf`. The metrics and charts are reproducible in two stages. First check the distributed paper, the two charts and the offline reader against the checked-in counts and annotations. These two checks do not need any published PDFs.

```sh
python3 -B tools/acg_writing_profile.py --paper-only
python3 -B tools/acg_style_report.py
```

For the full study, generate the baseline from Git in the private directory alongside the fifteen chapters. Use the paper at `28ec148` for the revised measurements. An edit that changes line breaks requires new selections and a new hash.

```sh
git show 893573f:docs/research/acg-followup/paper.pdf > "$PRIVATE_DIR/before.pdf"
python3 -B tools/acg_writing_profile.py --pdf-dir "$PRIVATE_DIR"
```

To refresh the files after checking new selections, add `--write` to the full study command and then run `python3 -B tools/acg_style_report.py --write`. The script checks the exact layout-text hash first. A different chapter version or Poppler release can change line wrapping. Review the selections again in that case. The method joins line breaks, normalizes ligatures, drops selected run-in headings and numeric citations, protects common abbreviations and decimal points, then splits prose at sentence endings. Each numeral with a decimal or thousands separator counts once. A sentence beginning with the exact token “We” counts as a first-person opening. Modal counts use only the four verbs named above. P90 uses nearest rank. All chapter-level rates in the CSV are rounded to one decimal before the medians are taken. It excludes running heads, declarations, bibliography, most footnotes, displayed mathematics, figure contents, captions and table bodies. Enumerations and inline notation can still affect token counts. It uses the same rules on the baseline and revision. Counts of sections, references and numbered displays were checked against the chapters. Figure number, caption word count and chapter page are compared against the [64 individual annotations](figures/figures.csv). No caption or paragraph text from the published papers is stored in the CSV files or the [reader](explore.html). Compute the medians above over the fifteen chapters with one vote per chapter.

Interpret small differences cautiously. Sentence boundaries near equations, abbreviations, hyphenated line breaks, names, list items and inline headings are approximate. A shorter abstract, more figures or longer sentences have no demonstrated effect on acceptance. Use the measurements to locate explanations worth revising, then test the result on readers.
