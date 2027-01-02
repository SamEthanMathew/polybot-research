# Which Part of a Racing Plan Can Two Branches Share?

Sam Ethan Mathew, Carnegie Mellon University

Read the [working ACG paper](paper.pdf) and its [separate numerical supplement](numerical-supplement.pdf). The [evidence and submission status](READINESS.md) links a matched set of files. The [December 28–29 research record](work-log-28.md) tracks changes, known outcomes at design time and [earlier snapshots](snapshots). The [author checklist](AUTHOR-REVIEW.md) and [assistance statement](AI-USE.md) distinguish local checks from the remaining decisions for Sam. Numerical and source archives dated December 27 belong to their own snapshot.

The [study of fifteen published ACG papers](style/README.md) compares their writing, figures, tables and examples with this article. It includes the measurements, award sources and an [offline comparison](style/explore.html) with notes on every numbered figure. The [January 2 review record](manuscript/reviews/jan-02-clarity.md) traces the revisions, checks and limitations.

## Where to check the central comparisons

| Question | Evidence |
|---|---|
| How are own and borrowed control windows compared? | [Paired outcomes](transitions/pairs.md), [uncertainty](transitions/uncertainty.md), [previous solutions](incumbent/report.md) |
| Which four seconds can both openings share? | [Absolute assignments](layouts/sharing.md), [repeated openings](layouts/sharing-weights-report.md), [independent check](layouts/sharing-independent-review.md) |
| What is retained by trying both endings with each car’s first block fixed? | [Joint finishes, decisions and costs](layouts/joint-finishes.md), [individual pairs](../../../results/research/acg-followup/layouts/joint-finishes.csv), [eight orders with early stopping](../../../results/research/acg-followup/layouts/joint-orders.csv) |
| Does a fixed work cap change the comparison? | [Steps for two finishes](layouts/sharing-work-report.md), [all breakpoints](../../../results/research/acg-followup/layouts/sharing-work-caps.csv) |
| What if the search pays for every attempt? | [Ordered search, all caps and order combinations](layouts/certificate-report.md), [traces](../../../results/research/acg-followup/layouts/certificate-queries.csv), [cost curves](../../../results/research/acg-followup/layouts/certificate-caps.csv) |
| Which two of four positions can be shared? | [All six combinations on Nine](layouts/segments-report.md), [two smaller searches and swaps](layouts/keep-report.md), [follow-up plan on Fresh](fast/segments-plan.md) |
| Can both cars keep their lap times? | [Assignment changes](layouts/sharing-times-report.md), [time targets](manuscript/supp-sharing-times.tex) |
| Can a planner choose an ending before searching? | [Rule and prior outcomes](layouts/ending-plan.md), [results on faster starting laps](fast/report.md), [receiving car](fast/recipient-report.md) |
| Does the same assignment keep working when search draws change? | [Three repeated searches](fast/streams-report.md), [one pair per Standard opening](fast/representatives-report.md), [individual outcomes](../../../results/research/acg-followup/fast/streams-cells.csv) |
| Why does an apparently empty decision matter? | [Checkpoint timing](manuscript/supp-timing.tex), [fresh-car replay](slot-replay/independent-review.md), [repair limits](manuscript/supp-bounds.tex) |
| Does changing what the planner scores help? | [Scoring horizons](short-panel/protocol.md), [fallback](fallback/protocol.md), [placement of the borrowed controls](placement/protocol.md) |
| What can a different budget buy? | [Search costs](transitions/work-partition.md), [retries](restarts/protocol.md), [late finishes](extension-tail/acg_tail_report.md) |
| Do results extend across tracks and guides? | [Nine additional tracks](layouts/protocol.md), [guide selection](layouts/choice-report.md), [alternative guides for mixed blocks](layouts/mixed-guides-report.md), [guide audit](layouts/mixed-guides-independent-review.md), [editing](layouts/incumbent-report.md), [retries](layouts/retry-report.md), [completion](layouts/finish-report.md) |
| What was actually verified? | [GJS](stock-replay/protocol.md), [Chrome](browser/protocol.md), [numerical records](numerical-package.md), [repeated handoffs](layouts/trace-control-report.md) |

## Earlier work

These studies respond to the [critical assessment](../../paper/acg2027/exchange/reviews/round-4-critical-assessment.md). They followed the original exchange experiments. Each report distinguishes decisions informed by earlier outcomes from those made before its measurements.

- [Exploratory proximity audit](proximity/README.md): reanalysis of existing results at tighter, already-inspected thresholds. No new simulations.
- [Handoff-state reconstruction](state/README.md): exploratory speed, displacement and contact measurements for those same cases, with no new recovery outcomes.
- [Snapshot and restore check](snapshot/report.md): byte-for-byte replay comparisons across 15 previously studied track/cut cases in two fresh processes. It is a simulator diagnostic, not new performance evidence.
- [Handoff memory probe](memory-probe/report.md): post-hoc comparison of fresh-process heaps and 1,000 subsequent exposed states for the same four known Winter 1 handoffs, with hidden-state limitations.
- [Adaptive source and recovery pilot](independent/recovery-report.md): two attempted pairs, one eligible pair and all eight recovery outcomes on a previously used track. This is not independent population confirmation.
- `gate/`: a small decision-rule feasibility pilot.
- [Gate engineering mitigation](gate3/report.md): track-content and selected interface checks, with important remaining runtime, donor and budget blockers. No scientific gate trial.
- [Finish-allowance and recovery-method pilot](slack/report.md): all 16 selected-case outcomes, a complete outcome-grid figure and independent replay audit.

All game work is offline. Kodub permitted research use but prohibited uploading automated runs to the public leaderboard. Private game assets, recordings and raw simulator logs do not belong in public archives. The original manuscript's source, numerical package and study inputs remain unchanged while these follow-ups are being evaluated.
