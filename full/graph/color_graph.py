"""Stream a 3-color graph for SP1's pinned whole-execution R1CS.

A local block emits lines [u,v] or, with a solved private wire vector, lines
[u,v,color_u,color_v]. The graph is the union of palette, all wire blocks and
all constraint blocks. Vertex names are stable and shared across these blocks.
"""

import argparse
import hashlib
import itertools
import json
import mmap
import sys
from pathlib import Path

P = 21888242871839275222246405745257275088548364400416034343698204186575808495617
ROOT = int("002f850ee998974d6cc00e50cd0814b098c05bfade466d28573240d057f25352", 16)
POLICY = Path(__file__).resolve().parents[1] / "policy"
JOURNAL_HASH = "e8c5e93482ae911d4193c53333fe2ced99bf9025bd5eb19af80fa9a71bd333ac"
PUBLIC = ["1", "VkeyHash", "CommittedValuesDigest", "ExitCode", "VkRoot", "ProofNonce"]
PALETTE = ("false", "true", "base")


class Graph:
    def __init__(self, scope, read, emit):
        self.scope, self.read, self.emit = scope, read, emit
        self.nextvar = self.clauses = 0
        self.colors = {x: i for i, x in enumerate(PALETTE)}
        self.edges = 0

    def edge(self, a, b):
        self.edges += 1
        if self.read:
            x, y = self.colors[a], self.colors[b]
            if x == y:
                raise ValueError("witness failed the public constraint")
            self.emit([a, b, x, y])
        else:
            self.emit([a, b])

    def assign(self, key, bit):
        if self.read:
            self.colors[key] = int(bit)
            self.colors["!" + key] = int(not bit)
        return key

    def pair(self, name):
        self.edge(name, "!" + name)
        self.edge(name, "base")
        self.edge("!" + name, "base")

    def wire(self, number, p):
        value = self.read(number) if self.read else 0
        if self.read and not 0 <= value < p:
            raise ValueError("private wire outside field")
        return [
            self.assign(f"w{number}.{k}", (value >> k) & 1)
            for k in range(p.bit_length())
        ]

    def color(self, x):
        return self.colors[x] if self.read else 0

    def clause(self, *inputs):
        if True in inputs:
            return
        lits = [x for x in inputs if x is not False]
        if any(neg(x) in lits for x in lits):
            return
        lits = list(dict.fromkeys(lits))
        self.clauses += 1
        prefix = f"{self.scope}.c{self.clauses}"
        if len(lits) == 0:
            if self.read:
                raise ValueError("unsatisfied constant constraint")
            for label in PALETTE:
                self.edge(prefix, label)
        elif len(lits) == 1:
            self.edge(lits[0], "false")
        elif len(lits) == 2:
            self.gadget(*lits, "true", prefix)
        elif len(lits) == 3:
            middle = prefix + ".m"
            if self.read:
                self.colors[middle] = int(
                    bool(self.color(lits[0]) or self.color(lits[1]))
                )
            self.gadget(lits[0], lits[1], middle, prefix + ".a")
            self.gadget(middle, lits[2], "true", prefix + ".b")
        else:
            raise ValueError("clause width exceeds three")

    def gadget(self, x, y, out, key):
        a, b = key + ".0", key + ".1"
        if self.read:
            rem = [i for i in range(3) if i != self.color(out)]
            for c, d in itertools.permutations(rem):
                if c != self.color(x) and d != self.color(y):
                    break
            else:
                raise ValueError("unsatisfied disjunction")
            self.colors[a], self.colors[b] = c, d
        for u, v in ((a, b), (a, out), (b, out), (x, a), (y, b)):
            self.edge(u, v)

    def bit(self, op, a, b):
        if type(a) is bool:
            if op == "and":
                return b if a else False
            if op == "xor":
                return neg(b) if a else b
        if type(b) is bool:
            return self.bit(op, b, a)
        if a == b:
            return a if op == "and" else False
        if a == neg(b):
            return False if op == "and" else True
        self.nextvar += 1
        z = self.assign(
            f"{self.scope}.v{self.nextvar}",
            (
                (self.color(a) & self.color(b))
                if op == "and"
                else (self.color(a) ^ self.color(b))
            ),
        )
        self.pair(z)
        if op == "and":
            self.clause(neg(z), a)
            self.clause(neg(z), b)
            self.clause(z, neg(a), neg(b))
        else:
            self.clause(neg(z), a, b)
            self.clause(neg(z), neg(a), neg(b))
            self.clause(z, neg(a), b)
            self.clause(z, a, neg(b))
        return z

    def add(self, a, b, carry=False):
        s = []
        for x, y in zip(a, b, strict=True):
            t = self.bit("xor", x, y)
            s.append(self.bit("xor", t, carry))
            carry = self.bit("xor", self.bit("and", x, y), self.bit("and", t, carry))
        return s, carry

    def mux(self, choice, a, b):
        if choice is True:
            return a
        if choice is False:
            return b
        return [
            self.bit("xor", y, self.bit("and", choice, self.bit("xor", x, y)))
            for x, y in zip(a, b, strict=True)
        ]

    def modadd(self, a, b, p):
        if all(x is False for x in a):
            return b
        if all(x is False for x in b):
            return a
        n = len(a)
        s, carry = self.add(a, b)
        # The (n+1)-bit addition of -p carries precisely when a+b >= p.
        less, ge = self.add(s + [carry], bits((-p) % (1 << (n + 1)), n + 1))
        return self.mux(ge, less[:n], s)

    def modmul(self, a, b, p):
        # Put constants in the multiplier to eliminate unused branches.
        if all(type(x) is bool for x in a):
            a, b = b, a
        high = max((i for i, z in enumerate(b) if z is not False), default=-1)
        result = bits(0, len(a))
        for i in range(high + 1):
            if b[i] is not False:
                t = self.modadd(result, a, p)
                result = self.mux(b[i], t, result)
            if i != high:
                a = self.modadd(a, a, p)
        return result

    def expr(self, terms, p):
        acc = bits(0, p.bit_length())
        for t in terms:
            c, w = int(t["c"]), t["w"]
            if c < 0 or c >= p or type(w) != int or w < 0:
                raise ValueError("malformed R1CS term")
            if c == 0:
                continue
            prod = (
                bits(c, p.bit_length())
                if w == 0
                else self.modmul(self.wire(w, p), bits(c, p.bit_length()), p)
            )
            acc = self.modadd(acc, prod, p)
        return acc

    def row(self, row, p):
        left, right, out = (self.expr(row[k], p) for k in ("L", "R", "O"))
        product = self.modmul(left, right, p)
        for x, y in zip(product, out, strict=True):
            self.clause(neg(x), y)
            self.clause(x, neg(y))

    def wire_block(self, wire, p, pinned=None):
        w = self.wire(wire, p)
        for x in w:
            self.pair(x)
        _, ge = self.add(w, bits((1 << len(w)) - p, len(w)))
        self.clause(neg(ge))
        if pinned is not None:
            if not 0 <= pinned < p:
                raise ValueError("noncanonical pinned input")
            for x, b in zip(w, bits(pinned, len(w)), strict=True):
                self.clause(x if b else neg(x))


def neg(x):
    if type(x) is bool:
        return not x
    return x[1:] if x.startswith("!") else "!" + x


def bits(v, n):
    return [bool(v & (1 << i)) for i in range(n)]


def public_pins(journal):
    if hashlib.sha256(journal).hexdigest() != JOURNAL_HASH:
        raise ValueError("journal differs from the pinned full RH claim")
    raw = bytes.fromhex(
        (POLICY / "guest-vkey.txt").read_text().strip().removeprefix("0x")
    )
    if len(raw) != 32:
        raise ValueError("program verification key digest must be 32 bytes")
    vk = int.from_bytes(raw, "big")
    digest = int.from_bytes(hashlib.sha256(journal).digest(), "big") % (1 << 253)
    return [1, vk, digest, 0, ROOT]  # SP1 accepts any proof nonce.


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("part", choices=["describe", "palette", "wires", "rows", "all"])
    ap.add_argument(
        "--journal",
        type=Path,
        default=POLICY / "journal.bin",
        help="independently fixed expected journal bytes",
    )
    ap.add_argument("--wire", type=int, help="generate only this wire block")
    ap.add_argument(
        "--solved", type=Path, help="private solved 32-byte big-endian field elements"
    )
    ap.add_argument(
        "--count", action="store_true", help="count edges without emitting them"
    )
    args = ap.parse_args()
    lines = iter(sys.stdin)
    h = json.loads(next(lines))
    num = h["wires"]
    if h["kind"] != "sp1-v6.1.0-wrap" or int(h["p"]) != P or h["public"] != PUBLIC:
        raise ValueError("wrong gnark header")
    read = None
    if args.solved:
        f = args.solved.open("rb")
        m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        if len(m) != 32 * num:
            raise ValueError("incorrect witness length")

        def read(i):
            return int.from_bytes(m[32 * i : 32 * i + 32], "big")

    pins = public_pins(args.journal.read_bytes())
    if args.part == "describe":
        print(
            json.dumps(
                {
                    "instance": "full-rh/sp1-v6.1.0-wrap-to-three-colors/v1",
                    "circuit_sha256": "d6a66be2702206e2b1a20bebf7096142864feac9e399a309e5e6e00353264cbc",
                    "guest_elf_sha256": (POLICY / "guest-elf.sha256")
                    .read_text()
                    .split()[0],
                    "guest_vkey": "0x" + format(pins[1], "064x"),
                    "journal_sha256": JOURNAL_HASH,
                    "field_modulus": str(P),
                    "field_wires": num,
                    "rank_one_constraints": h["rows"],
                    "public_bindings": {
                        name: (str(pins[i]) if i < len(pins) else "existential")
                        for i, name in enumerate(PUBLIC)
                    },
                    "graph_blocks": {"palette": 1, "wire": num, "row": h["rows"]},
                    "shared_literal_vertices": 2 * P.bit_length() * num,
                    "edge_generator": "graph/edges.sh",
                },
                indent=2,
            )
        )
        return
    emit = (
        (lambda edge: None)
        if args.count
        else (lambda edge: print(json.dumps(edge, separators=(",", ":"))))
    )
    n = 0
    if args.part in ("palette", "all"):
        g = Graph("palette", read, emit)
        for a, b in itertools.combinations(PALETTE, 2):
            g.edge(a, b)
        n += g.edges
    if args.part in ("wires", "all"):
        if args.wire is not None and (args.part == "all" or not 0 <= args.wire < num):
            raise ValueError("invalid wire selection")
        for i in ([args.wire] if args.wire is not None else range(num)):
            g = Graph(f"wire{i}", read, emit)
            g.wire_block(i, P, pins[i] if i < len(pins) else None)
            n += g.edges
    if args.part in ("rows", "all"):
        count = 0
        for line in lines:
            row = json.loads(line)
            i = row["i"]
            if not 0 <= i < h["rows"] or (args.part == "all" and i != count):
                raise ValueError("unexpected R1CS row")
            if any(t["w"] >= num for key in ("L", "R", "O") for t in row[key]):
                raise ValueError("wire out of bounds")
            g = Graph(f"row{i}", read, emit)
            g.row(row, P)
            n += g.edges
            count += 1
        if args.part == "all" and count != h["rows"]:
            raise ValueError("incomplete R1CS")
    if args.count:
        print(n)


if __name__ == "__main__":
    main()
