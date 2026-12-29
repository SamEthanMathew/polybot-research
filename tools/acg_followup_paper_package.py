"""Build and check the standalone LNCS manuscript and separate numerical companion."""

from __future__ import annotations

import argparse
import hashlib
import io
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DRAFT = ROOT / "docs/research/acg-followup/manuscript"
TEMPLATE = {
    "llncs.cls": "04ec99046ad9867f6cd54ffd1ef8c47c767b327d1baec77536db0528cd492fa2",
    "splncs04.bst": "f36c3a17e5304a692706359aafa9de709395a085e579eb47c027095aeaa35174",
}
GENERATED = ("paper.bbl", "DescriptionTexts.txt", "AppendixDescriptionTexts.txt")
DOCUMENTS = ("paper", "appendix")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sources(entry):
    """Read only literal local section, table and figure names in the typeset document."""
    require_name = re.compile(r"(?:(?:figures|tables)/)?[A-Za-z0-9-]+\.(?:tex|pdf)")
    names = set()
    queue = [entry + ".tex"]
    while queue:
        name = queue.pop()
        if name in names:
            continue
        path = DRAFT / name
        if (
            not require_name.fullmatch(name)
            or not path.is_file()
            or path.resolve() != path
            or (name.endswith(".pdf") != name.startswith("figures/"))
        ):
            raise ValueError("Unexpected manuscript dependency " + name)
        names.add(name)
        if name.endswith(".pdf"):
            continue
        content = path.read_text()
        for ref in re.findall(r"\\input\{([^}]+)\}", content):
            if ref != "tables/#1":
                queue.append(ref + ".tex")
        for ref in re.findall(r"\\resulttable\{([^}]+)\}", content):
            queue.append("tables/" + ref + ".tex")
        queue.extend(re.findall(r"\\includegraphics(?:\[[^\]]+\])?\{([^}]+)\}", content))
    return names


def make(folder):
    p = subprocess.run(["make", "-s", "both"], cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode:
        raise RuntimeError(p.stdout.decode(errors="replace")[-1800:])


def archive_sources():
    paths = {"Makefile", "source-notes.txt", "references.bib", *TEMPLATE, *sources("paper"), *sources("appendix")}
    contents = {name: (DRAFT / name).read_bytes() for name in paths}
    if not all(sha(contents[name]) == value for name, value in TEMPLATE.items()):
        raise ValueError("LNCS class or bibliography style changed")
    for file in GENERATED:
        contents["generated/" + file] = (DRAFT / "build" / file).read_bytes()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(contents):
            member = zipfile.ZipInfo(name, (2026, 12, 29, 0, 0, 0))
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            member.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(member, contents[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue(), contents


def inspect(directory, doc):
    folder = directory / "build"
    file = folder / (doc + ".pdf")
    info = subprocess.check_output(["pdfinfo", str(file)], text=True)
    count = int(re.search(r"^Pages:\s+(\d+)\s*$", info, re.MULTILINE)[1])
    if doc == "paper" and not 1 <= count <= 12:
        raise ValueError("Paper exceeds 12 pages including references")
    if not re.search(r"^Author:\s+Sam Ethan Mathew\s*$", info, re.MULTILINE):
        raise ValueError("PDF author mismatch")
    if not re.search(r"^Encrypted:\s+no", info, re.MULTILINE):
        raise ValueError("PDF must be readable")
    log = (folder / (doc + ".log")).read_text(errors="replace")
    alerts = re.findall(r"^.*(?:Warning:|Overfull \\|undefined references|missing character:).*$", log, re.I | re.M)
    if alerts:
        raise ValueError(doc + " has TeX issues\n" + "\n".join(alerts[:8]))
    fonts = subprocess.check_output(["pdffonts", str(file)], text=True).splitlines()[2:]
    if not fonts or any("Type 3" in line or line.split()[-5] != "yes" for line in fonts):
        raise ValueError("Missing, unembedded or Type 3 font in " + doc)
    raw = subprocess.check_output(["pdftotext", "-layout", str(file), "-"])
    pages = raw.decode("utf-8").split("\f")[:-1]
    if len(pages) != count or any(len(p.strip()) < 100 or "??" in p or "\ufffd" in p for p in pages):
        raise ValueError("Blank page or missing reference in " + doc)
    flat = " ".join(raw.decode().split())
    if doc == "paper":
        for token in (
            "Sam Ethan Mathew",
            "Carnegie Mellon University",
            "semathew@andrew.cmu.edu",
            "AI Use Declaration",
            "References",
            "PolyTrack",
        ):
            if token not in flat:
                raise ValueError("Required paper field missing " + token)
        bib = (folder / "paper.blg").read_text(errors="replace")
        if "Warning--" in bib or "error message" in bib:
            raise ValueError("Bibliography warning")
    return count, len(fonts), sha(raw)


def page_digests(folder, doc):
    """Compare every rendered pixel, ignoring path-dependent PDF metadata."""
    with tempfile.TemporaryDirectory(prefix="acg-render-") as d:
        subprocess.run(
            ["pdftoppm", "-r", "115", str(folder / "build" / (doc + ".pdf")), str(Path(d) / "page")], check=True
        )
        return {p.name: sha(p.read_bytes()) for p in sorted(Path(d).glob("page-*.ppm"))}


def rebuild(raw, contents):
    with tempfile.TemporaryDirectory(prefix="acg-paper-build-") as directory:
        temp = Path(directory)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if len(archive.namelist()) != len(contents) or set(archive.namelist()) != set(contents):
                raise ValueError("Unexpected source archive members")
            for name, body in contents.items():
                if Path(name).is_absolute() or ".." in Path(name).parts or archive.read(name) != body:
                    raise ValueError("Source archive identity mismatch " + name)
            archive.extractall(temp)
        make(temp)
        for name in GENERATED:
            if (temp / "build" / name).read_bytes() != contents["generated/" + name]:
                raise ValueError("Isolated build changed " + name)
        for doc in DOCUMENTS:
            stats = inspect(temp, doc)
            if stats != inspect(DRAFT, doc):
                raise ValueError("Different page count, fonts or text in " + doc)
            first = page_digests(temp, doc)
            if len(first) != stats[0] or first != page_digests(DRAFT, doc):
                raise ValueError("Different rendering in " + doc)
            print(
                doc, stats[0], "pages,", stats[1], "embedded font entries, identical extracted text and page renders."
            )
    print(len(contents), "source members. Clean builds, unchanged LNCS class and bibliography style.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-only", action="store_true", help="build both documents and test without replacing the archive"
    )
    args = parser.parse_args()
    make(DRAFT)
    data, contents = archive_sources()
    rebuild(data, contents)
    if not args.check_only:
        target = DRAFT / "paper-source.zip"
        staged = target.with_suffix(".zip.tmp")
        staged.write_bytes(data)
        staged.replace(target)
        print("Wrote", target.relative_to(ROOT), "SHA-256", sha(data))


if __name__ == "__main__":
    main()
