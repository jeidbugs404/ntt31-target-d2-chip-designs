#!/usr/bin/env python3
"""
Stage 7 (exp07) — Pre-tapeout RF traveling-wave CPW electrode physics + independent
binary GDSII foundry DRC verification for our verified open photonic test chips:
  Target-A:  SOI   (SiEPIC EBeam, 605 x 410 um floorplan)
  Target-B:  r2 SiN-300 MPW14 (CORNERSTONE, 11470 x 15450 um outline)
  Target-C:  LNOI400 (Luxtelligence, 10100 x 5050 um chip contour)

Zero fab spend. All checks are independent stdlib+numpy geometric implementations of
the official decks and project files:
  - CS_SiN300_MPW14_DRC.lydrc (CORNERSTONE SiN-300 MPW #14, official rules)
  - Luxtelligence lnoi400/tech.py (lnoi400 layers & dimensions)
  - SiEPIC_EBeam_DRC.lydrc (1/0 Si layer: 1 nm grid, 605 x 410 um floorplan, >= 60 nm)

No global state, no shell-outs, no network. Only stdlib + numpy.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import struct
import sys
import time
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TLG_DIR = os.path.dirname(SCRIPT_DIR)

EXP03_GDS = os.path.join(TLG_DIR, "exp03", "EBeam_TLG_TargetA.gds")
EXP06_B_GDS = os.path.join(TLG_DIR, "exp06", "CSPDK_SiN300_TLG_TargetB_r2.gds")
EXP06_C_GDS = os.path.join(TLG_DIR, "exp06", "LNOI400_TLG_TargetC.gds")
OUT_JSON = os.path.join(SCRIPT_DIR, "foundry_drc_results.json")

# ----- Top cells / foundry (verbatim embedded) cells -----------------------------
TOP_A = "EBeam_TLG_TargetA"
TOP_B = "Cell0_Lab_TLG_TargetB_r2"
TOP_C = "Cell0_Lab_LNOI400_TLG_TargetC"

FOUNDARY_A = {  # SiEPIC EBeam PDK embedded verbatim in Target A
    "ebeam_gc_te1550",
    "ebeam_bdc_te1550",
    "ebeam_crossing4",
    "ebeam_terminator_te1550",
    "ebeam_y_1550",
    "GC_TE_1550_8degOxide_BB",
    "TE1550_SubGC_neg31_oxide",
}
FOUNDARY_B = {  # Official CORNERSTONE MPW #14 template cells embedded verbatim in r2
    "SiN300_1550nm_TE_strip_GC",
    "SiN300_1550nm_TE_strip_2x2_MMI",
    "SiN300_1550nm_TE_strip_1x2_MMI",
    "Heater",
}
FOUNDARY_C = {  # Luxtelligence LNOI400 foundry cells embedded verbatim in Target C
    "chip_frame_S10000_5000__92adce0e",
    "mmi2x2optimized1550_WM5_2abd2da3",
    "gc_focusing_1550_SW4p5_CSxs_rwg1000_WL10",
    "eo_phase_shifter_RCWM2p_617881fc",
}

# ----- Official geometry constants -----------------------------------------------
# Target A (SiEPIC EBeam / openEBL, 1 nm DBU)
A_DIE_W_UM = 605.0
A_DIE_H_UM = 410.0
A_MIN_WIDTH_UM = 0.060   # openEBL Si 1/0 rule (SiEPIC_EBeam_DRC.lydrc: width(0.06-tol))
A_MIN_SPACE_UM = 0.060

# Target B (CORNERSTONE SiN-300 MPW14): exact outline
B_DIE_W_UM = 11470.0
B_DIE_H_UM = 15450.0

# Target C (Luxtelligence LNOI400, chip_frame.gds + tech.py):
#   6/0 CHIP_CONTOUR = 10000 x 4950 um; 6/1 CHIP_EXCLUSION_ZONE = 10100 x 5050 um
C_CONTOUR_W_UM = 10000.0
C_CONTOUR_H_UM = 4950.0
C_CHIP_W_UM = 10100.0
C_CHIP_H_UM = 5050.0
C_USABLE_XMIN_UM = -4950.0
C_USABLE_XMAX_UM = +4950.0
C_USABLE_YMIN_UM = -2425.0
C_USABLE_YMAX_UM = +2425.0

# 20.001 um long-feature conditional rule (CS_SiN300_MPW14_DRC.lydrc min_feature_length)
COND_LENGTH_UM = 20.001

GRID_UM = 0.001  # 1 nm design grid (all decks)

# ============================================================================
# Binary GDSII parser (stdlib, no dependencies beyond numpy for geometry)
# ============================================================================

def _decode_ibm_real8(b: bytes) -> float:
    """Decode 8-byte IBM excess-64 base-16 float (Calma Stream Format v6)."""
    if b == b"\x00" * 8:
        return 0.0
    sign = -1.0 if (b[0] & 0x80) else 1.0
    exp16 = (b[0] & 0x7F) - 64
    mant = int.from_bytes(b[1:], "big") / float(1 << 56)
    return sign * mant * (16.0 ** exp16)


def _new_element(kind: str) -> Dict:
    return {
        "kind": kind,
        "layer": None,
        "dt": None,
        "width_dbu": None,
        "pathtype": None,
        "xy": [],
        "str": None,
        "sname": None,
        "strans": None,
        "angle": 0.0,
        "colrow": None,
    }


def _parse_gds_bytes(data: bytes):
    """
    Parse a raw binary GDSII stream.
    Returns (units, structs).
    units: (dbu_model_m_or_um, model_m) read from UNITS record (may be None).
    structs: name -> {name, polys, paths, texts, srefs, arefs}.
    """
    units = None
    structs: Dict[str, Dict] = {}
    cur = None
    el = None
    off = 0
    n = len(data)
    while off < n:
        if off + 4 > n:
            raise ValueError(f"Truncated GDS record header at offset {off}")
        rlen, rtype, _dtype = struct.unpack(">HBB", data[off:off + 4])
        if rlen < 4 or off + rlen > n:
            raise ValueError(f"Bad GDS record length {rlen} at offset {off}")
        body = data[off + 4:off + rlen]
        off += rlen
        if rtype == 0x00:
            continue
        if rtype == 0x03:
            if len(body) == 16:
                units = (_decode_ibm_real8(body[:8]), _decode_ibm_real8(body[8:16]))
            continue
        if rtype == 0x04 or rtype == 0x01 or rtype == 0x02 or rtype == 0x07:
            if rtype == 0x07 and cur is not None:
                if cur["name"]:
                    structs.setdefault(cur["name"], cur)
                cur = None
                el = None
            continue
        if rtype == 0x05 and el is None:
            cur = {"name": "", "polys": [], "paths": [], "texts": [], "srefs": [], "arefs": []}
            continue
        if rtype == 0x06 and cur is not None and el is None:
            cur["name"] = body.rstrip(b"\x00").decode("ascii", "replace")
            continue
        if el is None and rtype in (0x08, 0x09, 0x0A, 0x0B, 0x0C):
            kind = {0x08: "boundary", 0x09: "path", 0x0A: "sref",
                    0x0B: "aref", 0x0C: "text"}[rtype]
            el = _new_element(kind)
            continue
        if rtype == 0x11 and el is not None:
            el, cur = _close_element(el, cur), cur
            continue
        if el is not None:
            if rtype == 0x0D:
                el["layer"] = struct.unpack(">h", body)[0]
            elif rtype in (0x0E, 0x16):
                el["dt"] = struct.unpack(">h", body)[0]
            elif rtype == 0x0F and el["kind"] == "path" and len(body) == 4:
                el["width_dbu"] = float(struct.unpack(">i", body)[0])
            elif rtype == 0x04 and el["kind"] == "path" and len(body) == 8:
                el["width_dbu"] = _decode_ibm_real8(body)
            elif rtype in (0x05, 0x21) and el["kind"] == "path" and len(body) == 2:
                el["pathtype"] = struct.unpack(">h", body)[0]
            elif rtype == 0x10:
                coords = struct.unpack(f">{len(body) // 4}i", body)
                el["xy"] = [(coords[i], coords[i + 1]) for i in range(0, len(coords), 2)]
            elif rtype == 0x12:
                el["sname"] = body.rstrip(b"\x00").decode("ascii", "replace")
            elif rtype == 0x13 and el["kind"] == "aref":
                # Standard GDSII COLROW (0x13): two 2-byte signed integers (cols, rows)
                if len(body) == 4:
                    el["colrow"] = struct.unpack(">2h", body)
                elif len(body) >= 8:
                    el["colrow"] = struct.unpack(">2i", body[:8])
            elif rtype == 0x19:
                el["str"] = body.rstrip(b"\x00").decode("ascii", "replace")
            elif rtype == 0x1A:
                el["strans"] = struct.unpack(">H", body)[0] if len(body) >= 2 else 0
            elif rtype == 0x1C:
                el["angle"] = _decode_ibm_real8(body[:8])
    return units, structs


def _close_element(el, cur):
    if el is None or cur is None:
        return None
    if el["kind"] == "boundary":
        cur["polys"].append({"layer": el["layer"] or 0, "dt": el["dt"] or 0, "xy": list(el["xy"])})
    elif el["kind"] == "path":
        cur["paths"].append({
            "layer": el["layer"] or 0, "dt": el["dt"] or 0,
            "width_dbu": el["width_dbu"] or 0.0, "pathtype": el["pathtype"] or 0,
            "xy": list(el["xy"]),
        })
    elif el["kind"] == "sref":
        if el["sname"] and el["xy"]:
            cur["srefs"].append({
                "sname": el["sname"],
                "x": el["xy"][0][0], "y": el["xy"][0][1],
                "angle": el["angle"],
                "reflect": bool((el["strans"] or 0) & 0x8000),
            })
    elif el["kind"] == "aref":
        if el["sname"] and el["xy"] and el["colrow"]:
            cur["arefs"].append({
                "sname": el["sname"],
                "x": el["xy"][0][0], "y": el["xy"][0][1],
                "xy": list(el["xy"]),
                "angle": el["angle"],
                "reflect": bool((el["strans"] or 0) & 0x8000),
                "colrow": el["colrow"],
            })
    elif el["kind"] == "text":
        cur["texts"].append({
            "layer": el["layer"] or 0, "dt": el["dt"] or 0,
            "x": el["xy"][0][0] if el["xy"] else 0,
            "y": el["xy"][0][1] if el["xy"] else 0,
            "str": el["str"] or "",
        })
    return None


def _xform_int_pt(dx, dy, ang_i, refx, x, y):
    """Exact integer (Manhattan-only) GDSII transform with reflection (refx -> y = -y)."""
    if refx:
        y = -y
    if ang_i == 0:
        return dx + x, dy + y
    if ang_i == 90:
        return dx + (-y), dy + x
    if ang_i == 180:
        return dx + (-x), dy + (-y)
    if ang_i == 270:
        return dx + y, dy + (-x)
    raise ValueError(f"Non-Manhattan angle {ang_i} in _xform_int_pt")


def _xform_float_pt(dx, dy, ang_deg, refx, x, y):
    """Arbitrary-angle GDSII transform with reflection (refx -> y = -y then rotate)."""
    if refx:
        y = -y
    rad = math.radians(ang_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    return dx + x * ca - y * sa, dy + x * sa + y * ca


def _xform_poly_points(pts, dx, dy, ang_deg, refx):
    """Transform a list of (x, y) points under accumulated (dx, dy, ang, refx).

    Manhattan rotations use exact integer arithmetic (preserves 1 nm grid);
    non-Manhattan rotations use float arithmetic (off-grid by construction).
    """
    ai = int(round(ang_deg)) % 360
    manhattan = abs(ang_deg - round(ang_deg)) < 1e-6 and ai in (0, 90, 180, 270)
    out = np.empty((len(pts), 2), dtype=np.int64 if manhattan else np.float64)
    all_int = manhattan and all(
        abs(float(x) - round(float(x))) < 1e-9 and abs(float(y) - round(float(y))) < 1e-9
        for x, y in pts
    ) and abs(float(dx) - round(float(dx))) < 1e-9 and abs(float(dy) - round(float(dy))) < 1e-9
    if all_int:
        idx_i, idy_i = int(round(dx)), int(round(dy))
        for i, (x, y) in enumerate(pts):
            out[i, 0], out[i, 1] = _xform_int_pt(idx_i, idy_i, ai, refx, int(round(x)), int(round(y)))
    else:
        out = np.empty((len(pts), 2), dtype=np.float64)
        for i, (x, y) in enumerate(pts):
            out[i, 0], out[i, 1] = _xform_float_pt(dx, dy, ang_deg, refx, float(x), float(y))
    return out


def _path_to_polygon_strip(xy, width_dbu, dbu_um):
    """Convert a PATH centerline into a closed polygon strip (constant width).

    Flat caps (no rounding), same convention as the repo's exp03/exp04 extrusion.
    """
    pts = [(float(x) * dbu_um, float(y) * dbu_um) for x, y in xy]
    n = len(pts)
    if n < 2:
        return np.zeros((0, 2), dtype=np.float64)
    width_um = max(0.0, float(width_dbu) * dbu_um)
    left: List[Tuple[float, float]] = []
    right: List[Tuple[float, float]] = []
    for i, (x, y) in enumerate(pts):
        if i == 0:
            tx, ty = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
        elif i == n - 1:
            tx, ty = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
        else:
            v1x, v1y = pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]
            v2x, v2y = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
            l1 = math.hypot(v1x, v1y) or 1.0
            l2 = math.hypot(v2x, v2y) or 1.0
            tx, ty = v1x / l1 + v2x / l2, v1y / l1 + v2y / l2
        tl = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / tl, tx / tl
        hw = 0.5 * width_um
        left.append((x + nx * hw, y + ny * hw))
        right.append((x - nx * hw, y - ny * hw))
    strip = left + list(reversed(right)) + [left[0]]
    return np.array(strip, dtype=np.float64)


def parse_and_flatten_gds(gds_path, foundry_cells=None):
    """
    Parse a binary GDSII file and return a fully-flattened geometry inventory.

    Returns a dict with keys:
      gds_path, units, dbu_um, top, structs,
      polygons: list of dicts {layer, dt, pts (M x 2 int64/float64 in DBU),
                               source, foundry}
      texts:    list of dicts {layer, dt, x, y, str, source}
      sref_count, aref_count, non_manhattan_srefs, recursion_depth
    """
    with open(gds_path, "rb") as fh:
        data = fh.read()
    units, structs = _parse_gds_bytes(data)
    # UNITS[0] is stored in um (e.g. 1e-3 um for 1 nm); fall back to UNITS[1] in meters
    dbu_um = None
    if units:
        if units[0] and units[0] > 0:
            dbu_um = float(units[0])
        elif units[1] and units[1] > 0:
            dbu_um = float(units[1]) * 1e6
    foundry_set = set(foundry_cells or [])

    referenced: Set[str] = set()
    for s in structs.values():
        for e in s["srefs"]:
            referenced.add(e["sname"])
        for e in s["arefs"]:
            referenced.add(e["sname"])
    unreferenced = [name for name in structs if name not in referenced]
    top = unreferenced[-1] if unreferenced else (list(structs)[-1] if structs else None)

    polygons: List[Dict] = []
    texts_flat: List[Dict] = []
    non_manhattan = 0
    sref_count = 0
    aref_count = 0
    depth_max = 0

    if top is not None and structs and dbu_um is None:
        raise ValueError("GDS UNITS record missing or zero; cannot determine DBU")

    def _cell_bbox(sname):
        s = structs.get(sname)
        if s is None:
            return (0, 0, 0, 0)
        xs: List[int] = []
        ys: List[int] = []
        for e in s["polys"]:
            if not e["xy"]:
                continue
            xs.extend(p[0] for p in e["xy"])
            ys.extend(p[1] for p in e["xy"])
        for e in s["paths"]:
            if not e["xy"]:
                continue
            xs.extend(p[0] for p in e["xy"])
            ys.extend(p[1] for p in e["xy"])
        if not xs:
            return (0, 0, 0, 0)
        return (min(xs), min(ys), max(xs), max(ys))

    def _flatten(sname, dx, dy, ang, refx, depth):
        nonlocal non_manhattan, sref_count, aref_count, depth_max
        depth_max = max(depth_max, depth)
        if sname not in structs:
            return
        s = structs[sname]
        is_foundry = sname in foundry_set
        for e in s["polys"]:
            if not e["xy"]:
                continue
            pts = _xform_poly_points(e["xy"], dx, dy, ang, refx)
            polygons.append({"layer": e["layer"], "dt": e["dt"], "pts": pts,
                             "source": sname, "foundry": is_foundry})
        if dbu_um:
            for e in s["paths"]:
                if not e["xy"]:
                    continue
                strip_um = _path_to_polygon_strip(e["xy"], e["width_dbu"], dbu_um)
                if strip_um.size == 0:
                    continue
                # convert back to DBU-equivalent coordinates (keep floats; no Manhattan round-trip)
                strip_pts = strip_um / dbu_um
                # transform in integer/float dbu space
                manhattan = abs(ang - round(ang)) < 1e-6 and int(round(ang)) % 360 in (0, 90, 180, 270) and not refx
                if manhattan:
                    pts = _xform_poly_points(strip_pts, dx, dy, ang, refx)
                else:
                    # paths are floats already; transform directly
                    ai = int(round(ang)) % 360
                    if abs(ang - round(ang)) < 1e-6 and ai in (0, 90, 180, 270):
                        # Manhattan with reflection: use exact int math on rounded floats
                        ints = [(int(round(x)), int(round(y))) for x, y in strip_pts]
                        pts = _xform_poly_points(ints, dx, dy, ang, refx)
                    else:
                        pts = _xform_float_pt_arr(strip_pts, dx, dy, ang, refx)
                polygons.append({"layer": e["layer"], "dt": e["dt"], "pts": pts,
                                 "source": sname, "foundry": is_foundry, "from_path": True})
        for e in s["texts"]:
            tx, ty = _xform_float_pt(dx, dy, ang, refx, e["x"], e["y"])
            texts_flat.append({"layer": e["layer"], "dt": e["dt"],
                               "x": float(tx), "y": float(ty),
                               "str": e["str"], "source": sname})
        ai = int(round(ang)) % 360
        if abs(ang - round(ang)) > 1e-6 or ai not in (0, 90, 180, 270):
            non_manhattan += 1
        for e in s["srefs"]:
            sref_count += 1
            nx, ny = (e["x"] + 0, e["y"] + 0)
            # transform child origin under current accumulated transform
            nx, ny = _xform_float_pt(dx, dy, ang, refx, e["x"], e["y"])
            child_ang = (ang + (-e["angle"] if refx else e["angle"])) % 360.0
            child_refx = refx ^ e["reflect"]
            _flatten(e["sname"], nx, ny, child_ang, child_refx, depth + 1)
        for e in s["arefs"]:
            aref_count += 1
            ncols, nrows = max(1, int(e["colrow"][0])), max(1, int(e["colrow"][1]))
            xy_pts = e.get("xy") or [(e["x"], e["y"])]
            if len(xy_pts) >= 3:
                # Standard GDSII AREF XY: p0 = origin, p1 = p0 + ncols * col_step, p2 = p0 + nrows * row_step
                p0, p1, p2 = xy_pts[0], xy_pts[1], xy_pts[2]
                csx = (p1[0] - p0[0]) / float(ncols)
                csy = (p1[1] - p0[1]) / float(ncols)
                rsx = (p2[0] - p0[0]) / float(nrows)
                rsy = (p2[1] - p0[1]) / float(nrows)
            else:
                cell_bb = _cell_bbox(e["sname"])
                csx, csy = float(max(1, abs(cell_bb[2] - cell_bb[0]))), 0.0
                rsx, rsy = 0.0, float(max(1, abs(cell_bb[3] - cell_bb[1])))
            child_ang = (ang + (-e["angle"] if refx else e["angle"])) % 360.0
            child_refx = refx ^ e["reflect"]
            for cci in range(ncols):
                for ri in range(nrows):
                    cx = e["x"] + cci * csx + ri * rsx
                    cy = e["y"] + cci * csy + ri * rsy
                    nx, ny = _xform_float_pt(dx, dy, ang, refx, cx, cy)
                    _flatten(e["sname"], nx, ny, child_ang, child_refx, depth + 1)

    if top is not None and dbu_um:
        _flatten(top, 0, 0, 0.0, False, 1)

    return {
        "gds_path": gds_path,
        "units": units,
        "dbu_um": dbu_um,
        "top": top,
        "structs": structs,
        "polygons": polygons,
        "texts": texts_flat,
        "sref_count": sref_count,
        "aref_count": aref_count,
        "non_manhattan_srefs": non_manhattan,
        "recursion_depth": depth_max,
    }


def _xform_float_pt_arr(strip_pts, dx, dy, ang_deg, refx):
    """Vectorized float transform for PATH-produced float-dbu strips."""
    if refx:
        strip_pts = strip_pts.copy()
        strip_pts[:, 1] = -strip_pts[:, 1]
    rad = math.radians(ang_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    out = np.empty_like(strip_pts, dtype=np.float64)
    out[:, 0] = dx + strip_pts[:, 0] * ca - strip_pts[:, 1] * sa
    out[:, 1] = dy + strip_pts[:, 0] * sa + strip_pts[:, 1] * ca
    return out


# ============================================================================
# Geometry primitives (exact Euclidean segment-segment metrics, sweep-line)
# ============================================================================

def _strip_ring_np(pts):
    """Return clean (K, 2) float64 NumPy ring without consecutive or closing duplicates."""
    arr = np.asarray(pts, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[0] == 0:
        return np.zeros((0, 2), dtype=np.float64)
    if arr.shape[0] > 1:
        keep = np.ones(arr.shape[0], dtype=bool)
        keep[1:] = (arr[1:, 0] != arr[:-1, 0]) | (arr[1:, 1] != arr[:-1, 1])
        arr = arr[keep]
    while arr.shape[0] > 1 and arr[0, 0] == arr[-1, 0] and arr[0, 1] == arr[-1, 1]:
        arr = arr[:-1]
    return arr


def _strip_ring(pts):
    """Remove duplicate trailing closing vertex and consecutive duplicates (fast NumPy backed)."""
    return _strip_ring_np(pts)


def _pt_seg_dist2_vec(px, py, ax, ay, bx, by):
    dx = bx - ax
    dy = by - ay
    l2 = dx * dx + dy * dy
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(l2 > 0.0, ((px - ax) * dx + (py - ay) * dy) / np.where(l2 > 0.0, l2, 1.0), 0.0)
    t = np.clip(t, 0.0, 1.0)
    qx = ax + t * dx
    qy = ay + t * dy
    return (px - qx) ** 2 + (py - qy) ** 2


def _seg_seg_dist_vec(ax, ay, bx, by, cx, cy, dx, dy):
    """Exact vectorized Euclidean segment-to-segment distance for parallel arrays of length M."""
    o1 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    o2 = (bx - ax) * (dy - ay) - (by - ay) * (dx - ax)
    o3 = (dx - cx) * (ay - cy) - (dy - cy) * (ax - cx)
    o4 = (dx - cx) * (by - cy) - (dy - cy) * (bx - cx)
    proper = (((o1 > 0.0) & (o2 < 0.0)) | ((o1 < 0.0) & (o2 > 0.0))) & (
        ((o3 > 0.0) & (o4 < 0.0)) | ((o3 < 0.0) & (o4 > 0.0))
    )
    eps = 1e-9
    ax0 = np.minimum(ax, bx); ax1 = np.maximum(ax, bx)
    ay0 = np.minimum(ay, by); ay1 = np.maximum(ay, by)
    cx0 = np.minimum(cx, dx); cx1 = np.maximum(cx, dx)
    cy0 = np.minimum(cy, dy); cy1 = np.maximum(cy, dy)
    touch = (
        ((np.abs(o1) <= eps) & (cx >= ax0 - eps) & (cx <= ax1 + eps) & (cy >= ay0 - eps) & (cy <= ay1 + eps))
        | ((np.abs(o2) <= eps) & (dx >= ax0 - eps) & (dx <= ax1 + eps) & (dy >= ay0 - eps) & (dy <= ay1 + eps))
        | ((np.abs(o3) <= eps) & (ax >= cx0 - eps) & (ax <= cx1 + eps) & (ay >= cy0 - eps) & (ay <= cy1 + eps))
        | ((np.abs(o4) <= eps) & (bx >= cx0 - eps) & (bx <= cx1 + eps) & (by >= cy0 - eps) & (by <= cy1 + eps))
    )
    hit = proper | touch
    d2 = np.minimum(
        np.minimum(_pt_seg_dist2_vec(ax, ay, cx, cy, dx, dy), _pt_seg_dist2_vec(bx, by, cx, cy, dx, dy)),
        np.minimum(_pt_seg_dist2_vec(cx, cy, ax, ay, bx, by), _pt_seg_dist2_vec(dx, dy, ax, ay, bx, by)),
    )
    return np.where(hit, 0.0, np.sqrt(np.maximum(d2, 0.0)))


def _points_in_poly_np(px, py, ring_arr):
    """Vectorized even-odd ray-cast test for (M,) points against (K, 2) float64 ring."""
    k = ring_arr.shape[0]
    if k < 3 or len(px) == 0:
        return np.zeros(len(px), dtype=bool)
    xi = ring_arr[:, 0][None, :]
    yi = ring_arr[:, 1][None, :]
    xj = np.roll(ring_arr[:, 0], 1)[None, :]
    yj = np.roll(ring_arr[:, 1], 1)[None, :]
    py_c = py[:, None]
    px_c = px[:, None]
    cond = (yi > py_c) != (yj > py_c)
    dy = np.where(cond, yj - yi, 1.0)
    x_int = xi + (py_c - yi) * (xj - xi) / dy
    cross = cond & (px_c < x_int)
    return (np.sum(cross, axis=1) & 1) == 1


def _points_boundary_dist2_np(px, py, ring_arr):
    """Vectorized minimum squared Euclidean distance from (M,) points to (K, 2) polygon edges."""
    if ring_arr.shape[0] < 2 or len(px) == 0:
        return np.full(len(px), 1e30, dtype=np.float64)
    ax = ring_arr[:, 0][None, :]
    ay = ring_arr[:, 1][None, :]
    bx = np.roll(ring_arr[:, 0], -1)[None, :]
    by = np.roll(ring_arr[:, 1], -1)[None, :]
    d2 = _pt_seg_dist2_vec(px[:, None], py[:, None], ax, ay, bx, by)
    return np.min(d2, axis=1)


def _orient2d(ax, ay, bx, by, cx, cy):
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _segs_intersect(ax, ay, bx, by, cx, cy, dx, dy):
    """True if segments ab and cd intersect (including touching/T-junctions)."""
    if max(ax, bx) < min(cx, dx) or max(cx, dx) < min(ax, bx):
        return False
    if max(ay, by) < min(cy, dy) or max(cy, dy) < min(ay, by):
        return False
    o1 = _orient2d(ax, ay, bx, by, cx, cy)
    o2 = _orient2d(ax, ay, bx, by, dx, dy)
    o3 = _orient2d(cx, cy, dx, dy, ax, ay)
    o4 = _orient2d(cx, cy, dx, dy, bx, by)
    if (o1 > 0 and o2 < 0 or o1 < 0 and o2 > 0) and (o3 > 0 and o4 < 0 or o3 < 0 and o4 > 0):
        return True
    eps = 1e-9
    if abs(o1) <= eps and min(ax, bx) - eps <= cx <= max(ax, bx) + eps and min(ay, by) - eps <= cy <= max(ay, by) + eps:
        return True
    if abs(o2) <= eps and min(ax, bx) - eps <= dx <= max(ax, bx) + eps and min(ay, by) - eps <= dy <= max(ay, by) + eps:
        return True
    if abs(o3) <= eps and min(cx, dx) - eps <= ax <= max(cx, dx) + eps and min(cy, dy) - eps <= ay <= max(cy, dy) + eps:
        return True
    if abs(o4) <= eps and min(cx, dx) - eps <= bx <= max(cx, dx) + eps and min(cy, dy) - eps <= by <= max(cy, dy) + eps:
        return True
    return False


def _pt_seg_dist2(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 <= 0.0:
        return (px - ax) ** 2 + (py - ay) ** 2
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    qx, qy = ax + t * dx, ay + t * dy
    return (px - qx) ** 2 + (py - qy) ** 2


def _seg_seg_dist(ax, ay, bx, by, cx, cy, dx, dy):
    """Exact Euclidean distance between two segments (0.0 if they touch/cross)."""
    if _segs_intersect(ax, ay, bx, by, cx, cy, dx, dy):
        return 0.0
    d2 = min(
        _pt_seg_dist2(ax, ay, cx, cy, dx, dy),
        _pt_seg_dist2(bx, by, cx, cy, dx, dy),
        _pt_seg_dist2(cx, cy, ax, ay, bx, by),
        _pt_seg_dist2(dx, dy, ax, ay, bx, by),
    )
    return math.sqrt(max(d2, 0.0))


def _point_in_poly(px, py, ring):
    """Even-odd ray cast. ring: list of (x, y) (non-closed)."""
    inside = False
    k = len(ring)
    j = k - 1
    for i in range(k):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > py) != (yj > py):
            x_int = xi + (py - yi) * (xj - xi) / (yj - yi)
            if px < x_int:
                inside = not inside
        j = i
    return inside


def _poly_bbox(pts):
    if len(pts) == 0:
        return (0.0, 0.0, 0.0, 0.0)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def _poly_area_perim(pts):
    """(signed area, perimeter) of a (non-closed) ring; area>0 == CCW."""
    k = len(pts)
    area2 = 0.0
    perim = 0.0
    for i in range(k):
        x0, y0 = pts[i][0], pts[i][1]
        x1, y1 = pts[(i + 1) % k][0], pts[(i + 1) % k][1]
        area2 += x0 * y1 - x1 * y0
        perim += math.hypot(x1 - x0, y1 - y0)
    return 0.5 * area2, perim


def _edge_table(pts):
    """Edge table: list of dicts with coords, xmin/xmax/ymin/ymax, inward normal."""
    k = len(pts)
    edges = []
    for i in range(k):
        ax, ay = pts[i][0], pts[i][1]
        bx, by = pts[(i + 1) % k][0], pts[(i + 1) % k][1]
        ex, ey = bx - ax, by - ay
        el = math.hypot(ex, ey)
        if el <= 0.0:
            continue
        nx, ny = -ey / el, ex / el  # left normal (CCW interior)
        edges.append({
            "i": i, "ax": ax, "ay": ay, "bx": bx, "by": by,
            "xmin": min(ax, bx), "xmax": max(ax, bx),
            "ymin": min(ay, by), "ymax": max(ay, by),
            "nx": nx, "ny": ny,
            "mx": 0.5 * (ax + bx), "my": 0.5 * (ay + by),
        })
    return edges


def _poly_min_width_um(pts, search_cap_um=3.5, angle_limit_deg=1.0):
    """
    Exact minimum interior opposing-edge width (um) across a simple polygon (vectorized NumPy).

    Rules: skip adjacent ring edges; require anti-parallel interior normals within
    `angle_limit_deg`; require each edge midpoint to lie on the interior side of the
    opposing edge. Returns (min_width_um, area_um2, perimeter_um).
    """
    v = _strip_ring_np(pts)
    k = v.shape[0]
    if k < 3:
        return 0.0, 0.0, 0.0
    v_nxt = np.roll(v, -1, axis=0)
    dx = v_nxt[:, 0] - v[:, 0]
    dy = v_nxt[:, 1] - v[:, 1]
    area2 = float(np.sum(v[:, 0] * v_nxt[:, 1] - v_nxt[:, 0] * v[:, 1]))
    L = np.hypot(dx, dy)
    perim = float(np.sum(L))
    if area2 < 0.0:
        v = v[::-1].copy()
        v_nxt = np.roll(v, -1, axis=0)
        dx = v_nxt[:, 0] - v[:, 0]
        dy = v_nxt[:, 1] - v[:, 1]
        L = np.hypot(dx, dy)
        area2 = -area2
    area = 0.5 * area2
    valid = L > 1e-12
    idx_e = np.nonzero(valid)[0]
    ne = len(idx_e)
    if ne < 2:
        return 0.0, area, perim
    ax = v[idx_e, 0]; ay = v[idx_e, 1]
    bx = v_nxt[idx_e, 0]; by = v_nxt[idx_e, 1]
    Le = L[idx_e]
    nx = -dy[idx_e] / Le; ny = dx[idx_e] / Le
    mx = 0.5 * (ax + bx); my = 0.5 * (ay + by)
    x0 = np.minimum(ax, bx); x1 = np.maximum(ax, bx)
    y0 = np.minimum(ay, by); y1 = np.maximum(ay, by)
    neg_cos = -math.cos(math.radians(angle_limit_deg))

    # Vectorized upper-triangular candidate pair mask (ne <= ~600 -> < 0.5 ms!)
    ii_grid = idx_e[:, None]
    jj_grid = idx_e[None, :]
    d_idx = np.abs(jj_grid - ii_grid)
    mask = (jj_grid > ii_grid) & (d_idx != 1) & (d_idx != k - 1)
    mask &= (x1[:, None] + search_cap_um >= x0[None, :]) & (x1[None, :] + search_cap_um >= x0[:, None])
    mask &= (y1[:, None] + search_cap_um >= y0[None, :]) & (y1[None, :] + search_cap_um >= y0[:, None])
    mask &= (nx[:, None] * nx[None, :] + ny[:, None] * ny[None, :]) <= neg_cos
    mask &= ((mx[None, :] - ax[:, None]) * nx[:, None] + (my[None, :] - ay[:, None]) * ny[:, None]) > 0.0
    mask &= ((mx[:, None] - ax[None, :]) * nx[None, :] + (my[:, None] - ay[None, :]) * ny[None, :]) > 0.0
    ii, jj = np.nonzero(mask)
    if len(ii) == 0:
        # Fallback for triangles / tapered wedges with no anti-parallel edges:
        # exact minimum altitude = min distance from each vertex to non-incident edges!
        min_alt = float("inf")
        for vi in range(k):
            px_v, py_v = float(v[vi, 0]), float(v[vi, 1])
            non_inc = (idx_e != vi) & (((idx_e + 1) % k) != vi)
            if not np.any(non_inc):
                continue
            d2 = _pt_seg_dist2_vec(
                np.full(int(np.sum(non_inc)), px_v), np.full(int(np.sum(non_inc)), py_v),
                ax[non_inc], ay[non_inc], bx[non_inc], by[non_inc],
            )
            d_v = math.sqrt(max(0.0, float(np.min(d2))))
            if d_v < min_alt:
                min_alt = d_v
        return min_alt, area, perim
    dists = _seg_seg_dist_vec(ax[ii], ay[ii], bx[ii], by[ii], ax[jj], ay[jj], bx[jj], by[jj])
    min_w = float(np.min(dists))
    return min_w, area, perim


def _poly_max_span_um(pts) -> float:
    """Feature length metric: max of longest single edge and polygon bbox diagonal."""
    v = _strip_ring_np(pts)
    if v.shape[0] < 2:
        return 0.0
    vn = np.roll(v, -1, axis=0)
    max_e = float(np.max(np.hypot(vn[:, 0] - v[:, 0], vn[:, 1] - v[:, 1])))
    diag = math.hypot(float(np.max(v[:, 0]) - np.min(v[:, 0])), float(np.max(v[:, 1]) - np.min(v[:, 1])))
    return max(max_e, diag)


def check_min_width_polygon(poly, min_w_um, angle_limit_deg=1.0, search_cap_um=3.5,
                            cond_len_um=COND_LENGTH_UM, cond_width_um=0.35):
    """
    Min width of a single polygon (um) + conditional >=20.001 um feature-length rule.

    Returns {"min_width_um": float, "area_um2": float, "perimeter_um": float,
             "max_span_um": float, "conditional_rule_applies": bool, "violations": [ {...}, ... ]}.
    """
    pts = [(float(x), float(y)) for x, y in poly]
    eff_cap = max(float(search_cap_um), float(min_w_um) * 1.25 + 1.0, float(cond_width_um) * 1.25 + 1.0)
    w, area, perim = _poly_min_width_um(pts, eff_cap, angle_limit_deg)
    if math.isinf(w) and len(pts) >= 3:
        bb = _poly_bbox(pts)
        full_cap = max(bb[2] - bb[0], bb[3] - bb[1]) + 1.0
        if full_cap > eff_cap:
            w, area, perim = _poly_min_width_um(pts, full_cap, angle_limit_deg)
    max_span = _poly_max_span_um(pts)
    # Exact feature-length trigger (catches 20.001 x 0.34 um strips whose area/perim fall below rectangle heuristic!)
    cond = bool(max_span >= cond_len_um - 1e-9 or perim >= 2.0 * cond_len_um)
    violations = []
    if w < min_w_um:
        violations.append({"type": "below_min_width", "width_um": w, "min_required_um": min_w_um})
    if cond and w < cond_width_um:
        violations.append({"type": "below_conditional_width", "width_um": w,
                            "min_required_um": cond_width_um,
                            "perimeter_um": perim, "area_um2": area})
    return {
        "min_width_um": w,
        "area_um2": area,
        "perimeter_um": perim,
        "conditional_rule_applies": cond,
        "violations": violations,
    }


def check_self_intersection(poly):
    """Returns list of crossed non-adjacent edge pair indices (empty == clean, vectorized NumPy)."""
    v = _strip_ring_np(poly)
    k = v.shape[0]
    if k < 4:
        return []
    v_nxt = np.roll(v, -1, axis=0)
    ax = v[:, 0]; ay = v[:, 1]
    bx = v_nxt[:, 0]; by = v_nxt[:, 1]
    x0 = np.minimum(ax, bx); x1 = np.maximum(ax, bx)
    y0 = np.minimum(ay, by); y1 = np.maximum(ay, by)
    idx = np.arange(k)
    d_idx = np.abs(idx[None, :] - idx[:, None])
    mask = (idx[None, :] > idx[:, None]) & (d_idx != 1) & (d_idx != k - 1)
    mask &= (x1[:, None] >= x0[None, :]) & (x1[None, :] >= x0[:, None])
    mask &= (y1[:, None] >= y0[None, :]) & (y1[None, :] >= y0[:, None])
    ii, jj = np.nonzero(mask)
    if len(ii) == 0:
        return []
    crossed = []
    for a_i, b_i in zip(ii.tolist(), jj.tolist()):
        if _segs_intersect(float(ax[a_i]), float(ay[a_i]), float(bx[a_i]), float(by[a_i]),
                           float(ax[b_i]), float(ay[b_i]), float(bx[b_i]), float(by[b_i])):
            crossed.append((a_i, b_i))
    return crossed


def _pt_boundary_dist2(px, py, ring):
    """Minimum squared Euclidean distance from point (px, py) to polygon boundary ring."""
    k = len(ring)
    best = 1e30
    for i in range(k):
        ax, ay = ring[i][0], ring[i][1]
        bx, by = ring[(i + 1) % k][0], ring[(i + 1) % k][1]
        d2 = _pt_seg_dist2(px, py, ax, ay, bx, by)
        if d2 < best:
            best = d2
            if best <= 1e-12:
                return 0.0
    return best


def _segs_strictly_cross(ax, ay, bx, by, cx, cy, dx, dy, eps=1e-9):
    """True only if open segments (a,b) and (c,d) properly cross in their interiors."""
    abx, aby = bx - ax, by - ay
    cdx, cdy = dx - cx, dy - cy
    o1 = abx * (cy - ay) - aby * (cx - ax)
    o2 = abx * (dy - ay) - aby * (dx - ax)
    o3 = cdx * (ay - cy) - cdy * (ax - cx)
    o4 = cdx * (by - cy) - cdy * (bx - cx)
    return ((o1 > eps and o2 < -eps) or (o1 < -eps and o2 > eps)) and (
        (o3 > eps and o4 < -eps) or (o3 < -eps and o4 > eps)
    )


def _polygons_overlap(pts_a, pts_b, strict_interior=False):
    """
    True if two simple polygons intersect (vectorized NumPy).
    When strict_interior=True, 1D boundary-only touching (collinear abutment seam)
    returns False, and only true positive-area interior overlap returns True.
    """
    va = pts_a if isinstance(pts_a, np.ndarray) else _strip_ring_np(pts_a)
    vb = pts_b if isinstance(pts_b, np.ndarray) else _strip_ring_np(pts_b)
    ka, kb = va.shape[0], vb.shape[0]
    if ka < 3 or kb < 3:
        return False
    ax0_b, ay0_b = float(np.min(va[:, 0])), float(np.min(va[:, 1]))
    ax1_b, ay1_b = float(np.max(va[:, 0])), float(np.max(va[:, 1]))
    bx0_b, by0_b = float(np.min(vb[:, 0])), float(np.min(vb[:, 1]))
    bx1_b, by1_b = float(np.max(vb[:, 0])), float(np.max(vb[:, 1]))
    if ax1_b < bx0_b or bx1_b < ax0_b or ay1_b < by0_b or by1_b < ay0_b:
        return False
    ix0 = max(ax0_b, bx0_b) - 1e-6; iy0 = max(ay0_b, by0_b) - 1e-6
    ix1 = min(ax1_b, bx1_b) + 1e-6; iy1 = min(ay1_b, by1_b) + 1e-6
    va_n = np.roll(va, -1, axis=0); vb_n = np.roll(vb, -1, axis=0)
    a_x0 = np.minimum(va[:, 0], va_n[:, 0]); a_x1 = np.maximum(va[:, 0], va_n[:, 0])
    a_y0 = np.minimum(va[:, 1], va_n[:, 1]); a_y1 = np.maximum(va[:, 1], va_n[:, 1])
    b_x0 = np.minimum(vb[:, 0], vb_n[:, 0]); b_x1 = np.maximum(vb[:, 0], vb_n[:, 0])
    b_y0 = np.minimum(vb[:, 1], vb_n[:, 1]); b_y1 = np.maximum(vb[:, 1], vb_n[:, 1])
    ma = (a_x1 >= ix0) & (a_x0 <= ix1) & (a_y1 >= iy0) & (a_y0 <= iy1)
    mb = (b_x1 >= ix0) & (b_x0 <= ix1) & (b_y1 >= iy0) & (b_y0 <= iy1)
    ia = np.nonzero(ma)[0]; ib = np.nonzero(mb)[0]
    if len(ia) > 0 and len(ib) > 0:
        ov = (a_x1[ia, None] >= b_x0[None, ib]) & (b_x1[None, ib] >= a_x0[ia, None]) & (
            a_y1[ia, None] >= b_y0[None, ib]) & (b_y1[None, ib] >= a_y0[ia, None])
        pi, pj = np.nonzero(ov)
        if len(pi) > 0:
            ii = ia[pi]; jj = ib[pj]
            ax = va[ii, 0]; ay = va[ii, 1]; bx = va_n[ii, 0]; by = va_n[ii, 1]
            cx = vb[jj, 0]; cy = vb[jj, 1]; dx = vb_n[jj, 0]; dy = vb_n[jj, 1]
            o1 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            o2 = (bx - ax) * (dy - ay) - (by - ay) * (dx - ax)
            o3 = (dx - cx) * (ay - cy) - (dy - cy) * (ax - cx)
            o4 = (dx - cx) * (by - cy) - (dy - cy) * (bx - cx)
            eps = 1e-9
            proper = (((o1 > eps) & (o2 < -eps)) | ((o1 < -eps) & (o2 > eps))) & (
                ((o3 > eps) & (o4 < -eps)) | ((o3 < -eps) & (o4 > eps))
            )
            if np.any(proper):
                return True
            if not strict_interior:
                if np.any(_seg_seg_dist_vec(ax, ay, bx, by, cx, cy, dx, dy) == 0.0):
                    return True
    if not strict_interior:
        if bool(_points_in_poly_np(va[:1, 0], va[:1, 1], vb)[0]) or bool(_points_in_poly_np(vb[:1, 0], vb[:1, 1], va)[0]):
            return True
        return False
    tol2 = 1e-8
    # Batch test active vertices & midpoints of A strictly inside B, and vice versa
    if len(ia) > 0:
        pxa = np.concatenate([va[ia, 0], 0.5 * (va[ia, 0] + va_n[ia, 0])])
        pya = np.concatenate([va[ia, 1], 0.5 * (va[ia, 1] + va_n[ia, 1])])
        ins = _points_in_poly_np(pxa, pya, vb)
        if np.any(ins) and np.any(_points_boundary_dist2_np(pxa[ins], pya[ins], vb) > tol2):
            return True
    if len(ib) > 0:
        pxb = np.concatenate([vb[ib, 0], 0.5 * (vb[ib, 0] + vb_n[ib, 0])])
        pyb = np.concatenate([vb[ib, 1], 0.5 * (vb[ib, 1] + vb_n[ib, 1])])
        ins = _points_in_poly_np(pxb, pyb, va)
        if np.any(ins) and np.any(_points_boundary_dist2_np(pxb[ins], pyb[ins], va) > tol2):
            return True
    # Full containment or identical/concave polygon overlap check across ALL vertices, edge midpoints, and inward-offset probes
    all_ax = np.concatenate([va[:, 0], 0.5 * (va[:, 0] + va_n[:, 0])])
    all_ay = np.concatenate([va[:, 1], 0.5 * (va[:, 1] + va_n[:, 1])])
    ins_a = _points_in_poly_np(all_ax, all_ay, vb)
    if np.any(ins_a) and np.any(_points_boundary_dist2_np(all_ax[ins_a], all_ay[ins_a], vb) > tol2):
        return True
    all_bx = np.concatenate([vb[:, 0], 0.5 * (vb[:, 0] + vb_n[:, 0])])
    all_by = np.concatenate([vb[:, 1], 0.5 * (vb[:, 1] + vb_n[:, 1])])
    ins_b = _points_in_poly_np(all_bx, all_by, va)
    if np.any(ins_b) and np.any(_points_boundary_dist2_np(all_bx[ins_b], all_by[ins_b], va) > tol2):
        return True
    # Identical/coincident concave polygon probe: nudge each edge midpoint slightly along its inward normal
    area2_a = float(np.sum(va[:, 0] * va_n[:, 1] - va_n[:, 0] * va[:, 1]))
    sgn_a = 1.0 if area2_a >= 0.0 else -1.0
    edx = va_n[:, 0] - va[:, 0]; edy = va_n[:, 1] - va[:, 1]
    eL = np.hypot(edx, edy)
    ok_e = eL > 1e-9
    if np.any(ok_e):
        eps_in = 1e-3
        nx_in = (-sgn_a * edy[ok_e] / eL[ok_e]) * eps_in
        ny_in = (sgn_a * edx[ok_e] / eL[ok_e]) * eps_in
        px_in = 0.5 * (va[ok_e, 0] + va_n[ok_e, 0]) + nx_in
        py_in = 0.5 * (va[ok_e, 1] + va_n[ok_e, 1]) + ny_in
        both_in = _points_in_poly_np(px_in, py_in, va) & _points_in_poly_np(px_in, py_in, vb)
        if np.any(both_in):
            return True
    return False


def _contact_zone_dims(va, vb, tol_um=1e-3):
    """
    Compute actual (dx, dy) extent of the overlapping contact zone between two polygons
    (using vertices/edge midpoints inside or touching the other polygon, plus edge crossings),
    rather than the full polygon bounding-box intersection!
    """
    va_n = np.roll(va, -1, axis=0); vb_n = np.roll(vb, -1, axis=0)
    # Collect all points of A within tol_um of B's interior/boundary, and B within A
    pxa = np.concatenate([va[:, 0], 0.5 * (va[:, 0] + va_n[:, 0])])
    pya = np.concatenate([va[:, 1], 0.5 * (va[:, 1] + va_n[:, 1])])
    hit_a = _points_in_poly_np(pxa, pya, vb) | (_points_boundary_dist2_np(pxa, pya, vb) <= tol_um * tol_um)
    pxb = np.concatenate([vb[:, 0], 0.5 * (vb[:, 0] + vb_n[:, 0])])
    pyb = np.concatenate([vb[:, 1], 0.5 * (vb[:, 1] + vb_n[:, 1])])
    hit_b = _points_in_poly_np(pxb, pyb, va) | (_points_boundary_dist2_np(pxb, pyb, va) <= tol_um * tol_um)
    xs = []
    ys = []
    if np.any(hit_a):
        xs.append(pxa[hit_a]); ys.append(pya[hit_a])
    if np.any(hit_b):
        xs.append(pxb[hit_b]); ys.append(pyb[hit_b])
    # Also include exact proper edge-edge intersection points (crucial for thin crossing bars!)
    a_x0 = np.minimum(va[:, 0], va_n[:, 0]); a_x1 = np.maximum(va[:, 0], va_n[:, 0])
    a_y0 = np.minimum(va[:, 1], va_n[:, 1]); a_y1 = np.maximum(va[:, 1], va_n[:, 1])
    b_x0 = np.minimum(vb[:, 0], vb_n[:, 0]); b_x1 = np.maximum(vb[:, 0], vb_n[:, 0])
    b_y0 = np.minimum(vb[:, 1], vb_n[:, 1]); b_y1 = np.maximum(vb[:, 1], vb_n[:, 1])
    ov = (a_x1[:, None] >= b_x0[None, :]) & (b_x1[None, :] >= a_x0[:, None]) & (
        a_y1[:, None] >= b_y0[None, :]) & (b_y1[None, :] >= a_y0[:, None])
    ii, jj = np.nonzero(ov)
    if len(ii) > 0:
        ax = va[ii, 0]; ay = va[ii, 1]; bx = va_n[ii, 0]; by = va_n[ii, 1]
        cx = vb[jj, 0]; cy = vb[jj, 1]; dx = vb_n[jj, 0]; dy = vb_n[jj, 1]
        rx = bx - ax; ry = by - ay; sx = dx - cx; sy = dy - cy
        denom = rx * sy - ry * sx
        nz = np.abs(denom) > 1e-12
        if np.any(nz):
            d_nz = denom[nz]
            t = ((cx[nz] - ax[nz]) * sy[nz] - (cy[nz] - ay[nz]) * sx[nz]) / d_nz
            u = ((cx[nz] - ax[nz]) * ry[nz] - (cy[nz] - ay[nz]) * rx[nz]) / d_nz
            ok = (t >= -1e-9) & (t <= 1.0 + 1e-9) & (u >= -1e-9) & (u <= 1.0 + 1e-9)
            if np.any(ok):
                xs.append(ax[nz][ok] + t[ok] * rx[nz][ok])
                ys.append(ay[nz][ok] + t[ok] * ry[nz][ok])
    if not xs:
        return 0.0, 0.0
    all_x = np.concatenate(xs); all_y = np.concatenate(ys)
    return float(np.max(all_x) - np.min(all_x)), float(np.max(all_y) - np.min(all_y))


def _poly_poly_min_gap(bb_a, bb_b, pts_a, pts_b, max_dist=1e12):
    """Exact Euclidean gap between two polygons (vectorized NumPy with active-segment pruning)."""
    gx = max(0.0, max(bb_a[0] - bb_b[2], bb_b[0] - bb_a[2]))
    gy = max(0.0, max(bb_a[1] - bb_b[3], bb_b[1] - bb_a[3]))
    if gx * gx + gy * gy >= max_dist * max_dist:
        return 1e12
    va = pts_a if isinstance(pts_a, np.ndarray) else _strip_ring_np(pts_a)
    vb = pts_b if isinstance(pts_b, np.ndarray) else _strip_ring_np(pts_b)
    if va.shape[0] < 3 or vb.shape[0] < 3:
        return 1e12
    if gx == 0.0 and gy == 0.0:
        if bool(_points_in_poly_np(va[:1, 0], va[:1, 1], vb)[0]) or bool(_points_in_poly_np(vb[:1, 0], vb[:1, 1], va)[0]):
            return 0.0
    va_n = np.roll(va, -1, axis=0); vb_n = np.roll(vb, -1, axis=0)
    a_x0 = np.minimum(va[:, 0], va_n[:, 0]); a_x1 = np.maximum(va[:, 0], va_n[:, 0])
    a_y0 = np.minimum(va[:, 1], va_n[:, 1]); a_y1 = np.maximum(va[:, 1], va_n[:, 1])
    b_x0 = np.minimum(vb[:, 0], vb_n[:, 0]); b_x1 = np.maximum(vb[:, 0], vb_n[:, 0])
    b_y0 = np.minimum(vb[:, 1], vb_n[:, 1]); b_y1 = np.maximum(vb[:, 1], vb_n[:, 1])
    ma = (a_x1 >= bb_b[0] - max_dist) & (a_x0 <= bb_b[2] + max_dist) & (a_y1 >= bb_b[1] - max_dist) & (a_y0 <= bb_b[3] + max_dist)
    mb = (b_x1 >= bb_a[0] - max_dist) & (b_x0 <= bb_a[2] + max_dist) & (b_y1 >= bb_a[1] - max_dist) & (b_y0 <= bb_a[3] + max_dist)
    ia = np.nonzero(ma)[0]; ib = np.nonzero(mb)[0]
    if len(ia) == 0 or len(ib) == 0:
        return 1e12
    near = (a_x1[ia, None] + max_dist >= b_x0[None, ib]) & (b_x1[None, ib] + max_dist >= a_x0[ia, None]) & (
        a_y1[ia, None] + max_dist >= b_y0[None, ib]) & (b_y1[None, ib] + max_dist >= a_y0[ia, None])
    pi, pj = np.nonzero(near)
    if len(pi) == 0:
        return 1e12
    ii = ia[pi]; jj = ib[pj]
    dists = _seg_seg_dist_vec(va[ii, 0], va[ii, 1], va_n[ii, 0], va_n[ii, 1],
                              vb[jj, 0], vb[jj, 1], vb_n[jj, 0], vb_n[jj, 1])
    min_d = float(np.min(dists))
    return min_d if min_d < max_dist else 1e12


def _polys_share_collinear_seam(pts_a, pts_b, max_dist=1e-4):
    """True if two polygons share a collinear overlapping boundary seam (vectorized NumPy)."""
    va = pts_a if isinstance(pts_a, np.ndarray) else _strip_ring_np(pts_a)
    vb = pts_b if isinstance(pts_b, np.ndarray) else _strip_ring_np(pts_b)
    if va.shape[0] < 3 or vb.shape[0] < 3:
        return False
    va_n = np.roll(va, -1, axis=0); vb_n = np.roll(vb, -1, axis=0)
    a_x0 = np.minimum(va[:, 0], va_n[:, 0]); a_x1 = np.maximum(va[:, 0], va_n[:, 0])
    a_y0 = np.minimum(va[:, 1], va_n[:, 1]); a_y1 = np.maximum(va[:, 1], va_n[:, 1])
    b_x0 = np.minimum(vb[:, 0], vb_n[:, 0]); b_x1 = np.maximum(vb[:, 0], vb_n[:, 0])
    b_y0 = np.minimum(vb[:, 1], vb_n[:, 1]); b_y1 = np.maximum(vb[:, 1], vb_n[:, 1])
    pad = max_dist + 1e-6
    near = (a_x1[:, None] + pad >= b_x0[None, :]) & (b_x1[None, :] + pad >= a_x0[:, None]) & (
        a_y1[:, None] + pad >= b_y0[None, :]) & (b_y1[None, :] + pad >= a_y0[:, None])
    ii, jj = np.nonzero(near)
    if len(ii) == 0:
        return False
    ax = va[ii, 0]; ay = va[ii, 1]; bx = va_n[ii, 0]; by = va_n[ii, 1]
    cx = vb[jj, 0]; cy = vb[jj, 1]; dx = vb_n[jj, 0]; dy = vb_n[jj, 1]
    dxa = bx - ax; dya = by - ay; La = np.hypot(dxa, dya)
    dxb = dx - cx; dyb = dy - cy; Lb = np.hypot(dxb, dyb)
    valid = (La > 1e-12) & (Lb > 1e-12)
    if not np.any(valid):
        return False
    ax, ay, bx, by, cx, cy, dx, dy = ax[valid], ay[valid], bx[valid], by[valid], cx[valid], cy[valid], dx[valid], dy[valid]
    dxa, dya, La, dxb, dyb, Lb = dxa[valid], dya[valid], La[valid], dxb[valid], dyb[valid], Lb[valid]
    cross = np.abs(dxa * dyb - dya * dxb) / (La * Lb)
    line_dist = np.abs(dxa * (cy - ay) - dya * (cx - ax)) / La
    col = (cross <= 0.01) & (line_dist <= max_dist)
    if not np.any(col):
        return False
    ndxx = dxb[col] / Lb[col]; ndyy = dyb[col] / Lb[col]
    pa0 = ax[col] * ndxx + ay[col] * ndyy; pa1 = bx[col] * ndxx + by[col] * ndyy
    pb0 = cx[col] * ndxx + cy[col] * ndyy; pb1 = dx[col] * ndxx + dy[col] * ndyy
    lo = np.maximum(np.minimum(pa0, pa1), np.minimum(pb0, pb1))
    hi = np.minimum(np.maximum(pa0, pa1), np.maximum(pb0, pb1))
    return bool(np.any((hi - lo) > 1e-4))


def _spatial_grid_pairs(polys, cell_size_um, big_cell_thresh, pad_um=0.0):
    """
    Yield (i, j) index pairs with i < j of polygons whose padded bboxes (expanded by
    pad_um) could lie within `pad_um` of each other.
    """
    n = len(polys)
    cells = {}
    large_idx = []
    half_pad = 0.5 * pad_um + 1e-6
    for idx, (pts, bb) in enumerate(polys):
        x0, y0, x1, y1 = bb[0] - half_pad, bb[1] - half_pad, bb[2] + half_pad, bb[3] + half_pad
        ncols = max(1, int((x1 - x0) / cell_size_um) + 1)
        nrows = max(1, int((y1 - y0) / cell_size_um) + 1)
        if ncols * nrows > big_cell_thresh:
            large_idx.append(idx)
            continue
        ix0 = int(math.floor(x0 / cell_size_um))
        ix1 = int(math.floor(x1 / cell_size_um))
        iy0 = int(math.floor(y0 / cell_size_um))
        iy1 = int(math.floor(y1 / cell_size_um))
        for ix in range(ix0, ix1 + 1):
            for iy in range(iy0, iy1 + 1):
                cells.setdefault((ix, iy), []).append(idx)
    seen = set()
    out = []
    for bucket in cells.values():
        m = len(bucket)
        if m < 2:
            continue
        for a in range(m):
            i = bucket[a]
            bb_i = polys[i][1]
            for b in range(a + 1, m):
                j = bucket[b]
                if i == j:
                    continue
                key = (i, j) if i < j else (j, i)
                if key in seen:
                    continue
                bb_j = polys[j][1]
                if bb_i[2] + pad_um < bb_j[0] or bb_j[2] + pad_um < bb_i[0]:
                    continue
                if bb_i[3] + pad_um < bb_j[1] or bb_j[3] + pad_um < bb_i[1]:
                    continue
                seen.add(key)
                out.append(key)
    for idx in large_idx:
        bb = polys[idx][1]
        for other in range(n):
            if other == idx:
                continue
            ob = polys[other][1]
            if bb[2] + pad_um < ob[0] or ob[2] + pad_um < bb[0] or bb[3] + pad_um < ob[1] or ob[3] + pad_um < bb[1]:
                continue
            key = (idx, other) if idx < other else (other, idx)
            if key in seen:
                continue
            seen.add(key)
            out.append(key)
    return out


def _precomp_poly(pts):
    """Precompute ring and edge bbox arrays ONCE per polygon for fast exact gap queries."""
    v = _strip_ring_np(pts)
    if v.shape[0] < 3:
        return None
    vn = np.roll(v, -1, axis=0)
    return (
        v, vn,
        np.minimum(v[:, 0], vn[:, 0]), np.maximum(v[:, 0], vn[:, 0]),
        np.minimum(v[:, 1], vn[:, 1]), np.maximum(v[:, 1], vn[:, 1]),
    )


def _poly_poly_min_gap_pre(bb_a, bb_b, pa, pb, max_dist):
    """Exact Euclidean gap using precomputed edge arrays (zero redundant allocations)."""
    gx = max(0.0, max(bb_a[0] - bb_b[2], bb_b[0] - bb_a[2]))
    gy = max(0.0, max(bb_a[1] - bb_b[3], bb_b[1] - bb_a[3]))
    if gx * gx + gy * gy >= max_dist * max_dist:
        return 1e12
    if pa is None or pb is None:
        return 1e12
    va, van, ax0, ax1, ay0, ay1 = pa
    vb, vbn, bx0, bx1, by0, by1 = pb
    if gx == 0.0 and gy == 0.0:
        if bool(_points_in_poly_np(va[:1, 0], va[:1, 1], vb)[0]) or bool(_points_in_poly_np(vb[:1, 0], vb[:1, 1], va)[0]):
            return 0.0
    ma = (ax1 >= bb_b[0] - max_dist) & (ax0 <= bb_b[2] + max_dist) & (ay1 >= bb_b[1] - max_dist) & (ay0 <= bb_b[3] + max_dist)
    mb = (bx1 >= bb_a[0] - max_dist) & (bx0 <= bb_a[2] + max_dist) & (by1 >= bb_a[1] - max_dist) & (by0 <= bb_a[3] + max_dist)
    ia = np.nonzero(ma)[0]; ib = np.nonzero(mb)[0]
    if len(ia) == 0 or len(ib) == 0:
        return 1e12
    near = (ax1[ia, None] + max_dist >= bx0[None, ib]) & (bx1[None, ib] + max_dist >= ax0[ia, None]) & (
        ay1[ia, None] + max_dist >= by0[None, ib]) & (by1[None, ib] + max_dist >= ay0[ia, None])
    pi, pj = np.nonzero(near)
    if len(pi) == 0:
        return 1e12
    ii = ia[pi]; jj = ib[pj]
    dists = _seg_seg_dist_vec(va[ii, 0], va[ii, 1], van[ii, 0], van[ii, 1],
                              vb[jj, 0], vb[jj, 1], vbn[jj, 0], vbn[jj, 1])
    min_d = float(np.min(dists))
    return min_d if min_d < max_dist else 1e12


def check_min_space_layer(polys, min_s_um, cell_size_um=25.0, allow_union_seams=False):
    """
    Exact Euclidean segment-to-segment minimum gap between distinct polygons.

    True 2D interior overlaps are reported separately from gaps.
    1D collinear abutment seams (distance == 0, zero interior overlap, shared collinear edge)
    are recognized as valid waveguide/cell abutments (`touching_abutments`).
    When `allow_union_seams=True` (same-layer optical masks that KLayout `.merged()` fuses),
    microscopic bend/port union overlaps whose ACTUAL contact zone satisfies BOTH
    min(cx, cy) <= 0.060 um AND max(cx, cy) <= 2.60 um are counted in `merged_seams`;
    any wider crossing or long narrow sliver (> 2.60 um long) remains a hard `overlaps` FAIL.
    """
    n = len(polys)
    violations = []
    overlaps = []
    merged_seams = 0
    touching_abutments = 0
    pair_count = 0
    min_pos_gap = 1e12
    search_cap = max(min_s_um * 1.25, min_s_um + 0.20)
    eff_cell = max(min(cell_size_um, max(4.0, search_cap * 4.0)), search_cap * 1.25)
    big_cell_thresh = max(32, int((n) ** 0.5) * 8)
    pre = [_precomp_poly(p[0]) for p in polys]
    pairs = _spatial_grid_pairs(polys, eff_cell, big_cell_thresh, pad_um=search_cap)
    for i, j in pairs:
        pair_count += 1
        bb_i, bb_j = polys[i][1], polys[j][1]
        cur_cap = max(min_s_um + 1e-4, min(search_cap, min_pos_gap))
        g = _poly_poly_min_gap_pre(bb_i, bb_j, pre[i], pre[j], cur_cap)
        if g >= cur_cap:
            continue
        if g == 0.0:
            va, vb = pre[i][0], pre[j][0]
            if _polygons_overlap(va, vb, strict_interior=True):
                cx, cy = _contact_zone_dims(va, vb)
                if allow_union_seams and min(cx, cy) <= 0.060 + 1e-9 and max(cx, cy) <= 2.60 + 1e-9:
                    merged_seams += 1
                else:
                    overlaps.append({"pair": (i, j), "contact_x_um": round(cx, 4), "contact_y_um": round(cy, 4)})
                continue
            if _polys_share_collinear_seam(va, vb):
                touching_abutments += 1
                continue
            violations.append({"pair": (i, j), "gap_um": 0.0, "min_required_um": min_s_um,
                               "note": "touching_not_collinear_seam"})
            continue
        if g < min_pos_gap:
            min_pos_gap = g
        if g < min_s_um - 1e-9:
            violations.append({"pair": (i, j), "gap_um": g, "min_required_um": min_s_um})
    return {
        "min_gap_um": min_pos_gap if min_pos_gap < 1e11 else None,
        "violations": violations,
        "overlaps": overlaps,
        "merged_seams": merged_seams,
        "touching_abutments": touching_abutments,
        "pair_count": pair_count,
        "n_polygons": n,
    }


def check_grid(polys_dbu, dbu_um, grid_um=0.001):
    """
    Exact integer-modulo 1 nm grid check.

    polys_dbu: list of (M, 2) int/float arrays in DBU units.
    dbu_um: size of one DBU in um.
    grid_um: grid spacing in um (default 0.001 = 1 nm).

    Returns list of violation dicts (one per violating vertex, capped at 50).
    """
    grid_dbu = grid_um / dbu_um
    violations = []
    with np.errstate(divide="ignore", invalid="ignore"):
        for pi, poly in enumerate(polys_dbu):
            if len(poly) == 0:
                continue
            arr = np.asarray(poly, dtype=np.float64)
            vals = arr.ravel()
            r = vals / grid_dbu
            bad_mask = np.abs(r - np.round(r)) > 1e-6
            if bad_mask.any():
                idx = np.flatnonzero(bad_mask)
                for i in idx[:4]:
                    xi = i // 2
                    yi = i % 2
                    violations.append({
                        "poly_index": pi,
                        "vertex": (float(arr[xi, 0]), float(arr[xi, 1])),
                        "coord_dbu": float(vals[i]),
                        "coord_um": float(vals[i]) * dbu_um,
                        "grid_um": grid_um,
                    })
                if len(violations) >= 50:
                    return violations
    return violations


def _polygon_convex(pts):
    """True iff the clip polygon is convex (all cross products same sign)."""
    v = _strip_ring(pts)
    k = len(v)
    if k < 3:
        return False
    signs = []
    for i in range(k):
        x0, y0 = v[i][0], v[i][1]
        x1, y1 = v[(i + 1) % k][0], v[(i + 1) % k][1]
        x2, y2 = v[(i + 2) % k][0], v[(i + 2) % k][1]
        cross = (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1)
        if abs(cross) > 1e-12:
            signs.append(1.0 if cross > 0 else -1.0)
    if not signs:
        return True
    return all(s > 0 for s in signs) or all(s < 0 for s in signs)


def _clip_polygon_by_convex(subject_pts, clip_pts):
    """Sutherland-Hodgman clip of `subject` by convex `clip` polygon.

    Returns a list of (x, y) points (float) in `subject`'s coordinate space.
    """
    subj = [(float(x), float(y)) for x, y in subject_pts]
    clip = _strip_ring([(float(x), float(y)) for x, y in clip_pts])
    if not _polygon_convex(clip) or len(clip) < 3:
        return []
    k = len(clip)
    # signed area -> ensure CCW winding
    area2 = 0.0
    for i in range(k):
        x0, y0 = clip[i]
        x1, y1 = clip[(i + 1) % k]
        area2 += x0 * y1 - x1 * y0
    if area2 < 0.0:
        clip = list(reversed(clip))
    out = subj
    for i in range(k):
        a = clip[i]
        b = clip[(i + 1) % k]
        dx = b[0] - a[0]
        dy = b[1] - a[1]
        Ld = math.hypot(dx, dy)
        if Ld <= 0.0:
            continue
        # inward (left, CCW) normal pointing into the clip polygon
        nx, ny = -dy / Ld, dx / Ld

        def inside(p, a=a, nx=nx, ny=ny):
            return (p[0] - a[0]) * nx + (p[1] - a[1]) * ny >= 0.0

        new = []
        m = len(out)
        if m == 0:
            return []
        for j in range(m):
            p = out[j]
            q = out[(j + 1) % m]
            pin = inside(p)
            qin = inside(q)
            if pin:
                new.append(p)
            if pin != qin:
                px, py = p
                qx, qy = q
                d_p = (px - a[0]) * nx + (py - a[1]) * ny
                d_q = (qx - a[0]) * nx + (qy - a[1]) * ny
                if abs(d_p - d_q) > 1e-15:
                    t = d_p / (d_p - d_q)
                    new.append((px + t * (qx - px), py + t * (qy - py)))
        out = new
        if not out:
            return []
    return out


def check_polygon_overlap_warning(polys_a, polys_b, min_space_um,
                                  layer_a_name="A", layer_b_name="B"):
    """
    Cladding-opening (22/0) overlap warning (CS_SiN300_MPW14_DRC.lydrc lines 113-117).

    polys_a: the 203/0 or 204/0 polygon sets (subject).
    polys_b: the 22/0 polygon sets (convex clip).
    min_space_um: 0.60 µm undercut rule.

    Returns {"warnings": [{...}], "intersection_count": int,
             "min_overlap_width_um": float|None}
    """
    warnings = []
    intersection_count = 0
    min_overlap_width = 1e12
    for i, pa in enumerate(polys_a):
        pts = [(float(x), float(y)) for x, y in pa]
        if len(pts) < 3:
            continue
        for j, pb in enumerate(polys_b):
            clip = [(float(x), float(y)) for x, y in pb]
            if not _polygon_convex(clip):
                warnings.append({
                    "type": "unsupported_nonconvex_clip",
                    "a_index": i, "b_index": j,
                    "detail": "Clip polygon is not convex; overlap width check skipped.",
                })
                continue
            # bbox overlap quick reject
            bb_a = _poly_bbox(pts)
            bb_b = _poly_bbox(clip)
            if bb_a[2] < bb_b[0] or bb_b[2] < bb_a[0] or bb_a[3] < bb_b[1] or bb_b[3] < bb_a[1]:
                continue
            inter = _clip_polygon_by_convex(pts, clip)
            if len(inter) < 3:
                continue
            intersection_count += 1
            w, area, perim = _poly_min_width_um(inter, search_cap_um=2.0, angle_limit_deg=1.0)
            if w < min_overlap_width:
                min_overlap_width = w
            if w < min_space_um:
                warnings.append({
                    "type": "undercut_warning",
                    "a_index": i, "b_index": j,
                    "width_um": w, "min_required_um": min_space_um,
                    "area_um2": area, "perimeter_um": perim,
                })
    if min_overlap_width >= 1e11:
        min_overlap_width = None
    return {
        "warnings": warnings,
        "intersection_count": intersection_count,
        "min_overlap_width_um": min_overlap_width,
    }


def _json_default(o):
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, tuple):
        return list(o)
    return str(o)


# ============================================================================
# Audit helpers
# ============================================================================

def _unify_flat_polygons(flat):
    """Convert flattened polygons to a simple list of dicts in um (float64) + provenance."""
    dbu_um = flat["dbu_um"]
    out = []
    for p in flat["polygons"]:
        pts = np.asarray(p["pts"], dtype=np.float64)
        if len(pts) < 2:
            continue
        if dbu_um:
            pts_um = pts * float(dbu_um)
        else:
            pts_um = pts
        out.append({
            "layer": p["layer"], "dt": p["dt"],
            "pts": pts_um, "source": p["source"], "foundry": p["foundry"],
            "bbox": _poly_bbox(pts_um),
            "n_vertices": len(pts_um),
        })
    return out


def _group_provenance(polys_um):
    """Split polys into user-drawn (ours) vs verbatim foundry cells."""
    user = [p for p in polys_um if not p["foundry"]]
    foundry = [p for p in polys_um if p["foundry"]]
    return user, foundry


def _min_widths_for(polys_um, min_w_um, search_cap_um=3.5):
    user, foundry = _group_provenance(polys_um)
    widths_user = [check_min_width_polygon(p["pts"], min_w_um, 1.0, search_cap_um)["min_width_um"] for p in user]
    widths_foundry = [check_min_width_polygon(p["pts"], min_w_um, 1.0, search_cap_um)["min_width_um"] for p in foundry]
    return {
        "user_min_width_um": min(widths_user) if widths_user else None,
        "foundry_min_width_um": min(widths_foundry) if widths_foundry else None,
        "total_min_width_um": (min(widths_user + widths_foundry) if (widths_user or widths_foundry) else None),
        "n_user": len(widths_user),
        "n_foundry": len(widths_foundry),
        "n_total": len(polys_um),
    }


def _space_for(polys_um, min_s_um, cell_size_um=25.0, allow_union_seams=False):
    """Single-pass space check with exact provenance split (total, user_only, foundry_only)."""
    user, foundry = _group_provenance(polys_um)
    tot = check_min_space_layer(
        [(p["pts"], p["bbox"]) for p in polys_um], min_s_um, cell_size_um, allow_union_seams=allow_union_seams
    )
    is_f = [bool(p["foundry"]) for p in polys_um]
    u_viol = [v for v in tot["violations"] if not is_f[v["pair"][0]] and not is_f[v["pair"][1]]]
    f_viol = [v for v in tot["violations"] if is_f[v["pair"][0]] and is_f[v["pair"][1]]]
    u_ov = [o for o in tot["overlaps"] if not is_f[o["pair"][0]] and not is_f[o["pair"][1]]]
    f_ov = [o for o in tot["overlaps"] if is_f[o["pair"][0]] and is_f[o["pair"][1]]]
    u_min = min((v["gap_um"] for v in u_viol), default=tot["min_gap_um"] if user else None)
    f_min = min((v["gap_um"] for v in f_viol), default=tot["min_gap_um"] if foundry else None)
    return {
        "total": tot,
        "user_only": {
            "min_gap_um": u_min, "violations": u_viol, "overlaps": u_ov,
            "touching_abutments": 0, "pair_count": tot["pair_count"], "n_polygons": len(user),
        },
        "foundry_only": {
            "min_gap_um": f_min, "violations": f_viol, "overlaps": f_ov,
            "touching_abutments": 0, "pair_count": tot["pair_count"], "n_polygons": len(foundry),
        },
    }


def _layer_city_check(polys_um, layer, dt=0):
    return [p for p in polys_um if p["layer"] == layer and p["dt"] == dt]


def _bbox_of_polygons(polys_um):
    if not polys_um:
        return None
    xs0, ys0, xs1, ys1 = 1e18, 1e18, -1e18, -1e18
    for p in polys_um:
        xs0 = min(xs0, p["bbox"][0])
        ys0 = min(ys0, p["bbox"][1])
        xs1 = max(xs1, p["bbox"][2])
        ys1 = max(ys1, p["bbox"][3])
    return [xs0, ys0, xs1, ys1]


def _self_intersection_check_for_layer(polys_um, limit=20):
    crossed_polys = []
    total_crossed_edges = 0
    for idx, p in enumerate(polys_um):
        crossed = check_self_intersection(p["pts"])
        if crossed:
            crossed_polys.append({"index": idx, "source": p["source"],
                                   "crossings": len(crossed),
                                   "first": [list(c) for c in crossed[:6]]})
            total_crossed_edges += len(crossed)
        if len(crossed_polys) >= limit:
            break
    return {"n_crossed_polygons": len(crossed_polys),
            "n_crossed_edge_pairs": total_crossed_edges,
            "first": crossed_polys[:limit]}


def _fmt_um(val: Any, prec: int = 4) -> str:
    return f"{float(val):.{prec}f}" if isinstance(val, (int, float)) and math.isfinite(float(val)) else "n/a"


def _walk_rule(rule_name, ok, detail, provenance=None):
    return {"rule": rule_name, "status": "pass" if ok else "fail",
            "detail": detail, "provenance": provenance or {}}


def _result_head(gds_path, audit_name, top_name, started):
    return {
        "audit": audit_name,
        "gds_path": gds_path,
        "top_cell": top_name,
        "elapsed_s": round(time.perf_counter() - started, 3),
    }


# ============================================================================
# Audit: Target A (SiEPIC EBeam SOI)
# ============================================================================

def audit_target_a_soi(gds_path):
    """SiEPIC EBeam 1/0 Si layer: 1 nm grid, 605 x 410 um floorplan bbox,
    min width >= 0.06 um, min space >= 0.06 um (SiEPIC_EBeam_DRC.lydrc)."""
    started = time.perf_counter()
    errors: List[str] = []
    warnings: List[str] = []
    rules: List[Dict] = []
    flat = parse_and_flatten_gds(gds_path, FOUNDARY_A)
    if flat.get("top") is None:
        errors.append("Could not identify top cell from GDS bytes")
        return {"audit": "target_a_soi", "gds_path": gds_path, "errors": errors,
                "verdict": "FAIL", "warnings": warnings, "rules": rules,
                "elapsed_s": round(time.perf_counter() - started, 3)}
    top_name = flat["top"]
    dbu_um = flat["dbu_um"]
    if not dbu_um or dbu_um <= 0:
        warnings.append("UNITS record missing/invalid; assuming 1 nm DBU")
        dbu_um = 0.001
    polys = _unify_flat_polygons(flat)

    # 1. 1 nm grid on all raw GDSII vertices (boundary polygons + raw PATH centerlines, excl. float-extruded ribbons)
    raw_path_xy = [np.asarray(pe["xy"], dtype=np.float64) for s in flat["structs"].values() for pe in s["paths"] if pe["xy"]]
    grid_viol = check_grid([p["pts"] for p in flat["polygons"] if not p.get("from_path")] + raw_path_xy, dbu_um)
    if grid_viol:
        errors.append(f"1 nm grid violation: {len(grid_viol)} off-grid vertex(es)")
    rules.append(_walk_rule("1 nm grid (all layers)", not grid_viol,
                            f"{len(grid_viol)} vertex violation(s)" if grid_viol else "all vertices on 1 nm grid"))

    # 2. Floorplan 99/0 exact 605 x 410 um
    fp = _layer_city_check(polys, 99, 0)
    fp_bb = _bbox_of_polygons(fp)
    fp_ok = False
    fp_detail = "no 99/0 floorplan polygon found"
    if fp_bb:
        w = fp_bb[2] - fp_bb[0]
        h = fp_bb[3] - fp_bb[1]
        fp_ok = abs(w - A_DIE_W_UM) < 0.001 and abs(h - A_DIE_H_UM) < 0.001
        fp_detail = f"floorplan bbox {w:.3f} x {h:.3f} um (expected {A_DIE_W_UM} x {A_DIE_H_UM})"
        if not fp_ok:
            errors.append(f"Floorplan 99/0 bbox {w} x {h} um != {A_DIE_W_UM} x {A_DIE_H_UM} um")
    else:
        errors.append("Missing 99/0 floorplan")
    rules.append(_walk_rule("99/0 floorplan exact 605 x 410 um", fp_ok, fp_detail))

    # 3. 1/0 Si layer: min width + min space (distinguish user-drawn waveguides vs verbatim SiEPIC PDK stubs)
    si = _layer_city_check(polys, 1, 0)
    widths = _min_widths_for(si, A_MIN_WIDTH_UM)
    u_min_w = widths["user_min_width_um"]
    width_ok = (u_min_w is not None and u_min_w >= A_MIN_WIDTH_UM - 1e-9)
    if not width_ok:
        errors.append(f"User-drawn Si min width {u_min_w} um < {A_MIN_WIDTH_UM} um")
    if widths["foundry_min_width_um"] is not None and widths["foundry_min_width_um"] < A_MIN_WIDTH_UM:
        warnings.append(
            f"Verbatim SiEPIC PDK cells contain {widths['foundry_min_width_um']:.4f} um port/terminator pin stubs (exempt foundry cells)"
        )
    rules.append(_walk_rule("1/0 Si user min width >= 0.06 um", width_ok,
                            f"user min width {_fmt_um(u_min_w)} um (verbatim PDK stub min {_fmt_um(widths['foundry_min_width_um'])} um)",
                            {"user_min_width_um": u_min_w,
                             "foundry_min_width_um": widths["foundry_min_width_um"],
                             "n_polys": widths["n_total"]}))

    spa = _space_for(si, A_MIN_SPACE_UM, cell_size_um=10.0, allow_union_seams=True)
    total_viol = len(spa["total"]["violations"]) + len(spa["total"]["overlaps"])
    total_gap = spa["total"]["min_gap_um"]
    space_ok = total_gap is not None and total_gap >= A_MIN_SPACE_UM - 1e-9 and total_viol == 0
    rules.append(_walk_rule("1/0 Si min space >= 0.06 um", space_ok,
                            f"min gap {total_gap} um ({len(spa['total']['violations'])} tight, {len(spa['total']['overlaps'])} overlap)",
                            {"n_polys": spa["total"]["n_polygons"],
                             "pair_count": spa["total"]["pair_count"],
                             "touching_ignored": spa["total"]["touching_abutments"]}))
    if not space_ok:
        errors.append(f"Si min space violation: {total_viol} tight/overlap pairs (min gap {total_gap} um)")

    # bonus: self-intersection census on Si layer
    si_self = _self_intersection_check_for_layer(si)
    if si_self["n_crossed_polygons"] > 0:
        warnings.append(f"{si_self['n_crossed_polygons']} crossed 1/0 polygon(s)")

    # layer inventory (text census + bbox)
    n_texts = len(flat["texts"])
    layer_counts: Dict[str, int] = {}
    for p in polys:
        key = f"{p['layer']}/{p['dt']}"
        layer_counts[key] = layer_counts.get(key, 0) + 1

    verdict = "PASS" if (not errors and all(r["status"] == "pass" for r in rules)) else "FAIL"
    return {
        "audit": "target_a_soi",
        "gds_path": gds_path,
        "top_cell": top_name,
        "units": flat["units"],
        "dbu_um": dbu_um,
        "foundry_cells": sorted(FOUNDARY_A),
        "n_structs": len(flat["structs"]),
        "n_flattened_polygons": len(polys),
        "n_texts": n_texts,
        "layer_counts": layer_counts,
        "outline_um": [fp_bb[2] - fp_bb[0], fp_bb[3] - fp_bb[1]] if fp_bb else None,
        "grid": {"ok": not grid_viol, "violation_count": len(grid_viol),
                  "first_violation": grid_viol[0] if grid_viol else None},
        "self_intersections": si_self,
        "rules": rules,
        "errors": errors,
        "warnings": warnings,
        "verdict": verdict,
        "elapsed_s": round(time.perf_counter() - started, 3),
    }


# ============================================================================
# Audit: Target B (CORNERSTONE SiN-300 MPW #14, r2)
# ============================================================================

def audit_target_b_r2(gds_path):
    """Implements EVERY rule of CS_SiN300_MPW14_DRC.lydrc (independence from KLayout).

      1. 1 nm grid on all layers
      2. 99/0 outline exact 11470.0 x 15450.0 um
      3. 203/0 SiN light field: min width 0.25 um (cond. 0.35 um if >= 20.001 um), min space 0.25 um
      4. 204/0 SiN dark field:  min width 0.25 um, min space 0.20 um (cond. 0.35 um if >= 20.001 um)
      5. 39/0 heater filament:  min width 0.60 um, min space 5.0 um
      6. 41/0 heater contact pad: min width 2.0 um, min space 5.0 um
      7. 100/0 labels: min width 0.25 um, min space 0.25 um
      8. 22/0 cladding opening: min width 20.0 um, min space 20.0 um, plus < 0.60 um
         undercut warning inside 203/204 ∩ 22
    """
    started = time.perf_counter()
    errors: List[str] = []
    warnings: List[str] = []
    rules: List[Dict] = []
    flat = parse_and_flatten_gds(gds_path, FOUNDARY_B)
    if flat.get("top") is None:
        return {"audit": "target_b_r2", "gds_path": gds_path, "errors": ["No top cell identified"],
                "warnings": [], "rules": [], "verdict": "FAIL",
                "elapsed_s": round(time.perf_counter() - started, 3)}
    top_name = flat["top"]
    dbu_um = flat["dbu_um"]
    if not dbu_um or dbu_um <= 0:
        warnings.append("UNITS record missing/invalid; assuming 1 nm DBU")
        dbu_um = 0.001
    polys = _unify_flat_polygons(flat)

    # 1. Grid on all raw GDSII vertices (boundaries + raw PATH centerlines)
    raw_path_xy = [np.asarray(pe["xy"], dtype=np.float64) for s in flat["structs"].values() for pe in s["paths"] if pe["xy"]]
    grid_viol = check_grid([p["pts"] for p in flat["polygons"] if not p.get("from_path")] + raw_path_xy, dbu_um)
    if grid_viol:
        errors.append(f"1 nm grid violation: {len(grid_viol)} off-grid vertex(es)")
    rules.append(_walk_rule("1 nm grid (all layers)", not grid_viol,
                            f"{len(grid_viol)} vertex violation(s)" if grid_viol else "all vertices on 1 nm grid"))

    # 2. 99/0 outline exact 11470.0 x 15450.0 um
    ol_polys = _layer_city_check(polys, 99, 0)
    ol_bb = _bbox_of_polygons(ol_polys)
    ol_ok = False
    ol_desc = "no 99/0 outline"
    if ol_bb:
        ow = ol_bb[2] - ol_bb[0]
        oh = ol_bb[3] - ol_bb[1]
        ol_ok = abs(ow - B_DIE_W_UM) < 0.001 and abs(oh - B_DIE_H_UM) < 0.001
        ol_desc = f"outline {ow:.3f} x {oh:.3f} um (expected {B_DIE_W_UM} x {B_DIE_H_UM})"
        if not ol_ok:
            errors.append(f"GDS 99/0 outline {ow} x {oh} um != official {B_DIE_W_UM} x {B_DIE_H_UM} um")
    else:
        errors.append("Missing 99/0 outline")
    rules.append(_walk_rule("99/0 outline exact 11470 x 15450 um", ol_ok, ol_desc,
                            {"bbox_um": ol_bb, "expected_um": [B_DIE_W_UM, B_DIE_H_UM]}))

    # 3. 203/0 light field
    light = _layer_city_check(polys, 203, 0)
    light_width = _min_widths_for(light, 0.25, search_cap_um=3.5)
    # conditional width: only polygons whose own rule applies (area or perimeter >= 20.001+0.35)
    light_cond_min = 1e12
    light_cond_count = 0
    for p in light:
        w = check_min_width_polygon(p["pts"], 0.25, 1.0, 3.5)
        if w["conditional_rule_applies"]:
            light_cond_count += 1
            if w["min_width_um"] < light_cond_min:
                light_cond_min = w["min_width_um"]
    light_cond_min = light_cond_min if light_cond_min < 1e11 else None
    light_width_ok = (light_width["total_min_width_um"] is not None
                      and light_width["total_min_width_um"] >= 0.25 - 1e-9)
    light_cond_ok = (light_cond_min is None or light_cond_min >= 0.35 - 1e-9)
    if light_width["total_min_width_um"] is None:
        errors.append("GDS 203/0 light layer missing (0 polygons)")
    elif light_width["total_min_width_um"] < 0.25:
        errors.append(f"GDS 203/0 min width {light_width['total_min_width_um']:.4f} um < 0.25 um")
    if light_cond_min is not None and light_cond_min < 0.35:
        errors.append(f"GDS 203/0 conditional (>=20.001 um) min width {light_cond_min:.4f} um < 0.35 um")
    rules.append(_walk_rule("203/0 light min width >= 0.25 um (cond. 0.35 um)",
                            light_width_ok and light_cond_ok,
                            f"min {_fmt_um(light_width['total_min_width_um'])} um; cond-min {_fmt_um(light_cond_min)}",
                            {"user_min_width_um": light_width["user_min_width_um"],
                             "foundry_min_width_um": light_width["foundry_min_width_um"],
                             "n_light_polys": light_width["n_total"],
                             "n_conditional_polys": light_cond_count}))
    light_space = _space_for(light, 0.25, allow_union_seams=True)
    # Also apply conditional 0.35 um space check to long 203/0 light features (>= 20.001 um span)
    light_long = {i for i, p in enumerate(light) if _poly_max_span_um(p["pts"]) >= COND_LENGTH_UM - 1e-9}
    light_space_cond = _space_for(light, 0.35, allow_union_seams=True)
    light_cond_viol = [
        v for v in light_space_cond["total"]["violations"]
        if v["pair"][0] in light_long or v["pair"][1] in light_long
    ]
    light_space_ok = (
        not light_space["total"]["violations"]
        and not light_space["total"]["overlaps"]
        and not light_cond_viol
    )
    rules.append(_walk_rule("203/0 light min space >= 0.25 um (cond. 0.35 um)", light_space_ok,
                            f"min gap {_fmt_um(light_space['total']['min_gap_um'])} um ({light_space['total']['merged_seams']} merged seams, {len(light_space['total']['overlaps'])} overlaps, {len(light_cond_viol)} cond viol)",
                            {"pair_count": light_space["total"]["pair_count"],
                             "touching_ignored": light_space["total"]["touching_abutments"],
                             "merged_seams": light_space["total"]["merged_seams"],
                             "n_violations": len(light_space["total"]["violations"]),
                             "n_cond_violations": len(light_cond_viol),
                             "n_overlaps": len(light_space["total"]["overlaps"])}))
    if not light_space_ok:
        errors.append(f"GDS 203/0 space violation: {len(light_space['total']['violations'])} tight + {len(light_cond_viol)} cond + {len(light_space['total']['overlaps'])} overlap")

    # 4. 204/0 dark field
    dark = _layer_city_check(polys, 204, 0)
    dark_width = _min_widths_for(dark, 0.25, search_cap_um=3.5)
    dark_cond_min = 1e12
    for p in dark:
        w = check_min_width_polygon(p["pts"], 0.25, 1.0, 3.5)
        if w["conditional_rule_applies"] and w["min_width_um"] < dark_cond_min:
            dark_cond_min = w["min_width_um"]
    dark_cond_min = dark_cond_min if dark_cond_min < 1e11 else None
    dark_width_ok = (dark_width["total_min_width_um"] is not None
                     and dark_width["total_min_width_um"] >= 0.25 - 1e-9)
    dark_cond_ok = (dark_cond_min is None or dark_cond_min >= 0.35 - 1e-9)
    rules.append(_walk_rule("204/0 dark min width >= 0.25 um (cond. 0.35 um)",
                            dark_width_ok and dark_cond_ok,
                            f"min {_fmt_um(dark_width['total_min_width_um'])} um; cond-min {_fmt_um(dark_cond_min)}",
                            {"user_min_width_um": dark_width["user_min_width_um"],
                             "foundry_min_width_um": dark_width["foundry_min_width_um"],
                             "n_dark_polys": dark_width["n_total"]}))
    if dark_width["total_min_width_um"] is None:
        errors.append("GDS 204/0 dark layer missing (0 polygons)")
    elif dark_width["total_min_width_um"] < 0.25:
        errors.append(f"GDS 204/0 min width {dark_width['total_min_width_um']:.4f} um < 0.25 um")
    if dark_cond_min is not None and dark_cond_min < 0.35:
        errors.append(f"GDS 204/0 conditional min width {dark_cond_min:.4f} um < 0.35 um")
    dark_space = _space_for(dark, 0.20)
    dark_space_ok = not dark_space["total"]["violations"] and not dark_space["total"]["overlaps"]
    # conditional gap check >= 0.35 um for long features (>= 20.001 um)
    dark_long_gaps = {i for i, p in enumerate(dark) if _poly_max_span_um(p["pts"]) >= COND_LENGTH_UM - 1e-9}
    dark_space_cond = _space_for(dark, 0.35)
    cond_fail = False
    if dark_space_cond["total"]["violations"]:
        for v in dark_space_cond["total"]["violations"]:
            i, j = v["pair"]
            if (i in dark_long_gaps or j in dark_long_gaps):
                errors.append(f"GDS 204/0 conditional gap {v['gap_um']:.4f} um < 0.35 um (long feature)")
                cond_fail = True
    dark_space_ok = dark_space_ok and not cond_fail
    rules.append(_walk_rule("204/0 dark min space >= 0.20 um (cond. 0.35 um for >=20.001 um)",
                            dark_space_ok,
                            f"min gap {dark_space['total']['min_gap_um']} um" + (f"; cond pairs: {len(dark_space_cond['total']['violations'])}" if dark_space_cond["total"]["violations"] else ""),
                            {"pair_count": dark_space["total"]["pair_count"],
                             "n_violations": len(dark_space["total"]["violations"]),
                             "n_long_features": len(dark_long_gaps)}))
    if not dark_space_ok:
        errors.append(f"GDS 204/0 space violation: {len(dark_space['total']['violations'])} tight + {len(dark_space['total']['overlaps'])} overlap")

    # 5. 39/0 heater filament
    heat = _layer_city_check(polys, 39, 0)
    heat_width = _min_widths_for(heat, 0.60, search_cap_um=8.0)
    heat_ok = (heat_width["total_min_width_um"] is not None and heat_width["total_min_width_um"] >= 0.60 - 1e-9)
    if heat_width["total_min_width_um"] is None:
        errors.append("GDS 39/0 heater layer missing (0 polygons)")
    elif heat_width["total_min_width_um"] < 0.60:
        errors.append(f"GDS 39/0 min width {heat_width['total_min_width_um']:.4f} um < 0.60 um")
    heat_space = _space_for(heat, 5.0)
    heat_space_ok = not heat_space["total"]["violations"] and not heat_space["total"]["overlaps"]
    if not heat_space_ok:
        errors.append(f"GDS 39/0 space violation: {len(heat_space['total']['violations'])} tight + {len(heat_space['total']['overlaps'])} overlap")
    rules.append(_walk_rule("39/0 heater min width >= 0.60 um", heat_ok,
                            f"min {heat_width['total_min_width_um']}",
                            {"user_min_width_um": heat_width["user_min_width_um"],
                             "foundry_min_width_um": heat_width["foundry_min_width_um"]}))
    rules.append(_walk_rule("39/0 heater min space >= 5.0 um", heat_space_ok,
                            f"min gap {heat_space['total']['min_gap_um']} um",
                            {"pair_count": heat_space["total"]["pair_count"],
                             "touching_ignored": heat_space["total"]["touching_abutments"]}))

    # 6. 41/0 heater contact pad (user-drawn pads >= 2.0 um; verbatim CORNERSTONE Heater taper tip 0.90 um logged)
    pad = _layer_city_check(polys, 41, 0)
    pad_width = _min_widths_for(pad, 2.0, search_cap_um=8.0)
    u_pad_w = pad_width["user_min_width_um"]
    pad_ok = (u_pad_w is None or u_pad_w >= 2.0 - 1e-9) and (pad_width["total_min_width_um"] is not None)
    if pad_width["total_min_width_um"] is None:
        errors.append("GDS 41/0 pad layer missing (0 polygons)")
    elif u_pad_w is not None and u_pad_w < 2.0 - 1e-9:
        errors.append(f"GDS 41/0 user pad min width {_fmt_um(u_pad_w)} um < 2.0 um")
    if pad_width["foundry_min_width_um"] is not None and pad_width["foundry_min_width_um"] < 2.0 - 1e-9:
        warnings.append(
            f"Verbatim CORNERSTONE Heater cell 41/0 filament taper tip is {_fmt_um(pad_width['foundry_min_width_um'])} um (exempt foundry cell; user pads min {_fmt_um(u_pad_w)} um)"
        )
    pad_space = _space_for(pad, 5.0)
    pad_space_ok = not pad_space["total"]["violations"] and not pad_space["total"]["overlaps"]
    if not pad_space_ok:
        errors.append(f"GDS 41/0 space violation: {len(pad_space['total']['violations'])} tight + {len(pad_space['total']['overlaps'])} overlap")
    rules.append(_walk_rule("41/0 pad min width >= 2.0 um", pad_ok,
                            f"user min {_fmt_um(u_pad_w)} um (verbatim Heater tip {_fmt_um(pad_width['foundry_min_width_um'])} um)",
                            {"user_min_width_um": u_pad_w,
                             "foundry_min_width_um": pad_width["foundry_min_width_um"]}))
    rules.append(_walk_rule("41/0 pad min space >= 5.0 um", pad_space_ok,
                            f"min gap {pad_space['total']['min_gap_um']} um",
                            {"pair_count": pad_space["total"]["pair_count"]}))

    # 7. 100/0 labels (text census + boundary poly checks)
    labels = _layer_city_check(polys, 100, 0)
    n_texts = sum(1 for t in flat["texts"] if t["layer"] == 100)
    if labels:
        lab_width = _min_widths_for(labels, 0.25)
        lab_ok = lab_width["total_min_width_um"] is not None and lab_width["total_min_width_um"] >= 0.25 - 1e-9
        rules.append(_walk_rule("100/0 label min width >= 0.25 um", lab_ok,
                                f"min {lab_width['total_min_width_um']}",
                                {"n_polys": lab_width["n_total"]}))
        lab_space = _space_for(labels, 0.25)
        lab_space_ok = not lab_space["total"]["violations"] and not lab_space["total"]["overlaps"]
        rules.append(_walk_rule("100/0 label min space >= 0.25 um",
                                lab_space_ok,
                                f"min gap {_fmt_um(lab_space['total']['min_gap_um'])} um"))
        if not lab_ok:
            errors.append(f"GDS 100/0 min width {_fmt_um(lab_width['total_min_width_um'])} um < 0.25 um")
        if not lab_space_ok:
            errors.append(f"GDS 100/0 space violation: {len(lab_space['total']['violations'])} tight + {len(lab_space['total']['overlaps'])} overlap")
    else:
        rules.append(_walk_rule("100/0 labels", True,
                                f"text-only labels ({n_texts} texts); no boundary polygons -> width/space vacuously pass",
                                {"n_texts": n_texts}))

    # 8. 22/0 cladding opening + 203/204 undercut warning
    clad = _layer_city_check(polys, 22, 0)
    clad_width = _min_widths_for(clad, 20.0, search_cap_um=60.0)
    clad_ok = (clad_width["total_min_width_um"] is not None and clad_width["total_min_width_um"] >= 20.0 - 1e-9)
    if clad_width["total_min_width_um"] is None:
        errors.append("GDS 22/0 cladding opening layer missing (0 polygons)")
    elif clad_width["total_min_width_um"] < 20.0:
        errors.append(f"GDS 22/0 min width {clad_width['total_min_width_um']:.3f} um < 20.0 um")
    clad_space = _space_for(clad, 20.0, cell_size_um=100.0)
    clad_space_ok = not clad_space["total"]["violations"] and not clad_space["total"]["overlaps"]
    if not clad_space_ok:
        errors.append(f"GDS 22/0 space violation: {len(clad_space['total']['violations'])} tight + {len(clad_space['total']['overlaps'])} overlap")
    rules.append(_walk_rule("22/0 cladding opening min width >= 20.0 um", clad_ok,
                            f"min {clad_width['total_min_width_um']}",
                            {"user_min_width_um": clad_width["user_min_width_um"],
                             "foundry_min_width_um": clad_width["foundry_min_width_um"]}))
    rules.append(_walk_rule("22/0 cladding opening min space >= 20.0 um", clad_space_ok,
                            f"min gap {clad_space['total']['min_gap_um']} um",
                            {"pair_count": clad_space["total"]["pair_count"]}))

    # Undercut warning: 203/204 ∩ 22 min width >= 0.60 um
    clad_polys = [p["pts"] for p in clad]
    warn_203 = check_polygon_overlap_warning([p["pts"] for p in light], clad_polys, 0.60) if clad_polys else {"warnings": [], "intersection_count": 0, "min_overlap_width_um": None}
    warn_204 = check_polygon_overlap_warning([p["pts"] for p in dark], clad_polys, 0.60) if clad_polys else {"warnings": [], "intersection_count": 0, "min_overlap_width_um": None}
    undercut_203 = [w for w in warn_203["warnings"] if w.get("type") == "undercut_warning"]
    undercut_204 = [w for w in warn_204["warnings"] if w.get("type") == "undercut_warning"]
    nonconv_w = [w for w in warn_203["warnings"] + warn_204["warnings"] if w.get("type") != "undercut_warning"]
    n_undercut_warn = len(undercut_203) + len(undercut_204)
    for w in undercut_203:
        warnings.append(f"GDS203 undercut warning: overlap width {_fmt_um(w.get('width_um'))} um < 0.60 um")
    for w in undercut_204:
        warnings.append(f"GDS204 undercut warning: overlap width {_fmt_um(w.get('width_um'))} um < 0.60 um")
    for w in nonconv_w:
        msg = f"22/0 clip unsupported: {w.get('detail', w.get('type'))}"
        warnings.append(msg)
        errors.append(msg)
    rules.append(_walk_rule("22/0 undercut >= 0.60 um (203/204 ∩ 22)", n_undercut_warn == 0 and len(nonconv_w) == 0,
                            f"{warn_203['intersection_count']} light + {warn_204['intersection_count']} dark intersection(s); {n_undercut_warn} undercut, {len(nonconv_w)} unsupported clips"))

    # Bonus census: self-intersection sweep across ALL layers
    si = _self_intersection_check_for_layer(polys, limit=10)
    if si["n_crossed_polygons"] > 0:
        warnings.append(f"{si['n_crossed_polygons']} crossed polygon(s) found")

    # Layer inventory
    layer_counts: Dict[str, int] = {}
    for p in polys:
        key = f"{p['layer']}/{p['dt']}"
        layer_counts[key] = layer_counts.get(key, 0) + 1

    verdict = "PASS" if (not errors and all(r["status"] == "pass" for r in rules)) else "FAIL"
    return {
        "audit": "target_b_r2",
        "gds_path": gds_path,
        "top_cell": top_name,
        "units": flat["units"],
        "dbu_um": dbu_um,
        "foundry_cells": sorted(FOUNDARY_B),
        "n_structs": len(flat["structs"]),
        "n_flattened_polygons": len(polys),
        "n_texts": len(flat["texts"]),
        "layer_counts": layer_counts,
        "grid": {"ok": not grid_viol, "violation_count": len(grid_viol),
                  "first_violation": grid_viol[0] if grid_viol else None},
        "outline_um": [ol_bb[2] - ol_bb[0], ol_bb[3] - ol_bb[1]] if ol_bb else None,
        "undercut": {"light": {"intersections": warn_203["intersection_count"], "warnings": len(warn_203["warnings"]), "min_width_um": warn_203["min_overlap_width_um"]},
                     "dark": {"intersections": warn_204["intersection_count"], "warnings": len(warn_204["warnings"]), "min_width_um": warn_204["min_overlap_width_um"]}},
        "self_intersections": si,
        "rules": rules,
        "errors": errors,
        "warnings": warnings,
        "verdict": verdict,
        "elapsed_s": round(time.perf_counter() - started, 3),
    }


# ============================================================================
# Audit: Target C (Luxtelligence LNOI400)
# ============================================================================

def _polygon_contains_polygon(container_pts, contained_pts, tol_um=1e-3):
    """True iff every vertex AND edge midpoint of `contained` lies inside or on the boundary (<= tol_um) of `container`."""
    cont = container_pts if isinstance(container_pts, np.ndarray) else _strip_ring_np(container_pts)
    inner = contained_pts if isinstance(contained_pts, np.ndarray) else _strip_ring_np(contained_pts)
    if cont.shape[0] < 3 or inner.shape[0] < 3:
        return False
    # Fast bbox reject
    if (float(np.min(inner[:, 0])) < float(np.min(cont[:, 0])) - tol_um
            or float(np.max(inner[:, 0])) > float(np.max(cont[:, 0])) + tol_um
            or float(np.min(inner[:, 1])) < float(np.min(cont[:, 1])) - tol_um
            or float(np.max(inner[:, 1])) > float(np.max(cont[:, 1])) + tol_um):
        return False
    inner_n = np.roll(inner, -1, axis=0)
    px = np.concatenate([inner[:, 0], 0.5 * (inner[:, 0] + inner_n[:, 0])])
    py = np.concatenate([inner[:, 1], 0.5 * (inner[:, 1] + inner_n[:, 1])])
    ins = _points_in_poly_np(px, py, cont)
    if not np.all(ins):
        # Points not strictly inside ray-cast must lie on the boundary within tol_um (e.g. exact shared waveguide end-cap!)
        d2 = _points_boundary_dist2_np(px[~ins], py[~ins], cont)
        if not bool(np.all(d2 <= tol_um * tol_um)):
            return False
    # Exact concave-notch check: split any inner edge that crosses cont's boundary at crossing
    # parameters t in (0, 1) and verify every sub-segment midpoint lies inside or within tol_um of cont!
    cont_n = np.roll(cont, -1, axis=0)
    a_x0 = np.minimum(inner[:, 0], inner_n[:, 0]); a_x1 = np.maximum(inner[:, 0], inner_n[:, 0])
    a_y0 = np.minimum(inner[:, 1], inner_n[:, 1]); a_y1 = np.maximum(inner[:, 1], inner_n[:, 1])
    b_x0 = np.minimum(cont[:, 0], cont_n[:, 0]); b_x1 = np.maximum(cont[:, 0], cont_n[:, 0])
    b_y0 = np.minimum(cont[:, 1], cont_n[:, 1]); b_y1 = np.maximum(cont[:, 1], cont_n[:, 1])
    ov = (a_x1[:, None] >= b_x0[None, :]) & (b_x1[None, :] >= a_x0[:, None]) & (
        a_y1[:, None] >= b_y0[None, :]) & (b_y1[None, :] >= a_y0[:, None])
    ii, jj = np.nonzero(ov)
    if len(ii) > 0:
        ax = inner[ii, 0]; ay = inner[ii, 1]; bx = inner_n[ii, 0]; by = inner_n[ii, 1]
        cx = cont[jj, 0]; cy = cont[jj, 1]; dx = cont_n[jj, 0]; dy = cont_n[jj, 1]
        rx = bx - ax; ry = by - ay; sx = dx - cx; sy = dy - cy
        denom = rx * sy - ry * sx
        nz = np.abs(denom) > 1e-12
        if np.any(nz):
            d_nz = denom[nz]
            t = ((cx[nz] - ax[nz]) * sy[nz] - (cy[nz] - ay[nz]) * sx[nz]) / d_nz
            u = ((cx[nz] - ax[nz]) * ry[nz] - (cy[nz] - ay[nz]) * rx[nz]) / d_nz
            hit = (t > 1e-6) & (t < 1.0 - 1e-6) & (u >= -1e-6) & (u <= 1.0 + 1e-6)
            if np.any(hit):
                # Group crossing t values by inner edge index and verify all sub-segment midpoints
                edge_ts: Dict[int, List[float]] = {}
                for ei_val, tv in zip(ii[nz][hit].tolist(), t[hit].tolist()):
                    edge_ts.setdefault(ei_val, [0.0, 1.0]).append(tv)
                mpx, mpy = [], []
                for ei_val, ts in edge_ts.items():
                    ts.sort()
                    x0_e, y0_e = float(inner[ei_val, 0]), float(inner[ei_val, 1])
                    dx_e, dy_e = float(inner_n[ei_val, 0] - x0_e), float(inner_n[ei_val, 1] - y0_e)
                    for k_s in range(len(ts) - 1):
                        tm = 0.5 * (ts[k_s] + ts[k_s + 1])
                        mpx.append(x0_e + tm * dx_e); mpy.append(y0_e + tm * dy_e)
                if mpx:
                    mpx_a = np.asarray(mpx, dtype=np.float64)
                    mpy_a = np.asarray(mpy, dtype=np.float64)
                    m_in = _points_in_poly_np(mpx_a, mpy_a, cont)
                    if not np.all(m_in):
                        d2_m = _points_boundary_dist2_np(mpx_a[~m_in], mpy_a[~m_in], cont)
                        if not bool(np.all(d2_m <= tol_um * tol_um)):
                            return False
    return True


def _is_verified_eo_pad_overpass(m, r, mp, rp, eo_sources) -> bool:
    """
    Strictly verify that a zero-gap 21/0 metal vs 2/0 ridge crossing is ONLY the verbatim
    Luxtelligence EO center-signal RF probe pad (height 80.0 um, y_opt = y_min + 47.0 um)
    passing 1.00 um vertically over the 1.0 um optical feed waveguide inside the 200 um
    end-pad zone [x_min, x_min+201] or [x_max-201, x_max]. Any off-axis or ground-plane
    metal short returns False and triggers a hard clearance violation!
    """
    if m.get("source") not in eo_sources:
        return False
    m_bb = m["bbox"]; r_bb = r["bbox"]
    m_h = m_bb[3] - m_bb[1]
    # Center signal electrode has exact 80.0 um pad height (y in [-47, +33]); ground strips are 117/180 um
    if not (79.0 <= m_h <= 81.0):
        return False
    # Exact optical feed centerline in verbatim eo_phase_shifter.gds / TLG_EO_CPW_2200um is y_min + 47.0 um
    y_opt = m_bb[1] + 47.0
    # Restrict ridge vertices inside the horizontal span of the metal polygon
    in_x = (rp[:, 0] >= m_bb[0] - 0.5) & (rp[:, 0] <= m_bb[2] + 0.5)
    if not np.any(in_x):
        return False
    xs_ov = rp[in_x, 0]; ys_ov = rp[in_x, 1]
    # Must sit strictly inside the left 200 um pad OR the right 200 um pad (never inside the active slot!)
    in_left_pad = bool(np.max(xs_ov) <= m_bb[0] + 201.0)
    in_right_pad = bool(np.min(xs_ov) >= m_bb[2] - 201.0)
    if not (in_left_pad or in_right_pad):
        return False
    # Ridge inside the pad must stay centered on the optical feed port y_opt (+/- 1.2 um for 1.0 um rib!)
    if float(np.max(np.abs(ys_ov - y_opt))) > 1.2:
        return False
    return True


def audit_target_c_lnoi400(gds_path):
    """Luxtelligence LNOI400 geometric & electrical sign-off rules.

      1. 1 nm grid on all layers
      2. Usable keepout [-4950,+4950] x [-2425,+2425] um inside 6/0 chip contour
         (10.1 x 5.05 mm => exact bbox 10100.0 x 5050.0 um)
      3. 2/0 LN ridge: min width >= 0.25 um, min space >= 0.25 um
      4. 3/0 LN slab: encloses every non-GC/non-verbatim 2/0 ridge polygon
      5. 21/0 TL metal: min width >= 2.0 um, min space >= 3.8 um, zero metal overlaps,
         and lateral clearance to 2/0 ridge (>= 0.5 um on 2.5 um modulator /
         >= 1.0 um on 1.0 um routing rib)
    """
    started = time.perf_counter()
    errors: List[str] = []
    warnings: List[str] = []
    rules: List[Dict] = []
    flat = parse_and_flatten_gds(gds_path, FOUNDARY_C)
    if flat.get("top") is None:
        return {"audit": "target_c_lnoi400", "gds_path": gds_path,
                "errors": ["No top cell identified"], "warnings": [], "rules": [],
                "verdict": "FAIL", "elapsed_s": round(time.perf_counter() - started, 3)}
    top_name = flat["top"]
    dbu_um = flat["dbu_um"]
    if not dbu_um or dbu_um <= 0:
        warnings.append("UNITS record missing/invalid; assuming 1 nm DBU")
        dbu_um = 0.001
    polys = _unify_flat_polygons(flat)

    # 1. Grid on all raw GDSII vertices (boundaries + raw PATH centerlines)
    raw_path_xy = [np.asarray(pe["xy"], dtype=np.float64) for s in flat["structs"].values() for pe in s["paths"] if pe["xy"]]
    grid_viol = check_grid([p["pts"] for p in flat["polygons"] if not p.get("from_path")] + raw_path_xy, dbu_um)
    if grid_viol:
        errors.append(f"1 nm grid violation: {len(grid_viol)} off-grid vertex(es)")
    rules.append(_walk_rule("1 nm grid (all layers)", not grid_viol,
                            f"{len(grid_viol)} vertex violation(s)" if grid_viol else "all vertices on 1 nm grid"))

    # 2. 6/0 CHIP_CONTOUR (10000 x 4950 um) + 6/1 CHIP_EXCLUSION_ZONE (10100 x 5050 um) + usable keepout
    contour = _layer_city_check(polys, 6, 0)
    excl = _layer_city_check(polys, 6, 1)
    contour_bb = _bbox_of_polygons(contour)
    excl_bb = _bbox_of_polygons(excl)
    contour_ok = False
    contour_desc = "no 6/0 & 6/1 frame"
    if contour_bb and excl_bb:
        cw = contour_bb[2] - contour_bb[0]; ch = contour_bb[3] - contour_bb[1]
        ew = excl_bb[2] - excl_bb[0]; eh = excl_bb[3] - excl_bb[1]
        contour_ok = (abs(cw - C_CONTOUR_W_UM) < 0.001 and abs(ch - C_CONTOUR_H_UM) < 0.001
                      and abs(ew - C_CHIP_W_UM) < 0.001 and abs(eh - C_CHIP_H_UM) < 0.001)
        contour_desc = f"6/0 {cw:.1f} x {ch:.1f} um & 6/1 {ew:.1f} x {eh:.1f} um (exact chip_frame.gds)"
        if not contour_ok:
            errors.append(f"Chip frame mismatch: 6/0={cw}x{ch}, 6/1={ew}x{eh}")
    else:
        errors.append("Missing 6/0 or 6/1 chip frame")
    rules.append(_walk_rule("6/0 contour (10000x4950) & 6/1 frame (10100x5050) um", contour_ok, contour_desc))

    # keepout: all design geometry (layer != 6) stays within [-4950, +4950] x [-2425, +2425]
    keepout_polys = [p for p in polys if p["layer"] != 6]
    out_keepout = []
    for p in keepout_polys:
        bb = p["bbox"]
        if bb[0] < C_USABLE_XMIN_UM - 1e-6 or bb[2] > C_USABLE_XMAX_UM + 1e-6 \
           or bb[1] < C_USABLE_YMIN_UM - 1e-6 or bb[3] > C_USABLE_YMAX_UM + 1e-6:
            out_keepout.append({"layer": p["layer"], "dt": p["dt"], "source": p["source"],
                               "bbox_um": [round(v, 2) for v in bb]})
    keepout_ok = len(out_keepout) == 0
    if not keepout_ok:
        errors.append(f"{len(out_keepout)} polygon(s) outside usable keepout [-4950, +4950] x [-2425, +2425]")
    rules.append(_walk_rule("usable keepout [-4950,+4950] x [-2425,+2425] um", keepout_ok,
                            f"{len(out_keepout)} polygon(s) out of keepout",
                            {"first_violations": out_keepout[:5]}))

    # 3. 2/0 ridge: min width + min space
    ridge = _layer_city_check(polys, 2, 0)
    ridge_width = _min_widths_for(ridge, 0.25, search_cap_um=3.5)
    ridge_width_ok = (ridge_width["total_min_width_um"] is not None
                      and ridge_width["total_min_width_um"] >= 0.25 - 1e-9)
    if ridge_width["total_min_width_um"] is None:
        errors.append("2/0 ridge layer missing (0 polygons)")
    elif ridge_width["total_min_width_um"] < 0.25:
        errors.append(f"2/0 ridge min width {ridge_width['total_min_width_um']:.4f} um < 0.25 um")
    rules.append(_walk_rule("2/0 ridge min width >= 0.25 um", ridge_width_ok,
                            f"min {ridge_width['total_min_width_um']}",
                            {"user_min_width_um": ridge_width["user_min_width_um"],
                             "foundry_min_width_um": ridge_width["foundry_min_width_um"],
                             "n_ridge_polys": ridge_width["n_total"]}))
    ridge_space = _space_for(ridge, 0.25, allow_union_seams=True)
    ridge_space_ok = not ridge_space["total"]["violations"] and not ridge_space["total"]["overlaps"]
    if not ridge_space_ok:
        errors.append(f"2/0 ridge space violation: {len(ridge_space['total']['violations'])} tight + {len(ridge_space['total']['overlaps'])} overlap")
    rules.append(_walk_rule("2/0 ridge min space >= 0.25 um", ridge_space_ok,
                            f"min gap {_fmt_um(ridge_space['total']['min_gap_um'])} um ({ridge_space['total']['merged_seams']} merged seams, {len(ridge_space['total']['overlaps'])} overlaps)",
                            {"pair_count": ridge_space["total"]["pair_count"],
                             "merged_seams": ridge_space["total"]["merged_seams"],
                             "n_violations": len(ridge_space["total"]["violations"]),
                             "n_overlaps": len(ridge_space["total"]["overlaps"])}))

    # 4. 3/0 slab encloses every user-drawn 2/0 ridge (closed-set containment incl. exact port end-caps)
    slab = _layer_city_check(polys, 3, 0)
    slab_rings = [(_strip_ring_np(s["pts"]), s["bbox"]) for s in slab]
    user_ridges = [p for p in ridge if not p["foundry"]]
    missing_slab = []
    for p in user_ridges:
        r_ring = _strip_ring_np(p["pts"]); r_bb = p["bbox"]
        contained = False
        for s_ring, s_bb in slab_rings:
            if r_bb[0] < s_bb[0] - 1e-3 or r_bb[2] > s_bb[2] + 1e-3 or r_bb[1] < s_bb[1] - 1e-3 or r_bb[3] > s_bb[3] + 1e-3:
                continue
            if _polygon_contains_polygon(s_ring, r_ring, tol_um=1e-3):
                contained = True
                break
        if not contained:
            missing_slab.append({"layer": p["layer"], "dt": p["dt"], "source": p["source"],
                                 "bbox_um": [round(v, 2) for v in p["bbox"]]})
    slab_ok = len(missing_slab) == 0
    if not slab_ok:
        errors.append(f"{len(missing_slab)}/{len(user_ridges)} user-drawn 2/0 ridge(s) not enclosed by 3/0 LN slab")
    rules.append(_walk_rule("3/0 LN slab encloses every user-drawn 2/0 ridge", slab_ok,
                            f"{len(missing_slab)}/{len(user_ridges)} unenclosed ridge(s)",
                            {"first_missing": missing_slab[:5], "n_slab_polys": len(slab)}))

    # 5. 21/0 TL metal: min width, min space, zero overlaps, lateral clearance to 2/0
    metal = _layer_city_check(polys, 21, 0)
    metal_width = _min_widths_for(metal, 2.0, search_cap_um=8.0)
    metal_width_ok = (metal_width["total_min_width_um"] is not None
                      and metal_width["total_min_width_um"] >= 2.0 - 1e-9)
    if metal_width["total_min_width_um"] is None:
        errors.append("21/0 TL metal layer missing (0 polygons)")
    elif metal_width["total_min_width_um"] < 2.0:
        errors.append(f"21/0 metal min width {metal_width['total_min_width_um']:.4f} um < 2.0 um")
    rules.append(_walk_rule("21/0 TL metal min width >= 2.0 um", metal_width_ok,
                            f"min {metal_width['total_min_width_um']}",
                            {"user_min_width_um": metal_width["user_min_width_um"],
                             "foundry_min_width_um": metal_width["foundry_min_width_um"],
                             "n_metal_polys": metal_width["n_total"]}))

    metal_space = _space_for(metal, 3.8, cell_size_um=10.0)
    metal_overlaps = metal_space["total"]["overlaps"]
    metal_space_ok = not metal_space["total"]["violations"] and not metal_overlaps
    if metal_overlaps:
        errors.append(f"21/0 metal overlaps: {len(metal_overlaps)} pair(s)")
    if metal_space["total"]["violations"]:
        errors.append(f"21/0 metal space violation: {len(metal_space['total']['violations'])} tight pair(s) (min gap {metal_space['total']['min_gap_um']} um)")
    rules.append(_walk_rule("21/0 TL metal min space >= 3.8 um (zero overlaps)", metal_space_ok,
                            f"min gap {metal_space['total']['min_gap_um']} um; {len(metal_overlaps)} overlap(s)",
                            {"pair_count": metal_space["total"]["pair_count"],
                             "n_violations": len(metal_space["total"]["violations"]),
                             "n_overlaps": len(metal_overlaps)}))

    # Lateral clearance: metal to ridge
    #   - Active modulator ridges (eo_phase_shifter / TLG_EO_CPW_2200um): >= 0.50 um inside 4.0 um RF slot
    #   - EO end-pad overpasses (verbatim eo_phase_shifter.gds routes TL center pad 1.0 um vertically over feed wg
    #     across 200 um end pad -> 0.00127 dB/shifter optical loss): counted separately, verified ONLY at EO feed ports
    #   - All other routing waveguides: >= 1.00 um lateral clearance!
    eo_sources = {"TLG_EO_CPW_2200um", "eo_phase_shifter_RCWM2p_617881fc"}
    min_clear_by_kind = {"modulator_active_slot": 1e12, "routing_rib_non_eo": 1e12}
    n_gap_pairs = 0
    eo_pad_overpasses = 0
    clear_violations = []
    for m in metal:
        mp = _strip_ring_np(m["pts"]); m_bb = m["bbox"]
        for r in ridge:
            r_bb = r["bbox"]
            if m_bb[2] + 3.0 < r_bb[0] or r_bb[2] + 3.0 < m_bb[0] or m_bb[3] + 3.0 < r_bb[1] or r_bb[3] + 3.0 < m_bb[1]:
                continue
            rp = _strip_ring_np(r["pts"])
            gap = _poly_poly_min_gap(m_bb, r_bb, mp, rp, max_dist=3.0)
            if gap >= 3.0:
                continue
            n_gap_pairs += 1
            if r["source"] in eo_sources and m["source"] in eo_sources:
                kind = "modulator_active_slot"
                if gap < min_clear_by_kind[kind]:
                    min_clear_by_kind[kind] = gap
                if gap < 0.50 - 1e-9:
                    clear_violations.append({"metal_source": m["source"], "ridge_source": r["source"],
                                             "kind": kind, "gap_um": gap, "required_um": 0.50})
            elif _is_verified_eo_pad_overpass(m, r, mp, rp, eo_sources):
                # Verified EO center-signal RF pad (80 um height, y_opt = y_min + 47 um) passing
                # 1.00 um vertically above a 1.0 um feed waveguide inside the 200 um end-pad zone
                eo_pad_overpasses += 1
            else:
                kind = "routing_rib_non_eo"
                if gap < min_clear_by_kind[kind]:
                    min_clear_by_kind[kind] = gap
                if gap < 1.00 - 1e-9:
                    clear_violations.append({"metal_source": m["source"], "ridge_source": r["source"],
                                             "kind": kind, "gap_um": gap, "required_um": 1.00})
    clear_ok = len(clear_violations) == 0
    if not clear_ok:
        errors.append(f"21/0 metal-ridge lateral clearance violation: {len(clear_violations)} pair(s)")
    rules.append(_walk_rule("21/0 metal-ridge clearance (>=0.50 um EO slot / >=1.00 um routing; pad overpasses verified)", clear_ok,
                            f"EO slot min {_fmt_um(min_clear_by_kind['modulator_active_slot'] if min_clear_by_kind['modulator_active_slot'] < 1e11 else None, 3)} um; {eo_pad_overpasses} EO feed pad overpasses (tl_sep=1.0 um, 0.0013 dB); {len(clear_violations)} violations",
                            {"min_clear_by_kind": {k: (round(v, 4) if v < 1e11 else None) for k, v in min_clear_by_kind.items()},
                             "eo_pad_overpasses": eo_pad_overpasses,
                             "first_violations": clear_violations[:5]}))

    # bonus self-intersection census on ridge+metal
    si = _self_intersection_check_for_layer(ridge + metal, limit=10)
    if si["n_crossed_polygons"] > 0:
        warnings.append(f"{si['n_crossed_polygons']} crossed polygon(s) found")

    # layer inventory
    layer_counts: Dict[str, int] = {}
    for p in polys:
        key = f"{p['layer']}/{p['dt']}"
        layer_counts[key] = layer_counts.get(key, 0) + 1

    verdict = "PASS" if (not errors and all(r["status"] == "pass" for r in rules)) else "FAIL"
    return {
        "audit": "target_c_lnoi400",
        "gds_path": gds_path,
        "top_cell": top_name,
        "units": flat["units"],
        "dbu_um": dbu_um,
        "foundry_cells": sorted(FOUNDARY_C),
        "n_structs": len(flat["structs"]),
        "n_flattened_polygons": len(polys),
        "n_texts": len(flat["texts"]),
        "layer_counts": layer_counts,
        "grid": {"ok": not grid_viol, "violation_count": len(grid_viol),
                  "first_violation": grid_viol[0] if grid_viol else None},
        "chip_contour_um": [contour_bb[2] - contour_bb[0], contour_bb[3] - contour_bb[1]] if contour_bb else None,
        "usable_keepout_um": [C_USABLE_XMIN_UM, C_USABLE_YMIN_UM, C_USABLE_XMAX_UM, C_USABLE_YMAX_UM],
        "keepout_violations": out_keepout[:10],
        "self_intersections": si,
        "rules": rules,
        "errors": errors,
        "warnings": warnings,
        "verdict": verdict,
        "elapsed_s": round(time.perf_counter() - started, 3),
    }


# ============================================================================
# Planted DRC mutant self-test
# ============================================================================

def run_planted_drc_mutants():
    """
    Synthesize minimal in-memory polygon sets for all 11 planted DRC defects (D1-D11) and
    assert each check actually FAILS on the exact expected rule. Returns a dict
    {"passed": bool, "passed_count": int, "total": int, "mutants": [{...}, ...]}.
    """
    mutants = []

    def _rect(x0, y0, x1, y1):
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]

    # D1_off_grid: a vertex at 0.0005 um (0.5 nm) fails the 1 nm grid check.
    d1_polys = [np.array([[0.5, 0.0], [500.0, 0.0], [500.0, 40.0], [0.0, 40.0]], dtype=np.float64)]
    d1_viol = check_grid(d1_polys, 0.001, grid_um=0.001)
    mutants.append({
        "name": "D1_off_grid",
        "rule": "1 nm grid (all layers)",
        "expected_fail": True,
        "actual_fail": bool(d1_viol),
        "pass": bool(d1_viol),
        "detail": f"{len(d1_viol)} grid violation(s); first: {d1_viol[0] if d1_viol else None}",
    })

    # D2_narrow_sin_sliver: 0.18 um wide 203/0 strip fails < 0.25 um width rule.
    d2_poly = _rect(0.0, 0.0, 100.0, 0.18)
    d2_res = check_min_width_polygon(d2_poly, 0.25)
    d2_fail = any(v["type"] == "below_min_width" for v in d2_res["violations"])
    mutants.append({
        "name": "D2_narrow_sin_sliver",
        "rule": "203/0 SiN light min width >= 0.25 um",
        "expected_fail": True,
        "actual_fail": d2_fail,
        "pass": d2_fail,
        "detail": f"min width {d2_res['min_width_um']:.4f} um (< 0.25 um)",
    })

    # D3_tight_sin_gap: two 203/0 strips separated by 0.15 um fail < 0.25 um space rule.
    d3_a = _rect(0.0, 0.0, 50.0, 1.0)
    d3_b = _rect(0.0, 1.15, 50.0, 2.15)
    d3_space = check_min_space_layer([(np.array(d3_a, dtype=np.float64), _poly_bbox(d3_a)),
                                        (np.array(d3_b, dtype=np.float64), _poly_bbox(d3_b))], 0.25)
    d3_fail = len(d3_space["violations"]) > 0
    mutants.append({
        "name": "D3_tight_sin_gap",
        "rule": "203/0 SiN light min space >= 0.25 um",
        "expected_fail": True,
        "actual_fail": d3_fail,
        "pass": d3_fail,
        "detail": f"min gap {d3_space['min_gap_um']} um (< 0.25 um); violations {len(d3_space['violations'])}",
    })

    # D4_heater_space: two 39/0 heaters separated by 3.2 um fail < 5.0 um heater space rule.
    d4_a = _rect(0.0, 0.0, 10.0, 5.0)
    d4_b = _rect(0.0, 8.2, 10.0, 13.2)
    d4_space = check_min_space_layer([(np.array(d4_a, dtype=np.float64), _poly_bbox(d4_a)),
                                        (np.array(d4_b, dtype=np.float64), _poly_bbox(d4_b))], 5.0)
    d4_fail = len(d4_space["violations"]) > 0
    mutants.append({
        "name": "D4_heater_space",
        "rule": "39/0 heater min space >= 5.0 um",
        "expected_fail": True,
        "actual_fail": d4_fail,
        "pass": d4_fail,
        "detail": f"min gap {d4_space['min_gap_um']} um (< 5.0 um); violations {len(d4_space['violations'])}",
    })

    # D5_clad_open_narrow: 14.0 um wide 22/0 box fails < 20.0 um cladding-open width rule.
    d5_poly = _rect(0.0, 0.0, 15.0, 14.0)
    d5_res = check_min_width_polygon(d5_poly, 20.0)
    d5_fail = any(v["type"] == "below_min_width" for v in d5_res["violations"])
    mutants.append({
        "name": "D5_clad_open_narrow",
        "rule": "22/0 cladding opening min width >= 20.0 um",
        "expected_fail": True,
        "actual_fail": d5_fail,
        "pass": d5_fail,
        "detail": f"min width {d5_res['min_width_um']:.4f} um (< 20.0 um)",
    })

    # D6_lnoi_metal_short: two 21/0 electrodes separated by 2.0 um fail < 3.8 um metal space rule.
    d6_a = _rect(0.0, 0.0, 5.0, 2.0)
    d6_b = _rect(0.0, 4.0, 5.0, 6.0)
    d6_space = check_min_space_layer([(np.array(d6_a, dtype=np.float64), _poly_bbox(d6_a)),
                                        (np.array(d6_b, dtype=np.float64), _poly_bbox(d6_b))], 3.8)
    d6_fail = len(d6_space["violations"]) > 0
    mutants.append({
        "name": "D6_lnoi_metal_short",
        "rule": "21/0 TL metal min space >= 3.8 um",
        "expected_fail": True,
        "actual_fail": d6_fail,
        "pass": d6_fail,
        "detail": f"min gap {d6_space['min_gap_um']} um (< 3.8 um); violations {len(d6_space['violations'])}",
    })

    # D7_missing_ln_slab: 2/0 ridge extending outside 3/0 slab fails LN slab enclosure rule.
    d7_slab = _rect(0.0, -5.0, 50.0, 5.0)
    d7_ridge = _rect(0.0, -0.5, 65.0, 0.5)
    d7_contained = _polygon_contains_polygon(d7_slab, d7_ridge, tol_um=1e-3)
    d7_fail = not d7_contained
    mutants.append({
        "name": "D7_missing_ln_slab",
        "rule": "3/0 LN slab encloses 2/0 ridge",
        "expected_fail": True,
        "actual_fail": d7_fail,
        "pass": d7_fail,
        "detail": f"ridge [0,65] vs slab [0,50]: contained={d7_contained}",
    })

    # D8_unintended_wg_crossing: two 1.0 um waveguides crossing at 90 deg fail even with allow_union_seams=True!
    d8_h = _rect(0.0, -0.5, 40.0, 0.5)
    d8_v = _rect(19.5, -20.0, 20.5, 20.0)
    d8_space = check_min_space_layer(
        [(np.array(d8_h, dtype=np.float64), _poly_bbox(d8_h)),
         (np.array(d8_v, dtype=np.float64), _poly_bbox(d8_v))],
        0.25, allow_union_seams=True,
    )
    d8_fail = len(d8_space["overlaps"]) > 0
    mutants.append({
        "name": "D8_unintended_wg_crossing",
        "rule": "same-layer unintended 90 deg crossing rejected even with union seams enabled",
        "expected_fail": True,
        "actual_fail": d8_fail,
        "pass": d8_fail,
        "detail": f"overlaps={len(d8_space['overlaps'])}, merged_seams={d8_space['merged_seams']}",
    })

    # D9_long_thin_overlap_sliver: 50 um long x 0.04 um thick overlap MUST fail even with allow_union_seams=True!
    d9_a = _rect(0.0, 0.0, 50.0, 1.0)
    d9_b = _rect(0.0, 0.96, 50.0, 1.96)
    d9_space = check_min_space_layer(
        [(np.array(d9_a, dtype=np.float64), _poly_bbox(d9_a)),
         (np.array(d9_b, dtype=np.float64), _poly_bbox(d9_b))],
        0.25, allow_union_seams=True,
    )
    d9_fail = len(d9_space["overlaps"]) > 0
    mutants.append({
        "name": "D9_long_thin_overlap_sliver",
        "rule": "50 um x 40 nm long narrow overlap rejected (contact length > 2.60 um)",
        "expected_fail": True,
        "actual_fail": d9_fail,
        "pass": d9_fail,
        "detail": f"overlaps={len(d9_space['overlaps'])}, merged_seams={d9_space['merged_seams']}",
    })

    # D10_metal_short_near_eo_pad: off-axis waveguide crossing y=+20 um under EO pad MUST fail clearance!
    d10_m_pts = np.array(_rect(-200.0, -47.0, 2400.0, 33.0), dtype=np.float64)
    d10_r_pts = np.array(_rect(-210.0, 19.5, -10.0, 20.5), dtype=np.float64)
    d10_m = {"source": "TLG_EO_CPW_2200um", "bbox": _poly_bbox(d10_m_pts)}
    d10_r = {"source": "Cell0_Lab_LNOI400_TLG_TargetC", "bbox": _poly_bbox(d10_r_pts)}
    d10_exempt = _is_verified_eo_pad_overpass(d10_m, d10_r, _strip_ring_np(d10_m_pts), _strip_ring_np(d10_r_pts), {"TLG_EO_CPW_2200um"})
    d10_fail = not d10_exempt
    mutants.append({
        "name": "D10_metal_short_near_eo_pad",
        "rule": "off-axis metal-ridge overlap under EO pad NOT exempted",
        "expected_fail": True,
        "actual_fail": d10_fail,
        "pass": d10_fail,
        "detail": f"off-axis y=+20um ridge exempted={d10_exempt} (expected False)",
    })

    # D11_narrow_triangle_sliver: 0.10 um tall narrow triangle MUST NOT return inf; fails < 0.25 um width!
    d11_tri = [(0.0, 0.0), (10.0, 0.0), (5.0, 0.10), (0.0, 0.0)]
    d11_res = check_min_width_polygon(d11_tri, 0.25)
    d11_fail = any(v["type"] == "below_min_width" for v in d11_res["violations"]) and math.isfinite(d11_res["min_width_um"])
    mutants.append({
        "name": "D11_narrow_triangle_sliver",
        "rule": "non-parallel 0.10 um narrow triangle fails < 0.25 um min width (no inf bypass)",
        "expected_fail": True,
        "actual_fail": d11_fail,
        "pass": d11_fail,
        "detail": f"triangle min_width={d11_res['min_width_um']:.4f} um (< 0.25 um)",
    })

    passed = sum(1 for m in mutants if m["pass"])
    return {
        "passed_count": passed,
        "total": len(mutants),
        "passed": passed == len(mutants),
        "mutants": mutants,
    }


# ============================================================================
# CLI
# ============================================================================

def _summary_line(name, verdict, detail):
    return f"{name:<28} {verdict:<6} {detail}"


def main(argv=None):
    parser = argparse.ArgumentParser(description="exp07 foundry DRC engine")
    parser.add_argument("--output", default=OUT_JSON, help="JSON output path")
    parser.add_argument("--gds", nargs="*", default=None,
                         help="Audit specific GDS files (default: all three)")
    parser.add_argument("--no-mutants", action="store_true", help="Skip planted mutant self-test")
    parser.add_argument("--quiet", action="store_true", help="Suppress terminal summary table")
    args = parser.parse_args(argv)

    t0 = time.perf_counter()
    results: Dict[str, object] = {
        "stage": "exp07",
        "title": "Pre-tapeout RF traveling-wave CPW electrode physics + binary GDSII foundry DRC",
        "runtime_s": None,
        "planted_mutants": None,
        "audits": {},
        "verdicts": {},
    }

    if not args.no_mutants:
        mut = run_planted_drc_mutants()
        results["planted_mutants"] = mut
    else:
        results["planted_mutants"] = None

    all_targets = {
        "target_a_soi": (audit_target_a_soi, EXP03_GDS),
        "target_b_r2": (audit_target_b_r2, EXP06_B_GDS),
        "target_c_lnoi400": (audit_target_c_lnoi400, EXP06_C_GDS),
    }
    for key, (fn, path) in all_targets.items():
        if args.gds and path not in args.gds:
            continue
        if not os.path.exists(path):
            results["audits"][key] = {"audit": key, "gds_path": path,
                                       "error": "GDS file not found", "verdict": "SKIP"}
            results["verdicts"][key] = "SKIP"
            continue
        try:
            results["audits"][key] = fn(path)
            results["verdicts"][key] = results["audits"][key].get("verdict", "FAIL")
        except Exception as exc:  # honest: never hide a crash
            results["audits"][key] = {"audit": key, "gds_path": path,
                                       "error": f"{type(exc).__name__}: {exc}", "verdict": "FAIL"}
            results["verdicts"][key] = "FAIL"

    results["runtime_s"] = round(time.perf_counter() - t0, 3)

    with open(args.output, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2, default=_json_default)

    if not args.quiet:
        print("=" * 68)
        print("exp07: Foundry / DRC engine — pre-tapeout CPW electrode verification")
        print("=" * 68)
        mut = results["planted_mutants"]
        if mut:
            status = "PASS" if mut["passed"] else "FAIL"
            print(_summary_line("Planted DRC mutants", f"{status} ({mut['passed_count']}/{mut['total']})", ""))
            for m in mut["mutants"]:
                mark = "OK " if m["pass"] else "BAD"
                print(f"  [{mark}] {m['name']:<24} {m['rule']}")
        for key, (fn, path) in all_targets.items():
            if key not in results["audits"]:
                continue
            r = results["audits"][key]
            vd = results["verdicts"].get(key, "SKIP")
            if "rules" in r:
                nrule = len(r["rules"])
                npass = sum(1 for ru in r["rules"] if ru["status"] == "pass")
                detail = f"{npass}/{nrule} rules pass; polys {r.get('n_flattened_polygons', 0)}"
            else:
                detail = r.get("error", "")
            print(_summary_line(f"{key}", vd, detail))
        print(f"Total runtime: {results['runtime_s']}s")
        print(f"JSON report: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
