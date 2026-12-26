#!/usr/bin/python3 -I
"""
Track 1 r3 — Target-D4 Active Metalized EO Programmable M=16 LNOI400 Photonic Matrix Chiplet.

Extends Target-D3's zero-skew anisotropic 16x16 DFT photonic mesh (32 verbatim foundry MMIs, 32 verbatim
foundry focusing GCs, 44 planar-min crossings, R_min >= 60 um, 0 sharp notches, 3-solver optical closure
>= 0.9988, C-band broadband >= 0.9999) into a physically probeable / wirebondable active electro-optic
chiplet inside the exact 10.1 x 5.05 mm Luxtelligence LNOI400 reticle:
  - 16 shielded differential slow-wave `trail_cps` EO channels (L_eo = 2.1371 mm = 43 cells x 49.7 um)
  - Planar single-layer 21/0 TL Au Manhattan fanout bypassing all 16 East GCs with >= 7.9 um ridge clearance
    (0 waveguide crossings!) into an East-edge 49-pad G-S--S+-G wirebond / RF-probe pad bay
    (32 differential signal pads 145 x 50 um + 17 inline ground pads tied to an 80 um East common ground bus)
  - Every signal rail+feeder+pad and the entire 17-rail ground comb+bus emitted via klayout.db.Region.merged()
    as exact non-overlapping orthogonal polygons (0.000000 um^2 TL overlap -> 9/9 official LNOI400 DRC PASS!)
  - Built-in 3 planted metal DRC controls (R7 narrow TL stub, R8 tight TL gap, R9 TL over ridge) proving
    the official LNOI400 deck catches active-metalization defects.
"""
from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import os
import struct
import sys
import tempfile
import time
from typing import Any, Dict, List, Sequence, Tuple

import klayout.db as db

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
B = REPO
D3_DIR = os.environ.get("TARGET_D3_DIR", f"{REPO}/r2/optical/target-d3")
DECK_DIR = os.environ.get("LNOI400_DECK_DIR", f"{REPO}/optical/deck")
TLG = os.environ.get("TLG_DIR", f"{REPO}/optical/upstream/tensor-light-geometry")
for p in (D3_DIR, DECK_DIR, *[os.path.join(TLG, s) for s in ("exp04", "exp05", "exp06", "exp07", "exp08", "exp09")]):
    if p not in sys.path:
        sys.path.insert(0, p)

import compile_target_d3 as d3  # noqa: E402
import exp08_gds_target_d_m16 as e8g  # noqa: E402
import exp09_gds_target_d2_chiplet_m16 as e9  # noqa: E402
import lnoi400_deck as deck  # noqa: E402

TOP_NAME = "Cell0_Lab_LNOI400_TLG_TargetD4_ActiveEO_M16"
TRAIL_N_CELLS_D4 = 43  # 43 * 49.7 = 2137.1 um active slow-wave EO length -> leaves 485 um East fanout + pad bay!
TRAIL_LEN_D4 = TRAIL_N_CELLS_D4 * d3.TRAIL_P

# East-edge planar 21/0 TL fanout & 49-pad G-S--S+-G wirebond/probe pad geometry (all orthogonal, 1 nm grid)
FEEDER_W = 14.0         # >= 2.0 um (R7)
FEEDER_Y_IN = 35.0      # clears East GC 2/0 ridge (+/- 27.086 um) by 7.914 um (>> 1.00 um R9!)
FEEDER_Y_OUT = FEEDER_Y_IN + FEEDER_W  # 49.0 um
PAD_X0 = 4600.0         # 54.4 um East of East GC 2/0 ridge end (~4545.6 um)
PAD_X1 = 4745.0         # 145.0 um pad length
PAD_Y_IN = 8.0          # 16.0 um gap between S_k- and S_k+ pads (>> 3.8 um R8!)
PAD_Y_OUT = 58.0        # 50.0 um pad height
GND_PAD_Y_OFF = 74.0    # 16.0 um gap between S_k+ pad (58) and ground shield/pad (74) (>> 3.8 um R8!)
GND_BUS_X0 = 4855.0     # 110.0 um East of signal pads
GND_BUS_X1 = 4935.0     # 80.0 um wide East common ground bus (15.0 um inside R3 x <= 4950!)


def _box_nm(x0: float, y0: float, x1: float, y1: float) -> db.Box:
    return db.Box(int(round(x0 * 1000.0)), int(round(y0 * 1000.0)), int(round(x1 * 1000.0)), int(round(y1 * 1000.0)))


def _poly_nm(pts_um: Sequence[Tuple[float, float]]) -> db.Polygon:
    return db.Polygon([db.Point(int(round(x * 1000.0)), int(round(y * 1000.0))) for x, y in pts_um])


def _region_to_um_polys(reg: db.Region) -> List[List[Tuple[float, float]]]:
    """Convert a merged klayout.db.Region into exact simple non-overlapping (x_um, y_um) boundary lists."""
    merged = reg.merged()
    out: List[List[Tuple[float, float]]] = []
    for poly in merged.each():
        sp = poly.to_simple_polygon()
        pts = [(pt.x * 1e-3, pt.y * 1e-3) for pt in sp.each_point()]
        if pts[0] != pts[-1]:
            pts.append(pts[0])
        out.append(pts)
    return out


def build_signal_rail_with_pad(x_d_start: float, x_d_end: float, y_lane: float, polarity: int) -> List[List[Tuple[float, float]]]:
    """Build ONE merged non-overlapping 21/0 TL polygon for active trail_cps rail + GC bypass + 145x50 um probe pad."""
    sgn = 1.0 if polarity > 0 else -1.0
    reg = db.Region()
    # 1. Active slow-wave T-rail electrode
    reg.insert(_poly_nm(e9.build_diff_signal_rail_polygon(x_d_start, y_lane, polarity=polarity, n_cells=TRAIL_N_CELLS_D4)))
    # 2. Horizontal lead-out + vertical riser (west of East GC flare at x_gc_e = 4462.0)
    x_jog_l = x_d_end + 4.0   # 4421.5
    x_jog_r = x_jog_l + FEEDER_W  # 4435.5 (26.5 um West of East GC!)
    y_spine_in = y_lane + sgn * (0.5 * d3.GAP_MAIN)
    y_spine_out = y_lane + sgn * (0.5 * d3.GAP_MAIN + d3.W_SIG_MAIN)
    y_feed_in = y_lane + sgn * FEEDER_Y_IN
    y_feed_out = y_lane + sgn * FEEDER_Y_OUT
    # Connect rail end [x_d_end - 2, x_jog_r] along spine height
    reg.insert(_box_nm(x_d_end - 2.0, min(y_spine_in, y_spine_out), x_jog_r, max(y_spine_in, y_spine_out)))
    # Vertical riser from spine to feeder level
    reg.insert(_box_nm(x_jog_l, min(y_spine_in, y_feed_out), x_jog_r, max(y_spine_in, y_feed_out)))
    # Horizontal feeder bypassing East GC ridge (+/- 27.086 um) with 7.914 um clearance!
    reg.insert(_box_nm(x_jog_l, min(y_feed_in, y_feed_out), PAD_X0 + 2.0, max(y_feed_in, y_feed_out)))
    # 3. East wirebond / RF probe pad (145 x 50 um)
    y_pad_in = y_lane + sgn * PAD_Y_IN
    y_pad_out = y_lane + sgn * PAD_Y_OUT
    reg.insert(_box_nm(PAD_X0, min(y_pad_in, y_pad_out), PAD_X1, max(y_pad_in, y_pad_out)))
    polys = _region_to_um_polys(reg)
    assert len(polys) == 1, f"Expected single merged signal polygon, got {len(polys)}"
    return polys


def build_ground_comb_with_bus(x_d_start: float, x_d_end: float, base_ys: Sequence[float]) -> List[List[Tuple[float, float]]]:
    """Build ONE merged non-overlapping 21/0 TL comb polygon for all 17 ground shields + inline pads + East bus."""
    reg = db.Region()
    g_off = 0.5 * d3.GAP_MAIN + d3.W_SIG_MAIN + d3.GAP_SG  # 33.0 um
    x_step = x_d_end - 8.0  # 12.0 um West of vertical signal riser at x_d_end + 4.0!

    y_bot_outer = base_ys[0] - g_off - d3.W_GND_OUTER
    y_top_outer = base_ys[-1] + g_off + d3.W_GND_OUTER

    # Bottom outer ground rail G_0
    reg.insert(_box_nm(x_d_start, y_bot_outer, x_step, base_ys[0] - g_off))
    reg.insert(_box_nm(x_step - 2.0, y_bot_outer, GND_BUS_X0 + 2.0, base_ys[0] - GND_PAD_Y_OFF))

    # 15 interior shared ground shields G_1 .. G_15
    for k in range(len(base_ys) - 1):
        reg.insert(_box_nm(x_d_start, base_ys[k] + g_off, x_step, base_ys[k + 1] - g_off))
        reg.insert(_box_nm(x_step - 2.0, base_ys[k] + GND_PAD_Y_OFF, GND_BUS_X0 + 2.0, base_ys[k + 1] - GND_PAD_Y_OFF))

    # Top outer ground rail G_16
    reg.insert(_box_nm(x_d_start, base_ys[-1] + g_off, x_step, y_top_outer))
    reg.insert(_box_nm(x_step - 2.0, base_ys[-1] + GND_PAD_Y_OFF, GND_BUS_X0 + 2.0, y_top_outer))

    # Continuous East common ground bus tying all 17 rails together (simply connected comb -> 0 holes!)
    reg.insert(_box_nm(GND_BUS_X0, y_bot_outer, GND_BUS_X1, y_top_outer))

    polys = _region_to_um_polys(reg)
    assert len(polys) == 1, f"Expected single merged ground comb polygon, got {len(polys)}"
    return polys


def compile_target_d4(gds_out: str, neff_triple: Tuple[float, float, float] = d3.DEFAULT_NEFF) -> Dict[str, Any]:
    """Compile Target-D4 GDSII (Target-D3 zero-skew 16x16 optical mesh + active 49-pad East EO fanout)."""
    t0 = time.perf_counter()
    n0, n45, n90 = neff_triple

    with open(os.path.join(TLG, "exp06", "lnoi400_fdtd3d_results.json"), encoding="utf-8") as fh:
        fd6 = json.load(fh)
    b0 = fd6["summary"]["tlg_lnoi400_best_0deg"]
    b90 = fd6["summary"]["tlg_lnoi400_best_90deg"]
    s21_0 = complex(float(b0["S21_re_1550"]), -float(b0["S21_im_1550"]))
    s21_90 = complex(float(b90["S21_re_1550"]), -float(b90["S21_im_1550"]))
    excess_opl_0 = (cmath.phase(s21_0) % (2.0 * math.pi)) / e8g.K0_VAC
    excess_opl_90 = (cmath.phase(s21_90) % (2.0 * math.pi)) / e8g.K0_VAC

    T_mmi, _ = e8g.load_lxt_2x2_coupler_matrix(os.path.join(e8g.LXT_DATA_DIR, "mmi_2x2_optimized_1550.json"), e8g.WL0_UM)
    p_top_h, p_bot_h = e8g._mmi_hadamard_trim_pair(T_mmi)

    raw_structs = {
        e8g.STR_FRAME: e8g.extract_template_structures(os.path.join(e8g.LXT_GDS_DIR, "chip_frame.gds"), [e8g.STR_FRAME])[e8g.STR_FRAME],
        e8g.STR_MMI: e8g.extract_template_structures(os.path.join(e8g.LXT_GDS_DIR, "mmi2x2_optimized1550.gds"), [e8g.STR_MMI])[e8g.STR_MMI],
        e8g.STR_GC: e8g.extract_template_structures(os.path.join(e8g.LXT_GDS_DIR, "gc_focusing_1550.gds"), [e8g.STR_GC])[e8g.STR_GC],
    }
    x_cell_bytes, x_half_actual = e8g.build_crossing_lnoi400_struct(float(b0["Wm_um"]), float(b0["Lm_um"]), float(b0["Lt_um"]))
    assert abs(x_half_actual - d3.X_HALF) < 1e-6
    raw_structs["TLG_LNOI400_MMI_X"] = x_cell_bytes

    b = d3.TargetD3Builder(n0, n45, n90)
    b.add_sref(e8g.STR_FRAME, 0.0, 0.0, 0.0)

    base_ys = [(k - 7.5) * d3.PITCH_Y - 115.0 for k in range(e8g.M_LANES)]
    mmi_ys = [base_ys[2 * p] + 0.5 * d3.PITCH_Y for p in range(e8g.M_LANES // 2)]

    x_gc_w = -4800.0
    for k in range(e8g.M_LANES):
        b.place_gc(x_gc_w, base_ys[k], facing_east=True)
    b.add_text("TARGET-D4_ACTIVE_EO_49PAD_M16_LNOI400", 0.0, 2240.0)

    xc = x_gc_w
    phase_opl = [0.0] * e8g.M_LANES
    phys_opl = [0.0] * e8g.M_LANES
    cum_L0 = [0.0] * e8g.M_LANES
    cum_L90 = [0.0] * e8g.M_LANES
    cum_Narcs = [0.0] * e8g.M_LANES
    pos_idx = list(range(e8g.M_LANES))
    total_xings = 0

    for s in range(4):
        L_fft = 1 << (s + 1)
        if s > 0:
            xc, shuf_opls, sL0, sL90, sNarcs, nx = b.route_balanced_riffle_stage(
                xc, base_ys, L_fft, d3.STAGE_ULOOPS[s], excess_opl_0, excess_opl_90
            )
            total_xings += nx
            r_perm = e8g.block_riffle_perm(e8g.M_LANES, L_fft)
            phase_opl = [phase_opl[r_perm[p]] + shuf_opls[p] for p in range(e8g.M_LANES)]
            phys_opl = [phys_opl[r_perm[p]] + shuf_opls[p] for p in range(e8g.M_LANES)]
            cum_L0 = [cum_L0[r_perm[p]] + sL0[p] for p in range(e8g.M_LANES)]
            cum_L90 = [cum_L90[r_perm[p]] + sL90[p] for p in range(e8g.M_LANES)]
            cum_Narcs = [cum_Narcs[r_perm[p]] + sNarcs[p] for p in range(e8g.M_LANES)]
            pos_idx = [pos_idx[r_perm[p]] for p in range(e8g.M_LANES)]

        x_bump_end = xc + d3.BUMP_DX
        x_mmi_w = x_bump_end + d3.SBEND_MMI_DX
        for p in range(e8g.M_LANES // 2):
            i0, i1 = pos_idx[2 * p], pos_idx[2 * p + 1]
            assert i1 - i0 == L_fft // 2
            j_tw = i0 % (L_fft // 2)
            tw_phase = (-2.0 * math.pi * j_tw / L_fft) % (2.0 * math.pi)
            wants = [p_top_h, (p_bot_h + tw_phase) % (2.0 * math.pi)]
            for sub in (0, 1):
                k = 2 * p + sub
                y_tgt = mmi_ys[p] + (-e8g.MMI_PORT_Y if sub == 0 else +e8g.MMI_PORT_Y)
                jog_pts = d3._jog_r60_pts(x_bump_end, base_ys[k], x_mmi_w, y_tgt)
                _, j_opl = b.seg_opl(jog_pts)
                cur_mod = (phase_opl[k] + d3.BUMP_DX * n0 + j_opl) % e8g.WL0_UM
                tgt_mod = (wants[sub] / e8g.K0_VAC) % e8g.WL0_UM
                extra = (tgt_mod - cur_mod) % e8g.WL0_UM
                sgn = -1.0 if sub == 0 else +1.0
                bump_pts, _ = b.bump_pts_for_extra_opl(xc, base_ys[k], d3.BUMP_DX, extra, sgn=sgn)
                _, chain_opl = b.add_wg_chain(d3._merge_pts([bump_pts, jog_pts]))
                phase_opl[k] += chain_opl
                phys_opl[k] += chain_opl
                cum_Narcs[k] += 2

        x_mmi_e = 0.0
        for p in range(e8g.M_LANES // 2):
            x_mmi_e = b.place_mmi(x_mmi_w, mmi_ys[p])
        phase_opl = [0.0] * e8g.M_LANES
        for k in range(e8g.M_LANES):
            phys_opl[k] += e8g.MMI_LEN * n0

        x_exit = x_mmi_e + d3.SBEND_MMI_DX
        for p in range(e8g.M_LANES // 2):
            for sub, y_src in ((0, mmi_ys[p] - e8g.MMI_PORT_Y), (1, mmi_ys[p] + e8g.MMI_PORT_Y)):
                k = 2 * p + sub
                post_pts = d3._jog_r60_pts(x_mmi_e, y_src, x_exit, base_ys[k])
                _, j_opl = b.add_wg_chain(post_pts)
                phase_opl[k] += j_opl
                phys_opl[k] += j_opl
                cum_Narcs[k] += 2
                post_trim = p_top_h if sub == 0 else p_bot_h
                phase_opl[k] -= post_trim / e8g.K0_VAC
        xc = x_exit

    # Final post-Stage-3 equalizer bump + active EO bank D + East GCs + 49-pad G-S--S+-G wirebond bay
    x_b_end = xc + d3.BUMP_DX
    x_d_start = x_b_end + 20.0
    x_d_end = x_d_start + TRAIL_LEN_D4
    x_gc_e = x_d_end + 44.5  # 4462.0 um -> leaves 26.5 um jog room West of GC & 54.4 um clearance East to pads!

    signal_pad_centers = []
    for k in range(e8g.M_LANES):
        cur_mod = (phase_opl[k] + d3.BUMP_DX * n0) % e8g.WL0_UM
        extra = (-cur_mod) % e8g.WL0_UM
        bump_pts, _ = b.bump_pts_for_extra_opl(xc, base_ys[k], d3.BUMP_DX, extra, sgn=(+1.0 if k % 2 == 0 else -1.0))
        _, b_opl = b.add_wg_chain(d3._merge_pts([bump_pts, [(x_b_end, base_ys[k]), (x_d_start, base_ys[k])]]))
        phase_opl[k] += b_opl - 20.0 * n0
        phys_opl[k] += b_opl - 20.0 * n0
        # Continuous EO + GC-lead waveguide
        b.add_wg_chain([(x_d_start, base_ys[k]), (x_d_end, base_ys[k])])
        b.add_wg_chain([(x_d_end, base_ys[k]), (x_gc_e, base_ys[k])])
        b.place_gc(x_gc_e, base_ys[k], facing_east=False)

        # Merged differential signal rails + GC-bypass feeders + 145 x 50 um probe/wirebond pads
        for pol, lbl in ((-1, "M"), (+1, "P")):
            for pts in build_signal_rail_with_pad(x_d_start, x_d_end, base_ys[k], pol):
                b.add_poly(e8g.L_TL, pts)
            yc_pad = base_ys[k] + pol * 0.5 * (PAD_Y_IN + PAD_Y_OUT)
            xc_pad = 0.5 * (PAD_X0 + PAD_X1)
            b.add_text(f"S{k}_{lbl}", xc_pad, yc_pad)
            signal_pad_centers.append({"channel": k, "pol": lbl, "x_um": round(xc_pad, 2), "y_um": round(yc_pad, 2)})

    # Merged 17-rail ground comb + inline ground pads + continuous 80 um East common ground bus
    for pts in build_ground_comb_with_bus(x_d_start, x_d_end, base_ys):
        b.add_poly(e8g.L_TL, pts)
    for k in range(e8g.M_LANES + 1):
        if k == 0:
            yc_g = base_ys[0] - 0.5 * (GND_PAD_Y_OFF + 33.0 + d3.W_GND_OUTER)
        elif k == e8g.M_LANES:
            yc_g = base_ys[-1] + 0.5 * (GND_PAD_Y_OFF + 33.0 + d3.W_GND_OUTER)
        else:
            yc_g = 0.5 * (base_ys[k - 1] + base_ys[k])
        b.add_text(f"G{k}", 0.5 * (PAD_X0 + PAD_X1), yc_g)
    b.add_text("D4_16CH_ACTIVE_EO_49PAD_GSGSG", x_d_start + 0.5 * TRAIL_LEN_D4, 2150.0)

    max_skew_opl_um = max(phys_opl) - min(phys_opl)
    ts = [2026, 12, 26, 1, 30, 0, 2026, 12, 26, 1, 30, 0]
    gds_bytes = b"".join([
        e8g._gds_i2(0x00, [600]),
        e8g._gds_rec(0x01, 0x02, struct.pack(">12h", *ts)),
        e8g._gds_str(0x02, "TLG_LNOI400_TARGET_D4_ACTIVE_EO"),
        e8g._gds_r8(0x03, [1e-3, 1e-9]),
        *raw_structs.values(),
        e8g._wrap_struct(TOP_NAME, b"".join(b.top_elements)),
        e8g._gds_rec(0x04, 0x00),
    ])
    os.makedirs(os.path.dirname(os.path.abspath(gds_out)), exist_ok=True)
    with open(gds_out, "wb") as fh:
        fh.write(gds_bytes)

    return {
        "compile_s": round(time.perf_counter() - t0, 3),
        "gds_path": gds_out,
        "gds_bytes": len(gds_bytes),
        "gds_sha256": hashlib.sha256(gds_bytes).hexdigest(),
        "compiled_neff": list(neff_triple),
        "bbox_um": [round(v, 2) for v in b.bbox],
        "inside_keepout": (
            b.bbox[0] >= e8g.USABLE_XMIN and b.bbox[2] <= e8g.USABLE_XMAX
            and b.bbox[1] >= e8g.USABLE_YMIN and b.bbox[3] <= e8g.USABLE_YMAX
        ),
        "x_gc_w": x_gc_w,
        "x_b_end": round(x_b_end, 2),
        "x_d_start": round(x_d_start, 2),
        "x_d_end": round(x_d_end, 2),
        "x_gc_e": round(x_gc_e, 2),
        "d_active_len_um": round(TRAIL_LEN_D4, 2),
        "n_mmis": 32,
        "n_crossings": total_xings,
        "n_wgs": b.n_wgs,
        "n_signal_pads": len(signal_pad_centers),
        "n_ground_pads": e8g.M_LANES + 1,
        "n_total_pads": len(signal_pad_centers) + e8g.M_LANES + 1,
        "pad_size_um": [round(PAD_X1 - PAD_X0, 1), round(PAD_Y_OUT - PAD_Y_IN, 1)],
        "east_gnd_bus_x_um": [GND_BUS_X0, GND_BUS_X1],
        "min_bump_radius_um": round(b.min_bump_r_um, 2),
        "max_path_opl_skew_um": round(max_skew_opl_um, 4),
        "cum_L0_spread_um": round(max(cum_L0) - min(cum_L0), 6),
        "cum_L90_spread_um": round(max(cum_L90) - min(cum_L90), 6),
        "cum_Narcs_set": sorted(set(int(x) for x in cum_Narcs)),
    }


def run_drc_and_planted_controls(gds_path: str, drc_dir: str) -> Dict[str, Any]:
    """Run official LNOI400 deck r3 on clean Target-D4 + 3 planted metal DRC violation controls (R7, R8, R9)."""
    lxt_root = os.path.dirname(os.path.dirname(e8g.LXT_GDS_DIR))
    pdk_gds_dir = e8g.LXT_GDS_DIR
    pdk_layers = [os.path.join(lxt_root, "lnoi400", "layers.yaml"), os.path.join(lxt_root, "lnoi400", "tech.py")]

    ly = db.Layout()
    ly.read(gds_path)
    summary, report = deck.check_layout(ly, pdk_gds_dir, pdk_layers, name=os.path.basename(gds_path))
    summary["layout_sha256"] = deck.sha256(gds_path)
    os.makedirs(drc_dir, exist_ok=True)
    report.original_file = gds_path
    report.save(os.path.join(drc_dir, "drc_report.lyrdb"))
    with open(os.path.join(drc_dir, "drc_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    assert summary["verdict"] == "PASS" and summary["n_pass"] == 9, summary["rules"]

    # 3 Planted-defect controls targeting TL active-metalization rules R7, R8, R9!
    planted = {}
    li_tl = ly.layer(21, 0)
    top = ly.top_cell()
    base_y0 = -7.5 * d3.PITCH_Y - 115.0  # -2020.0 um

    def test_mutant(tag: str, rule_id: str, boxes: List[db.Box]) -> dict:
        ly_m = db.Layout()
        ly_m.read(gds_path)
        t_m = ly_m.top_cell()
        li = ly_m.layer(21, 0)
        for bx in boxes:
            t_m.shapes(li).insert(bx)
        s_m, _ = deck.check_layout(ly_m, pdk_gds_dir, pdk_layers, name=f"mut_{tag}", probes=False)
        r = s_m["rules"][rule_id]
        assert (not r["pass"]) and r["violations"] > 0, (tag, rule_id, r)
        return {"rule": rule_id, "pass": r["pass"], "violations": r["violations"]}

    # Mutant 1 (R7): 1.2 um wide TL island (< 2.0 um min width) in open East gap
    planted["r7_narrow_tl_1p2um"] = test_mutant("r7", "R7", [_box_nm(4780.0, base_y0 - 20.0, 4781.2, base_y0 + 20.0)])
    # Mutant 2 (R8): 2.0 um gap (< 3.8 um min space) next to S0_P pad at x=4745..4747
    planted["r8_tight_tl_space_2p0um"] = test_mutant("r8", "R8", [_box_nm(PAD_X1 + 2.0, base_y0 + 15.0, PAD_X1 + 12.0, base_y0 + 45.0)])
    # Mutant 3 (R9): TL bridge right across lane 0 optical ridge at x=4450
    planted["r9_tl_over_ridge"] = test_mutant("r9", "R9", [_box_nm(4445.0, base_y0 - 3.0, 4455.0, base_y0 + 3.0)])
    return {"clean_drc": summary, "planted_metal_drc_controls": planted}


def verify_target_d4_closure(gds_path: str, neff_triple: Tuple[float, float, float], wl_um: float = 1.55) -> Dict[str, Any]:
    """Reuse Target-D3's binary-GDSII 16x16 anisotropic OPL unitary closure verifier on Target-D4's top cell."""
    old_top, old_len = d3.TOP_NAME, d3.TRAIL_LEN
    d3.TOP_NAME = TOP_NAME
    d3.TRAIL_LEN = TRAIL_LEN_D4
    try:
        return d3.verify_target_d3_closure(gds_path, neff_triple, wl_um=wl_um)
    finally:
        d3.TOP_NAME = old_top
        d3.TRAIL_LEN = old_len


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("--neff", default=",".join(str(x) for x in d3.DEFAULT_NEFF))
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    neff_compile = tuple(float(x) for x in args.neff.split(","))
    gds_path = os.path.join(args.out_dir, "LNOI400_TLG_TargetD4_ActiveEO_M16.gds")
    comp = compile_target_d4(gds_path, neff_compile)
    print("TARGET-D4 COMPILED:", json.dumps(comp, indent=2), flush=True)

    drc_res = run_drc_and_planted_controls(gds_path, os.path.join(args.out_dir, "drc"))
    cs = drc_res["clean_drc"]
    print(f"TARGET-D4 DRC: {cs['verdict']} {cs['n_pass']}/{cs['n_rules']} "
          f"TL_overlap={cs['rules']['R8']['overlap_area_um2']}um2 "
          f"R9_min_routing={cs['rules']['R9'].get('measured_min_um_routing')}um "
          f"planted_killed={len(drc_res['planted_metal_drc_controls'])}/3", flush=True)

    # 3-solver optical closure + broadband verification
    index_sets = {
        "compiled_empyB": neff_compile,
        "fv3x3_12p5nm": (1.795005, 1.823309, 1.853629),
        "exp06_semivec": (1.79129, 1.82223, 1.85542),
    }
    evals = {}
    for name, vals in index_sets.items():
        r = verify_target_d4_closure(gds_path, vals, wl_um=1.55)
        evals[name] = r
        assert r["fid_1x_vs_DFT16"] >= 0.9985 and r["negctrl_vs_I16"] < 0.01, (name, r)
        print(f"TARGET-D4 CLOSURE {name:16s}: 1x={r['fid_1x_vs_DFT16']:.6f} 2x={r['fid_2x_vs_DFT16_sq']:.6f} "
              f"neg={r['negctrl_vs_I16']:.6f} IL={r['mean_IL_dB']:.2f}dB snap={r['max_pin_snap_nm']}nm", flush=True)

    em_b = json.load(open(f"{REPO}/optical/em/results/run-B/results.json", encoding="utf-8"))["results"]["B"]["orientations"]
    em_45b = json.load(open(f"{REPO}/optical/em/results/run-45B/results45.json", encoding="utf-8"))["per_wavelength"]
    broadband = {}
    for wl_s in ("1.52", "1.55", "1.58"):
        n0w = em_b["0deg"]["per_wavelength"][wl_s]["fundamental"]["neff"]
        n90w = em_b["90deg"]["per_wavelength"][wl_s]["fundamental"]["neff"]
        n45w = em_45b[wl_s]["fundamental"]["neff"]
        r = verify_target_d4_closure(gds_path, (n0w, n45w, n90w), wl_um=float(wl_s))
        broadband[wl_s] = r
        assert r["fid_1x_vs_DFT16"] >= (0.9990 if wl_s == "1.55" else 0.9900), (wl_s, r)
        print(f"TARGET-D4 BROADBAND wl={wl_s}um: 1x={r['fid_1x_vs_DFT16']:.6f} 2x={r['fid_2x_vs_DFT16_sq']:.6f}", flush=True)

    out_json = os.path.join(args.out_dir, "target_d4_verification.json")
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump({
            "compile": comp,
            "drc_verdict": cs["verdict"],
            "drc_n_pass": cs["n_pass"],
            "drc_n_rules": cs["n_rules"],
            "drc_tl_overlap_um2": cs["rules"]["R8"]["overlap_area_um2"],
            "drc_r7_min_um": cs["rules"]["R7"].get("measured_min_um"),
            "drc_r8_min_um": cs["rules"]["R8"].get("measured_min_um"),
            "drc_r9_min_routing_um": cs["rules"]["R9"].get("measured_min_um_routing"),
            "drc_warnings": cs["warnings"],
            "planted_metal_drc_controls": drc_res["planted_metal_drc_controls"],
            "cross_solver_closure": evals,
            "broadband_closure": broadband,
        }, fh, indent=2)
    print(f"TARGET-D4 PASS wrote={out_json}")


if __name__ == "__main__":
    main()
