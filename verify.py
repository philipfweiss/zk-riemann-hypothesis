#!/usr/bin/env python3
"""Verify the coloring certificate and kernel-check every public Lean premise."""
import argparse
from pathlib import Path
import subprocess
import sys
import claim
from zk import gmw

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path, help='download/build cache or directory with projected public exports')
    parser.add_argument('--public-only', action='store_true', help='require projected inputs; do not read the upstream proof body')
    parser.add_argument('--certificate', type=Path, default=ROOT/'example/rh.gmw')
    args = parser.parse_args()
    graph, binding = claim.inputs()
    instance = gmw.Instance.build(graph, binding)
    with args.certificate.open('rb') as stream:
        proof = stream.read(instance.proof_bytes + 1)
    gmw.verify(graph, binding, proof)
    print(f'Coloring certificate accepted ({instance.rounds:,} rounds). Checking the public Lean premises.', flush=True)
    command = [sys.executable, str(ROOT/'public/verify.py'), str(args.cache.resolve())]
    if args.public_only:
        command.append('--public-only')
    subprocess.run(command, check=True)
    print('ACCEPT: public Lean premises and private proof assembly jointly establish Mathlib RiemannHypothesis.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f'Verification failed: {exc}')
