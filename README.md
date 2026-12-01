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

## What would it take to hide the whole proof?

I’d need to keep the Lean proof private, encode the computation that checks it, and turn a successful verification into a coloring of the full graph. Then I’d have to commit to that coloring and run enough random edge challenges to convince a verifier.

The verifier would check the connection between the graph and the RH statement. Every lemma and proof-checking step would be covered by the cryptographic argument. Then I could turn up at a number theory seminar, convince the room that I had proved RH, and spend the rest of the afternoon refusing to elaborate.

For one construction covering the full proof checker, the graph has

- **783,912,399,652,065 vertices**
- **1,556,105,901,689,270 edges**
- **24.90 PB** for an edge list using two 8-byte vertex IDs per edge
- **288 days** to write that list once at a sustained 1 GB/s

There’s enough repetition to describe the graph with about **6.82 MB** of data and a generator. Producing the full coloring and its zero-knowledge certificate is still unfinished. The 25 PB figure belongs to the expanded edge list for this construction. Other constructions could have very different sizes.

At $6.95 per TB per 30 days, storing one copy of that edge list for a year would cost about **$2.1 million**, before volume discounts. If anyone wants to fund the full version, I’d be very impressed. We would still have to do the coloring. [Storage pricing](https://www.backblaze.com/cloud-storage/pricing)

<a id="verify-the-claim"></a>

## Try it

Open `index.html` and click **Verify certificate**. It checks all **4,122 rounds** in your browser. You can inspect individual rounds, alter a proof byte, and watch verification fail.

For the live version, run `python3 zk/gmw.py live`. The verifier chooses fresh random edges. The saved certificate uses Fiat–Shamir so you can verify it later, under the random-oracle assumption. [Protocol details](zk/README.md)

To check the public mathematics as well, run the command below on Linux. It downloads about **620 MB** of proof data. Our run with cached inputs took **168 seconds**. [Setup and requirements](public/README.md) · [Run record](RUN.md) · [Credits](third_party/README.md)

```sh
python3 verify.py ./cache
```
