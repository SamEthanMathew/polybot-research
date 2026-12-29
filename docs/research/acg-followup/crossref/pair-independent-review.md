# Independent review of the derived-source pair pilot

Reviewed 28 December 2026 against the [pair protocol](pair-protocol.md), [pair report](pair-report.md), [source protocol](source-protocol.md), private records and both reduced ledgers. This internal review found **one eligible pair in two attempts**. I recommend keeping this result in the supplement. It establishes that the procedure produced an eligible pair on Desert 3. No exchange or recovery outcomes were collected in this pilot.

## Reconstructed results

| Derived source | Arm | Decisions | Actual checkpoint crossings (ms) | Outcome (ms) | Metered steps |
|---|---|---:|---|---|---:|
| Desert 3 | Standard | 21 | 5,113 | Finished 20,444 | 9,838,304 |
| Desert 3 | Once | 21 | 5,106 | Finished 20,439 | 9,835,645 |
| Winter 1 | Standard | 18 | 7,344 and 11,679 | Reached limit 17,296 unfinished | 8,183,756 |
| Winter 1 | Once | 18 | 7,344 and 11,492 | Finished 17,016 | 8,051,868 |

The two derived references finished in 20,320 and 16,996 ms. Their checkpoint crossings were 5,113 ms for Desert 3 and 7,363 and 11,497 ms for Winter 1. All successful outputs beat the corresponding source time plus 300 ms and passed the strict source crossing plus 2,000 ms checks. The failed Standard attempt reached both required checkpoints within their allowed times and remained unfinished at the final cap. Its decision record is retained. It has no saved successful recording or game-verifier verdict.

For Desert 3, the first decision selected different controls at frame zero. I measured 0.03733586 m of separation, a 0.02967752° projected heading difference and next-checkpoint index zero on both cars at the 1,000 ms cut. A direct comparison of the decoded tapes found four differing ticks in the prefix, 587 in the next 3,000 ticks and 2,438 in the next 8,000. The latter two windows overlap. Both recordings extend beyond both windows. Standard first differed from the derived source at frame 5,003 and Once at frame 516. The geometric cut and input differences meet the prespecified conditions. For Winter 1 the first disagreement occurred at 1,000 ms. The missing Standard finish is sufficient to exclude it.

## What I checked

1. All nine previous pause checksums passed. I separately matched the source and pair manifest digests to their ledgers and rehashed all 85 and 88 listed files, respectively. The two original no-write audits reproduced the source results, four public/private arm comparisons, strict checks and two assessments. The four arms used 35,909,573 reported steps in total. Each stayed below the 12-million cap. The recorded sums were 538.119 generator CPU seconds and 533.556 job elapsed seconds. These sums exclude some work, including acquisition of each source and the later review. I checked the saved totals and the driver's step and reserve logic. No per-candidate step ledger exists for reconstructing the complete metered totals independently.
2. I decoded both generated references and all three successful arm recordings using the game's recording controls. Against the fastest imported TAS on each layout, I verified the accelerator changes exactly on frames 500 through 519 within the first second. Neither generated three-second prefix equals any imported TAS prefix on its track. The source pilot starts from the **fastest** imported TAS, while the primary study uses the **slowest**. Source generation also used a two-second finish allowance and omitted intermediate timeouts. The two paired searches instead used each derived source's own deadlines.
3. A [separate read-only checker](../../../../tools/acg_crossref_pair_review.mjs) rebuilt each entered segment from the logged winner index. It creates a new car, replays the preceding committed controls from tick zero and independently computes the aligned base segment. It regenerates the 128 edits using the original Pulse and random-number functions, checks equal-input representatives of all five recorded winners and draw counts, and takes only the logged choice. Standard and Relaxed first disagree at the reported segment on each layout, the paired decision summaries agree through that split, and all 78 selections obey the Standard/Once switch rule. Raw decision-prefix digests also agree within each pair. The first version of this review checker used a Node Buffer whose slice aliases memory. I corrected the review implementation to use the same copying Uint8Array semantics as the acquisition before comparing the final results. No acquisition code or recording was changed.
4. I then replayed each reconstructed control sequence from tick zero, including the Winter 1 failure. Each successful reconstruction matched every recorded input byte and the first observed finish. I checked the source and candidate game-verifier verdicts using the instrumented worker. The [stock worker harness](../../../../tools/polysim/acg_verify_gjs.js) under GJS 1.80.2 also accepted both source and all three arm recordings at their stated times. The unmodified worker and instrumented worker share the underlying game physics. The recheck verifies the selected paths given the logged choices. It does not independently rank all competing rollouts, validate all saved terminal candidates or resolve the legacy one-tick checkpoint ambiguity.

## Interpretation and follow-up

The initial two sources were selected on known layouts after earlier generator outcomes. The fixed streams were shared within each pair and differed across layouts. The runner's historical scan checks literal stream labels in selected scripts and manifests. It cannot establish global uniqueness of computed stream values or statistical independence. The recorded file hashes also give no external timestamp or complete account of operating-system reads. These results would not justify treating the two receiving directions as independent observations.

Another eight recovery jobs on the single eligible pair could document behavior under a forced change in the source. They would add little evidence about transfer across tracks. For the main article, prioritize a fixed panel of additional layouts using the same reference selection as the primary study. Keep all attempts and exclusions and report how many distinct tracks and prefixes supply the comparisons. If the planner's reference is changed after handoff, hold the original checkpoint schedule, finish limit, applied inputs through release and proposal stream fixed. Report how often the reference itself supplied the entire prefix and how often only the playback window matched. A verified Once continuation provides privileged information that differs by receiving direction. It also changes the alignment targets, candidate controls and scores together.

## Reproduction

Run from the repository root with the original private files, game cache and runtimes. These commands read existing records and do not start a search. The reduced archive alone cannot reconstruct the controls.

```bash
sha256sum -c docs/research/acg-followup/crossref/SHA256SUMS.pause
python3 tools/acg_crossref_source_audit.py
python3 tools/acg_crossref_pair_audit.py
nice -n 9 "$HOME/.local/node/bin/node" tools/acg_crossref_pair_review.mjs
```

For the separate GJS verification, this command sends the five private recordings directly to the local worker harness by pipe. Only counts and verdicts are printed.

```bash
python3 - <<'PY'
import json
import subprocess
from pathlib import Path

root = Path("runs/research/acg-followup/crossref")
for track in ("desert-3", "winter-1"):
    paths = [root / "source" / f"{track}.json"]
    paths.extend(root / "pairs" / f"{track}-{arm}.json" for arm in ("standard", "once"))
    rows = [json.loads(p.read_text()) for p in paths]
    batch = [{"target": r["finish_ms"], "recording": r["recording"]}
             for r in rows if r["finish_ms"] is not None]
    proc = subprocess.run(
        ["nice", "-n", "9", "gjs", "tools/polysim/acg_verify_gjs.js",
         ".cache/polytrack/0.6.3", track],
        input=json.dumps(batch), capture_output=True, text=True, check=True, timeout=90)
    verdict = json.loads(proc.stdout)
    assert verdict["gjs"] == 18002 and verdict["values"] == [True] * len(batch)
    print(track, len(batch), verdict["values"])
PY
```

The [reduced pair ledger](../../../../results/research/acg-followup/crossref/pairs.json) records the acquisition manifest digest. The independent review checker was written after acquisition and is outside that seal. Its SHA-256 at review time was `c4a56286b15edd1b8dfd09ba2b28059f0fe9fa8b50133bc32cd7cfb421d974c2`.
