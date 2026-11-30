#!/usr/bin/env python3
"""orbit_queue.py WORKERS [--secs S] [--limit L] [--rmax R] [--pairs "d,k d,k ..."]

Runs orbit_search.py --scan for every (pair, group) worth trying, a few at a time, pair by pair in turn so that
every pair gets some coverage early. Stops everything at the first graph found above a record (the file is in
found/, and the log line says found_and_verified). One JSON line for each structure tried goes to
runs/orbit_<d>_<k>.jsonl; one line for each finished task to runs/orbit_queue.log."""
import argparse, glob, itertools, json, os, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _d in ("runs", "found"): os.makedirs(os.path.join(ROOT, _d), exist_ok=True)
# (d, k): (record, last number of vertices to try). Records as on the goal's page on 2026-11-30.
WINDOWS = {(5, 3): (76, 84), (4, 4): (104, 114), (6, 3): (126, 138), (3, 6): (132, 142), (7, 3): (176, 190), (3, 7): (208, 222), (5, 4): (252, 268),
           (8, 3): (253, 270), (3, 8): (360, 380), (4, 5): (364, 384), (6, 4): (441, 462), (15, 2): (190, 200), (16, 2): (216, 228), (11, 2): (106, 113),
           (4, 3): (41, 46), (3, 5): (70, 76), (8, 2): (57, 62), (9, 2): (74, 79), (10, 2): (91, 98), (12, 2): (133, 142), (13, 2): (162, 166),
           (14, 2): (183, 194), (17, 2): (274, 286), (18, 2): (307, 322), (19, 2): (338, 359), (20, 2): (381, 398)}
ap = argparse.ArgumentParser(allow_abbrev=False)
ap.add_argument("workers", type=int); ap.add_argument("--secs", type=float, default=10.0); ap.add_argument("--limit", type=int, default=15)
ap.add_argument("--rmax", type=int, default=5); ap.add_argument("--pairs", default="5,3 4,4 6,3 3,6 7,3 3,7 5,4 8,3 3,8 4,5 6,4 15,2 16,2 11,2")
a = ap.parse_args()
records = json.load(open(os.path.join(ROOT, "results", "records.json"), encoding="utf-8"))
pairs = [tuple(map(int, p.split(","))) for p in a.pairs.split()]
for d, k in pairs:
    assert records["%d-%d" % (d, k)] == WINDOWS[(d, k)][0], "the record of (%d, %d) is not the one this file was written for" % (d, k)
groups = []
for f in sorted(glob.glob(os.path.join(ROOT, "actions", "*.act"))):
    order = int(open(f, encoding="utf-8").readline().split()[2]); groups.append((order, f))
per_pair = []
for d, k in pairs:
    rec, last = WINDOWS[(d, k)]
    per_pair.append([(d, k, rec + 1, last, f) for order, f in groups if order * a.rmax >= rec + 1 and order <= 40 * last])
tasks = [t for row in itertools.zip_longest(*per_pair) for t in row if t]
print("%d tasks over %d pairs and %d groups; %d at a time; %.0f s for each of at most %d structures" % (len(tasks), len(pairs), len(groups), a.workers, a.secs, a.limit), flush=True)
running = []; done = 0; qlog = open(os.path.join(ROOT, "runs", "orbit_queue.log"), "a", encoding="utf-8")
errlog = open(os.path.join(ROOT, "runs", "orbit_err.log"), "a", encoding="utf-8")       # a crash of a task must not pass unseen


def found_now():
    return [f for f in glob.glob(os.path.join(ROOT, "found", "orbit_*_n*_*.txt")) if "control" not in f]


before = set(found_now())
it = iter(enumerate(tasks))
while True:
    new = set(found_now()) - before
    if new:
        for p, _ in running: p.terminate()
        print("FOUND: %s" % sorted(new), flush=True); sys.exit(0)
    running = [(p, t) for p, t in running if p.poll() is None or qlog.write("%s done %s\n" % (time.strftime("%H:%M:%S"), t)) < 0]
    qlog.flush()
    while len(running) < a.workers:
        nxt = next(it, None)
        if nxt is None: break
        i, (d, k, nmin, nmax, f) = nxt
        cmd = ["nice", "-n", "12", sys.executable, os.path.join(ROOT, "src", "orbit_search.py"), f, str(d), str(k), "--scan", str(nmin), str(nmax), "--rmax", str(a.rmax),
               "--secs", str(a.secs), "--limit", str(a.limit), "--seed", str(1000 + i), "--log", os.path.join(ROOT, "runs", "orbit_%d_%d.jsonl" % (d, k)), "--found", os.path.join(ROOT, "found")]
        running.append((subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=errlog), "%d,%d %d..%d %s" % (d, k, nmin, nmax, os.path.basename(f))))
    if not running: break
    time.sleep(5)
print("QUEUE DONE: %d tasks, nothing found above a record" % len(tasks), flush=True)
