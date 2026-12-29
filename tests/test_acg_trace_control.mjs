import {test} from "node:test";
import assert from "node:assert/strict";
import {assign,regions} from "../tools/acg_trace_control.mjs";

test("the two blocks are relative to the receiver and the reference after them is untouched",()=>{
  const source=new Uint8Array(12000).fill(3), tapes={standard:source.slice().fill(1),once:source.slice().fill(2)};
  for(const receiver of ["standard","once"]) for(const order of ["OO","OB","BO","BB"]) {
    const v=receiver==="standard"?1:2;
    const a=assign(source,tapes,receiver,order,1000);
    assert(a.subarray(0,1000).every(x=>x===v));
    for(let i=0;i<2;i++) assert(a.subarray(1000+4000*i,5000+4000*i).every(x=>x===(order[i]==="O"?v:3-v)));
    assert(a.subarray(9000).every(x=>x===3));
  }
  assert(source.every(x=>x===3));
  assert.throws(()=>assign(source,tapes,"once","XY",1000));
});

test("the decoded byte span accounts for finish time, impulses and each contact",()=>{
  for(let done=0;done<2;done++) for(let mask=0;mask<16;mask++) for(let n=0;n<=4;n++){
    const state=new Uint8Array(227);
    state[11]=(mask<<3)|(done<<1);
    state[42+done*3]=n;
    const r=regions({state,id:0});
    assert.equal(r.end,112+3*done+4*n+24*mask.toString(2).split("1").length-24);
    assert(r.header_matches_id);
  }
});

test("header, tail and decoded fields have separate fingerprints",()=>{
  const state=new Uint8Array(227), car={id:0,state};
  const a=regions(car);
  state[226]=91;
  const b=regions(car);
  assert.notEqual(b.tail_sha256,a.tail_sha256);
  assert.equal(b.fields_sha256,a.fields_sha256);
  assert.equal(b.numeric_sha256,a.numeric_sha256);
  state[0]=26;
  const c=regions(car);
  assert.notEqual(c.header_sha256,b.header_sha256);
  assert(!c.header_matches_id);
  assert.equal(c.fields_sha256,b.fields_sha256);
  assert.equal(c.numeric_sha256,b.numeric_sha256);
  state[12]=7;
  const d=regions(car);
  assert.notEqual(d.fields_sha256,c.fields_sha256);
  assert.notEqual(d.numeric_sha256,c.numeric_sha256);
  assert.equal(d.tail_sha256,c.tail_sha256);
  state[42]=255;
  assert.throws(()=>regions(car));
});
