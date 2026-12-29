# Independent review of the working manuscript

Review conducted 26 December 2026. This is feedback on a working draft, not
an ACG program-committee judgment. Sources and PDF were being revised during
review, so all format findings must be repeated on the final frozen version.

## Assessment

The subject is relevant to ACG: it studies game search and the reuse of
verified action sequences in a video game. Its strongest contribution is an
instrumented, controlled empirical case study, not a new general reuse
algorithm or a demonstrated practical speedup. The source separates direct
continuation replay from replanning, includes matched donor and receiver
comparisons, and reports null and sensitivity results. The current follow-up
wording meaningfully improves the discussion of constraints and the known
feasibility of an original own continuation. Acceptance or prize quality
cannot be inferred from an internal review.

The main substantive risk remains **generality and practical significance**:
the principal recovery panel is selected for two successes from one planner
on five selected tracks, with repeated prefixes and correlated streams. Only
seven distinct Standard prefixes are represented. Own playback plus replan
does not preserve the already verified successful own continuation as a
fallback. The paper should continue to describe the contrast as behavior of
this planner under these rules, not as an advantage over a practical
incumbent-preserving reuse policy. A prospective independent-source and
budget-matched controller study would strengthen this point if completed and
independently checked; do not imply that work is already complete.

## Findings and recommended actions

1. **Hard format blocker in the snapshot inspected at 23:53 UTC.** A clean
   isolated LNCS build of the then-current text produced 13 pages, with two
   references spilling onto page 13. The [ACG 2027 call](https://easychair.org/cfp/acg2027)
   limits the submission to 12 pages **including references**. Later edits
   were in progress; recount the final frozen PDF and verify that all content
   and references remain present. Trim prose in the standard template rather
   than altering the class, font size or margins to force compliance.
2. **Checkpoint-rule scope.** The revised method now states the crucial
   operational behavior: poll the next still-unpassed checkpoint after a
   step, do not test a checkpoint crossed on that step, and do not apply the
   cutoff to replay of the selected commitment. That matches inspection of
   the drivers. Avoid a later shorthand implying a strict per-crossing
   invariant. The separate completed-output audit found no strict deadline
   hits or exceedances in 903 distinct successful release transcripts or 340
   distinct successful Clock transcripts; it does not audit failed attempts
   or rejected candidates. Do not infer that a counterfactual strict-deadline
   search must return the same outcomes.
3. **State terminology and selection.** The newer recovery wording correctly
   labels the measurement as the engine's signed speed field rather than an
   intrinsically nonnegative speed magnitude. The `0.012` and `0.087` m/s
   medians, 122 matching contact-bit cases, and `90/35/2/2` finish cells
   reproduce. These apply only to the post-hoc tight subset of 129 directed
   comparisons from 69 pairs; 111 come from two tracks and none from Winter 3.
   The 10 ms displacement-derived vector is not instantaneous velocity;
   float32 positions and short differencing warrant caution. The current
   caveat that these cases do not establish full-state equality or explain
   outcomes is necessary. Neither the speed gaps nor contact flags are a
   validated predictor or causal mechanism.
4. **Abstract and causality.** The abstract now asks about different playback
   protocols rather than presenting the duration comparison as a clean causal
   effect. Still, a reader may interpret the 50.4-point change as the effect of
   duration alone: the three- and eight-second handoffs differ in road
   location, time, state and assigned controls. Add a compact caveat or call it
   a descriptive contrast in the abstract if space permits; the body already
   states this limitation. Consider simplifying the many counts in the
   abstract to make the question, strongest result and qualification easier
   to find.
5. **Replicability and provenance.** The working copy's README explicitly
   warns that the old replication archive does not include the new state and
   boundary audits. A final numerical/source package must be rebuilt and
   checked against the frozen manuscript, with private recordings and game
   assets excluded. Cite or provide the stable final availability location
   and the selected, post-hoc status of the new measurements. The author must
   review the evidence, scientific interpretation, AI-use statement and
   submission metadata before submission.
6. **Dependence and uncertainty.** Preserve the distinction between 244
   directed cases, 122 eligible pairs, 69 pairs in the tight subset and the
   40 seed--worker labels used in the descriptive bootstrap. The interval
   concerns variation over those labels in the selected data; it is not an
   independent-tracks or population-generalization guarantee. The paper
   already describes this qualification, which should survive page trimming.
7. **Report adverse development outcomes.** An intermediate score-section
   trim omitted that Relaxed completed 187 of 400 development cases versus
   Standard's 360 of 400. The authoring agent restored these counts in the
   reviewed final snapshot. I independently matched all 400 track/stream keys
   and reproduced both counts from the original first-replay and development
   ledgers. Retaining them is important context for the reserved-track gains.

## Conference, source and layout checks

The live [conference call](https://easychair.org/cfp/acg2027) requests English,
LNCS style, an author-identifying single-blind PDF and at most 12 pages
including references. Its [linked Springer template](https://www.overleaf.com/latex/templates/springer-lecture-notes-in-computer-science/kzwwpvhwnvfj)
is LLNCS 2.25 and specifies a 150--250 word abstract. The draft uses LLNCS
2.25, identifies Sam Ethan Mathew and CMU, and the abstract is about 229
words. The single-blind identity is appropriate; ORCID is not yet supplied.

Before the subsequent edits, an isolated build produced 12 pages with all
fonts embedded and no final unresolved-reference or overfull-box warnings.
I inspected a 12-page contact sheet: the numerical figures and captions were
present, with small but distinguishable labels, and no obvious clipping. The
next clean build produced 13 pages as noted above. This is not a substitute
for inspecting all pages, figure labels, links, bibliography and compilation
log of the final frozen PDF. The included 12-page auxiliary evidence document
is not itself part of the required main-paper PDF or a way to bypass its
page limit.

**Final snapshot check.** After the page-limit and score-count revisions, the
working PDF had SHA-256
`4d675ecd1ecf939cfeac6baf915fafb9f3435f6b662f782e4390d9e4a7d7dbc2`.
An isolated rebuild produced 12 pages and no final unresolved-reference,
overfull-box or other LaTeX warnings. Extracted text matched the working PDF,
and rasterized pages matched at 45 dpi; the PDF file hashes differed, so this
is content/render agreement, not byte-identical reproduction. All listed
fonts were embedded. I inspected the resulting contact sheet; figures and
references were present without obvious clipping. The document discloses
that Codex helped design and implement studies, run simulations, compare
literature, analyze results, draft text and plotting code, and also includes
an AI-use declaration. Whether all actual use, the competing-interest
statement, and the final interpretation are accurate remains for the author
to confirm. Any subsequent source or PDF edit requires a fresh check.

The recent Goyal, Wang, Fujinuma and Jia references were spot-checked against
their arXiv records; the cited work exists, and Fujinuma Section 5.2 describes
a merged Mario trace. This is not a full bibliographic or claim-by-claim
literature audit. Verify the full bibliography and the final AI-use and
competing-interest declarations before submission.

## Follow-up on the 27 December working snapshot

The reviewed working PDF has SHA-256
`b529b15d06299ae7afafcd7297bf943854c1197690025a1cf87c863c76a81a50`.
I independently rebuilt the current sources in a clean external directory:
both builds contain 12 pages and identical extracted text and rasterized
pages at 45 dpi. The raw PDF hashes differ, so this is not a byte-for-byte
rebuild claim. The final log contained no unresolved-reference, overfull-box
or other LaTeX warnings, the listed fonts are embedded, and a page contact
sheet showed all figures and references without obvious clipping. The
abstract has 238 source-space-separated words and now notes that the two
handoffs differ in state and remaining time.

I compared the new text to the independently audited sources:

- The method now calls the score input the engine's signed speed field, and
  the opening-cut values match the `opening_measures.csv` medians after
  rounding. The checkpoint-polling description still matches the driver and
  distinguishes fixed playback and selected commitments.
- All reported 16-run allowance-pilot claims agree with the independently
  checked ledger: both Desert 1 exchanges failed under the shorter cap and
  finished at `T+309`/`T+306` ms under the longer cap; both Winter 5
  exchanges failed under both caps; width four splits the 128 edited
  proposals among surviving parents. The text now states that the
  16-million-tick cap includes reference, playback and search, that
  verification is outside it, and that the seal omitted a Python dependency
  and runtime hashes. It correctly warns that the longer cap changes horizons
  and choices. In the complete data all eight own-playback runs finished and
  no run was budget-censored; these additional results are omitted from the
  main text, so preserve all 16 rows and the full design in the supporting
  package. Width four also adds one aligned proposal per surviving parent;
  that detail is needed for a complete reproduction and is retained in the
  pilot protocol and code.
- The post-hoc 129-case state counts and medians match the audited ledger,
  including the 111 cases from two tracks and the qualifications about
  dependence, 10 ms float32 differencing, and full-state equality. The
  reduced editing paragraph and Table 5 match the source ledgers: 14,651
  visited decisions, First counts 1/74, Ever counts 208/194, completion
  counts, the `25/31` ms gain differences and 219/232 gain ties. No material
  numerical mismatch was found in those condensed passages.
- The Methods research-assistance statement again explicitly identifies
  AI help with study design and implementation, simulation, analysis, text
  and figures; the end declaration now includes 27 December. This improves
  the previous condensation. The author must still make a substantive
  independent assessment of the evidence and writing, confirm the actual
  scope of assistance and declarations, and assess the applicable
  [Springer Nature AI guidance](https://group.springernature.com/gp/group/ai/ai-guidance-for-researchers-editors-reviewers)
  and [book/proceedings guidance](https://www.springernature.com/gp/authors/publish-a-book/writing-your-manuscript/ai-in-research-and-writing).

The primary limitations remain the selected and dependent cases, the tiny
exploratory pilot, imperfect acquisition provenance for that pilot, and the
absence of a tested incumbent-preserving practical baseline. A checked final
replication package and author review remain outstanding. Any further change
requires a new PDF and package check.
