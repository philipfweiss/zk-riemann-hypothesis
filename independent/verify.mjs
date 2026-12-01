/** Independent verifier for the split-RH graph's Fiat–Shamir GMW certificate. */
import {createHash, timingSafeEqual} from 'node:crypto';
import {readFileSync, statSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';

function reject(reason) {
  throw new Error(reason);
}
function sha256(...parts) {
  const h = createHash('sha256');
  for (const p of parts) h.update(p);
  return h.digest();
}
function uint32(x) {
  const b = Buffer.allocUnsafe(4);
  b.writeUInt32BE(x);
  return b;
}
function uint64(x) {
  const b = Buffer.allocUnsafe(8);
  b.writeBigUInt64BE(BigInt(x));
  return b;
}
function same(a, b) {
  return a.length === b.length && timingSafeEqual(a, b);
}
function publicGraph(graph) {
  if (!graph || !Number.isSafeInteger(graph.n) || graph.n < 2 || graph.n >= 2 ** 32 ||
      !Array.isArray(graph.edges) || graph.edges.length === 0) reject('Invalid public graph dimensions');
  let lastU = -1, lastV = -1;
  for (const pair of graph.edges) {
    if (!Array.isArray(pair) || pair.length !== 2) reject('Invalid edge');
    const [u, v] = pair;
    if (!Number.isSafeInteger(u) || !Number.isSafeInteger(v) || u < 0 || u >= v || v >= graph.n ||
        u < lastU || (u === lastU && v <= lastV)) reject('Invalid or noncanonical public edge');
    lastU = u; lastV = v;
  }
  return graph;
}
function bindingBytes(s) {
  if (typeof s !== 'string' || !/^(?:[0-9a-f]{2})+$/.test(s)) reject('Invalid claim binding encoding');
  return Buffer.from(s, 'hex');
}

const tag = Buffer.from('rh-split/gmw/v1\0', 'ascii');
const marker = Buffer.from('RH3GMW1\n', 'ascii');
const prefix = (letter) => Buffer.concat([tag, Buffer.from(letter, 'ascii')]);
const domain = Object.fromEntries(['S','F','X','E','N','L'].map(c => [c, prefix(c)]));

export function instance(graph, binding) {
  publicGraph(graph);
  if (!Buffer.isBuffer(binding) || binding.length === 0) reject('Empty statement binding');
  const m = graph.edges.length, rounds = Math.ceil(7 * 128 * m / 10);
  if (rounds >= 2**32) reject('Round count exceeds this wire format');
  let body = createHash('sha256').update(domain.S).update(uint64(binding.length)).update(binding)
    .update(uint32(graph.n)).update(uint32(m));
  for (const [u, v] of graph.edges) body.update(uint32(u)).update(uint32(v));
  const digest = body.update(uint32(rounds)).digest();
  const depth = 32 - Math.clz32(graph.n - 1);
  const openLength = 33 + 32 * depth;
  return {digest, rounds, depth, openLength, bytes: 76 + rounds * (32 + 2 * openLength)};
}

function challenge(batch, round, edges) {
  const m = edges.length;
  const overflow = 2 ** 32 % m;
  for (let attempt = 0; attempt < 2**32; attempt++) {
    const candidate = sha256(domain.E, batch, round, uint32(attempt)).readUInt32BE();
    if (candidate < 2**32 - overflow) return edges[candidate % m];
  }
  reject('Challenge rejection sampling exhausted');
}

function rootOfOpening(response, vertex, session, round) {
  const color = response[0];
  if (color > 2) reject('Opening has a non-color label');
  let node = sha256(domain.L, session, round, uint32(vertex), response.subarray(0, 33));
  let index = vertex;
  for (let pos = 33; pos < response.length; pos += 32) {
    const sibling = response.subarray(pos, pos + 32);
    node = index % 2 ? sha256(domain.N, sibling, node) : sha256(domain.N, node, sibling);
    index = Math.floor(index / 2);
  }
  return node;
}

/** Checks an already authenticated public graph and statement binding. */
export function verifyTranscript(graph, binding, proof) {
  const {rounds, bytes, digest, openLength} = instance(graph, binding);
  if (!Buffer.isBuffer(proof) || proof.length !== bytes) reject('Certificate has incorrect length');
  if (!same(proof.subarray(0, 8), marker) || !same(proof.subarray(8, 40), digest) ||
       proof.readUInt32BE(40) !== rounds) reject('Wrong protocol, graph, statement, or round count');
  const session = sha256(domain.X, digest, proof.subarray(44, 76));
  const rootsEnd = 76 + 32 * rounds;
  const roots = proof.subarray(76, rootsEnd);
  const batch = sha256(domain.F, session, roots);
  let position = rootsEnd;
  for (let i = 0; i < rounds; i++) {
    const round = uint32(i);
    const [u, v] = challenge(batch, round, graph.edges);
    const root = roots.subarray(32 * i, 32 * (i + 1));
    const left = proof.subarray(position, position + openLength);
    const right = proof.subarray(position + openLength, position + 2 * openLength);
    if (left[0] === right[0]) reject(`Equal labels on challenged edge in round ${i}`);
    if (!same(root, rootOfOpening(left, u, session, round)) ||
        !same(root, rootOfOpening(right, v, session, round))) reject(`Invalid Merkle opening in round ${i}`);
    position += 2 * openLength;
  }
  return {rounds, bytes, vertices:graph.n, edges:graph.edges.length, digest:digest.toString('hex')};
}

export function readClaim(path) {
  const obj = JSON.parse(readFileSync(path, 'utf8'));
  return {graph: obj.graph, binding: bindingBytes(obj.binding_hex)};
}

export const releaseClaim = new URL('../example/claim.json', import.meta.url);
export const releaseCertificate = new URL('../example/rh.gmw', import.meta.url);
export const releasePin = new URL('./release-statement.sha256', import.meta.url);

function main(args) {
  if (args.length > 2 || args.includes('--help')) {
    if (args.includes('--help')) { console.log('node independent/verify.mjs [CERTIFICATE] [CLAIM.json]'); return; }
    reject('Use: node independent/verify.mjs [CERTIFICATE] [CLAIM.json]');
  }
  const path = args[0] ?? releaseCertificate;
  const {graph, binding} = readClaim(args[1] ?? releaseClaim);
  const {digest, bytes} = instance(graph, binding);
  const expected = readFileSync(releasePin, 'ascii').trim();
  if (!/^[a-f0-9]{64}$/.test(expected) || digest.toString('hex') !== expected) reject('Claim differs from the release statement pin');
  if (statSync(path).size !== bytes) reject('Certificate has incorrect length');
  const {rounds} = verifyTranscript(graph, binding, readFileSync(path));
  console.log(`Verified all ${rounds.toLocaleString('en-US')} coloring challenges for the pinned public-lemma RH claim.`);
  console.log('Run the project’s end-to-end verifier to check the public Lean derivations.');
}

if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  try { main(process.argv.slice(2)); }
  catch (e) { console.error(`Rejected: ${e.message}`); process.exitCode = 1; }
}
