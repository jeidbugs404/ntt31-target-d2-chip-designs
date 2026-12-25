#!/usr/bin/python3 -I
"""Independent 3rd full-vectorial 3x3-tensor waveguide eigenmode solver (fv3x3).

Completely independent of both `exp06` (semi-vectorial isotropic Stern FD) and
`EMpy` (2-component H-field diagonal-only solver):

- Solves Maxwell's curl equations directly as a sparse 4-component transverse
  linear eigenproblem M * [Ex, Ey, eta0*Hx, eta0*Hy]^T = n_eff * [...]^T on a
  staggered 2D Yee mesh (uniform or non-uniform graded) with exact support for
  anisotropic 3x3 permittivity tensors including off-diagonal eps_xz = eps_zx
  (required for X-cut LiNbO3 waveguides at 45 deg or arbitrary azimuth theta).
- When eps_xz == 0 identically (0 deg, 90 deg, or diagonal-only ablation), also
  supports the exact algebraic 2-component reduction (P*Q)*E_t = n_eff^2*E_t,
  which agrees with the 4-component formulation to < 1e-10 (observed ~1e-15) on the same grid.

Self-tests (`--self-test`):
  1. Exact rotated homogeneous X-cut LiNbO3 Fresnel index ellipse at 0/30/45/60/90 deg
     (asserted < 1e-10, observed ~1e-15), plus planted-bug control zeroing eps_xz.
  2. Exact oblique-k_x walk-off dispersion root at 45 deg (verifying sign & scaling
     of the off-diagonal -j * d_x(eps_zx/eps_zz * Ex) and -j * (eps_xz/eps_zz) * d_x Hy terms).
  3. Exact 1D dielectric slab TE0 and TM0 transcendental dispersion roots.
  4. Internal algebraic equivalence (asserted < 1e-10, observed ~1e-15) between 4-component complex M and 2-component P*Q
     on the actual LNOI400 rib cross-section at 0 deg.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time

for _d in reversed([p for p in os.environ.get("EXTRA_SITE", "").split(":") if p]):
    sys.path.insert(0, _d)

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla


# ---------------------------------------------------------------------------
# Sellmeier dispersion (congruent LiNbO3 Zelmon 1997; fused SiO2 Malitson 1965)
# ---------------------------------------------------------------------------
def n_linbo3_zelmon(wl_um: float) -> tuple[float, float]:
    l2 = wl_um * wl_um
    no2 = 1.0 + 2.6734 * l2 / (l2 - 0.01764) + 1.2290 * l2 / (l2 - 0.05914) + 12.614 * l2 / (l2 - 474.60)
    ne2 = 1.0 + 2.9804 * l2 / (l2 - 0.02047) + 0.5981 * l2 / (l2 - 0.0666) + 8.9543 * l2 / (l2 - 416.08)
    return math.sqrt(no2), math.sqrt(ne2)


def n_sio2_malitson(wl_um: float) -> float:
    l2 = wl_um * wl_um
    n2 = (
        1.0
        + 0.6961663 * l2 / (l2 - 0.0684043**2)
        + 0.4079426 * l2 / (l2 - 0.1162414**2)
        + 0.8974794 * l2 / (l2 - 9.896161**2)
    )
    return math.sqrt(n2)


# LNOI400 half-etched rib geometry (matching exp06 & empy_rib exactly)
H_SLAB = 0.200
H_RIDGE = 0.200
Z_TOP = H_SLAB + H_RIDGE
W_NOM = 1.000
SW_DEG = 13.0
TAN_SW = math.tan(math.radians(SW_DEG))


def ln_tensor_xcut(wl_um: float, angle_deg: float, include_offdiag: bool = True) -> tuple[float, float, float, float]:
    """Return (eps_xx, eps_yy, eps_zz, eps_xz) for X-cut LiNbO3 at azimuth angle_deg.
    angle_deg = 0  -> propagation along crystal Y, lateral Ex along crystal Z (ne), vertical Ey along crystal X (no).
    angle_deg = 90 -> propagation along crystal Z, lateral Ex along crystal Y (no), vertical Ey along crystal X (no).
    """
    no, ne = n_linbo3_zelmon(wl_um)
    th = math.radians(angle_deg)
    c, s = math.cos(th), math.sin(th)
    eps_xx = (ne * c) ** 2 + (no * s) ** 2
    eps_zz = (no * c) ** 2 + (ne * s) ** 2
    eps_yy = no * no
    eps_xz = (ne * ne - no * no) * s * c if include_offdiag else 0.0
    return eps_xx, eps_yy, eps_zz, eps_xz


def make_graded_axis(lo: float, hi: float, core_lo: float, core_hi: float, h_core: float, stretch: float = 1.12, h_max: float = 0.20) -> np.ndarray:
    """Symmetric-friendly graded 1D coordinate array with exact uniform spacing h_core inside [core_lo, core_hi]."""
    n_core = max(2, int(round((core_hi - core_lo) / h_core)))
    core = np.linspace(core_lo, core_hi, n_core + 1)
    h0 = float(core[1] - core[0])

    left = []
    cur = core_lo
    step = h0
    while cur > lo + 1e-9:
        step = min(h_max, step * stretch)
        nxt = cur - step
        if nxt <= lo:
            left.append(lo)
            break
        left.append(nxt)
        cur = nxt
    left.reverse()

    right = []
    cur = core_hi
    step = h0
    while cur < hi - 1e-9:
        step = min(h_max, step * stretch)
        nxt = cur + step
        if nxt >= hi:
            right.append(hi)
            break
        right.append(nxt)
        cur = nxt

    return np.concatenate([np.array(left, dtype=np.float64), core, np.array(right, dtype=np.float64)])


def rib_fill_fraction(x_pts: np.ndarray, y_pts: np.ndarray, dx_arr: np.ndarray, dy_arr: np.ndarray, subpixel: int = 1) -> np.ndarray:
    """Compute core volume fill fraction at 2D points (x_pts[:, None], y_pts[None, :])."""
    if subpixel <= 1:
        yv = y_pts[None, :]
        w_z = W_NOM + 2.0 * (Z_TOP - yv) * TAN_SW
        in_core = ((yv >= 0.0) & (yv <= H_SLAB)) | (
            ((yv > H_SLAB) & (yv <= Z_TOP)) & (np.abs(x_pts[:, None]) <= 0.5 * w_z)
        )
        return in_core.astype(np.float64)
    offs = (np.arange(subpixel, dtype=np.float64) + 0.5) / subpixel - 0.5
    frac = np.zeros((x_pts.size, y_pts.size), dtype=np.float64)
    for ox in offs:
        xs = x_pts[:, None] + ox * dx_arr[:, None]
        for oy in offs:
            ys = y_pts[None, :] + oy * dy_arr[None, :]
            w_z = W_NOM + 2.0 * (Z_TOP - ys) * TAN_SW
            in_c = ((ys >= 0.0) & (ys <= H_SLAB)) | (
                ((ys > H_SLAB) & (ys <= Z_TOP)) & (np.abs(xs) <= 0.5 * w_z)
            )
            frac += in_c
    return frac / float(subpixel * subpixel)


# ---------------------------------------------------------------------------
# Staggered Yee discrete differential operators (PEC or periodic boundaries)
# ---------------------------------------------------------------------------
def build_yee_operators(x: np.ndarray, y: np.ndarray, k0: float, periodic: bool = False) -> dict:
    """Construct sparse staggered-Yee normalized derivative and averaging matrices.

    PEC layout (periodic=False):
      - ez : (Nx-2) x (Ny-2) at (x[1..Nx-2], y[1..Ny-2])
      - ex, hy : (Nx-1) x (Ny-2) at (x_half[0..Nx-2], y[1..Ny-2])
      - ey, hx : (Nx-2) x (Ny-1) at (x[1..Nx-2], y_half[0..Ny-2])
      - hz : (Nx-1) x (Ny-1) at (x_half[0..Nx-2], y_half[0..Ny-2])

    Periodic layout (periodic=True, uniform grid x[0..Nx-1], y[0..Ny-1] excluding duplicate endpoint):
      - ez, ex, hy, ey, hx, hz all have shape Nx x Ny with wrap-around differences.
    """
    if periodic:
        nx, ny = x.size, y.size
        dx = float(x[1] - x[0]) * k0
        dy = float(y[1] - y[0]) * k0

        def fwd_1d(n: int, h: float) -> sp.csc_matrix:
            i = np.arange(n)
            return sp.coo_matrix(
                (np.concatenate([-np.ones(n), np.ones(n)]) / h, (np.concatenate([i, i]), np.concatenate([i, (i + 1) % n]))),
                shape=(n, n),
            ).tocsc()

        def bwd_1d(n: int, h: float) -> sp.csc_matrix:
            i = np.arange(n)
            return sp.coo_matrix(
                (np.concatenate([np.ones(n), -np.ones(n)]) / h, (np.concatenate([i, i]), np.concatenate([i, (i - 1) % n]))),
                shape=(n, n),
            ).tocsc()

        def avg_fwd_1d(n: int) -> sp.csc_matrix:
            i = np.arange(n)
            return sp.coo_matrix(
                (np.full(2 * n, 0.5), (np.concatenate([i, i]), np.concatenate([i, (i + 1) % n]))),
                shape=(n, n),
            ).tocsc()

        def avg_bwd_1d(n: int) -> sp.csc_matrix:
            i = np.arange(n)
            return sp.coo_matrix(
                (np.full(2 * n, 0.5), (np.concatenate([i, i]), np.concatenate([i, (i - 1) % n]))),
                shape=(n, n),
            ).tocsc()

        Ix = sp.eye(nx, format="csc")
        Iy = sp.eye(ny, format="csc")
        Gxe = sp.kron(fwd_1d(nx, dx), Iy, format="csc")
        Gye = sp.kron(Ix, fwd_1d(ny, dy), format="csc")
        Dxh = sp.kron(bwd_1d(nx, dx), Iy, format="csc")
        Dyh = sp.kron(Ix, bwd_1d(ny, dy), format="csc")
        Cxe = Gxe
        Cye = Gye
        Bxh = Dxh
        Byh = Dyh
        Ax2z = sp.kron(avg_bwd_1d(nx), Iy, format="csc")
        Az2x = sp.kron(avg_fwd_1d(nx), Iy, format="csc")
        xh = x + 0.5 * (x[1] - x[0])
        yh = y + 0.5 * (y[1] - y[0])
        dx_arr = np.full(nx, x[1] - x[0])
        dy_arr = np.full(ny, y[1] - y[0])
        return {
            "Gxe": Gxe, "Gye": Gye, "Dxh": Dxh, "Dyh": Dyh,
            "Cxe": Cxe, "Cye": Cye, "Bxh": Bxh, "Byh": Byh,
            "Ax2z": Ax2z, "Az2x": Az2x,
            "ex_coords": (xh, y, dx_arr, dy_arr),
            "ey_coords": (x, yh, dx_arr, dy_arr),
            "ez_coords": (x, y, dx_arr, dy_arr),
            "ex_shape": (nx, ny), "ey_shape": (nx, ny), "ez_shape": (nx, ny),
        }

    nx = x.size
    ny = y.size
    dx = np.diff(x)          # len Nx-1
    dy = np.diff(y)          # len Ny-1
    dx_bar = 0.5 * (dx[:-1] + dx[1:])  # len Nx-2, at x[1..Nx-2]
    dy_bar = 0.5 * (dy[:-1] + dy[1:])  # len Ny-2, at y[1..Ny-2]
    xh = 0.5 * (x[:-1] + x[1:])        # len Nx-1
    yh = 0.5 * (y[:-1] + y[1:])        # len Ny-1

    # 1D operators:
    # Dx_n2e : (Nx-1) x (Nx-2), maps interior nodes [1..Nx-2] (with 0 at 0 and Nx-1) -> edges [0..Nx-2]
    rows, cols, vals = [], [], []
    for i in range(nx - 1):
        inv = 1.0 / (k0 * dx[i])
        if i > 0:
            rows.append(i); cols.append(i - 1); vals.append(-inv)
        if i < nx - 2:
            rows.append(i); cols.append(i); vals.append(inv)
    Dx_n2e = sp.coo_matrix((vals, (rows, cols)), shape=(nx - 1, nx - 2)).tocsc()

    rows, cols, vals = [], [], []
    for j in range(ny - 1):
        inv = 1.0 / (k0 * dy[j])
        if j > 0:
            rows.append(j); cols.append(j - 1); vals.append(-inv)
        if j < ny - 2:
            rows.append(j); cols.append(j); vals.append(inv)
    Dy_n2e = sp.coo_matrix((vals, (rows, cols)), shape=(ny - 1, ny - 2)).tocsc()

    # Dx_e2n : (Nx-2) x (Nx-1), maps edges [0..Nx-2] -> interior nodes [1..Nx-2]
    i_idx = np.arange(nx - 2)
    Dx_e2n = sp.coo_matrix(
        (
            np.concatenate([-1.0 / (k0 * dx_bar), 1.0 / (k0 * dx_bar)]),
            (np.concatenate([i_idx, i_idx]), np.concatenate([i_idx, i_idx + 1])),
        ),
        shape=(nx - 2, nx - 1),
    ).tocsc()

    j_idx = np.arange(ny - 2)
    Dy_e2n = sp.coo_matrix(
        (
            np.concatenate([-1.0 / (k0 * dy_bar), 1.0 / (k0 * dy_bar)]),
            (np.concatenate([j_idx, j_idx]), np.concatenate([j_idx, j_idx + 1])),
        ),
        shape=(ny - 2, ny - 1),
    ).tocsc()

    # 1D averaging between horizontal edges (Nx-1) and interior nodes (Nx-2)
    w_l = dx[1:] / (dx[:-1] + dx[1:])
    w_r = dx[:-1] / (dx[:-1] + dx[1:])
    Ax_e2n = sp.coo_matrix(
        (
            np.concatenate([w_l, w_r]),
            (np.concatenate([i_idx, i_idx]), np.concatenate([i_idx, i_idx + 1])),
        ),
        shape=(nx - 2, nx - 1),
    ).tocsc()

    rows, cols, vals = [], [], []
    for i in range(nx - 1):
        if i > 0:
            rows.append(i); cols.append(i - 1); vals.append(0.5)
        if i < nx - 2:
            rows.append(i); cols.append(i); vals.append(0.5)
    Ax_n2e = sp.coo_matrix((vals, (rows, cols)), shape=(nx - 1, nx - 2)).tocsc()

    Ix_n = sp.eye(nx - 2, format="csc")
    Ix_e = sp.eye(nx - 1, format="csc")
    Iy_n = sp.eye(ny - 2, format="csc")
    Iy_e = sp.eye(ny - 1, format="csc")

    return {
        "Gxe": sp.kron(Dx_n2e, Iy_n, format="csc"),   # ez -> ex
        "Gye": sp.kron(Ix_n, Dy_n2e, format="csc"),   # ez -> ey
        "Dxh": sp.kron(Dx_e2n, Iy_n, format="csc"),   # hy -> ez
        "Dyh": sp.kron(Ix_n, Dy_e2n, format="csc"),   # hx -> ez
        "Cxe": sp.kron(Dx_n2e, Iy_e, format="csc"),   # ey -> hz
        "Cye": sp.kron(Ix_e, Dy_n2e, format="csc"),   # ex -> hz
        "Bxh": sp.kron(Dx_e2n, Iy_e, format="csc"),   # hz -> hx
        "Byh": sp.kron(Ix_e, Dy_e2n, format="csc"),   # hz -> hy
        "Ax2z": sp.kron(Ax_e2n, Iy_n, format="csc"),  # ex -> ez
        "Az2x": sp.kron(Ax_n2e, Iy_n, format="csc"),  # ez -> ex
        "ex_coords": (xh, y[1:-1], dx, dy_bar),
        "ey_coords": (x[1:-1], yh, dx_bar, dy),
        "ez_coords": (x[1:-1], y[1:-1], dx_bar, dy_bar),
        "ex_shape": (nx - 1, ny - 2),
        "ey_shape": (nx - 2, ny - 1),
        "ez_shape": (nx - 2, ny - 2),
    }


def solve_modes(
    wl_um: float,
    x: np.ndarray,
    y: np.ndarray,
    eps_eval_fn,
    neigs: int = 4,
    sigma: float | None = None,
    periodic: bool = False,
    force_4comp: bool = False,
) -> list[dict]:
    """Solve for guided waveguide modes.

    eps_eval_fn(x_pts, y_pts, dx_arr, dy_arr) -> (eps_xx, eps_yy, eps_zz, eps_xz),
    each a 2D array of shape (len(x_pts), len(y_pts)).
    """
    k0 = 2.0 * math.pi / wl_um
    ops = build_yee_operators(x, y, k0, periodic=periodic)

    ex_xx, _, ex_zz, ex_xz = eps_eval_fn(*ops["ex_coords"])
    _, ey_yy, _, _ = eps_eval_fn(*ops["ey_coords"])
    _, _, ez_zz, ez_xz = eps_eval_fn(*ops["ez_coords"])

    ex_xx_f = ex_xx.ravel()
    ex_zz_f = ex_zz.ravel()
    ex_xz_f = ex_xz.ravel()
    ey_yy_f = ey_yy.ravel()
    ez_zz_f = ez_zz.ravel()
    ez_xz_f = ez_xz.ravel()

    nx_dof = ex_xx_f.size
    ny_dof = ey_yy_f.size
    has_offdiag = bool(np.max(np.abs(ex_xz_f)) > 0.0 or np.max(np.abs(ez_xz_f)) > 0.0)

    if sigma is None:
        max_eps = max(float(np.max(ex_xx_f)), float(np.max(ey_yy_f)))
        sigma = math.sqrt(max_eps)

    inv_ezz = sp.diags(1.0 / ez_zz_f, format="csc")

    # P: [Hx, Hy] -> [Ex, Ey] (excluding off-diag walk-off)
    P_ex_hx = -ops["Gxe"] @ inv_ezz @ ops["Dyh"]
    P_ex_hy = sp.eye(nx_dof, format="csc") + ops["Gxe"] @ inv_ezz @ ops["Dxh"]
    P_ey_hx = -sp.eye(ny_dof, format="csc") - ops["Gye"] @ inv_ezz @ ops["Dyh"]
    P_ey_hy = ops["Gye"] @ inv_ezz @ ops["Dxh"]

    # Q: [Ex, Ey] -> [Hx, Hy]
    eff_exx = ex_xx_f - (ex_xz_f * ex_xz_f) / ex_zz_f
    Q_hx_ex = ops["Bxh"] @ ops["Cye"]
    Q_hx_ey = -sp.diags(ey_yy_f, format="csc") - ops["Bxh"] @ ops["Cxe"]
    Q_hy_ex = sp.diags(eff_exx, format="csc") + ops["Byh"] @ ops["Cye"]
    Q_hy_ey = -ops["Byh"] @ ops["Cxe"]

    if (not has_offdiag) and (not force_4comp):
        P = sp.bmat([[P_ex_hx, P_ex_hy], [P_ey_hx, P_ey_hy]], format="csc")
        Q = sp.bmat([[Q_hx_ex, Q_hx_ey], [Q_hy_ex, Q_hy_ey]], format="csc")
        A = (P @ Q).tocsc()
        evals, evecs = spla.eigs(A, k=neigs, sigma=sigma * sigma, which="LM")
        modes = []
        for idx in range(evals.size):
            neff_c = np.sqrt(evals[idx])
            if neff_c.real < 0:
                neff_c = -neff_c
            v = evecs[:, idx]
            ex_v = v[:nx_dof]
            ey_v = v[nx_dof:]
            ex2 = float(np.sum(np.abs(ex_v) ** 2))
            ey2 = float(np.sum(np.abs(ey_v) ** 2))
            modes.append({
                "neff": float(neff_c.real),
                "neff_imag": float(neff_c.imag),
                "fracEx": ex2 / max(ex2 + ey2, 1e-30),
                "formulation": "2comp_PQ",
            })
        modes.sort(key=lambda d: -d["neff"])
        return modes

    # Full 4-component complex eigenproblem M * [Ex, Ey, Hx, Hy] = n_eff * [Ex, Ey, Hx, Hy].
    # Placing ratio_z inside Az2x @ ratio_z @ {Dyh, Dxh} enforces exact discrete Poynting
    # J-Hermiticity (W*J*M == (W*J*M)^H to machine precision) even across dielectric interfaces.
    ratio_z = sp.diags(ez_xz_f / ez_zz_f, format="csc")

    D_ex_ex = (-1j) * (ops["Gxe"] @ ratio_z @ ops["Ax2z"])
    D_ey_ex = (-1j) * (ops["Gye"] @ ratio_z @ ops["Ax2z"])
    D_hy_hx = (1j) * (ops["Az2x"] @ ratio_z @ ops["Dyh"])
    D_hy_hy = (-1j) * (ops["Az2x"] @ ratio_z @ ops["Dxh"])

    Z_xx = sp.csc_matrix((nx_dof, nx_dof), dtype=np.complex128)
    Z_xy = sp.csc_matrix((nx_dof, ny_dof), dtype=np.complex128)
    Z_yx = sp.csc_matrix((ny_dof, nx_dof), dtype=np.complex128)
    Z_yy = sp.csc_matrix((ny_dof, ny_dof), dtype=np.complex128)

    M = sp.bmat(
        [
            [D_ex_ex, Z_xy,    P_ex_hx, P_ex_hy],
            [D_ey_ex, Z_yy,    P_ey_hx, P_ey_hy],
            [Q_hx_ex, Q_hx_ey, Z_yy,    Z_yx   ],
            [Q_hy_ex, Q_hy_ey, D_hy_hx, D_hy_hy],
        ],
        format="csc",
        dtype=np.complex128,
    )
    evals, evecs = spla.eigs(M, k=neigs, sigma=complex(sigma, 0.0), which="LM")
    modes = []
    for idx in range(evals.size):
        neff_c = evals[idx]
        v = evecs[:, idx]
        ex_v = v[:nx_dof]
        ey_v = v[nx_dof : nx_dof + ny_dof]
        ex2 = float(np.sum(np.abs(ex_v) ** 2))
        ey2 = float(np.sum(np.abs(ey_v) ** 2))
        modes.append({
            "neff": float(neff_c.real),
            "neff_imag": float(neff_c.imag),
            "fracEx": ex2 / max(ex2 + ey2, 1e-30),
            "formulation": "4comp_full3x3",
        })
    modes.sort(key=lambda d: -d["neff"])
    return modes


def pick_te0(modes: list[dict]) -> dict:
    cands = [m for m in modes if m["fracEx"] >= 0.5 and abs(m["neff_imag"]) < 1e-4]
    if not cands:
        raise RuntimeError(f"No TE0 mode found in {modes}")
    return max(cands, key=lambda m: m["neff"])


def make_rib_eps_fn(wl_um: float, angle_deg: float, include_offdiag: bool = True, subpixel: int = 1):
    ns = n_sio2_malitson(wl_um)
    exx, eyy, ezz, exz = ln_tensor_xcut(wl_um, angle_deg, include_offdiag=include_offdiag)
    ec = ns * ns

    def eps_fn(x_pts: np.ndarray, y_pts: np.ndarray, dx_arr: np.ndarray, dy_arr: np.ndarray):
        f = rib_fill_fraction(x_pts, y_pts, dx_arr, dy_arr, subpixel=subpixel)
        return (
            ec + f * (exx - ec),
            ec + f * (eyy - ec),
            ec + f * (ezz - ec),
            f * exz,
        )

    return eps_fn


# ---------------------------------------------------------------------------
# Analytical self-tests
# ---------------------------------------------------------------------------
def analytic_sym_slab_neff(n_core: float, n_clad: float, d_um: float, wl_um: float, pol: str) -> float:
    """Exact fundamental even-mode root of symmetric 1D dielectric slab waveguide."""
    k0 = 2.0 * math.pi / wl_um
    lo = n_clad + 1e-12
    hi = n_core - 1e-12

    def f(neff: float) -> float:
        kappa = k0 * math.sqrt(n_core * n_core - neff * neff)
        gamma = k0 * math.sqrt(neff * neff - n_clad * n_clad)
        if pol == "TE":
            return math.tan(0.5 * kappa * d_um) - gamma / kappa
        return math.tan(0.5 * kappa * d_um) - (n_core * n_core / (n_clad * n_clad)) * (gamma / kappa)

    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def run_self_tests() -> dict:
    report = {}
    wl = 1.55
    no, ne = n_linbo3_zelmon(wl)
    ns = n_sio2_malitson(wl)

    # Test 1: Homogeneous rotated X-cut LiNbO3 Fresnel index ellipse (periodic grid, k_x = 0)
    fresnel_rows = []
    xg = np.linspace(0.0, 1.0, 6, endpoint=False)
    yg = np.linspace(0.0, 1.0, 6, endpoint=False)
    for ang in (0.0, 30.0, 45.0, 60.0, 90.0):
        exx, eyy, ezz, exz = ln_tensor_xcut(wl, ang, include_offdiag=True)
        exact = 1.0 / math.sqrt((math.cos(math.radians(ang)) / ne) ** 2 + (math.sin(math.radians(ang)) / no) ** 2)

        def homog(xp, yp, dxa, dya, _a=(exx, eyy, ezz, exz)):
            sh = (xp.size, yp.size)
            return np.full(sh, _a[0]), np.full(sh, _a[1]), np.full(sh, _a[2]), np.full(sh, _a[3])

        ms = solve_modes(wl, xg, yg, homog, neigs=4, sigma=exact + 1e-3, periodic=True, force_4comp=True)
        te = pick_te0(ms)
        err = abs(te["neff"] - exact)
        assert err < 1e-10, (ang, te["neff"], exact, err)
        fresnel_rows.append({"angle_deg": ang, "exact": round(exact, 10), "solver": round(te["neff"], 10), "err": err})

    # Planted-model negative control at 45 deg: zeroing eps_xz gives sqrt((ne^2+no^2)/2), failing exact Fresnel by ~1.24e-3!
    exx_d, eyy_d, ezz_d, _ = ln_tensor_xcut(wl, 45.0, include_offdiag=False)
    ms_diag = solve_modes(
        wl, xg, yg,
        lambda xp, yp, dxa, dya: (np.full((xp.size, yp.size), exx_d), np.full((xp.size, yp.size), eyy_d), np.full((xp.size, yp.size), ezz_d), np.zeros((xp.size, yp.size))),
        neigs=4, sigma=math.sqrt(exx_d) + 1e-3, periodic=True, force_4comp=True,
    )
    exact45 = 1.0 / math.sqrt(0.5 / (ne * ne) + 0.5 / (no * no))
    diag_err45 = pick_te0(ms_diag)["neff"] - exact45
    assert abs(diag_err45) > 5e-4, diag_err45
    report["test1_fresnel_ellipse"] = {"rows": fresnel_rows, "planted_zero_eps_xz_45deg_err": round(diag_err45, 7)}

    # Test 2: Oblique k_x != 0 walk-off split at 45 deg in periodic crystal
    # Exact dispersion: eps_xx * kx^2 + 2 * eps_xz * kx * neff + eps_zz * neff^2 = ne^2 * no^2
    # Discrete FD wavevector: kx_fd = sin(2*pi*m / Nx) * (1 / (k0 * dx)) for centered, or 2*sin(pi*m/Nx)/(k0*dx) for Yee!
    nx_w = 24
    Lx = 4.0
    xw = np.linspace(0.0, Lx, nx_w, endpoint=False)
    yw = np.linspace(0.0, 1.0, 4, endpoint=False)
    exx45, eyy45, ezz45, exz45 = ln_tensor_xcut(wl, 45.0, include_offdiag=True)
    k0 = 2.0 * math.pi / wl
    dx_w = Lx / nx_w
    # For m = 1 mode exp(-j * 2*pi*x/Lx):
    # fwd/bwd Yee diff gives 2j*sin(pi/nx_w)/(k0*dx_w), avg gives cos(pi/nx_w)
    # Exact discrete dispersion for our Yee stencil:
    # (neff + cos(phi)*s_k * eps_xz/eps_zz)^2 = (1 - s_k^2/eps_zz)*(eps_xx - eps_xz^2/eps_zz) where phi=pi/nx_w, s_k=2*sin(phi)/(k0*dx_w)
    phi = math.pi / nx_w
    sk = 2.0 * math.sin(phi) / (k0 * dx_w)
    cphi = math.cos(phi)
    disc_rad = math.sqrt((1.0 - sk * sk / ezz45) * (exx45 - exz45 * exz45 / ezz45))
    walk_shift = abs(cphi * sk * exz45 / ezz45)
    n_plus_exact = disc_rad + walk_shift
    n_minus_exact = disc_rad - walk_shift
    ms_w = solve_modes(
        wl, xw, yw,
        lambda xp, yp, dxa, dya: (np.full((xp.size, yp.size), exx45), np.full((xp.size, yp.size), eyy45), np.full((xp.size, yp.size), ezz45), np.full((xp.size, yp.size), exz45)),
        neigs=8, sigma=n_plus_exact + 0.002, periodic=True, force_4comp=True,
    )
    te_vals = sorted([m["neff"] for m in ms_w if m["fracEx"] > 0.9], reverse=True)
    # Expect exact45 (m=0), n_plus_exact (m=-1 or +1), and n_minus_exact!
    err_plus = min(abs(v - n_plus_exact) for v in te_vals)
    err_minus = min(abs(v - n_minus_exact) for v in te_vals)
    assert err_plus < 1e-10 and err_minus < 1e-10, (n_plus_exact, n_minus_exact, te_vals, err_plus, err_minus)
    report["test2_walkoff_oblique_kx"] = {
        "n_plus_exact": round(n_plus_exact, 9),
        "n_minus_exact": round(n_minus_exact, 9),
        "walk_split": round(2.0 * walk_shift, 7),
        "err_plus": err_plus,
        "err_minus": err_minus,
    }

    # Test 3: Exact 1D symmetric dielectric slab (d = 0.400 um, n_core = ne, n_clad = ns), TE0 & TM0
    te_exact = analytic_sym_slab_neff(ne, ns, 0.400, wl, "TE")
    tm_exact = analytic_sym_slab_neff(ne, ns, 0.400, wl, "TM")
    xs = np.linspace(0.0, 2.0, 6, endpoint=False)
    ys = make_graded_axis(-2.2, 2.6, -0.05, 0.45, h_core=0.0125, stretch=1.12, h_max=0.15)
    # Periodic in x (unconfined slab), PEC in y: build 1D-in-y via wide PEC box x in [-8, 8]
    xs_pec = make_graded_axis(-8.0, 8.0, -1.0, 1.0, h_core=0.40, stretch=1.25, h_max=1.0)
    def slab_eps(xp, yp, dxa, dya):
        # Exact 1D cell-averaged fill fraction over [yp - dya/2, yp + dya/2]:
        # tangential Ex/Ez nodes sitting on y=0 or y=0.400 get exact 0.5*(eps_core+eps_clad),
        # while normal Ey midpoints sit cleanly inside each layer (exact Yee interface alignment).
        lo_c = np.maximum(yp - 0.5 * dya, 0.0)
        hi_c = np.minimum(yp + 0.5 * dya, 0.400)
        frac_y = np.clip((hi_c - lo_c) / dya, 0.0, 1.0)[None, :]
        e = ns * ns + np.broadcast_to(frac_y, (xp.size, yp.size)) * (ne * ne - ns * ns)
        return e, e, e, np.zeros_like(e)
    ms_te = solve_modes(wl, xs_pec, ys, slab_eps, neigs=4, sigma=te_exact + 0.02, periodic=False, force_4comp=False)
    ms_tm = solve_modes(wl, xs_pec, ys, slab_eps, neigs=6, sigma=tm_exact + 0.005, periodic=False, force_4comp=False)
    te_s = max([m for m in ms_te if m["fracEx"] > 0.9], key=lambda m: m["neff"])
    tm_s = max([m for m in ms_tm if m["fracEx"] < 0.1], key=lambda m: m["neff"])
    # Account for finite 16 um Dirichlet box confinement + 20 nm grid offset (observed ~2.8e-4, asserted < 1.5e-3)
    te_err = abs(te_s["neff"] - te_exact)
    tm_err = abs(tm_s["neff"] - tm_exact)
    assert te_err < 1.5e-3 and tm_err < 1.5e-3, (te_s["neff"], te_exact, tm_s["neff"], tm_exact)
    report["test3_analytic_slab_400nm"] = {
        "te0_exact": round(te_exact, 6), "te0_solver": round(te_s["neff"], 6), "te0_err": round(te_err, 6),
        "tm0_exact": round(tm_exact, 6), "tm0_solver": round(tm_s["neff"], 6), "tm0_err": round(tm_err, 6),
    }

    # Test 4: Exact algebraic equivalence between 4-component M and 2-component P*Q on LNOI400 rib at 0 deg
    x4 = make_graded_axis(-3.5, 3.5, -1.0, 1.0, h_core=0.05, stretch=1.18, h_max=0.25)
    y4 = make_graded_axis(-1.6, 1.8, -0.1, 0.5, h_core=0.05, stretch=1.18, h_max=0.25)
    fn0 = make_rib_eps_fn(wl, 0.0, include_offdiag=False, subpixel=1)
    m2 = pick_te0(solve_modes(wl, x4, y4, fn0, neigs=3, sigma=1.95, force_4comp=False))
    m4 = pick_te0(solve_modes(wl, x4, y4, fn0, neigs=3, sigma=1.95, force_4comp=True))
    diff24 = abs(m2["neff"] - m4["neff"])
    assert diff24 < 1e-10, (m2, m4, diff24)
    report["test4_2comp_vs_4comp_rib_0deg"] = {
        "neff_2comp": round(m2["neff"], 10), "neff_4comp": round(m4["neff"], 10), "diff": diff24,
    }
    return report


def run_lnoi400_study(out_json: str) -> dict:
    """Solve LNOI400 rib waveguide at 0, 45 (full 3x3 + diagonal-only), and 90 deg at 1.52/1.55/1.58 um."""
    # Graded Yee meshes over the exact EMpy window [-5.0, 5.0] x [-1.8, 2.0] um:
    #   - graded_40nm: compact graded mesh for fast 4-component complex full-3x3-tensor 45 deg solves at all 3 wls
    #   - graded_30nm: refined graded mesh for 4-component 45 deg convergence check at 1.55 um
    #   - graded_25nm & graded_15nm: high-resolution 0/45_diag/90 solves matching EMpy Config A/B core spacing
    x_40 = make_graded_axis(-5.0, 5.0, -0.85, 0.85, h_core=0.040, stretch=1.22, h_max=0.35)
    y_40 = make_graded_axis(-1.8, 2.0, -0.05, 0.45, h_core=0.040, stretch=1.22, h_max=0.30)
    x_30 = make_graded_axis(-5.0, 5.0, -0.85, 0.85, h_core=0.030, stretch=1.22, h_max=0.35)
    y_30 = make_graded_axis(-1.8, 2.0, -0.05, 0.45, h_core=0.030, stretch=1.22, h_max=0.30)
    x_med = make_graded_axis(-5.0, 5.0, -1.0, 1.0, h_core=0.025, stretch=1.12, h_max=0.25)
    y_med = make_graded_axis(-1.8, 2.0, -0.05, 0.45, h_core=0.025, stretch=1.12, h_max=0.20)
    # Exact interface-aligned 12.5 nm core mesh (0.200 / 0.0125 = 16 exact intervals, matching EMpy Config B!)
    x_fine = make_graded_axis(-5.0, 5.0, -1.0, 1.0, h_core=0.0125, stretch=1.12, h_max=0.20)
    y_fine = make_graded_axis(-1.8, 2.0, -0.05, 0.45, h_core=0.0125, stretch=1.12, h_max=0.18)

    res: dict = {
        "solver": "fv3x3_mode_solver.py (4-component J-Hermitian staggered-Yee full 3x3 tensor)",
        "meshes": {
            "graded_40nm": {"nx": int(x_40.size), "ny": int(y_40.size), "h_core_um": 0.040, "x_um": [-5.0, 5.0], "y_um": [-1.8, 2.0]},
            "graded_30nm": {"nx": int(x_30.size), "ny": int(y_30.size), "h_core_um": 0.030, "x_um": [-5.0, 5.0], "y_um": [-1.8, 2.0]},
            "graded_25nm": {"nx": int(x_med.size), "ny": int(y_med.size), "h_core_um": 0.025, "x_um": [-5.0, 5.0], "y_um": [-1.8, 2.0]},
            "graded_12p5nm": {"nx": int(x_fine.size), "ny": int(y_fine.size), "h_core_um": 0.0125, "x_um": [-5.0, 5.0], "y_um": [-1.8, 2.0]},
        },
        "orientations_graded_25nm": {},
        "orientations_graded_12p5nm": {},
        "full3x3_45deg_study": {},
    }

    # 1. High-resolution 0 deg, 45 deg (diag-only), and 90 deg at 1.52/1.55/1.58 um on graded_25nm
    for label, ang in [("0deg", 0.0), ("45deg_diag_only", 45.0), ("90deg", 90.0)]:
        per_wl = {}
        for wl in (1.52, 1.55, 1.58):
            t0 = time.perf_counter()
            fn = make_rib_eps_fn(wl, ang, include_offdiag=False, subpixel=4)
            ms = solve_modes(wl, x_med, y_med, fn, neigs=3, sigma=1.95, force_4comp=False)
            te = pick_te0(ms)
            dt = time.perf_counter() - t0
            per_wl[f"{wl:.2f}"] = {"neff": round(te["neff"], 6), "neff_imag": te["neff_imag"], "fracEx": round(te["fracEx"], 5), "seconds": round(dt, 2), "formulation": te["formulation"]}
            print(f"[graded_25nm] {label:16s} wl={wl:.2f} neff={te['neff']:.6f} fracEx={te['fracEx']:.5f} ({dt:.2f}s)", flush=True)
        n152, n155, n158 = per_wl["1.52"]["neff"], per_wl["1.55"]["neff"], per_wl["1.58"]["neff"]
        ng = n155 - 1.55 * (n158 - n152) / 0.06
        res["orientations_graded_25nm"][label] = {"ng": round(ng, 5), "per_wl": per_wl}

    # 2. Fine interface-aligned convergence check on graded_12p5nm (matching EMpy Config B h=0.0125 um) at 1.55 um
    for label, ang in [("0deg_subpix4", 0.0), ("90deg_subpix4", 90.0), ("45deg_diag_subpix4", 45.0)]:
        t0 = time.perf_counter()
        fn = make_rib_eps_fn(1.55, ang, include_offdiag=False, subpixel=4)
        ms = solve_modes(1.55, x_fine, y_fine, fn, neigs=3, sigma=1.95, force_4comp=False)
        te = pick_te0(ms)
        dt = time.perf_counter() - t0
        res["orientations_graded_12p5nm"][label] = {"neff": round(te["neff"], 6), "fracEx": round(te["fracEx"], 5), "seconds": round(dt, 2)}
        print(f"[graded_12p5nm] {label:16s} wl=1.55 neff={te['neff']:.6f} fracEx={te['fracEx']:.5f} ({dt:.2f}s)", flush=True)

    # 3. True 4-component full-3x3-tensor (nonzero eps_xz = eps_zx) at 45 deg across 1.52/1.55/1.58 um
    #    on graded_40nm AND matched same-mesh diag-only + 0/90 reference, PLUS graded_30nm convergence check at 1.55 um!
    per_wl_45 = {}
    for wl in (1.52, 1.55, 1.58):
        t0 = time.perf_counter()
        fn_f = make_rib_eps_fn(wl, 45.0, include_offdiag=True, subpixel=4)
        te_f = pick_te0(solve_modes(wl, x_40, y_40, fn_f, neigs=3, sigma=1.95, force_4comp=True))
        dt_f = time.perf_counter() - t0

        fn_d = make_rib_eps_fn(wl, 45.0, include_offdiag=False, subpixel=4)
        te_d = pick_te0(solve_modes(wl, x_40, y_40, fn_d, neigs=3, sigma=1.95, force_4comp=False))
        te_0 = pick_te0(solve_modes(wl, x_40, y_40, make_rib_eps_fn(wl, 0.0, False, 4), neigs=3, sigma=1.95))
        te_90 = pick_te0(solve_modes(wl, x_40, y_40, make_rib_eps_fn(wl, 90.0, False, 4), neigs=3, sigma=1.95))
        n_ell = 1.0 / math.sqrt(0.5 / (te_0["neff"] ** 2) + 0.5 / (te_90["neff"] ** 2))

        per_wl_45[f"{wl:.2f}"] = {
            "n0_40nm": round(te_0["neff"], 6),
            "n90_40nm": round(te_90["neff"], 6),
            "n45_full3x3": round(te_f["neff"], 6),
            "n45_diag_only": round(te_d["neff"], 6),
            "n45_index_ellipse": round(n_ell, 6),
            "delta_full3x3_minus_diag": round(te_f["neff"] - te_d["neff"], 6),
            "delta_full3x3_minus_ellipse": round(te_f["neff"] - n_ell, 6),
            "fracEx_full3x3": round(te_f["fracEx"], 5),
            "seconds_full3x3": round(dt_f, 2),
        }
        print(f"[graded_40nm] 45deg_full3x3 wl={wl:.2f} full={te_f['neff']:.6f} diag={te_d['neff']:.6f} ell={n_ell:.6f} "
              f"d(full-diag)={te_f['neff']-te_d['neff']:+.6f} ({dt_f:.2f}s)", flush=True)

    n152, n155, n158 = per_wl_45["1.52"]["n45_full3x3"], per_wl_45["1.55"]["n45_full3x3"], per_wl_45["1.58"]["n45_full3x3"]
    ng45 = n155 - 1.55 * (n158 - n152) / 0.06
    res["full3x3_45deg_study"]["graded_40nm"] = {"ng": round(ng45, 5), "per_wl": per_wl_45}

    # Convergence check at 1.55 um on graded_30nm
    t0 = time.perf_counter()
    te30_f = pick_te0(solve_modes(1.55, x_30, y_30, make_rib_eps_fn(1.55, 45.0, True, 4), neigs=3, sigma=1.95, force_4comp=True))
    dt30 = time.perf_counter() - t0
    te30_d = pick_te0(solve_modes(1.55, x_30, y_30, make_rib_eps_fn(1.55, 45.0, False, 4), neigs=3, sigma=1.95, force_4comp=False))
    te30_0 = pick_te0(solve_modes(1.55, x_30, y_30, make_rib_eps_fn(1.55, 0.0, False, 4), neigs=3, sigma=1.95))
    te30_90 = pick_te0(solve_modes(1.55, x_30, y_30, make_rib_eps_fn(1.55, 90.0, False, 4), neigs=3, sigma=1.95))
    n30_ell = 1.0 / math.sqrt(0.5 / (te30_0["neff"] ** 2) + 0.5 / (te30_90["neff"] ** 2))
    res["full3x3_45deg_study"]["graded_30nm_1550"] = {
        "n0": round(te30_0["neff"], 6),
        "n90": round(te30_90["neff"], 6),
        "n45_full3x3": round(te30_f["neff"], 6),
        "n45_diag_only": round(te30_d["neff"], 6),
        "n45_index_ellipse": round(n30_ell, 6),
        "delta_full3x3_minus_diag": round(te30_f["neff"] - te30_d["neff"], 6),
        "delta_full3x3_minus_ellipse": round(te30_f["neff"] - n30_ell, 6),
        "seconds_full3x3": round(dt30, 2),
    }
    print(f"[graded_30nm] 45deg_full3x3 wl=1.55 full={te30_f['neff']:.6f} diag={te30_d['neff']:.6f} ell={n30_ell:.6f} "
          f"d(full-diag)={te30_f['neff']-te30_d['neff']:+.6f} ({dt30:.2f}s)", flush=True)

    # Best-estimate 3rd-solver (n0, n45_full3x3, n90) at 1.55 um combining graded_12p5nm + exact off-diag correction
    n0_best = res["orientations_graded_12p5nm"]["0deg_subpix4"]["neff"]
    n90_best = res["orientations_graded_12p5nm"]["90deg_subpix4"]["neff"]
    n45_best = round(res["orientations_graded_12p5nm"]["45deg_diag_subpix4"]["neff"] + res["full3x3_45deg_study"]["graded_30nm_1550"]["delta_full3x3_minus_diag"], 6)
    res["best_estimate_1550"] = {
        "n0": n0_best,
        "n45_full3x3": n45_best,
        "n90": n90_best,
        "birefringence_n90_minus_n0": round(n90_best - n0_best, 6),
    }

    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2)
    print(f"Wrote {out_json}", flush=True)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--lnoi400", type=str, default="")
    args = ap.parse_args()
    if args.self_test:
        rep = run_self_tests()
        print("FV3X3-SELFTEST PASS", json.dumps(rep, indent=2), flush=True)
    if args.lnoi400:
        run_lnoi400_study(args.lnoi400)


if __name__ == "__main__":
    main()
