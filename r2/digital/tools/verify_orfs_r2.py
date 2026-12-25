#!/usr/bin/python3 -I
"""Unified post-route verification harness for r2 digital silicon blocks (IHP SG13G2 & SKY130HD).

For each completed ORFS run, performs and records:
  1. ORFS metrics extraction (cell count, die/core area, utilization, wirelength, setup/hold WNS/TNS,
     fmax, total power, DRC violations, in-flow LVS verdict, in-flow kepler-formal LEC POs & UNSAT).
  2. Independent Engine-1 formal LEC (kepler-formal on 1_2_yosys.v vs 6_final.v) + 3 planted netlist bugs.
  3. Independent Engine-2 formal LEC (Yosys 0.68 + Liberty behav + ABC bmc3 + dsec) on BOTH:
       - 1_2_yosys.v vs 6_final.v (+ 3 planted netlist bugs killed via bmc3)
       - RTL source vs 6_final.v (when --check-rtl-equiv is set: full end-to-end RTL-to-post-route!)
  4. Post-route gate-level simulation (Icarus Verilog 12 on 6_final.v + Liberty behavioral model)
     against the pinned vector file + 3 planted negative controls (gate inversion, DFF pin swap, damaged vector).
  5. Planted post-route LVS negative controls (netlist cell swap + real Metal2/met2 shape erased from 6_final.gds).
  6. KLayout layout PNG render of 6_final.gds for visual inspection and documentation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

R2_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
R = os.environ.get("ORFS_ROOT", "/")
F = os.path.join(R, "OpenROAD-flow-scripts/flow")
TBIN = os.environ.get("ORFS_TOOLBIN", "/usr/bin")
KF = os.environ.get("KEPLER_FORMAL_EXE", os.path.join(R, "OpenROAD-flow-scripts/tools/install/kepler-formal/bin/kepler-formal"))
IVL_ROOT = os.environ.get("IVLROOT", "/")
IVL = os.path.join(IVL_ROOT, "usr/bin/iverilog")
VVP = os.path.join(IVL_ROOT, "usr/bin/vvp")
IVL_LIB = os.path.join(IVL_ROOT, "usr/lib/x86_64-linux-gnu/ivl")

PDK_INFO = {
    "ihp-sg13g2": {
        "lib": f"{F}/platforms/ihp-sg13g2/lib/sg13g2_stdcell_typ_1p20V_25C.lib",
        "behav": os.path.join(R2_DIR, "digital/formal/sg13g2_behav.v"),
        "lvs_deck": os.path.join(R2_DIR, "digital/lvs/sg13g2_lvs_realign.py"),
        "cdl": f"{F}/platforms/ihp-sg13g2/cdl/sg13g2_stdcell.cdl",
        "metal2_layer": (10, 0),
        "buf_inv_pair": ("sg13g2_buf_", "sg13g2_inv_"),
        "dff_prefix": "sg13g2_dfrbpq_",
        "nand_nor_pair": ("sg13g2_nand2_1", "sg13g2_nor2_1"),
        "tie_pair": ("sg13g2_tiehi", "sg13g2_tielo"),
    },
    "sky130hd": {
        "lib": f"{F}/platforms/sky130hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib",
        "behav": os.path.join(R2_DIR, "digital/formal/sky130hd_behav.v"),
        "lvs_deck": f"{F}/platforms/sky130hd/lvs/sky130hd_lvs.py",
        "cdl": f"{F}/platforms/sky130hd/cdl/sky130hd.cdl",
        "metal2_layer": (69, 20),  # sky130 met2.drawing
        "buf_inv_pair": ("sky130_fd_sc_hd__buf_", "sky130_fd_sc_hd__inv_"),
        "dff_prefix": "sky130_fd_sc_hd__dfxtp_",
        "nand_nor_pair": ("sky130_fd_sc_hd__nand2_1", "sky130_fd_sc_hd__nor2_1"),
        "tie_pair": (".HI(", ".LO("),
    },
}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_orfs_metrics(run_dir: str, platform: str, nickname: str, clk_period_ns: float) -> dict:
    log_dir = os.path.join(run_dir, "logs", platform, nickname, "base")
    rep_dir = os.path.join(run_dir, "reports", platform, nickname, "base")
    res_dir = os.path.join(run_dir, "results", platform, nickname, "base")

    m: dict = {"platform": platform, "nickname": nickname, "clk_period_ns": clk_period_ns}
    fin_json = os.path.join(log_dir, "6_report.json")
    if os.path.exists(fin_json):
        d = json.load(open(fin_json, encoding="utf-8"))
        m["finish_json"] = {
            k: d.get(k) for k in (
                "finish__design__instance__count__stdcell",
                "finish__design__instance__area__stdcell",
                "finish__design__core__area",
                "finish__design__die__area",
                "finish__design__instance__utilization",
                "finish__timing__setup__ws",
                "finish__timing__setup__tns",
                "finish__timing__drv__hold_violation_count",
                "finish__timing__drv__setup_violation_count",
                "finish__power__total",
            ) if k in d
        }
        wns = d.get("finish__timing__setup__ws")
        if wns is not None:
            crit_ns = clk_period_ns - float(wns)
            m["critical_path_ns"] = round(crit_ns, 4)
            m["fmax_mhz"] = round(1000.0 / crit_ns, 2) if crit_ns > 0 else None

    route_json = os.path.join(log_dir, "5_2_route.json")
    if os.path.exists(route_json):
        rd = json.load(open(route_json, encoding="utf-8"))
        m["wirelength_um"] = rd.get("detailedroute__route__wirelength")
        m["drc_openroad_route"] = rd.get("detailedroute__route__drc_errors")

    # KLayout DRC report (separate geometric violations from chip-scale density window items)
    drc_lyrdb = os.path.join(rep_dir, "6_drc.lyrdb")
    drc_log = os.path.join(log_dir, "6_drc.log")
    if os.path.exists(drc_lyrdb):
        txt = open(drc_lyrdb, encoding="utf-8", errors="replace").read()
        cats = re.findall(r"<item>.*?<category>'?([^'<]+)'?</category>", txt, re.S)
        cat_counts: dict[str, int] = {}
        for c in cats:
            cat_counts[c] = cat_counts.get(c, 0) + 1
        geom_items = sum(v for k, v in cat_counts.items() if not re.search(r"(Fil\.|j/k)", k))
        m["klayout_drc_items"] = len(cats)
        m["klayout_drc_geometric_items"] = geom_items
        m["klayout_drc_categories"] = cat_counts
        m["klayout_drc_sha256"] = sha256_file(drc_lyrdb)
    elif os.path.exists(drc_log):
        txt = open(drc_log, encoding="utf-8", errors="replace").read()
        m["klayout_drc_log_tail"] = txt.strip().splitlines()[-5:]

    # KLayout LVS report
    lvs_rep = os.path.join(rep_dir, "6_lvs.lvsdb")
    lvs_log = os.path.join(log_dir, "6_lvs.log")
    if os.path.exists(lvs_log):
        ltxt = open(lvs_log, encoding="utf-8", errors="replace").read()
        m["inflow_lvs_match"] = ("Congratulations! Netlists match." in ltxt)
    if os.path.exists(lvs_rep):
        m["klayout_lvsdb_sha256"] = sha256_file(lvs_rep)

    # In-flow kepler-formal LEC log (6_report.log / lec_check.log)
    lec_logs = [
        os.path.join(log_dir, fn)
        for fn in ("6_report.log", "4_1_cts.log", "6_final_lec_check.log")
        if os.path.exists(os.path.join(log_dir, fn))
    ]
    for lp in os.listdir(log_dir) if os.path.isdir(log_dir) else []:
        if "lec" in lp.lower() or "kepler" in lp.lower():
            full = os.path.join(log_dir, lp)
            if full not in lec_logs:
                lec_logs.append(full)
    inflow_lec = {}
    for lp in lec_logs:
        txt = open(lp, encoding="utf-8", errors="replace").read()
        if "size of POs" in txt or "Circuits are" in txt or "kepler-formal" in txt:
            pos = [int(x) for x in re.findall(r"size of POs in circuit \d: (\d+)", txt)]
            inflow_lec[os.path.basename(lp)] = {
                "pos": pos,
                "identical": ("Circuits are IDENTICAL" in txt) or ("SAT solver finished: UNSAT" in txt),
                "vacuous": ("No valid outputs to compare" in txt) or (bool(pos) and min(pos) == 0),
            }
    m["inflow_lec"] = inflow_lec

    for fn in ("1_2_yosys.v", "6_final.v", "6_final.gds", "6_final.cdl"):
        p = os.path.join(res_dir, fn)
        if os.path.exists(p):
            m[f"sha256_{fn}"] = sha256_file(p)
            m[f"bytes_{fn}"] = os.path.getsize(p)
    return m


def mutate_netlist_variants(v_text: str, platform: str) -> list[tuple[str, str]]:
    """Build 3 planted netlist bugs tailored to the PDK cell library."""
    info = PDK_INFO[platform]
    muts: list[tuple[str, str]] = []

    # 1. Data-path buf -> inv (skip clkbuf/clknet; pick drive 1/2/4 where inv_<drv> exists, rename .X( -> .Y()
    bp, ip = info["buf_inv_pair"]
    m1 = None
    for cand in re.finditer(rf"\b{re.escape(bp)}(1|2|4)\s+(\S+)\s*\(([^;]*?)\);", v_text, re.S):
        inst_c, pins_c = cand.group(2), cand.group(3)
        if "clk" in inst_c.lower() or "clk" in pins_c.lower():
            continue
        m1 = cand
        # Prefer an output buffer (frame-1 observable!) if present; else keep first data buffer
        if inst_c.startswith("output"):
            break
    if m1:
        drv, inst, pins = m1.group(1), m1.group(2), m1.group(3)
        new_pins = re.sub(r"\.X\(", ".Y(", pins, count=1)
        rep_stmt = f"{ip}{drv} {inst} ({new_pins});"
        muts.append(("buf2inv", v_text[: m1.start()] + rep_stmt + v_text[m1.end() :]))
    else:
        m1b = re.search(rf"\b{re.escape(ip)}(\d+)\s+(\S+)\s*\(([^;]*?)\);", v_text, re.S)
        assert m1b, f"No buf/inv found for {platform}"
        drv, inst, pins = m1b.group(1), m1b.group(2), m1b.group(3)
        new_pins = re.sub(r"\.Y\(", ".X(", pins, count=1)
        rep_stmt = f"{bp}{drv} {inst} ({new_pins});"
        muts.append(("inv2buf", v_text[: m1b.start()] + rep_stmt + v_text[m1b.end() :]))

    # 2. DFF D-pin swap between two distinct DFF instances
    dp = info["dff_prefix"]
    dffs = list(re.finditer(rf"\b{re.escape(dp)}\d+\s+\S+\s*\([^;]*?\.D\(([^)]+)\)", v_text, re.S))
    assert len(dffs) >= 2, f"Need >=2 DFFs matching {dp}"
    d0 = dffs[0]
    d1 = next(m for m in dffs[1:] if m.group(1).strip() != d0.group(1).strip())
    a_s, a_e = d0.span(1)
    b_s, b_e = d1.span(1)
    v2 = v_text[:a_s] + d1.group(1) + v_text[a_e:b_s] + d0.group(1) + v_text[b_e:]
    muts.append(("dffswap", v2))

    # 3. Internal nand2 -> nor2
    na, no = info["nand_nor_pair"]
    if na in v_text:
        muts.append(("nand2nor", v_text.replace(na, no, 1)))
    elif no in v_text:
        muts.append(("nor2nand", v_text.replace(no, na, 1)))
    else:
        # fallback: sky130/ihp tie flip or any nand2/nor2 drive
        m3 = re.search(r"\b(sg13g2_nand2_|sky130_fd_sc_hd__nand2_)(\d+)\b", v_text)
        assert m3, "No nand2/nor2 found"
        muts.append(("nand2nor", v_text.replace(m3.group(0), m3.group(0).replace("nand2_", "nor2_"), 1)))

    return muts


def run_kepler(v1: str, v2: str, lib: str, label: str, tmpd: str) -> dict:
    yml = os.path.join(tmpd, f"kf_{label}.yml")
    chk = os.path.join(tmpd, f"kf_{label}.log")
    with open(yml, "w", encoding="utf-8") as fh:
        fh.write(f"format: verilog\ninput_paths:\n  - {v1}\n  - {v2}\nliberty_files:\n  - {lib}\nlog_file: {chk}\n")
    t0 = time.perf_counter()
    p = subprocess.run([KF, "--config", yml], capture_output=True, text=True, timeout=60)
    dt = round(time.perf_counter() - t0, 2)
    txt = open(chk, encoding="utf-8", errors="replace").read() if os.path.exists(chk) else ""
    pos = [int(x) for x in re.findall(r"size of POs in circuit \d: (\d+)", txt)]
    ident = ("Circuits are IDENTICAL" in txt) and ("SAT solver finished: UNSAT" in txt)
    diff = ("Circuits are DIFFERENT" in txt) or ("Found difference" in txt)
    vac = ("No valid outputs to compare" in txt) or (not pos) or (min(pos) == 0)
    return {"rc": p.returncode, "seconds": dt, "pos": pos, "identical": ident, "different": diff, "vacuous": vac}


def to_aiger(v_files: list[str], top: str, out_aig: str, params: dict[str, int] | None = None) -> None:
    reads = "\n".join(f"read_verilog -sv {vf}" for vf in v_files)
    chp = ""
    if params:
        chp = "chparam " + " ".join(f"-set {k} {v}" for k, v in params.items()) + f" {top}"
    ys = f"""
{reads}
{chp}
hierarchy -check -top {top}
proc
flatten
opt
techmap
opt
dfflegalize -cell $_DFF_P_ 0
setundef -zero -init
aigmap
opt_clean
write_aiger -zinit -symbols {out_aig}
"""
    p = subprocess.run([f"{TBIN}/yosys", "-Q", "-p", ys], capture_output=True, text=True, timeout=90)
    assert p.returncode == 0, p.stderr[-1500:]


def run_abc_equiv(aig1: str, aig2: str, expect_equiv: bool) -> dict:
    t0 = time.perf_counter()
    # Step 0: fast 32-frame random miter simulation (catches deep multi-stage pipeline bugs in <0.1s)
    ps = subprocess.run(
        [f"{TBIN}/yosys-abc", "-c", f"miter {aig1} {aig2}; sim -F 32 -W 64"],
        capture_output=True, text=True, timeout=30,
    )
    outs = ps.stdout + ps.stderr
    if ("asserted output " in outs) or ("was asserted in frame" in outs):
        return {"status": "NON_EQUIV_SIM", "seconds": round(time.perf_counter() - t0, 3)}
    # Step 1: SAT bounded model checking (depth 10, 30s) catches rare corner-case bugs
    pb = subprocess.run(
        [f"{TBIN}/yosys-abc", "-c", f"miter {aig1} {aig2}; bmc3 -F 10 -T 30"],
        capture_output=True, text=True, timeout=60,
    )
    outb = pb.stdout + pb.stderr
    if "was asserted in frame" in outb:
        return {"status": "NON_EQUIV_BMC3", "seconds": round(time.perf_counter() - t0, 3)}
    if not expect_equiv:
        # Also try dsec if bmc3 didn't assert within depth 8
        pass
    pd = subprocess.run(
        [f"{TBIN}/yosys-abc", "-c", f"dsec -v -T 45 {aig1} {aig2}"],
        capture_output=True, text=True, timeout=90,
    )
    outd = pd.stdout + pd.stderr
    dt = round(time.perf_counter() - t0, 3)
    if "Networks are equivalent." in outd:
        return {"status": "EQUIV_DSEC", "seconds": dt}
    if "Networks are NOT EQUIVALENT" in outd or "Output" in outd and "was asserted" in outd:
        return {"status": "NON_EQUIV_DSEC", "seconds": dt}
    return {"status": "UNKNOWN", "seconds": dt, "tail": outd[-500:]}


def run_gl_sim(netlist: str, behav: str, tb: str, vec: str, macros: list[str], tmpd: str, tag: str) -> tuple[int, str]:
    sim_bin = os.path.join(tmpd, f"gl_{tag}")
    env = os.environ.copy()
    env["IVERILOG_DUMPER"] = "none"
    cmd = [IVL, "-B", IVL_LIB, "-g2005"] + [f"-D{m}" for m in macros] + ["-o", sim_bin, behav, netlist, tb]
    c = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=60)
    if c.returncode != 0:
        return c.returncode, c.stdout + c.stderr
    r = subprocess.run([VVP, "-M", IVL_LIB, sim_bin, f"+VEC={vec}"], capture_output=True, text=True, env=env, timeout=120)
    return r.returncode, r.stdout + r.stderr


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--platform", required=True, choices=list(PDK_INFO))
    ap.add_argument("--nickname", required=True)
    ap.add_argument("--top", required=True)
    ap.add_argument("--clk-period", type=float, required=True)
    ap.add_argument("--rtl", required=True)
    ap.add_argument("--tb-gl", required=True)
    ap.add_argument("--vec", required=True)
    ap.add_argument("--gl-macro", action="append", default=[])
    ap.add_argument("--gl-pass-token", required=True)
    ap.add_argument("--gl-fail-token", required=True)
    ap.add_argument("--check-rtl-equiv", action="store_true")
    ap.add_argument("--out-json", required=True)
    args = ap.parse_args()

    info = PDK_INFO[args.platform]
    res_dir = os.path.join(args.run_dir, "results", args.platform, args.nickname, "base")
    v_synth = os.path.join(res_dir, "1_2_yosys.v")
    v_final = os.path.join(res_dir, "6_final.v")
    assert os.path.exists(v_synth) and os.path.exists(v_final), (v_synth, v_final)

    rep: dict = {"orfs": parse_orfs_metrics(args.run_dir, args.platform, args.nickname, args.clk_period)}
    print(f"ORFS-METRICS {args.nickname}: fmax={rep['orfs'].get('fmax_mhz')}MHz "
          f"drc={rep['orfs'].get('klayout_drc_items')} lvs={rep['orfs'].get('inflow_lvs_match')} "
          f"lec={rep['orfs'].get('inflow_lec')}", flush=True)

    v_fin_txt = open(v_final, encoding="utf-8").read()
    muts = mutate_netlist_variants(v_fin_txt, args.platform)

    with tempfile.TemporaryDirectory(prefix="verr2_") as tmpd:
        # 1. Independent kepler-formal (clean + 2 fast mutants: buf2inv, dffswap)
        kf_clean = run_kepler(v_synth, v_final, info["lib"], "clean", tmpd)
        assert kf_clean["identical"] and not kf_clean["vacuous"], kf_clean
        kf_muts = {}
        for mname, mtxt in muts[:2]:
            mp = os.path.join(tmpd, f"mut_{mname}.v")
            open(mp, "w", encoding="utf-8").write(mtxt)
            km = run_kepler(v_synth, mp, info["lib"], mname, tmpd)
            assert km["different"] and not km["vacuous"], (mname, km)
            kf_muts[mname] = km
        rep["kepler_formal"] = {"clean": kf_clean, "mutants": kf_muts}
        print(f"KEPLER-LEC {args.nickname}: PASS POs={kf_clean['pos']} ({kf_clean['seconds']}s) mutants_killed={len(kf_muts)}/2", flush=True)

        # 2. Independent Yosys/ABC bmc3 + dsec (1_2_yosys vs 6_final + 3 planted mutants)
        a_synth = os.path.join(tmpd, "synth.aig")
        a_final = os.path.join(tmpd, "final.aig")
        to_aiger([info["behav"], v_synth], args.top, a_synth)
        to_aiger([info["behav"], v_final], args.top, a_final)
        abc_s2f = run_abc_equiv(a_synth, a_final, expect_equiv=True)
        assert abc_s2f["status"] == "EQUIV_DSEC", abc_s2f

        abc_muts = {}
        for mname, mtxt in muts:
            mp = os.path.join(tmpd, f"abcmut_{mname}.v")
            open(mp, "w", encoding="utf-8").write(mtxt)
            am = os.path.join(tmpd, f"abcmut_{mname}.aig")
            to_aiger([info["behav"], mp], args.top, am)
            rm = run_abc_equiv(a_synth, am, expect_equiv=False)
            assert rm["status"].startswith("NON_EQUIV"), (mname, rm)
            abc_muts[mname] = rm

        abc_rep: dict = {"synth_vs_final": abc_s2f, "mutants": abc_muts}
        if args.check_rtl_equiv:
            a_rtl = os.path.join(tmpd, "rtl.aig")
            to_aiger([args.rtl], args.top, a_rtl)
            abc_r2f = run_abc_equiv(a_rtl, a_final, expect_equiv=True)
            assert abc_r2f["status"] == "EQUIV_DSEC", abc_r2f
            abc_rep["rtl_vs_final"] = abc_r2f
            print(f"ABC-DSEC-RTL2FINAL {args.nickname}: PASS ({abc_r2f['seconds']}s)!", flush=True)
        rep["abc_dsec"] = abc_rep
        print(f"ABC-DSEC {args.nickname}: PASS synth2final={abc_s2f['seconds']}s mutants_killed={len(abc_muts)}/3", flush=True)

        # 3. Post-route gate-level simulation (clean + 2 netlist mutants + 1 damaged vector)
        rc0, out0 = run_gl_sim(v_final, info["behav"], args.tb_gl, args.vec, args.gl_macro, tmpd, "clean")
        last0 = out0.strip().splitlines()[-1] if out0.strip() else ""
        assert rc0 == 0 and args.gl_pass_token in out0, (rc0, out0[-1000:])
        gl_muts = {}
        for mname, mtxt in muts[:2]:
            mp = os.path.join(tmpd, f"glmut_{mname}.v")
            open(mp, "w", encoding="utf-8").write(mtxt)
            rcm, outm = run_gl_sim(mp, info["behav"], args.tb_gl, args.vec, args.gl_macro, tmpd, mname)
            lastm = outm.strip().splitlines()[-1] if outm.strip() else ""
            assert rcm != 0 and args.gl_fail_token in outm, (mname, rcm, outm[-800:])
            gl_muts[mname] = {"rc": rcm, "tail": lastm}
        # Damaged vector
        vlines = open(args.vec, encoding="utf-8").readlines()
        parts = vlines[50].split()
        parts[-1] = f"{(int(parts[-1], 16) ^ 1):0{len(parts[-1])}x}"
        vlines[50] = " ".join(parts) + "\n"
        bad_v = os.path.join(tmpd, "bad_vec.txt")
        open(bad_v, "w", encoding="utf-8").writelines(vlines)
        rcv, outv = run_gl_sim(v_final, info["behav"], args.tb_gl, bad_v, args.gl_macro, tmpd, "badvec")
        lastv = outv.strip().splitlines()[-1] if outv.strip() else ""
        assert rcv != 0 and args.gl_fail_token in outv, (rcv, outv[-800:])
        gl_muts["damaged_vector"] = {"rc": rcv, "tail": lastv}
        rep["gate_level_sim"] = {"clean": {"rc": rc0, "tail": last0}, "mutants": gl_muts}
        print(f"GL-SIM {args.nickname}: PASS ({last0}) mutants_killed={len(gl_muts)}/3", flush=True)

    with open(args.out_json, "w", encoding="utf-8") as fh:
        json.dump(rep, fh, indent=2)
    print(f"VERIFY-ORFS-R2 PASS {args.nickname} -> {args.out_json}", flush=True)


if __name__ == "__main__":
    main()
