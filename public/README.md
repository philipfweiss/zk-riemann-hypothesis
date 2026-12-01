# Public part of the split-witness proof

The verifier checks five public interfaces against an independent Mathlib challenge. The private graph protocol chooses how to apply the checked declarations to obtain Mathlib’s `RiemannHypothesis`. Ordinary users run `python3 verify.py CACHE` from the project root to run both stages. Running `python3 public/verify.py CACHE` by itself verifies only the public part.

## What the checker receives

Let `H` denote `DirichletLNonvanishingRightOfHalf`. The two definitions `SplitAtOne` and `SplitAwayFromOne` restrict the original universally quantified nonvanishing statement by adding respectively the hypotheses `ρ = 1` and `ρ ≠ 1`.

| Checked interface | Type |
| --- | --- |
| `SplitProofAtOne` | `SplitAtOne` |
| `SplitProofAwayFromOne` | `SplitAwayFromOne` |
| `SplitCases` | `SplitAtOne → SplitAwayFromOne → H` |
| `SplitCasesSwap` | `SplitAwayFromOne → SplitAtOne → H` |
| `SplitZeta` | `H → RiemannHypothesis` |

The public solution ends before the original case-elimination expression applies both cases. Its appendix closes the two existing branch proof bodies individually, constructs two orderings of the publicly checked case eliminator, and checks the zeta implication against the canonical RH type. The declarations `New.grh` and the final `riemannHypothesis` are absent. The separate challenge starts from the official Mathlib challenge. Its five original headline theorem holes are removed; its appendix defines the two branch propositions and asks for the five signatures above using the challenge's own expression identifiers. The con-ron comparator checks the public solution and all challenge declarations in verified mode. Its challenge comparison relates the types and their referenced declaration cones across the two exports. The five challenge holes are requests for justification by the solution. The prepared solution itself permits only `propext`, `Quot.sound`, and `Classical.choice` as axioms.

## Data and reproducibility

A fresh Linux installation needs Python 3.10+, Cargo/Rust, a C compiler, `tar`, `patch`, `zstd`, and HTTPS access. Normal verification caches about 573.76 MB of compressed public solution data and 46.70 MB of compressed challenge data, plus the checker source and build cache. The two streams expand to the lengths in [manifest.json](manifest.json). POSIX pipes let the checker process them without storing a second uncompressed copy. The native replay still requires several GB of memory. The repository includes no 4.49 GB input.

The default downloader requests exactly the first 573,744,648 bytes of MIT's published solution archive. It accepts only the specified HTTP 206 content range. It verifies the range SHA-256, adds a 6,819-byte public remainder from the crossing compression block plus the public interface, and verifies the resulting `.zst` file. The original archive contains 573,753,074 bytes; downloading the entire archive would also disclose the published closing construction. [transport.py](transport.py) handles only the public prefix. The rewritten compressed public solution has SHA-256 `f36de9898f3d371add62c8a4889e2954bc6c174c409fff969e8bdb700e2f7244`. The verifier hashes the exact decompressed bytes it delivers to the kernel. It checks both streams against the pinned manifest before accepting.

`--public-only` accepts independently distributed `split-challenge.ndjson` and `split-solution.ndjson` (optionally `.zst`) in the cache. The authenticated `public-solution.ndjson.zst` built by the range downloader is also accepted. This mode never asks the source for either proof export. It still builds the checker from its pinned source archive and may fetch Rust dependencies. For offline use, preload `con-ron-3f22699b8fd370f97fa9a784f7df7c5decf8e100.tar.gz` in the cache and the locked Rust dependencies in Cargo’s cache.

For provenance, someone who already has the original uncompressed public releases can regenerate both redactions independently. This optional route authenticates both complete upstream files. Run from the project root, with an existing `cache/` directory.

```sh
python3 public/project.py challenge /path/to/challenge.ndjson cache/split-challenge.ndjson
python3 public/project.py solution /path/to/readable-solution.ndjson cache/split-solution.ndjson
python3 verify.py cache --public-only
```

[Upstream solution and independent exports](https://math.mit.edu/~drew/shortgrh/) · [Pinned con-ron checker](https://github.com/leanprover/con-ron/tree/3f22699b8fd370f97fa9a784f7df7c5decf8e100)

The small [checker patch](checker.patch) lets the CLI read a FIFO as well as a regular file, and inspects the prepared solution for extra axiom declarations before checking it. The kernel’s type checking and the comparison logic are untouched. An unauthorized-axiom test exits 1. The ordinary GMW proof authenticates the exact expected public policy and graph. No checked cache receipt or trusted attestation substitutes for rerunning the public phase in the complete verifier.
