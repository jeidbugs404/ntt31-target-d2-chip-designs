#!/usr/bin/env python3
"""Metal density of a finished IHP SG13G2 layout over its whole die (flow-r1): for Metal1..Metal5, TopMetal1/2 the
merged drawn area (layer/0), the merged fill area (layer/22) and their union, as a percentage of the top cell's
bounding box. Layer numbers come from the PDK's own KLayout map file (the 'NET,...' line is the drawn layer, the
'FILL' line the fill layer). IHP's density rules (Mn.j/k global 35-60 %, MnFil.h/k 25-75 % in any 800 x 800 um
window) apply to a whole chip; for a die smaller than the window the window is the die.
usage: metal_density.py LAYOUT.gds TECH.map [REPORT.json]      (runs with the klayout Python module)
  REPORT.json: ORFS's 6_report.json. When given, the top cell's bounding box must equal the reported die area
  (within 0.01 %), so that the percentages are over the die and not over a smaller extent of shapes; exit 1 if not.
A layer that the layout does not contain at all is reported as absent (its percentage then reads 0)."""
import json
import sys

import klayout.db as db

gds, mapfile = sys.argv[1:3]
report = sys.argv[3] if len(sys.argv) > 3 else None
metals = ["Metal1", "Metal2", "Metal3", "Metal4", "Metal5", "TopMetal1", "TopMetal2"]
drawn, fill = {}, {}
for line in open(mapfile):
    f = line.split()
    if len(f) == 4 and f[0] in metals:
        if f[1].startswith("NET"):
            drawn[f[0]] = (int(f[2]), int(f[3]))
        elif f[1] == "FILL":
            fill[f[0]] = (int(f[2]), int(f[3]))
assert set(drawn) == set(metals) == set(fill), (drawn, fill)
ly = db.Layout()
ly.read(gds)
top = ly.top_cell()
die = top.bbox()
die_area = die.area()
print(f"LAYOUT {gds} top={top.name} die_um={die.width() * ly.dbu:.3f}x{die.height() * ly.dbu:.3f}")
if report:
    rep_die = json.load(open(report, encoding="utf-8"))["finish__design__die__area"]
    bbox_um2 = die_area * ly.dbu * ly.dbu
    match = abs(bbox_um2 - rep_die) <= 1e-4 * rep_die
    print(f"DIE bbox_um2={bbox_um2:.3f} report_die_um2={rep_die} match={'yes' if match else 'NO'}")
    if not match:
        sys.exit(1)
for m in metals:
    regs, absent = {}, []
    for tag, (l, d) in (("drawn", drawn[m]), ("fill", fill[m])):
        idx = ly.find_layer(l, d)
        if idx is None:
            absent.append(tag)
            regs[tag] = db.Region()
        else:
            regs[tag] = db.Region(top.begin_shapes_rec(idx)).merged()
    union = (regs["drawn"] + regs["fill"]).merged()
    pct = {k: 100.0 * r.area() / die_area for k, r in (("drawn", regs["drawn"]), ("fill", regs["fill"]), ("union", union))}
    print(f"DENSITY {m} drawn={drawn[m][0]}/{drawn[m][1]} fill={fill[m][0]}/{fill[m][1]} "
          f"drawn_pct={pct['drawn']:.3f} fill_pct={pct['fill']:.3f} union_pct={pct['union']:.3f}"
          + (f" absent={','.join(absent)}" if absent else ""))
