# Inspect the full-proof graph

This is the graph behind the README's 25 PB edge-list figure. Its compact row data and the original deterministic edge generator are included here. Pick any of the 15,972,262 arithmetic rows and generate a small window of its graph edges. Python 3.11+ and the standard library are enough.

```sh
python3 full/graph_slice.py row 1234567 --start 64 --limit 4 \
    --packs full/graph/rowpacks/packs.zip
python3 full/graph_slice.py wire 123 --limit 8
python3 full/graph_slice.py palette
```

Run these commands from the repository root. `--start` is an edge offset within one block. The generator streams preceding edges, so a large offset costs more work. Vertex names are globally stable. Wire vertices shared by two rows keep the same name in both blocks.

## What is encoded

The public circuit is SP1's production wrap-verification R1CS. Its arithmetic constraints verify a recursive proof of the pinned RH checker execution. A Boolean circuit encodes canonical field residues and modular arithmetic for each R1CS row. Truth-table clauses encode the Boolean gates, and three-color gadgets encode those clauses. All rows share their field-wire literals and the same three palette vertices.

A proper coloring therefore supplies a satisfying assignment for the pinned recursive-verifier constraints. Interpreting that assignment as a successful Lean checking execution relies on SP1's computational soundness and the pinned checker program. This construction goes through a recursive proof verifier.

The public inputs bind the checker program key, SHA-256 of its success journal, exit code zero, and SP1's recursion verification-key root. The proof nonce is existential. The journal identifies both original Lean exports. The pinned checker enforces the independently specified RH target. The original complete checker permits only `propext`, `Classical.choice`, and `Quot.sound` as solution axioms.

| Pinned object | Identity |
| --- | --- |
| RH proof source | `lsernau/grh-lean` at `72fead102f663d5c7a407964a13dc0cf9d977207` |
| Mathlib | `56a005855ea17e0b0958f73ec801ae140b0a1679`, Lean 4.35.0 |
| Con-ron | `3f22699b8fd370f97fa9a784f7df7c5decf8e100` |
| Original challenge SHA-256 | `20eb99a04b40f6afe1b44931e7ee82b15208542517dc588ace9634acffc41694` |
| Original complete solution SHA-256 | `baf221c81749bf4bcbd6cd56238adfb4e8e780c38ef92d6a7ab458d57df36fc1` |
| SP1 | SDK v6.10.0, production circuit v6.1.0 |
| Original R1CS SHA-256 | `d6a66be2702206e2b1a20bebf7096142864feac9e399a309e5e6e00353264cbc` |
| Checker RV64 ELF SHA-256 | `32229e2f14dba0ab474ad791d26229d9d10ac182585033ee3b2d4bfb9698c6cc` |
| Checker program key | `0x00309ef40b7f16695cb35598b3567af4d02fc6ebd3834426305d6e1c8953b371` |
| Success journal SHA-256 | `e8c5e93482ae911d4193c53333fe2ced99bf9025bd5eb19af80fa9a71bd333ac` |

[SP1 source](https://github.com/succinctlabs/sp1/tree/v6.10.0) · [Original Lean exports and independent checks](https://math.mit.edu/~drew/shortgrh/)

## Files and checks

`graph/rowpacks/reader.py` reconstructs a requested R1CS row from the shared shape dictionary and one shard in `packs.zip`. It checks the manifest's pinned SHA-256, the shape dictionary, and the selected shard. Each shard has its own size and SHA-256 in the manifest. The ZIP just groups 244 original `.gz` shards into one convenient file.

The packed representation expands to exactly the original ordered row stream. An earlier whole-stream comparison against the original 2,437,991,441-byte R1CS produced SHA-256 `e1ba1e11f0d5c20ff80c254b497f68b414fe88ca16dcf406e248fb8a0bdca72d`. The reconstruction includes coefficients, repeated wires, term order, and global wire IDs. These source files and compressed shards have been copied without changes.

`graph/color_graph.py` constructs the graph edges. `graph/instance.json` records the fixed public inputs, and `graph/census/results.json` records 783,912,399,652,065 vertices and 1,556,105,901,689,270 distinct undirected edges. The four bundled sample rows also work without `--packs`.

The complete coloring and a zero-knowledge certificate for this graph remain unfinished. The small issued certificate in `../example/rh.gmw` belongs to the one-bit graph described in the main README. Generating a slice of this graph establishes its public topology.
