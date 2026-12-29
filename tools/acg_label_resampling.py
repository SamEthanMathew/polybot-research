"""Recalculate the label bootstrap exactly using integer multiplicities and rational quantiles."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations, product
from statistics import mean

if __package__:
    from .acg_playback_transitions import DIGESTS, RECEIVERS, paired_data
    from .acg_report_io import (
        DOC,
        HISTORY,
        OUT,
        TEX,
        csv_text,
        emit,
        json_text,
        md_table,
        read,
        require,
        sha,
        tex_table,
    )
else:
    from acg_playback_transitions import DIGESTS, RECEIVERS, paired_data
    from acg_report_io import DOC, HISTORY, OUT, TEX, csv_text, emit, json_text, md_table, read, require, sha, tex_table

PLAN = DOC / "transitions/uncertainty-plan.md"
GEN = HISTORY.parent / "acg-extension/development.json"
INTERVAL = HISTORY / "release_summary.json"
RING = 2**32
STRIDE = 0x6D2B79F5


def bootstrap(groups, draws, probs=(Fraction(1, 40), Fraction(39, 40))):
    """A group is (signed outcome sum, positive count). Keep the actual weights of repeated group types."""
    frequency = Counter(groups)
    require(draws > 0 and frequency and all(n > 0 for _, n in frequency), "empty resampling unit")
    distribution = {(0, 0): 1}
    for _ in range(draws):
        current = defaultdict(int)
        for (x, n), ways in distribution.items():
            for (d, k), multiplicity in frequency.items():
                current[x + d, n + k] += ways * multiplicity
        distribution = current
    total = sum(frequency.values()) ** draws
    require(sum(distribution.values()) == total, "lost bootstrap mass")
    values = Counter()
    for (x, n), ways in distribution.items():
        values[Fraction(100 * x, n)] += ways
    quantiles = []
    for p in probs:
        require(0 < p <= 1, "probability outside (0,1]")
        cumulative = 0
        for value, count in sorted(values.items()):
            cumulative += count
            if cumulative * p.denominator >= total * p.numerator:
                quantiles.append(value)
                break
    return quantiles, dict(ordered_samples=str(total), joint_support=len(distribution), distinct_ratios=len(values))


def rng_audit():
    """With additive counter states, collisions are overlaps of circular integer intervals."""
    intervals = {}
    groups = defaultdict(set)
    for r in read(GEN)["rows"]:
        if r["scheme"] not in RECEIVERS:
            continue
        s = r["stream"]
        require(s == r["seed"] * 1000 + r["worker"], "generation label")
        groups["generation"].add(s)
        intervals[s] = max(intervals.get(s, 0), r["decisions"][-1]["draws"])
    for filename in ("release.json", "deadline.json"):
        for r in read(HISTORY / filename)["rows"]:
            if r["control"]:
                continue
            s = r["stream"]
            groups["recovery"].add(s)
            intervals[s] = max(intervals.get(s, 0), r["path"][-1]["draws"] if r["path"] else r["draws"])
    require(len(groups["generation"]) == 40 and len(groups["recovery"]) == 122, "unexpected number of streams")
    require(not groups["generation"] & groups["recovery"], "generation and recovery labels reused")
    require(all(0 < n < RING // 2 for n in intervals.values()), "counter wrap check failed")
    inverse = pow(STRIDE, -1, RING)
    collisions = []
    minimum = RING
    for a, b in combinations(sorted(intervals), 2):
        delta = ((b - a) * inverse) % RING
        minimum = min(minimum, delta, RING - delta)
        # Distance between the same ordinal draw on the two streams. Indexing from one cancels.
        overlap = max(0, min(intervals[b], intervals[a] - delta), min(intervals[a], intervals[b] - (RING - delta)))
        if overlap:
            collisions.append(dict(a=a, b=b, overlap=overlap))
    return dict(
        streams=len(intervals),
        max_draws=max(intervals.values()),
        minimum_start_distance=minimum,
        state_counter_overlaps=collisions,
    )


def calculate():
    require(sha(GEN) == "13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce", "unrecognised source")
    cases, history, _, _ = paired_data()
    fn = {
        "Label": lambda c: c[1:3],
        "Seed": lambda c: c[1],
        "Worker": lambda c: c[2],
        "Track": lambda c: c[0],
        "Standard prefix": lambda c: (
            c[0],
            history[c, 3000, "own"]["b"],
            history[(*c[:3], "standard"), 3000, "own"]["prefix_sha256"],
        ),
    }
    by = {g: defaultdict(list) for g in fn}
    total = 0
    for case in sorted(cases):
        v = sum(
            (1 if m == "own" else -1) * (1 if h == 8000 else -1) * (history[case, h, m]["terminal"] == "finish")
            for h, m in product((3000, 8000), ("own", "exchange"))
        )
        total += v
        for g, f in fn.items():
            by[g][f(case)].append(v)
    require(total == 123 and len(cases) == 244, "observed contrast changed")
    require(set(by["Label"]) == set(product(range(7, 12), range(8))), "missing label")
    sizes = {}
    for g, groups in by.items():
        deleted = [100 * (total - sum(d)) / (len(cases) - len(d)) for d in groups.values()]
        sizes[g] = dict(
            groups=len(groups),
            min_n=min(map(len, groups.values())),
            max_n=max(map(len, groups.values())),
            equal_weight_pp=mean(100 * sum(d) / len(d) for d in groups.values()),
            omit_one_min_pp=min(deleted),
            omit_one_max_pp=max(deleted),
        )
    require([d["groups"] for d in sizes.values()] == [40, 5, 8, 5, 7], "unexpected support")
    labels = [dict(seed=s, worker=w, receivers=len(d), numerator=sum(d)) for (s, w), d in sorted(by["Label"].items())]
    quantiles, info = bootstrap([(r["numerator"], r["receivers"]) for r in labels], 40)
    old = read(INTERVAL)["interval"]
    require(
        old["n_labels"] == 40
        and old["n_draws"] == 20000
        and old["seed"] == 0
        and old["observed"] == 100 * total / len(cases),
        "unexpected original estimator",
    )
    summary = dict(
        observed_pp=old["observed"],
        exact_percentile_pp=list(map(float, quantiles)),
        exact_rational_pp=list(map(str, quantiles)),
        monte_carlo=old,
        **info,
        weighting=sizes,
        random_streams=rng_audit(),
        sha256={**DIGESTS, "development.json": sha(GEN), "release_summary.json": sha(INTERVAL), "plan": sha(PLAN)},
    )
    return summary, labels


def verify(write=False):
    data, labels = calculate()
    fields = ["Unit", "Groups", "Min. cases", "Max. cases", "Equal weight", "Omit one, low", "High"]
    rows = [
        [
            g,
            d["groups"],
            d["min_n"],
            d["max_n"],
            *[f"{d[k]:.2f}" for k in ("equal_weight_pp", "omit_one_min_pp", "omit_one_max_pp")],
        ]
        for g, d in data["weighting"].items()
    ]
    lo, hi = data["exact_percentile_pp"]
    old_lo, old_hi = data["monte_carlo"]["percentile_95"]
    rng = data["random_streams"]
    overlaps = rng["state_counter_overlaps"]
    report = f"""# Exact calculation for the original 40 labels

This is a [post-hoc numerical check](uncertainty-plan.md). The weighted finish-gap change was
{data["observed_pp"]:.3f} percentage points. The original 20,000 draws (NumPy default generator,
seed 0) gave [{old_lo:.3f}, {old_hi:.3f}]. The discrete 2.5th and 97.5th percentiles with all
40 ordered draws enumerated by multiplicity are **[{lo:.3f}, {hi:.3f}]** points. This removes
Monte Carlo error in the conditional percentile calculation. It adds no independent evidence.

For each label i retain its signed total xᵢ and its number nᵢ of receiving cases, keeping both
directions and all qualifying layouts. Start with one way to obtain (0, 0). For each of 40 draws
add the count at every (x, n) to (x + xᵢ, n + nᵢ) for each of the 40 labels. There are
{data["joint_support"]:,} reachable final pairs, {data["distinct_ratios"]:,} distinct values
of 100x/n and exactly 40⁴⁰ equiprobable ordered samples. Use the smallest value attaining the
target cumulative probability. Numerators and denominators stay together until the last draw.

## Dependence and weighting

{md_table(fields, rows)}

Equal weight averages each group's rate change. Omission ranges delete each group in turn, then
pool the remaining receivers as in the main analysis. Each row regroups the same observations.
The analysis is conditional on five chosen tracks and two successful original runs. Neither the
interval nor the deletion check describes uncertainty on unobserved layouts or all starts.

## Shared pseudorandom draws

Standard and Once repeat each generation label across tracks. All original playback and cutoff
conditions for one pair share a recovery stream. For those specified uses we found {rng["streams"]}
distinct starting labels. The largest consumed index, including skipped draws, was
{rng["max_draws"]:,}. The smallest circular separation of starting positions was
{rng["minimum_start_distance"]:,} draws. Distinct intervals overlapping in the additive
Mulberry32 counter numbered {len(overlaps)}. We locate starts by multiplying by the inverse of
the odd increment modulo 2³². A counter-position comparison cannot establish independence of
outputs or comparability of tracks. Other experiments fall outside this scan.

[Label totals](../../../../results/research/acg-followup/transitions/labels.csv) ·
[Exact calculation](../../../../results/research/acg-followup/transitions/resampling.json)
"""
    emit(
        {
            OUT / "transitions/resampling.json": json_text(data),
            OUT / "transitions/labels.csv": csv_text(labels),
            DOC / "transitions/uncertainty.md": report,
            TEX / "label-sensitivity.tex": tex_table("lrrrrrr", fields, rows, True),
        },
        write,
    )
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    result = verify(p.parse_args().write)
    print(result["exact_percentile_pp"], result["joint_support"], result["random_streams"])
