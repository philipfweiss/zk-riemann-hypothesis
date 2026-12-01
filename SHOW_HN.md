# Show HN: A zero-knowledge coloring proof of RH, with public Lean lemmas

Avi Wigderson asks what you’d do if you had a proof of the Riemann hypothesis and wanted to convince someone without showing it to them. Turn the theorem into a graph and prove you can three-color it.

I tried a version small enough to run on a laptop. The catch is explicit. Both analytic case proofs are public, and the verifier has to check them. The private part is how I assembled them into a Lean term proving classical RH. There are exactly two possible orders. Once you’ve checked the public lemmas, you can derive RH yourself in either order without the certificate. The certificate doesn’t tell you which I chose.

That leaves a graph with 23 vertices and 46 edges. In each round I randomly rename its colors, commit to the result, and open the endpoints of one challenged edge. The offline page lets you verify the 1.72 MB certificate, click through all 4,122 challenges, and try changing an opening. Its challenge sequence comes from Fiat–Shamir so anyone can verify the file. The repo also runs the live version with an independent verifier choosing fresh edges.

The full verifier checks the public Lean proofs against the separately published Mathlib challenge. You can download the public data without fetching the final block of the original proof.
