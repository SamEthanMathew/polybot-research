"""Account for saved rollout work separately from decisions never reached.

Align calls by their scheduled time in each paired attempt. The records do
not certify common physical states or control sequences at those times.
"""

from __future__ import annotations

import argparse
from collections import Counter

if __package__:
    from . import acg_playback_transitions as archive
    from .acg_report_io import DOC, OUT, TEX, csv_text, emit, json_text, md_table, read, require, sha, tex_table
else:
    import acg_playback_transitions as archive
    from acg_report_io import DOC, OUT, TEX, csv_text, emit, json_text, md_table, read, require, sha, tex_table


def calls(record, forecast):
    result = {}
    start = record["b"] + record["h"]
    limit = record["base_ms"] + 300
    position = record["prefix_ticks"]
    for i, step in enumerate(record["path"]):
        tick, slot = step["a"], step["index"]
        require(tick == start + 1000 * i == position < limit, "invalid decision time")
        require(-1 <= slot <= 128 and (slot >= 0 or step is record["path"][-1]), "unexpected empty pool")
        committed = min(1000, record["end_frame"] - tick) if slot >= 0 else 0
        require((committed > 0) == (slot >= 0), "invalid commitment")
        rollout = step["steps"] - committed
        require(129 <= rollout <= 129 * min(limit - tick, 1000 + forecast), "invalid rollout cost")
        result[tick] = (rollout, committed, slot, step["draws"])
        position += committed
    require(position == record["end_frame"], "end frame identity")
    require(record["ticks"] == record["base_ms"] + position + sum(d[0] for d in result.values()), "cost identity")
    return result


def difference(a, b, forecast):
    """Subtract with-cutoff a from without-cutoff b, returning only scalar diagnostics."""
    fixed = (
        "track",
        "seed",
        "worker",
        "receiver",
        "mode",
        "h",
        "base_ms",
        "stream",
        "b",
        "prefix_sha256",
        "lock_sha256",
        "draws",
    )
    require(all(a[k] == b[k] for k in fixed), "changed control or stream")
    guarded, free = calls(a, forecast), calls(b, forecast)
    common = guarded.keys() & free.keys()
    skipped = free.keys() - guarded.keys()
    extra = guarded.keys() - free.keys()
    require(all(guarded[t][3] == free[t][3] for t in common), "misaligned draws")
    changed = [t for t in sorted(common) if guarded[t][2] >= 0 and free[t][2] >= 0 and guarded[t][2] != free[t][2]]
    emptied = [t for t in sorted(common) if guarded[t][2] < 0 <= free[t][2]]
    through = changed[0] if changed else None
    row = dict(
        track=a["track"],
        seed=a["seed"],
        worker=a["worker"],
        receiver=a["receiver"],
        mode=a["mode"],
        h=a["h"],
        with_terminal=a["terminal"],
        without_terminal=b["terminal"],
        saved=b["ticks"] - a["ticks"],
        with_steps=a["ticks"],
        without_steps=b["ticks"],
        playback=b["prefix_ticks"] - a["prefix_ticks"],
        common_calls=len(common),
        common_rollouts=sum(free[t][0] - guarded[t][0] for t in common),
        common_commits=sum(free[t][1] - guarded[t][1] for t in common),
        without_only_calls=len(skipped),
        without_only_rollouts=sum(free[t][0] for t in skipped),
        without_only_commits=sum(free[t][1] for t in skipped),
        with_only_calls=len(extra),
        with_only_rollouts=sum(guarded[t][0] for t in extra),
        with_only_commits=sum(guarded[t][1] for t in extra),
        finite_changes=len(changed),
        different_slot=int(bool(changed)),
        opposed_empty=len(emptied),
        first_change_tick=through,
        guarded_slot=guarded[through][2] if changed else None,
        unguarded_slot=free[through][2] if changed else None,
    )
    require(
        row["saved"]
        == row["playback"]
        + row["common_rollouts"]
        + row["common_commits"]
        + row["without_only_rollouts"]
        + row["without_only_commits"]
        - row["with_only_rollouts"]
        - row["with_only_commits"],
        "work partition does not balance",
    )
    return row


def aggregate(rows):
    info = Counter()
    for r in rows:
        numeric = {
            k: v
            for k, v in r.items()
            if k not in {"seed", "worker", "h", "first_change_tick", "guarded_slot", "unguarded_slot"}
            and type(v) is int
        }
        info.update(numeric)
    require(info["saved"] == info["without_steps"] - info["with_steps"], "aggregate partition")
    net = (
        info["without_only_rollouts"]
        + info["without_only_commits"]
        - info["with_only_rollouts"]
        - info["with_only_commits"]
    )
    return dict(
        n=len(rows),
        **info,
        only_calls_net=net,
        only_calls_share_pct=100 * net / info["saved"] if info["saved"] else None,
        fewer_calls=sum(r["without_only_calls"] > 0 for r in rows),
        extra_calls=sum(r["with_only_calls"] > 0 for r in rows),
        common_cost_increased=sum(r["common_rollouts"] + r["common_commits"] < 0 for r in rows),
    )


def compose(rows):
    return dict(
        total=aggregate(rows),
        by_track={t: aggregate([r for r in rows if r["track"] == t]) for t in archive.TRACK_PAIRS},
        by_terminal={
            terminal: aggregate([r for r in rows if r["with_terminal"] == terminal])
            for terminal in sorted({r["with_terminal"] for r in rows})
        },
        same_indices_until_stop=aggregate([r for r in rows if not r["different_slot"]]),
        differs_before_stop=aggregate([r for r in rows if r["different_slot"]]),
    )


def compute(short=False):
    cases, old, new, _ = archive.paired_data()
    cells = archive.CELLS
    sources = dict(archive.DIGESTS)
    if short:
        path = OUT / "short-panel/results.json"
        data = read(path)
        require(data["completed"] and len(data["jobs"]) == 976, "incomplete short panel")
        sources["short-panel/results.json"] = sha(path)
        old, new = {}, {}
        for e in data["jobs"]:
            track, seed, worker, receiver, h, mode, rule = e["job"]
            require(e["status"] == "completed" and rule in ("legacy", "disabled"), "invalid short job")
            group = old if rule == "legacy" else new
            key = ((track, seed, worker, receiver), h, mode)
            require(key not in group, "duplicate cutoff assignment")
            group[key] = e["row"]
        cells = [cell for cell in cells if cell[0] == 8000]
        require(len(new) == len(old) == 488, "missing short row")
    rows = []
    groups = {}
    for h, mode in cells:
        batch = [difference(old[c, h, mode], new[c, h, mode], 0 if short else 3000) for c in cases]
        rows.extend(batch)
        groups[mode + "_" + str(h)] = compose(batch)
    return dict(sources=sources, conditions=groups, total=aggregate(rows)), rows


def table(stats):
    header = ["Play", "s", "Both", "Off", "On", "Play Δ", "Roll Δ", "Act Δ", "Later Δ", "Share"]
    values = []
    for key, group in stats["conditions"].items():
        mode, h = key.split("_")
        x = group["total"]
        values.append(
            [
                "Own" if mode == "own" else "Borrowed",
                int(h) // 1000,
                x["common_calls"],
                x["without_only_calls"],
                x["with_only_calls"],
                x["playback"],
                x["common_rollouts"],
                x["common_commits"],
                x["only_calls_net"],
                f"{x['only_calls_share_pct']:.2f}" if x["saved"] else "--",
            ]
        )
    return header, values


def verify(short=False, write=False):
    s, data = compute(short)
    folder = "short-panel" if short else "transitions"
    name = "cost-short" if short else "cost-long"
    heading = "One-second" if short else "Ordinary"
    header, rows = table(s)
    tex_rows = [r[:5] + [f"{n / 1e6:.3f}" for n in r[6:9]] + [r[9]] for r in rows]
    tex = tex_table("lrrrrrrrr", ["Play", "s", "Both", "Off", "On", "Roll", "Act", "Later", r"\%"], tex_rows, True)
    n = s["total"]
    main = s["conditions"]["exchange_8000"]["total"]
    require(main["saved"] > 0 and not n["with_only_calls"], "interpretation needs revision")
    quote = main["only_calls_share_pct"]
    md = f"""# {heading} scoring and the cost of stopping search

A secondary breakdown of the [checkpoint sensitivity](../transitions/report.md).
We chose to examine this breakdown after inspecting the earlier comparisons.
Align the two executions by scheduled decision time within each receiving
assignment. Both calls at a given tick need not visit identical states.
Each decision includes the evaluation of 129 candidates and, if one is
selected, playback of its commitment. An empty comparison still counts as
a decision. The final commitment may be partial.

{md_table(header, rows)}

Both counts shared decision times. Off and On count decision times reached
only with cutoffs disabled and only with cutoffs enabled. The next four
entries are differences in simulated steps, disabled minus enabled.

* Play Δ is extra fixed playback. The reference costs cancel.
* Roll Δ is the net change in rollout work at shared times.
* Act Δ is the corresponding change in played commitments.
* Later Δ sums all work at decision times reached by only one policy, positive
  for Off, negative for On. Share is this last term as a percentage of all
  saved steps.

After eight borrowed seconds, {main["without_only_calls"]:,} extra calls account
for {main["only_calls_net"]:,} of {main["saved"]:,} extra steps ({quote:.2f}%).
The remaining difference includes any change in the candidates and state
as well as earlier termination of individual simulations. This accounting
cannot isolate a causal effect per simulated candidate.

In {n["different_slot"]} of {n["n"]} assignments the two processes selected
different slot numbers when both made a choice at the same scheduled time.
An unfilled pool opposite a real choice is counted separately. Equal indices
alone do not establish equal simulated states or inputs. Editing uses the
unedited segment as a template, and early truncation can affect this template.
Step counts omit overhead and verification. No runtime speedup is inferred.

[One row per attempt](../../../../results/research/acg-followup/{folder}/work-partition.csv)
and [summaries by track and stop type](../../../../results/research/acg-followup/{folder}/work-partition.json)
retain full precision. Each row is required to balance before aggregation.
"""
    emit(
        {
            OUT / folder / "work-partition.json": json_text(s),
            OUT / folder / "work-partition.csv": csv_text(data),
            TEX / (name + ".tex"): tex,
            DOC / folder / "work-partition.md": md,
        },
        write,
    )
    return s


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--short", action="store_true")
    args = parser.parse_args()
    stats = verify(short=args.short, write=args.write)
    print("Cases", stats["total"]["n"], "different selected slots", stats["total"]["different_slot"])
    for row in table(stats)[1]:
        print(*row)
