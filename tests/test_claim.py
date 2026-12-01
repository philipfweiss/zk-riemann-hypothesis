import itertools
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import claim
from graph import reduction


class ClaimTests(unittest.TestCase):
    def test_public_types_and_cnf_agree_on_every_private_term(self):
        cnf = claim.formula()
        legal = []
        for bits in itertools.product((0,1), repeat=4):
            sat = all(any(bool(bits[abs(lit)-1]) == (lit>0) for lit in clause) for clause in cnf['clauses'])
            self.assertEqual(sat, claim.accepted(bits))
            if sat: legal.append(bits)
        self.assertEqual(legal, [(0,0,0,1), (0,1,1,0)])

    def test_both_proofs_extend_to_global_colorings(self):
        cnf = claim.formula(); n, edges = reduction.graph_for(cnf)
        self.assertEqual((n,len(edges)),(23,46))
        for bits in claim.assignments():
            term = '⟨' + ', '.join('true' if b else 'false' for b in bits) + ', rfl⟩'
            coloring = reduction.coloring_for(cnf,term)
            for perm in itertools.permutations(range(3)):
                colors = [perm[c] for c in coloring]
                self.assertEqual(reduction.proof_from_coloring(cnf,colors),term)

if __name__ == '__main__': unittest.main()
