"""A public reduction from a fragment of Lean 4 to graph 3-coloring.

The fragment consists of existentially quantified Booleans followed by a
3-CNF expression equated to true. The witness grammar is exactly a tuple of
Boolean literals ending in rfl (or just rfl for zero binders). Each satisfying
assignment gives a Lean term because Bool operations reduce in the kernel.
The public graph depends only on the statement. No Lean parser or general
Lean kernel is embedded in this module.
"""

from dataclasses import dataclass
from itertools import permutations


def _formula_parts(formula):
    if not isinstance(formula, dict) or set(formula) != {"variables", "clauses"}:
        raise ValueError("expected an object with the fields 'variables' and 'clauses'")
    count = formula["variables"]
    if type(count) is not int or count < 0:
        raise ValueError("variables must be a nonnegative integer")
    clauses = formula["clauses"]
    if not isinstance(clauses, (list, tuple)):
        raise ValueError("clauses must be an array")
    for clause in clauses:
        if not isinstance(clause, (list, tuple)) or len(clause) > 3:
            raise ValueError("each clause must contain zero to three literals")
        if any(type(lit) is not int or not 1 <= abs(lit) <= count for lit in clause):
            raise ValueError("each literal must be a nonzero signed variable index in range")
    return count, tuple(tuple(clause) for clause in clauses)


def lean_statement(formula):
    """Return the exact Lean type represented by a public formula."""
    count, clauses = _formula_parts(formula)
    terms = []
    for clause in clauses:
        literals = [f"x{lit}" if lit > 0 else f"(!x{-lit})" for lit in clause]
        terms.append("(" + " || ".join(literals) + ")" if literals else "false")
    body = "(" + (" && ".join(terms) if terms else "true") + ") = true"
    if count == 0:
        return body
    binders = " ".join(f"x{i}" for i in range(1, count + 1))
    return f"∃ {binders} : Bool, {body}"


def _parse_proof(count, proof_term):
    if not isinstance(proof_term, str):
        raise ValueError("expected a Lean proof term as text")
    term = proof_term.strip()
    if count == 0 and term == "rfl":
        return ()
    if not (term.startswith("⟨") and term.endswith("⟩") and count > 0):
        raise ValueError("expected a tuple of Bool literals ending in rfl")
    parts = [part.strip() for part in term[1:-1].split(",")]
    if len(parts) != count + 1 or parts[-1] != "rfl":
        raise ValueError(f"expected {count} Bool literals followed by rfl")
    if any(part not in ("true", "false") for part in parts[:-1]):
        raise ValueError("each witness must be a Bool literal")
    return tuple(part == "true" for part in parts[:-1])


def _proof_text(assignment):
    if not assignment:
        return "rfl"
    return "⟨" + ", ".join(["true" if v else "false" for v in assignment] + ["rfl"]) + "⟩"


def _checked_assignment(count, clauses, proof_term):
    assignment = _parse_proof(count, proof_term)
    for i, clause in enumerate(clauses, 1):
        if not any(assignment[abs(lit) - 1] == (lit > 0) for lit in clause):
            raise ValueError(f"the witness makes clause {i} false")
    return assignment


def lean_declaration(formula, proof_term):
    """Emit a complete standalone Lean file, using a checked tuple witness."""
    assignment = _checked_assignment(*_formula_parts(formula), proof_term)
    return f"theorem demo : {lean_statement(formula)} :=\n  {_proof_text(assignment)}\n"


# The palette vertices are always 0 (false), 1 (true), and 2 (base).
_FALSE, _TRUE, _BASE = range(3)


@dataclass(frozen=True)
class _Gate:
    x: int
    y: int
    out: int
    a: int
    b: int


class _GraphBuilder:
    def __init__(self, variables):
        self.n = 3 + 2 * variables
        self.edges = {(_FALSE, _TRUE), (_FALSE, _BASE), (_TRUE, _BASE)}
        self.gates = []
        for i in range(1, variables + 1):
            pos, neg = self.literal(i), self.literal(-i)
            self.join(pos, neg)
            self.join(pos, _BASE)
            self.join(neg, _BASE)

    @staticmethod
    def literal(lit):
        return 3 + 2 * (abs(lit) - 1) + int(lit < 0)

    def vertex(self):
        v = self.n
        self.n += 1
        return v

    def join(self, x, y):
        self.edges.add((min(x, y), max(x, y)))

    def gate(self, x, y, out):
        # Triangle (a,b,out), plus x--a and y--b. If x=y then a,b
        # exhaust the other two colors and force out=x. If x!=y, each
        # output color is possible by ordering the other two colors on a,b.
        a, b = self.vertex(), self.vertex()
        self.join(a, b)
        self.join(a, out)
        self.join(b, out)
        self.join(x, a)
        self.join(y, b)
        self.gates.append(_Gate(x, y, out, a, b))


def _build(count, clauses):
    graph = _GraphBuilder(count)
    for clause in clauses:
        vertices = [graph.literal(lit) for lit in clause]
        if len(vertices) == 0:
            # An empty disjunction is false. This fourth palette neighbor is
            # uncolorable in all three colors.
            impossible = graph.vertex()
            for palette in (_FALSE, _TRUE, _BASE):
                graph.join(impossible, palette)
        elif len(vertices) == 1:
            graph.join(vertices[0], _FALSE)
        elif len(vertices) == 2:
            graph.gate(*vertices, _TRUE)
        else:
            x, y, z = vertices
            middle = graph.vertex()
            graph.gate(x, y, middle)
            graph.gate(middle, z, _TRUE)
    return graph


def graph_for(formula):
    """Return (vertex count, sorted tuple of undirected edges) using only public input."""
    graph = _build(*_formula_parts(formula))
    return graph.n, tuple(sorted(graph.edges))


def coloring_for(formula, proof_term):
    """Extend a private Lean witness into a proper color for every graph vertex."""
    count, clauses = _formula_parts(formula)
    assignment = _checked_assignment(count, clauses, proof_term)
    graph = _build(count, clauses)
    colors = [-1] * graph.n
    colors[:3] = [_FALSE, _TRUE, _BASE]
    for i, value in enumerate(assignment, 1):
        colors[graph.literal(i)] = int(value)
        colors[graph.literal(-i)] = int(not value)
    for gate in graph.gates:
        x, y = colors[gate.x], colors[gate.y]
        if gate.out != _TRUE:
            colors[gate.out] = int(bool(x or y))
        output = colors[gate.out]
        remaining = tuple(c for c in range(3) if c != output)
        colors[gate.a], colors[gate.b] = next(
            (a, b) for a, b in permutations(remaining) if a != x and b != y
        )
    return tuple(colors)


def proof_from_coloring(formula, colors):
    """Decode any proper coloring, including one with globally permuted colors."""
    count, clauses = _formula_parts(formula)
    graph = _build(count, clauses)
    if len(colors) != graph.n or any(type(c) is not int or c not in (0, 1, 2) for c in colors):
        raise ValueError("expected one integer from 0 through 2 per vertex")
    if any(colors[u] == colors[v] for u, v in graph.edges):
        raise ValueError("the coloring is improper")
    return _proof_text([colors[graph.literal(i)] == colors[_TRUE] for i in range(1, count + 1)])
