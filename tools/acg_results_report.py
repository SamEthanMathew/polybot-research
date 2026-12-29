"""Render a stand-alone scientific results companion from the publication data.

The four-page snapshot covers completed studies only. It is separate from the LNCS paper.
Figures and text use physical points. Each page can be regenerated without
the game, outside URLs, private files or a TeX installation.
"""

import argparse
import io
from contextvars import ContextVar
from functools import lru_cache

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.textpath import TextToPath

if __package__:
    from . import acg_penalty_analysis as study
    from . import acg_penalty_figures as figures
    from . import acg_score_explorer as explorer
    from .acg_horizon_analysis import CUTS
else:
    import acg_penalty_analysis as study
    import acg_penalty_figures as figures
    import acg_score_explorer as explorer
    from acg_horizon_analysis import CUTS

PAPER = study.PAPER / "results-report.pdf"
W, H = 612, 792
LEFT, RIGHT = 46, W - 46
WIDTH = RIGHT - LEFT
INK, MUTED, LINE, LIGHT = "#17283A", "#3F5464", "#C5D1D7", "#F1F5F7"
BLUE, RED, TEAL = "#174F98", "#A84217", "#006B60"
SANS, SERIF = "DejaVu Sans", "DejaVu Serif"
TITLE = "When Can Search Reuse a Fast Racing Replay?"
THEME = {
    **figures.original.MPL,
    "figure.dpi": 120,
    "font.family": SANS,
    "font.size": 9,
    "text.color": INK,
    "axes.labelcolor": INK,
    "axes.edgecolor": MUTED,
    "axes.labelsize": 9,
    "axes.labelpad": 4,
    "axes.titlesize": 10,
    "axes.titlepad": 7,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "ytick.major.pad": 4,
    "xtick.major.pad": 4,
    "legend.fontsize": 8.5,
    "grid.color": LINE,
    "grid.linewidth": 0.45,
    "text.parse_math": False,
}
METADATA = {
    **figures.METADATA,
    "Title": TITLE + " · Results companion",
    "Author": "Sam Ethan Mathew",
    "Subject": "PolyTrack · Numerical comparisons and replay interventions",
}
MEASURE = TextToPath()
SNAPSHOT = ContextVar('snapshot', default=False)


@lru_cache(maxsize=4096)
def measure(text, size, face, bold):
    font = FontProperties(family=face, size=size, weight="bold" if bold else "normal")
    return MEASURE.get_text_width_height_descent(text, font, False)[0]


def signed(value, places=1):
    result = format(value, f"+.{places}f") if value else format(0, f".{places}f")
    return result.replace("-", "−")


def track(name):
    return name.title().replace("-", " ")


def decimal_p(p):
    if p == 1:
        return "1"
    return f"{p:.4f}".lstrip("0")


def interval(pair):
    return "[" + ", ".join(signed(value, 2) for value in pair) + "]"


def box(fig, x, y, w, h, colour):
    fig.add_artist(Rectangle((x / W, 1 - (y + h) / H), w / W, h / H, facecolor=colour, edgecolor="none", zorder=-2))


class Page:
    """A spare journal layout. All table and text measurements use points from the top."""

    def __init__(self, num, section, title, deck):
        self.fig = plt.figure(figsize=(W / 72, H / 72))
        self.text(LEFT, 27, TITLE, 8.6, MUTED)
        pages = len(PAGES)
        if SNAPSHOT.get():
            num, pages = {1: 1, 2: 2, 4: 3, 5: 4}[num], 4
        self.text(RIGHT, 27, f"Results companion    {num} / {pages}", 8.6, MUTED, align="right")
        self.rule(44, INK, 0.8)
        self.text(LEFT, 58, section, 9, TEAL, True)
        self.text(LEFT - 1, 76, title, 19, INK, True, SERIF)
        self.paragraph(108, deck, end=155, size=10.8, leading=14.3)
        self.rule(746)
        self.text(LEFT, 757, "Sam Ethan Mathew   ·   Carnegie Mellon University", 8.5, MUTED)
        self.text(RIGHT, 757, "PolyTrack 0.6.3   ·   Offline simulation", 8.5, MUTED, align="right")

    def text(self, x, y, text, size=10, colour=INK, bold=False, face=SANS, align="left"):
        width = measure(text, size, face, bold)
        start = {"left": x, "right": x - width, "center": x - width / 2}[align]
        assert 27 < start and start + width < W - 27 and y + size < H - 15, (start, width, text)
        self.fig.text(
            x / W,
            1 - y / H,
            text,
            ha=align,
            va="top",
            color=colour,
            family=face,
            weight="bold" if bold else "normal",
            size=size,
        )

    def paragraph(self, y, text, *, end, x=LEFT, width=WIDTH, size=10, leading=13.8, colour=INK):
        line = ""
        for word in text.split():
            candidate = f"{line} {word}" if line else word
            if measure(candidate, size, SANS, False) > width - 1.5:
                assert line, word
                self.text(x, y, line, size, colour)
                y += leading
                line = word
            else:
                line = candidate
        if line:
            self.text(x, y, line, size, colour)
        assert y + size < end, (y, end, line)

    def rule(self, y, colour=LINE, weight=0.6):
        self.fig.add_artist(Line2D([LEFT / W, RIGHT / W], [1 - y / H] * 2, linewidth=weight, color=colour))

    def title(self, y, words):
        self.text(LEFT, y, words, 11, INK, True)

    def note(self, y, text, *, end=736):
        self.paragraph(y, text, end=end, size=8.8, leading=12, colour=MUTED)

    def axes(self, x, y, w, h):
        return self.fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H])

    def table(self, y, headers, data, ends, *, height=18, size=9.3, bold_last=False):
        assert len(headers) == len(ends) and ends[-1] == RIGHT - 4
        for i, row in enumerate([headers, *data]):
            values = list(map(str, row))
            assert len(values) == len(ends)
            heavy = not i or (bold_last and i == len(data))
            top = y + i * height
            if not i or (i % 2 == 0 and not heavy):
                box(self.fig, LEFT, top, WIDTH, height, LIGHT if i else "#E0EBEF")
            if heavy and i:
                self.rule(top)
            previous = LEFT
            for k, (label, x) in enumerate(zip(values, ends, strict=True)):
                w = measure(label, size, SANS, heavy)
                start = x - w if k else x
                assert previous + 3 <= start, (values, previous, start)
                self.text(x, top + (height - size) / 2 - 0.4, label, size, INK, heavy, align="right" if k else "left")
                previous = start + w
        self.rule(y + (len(data) + 1) * height)

    def save(self, book):
        self.fig.canvas.draw()
        bbox = self.fig.get_tightbbox(self.fig.canvas.get_renderer())
        assert bbox.xmin * 72 > 22 and bbox.ymin * 72 > 17
        assert bbox.xmax * 72 < W - 21 and bbox.ymax * 72 < H - 15
        book.savefig(self.fig)
        plt.close(self.fig)


def checkpoint(book):
    rows = pd.read_csv(study.AUDIT / "match_cases.csv")
    sample = rows[(rows.search == "forward") & (rows.lead_ms > 0)].copy()
    sample["single"] = sample.base_ms - sample.single_ms
    sample["track_score"] = sample.base_ms - sample.tracking_ms
    hits = pd.read_csv(study.AUDIT / "offset_finishes.csv")
    forward = hits[hits.search == "forward"]
    assert len(sample) == 161 and sample.outputs.sum() == 176
    assert sample.finish_ms.isna().all() and sample.same_row.all()
    assert (sample.single > 0).sum() == 157 and (sample.track_score > 0).sum() == 99
    assert (sample.best_grid_ms < sample.base_ms).sum() == 1
    assert len(hits) == 14 and len(forward) == 3 and (forward.profile == "desert-1").all()
    assert sorted(forward.gain_ms.tolist()) == [-383, -351, 29]
    page = Page(
        1,
        "Reusing a lap   /   Checkpoint experiment",
        "A close match can still fail to finish",
        "At a checkpoint near halfway, a one-lap score projected a gain for 157 of 161 leading prefixes. "
        "Playing those inputs gave no finish by the starting lap’s time plus two seconds.",
    )
    page.title(162, "Projected time saved at the checkpoint")
    for x, method, label, colour in ((89, "track_score", "Tracking", BLUE), (352, "single", "Single", TEAL)):
        ax = page.axes(x, 205, 204, 135)
        ax.set(xlim=(-3, 116), ylim=(-80, 120), xticks=(0, 25, 50, 75, 100), yticks=(-80, -40, 0, 40, 80, 120))
        ax.grid(axis="y")
        ax.axhline(0, color=MUTED, lw=0.8)
        ax.plot([0, 115], [0, 115], lw=0.8, ls=(0, (3, 2.5)), color=MUTED)
        ax.scatter(sample.lead_ms, sample[method], s=12, c=colour, linewidths=0, alpha=0.69)
        n = (sample[method] > 0).sum()
        ax.set_title(f"{label}  ·  {n} positive", loc="left", color=colour)
        ax.set_xlabel("Observed lead (ms)")
        if x == 89:
            ax.set_ylabel("Projected gain (ms)")
    page.note(
        382,
        "Each dot represents one distinct prefix. The dashed line marks equality with the observed lead. "
        "Both scores use the same reference row here. Single waives the penalties for distance and heading. "
        "Selection for a positive lead favours positive projections. These dots are not a calibration sample.",
        end=428,
    )
    page.title(437, "Every forward-search finish across the timing grid")
    page.paragraph(
        459,
        "We moved the restart point on the original recording by every whole millisecond from −200 to +200. "
        "Just three forward prefixes finished, all on Desert 1. A positive shift skips ahead in the recording.",
        end=505,
    )
    table = []
    for row in forward.sort_values("offset_ms").itertuples():
        table.append(
            [
                signed(row.offset_ms, 0),
                row.lead_ms,
                row.original_gain_ms,
                f"{row.finish_ms / 1000:.3f}",
                signed(row.gain_ms, 0),
            ]
        )
    page.table(
        513,
        ["Shift (ms)", "Lead (ms)", "Own gain (ms)", "New time (s)", "New gain (ms)"],
        table,
        [50, 226, 341, 443, 562],
        height=20,
    )
    page.note(
        604,
        "The start took 25.139 s. Only the +20 ms restart beat it, saving 29 of the original 91 ms. "
        "This offset was found after search and does not enter a budgeted result.",
        end=637,
    )
    page.rule(643)
    page.paragraph(
        657,
        "Of 270 forward searches, 183 improved, 179 changed the prefix at this checkpoint and 176 of "
        "those were ahead. Grouping by start, tick and controls left 161 distinct leaders. The wider grid "
        "included all 164 changed forward prefixes, three from fixed editing and six intact starts. Replaying "
        "the 69,373 trials from tick zero reproduced all 14 finishes and 69,359 nonfinishes.",
        end=728,
    )
    page.save(book)


def progress(book):
    data = study.read(study.OUT / "progress_summary.json")
    stats = data["all"]
    methods = {"own": "Own inputs", "matched": "One match", "aligned": "Aligned"}
    assert all(stats[m]["n"] == 161 for m in methods)
    assert all(stats[m]["snapshots"]["0"]["projected"] == 157 for m in methods)
    assert stats["matched"]["finish"]["missing"] == 161
    assert stats["aligned"]["finish"]["behind"] == 2
    focus = stats["matched"]["next_checkpoint"]
    reached = 161 - focus["missing"]
    page = Page(
        2,
        "Reusing a lap   /   Following the same 161 leads",
        "How far does the lead survive?",
        f"Playing from one match took {reached} of 161 leaders through the next checkpoint. "
        f"Only {focus['ahead']} were still ahead there. None reached the finish by the starting time "
        "plus two seconds. Each branch began with the same improved prefix.",
    )
    page.title(166, "Results at the next mandatory checkpoint")
    labels = ("Ahead", "Tied or behind", "Unreached")
    colours = (TEAL, RED, "#D5DFE6")
    for x, label, colour in zip((188, 276, 408), labels, colours, strict=True):
        box(page.fig, x, 194, 13, 8, colour)
        page.text(x + 18, 192, label, 8.8)
    axis = page.axes(132, 214, 430, 83)
    y = np.arange(3)[::-1]
    totals = np.zeros(3)
    for j, names in enumerate([("ahead",), ("tied", "behind"), ("missing",)]):
        values = [sum(stats[m]["next_checkpoint"][v] for v in names) for m in methods]
        axis.barh(y, values, height=0.7, left=totals, color=colours[j], edgecolor="none")
        for centre, base, n in zip(y, totals, values, strict=True):
            if n >= 8:
                axis.text(base + n / 2, centre, str(n), va="center", ha="center", color=INK if j == 2 else "white")
        totals += values
    assert (totals == 161).all()
    axis.set(yticks=y, yticklabels=list(methods.values()), xticks=(0, 40, 80, 120, 161),
             xlim=(0, 161), ylim=(-0.5, 2.5))
    axis.spines[["left", "bottom"]].set_visible(False)
    axis.tick_params(length=0)
    page.note(
        322,
        "Own inputs use the successful continuation already found by search. One match plays the starting "
        "lap’s keys from the nearest qualifying position. Aligned looks up the next input every tick. "
        "All checkpoints count until the final deadline. The next checkpoint differs by track.",
        end=365,
    )
    page.title(374, "Local estimates one and three seconds after the switch")
    rows = []
    for method, label in methods.items():
        m = stats[method]
        a, b = [m["snapshots"][k] for k in ("1000", "3000")]
        cp = m["next_checkpoint"]
        rows.append([label, f"{a['eligible']} / {a['projected']}", f"{b['eligible']} / {b['projected']}",
                     f"{a['identical']} / {b['identical']}", cp["ahead"], cp["tied"] + cp["behind"], cp["missing"]])
    page.table(
        397,
        ["Branch", "+1 s", "+3 s", "Same inputs", "Ahead", "Tie / late", "Miss"],
        rows,
        [50, 193, 263, 349, 414, 503, 562],
        height=18,
    )
    page.note(
        476,
        "At each snapshot the two counts give eligible matches and positive projections among all 161. "
        "At the cut these were 161 and 157. Same inputs counts suffixes that still copy the successful branch "
        "through 1 s and 3 s. The final columns give exact counts for the checkpoint chart above.",
        end=518,
    )
    page.title(525, "Summer 5   ·   The 59 ms lead in the paper’s opening example")
    example = data["example"]
    rows = []
    for method, label in methods.items():
        row = example[method]
        assert row["lead_ms"] == row["gain_0_ms"] == 59
        fields = [row["gain_1000_ms"], row["gain_3000_ms"], row["next_lead_ms"], row["gain_ms"]]
        rows.append([label, *["—" if v is None else signed(v, 0) for v in fields]])
    page.table(
        549,
        ["Branch", "+1 s est.", "+3 s est.", "CP 6 lead", "Finish gain"],
        rows,
        [50, 230, 329, 441, 562],
        height=18,
    )
    page.note(
        629,
        "Times in ms. Positive values favour the edited lap. A dash indicates no eligible match in the estimate "
        "columns or no crossing by the deadline in the last two columns. Estimates are rounded.",
        end=666,
    )
    page.rule(670)
    page.paragraph(
        684,
        "These snapshots can lose and regain a match. We chose the prefixes from improved laps, "
        "keeping the first run ID for each repeated prefix. Success with the original inputs is guaranteed "
        "by selection. The comparison cannot measure how well the scores rank candidates during search.",
        end=736,
    )
    page.save(book)


def search_progress(book):
    panel = explorer.legacy()
    assert list(panel) == study.DEV
    page = Page(
        4,
        "Five original tracks   /   Full search budgets",
        "How much time does search save?",
        "Multi beat Standard in 19 of 25 pairs, with a median difference of 27 ms across pairs. "
        "Against Single it won 12, tied five and lost eight. The benefit of extra laps remains unclear.",
    )
    page.title(162, "Median verified gain as each search uses its simulation budget")
    styles = {"Standard": (INK, "-"), "Single": (BLUE, (0, (4, 2))), "Multi": (RED, (0, (1.5, 1.3)))}
    values = {m: [] for m in styles}
    table = []
    for j, (name, group) in enumerate(panel.items()):
        base, cap = group["config"]
        ax = page.axes(78 + (j % 3) * 177, 212 + (j // 3) * 132, 132, 86)
        ax.set(xlim=(0, 100), ylim=(-4, 102), xticks=(0, 25, 50, 75, 100), yticks=(0, 25, 50, 75, 100))
        ax.tick_params(length=1.8)
        ax.grid(axis="y")
        ax.set_title(track(name), loc="left")
        if j % 3 == 0:
            ax.set_ylabel("Gain (ms)")
        cells = [track(name), f"{base / 1000:.3f}", f"{cap / 1e9:.2f}"]
        for method, (color, style) in styles.items():
            group_runs = [group[method][s] for s in study.SEEDS]
            assert len(group_runs) == 5
            steps = sorted({0, cap} | {t for run in group_runs for t, _ in run})
            saved = np.array([[max((g for t, g in run if t <= s), default=0) for s in steps] for run in group_runs])
            medians = np.median(saved, axis=0)
            assert max(medians) <= 100 and np.min(np.diff(medians)) >= 0
            ax.step(100 * np.array(steps) / cap, medians, color=color, ls=style, lw=1.5, where="post", label=method)
            values[method].extend(saved[:, -1])
            cells.append(f"{int(medians[-1])} ({sum(saved[:, -1] > 0)}/5)")
        table.append(cells)
    for method, (color, style) in styles.items():
        j = list(styles).index(method)
        y = 364 + j * 18
        page.fig.add_artist(Line2D([434 / W, 461 / W], [1 - y / H] * 2, color=color, ls=style, lw=1.7))
        page.text(469, y - 5, method, 9.2)
    page.text(434, 416, "Horizontal axis", 8.4, MUTED, True)
    page.text(434, 429, "Budget used (%)", 9.2)
    page.note(
        461,
        "Each step is computed from five runs at the same fraction of the track’s cap, retaining the start until "
        "a faster lap is verified. Updates are logged in batches by 16 asynchronous workers. The curves show when "
        "gains became available, without predicting the effect of stopping and restarting search.",
        end=505,
    )
    page.title(515, "Final median gain in ms and number of runs that improved")
    page.table(
        540,
        ["Track", "Start (s)", "Cap (bn)", "Standard", "Single", "Multi"],
        table,
        [50, 205, 277, 374, 468, 562],
        height=18.5,
    )
    page.note(
        660,
        "Cap in billions of 1 ms simulation steps. All methods use the same Pulse proposals. "
        "Single scores against the current reference. Multi also remembers other finished laps.",
        end=690,
    )
    page.paragraph(
        698,
        "The five tracks share seed labels. Flipping whole tracks for Multi versus Standard gives p = .1875. "
        "The clearest gains are on the winter starts. On Desert 1, Standard beat Single on all five seeds.",
        end=741,
    )
    diff = np.array(values["Multi"]) - np.array(values["Standard"])
    assert sum(diff > 0) == 19 and np.median(diff) == 27
    other = np.array(values["Multi"]) - np.array(values["Single"])
    assert sum(other > 0) == 12 and sum(other == 0) == 5 and sum(other < 0) == 8
    page.save(book)


def weights_chart(page, weights):
    keys = list(weights["at"])
    keys.sort(key=float)
    x = np.arange(len(keys))
    axis = page.axes(80, 216, 478, 127)
    cumulative = np.zeros(len(keys))
    for i, (method, label, colour) in enumerate(
        (
            ("relaxed", "Relaxed choice", TEAL),
            ("other", "Other choice", "#CFDCE1"),
            ("standard", "Standard choice", BLUE),
        )
    ):
        n = np.asarray([weights["at"][k][method] for k in keys])
        axis.barh(x, n, height=0.72, left=cumulative, color=colour, edgecolor="none", label=label)
        for j, count in enumerate(n):
            if count > 22:
                axis.text(
                    cumulative[j] + count / 2,
                    j,
                    str(count),
                    ha="center",
                    va="center",
                    color=INK if i == 1 else "white",
                    size=8.0,
                )
        cumulative += n
    assert (cumulative == 400).all()
    axis.set(
        yticks=x,
        yticklabels=[f"{float(k) * 100:g}%" for k in keys],
        ylim=(len(keys) - 0.5, -0.5),
        xlim=(0, 400),
        xticks=np.arange(0, 401, 100),
    )
    axis.spines[["bottom", "left"]].set_visible(False)
    axis.tick_params(length=0)
    axis.legend(
        ncols=3,
        frameon=False,
        bbox_to_anchor=(0.5, 1.02),
        loc="lower center",
        columnspacing=2,
        borderaxespad=0,
        handlelength=1.3,
        handletextpad=0.55,
    )


def first_choices(book):
    study1 = study.read(study.OUT / "development_summary.json")
    timing = study.read(study.OUT / "timing_summary.json")["all"]
    weights = study.read(study.OUT / "weight_summary.json")["all"]
    sensitive = None if SNAPSHOT.get() else study.read(study.OUT / "refined_summary.json")["all"]
    assert weights["at"]["0.50"] == {"standard": 382, "other": 7, "relaxed": 11}
    assert timing["still_different"] == 400 and timing["relaxed"]["kept_original_inputs"] == 238
    assert weights["other_inputs"] == 274 and (sensitive is None or sensitive["changed"] == 84)

    page = Page(
        5,
        "Five original tracks   /   Controlled first passes",
        "What changes the first edit?",
        "The two rules chose different controls on the first segment in 375 passes and on the second in 25. "
        "At that decision Standard kept the unedited segment 398 times. Relaxed always chose an edit.",
    )
    page.title(161, "Which input wins as we vary the share of tracking penalties retained?")
    weights_chart(page, weights)
    page.note(
        368,
        "Each row re-ranks the same 400 pools. At 50% weight, 382 choices matched Standard, 11 matched "
        "Relaxed and seven matched neither. Across all weights, a third choice won over a nonzero interval in "
        "274 pools. These comparisons use the original timing and cannot establish lap times at intermediate weights.",
        end=415,
    )
    page.title(421, "What reaches the finish and what actually improves?")
    c = study1["continuous"]["all"]["arms"]
    o = study1["isolated"]["all"]["arms"]
    single = study1["comparison_to_single"]["all"]["arms"]["single"]
    table = []
    for name, row in (
        ("Standard", c["standard"]),
        ("Relaxed", c["relaxed"]),
        ("Single", single),
        ("Standard subset", o["repeat"]),
        ("Once", o["once"]),
    ):
        table.append(
            [name, row["attempts"], row["finishes"], row["improved"], row["saved_ms"], f"{row['ticks'] / 1e9:.3f}"]
        )
    if sensitive:
        corrected = sensitive["refined"]
        table.append(
            [
                "Refined Once",
                200,
                corrected["finished"],
                corrected["improved"],
                corrected["saved_ms"],
                f"{corrected['steps'] / 1e9:.3f}",
            ]
        )
    page.table(
        446,
        ["Planner", "Passes", "Finishes", "Gains", "Saved (ms)", "Steps (bn)"],
        table,
        [50, 236, 323, 382, 475, 562],
        height=18.4,
    )
    page.note(
        584,
        "Saved time sums positive gains, assigning zero to failures, slower finishes and ties. "
        "All 200-pass rows use the same subset. Once switches to the Relaxed choice at the first "
        "dispute and uses Standard thereafter. Steps include reused passes and exclude duplicate checks.",
        end=631,
    )
    page.rule(639)
    if not sensitive:
        page.paragraph(
            652,
            "Across 51,600 candidate endpoints we refined only the matched time, by at most 0.5 ms. "
            "Standard kept all 400 choices. Relaxed changed 162, including 79 switches between tied inputs. "
            "The two policies still disagreed in all 400 pools. These are rankings at a single choice. "
            "No subsequent lap times are inferred from this sensitivity check.",
            end=733,
        )
        page.save(book)
        return
    diff = sensitive["refined_vs_standard"]
    page.paragraph(
        652,
        "Finer timing changed 162 of 400 Relaxed choices, breaking 79 ties. Standard kept all 400. "
        "In the 200-pass subset it changed 84 choices, including nine of Once’s 14 wins. "
        f"Refining only that choice gave {diff['wins']} wins, {diff['ties']} ties and {diff['losses']} losses "
        f"against Standard, a mean of {signed(diff['mean_ms'], 3)} ms versus +0.470 for Once. "
        "We chose this sensitivity check after seeing the original outcomes.",
        end=733,
    )
    page.save(book)


def reconnection(book):
    data = study.read(study.OUT / "horizon_summary.json")
    first = data["forward"]
    figures.curves(data)
    sections = [first[str(h)] for h in CUTS]
    summaries = [c["all"] for c in sections]
    labels = ("summer-5.human", "summer-5.tas", "winter-3.tas", "winter-5.tas", "desert-1.tas", "summer-7.tas")
    assert all(set(c["starts"]) == set(labels) for c in sections)
    a, b = summaries[0]["matched"], summaries[-1]["matched"]
    page = Page(
        3,
        "Reusing a lap   /   Time remaining",
        "How late can the car switch back?",
        f"With 0.5 s left on the original clock, playing from the nearest qualifying row beat the start in "
        f"{a['gains']} of 183 cases. With 16 s left it did so in {b['gains']}. We kept the same improved "
        "forward-search laps at all 12 cuts, whether or not they led.",
    )
    page.title(162, "Percentage beating each start after a single match")
    grid = []
    names = []
    for name in labels:
        stats = [c["starts"][name] for c in sections]
        n = stats[0]["outputs"]
        assert all(s["outputs"] == n for s in stats)
        grid.append([100 * s["matched"]["gains"] / n for s in stats])
        title = track(name.split(".")[0])
        if title == "Summer 5":
            title += " board" if name.endswith("human") else " TAS"
        names.append(f"{title}  ({n})")
    grid.append([100 * c["matched"]["gain_fraction"] for c in summaries])
    names.append("All  (183)")
    values = np.asarray(grid)
    grid_ax = page.axes(160, 190, 402, 137)
    colors = mpl.colors.LinearSegmentedColormap.from_list("counts", ["#F1F6F6", "#81BBB2", "#00544C"])
    # Draw as vector quadrilaterals so cells and text stay sharp at any magnification.
    grid_ax.pcolormesh(values, cmap=colors, vmin=0, vmax=100, linewidth=0.9, edgecolors="white")
    grid_ax.set(
        xticks=np.arange(len(CUTS)) + 0.5,
        xticklabels=[f"{h / 1000:g}" for h in CUTS],
        yticks=np.arange(7) + 0.5,
        yticklabels=names,
        ylim=(7, 0),
    )
    grid_ax.tick_params(length=0)
    grid_ax.spines[:].set_visible(False)
    grid_ax.set_xlabel("Seconds left on the starting clock")
    for (j, i), value in np.ndenumerate(values):
        grid_ax.text(
            i + 0.5,
            j + 0.5,
            str(round(value)),
            size=8.6,
            va="center",
            ha="center",
            color="white" if value > 66 else INK,
            weight="bold" if j == 6 else "normal",
        )
    page.note(
        366,
        "Each row gives the number of search outputs in parentheses. The two Summer 5 rows use separate "
        "leaderboard and tool-assisted starts. Darker cells mean higher rates. Missing matches count as no gain.",
        end=400,
    )
    page.title(403, "Counts for the same 183 outputs at every cut")
    rows = []
    for h, s in zip(CUTS, summaries, strict=True):
        m = s["matched"]
        rows.append(
            [
                f"{h / 1000:g}",
                s["matches"],
                m["finishes"],
                m["gains"],
                m["changed_suffix_gains"],
                f"{m['distinct_gains']}/{s['distinct_prefixes']}",
                s["clock"]["gains"],
                s["aligned"]["gains"],
            ]
        )
    page.table(
        427,
        ["Left (s)", "Hits", "Finish", "Gain", "Changed", "Distinct", "Clock", "Aligned"],
        rows,
        [50, 151, 214, 266, 344, 420, 486, 562],
        height=15.6,
        size=8.9,
    )
    page.note(
        640,
        "Hits count states within 2 m and 30° of a stored row. Finish and Gain count matched continuations "
        "within the two-second allowance and strictly faster than the start, respectively. Changed counts gains "
        "with different suffix inputs from the successful lap. Distinct weights each prefix once. Clock and "
        "Aligned give gains using the original clock or looking up inputs afresh every tick.",
        end=697,
    )
    wins = sum(s["matched"]["better_than_own"] for s in summaries)
    page.paragraph(
        702,
        f"Across cuts, {wins} matched continuations beat the search output itself. These post-search tests "
        "never update a search result. The repeated cuts do not identify a universal switching time.",
        end=740,
    )
    page.save(book)


def transfer_effects(book):
    data = study.read(study.OUT / "transfer_summary.json")
    names, values = figures.paired(data)
    intervals = np.array([data["tracks"][t]["mean_ci95_ms"] for t in names])
    means = values.mean(axis=1)
    test = data["sign_flip"]
    decision = {
        "unresolved": "The primary test leaves the direction unresolved.",
        "advantage": "The primary test favours Relaxed on this panel.",
        "reversal": "The primary test favours Standard on this panel.",
    }[data["decision"]]
    page = Page(
        6,
        "Eleven further tracks   /   Paired searches",
        "Does the score transfer to new tracks?",
        f"Across 55 pairs, Relaxed won {data['wins']}, tied {data['ties']} and lost {data['losses']}. "
        f"The equal-track mean was {signed(data['mean_ms'], 2)} ms. "
        f"The two-sided whole-track test gave p = {decimal_p(test['p'])}. {decision}",
    )
    page.title(159, "Mean time difference per track with 95% intervals")
    ax = page.axes(119, 185, 381, 179)
    y = np.arange(11)[::-1]
    ax.set(ylim=(-0.55, 10.55), yticks=y, yticklabels=[track(t) for t in names])
    ax.tick_params(axis="y", length=0, pad=7)
    ax.spines.left.set_visible(False)
    ax.grid(axis="x")
    ax.axvline(0, color=MUTED, lw=0.9)
    lo, hi = min(-1, intervals.min()), max(1, intervals.max())
    ax.set_xlim(lo - 0.06 * (hi - lo), hi + 0.06 * (hi - lo))
    ax.set_xlabel("Standard time − Relaxed time (ms)     ·     Positive favours Relaxed")
    for m, limits, ypos in zip(means, intervals, y, strict=True):
        assert limits[0] <= m <= limits[1]
        colour = TEAL if m > 0 else RED if m < 0 else INK
        ax.hlines(ypos, *limits, color=colour, linewidth=1.35)
        ax.scatter(m, ypos, color=colour, s=20, marker="D", zorder=3, edgecolor="white", lw=0.42)
        ax.text(
            1.164,
            ypos,
            signed(m),
            ha="right",
            va="center",
            color=colour,
            transform=ax.get_yaxis_transform(),
            size=8.6,
            weight="bold",
        )
    page.note(
        405,
        "Intervals resample the five pairs within each track 20,000 times. They measure variation on these "
        "fixed starts. The primary test flips whole tracks. It counts ties and assumes independent sign symmetry.",
        end=438,
    )
    page.title(441, "All paired differences in ms, ordered by replicate")
    table = []
    for name, differences in zip(names, values, strict=True):
        r = data["tracks"][name]
        wtl = " / ".join(str(r[k]) for k in ("wins", "ties", "losses"))
        table.append([track(name), *(signed(v, 0) for v in differences), wtl])
    page.table(
        464,
        ["Track", "0", "1", "2", "3", "4", "W / T / L"],
        table,
        [50, 197, 256, 316, 376, 436, 562],
        height=15.4,
        size=8.9,
    )
    lo, hi = data["leave_one_out_range_ms"]
    page.note(
        660,
        f"The 95% interval for the mean was {interval(data['within_track_ci95_ms']['mean'])} ms "
        f"resampling pairs within tracks, and {interval(data['whole_track_ci95_ms']['mean'])} ms "
        f"resampling whole tracks. Leaving out one track at a time gave means from {signed(lo, 2)} to "
        f"{signed(hi, 2)} ms.",
        end=698,
    )
    page.paragraph(
        702,
        f"Of 2,048 sign assignments, {test['extreme']:,} gave a mean at least as large in absolute value. "
        "We kept all eleven tracks and retained the start whenever search found no gain.",
        end=739,
    )
    page.save(book)


def budgets(book):
    data = study.read(study.OUT / "transfer_summary.json")
    panel = explorer.shorter()
    standard = data["arms"]["standard"]
    relaxed = data["arms"]["relaxed"]
    time = sum(arm["cpu_us"] for arm in (standard, relaxed)) / 3.6e9
    steps = sum(arm["ticks"] for arm in (standard, relaxed)) / 1e9
    page = Page(
        7,
        "Eleven further tracks   /   Search progress",
        "What does a short budget buy?",
        "The shorter searches used one sequential planner per job and one fifth of the original lap-scaled cap. "
        f"Standard improved {standard['improved']} of 55 starts and Relaxed improved {relaxed['improved']}. "
        "These are new streams on different tracks.",
    )
    page.title(161, "Verified results at each fraction of the cap")
    left = page.axes(87, 223, 196, 125)
    right = page.axes(358, 223, 194, 125)
    for axis, heading, ylabel in ((left, "At least one gain", "Searches (%)"), (right, "Mean gain", "Time saved (ms)")):
        axis.set_title(heading, loc="left")
        axis.set(xlim=(0, 101), xlabel="Budget used (%)", ylabel=ylabel, xticks=[0, 25, 50, 75, 100])
        axis.grid(axis="y")
    left.set_ylim(-2, 101)
    right.set_ylim(bottom=0)
    high = 0
    lines = []
    for name, colour, style in [("Standard", INK, "-"), ("Relaxed", TEAL, (0, (4, 1.7)))]:
        traces = [(r["config"][1], changes) for r in panel.values() for changes in r[name].values()]
        assert len(traces) == 55
        # Integrate at every recorded step. Tied step fractions enter simultaneously.
        ticks = {0.0, 1.0}
        for cap, trace in traces:
            ticks.update(n / cap for n, _ in trace)
        ticks = sorted(ticks)
        y = np.array([[max((g for n, g in trace if n / cap <= s), default=0) for s in ticks] for cap, trace in traces])
        improved = (y > 0).mean(axis=0) * 100
        gain = y.mean(axis=0)
        assert data["arms"][name.lower()]["mean_gain_ms"] == gain[-1]
        assert data["arms"][name.lower()]["improved"] == sum(y[:, -1] > 0)
        high = max(high, gain[-1])
        line = left.step(np.array(ticks) * 100, improved, where="post", color=colour, lw=1.6, ls=style, label=name)[0]
        lines.append(line)
        right.step(np.array(ticks) * 100, gain, where="post", color=colour, lw=1.6, ls=style)
    right.set_ylim(-0.02 * max(1, high), max(1, high * 1.1))
    page.fig.legend(handles=lines, ncols=2, frameon=False, loc="center", bbox_to_anchor=(0.50, 1 - 185 / H))
    page.note(
        389,
        "Zero gain is counted whenever a job has yet to improve. The first-gain curve keeps jobs with no gain "
        "in the denominator to the cap. The second panel averages the best retained gain over all 55 runs per arm.",
        end=425,
    )
    page.title(431, "Paired differences at four budget cuts")
    rows = []
    for percent in ("25", "50", "75", "100"):
        c = data["percent_of_cap"][percent]
        rows.append(
            [percent + "%", c["wins"], c["ties"], c["losses"], signed(c["mean_ms"], 2), signed(c["median_ms"], 1)]
        )
    page.table(
        455,
        ["Cut", "Wins", "Ties", "Losses", "Mean (ms)", "Median (ms)"],
        rows,
        [50, 184, 253, 335, 445, 562],
        height=18.5,
        bold_last=True,
    )
    page.note(
        559,
        "Positive values favour Relaxed. We counted updates completed at or before each cutoff. "
        "Only the last row enters the whole-track test. Earlier rows describe these same runs.",
        end=593,
    )
    page.title(602, "How to read the budgets")
    page.paragraph(
        625,
        f"Standard finished {standard['finishes']:,} of {standard['completed']:,} completed attempts "
        f"({standard['finish_rate']:.1%}). Relaxed finished {relaxed['finishes']:,} of {relaxed['completed']:,} "
        f"({relaxed['finish_rate']:.1%}). We charged incomplete attempts but excluded them from these rates. "
        f"The 110 jobs used {steps:.3f} billion of 30.880 billion available steps and {time:.1f} summed CPU hours.",
        end=689,
    )
    page.note(
        695,
        "The engine and recordings stay private. All retained times were checked headlessly. "
        "No automated lap was uploaded. This companion documents the author draft. OpenAI Codex assisted with "
        "experiments, analysis, figures and writing. The plots use numerical data from the replication archive.",
        end=742,
    )
    page.save(book)


PAGES = [checkpoint, progress, reconnection, search_progress, first_choices, transfer_effects, budgets]


def render_snapshot():
    stream = io.BytesIO()
    token = SNAPSHOT.set(True)
    try:
        with mpl.rc_context(THEME), PdfPages(stream, metadata=METADATA) as book:
            for draw in (checkpoint, progress, search_progress, first_choices):
                draw(book)
            assert book.get_pagecount() == 4
        return stream.getvalue()
    finally:
        SNAPSHOT.reset(token)


def render():
    stream = io.BytesIO()
    with mpl.rc_context(THEME), PdfPages(stream, metadata=METADATA) as book:
        for draw in PAGES:
            draw(book)
        assert book.get_pagecount() == len(PAGES) == 7
    return stream.getvalue()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--snapshot", action="store_true")
    args = cli.parse_args()
    payload = render_snapshot() if args.snapshot else render()
    if args.write:
        PAPER.write_bytes(payload)
    assert payload == PAPER.read_bytes()
    print("Reproduced the results companion.")
