#!/usr/bin/python3 -I
"""Aggregate all 4 open-PDK post-route audits for unmodified tmac4x4_top RTL into tmac4x4_4pdk_summary.json."""
from __future__ import annotations

import json
import os

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
B = REPO
D = f"{REPO}/r3/digital/tmac4x4_4pdk"

NODES = [
    ("gf180",      "GF180MCU (180 nm)",   180, 5.0,  f"{D}/audit_gf180.json",      f"{REPO}/r3/orfs-runs/tmac4x4-gf180-r2/gl_sim_r3.json"),
    ("ihp-sg13g2", "IHP SG13G2 (130 nm)", 130, 1.2,  f"{D}/audit_ihp_sg13g2.json", f"{REPO}/r2/orfs-runs/tmac4x4-ihp-sg13g2-r2/verify_r2.json"),
    ("sky130hd",   "SKY130HD (130 nm)",   130, 1.8,  f"{D}/audit_sky130hd.json",   f"{REPO}/r2/orfs-runs/tmac4x4-sky130hd-r1/verify_r2.json"),
    ("asap7",      "ASAP7 (7 nm FinFET)",   7, 0.70, f"{D}/audit_asap7.json",      f"{REPO}/r3/orfs-runs/tmac4x4-asap7-r1/gl_sim_r3.json"),
]


def main() -> None:
    rows = []
    for key, label, node_nm, vdd_v, audit_p, gl_p in NODES:
        assert os.path.exists(audit_p), f"missing {audit_p}"
        a = json.load(open(audit_p, encoding="utf-8"))
        gl_killed = None
        if os.path.exists(gl_p):
            g = json.load(open(gl_p, encoding="utf-8"))
            if "mutants_killed" in g:
                gl_killed = g["mutants_killed"]
            elif "gate_level_sim" in g and "mutants" in g["gate_level_sim"]:
                ms = g["gate_level_sim"]["mutants"]
                n_k = sum(1 for v in ms.values() if v.get("rc") == 1)
                gl_killed = f"{n_k}/{len(ms)}"
        fmax = float(a["fmax_mhz"])
        die_mm2 = float(a["die_area_mm2"])
        pwr_mw = float(a["total_power_mW"])
        gops = round(32.0 * fmax / 1000.0, 3)  # 16 MACs * 2 ops/MAC * Fmax
        vdd_ir = a["pdnsim_ir_drop"].get("VDD", {})
        vss_ir = a["pdnsim_ir_drop"].get("VSS", {})
        lec = a.get("inflow_lec", {})
        fin_lec = lec.get("6_final_lec_check.log", {})
        rows.append(
            {
                "key": key,
                "label": label,
                "node_nm": node_nm,
                "vdd_V": vdd_v,
                "stdcell_count": int(a["stdcell_count"]),
                "stdcell_area_um2": float(a["stdcell_area_um2"]),
                "die_area_um2": float(a["die_area_um2"]),
                "die_area_mm2": die_mm2,
                "wirelength_um": int(a["wirelength_um"]),
                "clk_period_ns": float(a["clk_period_ns"]),
                "setup_ws_ns": float(a["setup_ws_ns"]),
                "hold_ws_ns": float(a["hold_ws_ns"]),
                "fmax_mhz": fmax,
                "peak_int8_gops": gops,
                "gops_per_mm2": round(gops / die_mm2, 2) if die_mm2 > 0 else 0.0,
                "total_power_mW": pwr_mw,
                "gops_per_W": round(gops / (pwr_mw / 1000.0), 1) if pwr_mw > 0 else 0.0,
                "vdd_worst_ir_mV": vdd_ir.get("worst_ir_drop_mV"),
                "vdd_pct_ir": vdd_ir.get("pct_drop"),
                "vss_worst_ir_mV": vss_ir.get("worst_ir_drop_mV"),
                "sdf_interconnect_arcs": int(a["sdf"]["interconnect_arcs"]),
                "sdf_iopath_arcs": int(a["sdf"]["iopath_arcs"]),
                "sdf_timescale": a["sdf"]["timescale"],
                "inflow_lec_pos": fin_lec.get("pos", []),
                "inflow_lec_identical": bool(fin_lec.get("identical", False)),
                "gl_sim_mutants_killed": gl_killed,
                "gds_sha256": a["gds_sha256"],
                "gds_bytes": int(a["gds_bytes"]),
            }
        )

    by_key = {r["key"]: r for r in rows}
    ratios = {
        "asap7_vs_gf180_fmax_x": round(by_key["asap7"]["fmax_mhz"] / by_key["gf180"]["fmax_mhz"], 2),
        "gf180_vs_asap7_area_x": round(by_key["gf180"]["die_area_mm2"] / by_key["asap7"]["die_area_mm2"], 1),
        "asap7_vs_gf180_gops_per_mm2_x": round(by_key["asap7"]["gops_per_mm2"] / by_key["gf180"]["gops_per_mm2"], 1),
        "asap7_vs_ihp_fmax_x": round(by_key["asap7"]["fmax_mhz"] / by_key["ihp-sg13g2"]["fmax_mhz"], 2),
        "ihp_vs_asap7_area_x": round(by_key["ihp-sg13g2"]["die_area_mm2"] / by_key["asap7"]["die_area_mm2"], 1),
    }

    summary = {
        "design": "tmac4x4_top",
        "rtl_sha256": __import__("hashlib").sha256(open(f"{REPO}/r2/digital/tmac4x4/tmac4x4.v", "rb").read()).hexdigest(),
        "corner": "Typical (TT / TC) across all 4 PDKs",
        "nodes": rows,
        "scaling_ratios": ratios,
    }
    out_p = f"{D}/tmac4x4_4pdk_summary.json"
    with open(out_p, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    print("4PDK-SUMMARY PASS ->", out_p)
    for r in rows:
        print(
            f"  {r['label']:20s}: fmax={r['fmax_mhz']:7.2f} MHz  die={r['die_area_mm2']:8.5f} mm2  "
            f"cells={r['stdcell_count']:6d}  pwr={r['total_power_mW']:6.3f} mW  "
            f"ir={r['vdd_worst_ir_mV']} mV  sdf_ic={r['sdf_interconnect_arcs']:5d}  gl={r['gl_sim_mutants_killed']}"
        )
    print("  Ratios:", ratios)


if __name__ == "__main__":
    main()
