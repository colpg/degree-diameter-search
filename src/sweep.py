#!/usr/bin/env python3
"""sweep.py d k RECORD NMIN NMAX [--rmin 1] [--rmax 16] [--gmin 2] [--gmax 512] [--secs 20] [--jobs 3]
            [--maxgroups 60] [--steps 2000000] [--dry] [--seed 1]

Runs ddlift over every way of writing n = r * g for n in NMIN..NMAX, and every group of order g in GAP's library
of small groups (at most --maxgroups of them for an order, taken evenly through the library's numbering; the
nonabelian ones first, since abelian groups give little here). One line of JSON per job is appended to
runs/sweep_<d>_<k>.jsonl. A FOUND is checked by verify.py before it is believed, and the line says which it was.
Time for a job: --secs, times min(r, 6) / 2 (more orbits, more to search)."""
import argparse, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
# The root directory of GAP (the one that holds the `gap` binary and `pkg/`), named by DD_GAP_ROOT.
GAP = os.environ.get("DD_GAP_ROOT") or sys.exit("set DD_GAP_ROOT to the root directory of a GAP installation (see the README)")

ap = argparse.ArgumentParser(allow_abbrev=False)
ap.add_argument("d", type=int); ap.add_argument("k", type=int); ap.add_argument("record", type=int)
ap.add_argument("nmin", type=int); ap.add_argument("nmax", type=int)
ap.add_argument("--rmin", type=int, default=1); ap.add_argument("--rmax", type=int, default=16)
ap.add_argument("--gmin", type=int, default=2); ap.add_argument("--gmax", type=int, default=512)
ap.add_argument("--secs", type=float, default=20); ap.add_argument("--jobs", type=int, default=3)
ap.add_argument("--maxgroups", type=int, default=60); ap.add_argument("--steps", type=int, default=200000)
ap.add_argument("--seed", type=int, default=1); ap.add_argument("--dry", action="store_true")
a = ap.parse_args()
for _d in ("groups", "runs", "found"): os.makedirs(os.path.join(ROOT, _d), exist_ok=True)      # a fresh copy has none of them
assert a.nmin > a.record, "search above the record only"

def gap(cmd):
    p = subprocess.run([os.path.join(GAP, "gap"), "-q", "-A", "-l", GAP], input='SetPrintFormattingStatus("*stdout*", false); Read("src/dump_groups.g"); %s QUIT;\n' % cmd, capture_output=True, text=True, cwd=ROOT)
    return p.stdout

def groups_of(g, cap):
    """[(file, description, abelian)] for the order g. When the library has more groups of that order than 2 * cap,
    only about 1.5 * cap of them are dumped, taken evenly through the library's numbering. The index file says
    which, so a later run with the same cap reads the same set."""
    import re
    idx = os.path.join(ROOT, "groups", "index_%d_cap%d.txt" % (g, cap))
    if not os.path.exists(idx):
        m = re.search(r"COUNT (\d+)", gap('Print("COUNT ", NumberSmallGroups(%d), "\\n");' % g))
        assert m, "GAP gave no count for order %d" % g
        count = int(m.group(1))
        want = int(1.5 * cap)
        ids = list(range(1, count + 1)) if count <= 2 * cap else sorted(set(1 + (i * (count - 1)) // (want - 1) for i in range(want)))
        out = gap('dumpids(%d, [%s], "groups");' % (g, ",".join(str(i) for i in ids)))
        lines = [m.group(0) for m in re.finditer(r"g%d_\d+ [^\n\r]*? abelian=(?:true|false)" % g, out)]
        assert len(lines) == len(ids), "GAP dumped %d of %d groups of order %d: %s" % (len(lines), len(ids), g, out[-300:])
        open(idx, "w").write("of %d\n" % count + "\n".join(lines) + "\n")
    out = []
    for l in open(idx).read().strip().split("\n")[1:]:
        name, rest = l.split(" ", 1)
        out.append((os.path.join(ROOT, "groups", name + ".txt"), rest.rsplit(" abelian=", 1)[0], rest.endswith("abelian=true")))
    return out

plan = []
for n in range(a.nmin, a.nmax + 1):
    for r in range(a.rmin, min(a.rmax, n) + 1):
        if n % r: continue
        g = n // r
        if g < a.gmin or g > a.gmax: continue
        if r == 1 and a.d * n % 2 == 1 and False: continue
        gs = groups_of(g, a.maxgroups)
        non = [x for x in gs if not x[2]]; ab = [x for x in gs if x[2]]
        if len(non) > a.maxgroups: non = [non[i * len(non) // a.maxgroups] for i in range(a.maxgroups)]
        pick = non + (ab[:2] if r >= 2 else [])
        for (f, desc, isab) in pick:
            plan.append((n, r, g, f, desc))
total = sum(a.secs * min(r, 6) / 2 for (n, r, g, f, desc) in plan)
print("plan: %d jobs, about %.0f minutes on %d cores" % (len(plan), total / 60 / a.jobs, a.jobs), flush=True)
if a.dry:
    import collections
    print(sorted(collections.Counter((n, r) for (n, r, g, f, desc) in plan).items())); sys.exit(0)

log = os.path.join(ROOT, "runs", "sweep_%d_%d.jsonl" % (a.d, a.k))
def run(job):
    i, (n, r, g, f, desc) = job
    out = os.path.join(ROOT, "found", "dd_%d_%d_n%d_r%d_%s.txt" % (a.d, a.k, n, r, os.path.basename(f)[:-4]))
    secs = a.secs * min(r, 6) / 2
    p = subprocess.run(["nice", "-n", "12", os.path.join(HERE, "ddlift"), f, str(r), str(a.d), str(a.k), str(secs), str(a.seed * 100003 + i), out, str(a.steps * r)],
                       capture_output=True, text=True)
    line = (p.stdout.strip().split("\n") or [""])[-1]
    rec = {"d": a.d, "k": a.k, "n": n, "r": r, "g": g, "group": os.path.basename(f)[:-4], "desc": desc, "secs": secs, "exit": p.returncode, "line": line, "at": time.strftime("%H:%M:%S", time.gmtime())}
    if p.returncode == 0:
        v = subprocess.run([sys.executable, os.path.join(HERE, "verify.py"), out, str(a.d), str(a.k)], capture_output=True, text=True)
        rec["verified"] = (v.returncode == 0); rec["verify"] = v.stdout.strip().split("\n")[-1]; rec["out"] = out
        print("FOUND %s n=%d r=%d %s (%s): %s" % ("AND VERIFIED" if rec["verified"] else "BUT NOT VERIFIED", n, r, rec["group"], desc, rec["verify"]), flush=True)
    open(log, "a").write(json.dumps(rec) + "\n")
    return rec
with ThreadPoolExecutor(a.jobs) as ex:
    res = list(ex.map(run, enumerate(plan)))
found = [x for x in res if x.get("verified")]
best = {}
for x in res:
    if x["exit"] == 1 and "best=" in x["line"]:
        b = int(x["line"].rsplit("best=", 1)[1]); key = x["n"]
        if b >= 0 and (key not in best or b / x["r"] < best[key][0]): best[key] = (b / x["r"], b, x["r"], x["group"], x["desc"])
print("closest misses, by n (cost per orbit, cost, r, group):", {k: v for k, v in sorted(best.items())}, flush=True)
print("SWEEP DONE d=%d k=%d n=%d..%d: %d jobs, %d found and verified: %s" % (a.d, a.k, a.nmin, a.nmax, len(res), len(found), sorted(set((x["n"]) for x in found))), flush=True)
