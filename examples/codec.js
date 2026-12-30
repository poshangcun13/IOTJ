/* Scalar prefix experiment, h = 6, a = 2, m = 10.
 * Stream fields are least-significant bit first. Byte bit j belongs to channel j.
 * The decoder receives base fields and surviving prefixes only.
 */
const OneByte = (() => {
  'use strict';
  const centered = (v,b) => ((v + (1<<(b-1))) & ((1<<b)-1)) - (1<<(b-1));
  const sum = v => v.reduce((a,b)=>a+b,0);
  function word(x, phase) {
    const U = (x>>4)&3, V = (x>>2)&3, L = x&3;
    if (phase === 0) return L | (V<<2);
    if (phase === 1) return U | (V<<2);
    return (U^L) | ((U&1)<<2) | (V<<3);
  }
  function encode(frames, short, protect) {
    const bases = frames.map(f => f.map((samples,i) => ({
      residue: samples[0]&1023,
      q: i ? Math.floor((centered(samples[0]-f[i-1][7],16)+512)/1024) : 0,
      inc: samples.slice(1).map((s,k)=>centered(s-samples[k],16))
    })));
    const sent = [0,1,2].map(i => {
      // With protection off, truncate the very same prepared stream one byte earlier at C.
      const n = (short===i ? 2 : 4) + Number(i===2 && protect);
      return Array.from({length:n},(_,k)=>frames.reduce((byte,f,j)=>{
        const x = (f[i][0]&65535)>>>10;
        return byte | (((word(x,i)>>k)&1)<<j);
      },0));
    });
    return {bases,sent};
  }
  function decode(bases, received) {
    return bases.map((b,j) => {
      const offsets = [0];
      for(let i=1;i<3;i++) {
        const last = b[i-1].residue + sum(b[i-1].inc);
        const jump = centered(b[i].residue-last,10) + 1024*b[i].q;
        offsets.push((offsets[i-1]+Math.floor((last+jump)/1024))&63);
      }
      let candidates = Array.from({length:64},(_,i)=>i);
      const counts = [64];
      received.forEach((planes,i) => {
        if (!planes) return;
        planes.forEach((byte,k) => {
          const value = (byte>>j)&1;
          candidates = candidates.filter(x=>((word((x+offsets[i])&63,i)>>k)&1)===value);
          counts.push(candidates.length);
        });
      });
      function reconstruct(origin) {
        return b.map(({residue,inc},i) => {
          const s = [centered(1024*(origin+offsets[i])+residue,16)];
          inc.forEach(d=>s.push(centered(s[s.length-1]+d,16)));
          return s;
        });
      }
      return {offsets, counts, candidates, samples: candidates.length===1 ? reconstruct(candidates[0]) : null};
    });
  }
  function run(frames, short=2, lost=0, protect=true) {
    const {bases,sent} = encode(frames,short,protect);
    const received = sent.map((b,i)=>lost===i ? null : b);
    const channels = decode(bases,received);
    // Original values are used only for verification after decoding.
    channels.forEach((ch,j)=>{
      if (!ch.candidates.length || (ch.samples && JSON.stringify(ch.samples)!==JSON.stringify(frames[j])))
        throw Error('Sample verification failed');
    });
    const unique = channels.filter(ch=>ch.samples!==null).length;
    return {bases,sent,received,channels,unique,exact:unique===8};
  }
  return {encode,decode,run};
})();
if(typeof module!=='undefined') module.exports = OneByte;
