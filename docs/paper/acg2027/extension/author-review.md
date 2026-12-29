# Author review of the extended paper

**Sam Ethan Mathew · Carnegie Mellon University · Private working draft**

The [paper](paper.pdf) develops an existing study and [long manuscript](../../draft.md). It adds new analyses, direct interventions and shorter searches. The author is responsible for the scientific judgement, interpretation and final text. Internal checks do not replace this work. No submission has been made.

## Review the scientific claims

Read the [results companion](results-report.pdf) alongside the paper. The [interactive comparison](score-explorer.html) makes it possible to check a particular lap, seed, worker or cutoff. The [data dictionary](../../../../results/research/acg-extension/README.md) distinguishes blanks from zero gains.

| Place to start | What to establish before endorsing a claim |
|---|---|
| Opening example and [three continuations](../../../../results/research/acg-extension/progress_cases.csv) | Check the Summer 5 TAS row with Single and seed 11. The prefix reaches checkpoint five 59 ms ahead. One match, repeated alignment and the successful inputs are different policies. The projection, next crossing and eventual finish are different observations. |
| [Timing grid](../../../../results/research/acg-audit/offset_finishes.csv) | Separate the 161 distinct leaders from the larger grid of 173 prefix and control cases. The 29 ms gain on Desert 1 was found retrospectively. It never enters a search budget. The fixed 401 offsets cannot rule out other repairs. |
| [Original comparisons](../../../../results/research/acg2027/decisions.md) | Check the repeated controls and two Holm families. The five TAS tracks were selected. Track and seed blocking weaken the evidence. Multi over Standard combines changes to the score, matching and stored data. The comparison against Single leaves the benefit of memory unresolved. |
| [First passes](../../../../results/research/acg-extension/development_pairs.csv) | Eighty streams recur on five tracks. Pass counts match, simulation costs differ. A failed or slow pass retains the start. Check the per-track reversals before generalising from the totals. |
| [Choice](diagnostic-review.md) and [timing](refined-plan.md) | Distinguish strict preference between two winners from a tie with another candidate. Changing the matched time at one disputed commitment is a post hoc sensitivity check. It does not test a continuously interpolating planner. |
| [References](references.bib) and [ACG comparisons](acg-comparables.md) | Verify the linked works personally, including the [earlier literature review](../related-work-audit.md). Distinguish a method used as precedent from a claim of direct performance superiority. |
| [Verification and access](replication-notes.md) | The included data allow numerical checks. A full simulation requires private inputs. The headless verifier and simulation share an engine, and the browser bridge diverged. No equivalence to an online run is claimed. |

The eleven-track comparison, time-remaining replays and downstream timing study were unfinished at the cutoff. The completed timing result is a fixed-pool ranking check only. The [public draft](https://github.com/SamEthanMathew/polybot-research/tree/acg-2027-paper/docs/paper/acg2027/dec17) omits contact details. The local author PDF has the full contact block.

## Assistance and human responsibility

Review the [ACG call](https://icga.org/?page_id=4211), the linked [book author code](https://www.springernature.com/gp/authors/book-authors-code-of-conduct) and [Springer Nature AI guidance](https://group.springernature.com/gp/group/ai/ai-guidance-for-researchers-editors-reviewers). The publisher expects human intellectual leadership and verification, transparent documentation of the tools and contributions and a declaration of accountability. Its guidance cautions against having AI write an entire manuscript or take over interpretation. This working copy involved substantial AI assistance. Review its suitability carefully and develop the final argument and presentation yourself. Merely approving the draft or adding a declaration is insufficient.

The [earlier assistance record](../author-review.md#authorship-assistance-and-original-work) covers the original draft. For this extension OpenAI Codex (GPT-6, December 2026) and parallel agents also proposed and implemented the penalty comparison, additional replays and statistical checks, ran local experiments, reviewed sources, and drafted, criticised and revised the text. Python generates the scientific graphics from numerical observations. The simulator supplies all reported lap times. The agents' reviews are internal critiques.

Relevant prompt excerpts for the author's disclosure record include “Can we add more findings?”, “make sure in our report we have graphs and visuals” and “Reference alot of the other papers in the conference and match the style of theirs.” They extend the direction to prepare and review a complete ACG draft from this project. Preserve the full private instruction history and check earlier project activity for additional tools, versions, dates, prompts and contributions. Keep personal correspondence out of public materials.

Check the [methods](design.tex) and [end declaration](credits.tex). Revise them to match all actual uses and the applicable publisher and venue instructions, including the prompt record. Only after personally reviewing the science and revising the manuscript should you add an accurate statement of accountability. A possible wording once true is “I have verified the analysis and references, revised the manuscript and take full responsibility for the work.”

## Before any submission

1. Confirm sole and corresponding authorship, the CMU Pittsburgh affiliation, contact email, lack of funding or competing interests, originality and absence of simultaneous submission. Add ORCID to [authors.tex](authors.tex) if available. The paper does not invent one.
2. Check [Kodub's research permission](../../kodub-permission-request.md). Keep automated runs off public leaderboards. Review rights and re-identification risk before any release of supplementary data. In particular, exact times and positions could identify a player indirectly.
3. Regenerate the PDF, worksheet and archives after revisions. Read the exact PDF and check that its [hash](SHA256SUMS), author block, abstract and references agree with the intended submission. An internal review of a previous version covers that version only.
4. The [conference](https://icga.org/?page_id=4211) requests an identified LNCS PDF with at most 12 pages including references. The deadline is **15 January 2027 at 23:59 AoE**, or **16 January at 06:59 in Pittsburgh**. Check the current call and [EasyChair](https://easychair.org/conferences/?conf=acg2027) before uploading. Keep the review notes and private correspondence local.
