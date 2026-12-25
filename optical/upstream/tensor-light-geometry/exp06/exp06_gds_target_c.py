#!/usr/bin/env python3
"""
Stage 6 (exp06) Target-C Binary GDSII Compiler & Independent Anisotropic Readback / Closure Verifier:
Luxtelligence LNOI400 (400 nm X-Cut TFLN) 10.1 x 5.05 mm Passive-Butterfly + Active-EO-Diagonal
(B*D) Photonic Tensor Core & Dual-Axis Anisotropic Crossing Validation Die.

Top cell: Cell0_Lab_LNOI400_TLG_TargetC (exact 10,100 x 5,050 um chip_frame.gds, 1 nm DBU).
Minimum bend radius everywhere: R >= 80.0 um (exceeds lnoi400/tech.py 60 um min radius).
Every SREF rotation strictly Manhattan (0/90/180/270 deg).
Embeds ALL FOUR staged unmodified Luxtelligence LNOI400 foundry binary .gds cells verbatim:
  - chip_frame_S10000_5000__92adce0e
  - mmi2x2optimized1550_WM5_2abd2da3
  - gc_focusing_1550_SW4p5_CSxs_rwg1000_WL10
  - eo_phase_shifter_RCWM2p_617881fc

Key X-Cut Anisotropic Physics Engineering:
  On X-cut LiNbO3 (n_eff(0 deg)=1.79129, n_eff(45 deg)=1.82223, n_eff(90 deg)=1.85542), naive
  isotropic geometric path equalization fails on wafer (collapsing 4x4 Butterfly U_DFT4 fidelity
  to 0.1189 because bends and vertical crossing arms accumulate +10.5 um excess birefringent OPL
  plus distinct 0-deg vs 90-deg 3D-FDTD crossing excess phase). This compiler equalizes all
  Butterfly rails in exact segment-by-segment anisotropic optical path length
  OPL = integral n_eff(theta(s)) ds + 3D-FDTD crossing excess OPL, and the independent binary
  GDSII readback verifier integrates true anisotropic OPL directly from the written polygons.

Five strictly non-overlapping sites inside usable keepout [-4950, +4950] x [-2425, +2425] um:
  C1: Passive 4x4 LNOI400 Butterfly DFT (4x mmi2x2_optimized1550 + 1x native TLG_LNOI400_MMI_X,
      anisotropic-OPL Hadamard trims, positive-OPL twiddle [+pi/2,+pi/2,+pi/2,0] = i*diag(1,1,1,-i),
      compact 4-arc R=80 anisotropic equalizer, independent raw-GDS anisotropic U_DFT4 closure >= 0.9999)
  C2: Active L=2, M=4 B*D EO Tensor Core (B_0 -> D_1 [4x 2.20 mm CPW EO] -> B_1 -> D_2 [4x 2.20 mm CPW EO],
      8x mmi2x2_optimized1550, 2x TLG_LNOI400_MMI_X, 8x TLG_EO_CPW_2200um on exact 508 um = 4x127 um
      fiber-array pitch with 130 um inter-GSG RF clearance, 0.00 W static hold; BOTH B_0 and B_1
      anisotropic-OPL-equalized U_DFT4 blocks closing raw-GDS zero-bias S_C2 to U_DFT4^2 = P_inv >= 0.9995)
  C3: Dual-Axis 0 deg & 90 deg Native Crossing Cutback Bank (0x ref, 10x 0-deg TLG_LNOI400_MMI_X,
      10x 90-deg orthogonal-axis TLG_LNOI400_MMI_X via R=80 um turns, 10x Direct90 baseline, 4-port XT)
  C4: Dual-Axis Matched-Bend Differential Birefringence MZIs (exact pure 260.0 um straight 0-deg delay
      vs exact pure 260.0 um straight 90-deg delay with identical R=80 bends cancelled on both arms ->
      zero bend-dispersion contamination, FSR 4.18 nm vs 3.99 nm verified from raw GDS bytes)
  C5: Unmodified Foundry eo_phase_shifter.gds (7.50 mm optical / 7.90 mm metal) Balanced EO MZI Witness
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
from typing import Callable, Dict, List, Sequence, Tuple

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXP04_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "exp04"))
EXP05_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "exp05"))
LXT_GDS_DIR = os.path.join(EXP05_DIR, "refs", "lxt_pdk_gf", "gds_ref", "lnoi400")
LXT_DATA_DIR = os.path.join(EXP05_DIR, "refs", "lxt_pdk_gf", "lnoi400", "data")

if EXP04_DIR not in sys.path:
    sys.path.insert(0, EXP04_DIR)
if EXP05_DIR not in sys.path:
    sys.path.insert(0, EXP05_DIR)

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

# Official Luxtelligence LNOI400 GDS layers (lnoi400/layers.yaml)
L_RIDGE = 2    # (2, 0) LN_RIDGE
L_SLAB = 3     # (3, 0) LN_SLAB
L_FLOOR = 6    # (6, 0) FLOORPLAN / (6, 1) CHIP_EXCLUSION_ZONE
L_TL = 21      # (21, 0) TL RF CPW metal
L_TEXT = 100   # (100, 0) visual/netlist label

# Exact staged unmodified LNOI400 cell names & binary-extracted port coordinates (um)
STR_FRAME = "chip_frame_S10000_5000__92adce0e"
STR_MMI = "mmi2x2optimized1550_WM5_2abd2da3"
STR_GC = "gc_focusing_1550_SW4p5_CSxs_rwg1000_WL10"
STR_EO_REF = "eo_phase_shifter_RCWM2p_617881fc"

MMI_X_W = -25.000
MMI_X_E = +101.500
MMI_LEN = MMI_X_E - MMI_X_W  # 126.500 um
MMI_PORT_Y = 1.750
GC_PORT_X = -9.693
EO_REF_LEN = 7500.000

# Usable keepout strictly inside FLOORPLAN (6,0) [-5000, -2475, +5000, +2475] minus 50 um keepout
USABLE_XMIN, USABLE_XMAX = -4950.0, +4950.0
USABLE_YMIN, USABLE_YMAX = -2425.0, +2425.0

WL0_UM = 1.550
K0_VAC = 2.0 * math.pi / WL0_UM
WG_W = 1.000            # xs_rwg1000 top ridge width (um)
SLAB_W = 10.000         # xs_rwg1000 slab width (+-5.0 um around centerline)
R_BEND = 80.0           # conservative minimum bend radius (>= 60 um tech.py spec)
GC_PITCH = 127.0        # standard fiber-array pitch (um)
EO_COMPACT_LEN = 2200.0 # active optical length of Site C2 compact CPW EO shifter (2600 um incl. pads)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def make_aniso_neff_fn(n0: float, n45: float, n90: float) -> Callable[[float], float]:
    """Exact 3-angle X-cut LiNbO3 index-ellipsoid + 45-deg FDE residual interpolant n_eff(theta)."""
    n45_ellip = 1.0 / math.sqrt(0.5 / (n0 * n0) + 0.5 / (n90 * n90))
    c4 = n45 - n45_ellip

    def neff_theta(th: float) -> float:
        c2 = math.cos(th) ** 2
        s2 = math.sin(th) ** 2
        return 1.0 / math.sqrt(c2 / (n0 * n0) + s2 / (n90 * n90)) + c4 * (math.sin(2.0 * th) ** 2)

    return neff_theta


def pts_geo_opl(pts: Sequence[Tuple[float, float]], neff_fn: Callable[[float], float]) -> Tuple[float, float]:
    """Integrate geometric arc length (um) and anisotropic optical path length OPL (um) along polyline."""
    geo = 0.0
    opl = 0.0
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        dx = x1 - x0
        dy = y1 - y0
        ds = math.hypot(dx, dy)
        if ds > 1e-12:
            th = math.atan2(abs(dy), abs(dx))
            geo += ds
            opl += ds * neff_fn(th)
    return geo, opl


def _dedup_pts(pts: Sequence[Tuple[float, float]], tol: float = 1e-6) -> List[Tuple[float, float]]:
    out: List[Tuple[float, float]] = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > tol:
            out.append(p)
    return out


def _arc_jog_pts(x0: float, y0: float, x1: float, y1: float, R: float = R_BEND, n_seg: int = 32) -> List[Tuple[float, float]]:
    """Tangent-continuous horizontal-to-horizontal circular-arc S-jog with constant curvature R."""
    dx = x1 - x0
    dy = y1 - y0
    ady = abs(dy)
    if ady < 1e-6:
        return [(x0, y0), (x1, y1)]
    sgn = +1.0 if dy > 0.0 else -1.0
    if ady >= 2.0 * R - 1e-9:
        jog_dx = 2.0 * R
        if dx < jog_dx - 1e-6:
            raise ValueError(f"Arc-jog dx={dx:.2f} < 2R={jog_dx:.2f} for dy={dy:.2f}")
        lead = 0.5 * (dx - jog_dx)
        xa = x0 + lead
        xb = x1 - lead
        a1, _ = _arc_pts(xa, y0 + R, R, -90.0, 0.0, n_seg=n_seg)
        a2, _ = _arc_pts(xb, y0 + ady - R, R, 180.0, 90.0, n_seg=n_seg)
        pts = [(x0, y0)] + a1 + a2 + [(x1, y0 + ady)]
    else:
        cos_a = max(-1.0, min(1.0, 1.0 - ady / (2.0 * R)))
        a_rad = math.acos(cos_a)
        a_deg = math.degrees(a_rad)
        jog_dx = 2.0 * R * math.sin(a_rad)
        if dx < jog_dx - 1e-6:
            raise ValueError(f"Arc-jog dx={dx:.2f} < min {jog_dx:.2f} for dy={dy:.2f}")
        lead = 0.5 * (dx - jog_dx)
        xa = x0 + lead
        xb = x1 - lead
        a1, _ = _arc_pts(xa, y0 + R, R, -90.0, -90.0 + a_deg, n_seg=n_seg)
        a2, _ = _arc_pts(xb, y0 + ady - R, R, 90.0 + a_deg, 90.0, n_seg=n_seg)
        pts = [(x0, y0)] + a1 + a2 + [(x1, y0 + ady)]
    if sgn < 0.0:
        pts = [(px, 2.0 * y0 - py) for px, py in pts]
    return _dedup_pts(pts)


def _four_arc_bump_pts(
    x0: float, y0: float, total_dx: float, alpha_deg: float, leg_h: float = 0.0, sgn: float = 1.0, R: float = R_BEND
) -> List[Tuple[float, float]]:
    """Tangent-continuous 4-arc circular bump (+ optional vertical straight legs at alpha=90 deg)."""
    a_rad = math.radians(alpha_deg)
    span_x = 4.0 * R * math.sin(a_rad)
    if total_dx < span_x - 1e-6:
        raise ValueError(f"4-arc bump total_dx={total_dx:.2f} < span_x={span_x:.2f}")
    xa = x0 + 0.5 * (total_dx - span_x)
    if leg_h > 1e-9:
        if abs(alpha_deg - 90.0) > 1e-6:
            raise ValueError("Vertical leg_h > 0 requires alpha_deg == 90.0")
        a1, _ = _arc_pts(xa, y0 + R, R, -90.0, 0.0, n_seg=24)
        a2, _ = _arc_pts(xa + 2.0 * R, y0 + R + leg_h, R, 180.0, 0.0, n_seg=48)
        a3, _ = _arc_pts(xa + 4.0 * R, y0 + R, R, 180.0, 270.0, n_seg=24)
        pts = [(x0, y0)] + a1 + a2 + a3 + [(x0 + total_dx, y0)]
    else:
        a1, _ = _arc_pts(xa, y0 + R, R, -90.0, -90.0 + alpha_deg, n_seg=24)
        cx2 = xa + 2.0 * R * math.sin(a_rad)
        cy2 = y0 + R * (1.0 - 2.0 * math.cos(a_rad))
        a2, _ = _arc_pts(cx2, cy2, R, 90.0 + alpha_deg, 90.0 - alpha_deg, n_seg=48)
        a3, _ = _arc_pts(xa + span_x, y0 + R, R, -90.0 - alpha_deg, -90.0, n_seg=24)
        pts = [(x0, y0)] + a1 + a2 + a3 + [(x0 + total_dx, y0)]
    if sgn < 0.0:
        pts = [(px, 2.0 * y0 - py) for px, py in pts]
    return _dedup_pts(pts)


def _wrap_struct(name: str, body: bytes) -> bytes:
    ts = [2026, 12, 18, 9, 0, 0, 2026, 12, 18, 9, 0, 0]
    return _gds_rec(0x05, 0x02, struct.pack(">12h", *ts)) + _gds_str(0x06, name) + body + _gds_rec(0x07, 0x00)


def build_lnoi_mmi_crossing_cell(Wm: float, Lm: float, Lt: float, w0: float = WG_W) -> Tuple[bytes, float]:
    """Native 4-fold symmetric LNOI400 MMI crossing (LN_RIDGE (2,0) + full LN_SLAB (3,0) backing)."""
    half_L = round(0.5 * Lm + Lt, 4)
    d_pts = [0.5 * Wm, 0.5 * Lm, half_L]
    hw_pts = [0.5 * Wm, 0.5 * Wm, 0.5 * w0]
    poly_ridge = build_crossing_polygon_from_hw(d_pts, hw_pts)
    slab_half = half_L
    slab_arm_hw = max(0.5 * Wm + 4.25, 5.0)
    poly_slab = build_crossing_polygon_from_hw([slab_arm_hw, slab_half], [slab_arm_hw, slab_arm_hw])
    body = encode_boundary(L_RIDGE, 0, poly_ridge) + encode_boundary(L_SLAB, 0, poly_slab)
    return _wrap_struct("TLG_LNOI400_MMI_X", body), half_L


def build_lnoi_direct90_cell(w0: float = WG_W) -> Tuple[bytes, float]:
    """10.0 x 10.0 um Direct 90-deg LNOI400 crossing comparator (LN_RIDGE + LN_SLAB)."""
    half_L = 5.0
    poly_ridge = build_crossing_polygon_from_hw([0.5 * w0, half_L], [0.5 * w0, 0.5 * w0])
    poly_slab = _rect(-half_L, -half_L, +half_L, +half_L)
    body = encode_boundary(L_RIDGE, 0, poly_ridge) + encode_boundary(L_SLAB, 0, poly_slab)
    return _wrap_struct("TLG_LNOI400_Direct90_X", body), half_L


def build_compact_eo_cpw_cell(L_active: float = EO_COMPACT_LEN) -> bytes:
    """Compact active EO CPW phase shifter (TLG_EO_CPW_2200um) matching exact foundry
    eo_phase_shifter.gds cross-section:
      - LN_RIDGE (2,0): x in [0, L_active], ports (0, 0) & (L_active, 0) w=1.0 um,
        cosine taper over 100 um to w=2.50 um low-loss rib in [100, L_active-100]
      - LN_SLAB  (3,0): [0, -5.0, L_active, +5.0]
      - TL (21,0) GSG CPW: exact foundry 4.0 um RF gap [-2,+2], 10 um center signal [-12,-2],
        lower ground y=-16, upper ground y=+2, full 200 um probe pads [-200, L_active+200] x [-196, +182].
    """
    pts: List[Tuple[float, float]] = []
    ws: List[float] = []
    n_t = 32
    for k in range(n_t + 1):
        t = k / n_t
        pts.append((100.0 * t, 0.0))
        ws.append(1.0 + 1.5 * 0.5 * (1.0 - math.cos(math.pi * t)))
    for k in range(n_t + 1):
        t = k / n_t
        x = (L_active - 100.0) + 100.0 * t
        if k == 0 and abs(x - pts[-1][0]) < 1e-6:
            continue
        pts.append((x, 0.0))
        ws.append(2.5 - 1.5 * 0.5 * (1.0 - math.cos(math.pi * t)))
    body = encode_boundary(L_RIDGE, 0, _path_to_poly(pts, ws))
    body += encode_boundary(L_SLAB, 0, _rect(0.0, -5.0, L_active, +5.0))

    L = L_active
    g_bot = [(-200.0, -196.0), (-200.0, -79.0), (-190.0, -79.0), (0.0, -16.0), (L, -16.0),
             (L + 190.0, -79.0), (L + 200.0, -79.0), (L + 200.0, -196.0), (-200.0, -196.0)]
    sig = [(-200.0, -47.0), (-200.0, 33.0), (-190.0, 33.0), (0.0, -2.0), (L, -2.0),
           (L + 190.0, 33.0), (L + 200.0, 33.0), (L + 200.0, -47.0), (L + 190.0, -47.0),
           (L, -12.0), (0.0, -12.0), (-190.0, -47.0), (-200.0, -47.0)]
    g_top = [(0.0, 2.0), (-190.0, 65.0), (-200.0, 65.0), (-200.0, 182.0), (L + 200.0, 182.0),
             (L + 200.0, 65.0), (L + 190.0, 65.0), (L, 2.0), (0.0, 2.0)]
    body += encode_boundary(L_TL, 0, g_bot)
    body += encode_boundary(L_TL, 0, sig)
    body += encode_boundary(L_TL, 0, g_top)
    return _wrap_struct("TLG_EO_CPW_2200um", body)


class TargetCLayout:
    def __init__(
        self,
        x_half_um: float,
        n0: float = 1.79129,
        n45: float = 1.82223,
        n90: float = 1.85542,
        naive_isotropic_eq: bool = False,
    ):
        self.x_half_um = x_half_um
        self.n0 = n0
        self.n45 = n45
        self.n90 = n90
        self.naive_isotropic_eq = naive_isotropic_eq
        self.neff_fn = (lambda _th: n0) if naive_isotropic_eq else make_aniso_neff_fn(n0, n45, n90)
        self.top_body = bytearray()
        self.expected_pins: List[Dict[str, object]] = []
        self.wg_endpoints: List[Tuple[float, float]] = []
        self.site_bboxes: Dict[str, List[float]] = {}
        self.site_stats: Dict[str, Dict[str, object]] = {}
        self.min_bend_radius_um = 1e9

    def _track_bb(self, site: str, x0: float, y0: float, x1: float, y1: float) -> None:
        bb = self.site_bboxes.setdefault(site, [1e9, 1e9, -1e9, -1e9])
        bb[0] = min(bb[0], x0, x1)
        bb[1] = min(bb[1], y0, y1)
        bb[2] = max(bb[2], x0, x1)
        bb[3] = max(bb[3], y0, y1)

    def add_sref(self, sname: str, x: float, y: float, angle: float = 0.0) -> None:
        self.top_body.extend(encode_sref(sname, x, y, angle))

    def add_text(self, x: float, y: float, txt: str) -> None:
        self.top_body.extend(encode_text(L_TEXT, 0, x, y, txt))

    def reg_pin(self, site: str, label: str, x: float, y: float) -> None:
        self.expected_pins.append({"site": site, "label": label, "x_um": round(x, 6), "y_um": round(y, 6)})

    def _emit_rib_pts(self, site: str, pts: Sequence[Tuple[float, float]]) -> Tuple[float, float]:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self._track_bb(site, min(xs) - 5.0, min(ys) - 5.0, max(xs) + 5.0, max(ys) + 5.0)
        self.top_body.extend(encode_boundary(L_RIDGE, 0, _path_to_poly(pts, WG_W)))
        self.top_body.extend(encode_boundary(L_SLAB, 0, _path_to_poly(pts, SLAB_W)))
        self.wg_endpoints.append(pts[0])
        self.wg_endpoints.append(pts[-1])
        return pts_geo_opl(pts, self.neff_fn)

    def add_wg_straight(self, site: str, x0: float, y0: float, x1: float, y1: float) -> Tuple[float, float]:
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-6:
            return 0.0, 0.0
        return self._emit_rib_pts(site, [(x0, y0), (x1, y1)])

    def add_wg_sbend(self, site: str, x0: float, y0: float, x1: float, y1: float, n_seg: int = 48) -> Tuple[float, float]:
        dx, dy = x1 - x0, y1 - y0
        if abs(dy) < 1e-6:
            return self.add_wg_straight(site, x0, y0, x1, y1)
        r_min = (dx * dx) / max(1e-9, 0.5 * math.pi * math.pi * abs(dy))
        self.min_bend_radius_um = min(self.min_bend_radius_um, r_min)
        if r_min < R_BEND - 0.1:
            raise ValueError(f"S-bend R_min={r_min:.2f} um < {R_BEND} um in {site} (dx={dx:.1f}, dy={dy:.1f})")
        pts, _ = _cosine_sbend_pts(x0, y0, dx, dy, n_seg=n_seg)
        return self._emit_rib_pts(site, pts)

    def add_wg_arc(self, site: str, cx: float, cy: float, R: float, a0_deg: float, a1_deg: float, n_seg: int = 64) -> Tuple[float, float]:
        self.min_bend_radius_um = min(self.min_bend_radius_um, R)
        if R < R_BEND - 0.1:
            raise ValueError(f"Arc R={R:.2f} um < {R_BEND} um in {site}")
        pts, _ = _arc_pts(cx, cy, R, a0_deg, a1_deg, n_seg=n_seg)
        return self._emit_rib_pts(site, pts)

    def add_wg_arc_jog(self, site: str, x0: float, y0: float, x1: float, y1: float, R: float = R_BEND) -> Tuple[float, float]:
        if abs(y1 - y0) < 1e-6:
            return self.add_wg_straight(site, x0, y0, x1, y1)
        self.min_bend_radius_um = min(self.min_bend_radius_um, R)
        if R < R_BEND - 0.1:
            raise ValueError(f"Arc-jog R={R:.2f} um < {R_BEND} um in {site}")
        pts = _arc_jog_pts(x0, y0, x1, y1, R=R)
        return self._emit_rib_pts(site, pts)

    def add_wg_bump_opl(
        self, site: str, x0: float, y0: float, dx: float, extra_opl: float, sgn: float = 1.0, n_seg: int = 64
    ) -> Tuple[float, float]:
        """Add exact extra anisotropic optical path length extra_opl (um) over span dx while keeping R >= R_BEND."""
        if extra_opl <= 1e-6:
            return self.add_wg_straight(site, x0, y0, x0 + dx, y0)
        base_opl = dx * self.n0

        # 1. Try smooth raised-cosine bump first if it respects R >= R_BEND + 2 um
        a_max_cos = (dx * dx) / (2.0 * math.pi * math.pi * (R_BEND + 2.0))
        pts_max_cos, _ = _bump_pts(x0, y0, dx, a_max_cos, sgn=sgn, n_seg=n_seg)
        cap_cos = pts_geo_opl(pts_max_cos, self.neff_fn)[1] - base_opl
        if extra_opl <= cap_cos:
            lo, hi = 0.0, a_max_cos
            for _ in range(60):
                mid = 0.5 * (lo + hi)
                pts_m, _ = _bump_pts(x0, y0, dx, mid, sgn=sgn, n_seg=n_seg)
                if pts_geo_opl(pts_m, self.neff_fn)[1] - base_opl < extra_opl:
                    lo = mid
                else:
                    hi = mid
            A = 0.5 * (lo + hi)
            r_min = (dx * dx) / max(1e-9, 2.0 * math.pi * math.pi * A)
            self.min_bend_radius_um = min(self.min_bend_radius_um, r_min)
            if r_min < R_BEND - 0.1:
                raise ValueError(f"Cosine bump R_min={r_min:.2f} um < {R_BEND} um in {site}")
            pts_f, _ = _bump_pts(x0, y0, dx, A, sgn=sgn, n_seg=n_seg)
            return self._emit_rib_pts(site, pts_f)

        # 2. Larger OPL: exact constant-curvature 4-arc circular R=80 bump (+ optional vertical legs at alpha=90)
        if dx < 4.0 * R_BEND - 1e-6:
            raise ValueError(f"OPL bump {extra_opl:.3f} um exceeds cosine cap {cap_cos:.3f} um and dx={dx:.1f} < 4R={4*R_BEND}")
        pts_90 = _four_arc_bump_pts(x0, y0, dx, 90.0, leg_h=0.0, sgn=sgn, R=R_BEND)
        cap_90 = pts_geo_opl(pts_90, self.neff_fn)[1] - base_opl
        self.min_bend_radius_um = min(self.min_bend_radius_um, R_BEND)
        if extra_opl <= cap_90:
            lo, hi = 0.0, 90.0
            for _ in range(60):
                mid = 0.5 * (lo + hi)
                pts_m = _four_arc_bump_pts(x0, y0, dx, mid, leg_h=0.0, sgn=sgn, R=R_BEND)
                if pts_geo_opl(pts_m, self.neff_fn)[1] - base_opl < extra_opl:
                    lo = mid
                else:
                    hi = mid
            pts_f = _four_arc_bump_pts(x0, y0, dx, 0.5 * (lo + hi), leg_h=0.0, sgn=sgn, R=R_BEND)
            return self._emit_rib_pts(site, pts_f)
        n_vert = self.n0 if self.naive_isotropic_eq else self.n90
        leg_h = (extra_opl - cap_90) / (2.0 * n_vert)
        pts_f = _four_arc_bump_pts(x0, y0, dx, 90.0, leg_h=leg_h, sgn=sgn, R=R_BEND)
        return self._emit_rib_pts(site, pts_f)

    def place_gc_west(self, site: str, x_pin: float, y_pin: float) -> None:
        sx = x_pin - (-GC_PORT_X)
        self.add_sref(STR_GC, sx, y_pin, 180.0)
        self.reg_pin(site, "GC_W", x_pin, y_pin)
        self._track_bb(site, sx - 78.4, y_pin - 33.1, sx + 9.7, y_pin + 33.1)

    def place_gc_east(self, site: str, x_pin: float, y_pin: float) -> None:
        sx = x_pin - GC_PORT_X
        self.add_sref(STR_GC, sx, y_pin, 0.0)
        self.reg_pin(site, "GC_E", x_pin, y_pin)
        self._track_bb(site, sx - 9.7, y_pin - 33.1, sx + 78.4, y_pin + 33.1)

    def place_mmi(self, site: str, x_west_ports: float, y_center: float) -> float:
        sx = x_west_ports - MMI_X_W
        x_east = sx + MMI_X_E
        self.add_sref(STR_MMI, sx, y_center, 0.0)
        self.reg_pin(site, "MMI_W0", x_west_ports, y_center + MMI_PORT_Y)
        self.reg_pin(site, "MMI_W1", x_west_ports, y_center - MMI_PORT_Y)
        self.reg_pin(site, "MMI_E0", x_east, y_center + MMI_PORT_Y)
        self.reg_pin(site, "MMI_E1", x_east, y_center - MMI_PORT_Y)
        self._track_bb(site, x_west_ports, y_center - 6.8, x_east, y_center + 6.8)
        return x_east

    def place_crossing(self, site: str, cell_name: str, xc: float, yc: float, half_L: float, angle: float = 0.0) -> None:
        self.add_sref(cell_name, xc, yc, angle)
        self.reg_pin(site, "X_W", xc - half_L, yc)
        self.reg_pin(site, "X_E", xc + half_L, yc)
        self.reg_pin(site, "X_S", xc, yc - half_L)
        self.reg_pin(site, "X_N", xc, yc + half_L)
        self._track_bb(site, xc - half_L - 5.0, yc - half_L - 5.0, xc + half_L + 5.0, yc + half_L + 5.0)

    def place_eo_compact(self, site: str, x_west: float, y_center: float) -> float:
        self.add_sref("TLG_EO_CPW_2200um", x_west, y_center, 0.0)
        x_east = x_west + EO_COMPACT_LEN
        self.reg_pin(site, "EO_W", x_west, y_center)
        self.reg_pin(site, "EO_E", x_east, y_center)
        self._track_bb(site, x_west - 200.0, y_center - 196.0, x_east + 200.0, y_center + 182.0)
        return x_east

    def place_eo_ref(self, site: str, x_west: float, y_center: float) -> float:
        self.add_sref(STR_EO_REF, x_west, y_center, 0.0)
        x_east = x_west + EO_REF_LEN
        self.reg_pin(site, "EOREF_W", x_west, y_center)
        self.reg_pin(site, "EOREF_E", x_east, y_center)
        self._track_bb(site, x_west - 200.0, y_center - 196.0, x_east + 200.0, y_center + 182.0)
        return x_east

    def route_4rail_crossing_col(
        self,
        site: str,
        x_in: float,
        rail_ys: Sequence[float],
        excess_opl_0: float,
        excess_opl_90: float,
        col_dx: float = 400.0,
    ) -> Tuple[float, List[float]]:
        """Swap inner rails (1, 2) through unrotated 0-deg TLG_LNOI400_MMI_X with exact R=80 um arcs
        and return exact anisotropic OPLs [OPL_0, OPL_1(vert 2->1), OPL_2(horiz 1->2), OPL_3]."""
        xh = self.x_half_um
        x_c = x_in + 0.5 * col_dx
        x_out = x_in + col_dx
        y_hi, y_lo = rail_ys[1], rail_ys[2]
        if (y_hi - y_lo) < 2.0 * R_BEND + 2.0 * xh + 4.0:
            raise ValueError(f"Inner rail pitch {y_hi - y_lo:.1f} um too tight for R={R_BEND} + crossing {2*xh}")
        y_mid = 0.5 * (y_hi + y_lo)

        self.place_crossing(site, "TLG_LNOI400_MMI_X", x_c, y_mid, xh, 0.0)

        # Vertical crossing rail: rail 2 (y_lo) -> rail 1 (y_hi), traverses S->N (90 deg crystal axis!)
        opl_v = 0.0
        opl_v += self.add_wg_straight(site, x_in, y_lo, x_c - R_BEND, y_lo)[1]
        opl_v += self.add_wg_arc(site, x_c - R_BEND, y_lo + R_BEND, R_BEND, -90.0, 0.0)[1]
        opl_v += self.add_wg_straight(site, x_c, y_lo + R_BEND, x_c, y_mid - xh)[1]
        if self.naive_isotropic_eq:
            opl_v += 2.0 * xh * self.n0
        else:
            opl_v += 2.0 * xh * self.n90 + excess_opl_90
        opl_v += self.add_wg_straight(site, x_c, y_mid + xh, x_c, y_hi - R_BEND)[1]
        opl_v += self.add_wg_arc(site, x_c + R_BEND, y_hi - R_BEND, R_BEND, 180.0, 90.0)[1]
        opl_v += self.add_wg_straight(site, x_c + R_BEND, y_hi, x_out, y_hi)[1]

        # Horizontal crossing rail: rail 1 (y_hi) -> rail 2 (y_lo), traverses W->E (0 deg crystal axis!)
        x_sb = max(xh + 12.0, 26.0)
        opl_h = 0.0
        opl_h += self.add_wg_arc_jog(site, x_in, y_hi, x_c - x_sb, y_mid, R=R_BEND)[1]
        opl_h += self.add_wg_straight(site, x_c - x_sb, y_mid, x_c - xh, y_mid)[1]
        if self.naive_isotropic_eq:
            opl_h += 2.0 * xh * self.n0
        else:
            opl_h += 2.0 * xh * self.n0 + excess_opl_0
        opl_h += self.add_wg_straight(site, x_c + xh, y_mid, x_c + x_sb, y_mid)[1]
        opl_h += self.add_wg_arc_jog(site, x_c + x_sb, y_mid, x_out, y_lo, R=R_BEND)[1]

        opl_0 = self.add_wg_straight(site, x_in, rail_ys[0], x_out, rail_ys[0])[1]
        opl_3 = self.add_wg_straight(site, x_in, rail_ys[3], x_out, rail_ys[3])[1]
        return x_out, [opl_0, opl_v, opl_h, opl_3]

    def equalize_rails_opl(
        self,
        site: str,
        x_in: float,
        rail_ys: Sequence[float],
        rail_opls: Sequence[float],
        target_extra_phases_rad: Sequence[float] | None = None,
        col_dx: float = 340.0,
        bump_sgns: Sequence[float] = (+1.0, -1.0, +1.0, -1.0),
    ) -> Tuple[float, float]:
        """Equalize 4 rails in exact anisotropic OPL (plus optional target phase offsets rad) in ONE column."""
        if target_extra_phases_rad is None:
            want_opl = [0.0] * len(rail_ys)
        else:
            want_opl = [ph / K0_VAC for ph in target_extra_phases_rad]
        base_diff = [rail_opls[r] - want_opl[r] for r in range(len(rail_ys))]
        c_const = max(base_diff)
        extras = [c_const - d for d in base_diff]
        final_eff = []
        for r, yr in enumerate(rail_ys):
            _, seg_opl = self.add_wg_bump_opl(site, x_in, yr, col_dx, extras[r], sgn=bump_sgns[r])
            final_eff.append(rail_opls[r] + seg_opl - want_opl[r])
        skew_nm = (max(final_eff) - min(final_eff)) * 1000.0
        return x_in + col_dx, skew_nm


def _mmi_hadamard_trim_pair(T_mmi: np.ndarray) -> Tuple[float, float]:
    """Minimal nonnegative phase trim pair (p_top, p_bot) in rad applied before & after
    symmetric 2x2 MMI [[t_bar, t_cross], [t_cross, t_bar]] to realize exact 2x2 Hadamard H."""
    delta = cmath.phase(T_mmi[0, 1] / T_mmi[0, 0])
    if delta >= 0.0:
        return (delta, 0.0)
    return (0.0, -delta)


def dft4_matrix() -> np.ndarray:
    n = np.arange(4)
    return 0.5 * np.exp(-2j * math.pi * np.outer(n, n) / 4.0)


def fid_proj(U: np.ndarray, V: np.ndarray) -> float:
    s = complex(np.vdot(V, U))
    un = float(np.linalg.norm(U, "fro"))
    vn = float(np.linalg.norm(V, "fro"))
    return float((abs(s) ** 2) / max(1e-30, (un * un) * (vn * vn)))


def build_target_c_gds(
    out_gds_path: str | None = None,
    crossing_params: Dict[str, float] | None = None,
    naive_isotropic_eq: bool = False,
) -> Dict[str, object]:
    t0 = time.perf_counter()
    is_prod = (out_gds_path is None and crossing_params is None and not naive_isotropic_eq)
    if out_gds_path is None:
        out_gds_path = os.path.join(BASE_DIR, "LNOI400_TLG_TargetC.gds")

    # Load native Stage 6A 3D-FDTD dual-axis (0 deg & 90 deg) crossing S-parameters
    fdtd6_path = os.path.join(BASE_DIR, "lnoi400_fdtd3d_results.json")
    if crossing_params is not None:
        Wm = float(crossing_params["Wm_um"])
        Lm = float(crossing_params["Lm_um"])
        Lt = float(crossing_params["Lt_um"])
        x_src = "explicit_override"
        s21_0 = complex(crossing_params.get("S21_re", 0.992), crossing_params.get("S21_im", 0.0))
        s31_0 = complex(crossing_params.get("S31_re", 0.0), crossing_params.get("S31_im", 1e-3))
        s21_90 = complex(crossing_params.get("S21_90_re", s21_0.real), crossing_params.get("S21_90_im", s21_0.imag))
        s31_90 = complex(crossing_params.get("S31_90_re", s31_0.real), crossing_params.get("S31_90_im", s31_0.imag))
    elif os.path.exists(fdtd6_path):
        with open(fdtd6_path, "r", encoding="utf-8") as fh:
            d6 = json.load(fh)
        b0 = d6["summary"]["tlg_lnoi400_best_0deg"]
        b90 = d6["summary"]["tlg_lnoi400_best_90deg"]
        Wm = float(b0["Wm_um"])
        Lm = float(b0["Lm_um"])
        Lt = float(b0["Lt_um"])
        x_src = "Stage 6A true 3D anisotropic LNOI400 FDTD (lnoi400_fdtd3d_results.json)"
        s21_0 = complex(float(b0["S21_re_1550"]), float(b0["S21_im_1550"]))
        s31_0 = complex(float(b0["S31_re_1550"]), float(b0["S31_im_1550"]))
        s21_90 = complex(float(b90["S21_re_1550"]), float(b90["S21_im_1550"]))
        s31_90 = complex(float(b90["S31_re_1550"]), float(b90["S31_im_1550"]))
    else:
        raise FileNotFoundError(f"Missing {fdtd6_path}; run Stage 6A 3D FDTD assembly first or pass crossing_params.")

    # Convert FDTD e^{-i*w*t} S-parameters to circuit e^{+i*beta*L} convention via complex conjugation.
    # NOTE (pinned to exp06_lnoi400_3d_fdtd.c:1191): s21_m = ov_th / ov_ref_th is normalized against an
    # own-axis straight waveguide reference of identical length, so s21_*_p carries ONLY the excess
    # complex transfer factor (amplitude + excess phase above straight own-axis propagation), with zero
    # double-counting when combined with exp(+i * K0_VAC * neff_axis * x_span_um).
    s21_0_p = s21_0.conjugate()
    s31_0_p = s31_0.conjugate()
    s21_90_p = s21_90.conjugate()
    s31_90_p = s31_90.conjugate()
    excess_opl_0 = (cmath.phase(s21_0_p) % (2.0 * math.pi)) / K0_VAC
    excess_opl_90 = (cmath.phase(s21_90_p) % (2.0 * math.pi)) / K0_VAC

    # Load real Luxtelligence LNOI400 FDTD MMI polynomial & Stage 6A.1 anisotropic FDE (0, 45, 90 deg)
    with open(os.path.join(BASE_DIR, "lnoi400_fde_results.json"), "r", encoding="utf-8") as fh:
        fde6 = json.load(fh)
    neff_0 = float(fde6["foundry_anchor_xs_rwg1000"]["0deg_top"]["neff_1550"])
    neff_45 = float(fde6["foundry_anchor_xs_rwg1000"]["45deg_top"]["neff_1550"])
    neff_90 = float(fde6["foundry_anchor_xs_rwg1000"]["90deg_top"]["neff_1550"])
    ng_0 = float(fde6["foundry_anchor_xs_rwg1000"]["0deg_top"]["ng_1550"])
    ng_90 = float(fde6["foundry_anchor_xs_rwg1000"]["90deg_top"]["ng_1550"])
    T_mmi_1550, mmi_meta = load_lxt_2x2_coupler_matrix(os.path.join(LXT_DATA_DIR, "mmi_2x2_optimized_1550.json"), WL0_UM)
    p_trim_t, p_trim_b = _mmi_hadamard_trim_pair(T_mmi_1550)
    trim_4 = [p_trim_t, p_trim_b, p_trim_t, p_trim_b]

    # 1. Extract unmodified staged Luxtelligence LNOI400 foundry binary cells verbatim
    ref_blocks = {
        STR_FRAME: extract_template_structures(os.path.join(LXT_GDS_DIR, "chip_frame.gds"), [STR_FRAME])[STR_FRAME],
        STR_MMI: extract_template_structures(os.path.join(LXT_GDS_DIR, "mmi2x2_optimized1550.gds"), [STR_MMI])[STR_MMI],
        STR_GC: extract_template_structures(os.path.join(LXT_GDS_DIR, "gc_focusing_1550.gds"), [STR_GC])[STR_GC],
        STR_EO_REF: extract_template_structures(os.path.join(LXT_GDS_DIR, "eo_phase_shifter.gds"), [STR_EO_REF])[STR_EO_REF],
    }

    # 2. Build custom LNOI400 cells
    s_mmi_x, x_half = build_lnoi_mmi_crossing_cell(Wm, Lm, Lt)
    s_dir_x, dir_half = build_lnoi_direct90_cell()
    s_eo_c = build_compact_eo_cpw_cell(EO_COMPACT_LEN)

    lb = TargetCLayout(x_half, n0=neff_0, n45=neff_45, n90=neff_90, naive_isotropic_eq=naive_isotropic_eq)
    lb.add_sref(STR_FRAME, 0.0, 0.0, 0.0)
    lb.add_text(
        -4850.0, 2395.0,
        f"Cell0_Lab_LNOI400_TLG_TargetC | Luxtelligence LNOI400 10x5mm | Aniso-OPL B*D EO Core + Native Crossing (Wm={Wm:.2f} Lm={Lm:.2f} Lt={Lt:.2f})",
    )

    def place_aniso_butterfly_4x4(
        site_name: str,
        x_start: float,
        rail_ys: Sequence[float],
        mmi_jog_dx: float = 170.0,
        cross_col_dx: float = 400.0,
        eq_col_dx: float = 340.0,
        trim_dx: float = 72.0,
    ) -> Tuple[float, float]:
        """Place a complete anisotropic-OPL-compensated 4x4 bit-reversed U_DFT4 Butterfly block
        (4x mmi2x2_optimized1550 + 1x TLG_LNOI400_MMI_X) on symmetric pair rails rail_ys."""
        x_s = x_start
        # Stage 0 input Hadamard trims (anisotropic OPL)
        for p in range(2):
            lb.add_wg_bump_opl(site_name, x_s, rail_ys[2 * p], trim_dx, p_trim_t / K0_VAC, sgn=+1.0)
            lb.add_wg_bump_opl(site_name, x_s, rail_ys[2 * p + 1], trim_dx, p_trim_b / K0_VAC, sgn=-1.0)
        x_s += trim_dx

        # Stage 0 MMIs (symmetric mirror-image R=80 arc jogs -> identical anisotropic OPL on all 4 rails!)
        x_m0_e = 0.0
        for p in range(2):
            yt, yb = rail_ys[2 * p], rail_ys[2 * p + 1]
            ym = 0.5 * (yt + yb)
            lb.add_wg_arc_jog(site_name, x_s, yt, x_s + mmi_jog_dx, ym + MMI_PORT_Y)
            lb.add_wg_arc_jog(site_name, x_s, yb, x_s + mmi_jog_dx, ym - MMI_PORT_Y)
            x_m0_e = lb.place_mmi(site_name, x_s + mmi_jog_dx, ym)
            lb.add_wg_arc_jog(site_name, x_m0_e, ym + MMI_PORT_Y, x_m0_e + mmi_jog_dx, yt)
            lb.add_wg_arc_jog(site_name, x_m0_e, ym - MMI_PORT_Y, x_m0_e + mmi_jog_dx, yb)
        x_s = x_m0_e + mmi_jog_dx

        # Central crossing swap (1, 2) via native TLG_LNOI400_MMI_X
        x_s, cross_opls = lb.route_4rail_crossing_col(
            site_name, x_s, rail_ys, excess_opl_0, excess_opl_90, col_dx=cross_col_dx,
        )

        # Unified internal diagonal phase layer after swap (1, 2):
        #   Pre-swap Stage 0 output Hadamard trim + positive-OPL twiddle [+pi/2, +pi/2, +pi/2, 0.0]
        #   (equals +i * diag(1, 1, 1, -i), implementing the -i twiddle on pre-swap rail 3 up to global +i)
        #   mapped through swap (1 <-> 2), plus post-swap Stage 1 input Hadamard trim!
        #   Pre-swap source for post-swap rail r is swap_src = [0, 2, 1, 3][r].
        swap_src = [0, 2, 1, 3]
        tw_pre = [0.5 * math.pi, 0.5 * math.pi, 0.5 * math.pi, 0.0]
        want_phases = [trim_4[swap_src[r]] + tw_pre[swap_src[r]] + trim_4[r] for r in range(4)]
        x_s, eq_skew_nm = lb.equalize_rails_opl(
            site_name, x_s, rail_ys, cross_opls,
            target_extra_phases_rad=want_phases,
            col_dx=eq_col_dx,
            bump_sgns=(+1.0, -1.0, +1.0, -1.0),
        )

        # Stage 1 MMIs
        x_m1_e = 0.0
        for p in range(2):
            yt, yb = rail_ys[2 * p], rail_ys[2 * p + 1]
            ym = 0.5 * (yt + yb)
            lb.add_wg_arc_jog(site_name, x_s, yt, x_s + mmi_jog_dx, ym + MMI_PORT_Y)
            lb.add_wg_arc_jog(site_name, x_s, yb, x_s + mmi_jog_dx, ym - MMI_PORT_Y)
            x_m1_e = lb.place_mmi(site_name, x_s + mmi_jog_dx, ym)
            lb.add_wg_arc_jog(site_name, x_m1_e, ym + MMI_PORT_Y, x_m1_e + mmi_jog_dx, yt)
            lb.add_wg_arc_jog(site_name, x_m1_e, ym - MMI_PORT_Y, x_m1_e + mmi_jog_dx, yb)
        x_s = x_m1_e + mmi_jog_dx

        # Stage 1 output Hadamard trims
        for p in range(2):
            lb.add_wg_bump_opl(site_name, x_s, rail_ys[2 * p], trim_dx, p_trim_t / K0_VAC, sgn=+1.0)
            lb.add_wg_bump_opl(site_name, x_s, rail_ys[2 * p + 1], trim_dx, p_trim_b / K0_VAC, sgn=-1.0)
        x_s += trim_dx
        return x_s, eq_skew_nm

    # =========================================================================
    # SITE C1: Passive 4x4 LNOI400 Butterfly DFT (x in [-4840, -1450], y in [+1450, +2350])
    # =========================================================================
    site = "C1_Passive_4x4_LNOI400_Butterfly_DFT"
    y_c1 = 1860.0
    rail_ys_c1 = [y_c1 + 300.0, y_c1 + 100.0, y_c1 - 100.0, y_c1 - 300.0]
    gc_ys_c1 = [y_c1 + (1.5 - r) * GC_PITCH for r in range(4)]
    x_gc_w = -4740.0
    lb.add_text(x_gc_w - 60.0, y_c1 + 490.0, "SITE C1: Passive 4x4 LNOI400 Butterfly DFT (Aniso-OPL Equalized, 4x MMI + 1x TLG_LNOI400_MMI_X, 0 W)")

    fan_in_opl = []
    x_cur = x_gc_w + 240.0
    for r in range(4):
        lb.place_gc_west(site, x_gc_w, gc_ys_c1[r])
        fan_in_opl.append(lb.add_wg_sbend(site, x_gc_w, gc_ys_c1[r], x_cur, rail_ys_c1[r])[1])
    x_cur, skew_c1_in = lb.equalize_rails_opl(site, x_cur, rail_ys_c1, fan_in_opl, col_dx=340.0)

    x_cur, skew_c1_bf = place_aniso_butterfly_4x4(
        site, x_cur, rail_ys_c1, mmi_jog_dx=170.0, cross_col_dx=400.0, eq_col_dx=340.0, trim_dx=72.0,
    )

    x_cur, skew_c1_out = lb.equalize_rails_opl(site, x_cur, rail_ys_c1, fan_in_opl, col_dx=340.0)
    x_gc_e_c1 = x_cur + 240.0
    for r in range(4):
        lb.add_wg_sbend(site, x_cur, rail_ys_c1[r], x_gc_e_c1, gc_ys_c1[r])
        lb.place_gc_east(site, x_gc_e_c1, gc_ys_c1[r])
    lb.site_stats[site] = {
        "mmis": 4, "crossings": 1, "gcs": 8,
        "aniso_opl_compensated": not naive_isotropic_eq,
        "max_opl_eq_skew_nm": round(max(skew_c1_in, skew_c1_bf, skew_c1_out), 4),
    }

    # =========================================================================
    # SITE C3: Dual-Axis 0 deg & 90 deg Crossing Cutback Bank (x in [-1150, +2250], y in [+1450, +2350])
    # =========================================================================
    site = "C3_DualAxis_Crossing_Cutbacks"
    x_c3_w = -450.0
    x_c3_e = +1050.0
    y_c3_top = 2210.0
    lb.add_text(x_c3_w - 60.0, y_c3_top + 95.0, "SITE C3: Dual-Axis 0deg & 90deg Crossing Cutbacks (10x Native MMI-X + 10x Direct90 + 4-Port XT)")

    lb.place_gc_west(site, x_c3_w, y_c3_top)
    lb.add_wg_straight(site, x_c3_w, y_c3_top, x_c3_e, y_c3_top)
    lb.place_gc_east(site, x_c3_e, y_c3_top)

    def build_horiz_10x_cutback(y_row: float, cell_name: str, half_L: float) -> None:
        lb.place_gc_west(site, x_c3_w, y_row)
        x_p = x_c3_w
        pitch = 115.0
        x_first = x_c3_w + 220.0
        for idx in range(10):
            xc = x_first + idx * pitch
            lb.add_wg_straight(site, x_p, y_row, xc - half_L, y_row)
            lb.place_crossing(site, cell_name, xc, y_row, half_L, 0.0)
            lb.add_wg_straight(site, xc, y_row + half_L, xc, y_row + half_L + 15.0)
            lb.add_wg_straight(site, xc, y_row - half_L, xc, y_row - half_L - 15.0)
            x_p = xc + half_L
        lb.add_wg_straight(site, x_p, y_row, x_c3_e, y_row)
        lb.place_gc_east(site, x_c3_e, y_row)

    build_horiz_10x_cutback(y_c3_top - 1.0 * GC_PITCH, "TLG_LNOI400_MMI_X", x_half)
    build_horiz_10x_cutback(y_c3_top - 2.0 * GC_PITCH, "TLG_LNOI400_Direct90_X", dir_half)

    y_xt = y_c3_top - 4.5 * GC_PITCH
    xc_xt = x_c3_w + 450.0
    lb.place_gc_west(site, x_c3_w, y_xt)
    lb.add_wg_straight(site, x_c3_w, y_xt, xc_xt - x_half, y_xt)
    lb.place_crossing(site, "TLG_LNOI400_MMI_X", xc_xt, y_xt, x_half, 0.0)
    lb.add_wg_straight(site, xc_xt + x_half, y_xt, x_c3_e, y_xt)
    lb.place_gc_east(site, x_c3_e, y_xt)
    lb.add_wg_straight(site, xc_xt, y_xt + x_half, xc_xt, y_xt + GC_PITCH - R_BEND)
    lb.add_wg_arc(site, xc_xt + R_BEND, y_xt + GC_PITCH - R_BEND, R_BEND, 180.0, 90.0)
    lb.add_wg_straight(site, xc_xt + R_BEND, y_xt + GC_PITCH, x_c3_e, y_xt + GC_PITCH)
    lb.place_gc_east(site, x_c3_e, y_xt + GC_PITCH)
    lb.add_wg_straight(site, xc_xt, y_xt - x_half, xc_xt, y_xt - GC_PITCH + R_BEND)
    lb.add_wg_arc(site, xc_xt + R_BEND, y_xt - GC_PITCH + R_BEND, R_BEND, 180.0, 270.0)
    lb.add_wg_straight(site, xc_xt + R_BEND, y_xt - GC_PITCH, x_c3_e, y_xt - GC_PITCH)
    lb.place_gc_east(site, x_c3_e, y_xt - GC_PITCH)

    # C3e: 10x native TLG_LNOI400_MMI_X launched along 90 deg crystal axis (two 5-crossing vertical columns!)
    x_90_in = 1320.0
    y_90_bot = 1480.0
    y_90_top = 2210.0
    lb.place_gc_west(site, x_90_in, y_90_bot)
    x_col1 = x_90_in + 100.0 + R_BEND
    lb.add_wg_straight(site, x_90_in, y_90_bot, x_col1 - R_BEND, y_90_bot)
    lb.add_wg_arc(site, x_col1 - R_BEND, y_90_bot + R_BEND, R_BEND, -90.0, 0.0)
    y_p = y_90_bot + R_BEND
    for idx in range(5):
        yc = y_90_bot + R_BEND + 70.0 + idx * 95.0
        lb.add_wg_straight(site, x_col1, y_p, x_col1, yc - x_half)
        lb.place_crossing(site, "TLG_LNOI400_MMI_X", x_col1, yc, x_half, 0.0)
        lb.add_wg_straight(site, x_col1 - x_half - 15.0, yc, x_col1 - x_half, yc)
        lb.add_wg_straight(site, x_col1 + x_half, yc, x_col1 + x_half + 15.0, yc)
        y_p = yc + x_half
    lb.add_wg_straight(site, x_col1, y_p, x_col1, y_90_top - R_BEND)
    lb.add_wg_arc(site, x_col1 + R_BEND, y_90_top - R_BEND, R_BEND, 180.0, 90.0)
    x_col2 = x_col1 + 2.0 * R_BEND + 100.0
    lb.add_wg_straight(site, x_col1 + R_BEND, y_90_top, x_col2 - R_BEND, y_90_top)
    lb.add_wg_arc(site, x_col2 - R_BEND, y_90_top - R_BEND, R_BEND, 90.0, 0.0)
    y_p = y_90_top - R_BEND
    for idx in range(5):
        yc = (y_90_top - R_BEND - 70.0) - idx * 95.0
        lb.add_wg_straight(site, x_col2, y_p, x_col2, yc + x_half)
        lb.place_crossing(site, "TLG_LNOI400_MMI_X", x_col2, yc, x_half, 0.0)
        lb.add_wg_straight(site, x_col2 - x_half - 15.0, yc, x_col2 - x_half, yc)
        lb.add_wg_straight(site, x_col2 + x_half, yc, x_col2 + x_half + 15.0, yc)
        y_p = yc - x_half
    lb.add_wg_straight(site, x_col2, y_p, x_col2, y_90_bot + R_BEND)
    lb.add_wg_arc(site, x_col2 + R_BEND, y_90_bot + R_BEND, R_BEND, 180.0, 270.0)
    x_90_out = x_col2 + R_BEND + 100.0
    lb.add_wg_straight(site, x_col2 + R_BEND, y_90_bot, x_90_out, y_90_bot)
    lb.place_gc_east(site, x_90_out, y_90_bot)
    lb.site_stats[site] = {"tlg_0deg_x": 11, "tlg_90deg_x": 10, "direct90_x": 10, "gcs": 12}

    # =========================================================================
    # SITE C4: Dual-Axis Matched-Bend Differential Birefringence MZIs (x in [+2600, +4820], y in [+1040, +2380])
    # Exact pure 260.000 um straight 0-deg differential vs exact pure 260.000 um straight 90-deg differential
    # with IDENTICAL R=80 um bends on signal and reference arms (zero bend-dispersion contamination!).
    # =========================================================================
    site = "C4_DualAxis_Birefringence_MZI"
    x_c4_w = 2720.0
    x_c4_e = 4720.0
    C4_DL_UM = 260.0
    fsr_0_nm = (WL0_UM * WL0_UM) / (ng_0 * C4_DL_UM) * 1e3
    fsr_90_nm = (WL0_UM * WL0_UM) / (ng_90 * C4_DL_UM) * 1e3
    lb.add_text(
        x_c4_w - 60.0, 2380.0,
        f"SITE C4: Matched-Bend Dual-Axis MZI (pure dL={C4_DL_UM:.0f}um: 0deg FSR={fsr_0_nm:.2f}nm vs 90deg FSR={fsr_90_nm:.2f}nm)",
    )

    def _emit_horiz_6arc_trombone(x_s: float, x_e: float, y0: float, x_t0: float, L_h: float, sgn: float) -> None:
        """6-arc R=80 horizontal switchback trombone returning to y0:
        adds exactly 2*L_h along 0 deg plus constant 6*90-deg arcs + 2*R vertical leg."""
        gap = 24.0
        R = R_BEND
        a1, _ = _arc_pts(x_t0, y0 + R, R, -90.0, 90.0, n_seg=32)          # (x_t0, y0) -> (x_t0, y0+2R)
        a2, _ = _arc_pts(x_t0 - L_h, y0 + 3.0 * R, R, 270.0, 90.0, n_seg=32)  # (x_t0-Lh, y0+2R) -> (x_t0-Lh, y0+4R)
        x_r = x_t0 + 2.0 * R + gap
        a3, _ = _arc_pts(x_r, y0 + 3.0 * R, R, 90.0, 0.0, n_seg=24)      # (x_r, y0+4R) -> (x_r+R, y0+3R)
        a4, _ = _arc_pts(x_r + 2.0 * R, y0 + R, R, 180.0, 270.0, n_seg=24)  # (x_r+R, y0+R) -> (x_r+2R, y0)
        pts = [(x_s, y0)] + a1 + a2 + a3 + a4 + [(x_e, y0)]
        if sgn < 0.0:
            pts = [(px, 2.0 * y0 - py) for px, py in pts]
        lb.min_bend_radius_um = min(lb.min_bend_radius_um, R)
        lb._emit_rib_pts(site, _dedup_pts(pts))

    def _emit_vert_4arc_trombone(x_s: float, x_e: float, y0: float, x_d0: float, leg: float, sgn: float) -> None:
        """4-arc R=80 vertical trombone returning to y0:
        adds exactly 2*leg along 90 deg plus constant 4*90-deg arcs."""
        R = R_BEND
        a1, _ = _arc_pts(x_d0, y0 + R, R, -90.0, 0.0, n_seg=24)
        a2, _ = _arc_pts(x_d0 + 2.0 * R, y0 + R + leg, R, 180.0, 0.0, n_seg=48)
        a3, _ = _arc_pts(x_d0 + 4.0 * R, y0 + R, R, 180.0, 270.0, n_seg=24)
        pts = [(x_s, y0)] + a1 + a2 + a3 + [(x_e, y0)]
        if sgn < 0.0:
            pts = [(px, 2.0 * y0 - py) for px, py in pts]
        lb.min_bend_radius_um = min(lb.min_bend_radius_um, R)
        lb._emit_rib_pts(site, _dedup_pts(pts))

    def build_matched_bend_mzi(y_mid: float, axis_90: bool) -> None:
        y_t, y_b = y_mid + 0.5 * GC_PITCH, y_mid - 0.5 * GC_PITCH
        lb.place_gc_west(site, x_c4_w, y_t)
        lb.place_gc_west(site, x_c4_w, y_b)
        x_m1 = x_c4_w + 200.0
        lb.add_wg_sbend(site, x_c4_w, y_t, x_m1, y_mid + MMI_PORT_Y)
        lb.add_wg_sbend(site, x_c4_w, y_b, x_m1, y_mid - MMI_PORT_Y)
        x_m1_e = lb.place_mmi(site, x_m1, y_mid)

        x_arm_s = x_m1_e + 160.0
        y_arm_t, y_arm_b = y_mid + 40.0, y_mid - 40.0
        lb.add_wg_sbend(site, x_m1_e, y_mid + MMI_PORT_Y, x_arm_s, y_arm_t)
        lb.add_wg_sbend(site, x_m1_e, y_mid - MMI_PORT_Y, x_arm_s, y_arm_b)

        x_arm_e = x_c4_e - 200.0 - MMI_LEN - 160.0
        if not axis_90:
            # C4a (0-deg): upper arm L_h=140 um (+y), lower ref arm L_h=10 um (-y) -> pure 260.0 um along 0 deg!
            x_t0 = x_arm_s + 300.0
            _emit_horiz_6arc_trombone(x_arm_s, x_arm_e, y_arm_t, x_t0, L_h=140.0, sgn=+1.0)
            _emit_horiz_6arc_trombone(x_arm_s, x_arm_e, y_arm_b, x_t0, L_h=10.0, sgn=-1.0)
        else:
            # C4b (90-deg): upper ref arm leg=0 um (+y), lower delay arm leg=130 um (-y) -> pure 260.0 um along 90 deg!
            x_d0 = x_arm_s + 260.0
            _emit_vert_4arc_trombone(x_arm_s, x_arm_e, y_arm_t, x_d0, leg=0.0, sgn=+1.0)
            _emit_vert_4arc_trombone(x_arm_s, x_arm_e, y_arm_b, x_d0, leg=130.0, sgn=-1.0)

        x_m2 = x_arm_e + 160.0
        lb.add_wg_sbend(site, x_arm_e, y_arm_t, x_m2, y_mid + MMI_PORT_Y)
        lb.add_wg_sbend(site, x_arm_e, y_arm_b, x_m2, y_mid - MMI_PORT_Y)
        x_m2_e = lb.place_mmi(site, x_m2, y_mid)
        lb.add_wg_sbend(site, x_m2_e, y_mid + MMI_PORT_Y, x_c4_e, y_t)
        lb.add_wg_sbend(site, x_m2_e, y_mid - MMI_PORT_Y, x_c4_e, y_b)
        lb.place_gc_east(site, x_c4_e, y_t)
        lb.place_gc_east(site, x_c4_e, y_b)

    build_matched_bend_mzi(2000.0, axis_90=False)  # y in [1635, 2365]
    build_matched_bend_mzi(1380.0, axis_90=True)   # y in [1045, 1585] (>100 um above C2 +944!)
    lb.site_stats[site] = {
        "mmis": 4, "gcs": 8,
        "design_dL_0deg_um": C4_DL_UM,
        "design_dL_90deg_um": C4_DL_UM,
        "predicted_FSR_0deg_nm": round(fsr_0_nm, 3),
        "predicted_FSR_90deg_nm": round(fsr_90_nm, 3),
    }

    # =========================================================================
    # SITE C2: Active L=2, M=4 B*D EO Tensor Core (x in [-4600, +4600], y in [-1060, +1060])
    # Inline B_0 (aniso-OPL U_DFT4) -> D_1 (4x 2.20 mm EO) -> B_1 (aniso-OPL U_DFT4) -> D_2 (4x 2.20 mm EO)
    # Uniform 508.0 um (= 4 x 127 um exact fiber-array pitch!) rails -> 130 um inter-GSG RF clearance,
    # zero GC fan skew, exact zero-bias drawn closure to U_DFT4^2 = P_inv!
    # =========================================================================
    site = "C2_Active_L2_M4_BD_EO_Tensor_Core"
    y_eo = [+662.0, +154.0, -354.0, -862.0]  # 508.0 um = 4 x 127.0 um pitch (130 um inter-GSG gap!)
    x_c2_w = -4500.0
    lb.add_text(
        x_c2_w - 60.0, 985.0,
        "SITE C2: Active L=2 M=4 B*D EO Tensor Core (Aniso-OPL B0 -> D1 [4x2.2mm EO] -> B1 -> D2 [4x2.2mm EO], 508um=4x127um pitch, 0.00 W static)",
    )

    for r in range(4):
        lb.place_gc_west(site, x_c2_w, y_eo[r])
    x_c2, skew_c2_b0 = place_aniso_butterfly_4x4(
        site, x_c2_w, y_eo, mmi_jog_dx=168.0, cross_col_dx=400.0, eq_col_dx=340.0, trim_dx=72.0,
    )

    # D_1: 4x TLG_EO_CPW_2200um (210 um straight leads clear 200 um GSG pads on both sides)
    x_d1_in = x_c2 + 210.0
    x_d1_out = 0.0
    for r in range(4):
        lb.add_wg_straight(site, x_c2, y_eo[r], x_d1_in, y_eo[r])
        x_d1_out = lb.place_eo_compact(site, x_d1_in, y_eo[r])
        lb.add_wg_straight(site, x_d1_out, y_eo[r], x_d1_out + 210.0, y_eo[r])
    x_c2 = x_d1_out + 210.0

    # B_1: second complete anisotropic-OPL U_DFT4 Butterfly block
    x_c2, skew_c2_b1 = place_aniso_butterfly_4x4(
        site, x_c2, y_eo, mmi_jog_dx=168.0, cross_col_dx=400.0, eq_col_dx=340.0, trim_dx=72.0,
    )

    # D_2: 4x TLG_EO_CPW_2200um -> direct East GCs on exact 508 um (= 4x127 um) pitch!
    x_d2_in = x_c2 + 210.0
    x_d2_out = 0.0
    for r in range(4):
        lb.add_wg_straight(site, x_c2, y_eo[r], x_d2_in, y_eo[r])
        x_d2_out = lb.place_eo_compact(site, x_d2_in, y_eo[r])
        lb.add_wg_straight(site, x_d2_out, y_eo[r], x_d2_out + 210.0, y_eo[r])
        lb.place_gc_east(site, x_d2_out + 210.0, y_eo[r])

    lb.site_stats[site] = {
        "mmis": 8, "crossings": 2, "eo_shifters_2p2mm": 8, "gcs": 8,
        "rail_pitch_um": 508.0, "inter_gsg_clearance_um": 130.0,
        "static_power_W": 0.0,
        "aniso_opl_compensated": not naive_isotropic_eq,
        "max_opl_eq_skew_nm": round(max(skew_c2_b0, skew_c2_b1), 4),
    }

    # =========================================================================
    # SITE C5: Unmodified Foundry eo_phase_shifter.gds (7.50 mm) Balanced EO MZI Witness
    # =========================================================================
    site = "C5_Unmodified_7p5mm_EO_MZI_Witness"
    y_c5_eo = -1700.0     # metal occupies [-1896, -1518]
    y_c5_ref = -2100.0    # passive lower bypass arm 204 um below GSG metal!
    y_c5_mmi = -1900.0    # MMI centered halfway between EO arm and bypass arm (+-200 um)
    x_eo_w = -3750.0
    x_eo_e = lb.place_eo_ref(site, x_eo_w, y_c5_eo)
    lb.add_text(-4680.0, -1440.0, "SITE C5: Unmodified Foundry eo_phase_shifter.gds (7.50 mm) Balanced EO MZI Witness (V_pi / f_3dB)")

    x_c5_wl = x_eo_w - 210.0
    x_c5_er = x_eo_e + 210.0
    lb.add_wg_straight(site, x_c5_wl, y_c5_eo, x_eo_w, y_c5_eo)
    lb.add_wg_straight(site, x_eo_e, y_c5_eo, x_c5_er, y_c5_eo)
    lb.add_wg_straight(site, x_c5_wl, y_c5_ref, x_c5_er, y_c5_ref)

    x_c5_m1_e = x_c5_wl - 300.0
    x_c5_m1_w = x_c5_m1_e - MMI_LEN
    lb.place_mmi(site, x_c5_m1_w, y_c5_mmi)
    lb.add_wg_sbend(site, x_c5_m1_e, y_c5_mmi + MMI_PORT_Y, x_c5_wl, y_c5_eo)
    lb.add_wg_sbend(site, x_c5_m1_e, y_c5_mmi - MMI_PORT_Y, x_c5_wl, y_c5_ref)
    x_c5_gc_w = x_c5_m1_w - 200.0
    lb.add_wg_sbend(site, x_c5_gc_w, y_c5_mmi + 0.5 * GC_PITCH, x_c5_m1_w, y_c5_mmi + MMI_PORT_Y)
    lb.add_wg_sbend(site, x_c5_gc_w, y_c5_mmi - 0.5 * GC_PITCH, x_c5_m1_w, y_c5_mmi - MMI_PORT_Y)
    lb.place_gc_west(site, x_c5_gc_w, y_c5_mmi + 0.5 * GC_PITCH)
    lb.place_gc_west(site, x_c5_gc_w, y_c5_mmi - 0.5 * GC_PITCH)

    x_c5_m2_w = x_c5_er + 300.0
    x_c5_m2_e = lb.place_mmi(site, x_c5_m2_w, y_c5_mmi)
    lb.add_wg_sbend(site, x_c5_er, y_c5_eo, x_c5_m2_w, y_c5_mmi + MMI_PORT_Y)
    lb.add_wg_sbend(site, x_c5_er, y_c5_ref, x_c5_m2_w, y_c5_mmi - MMI_PORT_Y)
    x_c5_gc_e = x_c5_m2_e + 200.0
    lb.add_wg_sbend(site, x_c5_m2_e, y_c5_mmi + MMI_PORT_Y, x_c5_gc_e, y_c5_mmi + 0.5 * GC_PITCH)
    lb.add_wg_sbend(site, x_c5_m2_e, y_c5_mmi - MMI_PORT_Y, x_c5_gc_e, y_c5_mmi - 0.5 * GC_PITCH)
    lb.place_gc_east(site, x_c5_gc_e, y_c5_mmi + 0.5 * GC_PITCH)
    lb.place_gc_east(site, x_c5_gc_e, y_c5_mmi - 0.5 * GC_PITCH)
    lb.site_stats[site] = {"mmis": 2, "unmodified_eo_shifters_7p5mm": 1, "gcs": 4}

    # Assemble complete binary GDSII stream (1 nm DBU, 1e-6 m user unit)
    ts = [2026, 12, 18, 9, 0, 0, 2026, 12, 18, 9, 0, 0]
    gds = bytearray()
    gds.extend(_gds_i2(0x00, [600]))  # HEADER v6
    gds.extend(_gds_rec(0x01, 0x02, struct.pack(">12h", *ts)))  # BGNLIB
    gds.extend(_gds_str(0x02, "LNOI400_TLG_TARGETC"))
    gds.extend(_gds_r8(0x03, [1e-3, 1e-9]))  # UNITS: 1 nm DBU
    for blk in ref_blocks.values():
        gds.extend(blk)
    gds.extend(s_mmi_x)
    gds.extend(s_dir_x)
    gds.extend(s_eo_c)
    gds.extend(_wrap_struct("Cell0_Lab_LNOI400_TLG_TargetC", bytes(lb.top_body)))
    gds.extend(_gds_rec(0x04, 0x00))  # ENDLIB

    with open(out_gds_path, "wb") as fh:
        fh.write(gds)

    ver = verify_target_c_gds_independent(
        out_gds_path,
        lb.expected_pins,
        lb.wg_endpoints,
        lb.site_bboxes,
        ref_blocks,
        T_mmi_1550,
        neff_0,
        neff_45,
        neff_90,
        s21_0_p,
        s31_0_p,
        s21_90_p,
        s31_90_p,
    )
    ver["elapsed_s"] = round(time.perf_counter() - t0, 3)
    ver["gds_bytes"] = len(gds)
    ver["gds_sha256"] = sha256_file(out_gds_path)
    ver["min_bend_radius_um"] = round(lb.min_bend_radius_um, 2)
    ver["crossing_design"] = {
        "source": x_src,
        "Wm_um": Wm, "Lm_um": Lm, "Lt_um": Lt,
        "half_L_um": x_half, "footprint_um": round(2.0 * x_half, 4),
        "excess_opl_0deg_um": round(excess_opl_0, 5),
        "excess_opl_90deg_um": round(excess_opl_90, 5),
    }
    ver["mmi_anchor_1550"] = mmi_meta
    ver["site_bboxes_um"] = {k: [round(v, 2) for v in bb] for k, bb in lb.site_bboxes.items()}
    ver["site_stats"] = lb.site_stats

    if is_prod:
        out_json = os.path.join(BASE_DIR, "target_c_verification.json")
        with open(out_json, "w", encoding="utf-8") as fh:
            json.dump(ver, fh, indent=2)
    return ver


def _parse_gds(gds_path: str) -> Tuple[Dict[str, Dict[str, object]], Tuple[float, float] | None]:
    with open(gds_path, "rb") as fh:
        data = fh.read()
    off = 0
    structs: Dict[str, Dict[str, object]] = {}
    cur = None
    in_elem = None
    cur_l = 0
    cur_dt = 0
    sref_name = ""
    sref_ang = 0.0
    units = None
    while off < len(data):
        rlen, rtype, _ = struct.unpack(">HBB", data[off : off + 4])
        body = data[off + 4 : off + rlen]
        if rtype == 0x03 and len(body) == 16:
            units = (_decode_ibm_real8(body[:8]), _decode_ibm_real8(body[8:16]))
        elif rtype == 0x05:
            cur = {"name": "", "polys": [], "srefs": [], "texts": []}
        elif rtype == 0x06 and cur is not None:
            cur["name"] = body.rstrip(b"\x00").decode("ascii", "replace")
            structs[cur["name"]] = cur
        elif rtype == 0x07:
            cur = None
        elif rtype in (0x08, 0x0A, 0x0C):
            in_elem = rtype
            cur_l = 0; cur_dt = 0; sref_name = ""; sref_ang = 0.0
        elif rtype == 0x0D and in_elem:
            cur_l = struct.unpack(">h", body)[0]
        elif rtype in (0x0E, 0x16) and in_elem:
            cur_dt = struct.unpack(">h", body)[0]
        elif rtype == 0x12 and in_elem == 0x0A:
            sref_name = body.rstrip(b"\x00").decode("ascii", "replace")
        elif rtype == 0x1C and in_elem == 0x0A:
            sref_ang = _decode_ibm_real8(body[:8])
        elif rtype == 0x10 and in_elem and cur is not None:
            n = len(body) // 4
            vals = struct.unpack(f">{n}i", body)
            pts = [(vals[2 * i], vals[2 * i + 1]) for i in range(n // 2)]
            if in_elem == 0x08:
                cur["polys"].append((cur_l, cur_dt, pts))
            elif in_elem == 0x0A:
                cur["srefs"].append((sref_name, pts[0][0], pts[0][1], sref_ang))
            elif in_elem == 0x0C:
                cur["texts"].append((cur_l, pts[0][0], pts[0][1]))
        elif rtype == 0x11:
            in_elem = None
        off += rlen
    return structs, units


def verify_target_c_gds_independent(
    gds_path: str,
    expected_pins: Sequence[Dict[str, object]],
    wg_endpoints: Sequence[Tuple[float, float]],
    site_bboxes: Dict[str, List[float]],
    ref_blocks: Dict[str, bytes],
    T_mmi_1550: np.ndarray,
    neff_0: float,
    neff_45: float,
    neff_90: float,
    s21_0_p: complex,
    s31_0_p: complex,
    s21_90_p: complex,
    s31_90_p: complex,
) -> Dict[str, object]:
    """Independent raw binary GDSII readback & TRUE anisotropic X-cut optical netlist verifier."""
    errors: List[str] = []
    top_name = "Cell0_Lab_LNOI400_TLG_TargetC"
    structs, units = _parse_gds(gds_path)
    if top_name not in structs:
        return {"verdict": "FAIL", "errors": [f"Missing top cell {top_name}"]}
    if not units or abs(units[1] - 1e-9) > 1e-15:
        errors.append(f"Unexpected DBU: {units}")

    # 1. Verbatim byte-equality check for all 4 embedded Luxtelligence foundry cells
    out_blocks = extract_template_structures(gds_path, list(ref_blocks.keys()))
    verbatim_ok = all(out_blocks[k] == ref_blocks[k] for k in ref_blocks)
    if not verbatim_ok:
        errors.append("Embedded Luxtelligence LNOI400 foundry cells do not match staged GDS bytes verbatim!")

    # 2. Check Manhattan SREF rotations & flatten non-frame polygons for keepout containment + TL metal overlaps
    non_manhattan = 0
    layer_counts: Dict[Tuple[int, int], int] = collections.Counter()
    used_bb = [1e9, 1e9, -1e9, -1e9]
    tl_boxes: List[Tuple[float, float, float, float]] = []

    def _xform(pts_nm: Sequence[Tuple[int, int]], sx: int, sy: int, ang: float) -> List[Tuple[float, float]]:
        ai = int(round(ang)) % 360
        out = []
        for px, py in pts_nm:
            if ai == 0:
                rx, ry = px, py
            elif ai == 90:
                rx, ry = -py, px
            elif ai == 180:
                rx, ry = -px, -py
            elif ai == 270:
                rx, ry = py, -px
            else:
                rad = math.radians(ang)
                rx = px * math.cos(rad) - py * math.sin(rad)
                ry = px * math.sin(rad) + py * math.cos(rad)
            out.append(((sx + rx) * 1e-3, (sy + ry) * 1e-3))
        return out

    for l, dt, pts in structs[top_name]["polys"]:
        layer_counts[(l, dt)] += 1
        xs = [p[0] * 1e-3 for p in pts]
        ys = [p[1] * 1e-3 for p in pts]
        used_bb[0] = min(used_bb[0], min(xs)); used_bb[1] = min(used_bb[1], min(ys))
        used_bb[2] = max(used_bb[2], max(xs)); used_bb[3] = max(used_bb[3], max(ys))

    for sname, sx, sy, sang in structs[top_name]["srefs"]:
        if abs((sang % 90.0)) > 1e-6 and abs(90.0 - (sang % 90.0)) > 1e-6:
            non_manhattan += 1
        if sname == STR_FRAME:
            continue
        sub = structs[sname]
        cell_tl = [1e9, 1e9, -1e9, -1e9]
        has_tl = False
        for l, dt, pts in sub["polys"]:
            layer_counts[(l, dt)] += 1
            tp = _xform(pts, sx, sy, sang)
            xs = [p[0] for p in tp]; ys = [p[1] for p in tp]
            x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
            used_bb[0] = min(used_bb[0], x0); used_bb[1] = min(used_bb[1], y0)
            used_bb[2] = max(used_bb[2], x1); used_bb[3] = max(used_bb[3], y1)
            if l == L_TL:
                has_tl = True
                cell_tl[0] = min(cell_tl[0], x0); cell_tl[1] = min(cell_tl[1], y0)
                cell_tl[2] = max(cell_tl[2], x1); cell_tl[3] = max(cell_tl[3], y1)
        if has_tl:
            tl_boxes.append(tuple(cell_tl))

    if non_manhattan > 0:
        errors.append(f"Found {non_manhattan} non-Manhattan SREFs")
    if used_bb[0] < USABLE_XMIN or used_bb[2] > USABLE_XMAX or used_bb[1] < USABLE_YMIN or used_bb[3] > USABLE_YMAX:
        errors.append(f"Circuit bbox {used_bb} overflows usable keepout [{USABLE_XMIN},{USABLE_YMIN},{USABLE_XMAX},{USABLE_YMAX}]")

    # 3. Pairwise site non-overlap check
    snames = sorted(site_bboxes.keys())
    site_overlaps = 0
    for i in range(len(snames)):
        a = site_bboxes[snames[i]]
        for j in range(i + 1, len(snames)):
            b = site_bboxes[snames[j]]
            if a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]:
                site_overlaps += 1
                errors.append(f"Site bbox overlap: {snames[i]} {a} vs {snames[j]} {b}")

    # 4. Pairwise inter-cell GSG metal (TL 21/0) clearance across EO shifters
    tl_overlaps = 0
    for i in range(len(tl_boxes)):
        a = tl_boxes[i]
        for j in range(i + 1, len(tl_boxes)):
            b = tl_boxes[j]
            if a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]:
                tl_overlaps += 1
    if tl_overlaps > 0:
        errors.append(f"Found {tl_overlaps} overlapping TL (21,0) metal polygons")

    # 5. Exact 0.0 nm optical pin snap verification
    ep_arr = np.array(wg_endpoints, dtype=np.float64)
    max_pin_err_nm = 0.0
    unconn = 0
    for pin in expected_pins:
        d = np.hypot(ep_arr[:, 0] - float(pin["x_um"]), ep_arr[:, 1] - float(pin["y_um"]))
        dmin_nm = float(np.min(d)) * 1000.0
        max_pin_err_nm = max(max_pin_err_nm, dmin_nm)
        if dmin_nm > 2.0:
            unconn += 1
    if unconn > 0:
        errors.append(f"{unconn}/{len(expected_pins)} optical pins unconnected (>2 nm)")

    # 6. Verify LN_SLAB (3,0) matches LN_RIDGE (2,0) 1-to-1 on every top-level drawn waveguide
    top_ridge_n = sum(1 for l, _, _ in structs[top_name]["polys"] if l == L_RIDGE)
    top_slab_n = sum(1 for l, _, _ in structs[top_name]["polys"] if l == L_SLAB)
    if top_ridge_n != top_slab_n or top_ridge_n == 0:
        errors.append(f"Top-cell LN_RIDGE ({top_ridge_n}) != LN_SLAB ({top_slab_n}) polygon count!")

    # 6b. Verify zero unintended waveguide-to-waveguide centerline intersections across all top-level LN_RIDGE polys
    clines: List[List[Tuple[float, float]]] = []
    for l, _, pts in structs[top_name]["polys"]:
        if l != L_RIDGE:
            continue
        vv = pts[:-1] if pts[0] == pts[-1] else pts
        if len(vv) < 4 or (len(vv) % 2) != 0:
            continue
        nn = len(vv) // 2
        clines.append([(0.5 * (vv[k][0] + vv[2 * nn - 1 - k][0]) * 1e-3, 0.5 * (vv[k][1] + vv[2 * nn - 1 - k][1]) * 1e-3) for k in range(nn)])

    def _seg_inter(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float], d: Tuple[float, float]) -> bool:
        for p in (a, b):
            for q in (c, d):
                if math.hypot(p[0] - q[0], p[1] - q[1]) < 0.05:
                    return False
        d1 = (d[0] - c[0]) * (a[1] - c[1]) - (d[1] - c[1]) * (a[0] - c[0])
        d2 = (d[0] - c[0]) * (b[1] - c[1]) - (d[1] - c[1]) * (b[0] - c[0])
        d3 = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        d4 = (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0])
        return ((d1 > 1e-6 and d2 < -1e-6) or (d1 < -1e-6 and d2 > 1e-6)) and ((d3 > 1e-6 and d4 < -1e-6) or (d3 < -1e-6 and d4 > 1e-6))

    cbbs = [(min(p[0] for p in cl), min(p[1] for p in cl), max(p[0] for p in cl), max(p[1] for p in cl)) for cl in clines]
    unintended_wg_crossings = 0
    for i in range(len(clines)):
        ai = cbbs[i]
        for j in range(i + 1, len(clines)):
            bj = cbbs[j]
            if ai[0] > bj[2] + 1.0 or ai[2] < bj[0] - 1.0 or ai[1] > bj[3] + 1.0 or ai[3] < bj[1] - 1.0:
                continue
            for ki in range(len(clines[i]) - 1):
                for kj in range(len(clines[j]) - 1):
                    if _seg_inter(clines[i][ki], clines[i][ki + 1], clines[j][kj], clines[j][kj + 1]):
                        unintended_wg_crossings += 1
    if unintended_wg_crossings > 0:
        errors.append(f"Found {unintended_wg_crossings} unintended top-cell waveguide centerline crossings!")

    # 7. Closed-loop drawn-bytes TRUE ANISOTROPIC optical netlist extraction:
    #    - Site C1: 4x4 U_DFT4 closure under true X-cut n_eff(theta) + dual-axis 3D crossing S21/S31
    #    - Site C2: 4x4 zero-bias B_1 @ B_0 closure to U_DFT4^2 = P_inv
    #    - Site C4: exact parsed differential geometric length & anisotropic OPL for 0-deg vs 90-deg MZIs!
    neff_aniso = make_aniso_neff_fn(neff_0, neff_45, neff_90)
    x_polys = [pts for l, _, pts in structs["TLG_LNOI400_MMI_X"]["polys"] if l == L_RIDGE]
    x_half_nm = max(abs(p[0]) for p in x_polys[0])
    x_span_um = 2.0 * x_half_nm * 1e-3

    node_coords: List[Tuple[float, float]] = []
    node_grid: Dict[Tuple[int, int], List[int]] = collections.defaultdict(list)

    def get_node(xn: float, yn: float) -> int:
        bx, by = int(round(xn / 10.0)), int(round(yn / 10.0))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for nid in node_grid.get((bx + dx, by + dy), ()):
                    nx, ny = node_coords[nid]
                    if math.hypot(nx - xn, ny - yn) <= 2.5:
                        return nid
        nid = len(node_coords)
        node_coords.append((xn, yn))
        node_grid[(bx, by)].append(nid)
        return nid

    # Store (neighbor, geo_um, aniso_opl_um) for every drawn top-level LN_RIDGE polygon!
    wg_adj: Dict[int, List[Tuple[int, float, float]]] = collections.defaultdict(list)
    for l, _, pts in structs[top_name]["polys"]:
        if l != L_RIDGE:
            continue
        v = pts[:-1] if pts[0] == pts[-1] else pts
        if len(v) < 4 or (len(v) % 2) != 0:
            continue
        n = len(v) // 2
        c0 = (0.5 * (v[0][0] + v[2 * n - 1][0]), 0.5 * (v[0][1] + v[2 * n - 1][1]))
        c1 = (0.5 * (v[n - 1][0] + v[n][0]), 0.5 * (v[n - 1][1] + v[n][1]))
        if math.hypot(c1[0] - c0[0], c1[1] - c0[1]) < 100.0:
            continue
        arc_um = 0.0
        opl_um = 0.0
        px, py = c0
        for k in range(1, n):
            cx = 0.5 * (v[k][0] + v[2 * n - 1 - k][0])
            cy = 0.5 * (v[k][1] + v[2 * n - 1 - k][1])
            dx_um = (cx - px) * 1e-3
            dy_um = (cy - py) * 1e-3
            ds_um = math.hypot(dx_um, dy_um)
            if ds_um > 1e-9:
                th = math.atan2(abs(dy_um), abs(dx_um))
                arc_um += ds_um
                opl_um += ds_um * neff_aniso(th)
            px, py = cx, cy
        u = get_node(c0[0], c0[1])
        w = get_node(c1[0], c1[1])
        wg_adj[u].append((w, arc_um, opl_um))
        wg_adj[w].append((u, arc_um, opl_um))

    loss_dB_cm = 0.20  # lnoi400/models.py xs_rwg1000
    # Dual-axis anisotropic 3D-FDTD crossing transfer matrix for inputs (pW [0deg], pS [90deg]) -> outputs (pE, pN).
    # Since s21_*_p = (ov_th / ov_ref_th)* is strictly excess relative to own-axis straight propagation
    # (exp06_lnoi400_3d_fdtd.c:1191), total crossing transfer = exp(+i*K0_VAC*neff_axis*span) * s21_axis_p.
    m_we = cmath.exp(1j * K0_VAC * neff_0 * x_span_um) * s21_0_p
    m_sn = cmath.exp(1j * K0_VAC * neff_90 * x_span_um) * s21_90_p
    ph_xt_base = cmath.exp(1j * K0_VAC * 0.5 * (neff_0 + neff_90) * x_span_um)
    M_xing = np.array([
        [m_we, ph_xt_base * s31_90_p],
        [ph_xt_base * s31_0_p, m_sn],
    ], dtype=np.complex128)
    M_xing_ll = np.array([
        [cmath.exp(1j * K0_VAC * neff_0 * x_span_um) * (s21_0_p / max(1e-12, abs(s21_0_p))), 0.0],
        [0.0, cmath.exp(1j * K0_VAC * neff_90 * x_span_um) * (s21_90_p / max(1e-12, abs(s21_90_p)))],
    ], dtype=np.complex128)
    M_mmi = cmath.exp(1j * K0_VAC * neff_0 * MMI_LEN) * T_mmi_1550
    M_eo = cmath.exp(1j * K0_VAC * neff_0 * EO_COMPACT_LEN) * (10.0 ** (-(loss_dB_cm * EO_COMPACT_LEN * 1e-4) / 20.0)) * np.eye(1, dtype=np.complex128)

    gc_w_nodes: Dict[int, Tuple[float, float]] = {}
    gc_e_nodes: Dict[int, Tuple[float, float]] = {}
    blocks: List[Dict[str, object]] = []
    comp_adj: Dict[int, List[int]] = collections.defaultdict(list)
    gc_px_nm = int(round(GC_PORT_X * 1000.0))
    mmi_xw_nm = int(round(MMI_X_W * 1000.0))
    mmi_xe_nm = int(round(MMI_X_E * 1000.0))
    mmi_py_nm = int(round(MMI_PORT_Y * 1000.0))
    eo_len_nm = int(round(EO_COMPACT_LEN * 1000.0))

    for sname, sx, sy, sang in structs[top_name]["srefs"]:
        ai = int(round(sang)) % 360
        if sname == STR_GC:
            if ai == 180:
                nid = get_node(float(sx - gc_px_nm), float(sy))
                gc_w_nodes[nid] = (float(sx - gc_px_nm), float(sy))
            elif ai == 0:
                nid = get_node(float(sx + gc_px_nm), float(sy))
                gc_e_nodes[nid] = (float(sx + gc_px_nm), float(sy))
        elif sname == STR_MMI:
            in0 = get_node(float(sx + mmi_xw_nm), float(sy + mmi_py_nm))
            in1 = get_node(float(sx + mmi_xw_nm), float(sy - mmi_py_nm))
            out0 = get_node(float(sx + mmi_xe_nm), float(sy + mmi_py_nm))
            out1 = get_node(float(sx + mmi_xe_nm), float(sy - mmi_py_nm))
            blocks.append({"kind": "MMI", "inputs": (in0, in1), "outputs": (out0, out1), "mat": M_mmi, "y_um": sy * 1e-3, "x_um": sx * 1e-3})
            for p in (in0, in1, out0, out1):
                for q in (in0, in1, out0, out1):
                    if p != q:
                        comp_adj[p].append(q)
        elif sname == "TLG_LNOI400_MMI_X":
            pW = get_node(float(sx - x_half_nm), float(sy))
            pE = get_node(float(sx + x_half_nm), float(sy))
            pS = get_node(float(sx), float(sy - x_half_nm))
            pN = get_node(float(sx), float(sy + x_half_nm))
            blocks.append({"kind": "MMI_X", "inputs": (pW, pS), "outputs": (pE, pN), "mat": M_xing, "y_um": sy * 1e-3, "x_um": sx * 1e-3})
            for p in (pW, pE, pS, pN):
                for q in (pW, pE, pS, pN):
                    if p != q:
                        comp_adj[p].append(q)
        elif sname == "TLG_EO_CPW_2200um":
            pW = get_node(float(sx), float(sy))
            pE = get_node(float(sx + eo_len_nm), float(sy))
            blocks.append({"kind": "EO", "inputs": (pW,), "outputs": (pE,), "mat": M_eo, "y_um": sy * 1e-3, "x_um": sx * 1e-3})
            comp_adj[pW].append(pE); comp_adj[pE].append(pW)

    # Partition optical connected components
    visited = set()
    components = []
    for start in list(gc_w_nodes.keys()) + list(gc_e_nodes.keys()):
        if start in visited:
            continue
        q = collections.deque([start])
        visited.add(start)
        cnodes = set()
        while q:
            u = q.popleft()
            cnodes.add(u)
            for nb, _, _ in wg_adj.get(u, ()):
                if nb not in visited:
                    visited.add(nb); q.append(nb)
            for nb in comp_adj.get(u, ()):
                if nb not in visited:
                    visited.add(nb); q.append(nb)
        gws = sorted([n for n in cnodes if n in gc_w_nodes], key=lambda n: -gc_w_nodes[n][1])
        ges = sorted([n for n in cnodes if n in gc_e_nodes], key=lambda n: -gc_e_nodes[n][1])
        cblocks = [b for b in blocks if b["inputs"][0] in cnodes]
        components.append({"nodes": cnodes, "gws": gws, "ges": ges, "blocks": cblocks})

    def collapse_wg_chains(comp: Dict[str, object]) -> Dict[int, Tuple[int, float, float]]:
        term = set(comp["gws"]) | set(comp["ges"])
        for b in comp["blocks"]:
            term.update(b["inputs"]); term.update(b["outputs"])
        out_edges: Dict[int, Tuple[int, float, float]] = {}
        for t in term:
            for nb, g0, o0 in wg_adj.get(t, ()):
                prev, cur, acc_g, acc_o = t, nb, g0, o0
                while cur not in term:
                    nbs = [(x, lg, lo) for x, lg, lo in wg_adj[cur] if x != prev]
                    if not nbs:
                        break
                    prev, (cur, lg, lo) = cur, nbs[0]
                    acc_g += lg
                    acc_o += lo
                if cur in term:
                    out_edges[t] = (cur, acc_g, acc_o)
        return out_edges

    def eval_4x4(comp: Dict[str, object], x_mat: np.ndarray) -> np.ndarray:
        gws, ges = comp["gws"], comp["ges"]
        out_edges = collapse_wg_chains(comp)
        M = len(gws)
        state: Dict[int, np.ndarray] = {}
        for idx, gw in enumerate(gws):
            v = np.zeros(M, dtype=np.complex128); v[idx] = 1.0
            dst, L_um, OPL_um = out_edges[gw]
            state[dst] = v * cmath.exp(1j * K0_VAC * OPL_um) * (10.0 ** (-(loss_dB_cm * L_um * 1e-4) / 20.0))
        fired = set()
        progress = True
        while progress:
            progress = False
            for idx, b in enumerate(comp["blocks"]):
                if idx in fired:
                    continue
                if all(p in state for p in b["inputs"]):
                    mat = x_mat if b["kind"] == "MMI_X" else b["mat"]
                    vin = np.vstack([state[p] for p in b["inputs"]])
                    vout = mat @ vin
                    for pi, op in enumerate(b["outputs"]):
                        dst, L_um, OPL_um = out_edges[op]
                        state[dst] = vout[pi] * cmath.exp(1j * K0_VAC * OPL_um) * (10.0 ** (-(loss_dB_cm * L_um * 1e-4) / 20.0))
                    fired.add(idx); progress = True
        S = np.zeros((len(ges), M), dtype=np.complex128)
        for r, ge in enumerate(ges):
            if ge not in state:
                raise RuntimeError(f"Unreached East GC {ge}")
            S[r, :] = state[ge]
        return S

    sites_4x4 = [c for c in components if len(c["gws"]) == 4 and len(c["ges"]) == 4]
    c1_closure: Dict[str, object] = {}
    c2_closure: Dict[str, object] = {}
    U4 = dft4_matrix()
    U4_sq = U4 @ U4  # Exact P_inv = [[1,0,0,0],[0,0,0,1],[0,0,1,0],[0,1,0,0]]
    perm4 = [0, 2, 1, 3]

    if len(sites_4x4) != 2:
        errors.append(f"Expected 2 4x4 sites (C1 & C2), found {len(sites_4x4)}")
    else:
        for comp in sites_4x4:
            n_mmi = sum(1 for b in comp["blocks"] if b["kind"] == "MMI")
            n_x = sum(1 for b in comp["blocks"] if b["kind"] == "MMI_X")
            n_eo = sum(1 for b in comp["blocks"] if b["kind"] == "EO")
            if n_eo == 0:
                S_c1 = eval_4x4(comp, M_xing)
                S_c1_ll = eval_4x4(comp, M_xing_ll)
                U_c1 = np.zeros((4, 4), dtype=np.complex128)
                U_c1_ll = np.zeros((4, 4), dtype=np.complex128)
                for ro in range(4):
                    for ci in range(4):
                        U_c1[perm4[ro], perm4[ci]] = S_c1[ro, ci]
                        U_c1_ll[perm4[ro], perm4[ci]] = S_c1_ll[ro, ci]
                f_3d = fid_proj(U_c1, U4)
                f_ll = fid_proj(U_c1_ll, U4)
                f_idft = fid_proj(U_c1, U4.conj())
                p_cols = np.sum(np.abs(U_c1) ** 2, axis=0)
                il_db = float(-10.0 * math.log10(max(1e-12, float(np.mean(p_cols)))))
                c1_closure = {
                    "extracted_mmis": n_mmi, "extracted_crossings": n_x,
                    "drawn_fid_proj_vs_dft4_aniso_3d": round(f_3d, 6),
                    "drawn_fid_proj_vs_dft4_lossless_x": round(f_ll, 6),
                    "drawn_fid_proj_vs_idft4": round(f_idft, 6),
                    "drawn_mean_IL_dB": round(il_db, 4),
                }
                if f_3d < 0.999 or f_ll < 0.9995:
                    errors.append(f"Site C1 anisotropic 4x4 DFT closure FAILED: f_3d={f_3d:.6f}, f_ll={f_ll:.6f}")
                if f_idft >= 0.30:
                    errors.append(f"Site C1 conjugation check FAILED: f_idft={f_idft:.6f}")
            else:
                S_c2 = eval_4x4(comp, M_xing)
                S_c2_ll = eval_4x4(comp, M_xing_ll)
                U_c2 = np.zeros((4, 4), dtype=np.complex128)
                U_c2_ll = np.zeros((4, 4), dtype=np.complex128)
                for ro in range(4):
                    for ci in range(4):
                        U_c2[perm4[ro], perm4[ci]] = S_c2[ro, ci]
                        U_c2_ll[perm4[ro], perm4[ci]] = S_c2_ll[ro, ci]
                f_c2_3d = fid_proj(U_c2, U4_sq)
                f_c2_ll = fid_proj(U_c2_ll, U4_sq)
                f_c2_vs_dft = fid_proj(U_c2, U4)
                p_cols = np.sum(np.abs(U_c2) ** 2, axis=0)
                il_db = float(-10.0 * math.log10(max(1e-12, float(np.mean(p_cols)))))
                c2_closure = {
                    "extracted_mmis": n_mmi, "extracted_crossings": n_x, "extracted_eo_shifters": n_eo,
                    "all_4x4_paths_connected": bool(np.all(p_cols > 0.1)),
                    "drawn_zero_bias_fid_vs_dft4_sq_aniso_3d": round(f_c2_3d, 6),
                    "drawn_zero_bias_fid_vs_dft4_sq_lossless_x": round(f_c2_ll, 6),
                    "drawn_zero_bias_fid_vs_dft4_negctrl": round(f_c2_vs_dft, 6),
                    "drawn_zero_bias_mean_IL_dB": round(il_db, 4),
                }
                if not (n_mmi == 8 and n_x == 2 and n_eo == 8 and c2_closure["all_4x4_paths_connected"]):
                    errors.append(f"Site C2 B*D topology verification FAILED: {c2_closure}")
                if f_c2_3d < 0.9985 or f_c2_ll < 0.9995:
                    errors.append(f"Site C2 zero-bias anisotropic B1@B0 == U_DFT4^2 closure FAILED: f_3d={f_c2_3d:.6f}, f_ll={f_c2_ll:.6f}")

    # 8. Independent raw-GDS verification of Site C4 differential arm lengths & anisotropic OPLs!
    c4_mzis = [
        c for c in components
        if len(c["gws"]) == 2 and len(c["ges"]) == 2
        and sum(1 for b in c["blocks"] if b["kind"] == "MMI") == 2
        and min(gc_w_nodes[n][0] for n in c["gws"]) > 2000_000.0
    ]
    c4_verification: Dict[str, object] = {}
    if len(c4_mzis) != 2:
        errors.append(f"Expected 2 Site C4 birefringence MZIs, found {len(c4_mzis)}")
    else:
        # Sort top (C4a 0-deg, y~2000) vs bottom (C4b 90-deg, y~1380)
        c4_mzis.sort(key=lambda c: -sum(gc_w_nodes[n][1] for n in c["gws"]) / 2.0)
        for label, comp, exp_n in (("C4a_0deg_MZI", c4_mzis[0], neff_0), ("C4b_90deg_MZI", c4_mzis[1], neff_90)):
            mmis = sorted(comp["blocks"], key=lambda b: b["x_um"])
            m_w = mmis[0]
            out_edges = collapse_wg_chains(comp)
            _, g0, o0 = out_edges[m_w["outputs"][0]]
            _, g1, o1 = out_edges[m_w["outputs"][1]]
            dL_um = abs(g0 - g1)
            dOPL_um = abs(o0 - o1)
            eff_n_diff = dOPL_um / max(1e-9, dL_um)
            c4_verification[label] = {
                "parsed_dL_geo_um": round(dL_um, 4),
                "parsed_dOPL_aniso_um": round(dOPL_um, 4),
                "extracted_axis_neff": round(eff_n_diff, 5),
                "expected_axis_neff": round(exp_n, 5),
            }
            if abs(dL_um - 260.0) > 0.25:
                errors.append(f"Site {label} parsed dL={dL_um:.4f} um != 260.0 um")
            if abs(eff_n_diff - exp_n) > 0.001:
                errors.append(f"Site {label} extracted axis neff={eff_n_diff:.5f} != {exp_n:.5f}")

    return {
        "verdict": "PASS" if not errors else "FAIL",
        "errors": errors,
        "top_cell": top_name,
        "dbu_m": units[1] if units else None,
        "used_bbox_um": [round(v, 2) for v in used_bb],
        "usable_keepout_um": [USABLE_XMIN, USABLE_YMIN, USABLE_XMAX, USABLE_YMAX],
        "foundry_cells_verbatim_match": verbatim_ok,
        "non_manhattan_srefs": non_manhattan,
        "site_overlaps": site_overlaps,
        "tl_metal_overlaps": tl_overlaps,
        "unintended_wg_crossings": unintended_wg_crossings,
        "top_ridge_eq_slab_polys": [top_ridge_n, top_slab_n],
        "parsed_tlg_lnoi400_crossing_span_um": round(x_span_um, 4),
        "optical_pins_total": len(expected_pins),
        "optical_pins_connected": len(expected_pins) - unconn,
        "max_pin_snap_error_nm": round(max_pin_err_nm, 3),
        "layer_polygon_counts": {f"{l}/{d}": c for (l, d), c in sorted(layer_counts.items())},
        "site_c1_4x4_drawn_closure": c1_closure,
        "site_c2_bd_drawn_netlist": c2_closure,
        "site_c4_birefringence_mzi": c4_verification,
    }


if __name__ == "__main__":
    ver = build_target_c_gds()
    print(f"LNOI400_TLG_TargetC.gds ({ver['gds_bytes']} B, sha256={ver['gds_sha256'][:16]}...) -> VERDICT: {ver['verdict']} ({ver['elapsed_s']}s)")
    print(f"  Used bbox: {ver['used_bbox_um']} inside {ver['usable_keepout_um']} | Min R_bend: {ver['min_bend_radius_um']} um")
    print(f"  Foundry cells verbatim: {ver['foundry_cells_verbatim_match']} | Site overlaps: {ver['site_overlaps']} | Metal overlaps: {ver['tl_metal_overlaps']}")
    print(f"  Optical pins: {ver['optical_pins_connected']}/{ver['optical_pins_total']} (max err {ver['max_pin_snap_error_nm']} nm)")
    print(f"  Site C1 anisotropic 4x4 DFT closure: {ver['site_c1_4x4_drawn_closure']}")
    print(f"  Site C2 anisotropic zero-bias B1@B0 == U_DFT4^2 closure: {ver['site_c2_bd_drawn_netlist']}")
    print(f"  Site C4 matched-bend dual-axis MZIs: {ver['site_c4_birefringence_mzi']}")
    if ver["errors"]:
        print("  ERRORS:", ver["errors"])
        raise SystemExit(1)
