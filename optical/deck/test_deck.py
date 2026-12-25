#!/usr/bin/env python3
"""Planted-violation tests for lnoi400_deck.py (KLayout Python module). Each case builds a small chip in memory,
plants one defect (or an at-threshold control) and asserts exactly which rules fail and which warnings appear.
usage: python3 test_deck.py DECK.py PDK_GDS_DIR PDK_LAYER_FILE [PDK_LAYER_FILE ...]
-> one line per case, exit 0 when all pass."""
import importlib.util
import os
import sys

import klayout.db as db

spec = importlib.util.spec_from_file_location("deck", sys.argv[1])
deck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deck)
PDK_DIR, PDK_LAYERS = sys.argv[2], sys.argv[3:]


def base(dbu=0.001):
    """A valid chip: the PDK frame cell copied from its reference GDS, one 1 um ridge on a 10 um slab, two 20 um TL
    strips 10 um apart."""
    ref = db.Layout()
    ref.read(os.path.join(PDK_DIR, "chip_frame.gds"))
    rtop = ref.top_cell()
    ly = db.Layout()
    ly.dbu = dbu
    u = int(round(1 / dbu))
    L = {k: ly.layer(*k) for k in ((2, 0), (3, 0), (6, 0), (6, 1), (21, 0))}
    top = ly.create_cell("TOP")
    fr = ly.create_cell(rtop.name)
    fr.copy_tree(rtop)
    top.insert(db.CellInstArray(fr.cell_index(), db.Trans()))
    top.shapes(L[(2, 0)]).insert(db.Box(0, 0, 100 * u, 1 * u))
    top.shapes(L[(3, 0)]).insert(db.Box(-5 * u, -4500 * u // 1000, 105 * u, 5500 * u // 1000))
    top.shapes(L[(21, 0)]).insert(db.Box(0, 20 * u, 100 * u, 40 * u))
    top.shapes(L[(21, 0)]).insert(db.Box(0, 50 * u, 100 * u, 70 * u))
    return ly, top, L, u


def ridge_pad(top, L, u, x0):
    """A second slab island at x0 (um) for ridge-only defects, so they never touch the base waveguide."""
    top.shapes(L[(3, 0)]).insert(db.Box(x0 * u, -20 * u, (x0 + 40) * u, 20 * u))


def poly(pts):
    return db.Polygon([db.Point(x, y) for x, y in pts])


CASES = []


def case(name, fails=(), warns=()):
    def deco(fn):
        CASES.append((name, fn, set(fails), set(warns)))
        return fn
    return deco


@case("valid base chip")
def _(ly, top, L, u): pass


@case("R1 45-degree cell reference", fails={"R1"})
def _(ly, top, L, u):
    c = ly.create_cell("rot45")
    c.shapes(L[(3, 0)]).insert(db.Box(0, 0, 5 * u, 5 * u))
    top.insert(db.DCellInstArray(c.cell_index(), db.DCplxTrans(1.0, 45.0, False, 500.0, 500.0)))


@case("R1 control: 90-degree cell reference")
def _(ly, top, L, u):
    c = ly.create_cell("rot90")
    c.shapes(L[(3, 0)]).insert(db.Box(0, 0, 5 * u, 5 * u))
    top.insert(db.CellInstArray(c.cell_index(), db.Trans(db.Trans.R90, db.Vector(500 * u, 500 * u))))


@case("R1 off-grid vertex at dbu 0.0005", fails={"R1"})
def _(ly, top, L, u):
    top.shapes(L[(3, 0)]).insert(db.Box(1000 * u + 1, 0, 1010 * u, 10 * u))


@case("R1 control: on-grid at dbu 0.0005")
def _(ly, top, L, u):
    top.shapes(L[(3, 0)]).insert(db.Box(1000 * u + 2, 0, 1010 * u, 10 * u))


@case("R1 off-grid vertex hidden under another shape of the same layer at dbu 0.0005", fails={"R1"})
def _(ly, top, L, u):
    top.shapes(L[(3, 0)]).insert(db.Box(1000 * u, 0, 1020 * u, 20 * u))
    top.shapes(L[(3, 0)]).insert(db.Box(1005 * u + 1, 5 * u, 1010 * u, 10 * u))


@case("R1 off-grid text at dbu 0.0005", fails={"R1"})
def _(ly, top, L, u):
    top.shapes(ly.layer(201, 0)).insert(db.Text("LABEL", db.Trans(db.Vector(2000 * u + 1, 0))))


@case("R2 6/0 contour 1 um short", fails={"R2"}, warns={"W2"})
def _(ly, top, L, u):
    for c in ly.each_cell():
        c.clear(L[(6, 0)])
    fr = [c for c in ly.each_cell() if c.name.startswith("chip_frame")][0]
    fr.shapes(L[(6, 0)]).insert(db.Box(-5000 * u, -2475 * u, 4999 * u, 2475 * u))


@case("R3 TL box past the usable edge (x to 4960 um)", fails={"R3"})
def _(ly, top, L, u):
    top.shapes(L[(21, 0)]).insert(db.Box(4900 * u, 1000 * u, 4960 * u, 1020 * u))


@case("R3 control: TL box ending exactly at 4950 um")
def _(ly, top, L, u):
    top.shapes(L[(21, 0)]).insert(db.Box(4900 * u, 1000 * u, 4950 * u, 1020 * u))


@case("R3 text outside the usable area", fails={"R3"})
def _(ly, top, L, u):
    top.shapes(ly.layer(201, 0)).insert(db.Text("LABEL", db.Trans(db.Vector(0, 2440 * u))))


@case("R4 ridge strip 0.20 um wide", fails={"R4"})
def _(ly, top, L, u):
    ridge_pad(top, L, u, 1000)
    top.shapes(L[(2, 0)]).insert(db.Box(1010 * u, 0, 1020 * u, 200))


@case("R4 control: ridge strip 0.25 um wide")
def _(ly, top, L, u):
    ridge_pad(top, L, u, 1000)
    top.shapes(L[(2, 0)]).insert(db.Box(1010 * u, 0, 1020 * u, 250))


@case("R4 16 nm sliver spike on a ridge", fails={"R4"})
def _(ly, top, L, u):
    top.shapes(L[(2, 0)]).insert(poly([(50 * u, 1 * u), (50 * u + 16, 1 * u), (50 * u, 1 * u + 500)]))


@case("R4 30-degree ridge tip", fails={"R4"})
def _(ly, top, L, u):
    ridge_pad(top, L, u, 1000)
    top.shapes(L[(2, 0)]).insert(poly([(1010 * u, 0), (1020 * u, 0), (1010 * u, 5774)]))


@case("R4 control: 2 um ridge rotated 37 degrees (grid-snapped corners)")
def _(ly, top, L, u):
    ridge_pad(top, L, u, 1000)
    t = db.ICplxTrans(1.0, 37.0, False, 1020 * u, 0)
    top.shapes(L[(2, 0)]).insert(db.Polygon(db.Box(-5 * u, -1 * u, 5 * u, 1 * u)).transformed(t))


@case("R5 ridge gap 0.20 um", fails={"R5"})
def _(ly, top, L, u):
    ridge_pad(top, L, u, 1000)
    top.shapes(L[(2, 0)]).insert(db.Box(1010 * u, 0, 1015 * u, 1 * u))
    top.shapes(L[(2, 0)]).insert(db.Box(1015 * u + 200, 0, 1025 * u, 1 * u))


@case("R5 control: ridge gap 0.25 um")
def _(ly, top, L, u):
    ridge_pad(top, L, u, 1000)
    top.shapes(L[(2, 0)]).insert(db.Box(1010 * u, 0, 1015 * u, 1 * u))
    top.shapes(L[(2, 0)]).insert(db.Box(1015 * u + 250, 0, 1025 * u, 1 * u))


@case("R5 16 nm wedge notch, 0.5 um deep", fails={"R5"})
def _(ly, top, L, u):
    ridge_pad(top, L, u, 1000)
    top.shapes(L[(2, 0)]).insert(poly([(1010 * u, 0), (1020 * u, 0), (1020 * u, 1 * u), (1015 * u + 16, 1 * u),
                                       (1015 * u, 500), (1015 * u, 1 * u), (1010 * u, 1 * u)]))


@case("R5 joint with crossed end faces, 1 nm mouth (D2 class)", fails={"R5"})
def _(ly, top, L, u):
    ridge_pad(top, L, u, 1000)
    x = 1015 * u
    top.shapes(L[(2, 0)]).insert(poly([(1010 * u, 0), (x + 1, 0), (x - 1, 1 * u), (1010 * u, 1 * u)]))
    top.shapes(L[(2, 0)]).insert(db.Box(x, 0, 1020 * u, 1 * u))


@case("R5 2 nm slot across a ridge joint", fails={"R5"})
def _(ly, top, L, u):
    ridge_pad(top, L, u, 1000)
    top.shapes(L[(2, 0)]).insert(db.Box(1010 * u, 0, 1015 * u, 1 * u))
    top.shapes(L[(2, 0)]).insert(db.Box(1015 * u + 2, 0, 1020 * u, 1 * u))


@case("R5 ridge boxes touching at one corner (also a zero-width neck: R4)", fails={"R4", "R5"})
def _(ly, top, L, u):
    ridge_pad(top, L, u, 1000)
    top.shapes(L[(2, 0)]).insert(db.Box(1010 * u, 0, 1015 * u, 1 * u))
    top.shapes(L[(2, 0)]).insert(db.Box(1015 * u, 1 * u, 1020 * u, 2 * u))


@case("R5 control: overlapping joint (pieces overlap 10 nm)")
def _(ly, top, L, u):
    ridge_pad(top, L, u, 1000)
    top.shapes(L[(2, 0)]).insert(db.Box(1010 * u, 0, 1015 * u + 10, 1 * u))
    top.shapes(L[(2, 0)]).insert(db.Box(1015 * u, 0, 1020 * u, 1 * u))


@case("R6 ridge off the slab", fails={"R6"})
def _(ly, top, L, u):
    top.shapes(L[(2, 0)]).insert(db.Box(2000 * u, 0, 2010 * u, 1 * u))


@case("R7 TL strip 1.9 um wide", fails={"R7"})
def _(ly, top, L, u):
    top.shapes(L[(21, 0)]).insert(db.Box(0, 200 * u, 100 * u, 200 * u + 1900))


@case("R7 control: TL strip 2.0 um wide")
def _(ly, top, L, u):
    top.shapes(L[(21, 0)]).insert(db.Box(0, 200 * u, 100 * u, 202 * u))


@case("R8 TL gap 3.7 um", fails={"R8"})
def _(ly, top, L, u):
    top.shapes(L[(21, 0)]).insert(db.Box(0, 200 * u, 100 * u, 220 * u))
    top.shapes(L[(21, 0)]).insert(db.Box(0, 220 * u + 3700, 100 * u, 240 * u))


@case("R8 control: TL gap 3.8 um")
def _(ly, top, L, u):
    top.shapes(L[(21, 0)]).insert(db.Box(0, 200 * u, 100 * u, 220 * u))
    top.shapes(L[(21, 0)]).insert(db.Box(0, 220 * u + 3800, 100 * u, 240 * u))


@case("R8 overlapping TL shapes", fails={"R8"})
def _(ly, top, L, u):
    top.shapes(L[(21, 0)]).insert(db.Box(50 * u, 25 * u, 150 * u, 35 * u))


@case("R9 TL 0.9 um from a routing ridge", fails={"R9"})
def _(ly, top, L, u):
    top.shapes(L[(21, 0)]).insert(db.Box(0, 1 * u + 900, 100 * u, 10 * u))


@case("R9 control: TL 1.0 um from a routing ridge")
def _(ly, top, L, u):
    top.shapes(L[(21, 0)]).insert(db.Box(0, 2 * u, 100 * u, 10 * u))


@case("R9 TL over a ridge", fails={"R9"})
def _(ly, top, L, u):
    top.shapes(L[(21, 0)]).insert(db.Box(40 * u, -2 * u, 60 * u, 3 * u))


@case("W1 text on layer 100/0 (not in the PDK map)", warns={"W1"})
def _(ly, top, L, u):
    top.shapes(ly.layer(100, 0)).insert(db.Text("TARGET", db.Trans(db.Vector(0, 2000 * u))))


@case("W2 PDK-named cell that differs from the reference", fails={"R6"}, warns={"W2"})
def _(ly, top, L, u):
    c = ly.create_cell("mmi2x2optimized1550_FAKE")
    c.shapes(L[(2, 0)]).insert(db.Box(0, 0, 10 * u, 1 * u))  # not on slab, and not exempt because it differs
    top.insert(db.CellInstArray(c.cell_index(), db.Trans(db.Vector(3000 * u, 0))))


@case("W3 slab wedge notch is reported, not gated", warns={"W3"})
def _(ly, top, L, u):
    top.shapes(L[(3, 0)]).insert(poly([(3000 * u, 0), (3010 * u, 0), (3010 * u, 10 * u), (3005 * u + 100, 10 * u),
                                       (3005 * u, 5 * u), (3005 * u, 10 * u), (3000 * u, 10 * u)]))


def main():
    failures = 0
    for name, fn, want_fail, want_warn in CASES:
        dbu = 0.0005 if "dbu 0.0005" in name else 0.001
        ly, top, L, u = base(dbu)
        fn(ly, top, L, u)
        summary, _ = deck.check_layout(ly, PDK_DIR, PDK_LAYERS, name=name, probes=False)
        got_fail = {r for r, v in summary["rules"].items() if not v["pass"]}
        got_warn = {w["id"] for w in summary["warnings"]}
        w3 = [w for w in summary["warnings"] if w["id"] == "W3"]  # always present; counts only when dirty
        w3_dirty = any(sum(w["counts"].values()) > 0 for w in w3)
        got_warn = {w for w in got_warn if w != "W3"} | ({"W3"} if w3_dirty else set())
        ok = got_fail == want_fail and got_warn == want_warn
        failures += not ok
        detail = {r: {k: v for k, v in summary["rules"][r].items() if k in ("violations", "width_markers",
                                                                           "space_markers", "spikes", "notches",
                                                                           "touches")}
                  for r in sorted(got_fail)}
        print(f"{'PASS' if ok else 'FAIL'} {name}: failing={sorted(got_fail)} warnings={sorted(got_warn)} {detail}")
    print(f"TEST-SUMMARY cases={len(CASES)} failures={failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
