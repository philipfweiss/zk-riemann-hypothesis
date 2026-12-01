#!/usr/bin/env python3
"""Run the one-bit proof-of-concept stages with the existing compiler and protocol.

    python3 pipeline.py inspect
    python3 pipeline.py graph graph.json
    python3 pipeline.py prove fresh.gmw
    python3 pipeline.py verify fresh.gmw

These commands operate on the 23-vertex proof-assembly graph. Run
``python3 verify.py ./cache`` to also check the public Lean mathematics.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import claim
from zk import gmw


def inspect(graph, binding):
    statement = json.loads(binding)
    policy = statement["public_policy"]
    instance = gmw.Instance.build(graph, binding)
    print(f"Target: {policy['target']}")
    print(f"Lean proof commit: {policy['lean_proof_commit']}")
    print(f"Mathlib commit: {policy['mathlib_commit']}")
    print(f"Con-ron checker commit: {policy['con_ron_commit']}")
    print("Permitted solution axioms: " + ", ".join(policy["permitted_solution_axioms"]))
    print("Public checked signatures:")
    for item in policy["imports"]:
        print(f"  {item['wrapper']} : {item['type']}")
    print("Assembly grammar: " + statement["term"])
    print("Slots:")
    for name, choices in zip(("outer", "cases", "first", "second"), claim.SLOTS):
        print(f"  {name}: " + " or ".join(choices))
    print("Public legal assemblies:")
    for bits in claim.assignments():
        outer, cases, first, second = [slot[bit] for slot, bit in zip(claim.SLOTS, bits)]
        print(f"  {outer} (({cases} {first}) {second})")
    formula = statement["cnf"]
    print(f"Boolean formula: {formula['variables']} variables, {len(formula['clauses'])} clauses")
    print("CNF literals: " + json.dumps(formula["clauses"]))
    print(f"Graph: {graph['n']} vertices, {len(graph['edges'])} edges")
    print(f"GMW certificate: {instance.rounds:,} rounds, {instance.proof_bytes:,} bytes")
    print("These are both public candidate assemblies; no chosen private witness is shown.")


def write_new(path, data):
    stream = path.open("xb")
    try:
        with stream:
            stream.write(data)
    except OSError:
        path.unlink(missing_ok=True)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("inspect", help="show the pins, grammar, formula and graph counts")
    for command, help_text in (
        ("graph", "export the derived public graph and bound statement"),
        ("prove", "issue a fresh coloring certificate with a private random assembly choice"),
    ):
        subparser = commands.add_parser(command, help=help_text)
        subparser.add_argument("output", type=Path, help="new output path; existing files are preserved")
    verifier = commands.add_parser("verify", help="verify the coloring stage against the local public policy")
    verifier.add_argument("certificate", type=Path)
    args = parser.parse_args()
    graph, binding = claim.inputs()

    if args.command == "inspect":
        inspect(graph, binding)
    elif args.command == "graph":
        public = {
            "graph": graph,
            "binding_hex": binding.hex(),
            "binding_sha256": hashlib.sha256(binding).hexdigest(),
        }
        write_new(args.output, (json.dumps(public, separators=(",", ":")) + "\n").encode("ascii"))
        print(f"Wrote the public graph and bound statement to {args.output}")
    elif args.command == "prove":
        certificate = gmw.issue(graph, claim.coloring(), binding)
        gmw.verify(graph, binding, certificate)
        write_new(args.output, certificate)
        print(f"Wrote and verified a fresh {len(certificate):,}-byte certificate at {args.output}")
        print("The private assembly choice and coloring stay in process memory.")
    else:
        instance = gmw.Instance.build(graph, binding)
        with args.certificate.open("rb") as stream:
            certificate = stream.read(instance.proof_bytes + 1)
        gmw.verify(graph, binding, certificate)
        print(f"Accepted all {instance.rounds:,} coloring challenges.")
        print("Run python3 verify.py ./cache to also kernel-check the public Lean proofs.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(f"Pipeline failed: {exc}")
