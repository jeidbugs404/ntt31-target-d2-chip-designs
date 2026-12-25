#!/usr/bin/env python3
"""
Track 1 Stage 9B (`exp09`) — Cascadable Single-Mask M=16 `Target-D2` Chiplet GDSII Compiler
(`LNOI400_TLG_TargetD2_Chiplet_M16.gds`, 10.1 x 5.05 mm Luxtelligence LNOI400 reticle, 1 nm DBU).

Architecture: ONE universal cascadable Butterfly-Diagonal layer tile (`B + D`, M = 16 lanes on 254.0 um pitch):
  - West 16x verbatim foundry focusing GCs (`gc_focusing_1550_SW4p5_CSxs_rwg1000_WL10`)
  - `B`: 16x16 DFT16 Butterfly block (32 verbatim foundry MMIs + 44 Stage 6A 3D-FDTD `TLG_LNOI400_MMI_X`
    crossings, exact planar min, X-cut anisotropic modulo-1.55 um cosine bump phase equalization, R >= 60 um)
  - `D`: 16-lane shielded differential slow-wave `trail_cps` EO bank (`G - S- - [WG] - S+ - G`,
    128 periodic cells = L_eo = 6,361.6 um = 6.3616 mm -> 3.88x longer than Stage 8 Target-D!,
    W_sig = 16.0 um, gap_tip = 4.0 um, gap_main = 10.0 um, 12.0 um S-to-G gap, 188.0 um solid shared G shields!)
  - East 16x verbatim foundry focusing GCs

Cascadable Multi-Layer Proof (from ONE compiled binary GDSII mask):
  - 1 Chiplet:  U_1 = D_1 @ B_0  (single-layer DFT16 + 16 programmable differential EO phases)
  - 2 Chiplets: U_2 = D_2 @ B_1 @ C_link @ D_1 @ B_0  (Monarch-2, random link phase calibrated via D_1!)
  - 4 Chiplets: U_4 = D_4 B_3 D_3 B_2 D_2 B_1 D_1 B_0 (Monarch-4, 64 EO params from 4 copies of ONE mask!)
"""

from __future__ import annotations

import cmath
import collections
import json
import math
import os
import struct
import sys
import time
from typing import Any, Dict, List, Sequence, Tuple

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXP06_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "exp06"))
EXP07_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "exp07"))
EXP08_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "exp08"))
for d in (EXP06_DIR, EXP07_DIR, EXP08_DIR):
    if d not in sys.path:
        sys.path.insert(0, d)

import exp07_foundry_drc_engine as drc7  # noqa: E402
import exp08_gds_target_d_m16 as e8g  # noqa: E402

GDS_PATH = os.path.join(BASE_DIR, "LNOI400_TLG_TargetD2_Chiplet_M16.gds")
VER_JSON = os.path.join(BASE_DIR, "target_d2_chiplet_m16_verification.json")
TOP_NAME = "Cell0_Lab_LNOI400_TLG_TargetD2_Chiplet_M16"

# Shielded differential slow-wave `trail_cps` constants (bit-identical to Module 9A!)
PITCH_Y = 254.0
W_SIG_MAIN = 16.0
GAP_TIP = 4.0
GAP_MAIN = 10.0
GAP_SG = 12.0
W_GND_SHARED = PITCH_Y - 2.0 * (0.5 * GAP_MAIN + W_SIG_MAIN + GAP_SG)  # 188.0 um
TRAIL_TL = 44.7
TRAIL_TC = 5.0
TRAIL_P = TRAIL_TL + TRAIL_TC  # 49.7 um
TRAIL_N_CELLS = 128
TRAIL_LEN = TRAIL_N_CELLS * TRAIL_P  # 6,361.6 um = 6.3616 mm!


def build_diff_signal_rail_polygon(
    x0: float,
    y_lane: float,
    polarity: int,
    n_cells: int = TRAIL_N_CELLS,
) -> List[Tuple[float, float]]:
    """
    Build ONE clean simple rectilinear polygon for S- (polarity=-1, below y_lane)
    or S+ (polarity=+1, above y_lane) in a differential slow-wave `trail_cps` shifter:
      - S- main strip: [y_lane - 21.0, y_lane - 5.0], teeth UP to y_lane - 2.0 (3.0 um protrusion)
      - S+ main strip: [y_lane + 5.0, y_lane + 21.0], teeth DOWN to y_lane + 2.0 (3.0 um protrusion)
      - Pitch P = 49.7 um, tl = 44.7 um, tc = 5.0 um (2.5 um end insets).
    """
    assert polarity in (-1, +1)
    x1 = x0 + n_cells * TRAIL_P
    inset = 0.5 * TRAIL_TC

    if polarity == -1:
        y_outer = y_lane - (0.5 * GAP_MAIN + W_SIG_MAIN)
        y_inner = y_lane - 0.5 * GAP_MAIN
        y_tip = y_lane - 0.5 * GAP_TIP
        pts: List[Tuple[float, float]] = [(x0, y_outer), (x1, y_outer), (x1, y_inner)]
        for c in range(n_cells - 1, -1, -1):
            xt0 = x0 + c * TRAIL_P + inset
            xt1 = xt0 + TRAIL_TL
            pts.extend([(xt1, y_inner), (xt1, y_tip), (xt0, y_tip), (xt0, y_inner)])
        pts.extend([(x0, y_inner), (x0, y_outer)])
        return pts

    y_outer = y_lane + (0.5 * GAP_MAIN + W_SIG_MAIN)
    y_inner = y_lane + 0.5 * GAP_MAIN
    y_tip = y_lane + 0.5 * GAP_TIP
    pts = [(x0, y_outer), (x0, y_inner)]
    for c in range(n_cells):
        xt0 = x0 + c * TRAIL_P + inset
        xt1 = xt0 + TRAIL_TL
        pts.extend([(xt0, y_inner), (xt0, y_tip), (xt1, y_tip), (xt1, y_inner)])
    pts.extend([(x1, y_inner), (x1, y_outer), (x0, y_outer)])
    return pts


def compile_target_d2_chiplet_m16(
    gds_out_path: str = GDS_PATH,
    naive_isotropic_eq: bool = False,
) -> Dict[str, Any]:
    """Compile ONE cascadable M=16 `B + D` (L_eo = 6.3616 mm) differential `trail_cps` LNOI400 chiplet GDSII."""
    t0 = time.perf_counter()
    with open(os.path.join(EXP06_DIR, "lnoi400_fde_results.json"), "r", encoding="utf-8") as fh:
        fde6 = json.load(fh)
    with open(os.path.join(EXP06_DIR, "lnoi400_fdtd3d_results.json"), "r", encoding="utf-8") as fh:
        fd6 = json.load(fh)

    n0 = float(fde6["foundry_anchor_xs_rwg1000"]["0deg_top"]["neff_1550"])
    n45 = float(fde6["foundry_anchor_xs_rwg1000"]["45deg_top"]["neff_1550"])
    n90 = float(fde6["foundry_anchor_xs_rwg1000"]["90deg_top"]["neff_1550"])

    b0 = fd6["summary"]["tlg_lnoi400_best_0deg"]
    b90 = fd6["summary"]["tlg_lnoi400_best_90deg"]
    s21_0 = complex(float(b0["S21_re_1550"]), -float(b0["S21_im_1550"]))
    s21_90 = complex(float(b90["S21_re_1550"]), -float(b90["S21_im_1550"]))
    excess_opl_0 = (cmath.phase(s21_0) % (2.0 * math.pi)) / e8g.K0_VAC
    excess_opl_90 = (cmath.phase(s21_90) % (2.0 * math.pi)) / e8g.K0_VAC

    T_mmi, _ = e8g.load_lxt_2x2_coupler_matrix(os.path.join(e8g.LXT_DATA_DIR, "mmi_2x2_optimized_1550.json"), e8g.WL0_UM)
    p_top_h, p_bot_h = e8g._mmi_hadamard_trim_pair(T_mmi)

    raw_structs: Dict[str, bytes] = {
        e8g.STR_FRAME: e8g.extract_template_structures(os.path.join(e8g.LXT_GDS_DIR, "chip_frame.gds"), [e8g.STR_FRAME])[e8g.STR_FRAME],
        e8g.STR_MMI: e8g.extract_template_structures(os.path.join(e8g.LXT_GDS_DIR, "mmi2x2_optimized1550.gds"), [e8g.STR_MMI])[e8g.STR_MMI],
        e8g.STR_GC: e8g.extract_template_structures(os.path.join(e8g.LXT_GDS_DIR, "gc_focusing_1550.gds"), [e8g.STR_GC])[e8g.STR_GC],
    }
    x_cell_bytes, x_half_actual = e8g.build_crossing_lnoi400_struct(
        float(b0["Wm_um"]), float(b0["Lm_um"]), float(b0["Lt_um"])
    )
    assert abs(x_half_actual - e8g.X_HALF) < 1e-6
    raw_structs["TLG_LNOI400_MMI_X"] = x_cell_bytes

    b = e8g.TargetDBuilder(n0, n45, n90, naive_isotropic_eq=naive_isotropic_eq)
    b.add_sref(e8g.STR_FRAME, 0.0, 0.0, 0.0)
    b.add_text("TARGET-D2_CASCADABLE_M16_B+D_DIFF_CPS_L6P36MM", 0.0, 2240.0)

    base_ys = [(k - 7.5) * PITCH_Y for k in range(e8g.M_LANES)]
    mmi_ys = [base_ys[2 * p] + 0.5 * PITCH_Y for p in range(e8g.M_LANES // 2)]

    # Centered start x: West GC (-4740) -> B (3096) -> 20 um stub -> D (6361.6) -> 20 um stub -> East GC (+4757.6)
    x_start = -4740.0
    for k in range(e8g.M_LANES):
        b.place_gc(x_start, base_ys[k], facing_east=True)

    # 1. M=16 Butterfly Block B (identical audited routing primitive to Stage 8B!)
    b.add_text("B_M16_BUTTERFLY", x_start + 1500.0, 2110.0)
    xc = x_start
    cur_ys = list(base_ys)
    phase_opl = [0.0] * e8g.M_LANES
    phys_opl = [0.0] * e8g.M_LANES
    pos_idx = list(range(e8g.M_LANES))
    total_xings = 0

    for s in range(4):
        L_fft = 1 << (s + 1)
        if s > 0:
            xc, cur_ys, shuf_opls, nx = b.route_riffle_stage(xc, cur_ys, L_fft, excess_opl_0, excess_opl_90)
            total_xings += nx
            r_perm = e8g.block_riffle_perm(e8g.M_LANES, L_fft)
            phase_opl = [phase_opl[r_perm[p]] + shuf_opls[p] for p in range(e8g.M_LANES)]
            phys_opl = [phys_opl[r_perm[p]] + shuf_opls[p] for p in range(e8g.M_LANES)]
            pos_idx = [pos_idx[r_perm[p]] for p in range(e8g.M_LANES)]

        x_bump_end = xc + e8g.BUMP_DX
        x_mmi_w = x_bump_end + e8g.SBEND_MMI_DX
        jog_opls = [0.0] * e8g.M_LANES
        for p in range(e8g.M_LANES // 2):
            for sub, y_tgt in ((0, mmi_ys[p] - e8g.MMI_PORT_Y), (1, mmi_ys[p] + e8g.MMI_PORT_Y)):
                k = 2 * p + sub
                y_src = cur_ys[k]
                dy = y_tgt - y_src
                if abs(dy) >= 2.0 * e8g.R_BEND_D - 1e-6:
                    s_dir = 1.0 if dy > 0 else -1.0
                    xm = 0.5 * (x_bump_end + x_mmi_w)
                    pts_j = [(x_bump_end, y_src)]
                    if xm - e8g.R_BEND_D > x_bump_end + 1e-6:
                        pts_j.append((xm - e8g.R_BEND_D, y_src))
                    a1, _ = e8g._arc_pts(xm - e8g.R_BEND_D, y_src + s_dir * e8g.R_BEND_D, e8g.R_BEND_D, -90.0 * s_dir, 0.0, n_seg=20)
                    a2, _ = e8g._arc_pts(xm + e8g.R_BEND_D, y_tgt - s_dir * e8g.R_BEND_D, e8g.R_BEND_D, 180.0, 180.0 - 90.0 * s_dir, n_seg=20)
                    pts_j.extend(a1[1:])
                    if abs(a2[0][1] - a1[-1][1]) > 1e-6:
                        pts_j.append(a2[0])
                    pts_j.extend(a2[1:])
                    if x_mmi_w > xm + e8g.R_BEND_D + 1e-6:
                        pts_j.append((x_mmi_w, y_tgt))
                    jog_opls[k] = b.seg_opl(pts_j)[1]
                elif abs(dy) > 1e-6:
                    jog_opls[k] = b.seg_opl(e8g._cosine_sbend_pts(x_bump_end, y_src, x_mmi_w - x_bump_end, dy, n_seg=32)[0])[1]
                else:
                    jog_opls[k] = (x_mmi_w - x_bump_end) * b.n0

        for p in range(e8g.M_LANES // 2):
            i0, i1 = pos_idx[2 * p], pos_idx[2 * p + 1]
            assert i1 - i0 == L_fft // 2
            j_tw = i0 % (L_fft // 2)
            tw_phase = (-2.0 * math.pi * j_tw / L_fft) % (2.0 * math.pi)
            wants = [p_top_h, (p_bot_h + tw_phase) % (2.0 * math.pi)]
            for sub in (0, 1):
                k = 2 * p + sub
                cur_mod = (phase_opl[k] + e8g.BUMP_DX * b.n0 + jog_opls[k]) % e8g.WL0_UM
                tgt_mod = (wants[sub] / e8g.K0_VAC) % e8g.WL0_UM
                extra = (tgt_mod - cur_mod) % e8g.WL0_UM
                sgn = -1.0 if sub == 0 else +1.0
                _, b_opl = b.add_wg_phase_bump(xc, cur_ys[k], e8g.BUMP_DX, extra, sgn=sgn)
                phase_opl[k] += b_opl
                phys_opl[k] += b_opl
                y_tgt = mmi_ys[p] + (-e8g.MMI_PORT_Y if sub == 0 else +e8g.MMI_PORT_Y)
                _, j_opl = b.add_wg_jog_r60(x_bump_end, cur_ys[k], x_mmi_w, y_tgt)
                phase_opl[k] += j_opl
                phys_opl[k] += j_opl

        x_mmi_e = 0.0
        for p in range(e8g.M_LANES // 2):
            x_mmi_e = b.place_mmi(x_mmi_w, mmi_ys[p])
        phase_opl = [0.0] * e8g.M_LANES
        for k in range(e8g.M_LANES):
            phys_opl[k] += e8g.MMI_LEN * b.n0

        x_exit = x_mmi_e + e8g.SBEND_MMI_DX
        for p in range(e8g.M_LANES // 2):
            for sub, y_src in ((0, mmi_ys[p] - e8g.MMI_PORT_Y), (1, mmi_ys[p] + e8g.MMI_PORT_Y)):
                k = 2 * p + sub
                _, j_opl = b.add_wg_jog_r60(x_mmi_e, y_src, x_exit, base_ys[k])
                phase_opl[k] += j_opl
                phys_opl[k] += j_opl
                post_trim = p_top_h if sub == 0 else p_bot_h
                phase_opl[k] -= post_trim / e8g.K0_VAC
        cur_ys = list(base_ys)
        xc = x_exit

    # Final post-Stage-3 equalizer bump: even/odd lanes bow toward each other (+1/-1)
    # inside the 254 um lane pitch (opposite of pre-MMI outward bow, since no MMI jog follows)
    for k in range(e8g.M_LANES):
        cur_mod = (phase_opl[k] + e8g.BUMP_DX * b.n0) % e8g.WL0_UM
        extra = (-cur_mod) % e8g.WL0_UM
        _, b_opl = b.add_wg_phase_bump(xc, cur_ys[k], e8g.BUMP_DX, extra, sgn=(+1.0 if k % 2 == 0 else -1.0))
        phase_opl[k] += b_opl
        phys_opl[k] += b_opl
    x_b_end = xc + e8g.BUMP_DX
    max_skew_opl_um = max(phys_opl) - min(phys_opl)

    # 2. Shielded Differential Slow-Wave `trail_cps` EO Bank (L_eo = 6,361.6 um = 128 cells!)
    x_d_start = x_b_end + 20.0
    x_d_end = x_d_start + TRAIL_LEN
    b.add_text("D_16CH_DIFF_TRAIL_CPS_L6P36MM", x_d_start + 0.5 * TRAIL_LEN, 2150.0)
    g_off = 0.5 * GAP_MAIN + W_SIG_MAIN + GAP_SG  # 33.0 um from each optical lane center

    for k in range(e8g.M_LANES):
        b.add_wg_straight(x_b_end, base_ys[k], x_d_start, base_ys[k])
        b.add_wg_straight(x_d_start, base_ys[k], x_d_end, base_ys[k])
        b.add_poly(e8g.L_TL, build_diff_signal_rail_polygon(x_d_start, base_ys[k], polarity=-1, n_cells=TRAIL_N_CELLS))
        b.add_poly(e8g.L_TL, build_diff_signal_rail_polygon(x_d_start, base_ys[k], polarity=+1, n_cells=TRAIL_N_CELLS))

    # 17 solid 188.0 um grounded shields (bottom outer + 15 shared intermediate + top outer!)
    b.add_poly(e8g.L_TL, e8g._rect(x_d_start, base_ys[0] - g_off - W_GND_SHARED, x_d_end, base_ys[0] - g_off))
    for k in range(e8g.M_LANES - 1):
        b.add_poly(e8g.L_TL, e8g._rect(x_d_start, base_ys[k] + g_off, x_d_end, base_ys[k + 1] - g_off))
    b.add_poly(e8g.L_TL, e8g._rect(x_d_start, base_ys[-1] + g_off, x_d_end, base_ys[-1] + g_off + W_GND_SHARED))

    # 3. East 16-GC array
    x_gc_e = x_d_end + 20.0
    for k in range(e8g.M_LANES):
        b.add_wg_straight(x_d_end, base_ys[k], x_gc_e, base_ys[k])
        b.place_gc(x_gc_e, base_ys[k], facing_east=False)

    ts = [2026, 12, 19, 3, 25, 0, 2026, 12, 19, 3, 25, 0]
    gds_bytes = b"".join([
        e8g._gds_i2(0x00, [600]),
        e8g._gds_rec(0x01, 0x02, struct.pack(">12h", *ts)),
        e8g._gds_str(0x02, "TLG_LNOI400_TARGET_D2_CHIPLET"),
        e8g._gds_r8(0x03, [1e-3, 1e-9]),
        *raw_structs.values(),
        e8g._wrap_struct(TOP_NAME, b"".join(b.top_elements)),
        e8g._gds_rec(0x04, 0x00),
    ])
    os.makedirs(os.path.dirname(os.path.abspath(gds_out_path)), exist_ok=True)
    with open(gds_out_path, "wb") as fh:
        fh.write(gds_bytes)

    return {
        "compile_s": round(time.perf_counter() - t0, 3),
        "gds_path": gds_out_path,
        "gds_bytes": len(gds_bytes),
        "gds_sha256": e8g.sha256_file(gds_out_path),
        "bbox_um": [round(v, 2) for v in b.bbox],
        "inside_keepout": (
            b.bbox[0] >= e8g.USABLE_XMIN and b.bbox[2] <= e8g.USABLE_XMAX
            and b.bbox[1] >= e8g.USABLE_YMIN and b.bbox[3] <= e8g.USABLE_YMAX
        ),
        "blocks": {
            "B": {
                "x_start": round(x_start, 2),
                "x_end": round(x_b_end, 2),
                "dx_um": round(x_b_end - x_start, 2),
                "n_mmis": 32,
                "n_crossings": total_xings,
                "max_path_opl_skew_um": round(max_skew_opl_um, 2),
            },
            "D_diff_cps": {
                "x_start": round(x_d_start, 2),
                "x_end": round(x_d_end, 2),
                "L_active_um": round(TRAIL_LEN, 2),
                "n_shifters": e8g.M_LANES,
                "n_trail_cells": TRAIL_N_CELLS,
                "n_signal_rails_21_0": 32,
                "n_ground_shields_21_0": 17,
                "w_gnd_shared_um": W_GND_SHARED,
            },
        },
        "n_pins_registered": len(b.pins),
        "min_bump_radius_um": round(b.min_bump_r_um, 2),
        "naive_isotropic_eq": naive_isotropic_eq,
    }


def verify_target_d2_raw_gds_closure(gds_path: str) -> Dict[str, Any]:
    """Independent binary-GDSII reader & 1x / 2x-Monarch2 / 4x-Monarch4 anisotropic OPL unitary closure verifier."""
    t0 = time.perf_counter()
    with open(os.path.join(EXP06_DIR, "lnoi400_fde_results.json"), "r", encoding="utf-8") as fh:
        fde6 = json.load(fh)
    with open(os.path.join(EXP06_DIR, "lnoi400_fdtd3d_results.json"), "r", encoding="utf-8") as fh:
        fd6 = json.load(fh)
    n0 = float(fde6["foundry_anchor_xs_rwg1000"]["0deg_top"]["neff_1550"])
    n45 = float(fde6["foundry_anchor_xs_rwg1000"]["45deg_top"]["neff_1550"])
    n90 = float(fde6["foundry_anchor_xs_rwg1000"]["90deg_top"]["neff_1550"])
    neff_fn = e8g.make_aniso_neff_fn(n0, n45, n90)

    b0 = fd6["summary"]["tlg_lnoi400_best_0deg"]
    b90 = fd6["summary"]["tlg_lnoi400_best_90deg"]
    s21_0 = complex(float(b0["S21_re_1550"]), -float(b0["S21_im_1550"]))
    s31_0 = complex(float(b0["S31_re_1550"]), -float(b0["S31_im_1550"]))
    s21_90 = complex(float(b90["S21_re_1550"]), -float(b90["S21_im_1550"]))
    s31_90 = complex(float(b90["S31_re_1550"]), -float(b90["S31_im_1550"]))
    T_mmi, _ = e8g.load_lxt_2x2_coupler_matrix(os.path.join(e8g.LXT_DATA_DIR, "mmi_2x2_optimized_1550.json"), e8g.WL0_UM)

    with open(gds_path, "rb") as fh:
        units, structs = drc7._parse_gds_bytes(fh.read())
    top = structs[TOP_NAME]
    dbu_um = float(units[0])

    edges_raw: List[Tuple[Tuple[float, float], Tuple[float, float], float, float]] = []
    all_segs: List[Tuple[float, float, float, float, int]] = []
    for pi_idx, bnd in enumerate(top["polys"]):
        if bnd["layer"] != e8g.L_RIDGE or bnd["dt"] != 0:
            continue
        raw_pts = [(x * dbu_um, y * dbu_um) for x, y in bnd["xy"]]
        if len(raw_pts) >= 2 and raw_pts[0] == raw_pts[-1]:
            raw_pts = raw_pts[:-1]
        assert len(raw_pts) % 2 == 0 and len(raw_pts) >= 4
        half_n = len(raw_pts) // 2
        cl = [
            (0.5 * (raw_pts[i][0] + raw_pts[2 * half_n - 1 - i][0]),
             0.5 * (raw_pts[i][1] + raw_pts[2 * half_n - 1 - i][1]))
            for i in range(half_n)
        ]
        L_g, opl = 0.0, 0.0
        for i in range(len(cl) - 1):
            dx, dy = cl[i + 1][0] - cl[i][0], cl[i + 1][1] - cl[i][1]
            ds = math.hypot(dx, dy)
            if ds > 1e-9:
                L_g += ds
                opl += ds * neff_fn(math.atan2(dy, dx))
                all_segs.append((cl[i][0], cl[i][1], cl[i + 1][0], cl[i + 1][1], pi_idx))
        edges_raw.append((cl[0], cl[-1], L_g, opl))

    # Unintended waveguide crossing spatial-grid scan
    cell_sz = 120.0
    grid: Dict[Tuple[int, int], List[int]] = collections.defaultdict(list)
    for si, (x0, y0, x1, y1, _) in enumerate(all_segs):
        for gx in range(int(math.floor(min(x0, x1) / cell_sz)), int(math.floor(max(x0, x1) / cell_sz)) + 1):
            for gy in range(int(math.floor(min(y0, y1) / cell_sz)), int(math.floor(max(y0, y1) / cell_sz)) + 1):
                grid[(gx, gy)].append(si)
    n_unintended_xings = 0
    seen_pairs = set()
    for bucket in grid.values():
        nb = len(bucket)
        for ia in range(nb):
            sa_i = bucket[ia]
            ax0, ay0, ax1, ay1, pa = all_segs[sa_i]
            for ib in range(ia + 1, nb):
                sb_i = bucket[ib]
                bx0, by0, bx1, by1, pb = all_segs[sb_i]
                if pa == pb:
                    continue
                pk = (sa_i, sb_i) if sa_i < sb_i else (sb_i, sa_i)
                if pk in seen_pairs:
                    continue
                seen_pairs.add(pk)
                if max(ax0, ax1) < min(bx0, bx1) - 1e-6 or max(bx0, bx1) < min(ax0, ax1) - 1e-6:
                    continue
                if max(ay0, ay1) < min(by0, by1) - 1e-6 or max(by0, by1) < min(ay0, ay1) - 1e-6:
                    continue
                if (
                    math.hypot(ax0 - bx0, ay0 - by0) < 0.05 or math.hypot(ax0 - bx1, ay0 - by1) < 0.05
                    or math.hypot(ax1 - bx0, ay1 - by0) < 0.05 or math.hypot(ax1 - bx1, ay1 - by1) < 0.05
                ):
                    continue
                if drc7._segs_strictly_cross(ax0, ay0, ax1, ay1, bx0, by0, bx1, by1):
                    n_unintended_xings += 1

    gcs_w: List[Tuple[float, float]] = []
    gcs_e: List[Tuple[float, float]] = []
    mmis: List[Tuple[float, float]] = []
    xings: List[Tuple[float, float]] = []
    for sr in top["srefs"]:
        sx, sy = sr["x"] * dbu_um, sr["y"] * dbu_um
        ang = float(sr["angle"]) % 360.0
        sn = sr["sname"]
        if sn == e8g.STR_GC:
            if abs(ang - 180.0) < 1e-3:
                gcs_w.append((sx - e8g.GC_PORT_X, sy))
            else:
                gcs_e.append((sx + e8g.GC_PORT_X, sy))
        elif sn == e8g.STR_MMI:
            mmis.append((sx, sy))
        elif sn == "TLG_LNOI400_MMI_X":
            xings.append((sx, sy))

    assert len(mmis) == 32 and len(xings) == 44 and len(gcs_w) == 16 and len(gcs_e) == 16
    gcs_w.sort(key=lambda p: p[1])
    gcs_e.sort(key=lambda p: p[1])

    node_id: Dict[Tuple[int, int], int] = {}
    node_xy: List[Tuple[float, float]] = []
    max_snap_nm = 0.0

    def get_node(x: float, y: float) -> int:
        nonlocal max_snap_nm
        k = (int(round(x * 100.0)), int(round(y * 100.0)))
        nid = node_id.get(k)
        if nid is None:
            nid = len(node_xy)
            node_id[k] = nid
            node_xy.append((x, y))
        else:
            ox, oy = node_xy[nid]
            max_snap_nm = max(max_snap_nm, math.hypot(x - ox, y - oy) * 1000.0)
        return nid

    adj: Dict[int, List[Tuple[int, float, float, int]]] = collections.defaultdict(list)
    d_edges: List[Tuple[float, int]] = []
    for ei, (p0, p1, L_g, opl) in enumerate(edges_raw):
        u, v = get_node(*p0), get_node(*p1)
        adj[u].append((v, L_g, opl, ei))
        adj[v].append((u, L_g, opl, ei))
        if abs(L_g - TRAIL_LEN) < 0.5 and abs(p0[1] - p1[1]) < 1e-3:
            d_edges.append((p0[1], ei))
    assert len(d_edges) == 16, f"Expected 16 differential EO rails, got {len(d_edges)}"
    d_edge_lane = {ei: lane for lane, (_, ei) in enumerate(sorted(d_edges))}

    gw_nodes = [get_node(*p) for p in gcs_w]
    ge_nodes = [get_node(*p) for p in gcs_e]
    blocks: List[Dict[str, Any]] = []
    for mx, my in mmis:
        blocks.append({
            "kind": "MMI",
            "inputs": [get_node(mx + e8g.MMI_X_W, my - e8g.MMI_PORT_Y), get_node(mx + e8g.MMI_X_W, my + e8g.MMI_PORT_Y)],
            "outputs": [get_node(mx + e8g.MMI_X_E, my - e8g.MMI_PORT_Y), get_node(mx + e8g.MMI_X_E, my + e8g.MMI_PORT_Y)],
        })
    for xx, xy in xings:
        blocks.append({
            "kind": "XING",
            "ports": [
                get_node(xx - e8g.X_HALF, xy), get_node(xx + e8g.X_HALF, xy),
                get_node(xx, xy - e8g.X_HALF), get_node(xx, xy + e8g.X_HALF),
            ],
        })

    terminal_nodes = set(gw_nodes) | set(ge_nodes)
    for blk in blocks:
        terminal_nodes.update(blk["inputs"] + blk["outputs"] if blk["kind"] == "MMI" else blk["ports"])

    def trace_chain(start_node: int) -> Tuple[int, float, float, List[int]]:
        assert len(adj[start_node]) == 1
        prev = start_node
        cur, L_tot, opl_tot, ei0 = adj[start_node][0]
        eids = [ei0]
        while cur not in terminal_nodes:
            nbrs = [n for n in adj[cur] if n[0] != prev]
            assert len(nbrs) == 1
            nxt, lg, op, ei = nbrs[0]
            L_tot += lg
            opl_tot += op
            eids.append(ei)
            prev, cur = cur, nxt
        return cur, L_tot, opl_tot, eids

    chain_map = {tn: trace_chain(tn) for tn in terminal_nodes}
    loss_dB_cm = 0.20
    x_span = 2.0 * e8g.X_HALF
    M_mmi = cmath.exp(1j * e8g.K0_VAC * n0 * e8g.MMI_LEN) * T_mmi
    ph_xt = cmath.exp(1j * e8g.K0_VAC * 0.5 * (n0 + n90) * x_span)
    M_x = np.array([
        [cmath.exp(1j * e8g.K0_VAC * n0 * x_span) * s21_0, ph_xt * s31_90],
        [ph_xt * s31_0, cmath.exp(1j * e8g.K0_VAC * n90 * x_span) * s21_90],
    ], dtype=np.complex128)
    M_x_ll = np.array([
        [cmath.exp(1j * e8g.K0_VAC * n0 * x_span) * cmath.exp(1j * cmath.phase(s21_0)), 0.0],
        [0.0, cmath.exp(1j * e8g.K0_VAC * n90 * x_span) * cmath.exp(1j * cmath.phase(s21_90))],
    ], dtype=np.complex128)

    perm = [e8g.bitrev4(i) for i in range(16)]
    P_br = np.zeros((16, 16), dtype=np.complex128)
    for phys_i, log_i in enumerate(perm):
        P_br[log_i, phys_i] = 1.0

    def propagate_chiplet(lossless_x: bool = False, phi_log: Sequence[float] | None = None) -> np.ndarray:
        phi_phys = [float(phi_log[perm[k]]) for k in range(16)] if phi_log is not None else None

        def eo_ph(eids: Sequence[int]) -> float:
            if phi_phys is None:
                return 0.0
            return sum(phi_phys[d_edge_lane[ei]] for ei in eids if ei in d_edge_lane)

        state: Dict[int, np.ndarray] = {}
        for idx_in, gn in enumerate(gw_nodes):
            v = np.zeros(16, dtype=np.complex128)
            v[idx_in] = 1.0
            dst, lg, opl, eids = chain_map[gn]
            att = 1.0 if lossless_x else (10.0 ** (-(loss_dB_cm * lg * 1e-4) / 20.0))
            state[dst] = v * cmath.exp(1j * (e8g.K0_VAC * opl + eo_ph(eids))) * att

        fired = [False] * len(blocks)
        Mx_u = M_x_ll if lossless_x else M_x
        progressed = True
        while progressed:
            progressed = False
            for bi, blk in enumerate(blocks):
                if fired[bi]:
                    continue
                if blk["kind"] == "MMI":
                    p0, p1 = blk["inputs"]
                    if p0 in state and p1 in state:
                        out = M_mmi @ np.vstack([state[p0], state[p1]])
                        for idx_o, po in enumerate(blk["outputs"]):
                            dst, lg, opl, eids = chain_map[po]
                            att = 1.0 if lossless_x else (10.0 ** (-(loss_dB_cm * lg * 1e-4) / 20.0))
                            state[dst] = out[idx_o] * cmath.exp(1j * (e8g.K0_VAC * opl + eo_ph(eids))) * att
                        fired[bi] = True
                        progressed = True
                else:
                    pw, pe, ps, pn = blk["ports"]
                    if pw in state and (ps in state or pn in state):
                        assert (ps in state) != (pn in state), "XING has simultaneous vertical feeds"
                        v_in, v_out = (ps, pn) if ps in state else (pn, ps)
                        out = Mx_u @ np.vstack([state[pw], state[v_in]])
                        for idx_o, po in enumerate((pe, v_out)):
                            dst, lg, opl, eids = chain_map[po]
                            att = 1.0 if lossless_x else (10.0 ** (-(loss_dB_cm * lg * 1e-4) / 20.0))
                            state[dst] = out[idx_o] * cmath.exp(1j * (e8g.K0_VAC * opl + eo_ph(eids))) * att
                        fired[bi] = True
                        progressed = True
        assert all(fired) and all(gn in state for gn in ge_nodes)
        U_phys = np.vstack([state[gn] for gn in ge_nodes])
        return P_br @ U_phys @ P_br.T

    U_dft = e8g.dft16_matrix()
    U_c0 = propagate_chiplet(lossless_x=False)
    U_c0_ll = propagate_chiplet(lossless_x=True)

    rng = np.random.default_rng(20261219)
    phis = [rng.uniform(-math.pi, math.pi, size=16) for _ in range(4)]
    phi_link = rng.uniform(-math.pi, math.pi, size=16)
    link_att = 10.0 ** (-1.0 / 20.0)
    C_link = link_att * np.diag(np.exp(1j * phi_link))

    U_1_act = propagate_chiplet(False, phis[0])
    T_1_act = np.diag(np.exp(1j * phis[0])) @ U_dft

    U_2_zero = U_c0 @ U_c0
    U_2_m2 = propagate_chiplet(False, phis[1]) @ C_link @ propagate_chiplet(False, phis[0] - phi_link)
    T_2_m2 = np.diag(np.exp(1j * phis[1])) @ U_dft @ np.diag(np.exp(1j * phis[0])) @ U_dft

    U_4_m4 = np.eye(16, dtype=np.complex128)
    T_4_m4 = np.eye(16, dtype=np.complex128)
    for layer in range(4):
        U_4_m4 = propagate_chiplet(False, phis[layer]) @ U_4_m4
        T_4_m4 = (np.diag(np.exp(1j * phis[layer])) @ U_dft) @ T_4_m4

    col_pow_1 = np.sum(np.abs(U_c0) ** 2, axis=0)
    il_1_mean = float(-10.0 * math.log10(float(np.mean(col_pow_1))))
    il_1_max = float(-10.0 * math.log10(float(np.min(col_pow_1))))

    return {
        "verify_s": round(time.perf_counter() - t0, 3),
        "n_mmis_parsed": len(mmis),
        "n_crossings_parsed": len(xings),
        "n_gcs_parsed": len(gcs_w) + len(gcs_e),
        "n_unintended_wg_crossings": n_unintended_xings,
        "max_pin_snap_nm": round(max_snap_nm, 4),
        "chiplet_1x_zero_bias_fid_vs_DFT16": round(e8g.fid_proj(U_c0, U_dft), 6),
        "chiplet_1x_lossless_xing_fid": round(e8g.fid_proj(U_c0_ll, U_dft), 6),
        "chiplet_1x_active_D1B0_fid": round(e8g.fid_proj(U_1_act, T_1_act), 6),
        "cascade_2x_zero_bias_fid_vs_DFT16_sq": round(e8g.fid_proj(U_2_zero, U_dft @ U_dft), 6),
        "cascade_2x_monarch2_with_link_skew_calib_fid": round(e8g.fid_proj(U_2_m2, T_2_m2), 6),
        "cascade_4x_monarch4_64param_fid": round(e8g.fid_proj(U_4_m4, T_4_m4), 6),
        "negctrl_fid_vs_I16": round(e8g.fid_proj(U_c0, np.eye(16, dtype=np.complex128)), 6),
        "chiplet_1x_mean_IL_dB": round(il_1_mean, 4),
        "chiplet_1x_worst_IL_dB": round(il_1_max, 4),
        "cascade_2x_core_only_IL_dB": round(2.0 * il_1_mean, 4),
    }


def main() -> None:
    t0 = time.perf_counter()
    comp = compile_target_d2_chiplet_m16(GDS_PATH, naive_isotropic_eq=False)
    closure = verify_target_d2_raw_gds_closure(GDS_PATH)

    iso_gds = os.path.join(BASE_DIR, "_tmp_target_d2_iso_mutant.gds")
    try:
        compile_target_d2_chiplet_m16(iso_gds, naive_isotropic_eq=True)
        iso_cl = verify_target_d2_raw_gds_closure(iso_gds)
    finally:
        if os.path.exists(iso_gds):
            os.remove(iso_gds)

    drc_res = drc7.audit_target_c_lnoi400(GDS_PATH)

    verdict_ok = (
        comp["inside_keepout"]
        and comp["min_bump_radius_um"] >= 60.0
        and closure["n_unintended_wg_crossings"] == 0
        and closure["max_pin_snap_nm"] < 1.0
        and closure["chiplet_1x_zero_bias_fid_vs_DFT16"] >= 0.998
        and closure["chiplet_1x_active_D1B0_fid"] >= 0.998
        and closure["cascade_2x_zero_bias_fid_vs_DFT16_sq"] >= 0.995
        and closure["cascade_2x_monarch2_with_link_skew_calib_fid"] >= 0.995
        and closure["cascade_4x_monarch4_64param_fid"] >= 0.992
        and iso_cl["chiplet_1x_zero_bias_fid_vs_DFT16"] < 0.25
        and drc_res["verdict"] == "PASS"
    )
    out = {
        "stage": "track1_exp09b_target_d2_chiplet_m16",
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "verdict": "PASS" if verdict_ok else "FAIL",
        "compile": comp,
        "raw_gds_anisotropic_16x16_closure": closure,
        "isotropic_mutant_falsifier": {
            "chiplet_1x_fid": iso_cl["chiplet_1x_zero_bias_fid_vs_DFT16"],
            "cascade_2x_fid": iso_cl["cascade_2x_zero_bias_fid_vs_DFT16_sq"],
            "collapsed": iso_cl["chiplet_1x_zero_bias_fid_vs_DFT16"] < 0.25,
        },
        "stage7b_independent_foundry_drc": {
            "verdict": drc_res["verdict"],
            "n_rules": len(drc_res["rules"]),
            "n_pass": sum(1 for r in drc_res["rules"] if r["status"] == "pass"),
            "errors": drc_res["errors"],
            "warnings": drc_res["warnings"],
            "rules": drc_res["rules"],
        },
    }
    with open(VER_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)

    iso_tag = "COLLAPSED!" if out["isotropic_mutant_falsifier"]["collapsed"] else "NOT COLLAPSED!"
    print(f"Stage 9B Target-D2 Cascadable M=16 Chiplet GDSII completed in {out['elapsed_s']:.2f}s — VERDICT: {out['verdict']}")
    print(f"  GDS: {comp['gds_bytes']} B, sha256={comp['gds_sha256'][:16]}..., bbox={comp['bbox_um']}, inside_keepout={comp['inside_keepout']}, min_bump_R={comp['min_bump_radius_um']} um")
    print(f"  Raw-GDS 16x16 closure: 1x_B={closure['chiplet_1x_zero_bias_fid_vs_DFT16']:.6f}, 1x_active={closure['chiplet_1x_active_D1B0_fid']:.6f}, 2x_Monarch2(link-calib)={closure['cascade_2x_monarch2_with_link_skew_calib_fid']:.6f}, 4x_Monarch4={closure['cascade_4x_monarch4_64param_fid']:.6f}")
    print(f"  IL: 1x_chiplet={closure['chiplet_1x_mean_IL_dB']} dB (worst {closure['chiplet_1x_worst_IL_dB']} dB), 2x_core={closure['cascade_2x_core_only_IL_dB']} dB | snap={closure['max_pin_snap_nm']} nm, unintended_X={closure['n_unintended_wg_crossings']}")
    print(f"  Isotropic X-cut falsifier: 1x={iso_cl['chiplet_1x_zero_bias_fid_vs_DFT16']:.6f}, 2x={iso_cl['cascade_2x_zero_bias_fid_vs_DFT16_sq']:.6f} ({iso_tag})")
    print(f"  Stage 7B Binary Foundry DRC: {drc_res['verdict']} ({out['stage7b_independent_foundry_drc']['n_pass']}/{out['stage7b_independent_foundry_drc']['n_rules']} rules PASS, errors={drc_res['errors']})")


if __name__ == "__main__":
    main()
