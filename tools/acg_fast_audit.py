"""Independent, read-only checks of the prospective fastest-reference study.

The four stage functions accept *full parsed ledgers*. They validate all supplied
ancestors without reading files. Only verify() opens files, all in the public
numerical archive. The checks establish internal agreement of the reduced
records, not the private physics, source bytes or an external chronology.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from bisect import bisect_left, bisect_right, insort
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path

DIRECTORY = Path(__file__).resolve().parents[1] / "results/research/acg-followup/fast"
PLAN = "1f98e4bec46a47f1ffa6dddc573362ae266d696c389d99d8bc72de0e1d7c3df0"
RETRIES = "13a48259bff0a941feb04605c7f0a49055a3b396f8d01681dd2d013cae202f1c"
# Sorted union of the retries ledger's parameters.prior_labels and all row.stream values.
PRIOR = "34149b57391d6dbf98ca3319712c061cda63c7500a7296dbfd5e916e40d11cf7"
# Fastest and slowest archived TAS times and fastest TAS crossings, in ms.
# acg-audit/replay.json SHA-256 645657538114a8753e6d34af70b2fd36f6a55bbfd2b8d885e961cb27a98905b7
REFERENCES = {
    "desert-1": (25009, 25139, (10682, 12989, 17321)),
    "desert-2": (28062, 28141, (6977, 10977, 15529, 21257)),
    "desert-4": (21640, 21687, (7145, 14808, 20029)),
    "desert-5": (28911, 28962, (8241, 11665, 21515, 24952)),
    "summer-1": (22010, 22035, (4100, 9639, 14862)),
    "summer-2": (15152, 15163, (8025, 9523)),
    "summer-3": (20152, 20225, (6796, 9529, 14913)),
    "summer-5": (49577, 49763, (7623, 13232, 17371, 23111, 26332, 34142, 44223, 47999)),
    "summer-6": (36920, 36965, (3287, 8862, 10726, 15713, 17178, 24226, 28600, 33212, 35501)),
    "summer-7": (31029, 31129, (8415, 15946, 22078, 26610)),
    "winter-2": (26669, 26754, (13948, 18919)),
    "winter-3": (34219, 34378, (5795, 9954, 16348, 24142, 25763)),
    "winter-4": (19246, 19294, (5300, 9535, 11928, 16769)),
    "winter-5": (18148, 18306, (8551, 11999)),
}
PAIRS = tuple(product(sorted(REFERENCES), range(8)))
ORIGINAL = {"desert-1", "summer-5", "summer-7", "winter-3", "winter-5"}
ARMS = ("standard", "once")
GUIDES = ("source", *ARMS)
ORDERS = ("OO", "OB", "BO", "BB")
CAP = 27_000_000
RING = 1 << 32
STRIDE = 0x6D2B79F5
CHECKS = "row verification acquisition_verifier_calls acquisition_verification_replay_ticks"
FINISH = "track replicate base_ms terminal finish_ms input_sha256 verified"
TIMING = "cpu_us wall_ms"
PROBE = "track replicate b stream base_ms receiver order handoff choice ticks reference_ticks cap"
PLAY = (
    f"{FINISH} {TIMING} {PROBE} h mode donor guide guide_ms guide_sha256 limit_ms guide_window_covers_final "
    "checkpoint_limits prefix_sha256 lock_sha256 lock_matches_guide prefix_through_handoff_matches_guide "
    "block_donors block_sha256 source_blocks_sha256 windows_sha256 between_tape_changes planned_borrowed_ticks "
    "planned_changed_ticks played_block_ticks actual_borrowed_ticks actual_changed_ticks pure_history_sha256 "
    "draws path end_frame"
)


def _require(ok, key, message):
    if not ok:
        raise ValueError(f"{key} — {message}")


def _bytes(doc, *, decisions=False):
    """The decisions file uses two-space indentation. All job ledgers are compact."""
    if decisions:
        return (json.dumps(doc, sort_keys=True, allow_nan=False, indent=2, ensure_ascii=False) + "\n").encode()
    return (json.dumps(doc, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def _digest(doc):
    return hashlib.sha256(_bytes(doc)).hexdigest()


def _hash(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def _int(value, low=0, high=CAP):
    return type(value) is int and low <= value <= high


def _real(value, low=-math.inf, high=math.inf):
    return type(value) in (float, int) and math.isfinite(value) and low <= value <= high


def _fields(obj, fields, key):
    _require(isinstance(obj, dict) and obj.keys() == set(fields.split()), key, "unexpected or missing fields")


def _expect(obj, key, **items):
    """Check nested JSON values without equating booleans and counts."""
    for name, value in items.items():
        got = obj[name]
        same = got == value and type(got) is type(value)
        if same and isinstance(value, (list, dict)):
            same = _bytes(got) == _bytes(value)
        _require(same, key, f"wrong {name}")


def _timing(obj, key):
    _require(all(_int(obj[k], 0, 2**53 - 1) for k in TIMING.split()), key, "invalid resource times")


def _streams(labels):
    """Find the first sufficiently distant label by its two cyclic neighbours."""
    _require(
        isinstance(labels, list)
        and len(labels) == 2332
        and labels == sorted(set(labels))
        and all(_int(s, 0, RING - 1) for s in labels),
        "generation",
        "invalid stream history",
    )
    _require(_digest(labels) == PRIOR, "generation", "prior starts differ from the completed retries")
    inv = pow(STRIDE, -1, RING)
    used = sorted((label * inv) % RING for label in labels)
    jobs = [dict(track=t, replicate=r) for t, r in PAIRS]
    for phase, base in (("generation", 882_000_000), ("recovery", 883_000_000)):
        for i, job in enumerate(jobs):
            first = base + 1000 * i
            for label in range(first, first + 1000):
                pos = label * inv % RING
                j = bisect_left(used, pos)
                if min((pos - used[j - 1]) % RING, (used[j % len(used)] - pos) % RING) >= 100_000:
                    job[phase] = label
                    insort(used, pos)
                    break
            else:
                raise ValueError(f"{phase} stream range exhausted for {PAIRS[i]}")
    return jobs


@lru_cache(maxsize=256)
def _draw_counts(stream, limit):
    """Recreate the draw indices used by Pulse, including every skipped pool."""
    count = 0

    def draw():
        nonlocal count
        count += 1
        n = (stream + STRIDE * count) % RING
        n = ((n ^ (n >> 15)) * (n | 1)) % RING
        n ^= (n + (n ^ (n >> 7)) * (n | 61)) % RING
        return (n ^ (n >> 14)) / RING

    totals = [0]
    for _ in range(0, limit, 1000):
        for _ in range(128):
            n, target = 1, draw()
            mass = prob = math.exp(-0.5)
            while prob < target:
                mass *= 0.5 / n
                n += 1
                prob += mass
            for _ in range(n):
                phase = 0.5 < draw() <= 0.7
                count += 4 + int(phase)  # length, offset, period, adjustment, optional sign
        totals.append(count)
    _require(count < 100_000, stream, "draws exceed the separation guard")
    return tuple(totals)


def _search_bound(start, limit):
    return sum(129 * min(4000, limit - d) + min(1000, limit - d) for d in range(start, limit, 1000))


def _initial_budget(track, phase):
    t = REFERENCES[track][0]
    limit = t + 300
    if phase == "generation":
        return t + _search_bound(0, limit) + t + 3 * limit
    return 2 * limit + 4 * (t + 4 * (t + 2000))


def _generation_path(row, key, stream):
    track, replicate, arm = key
    _fields(
        row,
        f"{FINISH} {TIMING} arm stream cap source_sha256 prefix_sha256 path_sha256 ticks draws decisions first_split",
        key,
    )
    _timing(row, key)
    base = REFERENCES[track][0]
    _expect(row, key, track=track, replicate=replicate, arm=arm, base_ms=base, cap=CAP, stream=stream)
    limit = base + 300
    draws = _draw_counts(stream, limit)
    path, terminal = row["decisions"], row["terminal"]
    _require(terminal in ("finish", "limit", "no_candidate"), key, "generation terminal")
    _require(isinstance(path, list) and 0 < len(path) < len(draws), key, "generation path length")
    last = 1000 * (len(path) - 1)
    end = last if terminal == "no_candidate" else row["finish_ms"] or limit
    _require(end == last if terminal == "no_candidate" else last < end <= last + 1000, key, "generation end")
    split = None
    for j, step in enumerate(path):
        _fields(step, "s draws gated winners choices selected", key)
        start = 1000 * j
        winners, choices = step["winners"], step["choices"]
        _require(
            isinstance(winners, list) and isinstance(choices, list) and len(winners) == len(choices) == 5,
            key,
            "winner columns",
        )
        _require(_int(step["gated"], 0, 129), key, "gate count")
        representatives = {}
        for winner, choice in zip(winners, choices, strict=True):
            if start == end:
                _require(_int(winner, -1, -1) and _int(choice, -1, -1) and not step["gated"], key, "empty pool")
            else:
                _require(_int(winner, 0, 128) and _int(choice, 0, winner), key, "winner or representative")
            _require(representatives.setdefault(winner, choice) == choice, key, "inconsistent representative")
            _require(representatives.setdefault(choice, choice) == choice, key, "nonminimal representative")
        if step["gated"] == 0:
            _require(winners[0] == winners[1] == winners[3] == winners[4], key, "relaxation without gate")
        use_relaxed = arm == "once" and split is None
        _expect(step, key, s=start, draws=draws[j + 1], selected=winners[int(use_relaxed)])
        if split is None and choices[0] != choices[1]:
            split = start
    _expect(row, key, first_split=split, draws=draws[len(path)])
    _require(all(_hash(row[f"{f}_sha256"]) for f in ("source", "path", "prefix")), key, "pool or source digest")
    _require((row["prefix_sha256"] == row["path_sha256"]) == (split in (None, last)), key, "split digest")
    maximum = base + end + sum(129 * min(4000, limit - s) for s in range(0, last + 1, 1000))
    _require(_int(row["ticks"], base + end + 129 * len(path), maximum), key, "generation work")


def _check_split(pair, arms):
    a, b = (arms[arm]["row"] for arm in ARMS)
    split = a["first_split"]
    _expect(b, pair, prefix_sha256=a["prefix_sha256"], first_split=split, source_sha256=a["source_sha256"])
    if split is None:
        _expect(b, pair, **{k: v for k, v in a.items() if k not in ("wall_ms", "cpu_us", "arm")})
    else:
        n = split // 1000 + 1
        for i in range(n):
            da, db = a["decisions"][i], b["decisions"][i]
            _require(da == dict(db, selected=da["selected"]), pair, "pools differ through split")


def _exclusions(arms, cut):
    reasons = []
    for name in ARMS:
        entry = arms[name]
        finish = entry["row"]["finish_ms"]
        if finish is None:
            reasons.append(name + "_no_finish")
            continue
        if entry["verification"]["strict_violations"]:
            reasons.append(name + "_late_crossing")
        if cut is not None and finish <= cut + 8000:
            reasons.append(name + "_insufficient_tape")
    if cut is None:
        reasons.append("no_disagreement")
    return reasons


class _Audit:
    def __init__(self):
        self.links = {}
        self.known = {}
        self.generated = {}
        self.eligible = {}
        self.observed = {}
        self.work = Counter()
        self.stats = Counter()
        self.totals = Counter()
        self.results = {}

    def _remember(self, item, value, key):
        _require(self.known.setdefault(item, value) == value, key, "inconsistent repeated " + item[0])

    def _ledger(self, phase, doc, schedule, fields, reserve, **extra):
        _fields(doc, "study manifest_sha256 parameters completed jobs", phase)
        params = dict(plan_sha256=PLAN, max_workers=8, cap=CAP, total_reserve=reserve, **self.links, **extra)
        _expect(doc, phase, study="fast/" + phase, completed=True, parameters=params)
        _require(_hash(doc["manifest_sha256"]), phase, "manifest digest")
        _require(isinstance(doc["jobs"], list) and len(doc["jobs"]) == len(schedule), phase, "wrong job count")
        self.links[phase + "_sha256"] = _digest(doc)
        self.work[phase + "_reserve"] = reserve
        for job, entry in zip(schedule, doc["jobs"], strict=True):
            _fields(entry, "job status wall_ms " + fields, job)
            _expect(entry, job, job=list(job), status="completed")
            _require(_int(entry["wall_ms"]), job, "dispatch time")
            yield job, entry

    def _verified(self, key, entry, limit, stage):
        """Check both verifiers, bind identical tapes and recompute strict deadlines."""
        row, fresh = entry["row"], entry["verification"]
        track = key[0]
        base, _, reference = REFERENCES[track]
        finish = row["finish_ms"]
        success = finish is not None
        _require((row["terminal"] == "finish") == success, key, "finish label")
        _expect(row, key, verified=True if success else None)
        _expect(entry, key, acquisition_verifier_calls=int(success), acquisition_verification_replay_ticks=finish or 0)
        if not success:
            _require(row["input_sha256"] is None and fresh is None, key, "saved failure")
            return 0
        _require(_int(finish, 1, limit) and _hash(row["input_sha256"]), key, "finish time or digest")
        _fields(
            fresh,
            f"{TIMING} fresh_process_verified verifier_calls verification_replay_ticks "
            "candidate_crossings reference_crossings strict_violations",
            key,
        )
        _timing(fresh, key)
        times = fresh["candidate_crossings"]
        _require(
            isinstance(times, list)
            and len(times) == len(reference)
            and times == sorted(times)
            and all(_int(t, 1, finish) for t in times),
            key,
            "checkpoint times",
        )
        late = [
            dict(checkpoint=i, frame=t, limit=reference[i] + 2000)
            for i, t in enumerate(times)
            if t > reference[i] + 2000
        ]
        _expect(
            fresh,
            key,
            fresh_process_verified=True,
            verifier_calls=1,
            verification_replay_ticks=base + 2 * finish,
            reference_crossings=list(reference),
            strict_violations=late,
        )
        self._remember(("verified lap", track, row["input_sha256"]), (finish, times), key)
        self.stats[stage + "_finishes"] += 1
        self.stats[stage + "_late_finishes"] += int(bool(late))
        self.work["verifier_calls"] += 2
        self.work[stage + "_verification"] += base + 3 * finish
        return base + 3 * finish

    def generation(self, doc):
        prior = doc["parameters"]["prior_labels"]
        streams = _streams(prior)
        self.streams = dict(zip(PAIRS, streams, strict=True))
        jobs = [(*p, a) for p in PAIRS for a in ARMS]
        reserve = sum(_initial_budget(j[0], "generation") for j in jobs)
        refs = {t: list(info[:2]) for t, info in REFERENCES.items()}
        for key, entry in self._ledger(
            "generation",
            doc,
            jobs,
            CHECKS,
            reserve,
            references=refs,
            streams=streams,
            prior_labels=prior,
            retries_sha256=RETRIES,
        ):
            pair, arm = key[:2], key[2]
            row = entry["row"]
            _generation_path(row, key, self.streams[pair]["generation"])
            t, _, crossings = REFERENCES[pair[0]]
            src = row["source_sha256"]
            self._remember(("source", pair[0]), src, key)
            self._remember(("verified lap", pair[0], src), (t, list(crossings)), key)
            checks = self._verified(key, entry, t + 300, "generation")
            _require(row["ticks"] + checks <= _initial_budget(pair[0], "generation") <= CAP, key, "generation cap")
            self.work["generation"] += row["ticks"]
            self.generated.setdefault(pair, {})[arm] = entry
        for pair, arms in self.generated.items():
            _check_split(pair, arms)
            status = sum((1 << i) for i, a in enumerate(ARMS) if arms[a]["row"]["verified"] is True)
            self.stats[("neither", "standard_only", "once_only", "both_generated")[status]] += 1
        self.stats["attempted_pairs"] = len(self.generated)

    def _geometry(self, pair, g, b, arms):
        _fields(g, "distance_m heading_deg cut windows source_prefix_sha256 prefix_differing_ticks", pair)
        _require(_real(g["distance_m"], 0) and _real(g["heading_deg"], 0, 180), pair, "cut geometry")
        _require(_int(g["prefix_differing_ticks"], 1, 1000), pair, "prefix differences")
        cut, windows = g["cut"], g["windows"]
        _fields(cut, "standard once", pair)
        _fields(windows, "3000 8000", pair)
        source = g["source_prefix_sha256"]
        _require(_hash(source), pair, "source prefix digest")
        self._remember(("source prefix", pair[0], b), source, pair)
        _require(cut["standard"]["prefix_sha256"] != cut["once"]["prefix_sha256"], pair, "identical prefixes")
        a, b_state = (cut[arm] for arm in ARMS)
        if a["position_sha256"] == b_state["position_sha256"]:
            _require(g["distance_m"] == 0, pair, "identical positions with nonzero distance")
        if a["state_sha256"] == b_state["state_sha256"]:
            _require(
                g["heading_deg"] == 0 and a["position_sha256"] == b_state["position_sha256"],
                pair,
                "identical states with different poses",
            )
        for arm, entry in arms.items():
            c = cut[arm]
            _fields(c, "prefix_sha256 matches_source position_sha256 state_sha256 checkpoint", pair)
            _require(all(_hash(c[f + "_sha256"]) for f in ("prefix", "position", "state")), pair, "cut digests")
            at_cut = bisect_right(entry["verification"]["candidate_crossings"], b)
            _expect(c, pair, checkpoint=at_cut, matches_source=c["prefix_sha256"] == source)
            state = c["position_sha256"], c["state_sha256"], at_cut
            self._remember(("cut state", pair[0], b, c["prefix_sha256"]), state, pair)
            self._remember(("lap prefix", pair[0], b, entry["row"]["input_sha256"]), c["prefix_sha256"], pair)
            self._remember(("lap prefix", pair[0], b, entry["row"]["source_sha256"]), source, pair)
        for h in (3000, 8000):
            w = windows[str(h)]
            _fields(w, "standard once source differing_ticks", pair)
            n = w["differing_ticks"]
            _require(_int(n, 0, h) and (w["standard"] == w["once"]) == (n == 0), pair, "window differences")
            for name in GUIDES:
                _require(_hash(w[name]), pair, "window digest")
                source_lap = arms["standard"]["row"]["source_sha256"]
                lap = source_lap if name == "source" else arms[name]["row"]["input_sha256"]
                self._remember(("lap window", pair[0], b, h, lap), w[name], pair)
                if h == 8000:
                    self._remember(("window prefix", w[name]), windows["3000"][name], pair)
        delta = windows["8000"]["differing_ticks"] - windows["3000"]["differing_ticks"]
        _require(0 <= delta <= 5000, pair, "inconsistent nested windows")

    def _full(self, pair, q, arms):
        b, base = q["b"], q["base_ms"]
        self._geometry(pair, q["geometry"], b, arms)
        effort, checks = 2 * b, 0
        for (receiver, donor), entry in zip(product(ARMS, repeat=2), q["full"], strict=True):
            key = *pair, receiver, donor
            _fields(entry, CHECKS, key)
            row = entry["row"]
            _fields(row, FINISH + " receiver donor b end_frame first_difference_ms lock_sha256", key)
            _expect(row, key, track=pair[0], replicate=pair[1], receiver=receiver, donor=donor, b=b, base_ms=base)
            _require(row["terminal"] in ("limit", "finish") and _hash(row["lock_sha256"]), key, "whole playback")
            checks += self._verified(key, entry, base + 2000, "whole")
            _expect(row, key, end_frame=row["finish_ms"] or base + 2000)
            effort += row["end_frame"]
            original = arms[receiver]["row"]
            self._remember(("whole suffix", pair[0], b, arms[donor]["row"]["input_sha256"]), row["lock_sha256"], key)
            windows = q["geometry"]["windows"]
            self._remember(("suffix window", row["lock_sha256"]), windows["8000"][donor], key)
            first = row["first_difference_ms"]
            if first is None:
                _expect(row, key, finish_ms=original["finish_ms"], input_sha256=original["input_sha256"])
            else:
                end = min(original["finish_ms"], row["end_frame"])
                _require(receiver != donor and _int(first, 0, end - b - 1), key, "first changed tick")
                _require(original["input_sha256"] != row["input_sha256"], key, "changed tape digest")
            if receiver != donor:
                for h in (3000, 8000):
                    n = windows[str(h)]["differing_ticks"]
                    _require((first is not None and first < h) == (n > 0), key, "first difference vs window")
                    _require(not n or n <= h - first, key, "too many changed ticks")
                if first is not None and first < 8000:
                    self._remember(("window onset", *pair), first, key)
            if row["finish_ms"]:
                cross = entry["verification"]["candidate_crossings"]
                previous = arms[receiver]["verification"]["candidate_crossings"]
                through = b + (first or 0)
                _require(
                    [t for t in cross if t <= through] == [t for t in previous if t <= through],
                    key,
                    "crossings before whole exchange",
                )
            self.stats["whole_own" if receiver == donor else "whole_exchange"] += int(row["finish_ms"] is not None)
        _expect(q, pair, cut_ticks=2 * b, ticks=effort)
        _require(effort + checks <= _initial_budget(pair[0], "qualification") <= CAP, pair, "whole replay cap")
        self.work["qualification"] += effort

    def qualification(self, doc):
        reserve = sum(_initial_budget(t, "qualification") for t, _ in PAIRS)
        for pair, entry in self._ledger("qualification", doc, PAIRS, "qualification", reserve):
            arms, q = self.generated[pair], entry["qualification"]
            _fields(
                q,
                f"{TIMING} track replicate base_ms stream b eligible exclusion_reasons geometry full cut_ticks ticks",
                pair,
            )
            _timing(q, pair)
            std = arms["standard"]["row"]
            split = std["first_split"]
            b = None if split is None else split + 1000
            reasons = _exclusions(arms, b)
            _expect(
                q,
                pair,
                track=pair[0],
                replicate=pair[1],
                b=b,
                stream=std["stream"],
                base_ms=std["base_ms"],
                eligible=not reasons,
                exclusion_reasons=reasons,
            )
            if reasons:
                _expect(q, pair, geometry=None, full=[], ticks=0, cut_ticks=0)
                self.stats.update(reasons)
                continue
            self._full(pair, q, arms)
            self.eligible[pair] = q
        self.stats["eligible_pairs"] = len(self.eligible)

    def _traces(self, pair):
        return REFERENCES[pair[0]][0] + sum(e["row"]["finish_ms"] for e in self.generated[pair].values())

    def _budget(self, pair, search):
        base, stop = REFERENCES[pair[0]][0], self.eligible[pair]["b"] + 8000
        reserve = self._traces(pair) + stop
        if search:
            reserve += _search_bound(stop, base + 300) + base + 3 * (base + 300)
        _require(reserve <= CAP, pair, "job exceeds cap")
        return reserve

    def _handoff(self, key, row):
        pair, receiver, order = key[:2], key[2], key[3]
        q = self.eligible[pair]
        base, _, crossings = REFERENCES[pair[0]]
        b = q["b"]
        _expect(
            row,
            key,
            track=pair[0],
            replicate=pair[1],
            receiver=receiver,
            order=order,
            b=b,
            cap=CAP,
            base_ms=base,
            stream=self.streams[pair]["recovery"],
            reference_ticks=self._traces(pair),
        )
        hand = row["handoff"]
        _fields(
            hand,
            "frame checkpoint early finished_during_playback input_sha256 state_sha256 position_sha256 heading_deg",
            key,
        )
        frame, cp = hand["frame"], hand["checkpoint"]
        start_cp = q["geometry"]["cut"][receiver]["checkpoint"]
        _require(_int(frame, b, b + 8000) and _int(cp, start_cp, len(crossings)), key, "playback progress")
        _require(_real(hand["heading_deg"], -180, 180), key, "handoff heading")
        _require(all(_hash(hand[k + "_sha256"]) for k in ("input", "position", "state")), key, "handoff digests")
        finished = hand["finished_during_playback"]
        _require(type(finished) is bool and (not finished or cp == len(crossings)), key, "playback finish")
        early = cp < len(crossings) and frame > crossings[cp] + 2000
        _expect(hand, key, early=early)
        if early:
            _expect(hand, key, frame=crossings[cp] + 2001)
        elif not finished:
            _expect(hand, key, frame=b + 8000)
        # The unchanged first part of a winning lap is strictly timely.
        own = self.generated[pair][receiver]["verification"]["candidate_crossings"]
        if order[0] == "O":
            _require(cp >= bisect_right(own, min(frame, b + 4000)), key, "lost checkpoint before first switch")
        if order == "OO" or (order == "OB" and frame <= b + 4000):
            _require(not (early or finished) and cp == bisect_right(own, frame), key, "unchanged playback diverged")
        if early or finished:
            _expect(row, key, choice=None)
        else:
            _check_scores(key, row["choice"], hand, self.generated[pair])
        # All assignments in a pair share the three traces. Keep exact equality
        # here, including raw state bytes and the separately acquired OB probe.
        history = hand["input_sha256"]
        self._remember(("pair playback", *pair, history), (hand, row["choice"]), key)
        # Across replicates, compare every exposed field and every score with
        # the same reference bytes. Report raw buffer variation separately.
        visible = {k: v for k, v in hand.items() if k != "state_sha256"}
        self._remember(("playback fields", pair[0], history), visible, key)
        if row["choice"] is not None:
            arms = self.generated[pair]
            for g in GUIDES:
                digest = arms[g]["row"]["input_sha256"] if g in ARMS else arms[receiver]["row"]["source_sha256"]
                self._remember(("guide score", pair[0], history, digest), row["choice"]["scores"][g], key)
        return frame

    def probes(self, doc):
        _require(self.eligible, "probes", "no eligible pairs")
        jobs = [(*p, a) for p in self.eligible for a in ARMS]
        reserve = 2 * sum(self._budget(p, False) for p in self.eligible)
        for key, entry in self._ledger("probes", doc, jobs, "row", reserve):
            row = entry["row"]
            _fields(row, PROBE, key)
            frame = self._handoff((*key, "OB"), row)
            _expect(row, key, ticks=row["reference_ticks"] + frame)
            self.work["probes"] += row["ticks"]
            self.work["probes_playback"] += frame
            self.observed[key] = row

    def decisions(self, doc):
        _fields(
            doc, "plan_sha256 generation_sha256 qualification_sha256 probes_sha256 program_sha256 choices", "decisions"
        )
        _expect(doc, "decisions", plan_sha256=PLAN, **self.links)
        _require(_hash(doc["program_sha256"]), "decisions", "program digest")
        choices = {}
        for pair in self.eligible:
            saved = [self.generated[pair][arm]["row"]["finish_ms"] for arm in ARMS]
            ranks = [_rank(self.observed[*pair, arm]) for arm in ARMS]
            choices[pair] = _decision(pair, saved, ranks)
        _expect(doc, "decisions", choices=list(choices.values()))
        self.choices = choices
        self.links["decisions_sha256"] = hashlib.sha256(_bytes(doc, decisions=True)).hexdigest()
        self.stats["probe_ties"] = sum(d["tie"] for d in choices.values())

    def _window(self, key, row):
        """Reconstruct absolute donors and enforce both directions of digest agreement."""
        pair, receiver, order = key[:2], key[2], key[3]
        geometry = self.eligible[pair]["geometry"]
        cut = geometry["cut"][receiver]
        windows = geometry["windows"]["8000"]
        other = ARMS[1 - ARMS.index(receiver)]
        donors = [receiver if letter == "O" else other for letter in order]
        halves = row["source_blocks_sha256"]
        _fields(halves, "source standard once", key)
        for name in GUIDES:
            blocks = halves[name]
            _require(isinstance(blocks, list) and len(blocks) == 2 and all(map(_hash, blocks)), key, "block digest")
            self._remember(("split window", windows[name]), blocks, key)
            self._remember(("joined blocks", *blocks), windows[name], key)
        selected = [halves[name][j] for j, name in enumerate(donors)]
        lock = row["lock_sha256"]
        _require(_hash(lock), key, "planned window digest")
        self._remember(("split window", lock), selected, key)
        self._remember(("joined blocks", *selected), lock, key)
        same = lock == windows["source"]
        through = same and cut["matches_source"] if row["path"] else None
        _expect(
            row,
            key,
            donor=receiver if order == "OO" else other,
            block_donors=donors,
            block_sha256=selected,
            prefix_sha256=cut["prefix_sha256"],
            windows_sha256={name: windows[name] for name in GUIDES},
            lock_matches_guide=same,
            prefix_through_handoff_matches_guide=through,
        )
        changes = row["between_tape_changes"]
        _require(
            isinstance(changes, list) and len(changes) == 2 and all(_int(n, 0, 4000) for n in changes),
            key,
            "between-tape counts",
        )
        _require(sum(changes) == windows["differing_ticks"], key, "changed window total")
        self._remember(("differences", *pair), changes, key)
        for i, n in enumerate(changes):
            _require((n == 0) == (halves["standard"][i] == halves["once"][i]), key, "equal block counts")
        hand = row["handoff"]
        elapsed = hand["frame"] - row["b"]
        played = [min(elapsed, 4000), max(0, elapsed - 4000)]
        borrowed = [j for j in (0, 1) if order[j] == "B"]
        _expect(
            row,
            key,
            played_block_ticks=played,
            actual_borrowed_ticks=sum(played[j] for j in borrowed),
            planned_borrowed_ticks=4000 * len(borrowed),
            planned_changed_ticks=sum(changes[j] for j in borrowed),
        )
        pure = row["pure_history_sha256"]
        _fields(pure, "standard once", key)
        prefix = row["prefix_sha256"]
        for name in ARMS:
            _require(_hash(pure[name]), key, "pure history digest")
            self._remember(("pure history", prefix, windows[name], elapsed), pure[name], key)
        if elapsed == 8000:
            self._remember(("pure history", prefix, lock, elapsed), hand["input_sha256"], key)
            self._remember(("split history", hand["input_sha256"], row["b"]), (prefix, lock), key)
        # Stops before the switch must be identical whichever ending was planned.
        self._remember(("first block exit", *pair, receiver, selected[0]), hand if elapsed <= 4000 else None, key)
        first = self.known.get(("window onset", *pair))
        first3 = geometry["windows"]["3000"]["differing_ticks"]
        lo, hi = _difference_bounds(first3, changes, first, elapsed)
        actual = row["actual_changed_ticks"]
        _require(_int(actual, 0, row["actual_borrowed_ticks"]), key, "actual changes")
        own_match = hand["input_sha256"] == pure[receiver]
        other_match = hand["input_sha256"] == pure[other]
        _require(own_match == (actual == 0), key, "unchanged history digest")
        # The same unknown count n of *all* differences played must explain
        # both pure histories and the subset assigned to borrowed blocks.
        for n in range(lo, hi + 1):
            by_block = min(n, changes[0]), max(0, n - changes[0])
            if (n == 0) != (pure[receiver] == pure[other]) or (n == actual) != other_match:
                continue
            if sum(by_block[j] for j in borrowed) == actual:
                break
        else:
            raise ValueError(f"{key} — inconsistent truncated exposure")
        if elapsed == 8000:
            _require(
                other_match == (lock == windows[other]) and own_match == (lock == windows[receiver]),
                key,
                "full exposure and planned window disagree",
            )
        if own_match:
            times = self.generated[pair][receiver]["verification"]["candidate_crossings"]
            _expect(
                hand, key, early=False, finished_during_playback=False, checkpoint=bisect_right(times, hand["frame"])
            )
        if other_match and not hand["early"]:
            full = self.eligible[pair]["full"][1 if receiver == "standard" else 2]["row"]
            done = full["finish_ms"] is not None and full["finish_ms"] <= row["b"] + 8000
            _expect(hand, key, finished_during_playback=done)
            if done:
                _expect(hand, key, frame=full["finish_ms"], input_sha256=full["input_sha256"])

    def _attempt(self, key, entry):
        pair, receiver, order = key[:2], key[2], key[3]
        row = entry["row"]
        _fields(row, PLAY, key)
        _timing(row, key)
        frame = self._handoff(key, row)
        base, _, crossings = REFERENCES[key[0]]
        mode = {"OO": "own", "BB": "exchange"}.get(order, "mixed")
        source = self.generated[pair][receiver]["row"]["source_sha256"]
        _expect(
            row,
            key,
            h=8000,
            mode=mode,
            guide="source",
            guide_ms=base,
            guide_sha256=source,
            limit_ms=base + 300,
            guide_window_covers_final=True,
            checkpoint_limits=[t + 2000 for t in crossings],
        )
        if order == "OB":
            probe = self.observed[key[:3]]
            _expect(row, key, **{k: v for k, v in probe.items() if k != "ticks"})
        self._window(key, row)
        charge = self._verified(key, entry, base + 300, "play")
        if row["finish_ms"] is not None:
            times = entry["verification"]["candidate_crossings"]
            saved = self.generated[pair][receiver]["verification"]["candidate_crossings"]
            through = row["b"] + (4000 if order[0] == "O" else 0)
            _require(
                [t for t in times if t <= through] == [t for t in saved if t <= through],
                key,
                "changed crossings before borrowed controls",
            )
            _expect(row["handoff"], key, checkpoint=bisect_right(times, frame))
        _search_path(row, key)
        _require(row["ticks"] + charge <= self._budget(pair, True), key, "play reserve")
        outcome = tuple(
            row[name]
            for name in ("handoff", "choice", "path", "terminal", "end_frame", "input_sha256", "ticks", "finish_ms")
        )
        self._remember(("outcome", *pair, row["prefix_sha256"], row["lock_sha256"]), outcome, key)
        self.work["play"] += row["ticks"]
        self.work["play_references"] += row["reference_ticks"]
        self.work["play_playback"] += frame
        self.work["play_commits"] += row["end_frame"] - frame
        self.work["play_rollouts"] += row["ticks"] - row["reference_ticks"] - row["end_frame"]

    def play(self, doc):
        jobs = [(*p, a, order) for p in self.eligible for a in ARMS for order in ORDERS]
        reserve = 8 * sum(self._budget(p, True) for p in self.eligible)
        cells = {p: {} for p in self.eligible}
        for key, entry in self._ledger("play", doc, jobs, CHECKS, reserve):
            self._attempt(key, entry)
            cells[key[:2]][key[2:]] = entry["row"]
        self.playback = _playback_summary(cells)
        self.stats.update(self.playback["counts"])
        self.stats["exact_probe_replays"] = len(self.observed)
        for pair, rows in cells.items():
            wins = {k: int(row["finish_ms"] is not None) for k, row in rows.items()}
            result = _pair_counts(wins, self.choices[pair])
            self.results[pair] = result
            self.totals.update(result)
            for j, name in enumerate(("first", "last")):
                self.stats[name + "_identical"] += int(self.known["differences", *pair][j] == 0)
            for policy in ("own", "fast", "probe"):
                for i, receiver in enumerate(ARMS):
                    order = "OO" if policy == "own" or self.choices[pair][policy] == "AB"[i] else "OB"
                    row = rows[receiver, order]
                    finish = row["finish_ms"]
                    saved = self.generated[pair][receiver]["row"]["finish_ms"]
                    if finish is None:
                        status = "failed"
                    else:
                        status = "faster" if finish < saved else "tied" if finish == saved else "slower"
                        self.stats[policy + "_gain_ms"] += max(0, saved - finish)
                    self.stats[policy + "_" + status] += 1
                    delta = wins[receiver, order] - wins[receiver, "OO"]
                    self.stats[policy + "_gain_vs_own"] += int(delta > 0)
                    self.stats[policy + "_loss_vs_own"] += int(delta < 0)
                    self.work[policy + "_charged"] += row["ticks"] + (row["base_ms"] + 3 * finish if finish else 0)
        self.work["probe_charged"] += self.work["probes"]
        for policy in ("own", "fast", "probe"):
            for field in ("gain_ms", "failed", "tied", "slower", "faster"):
                self.stats.setdefault(policy + "_" + field, 0)
            _require(
                self.totals[policy] + self.stats[policy + "_failed"] == self.totals["n"],
                policy,
                "policy finish partition",
            )


def _playback_summary(cells):
    """Group the checked play rows only. A separate probe is not a second play trial."""
    histories = {}
    for pair, rows in cells.items():
        for assignment, row in rows.items():
            hand = row["handoff"]
            group = histories.setdefault((pair[0], hand["input_sha256"]), [])
            group.append(dict(job=[*pair, *assignment], state_sha256=hand["state_sha256"]))
    repeated = []
    counts = Counter(
        play_histories=len(histories),
        repeated_play_histories=0,
        repeated_play_rows=0,
        within_pair_play_comparisons=0,
        cross_replicate_play_comparisons=0,
        raw_state_differing_histories=0,
        raw_state_differing_group_rows=0,
        raw_state_differing_comparisons=0,
    )
    for (track, history), group in histories.items():
        if len(group) == 1:
            continue
        counts["repeated_play_histories"] += 1
        counts["repeated_play_rows"] += len(group)
        distinct = len({r["state_sha256"] for r in group})
        if distinct > 1:
            counts["raw_state_differing_histories"] += 1
            counts["raw_state_differing_group_rows"] += len(group)
        for left, right in combinations(group, 2):
            if left["job"][1] == right["job"][1]:
                counts["within_pair_play_comparisons"] += 1
            else:
                counts["cross_replicate_play_comparisons"] += 1
                counts["raw_state_differing_comparisons"] += int(left["state_sha256"] != right["state_sha256"])
        repeated.append(dict(track=track, input_sha256=history, distinct_raw_state_hashes=distinct, observations=group))
    return dict(counts=dict(counts), repeated=repeated)


def _difference_bounds(first3, changes, first, elapsed):
    """Tight bounds for the count through a possibly truncated playback."""
    anchors = [(0, 0), (3000, first3), (4000, changes[0]), (8000, sum(changes))]
    if first is not None and first < 8000:
        anchors.extend(((first, 0), (first + 1, 1)))
    anchors.sort()
    for (a, x), (b, y) in zip(anchors, anchors[1:], strict=False):
        _require(0 <= y - x <= b - a, "exposure", "inconsistent cumulative differences")
    low = max(n - max(t - elapsed, 0) for t, n in anchors)
    high = min(n + max(elapsed - t, 0) for t, n in anchors)
    return low, high


def _search_path(row, key):
    start, limit = row["b"] + 8000, row["limit_ms"]
    hand, path = row["handoff"], row["path"]
    term, end = row["terminal"], row["end_frame"]
    counts = _draw_counts(row["stream"], limit)
    _expect(row, key, draws=counts[start // 1000])
    _require(isinstance(path, list) and _int(end, hand["frame"], limit), key, "path or ending")
    if hand["early"] or hand["finished_during_playback"]:
        _expect(row, key, path=[], end_frame=hand["frame"], terminal="deadline" if hand["early"] else "finish")
        if not hand["early"]:
            _expect(row, key, input_sha256=hand["input_sha256"])
    else:
        _require(path and term in ("finish", "no_candidate", "limit"), key, "missing or invalid continuation")
        last = start + 1000 * (len(path) - 1)
        _require(end == last if term == "no_candidate" else last < end <= last + 1000, key, "last commitment")
    if term == "finish":
        _expect(row, key, finish_ms=end)
    if term == "limit":
        _expect(row, key, end_frame=limit)
    ticks = row["reference_ticks"] + hand["frame"]
    for i, step in enumerate(path):
        _fields(step, "a draws index steps", key)
        d = start + 1000 * i
        _require(d < limit and _int(step["index"], -1, 128), key, "pool outside schedule")
        _expect(step, key, a=d, draws=counts[d // 1000 + 1])
        _require((step["index"] == -1) == (d == end), key, "empty pool")
        committed = min(1000, end - d)
        _require(_int(step["steps"], 129 + committed, 129 * min(4000, limit - d) + committed), key, "pool work")
        ticks += step["steps"]
    _expect(row, key, ticks=ticks)


def _check_scores(key, choice, hand, arms):
    """Replay the published scalar arithmetic and both descriptive rankings."""
    _fields(choice, "scores by_score by_time", key)
    scores = choice["scores"]
    _fields(scores, "source standard once", key)
    base, _, reference = REFERENCES[key[0]]
    for name in GUIDES:
        s = scores[name]
        _fields(
            s,
            "duration matched_tick lag checkpoint same_checkpoint distance_m heading_deg "
            "signed_deficit_mps value estimate",
            key,
        )
        duration, times = base, reference
        if name != "source":
            duration = arms[name]["row"]["finish_ms"]
            times = arms[name]["verification"]["candidate_crossings"]
            if arms[name]["row"]["source_sha256"] == arms[name]["row"]["input_sha256"]:
                _require(s == scores["source"], key, "identical guide mismatch")
        tick = s["matched_tick"]
        _require(_int(tick, 1, duration) and abs(hand["frame"] - tick) <= 4000, key, "guide alignment")
        cp = bisect_right(times, tick)
        lag = hand["frame"] - tick
        _expect(s, key, duration=duration, lag=lag, checkpoint=cp, same_checkpoint=cp == hand["checkpoint"])
        d, v, angle = s["distance_m"], s["signed_deficit_mps"], s["heading_deg"]
        _require(_real(d, 0) and _real(v) and _real(angle, 0, 180), key, "guide geometry")
        value = lag + 100 * d + 20 * max(0, v) + 5 * angle
        _require(
            _real(s["value"]) and s["value"] == value and _real(s["estimate"]) and s["estimate"] == duration + value,
            key,
            "guide score",
        )
    for name, field in (("by_time", "duration"), ("by_score", "estimate")):
        values = [scores[g][field] for g in GUIDES]
        best = min(values)
        _expect(choice, key, **{name: dict(guide=GUIDES[values.index(best)], ties=values.count(best))})


def _rank(row):
    hand = row["handoff"]
    if hand["finished_during_playback"]:
        return 0, hand["frame"]
    if hand["early"]:
        return 2, 0
    return 1, row["choice"]["scores"]["source"]["value"]


def _decision(pair, saved, ranks):
    fast = "A" if saved[0] <= saved[1] else "B"
    tie = ranks[0] == ranks[1]
    # A successfully borrowing B's ending is evidence *for B* as supplier.
    probe = fast if tie else ("B" if ranks[0] < ranks[1] else "A")
    return dict(pair=list(pair), fast=fast, probe=probe, tie=tie)


def _pair_counts(wins, choice):
    """Turn O/B into absolute suppliers, then check projections by enumeration."""
    result = dict(n=2, pairs=1)
    for order, name in zip(ORDERS, ("own", "late", "early", "exchange"), strict=True):
        result[name] = sum(wins[arm, order] for arm in ARMS)
    # On B's opening OO means BB, OB means BA, BO means AB, BB means AA.
    columns = ("AA", "AB", "BA", "BB")
    a = dict(zip(columns, (wins["standard", o] for o in ORDERS), strict=True))
    b = dict(zip(columns, (wins["once", o] for o in reversed(ORDERS)), strict=True))
    for name, indices in (("free", ()), ("both", (0, 1)), ("first", (0,)), ("last", (1,))):
        best = max(a[x] + b[y] for x, y in product(columns, repeat=2) if all(x[i] == y[i] for i in indices))
        left, right = ({tuple(x[i] for i in indices) for x in row if row[x]} for row in (a, b))
        _require(best == int(bool(left | right)) + int(bool(left & right)), name, "sharing identity")
        result[name] = best
    fixed = {supplier: a["A" + supplier] + b["B" + supplier] for supplier in "AB"}
    result.update(
        a_last=fixed["A"],
        b_last=fixed["B"],
        low=min(fixed.values()),
        high=max(fixed.values()),
        fast=fixed[choice["fast"]],
        probe=fixed[choice["probe"]],
    )
    _require(sum(fixed.values()) == result["own"] + result["late"], "counts", "ending partition")
    _require(result["high"] <= result["last"], "counts", "restricted assignment exceeds maximum")
    return result


def _comparisons(results, eligible):
    """Independent finite-sample summaries. Omit empty groups only from rates."""
    by_track = {t: Counter(n=0, pairs=0) for t in REFERENCES}
    by_panel = {k: Counter(n=0, pairs=0) for k in ("five", "nine")}
    prefixes = {}
    histogram = [1]
    context = Counter()
    for pair, counts in results.items():
        q = eligible[pair]
        prefix = pair[0], q["b"], q["geometry"]["cut"]["standard"]["prefix_sha256"]
        prefixes.setdefault(prefix, Counter()).update(counts)
        by_track[pair[0]].update(counts)
        by_panel["five" if pair[0] in ORIGINAL else "nine"].update(counts)
        for name in ("free", "both", "first", "last"):
            context[name + "_two"] += int(counts[name] == 2)
        context["joint_only"] += int(counts["both"] < counts["free"] == counts["first"] == counts["last"])
        newer = [0] * (len(histogram) + 2)
        for n, ways in enumerate(histogram):
            newer[n + counts["a_last"]] += ways
            newer[n + counts["b_last"]] += ways
        histogram = newer
    groups = {"pairs": results.values(), "tracks": by_track.values(), "prefixes": prefixes.values()}
    comparisons = {}
    for name, a, b in (("last_first", "last", "first"), ("probe_fast", "probe", "fast")):

        def rates(rows, a=a, b=b):
            return [Fraction(100 * (r[a] - r[b]), r["n"]) for r in rows if r["n"]]

        d = rates(results.values())
        counts = dict(gains=sum(x > 0 for x in d), losses=sum(x < 0 for x in d), ties=d.count(0))
        for unit, values in groups.items():
            group_rates = rates(values)
            counts[unit + "_pp"] = float(sum(group_rates) / len(group_rates))
        comparisons[name] = counts
    context["prefixes"] = len(prefixes)
    return dict(
        by_track={t: dict(c) for t, c in by_track.items()},
        by_panel={k: dict(c) for k, c in by_panel.items()},
        comparisons=comparisons,
        context=dict(context),
        coin=dict(coefficients=histogram, denominator=2 ** len(results)),
    )


def _audit(*docs):
    state = _Audit()
    for phase, doc in zip(("generation", "qualification", "probes", "decisions", "play"), docs, strict=False):
        try:
            getattr(state, phase)(doc)
        except (KeyError, TypeError, IndexError, OverflowError, AttributeError) as exc:
            raise ValueError(f"{phase} — malformed public ledger") from exc
    result = dict(stats=dict(state.stats), work=dict(state.work), totals=dict(state.totals))
    if state.results:
        result["playback_audit"] = state.playback
        result.update(_comparisons(state.results, state.eligible))
    return result


def generation(doc):
    """Check all 224 generation attempts against the fixed historical starts."""
    return _audit(doc)


def qualification(doc, gen):
    """Check eligibility of all 112 pairs, including the excluded attempts."""
    return _audit(gen, doc)


def probes(doc, gen, qualified):
    """Check each pre-search measurement without consulting search outcomes."""
    return _audit(gen, qualified, doc)


def play(doc, gen, qualified, probes, decisions):
    """Validate the entire chain and recompute both ceilings and practical rules."""
    return _audit(gen, qualified, probes, decisions, doc)


def _read(path):
    _require(path.is_file(), str(path), "missing public ledger")
    raw = path.read_bytes()
    doc = json.loads(raw)
    # Also rejects duplicate keys, non-finite numbers and reformatted upstream links.
    _require(raw == _bytes(doc, decisions=path.name == "decisions.json"), path.name, "noncanonical sealed JSON")
    return doc


def verify(directory=DIRECTORY):
    """Verify all public stages, or selection alone if no pair qualified."""
    root = Path(directory)
    gen = _read(root / "generation/results.json")
    qualified = _read(root / "qualification/results.json")
    later = (root / "probes/results.json", root / "decisions.json", root / "play/results.json")
    if not any(p.exists() for p in later):
        report = qualification(qualified, gen)
        _require(report["stats"]["eligible_pairs"] == 0, "probes", "missing follow-up stages")
        return report
    _require(all(p.is_file() for p in later), "play", "incomplete follow-up stages")
    return _audit(gen, qualified, *map(_read, later))


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True, indent=2))
