// Engineering guard only: catches track-content and selected interface changes.
// It does not authenticate WebAssembly state, hidden closure state or runtime files.
import {createHash} from 'node:crypto';
import {types} from 'node:util';
import {serialize} from 'node:v8';

function validate(value,active=new WeakSet()) {
  if(value===null || typeof value==='string' || typeof value==='boolean') return;
  if(typeof value==='number' && Number.isFinite(value)) return;
  if(typeof value!=='object' || types.isProxy(value)) throw Error('unsupported track value');
  if(active.has(value)) throw Error('cyclic track message');
  if(typeof SharedArrayBuffer!=='undefined' &&
      (value instanceof SharedArrayBuffer || (ArrayBuffer.isView(value) && value.buffer instanceof SharedArrayBuffer)))
    throw Error('shared track memory is unsupported');
  if(value instanceof ArrayBuffer || ArrayBuffer.isView(value)) {
    for(const key of Reflect.ownKeys(value)) {
      if(typeof key!=='string' || !/^(0|[1-9][0-9]*)$/.test(key)) throw Error('unsupported track buffer property');
    }
    return;
  }
  const array=Array.isArray(value), proto=Object.getPrototypeOf(value);
  if(!array && proto!==Object.prototype && proto!==null) throw Error('unsupported track object prototype');
  active.add(value);
  try {
    for(const key of Reflect.ownKeys(value)) {
      if(typeof key!=='string') throw Error('symbol track property is unsupported');
      if(array && key==='length') continue;
      if(array && !/^(0|[1-9][0-9]*)$/.test(key)) throw Error('extra array property is unsupported');
      const descriptor=Object.getOwnPropertyDescriptor(value,key);
      if(!descriptor || !descriptor.enumerable || !Object.hasOwn(descriptor,'value'))
        throw Error('track accessors or hidden properties are unsupported');
      validate(descriptor.value,active);
    }
  } finally {active.delete(value);}
}

export function trackDigest(track) {
  validate(track);
  return createHash('sha256').update(serialize(track)).digest('hex');
}

// These are identities, not byte hashes or proof that the engine is immutable.
function interfaceRefs(sim) {
  if(!sim || typeof sim!=='object' || !sim.api || typeof sim.api!=='object') throw Error('invalid simulator');
  const names=['createCar','deleteCar','step','verify'];
  const methods=names.map(name=>sim[name]);
  if(methods.some(value=>typeof value!=='function')) throw Error('invalid simulator methods');
  const api=sim.api;
  return [...methods,api,api.Recording,api.handle,api.update,api.createCar,api.hasFinished,api.mod,api.mod?.ccall];
}

export function bindContext(sim,track) {
  return {sim,track,track_digest:trackDigest(track),refs:interfaceRefs(sim)};
}

export function requireContext(binding,sim,track) {
  if(!binding || binding.sim!==sim || binding.track!==track) throw Error('engine or track identity changed');
  if(trackDigest(track)!==binding.track_digest) throw Error('track contents changed after verification');
  const refs=interfaceRefs(sim);
  if(refs.length!==binding.refs.length || refs.some((value,i)=>value!==binding.refs[i]))
    throw Error('simulator interface changed after verification');
}
