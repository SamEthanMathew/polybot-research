// Enumerate the smoke driver's static local module graph using Node's parser.
// This is deliberately restricted to literal static imports and node: builtins.
import { readFileSync, realpathSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import vm from 'node:vm';
import { createHash } from 'node:crypto';

const root=realpathSync('.'), entries=[process.argv[2] || 'tools/acg_gate2_smoke.mjs'];
const visited=new Map(), queue=entries.map(p=>realpathSync(p));
while(queue.length) {
  const file=queue.pop(); if(visited.has(file)) continue;
  if(!file.startsWith(root+'/')) throw Error(`local import outside workspace: ${file}`);
  const src=readFileSync(file,'utf8');
  // The scan is intentionally conservative, but is not a complete JS lexer.
  if(/\bimport\s*\(|\brequire\s*\(/.test(src)) throw Error(`unsupported dynamic import/require: ${file}`);
  const mod=new vm.SourceTextModule(src,{identifier:file});
  const imports=mod.moduleRequests.map(r=>r.specifier);
  visited.set(file,{sha256:createHash('sha256').update(src).digest('hex'),imports});
  for(const specifier of imports) {
    if(specifier.startsWith('node:')) continue;
    if(!specifier.startsWith('./') && !specifier.startsWith('../')) throw Error(`unsupported import ${specifier}`);
    queue.push(realpathSync(resolve(dirname(file),specifier)));
  }
}
console.log(JSON.stringify(Object.fromEntries([...visited].sort(([a],[b])=>a.localeCompare(b)))));
