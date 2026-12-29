# What can another 1.7 seconds recover?

After eight seconds of borrowed playback, the number of finishes rose from **23 to 45 with aligned replay and 47 with Standard search**, out of 244 receiving cases. The same extension also recovered own-playback and shorter borrowed cases. The increase in the own-minus-borrowed gap from three to eight seconds remained about 50 percentage points. All new eight-second borrowed finishes came from cases that had originally reached the final limit with checkpoint cutoffs active.

The [study](protocol.md) was motivated by earlier results, including a [two-receiver pilot](../slack/report.md) that changed the planning horizon. Here the planner knew only the old limit through its final historical decision. The additional time began **after** the applied trajectory was fixed. This is an exploratory follow-up on the same 122 selected successful pairs. Each supplies two receiving directions. The directions and repeated assignments share inputs.

## What changed

Use the starting lap time T. The historical runs disabled intermediate time cutoffs while retaining every mandatory checkpoint and a final limit of T + 300 ms. Of 976 attempts, 591 finished and 385 reached that limit unfinished. We retained the 591 finishes and applied both extensions to every reconstructed timeout, allowing a finish through T + 2,000 ms.

* Aligned replay follows the starting lap from the reconstructed position, without an edit search.
* Standard restarts at the old limit, evaluates one aligned continuation and 128 Pulse edits, and commits up to 1,000 ms. If needed it repeats for up to 700 ms. The stream continues after its last historical draw. Only applied finishes count.

Both branches restored identical WebAssembly linear memory and a shallow car record within the job. Other JavaScript globals and closures were outside the snapshot. Both preserved the exact reconstructed input digest through the old limit. All 770 extended trajectories replayed uninterrupted from zero in separate processes.

## Results by assignment

Each row has 244 original cases. The four middle columns partition old timeouts by which branches produced verified late finishes. The last two columns include earlier finishes once under each policy.

| Fixed playback | Prior finishes | Timeouts | Both | Aligned only | Standard only | Neither | Aligned total | Standard total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 3 s own | 211 | 33 | 16 | 0 | 1 | 16 | 227 | 228 |
| 3 s borrowed | 137 | 107 | 29 | 0 | 9 | 69 | 166 | 175 |
| 8 s own | 220 | 24 | 11 | 0 | 0 | 13 | 231 | 231 |
| 8 s borrowed | 23 | 221 | 22 | 0 | 2 | 197 | 45 | 47 |
| Total | 591 | 385 | 78 | 0 | 12 | 295 | 669 | 681 |

![Cumulative extra finishes after 3 s and 8 s of own and borrowed controls](../../../../results/research/acg-followup/extension-tail/late-finishes.png)

For each cell, the figure counts additional finishes by observed time beyond T. Marks show 500, 1,000 and 2,000 ms. Earlier points relabel the same extended runs. The planner did not optimize against those earlier thresholds. All 24 new eight-second borrowed finishes under Standard occurred between T + 313 and T + 902 ms. The pilot's selected Desert 1 exchange now finished at T + 330 ms under either extension, and its Winter 5 counterpart remained unfinished.

The comparison between extensions is asymmetric. Standard evaluated the full aligned path as its first unedited rollout. Of 78 aligned finishes, 74 fell inside the first commitment. In those cases finish priority required Standard to finish by the same time or earlier. Across all 78 paired successes, 60 had identical applied controls and 18 finished earlier under Standard. The branches also used very different amounts of simulation.

## Which old failures changed?

For 8 s borrowed playback, we grouped the same receiving cases by their terminal stage in the earlier experiment **with** intermediate cutoffs, as planned. The trajectories extended here came from the corresponding historical experiment **without** those cutoffs. No late finish arose from the six pre-handoff stops, 140 empty first pools or 49 later empty pools. Of 26 old final-limit cases, aligned replay finished 22 and Standard finished 24. The other 23 had already finished under both historical protocols.

### Post-hoc checkpoint audit

For each reconstructed timeout, we inspected replayed checkpoint crossings through T + 300 ms. After every simulated millisecond, the checker read the next-checkpoint index. For each observed crossing it compared the first crossing frame with the corresponding starting-lap crossing plus 2,000 ms. A strictly later frame counted as a violation. This audit is separate from the planner's stopping rule. A missing checkpoint has no observed crossing time.

| Progress at the old limit | Cases | Late crossings | Aligned finishes | Standard finishes |
|---|---:|---:|---:|---:|
| All reached, all timely | 97 | 0 | 78 | 90 |
| All reached, at least one late | 26 | 61 | 0 | 0 |
| Missing at least one, another late | 18 | 19 | 0 | 0 |
| Missing at least one, none observed late | 244 | 0 | 0 | 0 |

The 80 late crossings came from 44 cases, of which 18 were also among the 262 cases missing a checkpoint. **Neither extension finished any of those 288 cases.** No extension crossed another checkpoint after the old limit. Every late finish had already cleared all checkpoints on time. These observations may reflect proximity to the finish and other properties of these particular paths. They cannot establish that a different strategy could never finish.

The 97 timely, complete cases exactly matched those with the same ordered decision starts, winning indices and cumulative draw counts under both historical cutoff rules. Simulator charges could differ. All 97 came from the 98 earlier final-limit cases. The exception was Winter 3, seed 10, worker 5, Standard receiver, 3 s borrowed. At 24,000 ms, decision indices differed (40 with cutoffs, 53 without) after the same 28,113 draws. The reconstructed no-cutoff path crossed checkpoint 5 at 28,024 ms against a strict limit of 27,896. Neither extension finished it. The other 287 cases comprised six early stops, 140 first empty pools and 141 later empty pools.

## Effect on the duration contrast

Define D(h) as the own finish fraction minus the borrowed finish fraction after h seconds. The table reports numerators for D(8) − D(3), each divided by the row's denominator. The final column allows a separate choice of either observed extension for each timeout, even with hindsight. See the [arithmetic sensitivity plan](sensitivity-plan.md).

| Group | Denominator | Prior | Aligned | Standard | Hindsight range |
|---|---:|---:|---:|---:|---:|
| All | 244 | 123 | 125 | 131 | 122–134 |
| Desert 1 | 60 | 24 | 23 | 29 | 22–30 |
| Summer 5 | 76 | 61 | 58 | 58 | 58 |
| Summer 7 | 48 | 23 | 18 | 17 | 17–18 |
| Winter 3 | 46 | 17 | 20 | 21 | 19–22 |
| Winter 5 | 14 | −2 | 6 | 6 | 6 |
| Standard receiver | 122 | 58 | 64 | 65 | 62–67 |
| Once receiver | 122 | 65 | 61 | 66 | 60–67 |

Overall, D(3) and D(8) had numerators 74 and 197 originally, 61 and 186 under aligned replay, and 53 and 184 under Standard. The increases were 50.4, 51.2 and 53.7 percentage points. The hindsight range at T + 2,000 was 50.0–54.9 points. At T + 500 and T + 1,000 its numerators were 120 and 115–120, respectively. These ranges describe assignment of the observed branches only. They are neither confidence intervals nor guarantees for other policies.

Any extension preserving all prior finishes needs at least 90 additional 8 s borrowed finishes to close the original 123-case contrast, even if it adds all 33 available 3 s own finishes and none in the two opposing cells. A post-hoc refinement uses checkpoint availability. Only 36 of 221 old 8 s borrowed timeouts had all checkpoints at the old limit. Thus at least 54 of the other 185 would need to finish. If an extension crosses no further checkpoints, at most 36 borrowed 8 s and 20 own 3 s cases can be added. The numerator then remains at least 123 − 36 − 20 = 67, or 27.5 points.

## Reconstruction and verification

The main procedure rebuilt the 28,812 post-playback winner commitments from the logged indices and stream by regenerating the aligned base and Pulse edits. It did not rescore every historical candidate. All 591 prior finishes matched the archived bytes and digests and passed fresh replay and game verification. The 385 historical timeouts lacked full applied recordings and full-input hashes. Each reconstructed timeout reproduced the original end frame and unfinished status and passed a separate uninterrupted replay. Their exact equivalence to an unavailable recording cannot be established.

Across all 976 histories and 770 extended paths, every observed finish passed the local game verifier with the reported time and complete checkpoints. All 168 late successes were timely at every checkpoint. The two extension policies produced 108 distinct late successes when grouped by layout, finish frame and applied-input digest.

The [five prespecified full reruns](validation-protocol.md) used the first 8 s borrowed timeout on each track in the historical ordering by seed, worker and receiver. Each was a Once receiver with an empty first pool under the earlier cutoff rules. The reruns recomputed all candidate scores in the no-cutoff controller without reading the historical winner indices or reconstruction. They reproduced all 118 decisions, meter counts, terminal frames and reconstructed full-input and exposed-state digests. None of the five was among the 90 late rescues.

| Track | Seed / worker | Rescored decisions | Reproduced timeout (ms) | Full rerun ticks | Distinct late successes accepted in stock worker |
|---|---:|---:|---:|---:|---:|
| Desert 1 | 7 / 0 | 17 | 25,439 | 7,759,102 | 25 |
| Summer 5 | 7 / 1 | 42 | 50,063 | 20,514,334 | 8 |
| Summer 7 | 7 / 0 | 23 | 31,429 | 10,861,922 | 29 |
| Winter 3 | 7 / 0 | 26 | 34,678 | 12,544,904 | 15 |
| Winter 5 | 7 / 2 | 10 | 18,606 | 4,219,608 | 31 |

The last column is a separate check of **all** late successes on that track. Under the GJS compatibility harness, the unmodified game worker accepted all 108 distinct recordings at their stated finish frames and rejected all 216 one-frame-early or one-frame-late requests. The runtimes share the same physics. Unfinished trajectories have a replayed endpoint and no verifier verdict.

### Separate verification of all 98 prior final-limit cases

After seeing where the late finishes occurred, we [specified a second audit](acg_tail_limits_protocol.md) covering all 98 earlier final-limit cases, including the Winter 3 exception. This is a post-hoc check of the fixed histories behind every successful extension. We repeated the **historical search without intermediate cutoffs** from zero, using all original proposals and scores. These search processes received the source pair and assignment without the earlier winners, reconstruction or outcome. Only after a search process exited did a separate decoder read the reconstructed tape. We compared every applied control byte through T + 300 ms.

| Track | Full reruns | Decisions | Bytes compared | Aligned rescues covered | Standard rescues covered |
|---|---:|---:|---:|---:|---:|
| Desert 1 | 22 | 437 | 559,658 | 13 | 21 |
| Summer 5 | 7 | 314 | 350,441 | 7 | 7 |
| Summer 7 | 33 | 849 | 1,037,157 | 27 | 28 |
| Winter 3 | 13 | 398 | 450,814 | 9 | 12 |
| Winter 5 | 23 | 300 | 427,938 | 22 | 22 |
| Total | 98 | 2,298 | 2,826,008 | 78 | 90 |

**No byte differed.** The reruns reproduced all decision records, step counts, exposed endpoint digests and timeout frames. In particular the Winter 3 rerun selected index 53 at 24,000 ms and matched all 34,678 controls. The [98-case ledger](../../../../results/research/acg-followup/extension-tail/acg_tail_limits/results.json) and [receipt](../../../../results/research/acg-followup/extension-tail/acg_tail_limits_receipt.json) cover all 90 reconstructed histories producing at least one late success. The rescoring ended at the original limit. It adds no new late trials.

The two disjoint audits rescored 103 of the 385 historical timeout paths. For the other 282 we reconstructed the logged choices and checked the resulting trajectory by replay, without reevaluating every candidate. Agreement in the checked cases supports reconstruction under the same implementation. It cannot recover an unavailable historical recording.

## Simulation and verification costs

| Activity | Direct simulator steps | Additional opaque game-verifier requests |
|---|---:|---:|
| Historical 976 no-cutoff runs | 13,924,635,505 | 0 |
| Historical successful replays, two passes inferred from code | 43,092,734 | 1,182 |
| Reconstruct 976 paths | 97,404,083 | 0 |
| Uninterrupted reconstruction checks | 69,130,425 | 591 |
| Shared setup for 385 extension pairs | 26,075,080 | 0 |
| Aligned continuations | 544,324 | 0 |
| Standard continuations | 97,528,018 | 0 |
| Uninterrupted extension checks | 53,227,736 | 168 |
| Five prespecified historical rescorings | 55,899,870 | 0 |
| Stock-worker accepted and timing-control requests | 0 | 324 |
| Separate post-hoc audit of 98 histories | 1,089,226,744 | 0 |

The historical controller's timed portion used 332,452.7 CPU seconds and 400,539.6 summed elapsed seconds. Its successful tapes totalled 21,546,367 ms. The historical driver checked each once during acquisition and again in a fresh engine per track. The historical replays above are inferred from that code and the recorded times. Earlier source generation is outside this accounting.

Reconstruction and checks used 5,785.3 CPU seconds and 8,165.6 summed job seconds. Extensions and checks used 5,391.0 CPU seconds and 9,331.0 summed job seconds. In 688 decisions, Standard spent 96,994,766 steps on rollouts and 533,252 applying selected actions. Aligned replay used about 1/179 of Standard's post-limit simulation. The five full rescorings took 1,677.1 CPU seconds and 3,073.0 summed job seconds. The stock-worker groups took 322.4 summed job seconds. CPU times cover instrumented worker scopes. Summed elapsed times include overlapping jobs. The game verifier's internal simulation is opaque.

The primary extension, reconstruction and five-case validation together used 399,809,536 directly counted steps. The separate post-hoc audit took 27,148.0 CPU seconds for search, 22.0 CPU seconds for decoding and 51,910.9 summed job seconds. Including that audit brings follow-up work to 1,489,036,280 steps, excluding the historical study. All four phases completed without a technical stop. The [numerical checks](README.md) reproduce the schedules and summaries without game assets. All runs used local files. No automated result was sent to a leaderboard.
