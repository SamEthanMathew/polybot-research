"""Tables for the extensions after internal review, derived from the reduced ledgers."""

import csv

if __package__:
    from . import acg_exchange as x
    from .acg_exchange_extensions import STAGES
else:
    import acg_exchange as x
    from acg_exchange_extensions import STAGES


s = x.s
TRACKS = [(t, t.replace("-", "~").title()) for t in s.DEV]
ALL = [*TRACKS, ("standard", "A receives"), ("once", "B receives"), ("all", "All")]
MOMENTS = (("0", "Immediate"), ("3", "After 3 s"))


def read(filename):
    return s.read(x.OUT / (filename + ".json"))


def cases(filename):
    with (x.OUT / (filename + ".csv")).open() as f:
        return list(csv.DictReader(f))


def value(name, v):
    return "\\newcommand{\\" + name + "}{" + str(v) + "}\n"


def quartiles(row, digits=2):
    return [f"{row[q]:.{digits}f}" for q in ["q25", "median", "q75"]]


def ratio(a, b):
    return f"{a}/{b}"


def diff(r):
    return ratio(r["first_only"], r["second_only"])


def gains(d):
    return "/".join(str(d[k]) for k in ("wins", "ties", "losses"))


def example(macro):
    first = min(x.release.source()[0])
    assert first == ("desert-1", 7, 0)
    records = {
        (r["receiver"], int(r["seconds"]), r["assignment"]): r
        for r in cases("release_runs")
        if (r["track"], int(r["seed"]), int(r["worker"])) == first
    }
    assert len(records) == 14

    def timing(r):
        if r["finish_ms"]:
            return f"{int(r['finish_ms']) / 1000:.3f}"
        return {"limit": "Limit", "no_candidate": "Empty"}[r["terminal"]]

    rows = []
    for arm, title in (("once", "Once"), ("standard", "Standard")):
        if rows:
            rows.append(None)
        for h in x.DURATIONS:
            own, partner = (records[arm, h, m] for m in ("own", "exchange"))
            assert own["stream"] == partner["stream"] and int(own["b"]) == int(partner["b"]) == 1000
            rows.append(
                [
                    title,
                    f"{h + 1} s",
                    timing(own),
                    timing(partner),
                    f"{float(partner['donor_distance_m']):.3f}",
                    f"{float(partner['donor_heading_deg']):.3f}",
                    ratio(f"{int(own['steps']) / 1e6:.2f}", f"{int(partner['steps']) / 1e6:.2f}"),
                ]
            )
    return macro("workedTable", ["Prefix", "Handoff", "Own (s)", "Other (s)", "Metres", "Degrees", "Steps (M)"], rows)


def dynamics(macro):
    study = read("cut_summary")
    data = study["opening"]
    rows = []
    for label, k in (
        ("Standard speed", "speed_a"),
        ("Once speed", "speed_b"),
        ("Absolute speed difference", "speed_gap"),
        ("Standard, last 10 ms", "fd_speed_a"),
        ("Once, last 10 ms", "fd_speed_b"),
        ("Distance between velocity estimates", "fd_gap"),
    ):
        rows.append([label, *quartiles(data[k], 4)])
    text = macro("speedTable", ["Speed or difference (m/s)", "Lower quartile", "Median", "Upper quartile"], rows)
    text += value("contactMatches", data["same_contacts"]) + value("allContact", data["ground_all"])
    rows, contrasts = [], []
    for h in ("1", "3", "8"):
        r = study["differences"][h]
        rows.append([h + " s", r["zero"], r["minimum"], *quartiles(r), r["maximum"]])
        assert r["at_most_median"]["pair"]["n"] + r["above_median"]["pair"]["n"] == 244
        for tag, name in [("at_most_median", "Lower"), ("above_median", "Upper")]:
            a = r[tag]["pair"]
            contrasts.append(
                [
                    h + " s",
                    name,
                    a["n"],
                    a["both"],
                    a["first_only"],
                    a["second_only"],
                    a["neither"],
                    f"{a['difference_pp']:.1f}",
                ]
            )
    text += macro("maskTable", ["Interval", "Zeros", "Minimum", "Q1", "Median", "Q3", "Maximum"], rows)
    return text + macro(
        "splitTable", ["Interval", "Group", "Cases", "Both", "Own only", "Other only", "Neither", "Gap (pp)"], contrasts
    )


def simple(macro):
    d = read("cut_summary")
    out, pairs = [], []
    for k, cut in zip(STAGES, ("Opening", "8 s left", "3 s left", "1 s left"), strict=True):
        v = d["controls"][k]
        if out:
            out.append(None)
        for name in ("exchange", "hold", "throttle"):
            r = v[name]
            out.append(
                [
                    cut if name == "exchange" else "",
                    name.title(),
                    r["finished"],
                    r["tighter"],
                    r["changed"],
                    r["changed_finish"],
                    r["faster"],
                    r["gained"],
                ]
            )
            if name != "exchange":
                a = v["exchange_vs_" + name]
                assert a["n"] == 244 and a["first"] == v["exchange"]["finished"] and a["second"] == r["finished"]
                pairs.append(
                    [
                        cut,
                        name.title(),
                        a["both"],
                        a["first_only"],
                        a["second_only"],
                        a["neither"],
                        f"{a['difference_pp']:.1f}",
                    ]
                )
    text = macro("simpleTable", ["Cut", "Action", "Finished", "Tight", "Changed", "Of these", "Faster", "A gain"], out)
    text += macro(
        "simplePairs", ["Cut", "Control", "Both", "Exchange only", "Control only", "Neither", "Gap (pp)"], pairs
    )
    return text + value("simpleSteps", f"{d['steps']:,}") + value("simpleSuccesses", f"{d['verified']:,}")


def failures(macro):
    d = read("handoff_summary")
    rows = []
    for h in ("1", "3", "8"):
        for key, name in [("near", "Near"), ("outside", "Outside"), ("expired", "Early")]:
            if key not in d[h]["groups"]:
                continue
            g = d[h]["groups"][key]
            c = g["pair"]
            rows.append(
                [
                    h + " s",
                    name,
                    c["n"],
                    c["both"],
                    c["first_only"],
                    c["second_only"],
                    c["neither"],
                    g["exchange"]["committed"],
                ]
            )
    text = macro(
        "handoffTable", ["Interval", "Group", "Cases", "Both", "Own only", "Other only", "Neither", "Acted"], rows
    )
    counts = read("stop_summary")
    rows = []
    for k, name in [*TRACKS, ("all", "All")]:
        r = d["8"][k]["exchange"]
        t = counts[k]
        assert t["early"] == r["deadline"] and t["pools"] == r["first_empty"]
        assert t["candidates"] == t["late"] and t["same_stop"] == t["pools"] == t["action"] + t["follow"]
        if k == "all":
            rows.append(None)
        lower, upper = t["min_ticks"], t["max_ticks"]
        rows.append(
            [
                name,
                r["deadline"],
                r["first_empty"],
                str(lower) if lower == upper else f"{lower}--{upper}",
                t["follow"],
                r["later_empty"],
                r["limit"],
                r["finish"],
            ]
        )
    text += macro("closeTable", ["Track", "Early", "First", "Tick offset", "Beyond", "Later", "Limit", "Finish"], rows)
    text += value("lookaheadCount", counts["all"]["follow"])
    text += value("stoppedChoices", f"{counts['all']['candidates']:,}")
    text += value("forensicSteps", f"{counts['all']['steps']:,}")
    immediate = []
    for h in ("1", "3", "8"):
        v = d[h]["all"]["exchange_vs_immediate"]
        assert v["second"] == 212
        immediate.append([h + " s", v["both"], v["first_only"], v["second_only"], v["neither"]])
    text += macro("freeTable", ["Interval", "Both", "Exchange only", "Immediate only", "Neither"], immediate)
    d = read("donor_summary")
    rows = []
    for h in ("1", "3", "8"):
        v = d[h]["near"]
        rows.append([h + " s", v["n"], *[v[k] for k in ("both", "first_only", "second_only", "neither")]])
    return text + macro("donorTable", ["Interval", "Near", "Both", "Donor only", "Other only", "Neither"], rows)


def prefixes(macro):
    weights = read("prefix_weights")
    rows = []
    for r in cases("standard_prefixes"):
        rows.append(
            [
                r["track"].replace("-", "~").title(),
                str(int(r["b"]) // 1000) + " s",
                r["pairs"],
                *[ratio(r["first_" + h], r["second_" + h]) for h in ("1", "3", "8")],
                f"{float(r['change_pp']):.1f}",
                f"{float(r['without_pp']):.1f}",
            ]
        )
    text = macro("prefixTable", ["Track", "Cut", "Pairs", "1 s", "3 s", "8 s", "Change", "Omit"], rows)
    return text + value("equalPrefixes", f"{weights['equal_prefix_pp']:.1f}")


def reference(macro):
    data = read("reference_lock_summary")
    rows = []
    for k, label in [*TRACKS, ("all", "All")]:
        if k == "all":
            rows.append(None)
        row = [label, data["1"][k]["n"]]
        for h in ("1", "3", "8"):
            v = data[h][k]
            assert v["n"] == data["1"][k]["n"]
            row.append(ratio(v["standard"], v["once"]))
        rows.append(row)
    text = macro("referenceTable", ["Track", "Pairs", "1 s A/B", "3 s A/B", "8 s A/B"], rows)
    v = data["both_different_8"]
    text += macro(
        "referenceSubsetTable",
        ["Interval", "Both", "Own only", "Borrowed only", "Neither"],
        [
            [name, *[r[k] for k in ("both", "first_only", "second_only", "neither")]]
            for name, r in (("3 s", v["three_seconds"]), ("8 s", v))
        ],
    )
    assert v["n"] == v["three_seconds"]["n"] == 96 and v["standard_matches_3"] == 47
    text += value("subgroupMatching", v["standard_matches_3"])
    d = read("donor_summary")["3"]
    rows = []
    for k, label in (("near_reference", "Reference"), ("near_changed", "Different")):
        q = d[k]
        rows.append([label, q["n"], *[q[j] for j in ("both", "first_only", "second_only", "neither")]])
    return text + macro(
        "donorReferenceTable", ["Donor window", "Cases", "Both", "Donor only", "Other prefix only", "Neither"], rows
    )


def deadlines(macro):
    d = read("deadline_summary")
    cells = []
    for h in ["3", "8"]:
        for arm, label in [("own", "Own"), ("exchange", "Other")]:
            z = d["all"][arm + "_" + h]
            p = z["pruned"]
            u = z["unpruned"]
            c = z["changed"]
            assert u["finished"] == c["completion"]["first"] and p["finished"] == c["completion"]["second"]
            cells.append(
                [
                    h + " s " + label,
                    p["finished"],
                    u["finished"],
                    diff(c["completion"]),
                    z["first_committed"],
                    ratio(p["sum_ms"], u["sum_ms"]),
                    gains(c["gain"]),
                    ratio(round(p["steps"] / 1e6), round(u["steps"] / 1e6)),
                ]
            )
    text = macro("cutoffTable", ["Playback", "Old", "New", "Only", "Acted", "Saved ms", "W/T/L", "Steps"], cells)
    bygroup = []
    for k, name in ALL:
        v = d[k]
        if k in ("standard", "all"):
            bygroup.append(None)
        bygroup.append(
            [
                name,
                v["new_3"]["n"],
                *[ratio(v["new_" + h]["first"], v["new_" + h]["second"]) for h in ["3", "8"]],
                *[f"{v['new_' + h]['difference_pp']:.1f}" for h in ["3", "8"]],
                f"{v['original_change_pp']:.1f}",
                f"{v['new_change_pp']:.1f}",
            ]
        )
    text += macro(
        "noCutoffTable", ["Group", "Cases", "3 s", "8 s", "$D(3)$", "$D(8)$", "Old change", "New change"], bygroup
    )
    special = []
    for cat, label in [
        ("deadline", "Early"),
        ("first_empty", "First pool"),
        ("later_empty", "Later pool"),
        ("limit", "Final limit"),
        ("finish", "Finish"),
    ]:
        v = d["by_previous"][cat]
        stages = v["stops"]
        special.append(
            [
                label,
                v["n"],
                v["first_committed"],
                stages.get("first_empty", 0),
                stages.get("later_empty", 0),
                stages.get("limit", 0),
                v["unpruned"]["finished"],
                v["unpruned"]["improvements"],
            ]
        )
        assert not stages.get("deadline", 0)
    text += macro(
        "stopChangeTable", ["Old result", "Cases", "Acted", "First", "Later", "Limit", "Finish", "A gain"], special
    )
    return text + value("sensitivityWork", f"{d['total_steps']:,}")


def timing(macro):
    d = read("timing_control_summary")
    text = ""
    for h, name in [("0", "clockNowTable"), ("3", "clockWaitTable")]:
        rows = []
        for k, label in ALL:
            if k in ("standard", "all"):
                rows.append(None)
            item = d[h][k]
            shift = item["clock_minus_base"]["completion"]
            partner = item["partner_minus_clock"]["completion"]
            assert shift["first"] == partner["second"]
            rows.append(
                [
                    label,
                    item["n"],
                    shift["second"],
                    shift["first"],
                    partner["first"],
                    diff(shift),
                    diff(partner),
                    f"{partner['difference_pp']:.1f}",
                    item["partner_minus_clock"]["gain"]["sum_ms"],
                ]
            )
        text += macro(name, ["Group", "Cases", "Base", "Clock", "Partner", "C/B", "P/C", "Gap", "Net ms"], rows)
    money = []
    for h, label in MOMENTS:
        v = d[h]["all"]
        c = v["arms"]["clock"]
        money.append(
            [
                label,
                c["improvements"],
                c["sum_ms"],
                f"{c['steps']:,}",
                gains(v["clock_minus_base"]["gain"]),
                gains(v["partner_minus_clock"]["gain"]),
            ]
        )
    text += macro("timingGainTable", ["Release", "Gains", "Saved ms", "Steps", "C vs B", "P vs C"], money)
    return text


def selection(macro):
    d = read("pool_summary")
    compare = read("timing_control_summary")
    rows = []
    for h, label in MOMENTS:
        if h == "3":
            rows.append(None)
        for key, name in [("base", "Base"), ("clock", "Clock"), ("both", "Both"), ("mutated", "Both and edited")]:
            v = d[h]["all"][key]
            delay = v["median_delay_s"]
            rows.append(
                [
                    label if key == "base" else "",
                    name,
                    v["first"],
                    v["ever"],
                    "---" if delay is None else f"{delay:g}",
                    v["total"],
                ]
            )
    text = macro("selectionTable", ["Release", "Absent from", "First", "Ever", "Delay (s)", "Actions"], rows)
    offers = read("offer_summary")
    stats = []
    for h, label in MOMENTS:
        for k, _ in ALL:
            assert d[h][k]["both"]["ever"] == compare[h][k]["partner_only"]
            assert d[h][k]["both"]["first"] == offers[h][k]["chosen"]
        q = offers[h]["all"]
        stats.append(
            [
                label,
                q["n"],
                q["offered"],
                q["viable"],
                q["preferred_to_aligned"],
                q["shared_minimum"],
                q["exclusive_minimum"],
                q["chosen"],
            ]
        )
    text += macro("offerTable", ["Release", "Cases", "Offered", "Finite", "Better", "Tied", "Best", "Chosen"], stats)
    text += value("workOffers", f"{sum(offers[h]['all']['steps'] for h, _ in MOMENTS):,}")
    match = []
    for h, label in MOMENTS:
        v = compare[h]["same_suffix"]
        assert v["n"] == 19 and v["identical_pool"] == 19 and v["partner_only"] == 0
        p = d[h]["same_suffix"]
        assert p["base"]["ever"] == 19 and p["clock"]["ever"] == 0
        match.append(
            [
                label,
                v["n"],
                *[v["arms"][key]["finished"] for key in ("base", "clock", "partner")],
                diff(v["clock_minus_base"]["completion"]),
                v["clock_minus_base"]["gain"]["sum_ms"],
            ]
        )
    text += macro("sourceChecks", ["Release", "Cases", "Base", "Clock", "Partner", "C/B only", "C minus B (ms)"], match)
    for k, tag in [("decisions", "poolsVisited"), ("steps", "rebuildSteps")]:
        text += value(tag, f"{sum(d[h]['all'][k] for h, _ in MOMENTS):,}")
    return text
