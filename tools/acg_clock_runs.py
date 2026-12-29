"""Post-review timing-matched edit control. The 488 jobs only change edits 65 through 128."""

import argparse
from pathlib import Path

if __package__:
    from . import acg_immediate_runs as immediate
else:
    import acg_immediate_runs as immediate

e = immediate.editable
s = immediate.s
release = immediate.release
OUT = release.OUT
PHASE = "clock"
PLAN = immediate.PLAN.with_name("clock-plan.md")
JS = immediate.JS.with_name("acg_clock.mjs")
EXTRA = (
    PLAN,
    JS,
    Path(__file__).resolve(),
    OUT / "release.json",
    OUT / "immediate.json",
    OUT / "editable.json",
    *immediate.EXTRA,
)
AUDIT = """
  // Replace the centre, preserving proposals 1-64 and every other aspect of the policy.
  // Compare the same draws to Partner until the first *actual* divergence of the two pools.
  const audit=donorCentres(opts.propose,keys);
  const otherAudit=donorCentres(opts.propose,donor);
  let firstPool=null;
  opts.propose=(roll,scratch,a,z)=>{
    if (firstPool!==null) return audit.propose(roll,scratch,a,z);
    const shadow=scratch.slice(), randoms=[];
    audit.propose(()=>{const u=roll();randoms.push(u);return u;},scratch,a,z);
    let k=0;
    otherAudit.propose(()=>{assert(k<randoms.length);return randoms[k++];},shadow,a,z);
    assert.equal(k,randoms.length);
    if (Buffer.compare(scratch.subarray(a,z),shadow.subarray(a,z))) firstPool=a;
  };
  const template_sha256=sha(keys.subarray(0,T));
  const same_suffix=Buffer.compare(keys.subarray(b,T+2000),donor.subarray(b,T+2000))===0;
  const same_release=Buffer.compare(keys.subarray(stop,T+300),donor.subarray(stop,T+300))===0;
"""


def template():
    """Require byte-for-byte agreement outside of the explicitly described changes."""
    immediate.twins()
    source = immediate.JS.read_text()
    source = (
        "// Timing-matched control for both releases. Source checked by acg_clock_runs.py.\n"
        + source[source.index("import assert") :]
    )
    return (
        source.replace('!control && h===0 && mode==="immediate"', "!control && (h===0 || h===3000)")
        .replace('["own","exchange"].includes(mode)', 'mode==="exchange"')
        .replace("\n  const audit=donorCentres(opts.propose,donor);\n  opts.propose=audit.propose;\n", AUDIT)
        .replace("    centres:audit.", "    firstPool, template_sha256, same_suffix, same_release,\n    centres:audit.")
    )


def schedule(pairs, arms):
    assert s.digest(PLAN) == "4f164ef94e18cbeba00bbda97a01d3a171409a2ae9df2317764081a9a4413d1f"
    assert s.digest(OUT / "release.json") == "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e"
    assert s.digest(OUT / "immediate.json") == "be557b6ba2c7f2de129ec499a92f846a94448c1801864733693f4ed51863fe91"
    assert s.digest(OUT / "editable.json") == "91f979b1b272ec9cae2b6ac7c941cc5e389161f4f72c45570f982671687a63bc"
    assert JS.read_text() == template() and AUDIT in JS.read_text()
    jobs = immediate.schedule(pairs, arms) + e.schedule(pairs, arms)
    assert len(jobs) == len(set(jobs)) == 488
    # Exercise both exact-match controls and a real replacement before the rest of the queue.
    jobs.sort(key=lambda k: -(arms[k[:4]]["base_ms"] - k[4]))
    sentinels = [
        min(
            (k for k in jobs if k[4] == h and pairs[k[:3]][partner(k)]["changed"] == changed),
            key=lambda k: arms[k[:4]]["base_ms"],
        )
        for h in (0, 3000)
        for changed in (False, True)
    ]
    return sentinels + [k for k in jobs if k not in sentinels]


def partner(k):
    return release.RECEIVERS[1 - release.RECEIVERS.index(k[3])]


def key(r):
    return tuple(r[i] for i in ("track", "seed", "worker", "receiver", "h", "mode"))


def comparisons():
    rows = s.read(OUT / "release.json")["rows"]
    base = {key(r): r for r in rows if not r["control"] and r["mode"] in ("exchange", "immediate")}
    other = {key(r): r for phase in ("immediate", "editable") for r in s.read(OUT / f"{phase}.json")["rows"]}
    assert len(other) == 488 and other.keys() <= base.keys()
    return base, other


def verify(row, job, pairs, arms, base, other):
    extra = {"firstPool", "template_sha256", "same_suffix", "same_release"}
    r = {k: v for k, v in row.items() if k not in extra}
    old = other[job]
    driver = immediate if job[4] == 0 else e
    driver.verify(r, job, pairs, arms)
    e.compare(r, base[job])
    assert row["same_suffix"] is (not pairs[job[:3]][partner(job)]["changed"])
    assert not row["same_suffix"] or row["same_release"]
    assert len(bytes.fromhex(row["template_sha256"])) == 32
    for field in ("prefix_sha256", "lock_sha256", "stream", "release", "prefix_ticks", "draws", "donor_sha256"):
        assert row[field] == old[field], field
    for new, prev in zip(r["path"], old["path"], strict=False):
        assert (new["a"], new["draws"]) == (prev["a"], prev["draws"])
    start = row["firstPool"]
    if row["same_release"]:
        assert start is None
        assert release.signed(r) == release.signed(old)
    if start is None:
        # Whether a key counts as an edit is relative to the template.
        # Two different templates can in principle yield an identical pool.
        assert {k: v for k, v in release.signed(r).items() if k != "centres"} == {
            k: v for k, v in release.signed(old).items() if k != "centres"
        }
    else:
        before = (start - row["prefix_ticks"]) // 1000
        assert before >= 0 and r["path"][before]["a"] == old["path"][before]["a"] == start
        assert r["path"][:before] == old["path"][:before]


def run(count, part):
    pairs, arms = release.source()
    for path, value in s.read(release.DEV)["provenance"]["hashes"].items():
        assert s.digest(s.ROOT / path) == value, path
    jobs = schedule(pairs, arms)
    base, other = comparisons()
    seal = s.manifest(PHASE, s.DEV, jobs, EXTRA)

    def load(job):
        raw = s.read(s.path_for(PHASE, *job))
        assert raw["manifest_sha256"] == seal
        row = raw["row"]
        assert (row["finish_ms"] is not None) == ("recording" in row)
        verify(row, job, pairs, arms, base, other)
        return row

    def launch(*job):
        start = s.now()
        row = s.node(JS, payload=release.payload(job, arms))
        verify(row, job, pairs, arms, base, other)
        s.write(s.path_for(PHASE, *job), dict(row=row, manifest_sha256=seal, start=start, end=s.now()))
        return row["ticks"]

    todo = []
    for job in jobs:
        if s.path_for(PHASE, *job).exists():
            load(job)
        else:
            todo.append(job)
    print(s.now(), "sealed", seal)
    s.launch(todo if part is None else todo[:part], count, launch)
    if part is not None and len(todo) > part:
        print(s.now(), len(todo) - part, "still pending")
        return
    assert s.manifest(PHASE, s.DEV, jobs, EXTRA) == seal
    rows = [load(k) for k in jobs]
    assert sum(r["same_suffix"] for r in rows) == 38
    assert all(len({r["template_sha256"] for r in rows if r["track"] == t}) == 1 for t in s.DEV)
    verified = s.verify_finished(rows, count)
    for row in rows:
        row.pop("recording", None)
    s.write(
        OUT / f"{PHASE}.json",
        dict(
            rows=rows,
            manifest_sha256=seal,
            verified=verified,
            hashes={str(p.relative_to(s.ROOT)): s.digest(p) for p in EXTRA},
        ),
    )
    print(s.now(), "validated", len(rows), "jobs", sum(r["ticks"] for r in rows), "steps")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=12)
    parser.add_argument("--part", type=int)
    args = parser.parse_args()
    assert args.jobs > 0 and (args.part is None or args.part > 0)
    run(args.jobs, args.part)
