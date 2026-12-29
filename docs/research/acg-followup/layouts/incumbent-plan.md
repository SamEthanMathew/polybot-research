# Which edit should a planner try if it may keep a solution?

Local decision during the nine-layout generation phase. No qualification, prediction, immediate pass or crossed recovery had begun on those layouts. We know the original five-track results, including the retrospective improvement counts and the four-case pilot in which a different gate never accepted a donor. The present test is motivated by those results. Keep the two panels separate. All tracks and recordings were used in earlier work.

## Problem at the split

This is an **offline editing** decision at b, before committing the proposed playback. One attempt is allowed and its entire output may be discarded. Given the three prior verified laps, preserve the receiving prefix exactly. Keep the fastest available completion compatible with this prefix, with time I. This is the receiver's own lap or the starting lap if its prefix through b is identical and its time is faster. The partner differs in its opening by eligibility. Keep the original on a tie. A stored solution is identified by track, cut and input digest with its verified time. End uses of the records are read-only lookups in the sealed evidence. No live controller is allowed to go back after playing an edit.

All receivers in every eligible pair count, including playback exits and failed searches. Save predictions on the additional tracks from the existing separate handoff measurements before either the immediate or crossed recoveries. Each option gets the same underlying material. Use the starting-lap guide, scheduled absolute draw alignment, intermediate cutoffs and the original T + 300 ms limit. No information from an outcome chosen after a handoff is accessible before choosing the pass.

## Decisions

The primary comparison uses a three-second interval, one extra forecast horizon. Report the eight-second version separately. For a receiver at b choose between the following possible single passes.

* Now replans immediately, keeping the current prefix.
* Own plays the next h seconds of the receiving lap and then replans.
* Borrow does the same with partner controls.

The proposed decision rule first simulates the Own and Borrow playback probes from the prefix. A probe stopped by an intermediate cutoff has no score. If it finishes during playback, its estimate is its actual time. At a reached handoff with no finish use the starting-lap estimate T + J from the original Standard cost in floating point, with no rounding. Prefer the smaller estimate, favour Own on a tie. Use that option only if its estimate is **strictly below I**. Otherwise select Now. A control for access to the partner uses only the Own probe and the same threshold, reverting to Now. Use the selected pass exactly once even when it will fail. A failed, tied or slower attempt leaves the retained solution unchanged. Directly retaining I with no search is the zero-gain control.

On the original five tracks use the already measured 244 immediate and paired playback attempts. On the additional nine tracks the two playback conditions come from the fixed crossed trials with the starting guide. Separately acquire exactly one immediate Standard pass per receiving prefix. Use the same trace construction, stream, reference checkpoint list, rule, simulator-step cap of 20,000,000, direct verification protocol and successful-input digests as the other two options. No change to generation, qualification or the existing 24 recovery trials. Keep failures and technical interruptions. Use up to three low-priority immediate jobs at once. Save the manifests and independent reduced audit separately.

## Measurements

Primary endpoint is the sum of positive milliseconds saved over I by the proposed rule minus the same quantity for Now on the additional panel at three seconds. Report improvements, selected options, gain, outcomes relative to Now per receiver (better, equal, worse), peak gain, per-track effects, and simulation costs for all fixed and conditional policies. Compare with the Own-only probe rule to isolate the effects of allowing the partner. Include gains over the best prior time with restart across the three known laps separately. Count raw finishes before retaining I. Show the hindsight ceiling over the three measured passes, which is unavailable to a single-pass decision. Include zero-eligibility tracks in the flow. Keep prior and additional-track estimates distinct. Every rule retains at least I by construction. The empirical question is which attempted edits improve I and the work required. No significance or generalisation claim.

## Accounting

Use the same ceiling of 26,500,000 explicit steps per editing decision across both panels. Charge each search for constructing all three traces T + F_Standard + F_Once, simulating its own selected pass from zero (including prefix, playback, rollouts and replay of commitments) and T + 3F direct checks for a new finish F. This is a standardised charge. Only the starting trace and fewer checks were actually used in parts of the historical study. The two conditional rules add separate unreused probes at their actual playback cost from tick zero, even if they then run a pass with the same playback. No cost is assigned to retaining an already checked solution. This is lookup of a fixed policy in fully observed branches, not the cost of collecting all of them.

With all three prior laps and the new cap at most 50,100 ms and a one-second minimum cut, a pass uses at most 50 × (129 × 4,000 + 1,000) search steps plus the three traces, two probes, its own played history and four direct check lengths. This is at most 26,351,000 steps. Check the observed charges and limits directly. No partial attempts or use of unspent capacity. Charge prior generation separately. No inclusion of setup, hash cost, private input acquisition or opaque work inside the verifier. This is a bound on simulator steps, not elapsed time. Preserve the earlier anti-upload and privacy restrictions.
