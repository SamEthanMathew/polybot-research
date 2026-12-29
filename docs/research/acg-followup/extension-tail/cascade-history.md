# How much search did the late finishes need?

**Post-hoc analysis, 28 December 2026.** On the original five layouts the proposed rule would recover
the same 90 additional assignments as Standard. It would accept a slower time in
18. We inferred these results from both recorded continuations after seeing their outcomes.
No independent trial or fresh simulation enters this comparison.

## Rule for an offline search

Use the [reconstructed histories](acg_tail_report.md) without intermediate cutoffs. Retain
591 finishes. At the old limit L, 300 ms after the starting time T, inspect the other
385 assignments. Decline an extension unless all checkpoints were crossed by their
respective reference times plus 2,000 ms, inclusive. This test uses actual crossings. The historical
planner tested the next pending checkpoint after advancing a tick.

Try continuous alignment to the starting lap for up to 1,700 ms. Keep any finish. Otherwise return to
L, evaluate the ordinary 129 candidates once with the original random stream and apply the selected
segment for up to 1,000 ms. If unfinished, initialize alignment again and follow it directly for up to
700 ms. This rule requires restoring a simulation state. It cannot return an actual moving car to L.

## Outcomes and estimated additional simulator steps

Standard uses the same admitted cases in each row and makes a second search decision if needed.
Skipped cases remain timeouts. No rule in this table loses an observed Standard finish.

| Eligible histories | Admitted | Aligned wins | Searches | Search wins | Total wins | Cascade | Standard |
|---|---:|---:|---:|---:|---:|---:|---:|
| All checkpoints on time | 97 | 78 | 19 | 12 | 90 | 4,054,882 | 7,873,618 |
| All checkpoints regardless of time | 123 | 78 | 45 | 12 | 90 | 9,845,082 | 15,967,418 |
| All timeouts | 385 | 78 | 307 | 12 | 90 | 68,192,482 | 97,528,018 |

For the first row, 54,724 alignment steps plus 3,978,022 rollout steps,
16,267 committed steps and 5,869 realignment steps yield
4,054,882. Of 12 added search finishes, 7 occur in
the first commitment and 5 on fresh alignment. The calculation repeats
the failed aligned rollout in slot zero. Reusing it would cost 4,022,582 steps,
or 67,670,582 without the gate.

**With admission held fixed**, the cascade saves 48.5%
of tail steps. Including 5,553,560 reference and cutoff setup steps for the admitted cases gives
28.4%. Compared with full Standard on
all timeouts, savings are 95.8% for tail work,
75.6% including the same 26,075,080 setup steps on all cases,
and 0.67% also counting 13,924,635,505 historical steps.
The latter two calculations keep all setup work even if admission could be tested earlier.
The recorded reconstruction and validation costs are separate. A fresh reference and output replay
per accepted late finish would add 5,185,940 steps under this rule and
5,185,032 under Standard, plus 90 verifier calls each.

Among 90 matched finishes, 72 times are equal and 18 slower
with the cascade. The delays span 1–836 ms
with a median of 2.5 ms and sum of 908 ms.
The following rows apply the timely checkpoint test.

| Eligible histories | Admitted | Aligned wins | Searches | Search wins | Total wins | Cascade | Standard |
|---|---:|---:|---:|---:|---:|---:|---:|
| Desert 1 | 22 | 13 | 9 | 8 | 21 | 1,875,434 | 2,755,052 |
| Summer 5 | 7 | 7 | 0 | 0 | 7 | 1,538 | 200,080 |
| Summer 7 | 33 | 27 | 6 | 1 | 28 | 1,327,800 | 2,433,698 |
| Winter 3 | 12 | 9 | 3 | 3 | 12 | 620,482 | 1,239,814 |
| Winter 5 | 23 | 22 | 1 | 0 | 22 | 229,628 | 1,244,974 |

## Why these outcomes can be inferred

[Standard](../../../../tools/acg_tail_core.mjs) evaluated continuous alignment in slot zero at L.
Its first unedited endpoint matches the aligned arm in every case. Of 78 aligned finishes,
74 fall inside the first commitment. Since finishes rank ahead of failures,
Standard must finish at least as early in those cases given deterministic restoration. Among the
4 later ones, 2 chose an edited first segment.
An edit starts fresh alignment at its end, reproduced by the next unedited candidate. The other
2 chose the unedited first segment, whose continuous alignment may differ
from a fresh lookup at the next decision. In total 60 successful tapes
matched exactly.

All 8 finishes among 303 second decisions selected the
unedited slot. A failed second decision cannot contain a finishing unedited candidate because the
remaining 700 ms are committed in full. Dropping the second rollouts would therefore save
26,815,818 steps and preserve every Standard finish and time here. We still charge
for executing the remaining inputs. Failed trajectories can change. The additional decision to accept
an aligned finish at L explains the observed time tradeoff.

## How much can the paired contrast move?

Using the [signed count](sensitivity-plan.md), I checked all 1,701 common inclusive
reporting thresholds from 300 through 2,000 ms beyond T. At each threshold each timeout may take either
observed branch with hindsight. For each assignment choose the lower or higher signed contribution
and sum with the retained results. The minimum across all thresholds and choices is
114/244 (46.7 percentage points), first reached at
T + 858 ms. At T + 2,000 ms the possible numerators span 122–134.
This reads already executed paths. Changing an earlier scoring horizon or allowing a different
extension could change the result.

The 97 admissions happen to match the timeouts with the same decision starts,
indices and draw counts with and without intermediate cutoffs. There were 98
guarded final-limit cases. The comparison uses only the reconstructed cutoff-free histories.
Their historical unfinished tapes were unavailable. The selected pairs, directions and repeated
assignments are dependent. A new panel of guarded timeouts can test this rule on different histories.

Run `python3 tools/acg_tail_cascade_history.py` to check the report and
[counts, steps and thresholds](../../../../results/research/acg-followup/extension-tail/cascade-history.json).
Use `--write` to regenerate both from the six reduced inputs.
