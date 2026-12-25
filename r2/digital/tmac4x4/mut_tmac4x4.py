#!/usr/bin/python3 -I
"""Planted-bug mutation test suite for tmac4x4.v + tb_tmac4x4.v (proving verification catches real errors)."""
import os
import subprocess
import sys
import tempfile

IVL_ROOT = os.environ.get("IVLROOT", "/")
IVL = os.path.join(IVL_ROOT, "usr/bin/iverilog")
VVP = os.path.join(IVL_ROOT, "usr/bin/vvp")
IVL_LIB = os.path.join(IVL_ROOT, "usr/lib/x86_64-linux-gnu/ivl")
DIR = os.path.dirname(os.path.abspath(__file__))
RTL = f"{DIR}/tmac4x4.v"
TB = f"{DIR}/tb_tmac4x4.v"
VEC = f"{DIR}/vec_tmac4x4.txt"


def run_sim(rtl_path: str, vec_path: str, tmpd: str, tag: str) -> tuple[int, str]:
    sim_bin = os.path.join(tmpd, f"sim_{tag}")
    env = os.environ.copy()
    env["IVERILOG_DUMPER"] = "none"
    c = subprocess.run([IVL, "-B", IVL_LIB, "-g2005", "-Wall", "-o", sim_bin, rtl_path, TB], capture_output=True, text=True, env=env, timeout=30)
    if c.returncode != 0:
        return c.returncode, c.stdout + c.stderr
    r = subprocess.run([VVP, "-M", IVL_LIB, sim_bin, f"+VEC={vec_path}"], capture_output=True, text=True, env=env, timeout=30)
    return r.returncode, r.stdout + r.stderr


def main() -> None:
    src = open(RTL, encoding="utf-8").read()
    mutants = [
        ("M1_unsigned_mul", "wire signed [15:0] prod     = a_in * w_q;", "wire [15:0] prod = $unsigned(a_in) * $unsigned(w_q);"),
        ("M2_zero_ext_prod", "wire signed [23:0] prod_ext = {{8{prod[15]}}, prod};", "wire signed [23:0] prod_ext = {8'd0, prod};"),
        ("M3_drop_pin", "wire signed [23:0] p_next   = p_in + prod_ext;", "wire signed [23:0] p_next   = prod_ext;"),
        ("M4_broken_row_sel", "wire row_w_en = w_load_en_q && (w_row_sel_q == r[1:0]);", "wire row_w_en = w_load_en_q && (w_row_sel_q == 2'd0);"),
        ("M5_no_clear_on_load", "            end\n            a_q <= 8'sd0;\n            p_q <= 24'sd0;", "            end\n            a_q <= a_in;\n            p_q <= p_next;"),
        ("M6_broken_reset", "if (!rst_n) begin\n            w_q <= 8'sd0;", "if (1'b0) begin\n            w_q <= 8'sd0;"),
        ("M7_swapped_a_mesh", "assign a_out[8*r +: 8] = a_mesh[r][3];", "assign a_out[8*r +: 8] = a_mesh[r][2];"),
    ]
    with tempfile.TemporaryDirectory(prefix="tmacmut_") as tmpd:
        rc0, out0 = run_sim(RTL, VEC, tmpd, "clean")
        print(f"CLEAN: rc={rc0} {out0.strip().splitlines()[-1]}")
        assert rc0 == 0 and "TB-TMAC4X4 PASS" in out0, out0

        killed = 0
        for name, old, new in mutants:
            assert src.count(old) == 1, (name, src.count(old))
            mp = os.path.join(tmpd, f"{name}.v")
            open(mp, "w", encoding="utf-8").write(src.replace(old, new, 1))
            rc, out = run_sim(mp, VEC, tmpd, name)
            last = out.strip().splitlines()[-1] if out.strip() else ""
            print(f"MUTANT {name:20s}: rc={rc} {last}")
            assert rc != 0 and "TB-TMAC4X4 FAIL" in out, (name, rc, out)
            killed += 1

        # Damaged vector negative control
        vlines = open(VEC, encoding="utf-8").readlines()
        parts = vlines[50].split()
        parts[6] = f"{(int(parts[6], 16) ^ 1):024x}"
        vlines[50] = " ".join(parts) + "\n"
        bad_v = os.path.join(tmpd, "bad_vec.txt")
        open(bad_v, "w", encoding="utf-8").writelines(vlines)
        rcv, outv = run_sim(RTL, bad_v, tmpd, "badvec")
        print(f"MUTANT M8_damaged_vector  : rc={rcv} {outv.strip().splitlines()[-1]}")
        assert rcv != 0 and "TB-TMAC4X4 FAIL" in outv, outv
        killed += 1

        print(f"TMAC4X4-MUTANTS-SUMMARY clean=PASS killed={killed}/{len(mutants)+1}")


if __name__ == "__main__":
    main()
