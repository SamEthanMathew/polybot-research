"""Summarize the five further layout batches with direct replies from both workers."""

import argparse
from collections import Counter

import acg_layout_verifiers as early
import acg_mixed_verifiers as mixed
import acg_transfer_verifiers as further
from acg_report_io import OUT, TEX, emit, json_text, require, tex_table

BATCHES = {
    "immediate": ("Immediate", early),
    "finish": ("Extended", early),
    "blocks": ("Mixed", further),
    "retries": ("Fresh", further),
    "mixed-guides": ("Guides", mixed),
}


def verify(write=False):
    result = {}
    rows = []
    all_keys = set()
    aggregate = Counter()
    for group, (name, mod) in BATCHES.items():
        r = mod.verify(group)
        keys = {(job[0], t, d) for job, items in mod.inventory(group)[1].items() for _, t, d in items}
        require(len(keys) == r["distinct"], "control groups differ")
        all_keys.update(keys)
        n = r["total"]
        cells = [n, len(keys)]
        for engine in ("gjs", "browser"):
            at, early_ok, late_ok = r["responses"][engine]
            cells.extend([at, n - early_ok, n - late_ok])
        require(all(n == value for value in cells[2:]) and not r["mismatches"], "solver and verifier disagree")
        rows.append([name, *cells])
        result[group] = r
        aggregate.update(dict(enumerate(cells)))
    total = [aggregate[i] for i in range(8)]
    total[1] = len(all_keys)
    rows.append(["All", *total])
    result["combined"] = dict(total=total[0], distinct=total[1], requests_per_engine=3 * total[0])
    names = ["Batch", "N", "Distinct", "GJS", "Early", "Late", "Chrome", "Early", "Late"]
    emit(
        {
            OUT / "layouts/worker-checks.json": json_text(result),
            TEX / "worker-checks.tex": tex_table("lrrrrrrrr", names, rows, True),
        },
        write,
    )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    print(verify(p.parse_args().write)["combined"])
