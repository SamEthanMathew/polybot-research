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
NUMBER = re.compile(r"\b\d+(?:[.,]\d+)*\b")
PARTS = ("abstract", "intro", "middle", "close")
# Mask periods in common game research abbreviations and decimals before splitting.
ABBR = re.compile(
    r"\b(?:[a-z]\.(?:[a-z]\.)+|(?:figs?|sects?|subsect|eqs?|def|ref|vs|cf|no|chap|e\.g|i\.e|al|resp|incl)\.)",
    re.I,
)


def line_numbers(spec: str) -> list[int]:
    """Ranges are one-based, inclusive, over the newline-delimited layout text."""
    indexes = []
    for part in spec.split(",") if spec else ():
        if not re.fullmatch(r"[1-9]\d*(?:-[1-9]\d*)?", part):
            raise ValueError(f"Invalid selection {part}")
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
    # Restore masked punctuation before counting, so 0.25 is one numeric token.
    return [s.replace("würfelt nicht∎", "würfelt nicht!").replace("∎", ".") for s in chunks if WORD.search(s)]


def nearest_rank(values: list[int], percent: int) -> int:
    return sorted(values)[(len(values) * percent - 1) // 100]


def profile(text: str) -> dict:
    chunks = sentences(text)
    lengths = [len(WORD.findall(s)) for s in chunks]
    n = sum(lengths)
    if not n:
        raise ValueError("Empty prose selection")
    return {
        "words": n,
        "sentences": len(chunks),
        "mean": round(statistics.mean(lengths), 1),
        "median": statistics.median(lengths),
        "p90": nearest_rank(lengths, 90),
        "short_pct": round(100 * sum(x < 10 for x in lengths) / len(chunks), 1),
        "ten_to_nineteen_pct": round(100 * sum(10 <= x < 20 for x in lengths) / len(chunks), 1),
        "twenty_to_twenty_nine_pct": round(100 * sum(20 <= x < 30 for x in lengths) / len(chunks), 1),
        "long_pct": round(100 * sum(x >= 30 for x in lengths) / len(chunks), 1),
        "we": len(re.findall(r"\bwe\b", text, flags=re.I)),
        "our": len(re.findall(r"\bour\b", text, flags=re.I)),
        "we_start_pct": round(100 * sum(bool(re.match(r"^We\b", s)) for s in chunks) / len(chunks), 1),
        "modals": len(re.findall(r"\b(?:can|could|may|might)\b", text, flags=re.I)),
        "numbers": len(NUMBER.findall(text)),
        "numeric_sentence_pct": round(100 * sum(bool(NUMBER.search(s)) for s in chunks) / len(chunks), 1),
        "questions": text.count("?"),
    }


def passages(lines: list[str], spec: str) -> str:
    nums = line_numbers(spec)
    if nums and max(nums) >= len(lines):
        raise ValueError("Passage outside the extracted text")
    if nums != sorted(set(nums)) or any("\f" in lines[i] for i in nums):
        raise ValueError("Overlapping passages or a page header in a passage")
    return normalize("\n".join(lines[i] for i in nums))


def check_selections(entry: dict):
    """Reject double-counted prose. Two display numbers may share one caption line."""
    narrative = [i for part in PARTS for i in line_numbers(entry[part])]
    if narrative != sorted(set(narrative)):
        raise ValueError("Prose sections overlap or are not in reading order")
    runins = line_numbers(entry["runins"])
    if sorted(set(runins)) != runins or not set(runins).issubset(narrative):
        raise ValueError("Run-in headings must be unique and inside the prose")
    used = set(narrative)
    for kind in ("figures", "tables"):
        for spec in dict.fromkeys(entry[kind].split(",")):
            nums = line_numbers(spec)
            if used.intersection(nums):
                raise ValueError("Caption overlaps prose or a different display")
            used.update(nums)


def displays(lines: list[str], spec: str, label: str) -> dict[int, tuple[int, int]]:
    """Return caption page and token count, keyed by printed number, even in side-by-side layouts."""
    items = spec.split(",") if spec else []
    result = {}
    for span in dict.fromkeys(items):
        if not span:
            raise ValueError(f"Missing {label} caption range")
        page = 1 + "".join(lines[: min(line_numbers(span))]).count("\f")
        parts = re.split(rf"\b{re.escape(label)}\s*(\d+)\.\s*", passages(lines, span))[1:]
        if len(parts) != 2 * items.count(span):
            raise ValueError(f"Expected {items.count(span)} {label} captions at {span}")
        for num, caption in zip(parts[::2], parts[1::2], strict=True):
            result[int(num)] = (page, len(WORD.findall(caption)))
    if sorted(result) != list(range(1, len(items) + 1)):
        raise ValueError(f"Missing or duplicate {label} number")
    return result


def measure(pdf: Path, entry: dict) -> dict:
    raw = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"])
    digest = hashlib.sha256(raw).hexdigest()
    if digest != entry["text_sha256"]:
        raise ValueError(f"{pdf.name} layout text changed. Check the PDF and Poppler version.")
    text = raw.decode().strip("\n")
    lines = ["", *text.split("\n")]
    check_selections(entry)
    for i in line_numbers(entry["runins"]):
        if i >= len(lines) or "\f" in lines[i]:
            raise ValueError(f"Invalid run-in heading line {i} in {pdf.name}")
        lines[i], n = re.subn(r"^.*?[.?!]\s+", "", lines[i], count=1)
        if not n:
            raise ValueError(f"Missing run-in heading at line {i} in {pdf.name}")
    blocks = {part: passages(lines, entry[part]) for part in PARTS}
    figures = displays(lines, entry["figures"], "Fig.")
    tables = displays(lines, entry["tables"], "Table")
    if not all(blocks.values()) or not figures:
        raise ValueError("Missing section or figure")
    if entry["doi"]:
        with (STYLE / "figures/figures.csv").open(encoding="utf-8") as f:
            notes = [r for r in csv.DictReader(f) if r["paper"] == entry["paper"]]
        annotated = {int(r["figure"]): (int(r["chapter_page"]), int(r["caption_words"])) for r in notes}
        if len(notes) != len(figures) or annotated != figures:
            raise ValueError(f"Figure annotations disagree with the captions in {pdf.name}")
    body = " ".join(blocks[s] for s in ("intro", "middle", "close"))
    counts = profile(body)
    metrics = {
        "paper": entry["paper"],
        "year": entry["year"],
        "pages": text.count("\f"),
        "sections": entry["sections"],
        "refs": entry["refs"],
        "figures": len(figures),
        "first_fig_page": min(p for p, _ in figures.values()),
        "fig_caption_median": statistics.median(n for _, n in figures.values()),
        "tables": len(tables),
        "algorithms": entry["algorithms"],
        **{"body_" + k: v for k, v in counts.items()},
        "numbers_per_100": round(100 * counts["numbers"] / counts["words"], 1),
        "we_per_1000": round(1000 * counts["we"] / counts["words"], 1),
        "modals_per_1000": round(1000 * counts["modals"] / counts["words"], 1),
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
