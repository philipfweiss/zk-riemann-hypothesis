# The colouring argument

Each round the prover applies a fresh random permutation to its three colour names and commits to the new label at each vertex. The verifier chooses a uniformly random edge after commitment. The prover opens just the labels at its two endpoints. The verifier checks both commitment openings and that the two labels differ. The graph and statement binding are computed by the caller. The top-level verification procedure also checks the public Lean derivations and connects the public graph to the mathematical target.

The portable certificate and the live verifier use this same GMW edge check. The live verifier samples its challenges with operating-system randomness. The portable certificate uses Fiat–Shamir to produce reproducible challenges from all of the commitments. It needs only Python 3, with no trusted setup, network, or external crypto package. [Goldreich, Micali and Wigderson](https://www.wisdom.weizmann.ac.il/~oded/X/gmw1j.pdf) · [Wigderson’s RH example, PDF p. 124](https://www.math.ias.edu/files/Book-online-Aug0619.pdf#page=124)

## Try the cryptographic component

Run from the repository root. Use the top-level verification entry point for the complete public-lemma/hidden-inference claim.

```sh
python3 zk/gmw.py verify example/rh.gmw
python3 zk/gmw.py issue another.gmw
python3 zk/gmw.py live
python3 -m unittest discover -s zk -p test_gmw.py
```

`live` starts the verifier and prover in different OS processes. The `live-prover` and `live-verifier` subcommands can also be connected over bidirectional binary pipes. The verifier sends one new challenge per commitment and independently checks every answer. A recorded interactive conversation can be simulated. Public third-party verification uses the separate Fiat–Shamir certificate. The following POSIX shell example connects two independent processes explicitly.

```sh
pipes=$(mktemp -d)
trap 'rm -rf "$pipes"' EXIT
mkfifo "$pipes/v2p" "$pipes/p2v"
python3 zk/gmw.py live-prover < "$pipes/v2p" > "$pipes/p2v" &
prover_pid=$!
python3 zk/gmw.py live-verifier > "$pipes/v2p" < "$pipes/p2v"
wait "$prover_pid"
```

For the bundled 23-vertex, 46-edge graph the policy requires 4,122 rounds, with two five-hash authentication paths per round. The binary is exactly 1,723,072 bytes. The fixed-vector challenge probability bound is `(45/46)^4122 ≈ 2^-130.704`.


## Soundness and zero knowledge

For a non-3-colourable graph with `m` edges, any fixed assignment of three colours has at least one bad edge. A commitment that does not open to a valid colour on some nonisolated vertex also loses at least one edge. Under binding commitments, a dishonest prover therefore answers a freshly uniform challenge with probability at most `1−1/m` per round. The release requires `r = ceil(7 × m × 128 / 10)` independent rounds. Its fixed-commitment error is at most `(1−1/m)^r`, below `2^-128`. In the noninteractive version a prover can try many different vectors of commitments. In the classical random-oracle model, testing `Q` complete candidates gives a union-bound term of `Q × (1−1/m)^r`, in addition to hash-binding, collisions and related oracle-guessing terms. This is a computational argument. These estimates are for the colouring protocol and do not certify the implementation of Lean or the statement-to-graph bridge.

A fresh random permutation makes the two labels of an honest edge a uniformly random ordered pair of distinct colours. Commitments hide the other labels. A simulator for a predetermined challenge can assign these two distinct labels, choose dummy labels elsewhere, and build an indistinguishable commitment and opening. The sequential GMW simulator for an adaptive verifier guesses its next edge and rewinds the round as necessary. Parallel challenge generation in the transferable protocol has a separate simulation in the **programmable random-oracle model**. A simulator chooses the edge vector first, generates commitments that it can open on those edges, and programs the fresh challenge-query inputs to select those edges. Padding and Merkle paths are hashes of public padding or hidden salted commitments. This describes the simulation argument under the stated idealisation. It does not assert a standard-model NIZK theorem for SHA-256 or security against quantum query access. This implementation has not been independently security audited.

## Binary format, version 1

All unsigned integers are big endian. `H` means SHA-256 and `D` is ASCII `rh-split/gmw/v1` followed by a single zero byte. The expressions below concatenate bytes in order. Lengths are fixed by the external policy; the verifier obtains the graph and `binding` from the top-level claim code. The graph consists of `n` labelled vertices and `m` unique lexicographically sorted pairs `u<v`.

```
context = H(D || 'S' || u64(len(binding)) || binding || u32(n) || u32(m)
            || (u32(u) || u32(v)) for each edge || u32(r))
file    = 'RH3GMW1\n' || context || u32(r) || nonce32 || roots || responses
session = H(D || 'X' || context || nonce32)
batch   = H(D || 'F' || session || roots)
```

`roots` concatenates one 32-byte Merkle root per round. For round `i`, hash `D || 'E' || batch || u32(i) || u32(counter)`, starting at counter zero, and read the first four bytes as an unsigned integer `x`. Retry with the next counter if `x ≥ 2^32 − (2^32 mod m)`. Use edge `x mod m`. Every challenge depends on all the roots, so a separate grind for an easy edge in each round cannot be substituted for the joint challenge.

Each opening contains a one-byte colour (0, 1 or 2), a 32-byte salt, and `ceil(log2(n))` sibling hashes, each 32 bytes. Siblings are transmitted bottom first. Each response opens `u` followed by `v` in vertex order. The path starts at `H(D || 'L' || session || u32(i) || u32(vertex) || colour || salt)`. Internal nodes are `H(D || 'N' || left || right)`. The lower bits of the original vertex number choose left/right at each level. The prover pads to the next power of two with fixed leaves `H(D || 'P' || session || u32(i) || u32(padding_vertex))`.

The prover samples a new private 256-bit seed for each round. SHAKE256 of `D || 'R' || session || u32(i) || seed` expands into the ordered sequence of 32-byte salts, and the uniform permutation is sampled separately. Seeds, unrevealed labels and full recolourings are omitted from the certificate. Reissuing always chooses fresh randomness. The live verifier uses the domain label `'V'` instead of `'X'` for its session and supplies the nonce itself; it uses independent uniformly chosen challenges rather than the batch digest.
