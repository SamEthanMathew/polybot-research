import assert from "node:assert/strict";
import {test} from "node:test";
import {borrowedTicks, splice} from "../tools/acg_placement.mjs";

test("switches at the two recorded ticks, keeps all original absolute indices, and exposes no future",()=>{
  const ref=new Uint8Array(15000).fill(12), own=Uint8Array.from(ref,(_,i)=>i%5);
  const borrowed=Uint8Array.from(ref,(_,i)=>5+i%7);
  for (const b of [1000,2000]) for (const order of ["OO","OB","BO","BB"]) {
    const {input,changed}=splice(ref,own,borrowed,b,order);
    assert.deepEqual(changed,[4000,4000]);
    for(let i=0;i<input.length;i++){
      const wanted=i<b ? own : i>=b+8000 ? ref : order[+(i>=b+4000)]==="O" ? own : borrowed;
      assert.equal(input[i],wanted[i]);
    }
  }
  assert(ref.every(x=>x===12));
  assert.throws(()=>splice(ref,own,borrowed.subarray(0,8800),1000,"OB"));
  assert.throws(()=>splice(Buffer.from(ref),own,borrowed,1000,"OB"));
  assert.throws(()=>splice(ref,own,borrowed,1000,"OX"));
});
test("borrowed time charged only until actual exit, including the exact switch",()=>{
  for(const time of [0,1,3999,4000,4001,7999,8000]){
    assert.equal(borrowedTicks("OB",time)+borrowedTicks("BO",time),time);
    assert.equal(borrowedTicks("OO",time),0);
    assert.equal(borrowedTicks("BB",time),time);
  }
  assert.equal(borrowedTicks("BO",5000),4000);
  assert.equal(borrowedTicks("OB",5000),1000);
  assert.equal(borrowedTicks("OB",4000),0);
  assert.throws(()=>borrowedTicks("OB",8001));
});
test("when only one block differs, the other assignment is a relabelling",()=>{
  const ref=new Uint8Array(13000), a=ref.slice(), d=ref.slice();
  d[4999]=1;
  const first=splice(ref,a,d,1000,"BO"), late=splice(ref,a,d,1000,"OB");
  assert.deepEqual(first.changed,[1,0]);
  assert.deepEqual(first.input,splice(ref,a,d,1000,"BB").input);
  assert.deepEqual(late.input,splice(ref,a,d,1000,"OO").input);
  assert.equal(first.input[4999],1);
});
