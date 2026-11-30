#!/usr/bin/env python3
"""summary.py [--write]

Reads results/*.jsonl (one line for each job that was run) and results/records.json (the record each problem of the
goal names) and prints, for each pair (d, k) and each number of vertices tried, how many jobs ran, over how many
groups, the lowest cost reached, and whether a graph was found. A second table does the same for the orbit search
(results/orbit/*.jsonl), by pair. With --write it puts both tables into README.md between their marker lines.
Every figure in those tables comes from the result files; none is typed."""
import collections, glob, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
records = {tuple(map(int, k.split("-"))): v for k, v in json.load(open(os.path.join(ROOT, "results", "records.json"), encoding="utf-8")).items()}
rows = collections.defaultdict(lambda: {"jobs": 0, "groups": set(), "low": None, "low_at": None, "found": 0, "seconds": 0.0})
for f in sorted(glob.glob(os.path.join(ROOT, "results", "*.jsonl"))):
    for line in open(f, encoding="utf-8"):
        x = json.loads(line); key = (x["d"], x["k"], x["n"], x["orbits"]); r = rows[key]
        r["jobs"] += 1; r["groups"].add(x["group"]); r["found"] += bool(x["found_and_verified"]); r["seconds"] += x.get("seconds") or 0
        c = x["lowest_cost"]
        if c is not None and (r["low"] is None or c < r["low"]): r["low"], r["low_at"] = c, x["group"]
out = ["| d | k | Record | Vertices tried | Orbits | Groups tried | Lowest cost reached | Where | Found |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
total_jobs = total_found = 0
for (d, k, n, orbits), r in sorted(rows.items()):
    rec = records.get((d, k))
    if rec is None or n <= rec: continue                      # controls at or below a record are not part of this table
    total_jobs += r["jobs"]; total_found += r["found"]
    out.append("| %d | %d | %d | %d | %d | %s | %s | %s | %s |" % (d, k, rec, n, orbits, format(len(r["groups"]), ","), "none read" if r["low"] is None else r["low"],
                                                                   "" if r["low_at"] is None else "`%s`" % r["low_at"], "**yes**" if r["found"] else "no"))
table = "\n".join(out) + "\n\n%s jobs above a record in all. Graphs found above a record: %d." % (format(total_jobs, ","), total_found)
# The orbit search (results/orbit/*.jsonl): for each pair, how many structures were tried, over which groups, and the closest.
orb = collections.defaultdict(lambda: {"tried": 0, "groups": set(), "ns": set(), "low": None, "found": 0})
for f in sorted(glob.glob(os.path.join(ROOT, "results", "orbit", "*.jsonl"))):
    for line in open(f, encoding="utf-8"):
        x = json.loads(line); rec = records.get((x["d"], x["k"]))
        if rec is None or x["n"] <= rec: continue
        r = orb[(x["d"], x["k"])]; r["tried"] += 1; r["groups"].add(x["group"]); r["ns"].add(x["n"]); r["found"] += bool(x["found_and_verified"])
        c = x["lowest_cost"]
        if c is not None and (r["low"] is None or c < r["low"][0]): r["low"] = (c, x["n"], x["group"], x["orbits"])
out2 = ["| d | k | Record | Structures tried | Groups | Vertices | Lowest cost reached | Where | Found |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
for (d, k), r in sorted(orb.items()):
    low = r["low"]
    out2.append("| %d | %d | %d | %s | %d | %d to %d | %s | %s | %s |" % (d, k, records[(d, k)], format(r["tried"], ","), len(r["groups"]), min(r["ns"]), max(r["ns"]),
                "none read" if low is None else low[0], "" if low is None else "%d vertices, `%s`, orbits of %s" % (low[1], low[2], ", ".join(map(str, low[3]))), "**yes**" if r["found"] else "no"))
table2 = "\n".join(out2) + "\n\n%s structures above a record in all. Graphs found above a record: %d." % (format(sum(r["tried"] for r in orb.values()), ","), sum(r["found"] for r in orb.values()))
if "--write" in sys.argv[1:]:
    path = os.path.join(ROOT, "README.md"); s = open(path, encoding="utf-8").read()
    for a, b, t in (("<!-- table: written by tools/summary.py -->", "<!-- end of table -->", table),
                    ("<!-- orbit table: written by tools/summary.py -->", "<!-- end of orbit table -->", table2)):
        assert s.count(a) == 1 and s.count(b) == 1
        s = s[:s.index(a) + len(a)] + "\n" + t + "\n" + s[s.index(b):]
    open(path, "w", encoding="utf-8").write(s)
    print("README.md: the table has %d rows, the orbit table %d" % (len(out) - 2, len(out2) - 2))
else:
    print(table); print(); print(table2)
