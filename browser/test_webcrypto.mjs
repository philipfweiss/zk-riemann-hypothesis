/** Exercise the browser verifier's Web Crypto API against the issued binary. */
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {webcrypto} from 'node:crypto';
if (!globalThis.crypto) Object.defineProperty(globalThis, 'crypto', {value:webcrypto});
await import('./verify.js');
const home = new URL('../', import.meta.url);
const claim=JSON.parse(readFileSync(new URL('example/claim.json',home),'utf8'));
const pin=readFileSync(new URL('independent/release-statement.sha256',home),'ascii').trim();
const proof=readFileSync(new URL('example/rh.gmw',home));
const opened=await globalThis.RHCheckGMW.verify(claim,pin,proof);
assert.equal(opened.length, Math.ceil(7*128*claim.graph.edges.length/10));
for (const r of opened) {
  assert.deepEqual([r.u,r.v],claim.graph.edges[r.edgeIndex]);
  assert.ok([0,1,2].includes(r.left) && [0,1,2].includes(r.right) && r.left!==r.right);
}
const altered=Buffer.from(proof);altered[76+32*opened.length+1]^=1;
await assert.rejects(globalThis.RHCheckGMW.verify(claim,pin,altered),/Commitment opening failed/);
console.log(`Browser Web Crypto accepted ${opened.length} valid edge openings and rejected a changed salt.`);
