"""Reconstruct and independently check checkpoint crossings in the gate pilot.

Requires the private pilot inputs and the same local game cache as the pilot.
Only the modified runner's source is written to a temporary directory. Private
controls pass between subprocesses in memory; the output contains no controls.
This is an audit of finished transcripts, not of discarded candidate rollouts.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import acg_release_runs as release

NODE = Path.home() / ".local/node/bin/node"
PILOT = ROOT / "results/research/acg-followup/gate/pilot.json"
MANIFEST = ROOT / "runs/research/acg-followup/gate/manifest.json"
OUTPUT = ROOT / "results/research/acg-followup/gate/boundary-audit.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_node(script, data=None):
    proc = subprocess.run(["nice", "-n", "8", str(NODE), str(script)],
                          input=json.dumps(data) if data is not None else None,
                          text=True, cwd=ROOT, capture_output=True, check=True)
    return json.loads(proc.stdout)


def main():
    script_hash = digest(Path(__file__).resolve())
    unsealed = {name: digest(ROOT / name) for name in
                ("tools/polysim/acg_penalty.mjs", "tools/acg_penalty_runs.py")}
    pilot = json.loads(PILOT.read_text())
    manifest = json.loads(MANIFEST.read_text())
    seal = digest(MANIFEST)
    assert seal == pilot["seal_sha256"]
    for path, expected in manifest["hashes"].items():
        assert digest(ROOT / path) == expected, path
    _, arms = release.source()
    source = (ROOT / "tools/acg_gate_run.mjs").read_text()
    source = source.replace("'./polysim/", "'" + (ROOT / "tools/polysim").as_uri() + "/")
    anchor = "console.log(JSON.stringify({track:name"
    assert source.count(anchor) == 1
    source = source.replace(anchor, "console.log(JSON.stringify({audit_keys:finish_ms===null?null:"
                            "Buffer.from(applied.subarray(0,finish_ms)).toString('base64'),track:name")
    # Independent stepping and checkpoint extraction. In particular, it does
    # not use the shared drive(), expired(), or referenceTrace() routines.
    replay_js = r'''
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {environment} from 'ENV_URI';
const {track:name, input_b64, digest, finish} = JSON.parse(readFileSync(0,'utf8'));
const {sim, track, keys:base, frames:baseFrames}=await environment(name);
const output=Buffer.from(input_b64,'base64');
assert.equal(createHash('sha256').update(output).digest('hex'),digest);
function crossings(keys, limit) {
  const car=sim.createCar(track), times=[]; let previous=0;
  while(car.frames<limit && !car.hasFinished) {
    const bits=keys[car.frames]; assert.notEqual(bits,undefined);
    const st=sim.step(car,{up:!!(bits&1),right:!!(bits&2),down:!!(bits&4),left:!!(bits&8),reset:false});
    const bytes=new Uint8Array(st), index=(bytes[11]&2)?15:12;
    const cp=bytes[index]+256*bytes[index+1]; assert(cp>=previous);
    while(previous<cp) {times.push(car.frames); previous++;}
  }
  const result={frames:car.frames,finished:car.hasFinished,crossings:times};
  sim.deleteCar(car); return result;
}
const baseResult=crossings(base,baseFrames+1), result=crossings(output,finish+1);
assert(baseResult.finished && baseResult.frames===baseFrames);
assert(result.finished && result.frames===finish);
assert.equal(result.crossings.length,baseResult.crossings.length);
const margins=result.crossings.map((t,i)=>baseResult.crossings[i]+2000-t);
console.log(JSON.stringify({reference_crossings:baseResult.crossings,
                            output_crossings:result.crossings,deadline_margins_ms:margins}));
'''.replace("ENV_URI", (ROOT / "tools/polysim/acg_penalty.mjs").as_uri())
    synthetic_js = r'''
import {drive} from 'DRIVE_URI';
import {expired} from 'EXPIRED_URI';
const state=cp=>{const a=new ArrayBuffer(227);new Uint8Array(a)[12]=cp;return a};
function trial(crossing) {
  let car={frames:0,hasFinished:false,state:state(0)};
  const sim={step(c){c.frames++;c.state=state(c.frames>=crossing?1:0);return c.state}};
  drive(sim,car,()=>0,new Uint8Array(10),5,[2]);
  return {scheduled_crossing:crossing,deadline:2,stop_frame:car.frames,
          checkpoint_crossed:car.frames>=crossing,expired:expired(car,[2]),
          strict_deadline_met:crossing<=2};
}
console.log(JSON.stringify([trial(2),trial(3),trial(4)]));
'''.replace("DRIVE_URI", (ROOT / "tools/polysim/repair.mjs").as_uri()).replace(
        "EXPIRED_URI", (ROOT / "tools/polysim/acg_release.mjs").as_uri())
    finished = [r for r in pilot["rows"] if r["finish_ms"] is not None]
    assert len(finished) == 8
    results = []
    with tempfile.TemporaryDirectory(prefix="acg-boundary-audit-") as tmp:
        tmp = Path(tmp)
        capture = tmp / "capture.mjs"
        replay = tmp / "replay.mjs"
        synthetic = tmp / "synthetic.mjs"
        capture.write_text(source)
        replay.write_text(replay_js)
        synthetic.write_text(synthetic_js)
        regression = run_node(synthetic)
        assert regression == [
            {"scheduled_crossing": 2, "deadline": 2, "stop_frame": 5,
             "checkpoint_crossed": True, "expired": False, "strict_deadline_met": True},
            {"scheduled_crossing": 3, "deadline": 2, "stop_frame": 5,
             "checkpoint_crossed": True, "expired": False, "strict_deadline_met": False},
            {"scheduled_crossing": 4, "deadline": 2, "stop_frame": 3,
             "checkpoint_crossed": False, "expired": True, "strict_deadline_met": False},
        ]
        for row in finished:
            if row["policy"] == "gate":
                continue  # Checked against its matching immediate transcript below.
            assert row["policy"] in ("own", "immediate")
            t, seed, worker, receiver = (row[k] for k in ("track", "seed", "worker", "receiver"))
            pair = release.payload((t, seed, worker, receiver, 0, "immediate"), arms)["pair"]
            actual = run_node(capture, {"pair": pair, "receiver": receiver, "policy": row["policy"]})
            private = actual.pop("audit_keys")
            stable = lambda x: {k: v for k, v in x.items() if k not in ("wall_ms", "cpu_us")}
            assert stable(actual) == stable(row)
            observed = run_node(replay, {"track": t, "input_b64": private,
                                        "digest": row["input_sha256"], "finish": row["finish_ms"]})
            assert all(margin >= 0 for margin in observed["deadline_margins_ms"])
            results.append({"track": t, "seed": seed, "worker": worker, "receiver": receiver,
                            "policy": row["policy"], "finish_ms": row["finish_ms"],
                            "input_sha256": row["input_sha256"], "reconstruction": "rerun",
                            **observed})
            print("checked", t, receiver, row["policy"], flush=True)
        for row in finished:
            if row["policy"] != "gate":
                continue
            match = [r for r in results if r["track"] == row["track"] and r["seed"] == row["seed"]
                     and r["worker"] == row["worker"] and r["receiver"] == row["receiver"]
                     and r["policy"] == "immediate"]
            assert len(match) == 1 and row["accepted"] is False
            assert row["input_sha256"] == match[0]["input_sha256"]
            assert row["finish_ms"] == match[0]["finish_ms"]
            results.append({**match[0], "policy": "gate", "reconstruction": "same digest as immediate"})
    assert len(results) == 8
    assert digest(MANIFEST) == seal
    assert digest(Path(__file__).resolve()) == script_hash
    assert all(digest(ROOT / name) == value for name, value in unsealed.items())
    for path, expected in manifest["hashes"].items():
        assert digest(ROOT / path) == expected, path
    result = {
        "method": "Rerun six distinct successes with capture-only instrumented driver, match all "
                  "saved non-timing fields and input hashes, then replay from tick zero in a separate "
                  "unpruned stepping loop. Two successful gate rows share immediate output hashes.",
        "scope": "Finished transcripts only; discarded candidates and historical decisions are not audited.",
        "units": "Crossing frames and margins are milliseconds; margin = reference crossing + 2000 - output crossing.",
        "pilot_seal_sha256": seal,
        "pilot_json_sha256": digest(PILOT),
        "audit_script_sha256": script_hash,
        "current_unsealed_dependency_sha256": unsealed,
        "node_version": subprocess.check_output([str(NODE), "--version"], text=True).strip(),
        "synthetic_boundary_regression": regression,
        "cases": results,
    }
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n")
    print("saved", len(results), "redacted case records to", OUTPUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
