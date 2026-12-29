"""Build the ACG author draft and test two small, offline ZIP files in isolation.

Run with the repository's research Python environment. The default destination
is docs/paper/acg2027/. --preview requires a separate output location and
permits the two secondary simulations to be incomplete during drafting.
"""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "docs/paper/acg2027"
RES = ROOT / "results/research"
EPOCH = "1797465600"
TEMPLATE = {
    "llncs.cls": "04ec99046ad9867f6cd54ffd1ef8c47c767b327d1baec77536db0528cd492fa2",
    "splncs04.bst": "f36c3a17e5304a692706359aafa9de709395a085e579eb47c027095aeaa35174",
}
SOURCES = (
    "paper.tex authors.tex motivation.tex methods.tex design.tex continuation.tex scoring.tex discussion.tex "
    "credits.tex references.bib Makefile tables/gains.tex tables/passes.tex tables/starts.tex tables/tests.tex "
    "figures/replay.pdf figures/scores.pdf"
).split()
DIAGNOSTICS = (
    "README.md by_run.csv calibration.jsonl development.json initial.csv initial_best.csv "
    "pass_summary.csv pass_updates.csv matches.json match_cases.csv match_counts.csv "
    "parameters.json reports.csv placement.csv prefix_summary.csv probe_cost.csv probe_counts.csv profiles.csv "
    "quality.json ranking.csv start_overlap.json "
    "replay.json seed_blocks.csv suffix.json suffix_counts.csv suffix_unpruned.json suffix_unpruned_counts.csv "
    "tick_margin.csv updates.csv wall_effects.csv wall_runs.csv"
).split()
ADDITIONAL = (
    "offsets.json offset_cases.csv offset_counts.csv offset_finishes.csv offset_replay.json "
    "first_replay.json first_replay_summary.csv"
).split()
HISTORICAL = (
    "mech/eval/audit.csv mech/eval/score.json summer-5/m1sigma/score.json summer-5/e2/e2_score.json "
    "summer-5/paper/manifest.json "
    "summer-5/component-b/seeds2-6/component_b_n10_score.json summer-5/phase4/p4b/p4b_score.json "
    "summer-5/phase4/ranker_v1/p4a_result.json summer-5/phase4/ranker_v1_statefree/p4a_result.json"
).split()
ANALYSIS = (
    "acg_audit acg_evidence acg_passes acg_robustness acg_tables acg_figures acg_verify "
    "score_lapquality score_sensitivity"
).split()
SIMULATOR = (
    "acg_audit acg_development acg_first_pass acg_match acg_offsets acg_offset_replay acg_starts acg_suffix "
    "archive base_lap bruteforce controller "
    "diagnostics/calibrate_colored edits mechanism polysim proposer provenance pulse repair safeset "
    "search_g1 search_m1 sensitivity tracker transcript"
).split()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, label):
    if not ok:
        raise ValueError(label)


def command(folder, *args):
    env = dict(os.environ, SOURCE_DATE_EPOCH=EPOCH, TZ="UTC", LC_ALL="C.UTF-8", PYTHONNOUSERSITE="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MPLCONFIGDIR=str(folder / ".matplotlib"))
    env.pop("PYTHONPATH", None)
    proc = subprocess.run(args, cwd=folder, capture_output=True, text=True, env=env)
    if proc.returncode:
        raise RuntimeError(f"{args} returned {proc.returncode}\n{proc.stdout[-2500:]}\n{proc.stderr[-2500:]}")
    return proc.stdout


def checksums(files):
    return "".join(f"{sha(data)}  {name}\n" for name, data in sorted(files.items())).encode()


def archive(path, files, check_dir):
    entries = {**files, "SHA256SUMS": checksums(files)}
    with ZipFile(path, "w") as z:
        for name, data in sorted(entries.items()):
            p = Path(name)
            require(name == p.as_posix() and not p.is_absolute() and ".." not in p.parts, name)
            entry = ZipInfo(name, date_time=(2026, 12, 17, 0, 0, 0))
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(path) as z:
        require(z.testzip() is None, "ZIP integrity")
        z.extractall(check_dir)
    command(check_dir, "sha256sum", "--check", "SHA256SUMS")


def paper_files():
    files = {name: (PAPER / name).read_bytes() for name in [*SOURCES, *TEMPLATE]}
    for name, expected in TEMPLATE.items():
        require(sha(files[name]) == expected, f"publisher file changed: {name}")
    files["README.txt"] = (PAPER / "source-notes.txt").read_bytes()
    return files


def submission_text():
    """Provide matching plain text for an author to review before using the portal."""
    source = (PAPER / "paper.tex").read_text()
    title = re.search(r"\\title\{([^}]+)\}", source)[1]
    abstract = source.split(r"\begin{abstract}", 1)[1].split(r"\keywords{", 1)[0]
    abstract = " ".join(abstract.replace(r"\,", " ").replace("~", " ").replace(r"\%", "%").split())
    abstract = abstract.replace(r"$\pm$", "±").replace("--", "–")
    require("\\" not in abstract and "$" not in abstract, "unconverted abstract markup")
    require(150 <= len(abstract.split()) <= 250, "abstract length")
    keys = re.search(r"\\keywords\{([^}]+)\}", source)[1].split(r" \and ")
    authors = (PAPER / "authors.tex").read_text()
    name = re.search(r"\\author\{([^\\}]+)", authors)[1]
    affiliation = re.search(r"\\institute\{([^\\}]+)", authors)[1]
    email = re.search(r"\\email\{([^}]+)", authors)[1]
    fields = ["ACG 2027 author worksheet (private, unsubmitted)", title,
              "\n".join([name, affiliation, email]), "Abstract", abstract, "Keywords", "\n".join(keys)]
    return ("\n\n".join(fields) + "\n").encode()


def compile_paper(folder):
    command(folder, "make")
    out = folder / "build"
    pdf = out / "paper.pdf"
    info = command(folder, "pdfinfo", str(pdf))
    pages = int(re.search(r"^Pages:\s+(\d+)", info, re.M)[1])
    require(1 <= pages <= 12, f"ACG length: {pages}")
    require("Sam Ethan Mathew" in info, "paper author metadata")
    log = (out / "paper.log").read_text() + "\n" + (out / "paper.blg").read_text()
    bad = re.findall(r"^.*(?:[Ww]arning[: -]|[Oo]verfull|[Uu]nderfull|Missing character:|^!).*$", log, re.M)
    require(not bad, bad)
    fonts = command(folder, "pdffonts", str(pdf)).splitlines()[2:]
    require(fonts and all("Type 3" not in f and f.split()[-5] == "yes" for f in fonts), fonts)
    content = command(folder, "pdftotext", "-layout", str(pdf), "-")
    require("??" not in content and "Carnegie Mellon University" in content, "unresolved text or affiliation")
    command(folder, "gs", "-q", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=nullpage", str(pdf))
    figures = sum(path.read_text().count(r"\begin{figure}") for path in folder.rglob("*.tex"))
    described = re.findall(r"\(Fig\. (\d+)\) - \S", (out / "DescriptionTexts.txt").read_text())
    require(figures >= 2 and list(map(int, described)) == list(range(1, figures + 1)), "figure descriptions")
    bib = (folder / "references.bib").read_text()
    bibliography = re.findall(r"^@\w+\{([^,]+),", bib, re.M)
    citations = re.findall(r"\\bibitem\{([^}]+)\}", (out / "paper.bbl").read_text())
    require(citations and sorted(citations) == sorted(bibliography), "bibliography coverage")
    links = {("https://doi.org/" if kind == "doi" else "") + value
             for kind, value in re.findall(r"^\s*(doi|url)\s*=\s*\{([^}]+)\}", bib, re.M)}
    annotations = command(folder, "pdfinfo", "-url", str(pdf))
    embedded = set(re.findall(r"https?://\S+", annotations))
    require(links <= embedded, f"missing reference links in PDF: {links - embedded}")
    print(f"LNCS build, {pages} pages, {figures} figures, {len(citations)} references, {len(fonts)} embedded fonts.")
    return content


def manuscript(temp):
    files = paper_files()
    source = temp / "source"
    for name, data in files.items():
        (source / name).parent.mkdir(exist_ok=True, parents=True)
        (source / name).write_bytes(data)
    rendered = compile_paper(source)
    out = source / "build"
    for name in ("paper.bbl", "DescriptionTexts.txt"):
        # A top-level .bbl shadows the .bib in latexmk's out-of-tree build.
        # Keep publisher copies separate so the author can edit the references.
        files["generated/" + name] = (out / name).read_bytes()
    extracted = temp / "source-check"
    archive(temp / "paper-source.zip", files, extracted)
    require(compile_paper(extracted) == rendered, "source-only PDF text")
    for name in ("paper.bbl", "DescriptionTexts.txt", "paper.pdf"):
        require((out / name).read_bytes() == (extracted / "build" / name).read_bytes(), name)
    shutil.copyfile(out / "paper.pdf", temp / "paper.pdf")
    print("Extracted sources reproduce the PDF, bibliography and figure descriptions byte for byte.")


def replication_files(preview):
    paths = [ROOT / "LICENSE", ROOT / "tests/test_acg_evidence.py", ROOT / "tests/test_acg_diagnostics.py"]
    paths.extend(PAPER / name for name in SOURCES if "/" in name)
    paths.extend(PAPER / f"{stem}-plan.md" for stem in ("suffix", "offset", "offset-replay", "pass", "match"))
    paths.extend(ROOT / "tools" / f"{stem}.py" for stem in ANALYSIS)
    paths.extend(ROOT / "tools/polysim" / f"{stem}.mjs" for stem in SIMULATOR)
    paths.extend(RES / name for name in HISTORICAL)
    main = "README.md decisions.md comparisons.csv pairs.csv repeats.csv runs.csv tracks.csv".split()
    paths.extend(RES / "acg2027" / name for name in main)
    diagnostics = RES / "acg-audit"
    paths.extend(diagnostics / name for name in DIAGNOSTICS)
    paths.extend(diagnostics / name for name in ADDITIONAL if not preview or (diagnostics / name).is_file())
    files = {}
    for path in paths:
        name = path.relative_to(ROOT).as_posix()
        require(path.resolve() == path and name not in files, name)
        data = path.read_bytes()
        if path.suffix in (".csv", ".json", ".jsonl"):
            private = rb"/home/|/Users/|@|nickname|userId|playerId|recording|accessToken"
            require(not re.search(private, data, re.I), name)
        files[name] = data
    # This note moves from docs/paper/acg2027 to the archive root.
    notes = (PAPER / "replication-notes.md").read_text().replace("](../../../", "](")
    files["README.md"] = notes.encode()
    files["requirements.txt"] = (PAPER / "requirements.txt").read_bytes()
    return files


def replication(temp, preview):
    extracted = temp / "replication-check"
    archive(temp / "replication.zip", replication_files(preview), extracted)
    if not preview:
        for markdown in extracted.rglob("*.md"):
            for href in re.findall(r"\]\(([^)]+)\)", markdown.read_text()):
                if not href.startswith(("https:", "http:", "#")):
                    target = (markdown.parent / href.split("#")[0]).resolve()
                    require(target.is_relative_to(extracted) and target.exists(), f"{markdown.name}: {href}")
    flags = [] if preview else ["--complete"]
    print(command(extracted, sys.executable, "tools/acg_verify.py", "--strict", *flags).strip())
    print(command(extracted, sys.executable, "-m", "pytest", "-q", "tests").strip())
    print("Extracted replication package passed with no game data or original project imports.")


def package(out, preview=False):
    require(not preview or out.resolve() != PAPER, "set --out outside the paper directory for previews")
    with tempfile.TemporaryDirectory() as folder:
        temp = Path(folder)
        manuscript(temp)
        replication(temp, preview)
        outputs = {name: (temp / name).read_bytes() for name in ("paper.pdf", "paper-source.zip", "replication.zip")}
        outputs["submission.txt"] = submission_text()
        outputs["SHA256SUMS"] = checksums(outputs)
        out.mkdir(exist_ok=True, parents=True)
        for name, data in outputs.items():
            (out / name).write_bytes(data)
        print(outputs["SHA256SUMS"].decode().strip())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--preview", action="store_true", help="permit pending secondary audits for an internal check")
    cli.add_argument("--out", type=Path, default=PAPER)
    args = cli.parse_args()
    package(args.out, args.preview)
