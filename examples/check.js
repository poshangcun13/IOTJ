'use strict';
const codec=require('./codec.js'), example=require('./example.json'), assert=require('node:assert/strict');
let summary = [0,0];
for (const on of [false,true]) for(let s=-1;s<3;s++) for(let e=-1;e<3;e++) {
  const t=codec.run(example.frames,s,e,on);
  assert(t.channels.every((c,j)=>c.candidates.includes((example.frames[j][0][0]&65535)>>>10)));
  if (on) assert(t.exact);
  if (t.exact) summary[Number(on)]++;
}
const full=codec.run(example.frames,-1,-1,true);
assert.deepEqual(full.sent.map(b=>b.map(x=>x.toString(16).toUpperCase().padStart(2,'0'))),example.prepared_hex);
const demo=codec.run(example.frames);
assert.deepEqual(demo.channels[0].counts,[64,32,16,8,4,3,2,1]);
assert.deepEqual(demo.channels[0].candidates,[14]);
assert.deepEqual(demo.sent[2],[0xB3,0xB2,0xA9]);
assert.deepEqual(codec.run(example.frames,2,0,false).channels[0].candidates,[11,14]);
console.log('Exact triples in the constructed example (16 settings each, including no loss/no short):', {off:summary[0], on:summary[1]});
