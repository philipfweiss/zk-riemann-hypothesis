/* Offline verifier using the browser's native SHA-256. */
(() => {
  'use strict';
  const encoder = new TextEncoder();
  const tags = Object.fromEntries([..."SXFELN"].map(c => [c, encoder.encode('rh-split/gmw/v1\0' + c)]));
  const magic = encoder.encode('RH3GMW1\n');
  function join(parts) {
    const result = new Uint8Array(parts.reduce((n, v) => n + v.length, 0));
    let offset = 0;
    for (const data of parts) { result.set(data, offset); offset += data.length; }
    return result;
  }
  async function hash(...blobs) {return new Uint8Array(await crypto.subtle.digest('SHA-256', join(blobs)));}
  function word(n) {const b = new Uint8Array(4); new DataView(b.buffer).setUint32(0,n); return b;}
  const asInt = b => new DataView(b.buffer,b.byteOffset,4).getUint32(0);
  const equals = (a,b) => a.length === b.length && a.every((v,i)=>v===b[i]);
  function fromHex(s) {
    if (typeof s!=='string' || !/^(?:[0-9a-f]{2})+$/.test(s)) throw Error('Invalid public digest encoding');
    return Uint8Array.from(s.match(/../g), x=>parseInt(x,16));
  }
  function parameters(graph) {
    const {n, edges} = graph, m = edges.length;
    if (!Number.isSafeInteger(n) || n<2 || n>=2**32 || !m) throw Error('Invalid public graph dimensions');
    for (let i = 0; i < m; i++) {
      const [u,v] = edges[i], prev = edges[i-1];
      if (edges[i].length !== 2 || !Number.isSafeInteger(u) || !Number.isSafeInteger(v) || u<0 || u>=v || v>=n ||
          (prev && (u < prev[0] || (u===prev[0] && v<=prev[1])))) throw Error('Invalid or unsorted public edge');
    }
    const rounds=Math.ceil(7*128*m/10), depth=32-Math.clz32(n-1);
    if (rounds>=2**32) throw Error('Unsupported round count');
    const opening = 33 + 32*depth;
    return {rounds, opening, expected:76+rounds*(32+2*opening)};
  }
  async function endpoint(open, vertex, session, round) {
    let cur = await hash(tags.L,session,round,word(vertex),open.subarray(0,33));
    for(let p=33;p<open.length;p+=32) {
      const sibling=open.subarray(p,p+32);
      cur=vertex%2? await hash(tags.N,sibling,cur):await hash(tags.N,cur,sibling);
      vertex=Math.floor(vertex/2);
    }
    return cur;
  }
  async function verify(claim, publicPin, proof, progress=()=>{}) {
    if (!globalThis.crypto?.subtle) throw Error('This browser requires a secure local context for SHA-256');
    const {graph} = claim, m=graph.edges.length, binding=fromHex(claim.binding_hex);
    const {rounds, opening, expected}=parameters(graph);
    if (proof.length!==expected || !equals(proof.subarray(0,8),magic) || asInt(proof.subarray(40))!==rounds) throw Error('Invalid proof length or protocol');
    const wireBytes=join(graph.edges.flatMap(([u,v])=>[word(u),word(v)]));
    const digest=await hash(tags.S,word(0),word(binding.length),binding,word(graph.n),word(m),wireBytes,word(rounds));
    if (!equals(digest,fromHex(publicPin)) || !equals(digest,proof.subarray(8,40))) throw Error('Public graph or statement differs from the pinned claim');
    const session=await hash(tags.X,digest,proof.subarray(44,76));
    const rootsEnd=76+32*rounds, roots=proof.subarray(76,rootsEnd);
    const batch=await hash(tags.F,session,roots);
    const threshold=2**32-2**32%m, results=Array(rounds);
    async function verifyRound(i) {
      const round=word(i);
      let sampled=threshold;
      for(let trial=0;sampled>=threshold;trial++) {
        if (trial>=2**32) throw Error('Challenge sampling exhausted');
        sampled=asInt(await hash(tags.E,batch,round,word(trial)));
      }
      const edgeIndex=sampled%m, [u,v]=graph.edges[edgeIndex];
      const root=roots.subarray(32*i,32*i+32);
      const pos=rootsEnd+2*i*opening;
      const a=proof.subarray(pos,pos+opening), b=proof.subarray(pos+opening,pos+2*opening);
      if (a[0]>2 || b[0]>2 || a[0]===b[0]) throw Error(`Invalid colors at round ${i+1}`);
      const [left,right]=await Promise.all([endpoint(a,u,session,round),endpoint(b,v,session,round)]);
      if (!equals(left,root) || !equals(right,root)) throw Error(`Commitment opening failed at round ${i+1}`);
      results[i]={edgeIndex,u,v,left:a[0],right:b[0]};
    }
    // Bound pending SHA jobs and yield to the UI between batches.
    for (let start=0;start<rounds;start+=40) {
      const end=Math.min(rounds,start+40);
      await Promise.all(Array.from({length:end-start},(_,k)=>verifyRound(start+k)));
      progress(end,rounds);
    }
    return results;
  }
  globalThis.RHCheckGMW=Object.freeze({verify});
})();
