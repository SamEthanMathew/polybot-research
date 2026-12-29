# Same-trajectory finish-threshold sensitivity

This analysis was specified on 27 December 2026 **after the 16-run pilot outcomes and their figure were inspected**. It reuses those outcomes and must be labeled post hoc; it creates no new trajectories or independent cases.

Take every one of the eight `T+2000 ms` policy runs, covering both selected tracks, own/borrowed playback and widths one/four. Evaluate the recorded finish time of each **same generated trajectory** against the inclusive `T+300 ms` and `T+2000 ms` finish thresholds. If a search has no recorded finish, count no observed finish by either threshold, and preserve its terminal reason. This is threshold reclassification under the longer-cap policy; do not present it as how the actual shorter-cap search behaved or as proof that a failed trajectory could never finish.

Verify the complete eight-cell schedule against the original 16-cell reduced ledger and the independently audited pilot checksum. Report every case, both threshold labels and raw finish offsets. The two receiving cases were selected from earlier results, paired arms share sources and streams, and the generated trajectories used the longer-cap planner's horizons and decisions. Do not compute a p-value, a confidence interval, or a population effect.
