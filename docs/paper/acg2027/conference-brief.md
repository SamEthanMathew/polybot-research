# ACG 2027 conference and review brief

**Plan recorded 17 December 2026, 01:31 UTC.** Scope is Direction A, a controlled empirical paper on improving recorded laps in PolyTrack.

1. Check the [official ACG call](https://icga.org/?page_id=4211), the linked submission portal and template, and the publisher's proceedings and ethics guidance. Separate rules from editorial preferences.
2. Sample recent ACG proceedings and reports. Identify documented distinctions, representative comparison papers, and search work. Look for evidence of what readers can evaluate and how authors report failure.
3. Translate the evidence to a question, defensible claims, figure and page priorities, and an independent review rubric for this paper.
4. Inspect the rendered manuscript, source, and numerical evidence separately when available. Report weaknesses, suggested repairs, and a candid recommendation. The assessment is internal and cannot guarantee conference acceptance or awards.

## Submission decisions

The [ICGA call for ACG 2027](https://icga.org/?page_id=4211) governs the review copy. Advances in Computer Games is the odd-year counterpart to Computers and Games. Its remit includes video games, game-playing programs, search, empirical game analysis and scientific results derived from games. A controlled study of search for a faster action sequence in a racing game fits this remit. Put the search problem in the title and first paragraph so readers unfamiliar with speedrunning can evaluate the contribution.

| Milestone | Official position on 17 December 2026 |
|---|---|
| Paper deadline | 15 January 2027, 23:59 Anywhere on Earth (UTC−12), equivalent to **16 January 2027, 11:59 UTC** |
| Decision | 26 February 2027. Camera-ready deadline still to be announced. |
| Meeting | On site in Taipei, Taiwan, 14–15 May 2027. The call gives no remote option or registration price. |
| Chairs | Shi-Jim Yen, Ti-Rong Wu and Chu-Hsuan Hsueh. The full program committee is pending. |
| Review | Single blind. Identify the authors on the **initial PDF**. Original English work, with no simultaneous submission to a conference or journal. |
| File | [EasyChair ACG 2027](https://easychair.org/conferences/?conf=acg2027) takes a PDF. Use Springer LNCS style. LaTeX is preferred. The **12 pages include references**. Count declarations, figures and any appendix too. |

The call publishes no separate abstract cutoff, paper categories, mandatory code upload, award rubric or detailed reviewer form. The EasyChair login page does not expose all submission fields. Check for updates before uploading. I suggest a local freeze on **12 January UTC** and aiming to upload by 14 January once authors and permissions are settled. These are planning targets within the roughly 30 days available.

### Publisher checks

Use the [LNCS author hub](https://link.springer.com/series/558/information-for-authors-and-editors), [proceedings instructions](https://cms-resources.apps.public.k8s.springernature.io/springer-cms/rest/v1/content/27852130/data/Instructions%20for%20Authors%20PDF) and [the call's Overleaf template](https://www.overleaf.com/latex/templates/springer-lecture-notes-in-computer-science/kzwwpvhwnvfj). The conference page cap takes precedence over general LNCS length guidance.

- The linked template uses `llncs.cls` 2.25 (3 September 2026), `\documentclass[runningheads]{llncs}`, T1, a 150–250 word abstract without footnotes, and `\keywords{... \and ...}`. Supply short running heads if necessary. Leave class dimensions and font sizes intact. Use title case for headings, number the first two levels and use run-in subheadings below them.
- Use confirmed names, affiliations, addresses and one marked corresponding author with email. Include other emails and ORCIDs if available. Verify the same author order and spelling in the portal and manuscript.
- Refer to every table and figure in the text. Put table captions above and figure captions below. Keep tables and equations editable. Use black text, including equations and tables. Prefer vector plots with legible grayscale markers. The publisher gives a 6 pt lower limit for figure lettering in print and 800 dpi minimum for raster line art. Aim for 8–9 pt labels. Provide meaningful alt text with `\Description{...}` for each plot.
- Use numbered citations, `\bibliographystyle{splncs04}`, complete publication details and DOI where available. Verify both directions between text and bibliography. Keep essential methods and results in the paper. Ask the chairs before assuming publisher-hosted supplementary material is available.
- The LNCS `credits` environment supports optional acknowledgments and a required competing-interest statement before the references, using `\subsubsection{\ackname}` and `\subsubsection{\discintname}`. Confirm funding and competing interests with the authors. No declaration of absence can be inferred from the codebase.
- After acceptance, prepare the source including bibliography, styles, figures and matching PDF. Follow the organizers' instructions for the license to publish. Current proceedings instructions require the designated corresponding author to sign by hand on behalf of all authors. Finalize authorship before production and check proofs promptly.

The call binds authors to the [Springer Nature Book Authors' Code of Conduct](https://www.springernature.com/gp/authors/book-authors-code-of-conduct). Check the [book policies](https://www.springernature.com/gp/policies/book-publishing-policies) and [AI guidance and FAQ](https://group.springernature.com/gp/group/ai/ai-guidance-for-researchers-editors-reviewers). The AI guidance permits assistance and cautions against delegating complete authorship or scientific interpretation to AI. Only accountable humans may be authors. For this project, preserve the research team's original work, keep a record of tool use and have the authors substantively review and revise the argument, analyses and wording, audit the citations and approve the final version. Treat this agent review as an internal readiness check.

Report AI assistance with research in Methods where applicable, include an end-of-paper AI Use Declaration covering manuscript preparation and referencing Methods, and follow the [book manuscript guidance](https://www.springernature.com/gp/authors/publish-a-book/manuscript-guidelines) on acknowledgments. Cover the actual use of tools for research support, coding, literature assistance, drafting and editing as applicable. Confirm accountability only when true. Make numerical plots programmatically from the results. Simple data displays fall outside the publisher's generative-image restriction.

**Author and local conditions, updated 17 December 2026.** Sam Ethan Mathew confirmed sole authorship, Carnegie Mellon University in Pittsburgh and a corresponding email. He supplied [Kodub's research permission dated 13 December](../kodub-permission-request.md). Keep automated runs off the leaderboard server. Exclude game assets, recordings, identifiable player information and the private correspondence from the shared package. No redistribution permission or endorsement is implied. Follow the [project rules](../../../CLAUDE.md), credit [PolyTAS at the frozen revision](https://github.com/nickita-khylkouski/polytrack-tas/tree/439b8e2900706a1cf65c934ca7898828f819648d), and check any applicable institutional review obligations without asserting an exemption. Author approval of the final text and disclosures is still required. No external contact or submission is part of this review.

## Reading ACG papers as a reviewer

Recent Springer volumes report [17 full papers from 30 submissions in 2025](https://link.springer.com/book/10.1007/978-3-032-23657-9), [14 from 29 in 2023](https://link.springer.com/book/10.1007/978-3-031-54968-7) and [22 from 34 in 2021](https://link.springer.com/book/10.1007/978-3-031-11488-5). These are historical counts. The [2023 chairs' report](https://journals.sagepub.com/doi/10.3233/ICG-240242) describes two desk rejections and at least three reports on most reviewed papers, with four receiving two. Expect different readers to test game relevance, algorithm detail and experimental validity.

### Documented award examples

- **Hashimoto, Kishimoto, Yoshizoe and Ikeda, ACG 2011.** [Award record](https://kishimoto1974.github.io/awards/) and [Accelerated UCT and Its Application to Two-Player Games, full author manuscript](https://dspace.jaist.ac.jp/dspace/bitstream/10119/10792/1/17304.pdf). A small game tree makes the search pathology visible in Fig. 1. The authors compare UCT variants at a common playout allowance in Othello, Havannah and Go, discuss computational overhead and identify a remaining parameter choice. For PolyTrack, show an edit that changes the rollout but gives no finish-time signal. Count simulator ticks and also explain costs outside the budget.
- **Graf and Platzner, ACG 2015.** [Award announcement from Paderborn University](https://cs.uni-paderborn.de/en/ceg/news/news-single/best-paper-award-at-advances-in-computer-games-2015-1) and [Adaptive Playouts in Monte-Carlo Tree Search with Policy-Gradient Reinforcement Learning, published abstract](https://link.springer.com/chapter/10.1007/978-3-319-27992-3_1). The paper addresses misleading playout values, reports a Go gain of over 100 Elo and checks difficult examples. Give the lap-time effect alongside the cases where pass completion suggests the wrong ranking.

### Recent representative studies

- [Sadmine, Husna and Müller, ACG 2023, pp. 26–35](https://link.springer.com/chapter/10.1007/978-3-031-54968-7_3) compare chess programs to endgame tablebases with raw policy and limited search, then examine errors by position. Follow their distinction between a search intervention and an independent evaluation target. A known faster recording demonstrates an achievable time. A chess tablebase supplies a stronger optimality guarantee.
- [Neller, Huang and Cho, ACG 2025, pp. 138–149](https://link.springer.com/chapter/10.1007/978-3-032-23657-9_12) explain how a multi-action turn is represented, compare against several established search baselines on TUBSTAP and report results by scenario size. Define the racing action sequence, update rule and resource budget just as explicitly. Show the track breakdown before interpreting a pooled result.

The recent cases above come from published abstracts. I could verify no award status for them. Two older winners and two recent studies are useful models within a small sample. They cannot establish a recipe or predict an award.

## Direction A manuscript design

**Question.** When improving an existing fast recording with a fixed simulation budget, what does the original lap offer as a continuation and as a scoring reference?

**Opening puzzle.** On Winter 5, switching to the single-reference score reduced the median fraction of passes reaching the finish from 79.7% to 11.7% and improved the best lap in five of five pairs by a median 54 ms. On Desert 1 the finish fraction also fell, from 87.5% to 18.5%, but every pair lost, by a median 38 ms. These are descriptive comparisons. A reader can now see why counting completed passes alone cannot determine which search produces the best lap. Show all five tracks beside the examples. See the [mechanism evaluation](../../research/mech-eval-report.md).

### Page allocation to try

| Material | Approx. pages | What the reader should be able to check |
|---|---:|---|
| Title, abstract, problem and contribution | 1.25 | One question, a quantitative finding, a counterexample and the scope of the conclusion |
| Related work and game | 1.25 | Prior TAS optimization, rolling-horizon search, correlated proposals and trajectory costs. The game input, timing and finish rules |
| Search and evaluation | 2.25 | An algorithm sketch, score definition and units, changes between arms, selection of starts, replay audit and budget |
| Continuation experiment | 1.5 | Figure of outcomes by time remaining, horizon definition and the failed transfer predictions |
| Fixed-start comparisons | 3 | Table with all planned contrasts, uncertainty and ties, a track figure showing finish rates and time gain, and a budget curve if space permits |
| Interpretation, limitations, conclusion and credits | 1.25 | What a game-search researcher can reuse, remaining confounds and declarations |
| References | 1.5 | Essential published and practitioner work, primary sources and frozen versions |

This sums to 12 pages. Leave room for author and disclosure lengths. Cut chronology and speculative explanations first. If a plot is hard to read at final size, reduce the content or drop the plot.

### Claims to check against the final evidence

Use the [research synthesis](../../research/paper-directions-2026-12-17.md), [dated log](../../research/log.md), [paired results](../../../results/research/mech/eval/score.json) and [audit rows](../../../results/research/mech/eval/audit.csv) as a starting map. Verify the following independently from the underlying outputs wherever possible.

1. **Three samples serve different purposes.** Replay fidelity spans 50 Summer 5 human laps and 37 public TAS laps on 17 tracks. The initial ten-pair search result concerns a single human base on Summer 5. The latest mechanism test uses five selected slower TAS starts with known gaps and seeds 7–11. Explain how these tracks were selected. The target lap must be withheld from search. Report paired milliseconds first. Define gap recovery as gain divided by the frozen positive gap, allowing values above 100%. A single 135 ms gain against a 130 ms gap has no record implication.
2. **A changed input, a finished pass and a changed finish time are distinct.** Among 16,780 sampled input-changing edits in the first five Summer 5 sections, 1,208 finished within the limits and all returned the same time. Define the rollout guard and what counts as failure. Identify the 5% two-second-window threshold as exploratory on Summer 5. Its location criterion transferred on four of four further tracks, its accepted-edit prediction on one of four. Replanning won 10/10 pairs by median 39 ms on the human start, but passed its superiority criterion on only one of four further tracks. Keep this a conditional result about the tested policy. No proof of chaos follows.
3. **Separate the tested changes.** For each intervention say what stayed fixed. Describe key selection, edit duration, temporal pattern and measured edit sizes. State the alignment range, heading filter, distance threshold, fallback and score units. The single- and multi-reference variants alter matching as well as penalties. Causal attribution to relaxed penalties alone would require a different experiment. Explain why a failed test for extra stored laps does not establish equivalence.
4. **Show the full decision family.** In the fresh-seed study, pulse vs matched key mix won 17/25 with eight ties, median +7 ms and Holm-adjusted p ≈ .000046. Multi-reference vs standard won 19/25, median +27 ms and adjusted p ≈ .01584. The other three planned tests failed. Single vs standard was designated for reporting only. Include the declared decision rules, family sizes, raw paired outcomes, interval construction and tied-rank sensitivity. Identify revisions to prior analyses.
5. **State the unit of inference.** There are five tracks with five seed pairs each. A pair bootstrap describes that sample. A track sign-flip test has a minimum two-sided p of .0625 with five nonzero track means. Multi-reference vs standard had track p = .1875, and removing Winter 3 raises the raw seed-level p to .1134. Present this dependence next to the positive result. Additional seeds on the same tracks cannot establish generalization to new tracks.
6. **Explain the cost and replay checks.** The 150 main runs and ten repeats reproduced 160/160 finish frames with fresh headless replay and game Verify. Scheduling changed five of ten repeated search outcomes. Distinguish repeatability of recorded inputs from repeated search with the same seed. Give the nominal per-track budget, overshoot, treatment of late updates, and any wall-time or lookup cost outside ticks. Explain the two recorded commits and the verified absence of relevant code differences. Reserve browser verification for a separate check.
7. **Protect against selective reporting.** Locate where the failed extra archive, ranker, sensitivity allocation and related extensions are disclosed. A concise table of secondary failures can replace a long development diary. Point to available evidence without promising a public artifact or claiming that proprietary inputs are packaged.

## Internal review rubric

These criteria are my editorial assessment, independent of the organizing committee. I will first read the rendered PDF without supporting notes, then inspect source, figures, numerical inputs and replay or analysis checks separately. I will distinguish the scientific recommendation, format compliance and permission to submit.

| Test | Evidence needed for a strong recommendation | What would require revision |
|---|---|---|
| Contribution | A reader can name a reusable lesson about searching around an existing play sequence, supported by a surprising result and a boundary case. | Novelty rests on the particular game, an unsupported priority claim or a best time. |
| Technical clarity | The input, search, terminal matching, fallback, baseline and score changes are specified well enough to reconstruct a pass. | Ambiguity about which laps search sees, or a mechanism inferred from several simultaneous changes. |
| Comparison quality | Fixed starts, matched tick accounting, credible controls, actual compute costs and explicit opportunity gaps. | Selective seeds or tracks, inconsistent stopping rules or post-budget gains. |
| Statistical credibility | Per-track effects, ties, tests, uncertainty, multiple comparisons, sensitivity and the limits of transfer are visible. | Treating 25 pairs as 25 independent tracks or equating a failed superiority test with no effect. |
| Verifiability | Every headline number maps to evidence. A separate analyst can regenerate the tables and identify replay and availability limits. | A headline figure conflicts with the logs, inputs are mislabeled, or headless verification is called browser validation. |
| Writing and presentation | A stand-alone opening, legible figures, specific captions and an economical ending that follows from the data. | Unexplained project codes, a development chronology or conclusions stronger than the results. |
| Submission status | Confirmed metadata, disclosure and permission status, checked bibliography, identifiable authors, compliant PDF and original submission. | Any pending administrative matter remains explicit even if the science is strong. |

I would reserve **top-paper candidate** for an unusually clear, consequential lesson with strong controls and independently traceable evidence across all scientific criteria. I will record the strongest rejection argument and whether the manuscript answers it. An unresolved scientific concern will be reported as such. No internal recommendation represents the ACG committee or guarantees an award.
