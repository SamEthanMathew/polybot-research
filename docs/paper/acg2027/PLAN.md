# ACG 2027 working plan

Started 17 December 2026 at 01:30 UTC. This work period ends by 18 December 2026 at 01:30 UTC. The [ACG full paper deadline](https://icga.org/?page_id=4211) is 15 January 2027 at 23:59 AoE. These are different deadlines.

## Completion on 17 December

The author draft and [checked files](README.md) were ready at 09:17 UTC, inside the work period. The two longest verification passes ran concurrently where possible. This was about 7 hours 47 minutes of preparation elapsed. The historical optimiser jobs had already run and are accounted for separately.

| Work | Outcome |
|---|---|
| Venue and design | [Conference brief](conference-brief.md), [research plan](research-plan.md) and [experiment history](../../../results/research/acg2027/decisions.md) |
| Verification | 300 main and 30 separate development outputs verified offline. The 69,373 timing trials matched a second implementation from tick zero. All 800 initial passes matched the original logs. See the [audit](offset-review.md). |
| Manuscript | [Twelve pages](paper.pdf) with 14 references, four tables and two numerical figures. [Editable sources](paper-source.zip) reproduce the reviewed PDF file exactly. |
| Review | The [final internal verdict](review-r3.md#final-sign-off-on-the-wording-revision) was strong accept with a recommendation for the top-paper shortlist. The [factual review](research-plan.md#readiness-checklist) found no material discrepancy. |
| Handoff | [Numerical archive](replication.zip), [submission worksheet](submission.txt) and [author checklist](author-review.md). Human scientific review, substantive revision and approval remain open. No paper, recording or artifact was submitted or published. |

## Direction A

Study improvement of a fixed input recording under a simulation budget. Ask where a fixed continuation survives, whether forward search improves the verified finish, and which changes to proposals and scoring help across five fixed starts. Respect the original failure rules. Separate the ten pairs on the leaderboard start, four-track generalisation test and five TAS starts. Archive pilots and learning studies belong in the context of negative results. No adaptive controller, new optimisation campaign, live game activity or submission is planned.

## Sequence and completion criteria

1. **Plan and venue.** The conference reviewer verifies the call, proceedings examples, style, disclosures and review expectations in [the venue brief](conference-brief.md). The research lead documents the evidence and methods in [the research plan](research-plan.md). Verify the current Springer class and use the unmodified template dimensions.
2. **Evidence.** The replication lead reconstructs the comparisons from run outputs. Independently replay 50 leaderboard and 37 public tool-assisted recordings plus 300 search outputs from frame zero. Recheck edit survival, finish boundaries, actual tick and clock costs, reused controls and replicate variation. Use offline data only. Resolve discrepancies before writing claims. Preserve the declared decisions and label additional analyses exploratory.
3. **Manuscript.** Assemble an English, single-blind LNCS submission draft with title, abstract, authors or explicit pending metadata, testable contributions, primary references, methods, results, uncertainty, figures, limitations, reproducibility and declarations. Give readers an account of mechanisms the controls cannot distinguish. Keep references within the 12 pages.
4. **Quality loop.** Compile cleanly, check every page, verify citations, numbers and reproducibility. Have the independent conference reviewer evaluate the PDF and the research lead review factual accuracy. Address specific weaknesses, rerun checks and repeat the review. Distinguish an internal judgement of scientific quality from conference acceptance.
5. **Handoff.** Provide a complete local PDF, portable sources, the quantitative evidence and build instructions, reviewer findings and an explicit list of any author-controlled steps. No external contact or publication. The author confirmed his name, affiliation, email and [research permission](../kodub-permission-request.md) during this work. The author reported no funding or competing interests. His review of the scientific argument, disclosures and final manuscript remains open.

Work is prioritised by impact on the paper. Any added measurement must answer an identified review concern and keep the underlying search algorithms fixed. Preserve historical files and git history.

## Secondary checks decided during the audit

These checks use known runs and have no new success criterion. The [fixed-prefix check](suffix-plan.md) breaks the association between a specific prefix and its selected continuation. Also compare survival as a ranking of accepted edits with a simple later-is-better ranking at the same grid resolution and under the original sampling approximation. Vary the 5% threshold over 1%, 5%, 10% and the averaging span over 1, 2, 3 seconds. For elapsed-time sensitivity, truncate all six fresh methods at the shortest observed run duration on each track, using only already verified improvements. Since machine contention and run order can affect elapsed time, treat this as a descriptive check. Record the distributions and denominators even if the comparisons weaken the story.

### Looking inside a pass

The five-by-five score comparisons were already known when this check was proposed. For each of the 150 fresh runs, count passes, completed passes, verified incumbent updates and total verified gain. Distinguish a pass improving its own possibly stale reference from a coordinator accepting an update. For each of the 16 workers, also extract its first pass. Check which start from the original base. With matching seed and worker, Single and Multi should give identical first-pass outcomes when their memories coincide. Examine the distribution of completion, improvements and resulting reduction of time across the first passes for each method, retaining failures. Compare per-run best among these first passes to eventual performance only as a description. Intermediate pass outcomes are simulator observations. Only coordinator updates have passed replay and verification. Do not treat workers or passes as independent evidence for a method effect.

The [first-pass audit](pass-plan.md) then reconstructs the matched Standard and Single sweeps from their seeds. As an additional sensitivity after seeing the splice results, rerun the entire suffix design without dropping trials for a late checkpoint. Hold the same 2 s final allowance to observe every possible improvement even if a car fell behind earlier. Preserve the original censored analysis and the new analysis separately.

### Revisions after round one

The [conference reviewer](review-r1.md) requested a bounded timing correction. The [offset plan](offset-plan.md) covers every integer millisecond within ±200 ms of the checkpoint plus the nested ±100 ms subset. Keep the unaltered bases, the fixed-edit examples and the forward examples separate. Count distinct prefixes and all output rows, retaining failures. The grid is a hindsight diagnostic outside the search budget.

The revision also checks paired dependence by nominal seed, records the early tick cutoff and exact window probabilities, and traces all 300 main reports to the [source audit](../../../results/research/acg-audit/reports.csv). Thirty additional development outputs, including five with smaller fixed edits, underwent separate offline replay. None enters the original panel. The [decision record](../../../results/research/acg2027/decisions.md) traces changes to the historical protocol. A later [prior-art check](related-work-audit.md) narrows the novelty claim to the controlled comparisons.

The full offset grid produced only [14 finishes](../../../results/research/acg-audit/offset_finishes.csv), including the six controls. To check the much more frequent failures, repeat the same inputs from frame zero without any saved state. The [repeat plan](offset-replay-plan.md) fixes the comparison and calls for keeping both arrays. Do not pool the two passes over the same inputs.

### Revisions after round two

The [second review](review-r2.md) recommended the work for the internal shortlist. The next revision reports shared inputs between the two Summer 5 starts, the influence of removing Winter 3 as well as Summer 5, and the precise units used in the timing experiment. The leaderboard label does not establish that a human played the lap.

A separate reader asked whether the planning reference was still the original recording and how often the matching rule itself supplied usable controls. The [match study](match-plan.md) records the design after seeing the timing results. It checks the recorded reference of the last accepted pass and evaluates both scores on identical real checkpoint states. It then tries the remaining controls from the actual matched position. This replaces detail on three earlier development failures, whose evidence remains available in the numerical archive.
