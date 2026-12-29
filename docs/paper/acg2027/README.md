# When Can Search Reuse a Fast Racing Replay?

**ACG 2027 · Sam Ethan Mathew · Carnegie Mellon University**

**[Updated draft and handoff](extension/README.md)** · [12-page PDF](extension/paper.pdf) · [Illustrated results](extension/results-report.pdf) · [Internal review](extension/review.md) · [Public branch](https://github.com/SamEthanMathew/polybot-research/tree/acg-2027-paper/docs/paper/acg2027/dec17)

## Original version retained for provenance

[Read the earlier PDF](paper.pdf) · [LaTeX sources](paper-source.zip) · [Numerical replication](replication.zip) · [Checksums](SHA256SUMS) · [Submission details](submission.txt)

## What the paper finds

A replay can provide a useful point of comparison even when its remaining inputs no longer work. The study separates three questions.

1. **Can the earlier lap supply the finish?** On 161 distinct leading prefixes from improved forward searches, resuming the controls at a matching position and playing them unchanged gave zero finishes. With a choice of 401 timing shifts per prefix, a single case beat its start. It retained 29 of 91 ms on Desert 1.
2. **What does a high completion rate mean?** Of 111 first passes that tied the start under the tracking score, 108 repeated every input. A score based on a single lap finished fewer passes but improved more often in the first 400 attempts. The two scores differed in how they matched states and which errors they penalised.
3. **What survives a full budget?** In the fresh round, matching against multiple laps beat tracking in 19 of 25 pairs (median +27 ms), with no demonstrated benefit over matching only to the current lap. The five tracks were selected for known faster recordings. Repeated seed labels, track reversals and development on Summer 5 restrict the claim to this panel.

## Current status

**[Internal verdict](review-r3.md#final-sign-off-on-the-wording-revision) — strong accept and a top-paper shortlist recommendation.** The final PDF has 12 pages including references. It is identified for single-blind review. A [separate reader](fresh-review.md) recommended acceptance after the matched-row analysis. These are internal assessments. ACG has received no submission.

The 300 searches and 30 development outputs passed headless replay and offline game verification. Replaying the 69,373 timing cases from tick zero matched every result. Reconstructing 800 first passes from seeds also matched every outcome. Both ZIP files were checked in isolation. The [checksums](SHA256SUMS) identify the exact author draft reviewed. No artifact has been published.

**Author review remains.** Sam Ethan Mathew supplied the affiliation, email, absence of funding and competing interests, and [Kodub’s research permission](../kodub-permission-request.md). ORCID is deferred. The author must assess the scientific conclusions, revise the argument and text in his own voice, verify the analyses and citations, confirm the AI disclosure and personally approve the final version. The [author guide](author-review.md) records the extent of assistance and gives a short path through the key claims.

## What to read

| Question | Files |
|---|---|
| What did the internal reviewers check? | [Final conference-style verdict](review-r3.md), [research checklist](research-plan.md#readiness-checklist), [numerical audit](offset-review.md) and [independent reading](fresh-review.md) |
| How did earlier drafts change? | [First review](review-r1.md), [first factual check](fact-check-r1.md), [second review](review-r2.md) and [work plan](PLAN.md) |
| What does the conference require? | [Venue brief](conference-brief.md) covering the official call, published papers, award examples, format, publisher guidance and the internal rubric |
| Which studies support the claims? | [Research plan](research-plan.md), [decision history](../../../results/research/acg2027/decisions.md), [source assessment](related-work-audit.md) |
| What changed in the new analyses? | [Work plan](PLAN.md), [suffix replacements](suffix-plan.md), [offset range](offset-plan.md), [timing audit](offset-review.md), [match study](match-plan.md), [direct replay](offset-replay-plan.md), [first-pass reconstruction](pass-plan.md) |
| Where are individual outcomes and statistics? | [Search results and statistical methods](../../../results/research/acg2027/README.md), [intervention and diagnostic dictionary](../../../results/research/acg-audit/README.md) |
| What can an independent reader reproduce? | [Numerical check instructions](replication-notes.md), [source notes](source-notes.txt) |
| Where is the full project context? | [Claims and evidence](../outline.md), [long-form study](../draft.md), [research log](../../research/log.md), [direction selection and branch history](../../research/paper-directions-2026-12-17.md) |

## Venue and timing

The [official call](https://icga.org/?page_id=4211) gives **15 January 2027 at 23:59 Anywhere on Earth**, equivalent to **16 January at 11:59 UTC** or 06:59 in Pittsburgh. The planned author freeze on 12 January UTC leaves time to check the final PDF. Aim to upload by 14 January as a buffer. The latter two dates are internal targets. Decisions are due 26 February. The meeting is in person in Taipei on 14–15 May. The final-copy deadline is pending.

[EasyChair](https://easychair.org/conferences/?conf=acg2027) takes the English PDF, including author information and references in the 12-page limit. Verify originality and lack of simultaneous submission. Recheck the [LNCS instructions](https://link.springer.com/series/558/information-for-authors-and-editors) and conference notice when finalising. Keep internal reviews, private correspondence and raw game files out of the submission. The ZIP archives are for local review and reproducibility.

## Build from the repository

From the repository root, `make` with the directory below produces `docs/paper/acg2027/build/paper.pdf` without replacing the reviewed file. Use the original LNCS class, version 2.25 dated 3 September 2026. The reference build used pdfTeX 1.40.25, BibTeX 0.99d and TeX Live 2023 on Linux, with the publisher's class and bibliography style supplied locally.

```bash
make -C docs/paper/acg2027
```

With the Python libraries in [requirements.txt](requirements.txt), check the numerical record and create a candidate delivery in a separate output directory. The packaging check also uses Make, latexmk, Ghostscript, Poppler tools and sha256sum. Neither this step nor the Python validation launches the simulator.

```bash
python tools/acg_verify.py --complete --strict
python tools/acg_package.py --out build/acg2027
(cd build/acg2027 && sha256sum --check SHA256SUMS)
```

The builder uses a clean directory, checks length, fonts, warnings, citations and figure descriptions, and recompiles the extracted source archive. It also runs the numerical checks and tests inside the extracted replication package. With no `--out` option it replaces the delivery files in this directory. Preserve the review and checksum associated with the previous version when revising. The source ZIP includes the LaTeX, editable tables, bibliography, styles, vector figures and descriptions. Prebuilt copies of the bibliography and description text stay under `generated/`. The active build reads `references.bib`, so later edits are picked up.

The main comparison comprises 300 distinct historical searches. The 30 development outputs are separate, with reused controls. The full archive supports independent numerical reanalysis from the recorded outcomes. Fresh verification of actual inputs needs the original local PolyTrack installation, tracks, logs and recordings. The paper limits verification to exact headless replay and the offline game check. No automated run may be uploaded to the leaderboard.
