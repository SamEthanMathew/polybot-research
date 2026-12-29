"""Finite sensitivity check using the paired extensions. Requires no game assets."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from itertools import product
from pathlib import Path

import acg_tail_validation as validation
import acg_tail_verify as checks

PLAN = validation.DOC / "sensitivity-plan.md"
FILES = (PLAN, Path(__file__).resolve())
INTENT = checks.OUT / "sensitivity-intent.json"
SUMMARY = checks.OUT / "sensitivity.json"
POINTS = (300,500,1000,2000)
SIGNS = {(3000,"own"):-1,(3000,"exchange"):1,(8000,"own"):1,(8000,"exchange"):-1}


def hashes():
    return {str(p.relative_to(checks.ROOT)):checks.sha(p) for p in FILES}


def freeze():
    import acg_fixed_runs as fixed
    start = validation.RAW / "reconstruct"
    assert not INTENT.exists() and not (validation.RAW / "extend").exists()
    ledger = checks.read(start / "dispatch.json")
    assert not ledger["completed"]
    receipt = dict(created=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   prior_reconstructions=sum(r["status"]=="completed" for r in ledger["jobs"]),
                   prior_manifest_sha256=checks.sha(start/"manifest.json"),hashes=hashes())
    fixed.write(INTENT,receipt,private=False)
    print("Fixed arithmetic sensitivity check",checks.sha(INTENT))


def extremes(cases):
    lo = sum(min(x) for x in cases)
    hi = sum(max(x) for x in cases)
    return lo,hi


def check_fixture():
    cases = [(0,1),(0,-1),(-1,0),(1,0),(-1,-1),(1,1),(0,0)]
    observed = {sum(values) for values in product(*cases)}
    assert observed == set(range(-2,3))
    assert extremes(cases) == (min(observed),max(observed))


def summarize(rows, hist, tails):
    sizes = [sum(j[4:]==c for j in rows) for c in SIGNS]
    assert len(set(sizes)) == 1 and sizes[0]>0
    old = {c:sum(hist[j]["finish_ms"] is not None for j in rows if j[4:]==c) for c in SIGNS}
    n0 = sum(SIGNS[c]*old[c] for c in SIGNS)
    max3 = sizes[0]-old[3000,"own"]
    identity = dict(n=sizes[0],numerator=n0,own_3s_timeouts=max3,
                    borrowed_8s_timeouts=sizes[0]-old[8000,"exchange"],
                    necessary_borrowed_8s=max(0,n0-max3))
    ranges = []
    for point in POINTS:
        changes = {}
        for j in rows:
            if j not in tails:
                assert hist[j]["terminal"] == "finish"
                continue
            success = []
            for arm in checks.ARMS:
                end = tails[j][arm]["endpoint"]
                success.append(int(end["finished"] and end["frame"] <= hist[j]["base_ms"]+point))
            changes[j] = tuple(SIGNS[j[4:]]*x for x in success)
        low,high = extremes(list(changes.values()))
        joined = {c:[pair for j,pair in changes.items() if j[4:]==c] for c in SIGNS}
        lo = {c:old[c]+sum(all(x) for x in joined[c]) for c in SIGNS}
        hi = {c:old[c]+sum(any(x) for x in joined[c]) for c in SIGNS}
        assert lo[8000,"own"]-hi[8000,"exchange"]-hi[3000,"own"]+lo[3000,"exchange"] == n0+low
        assert hi[8000,"own"]-lo[8000,"exchange"]-lo[3000,"own"]+hi[3000,"exchange"] == n0+high
        observed = {arm:n0+sum(v[i] for v in changes.values()) for i,arm in enumerate(checks.ARMS)}
        assert all(n0+low <= value <= n0+high for value in observed.values())
        assert high-low == sum(a!=b for a,b in changes.values())
        ranges.append(dict(allowance_ms=point,lower=n0+low,upper=n0+high,**observed))
    assert ranges[0]["lower"] == ranges[0]["upper"] == n0
    return dict(history=identity,numerators=ranges)


def compute():
    check_fixture()
    hist,_,_,b = checks.read_verified()
    spec = checks.read(INTENT)
    assert spec["hashes"] == hashes()
    assert spec["prior_manifest_sha256"] == checks.read(checks.PHASE_A)["manifest_sha256"]
    original = checks.read(checks.OUT/"summary.json")
    result = dict(overall=summarize(list(hist),hist,b),
                  by_track={t:summarize([j for j in hist if j[0]==t],hist,b) for t in checks.TRACKS},
                  by_receiver={r:summarize([j for j in hist if j[3]==r],hist,b) for r in ("standard","once")},
                  intent_sha256=checks.sha(INTENT),extension_sha256=checks.sha(checks.PHASE_B))
    assert result["overall"]["history"] == dict(n=244,numerator=123,own_3s_timeouts=33,
                                                borrowed_8s_timeouts=221,necessary_borrowed_8s=90)
    for p in checks.ARMS:
        assert result["overall"]["numerators"][-1][p] == original["overall"]["gap_numerators"][p]["d8_minus_d3"]
    for key in ("by_track","by_receiver"):
        for i,overall in enumerate(result["overall"]["numerators"]):
            for col in ("lower","upper",*checks.ARMS):
                assert sum(r["numerators"][i][col] for r in result[key].values()) == overall[col]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",nargs="?",default="verify",choices=("freeze","publish","verify"))
    action = parser.parse_args().action
    if action == "freeze":
        freeze()
    else:
        result = compute()
        if action == "publish":
            import acg_fixed_runs as fixed
            assert not SUMMARY.exists()
            fixed.write(SUMMARY,result,private=False)
        assert checks.read(SUMMARY) == result
        print(result["overall"])
