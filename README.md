# A Zero Knowledge Proof of the Riemann Hypothesis (*)

(*) Kind of. This version encodes and hides **one bit of the proof**. So, a very, very small proof of concept. A full version is possible in principle, but the graph I worked out would take **25 petabytes just to write down the edges**. I thought the idea was fun enough to build anyway.

## What is this?

In his 2019 book, Avi Wigderson of the Institute for Advanced Study considers a nice problem. You’ve proved the Riemann hypothesis, and you’d like to convince someone without giving them the proof. Maybe you’re worried they’ll publish it first. Maybe you’re just being difficult.

He explains how to turn the problem into a graph. Your proof gives you a way to color it with three colors so that no two neighboring vertices have the same color. You can then convince someone that you have a coloring without showing them what it is. [Wigderson’s RH example, p. 108](https://www.math.ias.edu/files/Book-online-Aug0619.pdf#page=124)

There’s now a Lean proof of RH, so I tried to build this. I wanted something you could put on GitHub and run on a laptop. [The published Lean proof](https://github.com/lsernau/grh-lean/tree/72fead102f663d5c7a407964a13dc0cf9d977207) · [Independent verification files](https://math.mit.edu/~drew/shortgrh/)

## What is a zero-knowledge proof?

It lets me convince you that I know something without revealing the thing itself.

For the graph, I commit to a color for every vertex before you ask any questions. You pick a random edge, and I reveal the colors at its two ends. They should be different. We repeat, with fresh commitments and a random shuffle of the color names each time.

If I’ve cheated, there’s a bad edge somewhere, and enough random checks will probably find it. The color shuffling means the answers you collect don’t help you reconstruct my coloring. This is the Goldreich–Micali–Wigderson protocol. [Original paper](https://www.wisdom.weizmann.ac.il/~oded/X/gmw1j.pdf)

## Which bit am I hiding?

The Lean argument has two cases, `ρ = 1` and `ρ ≠ 1`. This repo checks both case proofs in public. You can then supply them in either order to finish the proof of classical RH.

I choose one order privately. The graph encodes that choice, and the certificate hides it. That is the one bit.

You could read the public case proofs and finish the argument yourself. I’m keeping the order to myself with **23 vertices, 46 edges, and a 1.72 MB certificate**. [Exactly what is proved](CLAIM.md)

## How does the one-bit version work?

1. **Pin the proof, statement, and kernel.** Start with the published Lean proof, the independent Mathlib statement of RH, and a fixed commit of the con-ron checker. The policy also fixes the input SHA-256 hashes and permits only `propext`, `Quot.sound`, and `Classical.choice` as solution axioms. These are the ordinary axioms used by the upstream proof. [Exact pins](public/manifest.json)

2. **Check the public mathematics.** The checker verifies the two case proofs, the functions that combine them in either order, and the implication to Mathlib’s `RiemannHypothesis`. The verifier receives the bodies of these public proofs and checks them.

3. **Encode the last step as Boolean choices.** There are four slots in the final proof term. Each slot has two options, giving sixteen possible terms. Exactly two type-check. The compiler expresses the valid choices as seven Boolean clauses. This is where my remaining one bit lives. You can inspect the types, slots, clauses, and counts with `python3 pipeline.py inspect`.

4. **Reduce the clauses to graph coloring.** Give the graph a triangle whose three colors stand for true, false, and a third base color. Give each Boolean variable a vertex and a complement vertex, connected so they must take opposite truth values. Add small clause gadgets whose edges enforce the clauses. This standard reduction from 3-SAT to 3-coloring produces our 23 vertices and 46 edges. A Lean theorem checks that every proper coloring of this exact graph decodes to a valid proof assembly. [Graph construction](graph/reduction.py) · [Lean check](independent/Graph.lean)

5. **Construct the private coloring.** The prover randomly chooses one of the two valid terms and extends its Boolean choices to a coloring of the graph. The graph itself depends only on public information. The chosen term and coloring stay private.

6. **Commit, then challenge.** For each round, the prover secretly permutes the color names, salts the vertex labels, and commits to them with a Merkle tree. In live mode the verifier then chooses a uniformly random edge. The prover opens just its two endpoint colors and their Merkle paths. The verifier checks that both openings match the commitment and that the two colors differ.

7. **Repeat and check the result.** The demo uses 4,122 rounds. The saved certificate uses Fiat–Shamir to derive the edge challenges from the public statement and all the commitment roots, so anyone can verify the file later. That version uses the programmable random-oracle model. The complete `verify.py` command accepts only after both the coloring checks and the public mathematical checks pass. The browser demo checks the coloring stage.

```mermaid
flowchart TD
    A["Pinned RH statement and public proofs"] --> B["Kernel checks public lemmas"]
    B --> C["Proof choices become seven clauses"]
    C --> D["Public graph with 23 vertices"]
    E["One private bit"] --> F["Private coloring and commitments"]
    D --> F
    D --> G["Verifier chooses edge challenges"]
    F --> G
    G --> H["Open two colors and Merkle paths"]
    H --> I["Check all 4,122 rounds"]
    B --> I
```

The diagram shows the live protocol. For the saved file, the challenges are derived from the full vector of commitment roots using Fiat–Shamir.

| Stage | Code |
| --- | --- |
| Public Lean export preparation and kernel check | [public/project.py](public/project.py), [public/verify.py](public/verify.py) |
| Typed proof choices and Boolean clauses | [claim.py](claim.py) |
| Clauses to graph, and witness to coloring | [graph/reduction.py](graph/reduction.py) |
| Commitments, edge challenges, openings, and verification | [zk/gmw.py](zk/gmw.py) |
| Runnable construction walkthrough | [pipeline.py](pipeline.py) |
| Independent certificate verifier | [independent/verify.mjs](independent/verify.mjs) |

## What would it take to hide the whole proof?

The ambitious version lets me turn up at a number theory seminar, convince the room that I have proved RH, and spend the rest of the afternoon refusing to elaborate. Here is the construction behind the large graph in this repo.

1. **Put the complete proof checker in a fixed program.** The full construction uses con-ron inside a pinned RV64 SP1 guest. The program reads the complete Lean exports, checks their hashes and declarations, checks the permitted axioms, and records success for the independently specified RH statement.

2. **Prove that program ran successfully.** Produce a recursive SP1 proof of the entire checking execution. This is substantial proving work, and the full RH receipt and recursive witness remain unfinished.

3. **Take the recursive verifier’s arithmetic circuit.** Use SP1’s pinned production Groth16 wrap-verification circuit. Fix its public inputs to the checker program key, the journal identifying the Lean inputs, a successful exit, and the SP1 recursion key. The circuit has 15,972,262 rank-one constraints. Each constraint says that one linear combination of field wires, multiplied by another, equals a third.

4. **Compile arithmetic to Boolean gates.** Represent each field wire with 254 bits, enforce canonical field values, and expand modular addition, multiplication, and equality into Boolean gates.

5. **Compile the gates to clauses, then to a graph.** Encode each gate’s truth table as Boolean clauses and replace those clauses with three-color gadgets. Shared wires keep shared vertex names across all constraint rows. This produces the full graph whose edges the modules in [full/](full/README.md) can generate.

6. **Produce the coloring and run the protocol.** A satisfying recursive witness supplies the field values. Those values determine the Boolean wires and a proper coloring of the whole graph. Keep that coloring private, commit to it, and run enough random edge challenges to establish the coloring claim.

This construction uses a recursive proof verifier, so its connection to a successful Lean execution relies on SP1’s computational soundness as well as the pinned checker. The one-bit certificate already included in this repo was generated and checked. The full recursive witness, coloring, and certificate are still outstanding.

The resulting graph has

- **783,912,399,652,065 vertices**
- **1,556,105,901,689,270 edges**
- **24.90 PB** for an edge list using two 8-byte vertex IDs per edge
- **288 days** to write that list once at a sustained 1 GB/s

There’s enough repetition to describe the graph with about **6.82 MB** of data and a generator. The repo includes all the compact row data, grouped into a ZIP, so you can pick an arbitrary row and generate some of its actual graph edges.

```sh
python3 full/graph_slice.py row 1234567 --start 64 --limit 4 \
    --packs full/graph/rowpacks/packs.zip
```

The 25 PB figure belongs to the expanded edge list for this construction. Other constructions could have very different sizes. At $6.95 per TB per 30 days, storing one copy of that list for a year would cost about **$2.1 million**, before volume discounts. If anyone wants to fund the full version, I’d be very impressed. We would still have to do the coloring. [Storage pricing](https://www.backblaze.com/cloud-storage/pricing)

<a id="verify-the-claim"></a>

## Try it

Open `index.html` and click **Verify certificate**. It checks all **4,122 rounds** in your browser. You can inspect individual rounds, alter a proof byte, and watch verification fail.

To inspect the small graph construction, export it, and issue a fresh certificate, run

```sh
python3 pipeline.py inspect
python3 pipeline.py graph /tmp/rh-graph.json
python3 pipeline.py prove /tmp/rh-fresh.gmw
python3 pipeline.py verify /tmp/rh-fresh.gmw
```

The graph and certificate output paths must be new files. For the live version, run `python3 zk/gmw.py live`. The verifier chooses fresh random edges. The saved certificate uses Fiat–Shamir so you can verify it later, under the random-oracle assumption. [Protocol details](zk/README.md)

To check the public mathematics as well, run the command below on Linux. It downloads about **620 MB** of proof data. Our run with cached inputs took **168 seconds**. [Setup and requirements](public/README.md) · [Run record](RUN.md) · [Credits](third_party/README.md)

```sh
python3 verify.py ./cache
```
