# Author review copy

**Which Part of a Racing Plan Can Two Branches Share?**  
Sam Ethan Mathew, Carnegie Mellon University, Pittsburgh, PA, USA

This is a local candidate for Advances in Computer Games 2027. The conference has received no submission from this work. The author has yet to approve the evidence, interpretation and text.

The 2 January revision fits twelve pages including the references, five figures and two tables. Recheck the page count after any further edits.

## Start with the paper

Read `paper.pdf` as the complete initial submission. The [ACG call](https://easychair.org/cfp/acg2027) specifies English, LNCS style, the author identified and a maximum of twelve pages including references. It calls for a PDF uploaded through [EasyChair](https://easychair.org/conferences/?conf=acg2027). The call gives no extra page allowance for an appendix. Keep the review bundle and separate numerical companion out of the initial PDF.

The published deadline is **15 January 2027, 23:59 AoE**. This corresponds to Saturday, 16 January at 11:59 UTC or 06:59 EST in Pittsburgh. Confirm the live portal and allow a buffer. The meeting is on site in Taipei on 14–15 May 2027. Confirm attendance plans before committing to presentation.

| File | Purpose |
|---|---|
| `paper.pdf` | Identified conference paper for the author to approve |
| `submission.txt` | Title, author, affiliation, email, abstract and keywords for comparison with the portal |
| `numerical-supplement.pdf` | Separate detailed results, controls and limitations |
| `window-explorer.html` | Offline view of both block sizes, guide changes, repeated draws, joint choices, two smaller searches and retries |
| `paper-source.zip` | Source for both PDFs, plots, tables, class, bibliography style and figure descriptions |
| `replication.zip` | Original numerical archive, with its original report and earlier version of some tables |
| `followup-numerical.zip` | Revised analyses, new experimental ledgers, study plans and checks |
| `reference-audit.md` | Reference and claim checks to complete against the source texts |
| `AI-USE.md` | Scope of research and writing assistance, sources of guidance and an unsent inquiry |
| `SHA256SUMS` | Local file-integrity list for the other ten files in this review copy |

## Questions to resolve before approving the paper

### What the planner knows

1. Reproduce the Desert 1 example. Standard and Once share draws through the disputed choice. Of 200 paired searches on five tracks, 122 produced two solutions. Exchanging the remaining controls gives two attempts per pair. Compare the time limit for complete exchange with the shorter limit and checkpoint rules for recovery.
2. Recalculate the own-minus-borrowed gaps at three and eight seconds from the paired counts. Keep both directions within a pair. The resampling conditions on tracks and qualifying pairs. Examine the Winter 5 exception and the 216 nearby comparisons with identical inputs.
3. Follow a failed playback and a rejected forecast. Review six playback exits, 40 empty first pools involving the first commitment and 100 failures from the forecast alone. Explain why removing checkpoint cutoffs allowed all 146 cases to act but rescued no finish. A policy that changes earlier moves can lie outside a bound derived at the first empty decision.
4. Check both runtime reports and the separate Chrome tests on two laps that failed with the modified bridge. Review the 432 single-trace checks and the corrected count of zero late crossings. Matching exposed fields and decisions cannot establish that the complete state is identical.

### When agreement costs a finish

5. On the original Desert 1 pair, A finishes with AA or AB and B with BA or BB. Confirm why either common ending works, even though no common first block works. Show why the two restrictions have the same mean under uniform assignment. Coin instead keeps each car’s own first block. Identify cases that can finish both cars separately but lack a common window.
6. Of 72 pairs on Nine, 54 qualified. Review which guides were identical, the three different answers on Desert 5 replicate 1, and the 130 ms delay under Last on Summer 7 seed 10 worker 4 on Five. A double finish can still be undesirable to an editor.
7. Compare the predictions on Fresh with the 69 qualifying pairs on 12 familiar tracks. The savings and improvements of Probe are distinct from its primary objective of finishing more often than Fast. Confirm the 88 versus 82 result, the cost of both probes and the 122 finishes after keeping the original controls. Check the change of units from Table 2 to Fig. 4. The same records give 22 pairs with both cars home for Fast, 18 for Probe and 55 for Own.
8. Check the three repeats on the same 69 pairs. Distinguish reoptimising every round, reusing an original maximiser and fixing an assignment after seeing all rounds. Revisit the required change of ending on Summer 5 replicate 1. Try one pair per Standard prefix and explain why the transfer comparison can reverse.

### Which decisions could be made in a search?

9. In the four-position view, compare sharing positions 34 with 24. The two-pair advantage on Nine disappears without Summer 1. Reconstruct the smaller searches from Desert 2 replicate 5 and Winter 4 replicate 7. Under Keep 1 each car keeps position 1. Keep 2 instead keeps position 2. Each tests eight windows per opening, including the same two previously recorded windows. Check the outcome and cost of testing the other twelve on Fresh. Only the Fresh comparison of the smaller searches had its direction recorded beforehand.
10. Trace ABFF and BAFF on both openings, with F the faster saved lap. Count individual successes in the swap and distinguish them from pairs in which both cars finish. Compare Fast and the two retries. Retaining a success and spending another trial only after failure changes the cost.
11. For two four-second blocks, reconstruct how a search could determine whether a double finish exists. The retrospectively reconstructed order must pay for every attempted trial. Inspect the work needed for both positive and negative decisions. Verify why the worst of 128 fixed orders can lead at each equal per-pair step cap even when settling all pairs costs more steps. Check the reversals on Five, with a two-query cap and under changes to the weights on repeated Standard prefixes. All order combinations reuse the same data. Compare these searches with the separate retrospective calculation on page 91 of the companion. Exhausting the four trials that retain each first block kept both finishes in 30 of the 31 Fresh pairs that could share an ending. It used 76.8% of the eight-trial cost. With both searches stopping once the answer is known, check why the share rises to 87.5–90.6% over eight matched orders. Inspect the missing pair on Winter 4 replicate 4.

### Submission decisions

12. Verify the cited claims against the source works, including technical reports. Confirm that the [earlier public draft](https://github.com/SamEthanMathew/polybot-research/blob/c266ad84d6dd7190b2991ede1cf886a698a361ee/docs/paper/acg2027/dec17/paper.pdf) is described accurately, the current research is original and there is no concurrent submission.
13. Confirm sole authorship, affiliation, correspondence address, funding and competing interests. The draft omits ORCID. Review `AI-USE.md` and any guidance from the chairs. Make your own substantive revisions and sign off on the exact PDF and form fields only after scientific review.

## Recheck the files locally

Unpack each inner archive into a separate, empty directory. From the outer review folder, `sha256sum --check SHA256SUMS` tests file integrity on Linux.

- In the source directory, run `make both` with pdfLaTeX, latexmk, BibTeX and the fonts listed in `source-notes.txt`. Compare `build/paper.pdf` and `build/appendix.pdf` with the two supplied PDFs.
- In the follow-up numerical directory, use CPython 3.12 and run `python3 -B -E -S tools/acg_followup_verify.py`. Read the archive's README for the scope of checks and plot dependencies.
- In the earlier numerical directory, follow its own README and pinned package list. The optional `--report` rebuilds its historical report. It has a different scope from the current companion.

These checks start from reduced records. Replaying the original physics requires separate access to the game, recordings and research environment. Keep correspondence and private inputs out of distributed files. Kodub permitted research use of PolyTrack and prohibited automated leaderboard uploads. Do not infer permission to distribute game assets or the private recordings. Decide where to provide the permitted evidence after checking data rights and conference guidance. No public deposit of this review bundle is implied.
