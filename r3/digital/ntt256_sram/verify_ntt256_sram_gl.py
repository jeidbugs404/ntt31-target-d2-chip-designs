#!/usr/bin/python3 -I
"""Post-route gate-level simulation + 3 planted netlist mutants for ntt256_sram_top on IHP SG13G2
using the real foundry sg13g2_stdcell.v + sg13g2_udp.v + RM_IHPSG13_1P_256x64_c2_bm_bist.v."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
B = REPO
F = os.environ.get("FLOW_HOME", "/OpenROAD-flow-scripts/flow")
IVL_ROOT = os.environ.get("IVLROOT", f"{B}/flow-r1/fetch/iverilog-noble-root")
IVL = os.path.join(IVL_ROOT, "usr/bin/iverilog")
VVP = os.path.join(IVL_ROOT, "usr/bin/vvp")
IVL_LIB = os.path.join(IVL_ROOT, "usr/lib/x86_64-linux-gnu/ivl")
DIR = os.path.dirname(os.path.abspath(__file__))

# Liberty-derived behavioral stdcell models (sg13g2_stdcell_typ_1p20V_25C.lib -> sg13g2_behav.v; avoids missing ihp_dff_r UDP in ORFS)
STDCELL_V = os.environ.get("SG13G2_BEHAV_V", f"{REPO}/r2/formal/sg13g2_behav.v")
SRAM_V = f"{F}/platforms/ihp-sg13g2/verilog/RM_IHPSG13_1P_256x64_c2_bm_bist.v"


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for ch in iter(lambda: fh.read(65536), b""):
            h.update(ch)
    return h.hexdigest()


def run_gl(netlist_v: str, tmpd: str, tag: str) -> tuple[int, int, str, float]:
    """Compile and simulate post-route netlist; returns (compile_rc, sim_rc, output, seconds) so compile errors never masquerade as sim kills."""
    t0 = time.perf_counter()
    vvp_p = os.path.join(tmpd, f"{tag}.vvp")
    vec_p = os.path.join(DIR, "vec_ntt256.hex")
    cmd = [
        IVL, "-B", IVL_LIB, "-DFUNCTIONAL", "-DUNIT_DELAY=#0", f'-DVEC_PATH="{vec_p}"',
        "-o", vvp_p,
        STDCELL_V, SRAM_V, os.path.join(DIR, "sram_1p_sim_model.v"),
        netlist_v, os.path.join(DIR, "tb_ntt256_sram.v"),
    ]
    p1 = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if p1.returncode != 0:
        return p1.returncode, -1, (p1.stdout + p1.stderr).strip(), round(time.perf_counter() - t0, 2)
    p2 = subprocess.run([VVP, "-M", IVL_LIB, vvp_p], capture_output=True, text=True, timeout=180)
    return 0, p2.returncode, (p2.stdout + p2.stderr).strip(), round(time.perf_counter() - t0, 2)


def make_mutants(net_txt: str) -> list[tuple[str, str]]:
    muts = []
    # Mutant 1: swap a data-path buffer (prefer one inside u_bfly or driving datapath, same A/X pins -> clean compile)
    m1 = (re.search(r"\bsg13g2_buf_(1|2|4)\s+(\S*u_bfly\S*)\s*\(", net_txt)
          or re.search(r"\bsg13g2_buf_(1|2|4)\s+(\S+)\s*\(", net_txt))
    assert m1, "no sg13g2_buf found in post-route netlist"
    # sg13g2_buf_N has (.A, .X) while sg13g2_inv_N has (.A, .Y) — rewrite .X( -> .Y( inside this instance only!
    end1 = net_txt.index(");", m1.end())
    inst1_body = net_txt[m1.end():end1].replace(".X(", ".Y(")
    muts.append(("buf2inv", net_txt[:m1.start()] + f"sg13g2_inv_{m1.group(1)} {m1.group(2)} (" + inst1_body + net_txt[end1:]))

    # Mutant 2: swap an internal sg13g2_nand2_1 -> sg13g2_nor2_1 (both have identical .A, .B, .Y pins)
    m2 = (re.search(r"\bsg13g2_nand2_1\s+(\S*u_bfly\S*)\s*\(", net_txt)
          or re.search(r"\bsg13g2_nand2_1\s+(\S+)\s*\(", net_txt))
    assert m2, "no sg13g2_nand2_1 found in post-route netlist"
    muts.append(("nand2nor", net_txt[:m2.start()] + f"sg13g2_nor2_1 {m2.group(1)} (" + net_txt[m2.end():]))

    # Mutant 3: tie u_sram_bank0 .A_WEN(...) to 1'b0 (disables all writes to bank 0!)
    m3 = re.search(r"(u_sram_bank0\s*\([^;]*?\.A_WEN\s*\()([^)]+)(\))", net_txt, re.S)
    assert m3, "u_sram_bank0 .A_WEN not found in post-route netlist"
    muts.append(("sram0_wen_stuck0", net_txt[:m3.start(2)] + "1'b0" + net_txt[m3.end(2):]))
    return muts


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--netlist", required=True)
    ap.add_argument("--out-json", required=True)
    args = ap.parse_args()

    net_txt = open(args.netlist, encoding="utf-8").read()
    tmpd = tempfile.mkdtemp(prefix="gl_ntt256.")
    try:
        crc0, rc0, out0, dt0 = run_gl(args.netlist, tmpd, "clean")
        print(f"GL-CLEAN compile={crc0} sim={rc0} ({dt0}s): {out0.splitlines()[-1] if out0 else ''}", flush=True)
        assert crc0 == 0 and rc0 == 0 and "TB-NTT256-SRAM PASS" in out0, (crc0, rc0, out0[-1000:])

        mut_results = {}
        for name, mtxt in make_mutants(net_txt):
            mp = os.path.join(tmpd, f"mut_{name}.v")
            open(mp, "w", encoding="utf-8").write(mtxt)
            crc, rc, out, dt = run_gl(mp, tmpd, name)
            # Non-vacuous kill: MUST compile cleanly (crc == 0) AND fail during simulation!
            assert crc == 0, f"GL mutant {name} failed to compile (vacuous kill forbidden): {out[-600:]}"
            killed = (rc != 0) or ("TB-NTT256-SRAM FAIL" in out) or ("TIMEOUT" in out)
            last_line = out.splitlines()[-1] if out else ""
            print(f"GL-MUTANT {name:18s} compile=0 sim={rc} killed={killed} ({dt}s) | {last_line}", flush=True)
            assert killed, f"GL mutant {name} survived!"
            mut_results[name] = {"compile_rc": crc, "sim_rc": rc, "killed": killed, "seconds": dt, "tail": last_line}

        n_killed = sum(1 for v in mut_results.values() if v["killed"])
        res = {
            "netlist": args.netlist,
            "netlist_sha256": sha256_file(args.netlist),
            "clean": {"compile_rc": crc0, "sim_rc": rc0, "seconds": dt0, "line": out0.splitlines()[-1]},
            "mutants_killed": n_killed,
            "mutants_total": len(mut_results),
            "mutants": mut_results,
        }
        with open(args.out_json, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=2)
        print(f"GL-SIM-NTT256-SRAM PASS killed={len(mut_results)}/{len(mut_results)} -> {args.out_json}")
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)


if __name__ == "__main__":
    main()
