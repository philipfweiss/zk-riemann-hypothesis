# Release verification

On 30 November 2026 the combined Linux verifier accepted the issued certificate and the two projected Lean exports. With authenticated public inputs already on disk, the command completed in 167.812 seconds, including rebuilding the pinned checker against a populated Cargo cache. Build time, network time and memory usage will vary by machine.

```sh
python3 verify.py ./cache --public-only
```

We also ran the default command from a separate checkout with an empty data cache and a populated Rust build cache. It downloaded the public solution range, the upstream challenge and the pinned checker source. It reconstructed and checked both public inputs, recompiled the checker and reached the same final verdict.

```sh
python3 verify.py ./cache
```

| Checked item | Result |
| --- | --- |
| Coloring certificate | 1,723,072 bytes, 4,122 rounds accepted |
| Derived graph | 23 vertices, 46 edges |
| Native solution | 216,564 declarations accepted under the three-axiom policy |
| Independent challenge | 52,175 declarations accepted, all five required lemmas justified |
| Public solution bytes streamed into the checker | 4,485,822,914 |
| Public challenge bytes streamed into the checker | 354,830,820 |

The complete verifier reported these five individually justified imports, then printed its final verdict.

```text
con-ron: axiom SplitProofAtOne justified by the solution
con-ron: axiom SplitProofAwayFromOne justified by the solution
con-ron: axiom SplitCases justified by the solution
con-ron: axiom SplitCasesSwap justified by the solution
con-ron: axiom SplitZeta justified by the solution
Public premises authenticated and kernel-checked.
ACCEPT: public Lean premises and private proof assembly jointly establish Mathlib RiemannHypothesis.
```

The five entries called `axiom` in this log are goals in the independent challenge. Each required a type-correct body from the checked solution. The checker also enforced the three-axiom policy across the prepared solution.

## Other checks performed

- The independent Node verifier and the Web Crypto browser verifier accepted the included certificate. Mutation tests rejected alterations to the openings and the bound public statement. The offline page also demonstrated rejection of a modified proof in Chromium.
- Two processes ran the live interactive GMW protocol using fresh verifier challenges for all 4,122 rounds.
- Lean 4.19 checked the finite truth table, the reduction from every proper coloring of the release edge list to a valid assembly, and the final schematic composition theorem. The numerical test of the sixteen possible selector assignments admitted exactly two.
- The range downloader received the stipulated HTTP 206 response from the MIT verification-file server. The independently authenticated compressed projection decompressed to the exact public solution digest below.

## SHA-256

| File | Digest |
| --- | --- |
| `example/rh.gmw` | `8bf79db023a6e4fb6e4e04e93bb0a2dca1d072062544197adcdfe2e5d34e384a` |
| `public/manifest.json` | `0eb6301df7aa19628381d22085678d96c702c7b1f18a46b03581d1f56f904c58` |
| Projected public challenge | `22f286e9ed05586db95c435b2b67ba7222a1a38bf31d101a42a06129ccb9b632` |
| Projected public solution | `b34eebb89ee93bf51bd1a22e3dab225db08b194416637f32ee7e715c19cfd8f1` |

A saved run record documents what we observed. Run the combined verifier to check the mathematical and cryptographic result independently. [Verification commands](README.md#verify-the-claim)
