"""GMW 3-colouring subprotocol over a verifier-supplied graph and statement.

Binary profile v1. Both live and Fiat--Shamir modes use the same leaf,
Merkle-root commitment and selective openings. See README.md for assumptions.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import hmac
import itertools
import os
from pathlib import Path
import secrets
import struct
import subprocess
import sys
import tempfile

TAG = b"rh-split/gmw/v1\0"
MAGIC = b"RH3GMW1\n"
LIVE_MAGIC = b"RH3LIVE1"
SECURITY_BITS = 128
PERMUTATIONS = tuple(itertools.permutations(range(3)))
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROOF = ROOT / "example" / "rh.gmw"
U32 = struct.Struct(">I")
U64 = struct.Struct(">Q")


class Invalid(ValueError):
    pass


def _h(msg):
    return hashlib.sha256(msg).digest()


@dataclass(frozen=True)
class Instance:
    n: int
    edges: tuple[tuple[int, int], ...]
    rounds: int
    depth: int
    digest: bytes

    @classmethod
    def build(cls, graph, binding):
        n = graph["n"]
        if type(n) is not int or not 2 <= n < 2**32:
            raise Invalid("invalid vertex count")
        edges = tuple(tuple(e) for e in graph["edges"])
        if not edges or len(edges) >= 2**32:
            raise Invalid("unsupported edge count")
        if any(
            len(e) != 2
            or any(type(v) is not int for v in e)
            or not 0 <= e[0] < e[1] < n
            for e in edges
        ):
            raise Invalid("expected ordered edges between distinct vertices")
        if tuple(sorted(set(edges))) != edges:
            raise Invalid("expected sorted unique graph edges")
        if type(binding) is not bytes or not binding:
            raise Invalid("missing external statement binding")
        # ln(2) < 7/10 and (1 - 1/m)^r <= exp(-r/m).
        rounds = (7 * len(edges) * SECURITY_BITS + 9) // 10
        if rounds >= 2**32:
            raise Invalid("round count exceeds binary profile")
        body = (
            TAG
            + b"S"
            + U64.pack(len(binding))
            + binding
            + U32.pack(n)
            + U32.pack(len(edges))
            + b"".join(struct.pack(">II", *e) for e in edges)
            + U32.pack(rounds)
        )
        return cls(n, edges, rounds, (n - 1).bit_length(), _h(body))

    @property
    def round_opening_bytes(self):
        return 2 * (33 + 32 * self.depth)

    @property
    def proof_bytes(self):
        return len(MAGIC) + 32 + 4 + 32 + self.rounds * (32 + self.round_opening_bytes)


def _check_colors(inst, colors):
    if (
        len(colors) != inst.n
        or any(type(c) is not int or c not in (0, 1, 2) for c in colors)
        or any(colors[u] == colors[v] for u, v in inst.edges)
    ):
        raise Invalid("prover witness is not a proper three-colouring")


def _leaf(scope, vertex, color, salt):
    return _h(TAG + b"L" + scope + U32.pack(vertex) + bytes((color,)) + salt)


def _node(left, right):
    return _h(TAG + b"N" + left + right)


def _fresh():
    return secrets.token_bytes(32), secrets.choice(PERMUTATIONS)


def _tree(inst, colors, scope, randomness):
    seed, permutation = randomness
    salts = hashlib.shake_256(TAG + b"R" + scope + seed).digest(32 * inst.n)
    labels = bytes(permutation[c] for c in colors)
    leaves = [
        _leaf(scope, v, label, salts[32 * v : 32 * v + 32])
        for v, label in enumerate(labels)
    ]
    leaves.extend(
        _h(TAG + b"P" + scope + U32.pack(v)) for v in range(inst.n, 1 << inst.depth)
    )
    levels = [leaves]
    while len(levels[-1]) > 1:
        children = levels[-1]
        levels.append(
            [_node(children[j], children[j + 1]) for j in range(0, len(children), 2)]
        )
    return levels, labels, salts


def _opening(state, edge):
    levels, labels, salts = state
    out = bytearray()
    for v in edge:
        out.append(labels[v])
        out.extend(salts[32 * v : 32 * v + 32])
        for layer in levels[:-1]:
            out.extend(layer[v ^ 1])
            v >>= 1
    return bytes(out)


def _check_round(inst, scope, root, edge, response):
    if len(response) != inst.round_opening_bytes:
        raise Invalid("bad response length")
    step = len(response) // 2
    a, b = response[0], response[step]
    if not (a < 3 and b < 3 and a != b):
        raise Invalid("edge openings need distinct valid colours")
    for v, pos in zip(edge, (0, step)):
        current = _leaf(scope, v, response[pos], response[pos + 1 : pos + 33])
        for j in range(pos + 33, pos + step, 32):
            sibling = response[j : j + 32]
            current = _node(sibling, current) if v & 1 else _node(current, sibling)
            v >>= 1
        if not hmac.compare_digest(current, root):
            raise Invalid("commitment opening failed")


def _edges(inst, session, roots):
    # Every one of the roots is fixed before a single challenge is sampled.
    batch = _h(TAG + b"F" + session + roots)
    m = len(inst.edges)
    threshold = 2**32 - 2**32 % m
    for i in range(inst.rounds):
        counter = 0
        while True:
            raw = _h(TAG + b"E" + batch + U32.pack(i) + U32.pack(counter))
            value = U32.unpack_from(raw)[0]
            if value < threshold:
                yield inst.edges[value % m]
                break
            counter += 1


def issue(graph, colors, binding_bytes):
    """Create a freshly randomized transferable GMW certificate."""
    inst = Instance.build(graph, binding_bytes)
    _check_colors(inst, colors)
    nonce = secrets.token_bytes(32)
    session = _h(TAG + b"X" + inst.digest + nonce)
    private = [_fresh() for _ in range(inst.rounds)]
    roots = b"".join(
        _tree(inst, colors, session + U32.pack(i), rnd)[0][-1][0]
        for i, rnd in enumerate(private)
    )
    header = MAGIC + inst.digest + U32.pack(inst.rounds) + nonce
    proof = bytearray(header + roots)
    for i, edge in enumerate(_edges(inst, session, roots)):
        state = _tree(inst, colors, session + U32.pack(i), private[i])
        proof.extend(_opening(state, edge))
    return bytes(proof)


def verify(graph, binding_bytes, proof_bytes):
    """Verify against external policy and graph; return normally only on success."""
    inst = Instance.build(graph, binding_bytes)
    if len(proof_bytes) != inst.proof_bytes:
        raise Invalid("incorrect proof length")
    expected = MAGIC + inst.digest + U32.pack(inst.rounds)
    if not hmac.compare_digest(proof_bytes[: len(expected)], expected):
        raise Invalid("incorrect graph, statement, rounds or protocol")
    index = len(expected)
    nonce = proof_bytes[index : index + 32]
    index += 32
    session = _h(TAG + b"X" + inst.digest + nonce)
    roots = proof_bytes[index : index + 32 * inst.rounds]
    index += len(roots)
    step = inst.round_opening_bytes
    for i, edge in enumerate(_edges(inst, session, roots)):
        _check_round(
            inst,
            session + U32.pack(i),
            roots[32 * i : 32 * i + 32],
            edge,
            proof_bytes[index : index + step],
        )
        index += step


def _read(stream, n):
    data = bytearray()
    while len(data) != n:
        part = stream.read(n - len(data))
        if not part:
            raise Invalid("truncated live protocol")
        data.extend(part)
    return bytes(data)


def _write(stream, payload):
    stream.write(payload)
    stream.flush()


def live_prover(graph, colors, binding, reader, writer):
    inst = Instance.build(graph, binding)
    _check_colors(inst, colors)
    expected = LIVE_MAGIC + inst.digest + U32.pack(inst.rounds)
    if _read(reader, len(expected)) != expected:
        raise Invalid("verifier requested a different live statement or protocol")
    session = _h(TAG + b"V" + inst.digest + _read(reader, 32))
    for i in range(inst.rounds):
        state = _tree(inst, colors, session + U32.pack(i), _fresh())
        _write(writer, state[0][-1][0])
        j = U32.unpack(_read(reader, 4))[0]
        if j >= len(inst.edges):
            raise Invalid("verifier challenged an unknown edge")
        _write(writer, _opening(state, inst.edges[j]))


def live_verifier(graph, binding, reader, writer):
    inst = Instance.build(graph, binding)
    nonce = secrets.token_bytes(32)
    session = _h(TAG + b"V" + inst.digest + nonce)
    _write(writer, LIVE_MAGIC + inst.digest + U32.pack(inst.rounds) + nonce)
    for i in range(inst.rounds):
        root = _read(reader, 32)
        j = secrets.randbelow(len(inst.edges))
        _write(writer, U32.pack(j))
        response = _read(reader, inst.round_opening_bytes)
        _check_round(inst, session + U32.pack(i), root, inst.edges[j], response)
    return inst.rounds


def _main():
    # Import the project statement only at the command line; generic tests use
    # their own policy and never substitute those keys in the release verifier.
    sys.path.insert(0, str(ROOT))
    import claim

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="verb", required=True)
    for verb in ["issue", "verify"]:
        p = commands.add_parser(verb)
        p.add_argument("file", nargs="?", type=Path, default=DEFAULT_PROOF)
    for verb in ["live", "live-prover", "live-verifier"]:
        commands.add_parser(verb)
    args = parser.parse_args()
    graph, binding = claim.inputs()
    if args.verb == "issue":
        if args.file.exists():
            raise Invalid("choose a new proof output path")
        data = issue(graph, claim.coloring(), binding)
        verify(graph, binding, data)
        with tempfile.NamedTemporaryFile(dir=args.file.parent, delete=False) as temporary:
            staged = Path(temporary.name)
        try:
            staged.write_bytes(data)
            os.link(staged, args.file)  # Atomically publish without overwriting a competing writer.
        finally:
            staged.unlink(missing_ok=True)
        print(f"Wrote {len(data):,} verified GMW certificate bytes.")
    elif args.verb == "verify":
        inst = Instance.build(graph, binding)
        with args.file.open("rb") as f:
            data = f.read(inst.proof_bytes + 1)
        verify(graph, binding, data)
        print(f"Accepted the GMW colouring certificate after {inst.rounds:,} checks.")
    elif args.verb == "live-prover":
        live_prover(
            graph, claim.coloring(), binding, sys.stdin.buffer, sys.stdout.buffer
        )
    elif args.verb == "live-verifier":
        live_verifier(graph, binding, sys.stdin.buffer, sys.stdout.buffer)
        print("Live colouring protocol accepted.", file=sys.stderr)
    else:
        cmd = [sys.executable, __file__, "live-prover"]
        with subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE
        ) as peer:
            try:
                rounds = live_verifier(graph, binding, peer.stdout, peer.stdin)
            finally:
                peer.stdin.close()
                peer.stdout.close()
            if peer.wait() != 0:
                raise Invalid("prover exited unsuccessfully")
        print(f"Accepted {rounds:,} fresh interactive GMW challenges.")


if __name__ == "__main__":
    try:
        _main()
    except (ValueError, OSError) as exc:
        sys.exit(f"Rejected: {exc}")
