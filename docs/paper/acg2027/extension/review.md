# Independent internal ACG review, 17 December 2026 UTC

**When Can Search Reuse a Fast Racing Replay?** Sam Ethan Mathew

| Reviewed PDF | SHA-256 |
|---|---|
| [Local author copy](paper.pdf) | `47ad5674732ffe1a773e86e5702e9c133dcd61fad91d3cd4475c14be0cbbe760` |
| Public copy, `docs/paper/acg2027/dec17/paper.pdf` | `e98397f121d852c2440100910b30ae2158f93ca082163084c182f30b99605131` |

**Scientific recommendation — strong accept. I would shortlist both versions for a top-paper award on scientific merit.** The paper gives game-search researchers a practical test of when a stored solution supplies useful guidance and when its actions actually work. I found no scientific blocker for the claims made in these PDFs.

Figure 2 is the clearest addition. Of 161 distinct leading prefixes, restarting the controls at the matched row left 123 with a projected gain three seconds later. Only 101 reached the next checkpoint and 58 led there. None finished within the allowance. The different checkpoints in time and the selection of successful prefixes are explicit. The one partial gain after retiming keeps the conclusion appropriately narrow.

Section 6 fixes the match rule, then separates changing both penalties throughout a pass from changing only the first disputed commitment. The 350 ms bound follows from the two rankings and applies to one decision. Rescoring 51,600 endpoints tests local sensitivity to clock resolution. Table 4 retains failures and ties and its totals agree with the text. The distinction between fewer finishes and more improvements is convincing on these starts. The interval for Once includes zero, and the broader five-track comparison remains sensitive to track and seed dependence. Neither establishes a general advantage on unseen tracks.

**Presentation and scope.** I inspected the rendered pages and compared both PDFs. Page 1 omits the correspondence marker and email in the public copy. Pages 2–12 render identically. Both fit the [ACG 2027 call](https://icga.org/?page_id=4211) at 12 LNCS pages including 20 references. The 205-word abstract, three figures and four tables are readable. For the author's next edit, replace “They isolate the penalties” on p. 9 with “These paired comparisons isolate the joint effect of the two penalties on initial passes.” The current pronoun could refer to costs.

This review covers the manuscripts, their internal consistency and the scientific interpretation. I relied on the team's completed numerical audits for the new results and did not access private simulations. Human author review, verification and approval remain pending. This internal recommendation conveys no ACG decision or authority to submit.
