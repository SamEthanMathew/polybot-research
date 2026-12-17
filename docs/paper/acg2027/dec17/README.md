# When Can Search Reuse a Fast Racing Replay?

**Sam Ethan Mathew · Carnegie Mellon University · Research draft · 17 December 2026**

[Read the 12-page paper](paper.pdf) · [Four-page illustrated results](results-report.pdf) · [Offline comparison](score-explorer.html) · [Figure descriptions](figure-descriptions.txt)

A racing replay gives a planner a way to judge progress. Can it also supply the remaining actions? We studied this question using headless PolyTrack 0.6.3 simulations.

| Experiment | Observation |
|---|---|
| Replay from a nearby state | Among 161 distinct leading prefixes, one match projected 157 gains. Playing from that match, 101 reached the next checkpoint and 58 led there. None finished by the original time plus two seconds. |
| Timing shifts | Of 401 offsets per prefix, a single offset on one leader retained a gain, saving 29 of 91 ms. The offset was found after the search. |
| Five selected tracks | Multi beat Standard on 19 of 25 fresh pairs. The median paired difference was +27 ms. The benefit of extra memory over Single remains unclear. |
| Penalty intervention | Waiving two tracking penalties inside a tolerance region reduced first-pass finishes from 360 to 187 and increased verified improvements from 21 to 32. The 400 paired opportunities reuse 80 streams on five tracks. |

The full searches have matched simulation budgets. The first-pass comparison fixes opportunities, so its costs differ. Selection, repeated streams and reversals by track limit generalisation. The additional eleven-track searches, later replay cutoffs and downstream timing experiment were ongoing at this cutoff. No partial outcomes enter the draft. This work has not been submitted to ACG.

## Inspect and check

Download `score-explorer.html` and open it locally. It works offline. Choose a track for the five paired searches, or select the first-commitment study to inspect one worker and seed. The [results report](results-report.pdf) traces the opening example and shows the budget curves and the effects of changing the penalty weight.

Run `python3 check.py` in this directory to recalculate the key counts and paired medians using only the Python standard library. Run `sha256sum -c SHA256SUMS` to verify file integrity. The [data](data/) contain selected numerical extracts.

- `pairs.csv` and `comparisons.csv` contain the original paired contrasts, which reuse some jobs. Positive differences favour the tested method. The historical `human` label identifies the leaderboard source. How those laps were driven is unknown.
- `progress.csv` records three continuations for each of 161 leaders and six intact controls. A blank crossing or finish is a miss. `gain_3000_ms` is the estimated gain 3 s after the cut if a matching row exists. `gain_ms` is the realised gain on finishing.
- `development_pairs.csv` records first passes. Only workers 0–7 have a Once and repeated Standard pass. Failures and slow finishes retain the starting time. `split_cases.csv`, `timing_cases.csv` and `weight_cases.csv` describe the first disagreement. The timing and weight checks re-rank the same candidate pools.

## Build the manuscript

Use the [official LNCS template](https://link.springer.com/series/558/information-for-authors-and-editors) with `llncs.cls` version 2.25 and `splncs04.bst` on the TeX path. Run `make` with pdfLaTeX, BibTeX, latexmk, newtx, graphicx, booktabs, url and hyperref installed. The result is `build/paper.pdf`. The public draft omits contact details. The manuscript documents AI assistance. Author review remains pending.

Thanks to Kodub for PolyTrack and permission to conduct research, and to the PolyTrack TAS contributors. The public extracts omit game assets, recordings, private correspondence and player identities. The numerical check does not simulate laps. Automated runs stay off the leaderboard.
