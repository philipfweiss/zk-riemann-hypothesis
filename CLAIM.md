# What does this prove in zero knowledge?

**A zero-knowledge coloring proof of the classical Riemann hypothesis, with publicly checked Lean lemmas.** The packaging decision is which information a verifier receives as public input. The verifier receives the proofs of the supporting lemmas and checks them. The prover supplies a zero-knowledge argument that these lemmas can be assembled into a proof of the specified Mathlib proposition. The explicit public-lemmas qualification is essential to the claim.

## The mathematical statement

Let `E` be the verifier's pinned environment of public declarations, `T` the proposition `RiemannHypothesis` in the independently pinned Mathlib challenge, and `G` the graph the verifier derives for the remaining proof grammar. The mathematical claim checked by the two stages together is

> `E` is a valid environment for the declared axiom policy, its interface matches the challenge, and there exists an allowed closed term `p` such that `E ⊢ p : T`.

1. **Check the public lemmas.** The independent con-ron kernel checks their *bodies*, including their transitive dependencies. The challenge fixes the interface independently. Con-ron checks the types and the declarations on which those types depend. A theorem with the right name but a different definition of RH cannot pass this comparison. The public projection removes the published final inference and the named RH result. The verifier never accepts a new axiom asserting RH or an unverified public lemma.
2. **Check the certificate.** The verifier constructs `G` and binds the instance, its exact vertex and edge list, and the soundness policy to the certificate. A proper coloring supplies Boolean choices satisfying the proof grammar. Those choices select type-correct Lean applications whose result is `T`. Conversely, each permitted assembly gives the coloring of the selector and clause gadgets. The reduction covers this finite proof grammar.
3. **Compose.** An accepting coloring certificate gives computational evidence for a legal assembly. Together with the independent kernel acceptance of the public part, such an assembly proves the classical RH under the stated Lean axiom policy. The short coloring verifier alone checks the second item. An independent reader must also run the public checker or rely on someone else's validation of its exact pinned input. A digest authenticates bytes. Their mathematical meaning comes from the kernel check.

## Which final assemblies are private?

Write `H` for `DirichletLNonvanishingRightOfHalf` and `R` for Mathlib’s `RiemannHypothesis`. `A` is the original nonvanishing argument restricted to the case `ρ = 1`. `B` is the complementary case `ρ ≠ 1`. The public checker establishes five typed building blocks.

| Symbol | Type | Public mathematical role |
| --- | --- | --- |
| `a` | `A` | The original proof branch at one |
| `b` | `B` | The original proof branch away from one |
| `c` | `A → B → H` | Discharge the two cases in this argument order |
| `d` | `B → A → H` | Discharge the same cases in reversed argument order |
| `z` | `H → R` | Deduce the classical RH from the nonvanishing statement |

The secret grammar chooses an outer function from `{z, a}`, a case assembler from `{c, d}`, and two arguments from `{a, b}`. Of the 16 possible choices, precisely `z ((c a) b)` and `z ((d b) a)` type-check. The resulting graph has 23 vertices and 46 edges. Independently fixing each selector tuple and searching completions of the numerical edge list yielded the same two tuples. These are two syntactically different derivations of the same statement. They use exactly the same public branch arguments. A valid certificate is compatible with either route. Readers can enumerate both candidates even before seeing a transcript.

## What the transcript hides

Each round independently permutes the colors and commits to them with salted hashes. The prover opens only the two endpoint colors of one edge and their Merkle authentication paths. For any proper coloring the opened pair is uniformly distributed over the six ordered, unequal color pairs. Salted commitments to unopened vertices hide their values under the hash assumptions. A new commitment and fresh permutation are used for every round.

In the sequential interactive protocol a verifier chooses a fresh random edge after the corresponding commitment. The usual GMW simulation against a classical verifier guesses one edge and, if necessary, rewinds that round. The verifier's observed transcript can be simulated without a coloring. A saved transcript of this live mode is therefore insufficient evidence for a new reader. [Goldreich's zero-knowledge tutorial, Figure 2](https://courses.csail.mit.edu/6.857/2014/files/L18-Goldreich-ZK-tutorial.pdf#page=15)

The portable file uses Fiat–Shamir to make these GMW openings independently verifiable. Every round commitment is fixed before the challenge vector is derived. In the programmable random-oracle model, the simulator chooses challenges in advance, prepares openings with valid unequal colors on those edges, and programs the challenge hash. Remaining commitments are computationally hiding. The model idealizes the domain-separated SHA-256 and SHAKE operations. There is no trusted setup. [Fiat–Shamir and the random-oracle simulator, Stanford CS355](https://crypto.stanford.edu/cs355/19sp/lec5.pdf#page=4)

For `m` edges and `r = ceil(0.7 × 128 × m)` rounds, each fixed sequence of binding commitments for an uncolorable graph has acceptance probability at most `(1−1/m)^r ≤ exp(−r/m) < 2⁻¹²⁸` over independent uniform challenges. On this graph, `m = 46` and `r = 4,122`. The portable certificate occupies 1,723,072 bytes. The per-vector bound is `(45/46)^4122`, approximately `2^(-130.704)`. The published file samples edges without modulo bias by rejection sampling. A classical adversary trying `Q` distinct candidate commitment vectors in the random-oracle model can gain a factor of roughly `Q`, in addition to the hash collision, preimage and commitment failure terms. The bound for one trial is not an unconditional 128-bit assurance for arbitrary adversarial work. The word *proof* in the project title uses the customary cryptographic sense of a computational argument.

## How much privacy does this instance have?

There is **one bit of private proof choice** because the prover randomly selects one of two valid orders for assembling the same public lemmas. The transcript hides that choice and its coloring. The target, both branch arguments, and both possible assemblies are public. On a fresh download, the verifier requests the authenticated prefix of the published solution by HTTP byte range, omits its final compressed block, and uses a pinned public replacement for that block. A verifier that already has both projected streams can check their SHA-256 digests and run in `--public-only` mode. Anyone who checks the public lemmas can derive RH using either assembly, even without the certificate.

The large mathematical development is checked in the clear. This prioritizes a real transferable certificate of manageable size over end-to-end privacy of an unpublished Lean derivation or succinct verification of its kernel execution. Discovering the proof or auditing the original Lean formalization remains distinct from running this protocol. [Wigderson's motivating example](https://www.math.ias.edu/files/Book-online-Aug0619.pdf#page=124) · [Published Lean exports and independent verification](https://math.mit.edu/~drew/shortgrh/)
