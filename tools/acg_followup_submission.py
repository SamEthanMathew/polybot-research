"""Prepare the local, reviewable submission text from the working abstract."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DRAFT = ROOT / "docs/research/acg-followup/manuscript"
OUT = DRAFT / "submission.txt"


def generate():
    paper = (DRAFT / "paper.tex").read_text()
    authors = (DRAFT / "authors.tex").read_text()
    title = "Which Part of a Racing Plan Can Two Branches Share?"
    keywords = ["Game search", "Action sequences", "Tool-assisted speedrunning"]
    if re.findall(r"\\title\{([^{}]+)\}", paper) != [title] or "pdftitle={" + title + "}" not in paper:
        raise ValueError("Title changed, update submission metadata")
    if re.findall(r"\\keywords\{([^{}]+)\}", paper) != [r" \and ".join(keywords)]:
        raise ValueError("Keywords changed, update submission metadata")
    for part in ("Sam Ethan Mathew", "Carnegie Mellon University, Pittsburgh, PA, USA", "semathew@andrew.cmu.edu"):
        if part not in authors:
            raise ValueError(f"author metadata changed: {part}")
    abstract = " ".join(
        (DRAFT / "abstract.tex")
        .read_text()
        .replace("\\,", " ")
        .replace("\\%", "%")
        .replace("~", " ")
        .replace("--", "–")
        .split()
    )
    if "\\" in abstract or "$" in abstract or not abstract:
        raise ValueError("abstract needs explicit LaTeX-to-text handling")
    return (
        f"{title}\n\n"
        "Sam Ethan Mathew\nCarnegie Mellon University, Pittsburgh, PA, USA\nsemathew@andrew.cmu.edu\n\n"
        f"Abstract\n\n{abstract}\n\n"
        "Keywords\n\n" + "\n".join(keywords) + "\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    text = generate()
    if args.write:
        OUT.write_text(text)
        print("Wrote", OUT.relative_to(ROOT))
    elif OUT.read_text() == text:
        print("Submission text matches the working abstract and metadata.")
    else:
        raise ValueError("submission text is missing or stale")


if __name__ == "__main__":
    main()
