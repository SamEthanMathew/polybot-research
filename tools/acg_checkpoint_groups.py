"""Tie every original empty first pool to its reference checkpoint and scheduled handoff."""

from collections import Counter

import acg_playback_transitions as t
from acg_report_io import HISTORY, OUT, emit, json_text, read, require

TARGET = OUT / "transitions/checkpoint-groups.json"


def count():
    tracks = read(HISTORY.parent / "acg-audit/replay.json")["tracks"]
    stops = t.read("stops.json")["rows"]
    decisions = t.index(
        [r for r in t.read("release.json")["rows"] if not r["control"] and r["h"] == 8000 and r["mode"] == "exchange"]
    )
    require(len(decisions) == 244 and len(stops) == 146, "wrong risk set")
    at_risk = {job for job, r in decisions.items() if not r["path"] or r["path"][0]["index"] < 0}
    require(set(t.index(stops)) == at_risk, "stop roster")
    groups = Counter()
    exits = 0
    for key, event in t.index(stops).items():
        layout = event["track"]
        reference = max(tracks[layout]["tas"], key=lambda x: x["frames"])
        row = decisions[key]
        require(row["base_ms"] == reference["frames"], "reference mismatch")
        at = event["initial"]
        cp = at["cp"]
        cutoff = reference["crossings"][cp] + 2000
        require(at["cutoff"] == cutoff, "next checkpoint timing")
        if not event["stops"]:
            require(
                row["terminal"] == "deadline" and at["late"] and at["at"] == cutoff + 1, "unexplained playback exit"
            )
            exits += 1
            continue
        handoff = event["b"] + 8000
        require(at["at"] == handoff <= cutoff, "wrong initial time")
        (slot,) = event["stops"]
        require(
            slot["cp"] == cp and slot["n"] == 129 and slot["at"] == cutoff + 1 and slot["late"], "wrong common stop"
        )
        dt = cutoff + 1 - handoff
        require(
            row["terminal"] == "no_candidate"
            and len(row["path"]) == 1
            and row["path"][0]["steps"] == 129 * dt
            and dt < 4000,
            "wrong rollout charge",
        )
        groups[dt, layout, event["b"], cp, cutoff] += 1
    stats = []
    for (dt, name, cut, cp, deadline), n in sorted(groups.items()):
        stats.append(
            dict(
                track=name,
                cut=cut,
                checkpoint_index=cp,
                cutoff_ms=deadline,
                elapsed=dt,
                pools=n,
                slots=129 * n,
                full_seconds=(dt - 1) // 1000,
                rollout_ticks=n * dt * 129,
            )
        )
    counts = Counter()
    for g in stats:
        counts[str(g["full_seconds"])] += g["pools"]
    require(exits == 6 and len(stats) == 6 and counts == {"0": 40, "1": 21, "2": 45, "3": 34}, "schedule groups")
    return dict(
        playback_exits=exits,
        pools=sum(counts.values()),
        distinct_delays=len({g["elapsed"] for g in stats}),
        delays=stats,
        pools_by_full_seconds=dict(counts),
        slots=sum(g["slots"] for g in stats),
        rollout_ticks=sum(g["rollout_ticks"] for g in stats),
        full_seconds=sum(g["pools"] * g["full_seconds"] for g in stats),
    )


def verify(write=False):
    s = count()
    emit({TARGET: json_text(s)}, write)
    return s


if __name__ == "__main__":
    print(verify(write=True))
