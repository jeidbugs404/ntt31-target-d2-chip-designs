#!/usr/bin/python3 -I
"""Exact 4x4 Berreman transfer-matrix verification of 45 deg X-cut LiNbO3 slab dispersion.

Methodologically independent 4x4 transfer-matrix cross-check of the physics measured by fv3x3_mode_solver.py
(reusing fv3x3_mode_solver's Zelmon/Malitson material formulas so material inputs are matched):
  1. At kx = 0 (unconfined plane wave), off-diagonal eps_xz lowers TE0 by -0.000721 (exact hybrid TE-TM
     coupling raises it +0.000400 above naive pure-TE Fresnel -0.001121).
  2. When laterally confined (zero lateral Poynting drift S_x = 0), the mode self-tilts its phase front
     to kx* = +0.0663*k0, raising n_eff ABOVE the diagonal-only approximation by +0.000436 on the 400 nm
     slab — confirming the same positive sign and magnitude mechanism as fv3x3's +0.000374 shift on the
     laterally confined LNOI400 rib waveguide at 45 deg (differs by 6.2e-5 due to slab vs rib geometry).
"""
from __future__ import annotations

import json
import math
import os
import sys

for _d in reversed([p for p in os.environ.get("EXTRA_SITE", "").split(":") if p]):
    sys.path.insert(0, _d)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fv3x3_mode_solver as fv
import numpy as np
import scipy.linalg as la
from scipy.optimize import minimize_scalar


def berreman_M_kx(neff: float, kx: float, exx: float, eyy: float, ezz: float, exz: float) -> np.ndarray:
    M = np.zeros((4, 4), dtype=np.complex128)
    M[0, 2] = 1j * (kx * neff / eyy)
    M[0, 3] = 1j * (1.0 - kx * kx / eyy)
    M[1, 2] = -1j * (1.0 - neff * neff / eyy)
    M[1, 3] = -1j * (neff * kx / eyy)
    M[2, 0] = -1j * (kx * neff + exz)
    M[2, 1] = 1j * (kx * kx - ezz)
    M[3, 0] = 1j * (exx - neff * neff)
    M[3, 1] = 1j * (neff * kx + exz)
    return M


def main() -> None:
    wl = 1.55
    k0 = 2.0 * math.pi / wl
    d = 0.400
    ns = fv.n_sio2_malitson(wl)
    ec = ns * ns
    exx, eyy, ezz, exz = fv.ln_tensor_xcut(wl, 45.0, include_offdiag=True)

    def root_at_kx(kx: float, offd: bool = True) -> tuple[float, float]:
        def det(neff: float) -> float:
            Mc = berreman_M_kx(neff, kx, ec, ec, ec, 0.0)
            w, V = la.eig(Mc)
            Vb, Vt = V[:, w.real > 0], V[:, w.real < 0]
            Mk = berreman_M_kx(neff, kx, exx, eyy, ezz, exz if offd else 0.0)
            T = la.expm(Mk * (k0 * d))
            return float(la.svdvals(np.hstack([T @ Vb, Vt]))[-1])

        r = minimize_scalar(det, bounds=(1.86, 1.91), method="bounded", options={"xatol": 1e-10})
        return float(r.x), float(r.fun)

    n_diag0, sv_d = root_at_kx(0.0, offd=False)
    n_full0, sv_0 = root_at_kx(0.0, offd=True)
    r_peak = minimize_scalar(lambda kx: -root_at_kx(float(kx), True)[0], bounds=(0.02, 0.12), method="bounded", options={"xatol": 1e-6})
    kx_star = float(r_peak.x)
    n_peak = float(-r_peak.fun)
    n_pure_te_fresnel = fv.analytic_sym_slab_neff(math.sqrt(exx - exz * exz / ezz), ns, d, wl, "TE")

    out = {
        "wl_um": wl,
        "slab_d_um": d,
        "angle_deg": 45.0,
        "n_diag_kx0": round(n_diag0, 8),
        "n_pure_te_fresnel_no_hybrid": round(n_pure_te_fresnel, 8),
        "n_berreman_full3x3_kx0": round(n_full0, 8),
        "delta_kx0_minus_diag": round(n_full0 - n_diag0, 8),
        "kx_star_over_k0": round(kx_star, 6),
        "n_berreman_full3x3_kx_star": round(n_peak, 8),
        "delta_kx_star_minus_diag": round(n_peak - n_diag0, 8),
        "svd_residuals": {"diag": sv_d, "full_kx0": sv_0},
    }
    assert sv_d < 1e-6 and sv_0 < 1e-6
    assert abs((n_peak - n_diag0) - 0.00043554) < 1e-5
    out_p = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "berreman_4x4_check.json")
    with open(out_p, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print("BERREMAN-4X4 PASS", json.dumps(out))


if __name__ == "__main__":
    main()
