"""Check the three additional Fastest stream rounds from closed public records.

The acquisition code is never imported. The original numerical audit checks
the ancestors and supplies independent Pulse draw offsets. This checker
reconstructs the schedule, guards, fixed handoffs, paths and direct costs.
The exports cannot authenticate the underlying physics or private manifests.
"""

from __future__ import annotations

import hashlib
import json
from bisect import bisect_left, insort
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

if __package__:
    from . import acg_fast_audit as original
else:
    import acg_fast_audit as original

DIRECTORY = original.DIRECTORY
PLAN_PATH = Path(__file__).resolve().parents[1] / "docs/research/acg-followup/fast/streams-plan.md"
PLAN = "b020c4baf4c92e09252695a8aaab354989f511273f51c2099f6fcc9d8b0150e0"
PARENT = "32d911671a49a8376ae71cd186b454044aca5b6d082f2eb1944f5e5e0554ca22"
LABELS = "29ff301ae25757cd1b316cadf8170b198c654e49984a55b3dc1fa8f6396e8f2e"
ROUNDS = (1, 2, 3)
ORDERS = ("OO", "OB", "BO", "BB")
RING, GUARD = 2**32, 100_000
INVERSE = pow(0x6D2B79F5, -1, RING)
RESERVE, MAXIMUM = 12_364_247_928, 20_716_753
# Only these fields can be redrawn or metered afresh. Everything else,
# including the full nested scores and raw state digest, is compared exactly.
POST = set("stream draws path terminal ticks end_frame cpu_us wall_ms finish_ms verified input_sha256".split())
check = original._require
expect = original._expect
integer = original._int


def labels(prior, pairs):
    """Greedy admission by distance to the two neighbouring circular positions."""
    positions = sorted(v * INVERSE % RING for v in prior)
    admitted = []
    minimum = RING
    for k in ROUNDS:
        for i, pair in enumerate(sorted(pairs)):
            start = 883_000_000 + k * 200_000 + 1000 * i
            for stream in range(start, start + 1000):
                position = stream * INVERSE % RING
                j = bisect_left(positions, position)
                before = (position - positions[j - 1]) % RING
                after = (positions[j % len(positions)] - position) % RING
                if min(before, after) >= GUARD:
                    admitted.append(dict(track=pair[0], replicate=pair[1], round=k, stream=stream))
                    minimum = min(minimum, before, after)
                    insort(positions, position)
                    break
            else:
                raise ValueError(f"no permitted label for {pair} in round {k}")
    return admitted, minimum


def budget(row):
    """Playback plus commitments can use at most L actual driving ticks."""
    limit = row["base_ms"] + 300
    start = row["b"] + 8000
    forecast = sum(129 * min(4000, limit - d) for d in range(start, limit, 1000))
    return row["reference_ticks"] + limit + forecast + row["base_ms"] + 3 * limit


@dataclass(frozen=True)
class Reference:
    cells: dict
    schedule: list
    parameters: dict
    draws: dict
    minimum: int
    known: dict
    saved: dict


def _bind(known, item, value, job):
    check(known.setdefault(item, value) == value, job, "inconsistent " + item[0])


def _crossings(known, row, times, job):
    """A fixed executed prefix must reproduce its crossings even across draws."""
    frame = row["handoff"]["frame"]
    earlier = tuple(t for t in times if t <= frame)
    check(len(earlier) == row["handoff"]["checkpoint"], job, "checkpoint at handoff")
    _bind(known, ("handoff crossings", *job[:4]), earlier, job)
    first = tuple(t for t in earlier if t <= row["b"] + 4000)
    _bind(known, ("first block crossings", *job[:3], job[3][0]), first, job)


def _reference(directory):
    check(hashlib.sha256(PLAN_PATH.read_bytes()).hexdigest() == PLAN, "streams", "study plan digest")
    parent = original._read(directory / "play/results.json")
    check(original._digest(parent) == PARENT, "streams", "play ledger digest")
    gen, qual, probes = [
        original._read(directory / stage / "results.json") for stage in ("generation", "qualification", "probes")
    ]
    decisions = original._read(directory / "decisions.json")
    original.play(parent, gen, qual, probes, decisions)
    cells = {tuple(e["job"]): e["row"] for e in parent["jobs"]}
    pairs = {key[:2] for key in cells}
    check(len(cells) == 552 and len(pairs) == 69, "streams", "parent coverage")
    history = gen["parameters"]
    prior = sorted(
        set(history["prior_labels"])
        | {item[field] for item in history["streams"] for field in ("generation", "recovery")}
    )
    check(len(prior) == 2556, "streams", "guard history including excluded pairs")
    streams, minimum = labels(prior, pairs)
    check(len(streams) == 207 and original._digest(streams) == LABELS, "streams", "reconstructed stream digest")
    draws = {
        (r["track"], r["replicate"], r["round"]): original._draw_counts(
            r["stream"], original.REFERENCES[r["track"]][0] + 300
        )
        for r in streams
    }
    schedule = sorted(
        ((*key, k) for k in ROUNDS for key in cells),
        key=lambda j: (-cells[j[:4]]["base_ms"], *j[:2], j[-1], j[2] == "once", ORDERS.index(j[3])),
    )
    reserves = [budget(row) for row in cells.values()]
    check(max(reserves) == MAXIMUM < original.CAP and 3 * sum(reserves) == RESERVE, "streams", "job bounds")
    params = dict(
        plan_sha256=PLAN,
        parent_sha256=PARENT,
        generation_sha256=original._digest(gen),
        decisions_sha256=hashlib.sha256(original._bytes(decisions, decisions=True)).hexdigest(),
        streams=streams,
        prior_labels=prior,
        total_reserve=RESERVE,
        maximum_reserve=MAXIMUM,
        cap=original.CAP,
        max_workers=8,
    )
    known, saved = {}, {}
    for track, (time, _, crossings) in original.REFERENCES.items():
        row = next(e["row"] for e in gen["jobs"] if e["row"]["track"] == track)
        known["encoding", track, row["source_sha256"]] = (time, crossings)
    for e in gen["jobs"] + parent["jobs"]:
        r = e["row"]
        if r["finish_ms"] is None:
            continue
        job = tuple(e["job"])
        times = tuple(e["verification"]["candidate_crossings"])
        _bind(known, ("encoding", job[0], r["input_sha256"]), (r["finish_ms"], times), job)
        if len(job) == 3:
            saved[job] = times
        else:
            _crossings(known, r, times, job)
    return Reference(cells, schedule, params, draws, minimum, known, saved)


def reference(directory=DIRECTORY):
    """Read only the frozen original ancestors and the new plan."""
    try:
        return _reference(Path(directory))
    except (OSError, KeyError, IndexError, AttributeError, TypeError, OverflowError) as exc:
        raise ValueError("invalid or unavailable public Fastest ancestors") from exc


def path(row, job, draws):
    """Validate skipped draws, every pool and the executed endpoint."""
    hand, end, limit = row["handoff"], row["end_frame"], row["limit_ms"]
    start = row["b"] + 8000
    frame, steps, terminal = hand["frame"], row["path"], row["terminal"]
    check(isinstance(steps, list) and integer(end, frame, limit), job, "path or end tick")
    expect(row, job, draws=draws[start // 1000])
    if hand["early"] or hand["finished_during_playback"]:
        expect(row, job, end_frame=frame, path=[], terminal="deadline" if hand["early"] else "finish")
        if hand["finished_during_playback"]:
            expect(row, job, input_sha256=hand["input_sha256"])
    else:
        check(frame == start and terminal in ("finish", "limit", "no_candidate"), job, "bad search exit")
        n = (end - start + 999) // 1000 + int(terminal == "no_candidate")
        check(1 <= n == len(steps), job, "wrong number of decisions")
        if terminal == "limit":
            expect(row, job, end_frame=limit)
        elif terminal == "no_candidate":
            check((end - start) % 1000 == 0 and end < limit, job, "off-grid empty pool")
    if terminal == "finish":
        expect(row, job, finish_ms=end)
    else:
        expect(row, job, finish_ms=None)
    used = row["draws"]
    rollouts = commits = 0
    for i, d in enumerate(steps):
        tick = start + 1000 * i
        original._fields(d, "a steps draws index", job)
        check(tick < limit and integer(d["index"], -1, 128), job, "invalid proposal or tick")
        expect(d, job, a=tick, draws=draws[tick // 1000 + 1])
        check(used < d["draws"] < GUARD, job, "draw span")
        used = d["draws"]
        length = min(1000, end - tick)
        check((d["index"] == -1) == (length == 0), job, "empty pool or winner")
        check(integer(d["steps"], length + 129, length + 129 * min(4000, limit - tick)), job, "proposal work")
        commits += length
        rollouts += d["steps"] - length
    check(frame + commits == end and used < GUARD, job, "executed ticks or draws")
    expect(row, job, ticks=row["reference_ticks"] + end + rollouts)
    return used, rollouts, commits


def verification(entry, job, known, saved):
    """Return direct replay steps and number of strict crossing issues."""
    r, fresh = entry["row"], entry["verification"]
    finish = r["finish_ms"]
    success = finish is not None
    expect(entry, job, acquisition_verifier_calls=int(success), acquisition_verification_replay_ticks=finish or 0)
    expect(r, job, verified=True if success else None)
    if not success:
        check(fresh is None and r["input_sha256"] is None, job, "verification on failure")
        return 0, 0
    check(original._hash(r["input_sha256"]), job, "missing finish digest")
    original._fields(
        fresh,
        "cpu_us wall_ms fresh_process_verified verifier_calls verification_replay_ticks "
        "reference_crossings candidate_crossings strict_violations",
        job,
    )
    original._timing(fresh, job)
    check(fresh["wall_ms"] <= 300_000, job, "fresh verification time limit")
    base, _, crossings = original.REFERENCES[job[0]]
    times = fresh["candidate_crossings"]
    check(
        isinstance(times, list)
        and len(times) == len(crossings)
        and times == sorted(times)
        and all(integer(t, 1, finish) for t in times),
        job,
        "invalid crossings",
    )
    late = [
        dict(checkpoint=i, frame=t, limit=ref + 2000)
        for i, (t, ref) in enumerate(zip(times, crossings, strict=True))
        if t > ref + 2000
    ]
    expect(
        fresh,
        job,
        fresh_process_verified=True,
        verifier_calls=1,
        verification_replay_ticks=base + 2 * finish,
        reference_crossings=list(crossings),
        strict_violations=late,
    )
    keep = r["b"] + 4000 * {"OO": 2, "OB": 1, "BO": 0, "BB": 0}[job[3]]
    check(
        [t for t in times if t <= keep] == [t for t in saved[job[:3]] if t <= keep], job, "changed receiver crossings"
    )
    _crossings(known, r, times, job)
    _bind(known, ("encoding", job[0], r["input_sha256"]), (finish, tuple(times)), job)
    return base + 3 * finish, len(late)


def attempt(entry, job, parent, stream, draws, known, saved):
    original._fields(entry, "job status wall_ms " + original.CHECKS, job)
    expect(entry, job, job=list(job), status="completed")
    check(integer(entry["wall_ms"]), job, "job wall time")
    r = entry["row"]
    original._fields(r, original.PLAY, job)
    original._timing(r, job)
    check(r["wall_ms"] <= 5_400_000, job, "search time limit")
    expect(r, job, stream=stream, **{k: v for k, v in parent.items() if k not in POST})
    used, rollouts, commits = path(r, job, draws)
    replay, late = verification(entry, job, known, saved)
    charge = r["ticks"] + replay
    reserve = budget(parent)
    check(charge <= reserve <= MAXIMUM and r["ticks"] <= original.CAP, job, "reserve")
    win = int(r["finish_ms"] is not None)
    stats = dict(
        jobs=1,
        finishes=win,
        early=int(r["handoff"]["early"]),
        no_candidate=int(r["terminal"] == "no_candidate"),
        limit=int(r["terminal"] == "limit"),
        late_finishes=int(late > 0),
        late_crossings=late,
        ticks=r["ticks"],
        replay=replay,
        charged=charge,
        reserve=reserve,
        references=r["reference_ticks"],
        playback=r["handoff"]["frame"],
        rollouts=rollouts,
        commits=commits,
        verifier_calls=2 * win,
    )
    return used, stats


class Totals:
    def __init__(self):
        self.counts = Counter()
        self.orders = {o: Counter() for o in ORDERS}
        self.laps = set()
        self.max_draws = 0

    def add(self, row, used, stats):
        self.counts.update(stats)
        self.orders[row["order"]].update(stats)
        self.max_draws = max(self.max_draws, used)
        if row["finish_ms"] is not None:
            self.laps.add((row["track"], row["finish_ms"], row["input_sha256"]))

    def report(self, n):
        c = self.counts
        check(
            c["jobs"] == 552 * n and c["early"] == 34 * n and c["reserve"] == RESERVE * n // 3,
            "summary",
            "wrong coverage, early exits or reserve",
        )
        check(c["jobs"] == c["finishes"] + c["early"] + c["no_candidate"] + c["limit"], "summary", "exit counts")
        check(
            c["ticks"] == c["references"] + c["playback"] + c["rollouts"] + c["commits"]
            and c["charged"] == c["ticks"] + c["replay"] <= c["reserve"],
            "summary",
            "work does not balance",
        )
        return dict(
            c, distinct=len(self.laps), max_draws=self.max_draws, by_order={o: dict(v) for o, v in self.orders.items()}
        )


def _audit(doc, ref):
    original._fields(doc, "study manifest_sha256 completed jobs parameters", "streams")
    expect(doc, "streams", study="fast/streams", completed=True, parameters=ref.parameters)
    check(original._hash(doc["manifest_sha256"]), "streams", "manifest digest")
    check(isinstance(doc["jobs"], list) and len(doc["jobs"]) == len(ref.schedule) == 1656, "streams", "missing job")
    stream = {(s["track"], s["replicate"], s["round"]): s["stream"] for s in ref.parameters["streams"]}
    rounds, total = {k: Totals() for k in ROUNDS}, Totals()
    known = ref.known.copy()
    for job, entry in zip(ref.schedule, doc["jobs"], strict=True):
        k = job[-1]
        index = (*job[:2], k)
        used, stats = attempt(entry, job, ref.cells[job[:4]], stream[index], ref.draws[index], known, ref.saved)
        rounds[k].add(entry["row"], used, stats)
        total.add(entry["row"], used, stats)
    return dict(
        rounds={k: v.report(1) for k, v in rounds.items()},
        total=total.report(3),
        guard=dict(
            prior=len(ref.parameters["prior_labels"]),
            added=len(stream),
            required=GUARD,
            minimum=ref.minimum,
            labels_sha256=LABELS,
        ),
        plan_sha256=PLAN,
        manifest_sha256=doc["manifest_sha256"],
    )


def audit(doc, ref):
    """Check a parsed ledger against the frozen reference. Reject malformed records."""
    try:
        return _audit(doc, ref)
    except (KeyError, TypeError, IndexError, AttributeError, OverflowError) as exc:
        raise ValueError("malformed repeated-stream ledger") from exc


def verify(directory=DIRECTORY):
    """Check all three additional rounds, using only public numerical files."""
    root = Path(directory)
    return audit(original._read(root / "streams/results.json"), reference(root))


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True, indent=2))
