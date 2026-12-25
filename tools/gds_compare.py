#!/usr/bin/env python3
"""Compare two GDSII layouts by geometry (flow-r1 repeat): same top cell name, same database unit, same set of
layer/datatype pairs, same cell names, and for every layer an empty XOR of the merged, flattened shapes of the top
cell. GDSII files carry write times, so two runs of the same flow differ in bytes but must not differ here.
Texts are compared as (layer, string, position) sets.
usage: gds_compare.py RECORDED.gds[.gz] REBUILT.gds[.gz]     (runs with the klayout Python module)
Prints one line per layer and 'GDS-SAME' (exit 0) or 'GDS-DIFFERENT' (exit 1).
"""
import sys

import klayout.db as db


def load(path):
    ly = db.Layout()
    ly.read(path)
    return ly


a, b = (load(p) for p in sys.argv[1:3])
ta, tb = a.top_cell(), b.top_cell()
ok = True
for what, x, y in (("top cell", ta.name, tb.name), ("dbu", a.dbu, b.dbu),
                   ("cells", sorted(c.name for c in a.each_cell()), sorted(c.name for c in b.each_cell()))):
    same = x == y
    ok &= same
    print(f"{what}: {'same' if same else 'DIFFERENT'}" + ("" if what == "cells" else f" ({x} / {y})")
          + (f" ({len(x)} / {len(y)})" if what == "cells" else ""))


def layers(ly):
    return {(i.layer, i.datatype): k for k, i in ((k, ly.get_info(k)) for k in ly.layer_indexes())}


la, lb = layers(a), layers(b)
if set(la) != set(lb):
    ok = False
    print(f"layer sets DIFFERENT: only recorded {sorted(set(la) - set(lb))}, only rebuilt {sorted(set(lb) - set(la))}")
for ld in sorted(set(la) & set(lb)):
    ra = db.Region(ta.begin_shapes_rec(la[ld])).merged()
    rb = db.Region(tb.begin_shapes_rec(lb[ld])).merged()
    x = ra ^ rb
    xa = x.area() * a.dbu * a.dbu
    texts = []
    for ly, top, k in ((a, ta, la[ld]), (b, tb, lb[ld])):
        s = set()
        it = top.begin_shapes_rec(k)
        it.shape_flags = db.Shapes.STexts
        while not it.at_end():
            t = it.shape().text.transformed(it.trans())
            s.add((t.string, t.x, t.y))
            it.next()
        texts.append(s)
    same = x.is_empty() and texts[0] == texts[1]
    ok &= same
    print(f"layer {ld[0]}/{ld[1]}: area_um2 {ra.area() * a.dbu * a.dbu:.6f} / {rb.area() * b.dbu * b.dbu:.6f} "
          f"xor_um2 {xa:.6f} texts {len(texts[0])} / {len(texts[1])} {'same' if same else 'DIFFERENT'}")
print("GDS-SAME" if ok else "GDS-DIFFERENT")
sys.exit(0 if ok else 1)
