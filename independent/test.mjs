/** Exercise a genuine certificate and each class of rejection. Run from any directory. */
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {instance, readClaim, releaseClaim, releaseCertificate, releasePin, verifyTranscript} from './verify.mjs';

const {graph, binding} = readClaim(releaseClaim);
const proof = readFileSync(releaseCertificate);
const {digest, rounds, openLength} = instance(graph, binding);
assert.equal(digest.toString('hex'), readFileSync(releasePin, 'ascii').trim());
assert.equal(verifyTranscript(graph, binding, proof).rounds, rounds);
function badProof(change) {
  const altered = Buffer.from(proof);
  change(altered);
  assert.throws(() => verifyTranscript(graph, binding, altered));
}
assert.throws(() => verifyTranscript(graph, binding, Buffer.concat([proof,Buffer.of(0)])));
assert.throws(() => verifyTranscript(graph, binding, proof.subarray(0,-1)));
assert.throws(() => verifyTranscript(graph, Buffer.concat([binding, Buffer.of(0)]), proof));
assert.throws(() => verifyTranscript({n:graph.n+1,edges:graph.edges}, binding, proof));
assert.throws(() => instance({n:graph.n,edges:[...graph.edges, graph.edges.at(-1)]}, binding));
assert.throws(() => instance({n:graph.n,edges:[[0,0]]}, binding));
badProof(b => { b[0] ^= 1; });                       // protocol selector
badProof(b => { b[39] ^= 1; });                      // external statement binding
badProof(b => { b.writeUInt32BE(rounds - 1, 40); });  // downgrade
badProof(b => { b[44] ^= 1; });                      // session nonce
badProof(b => { b[76 + 32 * rounds - 1] ^= 1; });    // last root changes entire challenge batch
const start = 76 + 32 * rounds;
badProof(b => { b[start] = 3; });                    // non-color
badProof(b => { b[start] = b[start + openLength]; }); // monochromatic opened edge
badProof(b => { b[start + 1] ^= 1; });                // salt
badProof(b => { b[b.length - 1] ^= 1; });             // last Merkle sibling, final round
console.log('Independent verifier accepted the release and rejected changed policy, graph, transcript, labels and openings.');
