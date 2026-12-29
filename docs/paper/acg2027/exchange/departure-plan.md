# Does the ranking help once departure is required?

**24 December 2026 UTC.** This additional local design precedes any new full passes under these two controls. It is exploratory. We know the December 17 studies and the December 24 diagnostics including every Standard and Once result, the earlier fixed-pool forced choices and the floor in 44 short diagnostic pools. The eleven-track primary test remains the one specified in the [December 17 plan](../extension/protocol.md). There is no external registration.

## Sample and interventions

Use exactly the 200 controlled opportunities in `development.json`. These are the five development starts, seeds 7–11, workers 0–7. At the first disagreement between Standard and Relaxed, let E contain one representative per distinct, finite, in-gate one-second input different from the unedited reference, in proposal order. Membership uses the score’s actual matched row at the end of the 3 s lookahead. The preceding history is common. At this split Standard chose the unchanged segment in all 200 cases and Once took the Relaxed winner. Prior reconstruction found all E nonempty and Forced different from Once in all 200 cases.

Run one full first sweep per opportunity for each of the following controls, irrespective of the results, with unchanged segment count limits and proposer. Never pass the starting lap’s target to a controller.

* Forced takes the first minimum of Standard over E at this decision only.
* Uniform takes one pseudorandom member of E at this decision only. Let the draw be the zero-based index given by `random.Random(270000000 + 100000*i + 1000*seed + worker).randrange(len(E))` in Python 3.12, with i the track’s index in alphabetic order. This randomness is separate from the search stream. Retain matches to any other choice and rerun them to check deterministic identity.

Use Standard at every other decision. The common width-one planner has a 1,000 ms segment, 3,000 ms further rollout and 128 Pulse edits plus unedited. Use its checkpoint slack, T + 300 ms cap, game, reference, stream, ties and failure rule exactly as before. Rebuild the original pool through the split, compare scores, input classes, winners, simulator state digests and draw counts with the historical stream. Require a common random state immediately after the choice and equal draw counts at all commonly reached decisions. Verify the active choice independently of the earlier rankings. Record charged ticks by branch. The number of opportunities is fixed. The actual work can differ on early termination. A finish must replay from tick zero, pass game verification and be checked in a fresh process. No servers, uploads or release of recordings.

## Analysis

Report mean paired retained gain of Once minus Forced (higher favours Once), total gain, median, paired wins, ties and losses on all 200, finishes, improvements and all five track contrasts. Zero gain includes failures and equal or slower finishes. Give Uniform and Standard alongside as descriptive checks, respecting paired opportunities and the repeated streams across tracks. No new test of significance, stopping rule or claim about the full-budget repeated policy. Where choices coincide, require deterministic outcome and accounting agreement.

For a check on exchanging controls after *two edited choices*, exchange Once and Forced continuations at the same tick in all pairs where both finish, in both directions. Apply the same T + 2 s final limit and no intermediate deadlines. Verify every finish. Record time, distance and heading at transfer and how many donors retain a gain. Report all available results even if there are few or none. This additional check does not enlarge the original 122 matched pairs.
