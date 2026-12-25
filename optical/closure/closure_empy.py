#!/usr/bin/env python3
"""Re-evaluate the Target-D2 16x16 closure on a layout with mode indices from the second solver (flow-r1).

Runs the sealed exp09 verifier (exp09_gds_target_d2_chiplet_m16.verify_target_d2_raw_gds_closure: its own binary
GDSII reader, centreline optical path lengths, chained 2x2 transfer matrices, fidelity against the 16-point DFT)
without changing its code. Between runs only the directory it reads its exp06 mode indices from differs: a fresh copy
of exp06's two JSON inputs in which the three numbers neff(0, 45, 90 deg) at 1.55 um are replaced. Set 'exp06'
keeps exp06's numbers and must reproduce the published predictions exactly.

For each set the script also records the verifier's single-chiplet transfer matrix U (by wrapping exp08's fid_proj,
which the verifier calls first with (U, DFT16)) and reports what re-trimming phases could recover:
  * out_trim: best fidelity when only the 16 output phases are re-set (the chip's D block of EO phase shifters sits
    at the output: the verifier's active target is diag(phi) @ DFT16). Closed form.
  * gauge: the best fidelity found when input and output phases are both free, by alternating maximisation (the
    update of exp04 fid_gauge) from 64 starts. It is a value reached, not a bound: the true optimum over free input
    and output phases (which bounds every diagonal trim from above) can only be higher. On the chip only out_trim is
    reachable, since its phase shifters sit at the output.
Both use fid_proj's normalisation |tr(T^H V)|^2 / (|T|^2 |V|^2) with Frobenius norms.
Sensitivity sets: a sweep from exp06's indices towards the second solver's, a uniform shift of all three indices, and
a scaling of the anisotropy about n0 (n45 - n0 and n90 - n0 both multiplied by 1 + eps).

A separate check measures the route lengths the verifier integrates: for every ridge polygon of the top cell, the
polygon area computed by KLayout divided by the verifier-style centreline length is the drawn width (1.0 um for
xs_rwg1000); a misread centreline would show a different width.

usage: python3 closure_empy.py TLG_DIR LAYOUT.gds OUT_DIR NAME=N0,N45,N90 [NAME=...]
The first NAME=... set after exp06 is the second solver's set used for the sweep. Writes OUT_DIR/closure.json
(exclusive) and prints one line per set.
"""
import json
import math
import os
import shutil
import sys

import klayout.db as db
import numpy as np

tlg, gds, out = sys.argv[1], sys.argv[2], sys.argv[3]
named = {}
for arg in sys.argv[4:]:
    name, vals = arg.split("=")
    named[name] = tuple(float(v) for v in vals.split(","))

sys.path.insert(0, os.path.join(tlg, "exp09"))
import exp09_gds_target_d2_chiplet_m16 as e9  # noqa: E402

SRC = e9.EXP06_DIR
KEYS = ("0deg_top", "45deg_top", "90deg_top")
FDE = json.load(open(os.path.join(SRC, "lnoi400_fde_results.json"), encoding="utf-8"))
N06 = tuple(float(FDE["foundry_anchor_xs_rwg1000"][k]["neff_1550"]) for k in KEYS)
REPORT = ("chiplet_1x_zero_bias_fid_vs_DFT16", "chiplet_1x_active_D1B0_fid",
          "cascade_2x_monarch2_with_link_skew_calib_fid", "cascade_4x_monarch4_64param_fid", "negctrl_fid_vs_I16")

captured = []
_fid = e9.e8g.fid_proj


def recording_fid(U, V):
    captured.append(np.array(U))
    return _fid(U, V)


e9.e8g.fid_proj = recording_fid


def trims(U, T, starts=64, iters=200, seed=20261222):
    n = T.shape[0]
    p = float(np.real(np.vdot(U, U))) * float(np.real(np.vdot(T, T)))
    A = T.conj() * U  # tr(T^H Dout U Din) = dout^T A din
    out_trim = float(np.sum(np.abs(A.sum(axis=1))) ** 2 / p)
    rng = np.random.default_rng(seed)
    best = out_trim
    for s in range(starts):
        din = np.ones(n, complex) if s == 0 else np.exp(1j * rng.uniform(-math.pi, math.pi, n))
        for _ in range(iters):
            a = A @ din
            dout = np.conj(a) / np.maximum(np.abs(a), 1e-300)
            b = A.T @ dout
            din = np.conj(b) / np.maximum(np.abs(b), 1e-300)
        best = max(best, float(abs(dout @ A @ din) ** 2 / p))
    return out_trim, best


def run_set(name, vals):
    d = os.path.join(out, "exp06-inputs", name)
    os.makedirs(d)
    shutil.copyfile(os.path.join(SRC, "lnoi400_fdtd3d_results.json"), os.path.join(d, "lnoi400_fdtd3d_results.json"))
    f = json.loads(json.dumps(FDE))
    for k, v in zip(KEYS, vals):
        f["foundry_anchor_xs_rwg1000"][k]["neff_1550"] = v
    with open(os.path.join(d, "lnoi400_fde_results.json"), "x", encoding="utf-8") as fh:
        json.dump(f, fh, indent=1)
    e9.EXP06_DIR = d
    captured.clear()
    try:
        r = e9.verify_target_d2_raw_gds_closure(gds)
    finally:
        e9.EXP06_DIR = SRC
    U = captured[0]
    T = e9.e8g.dft16_matrix()
    assert abs(_fid(U, T) - r["chiplet_1x_zero_bias_fid_vs_DFT16"]) < 1e-6
    o, g = trims(U, T)
    row = {"neff_0_45_90": list(vals), **{k: r[k] for k in REPORT},
           "chiplet_1x_out_trim_fid": round(o, 6), "chiplet_1x_gauge_fid": round(g, 6), "verifier": r}
    print(name, [round(v, 6) for v in vals], {k: row[k] for k in REPORT[:1] + REPORT[2:4]},
          "out_trim", row["chiplet_1x_out_trim_fid"], "gauge", row["chiplet_1x_gauge_fid"], flush=True)
    return row


runs = {"exp06": run_set("exp06", N06)}
for name, vals in named.items():
    runs[name] = run_set(name, vals)

second = next(iter(named.values()))
sweep = {}
for t in (0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5):
    vals = tuple(a + t * (b - a) for a, b in zip(N06, second))
    sweep[f"t={t}"] = run_set(f"sweep-t{t}", vals)
uniform = {}
for dn in (1e-5, 3e-5, 1e-4, 3e-4, 1e-3, 4e-3):
    uniform[f"dn={dn}"] = run_set(f"uniform-{dn}", tuple(v + dn for v in N06))
aniso = {}
n0, n45, n90 = N06
for eps in (1e-4, 1e-3, 1e-2, 0.1):
    k = 1.0 + eps
    aniso[f"eps={eps}"] = run_set(f"aniso-{eps}", (n0, n0 + (n45 - n0) * k, n0 + (n90 - n0) * k))

# route lengths: KLayout polygon area / verifier-style centreline length, per top-cell ridge polygon
units, structs = e9.drc7._parse_gds_bytes(open(gds, "rb").read())
dbu = float(units[0])
raw = []
for bnd in structs[e9.TOP_NAME]["polys"]:
    if bnd["layer"] != e9.e8g.L_RIDGE or bnd["dt"] != 0:
        continue
    pts = [(x * dbu, y * dbu) for x, y in bnd["xy"]]
    if pts[0] == pts[-1]:
        pts = pts[:-1]
    h = len(pts) // 2
    cl = [(0.5 * (pts[i][0] + pts[2 * h - 1 - i][0]), 0.5 * (pts[i][1] + pts[2 * h - 1 - i][1])) for i in range(h)]
    L = sum(math.hypot(cl[i + 1][0] - cl[i][0], cl[i + 1][1] - cl[i][1]) for i in range(h - 1))
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    raw.append((tuple(int(round(v / dbu)) for v in (min(xs), min(ys), max(xs), max(ys))), L))
ly = db.Layout()
ly.read(gds)
top = ly.cell(e9.TOP_NAME)
areas = {}
for sh in top.shapes(ly.find_layer(2, 0)).each():
    b = sh.polygon.bbox()
    areas.setdefault((b.left, b.bottom, b.right, b.top), []).append(sh.polygon.area() * dbu * dbu)
widths = [areas[k][0] / L for k, L in raw if len(areas.get(k, [])) == 1 and L > 0]
lengths = {"route_polygons": len(raw), "matched": len(widths), "unmatched": len(raw) - len(widths),
           "total_centreline_um": round(sum(L for _, L in raw), 3),
           "width_from_area_over_length_um": {"min": round(min(widths), 6), "max": round(max(widths), 6),
                                              "mean": round(sum(widths) / len(widths), 6)}}
print("route lengths", lengths)
for rows in (runs, sweep, uniform, aniso):
    for row in rows.values():
        row.pop("verifier", None) if rows is not runs else None
with open(os.path.join(out, "closure.json"), "x", encoding="utf-8") as fh:
    json.dump({"layout": gds, "exp06_neff_0_45_90": N06, "runs": runs, "sweep_towards_" + next(iter(named)): sweep,
               "uniform_shift": uniform, "anisotropy_scale": aniso, "route_lengths": lengths}, fh, indent=1)
