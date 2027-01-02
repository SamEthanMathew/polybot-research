"""Measure selected ACG chapters and the local racing paper without exporting their prose.

Input is a private directory of lawfully accessed chapter PDFs named as in passages.csv.
Use --paper-only to check our draft without needing access to the other articles.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import re
import statistics
import subprocess
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/research/acg-followup"
STYLE = DOC / "style"
WORD = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+(?:[’'‐-][^\W_]+)*", re.UNICODE)
# Mask periods in common game research abbreviations and decimals before splitting.
ABBR = re.compile(
    r"\b(?:[a-z]\.(?:[a-z]\.)+|(?:figs?|sects?|subsect|eqs?|def|ref|vs|cf|no|chap|e\.g|i\.e|al|resp|incl)\.)",
    re.I,
)


def line_numbers(spec: str) -> list[int]:
    """Ranges are one-based, inclusive, over the newline-delimited layout text."""
    indexes = []
    for part in spec.split(",") if spec else ():
        first, _, last = part.partition("-")
        if int(last or first) < int(first) or int(first) < 1:
            raise ValueError(f"Invalid selection {part}")
        indexes.extend(range(int(first), int(last or first) + 1))
    return indexes


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).replace("\u00ad", "")
    value = re.sub(r"(?<=\w)-\s*\n\s*(?=[a-z])", "", value)
    value = re.sub(r"(?m)^[ \t]*[1-9][.][ \t]+(?=[A-Z])", "", value)
    value = re.sub(r"^\s*Abstract\.\s*", "", value)
    value = re.sub(r"\[\s*\d[\d\s,;–-]*(?:(?:Sec|App|Def|Chap)\. [^\]]+)?\]", "", value)
    value = re.sub(r"(?m)^\s*–\s+", ". ", value)
    # Superscript footnote numbers sometimes follow the terminal punctuation.
    value = re.sub(r"(?<=[a-z][.?!])\d{1,2}(?=\s+[A-Z])", "", value)
    return " ".join(value.split())


def sentences(value: str) -> list[str]:
    masked = ABBR.sub(lambda match: match[0].replace(".", "∎"), value)
    masked = re.sub(r"(?<=\d)\.(?=\d)", "∎", masked)
    # Do not split the game title at its exclamation mark.
    masked = masked.replace("würfelt nicht!", "würfelt nicht∎")
    chunks = re.split(r"""(?<=[.!?])(?:[”’"')\]]*)\s+(?=[“"‘(A-Z0-9–•])""", masked)
    return [s for s in chunks if WORD.search(s)]


def nearest_rank(values: list[int], percent: int) -> int:
    return sorted(values)[(len(values) * percent - 1) // 100]


def profile(text: str) -> dict:
    chunks = sentences(text)
    lengths = [len(WORD.findall(s)) for s in chunks]
    n = sum(lengths)
    return {
        "words": n,
        "sentences": len(chunks),
        "mean": round(statistics.mean(lengths), 1),
        "median": statistics.median(lengths),
        "p90": nearest_rank(lengths, 90),
        "short_pct": round(100 * sum(x < 10 for x in lengths) / len(chunks), 1),
        "long_pct": round(100 * sum(x >= 30 for x in lengths) / len(chunks), 1),
        "we": len(re.findall(r"\bwe\b", text, flags=re.I)),
        "our": len(re.findall(r"\bour\b", text, flags=re.I)),
        "numbers": len(re.findall(r"\b\d+(?:[.,]\d+)*\b", text)),
        "questions": text.count("?"),
    }


def passages(lines: list[str], spec: str) -> str:
    nums = line_numbers(spec)
    if nums != sorted(set(nums)) or any("\f" in lines[i] for i in nums):
        raise ValueError("Overlapping passages or a page header in a passage")
    return normalize("\n".join(lines[i] for i in nums))


def measure(pdf: Path, entry: dict) -> dict:
    raw = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"])
    digest = hashlib.sha256(raw).hexdigest()
    if digest != entry["text_sha256"]:
        raise ValueError(f"{pdf.name} layout text changed. Check the PDF and Poppler version.")
    text = raw.decode().strip("\n")
    lines = ["", *text.split("\n")]
    for i in line_numbers(entry["runins"]):
        lines[i], n = re.subn(r"^.*?[.?!]\s+", "", lines[i], count=1)
        if not n:
            raise ValueError(f"Missing run-in heading at line {i} in {pdf.name}")
    blocks = {part: passages(lines, entry[part]) for part in ("abstract", "intro", "middle", "close")}
    figures = entry["figures"].split(",")
    tables = entry["tables"].split(",") if entry["tables"] else []
    if not all(blocks.values()) or not figures or not all(figures):
        raise ValueError("Missing section or figure")
    first = min(line_numbers(figures[0]))
    caption_lengths = []
    for spec in set(figures):
        caption = passages(lines, spec)
        # One pair of Evolutionary Tree Search figures has two captions on a single line.
        captions = re.split(r"\bFig\.\s*\d+\.\s*", caption)[1:]
        if len(captions) != figures.count(spec):
            raise ValueError(f"Figure count disagrees in {pdf.name} at {spec}")
        caption_lengths.extend(len(WORD.findall(c)) for c in captions)
    body = " ".join(blocks[s] for s in ("intro", "middle", "close"))
    counts = profile(body)
    metrics = {
        "paper": entry["paper"],
        "year": entry["year"],
        "pages": text.count("\f"),
        "sections": entry["sections"],
        "refs": entry["refs"],
        "figures": len(figures),
        "first_fig_page": 1 + "".join(lines[:first]).count("\f"),
        "fig_caption_median": statistics.median(caption_lengths),
        "tables": len(tables),
        "algorithms": entry["algorithms"],
        **{"body_" + k: v for k, v in counts.items()},
        "numbers_per_100": round(100 * counts["numbers"] / counts["words"], 1),
        "we_per_1000": round(1000 * counts["we"] / counts["words"], 1),
    }
    for part in ("abstract", "intro", "close"):
        p = profile(blocks[part])
        metrics.update({part + "_" + k: p[k] for k in ("words", "sentences", "mean", "we", "numbers", "questions")})
    return metrics


def report(rows: list[dict]) -> str:
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--pdf-dir", type=Path, help="Private PDF directory, including before.pdf for commit 893573f")
    mode.add_argument("--paper-only", action="store_true", help="Check our current paper only")
    parser.add_argument("--write", action="store_true", help="Refresh the metrics CSV from all named PDFs")
    args = parser.parse_args()
    if args.write and args.paper_only:
        parser.error("--write needs the complete sample")
    with (STYLE / "passages.csv").open(encoding="utf-8") as f:
        entries = list(csv.DictReader(f))
    rows = []
    for entry in entries:
        key = entry["paper"]
        if key == "revised":
            pdf = DOC / "paper.pdf"
        elif args.paper_only:
            continue
        else:
            pdf = args.pdf_dir / (key + ".pdf")
        rows.append(measure(pdf, entry))
    if not rows:
        raise ValueError("Empty selection")
    target = STYLE / "metrics.csv"
    if args.write:
        target.write_text(report(rows), encoding="utf-8")
    with target.open(encoding="utf-8") as f:
        expected = [r for r in csv.DictReader(f) if not args.paper_only or r["paper"] == "revised"]
    if report(rows) != report(expected):
        raise ValueError("Measurements changed")
    print(f"Verified {len(rows)} writing profiles. No chapter text exported.")


if __name__ == "__main__":
    main()
