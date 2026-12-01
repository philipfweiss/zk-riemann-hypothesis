# Offline coloring verifier

Open `../index.html` and click **Verify certificate**. All 4,122 challenges and both Merkle openings per round are verified with the browser’s built-in SHA-256. Select a verified round to see its actual challenged edge and the two permuted colors disclosed in its transcript. The other vertices have a neutral fill. Each round uses an independent color permutation.

**Alter one proof byte** flips a bit in the first opening’s salt. Verify again to observe rejection. **Restore original proof** restores the issued certificate. The browser checks the coloring part of the proof; the Python end-to-end command in the main README also checks the public mathematical derivations.

`python3 browser/build.py` rebuilds the standalone HTML deterministically from the public graph, pinned statement and issued certificate. `node browser/test_webcrypto.mjs` exercises the same browser verifier using Node’s Web Crypto implementation. No external browser scripts, fonts or network requests are required.
