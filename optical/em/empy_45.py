#!/usr/bin/env python3
"""EMpy rib solve at 45 degrees in-plane for the D2 closure re-evaluation (flow-r1).

Reuses the geometry, materials, mesh configs, solver call and mode pick of empy_rib.py (written by the EmpyRibCheck
helper from exp06's text) without changing it; only the core tensor differs. EMpy's VFDModeSolver takes a
five-component tensor [xx, xy, yx, yy, zz] and cannot hold the lateral-longitudinal term that an in-plane rotated
optic axis creates at 45 degrees, so the core uses exp06's own scalar in-plane index for that angle
(exp06_lnoi400_fde.py n_inplane_xcut: 1/n^2 = cos^2(45)/n_e^2 + sin^2(45)/n_o^2) for the lateral and longitudinal
components and n_o for the vertical one (crystal X). Both tools therefore share this approximation at 45 degrees;
the 0 and 90 degree values need none.
usage: python3 empy_45.py EMPY_RIB.py RUN_DIR CONFIG   (CONFIG = A or B; writes RUN_DIR/results45.json, exclusive)
"""
import importlib.util
import json
import math
import os
import sys
import time

er_path, run_dir, cfg_name = sys.argv[1], sys.argv[2], sys.argv[3]
spec = importlib.util.spec_from_file_location("empy_rib", er_path)
er = importlib.util.module_from_spec(spec)
spec.loader.exec_module(er)
np = er.np


def n45_ellipse(wl_um):
    no, ne = er.n_linbo3_zelmon(wl_um)
    c2 = s2 = 0.5  # cos^2(45), sin^2(45)
    return 1.0 / math.sqrt(c2 / (ne * ne) + s2 / (no * no)), no, ne


def rib_epsfunc_45(wl_um):
    n45, no, _ = n45_ellipse(wl_um)
    ns = er.n_sio2_malitson(wl_um)
    core = np.array([n45 * n45, 0.0, 0.0, no * no, n45 * n45])
    clad = np.array([ns * ns, 0.0, 0.0, ns * ns, ns * ns])

    def epsf(xc, yc):  # geometry identical to empy_rib.rib_epsfunc
        xc = np.asarray(xc)
        yc = np.asarray(yc)
        out = np.broadcast_to(clad, (xc.shape[0], yc.shape[0], 5)).copy()
        y = yc[None, :]
        w_z = er.W_NOM + 2.0 * (er.Z_TOP - y) * er.TAN_SW
        in_core = ((y >= 0.0) & (y <= er.H_SLAB)) | (
            ((y > er.H_SLAB) & (y <= er.Z_TOP)) & (np.abs(xc[:, None]) <= 0.5 * w_z))
        out[in_core] = core
        return out

    return epsf


def main():
    cfg = er.CONFIGS[cfg_name]
    x = er.make_axis(cfg["x"][0], cfg["x"][1], cfg["h"])
    y = er.make_axis(cfg["y"][0], cfg["y"][1], cfg["h"])
    t0 = time.perf_counter()
    per_wl = {}
    for wl in er.WLS:
        rows, dt = er.run_solve(wl, x, y, rib_epsfunc_45(wl), cfg["neigs"], None)
        fund = er.pick_fundamental(rows)
        per_wl[f"{wl:.2f}"] = {"fundamental": fund, "all_modes": rows, "runtime_s": round(dt, 2),
                               "n45_ellipse_core": n45_ellipse(wl)[0]}
        print(f"[{cfg_name}] 45deg wl={wl:.2f} neff={fund['neff'] if fund else None} t={dt:.1f}s", flush=True)
    n = {k: per_wl[k]["fundamental"]["neff"] for k in per_wl}
    ng = n["1.55"] - 1.55 * (n["1.58"] - n["1.52"]) / 0.06  # exp06 line 297, as empy_rib.py
    res = {"tool": "EMpy VFDModeSolver via empy_rib.py (45 deg, exp06 in-plane ellipse index)",
           "empy_rib_sha256": __import__("hashlib").sha256(open(er_path, "rb").read()).hexdigest(),
           "config": cfg_name, "mesh_h_um": cfg["h"], "nx": int(x.size), "ny": int(y.size),
           "neff_1550": n["1.55"], "ng_um": round(ng, 5), "per_wavelength": per_wl,
           "runtime_total_s": round(time.perf_counter() - t0, 2)}
    with open(os.path.join(run_dir, "results45.json"), "x", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2)
    print(f"45deg neff_1550={n['1.55']} ng={ng:.5f}")


if __name__ == "__main__":
    main()
