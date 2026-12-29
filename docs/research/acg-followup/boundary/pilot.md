# Offline checkpoint-boundary audit: pilot

This audit asks a narrower question than whether changing the checkpoint rule
would alter the experiment. It checks the actual checkpoint crossing frames in
saved, completed release-study recordings. It does not replay candidate search
trees or recover the controls of unsuccessful attempts.

The original `drive` function updates the next-checkpoint index after each step,
then stops when the *new* next checkpoint is unpassed after its deadline. Thus,
a checkpoint crossed on the first tick after its deadline is no longer the
next checkpoint when the test occurs. A literal strict crossing rule would reject
that crossing. Committed segments may be driven without that cutoff, so the
recorded trajectory audit checks all positive lateness, not just one tick.
The semantics of polling the next unpassed checkpoint and of requiring each
crossing by its deadline should not be treated as interchangeable.

The audit matches every one of the 1,718 private job records against the sealed
release schedule and corresponding reduced public row and runs the study's
existing row verifier. All ten controls and 1,222 of 1,708 experimental jobs
finished; the 1,232 successful records reduce to 903 distinct `(track, input
hash, finish time)` recordings. It decodes and checks input hashes and replays
each tape in the local physics engine, parsing next-checkpoint indices on every
frame directly. Crossing frames are compared with the reference crossing plus
2,000 ms. Game assets and recordings remain private; only hashes, frames and job
identities are output. The reference and every audited successful tape must
finish at their recorded frame with the same number of checkpoints.

The pilot uses the first two distinct successful recordings on each of the five
tracks, a convenience sample of 10 distinct tapes representing 35 logged jobs.
None crossed strictly after its deadline or exactly on its deadline. This is not
an estimate for the complete study; the full audit is required for that.
Running the pilot took 9.9 seconds including the five physics-engine startups.
See `results/research/acg-followup/boundary/pilot.json` for raw frame data.

Even a clean complete trajectory audit would not rule out a different search
outcome under strict deadlines: the original search considers and discards many
candidate rollouts, and the saved successful trajectory cannot reconstruct all
of their checkpoint crossings. Similarly, failed attempts lack complete saved
transcripts. Quantifying counterfactual effects would require replaying search
with a revised rule and carefully comparing paired outcomes and costs.
