# Independent coloring-certificate verifier

Run `node independent/verify.mjs` from the repository root with Node.js 18 or later. It uses only Node's built-in SHA-256, file, and buffer APIs. The Python prover is unnecessary. `node independent/test.mjs` checks the issued certificate and rejects mutations of the public claim, commitments, edge openings, and Fiat–Shamir parameters.

The verifier reads the public graph and binding from `example/claim.json`. A separate pinned SHA-256 in `release-statement.sha256` commits to the corresponding statement, ordered edges and exact round count. The certificate supplies only its commitments and openings. All challenges are recomputed after hashing the complete root vector, and both endpoint openings are checked under the same round root. The pin is part of the trusted repository checkout. Recompute the example claim with the root claim compiler when auditing the binding.

This command independently checks the zero-knowledge coloring component. Run the main end-to-end command in the [repository README](../README.md) to authenticate the public Lean inputs and kernel-check their derivations as well.

## Check the exact graph reduction in Lean

`Graph.lean` contains the complete numeric edge list from the exported claim. It proves that every proper coloring, under any global color permutation, decodes to selector bits satisfying the published 3-CNF. Exhausting the sixteen four-bit choices in Lean establishes the two permissible cases. A final typed composition produces `R` from the five public lemma signatures in either case. Here `R` is a schematic proposition. The redacted con-ron exports in the main verification step instantiate it with the independently specified Mathlib RH proposition.

From the repository root on Linux with Lean 4.19.0 installed, run:

```sh
audit=$(mktemp -d)
python3 independent/graph_theorem.py > "$audit/Graph.lean"
cmp "$audit/Graph.lean" independent/Graph.lean
lean --root=graph -o "$audit/Gadgets.olean" graph/Gadgets.lean
LEAN_PATH="$audit" lean "$audit/Graph.lean"
```

The finite truth table uses no axioms. The coloring and composition theorems use propositional extensionality and quotient soundness. The untrusted generator supplies explicit edge-membership proofs and identifies every local gadget. Changing a cited edge invalidates the corresponding membership obligation in Lean.
