# When Can Search Reuse a Fast Racing Replay?

**Sam Ethan Mathew · Carnegie Mellon University · ACG 2027 author draft · 17 December 2026**

[Conference paper](paper.pdf) · [Illustrated results](results-report.pdf) · [Explore the data offline](score-explorer.html) · [LaTeX sources](paper-source.zip) · [Numerical replication](replication.zip) · [Checksums](SHA256SUMS)

Read the paper for the argument, then use the companion to examine the individual tracks and the interactive view to inspect a particular budget, worker or cut. The graph files are vector PDFs with embedded fonts. They were drawn directly from the numerical records.

**[Public draft on GitHub](https://github.com/SamEthanMathew/polybot-research/tree/c266ad84d6dd7190b2991ede1cf886a698a361ee/docs/paper/acg2027/dec17)** on branch `acg-2027-paper`. The public copy omits the email, private notes and original records. Both exact PDFs have an [internal strong-accept and top-paper shortlist recommendation](review.md). This is an internal assessment. Human author review remains pending.

## Main findings

- **A good match can be a bad continuation.** Of 161 distinct leading states, Single projected a gain at 157. At three seconds 123 projected a gain. Playing the starting lap's remaining inputs from the matched row put 58 of 101 cars reaching the next checkpoint ahead, yet yielded no finish by the starting time plus two seconds. Only one leader beat the starting time anywhere across 401 restart offsets. It saved 29 ms on Desert 1.
- **The objective matters.** On the five selected tracks, Multi beat Standard in 19 of 25 fresh pairs, with a median difference of +27 ms across all pairs. Its advantage over a single stored lap remained unclear. A high finish rate could reward reproducing the starting inputs.
- **A change to two penalties can change the very first edit.** With the match fixed, Standard and Relaxed picked different controls within the first two seconds on all 400 track and stream combinations. Relaxed finished 187 passes and improved 32 times. Standard finished 360 and improved 21 times. This is an equal number of opportunities at different actual costs.

## Find a result

| Scientific question | Where to look |
|---|---|
| How often can a single edit or a forward search improve the recorded lap? | [Figure 1](figures/replay.pdf), [starting times and probes](tables/starts.tex) and [earlier evidence](../../../../results/research/acg2027/README.md) |
| How far can a checkpoint lead survive? | [Figure 2](figures/progress.pdf), companion pp. 1–2, [match states](../../../../results/research/acg-audit/match_cases.csv), [restart successes](../../../../results/research/acg-audit/offset_finishes.csv) and [next checkpoint](../../../../results/research/acg-extension/progress_summary.json) |
| Can a method finish fewer attempts and still find faster laps? | [Figure 3](figures/scores.pdf), companion p. 3, [gains](tables/gains.tex) and [paired tests](tables/tests.tex) |
| Which edits depend on the tracking penalties? | [Table 4](tables/commitments.tex), companion p. 4, [first-pass pairs](../../../../results/research/acg-extension/development_pairs.csv), [timing correction](../../../../results/research/acg-extension/timing_cases.csv), [weight sensitivity](../../../../results/research/acg-extension/weight_cases.csv) and [the ranking audit](diagnostic-review.md) |

## In progress at the cutoff

The eleven-track panel, the twelve later replay cuts and the downstream timing intervention continue locally. No partial outcomes are in the PDFs or archives. See the [handoff](handoff.md). The local experiments depend on the original checkout staying at its existing revision.

## Design and provenance

The [initial paper](../README.md) and its four original deliverables remain intact. The extension uses the existing study and adds measured experiments, figures and seven ACG papers in the [bibliography](references.bib). The [venue notes](../conference-brief.md) and [examples from prior conferences](acg-comparables.md) explain the choice of comparisons and displays.

- The [local protocol](protocol.md) specifies a feasibility rule on five tracks and a single primary contrast on eleven more. It was recorded before running the intervention. There was no external registration. The [budget assessment](power.md) and [implementation notes](checks.md) describe the shorter study and a rejected development launch.
- The [split](split-plan.md), [time](timing-plan.md), [weight](weight-plan.md) and [Refined Once](refined-plan.md) analyses are exploratory and reuse the development panel. See the [development audit](development-review.md) and [ranking audit](diagnostic-review.md). The [next checkpoint](progress-plan.md) and [time remaining](horizon-plan.md) interventions follow up the original laps. None changes the primary decision.
- See the [data dictionary](../../../../results/research/acg-extension/README.md) and [numerical instructions](replication-notes.md) for units, exclusions, failure codes and recalculation. Full simulation requires private inputs. No game assets, player names or recordings are packaged. No automated run was uploaded.

## Rebuild and check

The source ZIP builds offline with the [included publisher files](source-notes.txt) and a TeX installation with `latexmk`. From the repository root with the [pinned Python libraries](requirements.txt), Node.js 24.11.1 and the TeX and PDF tools installed, run the following.

```bash
make -C docs/paper/acg2027/extension
python tools/acg_extension_package.py --snapshot
(cd docs/paper/acg2027/extension && sha256sum --check SHA256SUMS)
```

The package builder compares the source archive's rebuilt PDF, bibliography and figure descriptions byte for byte. It extracts the numerical archive separately and checks the reported statistics, plots, interactive file, scientific tests, links and file hashes without access to the original runs.

## Author and submission

This is a private working draft. See the [author review guide](author-review.md) and [private worksheet](submission.txt). The corresponding author must personally assess and revise the paper, verify the results and citations, review AI use against publisher guidance, and approve the exact submission. ORCID was deferred. A public draft is on GitHub. No submission has been made. The [ACG call](https://icga.org/?page_id=4211) gives the deadline as **15 January 2027 at 23:59 AoE**.
