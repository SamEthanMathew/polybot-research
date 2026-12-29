"""Assemble the local author review copy. This script never sends files to a conference."""

from __future__ import annotations

import argparse
import io
import os
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

import acg_followup_package as numerical
import acg_followup_paper_package as tex
import acg_followup_submission as metadata
import acg_sharing_explorer as explorer
from acg_report_io import DOC, ROOT, require

PRIOR = ROOT / "docs/paper/acg2027/exchange/replication.zip"
PRIOR_SHA = "79e7c8133d24ba58d7a2dbdff06bdf7f92c949ad7016b34af93129f9310bef97"
DRAFT = tex.DRAFT
BUNDLE = DOC / "author-review.zip"
INDEX = DOC / "SHA256SUMS"
MANIFEST = {
    "paper.pdf": DOC / "paper.pdf",
    "numerical-supplement.pdf": DOC / "numerical-supplement.pdf",
    "window-explorer.html": explorer.OUTPUT,
    "submission.txt": metadata.OUT,
    "paper-source.zip": DRAFT / "paper-source.zip",
    "replication.zip": PRIOR,
    "followup-numerical.zip": numerical.OUTPUT,
    "AUTHOR-REVIEW.md": DOC / "AUTHOR-REVIEW.md",
    "AI-USE.md": DOC / "AI-USE.md",
    "reference-audit.md": DRAFT / "reference-audit.md",
}


def checksums(files):
    return "".join(f"{tex.sha(files[name])}  {name}\n" for name in sorted(files)).encode()


def outer(outputs):
    require(set(outputs) == set(MANIFEST), "incorrect author file list")
    data = {**outputs, "SHA256SUMS": checksums(outputs)}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, payload in sorted(data.items()):
            entry = zipfile.ZipInfo(name, (2026, 12, 29, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(
                entry, payload, compress_type=zipfile.ZIP_STORED if name.endswith(".zip") else zipfile.ZIP_DEFLATED
            )
    with zipfile.ZipFile(buf) as z:
        require(sorted(z.namelist()) == sorted(data), "wrong contents of author archive")
        for name, payload in data.items():
            require(z.read(name) == payload, "changed author archive member " + name)
    return buf.getvalue()


def original():
    require(tex.sha(PRIOR.read_bytes()) == PRIOR_SHA, "changed original replication archive")
    with tempfile.TemporaryDirectory(prefix="acg-original-") as temp:
        with zipfile.ZipFile(PRIOR) as z:
            require(z.testzip() is None, "damaged original archive")
            z.extractall(temp)
        env = {k: os.environ[k] for k in ("HOME", "LANG", "PATH") if k in os.environ}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PATH"] = str(Path.home() / ".local/node/bin") + os.pathsep + env["PATH"]
        interpreter = ROOT / ".venv/bin/python"
        command = [
            str(interpreter) if interpreter.exists() else "python3",
            "tools/acg_exchange_verify.py",
            "--tests",
            "--figures",
            "--report",
        ]
        trial = subprocess.run(command, env=env, cwd=temp, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if trial.returncode:
            raise RuntimeError(
                "Isolated check of the original records failed\n" + trial.stdout.decode(errors="replace")[-2000:]
            )
        require(b"All requested checks passed." in trial.stdout, "original checks interrupted")
        subprocess.run(["sha256sum", "--quiet", "--check", "SHA256SUMS"], cwd=temp, env=env, check=True)
        print("Original replication archive checked in isolation with figures, tests and its technical report.")


def verify_plots(archive, html):
    """Recompute the plots and interactive comparison from an isolated extraction."""
    scripts = (
        "results_figures",
        "panel_figures",
        "blocks_figure",
        "fast_figure",
        "sharing_figure",
        "sharing_work_figure",
        "streams_figure",
        "segments_figure",
        "agreement_figure",
        "keep_figure",
        "certificate_figure",
        "fallback_example",
        "tail_display",
    )
    with tempfile.TemporaryDirectory(prefix="acg-plots-") as temp:
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            z.extractall(temp)
        env = {k: os.environ[k] for k in ("HOME", "LANG", "PATH") if k in os.environ}
        env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MPLBACKEND="Agg")
        for script in scripts:
            subprocess.run(
                ["python3", "-B", "-E", "-s", "tools/acg_" + script + ".py"],
                cwd=temp,
                env=env,
                check=True,
            )
        subprocess.run(["sha256sum", "--quiet", "--check", "SHA256SUMS"], cwd=temp, check=True, env=env)
        subprocess.run(
            ["python3", "-B", "-E", "-S", "tools/acg_sharing_explorer.py", "--write"], cwd=temp, env=env, check=True
        )
        copy = Path(temp) / explorer.OUTPUT.relative_to(ROOT)
        require(copy.read_bytes() == html, "different interactive results in isolated copy")
        print("Recomputed all plots and the interactive comparison from the numerical archive.")


def check_typesetting(source):
    """Check coverage of alternative text, figure provenance and cited works before sealing a bundle."""
    for doc, alt in [("paper", "DescriptionTexts.txt"), ("appendix", "AppendixDescriptionTexts.txt")]:
        contents = "\n".join(source[s].decode() for s in tex.sources(doc) if s.endswith(".tex"))
        figures = re.findall(r"\\begin\{figure\}(.*?)\\end\{figure\}", contents, re.S)
        descriptions = source["generated/" + alt].decode().splitlines()
        require(len(figures) == len(descriptions), doc + " figure inventory")
        require(
            sum(fig.count(r"\includegraphics") for fig in figures) == contents.count(r"\includegraphics"),
            doc + " image inventory",
        )
        for fig in figures:
            require(fig.count(r"\Description{") == 1 and fig.count(r"\caption{") == 1, doc + " figure text")
            if r"\includegraphics" in fig:
                require("Codex" in fig.split(r"\caption{")[-1], doc + " missing plotting code credit")
            else:
                require(r"\begin{tabular}" in fig, doc + " unknown figure construction")
        require(all(len(t) > 50 for t in descriptions), doc + " short description")
    audit = (DRAFT / "reference-audit.md").read_text()
    citations = set(re.findall(r"\\bibitem\{([^}]+)\}", source["generated/paper.bbl"].decode()))
    require(bool(citations), "empty bibliography")
    unverified = sorted(k for k in citations if chr(96) + k + chr(96) not in audit)
    require(not unverified, "missing citation note " + str(unverified))
    print(len(citations), "cited entries have reference notes. All plots have descriptions and code credits.")


def manuscripts():
    tex.make(DRAFT)
    data, contents = tex.archive_sources()
    check_typesetting(contents)
    tex.rebuild(data, contents)
    return {
        "paper.pdf": (DRAFT / "build/paper.pdf").read_bytes(),
        "numerical-supplement.pdf": (DRAFT / "build/appendix.pdf").read_bytes(),
        "submission.txt": metadata.generate().encode(),
        "paper-source.zip": data,
    }, contents


def crosscheck(source, ledger):
    """The typeset data tables and graphics must agree with those supplied for recomputation."""
    folder = DRAFT.relative_to(ROOT).as_posix()
    # The source kit holds a copy of any plot produced in a separate analysis directory.
    copies = {"figures/late-finishes.pdf": "results/research/acg-followup/extension-tail/late-finishes.pdf"}
    for name, content in source.items():
        if name.startswith(("tables/", "figures/")):
            if name == "figures/transfer.pdf":
                with zipfile.ZipFile(PRIOR) as old:
                    require(old.read("docs/paper/acg2027/exchange/" + name) == content, "changed historical plot")
                continue
            key = copies.get(name, folder + "/" + name)
            require(key in ledger and ledger[key] == content, "unmatched numerical dependency " + name)
            require(ledger[folder + "/" + name] == content, "source copy of numerical dependency " + name)


def staged_write(path, content):
    path.parent.mkdir(exist_ok=True, parents=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_bytes(content)
    temp.replace(path)


def run(write):
    if not __debug__:
        raise RuntimeError("Run without -O to retain numerical checks.")
    output, source = manuscripts()
    original()
    new, ledger = numerical.build()
    numerical.isolated_check(new, ledger)
    output["window-explorer.html"] = explorer.generate().encode()
    verify_plots(new, output["window-explorer.html"])
    crosscheck(source, ledger)
    output["followup-numerical.zip"] = new
    for name, path in MANIFEST.items():
        if name not in output:
            output[name] = path.read_bytes()
    zipped = outer(output)
    gathered = {path: output[key] for key, path in MANIFEST.items()}
    gathered[BUNDLE] = zipped
    gathered[INDEX] = checksums({path.relative_to(ROOT).as_posix(): body for path, body in gathered.items()})
    for path, body in gathered.items():
        if write and not (path.exists() and path.read_bytes() == body):
            require(
                path not in (PRIOR, MANIFEST["AUTHOR-REVIEW.md"], MANIFEST["AI-USE.md"], DRAFT / "reference-audit.md"),
                "changed source while assembling",
            )
            staged_write(path, body)
        require(path.read_bytes() == body, "stale author output " + path.name)
    subprocess.run(["sha256sum", "--quiet", "--check", INDEX], cwd=ROOT, check=True)
    print(BUNDLE.relative_to(ROOT), len(zipped), "bytes", tex.sha(zipped))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true", help="Save verified PDFs, metadata and archives.")
    run(cli.parse_args().write)
