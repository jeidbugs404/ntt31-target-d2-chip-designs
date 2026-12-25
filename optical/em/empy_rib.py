#!/usr/bin/env python3
"""Second-tool confirmation of the exp06 LNOI400 rib-waveguide mode numbers
with EMpy 3.0.2's full-vectorial finite-difference mode solver
(EMpy.modesolvers.FD.VFDModeSolver, Fallahkhair/Li/Murphy JLT 26(11) 1423
(2008)).

Geometry and materials are copied from the pinned numbered copy
in/exp06_lnoi400_fde.py.txt (line quotes in REPORT.md):

  - stack: 200 nm LN slab (z in [0, 0.200] um) + 200 nm LN ridge
    (z in (0.200, 0.400] um); half-etched rib, 13.0 deg sidewall,
    width_ref="top" (nominal 1.0 um width at the ridge top z=0.400);
    SiO2 BOX below z=0, SiO2 cladding above; slab laterally extends
    beyond the window ("continuous slab (10 um wide)", exp06 line 179).
  - materials: congruent LiNbO3 Zelmon et al. (1997) Sellmeier
    (n_o(1.55)=2.2111, n_e(1.55)=2.1376), fused SiO2 Malitson (1965)
    Sellmeier (n(1.55)=1.4440) -- functions copied verbatim from exp06
    lines 38-55, so material dispersion is identical.
  - crystal: X-cut LN (surface normal = crystal X, chip x = crystal Y,
    chip y = crystal Z; optic axis = crystal Z, uniaxial).
      0 deg  (prop along chip x = crystal Y): EMpy x = lateral = crystal Z
             (optic axis) -> eps_xx = ne^2; EMpy y = vertical = crystal X
             -> eps_yy = no^2; propagation = crystal Y -> eps_zz = no^2.
             exp06 TE (E_y || Z) sees n_e; TM (E_z || X) sees n_o.
      90 deg (prop along chip y = crystal Z = optic axis): EMpy x =
             lateral = crystal Y -> eps_xx = no^2; EMpy y = crystal X ->
             eps_yy = no^2; propagation = crystal Z -> eps_zz = ne^2.
             exp06 TE (E_x || Y) and TM (E_z || X) both see n_o.
  - mode: the fundamental of the polarization exp06 reports (its TE0:
    dominant lateral E). In EMpy coordinates the lateral E is Ex, so the
    selection is the highest-neff mode with
    sum|Ex|^2 / (sum|Ex|^2 + sum|Ey|^2) >= 0.5.
  - ng = neff - lambda*dneff/dlambda, central difference from solves at
    1.52/1.55/1.58 um, exactly exp06 line 297:
    ng = n155 - 1.55*(n158 - n152)/0.06.

EMpy conventions (read from pypi-r1-site/EMpy/modesolvers/FD.py):
  - VFDModeSolver(wl, x, y, epsfunc, boundary): x/y are 1-D grids (the
    H-field grid; eps is sampled by EMpy at the midpoints between
    consecutive grid points, edge values duplicated -- FD.py lines
    362-389, 410-414); propagation is along EMpy z.
  - epsfunc(xc, yc) must return shape (len(xc), len(yc), 5) ordered
    [eps_xx, eps_xy, eps_yx, eps_yy, eps_zz] (FD.py docstring lines
    326-341 and _get_eps lines 362-389).
  - boundary string order North, south, east, west; '0' = H zero
    immediately outside (FD.py lines 339-345, 700-745). We use '0000'
    (Dirichlet on all walls), which is the EMpy counterpart of exp06's
    hard termination at the window edges (exp06 lines 213, 227-228).
  - solve(neigs, tol, guess): shift-invert ARPACK; modes are returned
    normalized, sorted by descending neff (FD.py lines 2045-2145).
    We pass guess=None: EMpy then shifts at the maximum transverse
    permittivity (FD.py lines 2079-2085, _eps_shift lines 418-427), and
    "LM" on the shifted operator returns the TOP of the spectrum, which
    is the guided ladder headed by the fundamental. A guess BELOW the
    fundamental makes ARPACK return the eigenvalues closest to the shift
    and skip the fundamental (run-03 pilot: 0deg returned the 1.65-1.71
    cluster instead of the 1.795 TE0).

Configs (all solve BOTH orientations at 1.52/1.55/1.58 um):
  S : sanity check, isotropic LN slab (200 and 400 nm) on SiO2, compared
      with exp06's analytic slab roots (results copy lines 11-16);
      h=0.025 um, WIDE window x in [-5,5] (narrow walls laterally
      quantize the unconfined slab mode; see run_config_slab docstring).
  A : rib, uniform mesh h=0.025 um, window x in [-5,5], y in [-1.8,2.0]
      (slab fills the window, as in exp06: 10 um window, slab >= window).
  B : rib, uniform mesh h=0.0125 um (2x finer than A), same window.
  C : rib, larger window x in [-8,8], y in [-2.5,2.5], mesh h=H_C
      (0.0167 um, 959x300 grid: h=0.0125 here would need ~514k points
      x 6 solves, too slow for the 1800 s sandbox limit); slab still
      fills the window; tests wall placement.

Usage: python3 empy_rib.py RUN_DIR [CONFIGS]
  RUN_DIR : existing writable folder (lab-sbx --out); results.json is
            written there with open(path, 'x') and printed.
  CONFIGS : optional comma-separated subset of "S,A,B,C" (default all).
"""

import sys
import os
import json
import time
import math

# Extra dependency dirs (unpacked EMpy and scipy wheels, a matplotlib stub) go at the FRONT of sys.path, first
# listed first, from the colon-separated environment variable EXTRA_SITE (unset: the interpreter's own packages).
for _d in reversed([p for p in os.environ.get("EXTRA_SITE", "").split(":") if p]):
    sys.path.insert(0, _d)

import numpy as np
import scipy

# The mpl stub raises RuntimeError from its module-level __getattr__, which
# breaks EMpy's `from matplotlib import pyplot as plt` (importlib's hasattr
# probe hits the raise). Pre-import and bind the stub submodule as a package
# attribute so the from-import finds it in matplotlib.__dict__; the stub
# still raises on ANY use of pyplot, and nothing here uses it.
import matplotlib  # noqa: F401  (stub)
import matplotlib.pyplot  # noqa: F401  (stub)
import matplotlib as _mpl

_mpl.pyplot = sys.modules["matplotlib.pyplot"]

import EMpy
from EMpy.modesolvers.FD import VFDModeSolver

# ---------------------------------------------------------------- materials
# Verbatim from exp06_lnoi400_fde.py.txt lines 38-43 and 46-55.


def n_linbo3_zelmon(wl_um: float):
    """Zelmon et al. (JOSA B 14, 3319, 1997) congruent LiNbO3 Sellmeier."""
    l2 = wl_um * wl_um
    no2 = 1.0 + 2.6734 * l2 / (l2 - 0.01764) + 1.2290 * l2 / (l2 - 0.05914) + 12.614 * l2 / (l2 - 474.60)
    ne2 = 1.0 + 2.9804 * l2 / (l2 - 0.02047) + 0.5981 * l2 / (l2 - 0.0666) + 8.9543 * l2 / (l2 - 416.08)
    return math.sqrt(no2), math.sqrt(ne2)


def n_sio2_malitson(wl_um: float) -> float:
    """Malitson (JOSA 55, 1205, 1965) fused silica Sellmeier."""
    l2 = wl_um * wl_um
    n2 = (
        1.0
        + 0.6961663 * l2 / (l2 - 0.0684043 ** 2)
        + 0.4079426 * l2 / (l2 - 0.1162414 ** 2)
        + 0.8974794 * l2 / (l2 - 9.896161 ** 2)
    )
    return math.sqrt(n2)


# ---------------------------------------------------------------- geometry
H_SLAB = 0.200          # exp06 line 9: LN_SLAB z in [0, 0.200] um
H_RIDGE = 0.200         # exp06 line 10: LN_RIDGE z in [0.200, 0.400] um
W_NOM = 1.0             # exp06 lines 17, 294: xs_rwg1000 w = 1.0 um
TAN_SW = math.tan(math.radians(13.0))  # exp06 lines 11, 154: 13.0 deg sidewall
Z_TOP = H_SLAB + H_RIDGE              # ridge top, width_ref="top" (exp06 line 182)

WLS = (1.52, 1.55, 1.58)  # exp06 lines 294-297 (ng central difference)


def rib_epsfunc(wl_um: float, angle_deg: float):
    """Dielectric tensor of the rib cross-section for EMpy VFDModeSolver.

    EMpy x = lateral, EMpy y = vertical (= chip z), propagation = EMpy z.
    Returns epsfunc(xc, yc) -> array (len(xc), len(yc), 5) ordered
    [eps_xx, eps_xy, eps_yx, eps_yy, eps_zz].
    """
    no, ne = n_linbo3_zelmon(wl_um)
    ns = n_sio2_malitson(wl_um)
    if angle_deg == 0.0:
        # prop along crystal Y; EMpy x = crystal Z (optic axis), EMpy y = crystal X
        core = np.array([ne * ne, 0.0, 0.0, no * no, no * no])
    elif angle_deg == 90.0:
        # prop along crystal Z (optic axis); EMpy x = crystal Y, EMpy y = crystal X
        core = np.array([no * no, 0.0, 0.0, no * no, ne * ne])
    else:
        raise ValueError(f"unsupported orientation {angle_deg}")
    clad = np.array([ns * ns, 0.0, 0.0, ns * ns, ns * ns])

    def epsf(xc, yc):
        xc = np.asarray(xc)
        yc = np.asarray(yc)
        out = np.broadcast_to(clad, (xc.shape[0], yc.shape[0], 5)).copy()
        y = yc[None, :]
        w_z = W_NOM + 2.0 * (Z_TOP - y) * TAN_SW  # exp06 line 182, width_ref="top"
        in_core = ((y >= 0.0) & (y <= H_SLAB)) | (
            ((y > H_SLAB) & (y <= Z_TOP)) & (np.abs(xc[:, None]) <= 0.5 * w_z)
        )
        out[in_core] = core
        return out

    return epsf


def slab_epsfunc(wl_um: float, core_n: float, thick_um: float):
    """Isotropic LN slab of thickness thick_um on SiO2 (sanity config S)."""
    ns = n_sio2_malitson(wl_um)
    core = np.array([core_n * core_n, 0.0, 0.0, core_n * core_n, core_n * core_n])
    clad = np.array([ns * ns, 0.0, 0.0, ns * ns, ns * ns])

    def epsf(xc, yc):
        xc = np.asarray(xc)
        yc = np.asarray(yc)
        out = np.broadcast_to(clad, (xc.shape[0], yc.shape[0], 5)).copy()
        out[:, (yc >= 0.0) & (yc <= thick_um)] = core
        return out

    return epsf


# ---------------------------------------------------------------- machinery
def make_axis(lo: float, hi: float, h: float) -> np.ndarray:
    n = int(round((hi - lo) / h))
    return np.linspace(lo, hi, n + 1)


def mode_row(m) -> dict:
    ex2 = float(np.sum(np.abs(m.Ex) ** 2))
    ey2 = float(np.sum(np.abs(m.Ey) ** 2))
    ez2 = float(np.sum(np.abs(m.Ez) ** 2))
    return {
        "neff": float(np.real(m.neff)),
        "neff_imag": float(np.imag(m.neff)),
        "fracEx": ex2 / (ex2 + ey2),
        "fracEx_incl_Ez": ex2 / (ex2 + ey2 + ez2),
    }


def run_solve(wl, x, y, epsf, neigs, guess):
    t0 = time.perf_counter()
    solver = VFDModeSolver(wl, x, y, epsf, "0000")
    solver.solve(neigs=neigs, tol=0, guess=guess)
    dt = time.perf_counter() - t0
    rows = sorted((mode_row(m) for m in solver.modes), key=lambda d: -d["neff"])
    return rows, dt


def pick_fundamental(rows):
    """Highest-neff mode whose lateral E (EMpy Ex) dominates: the same
    polarization exp06 reports (its TE0, dominant in-plane/lateral E)."""
    cands = [d for d in rows if d["fracEx"] >= 0.5]
    if not cands:
        return None
    return max(cands, key=lambda d: d["neff"])


# ARPACK shift: pass guess=None so EMpy uses its default shift at the maximum
# transverse permittivity (FD.py lines 2083-2090); shift-invert "LM" then
# returns the TOP of the spectrum, which contains the fundamental. A guess
# BELOW the fundamental makes ARPACK return the eigenvalues closest to the
# shift and SKIP the fundamental (hit in the run-03 pilot: 0deg returned the
# 1.65-1.71 cluster instead of the ~1.79 TE0).
H_C = 0.0167  # mesh of config C (larger window): 961x301 grid; h=0.0125 here
              # would need ~514k points/solve x 6 solves, too slow for --time 1800
CONFIGS = {
    "A": {"h": 0.025, "x": (-5.0, 5.0), "y": (-1.8, 2.0), "neigs": 3},
    "B": {"h": 0.0125, "x": (-5.0, 5.0), "y": (-1.8, 2.0), "neigs": 3},
    "C": {"h": H_C, "x": (-8.0, 8.0), "y": (-2.5, 2.5), "neigs": 3},
}


def run_config_rib(name, cfg, results):
    x = make_axis(cfg["x"][0], cfg["x"][1], cfg["h"])
    y = make_axis(cfg["y"][0], cfg["y"][1], cfg["h"])
    entry = {
        "mesh_h_um": cfg["h"],
        "nx": int(x.size),
        "ny": int(y.size),
        "window_x_um": list(cfg["x"]),
        "window_y_um": list(cfg["y"]),
        "boundary": "0000 (Dirichlet: H zero immediately outside all four walls)",
        "neigs": cfg["neigs"],
        "orientations": {},
    }
    for ang in (0.0, 90.0):
        per_wl = {}
        t_ang = 0.0
        for wl in WLS:
            key = f"{wl:.2f}"
            try:
                rows, dt = run_solve(wl, x, y, rib_epsfunc(wl, ang), cfg["neigs"], None)
            except Exception as exc:  # keep the run alive; record the failure
                rows, dt = None, time.perf_counter()
                per_wl[key] = {"error": f"{type(exc).__name__}: {exc}"}
                print(f"[{name}] {ang}deg wl={key} FAILED {type(exc).__name__}: {exc}", flush=True)
                continue
            t_ang += dt
            fund = pick_fundamental(rows)
            per_wl[key] = {
                "fundamental": fund,
                "all_modes": rows,
                "runtime_s": round(dt, 2),
            }
            print(
                f"[{name}] {ang:.0f}deg wl={key} neff={fund['neff'] if fund else None} "
                f"fracEx={fund['fracEx'] if fund else None:.4f} t={dt:.1f}s",
                flush=True,
            )
        if all(k in per_wl for k in ("1.52", "1.55", "1.58")) and all(
            "fundamental" in per_wl[k] for k in ("1.52", "1.55", "1.58")
        ):
            n152 = per_wl["1.52"]["fundamental"]["neff"]
            n155 = per_wl["1.55"]["fundamental"]["neff"]
            n158 = per_wl["1.58"]["fundamental"]["neff"]
            ng = n155 - 1.55 * (n158 - n152) / 0.06  # exp06 line 297
        else:
            ng = None
        entry["orientations"][f"{ang:.0f}deg"] = {
            "ng_um": None if ng is None else round(ng, 5),
            "runtime_s_total": round(t_ang, 2),
            "per_wavelength": per_wl,
        }
    results[name] = entry


def run_config_slab(results):
    """Isotropic slab sanity check vs exp06 analytic slab roots
    (results copy lines 11-16): 200 nm slab with n=ne (0deg TE) and n=no
    (90deg TE); 400 nm slab likewise. h=0.025 um, x in [-5,5] (WIDE window,
    as for the rib configs), y in [-1.8,2.0]; the slab fills the x window so
    the mode is nearly x-independent and must reproduce the 1-D analytic
    dispersion root. The window MUST be wide: with the run-03 pilot's
    +-0.75 um walls the laterally unconfined slab mode is not an eigenvector
    of the Dirichlet operator and lateral quantization (k_x=pi/Lx) pulled
    neff down by ~0.08 (measured 1.579 vs analytic 1.660). Verified with a
    standalone spectral diagnostic (run-04 folder): +-5 um walls give
    1.65752 vs analytic 1.65981 (delta -0.0023)."""
    h = 0.025
    x = make_axis(-5.0, 5.0, h)
    y = make_axis(-1.8, 2.0, h)
    no155, ne155 = n_linbo3_zelmon(1.55)
    entry = {"mesh_h_um": h, "nx": int(x.size), "ny": int(y.size),
             "window_x_um": [-5.0, 5.0], "window_y_um": [-1.8, 2.0],
             "wavelength_um": 1.55, "neigs": 2, "slabs": {}}
    for label, core_n, thick in (
        ("slab200_TE_0deg_ne", ne155, 0.200),
        ("slab200_TE_90deg_no", no155, 0.200),
        ("slab400_TE_0deg_ne", ne155, 0.400),
        ("slab400_TE_90deg_no", no155, 0.400),
    ):
        try:
            rows, dt = run_solve(1.55, x, y, slab_epsfunc(1.55, core_n, thick), 2, None)
        except Exception as exc:
            entry["slabs"][label] = {"error": f"{type(exc).__name__}: {exc}"}
            print(f"[S] {label} FAILED {type(exc).__name__}: {exc}", flush=True)
            continue
        fund = pick_fundamental(rows)
        entry["slabs"][label] = {
            "core_n": round(core_n, 5),
            "thickness_um": thick,
            "empy_neff": None if fund is None else round(fund["neff"], 5),
            "fracEx": None if fund is None else round(fund["fracEx"], 4),
            "all_modes": rows,
            "runtime_s": round(dt, 2),
        }
        print(f"[S] {label} empy_neff={entry['slabs'][label]['empy_neff']} t={dt:.1f}s", flush=True)
    results["S"] = entry


def main():
    if len(sys.argv) < 2:
        raise SystemExit("usage: empy_rib.py RUN_DIR [CONFIGS e.g. S,A,B,C]")
    run_dir = sys.argv[1]
    cfg_names = (sys.argv[2] if len(sys.argv) > 2 else "S,A,B,C").split(",")
    t_start = time.perf_counter()
    results = {
        "tool": "EMpy VFDModeSolver (full-vectorial FD, Fallahkhair 2008)",
        "empy_version": EMpy.__version__,
        "numpy_version": np.__version__,
        "scipy_version": scipy.__version__,
        "python_version": sys.version.split()[0],
        "configs_run": cfg_names,
        "wavelengths_um": list(WLS),
        "materials_155": {
            "n_o_zelmon": round(n_linbo3_zelmon(1.55)[0], 5),
            "n_e_zelmon": round(n_linbo3_zelmon(1.55)[1], 5),
            "n_sio2_malitson": round(n_sio2_malitson(1.55), 5),
        },
        "mode_selection": (
            "fundamental = highest-neff mode with sum|Ex|^2/(sum|Ex|^2+sum|Ey|^2) >= 0.5 "
            "(EMpy Ex = lateral E = the polarization exp06 reports as TE0); "
            "ng = n155 - 1.55*(n158-n152)/0.06 (exp06 line 297)"
        ),
        "results": {},
    }
    for name in cfg_names:
        name = name.strip()
        if name == "S":
            run_config_slab(results["results"])
        elif name in CONFIGS:
            run_config_rib(name, CONFIGS[name], results["results"])
        else:
            raise SystemExit(f"unknown config {name!r}")
    results["runtime_total_s"] = round(time.perf_counter() - t_start, 2)
    out_path = os.path.join(run_dir, "results.json")
    with open(out_path, "x", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2)
    print(json.dumps(results, indent=2), flush=True)
    print(f"WROTE {out_path}", flush=True)


if __name__ == "__main__":
    main()