# ACG internal review of the sharing experiment

28 December 2026 UTC. I read and visually inspected all 12 pages of the [frozen interim manuscript](../../snapshots/interim-0be9d01d.pdf), SHA-256 `0be9d01dfb262d53310145e35679872aed9a331370d94571ab50fc2920e105e5`. I checked the interpretation against the completed worked example and study descriptions. This review excludes pending crossed outcomes and carries no conference authority.

**Scientific recommendation for this version — weak accept.** The strongest result answers the title directly. Of 86 pairs in which requiring a common eight-second plan loses a finish, 83 already disagree on which first four seconds can succeed. Only four disagree on the last four. The two sets overlap. My main concern is that the manuscript devotes more space and its last sentence to scoring failures than to this finding. I would withhold a shortlist recommendation until the sharing result is interpretable on both panels and the guide check makes its limits clear.

## 1. Make the decision and proof precise on pp. 6–7

The argument is correct for **assigned controls**, including playback failures. At the cut, the two receivers may choose their nonshared blocks independently and replan separately at the scheduled handoff. They need only agree on the designated block within that pair. Different pairs can choose different blocks, even when their Standard openings recur. A requirement that both cars actually complete every shared tick would change the feasible set whenever one stops early.

Separate the indexing conventions. In Eq. (2), the subscripts of \(Y_{AB}\) identify receiver and donor. In §5.3 both letters of AB identify donors. One line resolves this. “AB assigns A’s first four seconds and B’s last four to either opening. This borrows late for A and early for B.” The Desert 1 example is excellent. Keep it and specify that the 39 pairs have that exact success pattern.

Suggested text for the argument and result follows.

> For each opening list the first blocks of its successful windows. A common first block permits two finishes exactly when the lists intersect. If either list has an entry, we can secure one finish by assigning that block to both openings. Thus agreement costs one finish exactly when both lists are nonempty and disjoint. The same test applies to last blocks and whole windows.
>
> With hindsight, separate choices gave 234 finishes among 244 attempts. Requiring a common whole window within each pair gave 148. Of the 86 pairs losing a finish, 83 already conflicted on the first block and four on the last. Requiring agreement only on the first or only on the last allowed 151 and 230 finishes respectively.

These are maxima for four tested windows, the starting guide, fixed search streams and a finish objective. Ten receivers lacked any successful window. The counts describe attempted replans. An editor keeping both saved laps already has two finishes. Neither optimal play nor a new state abstraction follows. Link back to [11] as motivation for checking whether successful choices intersect.

**Keep one rule that can actually be used.** Retaining each first block and taking the faster saved lap’s last block yielded 202 finishes, versus 220 replaying each own window before replanning. State the tie rule. Move the “worse” count of 167 and track exceptions to the companion. This count fixes both first blocks to own. Under that restriction the two last-block scores sum over pairs to 220 + 176, so the opposite extreme is 229. The 230 ceiling allows free first blocks. Comparing 167 with 151 without stating those restrictions invites a mistaken symmetry.

## 2. Give the nine-track comparison about 200 words

- **About 85 words for sharing.** Repeat the free, whole, first and last maxima over 108 receivers, ideally in a two-row table beside the original results. Report conflicts relative to each panel’s free total. Keep the mixed-order comparison separate. Borrowing only the late or only the early block gave 176 versus 23 finishes on the original tracks and 52 versus 14 on the further tracks. This comparison fixes the scheduled handoff. It does not require both openings to share controls.
- **About 90 words for guides.** Name the starting, Standard and Once laps. Specify what switches at handoff and what stays fixed, including deadlines, finish limit, streams and playback exits. Report own and borrowed counts together at three and eight seconds so a smaller gap caused by losing own finishes is visible. Standard copied the starting lap in 32 of 54 pairs. Those settings repeat guide information. Keep any hindsight union separate from choosing one guide before search.
- **About 25 words for scope.** The mixed windows use the starting guide. Crossing guides on intact windows alone cannot establish that the four-window comparison survives a guide change. The layouts were already known. The sharing analysis followed inspection of the mixed orders.

The development sample repeats seven Standard openings. Preserve the equal-prefix sensitivity. A concise completed comparison is that late borrowing’s advantage on the further tracks falls from 35.2 to 20.9 percentage points under equal weighting of 19 Standard openings. This communicates dependence more directly than another pooled total.

## 3. Recover space and align the figures

| Location | Move to the companion | Approximate words freed |
|---|---|---:|
| p. 9 | Full reserve and retry experiment, with the scheduling detour on p. 2 and associated references | 140 |
| p. 9 | Timeout reconstruction details. Retain a sentence on the 50.0–54.9 point range under the two post-timeout extensions and the caveat about earlier decisions | 55 |
| p. 8 | Algebra for the identical rollout cost of delayed rejection | 40 |
| p. 10 | Individual fastest Summer 5 lap and detailed prior-lap comparisons. Retain the unequal-work warning and only five of 1,708 beating the prior track best | 55 |

This leaves roughly 90 words beyond the new results for clarifying the proof, the decision rule and the ending. Preserve the cutoff control, the distinction between rejected forecasts and actual outcomes, and the direct action bound. The 19.7-point lower bound on p. 9 concerns the gap at eight seconds alone.

Figure 4 is the most useful visual and first appears four pages after its call. Place the additional tracks directly after §5 and bring that figure beside the block comparison. Figure 3 currently interrupts §5.2–5.3. Let it open the subsequent failure analysis. A small table of sharing maxima will do more for §5.3 than another chart. The figures themselves were legible.

## 4. Finish the argument

Keep the title and the opening Desert 1 example. In the abstract replace the ambiguous “108 and zero” with “All 108 originals and no exchanges finished on nine further tracks.” Name the denominator and free ceiling for the sharing result. Replace the final fallback anecdote with the nine-track sharing outcome when available. In the body label 281 as blocked attempts pooled across durations and assignments, since a receiver can recur.

End the discussion with the search lesson. “For a fixed handoff, check which parts of a successful plan can serve both openings. On the original tracks, almost all conflicts over a common eight-second plan were already visible in the first four seconds.” State whether that conclusion held on the further tracks. Keep the counterweight that sharing a late block by the faster-lap rule still lost finishes against keeping each car’s own inputs.
