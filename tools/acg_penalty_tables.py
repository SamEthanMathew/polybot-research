"""Generate the manuscript's same-row comparisons after independent numerical checks."""

import argparse

if __package__:
    from . import acg_penalty_analysis as study
else:
    import acg_penalty_analysis as study


def latex(lines):
    return (
        "% Derived by tools/acg_penalty_tables.py from the checked summaries.\n"
        + "\n".join([*lines, r"\bottomrule", r"\end{tabular*}"])
        + "\n"
    ).encode()


def record(c):
    return "/".join(str(c[k]) for k in ("wins", "ties", "losses"))


def passes(s):
    lines = [
        r"\centering\small",
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}lrrrrrrr@{}}",
        r"\toprule",
        r"& \multicolumn{4}{c}{All 80 streams per track} & \multicolumn{3}{c}{Matched subset of 40} \\",
        r"\cmidrule(lr){2-5}\cmidrule(l){6-8}",
        r"Track & Standard & Single & Relaxed & W/T/L & Standard & Once & W/T/L \\",
        r"\midrule",
    ]
    for name in [*study.DEV, "all"]:
        if name == "all":
            lines.append(r"\midrule")

        def section(key, row=name):
            return s[key] if row == "all" else s[key]["tracks"][row]

        full, isolated = section("continuous"), section("isolated")
        a = full["all"]["arms"]
        arms = [a["standard"], section("comparison_to_single")["all"]["arms"]["single"], a["relaxed"]]
        split = full["split"]["arms"]["relaxed"]["attempts"]
        split_once = isolated["split"]["arms"]["once"]["attempts"]
        assert split == s["shadow"][name]["first"]["n"]
        assert split_once <= split
        label = name.title().replace("-", "~")
        cells = [
            label,
            *(f"{arm['finishes']}/{arm['improved']}" for arm in arms),
            record(full["all"]),
            *(
                f"{arm['finishes']}/{arm['improved']}"
                for arm in (isolated["all"]["arms"]["repeat"], isolated["all"]["arms"]["once"])
            ),
            record(isolated["all"]),
        ]
        lines.append(" & ".join(cells) + r" \\")
    return latex(lines)


def held_out(s):
    tracks = study.stats.TRACKS
    assert [t.split("-")[0] for t in tracks] == ["desert"] * 4 + ["summer"] * 4 + ["winter"] * 3
    lines = [
        r"\centering\small",
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}l*{11}{r}@{}}",
        r"\toprule",
        r"& \multicolumn{4}{c}{Desert} & \multicolumn{4}{c}{Summer} & \multicolumn{3}{c}{Winter} \\",
        r"\cmidrule(lr){2-5}\cmidrule(lr){6-9}\cmidrule(l){10-12}",
        "Track & " + " & ".join(t.split("-")[1] for t in tracks) + r" \\",
        r"\midrule",
    ]
    rows = [s["tracks"][t] for t in tracks]
    for arm in study.ARMS:
        means = [f"{r['arms'][arm]['mean_gain_ms']:.1f}" for r in rows]
        lines.append(arm.title() + " & " + " & ".join(means) + r" \\")
    for row in rows:
        diff = row["arms"]["relaxed"]["sum_gain_ms"] - row["arms"]["standard"]["sum_gain_ms"]
        assert diff == sum(row["differences_ms"])
    effects = ["$" + format(r["mean_ms"], "+.1f") + "$" if r["mean_ms"] else "$0.0$" for r in rows]
    lines.append("Difference & " + " & ".join(effects) + r" \\")
    lines.append("W/T/L & " + " & ".join(record(r) for r in rows) + r" \\")
    return latex(lines)


def outputs(dev_only=False):
    folder = study.PAPER / "tables"
    files = {folder / "commitments.tex": passes(study.read(study.OUT / "development_summary.json"))}
    if not dev_only and study.read(study.OUT / "gate.json")["proceed"]:
        files[folder / "transfer.tex"] = held_out(study.read(study.OUT / "transfer_summary.json"))
    return files


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--dev-only", action="store_true")
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for path, data in outputs(args.dev_only).items():
        if args.write:
            path.write_bytes(data)
        assert path.read_bytes() == data, path
        print(f"Checked {path.name}.")
