#!/usr/bin/python3 -I
"""Verify ntt31_pipe.v across KoalaBear & BabyBear (SPARSE=1 and SPARSE=0) + 8 planted mutants."""
import os
import subprocess
import tempfile

IVL_ROOT = os.environ.get("IVLROOT", "/")
IVL = os.path.join(IVL_ROOT, "usr/bin/iverilog")
VVP = os.path.join(IVL_ROOT, "usr/bin/vvp")
IVL_LIB = os.path.join(IVL_ROOT, "usr/lib/x86_64-linux-gnu/ivl")
DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(DIR, "../../.."))
RTL = os.path.join(DIR, "ntt31_pipe.v")
TB = os.path.join(DIR, "tb_ntt31_pipe.v")
VEC_KB = os.path.join(REPO, "digital/vectors-r1/vec_bfly_koalabear.hex")
VEC_BB = os.path.join(REPO, "digital/vectors-r1/vec_bfly_babybear.hex")


def run_sim(rtl_path: str, vec_path: str, field_macro: str, sparse: int, tmpd: str, tag: str) -> tuple[int, str]:
    sim_bin = os.path.join(tmpd, f"sim_{tag}")
    env = os.environ.copy()
    env["IVERILOG_DUMPER"] = "none"
    c = subprocess.run(
        [IVL, "-B", IVL_LIB, "-g2005", "-Wall", f"-D{field_macro}", f"-DSPARSE_SEL={sparse}", "-o", sim_bin, rtl_path, TB],
        capture_output=True, text=True, env=env, timeout=30,
    )
    if c.returncode != 0:
        return c.returncode, c.stdout + c.stderr
    r = subprocess.run([VVP, "-M", IVL_LIB, sim_bin, f"+VEC={vec_path}"], capture_output=True, text=True, env=env, timeout=30)
    return r.returncode, r.stdout + r.stderr


def main() -> None:
    src = open(RTL, encoding="utf-8").read()
    with tempfile.TemporaryDirectory(prefix="nttpipemut_") as tmpd:
        # 1. Clean runs across all 4 (field, SPARSE) combinations
        for label, macro, sp, vec in [
            ("koalabear_s1", "FIELD_KOALABEAR", 1, VEC_KB),
            ("koalabear_s0", "FIELD_KOALABEAR", 0, VEC_KB),
            ("babybear_s1",  "FIELD_BABYBEAR",  1, VEC_BB),
            ("babybear_s0",  "FIELD_BABYBEAR",  0, VEC_BB),
        ]:
            rc, out = run_sim(RTL, vec, macro, sp, tmpd, label)
            last = out.strip().splitlines()[-1] if out.strip() else ""
            print(f"CLEAN {label:16s}: rc={rc} {last}")
            assert rc == 0 and "RESULT PASS vectors=4096 mismatches=0" in out, (label, rc, out)

        # 2. Planted RTL mutants (6 logic bugs) + parameter-guard fire + damaged vector = 8 controls
        mutants = [
            ("M1_wrong_pp_shift", "{16'd0, mid_sum, 16'd0}", "{17'd0, mid_sum, 15'd0}"),
            ("M2_wrong_k_shift",  "wire [31:0] m_shK = t_lo_c << K;", "wire [31:0] m_shK = t_lo_c << (K + 1);"),
            ("M3_strict_gt_add_canon", "wire [31:0] xct_mod = (xct_sum >= P) ? (xct_sum - P) : xct_sum;", "wire [31:0] xct_mod = (xct_sum > P) ? (xct_sum - P) : xct_sum;"),
            ("M4_drop_gs_sub",    "wire [30:0] m_op_c  = mode_0 ? d_mod[30:0] : b_0;", "wire [30:0] m_op_c  = b_0;"),
            ("M5_broken_mode_mux", "x_q <= mode_4 ? x_gs_4 : xct_mod[30:0];", "x_q <= xct_mod[30:0];"),
            ("M6_broken_reset",   "        if (!rst_n) begin\n            x_q <= 31'd0;", "        if (1'b0) begin\n            x_q <= 31'd0;"),
        ]
        killed = 0
        for name, old, new in mutants:
            assert src.count(old) == 1, (name, src.count(old))
            mp = os.path.join(tmpd, f"{name}.v")
            open(mp, "w", encoding="utf-8").write(src.replace(old, new, 1))
            rc, out = run_sim(mp, VEC_KB, "FIELD_KOALABEAR", 1, tmpd, name)
            last = out.strip().splitlines()[-1] if out.strip() else ""
            print(f"MUTANT {name:20s}: rc={rc} {last}")
            assert rc != 0 and "RESULT FAIL" in out, (name, rc, out)
            killed += 1

        # M7: Parameter-guard refusal when K mismatches P in SPARSE=1
        bad_p_tb = os.path.join(tmpd, "tb_bad_param.v")
        open(bad_p_tb, "w", encoding="utf-8").write(
            open(TB, encoding="utf-8").read().replace("K_FIELD      = 32'd24;", "K_FIELD      = 32'd25;", 1)
        )
        c7 = subprocess.run(
            [IVL, "-B", IVL_LIB, "-g2005", "-DFIELD_KOALABEAR", "-DSPARSE_SEL=1", "-o", os.path.join(tmpd, "s7"), RTL, bad_p_tb],
            capture_output=True, text=True, timeout=30,
        )
        print(f"MUTANT M7_bad_sparse_param : compile_rc={c7.returncode} ({'SPEC_PARAMETER_CHECK_FAILED' in (c7.stdout + c7.stderr)})")
        assert c7.returncode != 0 and "SPEC_PARAMETER_CHECK_FAILED" in (c7.stdout + c7.stderr), c7.stdout + c7.stderr
        killed += 1

        # M8: Damaged vector file
        vlines = open(VEC_KB, encoding="utf-8").readlines()
        parts = vlines[100].split()
        parts[4] = f"{(int(parts[4], 16) ^ 1):08x}"
        vlines[100] = " ".join(parts) + "\n"
        bad_v = os.path.join(tmpd, "bad_vec.hex")
        open(bad_v, "w", encoding="utf-8").writelines(vlines)
        rc8, out8 = run_sim(RTL, bad_v, "FIELD_KOALABEAR", 1, tmpd, "badvec")
        print(f"MUTANT M8_damaged_vector   : rc={rc8} {out8.strip().splitlines()[-1]}")
        assert rc8 != 0 and "RESULT FAIL" in out8, out8
        killed += 1

        print(f"NTT31-PIPE-MUTANTS-SUMMARY clean=4/4 killed={killed}/8")


if __name__ == "__main__":
    main()
