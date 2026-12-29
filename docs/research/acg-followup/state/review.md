# Independent review of the handoff-state audit

Reviewed 26 December 2026 against the private source rows and the original
release and separation ledgers. I found no blocking error in the joins,
reported calculations, or sampled state replays. This is an audit of the
existing exploratory analysis, not an independent experiment.

## Checks and findings

- The 244 directed `(track, seed, worker, donor)` keys are unique and match
  the three-second separation ledger and the eligible 122 source pairs. For
  every row I independently joined the donor's own-playback and other car's
  exchange-playback release records, checked the handoff tick and identical
  playback lock, and reproduced both finish labels. All 244 original attempts
  reached handoff. Reconstructed separation and heading match the original
  measurements to within `1e-9`.
- Applying the stated inclusive 0.25 m and 5 degree limits produces **129
  directed comparisons from 69 source pairs**. Their `(donor, other)` finish
  counts are **90 both, 35 donor only, 2 other only, and 2 neither**. Of these
  129, 51 are desert-1, 60 summer-5, 14 summer-7, four winter-5, and none
  winter-3. The 129 should not be presented as independent trials.
- I independently recomputed every group count, number of source pairs,
  contact/checkpoint agreement, minimum, maximum and median in the published
  summary. The total of 1,964,000 replay steps also agrees with the per-case
  handoff frames. In the selected subset, all 129 next-checkpoint indices
  agree and 122 pairs have the same four contact bits. The median absolute
  gap in the signed speed field is 0.01205 m/s and the median 10 ms displacement-derived
  vector gap is 0.08696 m/s.
- I wrote an independent sampled replay and direct state decoder in
  `tools/acg_handoff_review_replay.py` and
  `tools/acg_handoff_review_replay.mjs`. Two deterministic cases per track,
  including the largest scalar-speed-gap case on each track, reproduced all
  published position, heading, speed, 10 ms vector-gap, contact and checkpoint
  measurements. This is a 10-case spot check, not an independent replay of
  all 244 measurements; it uses the same offline game engine and source tapes.
- The implementation divides the saved speed field, represented as km/h in
  the existing decoder, by 3.6 for m/s. **Correction:** three of the 244
  comparisons contain a negative decoded value, so the field must not be
  characterized as a nonnegative speed magnitude. The data contain a signed
  game-reported speed field, converted from km/h to m/s; its precise physical
  meaning beyond that has not been independently established. None of the 129
  selected comparisons has a negative field value, so their absolute
  differences are also the differences of field magnitudes; the reported
  selected-subset median remains unchanged. The original code calls the value
  `scalarSpeed` and its difference is arithmetically correct, but the label is
  potentially misleading.
  The velocity proxy uses the change in
  three-dimensional position from exactly 10 one-millisecond steps earlier,
  divided by 0.010 s. Distance is three-dimensional; heading is the wrapped
  difference in projected yaw. The existing state decoder uses flags 8, 16,
  32 and 64 for wheel contacts. The proxy is an interval average based on
  float32 position values, so rounding is amplified by the short interval; it
  is not a direct measurement of instantaneous physics velocity. Contact bits
  are not forces, and yaw does not capture full orientation.
- The reconstruction's sealed manifest matches the current inputs, and the
  read-only `python3 tools/acg_handoff_state.py` reproduction passed. I also
  compared the retained first CSV with the current CSV: all 244 parsed records
  are identical despite differing column order and file hashes. This confirms
  the documented serialization correction, not a change to measurements.

## Interpretation

The audit supports a descriptive observation: within this selected post-hoc
subset, cars receiving the same three seconds of input could be close in
position and yaw and match in checkpoint and contact flags yet have different
recorded recovery outcomes. It does **not** identify which unmeasured state
features or search effects caused those outcomes, prove the cars' full states
were identical, or establish that the reported speed and velocity gaps predict
failure. The thresholds and results were known before this diagnostic; the
cases share source pairs and streams, only four tracks appear in the tight
subset, and the two smallest outcome groups have just two observations each.
Avoid treating post-hoc group medians as a prospective model, significance
test, or causal explanation. Different initial states may also cause the same
control inputs to produce different states over the three-second playback.

The independent audit made no changes to the sealed study code or source data.
