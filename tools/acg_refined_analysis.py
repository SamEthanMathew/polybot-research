"""Check the one-decision interpolation study in extension/refined-plan.md.

Inputs are archived scores, actions and reduced numerical outcomes only.
All comparisons retain 200 opportunities. Replications of unchanged
controls contribute to the accounting of work but not to the statistics.
"""

import argparse
from collections import Counter
from itertools import product

if __package__:
    from . import acg_penalty_analysis as study
else:
    import acg_penalty_analysis as study

PLAN = "82508e93f530a75d68fd9a24fb995c0bf4718979efcbc0432b9dde34de4f29ca"


def key(r):
    return r["track"], r["seed"], r["worker"]


def verify_sources(p):
    assert study.sha(study.PAPER / "refined-plan.md") == PLAN
    assert study.valid_hash(p["manifest_sha256"])
    files = [
        study.PAPER / "refined-plan.md",
        study.OUT / "development.json",
        study.OUT / "splits.json",
        study.OUT / "timing.json",
        study.ROOT / "tools/polysim/acg_refined.mjs",
        study.ROOT / "tools/polysim/acg_time_check.mjs",
        study.ROOT / "tools/acg_refined_runs.py",
    ]
    assert p["hashes"] == {str(f.relative_to(study.ROOT)): study.sha(f) for f in files}


def original_choice(once, measured, timing):
    """Recompute the two winners with stable ties, grouping only by actual segment bytes."""
    assert once["prefix_sha256"] == measured["prefix_sha256"] == timing["prefix_sha256"]
    assert measured["first_ms"] == once["first_split"]
    d = once["decisions"][once["first_split"] // 1000]
    old = [r[1] for r in measured["scores"]]
    assert len(old) == len(timing["classes"]) == len(timing["shifts"]) == 129
    refined = [v - delta for v, delta in zip(old, timing["shifts"], strict=True)]
    i, j = (min(range(len(v)), key=v.__getitem__) for v in (old, refined))
    assert i == d["winners"][1] and j == timing["refined_winners"][1]
    groups = timing["classes"]
    assert groups[i] == d["choices"][1] and groups[j] != d["choices"][0]
    tied = any(g != groups[i] and v == old[i] for g, v in zip(groups, old, strict=True))
    return dict(index=j, choice=groups[j], changed=groups[j] != groups[i]), tied


def verify_rerun(new, ref, choice):
    study.verify_decisions(new)
    assert new["scheme"] == "refined" and "recording" not in new
    assert new["selected"] == choice
    for field in ("prefix_sha256", "first_split", "base_ms", "track", "seed", "worker", "stream"):
        assert new[field] == ref[field]
    steps = 1 + ref["first_split"] // 1000
    assert new["decisions"][:steps] == ref["decisions"][:steps]
    for a, b in zip(new["decisions"], ref["decisions"], strict=False):
        assert a["draws"] == b["draws"]
    if not choice["changed"]:
        for field, value in ref.items():
            if field not in {"scheme", "cpu_us", "wall_ms"}:
                assert new[field] == value


def paired(standard, once, refined, changed, tied):
    assert key(once) == key(standard) == key(refined)
    row = dict(
        track=once["track"],
        seed=once["seed"],
        worker=once["worker"],
        split_ms=once["first_split"],
        changed=changed,
        tied_for_best=tied,
        base_ms=once["base_ms"],
    )
    for arm, r in (("standard", standard), ("once", once), ("refined", refined)):
        assert r["base_ms"] == row["base_ms"]
        row[arm + "_ticks"] = r["ticks"]
        row[arm + "_finish_ms"] = r["finish_ms"]
        row[arm + "_gain_ms"] = study.gain(r)
    row["refined_vs_once_ms"] = study.gain(refined) - study.gain(once)
    row["refined_vs_standard_ms"] = study.gain(refined) - study.gain(standard)
    row["once_vs_standard_ms"] = study.gain(once) - study.gain(standard)
    return row


def describe(rows):
    out = {
        "opportunities": len(rows),
        "changed": sum(r["changed"] for r in rows),
        "tied": sum(r["tied_for_best"] for r in rows),
        "wins_in_common": sum(r["once_vs_standard_ms"] > 0 and r["refined_vs_standard_ms"] > 0 for r in rows),
        "different_finish_or_failure": sum(r["refined_finish_ms"] != r["once_finish_ms"] for r in rows),
        "different_retained_time": sum(r["refined_vs_once_ms"] != 0 for r in rows),
    }
    for arm in ("standard", "once", "refined"):
        out[arm] = dict(
            finished=sum(r[arm + "_finish_ms"] is not None for r in rows),
            improved=sum(r[arm + "_gain_ms"] > 0 for r in rows),
            saved_ms=sum(r[arm + "_gain_ms"] for r in rows),
            steps=sum(r[arm + "_ticks"] for r in rows),
        )
    for comparison in ("once_vs_standard", "refined_vs_once", "refined_vs_standard"):
        data = [r[comparison + "_ms"] for r in rows]
        out[comparison] = dict(**study.counts(data), mean_ms=sum(data) / len(rows) if rows else None)
    return out


def compile_summary(rows, runs, verified):
    assert len(rows) == 200 and len(runs) == 89
    assert len(set(map(key, rows))) == 200
    changed = [r for r in rows if r["changed"]]
    equal = [r for r in rows if not r["changed"]]
    assert len(changed) == 84 and len(equal) == 116
    assert sum(r["once_vs_standard_ms"] for r in changed) == 116
    assert sum(r["once_vs_standard_ms"] for r in equal) == -22
    assert sum(r["once_vs_standard_ms"] > 0 for r in changed) == 9
    assert all(r["refined_vs_once_ms"] == 0 for r in equal)
    assert verified == sum(r["verified"] is True for r in runs)
    panel = describe(rows)
    assert panel["standard"]["finished"] == 178 and panel["once"]["finished"] == 135
    assert panel["once"]["improved"] == panel["once_vs_standard"]["wins"] == 14
    assert panel["standard"]["improved"] == 10
    assert panel["once_vs_standard"]["sum_ms"] == 94
    assert panel["refined_vs_standard"]["sum_ms"] == panel["refined_vs_once"]["sum_ms"] + 94
    return dict(
        all=panel,
        changed=describe(changed),
        unchanged=describe(equal),
        changed_from_tie=describe([r for r in changed if r["tied_for_best"]]),
        changed_from_unique=describe([r for r in changed if not r["tied_for_best"]]),
        tracks={t: describe([r for r in rows if r["track"] == t]) for t in study.DEV},
        work=dict(
            actual_steps=sum(r["ticks"] for r in runs),
            repeated_steps=sum(r["ticks"] for r in runs if not r["selected"]["changed"]),
            actual_runs=len(runs),
            verified=verified,
            repeated=[list(key(r)) for r in runs if not r["selected"]["changed"]],
        ),
    )


def results():
    data = study.read(study.OUT / "refined.json")
    verify_sources(data)
    runs = {key(r): r for r in data["rows"]}
    assert len(runs) == len(data["rows"]) == 89
    controls = study.read(study.OUT / "development.json")["rows"]
    standard = {key(r): r for r in controls if r["scheme"] == "standard"}
    once = {key(r): r for r in controls if r["scheme"] == "once"}
    measured = {key(r): r for r in study.read(study.OUT / "splits.json")["rows"]}
    timing = {key(r): r for r in study.read(study.OUT / "timing.json")["rows"]}
    jobs = list(product(study.DEV, study.SEEDS, range(8)))
    assert set(standard) == set(once) == set(jobs)
    chosen = {k: original_choice(once[k], measured[k], timing[k]) for k in jobs}
    changed = {k for k, (value, _) in chosen.items() if value["changed"]}
    repeat = {min(k for k in jobs if k[0] == tr and k not in changed) for tr in study.DEV}
    assert set(runs) == changed | repeat
    assert Counter(k[0] for k in repeat) == Counter(study.DEV)
    pairs = []
    for k in jobs:
        original = once[k]
        choice, tied = chosen[k]
        if k in runs:
            verify_rerun(runs[k], original, choice)
        refined = runs[k] if k in changed else original
        pairs.append(paired(standard[k], original, refined, choice["changed"], tied))
    result = compile_summary(pairs, list(runs.values()), data["verified"])
    return {
        study.OUT / "refined_cases.csv": study.csv_bytes(pairs),
        study.OUT / "refined_summary.json": study.json_bytes(result),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for path, data in results().items():
        if args.write:
            path.write_bytes(data)
        assert path.read_bytes() == data, path
    print("Verified the corrected ranking, 84 substitutions, five repeats and all 200 retained comparisons.")
