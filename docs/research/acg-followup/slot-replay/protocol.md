# Reconstructing rejected candidates and selected actions

Exploratory validation plan, fixed locally on 28 December 2026. Earlier results informed this check. We knew the 140 original borrowed first-pool misses, six earlier stops, the four selected repeats, and the absence of short-scoring finishes in the completed Desert 1 panel. Both phase schedules are fixed before this check starts. Other short-panel runs are still in progress. This is an implementation audit of existing cases. It adds no independent gameplay observations and has no external registration.

## Comparisons

Use the same offline engine, reference and original pair recordings. Share the existing simulator interface, input decoder, control lookup, Pulse primitives and random-number stream. Independently reconstruct the reference, checkpoint times, playback, state decoding, alignment, scoring, cutoff polling, proposal order and first finite minimum. Do not call the original planning, roll-out, ranking or release functions. The new worker receives the source pair and design only. The coordinator compares its reduced predictions with archived outcomes after replay.

The next unpassed checkpoint has deadline equal to its reference crossing plus 2,000 ticks. Inspect it after each tick. A crossing on the first late tick can move the pending index before polling. An unfinished candidate ending before the scoring endpoint is rejected. A candidate reaching that endpoint can receive a finite score on an expiry tick. Count both situations, retain the original semantics, and distinguish projected crossings from those of the selected car. For a completed lap the score is its finish time minus T minus 1,000,000. Otherwise the finite score is time lag plus 100 times distance, 20 times positive speed deficit and 5 times unsigned angular error, in the original units. Match to the nearest reference position within 4,000 ticks, breaking ties by earlier row. Aligned driving uses this same initial range, then searches within 60 ticks of the previous match plus one. Edits start a new alignment at the end of their proposed second. The unedited rollout continues the same alignment.

## Phase one

Use the original eight-second release ledger and its stop records. Include all 140 borrowed empty first pools and all six borrowed pre-handoff stops. Also include the first own-window decision for both receivers of the lexicographically first (seed, worker) pair per track. These ten positive controls have known accepted actions. Run the controls first, then the six early exits, then the 140 empty pools, in ascending track, seed, worker and receiver order in each group. For each case build the reference by driving once from tick zero. Replay every candidate on a newly created car from tick zero using the same fixed playback and original cutoffs. No snapshots or restores in this phase. A pre-handoff stop uses one new car and has no candidate slots. Compare each start, projected pending checkpoint, deadline, exact stopping frame, count, reason, work, and cumulative draw count with the available records. For accepted controls compare the selected index and full first-decision charge and replay that commitment from zero.

The first slot uses position-aligned driving. Its executed part overwrites the reference template for the first second. Any unused tail stays at its original reference values, including when a cutoff interrupts this slot before one second. Generate 128 edits from separate copies of that full template. For the 140 misses count distinct planned first-second sequences within each pool and distinct sequences through the actual simulated part of that second. Count edited slots matching the baseline through that part but differing later. Compare by byte equality in memory and retain aggregate counts. Repeating a sequence adds no distinct proposal. Matching stops alone cannot establish exact agreement with unarchived candidate controls or trajectories.

## Phase two

Wait for the complete reduced short-scoring ledger. Use exactly the first pair on each track in ascending (seed, worker) order from the original release cohort. These are Desert 1 (7, 0), Summer 5 (7, 1), Summer 7 (7, 0), Winter 3 (7, 0) and Winter 5 (7, 2). Cross both receiving directions, own and borrowed playback, and legacy and disabled intermediate cutoffs for 40 scheduled jobs. Keep all stops. This selection rule uses no short-scoring outcome. The prior inspection of some short-scoring results limits its evidential strength.

Independently rescore every reached decision, all 129 slots, with one second of proposed driving and no forecast. Intermediate scoring can use one saved state per decision. Compare the chosen slot, finite and endpoint counts, cumulative draws, steps, stages, end frame, recorded crossings, empty-pool details, and successful input digests wherever available. The archived logs lack individual score vectors. Keep score digests for the reconstruction and report the number of matching choices. Also replay all 129 candidates of the last reached decision on separate new cars from tick zero, without restores, and compare their scores and stops to the reconstruction. This includes rejected final pools and unfinished last commitments. Replay each selected sequence directly on a new car from tick zero, through the actual stop including unsuccessful paths. Check its status at that tick, all executed crossings, and the final exposed state against the reconstruction. An empty final pool leaves no further selected commitment to replay. No continuation past the recorded stopping rule.

## Resources and error handling

Let T be reference ticks, L = T + 300 and H = b + 8,000. Bound each miss by T + 129(H + 4,000), each positive control by that amount plus H + 1,000, and each early exit by T + H. For each short job bound the work by T + H + 130(L − H) + 129L + L, including final-pool and direct selected replays. These are worst-case simulation steps. They exclude earlier acquisition, decoding, startup, hashing and analysis.

| Scheduled work | Jobs | Maximum ticks |
|---|---:|---:|
| Original rejected first pools | 140 | 240,176,779 |
| Pre-handoff exits | 6 | 276,653 |
| Positive first-decision controls | 10 | 17,187,430 |
| Short scoring including direct replays | 40 | 288,076,920 |
| Total | 196 | 545,717,782 |

Use one offline child at a time at niceness +8 or higher with a 60-minute child timeout. Seal the schedules, source hashes, available input ledgers, runtime and plan before starting phase one. Bind the completed short ledger and phase-two code before phase two. Check files at both ends and check metadata between jobs. Stop on any mismatch, preserve diagnostics privately and document any restart. Do not substitute cases. Keep recordings, controls, game files and state bytes private. Release only aggregates, digests, counts and numerical checks. Do not contact game services or upload automated runs.
