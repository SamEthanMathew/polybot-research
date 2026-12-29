# ACG internal review, 28 December 2026

**Scientific recommendation — strong accept, worth an internal shortlist.** The most interesting result is the gap between what a shared block could achieve with hindsight and what an editor achieves by choosing the faster saved lap. Requiring the same first block accounts for 83 of 86 whole-window conflicts on five tracks and all 37 on nine more. Even the best last-block assignment on the nine tracks gets 91 finishes against 103 with each car's own window. That limit makes the paper worth discussing. This is an independent AI assessment. ACG has made no decision.

I read and visually inspected all 12 article pages. I checked the separate 54-page companion, especially pp. 34 and 39–41, the source ZIP and the submission text. I assessed only the completed results in these files.

| Frozen item | SHA-256 |
|---|---|
| Article | `65a5fbff08ea888dd6e924b514eebf916bff50968d51f0c0282fe33302ff6867` |
| Companion | `46f015b68f10b5f9cbe6d011dea26ea7f1a999d079d2751945ad041d9ccebd05` |
| Source | `9205787aeaff67b3fe6540239087fd49a7ffbc58e909575bdd25c8a2aa0a290c` |
| Submission | `a482ca550af0bc0d316c0909757ab34646fea749970c824c79abc1278abcd749` |

## What should survive the last cut

Keep the title, the Desert 1 reversal on p. 1 and its return in §5.3. They turn a racing observation into an identifiable game-search question. Ginsberg's feasible deals, Li et al.'s common action and Murphy's common futures give reviewers good reasons to regard intersection itself as familiar. The contribution lies in crossing actual windows and openings, fixing the handoff, then measuring the separate costs of agreement on each part. Keep the three cases in which each individual constraint is feasible but the joint constraint fails. Their worked example in the companion, p. 41, is excellent.

The strongest rejection argument is narrow scope. Conditioning on two successes, recycling seven and 19 Standard openings, using known layouts and seeing both mixed orders before the sharing analysis all matter. Preserve those facts, the equal-prefix results and the restriction to the tested menu, guides and streams. The maxima apply per pair with separate replanning. They give no guarantee for a new planner or a policy across recurring openings. The study measures attempted edits. An editor can retain both verified laps.

## Priority edits

1. **Pages 1, 7–8.** The abstract's conditional counts match companion p. 41. Distinguish those pairs from receiver counts within the article. Replace the repeated 234 and 148 in §5.3 with “In 113 of 122 pairs each opening had a successful window (Table 3).” Replace the repeated 106 of 108 on p. 8 with “Both openings had a successful choice in 52 of 54 pairs.” In Table 3 use “N counts receivers. Free maximises finishes without constraint. Both, First and Last require agreement on both blocks or the indicated one.” “Sharing neither” could forbid coincidental agreement. Add “with hindsight” to the abstract's first sharing result and identify the tighter allowance as 300 ms.
2. **Page 9.** “Every first action failed because of controls” implies a causal rescue that the shorter lookahead fails to deliver. Prefer “In those 100 pools every proposal was rejected for a miss in the replaceable forecast.” In Fig. 4 use “Right, work per 244 attempts, including steps saved by cutoffs.” The left bars partition 244. Figures 1–3 already give a readable sequence from divergence through recovery to the fixed-handoff comparison. Keep Fig. 3 beside the nine-track evidence.
3. **Pages 8 and 11.** Say “the faster saved lap's last block” instead of “faster-ending”. Alongside 76 vs 103, point out that even the best permitted ending gives only 91. The intact guide check supports stability of the duration contrast. It cannot by itself establish the ordering of mixed-block maxima under a different guide.

## Space for two additional results sentences

Replace both guide paragraphs on p. 8 with the following, saving about 50 words and retaining the counts. For legibility, use a thin space between successive pairs of counts.

> For intact windows, vary the guide for proposals, matching and scoring. Keep playback, starting deadlines, cap and stream fixed. Under Start, Standard and Once, own/borrowed finishes were 100/61, 103/60 and 99/57 at 3 s, then 103/16, 103/16 and 99/17 at 8 s. D(8)−D(3) was 44.4, 40.7 and 37.0 points, or 40.9, 31.8 and 20.5 in the 22 of 54 pairs where Standard differed from Start.
>
> After eight borrowed seconds, 14 finished under both solution guides, three only under the donor's and two only under the receiver's. Including eleven playback failures, six of 108 outcomes varied across guides. Choosing among all three with hindsight allowed 19 finishes.

Spend one sentence on First and Last for each additional fixed guide across all 108 receivers. Spend the other on sensitivity in the 22 distinct-guide pairs or the most consequential exception. Separate guide choice from block selection. If space tightens, drop “Sharing just the first or just the last allowed 151 and 230 finishes” and name “Last minus First” in the next sentence. Table 3 retains the counts. Shorten “When to Skip Search” so Table 4 no longer interrupts a sentence after “it”.

## Production and author decision

The [ACG call](https://easychair.org/cfp/acg2027) allows 12 pages including references and requires an identified English LNCS PDF, original work and no concurrent submission. The deadline is 15 January 2027, 23:59 AoE, equivalent to 16 January at 11:59 UTC. Submit the article alone. The call gives no extra appendix allowance.

The [linked template](https://www.overleaf.com/latex/templates/springer-lecture-notes-in-computer-science/kzwwpvhwnvfj) matches the supplied class 2.25 and bibliography style. The 183-word abstract matches the submission after normalising line breaks and punctuation. Identity, affiliation, contact, title and keywords agree. Fonts are embedded, figure descriptions are supplied and the matching build logs show no overfull boxes. I found no layout blocker. Synchronise submission text after edits.

**Author approval remains outstanding.** Pages 3 and 11 describe substantial AI involvement, with funding and interests addressed. The [author code](https://www.springernature.com/gp/authors/book-authors-code-of-conduct) and [publisher AI guidance](https://group.springernature.com/gp/group/ai/ai-guidance-for-researchers-editors-reviewers) call for human intellectual responsibility and caution against AI writing an entire manuscript or interpreting the data. Sam must independently assess and articulate the interpretation, critically revise the text, verify evidence and references, and check the declared models, dates, prompt account and extent of assistance against the actual record. Preserve an accurate disclosure. The numerical charts fall within the simple graph exception. No internal review can establish human authorship or confer publisher clearance.
