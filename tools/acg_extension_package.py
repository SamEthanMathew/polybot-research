"""Build and check the extended ACG manuscript in isolation, leaving the original deliverables intact."""

import argparse
import re
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

if __package__:
    from . import acg_package as base
else:
    import acg_package as base

BASE = base.PAPER
PAPER = BASE / "extension"
ROOT = base.ROOT
OUT = base.RES / "acg-extension"
COMPANIONS = ["results-report.pdf", "score-explorer.html"]
OUTPUTS = ["paper.pdf", "paper-source.zip", "replication.zip", "submission.txt", *COMPANIONS]
REDUCED = [
    "gate.json",
    "development.json",
    "development_summary.json",
    "development_pairs.csv",
    "splits.json",
    "timing.json",
    "timing_cases.csv",
    "timing_summary.json",
    "split_cases.csv",
    "split_summary.json",
    "progress.json",
    "progress_cases.csv",
    "progress_summary.json",
    "horizon.json",
    "horizon_cases.csv",
    "horizon_curves.csv",
    "horizon_summary.json",
    "weight_cases.csv",
    "weight_summary.json",
    "refined.json",
    "refined_summary.json",
    "refined_cases.csv",
]
TRANSFER = [
    "transfer.json",
    "transfer_check.json",
    "transfer_summary.json",
    "transfer_pairs.csv",
    "transfer_timing.csv",
    "repetition.json",
]
ANALYSIS = [
    "acg_penalty_runs.py",
    "acg_transfer_runs.py",
    "acg_transfer_repeat.py",
    "acg_penalty_export.py",
    "acg_split_runs.py",
    "acg_split_analysis.py",
    "acg_time_runs.py",
    "acg_time_analysis.py",
    "acg_progress_analysis.py",
    "acg_progress_figure.py",
    "acg_horizon_analysis.py",
    "acg_penalty_figures.py",
    "acg_weight_analysis.py",
    "acg_refined_runs.py",
    "acg_refined_analysis.py",
    "acg_results_report.py",
    "acg_penalty_stats.py",
    "acg_penalty_analysis.py",
    "acg_penalty_tables.py",
    "acg_score_explorer.py",
    "acg_score_explorer.html",
]
TESTS = [
    "test_acg_penalty_analysis.py",
    "test_acg_penalty_stats.py",
    "test_acg_penalty.mjs",
    "test_acg_progress.py",
    "test_acg_horizon.py",
    "test_acg_plot_data.py",
    "test_acg_refined.py",
    "test_acg_refined.mjs",
    "test_acg_weight.py",
]


def source_names():
    """Read only the files used in the LaTeX dependency graph."""
    names = {"paper.tex", "references.bib", "Makefile"}
    pending = ["paper.tex"]
    while pending:
        path = pending.pop()
        source = (PAPER / path).read_text()
        for include in re.findall(r"\\input\{([^{}]+)\}", source):
            name = include + ".tex"
            if name not in names:
                pending.append(name)
                names.add(name)
        names.update(re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^{}]+)\}", source))
    for name in names:
        path = PAPER / name
        base.require(path.resolve() == path and path.is_relative_to(PAPER) and path.is_file(), name)
    return sorted(names)


@contextmanager
def revised():
    original = base.PAPER, base.SOURCES
    base.PAPER, base.SOURCES = PAPER, source_names()
    try:
        yield
    finally:
        base.PAPER, base.SOURCES = original


def evidence_files(snapshot=False):
    import json

    data = base.replication_files(False)
    selected = [n for n in REDUCED if not snapshot or not n.startswith(("horizon", "refined"))]
    paths = [OUT / name for name in [*selected, "README.md"]]
    if not snapshot and json.loads((OUT / "gate.json").read_text())["proceed"]:
        paths += [OUT / name for name in TRANSFER]
    paths += [ROOT / "tools" / name for name in ANALYSIS]
    paths += [
        ROOT / "tools/polysim" / name
        for name in [
            "acg_penalty.mjs",
            "acg_transfer.mjs",
            "acg_split_check.mjs",
            "acg_time_check.mjs",
            "acg_progress.mjs",
            "acg_horizon.mjs",
            "acg_refined.mjs",
        ]
    ]
    paths += [ROOT / "tests" / name for name in TESTS]
    paths += [
        PAPER / name
        for name in [
            "protocol.md",
            "checks.md",
            "power.md",
            "split-plan.md",
            "timing-plan.md",
            "progress-plan.md",
            "horizon-plan.md",
            "weight-plan.md",
            "refined-plan.md",
            *([] if snapshot else ["tables/transfer.tex"]),
            *COMPANIONS,
        ]
    ]
    paths += [PAPER / name for name in source_names() if "/" in name]
    for path in paths:
        name = path.relative_to(ROOT).as_posix()
        base.require(path.resolve() == path and name not in data, name)
        payload = path.read_bytes()
        if path.suffix in {".json", ".csv", ".jsonl"}:
            reject = rb"/home/|/Users/|@|nickname|userId|playerId|recording|accessToken"
            base.require(not re.search(reject, payload, re.I), name)
        data[name] = payload
    notes = (PAPER / "replication-notes.md").read_text().replace("](../../../../", "](")
    data["README.md"] = notes.encode()
    return data


def replication(tmp, snapshot=False):
    check = tmp / "replication-checked"
    base.archive(tmp / "replication.zip", evidence_files(snapshot), check)
    for md in check.rglob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)", md.read_text()):
            if not link.startswith(("http:", "https:", "#")):
                path = (md.parent / link.split("#")[0]).resolve()
                base.require(path.is_relative_to(check) and path.exists(), (md.name, link))
    selected = ["--snapshot"] if snapshot else []
    for prog in [
        ["tools/acg_verify.py", "--complete", "--strict"],
        ["tools/acg_penalty_analysis.py", *(["--dev-only"] if snapshot else [])],
        ["tools/acg_split_analysis.py"],
        ["tools/acg_time_analysis.py"],
        ["tools/acg_weight_analysis.py"],
        ["tools/acg_progress_figure.py"],
        ["tools/acg_progress_analysis.py"],
        *([] if snapshot else [
            ["tools/acg_horizon_analysis.py"],
            ["tools/acg_refined_analysis.py"],
            ["tools/acg_penalty_figures.py"],
        ]),
        ["tools/acg_penalty_tables.py", *(["--dev-only"] if snapshot else [])],
        ["tools/acg_score_explorer.py", *selected],
        ["tools/acg_results_report.py", *selected],
        ["-m", "pytest", "-q", "tests"],
    ]:
        print(base.command(check, sys.executable, *prog).strip())
    tests = [f"tests/{t}" for t in TESTS if t.endswith(".mjs")]
    print(base.command(check, "node", "--test", *tests).strip().splitlines()[-8:])
    print("Clean numerical checks passed in an extracted directory without engine assets.")


def check_visuals(tmp, snapshot=False):
    """Check this version's table/figure labels, prose references and final display files."""
    aux = (tmp / "source/build/paper.aux").read_text()
    labels = re.findall(r"\\newlabel\{((?:tab|fig):[^}]+)\}\{\{(\d+)\}\{(\d+)\}", aux)
    tex = "\n".join((PAPER / name).read_text() for name in source_names() if name.endswith(".tex"))
    used = set(re.findall(r"\\ref\{((?:tab|fig):[^}]+)\}", tex))
    base.require(used == {label for label, _, _ in labels}, "uncited table or figure")
    figures = 3 if snapshot else 4
    for kind in ("tab", "fig"):
        indices = [int(i) for key, i, _ in labels if key.startswith(kind + ":")]
        count = figures if kind == "fig" else 4
        base.require(indices == list(range(1, count + 1)), (kind, indices))
    base.require(len(re.findall(r"\\Description\{", tex)) == figures, "accessibility descriptions")
    base.require(len(re.findall(r"\\input\{tables/", tex)) == 4, "editable tables")
    for path in (PAPER / "figures").glob("*.pdf"):
        if str(path.relative_to(PAPER)) not in source_names():
            continue
        base.require(not base.command(tmp, "pdfimages", "-list", str(path)).splitlines()[2:], path.name)
    bib = (PAPER / "references.bib").read_text()
    base.require(bib.count("booktitle = {Advances in Computer Games") >= 7, "ACG literature coverage")
    base.require(not re.search(r"\b(TODO|TBD|PLACEHOLDER|XXX|FIXME)\b", tex), "unfinished source text")
    print(f"{figures} cross-referenced vector figures with descriptions and four editable tables.")
    print("Display pages", ", ".join(f"{name} p. {page}" for name, _, page in labels))


def package(snapshot=False):
    base.command(BASE, "sha256sum", "--check", "SHA256SUMS")
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        with revised():
            base.manuscript(tmp)
            check_visuals(tmp, snapshot)
            (tmp / "submission.txt").write_bytes(base.submission_text())
        replication(tmp, snapshot)
        for name in COMPANIONS:
            (tmp / name).write_bytes((PAPER / name).read_bytes())
        report = tmp / "results-report.pdf"
        info = base.command(tmp, "pdfinfo", str(report))
        total = 4 if snapshot else 7
        base.require(re.search(rf"^Pages:\s+{total}$", info, re.M) and "Sam Ethan Mathew" in info, "results metadata")
        pages = base.command(tmp, "pdftotext", "-layout", str(report), "-").split("\f")
        base.require(len(pages) == total + 1 and not pages[-1].strip(), "report pagination")
        for page_number, page in enumerate(pages[:-1], 1):
            base.require(f"Resultscompanion{page_number}/{total}" in "".join(page.split()), page_number)
            error = re.search(r"\b(?:NaN|null|undefined|None(?=\s*(?:ms|/|%)))\b", page)
            base.require(not error, f"missing number on {page_number}")
        base.require(not base.command(tmp, "pdfimages", "-list", str(report)).splitlines()[2:], "raster chart")
        fonts = base.command(tmp, "pdffonts", str(report)).splitlines()[2:]
        base.require(fonts and all("Type 3" not in f and f.split()[-5] == "yes" for f in fonts), fonts)
        base.command(tmp, "gs", "-q", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=nullpage", str(report))
        payload = {name: (tmp / name).read_bytes() for name in OUTPUTS}
        for name, data in payload.items():
            if name not in COMPANIONS:
                (PAPER / name).write_bytes(data)
        (PAPER / "SHA256SUMS").write_bytes(base.checksums(payload))
        base.command(PAPER, "sha256sum", "--check", "SHA256SUMS")
    base.command(BASE, "sha256sum", "--check", "SHA256SUMS")
    print("Original artifacts remain intact. Extended author draft verified.")
    print((PAPER / "SHA256SUMS").read_text().strip())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", action="store_true", help="Build the completed 17 December edition")
    package(parser.parse_args().snapshot)
