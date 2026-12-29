"""Verify the repeated Fastest histories and describe region and continuation agreement."""

import argparse
import itertools
import re
from collections import Counter, defaultdict

from acg_report_io import DOC, OUT, TEX, emit, json_text, label, md_table, read, require, sha, tex_table

DIR = OUT / "fast"
PLAN_SHA = "4726584b6031c15a9b0e0baa9ba7595ba50f2e7d556e364ab29f6510356a7901"
PLAY_SHA = "32d911671a49a8376ae71cd186b454044aca5b6d082f2eb1944f5e5e0554ca22"
REGIONS = ("header", "fields", "tail", "numeric")
COLUMNS = ("Track", "Tick", "Cases", "Raw", "Head", "Fields", "Tail", "Values", "Next")


def history(entry):
    hand = entry["row"]["handoff"]
    return entry["job"][0], hand["frame"], hand["input_sha256"]


def validate(job, row, parent, generation):
    hand = row["handoff"]
    span = row["regions"]
    after = row["next"]
    require(job[2:] == ("standard", "OO") and (row["track"], row["replicate"]) == job[:2], "wrong identity")
    b = parent["b"]
    require(row["b"] == b and parent["handoff"]["frame"] == b + 8000 and parent["verified"], "parent mismatch")
    lengths = dict(source=parent["base_ms"])
    for key in ("standard", "once"):
        source = generation[(*job[:2], key)]
        require(source["verified"] and source["first_split"] + 1000 == b, "wrong generation cut")
        require(source["base_ms"] == lengths["source"] and source["finish_ms"] > b + 8000, "wrong base or arm")
        lengths[key] = source["finish_ms"]
    require(row["lengths"] == lengths and lengths["source"] >= b + 9000, "trace lengths")
    refs = sum(lengths.values())
    require(row["reference_ticks"] == refs == parent["reference_ticks"], "trace work")
    require(row["reserve"] == refs + b + 9000 <= 159136, "row reserve")
    require(hand.keys() == parent["handoff"].keys() and b <= hand["frame"] <= b + 8000, "handoff fields")
    require(span.keys() == {"end", "size", "header_matches_id", *(k + "_sha256" for k in REGIONS)}, "regions")
    require(span["size"] == 227 and 112 <= span["end"] <= span["size"], "decoder extent")
    require(type(span["header_matches_id"]) is bool, "header flag")
    require(after.keys() == {"ticks", "finished", "input_sha256", "fields_sha256"}, "next fields")
    for part in (hand, span, after):
        for field, digest in part.items():
            if field.endswith("_sha256"):
                require(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest), "hash format")
    require(type(after["finished"]) is bool and type(after["ticks"]) is int, "continuation types")
    n = after["ticks"]
    require(0 <= n <= 1000 and (n == 1000 or after["finished"]), "incomplete continuation")
    require(row["ticks"] == refs + hand["frame"] + n <= row["reserve"], "work")


def group(key, rows):
    track, frame, inputs = key

    def unique(part, field):
        return len({r[part][field] for r in rows})

    def regions(r):
        d = r["regions"]
        return (d["end"], *(d[k + "_sha256"] for k in ("header", "fields", "tail")))

    differences = Counter()
    for a, b in itertools.combinations(rows, 2):
        changed = a["handoff"]["state_sha256"] != b["handoff"]["state_sha256"]
        require(changed == (regions(a) != regions(b)), "inconsistent record partition")
        differences["comparisons"] += 1
        differences["raw"] += changed
        for k in REGIONS:
            field = k + "_sha256"
            differences[k] += a["regions"][field] != b["regions"][field]
        differences["continuation"] += a["next"] != b["next"]
    return dict(
        track=track,
        frame=frame,
        input_sha256=inputs,
        n=len(rows),
        replicates=[r["replicate"] for r in rows],
        raw=unique("handoff", "state_sha256"),
        **{k: unique("regions", k + "_sha256") for k in REGIONS},
        end_offsets=sorted({r["regions"]["end"] for r in rows}),
        next_inputs=unique("next", "input_sha256"),
        next_lengths=unique("next", "ticks"),
        next_finish_flags=unique("next", "finished"),
        next_fields=unique("next", "fields_sha256"),
        pairwise=dict(differences),
    )


def compare(original, new, arms):
    counts = Counter(history(e) for e in original)
    selected = [e for e in original if counts[history(e)] > 1]
    require(len(original) == 552 and len(counts) == 509 and len(selected) == len(new) == 56, "selection")
    require(len(set(tuple(e["job"]) for e in selected)) == len(selected), "duplicated play job")
    generation = {tuple(e["job"]): e["row"] for e in arms}
    require(len(generation) == len(arms) == 224, "generation identities")
    by_history = defaultdict(list)
    mismatches = []
    total = Counter()
    for old, e in zip(selected, new, strict=True):
        require(e["job"] == old["job"] and e["status"] == "completed", "schedule")
        r = e["row"]
        validate(tuple(e["job"]), r, old["row"], generation)
        if r["handoff"] != old["row"]["handoff"]:
            mismatches.append(e["job"])
        by_history[history(old)].append(r)
        total["jobs"] += 1
        total["header_matches_id"] += r["regions"]["header_matches_id"]
        total["reserve"] += r["reserve"]
        total["ticks"] += r["ticks"]
        total["next_ticks"] += r["next"]["ticks"]
        total["next_finishes"] += r["next"]["finished"]
    require(len(by_history) == 13 and total["reserve"] == 4_685_533, "protocol totals")
    groups = [group(key, rows) for key, rows in by_history.items()]
    comparisons = Counter()
    for g in groups:
        comparisons.update(g["pairwise"])
    return dict(
        groups=groups,
        totals=dict(total),
        histories=len(counts),
        handoff_mismatches=mismatches,
        differences=dict(comparisons),
        parent_sha256=PLAY_SHA,
        plan_sha256=PLAN_SHA,
    )


def render(report):
    groups, total, d = report["groups"], report["totals"], report["differences"]
    rows = [
        (label(g["track"]), g["frame"], g["n"], g["raw"], *(g[k] for k in REGIONS), g["next_fields"]) for g in groups
    ]
    bad = report["handoff_mismatches"]
    lines = [
        "# Repeated handoffs on the faster starting laps",
        "",
        "This [post-hoc check](record-plan.md) followed an [audit failure](independent-review.md).",
        "We grouped 552 assignments by track, endpoint tick and the digest of the actual inputs.",
        f"Of {report['histories']} histories, {len(groups)} occurred more than once. Each repeated case",
        "used both blocks from the Standard lap on its own opening. A fresh process built the same",
        "three reference traces and played each case up to the same handoff.",
        "",
        f"Full original handoffs matched in {total['jobs'] - len(bad)} of {total['jobs']} checks.",
        *([f"Jobs with a difference were {bad}."] if bad else []),
        "The header matched the allocated car identifier",
        f"in {total['header_matches_id']} checks. Execution used {total['ticks']:,} of {total['reserve']:,}",
        f"reserved steps, including {total['next_ticks']:,} follow-up steps and {total['next_finishes']}",
        "finishes during that interval.",
        "",
        "Each row is one repeated history. After Cases, cells count distinct digests. Head is the",
        "four-byte header, Fields the span read by the decoder, Tail the rest of the 227-byte record",
        "and Values the numerical row. Next covers all field spans over up to 1,000 further starting",
        "inputs applied in order, stopping on a finish. We did no new planning.",
        "",
        md_table(COLUMNS, rows),
        "",
        f"Of {d['comparisons']} within-history comparisons, {d['raw']} differed on the full hash,",
        f"{d['header']} on the header, {d['fields']} on the field span, {d['tail']} on the remaining bytes",
        f"and {d['numeric']} on numerical values. The next inputs, step count, finish flag or field sequence",
        f"differed in {d['continuation']} comparisons. These comparisons reuse the same assignments.",
        "The record split describes where differences occur. It cannot establish the meaning of",
        "unread bytes or agreement under other future controls. A separate diagnostic on the",
        "[nine earlier layouts](../layouts/trace-control-plan.md) varies trace preparation directly.",
    ]
    return {
        DIR / "record-summary.json": json_text(report),
        DOC / "fast/record-report.md": "\n".join(lines) + "\n",
        TEX / "fast-records.tex": tex_table("lrrrrrrrr", COLUMNS, rows, small=True),
    }


def verify(write=False):
    require(sha(DOC / "fast/record-plan.md") == PLAN_SHA and sha(DIR / "play/results.json") == PLAY_SHA, "inputs")
    d = read(DIR / "record-check/results.json")
    require(d["completed"] and d["study"] == "fast/record-check", "missing experiment")
    require(
        d["parameters"]
        == dict(cap=159136, total_reserve=4685533, max_workers=2, plan_sha256=PLAN_SHA, parent_sha256=PLAY_SHA),
        "diagnostic parameters",
    )
    report = compare(read(DIR / "play/results.json")["jobs"], d["jobs"], read(DIR / "generation/results.json")["jobs"])
    emit(render(report), write)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    print(verify(args.write)["differences"])
