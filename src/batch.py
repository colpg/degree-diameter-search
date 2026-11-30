#!/usr/bin/env python3
"""batch.py ORDER r d k ID_FROM ID_TO [--secs 1.5] [--jobs 3] [--chunk 120] [--steps 200000] [--stop-at-find]

Runs ddlift over SmallGroup(ORDER, i) for i in ID_FROM..ID_TO with r orbits, a short time each: a screen of a whole
order. The tables are dumped by GAP a chunk at a time into groups/tmp_<ORDER>_<pid>/ and deleted after use (a table
of order 256 is 250 KB, and there are 56,092 groups of that order). One JSON line for each group goes to
runs/batch_<ORDER>_r<r>_<d>_<k>.jsonl; ids already there are skipped, so a stopped run can be started again.
A FOUND is checked by verify.py, and its table and graph are kept under found/."""
import argparse, json, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
# The root directory of GAP (the one that holds the `gap` binary and `pkg/`), named by DD_GAP_ROOT.
GAP = os.environ.get("DD_GAP_ROOT") or sys.exit("set DD_GAP_ROOT to the root directory of a GAP installation (see the README)")
ap = argparse.ArgumentParser(allow_abbrev=False)
for name in ("order", "r", "d", "k", "id_from", "id_to"): ap.add_argument(name, type=int)
ap.add_argument("--secs", type=float, default=1.5); ap.add_argument("--jobs", type=int, default=3)
ap.add_argument("--chunk", type=int, default=120); ap.add_argument("--steps", type=int, default=200000)
ap.add_argument("--stop-at-find", action="store_true")
a = ap.parse_args()
for _d in ("groups", "runs", "found"): os.makedirs(os.path.join(ROOT, _d), exist_ok=True)      # a fresh copy has none of them
n = a.order * a.r
log = os.path.join(ROOT, "runs", "batch_%d_r%d_%d_%d.jsonl" % (a.order, a.r, a.d, a.k))
done = set()
if os.path.exists(log):
    for l in open(log):
        try: done.add(json.loads(l)["id"])
        except Exception: pass
todo = [i for i in range(a.id_from, a.id_to + 1) if i not in done]
tmp = os.path.join(ROOT, "groups", "tmp_%d_%d" % (a.order, os.getpid()))
print("batch: order %d, r=%d, (d,k)=(%d,%d), n=%d: %d groups to do (%d done before), %.1f s each, %d jobs" % (a.order, a.r, a.d, a.k, n, len(todo), len(done), a.secs, a.jobs), flush=True)

def run(i):
    f = os.path.join(tmp, "g%d_%d.txt" % (a.order, i))
    out = os.path.join(ROOT, "found", "dd_%d_%d_n%d_r%d_g%d_%d.txt" % (a.d, a.k, n, a.r, a.order, i))
    p = subprocess.run(["nice", "-n", "12", os.path.join(HERE, "ddlift"), f, str(a.r), str(a.d), str(a.k), str(a.secs), str(7919 * i + 13), out, str(a.steps * a.r)], capture_output=True, text=True)
    line = (p.stdout.strip().split("\n") or [""])[-1]
    rec = {"id": i, "exit": p.returncode, "line": line}
    m = re.search(r"best=(-?\d+)", line)
    rec["best"] = int(m.group(1)) if m else (0 if p.returncode == 0 else None)
    if p.returncode == 0:
        v = subprocess.run([sys.executable, os.path.join(HERE, "verify.py"), out, str(a.d), str(a.k)], capture_output=True, text=True)
        rec["verified"] = v.returncode == 0; rec["verify"] = v.stdout.strip().split("\n")[-1]; rec["out"] = out
        shutil.copy(f, os.path.join(ROOT, "groups", os.path.basename(f)))
        print("FOUND %s: SmallGroup(%d,%d), r=%d, n=%d: %s" % ("AND VERIFIED" if rec["verified"] else "BUT NOT VERIFIED", a.order, i, a.r, n, rec["verify"]), flush=True)
    return rec

t0 = time.time(); found = []; hist = {}
for c in range(0, len(todo), a.chunk):
    ids = todo[c:c + a.chunk]
    os.makedirs(tmp, exist_ok=True)
    p = subprocess.run([os.path.join(GAP, "gap"), "-q", "-A", "-l", GAP],
                       input='SetPrintFormattingStatus("*stdout*", false); Read("src/dump_groups.g"); dumpids(%d, [%s], "%s"); QUIT;\n' % (a.order, ",".join(map(str, ids)), tmp),
                       capture_output=True, text=True, cwd=ROOT)
    have = [i for i in ids if os.path.exists(os.path.join(tmp, "g%d_%d.txt" % (a.order, i)))]
    if len(have) != len(ids): print("GAP dumped %d of %d in the chunk at id %d: %s" % (len(have), len(ids), ids[0], (p.stdout + p.stderr)[-200:]), flush=True)
    with ThreadPoolExecutor(a.jobs) as ex: recs = list(ex.map(run, have))
    with open(log, "a") as f:
        for rec in recs: f.write(json.dumps(rec) + "\n")
    for rec in recs:
        if rec["best"] is not None: hist[rec["best"]] = hist.get(rec["best"], 0) + 1
        if rec.get("verified"): found.append(rec["id"])
    shutil.rmtree(tmp, ignore_errors=True)
    lows = sorted((rec["best"], rec["id"]) for rec in recs if rec["best"] is not None and rec["best"] >= 0)[:3]
    print("%s ids %d..%d done; lowest in chunk %s; lowest costs so far %s; %.0f min" % (time.strftime("%H:%M:%SZ", time.gmtime()), ids[0], ids[-1], lows, sorted(k for k in hist if k >= 0)[:6], (time.time() - t0) / 60), flush=True)
    if found and a.stop_at_find: break
print("BATCH DONE order %d r=%d (d,k)=(%d,%d): found and verified %s; cost histogram (cost: groups) %s" % (a.order, a.r, a.d, a.k, found, dict(sorted((k, v) for k, v in hist.items() if k >= 0)[:25])), flush=True)
