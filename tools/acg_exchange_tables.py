"""Editable LNCS tables for the matched continuation studies."""

import argparse
from statistics import median

if __package__:
    from . import acg_exchange as x
    from .acg_exchange_extensions import STAGES
else:
    import acg_exchange as x
    from acg_exchange_extensions import STAGES

FOLDER = x.release.PLAN.parent / "tables"


def table(headers, rows):
    n = len(headers)
    lines = [
        r"% Recalculated by tools/acg_exchange_tables.py",
        r"\centering\small",
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}l" + "r" * (n - 1) + r"@{}}",
        r"\toprule",
        " & ".join(headers) + r" \\",
        r"\midrule",
    ]
    for row in rows:
        assert len(row) == n
        lines.append(" & ".join(map(str, row)) + r" \\")
    return ("\n".join([*lines, r"\bottomrule", r"\end{tabular*}"]) + "\n").encode()


def late():
    data = x.s.read(x.OUT / "late_summary.json")["all"]
    controls = x.s.read(x.OUT / "cut_summary.json")["controls"]
    rows = []
    for stage in STAGES:
        r = data[stage]
        assert r["n"] == 244 and r["finishes"] == r["unchanged"] + r["changed_finishes"]
        pair = r["pair_counts"]
        assert sum(pair.values()) == 122 and pair["1"] + 2 * pair["2"] == r["finishes"]
        label = r"$b$" if stage == "opening" else "$T-" + stage[-1] + r"$\,s"
        assert r["near_finishes"] + r["far_finishes"] == r["finishes"]
        assert r["n"] == r["changed"] and r["same_checkpoint"] == 122
        assert r["changed_gains"] == r["retained"] and r["original_gains"] == 22
        raw = controls[stage]
        assert raw["exchange"]["finished"] == r["finishes"]
        assert raw["exchange"]["changed_finish"] == r["changed_finishes"]
        assert raw["exchange"]["gained"] == r["retained"]
        n_near = r["near"] * 2
        rows.append(
            [
                label,
                f"{100 * r['distance_m']['median']:.2f}",
                r["finishes"],
                f"{r['near_finishes']}/{n_near}" if n_near else "---",
                f"{r['far_finishes']}/{244 - n_near}" if n_near < 244 else "---",
                r["retained"],
                raw["hold"]["finished"],
                raw["throttle"]["finished"],
            ]
        )
    return table(["Cut", "Dist. (cm)", "Cross", "Near", "Other", "Kept", "Hold", "Throttle"], rows)


def departure():
    result = x.s.read(x.OUT / "departure_summary.json")
    all_cases = result["all"]
    assert all_cases["n"] == 200
    rows = []
    for arm in (*x.ARMS, *x.departure.ARMS):
        a = all_cases["arms"][arm]
        contrasts = all_cases["once_minus"].get(arm)
        if contrasts:
            assert 200 == sum(contrasts[k] for k in ["wins", "ties", "losses"])
            pair = "/".join(str(contrasts[k]) for k in ["wins", "ties", "losses"])
        else:
            pair = "---"
        assert a["sum_ms"] == sum(result[t]["arms"][arm]["sum_ms"] for t in x.s.DEV)
        rows.append([arm.title(), a["finishes"], a["improvements"], a["sum_ms"], f"{a['mean_ms']:.2f}", pair])
    return table(["Choice", "Finished", "Improved", "Total (ms)", "Mean (ms)", "Once W/T/L"], rows)


def release():
    data = x.s.read(x.OUT / "release_summary.json")
    rows = []
    for h in ("1", "3", "8"):
        t = data["overall"][h]
        assert t["n"] == 244
        a = data["cells"][f"own_{h}"]
        b = data["cells"][f"exchange_{h}"]
        assert t["first"] == a["finish"] == t["both"] + t["first_only"]
        assert t["second"] == b["finish"] == t["both"] + t["second_only"]
        rows.append(
            [
                h + r"\,s",
                t["both"],
                t["first_only"],
                t["second_only"],
                t["neither"],
                f"${t['difference_pp']:.1f}$",
                a["improvements"],
                b["improvements"],
            ]
        )
    return table(["$h$", "Both", "Own only", "Other only", "Neither", "$D(h)$", "Own", "Other"], rows)


def editing():
    rows = []
    estimates = x.s.read(x.OUT / "timing_control_summary.json")
    choices = x.s.read(x.OUT / "pool_summary.json")
    for h, phase, label in [("0", "immediate", "At $b$"), ("3", "editable", r"After 3\,s")]:
        initial = x.s.read(x.OUT / (phase + "_summary.json"))["all"]
        d = estimates[h]["all"]
        c = d["partner_minus_clock"]["completion"]
        assert c["n"] == c["both"] + c["first_only"] + c["second_only"] + c["neither"] == 244
        assert c["first"] == d["arms"]["partner"]["finished"] == initial["completion"]["first"]
        assert c["second"] == d["arms"]["clock"]["finished"]
        assert d["arms"]["base"]["finished"] == initial["completion"]["second"]
        assert choices[h]["all"]["base"]["ever"] == initial["runs_with"]["novel_applied"]
        counts = choices[h]["all"]["both"]
        assert counts["ever"] == d["partner_only"]
        rows.append(
            [
                label,
                d["arms"]["base"]["finished"],
                c["second"],
                c["first"],
                c["second_only"],
                c["first_only"],
                counts["first"],
                counts["ever"],
            ]
        )
    return table(["Release", "Base", "Clock", "Partner", "Clock only", "Partner only", "First", "Ever"], rows)


def cohorts():
    pairs, arms = x.release.source()
    meta = x.s.read(x.s.AUDIT / "replay.json")["tracks"]
    rows = []
    for t in x.s.DEV:
        paired = [r for k, r in pairs.items() if k[0] == t]
        initial = meta[t]["tas"][-1]["frames"]
        available = [sum(x.outcome(r) for k, r in arms.items() if k[0] == t and k[3] == j) for j in x.ARMS]
        rows.append(
            [
                t.title().replace("-", "~"),
                f"{initial / 1000:.3f}",
                *available,
                len(paired),
                f"{100 * median(r['position'] for r in paired):.2f}",
            ]
        )
    return table(["Track", "$T$ (s)", "Standard", "Once", "Both", "Dist. (cm)"], rows)


def main():
    tables = {"cohorts": cohorts, "late": late, "departure": departure, "release": release, "editing": editing}
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--only", choices=list(tables))
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for name, fn in tables.items():
        if args.only and name != args.only:
            continue
        dest = FOLDER / (name + ".tex")
        contents = fn()
        if args.write:
            dest.write_bytes(contents)
        else:
            assert dest.read_bytes() == contents, name
        print("Wrote" if args.write else "Reproduced", dest.name)


if __name__ == "__main__":
    main()
