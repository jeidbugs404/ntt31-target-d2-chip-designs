#!/usr/bin/python3 -I
"""Verify compiled Target-D4 GDSII: 3-solver & C-band optical closure + 3 planted metal DRC controls (R7, R8, R9)."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import klayout.db as db

DIR = os.path.dirname(os.path.abspath(__file__))
if DIR not in sys.path:
    sys.path.insert(0, DIR)

import compile_target_d4 as d4  # noqa: E402
import exp08_gds_target_d_m16 as e8g  # noqa: E402
import lnoi400_deck as deck  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
B = REPO


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    gds = os.path.join(args.out_dir, "LNOI400_TLG_TargetD4_ActiveEO_M16.gds")
    drc_json = os.path.join(args.out_dir, "drc", "drc_summary.json")
    cs = json.load(open(drc_json, encoding="utf-8"))
    assert cs["verdict"] == "PASS" and cs["n_pass"] == 9, cs

    t0 = time.time()
    sets = {
        "compiled_empyB": (1.795295, 1.823589, 1.853904),
        "fv3x3_12p5nm":   (1.795005, 1.823309, 1.853629),
        "exp06_semivec":  (1.79129,  1.82223,  1.85542),
    }
    evals = {}
    for name, vals in sets.items():
        r = d4.verify_target_d4_closure(gds, vals, wl_um=1.55)
        evals[name] = r
        assert r["fid_1x_vs_DFT16"] >= 0.9985 and r["negctrl_vs_I16"] < 0.01, (name, r)
        print(
            f"CLOSURE {name:16s}: 1x={r['fid_1x_vs_DFT16']:.6f} 2x={r['fid_2x_vs_DFT16_sq']:.6f} "
            f"neg={r['negctrl_vs_I16']:.6f} IL={r['mean_IL_dB']:.2f}dB snap={r['max_pin_snap_nm']}nm",
            flush=True,
        )

    em_b = json.load(open(f"{REPO}/optical/em/results/run-B/results.json", encoding="utf-8"))["results"]["B"]["orientations"]
    em_45b = json.load(open(f"{REPO}/optical/em/results/run-45B/results45.json", encoding="utf-8"))["per_wavelength"]
    bb = {}
    for wl_s in ("1.52", "1.55", "1.58"):
        n0w = em_b["0deg"]["per_wavelength"][wl_s]["fundamental"]["neff"]
        n90w = em_b["90deg"]["per_wavelength"][wl_s]["fundamental"]["neff"]
        n45w = em_45b[wl_s]["fundamental"]["neff"]
        r = d4.verify_target_d4_closure(gds, (n0w, n45w, n90w), wl_um=float(wl_s))
        bb[wl_s] = r
        assert r["fid_1x_vs_DFT16"] >= (0.9990 if wl_s == "1.55" else 0.9900), (wl_s, r)
        print(f"BROADBAND wl={wl_s}: 1x={r['fid_1x_vs_DFT16']:.6f} 2x={r['fid_2x_vs_DFT16_sq']:.6f}", flush=True)

    lxt_root = os.path.dirname(os.path.dirname(e8g.LXT_GDS_DIR))
    pdk_layers = [os.path.join(lxt_root, "lnoi400", "layers.yaml"), os.path.join(lxt_root, "lnoi400", "tech.py")]
    base_y0 = -7.5 * 254.0 - 115.0
    planted = {}
    for tag, rid, bx in [
        ("r7_narrow_tl_1p2um", "R7", d4._box_nm(4780.0, base_y0 - 20.0, 4781.2, base_y0 + 20.0)),
        ("r8_tight_tl_space_2p0um", "R8", d4._box_nm(d4.PAD_X1 + 2.0, base_y0 + 15.0, d4.PAD_X1 + 12.0, base_y0 + 45.0)),
        ("r9_tl_over_ridge", "R9", d4._box_nm(4445.0, base_y0 - 3.0, 4455.0, base_y0 + 3.0)),
    ]:
        tm = time.time()
        ly_m = db.Layout()
        ly_m.read(gds)
        ly_m.top_cell().shapes(ly_m.layer(21, 0)).insert(bx)
        s_m, _ = deck.check_layout(ly_m, e8g.LXT_GDS_DIR, pdk_layers, name=tag, probes=False)
        rr = s_m["rules"][rid]
        assert (not rr["pass"]) and rr["violations"] > 0, (tag, rid, rr)
        planted[tag] = {"rule": rid, "pass": rr["pass"], "violations": rr["violations"], "seconds": round(time.time() - tm, 2)}
        print(f"PLANTED-DRC {tag:24s} rule={rid} pass={rr['pass']} violations={rr['violations']} ({planted[tag]['seconds']}s)", flush=True)

    out = {
        "gds_path": gds,
        "gds_sha256": cs["layout_sha256"],
        "drc_verdict": cs["verdict"],
        "drc_n_pass": cs["n_pass"],
        "drc_n_rules": cs["n_rules"],
        "drc_tl_overlap_um2": cs["rules"]["R8"]["overlap_area_um2"],
        "drc_r7_min_um": cs["rules"]["R7"].get("measured_min_um"),
        "drc_r8_min_um": cs["rules"]["R8"].get("measured_min_um"),
        "drc_r9_min_routing_um": cs["rules"]["R9"].get("measured_min_um_routing"),
        "planted_metal_drc_controls": planted,
        "cross_solver_closure": evals,
        "broadband_closure": bb,
    }
    out_p = os.path.join(args.out_dir, "target_d4_verification.json")
    with open(out_p, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print(f"TARGET-D4-FULL-VERIFY PASS wrote={out_p} total_s={round(time.time() - t0, 2)}")


if __name__ == "__main__":
    main()
