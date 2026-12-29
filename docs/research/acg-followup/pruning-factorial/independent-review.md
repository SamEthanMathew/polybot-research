# Independent audit of the 8M checkpoint and scoring experiment

Reviewed on 28 December 2026. This internal review uses the [fixed protocol](protocol.md), source and records. The four handoffs were chosen from previously observed failures. The design can describe how these searches stopped and how much simulated work they used. Its four cases cannot support a population estimate.

## What the original rollouts establish

The earlier [stop ledger](../../../../results/research/acg-exchange/stops.json) covers 146 eight-second borrowed runs in which the planner took no new action. Five Winter 3 runs and one Summer 5 run stopped during fixed playback. The latter was a case with a two-second prefix, so its stop at 9,624 ms preceded the intended 10,000 ms handoff. The remaining 140 reached a first decision. In every one of these pools, all 129 candidate slots hit the same recorded checkpoint timeout. Candidate slots can contain duplicate controls.

| Track | Prefix (ms) | Handoff (ms) | Timeout frame | Elapsed from handoff (ms) | Pools |
|---|---:|---:|---:|---:|---:|
| Summer 5 | 1,000 | 9,000 | 9,624 | 624 | 40 |
| Summer 7 | 1,000 | 9,000 | 10,416 | 1,416 | 11 |
| Winter 5 | 1,000 | 9,000 | 10,604 | 1,604 | 10 |
| Desert 1 | 2,000 | 10,000 | 12,729 | 2,729 | 4 |
| Winter 3 | 1,000 | 9,000 | 11,976 | 2,976 | 41 |
| Desert 1 | 1,000 | 9,000 | 12,729 | 3,729 | 34 |

Counting only original rollouts that lasted strictly beyond each elapsed time, all 129 slots remained active in **100, 79, 34 and 0** of the 140 pools after **1, 2, 3 and 4 seconds**, respectively. Each timeout was one tick after its recorded limit. This post hoc calculation uses the recorded handoff for each case. It provides no alternative scores, later decisions or evidence that a different search would finish. The repeated times also make clear why treating the 18,060 slots as independent observations would be misleading.

Applying the pilot's fixed choice of track and receiver, then choosing the smallest eligible seed and worker within each, reproduces Desert 1 / Once (7, 0), Summer 7 / Standard (8, 1), Winter 3 / Once (7, 0) and Winter 5 / Standard (7, 2). That leaves 96 of the 100 cases outside this factorial.

## Implementation and resource accounting

The original policy scores the one-second proposal with up to another three seconds of position-aligned continuation. The short policy scores the proposal at the end of the commitment. The score is consequently evaluated at different states. At a fixed scoring policy, the cutoff contrast changes only the list of intermediate checkpoint timeouts supplied during playback and rollout. Both conditions retain mandatory game checkpoints and the same final limit of T + 300 ms. None of the four original playbacks timed out.

The legacy code updates the next unpassed checkpoint before testing its deadline. A crossing one tick late can escape the test. Commitment replay is unguarded. A rollout can also time out exactly at the scoring endpoint and still receive a finite score. The acquisition field `expired_at_horizon` counts every observed expiry exactly at that endpoint before scoring. Its interpretation as a finite-score count requires an extra check when it is positive.

Each decision reserves 129 full rollouts plus one full commitment, each truncated at the final limit. At frame a with R = T + 300 − a remaining ticks, the reservation is 129 × min(R, H) + min(R, 1,000) for H of 4,000 or 1,000. The meter also charges T for the reference and 9,000 for the prefix and borrowed playback. In the absence of earlier stops the corresponding total bounds are as follows.

| Track | Original maximum | Short maximum |
|---|---:|---:|
| Desert 1 | 7,759,102 | 2,171,209 |
| Summer 7 | 10,861,922 | 2,955,899 |
| Winter 3 | 12,544,904 | 3,381,518 |
| Winter 5 | 4,219,608 | 1,276,086 |

The 8M cap can therefore censor only the original scoring policy on Summer 7 and Winter 3. Equal nominal caps permit different amounts of work and different numbers of decisions. Scoring, proposals, snapshot copying, source acquisition, process overhead and any replay or opaque game verification are outside the simulation meter.

## Completed schedule and comparisons

I found no blocking inconsistency in the reduced measurements, the 16 rows of the [report](report.md) or the plotted action counts and censor labels. The [completed ledger](../../../../results/research/acg-followup/pruning-factorial/factorial.json) has SHA-256 `6cb5705543a4351addd8a28d75eeaf8d523da027a32dd0a3206ad57071d82dac`. The following table uses the fixed order Desert 1, Summer 7, Winter 3, Winter 5.

| Score endpoint | Intermediate cutoff | First finite slots per case | Committed actions by case | Stops | Charged steps |
|---|---|---:|---|---|---:|
| Original | Legacy | 0 | 0, 0, 0, 0 | 4 empty pools | 1,399,477 |
| Short | Legacy | 129 | 3, 1, 2, 1 | 4 empty pools | 1,406,477 |
| Original | Disabled | 129 | 17, 15, 15, 10 | 2 final limits, 2 budget censors | 27,572,217 |
| Short | Disabled | 129 | 17, 23, 26, 10 | 4 final limits | 9,784,712 |

Fourteen attempts reached a terminal outcome without finishing. The other two stopped because the simulator budget could not cover a further decision. Summer 7 and Winter 3 had 204,871 and 201,622 ticks left respectively at frame 24,000, each against a 517,000-tick reservation. Neither censor supplies an observed terminal outcome under this cap. The six final-limit counts include shortened last commitments. No case produced a finish. No successful-output replay, game verification or strict crossing-time verification applied, so this experiment provides no evidence about the strict validity of successful recordings.

All 148 decision records passed the reservation, charged work, action index, finite-slot and cumulative random-draw checks. There were zero recorded expiries exactly at the scoring horizon. The total was 40,162,883 metered ticks. The completed job records sum to 782.507 seconds of internally measured CPU, 771.702 seconds of internal elapsed time and 774.051 seconds of coordinator elapsed time. The intervals differ in what they cover. These totals exclude the partially run job abandoned during the pause, the pause itself, and previous studies. They should not be presented as a full project cost or a speed benchmark.

All eight legacy records reproduce the pilot's non-timing fields. Under short scoring, the logged decisions before each eventual empty pool agree across cutoff settings, seven committed decisions in all. At the corresponding next decision, all four unguarded pools had 129 finite slots where each legacy pool had zero. Disabling the cutoff allowed continued decisions to the time limit in those four short searches. No finish followed. The extra 7,000 ticks used by the short legacy searches relative to their original legacy controls equal the duration of the seven committed replays. The [separate slot-level replay](../pruning-stop/report.md) supplies the evidence for the common absolute timeouts. Aggregate work alone would not establish that result.

For original scoring with cutoffs disabled, Desert 1 and Winter 5 reproduced the complete recorded decisions and common terminal fields from the previous [deadline study](../../../../results/research/acg-exchange/deadline.json). Summer 7 and Winter 3 each reproduced the first 15 decisions. I compared start frames, chosen indices, metered steps and cumulative draws, plus reference duration, initial draws, proposal stream and input-prefix and playback digests. The two historical studies' recorded release measurements agree on each selected case. The new factorial ledger omits release measurements, intermediate simulation-state digests and per-candidate control bytes. Consequently the protocol's proposed state comparison is only partially supportable. Matching recorded prefixes and frame counters cannot establish equality of intermediate physics states or all candidate inputs.

## Independent checks and limits

Run `python3 tools/acg_factorial_audit.py` from the repository root for the reduced checks. This [standard-library verifier](../../../../tools/acg_factorial_audit.py) reconstructs the original timeout counts, four-case selection, treatment order, random-draw consumption, reservation logic and historical comparisons directly from the reduced files. It imports no acquisition implementation. In a separate historical cross-check, its Pulse draw calculation agreed at all 6,643 decisions in the 244 previous eight-second borrowed cases with cutoffs disabled. Deliberately changing a draw count, cost, terminal label, censor position or finite count in memory caused the corresponding check to reject the altered record.

On the original checkout, `python3 tools/acg_factorial_audit.py --local` also verified the 113 named input hashes, private manifest and every original private row against its reduced entry. The protocol and manifest had file times earlier than the first output. The private manifest digest was `5734e2ad17cfc6ea16a6dd886495011a092db6835b81735f495f5b5b25d5a77e`. The 27 December pause snapshots preserve all nine earlier completed rows unchanged. Winter 3 / Once, short scoring with the legacy cutoff, had no partial outcome before restart. Its completed record matches the earlier pilot. The interruption remains in the final ledger. I also checked all 286 recorded initial and pooled deadline lookups against the archived reference crossing plus 2,000 ms. These checks cannot establish external registration, every file or network access, or correctness of unobserved physics. I launched no new simulation jobs for this review.

For the paper, the clearest distinction is between a planner finding a scoreable first action and the car finishing before the time limit. The two censored outcomes, prior selection and joint change of horizon and scoring endpoint limit broader claims. A larger uncensored rerun could check the missing outcomes, but reusing the same four cases leaves the scope of inference unchanged.
