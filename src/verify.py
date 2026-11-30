#!/usr/bin/env python3
"""verify.py FILE d k

Independent check of a graph found by the search. FILE has one line per vertex: the neighbours of that vertex.
Checks: no loop, no repeated neighbour, every edge present in both directions, every degree at most d, and from
EVERY vertex every other vertex within k steps (plain breadth-first search; shares no code with the search).
Prints the number of vertices and edges, the degree sequence in short, the diameter found, and OK or FAILS."""
import sys
from collections import Counter, deque

path, d, k = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
adj = [[int(t) for t in line.split()] for line in open(path, encoding="utf-8").read().split("\n") if line.strip() != "" or False]
n = len(adj)
bad = []
for u, row in enumerate(adj):
    if u in row: bad.append("loop at %d" % u)
    if len(set(row)) != len(row): bad.append("repeated neighbour at %d" % u)
    if len(row) > d: bad.append("degree %d at %d" % (len(row), u))
    for v in row:
        if not (0 <= v < n): bad.append("neighbour %d of %d is no vertex" % (v, u))
        elif u not in adj[v]: bad.append("edge %d-%d in one direction only" % (u, v))
diam = 0
if not bad:
    for s in range(n):
        dist = [-1] * n; dist[s] = 0; q = deque([s])
        while q:
            u = q.popleft()
            for v in adj[u]:
                if dist[v] < 0: dist[v] = dist[u] + 1; q.append(v)
        if min(dist) < 0: bad.append("not connected from %d" % s); break
        diam = max(diam, max(dist))
    if diam > k: bad.append("diameter %d" % diam)
print("vertices %d, edges %d, degrees %s, diameter %s" % (n, sum(len(r) for r in adj) // 2, dict(sorted(Counter(len(r) for r in adj).items())), diam if not bad or diam else "?"))
print("OK: maximum degree %d, diameter at most %d, %d vertices" % (d, k, n) if not bad else "FAILS: " + "; ".join(bad[:5]))
sys.exit(0 if not bad else 1)
