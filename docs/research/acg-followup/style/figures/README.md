# Visual roles in 15 published ACG chapters

All 64 numbered figures on 52 distinct chapter pages were inspected in context. Each row in [figures.csv](figures.csv) identifies a chapter using its key in the editorial study, a figure number and a one-based page within that chapter. All text in the reading notes is original commentary. The source chapters are excluded. [chapters.csv](chapters.csv) gives the primary purpose of each numbered figure in order and counts by chapter. In a sequence, read each digit as one figure, from left to right.

![Each row traces a chapter’s figures from the first through the last, using letters and colours for their main purposes.](sequence.svg)

Return to the [comparison and award sources](../README.md).

## Coding key

Classify by the main question answered in the surrounding argument. One numbered caption receives one vote, regardless of the number of panels. Separately numbered neighbours each receive their own vote. The form column describes the graphic independently of the claim. For example, a search tree can diagnose a specific failure or explain an operation.

| ID | Role | What can the reader learn? | Figures | Chapters | First figure in chapter |
|---|---|---|---:|---:|---:|
| 1 | Case | What happens in a selected position, action sequence or worked counterexample? | 20 | 9 | 5 |
| 2 | Method | How does an operation, encoding, definition or study procedure work? | 14 | 9 | 4 |
| 3 | Measurement | How do measured outcomes vary across trials, conditions or budgets? | 20 | 10 | 4 |
| 4 | Solution | What values or optimal choices follow from solving a game? | 6 | 2 | 1 |
| 5 | Setting | What game, tool or visual environment did participants encounter? | 4 | 2 | 1 |

A board depicting a particular success or failure is a case. A board depicting an operation that readers should repeat on other inputs is a method. A board that encodes a general optimal strategy is a solution. A comparison over sampled trials is a measurement, including a tabular figure in the decomposition study. A player-facing view belongs to setting, including the wind study's title graphic. The Tetris protocol diagram is a method because it explains the order and grouping of the tests.

The alternative ID and decision note mark 22 figures for which another reading is plausible. The codes reflect a single editorial reading. They carry no estimate of inter-rater reliability. If every flagged item simultaneously took its listed alternative, the five counts would become 19, 11, 25, 5 and 4. This sensitivity check leaves nine of the fifteen papers starting with a case or method figure. It describes the listed alternatives only. Equal counts for cases and measurements in the primary coding are sensitive to these choices.

## Interpreting the sequence

A case or method accounts for nine of the fifteen first figures. The median first figure appears on chapter page four. Among the ten papers with measured comparisons in numbered figures, the median first such figure appears on page seven. Tables can report evidence earlier. Three chapters use no numbered measurement or solution figure, so absence of one says little about the amount of evidence in the paper.

All three Best Paper winners include a worked case under this coding. In the 2011 winner a misleading tree is followed by a tree showing how a proposed change works. The 2015 winner introduces a performance plot, presents one difficult board and returns to measurements. In the 2017 winner the sequence proceeds from an initial position through transformations to exact values and opening strategies. This last chapter accounts for five of the six solution figures.

In 2023 and 2025 together, six chapters contain thirty figures. Thirteen are cases, four explain methods, ten report measurements and three establish the setting. The mix depends strongly on the selected papers.

Six chapters combine both a case figure and a measurement figure. The case precedes the first measured comparison in three of them (Tetris, inference and zones). A measurement figure comes first in the other three (adaptive playouts, endgames and diversity). Either order can work. For PolyTrack, beginning with the eight Desert 1 trials lets readers learn how openings and suppliers differ. The counts by track set can then use familiar labels.

## Checks and caveats

The figure numbers are contiguous within chapters. The page of the first figure, each chapter's figure count and its median caption token count agree with the existing measurement script. A caption in an equation-heavy chapter can contain symbols or intervals that tokenisation omits. Counts of illustrations, individual panels, image objects and photographs would answer different questions. These classifications describe a deliberately selected sample of revised chapters. They are not venue rules.
