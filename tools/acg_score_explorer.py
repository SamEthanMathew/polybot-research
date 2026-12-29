"""Build a self-contained author view from logged incumbent updates and first passes."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

if __package__:
    from . import acg_penalty_analysis as study
else:
    import acg_penalty_analysis as study

TEMPLATE = Path(__file__).with_name("acg_score_explorer.html")
PAGE = study.PAPER / "score-explorer.html"
AUTHORED = {"g1-pulse": "Standard", "g1-pulse-ss": "Multi", "g1-pulse-tube": "Single"}


def legacy():
    updates = defaultdict(list)
    with (study.AUDIT / "updates.csv").open() as f:
        for r in csv.DictReader(f):
            updates[r["run"]].append((int(r["ticks"]), int(r["ms"])))
    panel = {t: {} for t in study.DEV}
    with (study.RES / "acg2027/runs.csv").open() as f:
        for r in csv.DictReader(f):
            if r["cohort"] != "mechanism" or r["arm"] not in AUTHORED:
                continue
            base, budget = int(r["base_ms"]), int(r["budget_ticks"])
            row = panel[r["track"]].setdefault("config", [base, budget])
            assert row == [base, budget]
            trace = updates[r["run"]]
            assert trace[0] == (0, base) and trace[-1][0] <= budget
            assert trace[-1][1] == int(r["final_ms"])
            data = panel[r["track"]].setdefault(AUTHORED[r["arm"]], {})
            data[int(r["seed"])] = [[tick, base - result] for tick, result in trace[1:]]
    assert all(sorted(t[arm]) == list(study.SEEDS) for t in panel.values() for arm in AUTHORED.values())
    return panel


def shorter():
    rows = study.read(study.OUT / "transfer.json")["rows"]
    panel = {t: {} for t in study.stats.TRACKS}
    for r in rows:
        track = panel[r["track"]]
        base, cap = r["base_ms"], r["budget"]
        assert track.setdefault("config", [base, cap]) == [base, cap]
        series = [[p["spent"], base - p["retained_ms"]] for p in r["passes"] if p["ref_ms"] > p["retained_ms"]]
        assert (series[-1][1] if series else 0) == study.gain(r)
        track.setdefault(r["scheme"].title(), {})[r["rep"]] = series
    assert all(sorted(t[arm]) == list(range(5)) for t in panel.values() for arm in ("Standard", "Relaxed"))
    return panel


def reconnection():
    """Release only per-cut counts. Each view has the same denominator at every cut."""
    sections = study.read(study.OUT / "horizon_summary.json")["forward"]
    tracks = ["summer-5.human", *(t + ".tas" for t in study.DEV)]
    result = {key: [] for key in ["all", *tracks]}
    for h in sorted(sections, key=int):
        current = sections[h]
        assert set(current["starts"]) == set(tracks)
        for t in result:
            s = current["all"] if t == "all" else current["starts"][t]
            compact = {k: s[k] for k in ("outputs", "matches", "distinct_prefixes")}
            for method in ("matched", "clock", "aligned"):
                fields = ("finishes", "gains", "changed_suffix_gains", "distinct_gains", "better_than_own")
                compact[method] = {name: s[method][name] for name in fields}
            result[t].append(dict(h=int(h), **compact))
    assert all(len(rows) == 12 and len({r["outputs"] for r in rows}) == 1 for rows in result.values())
    assert result["all"][0]["outputs"] == sum(result[t][0]["outputs"] for t in tracks) == 183
    return result


def indexed(name):
    with (study.OUT / name).open() as file:
        return {(r["track"], int(r["seed"]), int(r["worker"])): r for r in csv.DictReader(file)}


def paired_starts(*, refined=True):
    reports = {t: {s: [] for s in study.SEEDS} for t in study.DEV}
    split = indexed("split_cases.csv")
    penalties = indexed("weight_cases.csv")
    reranked = indexed("refined_cases.csv") if refined else {}
    assert len(split) == len(penalties) == 400
    assert not refined or len(reranked) == 200
    rows = study.read(study.OUT / "development.json")["rows"]
    index = {(r["track"], r["seed"], r["worker"]): r for r in rows if r["scheme"] == "relaxed"}
    with (study.OUT / "development_pairs.csv").open() as f:
        for s in csv.DictReader(f):
            t, seed, w = s["track"], int(s["seed"]), int(s["worker"])
            rel = index[t, seed, w]
            first = rel["first_split"]
            d = rel["decisions"][first // 1000] if first is not None else None
            same = None
            if d:
                a, b, *alternatives = d["choices"]
                assert a != b
                same = ["Standard" if c == a else "Relaxed" if c == b else "Other" for c in alternatives]
            pairs = reports[t][seed]
            assert len(pairs) == w
            # A negative number is a verified slower finish. Null marks a failed pass.
            times = [
                rel["base_ms"] - int(s[k + "_finish_ms"]) if s[k + "_finish_ms"] else None
                for k in ("standard", "once", "relaxed", "single")
            ]
            case = split[t, seed, w]
            assert int(case["at_ms"]) == first
            diagnostic = [
                float(case[k])
                for k in (
                    "position_gap_m",
                    "standard_disadvantage_of_b_ms",
                    "relaxed_advantage_of_b_ms",
                    "changed_ticks",
                )
            ]
            scores = penalties[t, seed, w]
            sensitive = scores["relaxed_changed"] == "True"
            tied = scores["relaxed_tied"] == "True"
            rerun = reranked.get((t, seed, w))
            if refined:
                assert (rerun is not None) == (w < 8)
            if rerun is not None:
                assert (rerun["changed"] == "True") == sensitive and (rerun["tied_for_best"] == "True") == tied
                display = rerun["refined_finish_ms"]
                response = rel["base_ms"] - int(display) if display else None
            else:
                response = "unmeasured"
            weight = scores["at_0.50"].title()
            pairs.append([first, int(s["split_count"]), same, times, diagnostic, [weight, sensitive, tied, response]])
    assert all(len(r) == 16 for ts in reports.values() for r in ts.values())
    return reports


def render(data):
    page = TEMPLATE.read_text()
    assert page.count("###DATA###") == 1
    content = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    out = page.replace("###DATA###", content).encode()
    assert len(out) < 1_000_000
    return out


def snapshot():
    """Show only the completed five-track analyses for the 17 December draft."""
    import re

    html = render(dict(original=legacy(), development=paired_starts(refined=False))).decode()
    html = html.replace(" Then switch to replay reuse to see when the original controls can still "
                        "finish an improved lap.",
                        " Inspect individual seeds or see how the first decision changes.")
    html = html.replace("Private research companion", "Research draft · 17 December 2026")
    html = re.sub(r"<p><strong>(?:Refined Once|One match)</strong>.*?</p>\n", "", html)
    return html.encode()


def build():
    data = dict(original=legacy(), development=paired_starts(), horizon=reconnection())
    if study.read(study.OUT / "gate.json")["proceed"]:
        summary = study.read(study.OUT / "transfer_summary.json")
        data.update(transfer=shorter(), test=summary["sign_flip"], decision=summary["decision"])
    return render(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--snapshot", action="store_true")
    args = parser.parse_args()
    html = snapshot() if args.snapshot else build()
    if args.write:
        PAGE.write_bytes(html)
    assert PAGE.read_bytes() == html
    print(f"Reproduced the offline comparison view ({len(html):,} bytes).")
