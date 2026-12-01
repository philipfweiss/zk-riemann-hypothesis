"""Known-offset transformation of the two pinned Lean exports for the case-split relation."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

INPUTS = {
    "challenge": (
        "challenge.ndjson",
        354827875,
        "20eb99a04b40f6afe1b44931e7ee82b15208542517dc588ace9634acffc41694",
    ),
    "solution": (
        "readable-solution.ndjson",
        4485867644,
        "baf221c81749bf4bcbd6cd56238adfb4e8e780c38ef92d6a7ab458d57df36fc1",
    ),
}
NAMES = [
    "SplitAtOne",
    "SplitAwayFromOne",
    "SplitProofAtOne",
    "SplitProofAwayFromOne",
    "SplitCases",
    "SplitCasesSwap",
    "SplitZeta",
]
OFFSETS = [
    (351100299, 328864),
    (351103503, 328867),
    (354273525, 330742),
    (354276493, 330748),
    (354826749, 331386),
]


def line(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n"


class Appendix:
    def __init__(self, expr_idx, name_idx):
        self.records = []
        self.expr_idx = expr_idx
        self.names = {s: name_idx + i for i, s in enumerate(NAMES)}
        for s, i in self.names.items():
            self.records.append({"in": i, "str": {"pre": 0, "str": s}})

    def expr(self, op, arg):
        i = self.expr_idx
        self.expr_idx += 1
        self.records.append({"ie": i, op: arg})
        return i

    def app(self, f, *args):
        for a in args:
            f = self.expr("app", {"fn": f, "arg": a})
        return f

    def const(self, name):
        return self.expr("const", {"name": name, "us": []})

    def bvar(self, index):
        return self.expr("bvar", index)

    def bind(self, kind, domains, body):
        for name, info, ty in reversed(domains):
            body = self.expr(
                kind, {"binderInfo": info, "type": ty, "name": name, "body": body}
            )
        return body

    def arrow(self, ty, *others):
        *domains, end = [ty, *others]
        return self.bind("forallE", [(0, "default", i) for i in domains], end)

    def alias(self, name, body):
        i = self.names[name]
        self.records.append(
            {
                "def": {
                    "all": [i],
                    "name": i,
                    "levelParams": [],
                    "type": 3,
                    "value": body,
                    "hints": {"regular": 1},
                    "safety": "safe",
                }
            }
        )
        return self.const(i)

    def lemma(self, name, ty, proof):
        i = self.names[name]
        self.records.append(
            {
                "thm": {
                    "all": [i],
                    "name": i,
                    "levelParams": [],
                    "type": ty,
                    "value": proof,
                }
            }
        )

    def hole(self, name, ty):
        i = self.names[name]
        self.records.append(
            {"axiom": {"name": i, "isUnsafe": False, "levelParams": [], "type": ty}}
        )


def appendix(kind):
    sol = kind == "solution"
    e = Appendix(80683106 if sol else 6182041, 1425859 if sol else 331391)
    # These are the six binders of DirichletLNonvanishingRightOfHalf, as
    # defined independently in each pinned export. Only the local names vary.
    ds = (
        [224, 5512053, 6172455, 249657, 6172487, 6172506]
        if sol
        else [224, 5512053, 6172550, 249657, 6172578, 6172597]
    )
    H = 6352846 if sol else 6172611
    scope = [(0, "instImplicit" if i == 1 else "default", t) for i, t in enumerate(ds)]
    # Under the seventh binder (the case assumption), the original arguments
    # q, inst, chi and rho have de Bruijn indices 6, 5, 4, 3 respectively.
    goal = e.app(
        749758,
        e.app(6172507 if sol else 6172598, *(e.bvar(j) for j in (6, 5, 4, 3))),
        337997,
    )
    # 337100 and 749758 are Eq and Ne specialized to Complex; 349991 is 1 : Complex.
    rho = e.bvar(2)
    branch_types = [
        e.alias(
            name,
            e.bind(
                "forallE",
                scope,
                e.bind("forallE", [(0, "default", e.app(pred, rho, 349991))], goal),
            ),
        )
        for name, pred in zip(NAMES[:2], (337100, 749758))
    ]
    A, B = branch_types
    RH = e.const(328854) if sol else 6114951
    types = [A, B, e.arrow(A, B, H), e.arrow(B, A, H), e.arrow(H, RH)]
    if not sol:
        for name, ty in zip(NAMES[2:], types):
            e.hole(name, ty)
    else:
        # The original proof is six lambdas around a case eliminator applied
        # to the ρ=1 branch, then to the ρ≠1 branch. Keep the branch functions
        # separately. The source stream stops immediately *before* applying
        # both branches and before declaring New.grh or riemannHypothesis.
        for name, ty, term in zip(NAMES[2:4], types[:2], (80682618, 80683105)):
            e.lemma(name, ty, e.bind("lam", scope, term))
        # Original partially applied eliminator: motive plus the public
        # equality dichotomy (ρ=1 ∨ ρ≠1). Insert variables for the branches.
        for index, order in enumerate(((A, B), (B, A))):
            arglist = [e.bvar(j) for j in (5, 4, 3, 2, 1, 0)]
            left, right = (7, 6) if index == 0 else (6, 7)
            term = e.app(
                80682590, e.app(e.bvar(left), *arglist), e.app(e.bvar(right), *arglist)
            )
            proof = e.bind("lam", [(0, "default", t) for t in order] + scope, term)
            e.lemma(NAMES[4 + index], types[2 + index], proof)
        e.lemma(NAMES[-1], types[-1], e.const(330748))  # New.zeta_zeros_on_line
    return b"".join(map(line, e.records))


def projections(kind):
    return (
        [(off, "thm", n, b"") for off, n in OFFSETS] if kind == "challenge" else [],
        354827875 if kind == "challenge" else 4485814947,
        appendix(kind),
    )


def project(kind, source, write):
    _, length, expected = INPUTS[kind]
    changes, end, extra = projections(kind)
    position = 0
    raw = hashlib.sha256()
    public = hashlib.sha256()
    size = 0

    def emit(b):
        nonlocal size
        public.update(b)
        size += len(b)
        write(b)

    def copy(until, keep=True):
        nonlocal position
        while position < until:
            b = source.read(min(4 << 20, until - position))
            if not b:
                raise ValueError("source smaller than pinned size")
            raw.update(b)
            position += len(b)
            if keep:
                emit(b)

    for off, op, ident, replacement in changes:
        copy(off)
        b = source.readline()
        raw.update(b)
        position += len(b)
        d = json.loads(b)
        if op not in d or d[op]["name"] != ident:
            raise ValueError(f"wrong target at {off}")
        emit(replacement)
    copy(end)
    emit(extra)
    copy(length, False)
    if source.read(1) or raw.hexdigest() != expected:
        raise ValueError("input differs from pinned release")
    return {"bytes": size, "sha256": public.hexdigest()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("part", choices=INPUTS)
    ap.add_argument("source", type=argparse.FileType("rb"))
    ap.add_argument("out", type=argparse.FileType("wb"))
    a = ap.parse_args()
    print(project(a.part, a.source, a.out.write), file=sys.stderr)
