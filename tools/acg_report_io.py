"""Formatting and exact checks for numerical follow-up tables. Standard library only."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/research/acg-followup"
HISTORY = ROOT / "results/research/acg-exchange"
DOC = ROOT / "docs/research/acg-followup"
TEX = DOC / "manuscript" / "tables"


def require(test: bool, message: str):
    if not test:
        raise ValueError(message)


def sha(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def json_text(data: Any) -> str:
    return json.dumps(data, sort_keys=True, allow_nan=False, indent=2, ensure_ascii=False) + "\n"


def csv_text(rows: list[dict]) -> str:
    require(bool(rows), "empty CSV")
    fields = list(rows[0])
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        require(row.keys() == rows[0].keys(), "inconsistent columns in table")
        require(all(isinstance(v, (float, int, str, type(None))) for v in row.values()), "non-scalar value")
        writer.writerow(row)
    return out.getvalue()


def md_table(fields: Sequence, rows: Sequence, left: int = 1) -> str:
    require(0 <= left <= len(fields), "incorrect number of left-aligned columns")
    sep = ["---" if i < left else "---:" for i in range(len(fields))]

    def line(values):
        require(len(values) == len(fields), "wrong number of table cells")
        require(not any("|" in str(x) for x in values), "unescaped table separator")
        return "| " + " | ".join(str(x) for x in values) + " |"

    return "\n".join([line(fields), line(sep), *(line(row) for row in rows)])


def tex_table(alignment: str, fields: Sequence, rows: Sequence, small=False) -> str:
    """Only accept author-supplied table cells, already escaped for TeX."""
    require(len(alignment) == len(fields), "mismatched TeX header width")
    require(all(len(row) == len(fields) for row in rows), "mismatched TeX row width")

    def line(values):
        return " & ".join(map(str, values)) + r" \\"

    return "\n".join(
        [
            "% Calculated from the reduced records.",
            r"\centering" + (r"\small" if small else ""),
            r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}" + alignment + r"@{}}",
            r"\toprule",
            line(fields),
            r"\midrule",
            *(line(row) for row in rows),
            r"\bottomrule",
            r"\end{tabular*}",
            "",
        ]
    )


def emit(files: dict[Path, str], write: bool = False):
    for path, data in files.items():
        payload = data.encode("utf-8")
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
        require(path.read_bytes() == payload, f"stale output {path.relative_to(ROOT)}")


def name(track: str):
    return track.replace("-", " ").title()


def label(track: str):
    family, number = track.split("-")
    require(family in ("desert", "summer", "winter") and number.isdigit(), "invalid track")
    return family[0].upper() + number


def actions(r: dict) -> int:
    return sum(d["index"] >= 0 for d in r["path"])


def gains(r: dict) -> int:
    return max(0, r["base_ms"] - (r["finish_ms"] or r["base_ms"]))


def pattern(counts: dict) -> str:
    return ", ".join(f"{k} ({n})" for k, n in sorted(counts.items())) or "none"
