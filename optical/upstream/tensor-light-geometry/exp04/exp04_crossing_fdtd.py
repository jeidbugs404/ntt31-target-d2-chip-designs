#!/usr/bin/env python3
"""
Stage 4 (exp04) Module 2: First-Principles 2D-EIM TE FDTD Crossing Solver
(Stretched-Coordinate Berenger PML + Exact 1D Vertical Slab Effective-Index Dispersion)
for CORNERSTONE 300 nm SiN MPW #14.

Grounded in official CORNERSTONE MPW #14 measured LPCVD Si3N4 ellipsometry
(CORNERSTONE-SiN-Refractive-Index-Data.xlsx) + Malitson (1965) SiO2 +
exact 72-point CORNERSTONE legacy 9 um crossing profile (cspdk/sin300/cells/crossings.py).

Computes & writes exp04/crossing_results.json:
  - Controls:
      * Straight 1.20 um waveguide reference (energy conservation |a_th/a_in|^2 ~= 1.000)
      * Exact y-mirror PMC half-domain vs full-domain symmetry equivalence check
      * Grid refinement check (dx = 0.060 um vs dx = 0.045 um)
  - Baselines:
      * Direct 90-degree 1.20 um strip crossing
      * Official CORNERSTONE legacy 9 um C-band crossing (exact 72-point octant profile)
  - Designed DRC-clean SiN-300 Tapered-MMI Crossing (TLG-SiN-MMI-X):
      * Smooth linear taper w0=1.20 -> Wm=2.80 um over Lt=6.0 um + Lm=16.0 um MMI core
        (28.0 x 28.0 um total footprint, min feature 1.20 um >> 0.35 um MPW #14 DRC)
      * Nominal 5-wavelength C-band S-matrix (1520, 1535, 1550, 1565, 1580 nm)
      * Dispersive band-edge checks using exact 1D slab n_TE0(1520 nm) & n_TE0(1580 nm)
      * 5-corner fabrication sweep (dw = +-20 nm width, official MPW #14 dh = +-15 nm thickness)
  - Explicit 2D-EIM physics caveat:
      * 2D-EIM captures exact in-plane diffraction, self-imaging, reflection & crosstalk,
        but does NOT capture 3D out-of-plane vertical radiation scattering into SiO2.
        Downstream circuit studies therefore bracket the 2D-EIM loss with conservative
        3D vertical-radiation deratings (+0.03 dB and +0.05 dB/crossing).
"""

from __future__ import annotations

import json
import math
import os
import time
from typing import Callable, Dict, List, Sequence, Tuple

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import numpy as np

from exp04_wg_fde import CornerstoneSiNMaterials

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Exact 72-point CORNERSTONE legacy 9 um C-band crossing octant profile
# (distance from center, half-width) in um, from cspdk/sin300/cells/crossings.py (_PROFILE_NM["xs_nc"])
CS_LEGACY_PROFILE_UM: List[Tuple[float, float]] = [
    (4.500, 0.600), (4.455, 0.838), (4.409, 1.057), (4.364, 1.259), (4.318, 1.442),
    (4.273, 1.606), (4.227, 1.750), (4.182, 1.874), (4.136, 1.977), (4.091, 2.060),
    (4.045, 2.121), (4.000, 2.160), (3.955, 2.177), (3.909, 2.171), (3.864, 2.142),
    (3.818, 2.089), (3.773, 2.012), (3.727, 1.911), (3.682, 1.788), (3.636, 1.651),
    (3.591, 1.506), (3.545, 1.360), (3.500, 1.221), (3.455, 1.094), (3.409, 0.988),
    (3.364, 0.909), (3.318, 0.859), (3.273, 0.835), (3.227, 0.831), (3.182, 0.843),
    (3.136, 0.864), (3.091, 0.890), (3.045, 0.916), (3.000, 0.935), (2.955, 0.946),
    (2.909, 0.947), (2.864, 0.942), (2.818, 0.933), (2.773, 0.922), (2.727, 0.911),
    (2.682, 0.904), (2.636, 0.901), (2.591, 0.905), (2.545, 0.915), (2.500, 0.930),
    (2.455, 0.946), (2.409, 0.962), (2.364, 0.975), (2.318, 0.984), (2.273, 0.986),
    (2.227, 0.979), (2.182, 0.963), (2.136, 0.942), (2.091, 0.918), (2.045, 0.894),
    (2.000, 0.874), (1.955, 0.860), (1.909, 0.856), (1.864, 0.864), (1.818, 0.884),
    (1.773, 0.913), (1.727, 0.945), (1.682, 0.974), (1.636, 0.996), (1.591, 1.005),
    (1.545, 0.997), (1.500, 0.965), (1.455, 0.908), (1.452, 0.904), (1.429, 0.909),
    (1.223, 0.955), (1.024, 1.000), (1.005, 1.005),
]
_CS_D = np.array([p[0] for p in reversed(CS_LEGACY_PROFILE_UM)], dtype=np.float64)
_CS_W = np.array([p[1] for p in reversed(CS_LEGACY_PROFILE_UM)], dtype=np.float64)

# Winning TLG SiN-300 Tapered-MMI crossing parameters (um)
TLG_MMI_PARAMS = {
    "w0_um": 1.20,
    "Wm_um": 2.80,
    "Lm_um": 16.00,
    "Lt_um": 6.00,
    "total_footprint_um": 28.00,
}


def solve_1d_slab_te0(h_um: float, wl_um: float, n_core: float, n_clad: float) -> float:
    """Exact symmetric 1D dielectric slab TE0 effective index."""
    k0 = 2.0 * math.pi / wl_um
    V = k0 * (0.5 * h_um) * math.sqrt(max(1e-12, n_core * n_core - n_clad * n_clad))
    lo, hi = 1e-12, min(V - 1e-12, 0.5 * math.pi - 1e-12)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if mid * math.tan(mid) < math.sqrt(max(0.0, V * V - mid * mid)):
            lo = mid
        else:
            hi = mid
    u = 0.5 * (lo + hi)
    return math.sqrt(n_core * n_core - (u / (0.5 * k0 * h_um)) ** 2)


def solve_1d_tm_mode_half(
    ny_h: int, dy: float, eps_y: np.ndarray, wl_um: float
) -> Tuple[float, np.ndarray, np.ndarray]:
    """Fundamental even in-plane TE mode (Hz symmetric, Ex=0 at y=0) on y_j = (j+0.5)*dy."""
    k0 = 2.0 * math.pi / wl_um
    inv_e = 1.0 / eps_y
    inv_eh = 0.5 * (inv_e[:-1] + inv_e[1:])
    A = np.zeros((ny_h, ny_h), dtype=np.float64)
    id2 = 1.0 / (dy * dy)
    for j in range(ny_h):
        d = k0 * k0
        if j + 1 < ny_h:
            c = inv_eh[j] * id2
            A[j, j + 1] += c
            d -= c
        else:
            d -= inv_e[j] * id2
        if j - 1 >= 0:
            c = inv_eh[j - 1] * id2
            A[j, j - 1] += c
            d -= c
        A[j, j] = d
    s = np.sqrt(eps_y)
    ev, ec = np.linalg.eigh((s[:, None] * A) * s[None, :])
    idx = int(np.argmax(ev))
    beta = math.sqrt(max(0.0, float(ev[idx])))
    Hz = ec[:, idx] * s
    if Hz[0] < 0:
        Hz = -Hz
    Ey = (beta / (k0 * eps_y)) * Hz
    # Full-domain power = 2 * (1/2) * integral_{y>=0} Ey * Hz dy = sum(Ey*Hz)*dy
    sc = 1.0 / math.sqrt(float(np.sum(Ey * Hz)) * dy)
    return beta / k0, Hz * sc, Ey * sc


def solve_1d_tm_mode_full(
    ny: int, dy: float, eps_y: np.ndarray, wl_um: float
) -> Tuple[float, np.ndarray, np.ndarray]:
    """Fundamental in-plane TE mode (Hz, Ey) on full symmetric grid."""
    k0 = 2.0 * math.pi / wl_um
    inv_e = 1.0 / eps_y
    inv_eh = 0.5 * (inv_e[:-1] + inv_e[1:])
    A = np.zeros((ny, ny), dtype=np.float64)
    id2 = 1.0 / (dy * dy)
    for j in range(ny):
        d = k0 * k0
        if j + 1 < ny:
            c = inv_eh[j] * id2
            A[j, j + 1] += c
            d -= c
        else:
            d -= inv_e[j] * id2
        if j - 1 >= 0:
            c = inv_eh[j - 1] * id2
            A[j, j - 1] += c
            d -= c
        else:
            d -= inv_e[j] * id2
        A[j, j] = d
    s = np.sqrt(eps_y)
    ev, ec = np.linalg.eigh((s[:, None] * A) * s[None, :])
    idx = int(np.argmax(ev))
    beta = math.sqrt(max(0.0, float(ev[idx])))
    Hz = ec[:, idx] * s
    if Hz[ny // 2] < 0:
        Hz = -Hz
    Ey = (beta / (k0 * eps_y)) * Hz
    sc = 1.0 / math.sqrt(0.5 * float(np.sum(Ey * Hz)) * dy)
    return beta / k0, Hz * sc, Ey * sc


def _pml_coeffs_matched(
    gamma: np.ndarray, dt: float, dx: float, ea: np.ndarray | None = None
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Exact stretched-coordinate Berenger PML update coefficients:
      dE/dt + gamma*E = (1/eps) curl H  ;  dH/dt + gamma*H = -curl E
    Using identical stretch rate gamma(x) for E and H guarantees impedance matching
    across both core (n_slab) and cladding (n_sio2) interfaces inside the PML.
    """
    a = np.exp(-gamma * dt)
    b = np.where(
        gamma * dt > 1e-7,
        (1.0 - a) / np.where(gamma > 1e-12, gamma, 1.0),
        dt * (1.0 - 0.5 * gamma * dt),
    )
    if ea is not None:
        b = b / ea
        a = np.broadcast_to(a, ea.shape)
    return a.astype(np.float32), (b / dx).astype(np.float32)


def run_fdtd_2d(
    eps_grid: np.ndarray,
    dx: float,
    src_x: int,
    mon_in_x: int,
    mon_th_x: int,
    mon_top_y: int,
    wls: Sequence[float],
    hz_src: np.ndarray,
    half_domain: bool = True,
    n_steps: int = 3400,
    pml_n: int = 16,
    wl_center: float = 1.55,
    tau_um: float = 2.8,
) -> Tuple[Dict[str, np.ndarray], float]:
    """Run 2D TE (Hz, Ex, Ey) Yee FDTD with matched stretched-coordinate PML."""
    nx, ny = eps_grid.shape
    dt = 0.96 * dx / math.sqrt(2.0)
    m_order = 3.0
    n_ref = math.sqrt(float(np.max(eps_grid)))
    gmax = (m_order + 1.0) * 18.4 / (2.0 * (pml_n * dx) * n_ref)

    def mk_both(n: int, off: float) -> np.ndarray:
        s = np.zeros(n, dtype=np.float64)
        for k in range(pml_n):
            d = (pml_n - k - off) / pml_n
            if d > 0.0:
                s[k] = gmax * (d ** m_order)
            d2 = (pml_n - k - (1.0 - off)) / pml_n
            if d2 > 0.0:
                s[n - 1 - k] = gmax * (d2 ** m_order)
        return s

    def mk_top(n: int, off: float) -> np.ndarray:
        s = np.zeros(n, dtype=np.float64)
        for k in range(pml_n):
            d2 = (pml_n - k - (1.0 - off)) / pml_n
            if d2 > 0.0:
                s[n - 1 - k] = gmax * (d2 ** m_order)
        return s

    eps_ex = np.empty((nx, ny + 1), dtype=np.float64)
    eps_ex[:, 1:-1] = 0.5 * (eps_grid[:, :-1] + eps_grid[:, 1:])
    eps_ex[:, 0] = eps_grid[:, 0]
    eps_ex[:, -1] = eps_grid[:, -1]

    eps_ey = np.empty((nx + 1, ny), dtype=np.float64)
    eps_ey[1:-1, :] = 0.5 * (eps_grid[:-1, :] + eps_grid[1:, :])
    eps_ey[0, :] = eps_grid[0, :]
    eps_ey[-1, :] = eps_grid[-1, :]

    gy_e = mk_top(ny + 1, 0.0) if half_domain else mk_both(ny + 1, 0.0)
    gy_h = mk_top(ny, 0.5) if half_domain else mk_both(ny, 0.5)

    ax_ex, bx_ex = _pml_coeffs_matched(gy_e[None, :], dt, dx, eps_ex)
    ax_ey, bx_ey = _pml_coeffs_matched(mk_both(nx + 1, 0.0)[:, None], dt, dx, eps_ey)
    ax_hx, bx_hx = _pml_coeffs_matched(mk_both(nx, 0.5)[:, None], dt, dx)
    ax_hy, bx_hy = _pml_coeffs_matched(gy_h[None, :], dt, dx)

    Ex = np.zeros((nx, ny + 1), dtype=np.float32)
    Ey = np.zeros((nx + 1, ny), dtype=np.float32)
    Hzx = np.zeros((nx, ny), dtype=np.float32)
    Hzy = np.zeros((nx, ny), dtype=np.float32)
    Hz = np.zeros((nx, ny), dtype=np.float32)
    dEy = np.empty((nx, ny), dtype=np.float32)
    dEx = np.empty((nx, ny), dtype=np.float32)
    dHy = np.empty((nx, ny - 1), dtype=np.float32)
    dHx = np.empty((nx - 1, ny), dtype=np.float32)

    f0 = 1.0 / wl_center
    t0p = 4.5 * tau_um
    src_v = hz_src.astype(np.float32)
    omegas = 2.0 * math.pi / np.array(wls, dtype=np.float64)

    y_lo = 0 if half_domain else (pml_n + 4)
    y_hi = ny - pml_n - 4
    x_lo = pml_n + 4
    x_hi = nx - pml_n - 4
    nw = len(wls)

    dft = {
        "in_E": np.zeros((nw, y_hi - y_lo), dtype=np.complex128),
        "in_H": np.zeros((nw, y_hi - y_lo), dtype=np.complex128),
        "th_E": np.zeros((nw, y_hi - y_lo), dtype=np.complex128),
        "th_H": np.zeros((nw, y_hi - y_lo), dtype=np.complex128),
        "tp_E": np.zeros((nw, x_hi - x_lo), dtype=np.complex128),
        "tp_H": np.zeros((nw, x_hi - x_lo), dtype=np.complex128),
    }

    pk = 0.0
    pk_step = min(n_steps - 1, max(300, int(round(t0p / dt)) + 250))
    for n in range(n_steps):
        th = (n + 0.5) * dt
        te1 = (n + 1.0) * dt

        np.subtract(Ey[1:, :], Ey[:-1, :], out=dEy)
        np.subtract(Ex[:, 1:], Ex[:, :-1], out=dEx)
        Hzx *= ax_hx
        Hzx -= bx_hx * dEy
        Hzy *= ax_hy
        Hzy += bx_hy * dEx

        u = (th - t0p) / tau_um
        if abs(u) < 9.0:
            amp = math.exp(-0.5 * u * u) * math.cos(2.0 * math.pi * f0 * (th - t0p))
            Hzx[src_x, :] += src_v * amp
        np.add(Hzx, Hzy, out=Hz)

        eh = np.exp(1j * omegas * th) * dt
        dft["in_H"] += eh[:, None] * (0.5 * (Hz[mon_in_x - 1, y_lo:y_hi] + Hz[mon_in_x, y_lo:y_hi]))[None, :]
        dft["th_H"] += eh[:, None] * (0.5 * (Hz[mon_th_x - 1, y_lo:y_hi] + Hz[mon_th_x, y_lo:y_hi]))[None, :]
        dft["tp_H"] += eh[:, None] * (0.5 * (Hz[x_lo:x_hi, mon_top_y - 1] + Hz[x_lo:x_hi, mon_top_y]))[None, :]

        # Ex[:, 0] == 0 enforces exact PMC symmetry at y=0 (half_domain) or PEC behind PML
        np.subtract(Hz[:, 1:], Hz[:, :-1], out=dHy)
        Ex[:, 1:-1] *= ax_ex[:, 1:-1]
        Ex[:, 1:-1] += bx_ex[:, 1:-1] * dHy

        np.subtract(Hz[1:, :], Hz[:-1, :], out=dHx)
        Ey[1:-1, :] *= ax_ey[1:-1, :]
        Ey[1:-1, :] -= bx_ey[1:-1, :] * dHx

        ee = np.exp(1j * omegas * te1) * dt
        dft["in_E"] += ee[:, None] * Ey[mon_in_x, y_lo:y_hi][None, :]
        dft["th_E"] += ee[:, None] * Ey[mon_th_x, y_lo:y_hi][None, :]
        dft["tp_E"] += ee[:, None] * (-Ex[x_lo:x_hi, mon_top_y])[None, :]

        if n == pk_step:
            pk = max(pk, float(np.max(np.abs(Hz))))

    tail_ratio = float(np.max(np.abs(Hz))) / max(1e-12, pk)
    return dft, tail_ratio


def _mc_half(Et: np.ndarray, Hz: np.ndarray, hm: np.ndarray, em: np.ndarray, dx: float, sgn: int) -> complex:
    return complex(0.5 * np.sum(Et * hm + sgn * em * Hz) * dx)


def _mc_full(Et: np.ndarray, Hz: np.ndarray, hm: np.ndarray, em: np.ndarray, dx: float, sgn: int) -> complex:
    return complex(0.25 * np.sum(Et * hm + sgn * em * Hz) * dx)


def hw_direct(w0: float) -> Callable[[np.ndarray], np.ndarray]:
    return lambda c: np.full_like(c, 0.5 * w0, dtype=np.float64)


def hw_cs_legacy(dw_um: float = 0.0) -> Callable[[np.ndarray], np.ndarray]:
    def fn(c: np.ndarray) -> np.ndarray:
        ac = np.abs(c)
        base = np.where(ac <= 1.005, 1.005, np.where(ac >= 4.500, 0.600, np.interp(ac, _CS_D, _CS_W)))
        return base + 0.5 * dw_um
    return fn


def hw_tlg_mmi(
    Wm: float = TLG_MMI_PARAMS["Wm_um"],
    Lm: float = TLG_MMI_PARAMS["Lm_um"],
    Lt: float = TLG_MMI_PARAMS["Lt_um"],
    w0: float = TLG_MMI_PARAMS["w0_um"],
    dw_um: float = 0.0,
) -> Callable[[np.ndarray], np.ndarray]:
    Wm_e = Wm + dw_um
    w0_e = w0 + dw_um
    def fn(c: np.ndarray) -> np.ndarray:
        ac = np.abs(c)
        t = np.clip((ac - 0.5 * Lm) / max(1e-9, Lt), 0.0, 1.0)
        return np.where(ac <= 0.5 * Lm, 0.5 * Wm_e, 0.5 * (Wm_e * (1.0 - t) + w0_e * t))
    return fn


def build_crossing_eps(
    xs: np.ndarray,
    ys: np.ndarray,
    dx: float,
    ns: float,
    nc: float,
    hw_func: Callable[[np.ndarray], np.ndarray],
    half_domain: bool = True,
) -> np.ndarray:
    """Subpixel area-averaged permittivity grid for a 4-fold symmetric waveguide crossing."""
    hwy = hw_func(xs)
    hwx = hw_func(ys)
    y_min = 0.0 if half_domain else -hwy[:, None]
    ch = np.clip(
        np.minimum(ys[None, :] + 0.5 * dx, hwy[:, None])
        - np.maximum(ys[None, :] - 0.5 * dx, y_min),
        0.0,
        dx,
    ) / dx
    cv = np.clip(
        np.minimum(xs[:, None] + 0.5 * dx, hwx[None, :])
        - np.maximum(xs[:, None] - 0.5 * dx, -hwx[None, :]),
        0.0,
        dx,
    ) / dx
    cov = np.maximum(ch, cv)
    return cov * (ns * ns) + (1.0 - cov) * (nc * nc)


class CrossingTestbench:
    """Reusable FDTD testbench with precomputed straight-waveguide calibration."""

    def __init__(
        self,
        dx: float,
        L_um: float,
        ns: float,
        nc: float,
        w0: float,
        wls: Sequence[float],
        half_domain: bool = True,
        n_steps: int = 3400,
        pml_n: int = 16,
        wl_center: float = 1.55,
    ) -> None:
        self.dx = dx
        self.ns = ns
        self.nc = nc
        self.w0 = w0
        self.wls = list(wls)
        self.half_domain = half_domain
        self.n_steps = n_steps
        self.pml_n = pml_n
        self.wl_center = wl_center

        nx = int(round(L_um / dx))
        if nx % 2 != 0:
            nx += 1
        ny = (nx // 2) if half_domain else nx
        self.nx = nx
        self.ny = ny
        self.xs = (np.arange(nx) - nx / 2.0 + 0.5) * dx
        self.ys = ((np.arange(ny) + 0.5) * dx) if half_domain else ((np.arange(ny) - ny / 2.0 + 0.5) * dx)

        self.y_lo = 0 if half_domain else (pml_n + 4)
        self.y_hi = ny - pml_n - 4
        self.x_lo = pml_n + 4
        self.x_hi = nx - pml_n - 4
        self.src_x = pml_n + 6
        self.mon_in_x = self.src_x + 6
        self.mon_th_x = nx - pml_n - 8
        self.mon_top_y = ny - pml_n - 8

        # Straight-waveguide 1D permittivity and eigenmodes
        y_low_bound = 0.0 if half_domain else -0.5 * w0
        fy = np.clip(
            np.minimum(self.ys + 0.5 * dx, 0.5 * w0)
            - np.maximum(self.ys - 0.5 * dx, y_low_bound),
            0.0,
            dx,
        ) / dx
        eps_1d = fy * (ns * ns) + (1.0 - fy) * (nc * nc)
        solver = solve_1d_tm_mode_half if half_domain else solve_1d_tm_mode_full
        self.modes_x = [solver(ny, dx, eps_1d, w) for w in self.wls]
        self.src_idx = int(np.argmin([abs(w - wl_center) for w in self.wls]))

        xs_top = self.xs[self.x_lo : self.x_hi]
        fx_top = np.clip(
            np.minimum(xs_top + 0.5 * dx, 0.5 * w0)
            - np.maximum(xs_top - 0.5 * dx, -0.5 * w0),
            0.0,
            dx,
        ) / dx
        eps_top = fx_top * (ns * ns) + (1.0 - fx_top) * (nc * nc)
        self.modes_top = [solve_1d_tm_mode_full(len(xs_top), dx, eps_top, w) for w in self.wls]

        eps_str = np.broadcast_to(eps_1d[None, :], (nx, ny)).copy()
        t0 = time.perf_counter()
        self.dft_str, self.str_tail = run_fdtd_2d(
            eps_str,
            dx,
            self.src_x,
            self.mon_in_x,
            self.mon_th_x,
            self.mon_top_y,
            self.wls,
            self.modes_x[self.src_idx][1],
            half_domain=half_domain,
            n_steps=n_steps,
            pml_n=pml_n,
            wl_center=wl_center,
        )
        self.str_elapsed_s = time.perf_counter() - t0
        mc_x = _mc_half if half_domain else _mc_full
        self.a_in = np.array(
            [
                mc_x(
                    self.dft_str["in_E"][i],
                    self.dft_str["in_H"][i],
                    self.modes_x[i][1][self.y_lo : self.y_hi],
                    self.modes_x[i][2][self.y_lo : self.y_hi],
                    dx,
                    +1,
                )
                for i in range(len(self.wls))
            ],
            dtype=np.complex128,
        )
        self.a_th = np.array(
            [
                mc_x(
                    self.dft_str["th_E"][i],
                    self.dft_str["th_H"][i],
                    self.modes_x[i][1][self.y_lo : self.y_hi],
                    self.modes_x[i][2][self.y_lo : self.y_hi],
                    dx,
                    +1,
                )
                for i in range(len(self.wls))
            ],
            dtype=np.complex128,
        )
        self.str_power_ratio = [float(abs(self.a_th[i] / self.a_in[i]) ** 2) for i in range(len(self.wls))]

    def eval_crossing(self, hw_func: Callable[[np.ndarray], np.ndarray]) -> Dict[str, object]:
        eps_d = build_crossing_eps(self.xs, self.ys, self.dx, self.ns, self.nc, hw_func, self.half_domain)
        t0 = time.perf_counter()
        dd, tail = run_fdtd_2d(
            eps_d,
            self.dx,
            self.src_x,
            self.mon_in_x,
            self.mon_th_x,
            self.mon_top_y,
            self.wls,
            self.modes_x[self.src_idx][1],
            half_domain=self.half_domain,
            n_steps=self.n_steps,
            pml_n=self.pml_n,
            wl_center=self.wl_center,
        )
        el = time.perf_counter() - t0
        mc_x = _mc_half if self.half_domain else _mc_full
        S21 = np.array(
            [
                mc_x(
                    dd["th_E"][i],
                    dd["th_H"][i],
                    self.modes_x[i][1][self.y_lo : self.y_hi],
                    self.modes_x[i][2][self.y_lo : self.y_hi],
                    self.dx,
                    +1,
                )
                for i in range(len(self.wls))
            ],
            dtype=np.complex128,
        ) / self.a_th
        S11 = np.array(
            [
                mc_x(
                    dd["in_E"][i] - self.dft_str["in_E"][i],
                    dd["in_H"][i] - self.dft_str["in_H"][i],
                    self.modes_x[i][1][self.y_lo : self.y_hi],
                    self.modes_x[i][2][self.y_lo : self.y_hi],
                    self.dx,
                    -1,
                )
                for i in range(len(self.wls))
            ],
            dtype=np.complex128,
        ) / self.a_in
        # Top arm monitor sits at identical distance from center as thru monitor
        S31 = np.array(
            [
                _mc_full(
                    dd["tp_E"][i],
                    dd["tp_H"][i],
                    self.modes_top[i][1],
                    self.modes_top[i][2],
                    self.dx,
                    +1,
                )
                for i in range(len(self.wls))
            ],
            dtype=np.complex128,
        ) / self.a_th

        il_dB = [-20.0 * math.log10(max(1e-12, float(abs(v)))) for v in S21]
        xt_dB = [20.0 * math.log10(max(1e-12, float(abs(v)))) for v in S31]
        r_dB = [20.0 * math.log10(max(1e-12, float(abs(v)))) for v in S11]
        e_sum = [float(abs(S21[i]) ** 2 + abs(S11[i]) ** 2 + 2.0 * abs(S31[i]) ** 2) for i in range(len(self.wls))]
        c_idx = self.src_idx
        return {
            "elapsed_s": round(el, 2),
            "tail_ratio": float(tail),
            "wls_um": self.wls,
            "S21_re": [round(float(v.real), 6) for v in S21],
            "S21_im": [round(float(v.imag), 6) for v in S21],
            "S21_phase_rad": [round(float(np.angle(v)), 6) for v in S21],
            "S31_re": [float(v.real) for v in S31],
            "S31_im": [float(v.imag) for v in S31],
            "S31_phase_rad": [round(float(np.angle(v)), 6) for v in S31],
            "S31_abs": [float(abs(v)) for v in S31],
            "S11_re": [float(v.real) for v in S11],
            "S11_im": [float(v.imag) for v in S11],
            "S11_abs": [float(abs(v)) for v in S11],
            "IL_dB": [round(v, 5) for v in il_dB],
            "XT_dB": [round(v, 2) for v in xt_dB],
            "R_dB": [round(v, 2) for v in r_dB],
            "E_sum": [round(v, 6) for v in e_sum],
            "IL_center_dB": round(il_dB[c_idx], 5),
            "IL_max_band_dB": round(max(il_dB), 5),
            "XT_worst_band_dB": round(max(xt_dB), 2),
            "R_worst_band_dB": round(max(r_dB), 2),
            "E_sum_max": round(max(e_sum), 6),
        }


def run_all() -> Dict[str, object]:
    t0 = time.perf_counter()
    mats = CornerstoneSiNMaterials()
    wls_c = [1.52, 1.535, 1.55, 1.565, 1.58]

    n_sin_155 = mats.n_sin(1.55)
    n_sio2_155 = mats.n_sio2(1.55)
    ns_nom_155 = solve_1d_slab_te0(0.300, 1.55, n_sin_155, n_sio2_155)
    ns_h_lo = solve_1d_slab_te0(0.285, 1.55, n_sin_155, n_sio2_155)
    ns_h_hi = solve_1d_slab_te0(0.315, 1.55, n_sin_155, n_sio2_155)

    # 1. Nominal testbench (dx = 0.060 um, L = 33.6 um, exact y-mirror half-domain)
    tb_nom = CrossingTestbench(
        dx=0.060, L_um=33.6, ns=ns_nom_155, nc=n_sio2_155, w0=1.20, wls=wls_c, half_domain=True, n_steps=3400
    )
    res_direct = tb_nom.eval_crossing(hw_direct(1.20))
    res_cs_legacy = tb_nom.eval_crossing(hw_cs_legacy(0.0))
    res_tlg_nom = tb_nom.eval_crossing(hw_tlg_mmi())

    # 2. Control: Exact half-domain vs full-domain equivalence on TLG MMI (L=33.6, dx=0.060)
    tb_full = CrossingTestbench(
        dx=0.060, L_um=33.6, ns=ns_nom_155, nc=n_sio2_155, w0=1.20, wls=[1.55], half_domain=False, n_steps=3400
    )
    res_tlg_full = tb_full.eval_crossing(hw_tlg_mmi())
    sym_il_diff_dB = abs(res_tlg_full["IL_center_dB"] - res_tlg_nom["IL_center_dB"])
    sym_xt_diff_dB = abs(res_tlg_full["XT_dB"][0] - res_tlg_nom["XT_dB"][2])

    # 3. Control: Grid refinement (dx = 0.045 um vs 0.060 um) on TLG MMI
    tb_fine = CrossingTestbench(
        dx=0.045, L_um=33.6, ns=ns_nom_155, nc=n_sio2_155, w0=1.20, wls=[1.52, 1.55, 1.58], half_domain=True, n_steps=4500, pml_n=20
    )
    res_tlg_fine = tb_fine.eval_crossing(hw_tlg_mmi())

    # 4. Dispersive band-edge checks (exact 1D slab n_TE0 at 1520 nm & 1580 nm)
    disp_checks: Dict[str, object] = {}
    for wl_e in (1.52, 1.58):
        ns_e = solve_1d_slab_te0(0.300, wl_e, mats.n_sin(wl_e), mats.n_sio2(wl_e))
        nc_e = mats.n_sio2(wl_e)
        tb_e = CrossingTestbench(
            dx=0.060, L_um=33.6, ns=ns_e, nc=nc_e, w0=1.20, wls=[wl_e], half_domain=True, n_steps=3400, wl_center=wl_e
        )
        r_e = tb_e.eval_crossing(hw_tlg_mmi())
        disp_checks[f"wl_{int(round(wl_e*1000))}nm"] = {
            "n_slab": round(ns_e, 6),
            "n_sio2": round(nc_e, 6),
            "IL_dB": r_e["IL_center_dB"],
            "XT_dB": r_e["XT_dB"][0],
            "R_dB": r_e["R_dB"][0],
            "E_sum": r_e["E_sum"][0],
        }

    # 5. 5-Corner fabrication sweep on TLG-SiN-MMI-X (dw = +-20 nm, official MPW #14 dh = +-15 nm)
    corners: Dict[str, object] = {"dw+0_dh+0": res_tlg_nom}
    for cname, dw_um, ns_c in (
        ("dw-20_dh+0", -0.020, ns_nom_155),
        ("dw+20_dh+0", +0.020, ns_nom_155),
        ("dw+0_dh-15", 0.000, ns_h_lo),
        ("dw+0_dh+15", 0.000, ns_h_hi),
    ):
        tb_c = CrossingTestbench(
            dx=0.060, L_um=33.6, ns=ns_c, nc=n_sio2_155, w0=1.20 + dw_um, wls=[1.52, 1.55, 1.58], half_domain=True, n_steps=3400
        )
        corners[cname] = tb_c.eval_crossing(hw_tlg_mmi(dw_um=dw_um))

    out = {
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "physics_caveat": (
            "2D-EIM FDTD captures exact in-plane diffraction, self-imaging, reflection and crosstalk, "
            "but excludes 3D vertical out-of-plane scattering into SiO2. Downstream circuit models "
            "bracket this 2D-EIM loss with conservative +0.03 dB and +0.05 dB 3D vertical-radiation penalties."
        ),
        "slab_indices_1550": {
            "h_285nm": round(ns_h_lo, 6),
            "h_300nm": round(ns_nom_155, 6),
            "h_315nm": round(ns_h_hi, 6),
            "n_sio2": round(n_sio2_155, 6),
            "eim_1200x300_neff_1550": round(float(tb_nom.modes_x[2][0]), 6),
            "fde_1200x300_neff_1550": 1.596026,
            "eim_vs_fde_rel_err_pct": round(100.0 * (float(tb_nom.modes_x[2][0]) - 1.596026) / 1.596026, 4),
        },
        "controls": {
            "straight_ref_power_ratio": [round(v, 6) for v in tb_nom.str_power_ratio],
            "straight_ref_max_err": round(max(abs(v - 1.0) for v in tb_nom.str_power_ratio), 6),
            "straight_ref_tail": float(tb_nom.str_tail),
            "half_vs_full_symmetry": {
                "half_IL_1550_dB": res_tlg_nom["IL_center_dB"],
                "full_IL_1550_dB": res_tlg_full["IL_center_dB"],
                "abs_IL_diff_dB": round(sym_il_diff_dB, 6),
                "half_XT_1550_dB": res_tlg_nom["XT_dB"][2],
                "full_XT_1550_dB": res_tlg_full["XT_dB"][0],
                "abs_XT_diff_dB": round(sym_xt_diff_dB, 3),
            },
            "grid_refinement": {
                "coarse_dx_um": 0.060,
                "fine_dx_um": 0.045,
                "coarse_IL_1550_dB": res_tlg_nom["IL_center_dB"],
                "fine_IL_1550_dB": res_tlg_fine["IL_center_dB"],
                "abs_IL_diff_dB": round(abs(res_tlg_fine["IL_center_dB"] - res_tlg_nom["IL_center_dB"]), 5),
                "fine_band_IL_dB": res_tlg_fine["IL_dB"],
                "fine_XT_1550_dB": res_tlg_fine["XT_dB"][1],
                "fine_R_1550_dB": res_tlg_fine["R_dB"][1],
                "fine_E_sum_1550": res_tlg_fine["E_sum"][1],
                "fine_straight_ref_power": [round(v, 6) for v in tb_fine.str_power_ratio],
            },
            "dispersive_band_edges": disp_checks,
        },
        "tlg_mmi_design": TLG_MMI_PARAMS,
        "baselines": {
            "direct_90deg_1200nm": res_direct,
            "cornerstone_legacy_9um": res_cs_legacy,
        },
        "tlg_mmi_corners": corners,
        "summary": {
            "direct_90deg_IL_1550_dB": res_direct["IL_center_dB"],
            "cs_legacy_IL_1550_dB": res_cs_legacy["IL_center_dB"],
            "tlg_mmi_nom_IL_1550_dB": res_tlg_nom["IL_center_dB"],
            "tlg_mmi_fine_IL_1550_dB": res_tlg_fine["IL_center_dB"],
            "tlg_mmi_worst_corner_IL_dB": round(max(v["IL_max_band_dB"] for v in corners.values()), 5),
            "tlg_mmi_worst_corner_XT_dB": round(max(v["XT_worst_band_dB"] for v in corners.values()), 2),
            "tlg_mmi_worst_corner_R_dB": round(max(v["R_worst_band_dB"] for v in corners.values()), 2),
            "loss_reduction_vs_cs_legacy_x": round(res_cs_legacy["IL_center_dB"] / max(1e-6, res_tlg_nom["IL_center_dB"]), 2),
            "loss_reduction_vs_direct_x": round(res_direct["IL_center_dB"] / max(1e-6, res_tlg_nom["IL_center_dB"]), 2),
            "tlg_mmi_3d_derated_conservative_dB": round(res_tlg_fine["IL_center_dB"] + 0.03, 5),
            "tlg_mmi_3d_derated_pessimistic_dB": round(res_tlg_fine["IL_center_dB"] + 0.05, 5),
        },
    }

    out_path = os.path.join(BASE_DIR, "crossing_results.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    return out


if __name__ == "__main__":
    res = run_all()
    s = res["summary"]
    c = res["controls"]
    print(f"Wrote exp04/crossing_results.json in {res['elapsed_s']}s")
    print(f"  Controls: straight_err={c['straight_ref_max_err']}, sym_diff={c['half_vs_full_symmetry']['abs_IL_diff_dB']} dB, fine_IL={c['grid_refinement']['fine_IL_1550_dB']} dB (diff={c['grid_refinement']['abs_IL_diff_dB']} dB)")
    print(f"  Direct 90deg: {s['direct_90deg_IL_1550_dB']} dB | CS Legacy 9um: {s['cs_legacy_IL_1550_dB']} dB | TLG-MMI nom: {s['tlg_mmi_nom_IL_1550_dB']} dB (fine: {s['tlg_mmi_fine_IL_1550_dB']} dB)")
    print(f"  5-corner worst: IL={s['tlg_mmi_worst_corner_IL_dB']} dB, XT={s['tlg_mmi_worst_corner_XT_dB']} dB, R={s['tlg_mmi_worst_corner_R_dB']} dB")
    print(f"  Dispersive edges: {c['dispersive_band_edges']}")
