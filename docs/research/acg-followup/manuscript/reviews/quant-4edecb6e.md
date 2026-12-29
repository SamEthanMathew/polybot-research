# Quantitative referee report on interim 4edecb6e

29 December 2026. I read the 12-page article and its numerical companion and checked the main contrasts against the closed reduced records. I recommend revision for interpretation. The primary result survives my checks. I found no arithmetic error in the headline comparison.

## Revisions in priority order

### 1. Show when the lap-time comparison has something to test

Article p. 8 and companion p. 66, Tables S93–S94. The stated totals are correct, but most matches in the direction from First to Last are automatic. If a First assignment finishes on only one opening, keep its exact window there and give the other opening the required common ending. A double failure places no restriction. The only informative targets have two finishes.

| Starting guide | All pairs where Last matches First | Automatic because First cannot finish both | Last matches First among jointly feasible pairs | Reverse on those same pairs |
| --- | ---: | ---: | ---: | ---: |
| Five | 115/122 | 92 | 23/30 | 11/30 |
| Nine | 51/54 | 39 | 12/15 | 7/15 |
| Fastest | 67/69 | 62 | 5/7 | 5/7 |

Here jointly feasible means First and Last can each finish both openings, possibly using different assignments. Every First-feasible pair under starting guidance was Last-feasible. On Fastest these seven pairs split into one favouring Last on time, one favouring First, four matching both ways and one matching neither way. The prospective advantage is in **whether both openings can finish**. The fresh evidence for better time preservation once both constraints can succeed is mixed.

Keep the planned all-pair counts. Add the conditional comparison as a descriptive explanation. A compact sentence for the article would be “With both constraints capable of two finishes, Last matched every First time target in 23/30 and 12/15 pairs, versus 11/30 and 7/15 in reverse.” In the companion, qualify “This 130 ms delay was the largest” with “from First to Last”. The reverse direction reaches 260 ms.

### 2. Keep receiver cases, distinct prefixes and rescued pairs separate

Abstract, Table 3 and §7. “Across 138 openings” sounds like 138 distinct opening histories. I count 87 distinct Fastest prefixes by layout, cut and input digest, comprising 18 Standard and 69 Once. Use “Across 69 qualifying pairs (138 receiver cases)”. The 24 additional finishes translate to 24/69 more pairs permitting both finishes, or 24/138 = 17.4 percentage points on the receiver scale. The spread across layouts is worth one clause. The 24 gains occurred on 10 of the 12 represented layouts. Each of the other two tied. Two of the 14 attempted layouts supplied no eligible pairs.

In the abstract, each conflict already admits one finish. “Restored the missing finish in 82 of 86 pairs” makes the gain clear. Add “all three among the 82” to explain why the counts cannot be added. On Fastest the same decomposition gives 24 of 52 conflicts resolved by freeing the first block, zero by freeing the ending and 28 by neither relaxation.

### 3. Qualify cost comparisons where the reader encounters them

Article p. 8 follows a table with all three panels. Its “less than 0.8% above Free” applies only to Five and Nine. The largest finite premiums for either single-block constraint were 0.60090%, 0.79095% and 2.05374%, respectively. The Fastest maximum is Last on Summer 2 replicate 6, adding 84,061 steps over 4,093,073. First is impossible there. State the scope explicitly. The range of finite premiums says nothing about the pairs losing a finish.

Figure S8 now uses the intended 122/54/69 pairs for absolute caps and 113/52/59 for multiples of Free. I find no aggregate reversal on either scale. On Fastest, First was cheaper on three of the seven jointly feasible pairs and Last on two, with two ties. Aggregate coverage and same-pair cost rankings answer different questions.

The 3.94-fold playback-order comparison on article p. 6 uses search steps alone. The three Probe versus Fast comparisons include standardised direct checks and both probe drives. Mark the former “excluding verification”. On Fastest, Probe used 1.23% less charged work while finishing six fewer cases. A failed attempt can stop early. This is no evidence that probing makes the planner more efficient. In §8 use “would have skipped” for the handoff screen because the outcomes come from the full runs.

### 4. Explain two apparent one-count discrepancies

In §7 Probe gained one finish on each of six pairs and lost on eleven pairs, including a two-finish loss. Hence 82 versus 88. On Nine, ten gains and two losing pairs likewise give a net seven because one loss cost two finishes. Add “one loss cost two finishes” to the Fastest text or Table S89 discussion. In §5.2 describe “the same two **planned** mixed sequences”. Five early borrowers stopped before completing the full window, after playing all four borrowed seconds.

## Checks that support the paper

- I rebuilt the 1,708 original assignments and matched Table 2 by receiver and Table S2 by planned window. The 216 nearby three-second comparisons use fixed windows. The two different discordance counts are compatible. The median 1.25 cm, 2.69 cm and 1.77 cm separations round correctly.
- Exact resampling of the 40 generation labels yields 26,540 total/count states with mass summing to 40⁴⁰. The 2.5th and 97.5th percentiles are 42.400 and 58.203125 points for the change in the own-minus-borrowed gap. Keep this interval conditional on the selected pairs and confined to that contrast. The exact method was added after the original simulation-based interval. I would retain the companion’s distinction.
- The Fastest Last minus First difference with equal track weights is 15.9474206 points. Both 15.9 in the article and 15.95 in Table S89 round correctly from the unrounded value. The prefix-weighted contrast is 17.5694444 points. The three guide comparisons in Table 4, including the 22-pair distinct subset and Desert 5 reversal, reproduce.
- The independent work and time checks matched all 245 work cases, 519 budget intervals and 353 timing cases. These are reused observations. The new streams provide a prospective test of the fixed predictions on familiar layouts. The cost and time questions were specified during generation as supplementary analyses. The finish-count advantage reproduced and the Probe prediction failed. Keep both visible.

I did not run the game, inspect private records or audit unfinished trace diagnostics. This is a numerical and interpretive review of the specified snapshot.
