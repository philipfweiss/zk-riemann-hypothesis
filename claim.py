#!/usr/bin/env python3
"""Compile the public four-slot Lean-term grammar to 3-colorability."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import secrets
from graph import reduction

ROOT = Path(__file__).resolve().parent
A = 'SplitAtOne'
B = 'SplitAwayFromOne'
H = 'DirichletLNonvanishingRightOfHalf'
R = 'RiemannHypothesis'
# A pair (domain, codomain) is a function type. A string is an atomic proposition.
TYPES = {
    'SplitProofAtOne': A, 'SplitProofAwayFromOne': B,
    'SplitCases': (A, (B, H)), 'SplitCasesSwap': (B, (A, H)), 'SplitZeta': (H, R),
}
SLOTS = (('SplitZeta', 'SplitProofAtOne'), ('SplitCases', 'SplitCasesSwap'),
         ('SplitProofAtOne', 'SplitProofAwayFromOne'), ('SplitProofAtOne', 'SplitProofAwayFromOne'))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')


def apply_type(function, argument):
    if isinstance(function, tuple) and function[0] == argument:
        return function[1]
    return None


def accepted(bits):
    outer, cases, left, right = [TYPES[slot[b]] for slot, b in zip(SLOTS, bits, strict=True)]
    return apply_type(outer, apply_type(apply_type(cases, left), right)) == R


def assignments():
    return [bits for bits in itertools.product((0, 1), repeat=len(SLOTS)) if accepted(bits)]


def formula():
    """Forbid each minimal partial assignment that has no well-typed completion."""
    legal = assignments()
    clauses = []
    forbidden = []
    for width in range(len(SLOTS) + 1):
        for slots in itertools.combinations(range(len(SLOTS)), width):
            for values in itertools.product((0, 1), repeat=width):
                fixed = frozenset(zip(slots, values))
                if any(smaller <= fixed for smaller in forbidden):
                    continue
                if any(all(bits[i] == b for i, b in fixed) for bits in legal):
                    continue
                forbidden.append(fixed)
                clauses.append([-(i + 1) if b else i + 1 for i, b in zip(slots, values)])
    if any(len(c) > 3 for c in clauses):
        raise ValueError('the pinned grammar exceeds this 3-CNF compiler')
    return {'variables':len(SLOTS), 'clauses':clauses}


def inputs():
    cnf = formula()
    n, edges = reduction.graph_for(cnf)
    graph = {'n':n, 'edges':[list(e) for e in edges]}
    policy = json.loads((ROOT/'public/manifest.json').read_text())
    # The native and crypto stages take their theorem signatures from the same interface.
    def type_text(t):
        return t if isinstance(t, str) else type_text(t[0]) + ' → ' + type_text(t[1])
    declared = [(item['wrapper'], item['type']) for item in policy['imports']]
    if policy['target'] != R or declared != [(name, type_text(t)) for name, t in TYPES.items()]:
        raise ValueError('native public interface does not match the private term grammar')
    statement = {'schema':'classical-rh-public-branches-gmw-v1', 'target':R, 'public_policy':policy,
                 'declarations':TYPES, 'slots':SLOTS, 'term':'outer (((cases first) second))', 'cnf':cnf,
                 'graph_sha256':hashlib.sha256(canonical(graph)).hexdigest()}
    return graph, canonical(statement)


def coloring():
    # A fresh choice for each new certificate; no selector bits go in the transcript.
    bits = secrets.choice(assignments())
    term = '⟨' + ', '.join('true' if b else 'false' for b in bits) + ', rfl⟩'
    return list(reduction.coloring_for(formula(), term))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['export','statement'])
    args = p.parse_args()
    g, context = inputs()
    if args.action == 'export':
        print(json.dumps({'graph':g, 'binding_hex':context.hex(), 'binding_sha256':hashlib.sha256(context).hexdigest()},separators=(',',':')))
    else:
        print(json.dumps(json.loads(context), indent=2))
