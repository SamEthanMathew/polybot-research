"""Numerical audit of the December 24 work. No simulation or private files required."""

import argparse
import csv
import hashlib
import io
import itertools
import json
from pathlib import Path
from statistics import mean, median

D = Path("results/research/acg-dec24")
PARENT = Path("results/research/acg-extension")
DOC = Path("docs/paper/acg2027/dec24")
SIM = Path("tools/polysim")
ARMS = ["standard", "relaxed", "forced", "random"]
POLICIES = ["matched", "aligned", "replan"]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def gain(t, base):
    return max(0, base - t) if t is not None else 0


def wtl(values):
    return [sum(x > 0 for x in values), sum(x == 0 for x in values), sum(x < 0 for x in values)]


def signflip(totals):
    observed = abs(sum(totals))
    return sum(
        abs(sum(a * b for a, b in zip(totals, signs, strict=True))) >= observed
        for signs in itertools.product([-1, 1], repeat=len(totals))
    ) / 2 ** len(totals)


def transfer():
    with (PARENT / "transfer_pairs.csv").open() as f:
        pairs = [{k: v if k == "track" else int(v) for k, v in r.items()} for r in csv.DictReader(f)]
    tracks = sorted({x["track"] for x in pairs})
    assert len(pairs) == 55 and len(tracks) == 11
    out, totals = [], []
    for name in tracks:
        part = [x for x in pairs if x["track"] == name]
        assert {x["rep"] for x in part} == set(range(5))
        vals = [x["difference_ms"] for x in part]
        assert vals == [x["standard_ms"] - x["relaxed_ms"] for x in part]
        totals.append(sum(vals))
        gap = part[0]["demonstrated_gap_ms"]
        out.append(
            dict(
                track=name,
                mean_ms=mean(vals),
                median_ms=median(vals),
                wtl=wtl(vals),
                gap_ms=gap,
                best_standard=max(x["standard_gain_ms"] for x in part),
                best_relaxed=max(x["relaxed_gain_ms"] for x in part),
                beyond_gap=sum(x["relaxed_gain_ms"] > gap for x in part),
            )
        )
    for i, row in enumerate(out):
        other = totals[:i] + totals[i + 1 :]
        row.update(loo_signflip=signflip(other), loo_mean=mean(other) / 5)
    assert signflip(totals) == 0.03125 and sum(totals) == 1011
    return pairs, out


def swap_counts(rows, donor):
    available = [(x[donor], x["base_ms"]) for x in rows if x[donor]]
    better = [(d, t) for d, t in available if d["self"] < t]
    changed = [(d, t) for d, t in available if d["changed"]]
    return dict(
        available=len(available),
        transferred=sum(d["cross"] is not None for d, t in available),
        gained=sum(gain(d["cross"], t) > 0 for d, t in available),
        own_gain_count=len(better),
        improved_transferred=sum(d["cross"] is not None for d, t in better),
        improved_gained=sum(gain(d["cross"], t) > 0 for d, t in better),
        own_ms=sum(gain(d["self"], t) for d, t in available),
        transferred_ms=sum(gain(d["cross"], t) for d, t in available),
        changed=len(changed),
        changed_finish=sum(d["cross"] is not None for d, t in changed),
        changed_gain=sum(gain(d["cross"], t) > 0 for d, t in changed),
    )


def swaps():
    data = [json.loads(p.read_text()) for p in sorted(D.glob("swap-*.json"))]
    assert len(data) == 5
    rows, choices, table = [], [], []
    for r in data:
        assert r["sources"]["script"] == digest(SIM / "acg_swap.mjs")
        assert r["sources"]["plan"] == digest(DOC / "swap-plan.md")
        assert len(r["cases"]) == 40 and len(r["choices"]) == 80
        for x in r["cases"]:
            assert x["prefix"][0] != x["prefix"][1] and x["base"]["self"] == r["T"]
            assert (x["same_suffix"] is None) == (not (x["standard"] and x["once"]))
            rows.append(dict(track=r["name"], base_ms=r["T"], **x))
        choices.extend(dict(track=r["name"], **c) for c in r["choices"])
    paired = [x for x in rows if x["once"] and x["standard"]]
    for name in [r["name"] for r in data] + ["All", "Both available"]:
        part = paired if name == "Both available" else [x for x in rows if name == "All" or x["track"] == name]
        for donor in ("standard", "once", "base"):
            table.append(dict(track=name, donor=donor, **swap_counts(part, donor)))
    assert len(rows) == len(set((x["track"], x["seed"], x["worker"]) for x in rows)) == 200
    summary = dict(
        ticks=sum(x["ticks"] for x in data),
        both=len(paired),
        equal_suffix=sum(bool(x["same_suffix"]) for x in paired),
        both_cross=sum(all(x[d]["cross"] is not None for d in ("standard", "once")) for x in paired),
        unique_prefixes=[len({(x["track"], x["b"], x["prefix"][i]) for x in rows}) for i in (0, 1)],
        paired_median_m=median(x["position"] for x in paired),
        paired_median_heading=median(x["heading"] for x in paired),
        median_distance_m=median(x["position"] for x in rows),
        median_heading_deg=median(x["heading"] for x in rows),
    )
    for n, part in [(400, choices), (200, [x for x in choices if x["worker"] < 8])]:
        assert len(part) == n
        summary[str(n)] = dict(
            forced_agreements=sum(x["once"] == x["forced"] for x in part),
            uniform_expected=sum(1 / x["n"] for x in part),
            median_eligible=median(x["n"] for x in part),
            unedited=sum(x["standard"] == 0 for x in part),
        )
    return summary, table


def horizon_summary(rows, track, h, policy):
    part = [x for x in rows if (track == "All" or x["track"] == track) and x["h"] == h]

    def result(x):
        return x[policy]["time"] if x[policy] else None

    def improved(x):
        return gain(result(x), x["T"]) > 0

    winners = [x for x in part if improved(x)]
    distinct = {}
    for x in part:
        key = x["track"], x["prefix"]
        assert distinct.setdefault(key, result(x)) == result(x)
    return dict(
        track=track,
        h=h,
        policy=policy,
        n=len(part),
        changed_prefix=sum(x["changed"] for x in part),
        matches=sum(x["u"] is not None for x in part),
        optimistic=sum(x["score"] is not None and x["score"] < x["T"] for x in part),
        finishes=sum(result(x) is not None for x in part),
        gains=len(winners),
        changed_suffix_gains=sum(x[policy]["diff"] > 0 for x in winners),
        distinct=len(distinct),
        distinct_gains=len({(x["track"], x["prefix"]) for x in winners}),
    )


def pool_table(r, p):
    base, h = r["T"], p["h"]
    choices = p["choices"]
    candidates = p["candidates"]
    assert sum(x["count"] for x in candidates) == 129
    assert p["seed"] == 240000000 + r["index"] * 100 + 10 * (h == 12000) + p["rep"]
    assert len(candidates) == len({x["i"] for x in candidates})
    lookup = {x["i"]: x for x in candidates}
    eligible = [x for x in candidates if x["gate"] and x["i"]]
    finite = [x for x in candidates if x["standard"] is not None]
    for arm in ("standard", "relaxed"):
        assert min(finite, key=lambda x: x[arm])["i"] == choices[arm]
    active = p["active"]
    assert active == (lookup[choices["relaxed"]] in eligible)
    if active:
        assert choices["forced"] == min(eligible, key=lambda x: x["standard"])["i"]
        assert lookup[choices["random"]] in eligible
    else:
        assert choices["random"] == choices["forced"] == choices["relaxed"]
    assert lookup[0]["matched"] == lookup[0]["aligned"] == base
    for pol in POLICIES:
        row = dict(
            track=r["name"],
            h=h,
            rep=p["rep"],
            policy=pol,
            active=active,
            distinct=len(candidates),
            finite=len(finite),
            eligible=len(eligible),
        )
        for arm in ARMS:
            i = choices[arm]
            result = p["replans"][str(i)]["time"] if pol == "replan" else lookup[i][pol]
            row.update({arm + "_i": i, arm + "_finish": result, arm + "_gain": gain(result, base)})
        if pol != "replan":
            support = eligible if active else [lookup[choices["relaxed"]]]
            row.update(
                uniform_mean=mean(gain(x[pol], base) for x in support),
                uniform_gain_rate=mean(gain(x[pol], base) > 0 for x in support),
                oracle=max(gain(x[pol], base) for x in candidates),
            )
        else:
            row.update(uniform_mean=None, uniform_gain_rate=None, oracle=None)
        yield row


def pool_summary(rows, h, pol):
    part = [r for r in rows if r["h"] == h and r["policy"] == pol]
    assert len(part) == 22
    out = dict(
        n=len(part),
        active=sum(x["active"] for x in part),
        alternatives=sum(x["active"] and x["eligible"] > 1 for x in part),
        different_forced=sum(x["relaxed_i"] != x["forced_i"] for x in part),
        distinct=sum(x["distinct"] for x in part),
        finite=sum(x["finite"] for x in part),
    )
    for arm in ARMS + (["uniform", "oracle"] if pol != "replan" else []):
        key = {"uniform": "uniform_mean", "oracle": "oracle"}.get(arm, arm + "_gain")
        gains = [x[key] for x in part]
        out[arm] = dict(
            mean_ms=mean(gains),
            total_ms=sum(gains),
            gains=sum(x["uniform_gain_rate"] for x in part) if arm == "uniform" else sum(v > 0 for v in gains),
            relaxed_wtl=wtl([x["relaxed_gain"] - x[key] for x in part]),
        )
        if arm in ARMS:
            out[arm]["finished"] = sum(x[arm + "_finish"] is not None for x in part)
    return out


def challenges(pairs):
    rows, table, pools = [], [], []
    ticks = verified = 0
    names = sorted({x["track"] for x in pairs})
    for i, name in enumerate(names):
        r = json.loads((D / (name + ".json")).read_text())
        assert r["name"] == name and r["index"] == i and len(r["pools"]) == 4
        assert r["sources"]["script"] == digest(SIM / "acg_challenge.mjs")
        assert r["sources"]["design"] == digest(DOC / "plan.md") and r["sources"]["control"] == digest(
            DOC / "replan.md"
        )
        expected = {
            f"{name}-{x['rep']}-{a}": x[a + "_ms"]
            for x in pairs
            for a in ("standard", "relaxed")
            if x["track"] == name and x[a + "_gain_ms"] > 0
        }
        expected["base"] = r["T"]
        assert len(r["cases"]) == 2 * len(expected)
        assert {(x["id"], x["h"]) for x in r["cases"]} == set(itertools.product(expected, [2000, 8000]))
        for x in r["cases"]:
            assert x["own"] == expected[x["id"]]
            if x["id"] == "base":
                assert all(x[k] == {"diff": 0, "time": r["T"]} for k in ("matched", "aligned", "clock"))
            else:
                rows.append(dict(track=name, T=r["T"], **x))
        cost = r["horizonTicks"]
        for p in r["pools"]:
            cost += p["ticks"] + sum(v["ticks"] for v in p["replans"].values())
            pools.extend(pool_table(r, p))
        assert cost == r["ticks"]
        ticks += cost
        verified += r["verified"]
    assert len(rows) == 94
    for name, h, policy in itertools.product(names + ["All"], [2000, 8000], ["matched", "clock", "aligned"]):
        table.append(horizon_summary(rows, name, h, policy))
    both = []
    for job in sorted({x["id"] for x in rows}):
        a, b = sorted([x for x in rows if x["id"] == job], key=lambda x: x["h"])
        if a["matched"] and b["matched"]:
            both.append(int(gain(a["matched"]["time"], a["T"]) > 0) - int(gain(b["matched"]["time"], b["T"]) > 0))
    out = dict(ticks=ticks, verified=verified, paired_horizon_wtl=wtl(both))
    for h, pol in itertools.product([6000, 12000], POLICIES):
        out[f"{h}_{pol}"] = pool_summary(pools, h, pol)
    return out, table, pools


def copies():
    """Count exact incumbent reproductions using control hashes at each pass."""
    starts = json.loads((D / "start_hashes.json").read_text())
    data = json.loads((PARENT / "transfer.json").read_text())
    rows = []
    for j in data["rows"]:
        ref = starts[j["track"]]
        t = j["base_ms"]
        out = dict(
            track=j["track"],
            rep=j["rep"],
            arm=j["scheme"],
            completed=0,
            interrupted=0,
            failed=0,
            slower=0,
            tied=0,
            copy=0,
            improved=0,
        )
        for p in j["passes"]:
            assert p["ref_ms"] == t
            if p["interrupted"]:
                out["interrupted"] += 1
                continue
            out["completed"] += 1
            f = p["finish_ms"]
            if f is None:
                out["failed"] += 1
            elif f > t:
                out["slower"] += 1
            elif f == t:
                out["copy" if p["input_sha256"] == ref else "tied"] += 1
            else:
                out["improved"] += 1
                t, ref = f, p["input_sha256"]
            assert p["retained_ms"] == t
        assert j["finish_ms"] == t and j["input_sha256"] == ref
        assert out["completed"] == sum(out[k] for k in ("failed", "slower", "tied", "copy", "improved"))
        rows.append(out)
    assert len(rows) == 110
    return rows


def divergence():
    data = [json.loads(p.read_bytes()) for p in sorted(D.glob("distance-*.json"))]
    assert len(data) == 5
    donors = []
    for r in data:
        assert r["script"] == digest(SIM / "acg_divergence.mjs")
        assert r["plan"] == digest(DOC / "divergence-plan.md")
        swaps = json.loads((D / ("swap-" + r["name"] + ".json")).read_text())
        index = {
            (x["seed"], x["worker"], donor): x for x in swaps["cases"] for donor in ("standard", "once") if x[donor]
        }
        steps = 0
        for d in r["results"]:
            x = index.pop((d["seed"], d["worker"], d["donor"]))
            assert d["prefix"] == x["prefix"]
            steps += 2 * (8000 + x["b"])
            assert [s["elapsed"] for s in d["samples"]] == [0, 1000, 3000, 5000, 8000]
            assert d["samples"][0]["d"] == x["position"] and d["samples"][0]["angle"] == x["heading"]
            donors.append(dict(**d, track=r["name"], changed=x[d["donor"]]["changed"]))
        assert not index and steps == r["ticks"]
    assert len(donors) == 313
    table = []
    for group in ["all", "changed", "standard", "once"] + [x["name"] for x in data]:
        part = [
            x
            for x in donors
            if group == "all" or (group == "changed" and x["changed"]) or x["donor"] == group or x["track"] == group
        ]
        for i, t in enumerate([0, 1000, 3000, 5000, 8000]):
            samples = [x["samples"][i] for x in part]
            table.append(
                dict(
                    group=group,
                    elapsed_ms=t,
                    n=len(part),
                    median_m=median(x["d"] for x in samples) if samples else None,
                    near=sum(x["d"] <= 2 and x["angle"] <= 30 for x in samples),
                    donor_cp_by_8s=sum(x["cp"][int(x["donor"] == "once")] is not None for x in part),
                    cross_cp_by_8s=sum(x["cp"][int(x["donor"] == "standard")] is not None for x in part),
                )
            )
    return table


def checks():
    records = [json.loads(p.read_bytes()) for p in sorted(D.glob("check-*.json"))]
    assert len(records) == 10
    items = []
    for r in records:
        assert r["script"] == digest(SIM / "acg_exchange_check.mjs")
        assert r["plan"] == digest(DOC / "retime-plan.md")
        for x in r["results"]:
            items.append(dict(track=r["name"], base=r["T"], **x))
    expected = {
        (s["name"], x["seed"], x["worker"], k)
        for path in D.glob("swap-*.json")
        for s in [json.loads(path.read_bytes())]
        for x in s["cases"]
        if x["standard"] and x["once"]
        for k in ("standard", "once")
    }
    assert {(x["track"], x["seed"], x["worker"], x["donor"]) for x in items} == expected
    assert len(items) == len(expected) == 244
    return dict(
        ticks=sum(x["ticks"] for x in records),
        changed_tick=sum(x["b"] != x["u"] for x in items),
        distinct=len({(x["track"], x["b"], x["key"]) for x in items}),
        outcomes={
            k: dict(
                changed=sum(x[k]["changed"] for x in items),
                finishes=sum(x[k]["time"] is not None for x in items),
                gains=sum(gain(x[k]["time"], x["base"]) > 0 for x in items),
            )
            for k in ["clock", "match", "aligned"]
        },
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    pairs, sensitivity = transfer()
    swap, transfers = swaps()
    fresh, horizons, pools = challenges(pairs)
    output = {
        "summary.json": json.dumps(dict(swap=swap, fresh=fresh, retiming=checks()), indent=2, sort_keys=True) + "\n"
    }
    for title, rows in [
        ("transfer_sensitivity", sensitivity),
        ("swaps", transfers),
        ("horizons", horizons),
        ("pools", pools),
        ("copying", copies()),
        ("separation", divergence()),
    ]:
        f = io.StringIO()
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        output[title + ".csv"] = f.getvalue()
    for path, data in output.items():
        if args.write:
            (D / path).write_text(data)
        assert (D / path).read_text() == data, path
    print("Reproduced 55 pairs, 400 decisions, 200 exchanges, 47 improved laps and 44 fresh pools.")


if __name__ == "__main__":
    main()
