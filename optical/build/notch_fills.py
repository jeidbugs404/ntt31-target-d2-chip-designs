#!/usr/bin/env python3
"""Compute exact fill polygons for the joint defects of the Target-D2 layout (KLayout Python module 0.30.x).

Our generator builds each waveguide route from separate pieces (straights, bends, tapers). Where two pieces meet,
their end faces can sit up to a few nanometres apart and up to about 2 degrees off each other, so the merged
mask is left with defects no wider than a few nanometres:
  notch: the faces cross, so one half of the joint overlaps and the other half leaves an open wedge (on the
         boundary: a sharp concave fold-back vertex, the apex, between two edges of the wedge);
  slot:  the faces do not touch over part of the joint, leaving a thin gap between two facing edges.
A width/space check counts both as space violations (KLayout reports them at zero or a few nm distance).
This tool fills exactly those wedges and slots, nothing else, per layer:
  notch fill = triangle (previous vertex, apex, next vertex) when the angle at the apex is below --max-angle
               and the triangle lies outside the shape (concave fold-back), with a mouth of at most --max-gap;
  slot fill  = the quadrilateral spanned by the two facing edges of a space marker whose distance is positive
               and at most --max-gap and whose edges are within --max-angle of antiparallel.
--layers gives each layer its own --max-gap limit (LAYER/DATATYPE:MICRONS). It repeats until a pass finds nothing
(at most 4 passes) and reports what remains for the deck to judge.
Output: JSON (created exclusively) with integer database-unit polygons per layer and a summary.
usage: python3 notch_fills.py IN.gds OUT.json [--layers 2/0:0.02,3/0:0.25] [--max-angle 5]
"""
import argparse
import hashlib
import json
import math
import sys

import klayout.db as db


def contours(poly):
    """Yield (points, is_hole) for the hull and every hole of a polygon."""
    yield list(poly.each_point_hull()), False
    for h in range(poly.holes()):
        yield list(poly.each_point_hole(h)), True


def signed_area2(pts):
    return sum(pts[i - 1].x * pts[i].y - pts[i].x * pts[i - 1].y for i in range(len(pts)))


def notch_triangles(region, max_angle, max_gap):
    out = []
    for poly in region.each():
        for pts, is_hole in contours(poly):
            n = len(pts)
            if n < 3:
                continue
            # material lies on the left of a counter-clockwise hull and of a clockwise hole
            ccw = (signed_area2(pts) > 0) != is_hole
            for i in range(n):
                a, p, b = pts[i - 1], pts[i], pts[(i + 1) % n]
                d1 = (p.x - a.x, p.y - a.y)
                d2 = (b.x - p.x, b.y - p.y)
                turn = d1[0] * d2[1] - d1[1] * d2[0]
                reflex = turn < 0 if ccw else turn > 0
                if not reflex:
                    continue
                u = (a.x - p.x, a.y - p.y)
                v = (b.x - p.x, b.y - p.y)
                ang = math.degrees(math.atan2(abs(u[0] * v[1] - u[1] * v[0]), u[0] * v[0] + u[1] * v[1]))
                mouth = math.hypot(a.x - b.x, a.y - b.y)
                if ang < max_angle and mouth <= max_gap:
                    out.append(db.Polygon([a, p, b]))
    return out


def slot_quads(region, max_angle, max_gap, check_dbu):
    out = []
    cos_lim = math.cos(math.radians(max_angle))
    for ep in region.space_check(check_dbu).each():
        d = ep.distance()
        if not (0 < d <= max_gap):
            continue
        e1, e2 = ep.first, ep.second
        l1, l2 = e1.length(), e2.length()
        if l1 == 0 or l2 == 0:
            continue
        c = ((e1.dx() * e2.dx() + e1.dy() * e2.dy()) / (l1 * l2))
        if c <= -cos_lim:  # antiparallel within max_angle: the two faces of a slot
            out.append(ep.polygon(0))
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("gds")
    ap.add_argument("out_json")
    ap.add_argument("--layers", default="2/0:0.02,3/0:0.25")
    ap.add_argument("--max-angle", type=float, default=5.0)
    ap.add_argument("--check-um", type=float, default=0.25)
    a = ap.parse_args(argv)
    ly = db.Layout()
    ly.read(a.gds)
    tops = list(ly.top_cells())
    assert len(tops) == 1, "expected one top cell"
    top = tops[0]
    dbu = ly.dbu
    check = int(round(a.check_um / dbu))
    result = {"input": a.gds, "input_sha256": hashlib.sha256(open(a.gds, "rb").read()).hexdigest(),
              "dbu_um": dbu, "top_cell": top.name,
              "params": {"max_angle_deg": a.max_angle, "layers": a.layers, "check_um": a.check_um},
              "layers": {}, "summary": {}}
    for item in a.layers.split(","):
        spec, gap_um = item.split(":")
        max_gap = float(gap_um) / dbu
        L, T = (int(x) for x in spec.split("/"))
        li = ly.find_layer(L, T)
        if li is None:
            continue
        orig = db.Region(top.begin_shapes_rec(li)).merged()
        M = orig.dup()
        fills, passes = [], []
        for k in range(4):
            tri = notch_triangles(M, a.max_angle, max_gap)
            quad = slot_quads(M, a.max_angle, max_gap, check)
            new = tri + quad
            passes.append({"pass": k + 1, "notch_triangles": len(tri), "slot_quads": len(quad),
                           "space_markers_before": M.space_check(check).count()})
            if not new:
                break
            fills += new
            add = db.Region()
            for p in new:
                add.insert(p)
            M = (M + add).merged()
        F = db.Region()
        for p in fills:
            F.insert(p)
        overlap = (F.merged() & orig).area() * dbu * dbu
        added = (M - orig).area() * dbu * dbu
        removed = (orig - M).area() * dbu * dbu
        widest = 0.0
        for p in fills:  # widest fill = largest inscribed distance proxy: 2*area/longest side
            pts = list(p.each_point_hull())
            longest = max(math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y) for i in range(len(pts)))
            widest = max(widest, 2.0 * p.area() / longest * dbu if longest else 0.0)
        res_space = M.space_check(check)
        res_width = M.width_check(check, ignore_angle=80)
        result["layers"][spec] = [[[q.x, q.y] for q in p.each_point_hull()] for p in fills]
        result["summary"][spec] = {
            "fills": len(fills), "passes": passes,
            "fill_area_um2": round(F.area() * dbu * dbu, 6), "added_area_um2": round(added, 6),
            "removed_area_um2": round(removed, 6), "fill_overlap_with_original_um2": round(overlap, 6),
            "widest_fill_um": round(widest, 4),
            "residual_space_markers": res_space.count(),
            "residual_space_examples": [str(e.to_dtype(dbu)) for e in list(res_space.each())[:6]],
            "residual_width_markers_80deg": res_width.count(),
            "merged_polygons_before_after": [orig.count(), M.count()],
        }
        print(spec, json.dumps(result["summary"][spec]))
    with open(a.out_json, "x") as f:
        json.dump(result, f)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
