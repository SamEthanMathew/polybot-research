# Exact check of the conditional label bootstrap

28 December 2026. The original Monte Carlo interval, observed gap, by-track differences, prefix counts and recovery outcomes are already known. This exploratory calculation adds no simulated trajectories and no population test.

Rebuild the primary 8 s minus 3 s change in own-minus-borrowed finish fractions. Preserve both directions, all tracks and the actual count of qualified cases in each of the 40 seed and worker labels. Compute the inverse empirical CDF at 0.025 and 0.975 for the exact distribution of 40 independent draws with replacement among these labels, with rational arithmetic and integer multiplicities. Propagate a joint distribution of signed totals and counts. Divide only after taking all 40 draws. Compare with the original 20,000-draw NumPy calculation, retaining its published endpoints separately.

Describe the label sizes and the full ranges on deleting one label, one seed, one worker index, one track or one distinct Standard prefix. Keep unselected pairs out of the estimand because a reciprocal comparison needs two solutions. Report equal-label, equal-track and equal-Standard-prefix averages as separate weightings of the same observations.

Check whether distinct stream labels happened to use overlapping Mulberry32 state-counter intervals within the paired generation and the original recovery and cutoff studies. Include skipped draws. For each label use the largest consumed draw index across its repetitions. Preserve intentional reuse as one common interval. Distinct positions do not imply independent draws or unrelated layouts. This check concerns recorded uses of this generator in the specified studies only.
