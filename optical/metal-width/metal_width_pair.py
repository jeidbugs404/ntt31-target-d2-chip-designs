#!/usr/bin/env python3
"""Which edge pair gave exp07's 21/0 metal minimum width of 2.5 um on Target D2? (flow-r1)

Runs the sealed exp07 engine (exp07_foundry_drc_engine.audit_target_c_lnoi400) unchanged on a layout, with three
read-only wrappers: check_min_width_polygon records each polygon it is called for with the 2.0 um metal rule;
_seg_seg_dist_vec records the candidate edge pairs and distances (the engine's opposing-edge path); _pt_seg_dist2_vec
records vertex-to-edge distances (the engine's fallback for shapes with no opposing-edge pair inside its search
window, meant for triangles and tapers). For every metal polygon the script prints which path set its width and the
geometry that did: both edges (opposing-edge path) or the vertex and the edge (fallback), and the bounding box.
The path is the channel the engine recorded for the polygon (opposing edges when it recorded any); each row also says
whether the distance shown equals the width the engine reported (distance_equals_exp07_width), and the summary counts
those rows, so an attribution that does not explain the engine's number is visible.
usage: python3 metal_width_pair.py TLG_DIR LAYOUT.gds OUT.json   (OUT created exclusively)
"""
import json
import math
import sys

import numpy as np

tlg, gds, out = sys.argv[1:4]
sys.path.insert(0, tlg + "/exp07")
import exp07_foundry_drc_engine as d7  # noqa: E402

calls, current = [], {}
_cmw, _ssd, _psd = d7.check_min_width_polygon, d7._seg_seg_dist_vec, d7._pt_seg_dist2_vec


def pt_dist2(px, py, ax, ay, bx, by):
    r = _psd(px, py, ax, ay, bx, by)
    if current:
        current.setdefault("vertex_edge", []).append([np.array(a, float) for a in (px, py, ax, ay, bx, by, r)])
    return r


def seg_dist(ax, ay, bx, by, cx, cy, dx, dy):
    r = _ssd(ax, ay, bx, by, cx, cy, dx, dy)
    if current:
        current.setdefault("pairs", []).append([np.array(a, float) for a in (ax, ay, bx, by, cx, cy, dx, dy, r)])
    return r


def cmw(poly, min_w_um, *a, **k):
    if abs(min_w_um - 2.0) > 1e-12:
        return _cmw(poly, min_w_um, *a, **k)
    current.clear()
    current["pts"] = [(float(x), float(y)) for x, y in poly]
    res = _cmw(poly, min_w_um, *a, **k)
    calls.append({"pts": current["pts"], "pairs": current.get("pairs", []), "vertex_edge": current.get("vertex_edge", []),
                  "width": res["min_width_um"]})
    current.clear()
    return res


d7.check_min_width_polygon, d7._seg_seg_dist_vec, d7._pt_seg_dist2_vec = cmw, seg_dist, pt_dist2
res = d7.audit_target_c_lnoi400(gds)
rule = [r for r in res["rules"] if r["rule"].startswith("21/0 TL metal min width")][0]


def overlap(p, q, r, s):
    """Length of the overlap of segment rs projected onto the line of pq (0 when they are offset)."""
    u = np.array(q) - np.array(p)
    L = float(np.hypot(*u))
    u = u / L
    t = sorted([float(np.dot(np.array(r) - np.array(p), u)), float(np.dot(np.array(s) - np.array(p), u))])
    return max(0.0, min(L, t[1]) - max(0.0, t[0]))


rows = []
for i, c in enumerate(calls):
    xs, ys = [p[0] for p in c["pts"]], [p[1] for p in c["pts"]]
    row = {"index": i, "vertices": len(c["pts"]), "bbox_um": [min(xs), min(ys), max(xs), max(ys)],
           "exp07_width_um": c["width"]}
    if c["pairs"]:
        ax, ay, bx, by, cx, cy, dx, dy, r = c["pairs"][-1]
        j = int(np.argmin(r))
        e1 = ((ax[j], ay[j]), (bx[j], by[j]))
        e2 = ((cx[j], cy[j]), (dx[j], dy[j]))
        row.update({"path": "opposing-edge", "pair_distance_um": float(r[j]), "edge1": e1, "edge2": e2,
                    "edge1_len_um": math.dist(*e1), "edge2_len_um": math.dist(*e2),
                    "projected_overlap_um": overlap(e1[0], e1[1], e2[0], e2[1])})
    elif c["vertex_edge"]:
        best = min(((float(math.sqrt(max(0.0, v[6].min()))), k, int(np.argmin(v[6])))
                    for k, v in enumerate(c["vertex_edge"])))
        px, py, ax, ay, bx, by, _ = c["vertex_edge"][best[1]]
        j = best[2]
        row.update({"path": "fallback vertex-to-edge", "pair_distance_um": best[0], "vertex": (px[j], py[j]),
                    "edge1": ((ax[j], ay[j]), (bx[j], by[j])), "edge1_len_um": math.dist((ax[j], ay[j]), (bx[j], by[j]))})
    row["distance_equals_exp07_width"] = abs(row.get("pair_distance_um", math.inf) - row["exp07_width_um"]) <= 1e-9
    rows.append(row)
rows.sort(key=lambda r: r["exp07_width_um"])
summary = {"layout": gds, "rule": rule["rule"], "rule_status": rule["status"], "rule_detail": rule["detail"],
           "n_metal_polygons": len(rows), "widths_um": sorted({round(r["exp07_width_um"], 6) for r in rows}),
           "rows_whose_distance_equals_exp07_width": sum(r["distance_equals_exp07_width"] for r in rows),
           "polygons_by_width": rows}
with open(out, "x", encoding="utf-8") as fh:
    json.dump(summary, fh, indent=1, default=float)
print(rule["rule"], rule["status"], rule["detail"], "polygons", len(rows), "distinct widths", summary["widths_um"])
for r in rows[:6]:
    print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k not in ("edge1", "edge2", "vertex")},
          "vertex", [round(float(v), 4) for v in r.get("vertex", [])],
          "edge1", [tuple(round(float(v), 4) for v in p) for p in r.get("edge1", [])],
          "edge2", [tuple(round(float(v), 4) for v in p) for p in r.get("edge2", [])])
paths = {}
for r in rows:
    paths.setdefault((r.get("path"), round(r["exp07_width_um"], 6)), 0)
    paths[(r.get("path"), round(r["exp07_width_um"], 6))] += 1
print("PATHS", {f"{k[0]} @ {k[1]}": v for k, v in sorted(paths.items(), key=str)})
