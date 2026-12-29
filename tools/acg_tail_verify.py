"""Verify the reduced fixed-trajectory extension dataset using Python's standard library."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import re

if not __debug__:
    raise RuntimeError("Use Python without -O to retain the integrity checks")

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "results/research/acg-exchange/deadline.json"
RELEASE = ROOT / "results/research/acg-exchange/release.json"
OUT = ROOT / "results/research/acg-followup/extension-tail"
PHASE_A, PHASE_B = (OUT / d / "results.json" for d in ("reconstruct", "extend"))
ORIGINAL_SHA = "63de26651169842078356ff4277f86c0a26130caef3b4a79ac1d7aa2f56db905"
RELEASE_SHA = "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e"
TRACKS = ("desert-1", "summer-5", "summer-7", "winter-3", "winter-5")
LABEL = ("track", "seed", "worker", "receiver", "h", "mode")
ARMS = ("aligned", "standard")
CELLS = ((3000, "own"), (3000, "exchange"), (8000, "own"), (8000, "exchange"))
STAGES = ("early", "first_empty", "later_empty", "limit", "finish")


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compact_hash(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":")).encode()).hexdigest()


def digest(value):
    assert isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def label(row):
    return tuple(row[k] for k in LABEL)


def stage(row):
    if row["terminal"] == "deadline":
        assert not row["path"] and row["release"] is None
        return "early"
    if row["terminal"] == "no_candidate":
        assert row["path"][-1]["index"] == -1
        return "first_empty" if len(row["path"]) == 1 else "later_empty"
    assert row["terminal"] in ("limit", "finish")
    return row["terminal"]


def history():
    assert sha(HISTORY) == ORIGINAL_SHA and sha(RELEASE) == RELEASE_SHA
    source = read(HISTORY)
    rows = {label(r): r for r in source["rows"]}
    original = {label(r): r for r in read(RELEASE)["rows"] if not r["control"] and r["h"] in (3000, 8000)}
    assert len(rows) == len(source["rows"]) == 976 and rows.keys() == original.keys()
    assert sum(r["terminal"] == "finish" for r in rows.values()) == source["verified"] == 591
    assert sum(r["ticks"] for r in rows.values()) == 13_924_635_505
    assert [sum(r["finish_ms"] is not None for j, r in rows.items() if j[4:] == c) for c in CELLS] == [211,137,220,23]
    pairs = {j[:3] for j in rows}
    assert len(pairs) == 122 and Counter(j[0] for j in pairs) == dict(zip(TRACKS, [30,38,24,23,7]))
    assert set(rows) == {(*k,r,h,m) for k in pairs for r in ("standard","once") for h,m in CELLS}
    locks, prefixes, counts = {}, {}, {}
    for job,r in rows.items():
        track,seed,worker,receiver,h,mode = job
        assert seed in range(7,12) and worker in range(8) and not r["control"]
        assert r["stream"] == 280_000_000 + TRACKS.index(track)*100_000 + seed*1000 + worker
        assert r["b"] in (1000,2000) and r["prefix_ticks"] == r["b"]+h
        assert r["terminal"] in ("limit","finish")
        assert (r["terminal"] == "finish") == (r["finish_ms"] is not None) == (r["verified"] is True)
        assert (r["input_sha256"] is None) == (r["finish_ms"] is None)
        for key in ("prefix_sha256","lock_sha256","stream","draws","base_ms","b","finish_ms","input_sha256"):
            assert r[key] == original[job][key]
        donor = receiver if mode == "own" else ("standard" if receiver == "once" else "once")
        assert locks.setdefault((job[:3],donor,h),r["lock_sha256"]) == r["lock_sha256"]
        assert prefixes.setdefault(job[:4],r["prefix_sha256"]) == r["prefix_sha256"]
        end = r["base_ms"]+300
        assert r["end_frame"] == (r["finish_ms"] or end) <= end
        assert r["ticks"] == r["base_ms"] + r["prefix_ticks"] + sum(d["steps"] for d in r["path"])
        draws = r["draws"]
        assert counts.setdefault((job[:3], r["prefix_ticks"]),draws) == draws
        for i,d in enumerate(r["path"]):
            a = r["prefix_ticks"] + i*1000
            assert d["a"] == a < end and 0 <= d["index"] <= 128 and d["draws"] > draws
            assert 0 < d["steps"] <= min(1000,end-a) + 129*min(4000,end-a)
            draws = d["draws"]
            assert counts.setdefault((job[:3], a+1000),draws) == draws
        assert r["path"][-1]["a"] < r["end_frame"] <= r["path"][-1]["a"]+1000
    strata = {j:stage(r) for j,r in original.items() if j[4:] == (8000,"exchange")}
    assert Counter(strata.values()) == dict(zip(STAGES,[6,140,49,26,23]))
    return rows,strata


def check_endpoint(end, check, base, cutoff=None):
    assert set(end) == {"frame","finished","checkpoint","state_sha256","input_sha256"}
    for k in ("input_sha256","state_sha256"):
        digest(end[k])
    assert check["end"] == end and type(end["finished"]) is bool
    assert check["verification_steps"] == base + end["frame"]
    assert check["verifier_calls"] == int(end["finished"])
    assert check["game_verified"] is (True if end["finished"] else None)
    assert check["cutoff_sha256"] == (cutoff["input_sha256"] if cutoff else None)
    assert check["cpu_us"] > 0 and check["worker_ms"] > 0
    limit = base + (2000 if cutoff else 300)
    assert (base+300 if cutoff else 0) < end["frame"] <= limit
    if not end["finished"]:
        assert end["frame"] == limit
    ref, crossed = check["reference_crossings"], check["crossings"]
    assert sorted(ref) == ref and sorted(crossed) == crossed
    assert ref and all(0 < t <= base for t in ref)
    assert all(0 < t <= end["frame"] for t in crossed)
    assert end["checkpoint"] == len(crossed) <= len(ref)
    if end["finished"]:
        assert len(crossed) == len(ref)
    assert check["strict_violations"] == [
        dict(checkpoint=i,frame=t,limit=ref[i]+2000)
        for i,t in enumerate(crossed) if t > ref[i]+2000
    ]


def check_a(job, row, prior):
    assert row["phase"] == "reconstruct" and job == label(prior)
    for field in ("stream","base_ms","b","prefix_sha256","lock_sha256","release","prefix_ticks"):
        assert row[field] == prior[field]
    end = row["endpoint"]
    assert end["frame"] == prior["end_frame"] and end["finished"] == (prior["terminal"] == "finish")
    if end["finished"]:
        assert end["input_sha256"] == prior["input_sha256"] and row["historical_input_match"] is True
    else:
        assert row["historical_input_match"] is None
    assert row["cpu_us"] > 0 and row["worker_ms"] > 0
    assert row["draws_at_release"] == prior["draws"] and row["end_draws"] == prior["path"][-1]["draws"]
    assert row["decisions"] == len(prior["path"])
    assert row["decision_sha256"] == compact_hash([[d[k] for k in ("a","index","draws","steps")] for d in prior["path"]])
    assert row["historical_steps"] == prior["ticks"]
    assert row["commit_steps"] == end["frame"]-row["prefix_ticks"]
    assert 0 < row["base_steps"] <= row["base_ms"] + 300 - row["prefix_ticks"]
    assert row["ticks"] == row["base_ms"] + row["prefix_ticks"] + row["commit_steps"] + row["base_steps"]
    check_endpoint(end,row["check"],row["base_ms"])


def check_b(job, row, prior, a):
    base = prior["base_ms"]
    old,cap = base+300,base+2000
    assert row["phase"] == "extend" and job == label(prior) and prior["terminal"] == "limit"
    assert row["base_ms"] == base and row["stream"] == prior["stream"]
    assert row["cutoff"] == a["endpoint"] and row["draws_at_cutoff"] == a["end_draws"]
    digest(row["heap_sha256"])
    assert row["setup_steps"] == base+old
    assert row["ticks"] == row["setup_steps"] + sum(row[p]["ticks"] for p in ARMS)
    assert row["cpu_us"] > 0 and row["worker_ms"] > 0
    for p in ARMS:
        arm = row[p]
        check_endpoint(arm["endpoint"],arm["check"],base,row["cutoff"])
        assert arm["cutoff_sha256"] == a["endpoint"]["input_sha256"]
        assert arm["check"]["reference_crossings"] == a["check"]["reference_crossings"]
        assert [t for t in arm["check"]["crossings"] if t<=old] == a["check"]["crossings"]
    aligned,standard = (row[p] for p in ARMS)
    assert standard["first_unedited"] == aligned["endpoint"]
    assert aligned["ticks"] == aligned["endpoint"]["frame"]-old <= 1700
    assert len(standard["path"]) in (1,2)
    draws,frame,steps = row["draws_at_cutoff"],old,0
    for i,d in enumerate(standard["path"]):
        assert d["a"] == frame == old+1000*i
        assert 0 <= d["index"] <= 128 and d["draws"] > draws
        assert 129 <= d["rollout"] <= 129*(cap-frame)
        assert 1 <= d["commit"] <= min(1000,cap-frame)
        if i == 0:
            assert d["rollout"] >= aligned["ticks"] + 128
        frame += d["commit"]
        steps += d["commit"] + d["rollout"]
        draws = d["draws"]
    assert frame == standard["endpoint"]["frame"]
    assert steps == standard["ticks"] <= 311_300


def phase_rows(entries, expected):
    assert [tuple(e["job"]) for e in entries] == list(expected)
    assert all(e["status"] == "completed" and e["wall_ms"] >= 0 for e in entries)
    return {tuple(r["job"]):r for r in entries}


def validate_a(entries, hist):
    rows = phase_rows(entries,hist)
    ref = {}
    for job,r in rows.items():
        check_a(job,r,hist[job])
        cross = r["check"]["reference_crossings"]
        assert ref.setdefault(job[0],cross) == cross
    assert len(rows) == 976
    return rows


def validate_b(entries, hist, a):
    rows = phase_rows(entries,[j for j,r in hist.items() if r["terminal"] == "limit"])
    assert len(rows) == 385
    draws = {}
    for job,r in rows.items():
        check_b(job,r,hist[job],a[job])
        for d in r["standard"]["path"]:
            assert draws.setdefault((job[:3],d["a"]),d["draws"]) == d["draws"]
    return rows


def cell(jobs, hist, tails):
    trials = [j for j in jobs if j in tails]
    previous = len(jobs)-len(trials)
    def success(j,p):
        return tails[j][p]["endpoint"]["finished"]
    paired = [sum((success(j,"aligned"),success(j,"standard")) == mask for j in trials)
              for mask in ((True,True),(True,False),(False,True),(False,False))]
    out = dict(attempts=len(jobs), previous=previous, limits=len(trials),
               paired=dict(zip(("both","aligned_only","standard_only","neither"),paired)),
               historical_ticks=sum(hist[j]["ticks"] for j in jobs))
    for p in ARMS:
        finishes = [j for j in trials if success(j,p)]
        times = [tails[j][p]["endpoint"]["frame"] - hist[j]["base_ms"] for j in finishes]
        out[p] = dict(added=len(finishes), total=previous+len(finishes),
                      added_by={str(t):sum(x <= t for x in times) for t in (500,1000,2000)},
                      successful_strict_violations=sum(bool(tails[j][p]["check"]["strict_violations"]) for j in finishes),
                      ticks=sum(tails[j][p]["ticks"] for j in trials))
    return out


def grid(jobs, hist, tails):
    cells = {f"{h}_{mode}":cell([j for j in jobs if j[4:] == (h,mode)],hist,tails) for h,mode in CELLS}
    n = cells["3000_own"]["attempts"]
    assert n and all(c["attempts"] == n for c in cells.values())
    delta = {}
    for p in ("previous",*ARMS):
        def count(h,m):
            entry = cells[f"{h}_{m}"]
            return entry["previous"] if p == "previous" else entry[p]["total"]
        d3,d8 = (count(h,"own")-count(h,"exchange") for h in (3000,8000))
        delta[p] = dict(n=n,d3=d3,d8=d8,d8_minus_d3=d8-d3)
    return dict(cells=cells, gap_numerators=delta)


def summarize(hist,strata,a,b):
    def worker_totals(rows,checks):
        return dict(steps=sum(x["ticks"] for x in rows),
                    replay_steps=sum(c["verification_steps"] for c in checks),
                    verifier_calls=sum(c["verifier_calls"] for c in checks),
                    worker_cpu_us=sum(x["cpu_us"] for x in rows),
                    replay_cpu_us=sum(c["cpu_us"] for c in checks),
                    summed_job_ms=sum(x["wall_ms"] for x in rows),
                    successful_strict_violations=sum(bool(c["strict_violations"]) for c in checks if c["game_verified"]))
    atot = worker_totals(a.values(),[r["check"] for r in a.values()])
    btot = worker_totals(b.values(),[r[p]["check"] for r in b.values() for p in ARMS])
    atot.update(steps_by_type={field:sum(r[field] for r in a.values())
                                for field in ("base_ms","prefix_ticks","base_steps","commit_steps")})
    btot.update(setup=sum(x["setup_steps"] for x in b.values()),
                by_policy={p:sum(x[p]["ticks"] for x in b.values()) for p in ARMS})
    btot["distinct_late_successes"] = len({
        (j[0],r[p]["endpoint"]["frame"],r[p]["endpoint"]["input_sha256"])
        for j,r in b.items() for p in ARMS if r[p]["endpoint"]["finished"]})
    assert atot["steps"] == sum(atot["steps_by_type"].values())
    assert btot["steps"] == btot["setup"] + sum(btot["by_policy"].values())
    assert atot["verifier_calls"] == 591
    return dict(
        overall=grid(list(hist),hist,b),
        by_track={t:grid([j for j in hist if j[0] == t],hist,b) for t in TRACKS},
        by_receiver={r:grid([j for j in hist if j[3] == r],hist,b) for r in ("standard","once")},
        prior_stage_8s_exchanged={s:cell([j for j,k in strata.items() if k == s],hist,b) for s in STAGES},
        work=dict(historical={k:sum(x[k] for x in hist.values()) for k in ("ticks","cpu_us","wall_ms")},
                  reconstruction=atot,extension=btot),
    )


def read_verified():
    hist,strata = history()
    ra,rb = read(PHASE_A),read(PHASE_B)
    for data,phase in ((ra,"reconstruct"),(rb,"extend")):
        digest(data["manifest_sha256"])
        assert data["completed"] and data["parameters"]["phase"] == phase
        assert data["parameters"]["history_sha256"] == ORIGINAL_SHA
        assert data["parameters"]["release_sha256"] == RELEASE_SHA
        assert data["parameters"]["policies"] == list(ARMS)
        assert data["parameters"]["extension_schedule"] == [list(j) for j,r in hist.items() if r["terminal"] == "limit"]
    assert rb["parameters"]["prior_manifest_sha256"] == ra["manifest_sha256"]
    assert rb["parameters"]["prior_result_sha256"] == sha(PHASE_A)
    a = validate_a(ra["jobs"],hist)
    b = validate_b(rb["jobs"],hist,a)
    return hist,strata,a,b


def main():
    hist,strata,a,b = read_verified()
    report = summarize(hist,strata,a,b)
    summary = OUT / "summary.json"
    if summary.exists():
        assert read(summary) == report
    print("Verified 976 reduced reconstructions and 385 paired extensions.")
    print("These checks validate reduced records and counts. Private controls and physics are outside their scope.")
    print(json.dumps(report["overall"],sort_keys=True,indent=2))


if __name__ == "__main__":
    main()
