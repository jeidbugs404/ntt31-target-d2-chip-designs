#!/usr/bin/env python3
"""Collect the ORFS results of finished ntt31 runs and set them beside the exp03 predictions (flow-r1).

Per run (orfs-runs/<run>/): ORFS's 6_report.json (areas by cell class, setup/hold slack, power at the SDC clock),
the SDC clock period (6_final.sdc), ORFS's DRC count (6_drc_count.rpt), the LVS verdict (6_lvs.log) and what the LEC
log says it compared (6_final_lec_check.log): the primary outputs its miter collected per design, and lec_vacuous =
no output collected, a zero count, or the miter's own 'No valid outputs to compare'.
Derived: critical path = period - setup WNS, fmax = 1 / critical path (ORFS
reports the same number as finish__timing__fmax); combinational area = multi-input + inverter + timing-repair
buffer classes (what exp03's combinational-only multiplier estimate covers); energy per cycle = total power x period
(OpenSTA's default switching activity, not simulated vectors).
exp03 (IHP SG13G2 typical liberty, combinational multiplier only): fmax = 1 / (crit + 0.4807 ns).
usage: orfs_metrics.py FLOW_DIR EXP03_JSON OUT.json RUN [RUN ...]   (OUT created exclusively; '-' prints only)
"""
import glob
import json
import re
import sys

flow, exp03_path, out = sys.argv[1:4]
runs = sys.argv[4:]
EXP03 = {("mont_mul_top", "koalabear", "1"): "koalabear31_sparse", ("mont_mul_top", "babybear", "1"): "babybear31_sparse",
         ("mont_mul_top", "babybear", "0"): "babybear31_genmont"}
exp03 = json.load(open(exp03_path, encoding="utf-8"))["ihp_sg13g2_1v20_signoff"]


def one(pattern):
    m = glob.glob(pattern)
    assert len(m) == 1, (pattern, m)
    return m[0]


rows = {}
for run in runs:
    top, field, sparse = re.fullmatch(r"(\w+?)-(koalabear|babybear)-s([01])-r\d+", run).groups()
    base = f"{flow}/orfs-runs/{run}"
    rep = json.load(open(one(f"{base}/logs/ihp-sg13g2/*/base/6_report.json")))
    sdc = open(one(f"{base}/results/ihp-sg13g2/*/base/6_final.sdc")).read()
    period = float(re.search(r"create_clock\s+-name\s+core_clock\s+-period\s+([0-9.]+)", sdc).group(1))
    drc = int(open(one(f"{base}/reports/ihp-sg13g2/*/base/6_drc_count.rpt")).read().split()[0])
    lvs = open(one(f"{base}/logs/ihp-sg13g2/*/base/6_lvs.log"), errors="replace").read()
    lec = open(one(f"{base}/logs/ihp-sg13g2/*/base/6_final_lec_check.log"), errors="replace").read()
    lec_pos = [int(x) for x in re.findall(r"Collected (\d+) POs for design \d", lec)]
    a = lambda c: rep[f"finish__design__instance__area__class:{c}"]  # noqa: E731
    n = lambda c: rep[f"finish__design__instance__count__class:{c}"]  # noqa: E731
    wns = rep["finish__timing__setup__ws"]
    crit = period - wns
    comb = a("multi_input_combinational_cell") + a("inverter") + a("timing_repair_buffer")
    r = {"top": top, "field": field, "sparse": int(sparse), "clock_period_ns": period, "setup_wns_ns": wns,
         "setup_tns_ns": rep["finish__timing__setup__tns"], "hold_wns_ns": rep["finish__timing__hold__ws"],
         "critical_path_ns": round(crit, 6), "fmax_mhz": round(1e3 / crit, 4),
         "orfs_fmax_mhz": round(rep["finish__timing__fmax"] / 1e6, 4),
         "stdcell_area_um2": rep["finish__design__instance__area__stdcell"],
         "stdcell_count": rep["finish__design__instance__count__stdcell"],
         "combinational_area_um2": round(comb, 4),
         "combinational_count": n("multi_input_combinational_cell") + n("inverter") + n("timing_repair_buffer"),
         "sequential_area_um2": a("sequential_cell"), "sequential_count": n("sequential_cell"),
         "clock_tree_area_um2": round(a("clock_buffer") + a("clock_inverter"), 4),
         "fill_area_um2": a("fill_cell"), "die_area_um2": rep["finish__design__die__area"],
         "core_area_um2": rep["finish__design__core__area"],
         "utilization": rep["finish__design__instance__utilization"],
         "power_mw_at_clock": round(rep["finish__power__total"] * 1e3, 6),
         "leakage_uw": round(rep["finish__power__leakage__total"] * 1e6, 4),
         "energy_pj_per_cycle_default_activity": round(rep["finish__power__total"] * period * 1e3, 4),
         "orfs_drc_count": drc, "lvs_match": "Congratulations! Netlists match." in lvs,
         "lec_outputs_collected": lec_pos,
         "lec_vacuous": not lec_pos or min(lec_pos) == 0 or "No valid outputs to compare" in lec}
    k = EXP03.get((top, field, sparse))
    if k:
        e = exp03[k]
        r["exp03_key"] = "ihp_sg13g2_1v20_signoff/" + k
        r["exp03"] = {x: e[x] for x in ("area_um2", "ge_foundry", "reachable_cells", "crit_ns", "fmax_MHz", "e_total_pJ",
                                        "leakage_uW")}
        r["comb_area_over_exp03"] = round(comb / e["area_um2"], 4)
        r["comb_count_over_exp03"] = round(r["combinational_count"] / e["reachable_cells"], 4)
        r["fmax_over_exp03"] = round(r["fmax_mhz"] / e["fmax_MHz"], 4)
        r["energy_over_exp03"] = round(r["energy_pj_per_cycle_default_activity"] / e["e_total_pJ"], 4)
    rows[run] = r
    print(run, json.dumps(r, separators=(",", ":")))
if out != "-":
    with open(out, "x", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=1)
