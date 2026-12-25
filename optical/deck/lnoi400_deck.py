#!/usr/bin/env python3
"""LNOI400 layout rule deck (flow-r1, deck r3) for KLayout's Python module (klayout.db 0.30.x).

Nine gating rules: the LNOI400 rule set our exp07 engine applied to the Target-D2 chiplet (stage 7b), written
again from scratch on KLayout's geometry engine. Three warnings carry no gate:
  W1 shapes or texts on a layer that is not in the PDK layer map (lxt_pdk_gf lnoi400/layers.yaml and the
     LayerMapLNOI400 class of lnoi400/tech.py);
  W2 a cell named like a PDK cell whose content differs from the PDK reference GDS (it then also loses the
     PDK-cell exemption of R6);
  W3 a census of the 3/0 slab outline (width, space, sharp corners). No LNOI400 slab rule is published and exp07
     applied none, so it is reported, not gated.
Layer numbers come from lxt_pdk_gf lnoi400/tech.py and layers.yaml, the frame from gds_ref/lnoi400/chip_frame.gds.
Luxtelligence ships no DRC deck, so every threshold here is ours; RULES lists each value and its source.

How width and space are measured (the same for every layer):
  * KLayout Euclidean width_check / space_check on the merged layer, with corners of 80 degrees or more left out
    (ignore_angle=80). Shapes rotated off-axis get corners of 89.8-90.2 degrees once snapped to the 1 nm grid;
    KLayout's default (90) reports every one below 90 as a zero-distance violation (first run: 3764 such markers
    on the ridge layer, none a real defect).
  * plus a vertex scan: a convex corner sharper than 80 degrees is a spike (width rule), a concave corner sharper
    than 80 degrees a notch (space rule). This also catches notches whose mouth is a single database unit, which
    KLayout's space check reports only as an edge-to-point pair that the 80-degree setting would drop.
  * plus a touch scan for the space rules: a vertex shared by two merged polygons, or visited twice by one outline
    (shapes that meet only at a corner), is a zero-width contact and counts as a space violation.

usage: python3 lnoi400_deck.py LAYOUT.gds OUTDIR --pdk-gds-dir DIR --pdk-layers layers.yaml [tech.py ...]
Writes OUTDIR/drc_report.lyrdb (KLayout marker database) and OUTDIR/drc_summary.json, both created exclusively.
Exit 0: every rule passes. 1: a rule fails. 2: the layout could not be read.
"""
from __future__ import annotations

import collections
import hashlib
import json
import math
import os
import re
import sys
import time

import klayout.db as db
import klayout.rdb as rdb

DECK_REVISION = "r3"
LN_RIDGE, LN_SLAB, TL = (2, 0), (3, 0), (21, 0)
FRAME_CONTOUR, FRAME_EXCLUSION = (6, 0), (6, 1)
FRAME_LAYERS = {FRAME_CONTOUR, FRAME_EXCLUSION}
CORNER_LIMIT_DEG = 80.0

# PDK cell name prefix -> reference file in lxt_pdk_gf gds_ref/lnoi400/
PDK_CELLS = {
    "chip_frame": "chip_frame.gds",
    "mmi2x2optimized1550": "mmi2x2_optimized1550.gds",
    "gc_focusing_1550": "gc_focusing_1550.gds",
    "eo_phase_shifter": "eo_phase_shifter.gds",
}

RULES = {  # id: (description, threshold, source)
    "R1": ("1 nm design grid on every layer; cell references only rotate by multiples of 90 deg at unit scale",
           0.001, "exp07 GRID_UM; the PDK reference GDS files use a 1 nm database unit"),
    "R2": ("6/0 chip contour is one 10000 x 4950 um box and 6/1 exclusion zone one 10100 x 5050 um box, both "
           "centred on the origin", None, "lxt_pdk_gf gds_ref/lnoi400/chip_frame.gds; tech.py CHIP_CONTOUR, "
           "CHIP_EXCLUSION_ZONE"),
    "R3": ("every drawn shape (all layers but 6/0 and 6/1) and every text lies inside the usable area "
           "[-4950, 4950] x [-2425, 2425] um", (-4950.0, -2425.0, 4950.0, 2425.0), "exp07 C_USABLE_* (our choice: "
           "the 6/0 contour less 50 um on each side)"),
    "R4": ("2/0 LN ridge minimum width, and no ridge spike sharper than 80 deg", 0.25, "exp07 rule set (our choice)"),
    "R5": ("2/0 LN ridge minimum space (between and within merged shapes), no ridge notch sharper than 80 deg and "
           "no ridge shapes meeting only at a corner", 0.25, "exp07 rule set (our choice)"),
    "R6": ("3/0 LN slab covers every user-drawn 2/0 ridge (PDK cells proven identical to the reference are exempt)",
           None, "exp07 rule set (our choice)"),
    "R7": ("21/0 TL metal minimum width, and no metal spike sharper than 80 deg", 2.0, "exp07 rule set (our choice)"),
    "R8": ("21/0 TL metal minimum space, no metal notch sharper than 80 deg, no metal shapes meeting only at a "
           "corner, and no overlapping TL shapes", 3.8, "exp07 rule set (our choice)"),
    "R9": ("21/0 TL metal to 2/0 ridge clearance: 0.50 um to ridges inside EO phase-shifter cells, 1.00 um to "
           "every other ridge; no TL shape over a ridge", (0.50, 1.00),
           "exp07 rule set (our choice); tech.py tl_separation = 1000 nm is the vertical metal-to-ridge spacing"),
}


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pdk_layer_map(paths) -> set:
    """Layer/datatype pairs named in layers.yaml ('layer: [a, b]') or tech.py ('NAME: Layer = (a, b)')."""
    known = set()
    for path in ([paths] if isinstance(paths, str) else paths):
        text = open(path, encoding="utf-8").read()
        known |= {(int(a), int(b)) for a, b in re.findall(r"layer:\s*\[\s*(\d+)\s*,\s*(\d+)\s*\]", text)}
        known |= {(int(a), int(b)) for a, b in re.findall(r":\s*Layer\s*=\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", text)}
    return known


def layer_region(ly, cell, ld, exclude=()):
    li = ly.find_layer(*ld)
    if li is None:
        return db.Region()
    it = cell.begin_shapes_rec(li)
    if exclude:
        it.unselect_cells(sorted(exclude))
    return db.Region(it)


def min_distance_um(edge_pairs, dbu, positive_only=False):
    best = None
    for ep in edge_pairs.each():
        d = ep.distance()
        if positive_only and d == 0:
            continue
        best = d if best is None else min(best, d)
    return None if best is None else best * dbu


def sharp_vertices(region, limit_deg):
    """Corners of the merged outline sharper than limit_deg: (convex spikes, concave notches, touches), as lists of
    (point, angle_deg). Material lies on the left of a counter-clockwise hull and of a clockwise hole. A touch is a
    vertex that appears more than once among all outlines (shapes meeting only at that point)."""
    spikes, notches = [], []
    seen = collections.Counter()
    for poly in region.each():
        conts = [(list(poly.each_point_hull()), False)] + [(list(poly.each_point_hole(h)), True)
                                                            for h in range(poly.holes())]
        for pts, is_hole in conts:
            n = len(pts)
            seen.update((p.x, p.y) for p in pts)
            if n < 3:
                continue
            area2 = sum(pts[i - 1].x * pts[i].y - pts[i].x * pts[i - 1].y for i in range(n))
            material_left = (area2 > 0) != is_hole
            for i in range(n):
                a, p, b = pts[i - 1], pts[i], pts[(i + 1) % n]
                u = (a.x - p.x, a.y - p.y)
                v = (b.x - p.x, b.y - p.y)
                ang = math.degrees(math.atan2(abs(u[0] * v[1] - u[1] * v[0]), u[0] * v[0] + u[1] * v[1]))
                if ang >= limit_deg:
                    continue
                turn = (p.x - a.x) * (b.y - p.y) - (p.y - a.y) * (b.x - p.x)
                convex = turn > 0 if material_left else turn < 0
                (spikes if convex else notches).append((p, ang))
    touches = [(db.Point(x, y), 0.0) for (x, y), k in sorted(seen.items()) if k > 1]
    return spikes, notches, touches


def vertex_region(vertices):
    r = db.Region()
    for p, _ in vertices:
        r.insert(db.Box(p.x - 1, p.y - 1, p.x + 1, p.y + 1))
    return r


def cell_differences(la, ca, lb, cb):
    """Per-layer XOR area (um^2) between cell ca of layout la and cell cb of layout lb (compared in microns, so the
    two layouts may use different database units); {} means identical."""
    scale = lb.dbu / la.dbu
    infos = {(la.get_info(i).layer, la.get_info(i).datatype) for i in la.layer_indexes()}
    infos |= {(lb.get_info(i).layer, lb.get_info(i).datatype) for i in lb.layer_indexes()}
    diffs = {}
    for ld in sorted(infos):
        rb = layer_region(lb, cb, ld)
        if abs(scale - 1.0) > 1e-12:
            rb = rb.transformed(db.ICplxTrans(scale))
        x = layer_region(la, ca, ld) ^ rb
        if not x.is_empty():
            diffs[f"{ld[0]}/{ld[1]}"] = round(x.area() * la.dbu * la.dbu, 6)
    return diffs


def check_layout(ly, pdk_gds_dir, pdk_layers, name="layout", probes=True):
    t0 = time.time()
    dbu = ly.dbu
    um = lambda v: int(round(v / dbu))  # noqa: E731
    tops = list(ly.top_cells())
    if len(tops) != 1:
        raise ValueError(f"expected one top cell, found {[c.name for c in tops]}")
    top = tops[0]
    report = rdb.ReportDatabase(f"LNOI400 deck {DECK_REVISION}: {name}")
    report.top_cell_name = top.name
    rcell = report.create_cell(top.name)
    to_um = db.CplxTrans(dbu)
    rules, warnings = {}, []

    def mark(cat_name, items):
        cat = report.create_category(cat_name)
        if items is not None and not items.is_empty():
            report.create_items(rcell.rdb_id(), cat.rdb_id(), to_um, items)

    # ---- PDK cells: prove identity with the reference GDS before exempting them anywhere
    pdk_cells, exempt = [], set()
    for c in ly.each_cell():
        for prefix, fname in PDK_CELLS.items():
            if c.name.startswith(prefix):
                ref = db.Layout()
                ref.read(os.path.join(pdk_gds_dir, fname))
                rtops = list(ref.top_cells())
                diffs = cell_differences(ly, c, ref, rtops[0]) if len(rtops) == 1 else {"reference": "no single top"}
                pdk_cells.append({"cell": c.name, "reference": fname, "identical": not diffs, "xor_area_um2": diffs})
                if diffs:
                    warnings.append({"id": "W2", "detail": f"cell {c.name} differs from {fname}: {diffs}"})
                else:
                    exempt.add(c.cell_index())
    eo_cells = {c.cell_index() for c in ly.each_cell() if c.name.startswith("eo_phase_shifter")}
    footprint = db.Region()  # verified PDK instances (frame excluded), for the measured-minimum split only
    it = top.begin_instances_rec()
    while not it.at_end():
        ci = it.inst_cell()
        if ci.cell_index() in exempt and not ci.name.startswith("chip_frame"):
            footprint.insert((it.trans() * it.inst_trans() * ci.bbox()))
        it.next()

    ridge_raw = layer_region(ly, top, LN_RIDGE)
    ridge = ridge_raw.merged()
    slab = layer_region(ly, top, LN_SLAB).merged()
    metal_raw = layer_region(ly, top, TL)
    metal = metal_raw.merged()
    A = CORNER_LIMIT_DEG

    # ---- R1 grid
    GRID = RULES["R1"][1]
    ratio = GRID / dbu
    steps = int(round(ratio))
    bad = []
    if steps < 1 or abs(ratio - steps) > 1e-9:
        bad.append(f"database unit {dbu} um is not an integer fraction of the {GRID} um grid")
    it = top.begin_instances_rec()
    n_inst = 0
    while not it.at_end():
        t = it.inst_trans()
        n_inst += 1
        dx, dy = t.disp.x, t.disp.y
        on_grid = dx == round(dx) and dy == round(dy) and round(dx) % max(steps, 1) == 0 and round(dy) % max(steps, 1) == 0
        if not t.is_ortho() or abs(t.mag - 1.0) > 1e-12 or not on_grid:
            bad.append(f"reference to {it.inst_cell().name}: {t}")
        it.next()
    # Every vertex of every shape, layer by layer and unmerged: a merged view would hide vertices that lie inside
    # other shapes (the 6/0 and 6/1 frame boxes cover the whole chip). At a 1 nm database unit steps == 1 and every
    # stored coordinate is on the grid by construction.
    offgrid = db.EdgePairs()
    if steps > 1:
        for li in ly.layer_indexes():
            r = db.Region(top.begin_shapes_rec(li))
            r.merged_semantics = False
            offgrid += r.grid_check(steps, steps)
            for tx in db.Texts(top.begin_shapes_rec(li)).each():
                if tx.x % steps or tx.y % steps:
                    bad.append(f"text {tx.string!r} at ({tx.x * dbu}, {tx.y * dbu}) off the {GRID} um grid")
        if not offgrid.is_empty():
            bad.append(f"{offgrid.count()} vertices off the {GRID} um grid")
    mark("R1 grid", offgrid)
    rules["R1"] = {"pass": not bad, "violations": len(bad), "detail": bad[:20] or [f"{n_inst} references checked"]}

    # ---- R2 frame
    want = {FRAME_CONTOUR: (10000.0, 4950.0), FRAME_EXCLUSION: (10100.0, 5050.0)}
    bad = []
    for ld, (w, h) in want.items():
        r = layer_region(ly, top, ld).merged()
        bb = r.bbox()
        ok = (r.count() == 1 and r.is_box() and bb.width() == um(w) and bb.height() == um(h)
              and bb.center().x == 0 and bb.center().y == 0)
        if not ok:
            bad.append(f"{ld[0]}/{ld[1]}: {r.count()} shape(s), bbox {bb.to_dtype(dbu) if not r.is_empty() else None}")
            mark(f"R2 frame {ld[0]}/{ld[1]}", r)
    frame_ref = [p for p in pdk_cells if p["cell"].startswith("chip_frame")]
    rules["R2"] = {"pass": not bad, "violations": len(bad), "detail": bad or ["both boxes exact"],
                   "frame_cell_identical_to_pdk": [p["identical"] for p in frame_ref]}

    # ---- R3 usable area
    x0, y0, x1, y1 = RULES["R3"][1]
    usable = db.Region(db.Box(um(x0), um(y0), um(x1), um(y1)))
    drawn = db.Region()
    for li in ly.layer_indexes():
        info = ly.get_info(li)
        if (info.layer, info.datatype) not in FRAME_LAYERS:
            drawn += db.Region(top.begin_shapes_rec(li))
    outside = drawn - usable
    texts_out = []
    for li in ly.layer_indexes():
        for tx in db.Texts(top.begin_shapes_rec(li)).each():
            if not (um(x0) <= tx.x <= um(x1) and um(y0) <= tx.y <= um(y1)):
                texts_out.append(f"text {tx.string!r} at ({tx.x * dbu}, {tx.y * dbu})")
    mark("R3 outside usable area", outside)
    n_out = drawn.interacting(outside).count() if not outside.is_empty() else 0
    rules["R3"] = {"pass": outside.is_empty() and not texts_out, "violations": n_out + len(texts_out),
                   "detail": texts_out[:20]}

    def width_rule(rid, region, label):
        thr = RULES[rid][1]
        v = region.width_check(um(thr), ignore_angle=A)
        spikes, _, _ = sharp_vertices(region, A)
        mark(f"{rid} {label} width", v)
        mark(f"{rid} {label} spike", vertex_region(spikes))
        return {"pass": v.is_empty() and not spikes, "violations": v.count() + len(spikes),
                "width_markers": v.count(), "spikes": len(spikes),
                "sharpest_spike_deg": round(min((a for _, a in spikes), default=180.0), 3)}

    def space_rule(rid, region, label):
        thr = RULES[rid][1]
        v = region.space_check(um(thr), ignore_angle=A)
        _, notches, touches = sharp_vertices(region, A)
        mark(f"{rid} {label} space", v)
        mark(f"{rid} {label} notch", vertex_region(notches))
        mark(f"{rid} {label} touch", vertex_region(touches))
        return {"pass": v.is_empty() and not notches and not touches,
                "violations": v.count() + len(notches) + len(touches),
                "space_markers": v.count(), "notches": len(notches), "touches": len(touches),
                "sharpest_notch_deg": round(min((a for _, a in notches), default=180.0), 3)}

    # ---- R4 / R5 ridge width and space
    rules["R4"] = width_rule("R4", ridge, "ridge")
    rules["R5"] = space_rule("R5", ridge, "ridge")
    rules["R5"].update({"raw_shapes": ridge_raw.count(), "merged_shapes": ridge.count()})
    if probes:
        e = ridge.width_check(um(1.2), ignore_angle=A)
        rules["R4"]["measured_min_um_pdk_cells"] = min_distance_um(e.inside(footprint), dbu)
        rules["R4"]["measured_min_um_user"] = min_distance_um(e.not_inside(footprint), dbu)
        e = ridge.space_check(um(1.0), ignore_angle=A)
        rules["R5"]["measured_min_um_pdk_cells"] = min_distance_um(e.inside(footprint), dbu, positive_only=True)
        rules["R5"]["measured_min_um_user"] = min_distance_um(e.not_inside(footprint), dbu, positive_only=True)

    # ---- R6 slab covers user-drawn ridge
    user_raw = layer_region(ly, top, LN_RIDGE, exclude=exempt)
    uncovered = user_raw.merged() - slab
    mark("R6 ridge not on slab", uncovered)
    rules["R6"] = {"pass": uncovered.is_empty(),
                   "violations": user_raw.interacting(uncovered).count() if not uncovered.is_empty() else 0,
                   "user_ridge_shapes": user_raw.count(),
                   "exempt_pdk_cells": sorted(ly.cell(i).name for i in exempt),
                   "info_uncovered_area_um2_all_ridges": round((ridge - slab).area() * dbu * dbu, 6)}

    # ---- R7 / R8 metal width, space, overlaps
    rules["R7"] = width_rule("R7", metal, "TL")
    rules["R8"] = space_rule("R8", metal, "TL")
    raw_area = sum(p.area() for p in metal_raw.each())
    overlap_um2 = (raw_area - metal.area()) * dbu * dbu
    rules["R8"]["overlap_area_um2"] = round(overlap_um2, 6)
    rules["R8"]["raw_shapes"], rules["R8"]["merged_shapes"] = metal_raw.count(), metal.count()
    if overlap_um2 > 0:
        rules["R8"]["pass"] = False
        rules["R8"]["violations"] += 1
    if probes:
        rules["R7"]["measured_min_um"] = min_distance_um(metal.width_check(um(30.0), ignore_angle=A), dbu)
        rules["R8"]["measured_min_um"] = min_distance_um(metal.space_check(um(12.0), ignore_angle=A), dbu)

    # ---- R9 metal to ridge clearance
    eo_ridge = db.Region()
    li_r = ly.find_layer(*LN_RIDGE)
    if eo_cells and li_r is not None:
        it2 = top.begin_shapes_rec(li_r)
        it2.unselect_all_cells()
        it2.select_cells(sorted(eo_cells))
        eo_ridge = db.Region(it2).merged()
    route_ridge = ridge - eo_ridge
    d_eo, d_route = RULES["R9"][1]
    v_eo = metal.separation_check(eo_ridge, um(d_eo)) if not eo_ridge.is_empty() else db.EdgePairs()
    v_rt = metal.separation_check(route_ridge, um(d_route))
    over = metal & ridge
    mark("R9 TL to EO ridge", v_eo)
    mark("R9 TL to routing ridge", v_rt)
    mark("R9 TL over ridge", over)
    rules["R9"] = {"pass": v_eo.is_empty() and v_rt.is_empty() and over.is_empty(),
                   "violations": v_eo.count() + v_rt.count() + over.count(),
                   "eo_ridge_present": not eo_ridge.is_empty()}
    if probes:
        rules["R9"]["measured_min_um_routing"] = min_distance_um(metal.separation_check(route_ridge, um(6.0)), dbu)
        rules["R9"]["measured_min_um_eo"] = (min_distance_um(metal.separation_check(eo_ridge, um(6.0)), dbu)
                                             if not eo_ridge.is_empty() else None)

    # ---- W1 layers outside the PDK layer map
    known = pdk_layer_map(pdk_layers)
    for li in ly.layer_indexes():
        info = ly.get_info(li)
        ld = (info.layer, info.datatype)
        n_shapes = db.Region(top.begin_shapes_rec(li)).count()
        n_texts = db.Texts(top.begin_shapes_rec(li)).count()
        if ld not in known and (n_shapes or n_texts):
            warnings.append({"id": "W1", "detail": f"layer {ld[0]}/{ld[1]} is not in the PDK layer map: "
                                                   f"{n_shapes} shape(s), {n_texts} text(s)"})

    # ---- W3 slab census (information, not gated)
    if not slab.is_empty():
        sw = slab.width_check(um(0.25), ignore_angle=A)
        ss = slab.space_check(um(0.25), ignore_angle=A)
        s_spk, s_nch, s_tch = sharp_vertices(slab, A)
        seam = sum(1 for _, a in s_nch if a < 5.0)
        mark("W3 slab width<0.25", sw)
        mark("W3 slab space<0.25", ss)
        mark("W3 slab notch", vertex_region(s_nch))
        mark("W3 slab touch", vertex_region(s_tch))
        warnings.append({"id": "W3", "detail": (
            f"slab 3/0 (not gated): {sw.count()} width<0.25 um, {ss.count()} space<0.25 um markers; "
            f"{len(s_spk)} spikes and {len(s_nch)} notches sharper than {A:g} deg, of which {seam} sharper than 5 deg; "
            f"{len(s_tch)} touches"),
            "counts": {"width_markers": sw.count(), "space_markers": ss.count(), "spikes": len(s_spk),
                       "notches": len(s_nch), "notches_below_5deg": seam, "touches": len(s_tch)}})

    for rid in RULES:
        desc, thr, src = RULES[rid]
        rules[rid].update({"rule": desc, "threshold": thr, "source": src})
    summary = {
        "deck": f"flow-r1 LNOI400 deck {DECK_REVISION} (lnoi400_deck.py)",
        "corner_limit_deg": A,
        "layout": name, "dbu_um": dbu, "top_cell": top.name,
        "verdict": "PASS" if all(r["pass"] for r in rules.values()) else "FAIL",
        "n_rules": len(rules), "n_pass": sum(r["pass"] for r in rules.values()),
        "rules": rules, "warnings": warnings, "pdk_cells": pdk_cells,
        "elapsed_s": round(time.time() - t0, 3),
    }
    return summary, report


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("layout")
    ap.add_argument("outdir")
    ap.add_argument("--pdk-gds-dir", required=True)
    ap.add_argument("--pdk-layers", required=True, nargs="+")
    a = ap.parse_args(argv)
    ly = db.Layout()
    try:
        ly.read(a.layout)
    except RuntimeError as e:
        print(f"DECK ERROR: KLayout could not read {a.layout}: {e}")
        return 2
    summary, report = check_layout(ly, a.pdk_gds_dir, a.pdk_layers, name=os.path.basename(a.layout))
    summary["layout_sha256"] = sha256(a.layout)
    summary["deck_sha256"] = sha256(os.path.abspath(__file__))
    summary["pdk_layers_sha256"] = {p: sha256(p) for p in a.pdk_layers}
    summary["pdk_reference_sha256"] = {f: sha256(os.path.join(a.pdk_gds_dir, f)) for f in sorted(set(PDK_CELLS.values()))
                                       if os.path.exists(os.path.join(a.pdk_gds_dir, f))}
    report.original_file = a.layout
    lyrdb = os.path.join(a.outdir, "drc_report.lyrdb")
    if os.path.exists(lyrdb):
        raise SystemExit(f"{lyrdb} exists")
    report.save(lyrdb)
    with open(os.path.join(a.outdir, "drc_summary.json"), "x") as f:
        json.dump(summary, f, indent=1)
    for rid, r in summary["rules"].items():
        extra = {k: v for k, v in r.items() if k.startswith(("measured", "overlap", "width_markers", "space_markers",
                                                             "spikes", "notches", "touches", "sharpest"))}
        print(f"{rid} {'pass' if r['pass'] else 'FAIL'} violations={r['violations']} {extra}")
    for w in summary["warnings"]:
        print(f"{w['id']} WARNING {w['detail']}")
    print(f"VERDICT {summary['verdict']} {summary['n_pass']}/{summary['n_rules']} layout_sha256={summary['layout_sha256']}")
    return 0 if summary["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
