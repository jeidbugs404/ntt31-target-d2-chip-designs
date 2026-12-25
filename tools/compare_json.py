#!/usr/bin/env python3
"""Compare a rebuilt JSON result with the recorded one (flow-r1 repeat).

Walks both documents in parallel. Strings, booleans, nulls and the key sets must be equal; numbers must agree within
the absolute tolerance --atol (default 0: exact); keys named in --ignore are skipped at any depth (use it only for
fields that hold file paths of the machine that ran the step).
usage: compare_json.py RECORDED.json REBUILT.json [--atol X] [--ignore key1,key2]
Prints 'SAME <n> values' and exits 0, or prints every difference (up to 50) and exits 1.
"""
import argparse
import json
import math
import sys

ap = argparse.ArgumentParser()
ap.add_argument("recorded")
ap.add_argument("rebuilt")
ap.add_argument("--atol", type=float, default=0.0)
ap.add_argument("--ignore", default="")
a = ap.parse_args()
ignore = {k for k in a.ignore.split(",") if k}
diffs = []
count = 0


def walk(x, y, where):
    global count
    if isinstance(x, bool) or isinstance(y, bool) or x is None or y is None or isinstance(x, str) or isinstance(y, str):
        count += 1
        if type(x) is not type(y) or x != y:
            diffs.append(f"{where}: {x!r} != {y!r}")
    elif isinstance(x, (int, float)) and isinstance(y, (int, float)):
        count += 1
        if not (math.isfinite(x) and math.isfinite(y)):
            if not (x == y or (math.isnan(x) and math.isnan(y))):
                diffs.append(f"{where}: {x!r} != {y!r}")
        elif abs(x - y) > a.atol:
            diffs.append(f"{where}: {x!r} != {y!r} (diff {y - x:.3e})")
    elif isinstance(x, dict) and isinstance(y, dict):
        kx = {k for k in x if k not in ignore}
        ky = {k for k in y if k not in ignore}
        if kx != ky:
            diffs.append(f"{where}: keys only recorded {sorted(kx - ky)}, only rebuilt {sorted(ky - kx)}")
        for k in sorted(kx & ky):
            walk(x[k], y[k], f"{where}/{k}")
    elif isinstance(x, list) and isinstance(y, list):
        if len(x) != len(y):
            diffs.append(f"{where}: list length {len(x)} != {len(y)}")
        for i, (u, v) in enumerate(zip(x, y)):
            walk(u, v, f"{where}[{i}]")
    else:
        diffs.append(f"{where}: type {type(x).__name__} != {type(y).__name__}")


walk(json.load(open(a.recorded, encoding="utf-8")), json.load(open(a.rebuilt, encoding="utf-8")), "")
if diffs:
    print(f"DIFFERENT {len(diffs)} of {count} values (atol {a.atol:g}, ignored keys {sorted(ignore)})")
    for d in diffs[:50]:
        print("  " + d)
    sys.exit(1)
print(f"SAME {count} values (atol {a.atol:g}, ignored keys {sorted(ignore)})")
