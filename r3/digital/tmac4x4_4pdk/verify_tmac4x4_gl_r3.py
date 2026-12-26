#!/usr/bin/python3 -I
"""Post-route gate-level simulation + 3 planted netlist mutants for tmac4x4_top on asap7 & gf180.

Runs all 2,137 reference cycles of tb_tmac4x4_gl.v against 6_final.v + Liberty-derived behavioral
cell models (<pdk>_behav.v), then proves non-vacuity by verifying 3 planted gate-level mutations
each compile cleanly (compile_rc == 0) and fail simulation (sim_rc == 1).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
B = REPO
IVLROOT = os.environ.get("IVLROOT", "")
IVL = f"{IVLROOT}/usr/bin/iverilog"
VVP = f"{IVLROOT}/usr/bin/vvp"
TB = f"{REPO}/r2/digital/tmac4x4/tb_tmac4x4_gl.v"
VEC = f"{REPO}/r2/digital/tmac4x4/vec_tmac4x4.txt"

BEHAV_MODELS = {
    "asap7": f"{REPO}/r3/digital/tmac4x4_4pdk/asap7_behav.v",
    "gf180": f"{REPO}/r3/digital/tmac4x4_4pdk/gf180_behav.v",
}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for ch in iter(lambda: fh.read(65536), b""):
            h.update(ch)
    return h.hexdigest()


def run_gl(netlist: str, behav: str, tmpd: str, tag: str) -> dict:
    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = f"{IVLROOT}/usr/lib/x86_64-linux-gnu:{IVLROOT}/lib/x86_64-linux-gnu"
    vvp_out = os.path.join(tmpd, f"{tag}.vvp")
    t0 = time.perf_counter()
    c = subprocess.run(
        [IVL, "-g2005", "-B", f"{IVLROOT}/usr/lib/x86_64-linux-gnu/ivl", "-o", vvp_out, behav, netlist, TB],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if c.returncode != 0:
        return {
            "compile_rc": c.returncode,
            "sim_rc": None,
            "stdout_tail": (c.stdout + "\n" + c.stderr)[-500:],
            "seconds": round(time.perf_counter() - t0, 2),
        }
    s = subprocess.run(
        [VVP, vvp_out, f"+VEC={VEC}"],
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    tail = [ln.strip() for ln in (s.stdout + "\n" + s.stderr).splitlines() if ln.strip()]
    return {
        "compile_rc": 0,
        "sim_rc": s.returncode,
        "stdout_tail": tail[-1] if tail else "",
        "seconds": round(time.perf_counter() - t0, 2),
    }


def make_mutants(net_txt: str, platform: str, tmpd: str) -> list:
    """Build 3 syntax-valid, library-valid post-route gate-level netlist mutants."""
    muts = []

    if platform == "asap7":
        # 1. Swap 1st NAND2x1_ASAP7_75t_R -> NOR2x1_ASAP7_75t_R (identical A, B, Y pins)
        pairs = [
            ("nand2_to_nor2", r"\bNAND2x1_ASAP7_75t_R\b", "NOR2x1_ASAP7_75t_R"),
            ("xor2_to_xnor2", r"\bXOR2x1_ASAP7_75t_R\b", "XNOR2x1_ASAP7_75t_R"),
            ("and2_to_or2",   r"\bAND2x2_ASAP7_75t_R\b", "OR2x2_ASAP7_75t_R"),
        ]
        fallback_pairs = [
            ("buf_to_inv",    r"\bBUFx2_ASAP7_75t_R\b",  "INVx2_ASAP7_75t_R"),
            ("inv_to_buf",    r"\bINVx1_ASAP7_75t_R\b",  "BUFx2_ASAP7_75t_R"),
            ("nand2_1p5_nor", r"\bNAND2xp5_ASAP7_75t_R\b", "NOR2xp33_ASAP7_75t_R"),
        ]
    else:  # gf180 mcu9t5v0 (match identical port names: ZN->ZN or Z->Z)
        pairs = [
            ("nand2_to_nor2", r"\bgf180mcu_fd_sc_mcu9t5v0__nand2_2\b", "gf180mcu_fd_sc_mcu9t5v0__nor2_2"),
            ("and2_to_or2",   r"\bgf180mcu_fd_sc_mcu9t5v0__and2_2\b",  "gf180mcu_fd_sc_mcu9t5v0__or2_2"),
            ("nand2_4_nor4",  r"\bgf180mcu_fd_sc_mcu9t5v0__nand2_4\b", "gf180mcu_fd_sc_mcu9t5v0__nor2_4"),
        ]
        fallback_pairs = [
            ("nor2_to_nand2", r"\bgf180mcu_fd_sc_mcu9t5v0__nor2_2\b",  "gf180mcu_fd_sc_mcu9t5v0__nand2_2"),
            ("or2_to_and2",   r"\bgf180mcu_fd_sc_mcu9t5v0__or2_2\b",   "gf180mcu_fd_sc_mcu9t5v0__and2_2"),
            ("and2_4_or4",    r"\bgf180mcu_fd_sc_mcu9t5v0__and2_4\b",  "gf180mcu_fd_sc_mcu9t5v0__or2_4"),
        ]

    for name, pat, repl in pairs + fallback_pairs:
        if len(muts) >= 3:
            break
        mt, n = re.subn(pat, repl, net_txt, count=1)
        if n == 1:
            mp = os.path.join(tmpd, f"mut_{name}.v")
            with open(mp, "w", encoding="utf-8") as fh:
                fh.write(mt)
            muts.append((name, f"{pat} -> {repl}", mp))

    assert len(muts) == 3, f"expected 3 mutants, got {len(muts)}"
    return muts


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--platform", required=True, choices=sorted(BEHAV_MODELS))
    ap.add_argument("--netlist", required=True)
    ap.add_argument("--out-json", required=True)
    args = ap.parse_args()

    behav = BEHAV_MODELS[args.platform]
    assert os.path.exists(args.netlist), args.netlist
    assert os.path.exists(behav), behav
    net_txt = open(args.netlist, encoding="utf-8").read()

    t_all = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix=f"gl_{args.platform}_") as tmpd:
        clean = run_gl(args.netlist, behav, tmpd, "clean")
        print(
            f"GL-CLEAN {args.platform} compile={clean['compile_rc']} sim={clean['sim_rc']} "
            f"({clean['seconds']}s): {clean['stdout_tail']}",
            flush=True,
        )
        assert clean["compile_rc"] == 0 and clean["sim_rc"] == 0 and "TB-TMAC4X4 PASS cycles=2137 mismatches=0" in clean["stdout_tail"], clean

        mres = []
        for name, desc, mp in make_mutants(net_txt, args.platform, tmpd):
            r = run_gl(mp, behav, tmpd, name)
            killed = r["compile_rc"] == 0 and r["sim_rc"] == 1
            rec = {"name": name, "desc": desc, "killed": killed, **r}
            mres.append(rec)
            print(
                f"GL-MUTANT {name:18s} compile={r['compile_rc']} sim={r['sim_rc']} "
                f"killed={killed} ({r['seconds']}s) | {r['stdout_tail']}",
                flush=True,
            )
            assert killed, rec

    out = {
        "design": "tmac4x4_top",
        "platform": args.platform,
        "netlist_path": args.netlist,
        "netlist_sha256": sha256_file(args.netlist),
        "behav_model_path": behav,
        "behav_model_sha256": sha256_file(behav),
        "clean": clean,
        "mutants": mres,
        "mutants_killed": f"{sum(1 for m in mres if m['killed'])}/{len(mres)}",
        "verdict": "PASS",
        "total_seconds": round(time.perf_counter() - t_all, 2),
    }
    with open(args.out_json, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print(f"GL-SIM-TMAC4X4-{args.platform.upper()} PASS killed={out['mutants_killed']} -> {args.out_json}", flush=True)


if __name__ == "__main__":
    main()
