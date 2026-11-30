#!/usr/bin/env python3
"""make_answer.py GRAPH_FILE d k RECORD OUT.lean [--shadow]

Writes a Lean answer to the problem dd_<d>_<k>_gt_<RECORD> of the goal degree-diameter from a graph file (one line
per vertex: its neighbours). The graph is checked first, from every vertex, by this script's own breadth-first
search, and the script refuses unless the graph has MORE than RECORD vertices, maximum degree at most d and
diameter at most k.

The answer: the graph as a list of lists; one lemma for each stretch of 32 vertices saying that each of them passes
`DegDiam.ok`, by kernel evaluation; the stretches put together; then the goal's `bridge`.

With --shadow the file imports only DegDiam.Defs and stops before the bridge: that part needs no Mathlib, so it
can be checked on this machine."""
import sys
from collections import deque

args = [x for x in sys.argv[1:] if x != "--shadow"]; shadow = "--shadow" in sys.argv
path, d, k, record, out = args[0], int(args[1]), int(args[2]), int(args[3]), args[4]
adj = [[int(t) for t in line.split()] for line in open(path, encoding="utf-8").read().split("\n") if line.strip()]
n = len(adj)
assert n > record, "the graph has %d vertices, the record is %d" % (n, record)
for u, row in enumerate(adj):
    assert u not in row and len(set(row)) == len(row) and len(row) <= d, "vertex %d: loop, repeat or degree" % u
    assert all(0 <= v < n and u in adj[v] for v in row), "vertex %d: an edge in one direction only" % u
for s in range(n):
    dist = [-1] * n; dist[s] = 0; q = deque([s])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if dist[v] < 0: dist[v] = dist[u] + 1; q.append(v)
    assert min(dist) >= 0 and max(dist) <= k, "from vertex %d something is further than %d" % (s, k)

pid = "dd_%d_%d_gt_%d" % (d, k, record)
ns = "DegDiam.Graph_%d_%d_%d" % (d, k, n)
STRETCH = 32
m = (n + STRETCH - 1) // STRETCH
rows = ",\n   ".join("[" + ", ".join(str(v) for v in sorted(row)) + "]" for row in adj)
L = []
L.append("import DegDiam.Defs" if shadow else "import DegDiam.Statements\nimport Proofs.bridge")
L.append("")
L.append("/-! A graph on %d vertices with no vertex of more than %d neighbours and every two vertices within %d steps." % (n, d, k))
L.append("Vertex u is entry u of the list. Each lemma `c<i>` checks 32 vertices by kernel evaluation. -/")
L.append("")
L.append("namespace %s" % ns)
L.append("")
L.append("set_option maxRecDepth 100000 in")
L.append("def g : List (List Nat) :=\n  [%s]" % rows)
L.append("")
for i in range(m):
    L.append("theorem c%d : (List.range' %d %d).all (DegDiam.ok g %d %d) = true := by decide +kernel" % (i, STRETCH * i, min(STRETCH, n - STRETCH * i), d, k))
L.append("")
L.append("theorem len : g.length = %d := by decide +kernel" % n)
L.append("")
L.append("theorem all_pass (u : Nat) (hu : u < g.length) : DegDiam.ok g %d %d u = true := by" % (d, k))
L.append("  rw [len] at hu")
for i in range(m):
    L.append("  %sif h%d : u < %d then exact DegDiam.ok_of_range c%d u (by omega) (by omega)" % ("" if i == 0 else "else ", i, min(n, STRETCH * (i + 1)), i))
L.append("  else omega")
L.append("")
L.append("end %s" % ns)
if not shadow:
    L.append("")
    L.append("theorem DegDiam.%s : DegDiam.%s.Statement :=" % (pid, pid))
    L.append("  ⟨%d, by decide, %s.len ▸ DegDiam.bridge %s.g %d %d %s.all_pass⟩" % (n, ns, ns, d, k, ns))
text = "\n".join(L) + "\n"
open(out, "w", encoding="utf-8").write(text)
print("wrote %s: %d vertices, %d lemmas, %d bytes (limit 262144)" % (out, n, m, len(text.encode())))
assert len(text.encode()) <= 262144
