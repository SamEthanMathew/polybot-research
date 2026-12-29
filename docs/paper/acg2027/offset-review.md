# R2 timing-offset review · 17 December 2026

**Assessment.** The abstract, introduction and §4.3 agree with the archived results.
One of 161 distinct leading forward prefixes retained any gain across the tested
grid. None retained the full improvement. This is a descriptive bound for these
selected prefixes, starting recordings, offsets and deadline. Neither the prefixes
nor the 401 shifts of each prefix are independent trials for population inference.

| R2 artifact | SHA-256 |
| --- | --- |
| Author PDF | `6d7b13d44ee6fac80d70b6139c1e8bd20fee65719d06acbaa10100859cdf710a` |
| Private replication preview | `976c799a6df0f2a1f521dbe5213bc5ef7d2a4d63661dd48c865790911ab8fa00` |

## Independent recount

Using only the extracted files and Python's standard library, I joined each output
to its start and crossing ticks, checked the nearest intermediate checkpoint and
rebuilt eligibility from the first changed tick and final times. The pruned and
unpruned records agree in all 612 cases. The 179 eligible forward outputs include
176 leaders. Their median lead is 36 ms over **179 outputs**, or 37 ms over **164
distinct prefixes**. Of 15 duplicated pairs, two have different original finish
times. Retaining the faster original for each distinct prefix implements the plan.
Both ways of counting give zero full recoveries among edited prefixes.

| Checkpoint population | Distinct cases | Offsets tested | Finishes | Gains |
| --- | ---: | ---: | ---: | ---: |
| Forward | 164 | 65,764 | 3 | 1 |
| A0 | 3 | 1,203 | 5 | 3 |
| Intact starts | 6 | 2,406 | 6 | 0 |
| Total | 173 | 69,373 | 14 | 4 |

All 14 finishes occur within ±20 ms. The three forward finishes each occurred
at one shift on a leading Desert 1 prefix. The 161 leaders alone account for
64,561 trials. I checked each array's length, time bounds, zero-shift result and
step total. The grids sum to 1,337,926,222 suffix steps. All cells in the 564 case,
150 summary and 14 finish rows matched my recount.

## Timing and interpretation

After the output crosses at tick `f`, the next key index in `acg_offsets.mjs` is
`c + δ` for base crossing `c`. At elapsed tick `t` it is `c + δ + t − f`, capped
at the last key. Thus δ = 0 synchronises crossings and δ = f − c restores the
absolute clock. All three A0 gains use that clock. For Desert 1 Multi seed 2,
`f = 12985`, `c = 13076` and δ = +20 uses key 13096. The 25,110 ms finish saves
29 ms against 25,139 ms, versus 91 ms for the original 25,048 ms lap.

For clarity, describe the crossing range as **approximately 47–53%** and specify
that deduplication includes the start. The Summer 5 human and TAS controls share
the same prefix bytes at tick 26,441 but have different suffixes. Counting both
is appropriate. This overlap does not affect the 161 leading forward prefixes.

## Preview reproduction

A clean extraction passed all 95 file checksums, `python tools/acg_verify.py --strict`,
the portable run-table check and all 21 tests. The verifier regenerated 17 summaries,
the editable tables and both figures. I ran no simulations. The JavaScript requires
every finisher to pass a replay from zero and offline verification before accepting
the grid. The reduced files alone cannot independently validate the 69,359 failures.
Both the separate full-grid replay and first-pass reconstruction were outside R2.
The preview instructions already request `--complete` and reference their missing
reports. Use `--strict` for this preview and check `--complete --strict` after
packaging both reconstructions.

## 17 December 2026 · Matched rows after R2

I independently decoded the 306 checkpoint recordings and checked all 179
eligible forward reports. Each final update matched one finished pass by
worker, finish and reference time. Of 176 leading outputs, 37 used the starting
reference (28 distinct prefixes, one grid finish 383 ms slower). Runs with one
accepted update contributed 29 outputs (23 prefixes, no grid finish). Filter
before grouping because two repeated prefixes span both update categories.

I checked the original scoring functions against both fresh search revisions
and recomputed scores and grid indices from the recorded components. All 173
cases and 35 summaries agreed. Only the six intact controls finished from the
matched row. Among 161 leading prefixes, both scores chose the same row.
Offsets of −1, 0 and +1 ms occurred 51, 98 and 12 times. Lead plus offset
was positive throughout. Subtracting the speed penalty left 157 favourable
Single scores, and the distance and heading penalties left 99 for tracking.
Selecting leaders partly explains these counts. The shifts reuse grid cells
and provide no independent calibration test.

Fresh fallback counts were 7,101,306 of 12,695,019 Single calls and
6,319,498 of 12,675,669 Multi calls, including finished and truncated rollouts
in each denominator. I ran no simulations.

## 17 December 2026 · Completed audits and delivery

| Delivered file | SHA-256 |
| --- | --- |
| `paper.pdf` | `dd4efdd933bc81f29721dbcf3c13429a77c2cc9eb609dfb9a3937ce157743564` |
| `replication.zip` | `3772c18eb901834b80ba6e5338eaf812a81a98ca9bc7b29672aedd576182ff55` |

I re-extracted 3,200 first outcomes from private reports. All 400 logged
Single–Multi pairs agreed. The 400 reconstructed Standard–Single pairs matched
545 finishes and 255 failures. All finishes had verification flags. Standard
used 6,160,094,186 ticks and Single 6,023,121,096, including reference
construction and excluding verification. Reconstruction counters show unchanged
inputs in 108 of 111 Standard ties and zero of one Single tie. Historical pass
logs lack the input sequences needed to check identity directly.

After independently decoding the checkpoint prefixes, I compared both sets of
cached results. All 69,373 outcomes agreed, including 69,359 deadline failures.
Direct replay charged 2,608,940,233 ticks. The screen counted 1,337,926,222
suffix ticks. The difference exactly covers the repeated prefixes.
The only text changes since R3 clarify the deadline (starting time plus two
seconds, p. 1) and the 47 distinct leading prefixes on Desert 1 (p. 7).

Clean extractions reproduced the PDF byte for byte and passed 105 numerical
file checksums, `--complete --strict`, the portable check and all 23 tests.
I found no private recordings, player names, credentials or game assets in
the reduced archive. This review ran no simulations.
