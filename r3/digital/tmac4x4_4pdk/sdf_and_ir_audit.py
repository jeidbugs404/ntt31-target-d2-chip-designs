#!/usr/bin/python3 -I
"""Extract post-route SDF 3.0 timing, OpenSTA slack/wirelength, and PDNSim static IR drop for any ORFS run."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
B = REPO
F = os.environ.get("FLOW_HOME", "/OpenROAD-flow-scripts/flow")
TBIN = os.environ.get("TOOLS_BIN", "/usr/bin")

PDK_LIBS = {
    "ihp-sg13g2": [
        f"{F}/platforms/ihp-sg13g2/lib/sg13g2_stdcell_typ_1p20V_25C.lib",
    ],
    "ihp-sg13g2-sram": [
        f"{F}/platforms/ihp-sg13g2/lib/sg13g2_stdcell_typ_1p20V_25C.lib",
        f"{F}/platforms/ihp-sg13g2/lib/RM_IHPSG13_1P_256x64_c2_bm_bist_typ_1p20V_25C.lib",
    ],
    "sky130hd": [
        f"{F}/platforms/sky130hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib",
    ],
    "gf180": [
        f"{F}/platforms/gf180/lib/gf180mcu_fd_sc_mcu9t5v0__tt_025C_5v00.lib.gz",
    ],
    "asap7": [
        f"{F}/platforms/asap7/lib/NLDM/asap7sc7p5t_AO_RVT_TT_nldm_211120.lib.gz",
        f"{F}/platforms/asap7/lib/NLDM/asap7sc7p5t_INVBUF_RVT_TT_nldm_220122.lib.gz",
        f"{F}/platforms/asap7/lib/NLDM/asap7sc7p5t_OA_RVT_TT_nldm_211120.lib.gz",
        f"{F}/platforms/asap7/lib/NLDM/asap7sc7p5t_SEQ_RVT_TT_nldm_220123.lib",
        f"{F}/platforms/asap7/lib/NLDM/asap7sc7p5t_SIMPLE_RVT_TT_nldm_211120.lib.gz",
    ],
}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for ch in iter(lambda: fh.read(65536), b""):
            h.update(ch)
    return h.hexdigest()


def parse_ir_report(log_path: str) -> dict:
    txt = open(log_path, encoding="utf-8", errors="replace").read()
    nets = {}
    blocks = re.split(r"########## IR report #################", txt)[1:]
    for blk in blocks:
        m_net = re.search(r"Net\s*:\s*(\S+)", blk)
        m_vsup = re.search(r"Supply voltage\s*:\s*([0-9.eE+-]+)", blk)
        m_wdrop = re.search(r"Worstcase IR drop\s*:\s*([0-9.eE+-]+)", blk)
        m_adrop = re.search(r"Average IR drop\s*:\s*([0-9.eE+-]+)", blk)
        m_pct = re.search(r"Percentage drop\s*:\s*([0-9.eE+-]+)\s*%", blk)
        m_pwr = re.search(r"Total power\s*:\s*([0-9.eE+-]+)", blk)
        if m_net:
            nets[m_net.group(1)] = {
                "supply_V": float(m_vsup.group(1)) if m_vsup else None,
                "worst_ir_drop_mV": round(float(m_wdrop.group(1)) * 1000.0, 4) if m_wdrop else None,
                "avg_ir_drop_mV": round(float(m_adrop.group(1)) * 1000.0, 4) if m_adrop else None,
                "pct_drop": float(m_pct.group(1)) if m_pct else None,
                "total_power_mW": round(float(m_pwr.group(1)) * 1000.0, 4) if m_pwr else None,
            }
    return nets


def parse_sdf_stats(sdf_path: str) -> dict:
    txt = open(sdf_path, encoding="utf-8", errors="replace").read()
    interconnects = re.findall(r"\(INTERCONNECT\s+\S+\s+\S+\s+\(([0-9.eE+-]+):[^)]*\)", txt)
    iopaths = re.findall(r"\(IOPATH\s+\S+\s+\S+\s+\(([0-9.eE+-]+):[^)]*\)", txt)
    ic_vals = [float(x) for x in interconnects]
    io_vals = [float(x) for x in iopaths]
    m_ts = re.search(r"\(TIMESCALE\s+([^)]+)\)", txt)
    return {
        "sdf_sha256": sha256_file(sdf_path),
        "sdf_bytes": os.path.getsize(sdf_path),
        "timescale": m_ts.group(1).strip() if m_ts else "unknown",
        "interconnect_arcs": len(ic_vals),
        "max_interconnect_delay": round(max(ic_vals), 5) if ic_vals else 0.0,
        "iopath_arcs": len(io_vals),
        "max_iopath_delay": round(max(io_vals), 5) if io_vals else 0.0,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--platform", required=True)
    ap.add_argument("--lib-key", required=True, choices=sorted(PDK_LIBS.keys()))
    ap.add_argument("--nickname", required=True)
    ap.add_argument("--out-json", required=True)
    args = ap.parse_args()

    res_d = os.path.join(args.run_dir, "results", args.platform, args.nickname, "base")
    log_d = os.path.join(args.run_dir, "logs", args.platform, args.nickname, "base")
    sdf_p = os.path.join(res_d, "6_final.sdf")
    fin_json = json.load(open(os.path.join(log_d, "6_report.json"), encoding="utf-8"))

    # Generate SDF 3.0 via OpenROAD from 6_final.odb + 6_final.spef + 6_final.sdc
    tcl_lines = [f"read_liberty {lp}" for lp in PDK_LIBS[args.lib_key]]
    tcl_lines += [
        f"read_db {res_d}/6_final.odb",
        f"read_spef {res_d}/6_final.spef",
        f"read_sdc {res_d}/6_final.sdc",
        f"write_sdf {sdf_p}",
        'puts "===STA_SETUP_BEGIN==="',
        "report_checks -path_delay max -fields {slew cap input_pins nets fanout} -digits 4",
        'puts "===STA_HOLD_BEGIN==="',
        "report_checks -path_delay min -digits 4",
        'puts "===STA_END==="',
    ]
    p = subprocess.run([f"{TBIN}/openroad", "-no_init", "-exit"], input="\n".join(tcl_lines) + "\n",
                       capture_output=True, text=True, timeout=180)
    assert p.returncode == 0 and os.path.exists(sdf_p), (p.returncode, p.stderr[-800:], p.stdout[-800:])

    # Parse setup & hold slacks independently from explicit section markers (never conflate multi-path setup with hold)
    m_setup_blk = re.search(r"===STA_SETUP_BEGIN===(.*?)===STA_HOLD_BEGIN===", p.stdout, re.S)
    m_hold_blk = re.search(r"===STA_HOLD_BEGIN===(.*?)===STA_END===", p.stdout, re.S)
    assert m_setup_blk and m_hold_blk, p.stdout[-800:]
    s_setup = re.findall(r"([+-]?[0-9.]+)\s+slack \((MET|VIOLATED)\)", m_setup_blk.group(1))
    s_hold = re.findall(r"([+-]?[0-9.]+)\s+slack \((MET|VIOLATED)\)", m_hold_blk.group(1))
    assert s_setup and s_hold, (s_setup, s_hold)
    setup_slack = float(s_setup[0][0])
    hold_slack = float(s_hold[0][0])

    sdf_stats = parse_sdf_stats(sdf_p)
    assert sdf_stats["interconnect_arcs"] > 0 and sdf_stats["iopath_arcs"] > 0, sdf_stats

    sdc_txt = open(os.path.join(res_d, "6_final.sdc"), encoding="utf-8", errors="replace").read()
    m_per = re.search(r"create_clock\b[^\n]*-period\s+([0-9.]+)", sdc_txt)
    clk_period = float(m_per.group(1)) if m_per else float(fin_json.get("constraints__clocks__period", 0.0))
    # Derive time unit from generated SDF TIMESCALE and cross-check against platform convention
    ts_str = sdf_stats["timescale"].replace(" ", "").lower()
    if ts_str.endswith("ps"):
        unit_scale_ns = 1e-3 * float(ts_str[:-2])
    elif ts_str.endswith("ns"):
        unit_scale_ns = float(ts_str[:-2])
    else:
        raise ValueError(f"Unrecognized SDF timescale: {sdf_stats['timescale']!r}")
    assert (args.platform == "asap7") == (unit_scale_ns < 0.1), (args.platform, sdf_stats["timescale"], unit_scale_ns)
    clk_ns = clk_period * unit_scale_ns
    wns_ns = float(fin_json.get("finish__timing__setup__ws", 0.0)) * unit_scale_ns
    eff_period_ns = clk_ns - wns_ns
    fmax_mhz = 1000.0 / eff_period_ns if eff_period_ns > 0 else 0.0

    route_j = os.path.join(log_d, "5_2_route.json")
    rd = json.load(open(route_j, encoding="utf-8")) if os.path.exists(route_j) else {}

    # Check in-flow LEC if present
    lec_summary = {}
    for fn in ("4_rsz_lec_check.log", "6_final_lec_check.log"):
        lp = os.path.join(log_d, fn)
        if os.path.exists(lp):
            lt = open(lp, encoding="utf-8", errors="replace").read()
            pos = [int(x) for x in re.findall(r"size of POs in circuit \d+:\s*(\d+)", lt)]
            lec_summary[fn] = {
                "pos": pos,
                "identical": ("Circuits are IDENTICAL" in lt) or ("SAT solver finished: UNSAT" in lt),
                "vacuous": ("No valid outputs to compare" in lt) or (not pos) or any(v == 0 for v in pos),
            }

    out = {
        "platform": args.platform,
        "nickname": args.nickname,
        "stdcell_count": fin_json.get("finish__design__instance__count__stdcell"),
        "macro_count": fin_json.get("finish__design__instance__count__macros", 0),
        "stdcell_area_um2": fin_json.get("finish__design__instance__area__stdcell"),
        "macro_area_um2": fin_json.get("finish__design__instance__area__macros", 0),
        "die_area_um2": fin_json.get("finish__design__die__area"),
        "die_area_mm2": round(float(fin_json.get("finish__design__die__area", 0.0)) / 1e6, 5),
        "wirelength_um": rd.get("detailedroute__route__wirelength"),
        "clk_period_ns": round(clk_ns, 4),
        "setup_ws_ns": round(wns_ns, 4),
        "hold_ws_ns": round(float(fin_json.get("finish__timing__hold__ws", 0.0)) * unit_scale_ns, 4),
        "fmax_mhz": round(fmax_mhz, 2),
        "total_power_mW": round(float(fin_json.get("finish__power__total", 0.0)) * 1000.0, 4),
        "leakage_power_uW": round(float(fin_json.get("finish__power__leakage", 0.0)) * 1e6, 4),
        "sta_setup_slack_raw": setup_slack,
        "sta_hold_slack_raw": hold_slack,
        "pdnsim_ir_drop": parse_ir_report(os.path.join(log_d, "6_report.log")),
        "sdf": sdf_stats,
        "inflow_lec": lec_summary,
        "gds_sha256": sha256_file(os.path.join(res_d, "6_final.gds")),
        "gds_bytes": os.path.getsize(os.path.join(res_d, "6_final.gds")),
    }
    assert out["pdnsim_ir_drop"], f"PDNSim IR report empty in {log_d}/6_report.log"
    assert 0.1 < out["clk_period_ns"] < 1000.0 and out["fmax_mhz"] > 1.0, out
    with open(args.out_json, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print(
        f"SDF-IR-AUDIT PASS {args.platform}/{args.nickname}: fmax={out['fmax_mhz']}MHz "
        f"die={out['die_area_mm2']}mm2 cells={out['stdcell_count']} macros={out['macro_count']} "
        f"pwr={out['total_power_mW']}mW vdd_ir={out['pdnsim_ir_drop'].get('VDD',{}).get('worst_ir_drop_mV')}mV "
        f"sdf_ic={out['sdf']['interconnect_arcs']} lec={out['inflow_lec']}"
    )


if __name__ == "__main__":
    main()
