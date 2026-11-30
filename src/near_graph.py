#!/usr/bin/env python3
"""near_graph.py GROUPFILE r d k BESTFILE [--write OUT]

Turns a near miss that ddlift saved (BESTFILE: one line "slot partner voltage" for each slot) back into the graph
and says how it misses: the degrees, and every pair of vertices further apart than k, with how the pairs overlap.
Vertex (i, x), orbit i and group element x, is number i * g + x. A slot s = i * d + q paired with slot p = j * d + q'
and carrying the element v joins (i, x) to (j, x * v) for every x; a slot paired with itself joins (i, x) to
(i, x * v), and is unused when v is the identity. Nothing here is shared with the search."""
import sys
from collections import Counter

gf, r, d, k, bf = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
t = open(gf).read().split(); g = int(t[0]); mul = [[int(t[1 + a * g + b]) for b in range(g)] for a in range(g)]
slots = [tuple(int(x) for x in l.split()) for l in open(bf).read().strip().split("\n")]
assert len(slots) == r * d
n = r * g; adj = [set() for _ in range(n)]
for s, p, v in slots:
    i, j = s // d, p // d
    if s == p and v == 0: continue
    for x in range(g):
        a, b = i * g + x, j * g + mul[x][v]
        if a != b: adj[a].add(b); adj[b].add(a)
far = []
for s in range(n):
    dist = [-1] * n; dist[s] = 0; q = [s]
    for u in q:
        for w in adj[u]:
            if dist[w] < 0: dist[w] = dist[u] + 1; q.append(w)
    far += [(s, w, dist[w]) for w in range(s + 1, n) if dist[w] < 0 or dist[w] > k]
deg = Counter(len(a) for a in adj)
ends = Counter(v for a, b, _ in far for v in (a, b))
print("%d vertices, %d edges, degrees %s" % (n, sum(len(a) for a in adj) // 2, dict(sorted(deg.items()))))
print("pairs further apart than %d: %d: %s" % (k, len(far), [(a, b, "apart %s" % (dd if dd >= 0 else "not joined")) for a, b, dd in far]))
print("vertices in more than one such pair: %d; the pairs are disjoint: %s; orbits of the ends: %s" % (
    sum(1 for c in ends.values() if c > 1), all(c == 1 for c in ends.values()), sorted(Counter(v // g for v in ends).items())))
print("degrees of the ends:", sorted(Counter(len(adj[v]) for v in ends).items()), "| are the ends of a pair adjacent to a common vertex's neighbour: skipped")
if "--write" in sys.argv:
    open(sys.argv[sys.argv.index("--write") + 1], "w").write("\n".join(" ".join(map(str, sorted(a))) for a in adj) + "\n")
