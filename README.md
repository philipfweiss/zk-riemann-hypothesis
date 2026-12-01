# A Zero Knowledge Proof of the Riemann Hypothesis (*)

(*) Kind of. This version encodes and hides **one bit of the proof**. So, a very, very small proof of concept. The full graph I worked out would take **25 petabytes just to write down the edges**. I thought the idea was fun enough to build anyway.

## About those 25 petabytes

One construction for the full proof checker gives about **784 trillion vertices** and **1.56 quadrillion edges**.

- Writing every edge as two 8-byte vertex IDs takes **24.90 PB**.
- At a sustained **1 GB/s**, writing it once takes **288 days**.
- Keeping one copy online for a year would cost about **$2.1 million** at $6.95 per TB per 30 days, before volume discounts. [Storage pricing](https://www.backblaze.com/cloud-storage/pricing)

There’s enough repetition to describe the graph with about **6.82 MB** of data and a generator. That part is in this repo. Producing its full coloring and zero-knowledge certificate is still unfinished. If someone gets the whole thing working, I’d be very impressed.

## What is this?

In his 2019 book, Avi Wigderson of the Institute for Advanced Study describes how you could convince someone you’ve proved the Riemann hypothesis without showing them the proof. Turn it into a graph, then prove you can color that graph with three colors without revealing the coloring. [Wigderson’s example, p. 108](https://www.math.ias.edu/files/Book-online-Aug0619.pdf#page=124)

There’s now a Lean proof of RH, so I wanted to try this. [The Lean proof](https://github.com/lsernau/grh-lean/tree/72fead102f663d5c7a407964a13dc0cf9d977207)

## Which bit am I hiding?

The Lean argument has two cases. Both case proofs are public and checked. I can supply them in either order to finish the argument, and the certificate hides which order I chose.

You could read the public proofs and finish it yourself. I’m keeping my choice to myself with **23 vertices, 46 edges, and a 1.72 MB certificate**.

The verifier checks randomly challenged edges while the prover keeps reshuffling and committing to the colors. This is the Goldreich–Micali–Wigderson protocol. [How it works, with the algorithms, diagram, and runnable modules](howitworks.md) · [Exact claim](CLAIM.md)

<a id="verify-the-claim"></a>

## Try it

Open `index.html` and click **Verify certificate**. Alter a proof byte and watch it fail. The browser checks the coloring stage. To check the public mathematics too, run

```sh
python3 verify.py ./cache
```

[Setup](public/README.md) · [Run record](RUN.md) · [Credits](third_party/README.md)
