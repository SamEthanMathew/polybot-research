# Independent review of the nine-layout extension

I reviewed the [design](protocol.md) during generation and repeated the numerical
checks after the 1,296 crossed trials closed on 28 December 2026. The public
[report](report.md) agrees with the completed ledgers on selection, whole
continuations, all 432 paired handoffs, finish gaps and costs. The starting-guide
gap widened by **44.4 percentage points**. Changing the guide alone changed the
finish indicator in 52 of 432 assignments. Matching the playback donor to the
guide had little net effect.

## Selection and repeated measurements

Of 72 attempted pairs, 54 qualified. Only Standard failed in four pairs, only
Once in eight, and both in six. The 120 successful generation runs had no
strict checkpoint violations. Both members of every selected pair were verified,
differed at the cut and had enough remaining tape. Qualifying pair counts were
8, 7, 6, 3, 8, 7, 1, 8 and 6 in protocol order. At cuts of one through four
seconds the counts were 26, 24, 3 and 1. The median separation was 2.69 cm.

The observer compares winning segments by control bytes. The generation pool
digest and the qualification digest of actual inputs through the cut serve
different purposes. The 54 pairs have 19 distinct Standard openings and 54 Once
openings when grouped by track, cut and inputs. In 32 pairs the entire Standard
lap matches the starting lap. The two labels then give a repeatability check.
Three different guiding trajectories remain in only 22 pairs. These selected
pairs share tracks and streams across conditions. All layouts had prior project
use. Neither track-level independence nor population sampling follows.

## Whole continuation and recovery

All 108 intact own replays reproduced their times and input digests. All 108
whole exchanges changed controls before the earlier of the original finish and
the attempted transfer's end. None finished by T + 2 s, with no intermediate
guard. The whole replay holds the final donor input after its finish.

Recovery imposes a different endpoint, T + 300 ms, and intermediate cutoffs.
At a fixed duration the own and exchanged windows differ in every pair. I
checked the crossed inputs, shared skipped-draw counts and all exported handoff
rows. Each guide branch reproduced the same handoff within that assignment.
Across replicates, 35 eight-second Standard own handoffs fell into seven
groups with repeated track, frame and control digest. Every group agreed on
all exported handoff fields except the raw state digest. The public data give
no basis to identify which bytes differ or to infer identical hidden states.

Of 432 assignments, 421 reached search. Eleven exited during eight borrowed
seconds. None finished in fixed playback. Counting each early exit three times
is appropriate for resource totals, but gives only eleven separate assignments.

| Guide held fixed | Own 3 s | Borrow 3 s | Own 8 s | Borrow 8 s | Change in gap (points) | Equal tracks | Omit one track |
|---|---:|---:|---:|---:|---:|---:|---:|
| Starting | 100 | 61 | 103 | 16 | +44.4 | +42.9 | +39.4 to +52.2 |
| Standard | 103 | 60 | 103 | 16 | +40.7 | +41.1 | +36.5 to +47.8 |
| Once | 99 | 57 | 99 | 17 | +37.0 | +27.1 | +27.7 to +44.6 |

Each count is out of 108. Under starting guidance the gap increased on seven
layouts and tied on two. Within pairs it increased in 36, stayed fixed in 17
and decreased in one. Restricting to 100 receivers with cuts at most two seconds
gave +44.0 points. Among 44 receivers with three distinct guides the change
was +40.9 points. Duration changes the inputs, traversed road and remaining
search time together.

For borrowing, compare guidance by the donor and by the receiver at the same
handoff. At three seconds 50 finished with both, 9 with donor only, 8 with
receiver only and 41 with neither. At eight seconds the counts were 14, 3,
2 and 89. The net advantage is one receiver at each duration. The guide
affects alignment, proposal construction and scoring together. It has privileged
access to solved controls. Under own playback, guidance by the player whose
controls were just applied still yielded only 101 of 108 finishes at each
duration, despite access to a successful complete lap.

## Edge cases and costs

The next-unpassed-checkpoint guard can miss a crossing on the first late tick.
An abort exactly at the forecast endpoint can still receive a score, and the
commitment replay has no intermediate timeout. No strict violation was recorded
on any of the 834 recovered finishes. No guide ended more than four seconds
before the final limit. No pool faced the corresponding alignment exception.
These checks cannot identify why every rejected candidate failed.

The four recovery components sum to 7,992,436,109 steps, comprising 89,838,912
for all three traces, 9,186,948 for playback, 7,877,062,744 for candidate
rollouts and 16,347,505 for commitments. Direct checks added 19,352,276
acquisition and 58,016,224 fresh-process steps. The largest measured search
used 14,973,699 steps. The largest charge including direct checks was 15,120,006
on a different assignment. Both are below 20 million. The search timeout was
60 minutes with a separate five minutes per fresh verification. The meter omits
internal game-verifier work and wall-time overhead. Generation, qualification
and [pre-search predictions](choice-independent-review.md) are separate costs.

## Reproducible checks

Run `python3 -B tools/acg_layout_audit.py`. The checker reads the completed
generation, qualification and recovery ledgers. It reconstructs stream spacing
from listed prior labels, checks the eligibility grid, draws, paths, replay
evidence and costs. I also reconciled the 432 handoff rows against the
[pre-search records](choice-independent-review.md). The reduced records cannot
authenticate private manifests, recover raw inputs or candidate scores, verify
all hidden state, or independently execute the physics. The pre-acquisition
synthetic checks rejected 15 corrupted variants. They contribute no observations.

| Record | SHA-256 |
|---|---|
| Plan | `5b581e9d162b1f2c7d993d77f28255db32306c4824baf563c61b40050ba19f8b` |
| Generation | `03b3bd1039aa8607d1770c0d90fbf3c7099c2c5f7872dd0e3a2b300fcb9fd548` |
| Qualification | `51fd1e8b46a8db4073129d7ea505a19841ef1afb6cef4cf58cc29745a771d475` |
| Recovery | `03d95a3cb0bdbbae178616dc76bbbdd57146d973f4a026c29c28195b6ad6d3cd` |

### File identities at the initial design review

The recovery driver and worker subsequently gained prediction, screening and
terminal-record fields. The table preserves the original review snapshot.

| File under `tools/` | SHA-256 |
|---|---|
| `acg_fixed_runs.py` | `47d984e1a7cb0775575f5ecf271f117ac5c14a8d74b89f155da57590ded00a69` |
| `acg_layout_generate.py` | `426e72bebd193ad4b52c3ce1a719cd39e2267bed6772952a2f41df9e83ce8670` |
| `acg_layout_generate.mjs` | `a5260ca61ef2d3a8a0d735918ceccc257b0e49787ce8d3637112612e01874de1` |
| `acg_layout_qualify.py` | `97be5bc6d062a8267ca7209a13b5e0c713fe1aeb419c1eeaf9c874f81fe5feb6` |
| `acg_layout_qualify.mjs` | `5cb4f22062264243fab408342bb68254bf74bd954eefb8a99db970c5c776a88d` |
| `acg_layout_recover.py` | `6259f66327deb47585fce03af4fd7f67bd40e57388058e2a24d2ea54e76d24c1` |
| `acg_layout_recover.mjs` | `04e3ea05ba367051aabcea11bf11fbb3ea195f9b245c21fb2f6690079f89d212` |
