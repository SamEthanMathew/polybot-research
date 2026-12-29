# Independent review of the finish-allowance pilot

## Before outcome inspection

This design and source review was recorded on 27 December 2026 before
examining any pilot outcomes. The 16 scheduled cells were still in progress.
The protocol was written after earlier study results were known; the pilot is
exploratory, not externally preregistered or independent replication.

The fixed schedule reproduced the Cartesian product in the protocol: the
lexicographically first eligible pairs, desert-1 `(7, 0)` and winter-5 `(7,
2)`, Standard receiver, eight seconds of own or exchanged playback, finish
allowances 300 or 2,000 ms, and widths one or four. Selection is conditioned
on previously observed double finishes; the code's lexicographic rule can be
checked, but reviewers cannot infer the investigators' prior knowledge from
the selection code.

The width-four arm is a real beam search: it divides 128 edited proposals
across up to four surviving parents, adds one aligned proposal per parent,
and uses the existing score and selection function to keep up to four
parent-and-segment-distinct candidates. It commits each selected child and
returns the fastest committed finish found in the first iteration that has
one. Different parents receive different proposal portions of the shared
random stream; this is a different search policy, not a perfectly matched set
of proposals or a guaranteed improvement. Synthetic checks confirmed that
proposal counts sum to 128 and that beam deduplication uses the documented
parent/control identity.

The `meter` wraps every simulator step for construction of the reference,
fixed playback, recovery rollouts and selected commitments. For `n` parents,
the pre-decision bound `(128+n)*(end-a) + width*(segment_end-a)` safely
upper-bounds the number of candidate and committed steps, including at
shortened end horizons. Synthetic arithmetic checks covered `n=1..4` and
all horizons through 4,000 steps. A decision is not started if that bound
would exceed 16 million. The reserve is intentionally conservative, so
budget-censored runs may leave usable ticks. Simulator ticks are not total
compute: snapshots, proposal generation and wall time are not equalized.
Verification replay is performed separately and reported as its full finish
frame count; work inside the game verifier is explicitly unmetered.

The simulator receives an empty list of intermediate checkpoint time limits,
but finishing still requires the game's checkpoints. Rollouts are capped at
`T + allowance`. Raising that cap changes scoring horizons and can change
which actions are selected, so a longer-cap run is not simply the same
trajectory given extra time. Candidate ties and duplicate handling use the
existing `selectBeam`; successful outputs are checked by full replay and the
game's own verifier. No network or leaderboard upload is involved.

**Provenance qualification.** The acquisition fingerprint covers the
protocol, acquisition scripts, relevant JavaScript dependencies, selected
private inputs and baseline data, plus the Node version. It does **not**
include the actual Node executable hash, Python runtime version, or imported
`tools/acg_penalty_runs.py` orchestration source. Thus it is not a complete
pre-acquisition software seal. As corroboration only, the current SHA-256 of
that imported Python file is
`ba5108ecff022bb6e3079b91e56d89615a082ef067fd90ed811b970b15809742`, equal to
the hash recorded in the earlier release-study manifest. Its filesystem
modification timestamp precedes this pilot's acquisition-log creation; that
timestamp is not cryptographic proof of the acquisition-time bytes. The
currently running worker uses the expected local Node path. The current Node
binary hash matches the earlier release manifest, and current Python 3.12.3
matches its earlier record, but neither observation fills the pilot seal gap.
Resumed rows are checked against the pilot fingerprint and validated by the
runner; those checks cannot retroactively seal omitted dependencies.

**Oracle qualification.** The protocol calls a full replay of the already
known successful own continuation an oracle reference. The pilot acquisition
driver itself has no separate oracle-replay task or oracle output. The
underlying original own continuations are historically verified in the source
study, but one must not describe a newly performed oracle experiment as part
of this 16-job acquisition. If checked after acquisition, label it separately
as a post-acquisition replay of an information-advantaged reference, not a
practical common-budget controller baseline.

After all 16 jobs exist, audit every saved job and its relationship to the
public original baseline before reporting outcomes. A technically invalid
job should not be quietly discarded. The two selected tracks and four
receiving conditions cannot support a population-level statistical claim.

## Complete-schedule outcome audit

All 16 jobs and the aggregate existed before this section was added. I
independently checked every private job identity and manifest, agreement with
its reduced row, the 16-million cap, reference/playback/decision tick sum,
candidate count, per-parent proposal bounds, path timing, chosen-index bounds,
and identical handoff state across the allowance and width assignments. All
four uncensored width-one `T+300 ms` jobs exactly matched their corresponding
historical no-intermediate-deadline runs in terminal outcome, finish time,
chosen index, random-draw count, per-decision and total steps, and input hash.

There were ten finishes, six final-limit failures and no budget-censored
jobs. I independently decoded and hashed all ten saved successful recordings,
replayed each from tick zero to its stated finish, checked its finish-state
checkpoint index and ran the local game verifier. All ten passed. Actual
charged search work ranged from 4,141,849 to 8,175,617 simulator ticks; this
does not include the separately logged verification replay or the unmetered
work described above.

| Track and playback | `T+300`, width 1 / 4 | `T+2000`, width 1 / 4 |
|---|---|---|
| Desert 1, own | finish 25,130 / 25,184 ms | finish 25,130 / 25,184 ms |
| Desert 1, exchanged | both final-limit failures | finish 25,448 / 25,445 ms |
| Winter 5, own | both finish 18,306 ms | both finish 18,306 ms |
| Winter 5, exchanged | both final-limit failures | both final-limit failures |

The starting reference times were 25,139 ms and 18,306 ms, respectively.
Desert 1's exchanged finishes are 309 ms and 306 ms after its starting time:
they exceed the shorter allowance by 9 ms and 6 ms. This does not prove that
the shorter-cap search would have reached the same finish if merely allowed
to continue. For exchanged playback, the selected parent/index lists already
first differ between allowances at frame 22,000 on Desert 1 and 15,000 on
Winter 5 for both widths. The changed horizon and the changed final limit
must be interpreted together. No universal claim about recoverability, the
causal effect of time alone, or width-four superiority is supported.

After acquisition I separately replayed the two historical known-own tapes
from tick zero and ran the game verifier. Both passed at 25,161 ms and 18,306
ms, respectively. These are post-acquisition integrity checks of
information-advantaged references, not pilot policy runs. All measured rows,
replay identities, and source hashes are recorded without recordings in
`results/research/acg-followup/slack/independent-audit.json`; the independent
checker is `tools/acg_slack_independent_review.py` and
`tools/acg_slack_independent_replay.mjs`. These checks do not repair the
pre-acquisition provenance gaps documented above.
