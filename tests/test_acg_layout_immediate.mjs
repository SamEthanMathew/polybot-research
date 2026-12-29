// Fixture only. No game assets, study jobs, or recorded player inputs.
import assert from "node:assert/strict";
import test from "node:test";
import {immediate, validateInput} from "../tools/acg_layout_immediate.mjs";
import {sha} from "../tools/polysim/acg_penalty.mjs";
import {CONTROLS} from "../tools/polysim/transcript.mjs";

function fixture(receiver, blocked = false) {
  const T = 9050, b = 1000, source = new Uint8Array(60000), pair = {};
  for (const arm of ["standard", "once"]) {
    const input = source.slice(0,T);
    if (arm === "once") input[b-1] = 8;
    pair[arm] = {track:"test", replicate:0, arm, first_split:0, base_ms:T, verified:true,
      finish_ms:T, recording:input, source_sha256:sha(source.subarray(0,T)), input_sha256:sha(input)};
  }
  const task = {track:"test", replicate:0, b, pair, h:0, mode:"immediate", receiver, guide:"source",
    cap:20_000_000, stream:870000000};
  let cars = 0;
  const sim = {
    api:{Recording:class {
      constructor() {this.inputs = [];}
      recordFrame(t,c) {this.inputs[t] = +c.up + 2 * c.right + 4 * c.down + 8 * c.left;}
      serialize() {return new Uint8Array(this.inputs);}
    }},
    recordingControls:tape=>({getControls:i=>CONTROLS[tape[i]]}),
    createCar:()=>({index:++cars, frames:0, hasFinished:false, state:null}),
    deleteCar:()=>{},
    snapshot:c=>({...c}),
    restore:(saved,c)=>Object.assign(c,saved),
    verify:(_track,tape,n)=>n === b+50 && tape.length === n,
    step(c,controls) {
      ++c.frames;
      const reference = c.index <= 3;
      c.hasFinished = c.frames === (reference || blocked ? T : b+50);
      c.state = new ArrayBuffer(227);
      const view = new DataView(c.state);
      view.setFloat32(14,c.frames+(controls.left ? 0.1 : 0),true);
      view.setFloat32(38,1,true);
      if (blocked && reference && c.frames >= 50) view.setUint16(12,1,true);
      return c.state;
    },
  };
  return {task,env:{sim,track:{},keys:source,frames:T}};
}

test("Now receives no playback or downstream decision", () => {
  const {task} = fixture("standard");
  validateInput(task);
  for (const change of [{mode:"own"}, {h:3000}, {guide:"once"}, {policy:"own"}, {cap:1}, {receiver:"source"}]) {
    assert.throws(()=>validateInput({...task,...change}));
  }
});

test("a zero-window search still preserves the receiver and consumes draws up to b", () => {
  for (const receiver of ["standard","once"]) {
    const {task, env} = fixture(receiver);
    const row = immediate(task, env);
    assert.equal(row.reference_ticks, 3*env.frames);
    assert.equal(row.prefix_sha256, sha(task.pair[receiver].recording.subarray(0,task.b)));
    assert.equal(row.prefix_through_handoff_matches_guide, receiver === "standard");
    assert.equal(row.lock_sha256, sha(new Uint8Array()));
    assert.equal(row.handoff.frame, 1000);
    assert.equal(row.handoff.input_sha256, row.prefix_sha256);
    assert.equal(row.draws, 1080);
    assert.deepEqual(row.path, [{a:1000, index:0, draws:2240, steps:130*50}]);
    assert.equal(row.ticks, 3*env.frames+1000+130*50);
    assert(row.verified && row.finish_ms === 1050 && row.terminal === "finish");
    assert.equal(row.recording[999], receiver === "once" ? 8 : 0);
  }
});

test("an all-rejected first pool is kept as an unfinished attempt", () => {
  const {task, env} = fixture("once", true);
  const row = immediate(task, env);
  assert.deepEqual(row.checkpoint_limits,[2050]);
  assert.equal(row.end_frame,task.b);
  assert.equal(row.terminal,"no_candidate");
  assert.deepEqual(row.path,[{a:1000, index:-1, draws:2240, steps:129*1051}]);
  assert.equal(row.finish_ms,null);
  assert.equal(row.input_sha256,null);
  assert(!("recording" in row) && !("cutoff" in row));
});
