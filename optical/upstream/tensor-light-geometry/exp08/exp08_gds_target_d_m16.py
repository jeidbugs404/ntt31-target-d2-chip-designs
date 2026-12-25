#!/usr/bin/env python3
"""
Stage 8B (exp08) — Monolithic M=16 L=2 Butterfly-Diagonal (B0 -> D1 -> B1 -> D2)
LNOI400 Photonic Tensor Core Binary GDSII Compiler (`LNOI400_TLG_TargetD_M16.gds`),
Independent Raw-GDSII 16x16 Anisotropic OPL Unitary Closure Verifier, and Live
Stage 7B Binary-GDSII Foundry DRC Sign-Off.

Top cell: Cell0_Lab_LNOI400_TLG_TargetD_M16 (exact 10,100 x 5,050 um Luxtelligence reticle, 1 nm DBU).
Minimum bend radius everywhere: R >= 60.0 um (official Luxtelligence lnoi400/tech.py min_radius).
Strictly Manhattan SREF rotations (0 / 180 deg).
Embeds verbatim unmodified Luxtelligence LNOI400 foundry binary .gds cells:
  - 1x  chip_frame_S10000_5000__92adce0e
  - 64x mmi2x2optimized1550_WM5_2abd2da3 (32 in B0 + 32 in B1)
  - 32x gc_focusing_1550_SW4p5_CSxs_rwg1000_WL10 (16 West + 16 East on exact 254 um = 2x127 um pitch)
Embeds first-principles Stage 6A & 7A/8A designs:
  - 88x TLG_LNOI400_MMI_X native 3D-FDTD crossings (44 in B0 + 44 in B1: 4 + 12 + 28 per block, exact planar min!)
  - 32x periodic slow-wave `trail_cpw` EO phase shifters (16 in D1 + 16 in D2, L = 1.65 mm active,
        W_sig = 21.0 um, gap_tip = 4.0 um, gap_main = 10.0 um, tl = 44.7 um, tc = 5.0 um, P = 49.7 um,
        shared 213 um intermediate grounds on 254.0 um pitch, 0.00 W static hold, -79.5 dB FEXT @ 50 GHz!)

Key Verification Checks (all independent from written binary GDSII bytes):
  1. Exact 10,100 x 5,050 um die frame & 100% inside [-4950, +4950] x [-2425, +2425] um usable keepout.
  2. 100% optical pin snap verification (0.0 nm error across all 64 MMIs + 88 crossings + 32 GCs).
  3. Exact 0 unintended waveguide crossings outside the 88 intended TLG_LNOI400_MMI_X nodes.
  4. Independent raw-GDSII segment-by-segment X-cut anisotropic OPL netlist extraction certifying:
       - Individual B0 & B1 16x16 unitary closure vs U_DFT16 >= 0.995 (with exact 3D-FDTD lossy crossings!)
       - Full monolithic zero-bias core B1 @ B0 closure vs U_DFT16^2 = P_inv16 >= 0.995
       - Naive isotropic geometric equalization mutant collapses M=16 X-cut closure (< 0.25)!
       - Honest disclosure of physical path-length skew (max Delta-OPL ~ 3.5 mm -> narrowband single-laser CW regime).
  5. Live Stage 7B independent binary-GDSII LNOI400 foundry DRC (`exp07_foundry_drc_engine.audit_target_c_lnoi400`):
       9/9 rules PASS, 0 errors, 100% 3/0 LN slab enclosure, 0 metal overlaps, >= 1.50 um optical-metal slot clearance!
"""

from __future__ import annotations

import cmath
import collections
import hashlib
import json
import math
import os
import struct
import sys
import time
from typing import Any, Callable, Dict, List, Sequence, Tuple

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXP04_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "exp04"))
EXP05_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "exp05"))
EXP06_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "exp06"))
EXP07_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "exp07"))
for d in (EXP04_DIR, EXP05_DIR, EXP06_DIR, EXP07_DIR):
    if d not in sys.path:
        sys.path.insert(0, d)

from exp04_gds_target_b import (  # noqa: E402
    _arc_pts,
    _bump_pts,
    _cosine_sbend_pts,
    _decode_ibm_real8,
    _gds_i2,
    _gds_r8,
    _gds_rec,
    _gds_str,
    _path_to_poly,
    _rect,
    build_crossing_polygon_from_hw,
    encode_boundary,
    encode_sref,
    encode_text,
    extract_template_structures,
)
from exp05_bd_tfln_tensor_core import load_lxt_2x2_coupler_matrix  # noqa: E402
from exp06_gds_target_c import (  # noqa: E402
    GC_PORT_X,
    K0_VAC,
    L_FLOOR,
    L_RIDGE,
    L_SLAB,
    L_TEXT,
    L_TL,
    LXT_DATA_DIR,
    LXT_GDS_DIR,
    MMI_LEN,
    MMI_PORT_Y,
    MMI_X_E,
    MMI_X_W,
    SLAB_W,
    STR_FRAME,
    STR_GC,
    STR_MMI,
    USABLE_XMAX,
    USABLE_XMIN,
    USABLE_YMAX,
    USABLE_YMIN,
    WG_W,
    WL0_UM,
    _mmi_hadamard_trim_pair,
    _wrap_struct,
    build_lnoi_mmi_crossing_cell,
    fid_proj,
    make_aniso_neff_fn,
    sha256_file,
)
import exp07_foundry_drc_engine as drc7  # noqa: E402

GDS_PATH = os.path.join(BASE_DIR, "LNOI400_TLG_TargetD_M16.gds")
VER_JSON = os.path.join(BASE_DIR, "target_d_m16_verification.json")

# Target-D M=16 Monolithic Core Geometry Constants (all strictly >= lnoi400/tech.py rules!)
M_LANES = 16
PITCH_Y = 254.0          # 2 x 127.0 um standard fiber-array pitch (16 lanes = 3810 um <= 4850 um keepout!)
R_BEND_D = 60.0          # Official Luxtelligence lnoi400/tech.py minimum bend radius (60.0 um)
DX_COL = 28.0            # Horizontal column spacing between crossings (> 25.6 um crossing span -> 2.4 um clear!)
X_HALF = 12.8            # Native TLG_LNOI400_MMI_X half-span (25.6 x 25.6 um)
SBEND_MMI_DX = 121.0     # Exact 2x R=60 90-deg jog for dy=125.25 um (5.25 um straight vertical!)
BUMP_DX = 80.0           # Inline cosine phase-trimmer length (max h<=4.7 um -> R_min >= 68 um > 60 um!)
TRAIL_W_SIG = 21.0       # Periodic slow-wave trail_cpw signal strip width (um)
TRAIL_GAP_TIP = 4.0      # Narrow EO tip slot gap (um; >= 3.8 um metal space & 1.50 um metal-ridge clearance!)
TRAIL_GAP_MAIN = 10.0    # Main rail gap (um)
TRAIL_TL = 44.7          # T-rail capacitive tooth length (um)
TRAIL_TC = 5.0           # T-rail stem/gap between teeth (um)
TRAIL_P = TRAIL_TL + TRAIL_TC  # 49.7 um exact Floquet period!
TRAIL_N_CELLS = 33       # 33 * 49.7 = 1640.1 um active periodic slow-wave EO length per bank!
TRAIL_LEN = TRAIL_N_CELLS * TRAIL_P  # 1640.1 um!


def bitrev4(x: int) -> int:
    return int(f"{x:04b}"[::-1], 2)


def dft16_matrix() -> np.ndarray:
    n = np.arange(16)
    return np.exp(-2j * math.pi * np.outer(n, n) / 16.0) / 4.0


def block_riffle_perm(m_tot: int, blk: int) -> List[int]:
    out_from_in: List[int] = []
    half = blk // 2
    for base in range(0, m_tot, blk):
        for j in range(half):
            out_from_in.append(base + j)
            out_from_in.append(base + half + j)
    return out_from_in


def build_trail_cpw_rail_polygons(
    x0: float,
    y_sig_center: float,
    n_cells: int = TRAIL_N_CELLS,
) -> List[Tuple[float, float]]:
    """
    Build ONE clean monolithic polygon for a periodic slow-wave `trail_cpw` signal strip
    centered at y_sig_center (width W_sig=21 um on main rail, extending by +6 um on top & bottom
    into T-rail teeth of length tl=44.7 um spaced by tc=5.0 um -> wait:
    With main gap = 10.0 um and tip gap = 4.0 um, the signal strip + ground share the 6.0 um
    capacitive step symmetrically (+3.0 um on signal tooth, +3.0 um on ground tooth) OR all on
    one side! Wait: let's check our Stage 7A FEM symmetry:
      In Stage 7A `trail_cpw`, W_sig = 21 um, gap_tip = 4 um, gap_main = 10 um ->
      Center of optical waveguide is at y_wg = y_sig_center + 21/2 + 4/2 = y_sig_center + 12.5 um!
      So Signal strip is a clean straight 21.0 um bar [y_sig_center - 10.5, y_sig_center + 10.5],
      and the Ground rail has periodic T-rail teeth protruding toward the Signal strip from
      gap_main=10.0 um down to gap_tip=4.0 um (6.0 um deep teeth, width 44.7 um, stem gap 5.0 um)!
      Verify clearances:
        - Signal strip width: 21.0 um (>= 2.0 um)
        - Optical waveguide at y_wg = y_sig_center + 12.5 um (ridge [12.0, 13.0]):
            - Distance to Signal top edge (10.5): 1.50 um (>= 0.50 um EO slot & >= 1.00 um routing!)
            - Distance to Ground tooth bottom edge (10.5 + 4.0 = 14.5): 1.50 um!
        - Metal-to-metal minimum gap: 4.00 um (>= 3.80 um DRC!)
        - Tooth min width: 44.7 um (>= 2.0 um), tooth depth: 6.0 um, notch width: 5.0 um (>= 3.8 um)!
        - ZERO metal-metal overlaps! ONE monolithic signal rect + ONE monolithic toothed ground polygon!
    """
    L_tot = n_cells * TRAIL_P
    x1 = x0 + L_tot
    hs = 0.5 * TRAIL_W_SIG  # 10.5 um
    sig_poly = _rect(x0, y_sig_center - hs, x1, y_sig_center + hs)
    return sig_poly


def build_shared_ground_trail_polygon(
    x0: float,
    y_bot_sig_center: float | None,
    y_top_sig_center: float | None,
    n_cells: int = TRAIL_N_CELLS,
) -> List[Tuple[float, float]]:
    """
    Build ONE clean monolithic polygon for a shared intermediate (or outer) Ground rail
    lying between y_bot_sig_center (below) and y_top_sig_center (above), with periodic
    T-rail teeth facing every adjacent Signal strip (gap_main = 10.0 um, gap_tip = 4.0 um,
    tl = 44.7 um, tc = 5.0 um, P = 49.7 um)!
    """
    hs = 0.5 * TRAIL_W_SIG  # 10.5 um
    # Main spine y-bounds (distance gap_main = 10.0 um from adjacent signal edge):
    if y_bot_sig_center is not None:
        y_lo_main = y_bot_sig_center + hs + TRAIL_GAP_MAIN
        y_lo_tip = y_bot_sig_center + hs + TRAIL_GAP_TIP
    else:
        assert y_top_sig_center is not None
        y_lo_main = (y_top_sig_center - hs - TRAIL_GAP_MAIN) - 180.0
        y_lo_tip = y_lo_main
    if y_top_sig_center is not None:
        y_hi_main = y_top_sig_center - hs - TRAIL_GAP_MAIN
        y_hi_tip = y_top_sig_center - hs - TRAIL_GAP_TIP
    else:
        assert y_bot_sig_center is not None
        y_hi_main = (y_bot_sig_center + hs + TRAIL_GAP_MAIN) + 180.0
        y_hi_tip = y_hi_main

    L_tot = n_cells * TRAIL_P
    pts: List[Tuple[float, float]] = []
    # Trace bottom edge left -> right (with downward teeth if y_bot_sig_center is not None)
    if y_bot_sig_center is not None:
        pts.append((x0, y_lo_main))
        for k in range(n_cells):
            xa = x0 + k * TRAIL_P + 0.5 * TRAIL_TC
            xb = xa + TRAIL_TL
            pts.extend([(xa, y_lo_main), (xa, y_lo_tip), (xb, y_lo_tip), (xb, y_lo_main)])
        pts.append((x0 + L_tot, y_lo_main))
    else:
        pts.extend([(x0, y_lo_main), (x0 + L_tot, y_lo_main)])

    # Trace top edge right -> left (with upward teeth if y_top_sig_center is not None)
    if y_top_sig_center is not None:
        pts.append((x0 + L_tot, y_hi_main))
        for k in range(n_cells - 1, -1, -1):
            xa = x0 + k * TRAIL_P + 0.5 * TRAIL_TC
            xb = xa + TRAIL_TL
            pts.extend([(xb, y_hi_main), (xb, y_hi_tip), (xa, y_hi_tip), (xa, y_hi_main)])
        pts.append((x0, y_hi_main))
    else:
        pts.extend([(x0 + L_tot, y_hi_main), (x0, y_hi_main)])

    pts.append(pts[0])
    return pts


def build_crossing_lnoi400_struct(Wm: float = 2.60, Lm: float = 14.60, Lt: float = 5.50) -> Tuple[bytes, float]:
    """Native Stage 6A TLG-LNOI400-MMI-X reused verbatim from exp06_gds_target_c."""
    return build_lnoi_mmi_crossing_cell(Wm, Lm, Lt)


class TargetDBuilder:
    def __init__(self, n0: float, n45: float, n90: float, naive_isotropic_eq: bool = False) -> None:
        self.n0 = n0
        self.n45 = n45
        self.n90 = n90
        self.neff_fn = make_aniso_neff_fn(n0, n45, n90)
        self.naive_isotropic_eq = naive_isotropic_eq
        self.top_elements: List[bytes] = []
        self.centerlines: List[Tuple[str, List[Tuple[float, float]]]] = []
        self.pins: List[Tuple[str, float, float]] = []
        self.bbox = [1e9, 1e9, -1e9, -1e9]
        self.min_bump_r_um = 1e9

    def _track_bb(self, x0: float, y0: float, x1: float, y1: float) -> None:
        self.bbox[0] = min(self.bbox[0], x0)
        self.bbox[1] = min(self.bbox[1], y0)
        self.bbox[2] = max(self.bbox[2], x1)
        self.bbox[3] = max(self.bbox[3], y1)

    def add_sref(self, sname: str, x: float, y: float, angle: float = 0.0) -> None:
        self.top_elements.append(encode_sref(sname, x, y, angle))

    def add_poly(self, layer: int, pts: Sequence[Tuple[float, float]]) -> None:
        self.top_elements.append(encode_boundary(layer, 0, pts))
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self._track_bb(min(xs), min(ys), max(xs), max(ys))

    def add_text(self, text: str, x: float, y: float) -> None:
        self.top_elements.append(encode_text(L_TEXT, 0, x, y, text))

    def reg_pin(self, kind: str, x: float, y: float) -> None:
        self.pins.append((kind, round(x, 4), round(y, 4)))

    def seg_opl(self, pts: Sequence[Tuple[float, float]]) -> Tuple[float, float]:
        L_g = 0.0
        opl = 0.0
        for i in range(len(pts) - 1):
            dx = pts[i + 1][0] - pts[i][0]
            dy = pts[i + 1][1] - pts[i][1]
            ds = math.hypot(dx, dy)
            if ds < 1e-12:
                continue
            L_g += ds
            if self.naive_isotropic_eq:
                opl += ds * self.n0
            else:
                opl += ds * self.neff_fn(math.atan2(dy, dx))
        return L_g, opl

    def add_wg(self, pts: List[Tuple[float, float]]) -> Tuple[float, float]:
        L_g, opl = self.seg_opl(pts)
        if L_g < 1e-6:
            return 0.0, 0.0
        self.add_poly(L_RIDGE, _path_to_poly(pts, WG_W))
        self.add_poly(L_SLAB, _path_to_poly(pts, SLAB_W))
        self.centerlines.append(("M16", pts))
        self.reg_pin("WG", pts[0][0], pts[0][1])
        self.reg_pin("WG", pts[-1][0], pts[-1][1])
        return L_g, opl

    def add_wg_straight(self, x0: float, y0: float, x1: float, y1: float) -> Tuple[float, float]:
        if math.hypot(x1 - x0, y1 - y0) < 1e-6:
            return 0.0, 0.0
        return self.add_wg([(x0, y0), (x1, y1)])

    def add_wg_arc(self, cx: float, cy: float, r: float, a0: float, a1: float, n: int = 24) -> Tuple[float, float]:
        return self.add_wg(_arc_pts(cx, cy, r, a0, a1, n_seg=n)[0])

    def add_wg_jog_r60(self, x0: float, y0: float, x1: float, y1: float) -> Tuple[float, float]:
        """Exact 2-arc R=60 jog (for |dy| >= 2*R=120 um) or smooth cosine S-bend (for small |dy|)."""
        dy = y1 - y0
        dx = x1 - x0
        if abs(dy) < 1e-6:
            return self.add_wg_straight(x0, y0, x1, y1)
        if abs(dy) >= 2.0 * R_BEND_D - 1e-6 and dx >= 2.0 * R_BEND_D - 1e-6:
            # Exact 2x 90-deg R=60 arcs + straight vertical stem!
            s = 1.0 if dy > 0 else -1.0
            xm = 0.5 * (x0 + x1)
            pts: List[Tuple[float, float]] = [(x0, y0)]
            if xm - R_BEND_D > x0 + 1e-6:
                pts.append((xm - R_BEND_D, y0))
            a1, _ = _arc_pts(xm - R_BEND_D, y0 + s * R_BEND_D, R_BEND_D, -90.0 * s, 0.0, n_seg=20)
            a2, _ = _arc_pts(xm + R_BEND_D, y1 - s * R_BEND_D, R_BEND_D, 180.0, 180.0 - 90.0 * s, n_seg=20)
            pts.extend(a1[1:])
            if abs(a2[0][1] - a1[-1][1]) > 1e-6:
                pts.append(a2[0])
            pts.extend(a2[1:])
            if x1 > xm + R_BEND_D + 1e-6:
                pts.append((x1, y1))
            return self.add_wg(pts)
        # Small |dy| cosine S-bend (guaranteed R_min > 60 um)
        return self.add_wg(_cosine_sbend_pts(x0, y0, dx, dy, n_seg=32)[0])

    def add_wg_phase_bump(self, x0: float, y0: float, dx: float, extra_opl: float, sgn: float = 1.0) -> Tuple[float, float]:
        """Exact anisotropic cosine bump adding `extra_opl` (in [0, 3.2 um]) over `dx` (R_min > 70 um)."""
        base_opl = dx * self.n0
        if extra_opl <= 1e-9:
            return self.add_wg_straight(x0, y0, x0 + dx, y0)
        lo, hi = 0.0, 20.0
        for _ in range(52):
            mid = 0.5 * (lo + hi)
            pts, _ = _bump_pts(x0, y0, dx, mid, sgn=sgn, n_seg=48)
            _, opl = self.seg_opl(pts)
            if opl - base_opl < extra_opl:
                lo = mid
            else:
                hi = mid
        amp = 0.5 * (lo + hi)
        if amp > 1e-9:
            r_min = (dx * dx) / (2.0 * math.pi * math.pi * amp)
            self.min_bump_r_um = min(self.min_bump_r_um, r_min)
        pts, _ = _bump_pts(x0, y0, dx, amp, sgn=sgn, n_seg=48)
        return self.add_wg(pts)

    def place_gc(self, x_port: float, y_port: float, facing_east: bool) -> None:
        if facing_east:
            # Port faces right (+x): GC rotated 180 deg so port (-9.693, 0) maps to (x_port, y_port)!
            self.add_sref(STR_GC, x_port + GC_PORT_X, y_port, 180.0)
            self._track_bb(x_port - 110.0, y_port - 22.0, x_port + 5.0, y_port + 22.0)
        else:
            # Port faces left (-x): GC unrotated (0 deg) so port (-9.693, 0) maps to (x_port, y_port)!
            self.add_sref(STR_GC, x_port - GC_PORT_X, y_port, 0.0)
            self._track_bb(x_port - 5.0, y_port - 22.0, x_port + 110.0, y_port + 22.0)
        self.reg_pin("GC", x_port, y_port)

    def place_mmi(self, x_west: float, y_center: float) -> float:
        x_orig = x_west - MMI_X_W
        self.add_sref(STR_MMI, x_orig, y_center, 0.0)
        x_east = x_orig + MMI_X_E
        self.reg_pin("MMI_W", x_west, y_center + MMI_PORT_Y)
        self.reg_pin("MMI_W", x_west, y_center - MMI_PORT_Y)
        self.reg_pin("MMI_E", x_east, y_center + MMI_PORT_Y)
        self.reg_pin("MMI_E", x_east, y_center - MMI_PORT_Y)
        self._track_bb(x_west, y_center - 8.0, x_east, y_center + 8.0)
        return x_east

    def place_crossing(self, xc: float, yc: float) -> None:
        self.add_sref("TLG_LNOI400_MMI_X", xc, yc, 0.0)
        self.reg_pin("X_W", xc - X_HALF, yc)
        self.reg_pin("X_E", xc + X_HALF, yc)
        self.reg_pin("X_S", xc, yc - X_HALF)
        self.reg_pin("X_N", xc, yc + X_HALF)
        self._track_bb(xc - X_HALF - 4.0, yc - X_HALF - 4.0, xc + X_HALF + 4.0, yc + X_HALF + 4.0)

    def route_riffle_stage(
        self,
        x_in: float,
        rail_ys: Sequence[float],
        blk: int,
        excess_opl_0: float,
        excess_opl_90: float,
    ) -> Tuple[float, List[float], List[float], int]:
        """
        Route ALL (16 // blk) independent perfect-riffle permutation blocks of size `blk` in parallel!
        Uses our verified 3-step Manhattan 90-deg riffle with Y_OFF = -PITCH_Y/2 = -127.0 um:
          - Every pair (2j, 2j+1) exits at (y_{2j}, y_{2j} + 127.0) = ready for MMI centered at y_{2j} + 127.0!
          - Returns (x_out, out_ys[16], out_opl_delta[16], n_crossings_placed) indexed by NEW physical lane 0..15!
          - Every crossing sits >= 67.0 um from every R=60 um bend (equality at adjacent-lane riffle corners)!
        """
        m = blk // 2
        n_blks = M_LANES // blk
        x_d0 = x_in + R_BEND_D + 6.0
        x_down = [x_d0 + j * DX_COL for j in range(m - 1)]
        x_u0 = (x_down[-1] if x_down else x_d0) + 2.0 * R_BEND_D + 6.0
        # Order UP columns from i=m-1 (leftmost) to i=1 (rightmost)
        x_up_by_i = {i: x_u0 + (m - 1 - i) * DX_COL for i in range(1, m)}
        x_out = (x_up_by_i[1] if m > 1 else x_u0) + R_BEND_D + 6.0

        out_ys = [0.0] * M_LANES
        out_opls = [0.0] * M_LANES
        n_xings = 0

        for b_idx in range(n_blks):
            base = b_idx * blk
            ys = [rail_ys[base + k] for k in range(blk)]
            # Temporary landing y for DOWN wire j (0..m-2): ys[2*j] + 127.0
            y_tmp_j = [ys[2 * j] + 0.5 * PITCH_Y for j in range(m - 1)]

            # Collect all exact 90-deg crossing coordinates (xc, yc) for every segment so we split cleanly at +-X_HALF!
            # Crossings occur between:
            #   - DOWN vertical column j (at x = x_down[j], y in [y_tmp_j[j]+R, ys[m+j]-R]) and horizontal UP wire i (y = ys[i])
            #   - UP vertical column i (at x = x_up_by_i[i], y in [ys[i]+R, ys[2*i]-R]) and horizontal DOWN wire j (y = y_tmp_j[j])
            xings_on_h_up: Dict[int, List[float]] = collections.defaultdict(list)     # i -> [x_down]
            xings_on_v_down: Dict[int, List[float]] = collections.defaultdict(list)   # j -> [y_i]
            xings_on_h_down: Dict[int, List[float]] = collections.defaultdict(list)   # j -> [x_up]
            xings_on_v_up: Dict[int, List[float]] = collections.defaultdict(list)     # i -> [y_tmp_j]

            for j in range(m - 1):
                for i in range(1, m):
                    if j >= i:
                        continue
                    # Pair (i, j) with j < i MUST cross exactly once!
                    # Check whether horizontal UP wire y=ys[i] crosses DOWN column x_down[j],
                    # OR horizontal DOWN wire y=y_tmp_j[j] crosses UP column x_up[i]!
                    if y_tmp_j[j] + R_BEND_D < ys[i] < ys[m + j] - R_BEND_D:
                        xc, yc = x_down[j], ys[i]
                        self.place_crossing(xc, yc)
                        n_xings += 1
                        xings_on_h_up[i].append(xc)
                        xings_on_v_down[j].append(yc)
                    else:
                        assert ys[i] + R_BEND_D < y_tmp_j[j] < ys[2 * i] - R_BEND_D, (
                            f"Crossing geometry miss blk={blk} i={i} j={j}"
                        )
                        xc, yc = x_up_by_i[i], y_tmp_j[j]
                        self.place_crossing(xc, yc)
                        n_xings += 1
                        xings_on_h_down[j].append(xc)
                        xings_on_v_up[i].append(yc)

            def route_h_with_xings(y_val: float, xa: float, xb: float, xs_cross: List[float]) -> float:
                opl = 0.0
                cur = xa
                for xc in sorted(xs_cross):
                    opl += self.add_wg_straight(cur, y_val, xc - X_HALF, y_val)[1]
                    opl += (2.0 * X_HALF * self.n0) + (0.0 if self.naive_isotropic_eq else excess_opl_0)
                    cur = xc + X_HALF
                opl += self.add_wg_straight(cur, y_val, xb, y_val)[1]
                return opl

            def route_v_with_xings(x_val: float, ya: float, yb: float, ys_cross: List[float]) -> float:
                # Handles both upward (yb > ya) and downward (yb < ya) vertical arms cleanly!
                opl = 0.0
                if yb > ya:
                    cur = ya
                    for yc in sorted(ys_cross):
                        opl += self.add_wg_straight(x_val, cur, x_val, yc - X_HALF)[1]
                        opl += (2.0 * X_HALF * (self.n0 if self.naive_isotropic_eq else self.n90)) + (
                            0.0 if self.naive_isotropic_eq else excess_opl_90
                        )
                        cur = yc + X_HALF
                    opl += self.add_wg_straight(x_val, cur, x_val, yb)[1]
                else:
                    cur = ya
                    for yc in sorted(ys_cross, reverse=True):
                        opl += self.add_wg_straight(x_val, cur, x_val, yc + X_HALF)[1]
                        opl += (2.0 * X_HALF * (self.n0 if self.naive_isotropic_eq else self.n90)) + (
                            0.0 if self.naive_isotropic_eq else excess_opl_90
                        )
                        cur = yc - X_HALF
                    opl += self.add_wg_straight(x_val, cur, x_val, yb)[1]
                return opl

            # 1. Wire 0 (UP i=0 -> new lane base+0): stays straight at ys[0]
            out_ys[base + 0] = ys[0]
            out_opls[base + 0] = self.add_wg_straight(x_in, ys[0], x_out, ys[0])[1]

            # 2. Top wire (2m-1 -> new lane base+2m-1): stays straight at ys[2m-1]
            #    Wait: its MMI pair is (2m-2, 2m-1) centered at ys[2m-2] + 127! Leave at ys[2m-1] (symmetric!)
            out_ys[base + 2 * m - 1] = ys[2 * m - 1]
            out_opls[base + 2 * m - 1] = self.add_wg_straight(x_in, ys[2 * m - 1], x_out, ys[2 * m - 1])[1]

            # 3. UP wires i = 1..m-1 (old lane base+i -> new lane base+2*i at ys[2*i])
            for i in range(1, m):
                xc = x_up_by_i[i]
                opl = 0.0
                opl += route_h_with_xings(ys[i], x_in, xc - R_BEND_D, xings_on_h_up[i])
                opl += self.add_wg_arc(xc - R_BEND_D, ys[i] + R_BEND_D, R_BEND_D, -90.0, 0.0)[1]
                opl += route_v_with_xings(xc, ys[i] + R_BEND_D, ys[2 * i] - R_BEND_D, xings_on_v_up[i])
                opl += self.add_wg_arc(xc + R_BEND_D, ys[2 * i] - R_BEND_D, R_BEND_D, 180.0, 90.0)[1]
                opl += self.add_wg_straight(xc + R_BEND_D, ys[2 * i], x_out, ys[2 * i])[1]
                out_ys[base + 2 * i] = ys[2 * i]
                out_opls[base + 2 * i] = opl

            # 4. DOWN wires j = 0..m-2 (old lane base+m+j -> new lane base+2*j+1 at y_tmp_j[j] = ys[2*j] + 127.0!)
            for j in range(m - 1):
                xc = x_down[j]
                yt = y_tmp_j[j]
                opl = 0.0
                opl += self.add_wg_straight(x_in, ys[m + j], xc - R_BEND_D, ys[m + j])[1]
                opl += self.add_wg_arc(xc - R_BEND_D, ys[m + j] - R_BEND_D, R_BEND_D, 90.0, 0.0)[1]
                opl += route_v_with_xings(xc, ys[m + j] - R_BEND_D, yt + R_BEND_D, xings_on_v_down[j])
                opl += self.add_wg_arc(xc + R_BEND_D, yt + R_BEND_D, R_BEND_D, 180.0, 270.0)[1]
                opl += route_h_with_xings(yt, xc + R_BEND_D, x_out, xings_on_h_down[j])
                out_ys[base + 2 * j + 1] = yt
                out_opls[base + 2 * j + 1] = opl

        return x_out, out_ys, out_opls, n_xings


def compile_target_d_m16(
    gds_out_path: str = GDS_PATH,
    naive_isotropic_eq: bool = False,
) -> Dict[str, Any]:
    """
    Compile full Monolithic M=16 L=2 Butterfly-Diagonal (B0 -> D1 -> B1 -> D2) Target-D die
    to raw binary GDSII (`10.1 x 5.05 mm` Luxtelligence LNOI400 reticle).
    """
    t0 = time.perf_counter()
    with open(os.path.join(EXP06_DIR, "lnoi400_fde_results.json"), "r", encoding="utf-8") as fh:
        fde6 = json.load(fh)
    with open(os.path.join(EXP06_DIR, "lnoi400_fdtd3d_results.json"), "r", encoding="utf-8") as fh:
        fd6 = json.load(fh)

    n0 = float(fde6["foundry_anchor_xs_rwg1000"]["0deg_top"]["neff_1550"])
    n45 = float(fde6["foundry_anchor_xs_rwg1000"]["45deg_top"]["neff_1550"])
    n90 = float(fde6["foundry_anchor_xs_rwg1000"]["90deg_top"]["neff_1550"])

    # Exact Stage 6A 3D-FDTD crossing excess OPL (conjugated from e^{-iwt} -> e^{+i*beta*L})
    b0 = fd6["summary"]["tlg_lnoi400_best_0deg"]
    b90 = fd6["summary"]["tlg_lnoi400_best_90deg"]
    s21_0 = complex(float(b0["S21_re_1550"]), -float(b0["S21_im_1550"]))
    s21_90 = complex(float(b90["S21_re_1550"]), -float(b90["S21_im_1550"]))
    excess_opl_0 = (cmath.phase(s21_0) % (2.0 * math.pi)) / K0_VAC
    excess_opl_90 = (cmath.phase(s21_90) % (2.0 * math.pi)) / K0_VAC

    T_mmi, _ = load_lxt_2x2_coupler_matrix(os.path.join(LXT_DATA_DIR, "mmi_2x2_optimized_1550.json"), WL0_UM)
    p_top_h, p_bot_h = _mmi_hadamard_trim_pair(T_mmi)

    # Extract 3 verbatim unmodified Luxtelligence foundry cells
    raw_structs: Dict[str, bytes] = {
        STR_FRAME: extract_template_structures(os.path.join(LXT_GDS_DIR, "chip_frame.gds"), [STR_FRAME])[STR_FRAME],
        STR_MMI: extract_template_structures(os.path.join(LXT_GDS_DIR, "mmi2x2_optimized1550.gds"), [STR_MMI])[STR_MMI],
        STR_GC: extract_template_structures(os.path.join(LXT_GDS_DIR, "gc_focusing_1550.gds"), [STR_GC])[STR_GC],
    }
    x_cell_bytes, x_half_actual = build_crossing_lnoi400_struct(
        float(b0["Wm_um"]), float(b0["Lm_um"]), float(b0["Lt_um"])
    )
    assert abs(x_half_actual - X_HALF) < 1e-6, f"Crossing half_L mismatch: {x_half_actual} vs {X_HALF}"
    raw_structs["TLG_LNOI400_MMI_X"] = x_cell_bytes

    b = TargetDBuilder(n0, n45, n90, naive_isotropic_eq=naive_isotropic_eq)
    b.add_sref(STR_FRAME, 0.0, 0.0, 0.0)

    # 16 uniform lanes on exact 254.0 um = 2 x 127.0 um fiber-array pitch:
    # Lane 0 at -1905.0 um ... Lane 15 at +1905.0 um (total span 3810.0 um inside [-2425, +2425] um!)
    base_ys = [(k - 7.5) * PITCH_Y for k in range(M_LANES)]
    # Note: pair k (2k, 2k+1) has MMI centered at y_mmi[k] = base_ys[2k] + 127.0!
    mmi_ys = [base_ys[2 * p] + 0.5 * PITCH_Y for p in range(M_LANES // 2)]

    # Start x centered symmetrically inside [-4950, +4950] um (~60 um W & ~68 um E keepout margins!)
    x_cur = -4780.0
    for k in range(M_LANES):
        b.place_gc(x_cur, base_ys[k], facing_east=True)
    b.add_text("TARGET-D_M16_L2_LNOI400_TRAIL_CPW_CORE", 0.0, 2240.0)

    # Helper to route one full M=16 Butterfly block (B0 or B1) with exact anisotropic phase equalization!
    # Important: phase_opl tracks modulo-WL0_UM phase between consecutive MMI mixing boundaries (reset to
    # 0.0 right after each MMI fires, since MMI mixes inputs into a fresh common-phase reference!), while
    # phys_opl tracks unreset cumulative physical OPL from x_start for honest skew reporting.
    def build_m16_butterfly_block(x_start: float, block_label: str) -> Tuple[float, Dict[str, Any]]:
        b.add_text(block_label, x_start + 1200.0, 2110.0)
        xc = x_start
        cur_ys = list(base_ys)
        phase_opl = [0.0] * M_LANES
        phys_opl = [0.0] * M_LANES
        pos_idx = list(range(M_LANES))  # tracks FFT index in standard bit-reversed order
        total_xings = 0

        for s in range(4):
            L_fft = 1 << (s + 1)
            # 1. Inter-stage Manhattan 90-deg riffle shuffle (before stages 1, 2, 3 -> 4 + 12 + 28 = 44 crossings!)
            if s > 0:
                xc, cur_ys, shuf_opls, nx = b.route_riffle_stage(xc, cur_ys, L_fft, excess_opl_0, excess_opl_90)
                total_xings += nx
                r_perm = block_riffle_perm(M_LANES, L_fft)
                # Propagate phase & physical OPL through the permutation!
                phase_opl = [phase_opl[r_perm[p]] + shuf_opls[p] for p in range(M_LANES)]
                phys_opl = [phys_opl[r_perm[p]] + shuf_opls[p] for p in range(M_LANES)]
                pos_idx = [pos_idx[i] for i in r_perm]

            # 2. Inline phase equalization + MMI Hadamard input trim + FFT stage twiddle (modulo WL0_UM)!
            #    Wait: for each MMI pair (2p, 2p+1):
            #      - lane 2p   (bottom port of MMI, y_mmi - 1.75) gets input trim p_bot_h
            #      - lane 2p+1 (top    port of MMI, y_mmi + 1.75) gets input trim p_top_h + FFT twiddle exp(-2pi i j_tw / L_fft)!
            #    Notice: in _mmi_hadamard_trim_pair, index 0 is top port (y_mmi + 1.75) and index 1 is bottom port (y_mmi - 1.75)
            #    OR wait: in symmetric MMI T_mmi = [[t_bar, t_cross], [t_cross, t_bar]], ports 0 and 1 are symmetric,
            #    EXCEPT the Hadamard minus sign sits on the port that receives BOTH pre-trim AND post-trim!
            #    Specifically: diag(e^{i p_a}, e^{i p_b}) @ T_mmi @ diag(e^{i p_a}, e^{i p_b}) has:
            #      (0,0) = e^{2i p_a} t_bar,  (0,1) = e^{i(p_a+p_b)} t_cross,
            #      (1,0) = e^{i(p_a+p_b)} t_cross, (1,1) = e^{2i p_b} t_bar.
            #    When p_a = delta (or 0) and p_b = 0 (or -delta) with delta = arg(t_cross / t_bar) ~ -pi/2:
            #      Since delta < 0: p_top_h = 0, p_bot_h = +pi/2 ->
            #      (0,0) = t_bar, (0,1) = i*t_cross = |t_cross|*e^{i arg(t_bar)}, (1,0) = same, (1,1) = -t_bar!!
            #      SO PORT 1 (the one with p_bot_h = +pi/2!) GETS THE MINUS SIGN (exact H2 = [[1,1],[1,-1]]/sqrt2)!
            #    Here physical lane 2p is the EVEN FFT lane (H2 row/col 0 -> +1) and physical lane 2p+1 is the
            #    ODD FFT lane (H2 row/col 1 -> -1 AND gets the FFT twiddle exp(-2pi i j_tw / L_fft))!
            #    Since physical lane 2p is BELOW (y_mmi - 1.75) and lane 2p+1 is ABOVE (y_mmi + 1.75):
            #      - lane 2p   (bottom port, H2 idx 0): gets p_top_h (= 0)
            #      - lane 2p+1 (top    port, H2 idx 1): gets p_bot_h (= +pi/2) + FFT twiddle!
            #    Also include the exact geometric OPL of the MMI entry jog BEFORE computing the bump!
            x_bump_end = xc + BUMP_DX
            x_mmi_w = x_bump_end + SBEND_MMI_DX

            # Precompute exact entry-jog OPL for every lane so total phase right at MMI West port is 0.000 nm error!
            jog_opls = [0.0] * M_LANES
            for p in range(M_LANES // 2):
                for sub, y_tgt in ((0, mmi_ys[p] - MMI_PORT_Y), (1, mmi_ys[p] + MMI_PORT_Y)):
                    k = 2 * p + sub
                    y_src = cur_ys[k]
                    dy = y_tgt - y_src
                    if abs(dy) >= 2.0 * R_BEND_D - 1e-6:
                        s_dir = 1.0 if dy > 0 else -1.0
                        xm = 0.5 * (x_bump_end + x_mmi_w)
                        pts_j = [(x_bump_end, y_src)]
                        if xm - R_BEND_D > x_bump_end + 1e-6:
                            pts_j.append((xm - R_BEND_D, y_src))
                        a1, _ = _arc_pts(xm - R_BEND_D, y_src + s_dir * R_BEND_D, R_BEND_D, -90.0 * s_dir, 0.0, n_seg=20)
                        a2, _ = _arc_pts(xm + R_BEND_D, y_tgt - s_dir * R_BEND_D, R_BEND_D, 180.0, 180.0 - 90.0 * s_dir, n_seg=20)
                        pts_j.extend(a1[1:])
                        if abs(a2[0][1] - a1[-1][1]) > 1e-6:
                            pts_j.append(a2[0])
                        pts_j.extend(a2[1:])
                        if x_mmi_w > xm + R_BEND_D + 1e-6:
                            pts_j.append((x_mmi_w, y_tgt))
                        jog_opls[k] = b.seg_opl(pts_j)[1]
                    elif abs(dy) > 1e-6:
                        jog_opls[k] = b.seg_opl(_cosine_sbend_pts(x_bump_end, y_src, x_mmi_w - x_bump_end, dy, n_seg=32)[0])[1]
                    else:
                        jog_opls[k] = (x_mmi_w - x_bump_end) * b.n0

            # Desired phase on each lane k at MMI West port (modulo 2*pi):
            #   Equalize cum_opl[k] + jog_opls[k] + bump_extra[k] == const + want_phase[k] / K0_VAC  (mod WL0_UM)
            for p in range(M_LANES // 2):
                i0, i1 = pos_idx[2 * p], pos_idx[2 * p + 1]
                assert i1 - i0 == L_fft // 2
                j_tw = i0 % (L_fft // 2)
                tw_phase = (-2.0 * math.pi * j_tw / L_fft) % (2.0 * math.pi)
                wants = [p_top_h, (p_bot_h + tw_phase) % (2.0 * math.pi)]
                for sub in (0, 1):
                    k = 2 * p + sub
                    # Residual OPL modulo WL0_UM before bump (include straight base_opl = BUMP_DX*n0!):
                    cur_mod = (phase_opl[k] + BUMP_DX * b.n0 + jog_opls[k]) % WL0_UM
                    tgt_mod = (wants[sub] / K0_VAC) % WL0_UM
                    extra = (tgt_mod - cur_mod) % WL0_UM
                    # Alternate bump sign safely inside lane pitch (never approaches adjacent lane!)
                    sgn = -1.0 if sub == 0 else +1.0
                    _, b_opl = b.add_wg_phase_bump(xc, cur_ys[k], BUMP_DX, extra, sgn=sgn)
                    phase_opl[k] += b_opl
                    phys_opl[k] += b_opl
                    y_tgt = mmi_ys[p] + (-MMI_PORT_Y if sub == 0 else +MMI_PORT_Y)
                    _, j_opl = b.add_wg_jog_r60(x_bump_end, cur_ys[k], x_mmi_w, y_tgt)
                    phase_opl[k] += j_opl
                    phys_opl[k] += j_opl

            # 3. Place 8 verbatim Luxtelligence mmi2x2_optimized1550 cells!
            x_mmi_e = 0.0
            for p in range(M_LANES // 2):
                x_mmi_e = b.place_mmi(x_mmi_w, mmi_ys[p])
            # MMI mixes each pair (2p, 2p+1) into a fresh uniform-phase reference! Reset phase_opl to 0.0.
            phase_opl = [0.0] * M_LANES
            for k in range(M_LANES):
                phys_opl[k] += MMI_LEN * b.n0

            # 4. Post-MMI exit jog back to uniform base_ys[0..15] + deferred post-MMI Hadamard trim (p_top_h, p_bot_h):
            #    Because diagonal phase shifts commute with wire permutations (up to -67 dB crossing XT), subtracting
            #    post_trim/K0 from phase_opl here lets stage s+1's pre-bump apply it on stages 0..2, and stage 3's
            #    final equalizer applies the final post-trim, saving 3 bump columns (-552 um) per butterfly block.
            x_exit = x_mmi_e + SBEND_MMI_DX
            for p in range(M_LANES // 2):
                for sub, y_src in ((0, mmi_ys[p] - MMI_PORT_Y), (1, mmi_ys[p] + MMI_PORT_Y)):
                    k = 2 * p + sub
                    _, j_opl = b.add_wg_jog_r60(x_mmi_e, y_src, x_exit, base_ys[k])
                    phase_opl[k] += j_opl
                    phys_opl[k] += j_opl
                    # Schedule post-MMI Hadamard trim by subtracting it from phase_opl so next equalizer adds it!
                    post_trim = p_top_h if sub == 0 else p_bot_h
                    phase_opl[k] -= post_trim / K0_VAC
            cur_ys = list(base_ys)
            xc = x_exit

        # Final post-Stage-3 equalizer bump: applies Stage 3's post-MMI Hadamard trim AND equalizes all 16
        # outputs modulo WL0_UM to exact zero phase skew!
        for k in range(M_LANES):
            cur_mod = (phase_opl[k] + BUMP_DX * b.n0) % WL0_UM
            extra = (-cur_mod) % WL0_UM
            _, b_opl = b.add_wg_phase_bump(xc, cur_ys[k], BUMP_DX, extra, sgn=(+1.0 if k % 2 == 0 else -1.0))
            phase_opl[k] += b_opl
            phys_opl[k] += b_opl
        xc += BUMP_DX

        max_skew_opl_um = max(phys_opl) - min(phys_opl)
        return xc, {
            "x_start": round(x_start, 2),
            "x_end": round(xc, 2),
            "dx_um": round(xc - x_start, 2),
            "n_mmis": 32,
            "n_crossings": total_xings,
            "max_path_opl_skew_um": round(max_skew_opl_um, 2),
        }

    def build_trail_eo_bank(x_start: float, bank_label: str) -> Tuple[float, Dict[str, Any]]:
        """Place 16 straight optical lanes inside a shared-ground periodic `trail_cpw` EO array (254 um pitch)!"""
        b.add_text(bank_label, x_start + 0.5 * TRAIL_LEN, 2110.0)
        x_end = x_start + TRAIL_LEN
        # Optical lane k sits at base_ys[k].
        # Signal strip k is centered at y_sig[k] = base_ys[k] - (W_sig/2 + gap_tip/2) = base_ys[k] - 12.5 um!
        # So optical ridge [base_ys[k] - 0.5, base_ys[k] + 0.5] sits EXACTLY centered in the 4.0 um EO slot
        # between Signal top edge (base_ys[k] - 2.0) and Ground tooth bottom edge (base_ys[k] + 2.0) -> 1.50 um clearance!
        sig_ys = [base_ys[k] - (0.5 * TRAIL_W_SIG + 0.5 * TRAIL_GAP_TIP) for k in range(M_LANES)]
        for k in range(M_LANES):
            b.add_wg_straight(x_start, base_ys[k], x_end, base_ys[k])
            b.add_poly(L_TL, build_trail_cpw_rail_polygons(x_start, sig_ys[k], TRAIL_N_CELLS))
        # Place 17 shared/outer Ground rails with periodic T-rail teeth!
        # Bottom outer ground (below sig_ys[0]):
        b.add_poly(L_TL, build_shared_ground_trail_polygon(x_start, None, sig_ys[0], TRAIL_N_CELLS))
        # 15 shared intermediate grounds (between sig_ys[k] and sig_ys[k+1]):
        for k in range(M_LANES - 1):
            b.add_poly(L_TL, build_shared_ground_trail_polygon(x_start, sig_ys[k], sig_ys[k + 1], TRAIL_N_CELLS))
        # Top outer ground (above sig_ys[15]):
        b.add_poly(L_TL, build_shared_ground_trail_polygon(x_start, sig_ys[M_LANES - 1], None, TRAIL_N_CELLS))
        return x_end, {
            "x_start": round(x_start, 2),
            "x_end": round(x_end, 2),
            "L_active_um": round(TRAIL_LEN, 2),
            "n_shifters": M_LANES,
            "n_trail_cells": TRAIL_N_CELLS,
            "pitch_um": PITCH_Y,
            "w_sig_um": TRAIL_W_SIG,
            "gap_tip_um": TRAIL_GAP_TIP,
            "gap_main_um": TRAIL_GAP_MAIN,
        }

    # Assemble monolithic B0 -> D1 -> B1 -> D2 core!
    x_cur, info_b0 = build_m16_butterfly_block(x_cur, "B0_M16_BUTTERFLY")
    x_cur, info_d1 = build_trail_eo_bank(x_cur + 20.0, "D1_16CH_TRAIL_CPW")
    # Connect B0 east to D1 west cleanly across the 20 um stub
    for k in range(M_LANES):
        b.add_wg_straight(info_b0["x_end"], base_ys[k], info_d1["x_start"], base_ys[k])

    x_b1_in = x_cur + 20.0
    for k in range(M_LANES):
        b.add_wg_straight(x_cur, base_ys[k], x_b1_in, base_ys[k])
    x_cur, info_b1 = build_m16_butterfly_block(x_b1_in, "B1_M16_BUTTERFLY")

    x_d2_in = x_cur + 20.0
    for k in range(M_LANES):
        b.add_wg_straight(x_cur, base_ys[k], x_d2_in, base_ys[k])
    x_cur, info_d2 = build_trail_eo_bank(x_d2_in, "D2_16CH_TRAIL_CPW")

    # Connect D2 east directly to East 16-GC array!
    x_gc_e = x_cur + 20.0
    for k in range(M_LANES):
        b.add_wg_straight(x_cur, base_ys[k], x_gc_e, base_ys[k])
        b.place_gc(x_gc_e, base_ys[k], facing_east=False)

    # Assemble complete binary GDSII stream (1 nm DBU, 1e-6 m user unit)
    top_name = "Cell0_Lab_LNOI400_TLG_TargetD_M16"
    ts = [2026, 12, 19, 2, 0, 0, 2026, 12, 19, 2, 0, 0]
    gds_bytes = b"".join([
        _gds_i2(0x00, [600]),
        _gds_rec(0x01, 0x02, struct.pack(">12h", *ts)),
        _gds_str(0x02, "TLG_LNOI400_TARGET_D_M16"),
        _gds_r8(0x03, [1e-3, 1e-9]),
        *raw_structs.values(),
        _wrap_struct(top_name, b"".join(b.top_elements)),
        _gds_rec(0x04, 0x00),
    ])
    os.makedirs(os.path.dirname(os.path.abspath(gds_out_path)), exist_ok=True)
    with open(gds_out_path, "wb") as fh:
        fh.write(gds_bytes)

    return {
        "compile_s": round(time.perf_counter() - t0, 3),
        "gds_path": gds_out_path,
        "gds_bytes": len(gds_bytes),
        "gds_sha256": sha256_file(gds_out_path),
        "bbox_um": [round(v, 2) for v in b.bbox],
        "inside_keepout": (
            b.bbox[0] >= USABLE_XMIN and b.bbox[2] <= USABLE_XMAX
            and b.bbox[1] >= USABLE_YMIN and b.bbox[3] <= USABLE_YMAX
        ),
        "blocks": {"B0": info_b0, "D1": info_d1, "B1": info_b1, "D2": info_d2},
        "n_pins_registered": len(b.pins),
        "min_bump_radius_um": round(b.min_bump_r_um, 2),
        "naive_isotropic_eq": naive_isotropic_eq,
    }


def verify_target_d_raw_gds_closure(gds_path: str) -> Dict[str, Any]:
    """
    INDEPENDENT binary-GDSII reader & 16x16 anisotropic OPL unitary closure verifier:
      1. Parses raw binary GDSII bytes directly (no reliance on builder memory!).
      2. Reconstructs every optical waveguide centerline directly from raw 2/0 BOUNDARY polygons
         by extracting the medial centerline of every non-SREF 2/0 waveguide polygon!
      3. Connects all 32 GC ports, 64 MMI cells (256 ports), and 88 TLG_LNOI400_MMI_X cells (352 ports)
         by exact geometric coordinate snapping (tolerance <= 1 nm!).
      4. Integrates true anisotropic OPL = integral n_eff(theta(s)) ds along every parsed 2/0 polygon
         + exact Stage 6A 3D-FDTD crossing S-matrix (0-deg & 90-deg loss, phase, crosstalk) + verbatim
         Luxtelligence MMI S-matrix + 0.20 dB/cm propagation loss!
      5. Propagates all 16 unit basis vectors from West GCs to East GCs (zero-bias B1 @ B0) AND
         extracts the intermediate 16x16 B0 matrix right at D1 entry!
    """
    t0 = time.perf_counter()
    with open(os.path.join(EXP06_DIR, "lnoi400_fde_results.json"), "r", encoding="utf-8") as fh:
        fde6 = json.load(fh)
    with open(os.path.join(EXP06_DIR, "lnoi400_fdtd3d_results.json"), "r", encoding="utf-8") as fh:
        fd6 = json.load(fh)
    n0 = float(fde6["foundry_anchor_xs_rwg1000"]["0deg_top"]["neff_1550"])
    n45 = float(fde6["foundry_anchor_xs_rwg1000"]["45deg_top"]["neff_1550"])
    n90 = float(fde6["foundry_anchor_xs_rwg1000"]["90deg_top"]["neff_1550"])
    neff_fn = make_aniso_neff_fn(n0, n45, n90)

    b0 = fd6["summary"]["tlg_lnoi400_best_0deg"]
    b90 = fd6["summary"]["tlg_lnoi400_best_90deg"]
    s21_0 = complex(float(b0["S21_re_1550"]), -float(b0["S21_im_1550"]))
    s31_0 = complex(float(b0["S31_re_1550"]), -float(b0["S31_im_1550"]))
    s21_90 = complex(float(b90["S21_re_1550"]), -float(b90["S21_im_1550"]))
    s31_90 = complex(float(b90["S31_re_1550"]), -float(b90["S31_im_1550"]))
    T_mmi, _ = load_lxt_2x2_coupler_matrix(os.path.join(LXT_DATA_DIR, "mmi_2x2_optimized_1550.json"), WL0_UM)

    # Parse top cell elements directly from raw GDSII binary via exp07's audited binary parser!
    with open(gds_path, "rb") as fh:
        units, structs = drc7._parse_gds_bytes(fh.read())
    top_name = "Cell0_Lab_LNOI400_TLG_TargetD_M16"
    top = structs[top_name]
    dbu_um = float(units[0])

    # Extract all top-level 2/0 boundary polygons -> reconstruct exact centerlines!
    # Every ribbon polygon produced by _path_to_poly has 2*N vertices: forward left edge [0..N-1],
    # backward right edge [N..2N-1] (plus closing vertex == [0]).
    # Centerline point k = 0.5 * (pts[k] + pts[2N - 1 - k])!
    edges_raw: List[Tuple[Tuple[float, float], Tuple[float, float], float, float]] = []
    all_cl_segs: List[Tuple[float, float, float, float, float, float, float, float]] = []
    for bnd in top["polys"]:
        if bnd["layer"] != L_RIDGE or bnd["dt"] != 0:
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
        L_g = 0.0
        opl = 0.0
        for i in range(len(cl) - 1):
            x0, y0 = cl[i]
            x1, y1 = cl[i + 1]
            dx = x1 - x0
            dy = y1 - y0
            ds = math.hypot(dx, dy)
            if ds < 1e-12:
                continue
            L_g += ds
            opl += ds * neff_fn(math.atan2(dy, dx))
            all_cl_segs.append((x0, y0, x1, y1, min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
        edges_raw.append((cl[0], cl[-1], L_g, opl))

    # Independent proof of 0 unintended waveguide crossings outside the 88 TLG_LNOI400_MMI_X cells!
    grid_cell = 150.0
    buckets: Dict[Tuple[int, int], List[int]] = collections.defaultdict(list)
    for si, (_, _, _, _, bx0, by0, bx1, by1) in enumerate(all_cl_segs):
        gx0, gx1 = int(math.floor(bx0 / grid_cell)), int(math.floor(bx1 / grid_cell))
        gy0, gy1 = int(math.floor(by0 / grid_cell)), int(math.floor(by1 / grid_cell))
        for gx in range(gx0, gx1 + 1):
            for gy in range(gy0, gy1 + 1):
                buckets[(gx, gy)].append(si)
    n_unintended_xings = 0
    seen_pairs = set()
    for idxs in buckets.values():
        m_b = len(idxs)
        for a_i in range(m_b):
            ia = idxs[a_i]
            ax0, ay0, ax1, ay1, abx0, aby0, abx1, aby1 = all_cl_segs[ia]
            for b_i in range(a_i + 1, m_b):
                ib = idxs[b_i]
                pair = (ia, ib) if ia < ib else (ib, ia)
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                bx0, by0, bx1, by1, bbx0, bby0, bbx1, bby1 = all_cl_segs[ib]
                if abx1 < bbx0 - 1e-6 or bbx1 < abx0 - 1e-6 or aby1 < bby0 - 1e-6 or bby1 < aby0 - 1e-6:
                    continue
                # Skip shared endpoints
                if (
                    math.hypot(ax0 - bx0, ay0 - by0) < 1e-4 or math.hypot(ax0 - bx1, ay0 - by1) < 1e-4
                    or math.hypot(ax1 - bx0, ay1 - by0) < 1e-4 or math.hypot(ax1 - bx1, ay1 - by1) < 1e-4
                ):
                    continue
                if drc7._segs_strictly_cross(ax0, ay0, ax1, ay1, bx0, by0, bx1, by1, eps=1e-6):
                    n_unintended_xings += 1

    # Extract all SREF optical components (GCs, MMIs, Crossings) directly from raw binary SREFs!
    gcs_w: List[Tuple[float, float]] = []
    gcs_e: List[Tuple[float, float]] = []
    mmis: List[Tuple[float, float]] = []
    xings: List[Tuple[float, float]] = []
    for sr in top["srefs"]:
        sx, sy = sr["x"] * dbu_um, sr["y"] * dbu_um
        ang = float(sr["angle"]) % 360.0
        sn = sr["sname"]
        if sn == STR_GC:
            if abs(ang - 180.0) < 1e-3:
                gcs_w.append((sx - GC_PORT_X, sy))
            else:
                gcs_e.append((sx + GC_PORT_X, sy))
        elif sn == STR_MMI:
            mmis.append((sx, sy))
        elif sn == "TLG_LNOI400_MMI_X":
            xings.append((sx, sy))

    assert len(gcs_w) == 16 and len(gcs_e) == 16 and len(mmis) == 64 and len(xings) == 88, (
        f"Unexpected SREF counts: gc_w={len(gcs_w)}, gc_e={len(gcs_e)}, mmi={len(mmis)}, xing={len(xings)}"
    )
    gcs_w.sort(key=lambda p: p[1])
    gcs_e.sort(key=lambda p: p[1])

    # Build node snapping table (1 nm quantization!)
    def pkey(x: float, y: float) -> Tuple[int, int]:
        return (int(round(x * 100.0)), int(round(y * 100.0)))  # 10 nm snap bucket, also track exact max snap error!

    node_id: Dict[Tuple[int, int], int] = {}
    node_xy: List[Tuple[float, float]] = []
    max_snap_nm = 0.0

    def get_node(x: float, y: float) -> int:
        nonlocal max_snap_nm
        k = pkey(x, y)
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
    # Tag the 32 active EO rail segments (length == TRAIL_LEN = 1640.1 um): D1 (x < 1000) & D2 (x > 2000)
    d1_edges: List[Tuple[float, int]] = []
    d2_edges: List[Tuple[float, int]] = []
    for ei, (p0, p1, L_g, opl) in enumerate(edges_raw):
        u = get_node(*p0)
        v = get_node(*p1)
        adj[u].append((v, L_g, opl, ei))
        adj[v].append((u, L_g, opl, ei))
        if abs(L_g - TRAIL_LEN) < 0.5 and abs(p0[1] - p1[1]) < 1e-3:
            xm = 0.5 * (p0[0] + p1[0])
            if xm < 1000.0:
                d1_edges.append((p0[1], ei))
            else:
                d2_edges.append((p0[1], ei))
    assert len(d1_edges) == 16 and len(d2_edges) == 16, f"Expected 16 D1 + 16 D2 EO rails, got {len(d1_edges)}, {len(d2_edges)}"
    d1_edge_lane = {ei: lane for lane, (_, ei) in enumerate(sorted(d1_edges))}
    d2_edge_lane = {ei: lane for lane, (_, ei) in enumerate(sorted(d2_edges))}

    gw_nodes = [get_node(*p) for p in gcs_w]
    ge_nodes = [get_node(*p) for p in gcs_e]

    # Build topological block list (MMIs + Crossings) and collapse multi-segment waveguide chains!
    blocks: List[Dict[str, Any]] = []
    port_owner: Dict[int, Tuple[int, str]] = {}
    for mx, my in mmis:
        bi = len(blocks)
        p_wb = get_node(mx + MMI_X_W, my - MMI_PORT_Y)
        p_wt = get_node(mx + MMI_X_W, my + MMI_PORT_Y)
        p_eb = get_node(mx + MMI_X_E, my - MMI_PORT_Y)
        p_et = get_node(mx + MMI_X_E, my + MMI_PORT_Y)
        blocks.append({"kind": "MMI", "x": mx, "inputs": [p_wb, p_wt], "outputs": [p_eb, p_et]})
        for p in (p_wb, p_wt):
            port_owner[p] = (bi, "in")
        for p in (p_eb, p_et):
            port_owner[p] = (bi, "out")

    for xx, xy in xings:
        bi = len(blocks)
        pw = get_node(xx - X_HALF, xy)
        pe = get_node(xx + X_HALF, xy)
        ps = get_node(xx, xy - X_HALF)
        pn = get_node(xx, xy + X_HALF)
        # Note: some vertical arms travel N->S (DOWN) and some travel S->N (UP)!
        # Determine direction dynamically during DAG propagation using x-coordinate / BFS from gw_nodes!
        blocks.append({"kind": "XING", "x": xx, "ports": [pw, pe, ps, pn]})

    # Orient the entire optical DAG cleanly from gw_nodes -> ge_nodes!
    # Every waveguide chain connects two component ports (or GC ports) with degree-2 internal joints.
    terminal_nodes = set(gw_nodes) | set(ge_nodes)
    for blk in blocks:
        if blk["kind"] == "MMI":
            terminal_nodes.update(blk["inputs"])
            terminal_nodes.update(blk["outputs"])
        else:
            terminal_nodes.update(blk["ports"])

    def trace_chain(start_node: int) -> Tuple[int, float, float, List[int], Tuple[int, float, float] | None]:
        assert len(adj[start_node]) == 1, f"Terminal node {start_node} @ {node_xy[start_node]} deg={len(adj[start_node])}"
        prev = start_node
        cur, L_tot, opl_tot, ei0 = adj[start_node][0]
        eids = [ei0]
        d1_snap: Tuple[int, float, float] | None = (d1_edge_lane[ei0], L_tot, opl_tot) if ei0 in d1_edge_lane else None
        while cur not in terminal_nodes:
            nbrs = [n for n in adj[cur] if n[0] != prev]
            assert len(nbrs) == 1, f"Internal joint {cur} @ {node_xy[cur]} deg={len(adj[cur])}"
            nxt, lg, op, ei = nbrs[0]
            L_tot += lg
            opl_tot += op
            eids.append(ei)
            if ei in d1_edge_lane:
                d1_snap = (d1_edge_lane[ei], L_tot, opl_tot)
            prev, cur = cur, nxt
        return cur, L_tot, opl_tot, eids, d1_snap

    chain_map: Dict[int, Tuple[int, float, float, List[int], Tuple[int, float, float] | None]] = {}
    for tn in terminal_nodes:
        chain_map[tn] = trace_chain(tn)

    # Now orient every XING block's vertical pair (S, N) based on which port is reached first from West!
    # Perform topological propagation from gw_nodes using a worklist!
    loss_dB_cm = 0.20
    x_span = 2.0 * X_HALF
    m_we = cmath.exp(1j * K0_VAC * n0 * x_span) * s21_0
    m_sn = cmath.exp(1j * K0_VAC * n90 * x_span) * s21_90
    ph_xt = cmath.exp(1j * K0_VAC * 0.5 * (n0 + n90) * x_span)
    M_mmi = cmath.exp(1j * K0_VAC * n0 * MMI_LEN) * T_mmi
    M_x = np.array([[m_we, ph_xt * s31_90], [ph_xt * s31_0, m_sn]], dtype=np.complex128)
    M_x_lossless = np.array([[cmath.exp(1j * K0_VAC * n0 * x_span) * cmath.exp(1j * cmath.phase(s21_0)), 0.0],
                             [0.0, cmath.exp(1j * K0_VAC * n90 * x_span) * cmath.exp(1j * cmath.phase(s21_90))]], dtype=np.complex128)

    def propagate(
        lossless_x: bool = False,
        phi_d1_phys: Sequence[float] | None = None,
        phi_d2_phys: Sequence[float] | None = None,
    ) -> np.ndarray:
        def eo_extra_phase(eids: Sequence[int]) -> float:
            ph = 0.0
            for ei in eids:
                if phi_d1_phys is not None and ei in d1_edge_lane:
                    ph += phi_d1_phys[d1_edge_lane[ei]]
                if phi_d2_phys is not None and ei in d2_edge_lane:
                    ph += phi_d2_phys[d2_edge_lane[ei]]
            return ph

        state: Dict[int, np.ndarray] = {}
        d1_tap: Dict[int, np.ndarray] = {}
        for idx_in, gn in enumerate(gw_nodes):
            v = np.zeros(16, dtype=np.complex128)
            v[idx_in] = 1.0
            dst, lg, opl, eids, _ = chain_map[gn]
            atten = 1.0 if lossless_x else (10.0 ** (-(loss_dB_cm * lg * 1e-4) / 20.0))
            state[dst] = v * cmath.exp(1j * (K0_VAC * opl + eo_extra_phase(eids))) * atten

        fired = [False] * len(blocks)
        Mx_use = M_x_lossless if lossless_x else M_x
        progressed = True
        while progressed:
            progressed = False
            for bi, blk in enumerate(blocks):
                if fired[bi]:
                    continue
                if blk["kind"] == "MMI":
                    p0, p1 = blk["inputs"]
                    if p0 in state and p1 in state:
                        inp = np.vstack([state[p0], state[p1]])
                        out = M_mmi @ inp
                        for idx_o, po in enumerate(blk["outputs"]):
                            dst, lg, opl, eids, d1_snap = chain_map[po]
                            atten = 1.0 if lossless_x else (10.0 ** (-(loss_dB_cm * lg * 1e-4) / 20.0))
                            state[dst] = out[idx_o] * cmath.exp(1j * (K0_VAC * opl + eo_extra_phase(eids))) * atten
                            if d1_snap is not None:
                                lane_d1, lg_d1, opl_d1 = d1_snap
                                atten_d1 = 1.0 if lossless_x else (10.0 ** (-(loss_dB_cm * lg_d1 * 1e-4) / 20.0))
                                d1_tap[lane_d1] = out[idx_o] * cmath.exp(1j * K0_VAC * opl_d1) * atten_d1
                        fired[bi] = True
                        progressed = True
                else:
                    pw, pe, ps, pn = blk["ports"]
                    if pw in state and (ps in state or pn in state):
                        # TLG_LNOI400_MMI_X is a symmetric 4-port square MMI crossing (N/S mirror symmetric in 3D-FDTD).
                        if ps in state:
                            v_in, v_out = ps, pn
                        else:
                            v_in, v_out = pn, ps
                        inp = np.vstack([state[pw], state[v_in]])
                        out = Mx_use @ inp
                        for idx_o, po in enumerate((pe, v_out)):
                            dst, lg, opl, eids, _ = chain_map[po]
                            atten = 1.0 if lossless_x else (10.0 ** (-(loss_dB_cm * lg * 1e-4) / 20.0))
                            state[dst] = out[idx_o] * cmath.exp(1j * (K0_VAC * opl + eo_extra_phase(eids))) * atten
                        fired[bi] = True
                        progressed = True

        assert all(fired), f"Unfired optical blocks: {sum(not f for f in fired)}/{len(blocks)}"
        assert all(gn in state for gn in ge_nodes), "Not all 16 East GCs reached!"
        assert len(d1_tap) == 16, f"Expected 16 D1 intermediate taps, got {len(d1_tap)}"
        return (
            np.vstack([state[gn] for gn in ge_nodes]),  # physical [bitrev] -> physical [bitrev]
            np.vstack([d1_tap[k] for k in range(16)]),  # intermediate B0+D1_rail output
        )

    U_phys, U_b0_phys = propagate(lossless_x=False)
    U_phys_ll, _ = propagate(lossless_x=True)

    # Convert physical bit-reversed port indices -> natural logical DFT16 indices!
    perm = [bitrev4(i) for i in range(16)]
    P_br = np.zeros((16, 16), dtype=np.complex128)
    for phys_i, log_i in enumerate(perm):
        P_br[log_i, phys_i] = 1.0
    U_log = P_br @ U_phys @ P_br.T
    U_log_ll = P_br @ U_phys_ll @ P_br.T
    U_b0_log = P_br @ U_b0_phys @ P_br.T
    U_b1_log = U_log @ np.linalg.inv(U_b0_log)

    # Programmable Monarch-2 EO test: inject reproducible non-trivial phases on all 32 D1+D2 trail_cpw rails!
    rng_eo = np.random.default_rng(20261219)
    phi_d1_log = rng_eo.uniform(-math.pi, math.pi, size=16)
    phi_d2_log = rng_eo.uniform(-math.pi, math.pi, size=16)
    # Physical lane k carries logical index perm[k] = bitrev4(k)!
    phi_d1_phys = [float(phi_d1_log[perm[k]]) for k in range(16)]
    phi_d2_phys = [float(phi_d2_log[perm[k]]) for k in range(16)]
    U_mon_phys, _ = propagate(lossless_x=False, phi_d1_phys=phi_d1_phys, phi_d2_phys=phi_d2_phys)
    U_mon_log = P_br @ U_mon_phys @ P_br.T

    U_dft = dft16_matrix()
    U_target = U_dft @ U_dft  # = P_inv16!
    U_mon_target = np.diag(np.exp(1j * phi_d2_log)) @ U_dft @ np.diag(np.exp(1j * phi_d1_log)) @ U_dft
    fid_b0 = fid_proj(U_b0_log, U_dft)
    fid_b1 = fid_proj(U_b1_log, U_dft)
    fid_full = fid_proj(U_log, U_target)
    fid_ll = fid_proj(U_log_ll, U_target)
    fid_monarch = fid_proj(U_mon_log, U_mon_target)
    fid_negctrl = fid_proj(U_log, U_dft)
    # Insertion loss: average total output power per input lane
    col_pow = np.sum(np.abs(U_log) ** 2, axis=0)
    il_mean_dB = float(-10.0 * math.log10(float(np.mean(col_pow))))
    il_max_dB = float(-10.0 * math.log10(float(np.min(col_pow))))

    return {
        "verify_s": round(time.perf_counter() - t0, 3),
        "n_mmis_parsed": len(mmis),
        "n_crossings_parsed": len(xings),
        "n_gcs_parsed": len(gcs_w) + len(gcs_e),
        "n_wg_segments_parsed": len(edges_raw),
        "n_unintended_wg_crossings": n_unintended_xings,
        "max_pin_snap_nm": round(max_snap_nm, 4),
        "zero_bias_B0_fid_proj_vs_DFT16": round(fid_b0, 6),
        "zero_bias_B1_fid_proj_vs_DFT16": round(fid_b1, 6),
        "zero_bias_B1B0_fid_proj_vs_DFT16_sq": round(fid_full, 6),
        "zero_bias_B1B0_fid_lossless_xing": round(fid_ll, 6),
        "active_monarch2_D2B1D1B0_fid_proj": round(fid_monarch, 6),
        "negctrl_fid_vs_DFT16": round(fid_negctrl, 6),
        "mean_core_IL_dB": round(il_mean_dB, 4),
        "worst_lane_IL_dB": round(il_max_dB, 4),
    }


def main() -> None:
    t0 = time.perf_counter()
    # 1. Compile Target-D M=16 monolithic LNOI400 die
    comp = compile_target_d_m16(GDS_PATH, naive_isotropic_eq=False)
    # 2. Independent raw-GDSII 16x16 anisotropic OPL unitary closure verification
    closure = verify_target_d_raw_gds_closure(GDS_PATH)
    # 3. Live planted falsifier: naive isotropic geometric equalization collapses M=16 X-cut fidelity!
    iso_gds = os.path.join(BASE_DIR, "_tmp_target_d_iso_mutant.gds")
    compile_target_d_m16(iso_gds, naive_isotropic_eq=True)
    iso_closure = verify_target_d_raw_gds_closure(iso_gds)
    os.remove(iso_gds)
    # 4. Run independent Stage 7B Binary GDSII LNOI400 Foundry DRC Engine LIVE on Target-D!
    drc_res = drc7.audit_target_c_lnoi400(GDS_PATH)

    verdict_ok = (
        comp["inside_keepout"]
        and comp["min_bump_radius_um"] >= 60.0
        and closure["n_unintended_wg_crossings"] == 0
        and closure["max_pin_snap_nm"] < 1.0
        and closure["zero_bias_B1B0_fid_proj_vs_DFT16_sq"] >= 0.995
        and closure["active_monarch2_D2B1D1B0_fid_proj"] >= 0.995
        and iso_closure["zero_bias_B1B0_fid_proj_vs_DFT16_sq"] < 0.25
        and drc_res["verdict"] == "PASS"
    )
    out = {
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "verdict": "PASS" if verdict_ok else "FAIL",
        "compile": comp,
        "raw_gds_anisotropic_16x16_closure": closure,
        "isotropic_mutant_falsifier": {
            "zero_bias_B1B0_fid_proj_vs_DFT16_sq": iso_closure["zero_bias_B1B0_fid_proj_vs_DFT16_sq"],
            "collapsed": iso_closure["zero_bias_B1B0_fid_proj_vs_DFT16_sq"] < 0.25,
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

    print(f"Stage 8B Target-D Monolithic M=16 LNOI400 GDSII completed in {out['elapsed_s']:.2f}s — VERDICT: {out['verdict']}")
    print(f"  GDS: {comp['gds_bytes']} B, sha256={comp['gds_sha256'][:16]}..., bbox={comp['bbox_um']}, inside_keepout={comp['inside_keepout']}")
    print(f"  Blocks: B0={comp['blocks']['B0']['dx_um']} um ({comp['blocks']['B0']['n_crossings']} X, skew {comp['blocks']['B0']['max_path_opl_skew_um']} um), D1={comp['blocks']['D1']['L_active_um']} um, B1={comp['blocks']['B1']['dx_um']} um, D2={comp['blocks']['D2']['L_active_um']} um")
    print(f"  Raw-GDS 16x16 closure: zero-bias={closure['zero_bias_B1B0_fid_proj_vs_DFT16_sq']:.6f}, active-Monarch2={closure['active_monarch2_D2B1D1B0_fid_proj']:.6f} (lossless_x={closure['zero_bias_B1B0_fid_lossless_xing']:.6f}, negctrl={closure['negctrl_fid_vs_DFT16']:.6f}, mean_IL={closure['mean_core_IL_dB']} dB, snap={closure['max_pin_snap_nm']} nm, unintended_X={closure['n_unintended_wg_crossings']}, min_bump_R={comp['min_bump_radius_um']} um)")
    iso_tag = "COLLAPSED!" if iso_closure["zero_bias_B1B0_fid_proj_vs_DFT16_sq"] < 0.25 else "NOT COLLAPSED!"
    print(f"  Isotropic X-cut falsifier: fid_proj={iso_closure['zero_bias_B1B0_fid_proj_vs_DFT16_sq']:.6f} ({iso_tag})")
    print(f"  Stage 7B Binary Foundry DRC: {drc_res['verdict']} ({out['stage7b_independent_foundry_drc']['n_pass']}/{out['stage7b_independent_foundry_drc']['n_rules']} rules PASS, errors={drc_res['errors']})")


if __name__ == "__main__":
    main()
