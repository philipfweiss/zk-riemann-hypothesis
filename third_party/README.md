# Third-party credits and modifications

## Readable Lean proof and verification exports

The mathematical proof used here is the readable edition of `lsernau/grh-lean`, copyright 2026 Anthropic, PBC, licensed under Apache 2.0. It rewrites Levent Alpöge’s Lean proof and incorporates material from Mathlib. The original notice identifies the unchanged theorem statements and dependencies. The edition’s attribution table credits individual Mathlib declarations. [Pinned upstream](https://github.com/lsernau/grh-lean/tree/72fead102f663d5c7a407964a13dc0cf9d977207) · [Repository license](grh-lean/LICENSE) · [Edition license](grh-lean/grh/LICENSE) · [Notice](grh-lean/grh/NOTICE) · [Mathlib attribution](grh-lean/grh/ATTRIBUTION.md)

Andrew V. Sutherland provides the challenge and solution exports. This project transforms those files for the split verification. It retains the two mathematical case proofs, removes the completed GRH declaration and subsequent conclusions from the public solution, and adds the case combinators and the implication to classical RH. The bundled replacement compression block contains part of that modified export. [Sutherland’s verification files](https://math.mit.edu/~drew/shortgrh/) · [Transformation and file hashes](../public/README.md)

## Con-ron checker

Con-ron is the Lean FRO’s Rust port of con-leche, developed under Joachim Breitner’s supervision and licensed under Apache 2.0. This project patches its input reader to accept Unix FIFOs and its comparison driver to check the prepared solution’s axiom declarations against the three allowed Lean axioms. [Pinned upstream](https://github.com/leanprover/con-ron/tree/3f22699b8fd370f97fa9a784f7df7c5decf8e100) · [License](con-ron/LICENSE) · [Local patch](../public/checker.patch)
