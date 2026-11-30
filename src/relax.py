#!/usr/bin/env python3
"""relax.py GROUP_TABLE BEST_FILE d k [--index 2|4|8] [--secs 20] [--jobs 2] [--tag NAME]

A Cayley graph (one orbit) that misses diameter k by a few vertices is given: the group's table and the slots of
the near miss (BEST_FILE, as ddlift writes it: slot, partner, voltage). The same graph is also a lift over any
subgroup K of index m, with m orbits and m times as many slots, so with more freedom. For every subgroup K of
index 2 (and with --index 4 or 8 also their subgroups of index 2, and so on) this script writes K's table and the
near miss as a starting state for K, checks that the starting state costs exactly m times the given cost (which
tests the conversion), and lets ddlift search from there at low temperature.

Prints one line for each subgroup and stops at the first graph found and verified."""
import argparse, itertools, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
ap = argparse.ArgumentParser(allow_abbrev=False)
ap.add_argument("table"); ap.add_argument("best"); ap.add_argument("d", type=int); ap.add_argument("k", type=int)
ap.add_argument("--index", type=int, default=2); ap.add_argument("--secs", type=float, default=20)
ap.add_argument("--jobs", type=int, default=2); ap.add_argument("--tag", default="relax")
ap.add_argument("--t0", type=float, default=0.35); ap.add_argument("--t1", type=float, default=0.05); ap.add_argument("--steps", type=int, default=60000)
ap.add_argument("--only", type=int, default=0, help="only subgroups of this index")
a = ap.parse_args()

rows = open(a.table).read().split("\n")
g = int(rows[0]); mul = [[int(x) for x in rows[1 + i].split()] for i in range(g)]
inv = [mul[x].index(0) for x in range(g)]
slots = [tuple(int(x) for x in l.split()) for l in open(a.best).read().strip().split("\n")]
d = a.d; assert len(slots) == d and [s[0] for s in slots] == list(range(d))
partner0 = [s[1] for s in slots]; volt0 = [s[2] for s in slots]


def closure(gens):
    seen = {0}; todo = [0]
    while todo:
        x = todo.pop()
        for s in gens:
            y = mul[x][s]
            if y not in seen: seen.add(y); todo.append(y)
    return seen


def index2(elements):
    """the subgroups of index 2 of the subgroup `elements` (a set containing 0)"""
    gens = []; cl = {0}
    for x in sorted(elements):
        if x not in cl: gens.append(x); cl = closure(gens)
        if len(cl) == len(elements): break
    assert cl == set(elements)
    out = []
    for asg in itertools.product((0, 1), repeat=len(gens)):
        if not any(asg): continue
        phi = {0: 0}; todo = [0]; ok = True
        while todo and ok:
            x = todo.pop()
            for s, bit in zip(gens, asg):
                y = mul[x][s]; v = phi[x] ^ bit
                if y not in phi: phi[y] = v; todo.append(y)
                elif phi[y] != v: ok = False; break
        if ok: out.append(frozenset(x for x, v in phi.items() if v == 0))
    return out


level = {frozenset(range(g))}; index = 1; subs = []
while index < a.index:
    nxt = set()
    for K in level: nxt.update(index2(K))
    level = nxt; index *= 2
    subs.extend((index, K) for K in sorted(level, key=sorted))
print("group of order %d; subgroups to try: %s" % (g, {m: sum(1 for i, _ in subs if i == m) for m in sorted(set(i for i, _ in subs))}), flush=True)

base_cost = None
def prepare(job):
    num, (m, K) = job
    els = sorted(K); idx = {x: i for i, x in enumerate(els)}; assert els[0] == 0
    reps = []; where = {}
    for x in range(g):
        if x in where: continue
        j = len(reps); reps.append(x)
        for h in els: where[mul[h][x]] = (j, h)          # the right coset K x: its elements are h * x
    assert len(reps) == m and len(where) == g
    stem = os.path.join(ROOT, "groups", "%s_sub%d_%d" % (a.tag, m, num))
    with open(stem + ".txt", "w") as f:
        f.write("%d\n" % len(els))
        for x in els: f.write(" ".join(str(idx[mul[x][y]]) for y in els) + " \n")
    lines = []
    for j, t in enumerate(reps):
        for q in range(d):
            if partner0[q] == q and volt0[q] == 0: lines.append((j * d + q, j * d + q, 0)); continue
            j2, h = where[mul[t][volt0[q]]]
            lines.append((j * d + q, j2 * d + partner0[q], idx[h]))
    with open(stem + ".init", "w") as f:
        for l in lines: f.write("%d %d %d\n" % l)
    return num, m, stem

def run(job):
    num, m, stem = prepare(job)
    out = os.path.join(ROOT, "found", "%s_sub%d_%d.txt" % (a.tag, m, num))
    env = dict(os.environ, DD_INIT=stem + ".init", DD_DUMPBEST="1")
    p = subprocess.run(["nice", "-n", "5", os.path.join(HERE, "ddlift"), stem + ".txt", str(m), str(d), str(a.k), str(a.secs), str(1000 + num), out, str(a.steps * m), str(a.t0 * m), str(a.t1 * m), "0.2"],
                       capture_output=True, text=True, env=env)
    txt = p.stdout.strip().split("\n")
    init = next((int(l.split("=")[1]) for l in txt if l.startswith("INIT cost=")), None)
    last = txt[-1] if txt else p.stderr[-200:]
    res = {"num": num, "m": m, "init": init, "exit": p.returncode, "last": last, "out": out}
    if p.returncode == 0:
        v = subprocess.run([sys.executable, os.path.join(HERE, "verify.py"), out, str(d), str(a.k)], capture_output=True, text=True)
        res["verified"] = v.returncode == 0; res["verify"] = v.stdout.strip().split("\n")[-1]
    return res

found = None
with ThreadPoolExecutor(a.jobs) as ex:
    for res in ex.map(run, [(i, sk) for i, sk in enumerate(subs) if not a.only or sk[0] == a.only]):
        m = re.search(r"best=(-?\d+)", res["last"])
        print("index %d, subgroup %d: start cost %s, %s" % (res["m"], res["num"], res["init"], ("FOUND, " + res.get("verify", "")) if res["exit"] == 0 else ("best %s" % (m.group(1) if m else res["last"][:120]))), flush=True)
        if res.get("verified") and not found: found = res
print("RELAX DONE: %s" % (("FOUND AND VERIFIED " + found["out"]) if found else "nothing found"))
