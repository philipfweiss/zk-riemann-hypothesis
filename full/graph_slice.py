#!/usr/bin/env python3
"""Emit a window of an RH graph block, with the full generator's vertex IDs.

Offsets are zero-based within one block. Work is linear in the number of
preceding edges. Output stops at the end of the block if fewer than --limit
edges remain. A start past the final edge returns an error and no output.

Quick start: python3 graph_slice.py row 0 --start 64 --limit 20
Other row:   python3 graph_slice.py row 1234567 --packs ./packs --limit 4
"""

import argparse
import itertools
import json
from pathlib import Path

from graph.color_graph import Graph, P, PALETTE, POLICY, PUBLIC, public_pins

DIRECTORY = Path(__file__).resolve().parent / "graph"
INSTANCE = json.loads((DIRECTORY / "instance.json").read_text())
WIRES = INSTANCE["field_wires"]
ROWS = INSTANCE["rank_one_constraints"]
SAMPLES = (0, 1, 3346319, ROWS - 1)


def load_row(index, filename, packs, base_url):
    # Bundled originals give the quick-start examples a zero-download path.
    # Each other row comes from one hash-pinned pack, unless the caller
    # explicitly provides its own native extractor output with --row-file.
    if filename is None and packs is None and base_url is None and index in SAMPLES:
        filename = DIRECTORY / "sample" / f"row-{index}.ndjson"
    if filename is None:
        from graph.rowpacks.reader import load_row as load_packed_row
        header, row = load_packed_row(index, packs=packs, base_url=base_url)
    else:
        with filename.open(encoding="utf-8") as stream:
            header = json.loads(stream.readline())
            row = json.loads(stream.readline())
            if any(line.strip() for line in stream):
                raise ValueError("expected just the circuit header and one row")
    expected = {"kind": "sp1-v6.1.0-wrap", "p": str(P),
                "public": PUBLIC, "wires": WIRES, "rows": ROWS}
    if not isinstance(header, dict) or any(header.get(k) != v for k, v in expected.items()):
        raise ValueError("row header differs from the production circuit")
    if not isinstance(row, dict) or type(row.get("i")) is not int or row["i"] != index:
        raise ValueError(f"expected row {index}")
    # Validate all terms before returning any edge, including terms a short
    # requested slice might never reach.
    for side in ("L", "R", "O"):
        if not isinstance(row.get(side), list):
            raise ValueError(f"invalid row side {side}")
        for term in row[side]:
            if not isinstance(term, dict):
                raise ValueError("invalid term")
            wire, coeff = term.get("w"), term.get("c")
            if type(wire) is not int or not 0 <= wire < WIRES:
                raise ValueError("wire index out of bounds")
            if not isinstance(coeff, str) or not coeff.isascii() or not coeff.isdecimal() or int(coeff) >= P:
                raise ValueError("coefficient out of bounds")
    return row


class WindowComplete(Exception):
    """Interrupt the public emitter as soon as enough edges are available."""


def edge_window(kind, index=None, start=0, limit=20, row_file=None, packs=None, base_url=None):
    if start < 0 or limit <= 0:
        raise ValueError("start must be nonnegative and limit must be positive")
    edges = []
    seen = 0

    def collect(edge):
        nonlocal seen
        if seen >= start:
            edges.append(edge)
        seen += 1
        if len(edges) == limit:
            raise WindowComplete

    try:
        if kind == "palette":
            for edge in itertools.combinations(PALETTE, 2):
                collect(list(edge))
        elif kind == "wire":
            if not 0 <= index < WIRES:
                raise ValueError(f"wire index must be between 0 and {WIRES - 1}")
            pins = public_pins((POLICY / "journal.bin").read_bytes())
            g = Graph(f"wire{index}", None, collect)
            g.wire_block(index, P, pins[index] if index < len(pins) else None)
        elif kind == "row":
            if not 0 <= index < ROWS:
                raise ValueError(f"row index must be between 0 and {ROWS - 1}")
            g = Graph(f"row{index}", None, collect)
            g.row(load_row(index, row_file, packs, base_url), P)
        else:
            raise ValueError(f"unknown block {kind}")
    except WindowComplete:
        pass
    if not edges:
        raise ValueError(f"start {start} is outside this {seen}-edge block")
    return edges


def write_edges(edges, output):
    if output == "json":
        print(json.dumps(edges, separators=(",", ":")))
    elif output == "dot":
        print("graph RH {")
        for a, b in edges:
            print(f"  {json.dumps(a)} -- {json.dumps(b)};")
        print("}")
    elif output == "tsv":
        for edge in edges:
            print(*edge, sep="\t")
    else:
        for edge in edges:
            print(json.dumps(edge, separators=(",", ":")))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--start", type=int, default=0, help="first edge offset (default 0)")
    shared.add_argument("--limit", type=int, default=20, help="maximum number of edges (default 20)")
    shared.add_argument("--format", choices=("ndjson", "json", "tsv", "dot"), default="ndjson",
                        help="output format (default: one JSON edge per line)")
    sub = parser.add_subparsers(dest="kind", required=True)
    sub.add_parser("palette", parents=[shared], help="global three-color palette")
    wire = sub.add_parser("wire", parents=[shared], help=f"field wire 0 through {WIRES-1}")
    wire.add_argument("index", type=int)
    row = sub.add_parser("row", parents=[shared], help=f"bundled rows: {', '.join(map(str, SAMPLES))}")
    row.add_argument("index", type=int)
    source = row.add_mutually_exclusive_group()
    source.add_argument("--packs", type=Path, help="directory or ZIP containing hash-pinned row packs")
    source.add_argument("--base-url", help="base URL of those packs; fetches one pack")
    source.add_argument("--row-file", type=Path,
                     help="header and one row emitted by rhgraph -row on the pinned circuit; "
                          "caller is responsible for this file's provenance")
    args = parser.parse_args()
    try:
        edges = edge_window(args.kind, getattr(args, "index", None), args.start,
                            args.limit, getattr(args, "row_file", None), getattr(args, "packs", None),
                            getattr(args, "base_url", None))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    write_edges(edges, args.format)


if __name__ == "__main__":
    main()
