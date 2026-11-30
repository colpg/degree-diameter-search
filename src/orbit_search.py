#!/usr/bin/env python3
"""orbit_search.py ACTFILE d k --orbits A,B,C [--secs S] [--seed N] [--out FILE] [--steps M]
   orbit_search.py ACTFILE d k --scan NMIN NMAX [--rmax R] [--secs S] [--limit L] [--seed N] [--log FILE] [--found DIR]

Searches for a graph of maximum degree d and diameter at most k on which a group acts with GIVEN ORBITS that need
not be regular: each orbit is the set of cosets of a subgroup (a class number of ACTFILE, written by orbit_dump.g),
so vertices may be fixed by part of the group. This is what the lift search (ddlift.c) cannot express: there every
orbit is a copy of the whole group.

The graph is a set of ORBITALS: orbits of the group on unordered pairs of vertices. Taking an orbital puts the same
number of edges on every vertex of an orbit, so the degree bound is one sum for each orbit, and the diameter needs
a breadth-first search from ONE vertex of each orbit only. The search is simulated annealing over sets of orbitals
that respect the degree bound; the cost is the number of (orbit representative, vertex) pairs further apart than k,
so cost 0 is a graph. A graph that is found is written as one line of neighbours for each vertex (the format
verify.py reads) after its degrees and its whole diameter have been checked again here from every vertex.

--scan tries every way of writing a number of vertices from NMIN to NMAX as a sum of at most R indices of classes
(a random sample of at most L of them), a short run each, and logs one JSON line for each."""
import argparse, itertools, json, math, os, random, sys, time


def read_act(path):
    name = order = None; classes = []
    for line in open(path, encoding="utf-8"):
        t = line.split()
        if not t: continue
        if t[0] == "G": name, order, ngens = t[1], int(t[2]), int(t[3])
        elif t[0] == "C": classes.append({"index": int(t[2]), "stab": int(t[3]), "conj": int(t[4]), "perms": []})
        elif t[0] == "P": classes[-1]["perms"].append([int(x) for x in t[1:]])
    for c in classes:
        assert len(c["perms"]) == ngens and all(sorted(p) == list(range(c["index"])) for p in c["perms"]), "not permutations"
        assert c["index"] * c["stab"] == order
    return name, order, classes


class Structure:
    """The group acting on the disjoint union of the chosen coset spaces, and its orbitals."""

    def __init__(self, classes, orbit_classes):
        self.sizes = [classes[c]["index"] for c in orbit_classes]
        self.off = [0]
        for s in self.sizes: self.off.append(self.off[-1] + s)
        self.n = n = self.off[-1]; self.r = len(self.sizes)
        ngens = len(classes[0]["perms"])
        self.gens = []
        for g in range(ngens):
            p = []
            for i, c in enumerate(orbit_classes): p += [self.off[i] + x for x in classes[c]["perms"][g]]
            self.gens.append(p)
        self.orbit_of = [i for i, s in enumerate(self.sizes) for _ in range(s)]
        # transitivity on each orbit (a wrong file would make every later statement wrong)
        for i in range(self.r):
            seen = {self.off[i]}; stack = [self.off[i]]
            while stack:
                u = stack.pop()
                for p in self.gens:
                    if p[u] not in seen: seen.add(p[u]); stack.append(p[u])
            assert len(seen) == self.sizes[i], "the group is not transitive on orbit %d" % i
        # orbitals: orbits on unordered pairs {u, v}, u != v, by a search from each pair not yet seen
        label = {}
        self.orbitals = []
        for u in range(n):
            for v in range(u + 1, n):
                if (u, v) in label: continue
                idx = len(self.orbitals); edges = [(u, v)]; label[(u, v)] = idx; stack = [(u, v)]
                while stack:
                    a, b = stack.pop()
                    for p in self.gens:
                        x, y = p[a], p[b]
                        if x > y: x, y = y, x
                        if (x, y) not in label: label[(x, y)] = idx; edges.append((x, y)); stack.append((x, y))
                i, j = self.orbit_of[u], self.orbit_of[v]
                val = [0] * self.r           # edges of this orbital at one vertex of each orbit
                if i == j: val[i] = 2 * len(edges) // self.sizes[i]
                else: val[i] = len(edges) // self.sizes[i]; val[j] = len(edges) // self.sizes[j]
                rows = {}
                for a, b in edges:
                    rows[a] = rows.get(a, 0) | (1 << b); rows[b] = rows.get(b, 0) | (1 << a)
                self.orbitals.append({"edges": edges, "val": val, "rows": rows, "pair": (i, j)})
        self.reps = [self.off[i] for i in range(self.r)]

    def cost(self, chosen, k):
        """The number of (representative, vertex) pairs further apart than k."""
        rows = [self.orbitals[o]["rows"] for o in chosen]
        memo = {}
        total = 0
        for u in self.reps:
            ball = 1 << u; frontier = ball
            for _ in range(k):
                nxt = 0; f = frontier
                while f:
                    low = f & -f; v = low.bit_length() - 1; f ^= low
                    a = memo.get(v)
                    if a is None:
                        a = 0
                        for rw in rows: a |= rw.get(v, 0)
                        memo[v] = a
                    nxt |= a
                frontier = nxt & ~ball; ball |= nxt
                if not frontier: break
            total += self.n - bin(ball).count("1")
        return total

    def adjacency(self, chosen):
        adj = [set() for _ in range(self.n)]
        for o in chosen:
            for a, b in self.orbitals[o]["edges"]: adj[a].add(b); adj[b].add(a)
        return [sorted(s) for s in adj]


def full_check(adj, d, k):
    """Degrees and the diameter from EVERY vertex, by plain lists: nothing shared with Structure.cost."""
    n = len(adj)
    if any(len(a) > d or u in a for u, a in enumerate(adj)): return False
    for s in range(n):
        dist = [-1] * n; dist[s] = 0; q = [s]
        for u in q:
            if dist[u] == k: continue
            for v in adj[u]:
                if dist[v] < 0: dist[v] = dist[u] + 1; q.append(v)
        if len(q) < n: return False
    return True


def anneal(st, d, k, secs, rng, steps=None, t0=1.5, t1=0.15):
    usable = [o for o, ob in enumerate(st.orbitals) if max(ob["val"]) <= d]
    if not usable: return None, None
    deg = [0] * st.r; chosen = set()

    def add(o):
        chosen.add(o)
        for i, v in enumerate(st.orbitals[o]["val"]): deg[i] += v

    def drop(o):
        chosen.discard(o)
        for i, v in enumerate(st.orbitals[o]["val"]): deg[i] -= v

    order = usable[:]; rng.shuffle(order)
    for o in order:                                   # a random start that fills the degrees
        if all(deg[i] + v <= d for i, v in enumerate(st.orbitals[o]["val"])): add(o)
    cur = st.cost(chosen, k); best = cur; best_set = set(chosen)
    start = time.time(); it = 0
    while cur and (time.time() - start < secs if steps is None else it < steps):
        it += 1
        frac = (time.time() - start) / secs if steps is None else it / steps
        temp = t0 * (t1 / t0) ** min(1.0, frac)
        o = rng.choice(usable)
        removed = []
        if o in chosen:
            drop(o); removed.append(o)                 # take one out, then fill what it frees
            added = []
            cand = usable[:]; rng.shuffle(cand)
            for c in cand[:40]:
                if c not in chosen and c != o and all(deg[i] + v <= d for i, v in enumerate(st.orbitals[c]["val"])): add(c); added.append(c)
        else:
            add(o); added = [o]
            while any(x > d for x in deg):             # make room: drop others that touch an orbit that is over
                over = [i for i, x in enumerate(deg) if x > d]
                victims = [c for c in chosen if c != o and any(st.orbitals[c]["val"][i] for i in over)]
                if not victims: break
                c = rng.choice(victims); drop(c); removed.append(c)
            if any(x > d for x in deg):                # cannot fit: undo
                drop(o)
                for c in removed: add(c)
                continue
        new = st.cost(chosen, k)
        if new <= cur or rng.random() < math.exp((cur - new) / temp):
            cur = new
            if cur < best: best = cur; best_set = set(chosen)
        else:
            for c in added: drop(c)
            for c in removed: add(c)
    return best, best_set


def run_one(st, d, k, secs, seed, steps=None):
    rng = random.Random(seed)
    best, chosen = anneal(st, d, k, secs, rng, steps)
    if best is None: return None, None
    if best == 0:
        adj = st.adjacency(chosen)
        assert full_check(adj, d, k), "the orbit check said 0 and the whole check disagrees: a fault in this program"
        return 0, adj
    return best, None


def main():
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("act"); ap.add_argument("d", type=int); ap.add_argument("k", type=int)
    ap.add_argument("--orbits"); ap.add_argument("--scan", nargs=2, type=int)
    ap.add_argument("--rmax", type=int, default=6); ap.add_argument("--secs", type=float, default=10.0); ap.add_argument("--steps", type=int)
    ap.add_argument("--limit", type=int, default=200); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out"); ap.add_argument("--log"); ap.add_argument("--found", default=".")
    ap.add_argument("--maxfixed", type=int, default=1, help="at most this many orbits of one vertex")
    a = ap.parse_args()
    name, order, classes = read_act(a.act)
    if a.orbits:
        oc = [int(x) - 1 for x in a.orbits.split(",")]
        t = time.time(); st = Structure(classes, oc)
        print("%s (order %d): orbits %s, %d vertices, %d orbitals (%.1f s to list them)" % (name, order, st.sizes, st.n, len(st.orbitals), time.time() - t))
        best, adj = run_one(st, a.d, a.k, a.secs, a.seed, a.steps)
        if best == 0:
            out = a.out or "orbit_%d_%d_n%d_%s.txt" % (a.d, a.k, st.n, name)
            open(out, "w", encoding="utf-8").write("\n".join(" ".join(map(str, row)) for row in adj) + "\n")
            print("FOUND n=%d d=%d k=%d over %s with orbits %s: written to %s" % (st.n, a.d, a.k, name, st.sizes, out))
        else:
            print("NONE n=%d d=%d k=%d over %s with orbits %s: lowest cost %s" % (st.n, a.d, a.k, name, st.sizes, best))
        return
    nmin, nmax = a.scan
    rng = random.Random(a.seed)
    idx = sorted(range(len(classes)), key=lambda c: -classes[c]["index"])
    combos = []
    for r in range(1, a.rmax + 1):
        for combo in itertools.combinations_with_replacement(idx, r):
            n = sum(classes[c]["index"] for c in combo)
            if nmin <= n <= nmax and sum(1 for c in combo if classes[c]["index"] == 1) <= a.maxfixed: combos.append(combo)
    rng.shuffle(combos); total = len(combos); combos = combos[:a.limit]
    print("%s (order %d): %d ways of writing %d..%d with at most %d orbits; trying %d, %.0f s each" % (name, order, total, nmin, nmax, a.rmax, len(combos), a.secs), flush=True)
    found = []
    log = open(a.log, "a", encoding="utf-8") if a.log else None
    for combo in combos:
        t = time.time()
        st = Structure(classes, list(combo))
        best, adj = run_one(st, a.d, a.k, a.secs, rng.randrange(1 << 30))
        row = {"d": a.d, "k": a.k, "n": st.n, "group": name, "group_order": order, "orbits": st.sizes, "stabilisers": [classes[c]["stab"] for c in combo],
               "classes": [c + 1 for c in combo], "orbitals": len(st.orbitals), "seconds": round(time.time() - t, 1), "lowest_cost": best, "found_and_verified": best == 0}
        if best == 0:
            out = os.path.join(a.found, "orbit_%d_%d_n%d_%s_%s.txt" % (a.d, a.k, st.n, name, "-".join(str(c + 1) for c in combo)))
            open(out, "w", encoding="utf-8").write("\n".join(" ".join(map(str, r_)) for r_ in adj) + "\n")
            row["file"] = os.path.basename(out); found.append((st.n, st.sizes, out))
            print("FOUND n=%d orbits %s -> %s" % (st.n, st.sizes, out), flush=True)
        if log: log.write(json.dumps(row) + "\n"); log.flush()
    print("SCAN DONE %s d=%d k=%d n=%d..%d: %d structures tried, %d found: %s" % (name, a.d, a.k, nmin, nmax, len(combos), len(found), [(n, s) for n, s, _ in found]))


if __name__ == "__main__":
    main()
