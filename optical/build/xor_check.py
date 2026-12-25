#!/usr/bin/env python3
"""Check that layout NEW equals layout OLD plus exactly the fill polygons of FILLS.json, with the TEXT elements of
one layer moved to another (KLayout Python module). Prints one line per check and exits 0 only if all hold.
usage: python3 xor_check.py OLD.gds NEW.gds FILLS.json [--text-layer 100/0:201/0]"""
import json
import sys

import klayout.db as db


def texts(ly, top, ld):
    li = ly.find_layer(*ld)
    if li is None:
        return []
    return sorted((t.string, t.x, t.y) for t in db.Texts(top.begin_shapes_rec(li)).each())


def main(argv):
    old_p, new_p, fills_p = argv[:3]
    tl = argv[argv.index("--text-layer") + 1] if "--text-layer" in argv else "100/0:201/0"
    t_from, t_to = (tuple(int(v) for v in s.split("/")) for s in tl.split(":"))
    A, B = db.Layout(), db.Layout()
    A.read(old_p)
    B.read(new_p)
    fills = json.load(open(fills_p))
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok &= bool(cond)
        print(f"{'OK  ' if cond else 'FAIL'} {name} {detail}")

    ta, tb = A.top_cell(), B.top_cell()
    check("dbu", A.dbu == B.dbu, f"{A.dbu} {B.dbu}")
    check("top cell", ta.name == tb.name, tb.name)
    ca = sorted((c.name, c.child_instances()) for c in A.each_cell())
    cb = sorted((c.name, c.child_instances()) for c in B.each_cell())
    check("cells and instance counts", ca == cb, f"{len(cb)} cells")
    layers = set()
    for ly in (A, B):
        for li in ly.layer_indexes():
            layers.add((ly.get_info(li).layer, ly.get_info(li).datatype))
    for ld in sorted(layers):
        key = f"{ld[0]}/{ld[1]}"
        ra = db.Region(ta.begin_shapes_rec(A.find_layer(*ld))) if A.find_layer(*ld) is not None else db.Region()
        rb = db.Region(tb.begin_shapes_rec(B.find_layer(*ld))) if B.find_layer(*ld) is not None else db.Region()
        if key in fills["layers"]:
            F = db.Region()
            for pts in fills["layers"][key]:
                F.insert(db.Polygon([db.Point(x, y) for x, y in pts]))
            want = (ra + F).merged()
            check(f"layer {key} = old + {len(fills['layers'][key])} fills", (rb.merged() ^ want).is_empty(),
                  f"added area {((rb.merged() - ra.merged()).area()) * A.dbu ** 2:.6f} um2, "
                  f"removed area {((ra.merged() - rb.merged()).area()) * A.dbu ** 2:.6f} um2")
        else:
            check(f"layer {key} shapes unchanged", (ra.merged() ^ rb.merged()).is_empty(), f"{rb.count()} shapes")
        if ld not in (t_from, t_to):
            check(f"layer {key} texts unchanged", texts(A, ta, ld) == texts(B, tb, ld), f"{len(texts(B, tb, ld))} texts")
    moved = texts(A, ta, t_from)
    check(f"texts moved {tl}", moved and texts(B, tb, t_to) == moved and not texts(B, tb, t_from)
          and not texts(A, ta, t_to), f"{len(moved)} texts: {[m[0] for m in moved]}")
    print("XOR-CHECK", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
