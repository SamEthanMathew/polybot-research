"""Reproduce handoff, search and outcome comparisons for the trace diagnostic."""

import argparse
from collections import Counter

import acg_trace_audit as audit
from acg_report_io import DOC, OUT, TEX, emit, json_text, label, md_table, read, require, tex_table

FOLDER = OUT / "layouts"
HEAD = ("Track", "Tick", "Cases", "Raw", "Header", "Fields", "Tail", "Values")


def earlier():
    from acg_incumbent_choices import ledger

    mixed, intact = ledger("blocks"), ledger("recovery")
    recorded = {}
    for (t, i, a, m, h, g), entry in intact.items():
        if g == "source" and h == 8000:
            recorded[t, i, a, {"own": "OO", "exchange": "BB"}[m]] = entry
    require(len(mixed) == len(recorded) == 216 and not mixed.keys() & recorded.keys(), "old schedule")
    return recorded | mixed


def compare(old, new):
    """Count exact matches by job identity. Keep all failure modes."""
    counts = Counter()
    histories = set()
    require(len(new) == len(old) and {tuple(x["job"]) for x in new} == old.keys(), "diagnostic identities")
    for e in new:
        ctrl = old[tuple(e["job"])]
        a, b, c = ctrl["row"], e["three"], e["row"]
        hand = a["handoff"]
        histories.add((e["job"][0], hand["frame"], hand["input_sha256"]))
        counts["cases"] += 1
        counts["old_three_handoff"] += hand == b["handoff"]
        counts["old_one_exposed"] += all(v == c["handoff"][k] for k, v in hand.items() if k != "state_sha256")
        for region in ("header", "fields", "tail", "numeric"):
            k = region + "_sha256"
            counts["one_three_" + region] += b["regions"][k] == c["regions"][k]
        path = a["path"] == c["path"]
        counts["path"] += path
        counts["old_decisions"] += len(a["path"])
        counts["one_decisions"] += len(c["path"])
        same = all(c[k] == a[k] for k in ("finish_ms", "end_frame", "terminal", "input_sha256"))
        if c["finish_ms"] is not None:
            v = e["verification"]
            counts["late_crossings"] += sum(
                observed - reference > 2_000
                for observed, reference in zip(v["candidate_crossings"], v["reference_crossings"], strict=True)
            )
        if a["finish_ms"] is not None and c["finish_ms"] is not None:
            counts["paired_finish"] += 1
            counts["finish_input"] += a["input_sha256"] == c["input_sha256"]
            v, w = ctrl["verification"], e["verification"]
            proof = all(v[k] == w[k] for k in ("reference_crossings", "candidate_crossings", "strict_violations"))
            counts["verification"] += proof
            counts["matched_strict_violations"] += v["strict_violations"] == w["strict_violations"]
            same = same and proof
        counts["outcome"] += same
        counts["decisions_and_outcome"] += same and path and c["draws"] == a["draws"]
    return dict(counts), len(histories)


def table(groups):
    def pair(g, k):
        return f"{g['three'][k]}/{g['one'][k]}"

    return [
        [
            label(g["track"]),
            g["frame"],
            g["old"]["n"],
            g["old"]["state"],
            *(pair(g, k) for k in ("header", "fields", "tail", "numeric")),
        ]
        for g in groups
    ]


def render(summary):
    r, w = summary["counts"], summary["work"]
    lines = [
        "# Do two unused guide traces affect the search?",
        "",
        "We repeated every eight-second starting-guide assignment on the nine additional tracks.",
        "The [diagnostic plan](trace-control-plan.md) followed the original outcomes and the",
        "[review](independent-review.md) that found different record hashes within repeated histories.",
        "One process repeated the original preparation of three traces and stopped at the handoff.",
        "A second built just the starting trace and repeated the search, including any early exit.",
        "Both decoded the two saved solutions. Neither evaluated alternative guide recommendations.",
        "",
        "## Handoffs",
        "",
        f"Of {r['cases']} assignments, {r['old_three_handoff']} reproduced the original handoff including",
        f"its full hash with three traces. With one trace {r['old_one_exposed']} reproduced all the",
        "original handoff fields except for the comparison of the full hash. The full hash itself",
        f"agreed in {r['old_one_state']}. The original assignments used {summary['histories']} distinct",
        "histories by track, frame and inputs actually played.",
        "",
        "Each repeated history has one row. Cases and Raw count original assignments and distinct",
        "raw hashes. The remaining cells compare the numbers of distinct hashes with three traces",
        "and with one trace, in that order. Fields covers the byte span from after the four-byte",
        "header through the control flags. Tail is the remaining part of the 227-byte record.",
        "Values hashes the numeric decoder output. The JSON includes group membership counts.",
        "",
        md_table(HEAD, table(summary["groups"])),
        "",
        f"The four-byte header matched the car identifier in {r['three_header_matches_id']} cases with",
        f"three traces and {r['one_header_matches_id']} with one. Comparing those setups within assignment,",
        f"the header matched in {r['one_three_header']}, the byte span in {r['one_three_fields']}, the",
        f"trailing bytes in {r['one_three_tail']} and decoded values in {r['one_three_numeric']}.",
        "",
        "## Search after playback",
        "",
        f"The original and one-trace searches made {r['old_decisions']:,} and {r['one_decisions']:,} decisions.",
        f"On {r['path']} assignments all decision times, selected indices, steps and draws agreed.",
        "Including skipped draws, termination, input identities on finishes and checkpoint checks,",
        f"{r['decisions_and_outcome']} assignments agreed. Empty paths count as paths for this comparison.",
        "",
        md_table(
            ("Termination", "Original", "One trace"),
            [
                [k, *[summary["terminals"][side].get(k, 0) for side in ("old", "one")]]
                for k in ("finish", "no_candidate", "limit", "deadline")
            ],
        ),
        "",
        f"Of {r['paired_finish']} finishes in common, {r.get('finish_input', 0)} had the same applied inputs",
        f"and {r.get('verification', 0)} agreed on checkpoint times and the strict audit.",
        f"The one-trace runs produced {r['late_crossings']} late crossings.",
        "The JSON lists all differences by job, including changes to the header or full hash.",
        "The first local report confused the number of matching lists of deadline violations",
        "with the number of late crossings. The corrected counts distinguish them. A separate",
        "calculation also counts lateness directly from candidate and reference checkpoint times.",
        "",
        "## Resource use and interpretation",
        "",
        f"The three-trace plays took {w['three']:,} simulator steps, the one-trace plays and searches",
        f"{w['one']:,}, and verification a further {w['replay']:,}. The total was {w['charged']:,} of",
        f"{w['reserve']:,} reserved steps, plus {w['verifier_calls']} opaque verifier calls.",
        "These are diagnostic costs only. There is no new performance sample. Matching output fields",
        "or decisions cannot certify equal hidden memory or scores for candidates the planner rejected.",
        "",
    ]
    return "\n".join(lines)


def verify(write=False):
    summary = audit.verify()
    counts, histories = compare(earlier(), read(FOLDER / "trace-control/results.json")["jobs"])
    require(all(summary["counts"][k] == v for k, v in counts.items()), "different trace comparisons")
    summary["histories"] = histories
    files = {
        FOLDER / "trace-control-summary.json": json_text(summary),
        DOC / "layouts/trace-control-report.md": render(summary),
        TEX / "trace-groups.tex": tex_table("lrrrrrrr", HEAD, table(summary["groups"]), small=True),
    }
    emit(files, write)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    results = verify(parser.parse_args().write)
    print("Verified", results["counts"]["cases"], "replayed jobs.", results["histories"], "histories.")
