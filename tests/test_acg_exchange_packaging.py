"""Exercise the publication boundary in a synthetic checkout, without reading any study output."""

import io
import json
import zipfile
from pathlib import Path

import pytest

from tools import acg_exchange_build as build
from tools import acg_exchange_review as review


@pytest.fixture
def distribution(tmp_path, monkeypatch):
    doc = tmp_path / "docs/paper/acg2027/exchange"
    out = tmp_path / "results/research/acg-exchange"
    frozen = doc.parent / "dec24/evidence.zip"
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "DOC", doc)
    monkeypatch.setattr(build, "OUT", out)
    monkeypatch.setattr(build, "FROZEN", frozen)
    monkeypatch.setattr(build.x.s, "OUT", out.parent / "acg-extension")
    monkeypatch.setattr(build.x.s, "JS", tmp_path / "tools/polysim/acg_penalty.mjs")

    def put(path, body):
        assert path.resolve().is_relative_to(tmp_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)

    base = build.archive({"LICENSE": b"license", "README.md": b"old instructions"})
    put(frozen, base)
    monkeypatch.setattr(build, "FROZEN_SHA256", build.checksum(base))
    for name in build.LEDGERS | {f"provenance/{n}" for n in build.PROVENANCE}:
        put(out / name, b"")
    for name in build.PLANS:
        put(doc / name, b"")
    for path in build.reduced_paths():
        if path.suffix == ".csv":
            body = b"track,seed\nsummer-7,7\n"
        elif path.suffix == ".json":
            body = b'{"n":1}'
        elif path.suffix == ".sha256":
            body = "".join(
                f"{'a' * 64}  results/research/acg-dec24/distance-{t}.json\n" for t in build.x.s.DEV
            ).encode()
        else:
            body = b"public"
        put(path, body)
    extra = {}
    for name in build.DISPLAY_FILES:
        put(doc / name, b"display")
        extra[str((doc / name).relative_to(tmp_path))] = b"display"
    return extra


def test_closed_archive_has_exactly_the_reviewed_members_and_checksums(distribution):
    expected = {str(p.relative_to(build.ROOT)) for p in build.reduced_paths()}
    expected |= set(distribution) | {"LICENSE", "README.md", "SHA256SUMS"}
    body = build.evidence(distribution)
    assert body == build.evidence(distribution)
    with zipfile.ZipFile(io.BytesIO(body)) as bundle:
        assert len(bundle.namelist()) == len(expected)
        assert set(bundle.namelist()) == expected
        assert bundle.read("README.md") == b"public"
        payload = {name: bundle.read(name) for name in expected - {"SHA256SUMS"}}
        assert build.checksums(payload) == bundle.read("SHA256SUMS")
        assert "results/research/acg-exchange/deadline.json" in payload
        assert "results/research/acg-exchange/runtime_combined.json" in payload
        assert "results/research/acg-exchange/provenance/deadline-manifest.json" in payload


@pytest.mark.parametrize("name", ["extra.csv", "recording.json", "provenance/log.txt", "provenance/mail.eml"])
def test_unreviewed_files_stop_packaging(distribution, name):
    (build.OUT / name).write_bytes(b"unapproved")
    with pytest.raises(ValueError, match="Unexpected"):
        build.evidence(distribution)


def test_missing_ledger_or_extra_plan_stops_packaging(distribution):
    extra = build.DOC / "personal-plan.md"
    extra.write_bytes(b"unapproved")
    with pytest.raises(ValueError, match="plan"):
        build.evidence(distribution)
    extra.unlink()
    (build.OUT / "runtime_additions.csv").unlink()
    with pytest.raises(ValueError, match="missing"):
        build.evidence(distribution)


def test_unapproved_extras_replacements_and_base_are_rejected(distribution):
    with pytest.raises(ValueError, match="figures or tables"):
        build.evidence({**distribution, "private/inbox.eml": b"private"})
    with pytest.raises(ValueError, match="figures or tables"):
        build.evidence({**distribution, next(iter(distribution)): b"replacement"})
    build.FROZEN.write_bytes(b"unexpected")
    with pytest.raises(ValueError, match="base archive"):
        build.evidence(distribution)


def test_symlinked_member_or_directory_stops_packaging(distribution):
    target = build.OUT / "clock.json"
    target.unlink()
    target.symlink_to(build.OUT / "release.json")
    with pytest.raises(ValueError, match="symlink"):
        build.evidence(distribution)
    target.unlink()
    target.write_bytes(b'{"n":1}')
    actual = build.ROOT / "other"
    (build.DOC / "figures").rename(actual)
    (build.DOC / "figures").symlink_to(actual, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        build.evidence(distribution)


@pytest.mark.parametrize(
    "name,body",
    [
        ("release.json", b'{"rows":[{"\\u0072ecording":"1"}]}'),
        ("cuts.json", b'{"trials":[{"final_recording":[] }]}'),
        ("runtime.json", b'{"results":[{"playerID":5}]}'),
        ("runtime.json", b'{"results":[{"encoding":"non-digest"}]}'),
        ("cuts.json", b'{"controls":[1,0]}'),
        ("cuts.json", b'{"control":[1,0]}'),
        ("cuts.json", b'{"prefix":[1,0]}'),
        ("cuts.json", b'{"path":[1,0]}'),
        ("cuts.json", b'{"input_sha256":"1"}'),
        ("release.json", b'{"checked":1,"checked":2}'),
        ("provenance/dev-manifest.json", b'{"runs/tas/summer-5.json":"payload"}'),
        ("provenance/distances.sha256", b"private text"),
        ("release_pairs.csv", b'"\xef\xbb\xbfrecording",seed\n0,1\n'),
        ("release_pairs.csv", b'track,"recording"\nsummer-1,1\n'),
        ("runtime_cases.csv", b"player_name,player_id,email\n1,2,3\n"),
        ("runtime_cases.csv", b"track,seed\nsummer-1,1,hidden\n"),
        ("runtime_cases.csv", b"track,track\nsummer-1,summer-2\n"),
        ("runtime_cases.csv", b"track,seed\nexample@example.org,1\n"),
    ],
)
def test_private_or_malformed_ledger_stops_packaging(distribution, name, body):
    (build.OUT / name).write_bytes(body)
    with pytest.raises(ValueError):
        build.evidence(distribution)


def test_required_final_schemas_accept_digests_and_signed_differences():
    digest = "a" * 64
    rows = [
        dict(
            track="summer-5",
            seed=7,
            worker=1,
            receiver="once",
            seconds=h,
            mode=mode,
            original=1,
            original_gain_ms=0,
            original_steps=1,
            new=int(mode == "exchange"),
            new_gain_ms=0,
            new_steps=2,
            committed=1,
            same_path=0,
            category="finish" if mode == "exchange" else "limit",
        )
        for h in [3, 8]
        for mode in ["own", "exchange"]
    ]
    summary = dict(all=review.gap(rows), by_previous={"first_empty": review.paired_effects(rows)}, total_steps=8)
    build.check_reduced(Path("deadline_summary.json"), json.dumps(summary).encode())
    identity = f"summer-5/123/{digest}"
    runtime = dict(source={"tools/acg_deadline_runs.py": digest}, results=[dict(id=identity, encoding=digest)])
    build.check_reduced(Path("runtime_deadline.json"), json.dumps(runtime).encode())
    entry = f"deadline/summer-5/7/1/once/8000/exchange,summer-5,deadline,123,0,{identity},1"
    build.check_reduced(
        Path("runtime_additions.csv"), f"id,track,group,target,offset,check,accepted\n{entry}\n".encode()
    )


@pytest.mark.parametrize("name", ["../item", "/item", "file\x00hidden", "a\\..\\b", "a//b", "C:/item"])
def test_nonportable_or_ambiguous_archive_names_are_rejected(name):
    with pytest.raises(ValueError, match="Unsafe"):
        build.archive({name: b"example"})
