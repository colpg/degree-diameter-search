#!/usr/bin/env python3
"""summary.py [--write]

Reads results/*.jsonl (one line for each job that was run) and results/records.json (the record each problem of the
goal names) and prints, for each pair (d, k) and each number of vertices tried, how many jobs ran, over how many
groups, the lowest cost reached, and whether a graph was found. With --write it puts the table into README.md
between the two marker lines. Every figure in that table comes from the result files; none is typed."""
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
if "--write" in sys.argv[1:]:
    path = os.path.join(ROOT, "README.md"); s = open(path, encoding="utf-8").read()
    a, b = "<!-- table: written by tools/summary.py -->", "<!-- end of table -->"
    assert s.count(a) == 1 and s.count(b) == 1
    open(path, "w", encoding="utf-8").write(s[:s.index(a) + len(a)] + "\n" + table + "\n" + s[s.index(b):])
    print("README.md: the table has %d rows" % (len(out) - 2))
else:
    print(table)
