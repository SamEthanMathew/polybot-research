// Pure synthetic fixtures. No game loader, archives or local TAS files are used.
import assert from "node:assert/strict";
import {spawnSync} from "node:child_process";
import test from "node:test";
import {fileURLToPath} from "node:url";
import {exposure, fastestLap, mix, run, validateInput} from "../tools/acg_fast_reference.mjs";
import * as original from "../tools/acg_blocks.mjs";
import {sha} from "../tools/polysim/acg_penalty.mjs";
import {rng} from "../tools/polysim/edits.mjs";
import {pulseWindow} from "../tools/polysim/pulse.mjs";
import {CONTROLS} from "../tools/polysim/transcript.mjs";

const track = "summer-5", replicate = 3, cap = 27_000_000;
const names = ["standard", "once"], orders = ["OO", "OB", "BO", "BB"];
const request = (arm="standard") => ({event:"generate", track, arm, replicate, cap, stream:882_000_000});
const code = c => +c.up + 2*c.right + 4*c.down + 8*c.left;

// referenceCars determines which synthetic cars follow the supplied traces.
// All subsequent cars are copies of the candidate or uninterrupted replays.
function fixture({b=1000, T=b+8050, referenceCars=3, kind="normal", refCP=null, trialCP=null}={}) {
  const stop = b+8000;
  const source = new Uint8Array(60000);
  const tapes = {source, standard:source.slice(), once:source.slice()};
  tapes.once[b-1] = 8;
  for (const i of [0,3999,4000,4002,4049,7999]) tapes.once[b+i] = 9;
  tapes.standard[stop] = 4;
  tapes.once[stop] = 8;
  const pair = {};
  for (const arm of names) {
    const recording = tapes[arm].slice(0,T);
    pair[arm] = {...request(arm), base_ms:T, first_split:b-1000, prefix_sha256:"a".repeat(64),
      finish_ms:T, verified:true, source_sha256:sha(source.subarray(0,T)), input_sha256:sha(recording), recording};
    delete pair[arm].event;
  }
  const task = {event:"play", track, replicate, b, stream:883_000_000, cap, receiver:"standard", order:"OB", pair};
  const stats = {cars:0, deleted:0, snapshots:0, steps:0, calls:0};
  const sim = {
    api:{Recording:class {
      constructor() {this.inputs=[];}
      recordFrame(f,c) {this.inputs[f]=code(c);}
      serialize() {return Uint8Array.from(this.inputs);}
    }},
    recordingControls:tape => ({getControls:f => CONTROLS[tape[f]]}),
    createCar() {return {index:++stats.cars, frames:0, hasFinished:false, state:null, moved:false, edited:false};},
    deleteCar() {stats.deleted++;},
    snapshot(c) {stats.snapshots++; return {...c};},
    restore(old,c) {Object.assign(c,old);},
    verify(_track,tape,f) {
      stats.calls++;
      return kind !== "reject" && tape.length === f && f === (kind === "locked" ? b+4040 : T);
    },
    step(c,controls) {
      stats.steps++;
      const isRef = c.index <= referenceCars;
      const bits = code(controls);
      if (bits) c.moved = true;
      if (c.frames >= stop && bits) c.edited = true;
      if (c.frames === b-1) c.prefix = bits;
      if (c.frames === b) c.borrowed = (c.prefix === 8) !== (bits === 9);
      c.frames++;
      const onTime = kind !== "split" && kind !== "limit" && kind !== "empty" && kind !== "early";
      const canFinish = onTime && (kind !== "exchange" || !c.borrowed) && (kind !== "edited" || c.edited);
      c.hasFinished = isRef ? c.frames === T : canFinish && c.frames === (kind === "locked" ? b+4040 : T);
      const state = new ArrayBuffer(227), view = new DataView(state);
      const cp = isRef ? refCP : trialCP;
      const pos = c.hasFinished ? 17 : 14;
      if (c.hasFinished) view.setUint8(11,2);
      if (cp !== null && c.frames >= cp) view.setUint16(pos-2,1,true);
      if (kind === "split") {
        // The unedited car is near but slow. An edit trades 0.5 m for 1 m/s.
        view.setFloat32(pos,c.moved ? .5 : 0,true);
        view.setFloat32(7,isRef || c.moved ? 3.6 : 0,true);
      } else {
        view.setFloat32(pos,c.frames + (controls.left ? .1 : 0),true);
      }
      view.setFloat32(pos+24,1,true);
      c.state = state;
      return state;
    },
  };
  const env = {name:track, sim, track:{}, keys:source, frames:T, crossings:refCP === null ? [] : [refCP]};
  const arms = Object.fromEntries(names.map(name=>[name,{row:pair[name],verification:{
    fresh_process_verified:true, reference_crossings:env.crossings, strict_violations:[]}}]));
  const qualification = {event:"qualify", track, replicate, arms};
  return {task, env, tapes, qualification, stats};
}

test("entry zero is required to be fastest and all frame counts must match provenance", () => {
  const entries = [{frames:49577},{frames:49763}];
  const tas = {source_commit:"commit",entries};
  const meta = {tas_commit:"commit",tracks:{[track]:{tas:entries}}};
  assert.equal(fastestLap(tas,meta,track),entries[0]);
  assert.throws(()=>fastestLap({...tas,source_commit:"other"},meta,track));
  assert.throws(()=>fastestLap({...tas,entries:[entries[0],{frames:49764}]},meta,track));
  const reverse = entries.toReversed();
  assert.throws(()=>fastestLap({...tas,entries:reverse},{...meta,tracks:{[track]:{tas:reverse}}},track));
  const T = entries[0].frames, L = T+300;
  assert(T+Math.ceil(L/1000)*517000+T+3*L <= cap);
});

test("only the 14 tracks, eight replicates and separated stream ranges are admissible", () => {
  const allowed = ["desert-1","desert-2","desert-4","desert-5","summer-1","summer-2","summer-3",
    "summer-5","summer-6","summer-7","winter-2","winter-3","winter-4","winter-5"];
  for (const t of allowed) for (let i=0;i<8;i++) {
    assert.equal(validateInput({...request(),track:t,replicate:i,stream:882_999_999}),t);
  }
  for (const edit of [{track:"desert-3"},{track:"summer-4"},{track:"winter-1"},{track:"../test"},
    {replicate:-1},{replicate:8},{replicate:.3},{arm:"source"},{cap:20_000_000},{stream:881_999_999},
    {stream:883_000_000},{guide:"once"},{event:"other"}]) {
    assert.throws(()=>validateInput({...request(),...edit}));
  }
  const {task} = fixture();
  assert.equal(validateInput({...task,stream:883_999_999}),track);
  for (const edit of [{b:1500},{order:"AB"},{event:"probe",order:"BO"},{stream:882_999_999},
    {stream:884_000_000},{cap:20_000_000},{receiver:"source"},{guide:"source"},{finish_ms:42}]) {
    assert.throws(()=>validateInput({...task,...edit}));
  }
});

test("invalid stdin exits before setup without echoing its private content", () => {
  const file = fileURLToPath(new URL("../tools/acg_fast_reference.mjs",import.meta.url));
  const p = spawnSync(process.execPath,[file],{encoding:"utf8",input:'{"recording":"private-synthetic-marker"'});
  assert.equal(p.status,1);
  assert.equal(p.stdout,"");
  assert.match(p.stderr,/Fast reference worker failed/);
  assert(!p.stderr.includes("private-synthetic-marker"));
});

test("Standard and Once share the generation pool through their first different segment", () => {
  const rows = names.map(arm=>{
    const {env,stats} = fixture({referenceCars:1,kind:"split",T:40});
    const row = run(request(arm),env);
    assert.equal(row.first_split,0);
    assert.equal(row.terminal,"limit");
    assert.equal(row.decisions.length,1);
    assert.equal(row.ticks,40+130*340);
    assert.equal(row.ticks,stats.steps);
    assert.equal(row.draws,row.decisions[0].draws);
    assert.equal(row.verified,null);
    assert(!("recording" in row));
    assert.equal(stats.cars,stats.deleted);
    return row;
  });
  assert.equal(rows[0].prefix_sha256,rows[1].prefix_sha256);
  assert.equal(rows[0].decisions[0].selected,0);
  assert(rows[1].decisions[0].selected > 0);
  assert.deepEqual(rows[0].decisions[0].choices,rows[1].decisions[0].choices);
});

test("generated successes undergo replay and game verification, and no split excludes the pair", () => {
  const arms = {};
  for (const arm of names) {
    const {env,stats} = fixture({referenceCars:1,T:40});
    const row = run(request(arm),env);
    assert.equal(row.first_split,null);
    assert.equal(row.terminal,"finish");
    assert.equal(row.finish_ms,40);
    assert.equal(row.input_sha256,row.source_sha256);
    assert.equal(stats.steps,row.ticks+40);
    assert.equal(stats.calls,1);
    const fresh = fixture({referenceCars:1,T:40});
    const verification = run({event:"verify",row},fresh.env);
    assert.equal(verification.verification_replay_ticks,120);
    assert.equal(fresh.stats.steps,120);
    assert.equal(fresh.stats.calls,1);
    arms[arm]={row,verification};
  }
  const {env} = fixture({T:40});
  const q = run({event:"qualify",track,replicate,arms},env);
  assert.deepEqual(q.exclusion_reasons,["no_disagreement"]);
  assert.equal(q.b,null);
  assert.equal(q.ticks,0);
  assert.deepEqual(q.full,[]);
});

test("strict audit includes the first late tick, with no reliance on the online cutoff", () => {
  for (const trialCP of [2001,2002]) {
    const {task,env,stats} = fixture({referenceCars:1,T:2300,refCP:1,trialCP});
    const v = run({event:"verify",row:task.pair.standard},env);
    assert.equal(v.fresh_process_verified,true);
    assert.equal(v.verifier_calls,1);
    assert.equal(v.verification_replay_ticks,stats.steps);
    assert.deepEqual(v.reference_crossings,[1]);
    assert.deepEqual(v.candidate_crossings,[trialCP]);
    assert.deepEqual(v.strict_violations,trialCP===2001 ? [] : [{checkpoint:0,frame:2002,limit:2001}]);
  }
  for (const kind of ["reject","bad digest","wrong checkpoints"]) {
    const {task,env} = fixture({referenceCars:1,T:40,kind});
    if (kind === "bad digest") task.pair.standard.input_sha256 = "a".repeat(64);
    if (kind === "wrong checkpoints") env.crossings = [1];
    assert.throws(()=>run({event:"verify",row:task.pair.standard},env));
  }
});

test("qualifying pairs replay both reciprocal and own tapes through the T+2s allowance", () => {
  const {env,qualification,stats} = fixture({referenceCars:0,kind:"exchange"});
  const q = run(qualification,env);
  assert(q.eligible);
  assert.deepEqual(q.exclusion_reasons,[]);
  assert.equal(q.b,1000);
  assert.equal(q.geometry.prefix_differing_ticks,1);
  assert.equal(q.geometry.windows[3000].differing_ticks,1);
  assert.equal(q.geometry.windows[8000].differing_ticks,6);
  assert.deepEqual(q.full.map(r=>r.finish_ms),[9050,null,null,9050]);
  assert.deepEqual(q.full.map(r=>r.first_difference_ms),[null,0,0,null]);
  assert.equal(q.ticks,2*1000+2*9050+2*11050);
  assert.equal(stats.steps,q.ticks+2*9050);
  assert.equal(stats.calls,2);
  assert.equal(stats.cars,stats.deleted);
});

test("disqualification records every reason and rejects an inconsistent arm", () => {
  const {env,qualification} = fixture({T:9000});
  const {standard,once} = qualification.arms;
  standard.verification.strict_violations = [{checkpoint:0,frame:2500,limit:2400}];
  once.row.finish_ms=null;
  once.verification=null;
  const q = run(qualification,env);
  assert.deepEqual(q.exclusion_reasons,["standard_late_crossing","standard_insufficient_tape","once_no_finish"]);
  assert(!q.eligible && q.geometry===null && q.full.length===0 && q.ticks===0);
  once.row.first_split=1000;
  assert.throws(()=>run(qualification,env));
});

test("the four orders preserve absolute block identity and apply only source after handoff", () => {
  for (const b of [1000,2000,4000,9000]) {
    const {tapes} = fixture({b});
    for (const receiver of names) for (const order of orders) {
      const partner = names.find(n=>n!==receiver);
      const opposite = [...order].map(c=>c==="B" ? "O" : "B").join("");
      const {assigned,info} = mix(tapes,receiver,order,b);
      const other = mix(tapes,partner,opposite,b);
      assert.equal(info.lock_sha256,other.info.lock_sha256);
      assert.deepEqual(info.block_sha256,other.info.block_sha256);
      assert.notEqual(info.prefix_sha256,other.info.prefix_sha256);
      assert.equal(info.donor,order==="OO" ? receiver : partner);
      assert.deepEqual(info.block_donors,[...order].map(c=>c==="O" ? receiver : partner));
      assert.deepEqual(info.between_tape_changes,[2,4]);
      assert.deepEqual(assigned.subarray(0,b),tapes[receiver].subarray(0,b));
      for (let i=0;i<2;i++) {
        const start = b+4000*i, donor = order[i]==="O" ? receiver : partner;
        assert.deepEqual(assigned.subarray(start,start+4000),tapes[donor].subarray(start,start+4000));
      }
      assert.deepEqual(assigned.subarray(b+8000),tapes.source.subarray(b+8000));
      assert.equal(info.planned_borrowed_ticks,[0,4000,4000,8000][orders.indexOf(order)]);
      assert.equal(info.planned_changed_ticks,[0,4,2,6][orders.indexOf(order)]);
      for (const n of [0,1,3999,4000,4001,4002,4003,8000]) {
        const e = exposure(tapes,assigned,receiver,order,b,b+n);
        const played = [Math.min(n,4000), Math.max(0,n-4000)];
        assert.deepEqual(e.played_block_ticks,played);
        assert.equal(e.actual_borrowed_ticks,(order[0]==="B" ? played[0] : 0)+(order[1]==="B" ? played[1] : 0));
        assert.equal(e.actual_changed_ticks,assigned.subarray(b,b+n).filter((k,i)=>k!==tapes[receiver][b+i]).length);
        if (order==="OO" || order==="BB") assert.equal(e.pure_history_sha256[info.donor],sha(assigned.subarray(0,b+n)));
        else assert.deepEqual(e,original.exposure(tapes,assigned,receiver,order,b,b+n));
      }
      if (order==="OB" || order==="BO") assert.deepEqual({assigned,info},original.mix(tapes,receiver,order,b));
    }
  }
});

function expectedDraws(stream, stop) {
  const next = rng(stream), scratch = new Uint8Array(1000);
  let count = 0, atRelease;
  for (let t=0; t<=stop; t+=1000) {
    if (t===stop) atRelease=count;
    for (let n=0; n<128; n++) pulseWindow(()=>{count++;return next();},scratch,0,t===stop ? 350 : 1000);
  }
  return [atRelease,count];
}

test("every order uses three traces, absolute-time draws, source guidance and one verified winning path", () => {
  const b=2000, stop=b+8000;
  const draws = expectedDraws(883_000_000,stop);
  for (const receiver of names) for (const order of orders) {
    const {task,env,stats,tapes} = fixture({b});
    const r = run({...task,receiver,order},env);
    assert.equal(r.order,order);
    assert.equal(r.mode,order==="OO" ? "own" : order==="BB" ? "exchange" : "mixed");
    assert.equal(r.guide,"source");
    assert.equal(r.reference_ticks,3*env.frames);
    assert.equal(r.actual_borrowed_ticks,r.planned_borrowed_ticks);
    assert.equal(r.actual_changed_ticks,r.planned_changed_ticks);
    assert.equal(r.handoff.frame,stop);
    assert.equal(r.finish_ms,env.frames);
    assert.equal(r.terminal,"finish");
    assert.equal(r.path.length,1);
    assert.equal(r.path[0].a,stop);
    assert.equal(r.path[0].steps,130*50);
    assert.equal(r.path[0].index,0);
    assert.deepEqual([r.draws,r.path[0].draws],draws);
    assert.equal(r.ticks,r.reference_ticks+stop+130*50);
    assert.equal(stats.steps,r.ticks+r.finish_ms);
    assert.equal(stats.calls,1);
    assert.equal(stats.cars,stats.deleted);
    assert(r.verified && r.recording);
    assert.equal(r.recording[stop],tapes.source[stop]);
  }
});

test("probe is identical through the OB handoff and stops before any candidate or verification", () => {
  for (const setting of [{}, {kind:"early",refCP:3030}, {kind:"locked"}, {kind:"empty",refCP:7020}]) {
    const probe = fixture(setting), trial = fixture(setting);
    const p = run({...probe.task,event:"probe"},probe.env), r = run(trial.task,trial.env);
    const fields = ["track","replicate","b","stream","base_ms","receiver","order","handoff","choice",
      "ticks","reference_ticks","cap"];
    assert.deepEqual(Object.keys(p).sort(),fields.toSorted());
    for (const k of fields) if (k!=="ticks") assert.deepEqual(p[k],r[k]);
    assert.equal(p.ticks,p.reference_ticks+p.handoff.frame);
    assert.equal(probe.stats.steps,p.ticks);
    assert.equal(probe.stats.snapshots,0);
    assert.equal(probe.stats.calls,0);
    assert.equal(probe.stats.cars,4);
    assert.equal(probe.stats.cars,probe.stats.deleted);
  }
});

test("playback stops, first empty pools, locked finishes and final limits retain the recorded charges", () => {
  for (const [kind,refCP,terminal,end,steps] of [
    ["early",3030,"deadline",5031,0],
    ["locked",null,"finish",5040,0],
    ["empty",7020,"no_candidate",9000,129*21],
    ["limit",null,"limit",9350,130*350],
  ]) {
    for (const order of orders) {
      const {task,env,stats} = fixture({kind,refCP});
      const r = run({...task,order},env);
      assert.equal(r.terminal,terminal);
      assert.equal(r.end_frame,end);
      assert.equal(r.ticks,r.reference_ticks+r.handoff.frame+steps);
      assert.equal(r.path.length,steps ? 1 : 0);
      assert.equal(r.choice===null,!steps);
      assert.equal("recording" in r,kind==="locked");
      assert.equal(stats.steps,r.ticks+(r.finish_ms??0));
      assert.equal(stats.cars,stats.deleted);
      if (kind==="empty") assert.equal(r.path[0].index,-1);
      if (kind==="early") {
        assert.equal(r.handoff.frame,r.checkpoint_limits[0]+1);
        assert.equal(r.actual_borrowed_ticks,[0,31,4000,4031][orders.indexOf(order)]);
      }
    }
  }
});

test("old and new mixed workers agree when every candidate ties, allowing for separate streams", () => {
  // The sealed worker has a different stream interval. This synthetic car finishes
  // at T regardless of controls. Both workers must therefore choose slot zero.
  function stable({stream, cap, draws, cpu_us, wall_ms, path, ...rest}) {
    return {...rest,path:path.map(({draws,...d})=>d)};
  }
  for (const order of ["OB","BO"]) for (const receiver of names) {
    const trial=fixture(), held=fixture();
    const {event,...task} = held.task;
    const previous = original.run({...task,order,receiver,stream:870_000_000,cap:20_000_000},held.env);
    const current = run({...trial.task,order,receiver},trial.env);
    assert.deepEqual(stable(current),stable(previous));
  }
});

test("an edited winner changes only inputs after the handoff and replays from zero", () => {
  const {task,env,stats} = fixture({kind:"edited"});
  const r = run(task,env);
  assert.equal(r.terminal,"finish");
  assert(r.path[0].index>0 && r.path[0].index<=128);
  assert.equal(sha(r.recording.subarray(0,r.handoff.frame)),r.handoff.input_sha256);
  assert(r.recording.subarray(r.handoff.frame).some(x=>x!==0));
  assert.equal(stats.steps,r.ticks+r.finish_ms);
  const fresh = fixture({kind:"edited",referenceCars:1});
  const result = run({event:"verify",row:r},fresh.env);
  assert.equal(result.fresh_process_verified,true);
  assert.equal(result.verification_replay_ticks,fresh.stats.steps);
});

test("identical blocks retain their assignments but give identical decisions", () => {
  const rows = orders.map(order=>{
    const {task,env} = fixture();
    const once = task.pair.once;
    once.recording.fill(0,task.b,task.b+8000);
    once.input_sha256 = sha(once.recording);
    return run({...task,order},env);
  });
  assert.deepEqual(rows.map(r=>r.planned_borrowed_ticks),[0,4000,4000,8000]);
  for (const r of rows) {
    assert.equal(r.actual_changed_ticks,0);
    assert.equal(r.lock_sha256,rows[0].lock_sha256);
    assert.deepEqual(r.handoff,rows[0].handoff);
    assert.deepEqual(r.path,rows[0].path);
    assert.equal(r.input_sha256,rows[0].input_sha256);
    assert.equal(r.ticks,rows[0].ticks);
  }
});

test("mismatched guide inputs, through-split digests and frame metadata stop before playback", () => {
  for (const update of [{source_sha256:"stale"},{prefix_sha256:"stale"},{first_split:null},
    {stream:882_000_001},{base_ms:9051},{finish_ms:9000},{input_sha256:"stale"},{verified:false}]) {
    const {task,env,stats} = fixture();
    Object.assign(task.pair.once,update);
    assert.throws(()=>run(task,env));
    assert.equal(stats.steps,0);
  }
});
