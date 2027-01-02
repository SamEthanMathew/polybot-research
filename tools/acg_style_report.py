"""Rebuild the ACG guide's two vector charts and offline reader from counts and original annotations."""

from __future__ import annotations

import argparse
import csv
import json
import re
from html import escape
from pathlib import Path
from statistics import median

STYLE = Path(__file__).resolve().parents[1] / "docs/research/acg-followup/style"
NAMES = {
    "uct": "Accelerated UCT",
    "adaptive": "Adaptive playouts",
    "einstein": "EinStein",
    "farkle": "Farkle",
    "curling": "Curling",
    "tspin": "Tetris",
    "decompose": "Decomposition",
    "halving": "Sequential halving",
    "ludii": "Ludii",
    "stockfish": "Endgames",
    "infer": "Go inference",
    "wind": "Wind",
    "zone": "Relevance zones",
    "diversity": "Go diversity",
    "evolution": "Whole turns",
}
WINNERS = ("uct", "adaptive", "einstein")
ROLES = {
    "1": ("C", "Case", "#116467"),
    "2": ("M", "Method", "#334E85"),
    "3": ("R", "Measured result", "#994113"),
    "4": ("S", "Solution", "#724481"),
    "5": ("G", "Game setting", "#53616C"),
}
# Axis limits apply only within rows. They include both drafts.
MEASURES = [
    ("abstract_words", "Abstract words", 250),
    ("abstract_sentences", "Abstract sentences", 15),
    ("abstract_numbers", "Numerals in abstract", 20),
    ("intro_words", "Introduction words", 700),
    ("body_mean", "Words per sentence", 35),
    ("body_short_pct", "Under 10 words (%)", 40),
    ("body_long_pct", "30 words or more (%)", 50),
    ("numbers_per_100", "Numerals per 100 words", 10),
    ("body_we_start_pct", "Open with “We” (%)", 20),
    ("fig_caption_median", "Median caption words", 50),
    ("figures", "Figures", 12),
    ("tables", "Tables", 6),
    ("refs", "References", 25),
]
INK, GRAY, MIST = "#142F40", "#415B6C", "#F1F5F7"
BEFORE, AFTER = "#A0441D", "#006963"


def rows(name):
    with (STYLE / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def box(x, y, w, h, color, radius=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"/>'


def label(x, y, value, size=17, color=INK, weight=400, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" fill="{color}" font-weight="{weight}" font-size="{size}" '
        f'text-anchor="{anchor}">{escape(str(value))}</text>'
    )


def frame(title, desc, h, elements):
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1020 {h}" width="1020" height="{h}" '
            'role="img" aria-labelledby="title description">',
            f'<title id="title">{escape(title)}</title>',
            f'<desc id="description">{escape(desc)}</desc>',
            box(0, 0, 1020, h, "white"),
            '<g font-family="Arial, Liberation Sans, sans-serif" style="font-variant-numeric:tabular-nums">',
            label(28, 38, title, 27, INK, 700),
            *elements,
            "</g>",
            "</svg>",
            "",
        ]
    )


def old(x, y):
    return f'<circle cx="{x}" cy="{y}" r="5" stroke="{BEFORE}" stroke-width="3" fill="white"/>'


def new(x, y):
    return f'<path d="M{x} {y - 7} l7 7 -7 7 -7 -7Z" fill="{AFTER}"/>'


def comparison():
    data = {row["paper"]: row for row in rows("metrics.csv")}
    if data.keys() != NAMES.keys() | {"before", "revised"}:
        raise ValueError("Unexpected selection")
    recent = [key for key in NAMES if int(data[key]["year"]) >= 2023]
    marks = [
        box(29, 67, 39, 6, "#A3B6C1", 3),
        box(48, 60, 3, 20, INK),
        label(80, 76, "Published range and median", 16),
        old(340, 70),
        label(356, 76, "Original", 16, BEFORE, 700),
        new(448, 70),
        label(464, 76, "Revision", 16, AFTER, 700),
        label(989, 76, "Each row has its own scale, starting at zero.", 16, GRAY, 400, "end"),
        box(18, 94, 984, 39, INK, 3),
        label(30, 120, "Measure", 16, "white", 700),
        label(397, 120, "Spread across 15 papers", 16, "white", 700, "middle"),
    ]
    columns = (580, 672, 766, 860, 954)
    for x, col in zip(columns, ("All", "Recent", "Winners", "Original", "Revision"), strict=True):
        marks.append(label(x, 120, col, 16, "white", 700, "middle"))
    for i, (key, title, top) in enumerate(MEASURES):
        y = 155 + 38 * i
        if i % 2 == 0:
            marks.append(box(18, y - 19, 984, 38, MIST))
        sample = [float(data[k][key]) for k in NAMES]
        value = [median([float(data[k][key]) for k in group]) for group in (NAMES, recent, WINNERS)]
        value.extend(float(data[k][key]) for k in ("before", "revised"))
        if min(sample + value) < 0 or max(sample + value) > top:
            raise ValueError(f"Limit for {key} excludes a measurement")
        positions = (min(sample), max(sample), value[0], value[3], value[4])
        a, b, m, earlier, revision = [round(271 + v / top * 248, 2) for v in positions]
        marks += [
            label(30, y + 6, title),
            box(271, y - 1, 248, 2, "#D8E1E5"),
            box(a, y - 3, round(b - a, 2), 6, "#A3B6C1", 3),
            box(round(m - 1.5, 2), y - 11, 3, 22, INK),
            old(earlier, y + 6),
            new(revision, y - 6),
        ]
        for j, (x, v) in enumerate(zip(columns, value, strict=True)):
            color = BEFORE if j == 3 else AFTER if j == 4 else INK
            marks.append(label(x, y + 6, f"{v:g}", 17, color, 700 if j in (0, 4) else 400, "middle"))
    marks += [
        label(
            28, 661, "All, Recent and Winners give medians for 15 chapters, six from 2023–25 and three Best Papers.", 16
        ),
        label(
            28,
            686,
            "Sentence and language measures use the body. Counts are estimates from the typeset text.",
            16,
            GRAY,
        ),
    ]
    return frame(
        "How the PolyTrack draft compares with 15 ACG papers",
        "The abstract fell from 217 to 151 words. The mean body sentence grew from 12.9 to 16.9 words. "
        "The published sample median is 20.5. The revision still contains more numerals per word than any chapter.",
        710,
        marks,
    )


def symbol(role, x, y):
    letter, _, colour = ROLES[role]
    return [
        box(x - 17, y - 12, 34, 24, colour, 4),
        label(x, y + 6, letter, 16, "white", 700, "middle"),
    ]


def sequence():
    notes = rows("figures/chapters.csv")
    if [v["paper"] for v in notes] != list(NAMES):
        raise ValueError("Unexpected chapter order")
    figures = "".join(r["sequence"] for r in notes)
    marks = []
    for x, code in zip((48, 202, 380, 639, 824), ROLES, strict=True):
        marks.extend(symbol(code, x, 76))
        marks.append(label(x + 26, 82, f"{ROLES[code][1]} ({figures.count(code)})", 16))
    marks.extend([box(18, 106, 984, 39, INK, 3), label(31, 132, "Chapter", 16, "white", 700)])
    for j in range(11):
        marks.append(label(357 + 44 * j, 132, j + 1, 16, "white", 700, "middle"))
    for x, column in ((885, "Total"), (957, "First p.")):
        marks.append(label(x, 132, column, 16, "white", 700, "middle"))
    for i, r in enumerate(notes):
        y = 164 + 33 * i
        if i % 2 == 0:
            marks.append(box(18, y - 16, 984, 33, MIST))
        marks.append(label(31, y + 6, r["year"], 17, GRAY))
        marks.append(label(86, y + 6, NAMES[r["paper"]], 17, INK, 700 if r["paper"] in WINNERS else 400))
        if r["paper"] in WINNERS:
            marks.extend(
                [box(261, y - 11, 57, 22, "#F9E6AF", 4), label(289, y + 5, "BEST", 14, "#563800", 700, "middle")]
            )
        if len(r["sequence"]) != int(r["total"]) or len(r["sequence"]) > 11:
            raise ValueError("Figure sequence overflows the chart")
        for j, role in enumerate(r["sequence"]):
            marks.extend(symbol(role, 357 + 44 * j, y))
        marks.append(label(885, y + 6, r["total"], 17, INK, 700, "middle"))
        marks.append(label(957, y + 6, r["first_figure_page"], 17, GRAY, 400, "middle"))
    marks += [
        label(28, 674, "Read from left to right in figure order. First p. counts from page one of each chapter.", 16),
        label(
            28,
            698,
            "BEST marks three verified award winners. Every winner uses a case. The order of figures varies.",
            16,
            GRAY,
        ),
    ]
    return frame(
        "What each of the 64 numbered figures explains",
        "Each row lists the main purpose of each figure in one chapter. The three Best Papers have two, three "
        "and eleven figures. Nine of fifteen chapters start with a case or method.",
        720,
        marks,
    )


def table(text, header):
    body = text.split("| " + header, 1)[1].split("\n\n", 1)[0].splitlines()[2:]
    return [[s.strip() for s in row.strip("|").split("|")] for row in body]


def reader_data():
    guide = (STYLE / "README.md").read_text(encoding="utf-8")
    framing = (STYLE / "framing.md").read_text(encoding="utf-8")
    papers = table(guide, "ACG and published chapter")[:-2]
    frames = table(framing, "Study · opening")[:-1]
    notes = table(guide, "Chapter | How the argument works")
    annotated = rows("figures/figures.csv")
    profiles = {r["paper"]: r for r in rows("metrics.csv")}
    doi = {r["paper"]: r["doi"] for r in rows("passages.csv")}
    award_lines = guide.split("- The [2011", 1)[1].split("- I left award status", 1)[0]
    sources = re.findall(r"\]\((https://[^)]+)\)", award_lines)
    awards = dict(zip((*WINNERS, "farkle"), sources, strict=True))
    chapters = []
    for key, paper, frame_row, note in zip(NAMES, papers, frames, notes, strict=True):
        link = "https://doi.org/" + doi[key]
        if link not in paper[0] or link not in frame_row[0] or profiles[key]["year"] not in note[0]:
            raise ValueError(f"Misaligned reading notes for {key}")
        intro, abstract, close = frame_row[1:]
        how, use = note[1:]
        _, title = paper[0].split("[", 1)
        chapters.append(
            dict(
                key=key,
                short=NAMES[key],
                title=title.split("](", 1)[0],
                link=link,
                award=awards.get(key),
                winner=key in WINNERS,
                pages=frame_row[0].split(" · ")[-1],
                intro=intro,
                abstract=abstract,
                close=close,
                how=how,
                use=use,
                figures=[r for r in annotated if r["paper"] == key],
            )
        )
    return dict(chapters=chapters, metrics=profiles, roles=ROLES)


def reader():
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    if template.count("@@STUDY@@") != 1:
        raise ValueError("Expected one offline data block")
    payload = json.dumps(reader_data(), ensure_ascii=False, separators=(",", ":"))
    return template.replace("@@STUDY@@", payload.replace("<", r"\u003c"))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true", help="Update both charts and the offline reader")
    args = cli.parse_args()
    for name, graphic in (
        ("comparison.svg", comparison()),
        ("figures/sequence.svg", sequence()),
        ("explore.html", reader()),
    ):
        path = STYLE / name
        if args.write:
            path.write_text(graphic, encoding="utf-8")
        if path.read_bytes() != graphic.encode():
            raise ValueError(f"Stale file {name}")
        print(f"Verified {name}")


if __name__ == "__main__":
    main()
