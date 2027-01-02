"""Checks of the writing comparison using synthetic examples and public counts only."""

import csv
import json
import sys
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_style_report as figures
import acg_writing_profile as writing


def load(relative):
    with (writing.STYLE / relative).open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


class WritingProfileTests(unittest.TestCase):
    def test_self_contained_chapter_reader(self):
        html = (writing.STYLE / "explore.html").read_text(encoding="utf-8")
        self.assertEqual(html, figures.reader())
        study = json.loads(html.split('<script id="study" type="application/json">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(set(study["metrics"]), set(figures.NAMES) | {"before", "revised"})
        self.assertEqual([c["key"] for c in study["chapters"] if c["winner"]], list(figures.WINNERS))
        self.assertNotIn("<script src=", html)
        for item in study["chapters"]:
            key = item["key"]
            self.assertEqual(bool(item["award"]), key in figures.WINNERS or key == "farkle")
            self.assertEqual(len(item["figures"]), int(study["metrics"][key]["figures"]))
            self.assertTrue(item["link"].startswith("https://doi.org/"))
            self.assertTrue(all(item[k] for k in ("intro", "abstract", "close", "how", "use")))
            self.assertTrue(all(f["paper"] == key for f in item["figures"]))

    def test_numbers_and_citations(self):
        text = writing.normalize("Abstract. We re-\nplayed 1,444 ticks in 1.444 seconds [20]. See Fig. 2.")
        stats = writing.profile(text)
        self.assertEqual(writing.sentences(text), ["We replayed 1,444 ticks in 1.444 seconds .", "See Fig. 2."])
        self.assertEqual((stats["numbers"], stats["words"], stats["sentences"]), (3, 10, 2))
        self.assertEqual(stats["we_start_pct"], 50)
        self.assertEqual(stats["numeric_sentence_pct"], 100)
        self.assertEqual(writing.profile("It may work. We can try.")["modals"], 2)

    def test_bin_edges_and_nearest_rank(self):
        s = " ".join("Test " * (n - 1) + "one." for n in (9, 10, 19, 20, 29, 30))
        p = writing.profile(s)
        self.assertEqual(
            [p["short_pct"], p["ten_to_nineteen_pct"], p["twenty_to_twenty_nine_pct"], p["long_pct"]],
            [16.7, 33.3, 33.3, 16.7],
        )
        self.assertEqual(p["p90"], 30)
        self.assertEqual(p["median"], 19.5)

    def test_annotations_are_disjoint_and_in_bounds(self):
        for entry in load("passages.csv"):
            writing.check_selections(entry)
        entry = dict(abstract="1", intro="3", middle="4-6", close="8", runins="4", figures="7", tables="2")
        writing.check_selections(entry)
        for change in ({"middle": "3-6"}, {"tables": "7"}, {"figures": "6-7"}, {"runins": "2"}):
            with self.assertRaises(ValueError):
                writing.check_selections({**entry, **change})
        for spec in ("-1", "0", "1-", "5-3", "4-5,5", "4", "1-2"):
            with self.assertRaises(ValueError):
                writing.passages(["", "Page one", "\fHeading"], spec)

    def test_two_figures_on_one_line(self):
        lines = ["", "\fHeader", "Fig. 1. A board.   Fig. 2. Next move.", "Table 2. Wins", "Table 1. Plays"]
        self.assertEqual(writing.displays(lines, "2,2", "Fig."), {1: (2, 2), 2: (2, 2)})
        self.assertEqual(writing.displays(lines, "3,4", "Table"), {2: (2, 1), 1: (2, 1)})
        for selection in ("2", "2,2,2", "2,,2"):
            with self.assertRaises(ValueError):
                writing.displays(lines, selection, "Fig.")
        with self.assertRaises(ValueError):
            writing.displays(lines, "3", "Table")

    def test_chapter_inventory_and_visual_roles(self):
        tags = ["case", "method", "measurement", "solution", "setting"]
        notes = load("figures/figures.csv")
        totals = load("figures/chapters.csv")
        published = {p["paper"] for p in load("passages.csv") if p["doi"]}
        metrics = {row["paper"]: row for row in load("metrics.csv")}
        self.assertEqual(set(metrics), published | {"before", "revised"})
        self.assertEqual({v["paper"] for v in totals}, published)
        self.assertEqual({v["paper"] for v in notes}, published)
        self.assertEqual(len(notes), 64)
        self.assertEqual(len(totals), 15)
        for t in totals:
            panel = metrics[t["paper"]]
            entries = [r for r in notes if r["paper"] == t["paper"]]
            self.assertEqual(list(range(1, int(panel["figures"]) + 1)), [int(r["figure"]) for r in entries])
            self.assertEqual(t["first_figure_page"], panel["first_fig_page"])
            self.assertEqual(t["total"], panel["figures"])
            self.assertEqual(t["sequence"], "".join(r["purpose_id"] for r in entries))
            self.assertEqual(int(t["ambiguous"]), sum(bool(r["alternative_id"]) for r in entries))
            self.assertEqual(Counter(r["purpose"] for r in entries), Counter({tag: int(t[tag]) for tag in tags}))
            for r in entries:
                self.assertEqual(r["purpose"], tags[int(r["purpose_id"]) - 1])
                self.assertEqual(bool(r["alternative_id"]), bool(r["decision_note"]))
                self.assertLessEqual(int(r["chapter_page"]), int(panel["pages"]))
                self.assertEqual(r["year"], panel["year"])
            for tag in ("measurement", "solution"):
                first = next((r["chapter_page"] for r in entries if r["purpose"] == tag), "")
                self.assertEqual(t[f"first_{tag}_page"], first)

    def test_guide_tables_match_profiles(self):
        text = (writing.STYLE / "README.md").read_text(encoding="utf-8")
        frames = (writing.STYLE / "framing.md").read_text(encoding="utf-8")
        metrics = load("metrics.csv")
        for entry in load("passages.csv"):
            if entry["doi"]:
                link = "https://doi.org/" + entry["doi"] + ")"
                self.assertEqual(text.count(link), 1)
                self.assertEqual(frames.count(link), 1)
        for header, keys in (
            ("ACG and published chapter", "pages sections figures first_fig_page tables algorithms refs"),
            (
                "Study | Abstract words",
                "abstract_words abstract_sentences intro_words close_words body_words body_mean "
                "body_median body_p90 body_short_pct body_long_pct",
            ),
            (
                "Study | Numbers",
                "abstract_numbers we_per_1000 numbers_per_100 fig_caption_median intro_mean close_mean",
            ),
        ):
            table = text.split("| " + header, 1)[1].split("\n\n", 1)[0].splitlines()[2:]
            for line, m in zip(table, metrics, strict=True):
                self.assertEqual(
                    [float(x) for x in line.strip("|").split("|")[1:]],
                    [float(m[k]) for k in keys.split()],
                )

    def test_charts_are_current_and_labelled(self):
        for path, drawing in (("comparison.svg", figures.comparison()), ("figures/sequence.svg", figures.sequence())):
            self.assertEqual((writing.STYLE / path).read_text(encoding="utf-8"), drawing)
            svg = ET.fromstring(drawing)
            self.assertEqual(svg.get("role"), "img")
            self.assertTrue(svg.findtext("{*}title"))
            self.assertTrue(svg.findtext("{*}desc"))
        coded = load("figures/figures.csv")
        main = Counter(v["purpose_id"] for v in coded)
        alternate = Counter(v["alternative_id"] or v["purpose_id"] for v in coded)
        self.assertEqual([main[tag] for tag in figures.ROLES], [20, 14, 20, 6, 4])
        self.assertEqual([alternate[tag] for tag in figures.ROLES], [19, 11, 25, 5, 4])


if __name__ == "__main__":
    unittest.main()
