#!/usr/bin/python3 -I
"""Run clean RTL simulation + 6 planted-bug controls on ntt256_sram_top using IHP's real RM_IHPSG13_1P_256x64_c2_bm_bist.v."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
B = REPO
IVL_ROOT = os.environ.get("IVLROOT", f"{B}/flow-r1/fetch/iverilog-noble-root")
IVL = os.path.join(IVL_ROOT, "usr/bin/iverilog")
VVP = os.path.join(IVL_ROOT, "usr/bin/vvp")
IVL_LIB = os.path.join(IVL_ROOT, "usr/lib/x86_64-linux-gnu/ivl")
DIR = os.path.dirname(os.path.abspath(__file__))
PIPE_V = os.environ.get("NTT_PIPE_V", f"{REPO}/r2/digital/ntt31_pipe/ntt31_pipe.v")
IHP_SRAM_V = os.environ.get(
    "IHP_SRAM_V",
    os.path.join(DIR, "third_party/RM_IHPSG13_1P_256x64_c2_bm_bist.v"),
)


def run_sim(top_v: str, tmpd: str, tag: str) -> tuple[int, str]:
    out_vvp = os.path.join(tmpd, f"{tag}.vvp")
    vec_p = os.path.join(DIR, "vec_ntt256.hex")
    sram_srcs = [IHP_SRAM_V, os.path.join(DIR, "sram_1p_sim_model.v")] if os.path.exists(IHP_SRAM_V) else [os.path.join(DIR, "sram_1p_sim_model.v")]
    cmd = [
        IVL, "-B", IVL_LIB, "-DFUNCTIONAL", f'-DVEC_PATH="{vec_p}"', "-o", out_vvp,
        top_v, os.path.join(DIR, "ntt256_twiddle_rom.v"), PIPE_V,
        *sram_srcs,
        os.path.join(DIR, "tb_ntt256_sram.v"),
    ]
    p1 = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if p1.returncode != 0:
        return p1.returncode, p1.stdout + p1.stderr
    p2 = subprocess.run([VVP, "-M", IVL_LIB, out_vvp], capture_output=True, text=True, timeout=60)
    return p2.returncode, (p2.stdout + p2.stderr).strip()


MUTANTS = [
    ("swap_bank_sel", "wire       rd_is_b1 = stage_q[0];", "wire       rd_is_b1 = ~stage_q[0];"),
    ("bad_tw_mask", "3'd5: stage_mask = 7'b111_1100;", "3'd5: stage_mask = 7'b111_1000;"),
    ("drop_div256", "wire        do_scale = inv_q && (stage_q == 3'd7);", "wire        do_scale = 1'b0;"),
    ("bad_flush_addr", "wr_addr_c = 8'd127;", "wr_addr_c = 8'd126;"),
    ("bad_upper_off", "wr_addr_c = 8'd64 + {2'b00, (m_out - 6'd1)};", "wr_addr_c = 8'd63 + {2'b00, (m_out - 6'd1)};"),
    ("bad_host_bm", "64'hFFFF_FFFF_0000_0000 : 64'h0000_0000_FFFF_FFFF", "64'h0000_0000_FFFF_FFFF : 64'hFFFF_FFFF_0000_0000"),
    ("drop_inv_tw_neg", "wire [6:0] tw_rom_ad_c = tw_neg_c ? (7'd0 - tw_idx_c) : tw_idx_c;", "wire [6:0] tw_rom_ad_c = tw_idx_c;"),
]


def main() -> None:
    src = open(os.path.join(DIR, "ntt256_sram_top.v"), encoding="utf-8").read()
    tmpd = tempfile.mkdtemp(prefix="mut_ntt256.")
    try:
        rc, out = run_sim(os.path.join(DIR, "ntt256_sram_top.v"), tmpd, "clean")
        print(f"CLEAN rc={rc}: {out}")
        assert rc == 0 and "TB-NTT256-SRAM PASS" in out, (rc, out)
        killed = 0
        for name, old, new in MUTANTS:
            assert old in src, f"anchor missing for {name}"
            mp = os.path.join(tmpd, f"mut_{name}.v")
            open(mp, "w", encoding="utf-8").write(src.replace(old, new, 1))
            mrc, mout = run_sim(mp, tmpd, name)
            ok_kill = (mrc != 0) or ("TB-NTT256-SRAM FAIL" in mout) or ("TIMEOUT" in mout)
            print(f"MUTANT {name:16s} rc={mrc} killed={ok_kill} | {mout.splitlines()[-1] if mout else ''}")
            assert ok_kill, f"Mutant {name} survived!"
            killed += 1
        print(f"MUT-NTT256-SRAM PASS clean=PASS mutants_killed={killed}/{len(MUTANTS)}")
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)


if __name__ == "__main__":
    main()
