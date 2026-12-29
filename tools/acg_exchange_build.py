"""Build and preflight the local ACG author copy without changing previous releases."""

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree

if __package__:
    from . import acg_exchange as x
else:
    import acg_exchange as x

ROOT = x.s.ROOT
DOC = x.release.PLAN.parent
OUT = x.OUT
FROZEN = DOC.parent / "dec24/evidence.zip"
TEMPLATE = {
    "llncs.cls": "04ec99046ad9867f6cd54ffd1ef8c47c767b327d1baec77536db0528cd492fa2",
    "splncs04.bst": "f36c3a17e5304a692706359aafa9de709395a085e579eb47c027095aeaa35174",
}
TEX = (
    "paper",
    "abstract",
    "authors",
    "introduction",
    "method",
    "exchange",
    "separation",
    "late",
    "recovery",
    "score",
    "departure",
    "discussion",
    "credits",
)
TABLES = ("cohorts", "late", "release", "editing", "departure")
FIGURES = ("crossing", "recovery", "transfer")
TITLE = "Can Nearby Racing States Share a Continuation?"
AUTHOR = "Sam Ethan Mathew"
INSTITUTION = "Carnegie Mellon University, Pittsburgh, PA, USA"
EMAIL = "semathew@andrew.cmu.edu"

# A new study, column, or plan needs review before it can enter a distribution.
# The old numerical distribution is a separate, byte-for-byte pinned input.
FROZEN_SHA256 = "116784e3c02d3d2e5a3bbd26be75348e4da5417b5771e284cbfaee17982a5b76"
DISPLAY_FILES = (*(f"tables/{n}.tex" for n in TABLES), *(f"figures/{n}.pdf" for n in FIGURES))
LEDGERS = frozenset(
    """
    changed_reference_summary.json clock.json cut_controls.csv cut_summary.json cuts.json
    deadline.json deadline_cases.csv deadline_summary.json departure.json departure_cases.csv departure_summary.json
    donor_pairs.csv donor_summary.json edit_comparison.json editable.json editable_cases.csv editable_summary.json
    edited-desert-1.json edited-summer-5.json edited-summer-7.json edited-winter-3.json edited-winter-5.json
    edited_cases.csv edited_summary.json first_opportunities.csv handoff_summary.json handoffs.csv
    immediate.json immediate_cases.csv immediate_summary.json
    late-desert-1.json late-summer-5.json late-summer-7.json late-winter-3.json late-winter-5.json
    late_cases.csv late_summary.json offer_summary.json offers.json opening_measures.csv paired_history.json
    paired_separation.csv pool_choices.csv pool_summary.json pools.json prefix_weights.json reference_lock_summary.json
    reference_locks.csv release.json release_pairs.csv release_runs.csv release_summary.json repeat_check.json
    runtime.json runtime_additions.csv runtime_cases.csv runtime_clock.json runtime_combined.json runtime_cuts.json
    runtime_deadline.json runtime_summary.json standard_prefixes.csv stop_cases.csv stop_summary.json stops.json
    timing_control.csv timing_control_summary.json
    """.split()
)
PROVENANCE = frozenset(
    """
    clock-manifest.json cuts-manifest.json deadline-manifest.json departure-manifest.json dev-manifest.json
    distances.sha256 editable-manifest.json immediate-manifest.json offers-manifest.json pools-manifest.json
    release-manifest.json repetition-manifest.json stops-manifest.json tas.json transfer-manifest.json
    """.split()
)
PLANS = frozenset(
    """
    clock-plan.md cut-checks-plan.md deadline-plan.md departure-plan.md editable-plan.md first-offers-plan.md
    immediate-plan.md late-plan.md release-plan.md runtime-plan.md
    """.split()
)

# Reviewed field names for this release, including unit and group labels used as JSON keys.
# Only relative source paths paired with SHA-256 digests are permitted as additional manifest keys.
CSV_FIELDS = frozenset(
    """
    T a accepted alignedSurvived assignment at b base base_gain_ms base_ms base_steps beatsAligned category change
    change_pp changed changed_1 changed_3 changed_8 changed_slots check chosenExclusive clock clock_gain_ms
    clock_ms clock_steps clock_vs_base close committed completed cross_gain_ms cross_ms cut cut_ms d_1 d_3 d_8
    decisions diagnostic_steps difference_pp_1 difference_pp_3 difference_pp_8 distance_m distinct donor
    donor_chosen donor_close donor_distance_m donor_finish donor_heading_deg donor_mutated donor_novel donor_slots
    draws early editable_complete editable_gain_ms editable_ms editable_steps eligible exchange exchange_1
    exchange_3 exchange_8 exchange_category exchange_changed exchange_ms exclusiveMinimum fd_gap fd_speed_a
    fd_speed_b finish_ms finite first_1 first_3 first_8 first_base first_both first_change_ms first_changed_pool
    first_clock first_mutated forced_choice forced_finish_ms forced_gain_ms forced_steps gain_ms group h
    heading_deg hold hold_changed hold_ms id immediate index late left_ms max_ticks min_ticks mode mutated_applied
    n new new_gain_ms new_ms new_steps novel_applied novel_mutated novel_mutated_applied offset old_category
    once_choice once_finish_ms once_gain_ms once_matches once_steps ordinary_unchanged_first original
    original_crossing_plus_2001 original_gain_ms original_ms original_steps other_finish outside_base outside_both
    outside_clock outside_mutated own own_1 own_3 own_8 own_category own_gain_ms own_ms pairs partner
    partner_gain_ms partner_ms partner_steps proximity receiver released same_checkpoint same_contacts same_path
    same_release same_suffix second_1 second_3 second_8 seconds seed self_ms separation_m sharedMinimum slots
    speed_a speed_b speed_gap speed_mps stage standard_choice standard_complete standard_finish_ms
    standard_gain_ms standard_matches standard_ms standard_prefix standard_steps steps stream target terminal
    throttle throttle_changed throttle_ms ticks totalFinite track uniform_choice uniform_finish_ms uniform_gain_ms
    uniform_steps unique_in_pool wheels_a wheels_b within_action without_pp worker
    """.split()
)
REDUCED_FIELDS = CSV_FIELDS | frozenset(
    """
    -1 0 1 1000 2 2000 3 5 8 above_median action additional after_commitment aligned_chosen aligned_eligible all
    all_pp angle archive arms assignments at_most_median better_actions both both_different_8 budget by_deadline
    by_group by_previous by_receiver by_track candidates cases cells centres changed_faster changed_finish
    changed_finishes changed_gains changed_only checked checks choices chosen clock_minus_base clock_vs_base_new
    combined completion conditions contact control controls counts cp cpu_us cross cross_finishes cross_gains
    cutoff cuts d deadline departure desert-1 desert-2 desert-3 desert-4 desert-5 dev developmentHash
    difference_pp differences different different_suffix digest distance distinct_actions distinct_tapes
    donor_proximity donor_sha256 editable edited_used elapsed_ms encoding end_frame equal_prefix_pp equal_time
    equal_track ever exact_path_matches exchange_vs_hold exchange_vs_immediate exchange_vs_throttle
    exclusive_minimum expired extensions far far_finishes faster fdGap fdSpeed files finish finished finishes
    finite_actions first firstPool first_changed first_committed first_empty first_only first_split follow forced
    frames gain gained gate gated git gjs ground_all groups hash hashes heading historical_controls identical_pool
    immediate_0 immediate_minus_delayed_pp improvements initial input_sha256 interrupted interval labels lag
    last_1 last_3 last_8 later_empty libgjs.so.0.0.0 libmozjs-115.so.115.10.0 limit lock_checks lock_sha256 locks
    losses manifest_sha256 matched matches maximum mean_ms median median_delay_s median_ms minimum mutated
    n_changed n_draws n_labels name near near_changed near_finishes near_reference neither new_3 new_8
    new_change_pp new_used no_candidate node node_sha256 novel observations observed offered omit_track once
    once_minus opening openings ordinal original_3 original_8 original_change_pp original_gains outside
    outsideClock overall own_gains pair pair_counts paired_d partner_minus_base partner_minus_clock partner_only
    passes path path_sha256 percentile_95 phase plan policy pools preferred_to_aligned prefix prefix_sha256
    prefix_ticks prefixes prior pruned python q25 q75 ref_ms release remaining_ms rep repeated results retained
    retained_ms rows runs_with runtime s same_stop schedule scheme script second second_only seeded segments
    selected self separation sha256 shared_minimum shared_once source source_commit source_sha256 speed
    speed_deficit spent split_end stages standard standard_matches_3 start_utc stops suffix sum_ms summer-1
    summer-2 summer-3 summer-4 summer-5 summer-6 summer-7 template_sha256 three_seconds three_to_eight ties
    tighter total total_steps totals trace tracks transfer transfer_manifest_sha256 transitions trials unchanged
    unchanged_first uniform uniform_forced uniform_once unique unit unpruned unused used value verification_ms
    verified version viable wall_ms winners wins winter-1 winter-2 winter-3 winter-4 winter-5 zero
    """.split()
)


def checksum(b):
    return hashlib.sha256(b).hexdigest()


def runtime_sentence(totals):
    """Render the combined independent-runtime counts without assuming acceptance."""
    accepted = totals["accepted"]
    distinct = totals["distinct"]
    observations = totals["observations"]
    assert 0 <= accepted <= distinct <= observations
    count = f"all {distinct:,}" if accepted == distinct else f"{accepted:,} of {distinct:,}"
    return f"It accepted {count} distinct outputs among {observations:,} successful or retained laps checked,"


def check_runtime_in_pdf(rendered, expected):
    """Check what readers see, including any duplicate contradictory sentence."""
    text = re.sub(r"(?<=[A-Za-z])-\s*\n\s*(?=[a-z])", "", rendered)
    text = " ".join(text.split())
    pattern = (
        r"It accepted (?:all [\d,]+|[\d,]+ of [\d,]+) distinct outputs among "
        r"[\d,]+ successful or retained laps checked\b"
    )
    assert re.findall(pattern, text) == [expected.rstrip(",")], "Incorrect or duplicate runtime verification counts"


def archive(files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        for name, body in sorted(files.items()):
            if not re.fullmatch(r"[a-zA-Z0-9_./-]+", name) or any(part in {"", ".", ".."} for part in name.split("/")):
                raise ValueError("Unsafe archive member name")
            info = zipfile.ZipInfo(name, (2026, 12, 24, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            z.writestr(info, body, compress_type=zipfile.ZIP_DEFLATED, compresslevel=7)
    return data.getvalue()


def run(*args, cwd=DOC):
    test = subprocess.run(args, cwd=cwd, capture_output=True, check=False)
    if test.returncode != 0:
        raise ValueError((args, test.stdout[-1200:], test.stderr[-500:]))
    return test.stdout.decode("utf8")


def pdf_check(pdf, source, figures, tables, runtime_expected=None):
    info = run("pdfinfo", pdf)
    assert AUTHOR in info and TITLE in info and "612 x 792 pts (letter)" in info
    n = int(re.search(r"Pages:\s+(\d+)", info)[1])
    assert 1 <= n <= 12, n
    rendered = run("pdftotext", "-layout", pdf, "-")
    if runtime_expected is not None:
        check_runtime_in_pdf(rendered, runtime_expected)
    assert "??" not in rendered and "�" not in rendered
    for term in (AUTHOR, INSTITUTION, EMAIL, "AI Use Declaration", "References"):
        assert term in rendered, term
    listing = run("pdffonts", pdf).splitlines()[2:]
    assert listing and all("Type 3" not in line and line.split()[-5] == "yes" for line in listing)
    urls = set(re.findall(r"https?://\S+", run("pdfinfo", "-url", pdf)))
    dois = re.findall(r"doi\s*=\s*\{([^}]+)\}", (source / "references.bib").read_text())
    assert len(dois) == len(set(dois)) and all("https://doi.org/" + doi in urls for doi in dois)
    data = ElementTree.fromstring(run("mutool", "draw", "-q", "-F", "stext", "-o", "-", pdf))
    assert n == len(data.findall("page"))
    font_sizes = [float(f.get("size")) for f in data.iter("font") if "DejaVu" in f.get("name")]
    assert font_sizes and min(font_sizes) >= 6
    for page in data.findall("page"):
        chars = [list(map(float, c.get("quad").split())) for c in page.iter("char") if c.get("c").strip()]
        # Nominal TeX body from the 12.2 by 19.3 cm stock layout, including the running head.
        assert len(chars) > 150 and min(c[0] for c in chars) > 132 and max(c[2] for c in chars) < 483, page.get("id")
        # The math font reserves a deeper descender box than the text font.
        # Check actual baselines and allow subscripts at the bottom text line.
        baselines = [float(c.get("y")) for c in page.iter("char") if c.get("c").strip()]
        assert min(baselines) > 87 and max(baselines) < 668, page.get("id")
    print(
        f"{n} pages, {len(listing)} embedded font entries, figure text >= {min(font_sizes):.2f} pt, "
        f"{len(figures)} figures, {len(tables)} tables, {len(dois)} DOI links"
    )
    return n


def preflight(source, partial=False):
    for fn, digest in TEMPLATE.items():
        assert x.s.digest(source / fn) == digest
    src = {name: (source / (name + ".tex")).read_text() for name in TEX}
    runtime_expected = None
    if not partial:
        totals = x.s.read(OUT / "runtime_combined.json")["combined"]
        runtime_expected = runtime_sentence(totals)
    body = "\n".join(src.values())
    assert all(term in src["authors"] for term in (AUTHOR, INSTITUTION, EMAIL))
    assert TITLE in src["paper"]
    assert not re.search(
        r"\\(?:vskip|vspace|enlargethispage|fontsize|scriptsize|tiny|linespread|geometry|footnote)\b", body
    )
    assert not re.search(r"\b(TODO|PLACEHOLDER|TBD|FIXME|XXX)\b", body)
    assert r"\documentclass[runningheads,orivec]{llncs}" in body and r"\bibliographystyle{splncs04}" in body
    assert r"\usepackage{newtxtext}" in body and r"\usepackage[varvw]{newtxmath}" in body
    log = (source / "build/paper.log").read_text(errors="replace")
    bad = r"Underfull|Overfull|LaTeX Warning|pdfTeX warning|Package \S+ Warning|Missing character|undefined references"
    assert not re.search(bad, log), [line for line in log.splitlines() if re.search(bad, line)]
    assert not re.search("Warning--|error message", (source / "build/paper.blg").read_text())
    cited = [k for g in re.findall(r"\\cite(?:\[[^\]]+\])?\{([^}]+)\}", body) for k in g.split(",")]
    items = re.findall(r"\\bibitem\{([^}]+)\}", (source / "build/paper.bbl").read_text())
    entries = re.findall(r"^@\w+\{([^,]+),", (source / "references.bib").read_text(), re.M)
    assert set(cited) == set(items) == set(entries) and len(entries) == len(set(entries))
    for line in re.findall(r"\\cite(?:\[[^\]]+\])?\{([^}]+)\}", body):
        assert line.split(",") == sorted(line.split(","), key=items.index)
    figures = re.findall(r"\\begin\{figure\}(.*?)\\end\{figure\}", body, re.S)
    tables = re.findall(r"\\begin\{table\}(.*?)\\end\{table\}", body, re.S)
    if not partial:
        assert len(figures) == len(FIGURES) and len(tables) == len(TABLES)
    for part in figures:
        assert part.index(r"\includegraphics") < part.index(r"\Description{") < part.index(r"\caption{")
    for part in tables:
        assert part.index(r"\caption{") < part.index(r"\input{tables/")
    for part in figures + tables:
        label = re.search(r"\\label\{([^}]+)\}", part)[1]
        assert "\\ref{" + label + "}" in body, label
    descriptions = (source / "build/DescriptionTexts.txt").read_text().splitlines()
    assert len(descriptions) == len(figures)
    assert all(f"(Fig. {i})" in desc and len(desc) > 55 for i, desc in enumerate(descriptions, 1))
    abstract = plain(src["abstract"])
    assert 150 <= len(abstract.split()) <= 250, len(abstract.split())
    print(f"{len(abstract.split())} abstract words, {len(items)} linked bibliography entries")
    return pdf_check(source / "build/paper.pdf", source, figures, tables, runtime_expected)


def plain(text):
    for tex, token in [(r"\,", " "), ("~", " "), (r"\%", "%"), ("---", "—"), ("--", "–")]:
        text = text.replace(tex, token)
    assert not re.search(r"[\{\}\\$]", text), text
    return " ".join(text.split())


def worksheet():
    tex = (DOC / "paper.tex").read_text()
    keys = re.search(r"\\keywords\{([^}]+)\}", tex)[1].split(r" \and ")
    text = [
        TITLE,
        "",
        AUTHOR,
        INSTITUTION,
        EMAIL,
        "",
        "Abstract",
        "",
        plain((DOC / "abstract.tex").read_text()),
        "",
        "Keywords",
        "",
        *keys,
    ]
    return ("\n".join(text) + "\n").encode()


def member_bytes(path):
    """Do not follow links from an approved name into private files or directories."""
    if not path.is_relative_to(ROOT) or path.resolve(strict=True) != path or not path.is_file():
        raise ValueError(f"Expected a regular file without symlinks: {path.name}")
    return path.read_bytes()


def source_files():
    names = [
        *TEMPLATE,
        "Makefile",
        "references.bib",
        "source-notes.txt",
        *(f"{n}.tex" for n in TEX),
        *DISPLAY_FILES,
    ]
    files = {n: member_bytes(DOC / n) for n in names}
    for n in ("paper.bbl", "DescriptionTexts.txt"):
        files["generated/" + n] = member_bytes(DOC / "build" / n)
    return files


def checksums(files):
    return "".join(f"{checksum(body)}  {name}\n" for name, body in sorted(files.items())).encode()


def reduced_paths():
    # Inventory checks never select members. Only the explicit names below enter the ZIP.
    for folder, approved in ((OUT, LEDGERS | {"provenance"}), (OUT / "provenance", PROVENANCE)):
        if folder.resolve(strict=True) != folder or {p.name for p in folder.iterdir()} != approved:
            raise ValueError(f"Unexpected, missing or linked reduced data in {folder.name}")
    if {p.name for p in DOC.glob("*-plan.md")} != PLANS:
        raise ValueError("Unexpected or missing study plan")
    return [
        *(OUT / n for n in sorted(LEDGERS)),
        *(OUT / "provenance" / n for n in sorted(PROVENANCE)),
        x.s.OUT / "repetition.json",
        *(DOC / n for n in sorted(PLANS)),
        DOC / "requirements.txt",
        DOC / "replication.md",
        DOC / "evidence.tex",
        DOC / "evidence-data.tex",
        DOC / "evidence.pdf",
        DOC / "figures/timeline.pdf",
        ROOT / "tests/test_acg_exchange.py",
        ROOT / "tests/test_acg_exchange.mjs",
        ROOT / "tests/test_acg_review.py",
        ROOT / "tests/test_acg_review.mjs",
        ROOT / "tools/acg_runtime_checks.py",
        x.s.JS.with_name("acg_verify_gjs.js"),
        x.s.JS.with_name("acg_runtime_inputs.mjs"),
        *[
            ROOT / "tools" / (n + ".py")
            for n in (
                "acg_departure_runs",
                "acg_release_runs",
                "acg_editable_runs",
                "acg_immediate_runs",
                "acg_clock_runs",
                "acg_clock_audit",
                "acg_deadline_runs",
                "acg_cut_runs",
                "acg_first_empty",
                "acg_first_offers",
                "acg_exchange",
                "acg_exchange_extensions",
                "acg_exchange_review",
                "acg_exchange_validation",
                "acg_exchange_review_support",
                "acg_exchange_figures",
                "acg_exchange_tables",
                "acg_exchange_support",
                "acg_exchange_origin",
                "acg_exchange_verify",
            )
        ],
        *[
            x.s.JS.parent / ("acg_" + n + ".mjs")
            for n in (
                "departure",
                "departure_exchange",
                "release",
                "editable",
                "immediate",
                "late",
                "cut_checks",
                "clock",
                "clock_audit",
                "deadline",
                "first_empty",
                "first_offers",
            )
        ],
    ]


def check_reduced(path, body):
    """Reduced ledgers contain numbers, enumerated labels, software versions and digests, never free text."""
    error = f"Unapproved reduced data in {path.name}"

    def digest(value):
        return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value)

    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError(error)
        return obj

    def token(value):
        return (
            value in REDUCED_FIELDS
            or value in {"", "False", "True", "tas", "offers", "relaxed", "repetition", "percentage points"}
            or re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}|-?\d{1,20}(?:\.\d{1,25})?(?:[eE][+-]?\d{1,3})?", value)
        )

    def visit(value, field=""):
        if isinstance(value, dict):
            for key, child in value.items():
                if key not in REDUCED_FIELDS:
                    # Acquisition manifests identify omitted inputs by relative path and digest only.
                    if not (
                        re.fullmatch(r"(?:tools|results/research|docs/paper/acg2027|runs/tas)/[\w./-]+", key)
                        and ".." not in key.split("/")
                        and digest(child)
                    ):
                        raise ValueError(error)
                if key == "control" and not isinstance(child, bool):
                    raise ValueError(error)
                if key == "controls" and (path.name != "cut_summary.json" or not isinstance(child, dict)):
                    raise ValueError(error)
                if key.endswith("_sha256") or key in {"digest", "encoding", "hash", "prefix", "suffix"}:
                    if not digest(child) and not (key == "input_sha256" and child is None):
                        raise ValueError(error)
                visit(child, key)
        elif isinstance(value, list):
            # A decision trace contains reduced decision objects, never a tape of input bytes.
            if field == "path" and not all(isinstance(item, dict) for item in value):
                raise ValueError(error)
            for child in value:
                visit(child, field)
        elif isinstance(value, str) and not token(value):
            if (
                field in {"id", "check"}
                and len(value) <= 128
                and all(part and token(part) for part in value.split("/"))
            ):
                return
            metadata = {
                "start_utc": r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?\+00:00",
                "version": r"gjs \d+\.\d+\.\d+",
                "node": r"v\d+\.\d+\.\d+",
                "python": r"\d+\.\d+\.\d+ \([\w ,:]+\) \[GCC [\d.]+\]",
            }
            if field not in metadata or not re.fullmatch(metadata[field], value):
                raise ValueError(error)

    text = body.decode("utf-8-sig")
    if path.suffix == ".csv":
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        names = next(reader, [])
        if not names or len(names) != len(set(names)) or not set(names) <= CSV_FIELDS:
            raise ValueError(error)
        for row in reader:
            for key, value in zip(names, row, strict=True):
                visit(value, key)
    elif path.suffix == ".json":
        data = json.loads(text, object_pairs_hook=unique)
        if not isinstance(data, dict):
            raise ValueError(error)
        visit(data)
    elif path.name == "distances.sha256":
        names = [f"results/research/acg-dec24/distance-{track}.json" for track in x.s.DEV]
        lines = text.splitlines()
        if len(lines) != len(names) or any(
            not re.fullmatch(r"[a-f0-9]{64}  " + re.escape(name), line) for name, line in zip(names, lines, strict=True)
        ):
            raise ValueError(error)
    else:
        raise ValueError(error)


def evidence(extra):
    """Only approved, reduced inputs, plus the previously reviewed immutable base."""
    frozen = member_bytes(FROZEN)
    if checksum(frozen) != FROZEN_SHA256:
        raise ValueError("Unexpected base archive")
    with zipfile.ZipFile(io.BytesIO(frozen)) as z:
        files = {p: z.read(p) for p in z.namelist() if p not in ("README.md", "SHA256SUMS")}
    display = {str((DOC / n).relative_to(ROOT)): member_bytes(DOC / n) for n in DISPLAY_FILES}
    if extra != display:
        raise ValueError("Unexpected numerical archive figures or tables")
    for f in reduced_paths():
        name = str(f.relative_to(ROOT))
        if name in files or name in display:
            raise ValueError("Duplicate numerical archive member")
        body = member_bytes(f)
        if f.is_relative_to(OUT) or f == x.s.OUT / "repetition.json":
            check_reduced(f, body)
        files[name] = body
    files.update(display)
    files["README.md"] = files[str((DOC / "replication.md").relative_to(ROOT))]
    files["SHA256SUMS"] = checksums(files)
    print(f"{len(files)} files in numerical archive")
    return archive(files)


def package(check_only):
    # A figure can change without invalidating the already-compiled companion PDF.
    # Require all three renderers to agree with this exact revision before bundling.
    for kind in ("tables", "figures", "support"):
        run(sys.executable, f"tools/acg_exchange_{kind}.py", cwd=ROOT)
    files = source_files()
    source_zip = archive(files)
    pdf = member_bytes(DOC / "build/paper.pdf")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        with zipfile.ZipFile(io.BytesIO(source_zip)) as z:
            z.extractall(folder)
        run("make", cwd=folder)
        preflight(folder)
        assert (folder / "build/paper.pdf").read_bytes() == pdf
        for n in ("paper.bbl", "DescriptionTexts.txt"):
            assert (folder / "build" / n).read_bytes() == files["generated/" + n]
    included = {str(DOC.relative_to(ROOT) / k): files[k] for k in DISPLAY_FILES}
    outputs = {
        "paper.pdf": pdf,
        "evidence.pdf": member_bytes(DOC / "evidence.pdf"),
        "paper-source.zip": source_zip,
        "replication.zip": evidence(included),
        "submission.txt": worksheet(),
    }
    outputs["SHA256SUMS"] = checksums(outputs)
    if any((DOC / k).resolve() != DOC / k for k in outputs):
        raise ValueError("Refusing to write or compare a linked deliverable")
    for k, v in outputs.items():
        dest = DOC / k
        if not check_only:
            dest.write_bytes(v)
        assert dest.read_bytes() == v, k
    print("Isolated source build matched exactly.", checksum(pdf))


def main():
    if not __debug__:
        raise RuntimeError("Enable Python assertions to run the publication checks.")
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--draft", action="store_true", help="Check the PDF, allowing fewer figures while data arrive.")
    group.add_argument("--write", action="store_true", help="Write the delivered bundles after all checks.")
    args = cli.parse_args()
    run("make")
    preflight(DOC, args.draft)
    if not args.draft:
        package(not args.write)


if __name__ == "__main__":
    main()
