"""Illustrated companion. Writes only in docs/paper/acg2027/dec24."""

import argparse
import io
import json

import acg_penalty_figures as originals
import acg_results_report as report
import matplotlib as mpl
import numpy as np
import pandas as pd
from acg_dec24 import DOC, D
from acg_results_report import BLUE, INK, MUTED, RED, TEAL, Page, box, track
from matplotlib.backends.backend_pdf import PdfPages

stats = json.loads((D / "summary.json").read_text())


def exchange(book):
    counts = pd.read_csv(D / "swaps.csv")
    sep = pd.read_csv(D / "separation.csv")
    paired = counts[counts.track.eq("Both available")].set_index("donor")
    n = stats["swap"]["both"]
    assert n == 122 and paired.transferred.sum() == 0
    p = Page(
        8,
        "24 December    /    One changed decision",
        "Do the same controls still work?",
        "Two searches chose different inputs within two seconds of the start. Both then used "
        "Standard. In 122 of 200 pairs both finished, so each continuation could be tested on both cars.",
    )
    p.title(168, "Finishes by the original time plus two seconds")
    p.text(50, 202, "Starting inputs", 9, MUTED, True)
    for j, label in enumerate(["Standard continuation", "Once continuation"]):
        p.text(274 + 194 * j, 191, label, 9, INK, True, align="center")
    for i, arm in enumerate(["standard", "once"]):
        top = 211 + 43 * i
        p.text(50, top + 13, arm.title(), 10, INK, True)
        for j, d in enumerate(["standard", "once"]):
            x = 274 + 194 * j
            m = int(paired.loc[d, "available" if i == j else "transferred"])
            box(p.fig, x - 96, top, 192, 40, "#DAF1EC" if i == j else "#F6E9E2")
            p.text(x, top + 10, f"{m} / {n}", 13, TEAL if i == j else RED, True, align="center")
    p.note(
        305,
        "Each column fixes the remaining controls. On the diagonal we replayed the original lap from tick "
        "zero. Off the diagonal we exchanged the remainder at the same elapsed tick. Both directions failed "
        "in every pair. The median separation in these 122 pairs was 1.25 cm.",
        end=349,
    )
    p.title(363, "How long did the two cars stay close under identical future inputs?")
    series = sep[sep.group.eq("all")]
    ax = p.axes(91, 400, 448, 122)
    ax.set(
        xlim=(-0.18, 8.18),
        ylim=(0, 114),
        xticks=series.elapsed_ms / 1000,
        yticks=[0, 25, 50, 75, 100],
        xlabel="Seconds after the disputed segment",
        ylabel="Within tolerances (%)",
    )
    ax.grid(axis="y")
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.plot(series.elapsed_ms / 1000, series.near / series.n * 100, color=BLUE, marker="o", lw=1.5, ms=4)
    for x in series.itertuples():
        ax.annotate(
            f"{x.near}/{x.n}",
            (x.elapsed_ms / 1000, x.near / x.n * 100),
            xytext=(0, 7),
            textcoords="offset points",
            ha="center",
            fontsize=8.2,
            color=BLUE,
            weight="bold",
        )
    p.note(
        571,
        "Each available continuation supplies one comparison at each tick. We compare both cars at equal "
        "elapsed times, with a 2 m distance limit and 30° heading limit. They can move back inside the limits. "
        "The two futures in a pair share the same two starting states.",
        end=621,
    )
    p.title(628, "What if we use every available recording?")
    p.paragraph(
        651,
        "All 178 Standard and 135 Once continuations reproduced their own times. None finished on the "
        "other prefix. This includes 264 continuations that differed from the original lap’s remaining inputs. "
        "The 87 unsuccessful searches supplied no tape.",
        end=702,
        size=9.5,
        leading=12.5,
    )
    check = stats["retiming"]
    p.note(
        704,
        f"On the 244 exchanges with two recordings, a single match shifted {check['changed_tick']} start ticks. "
        f"One match gave {check['outcomes']['match']['finishes']} finishes and repeated position alignment gave "
        f"{check['outcomes']['aligned']['finishes']}. These checks leave open what further repair could achieve.",
        end=740,
    )
    p.save(book)


def copying(book):
    data = pd.read_csv(D / "copying.csv")
    groups = data.groupby("arm").sum(numeric_only=True)
    assert groups.loc["standard", "copy"] == 735 and groups.loc["relaxed", "copy"] == 3
    p = Page(
        9,
        "24 December    /    Eleven-track search audit",
        "What did a finished pass accomplish?",
        "With tighter tracking, 735 of the 1,201 finishes reproduced the current best inputs exactly. "
        "With two penalties waived inside the same gate, only 3 of 918 finishes did so.",
    )
    p.title(169, "Outcomes per completed search attempt")
    labels = ["Exact copy", "Other tie", "Slower", "Failed", "Improved"]
    cols = ["copy", "tied", "slower", "failed", "improved"]
    colors = [BLUE, "#849785", "#C4CFD8", RED, TEAL]
    ax = p.axes(121, 211, 425, 70)
    left = np.zeros(2)
    order = ["standard", "relaxed"]
    for k, c in zip(cols, colors, strict=True):
        w = (100 * groups[k] / groups.completed).loc[order].to_numpy()
        ax.barh([1, 0], w, left=left, height=0.62, color=c)
        left += w
    ax.set(
        yticks=[1, 0],
        yticklabels=["Standard", "Relaxed"],
        xticks=[0, 25, 50, 75, 100],
        xlim=(0, 100),
        xlabel="Share of attempts (%)",
    )
    ax.spines[:].set_visible(False)
    ax.tick_params(axis="y", length=0)
    for x, label, c in zip([48, 169, 269, 370, 467], labels, colors, strict=True):
        box(p.fig, x, 194, 8, 8, c)
        p.text(x + 12, 193, label, 8.6)
    p.table(
        333,
        ["Score", "Attempts", *labels],
        [[a.title(), int(groups.loc[a, "completed"]), *[int(groups.loc[a, c]) for c in cols]] for a in order],
        [50, 172, 255, 338, 407, 473, 562],
    )
    p.note(
        400,
        "Each attempt starts with the current best recording. We checked exact equality by hashing the applied "
        "inputs through the finish. Other ties reproduce the time with different inputs. The 102 attempts "
        "interrupted at the budget limit consumed steps and are excluded from these counts.",
        end=449,
    )
    p.title(459, "How many tracks went beyond the archived comparison lap?")
    sens = pd.read_csv(D / "transfer_sensitivity.csv")
    part = sens[sens.beyond_gap.gt(0)]
    assert len(part) == 3 and part.beyond_gap.sum() == 4
    p.table(
        485,
        ["Track", "Archived gap", "Best Standard", "Best Relaxed", "Beyond archive"],
        [
            [track(x.track), int(x.gap_ms), int(x.best_standard), int(x.best_relaxed), int(x.best_relaxed - x.gap_ms)]
            for x in part.itertuples()
        ],
        [50, 221, 329, 439, 562],
    )
    p.note(
        570,
        "All entries are milliseconds saved. The gap is the difference between the slowest and fastest "
        "frozen recordings for the track. Four Relaxed jobs exceeded that gap on these three tracks. "
        "The planner did not see those target times. We make no claim about a current leaderboard.",
        end=618,
    )
    p.title(630, "Does editing more explain the gains?")
    p.paragraph(
        655,
        "This comparison cannot isolate that mechanism. The scores affect both the decision to change "
        "the inputs and which change to keep. Once the reference improves, later proposals can diverge. "
        "The correct experimental unit for the search result remains the paired job within its track.",
        end=720,
    )
    p.save(book)


def attempts(book):
    rows = pd.read_csv(D / "horizons.csv")
    part = rows[rows.track.eq("All") & rows.policy.eq("matched")].sort_values("h")
    p = Page(
        10,
        "24 December    /    Two fresh tests of replay reuse",
        "Does a shorter replay still help?",
        "On seven of the eleven additional tracks, at least one search improved the starting time. "
        "We interrupted each of the 47 improved laps twice and switched to the original recording.",
    )
    p.title(163, "Gains after switching to the nearest qualifying row")
    original = pd.read_csv(report.study.OUT / "horizon_curves.csv")
    original = original[
        (original.group == "forward") & (original.policy == "matched") & original.remaining_ms.isin([2000, 8000])
    ]
    ax = p.axes(171, 190, 353, 89)
    colors = [TEAL, BLUE]
    for i, (label, group) in enumerate([("Original searches", original), ("Shorter searches", part)]):
        for j, x in enumerate(group.itertuples()):
            count = x.outputs if i == 0 else x.n
            y = 3 - i * 2.4 - j
            ax.barh(y, 100 * x.gains / count, color=colors[j], height=0.68)
            ax.text(-3, y, ("2 s", "8 s")[j], va="center", ha="right", fontsize=8.8)
            ax.text(100 * x.gains / count + 1.8, y, f"{x.gains}/{count}", va="center", fontsize=8.8)
        ax.text(-11.8, 2.5 - i * 2.4, label, va="center", ha="right", weight="bold", fontsize=8.2)
    ax.set(xlim=(0, 103), xticks=[0, 25, 50, 75, 100], yticks=[], xlabel="Improved laps that kept some gain (%)")
    ax.set_axisbelow(True)
    ax.grid(axis="x")
    ax.spines[:].set_visible(False)
    p.note(
        328,
        "Times are measured back from the finish of the original lap. A miss counts as no gain. "
        "All six gains at 8 s on the additional tracks came from Winter 2. On that track only three of six "
        "outputs matched at 2 s. All three matches gave gains. These are selected laps.",
        end=374,
    )
    p.title(386, "What happens without selecting successful laps first?")
    p.paragraph(
        409,
        "We sampled two fresh pools of 129 proposals, including the original controls, at 6 s and "
        "12 s remaining on each of the eleven starting laps. We measured both playback rules on all "
        "distinct finite candidates and ran a smaller search on the choices of four rules per pool.",
        end=466,
        size=9.6,
        leading=12.4,
    )
    data = []
    for h in [6000, 12000]:
        ss = [stats["fresh"][f"{h}_{policy}"] for policy in ["matched", "aligned", "replan"]]
        data.append(
            [
                f"{h // 1000} s",
                22,
                ss[0]["active"],
                ss[0]["distinct"],
                ss[0]["oracle"]["gains"],
                ss[1]["oracle"]["gains"],
                ss[2]["relaxed"]["gains"],
            ]
        )
    p.table(
        476,
        ["Left", "Pools", "Edited", "Distinct", "One match", "Aligned", "Replanned"],
        data,
        [50, 137, 204, 284, 389, 467, 562],
        size=9.1,
    )
    p.note(
        544,
        "Edited counts pools where Relaxed chose a changed in-gate input. Distinct totals unique "
        "one-second inputs within pools. One match and Aligned count pools where any candidate beat the "
        "start under that playback rule. Replanned counts gains after the Relaxed choice followed by a "
        "16-proposal Standard search per second.",
        end=605,
    )
    p.title(620, "What the control can tell us")
    p.paragraph(
        645,
        "Neither playback policy improved any of the 4,410 distinct finite candidates. None of 90 "
        "distinct replanned choices improved either. This leaves the ranking question unresolved. "
        "To isolate the benefit of ranking, force a competing scorer to edit at the same disputed "
        "decision and give both arms the full downstream planner.",
        end=717,
        size=9.8,
        leading=13,
    )
    p.note(
        722, "The December 24 comparisons are exploratory. The original eleven-track test remains unchanged.", end=740
    )
    p.save(book)


def render():
    stream = io.BytesIO()
    old = report.PAGES
    try:
        report.PAGES = [*old, exchange, copying, attempts]
        with mpl.rc_context(report.THEME), PdfPages(stream, metadata=report.METADATA) as book:
            for draw in report.PAGES:
                draw(book)
            assert book.get_pagecount() == 10
        return stream.getvalue()
    finally:
        report.PAGES = old


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    files = {p.name: data for p, data in originals.outputs().items()}
    files["results.pdf"] = render()
    for name, data in files.items():
        path = DOC / name
        if args.write:
            path.write_bytes(data)
        assert path.read_bytes() == data, name
    print("Reproduced ten pages and two manuscript figures.")
