#!/usr/bin/env python3
"""Can the RTL-vs-model check fail?  Mutants of ntt31.v, corrupted vector files and wrong SPARSE parameters,
each run through the same Icarus testbenches as the real check (inside lab-sbx).

usage: mut_rtl.py RTLDIR VECDIR IVLROOT OUTDIR      (scratch files go to $WORK, default /work)
Every non-equivalent case must end without exactly one 'RESULT PASS vectors=4096 mismatches=0' line.
"""
from __future__ import annotations

import os
import subprocess
import sys

RTL, VEC, IVR, OUT = sys.argv[1:5]
IVL = os.path.join(IVR, "usr/lib/x86_64-linux-gnu/ivl")
IVERILOG = [os.path.join(IVR, "usr/bin/iverilog"), "-B", IVL, "-g2005", "-Wall"]
VVP = [os.path.join(IVR, "usr/bin/vvp"), "-M", IVL]
SRC = open(os.path.join(RTL, "ntt31.v")).read()
WORK = os.environ.get("WORK", "/work")
PASS = "RESULT PASS vectors=4096 mismatches=0"

RTL_MUTANTS = [
    # name, old, new, occurrence (0-based), tb, field, sparse, equivalent?
    ("sparse m sign", "wire [31:0] m     = m_sh1 - m_shK - t_lo;", "wire [31:0] m     = m_sh1 - m_shK + t_lo;", 0, "mul", "koalabear", 1, False),
    ("sparse final subtract strict", "wire [31:0] r32 = (u >= P) ? (u - P) : u;", "wire [31:0] r32 = (u > P) ? (u - P) : u;", 0, "mul", "koalabear", 1, True),
    ("sparse s shift K+1", "wire [63:0] s_shK = m64 << K;", "wire [63:0] s_shK = m64 << (K + 1);", 0, "mul", "babybear", 1, False),
    ("generic m high slice", "wire [31:0] m      = m_full[31:0];", "wire [31:0] m      = m_full[32:1];", 0, "mul", "babybear", 0, False),
    ("generic no final subtract", "wire [31:0] r32 = (u >= P) ? (u - P) : u;", "wire [31:0] r32 = u;", 1, "mul", "koalabear", 0, False),
    ("bfly x strict compare", "wire [31:0] x32   = (x_sum >= P) ? (x_sum - P) : x_sum;", "wire [31:0] x32   = (x_sum > P) ? (x_sum - P) : x_sum;", 0, "bfly", "koalabear", 1, False),
    ("bfly y mux swapped", "assign y = mode ? q : y32[30:0];", "assign y = mode ? y32[30:0] : q;", 0, "bfly", "koalabear", 1, False),
    ("bfly multiplier operand swapped", "wire [30:0] m_op = mode ? d32[30:0] : b;", "wire [30:0] m_op = mode ? b : d32[30:0];", 0, "bfly", "babybear", 1, False),
    ("bfly d borrow bit", "wire [31:0] d32   = d_raw[31] ? (d_raw + P) : d_raw;", "wire [31:0] d32   = d_raw[30] ? (d_raw + P) : d_raw;", 0, "bfly", "babybear", 0, False),
]


def replace_nth(s: str, old: str, new: str, n: int) -> str:
    idx = -1
    for _ in range(n + 1):
        idx = s.find(old, idx + 1)
        if idx < 0:
            raise SystemExit(f"anchor not found: {old!r} #{n}")
    return s[:idx] + new + s[idx + len(old):]


def run_tb(rtl_file: str, tb: str, field: str, sparse: int, vec: str, tag: str) -> str:
    exe = os.path.join(WORK, tag + ".vvp")
    c = subprocess.run(IVERILOG + [f"-DFIELD_{field.upper()}", f"-DSPARSE_SEL={sparse}", "-o", exe, rtl_file,
                                   os.path.join(RTL, f"tb_{tb}.v")], capture_output=True, text=True, timeout=300)
    if c.returncode != 0:
        return "COMPILE-FAIL " + " ".join((c.stdout + c.stderr).split())[:160]
    r = subprocess.run(VVP + [exe, f"+VEC={vec}"], capture_output=True, text=True, timeout=600)
    lines = [l for l in r.stdout.splitlines() if l.startswith("RESULT")]
    return " | ".join(lines) if lines else "NO-RESULT-LINE"


def verdict(res: str) -> bool:
    return res.strip() == PASS


results = []
for name, old, new, occ, tb, field, sparse, equiv in RTL_MUTANTS:
    if SRC.count(old) <= occ:
        raise SystemExit(f"anchor count for {name}: {SRC.count(old)}")
    f = os.path.join(WORK, "m.v")
    open(f, "w").write(replace_nth(SRC, old, new, occ))
    res = run_tb(f, tb, field, sparse, os.path.join(VEC, f"vec_{tb}_{field}.hex"), "m")
    results.append((name, equiv, verdict(res), res))

# corrupted vector files, unmodified RTL
orig = os.path.join(RTL, "ntt31.v")
base = open(os.path.join(VEC, "vec_bfly_koalabear.hex")).read().splitlines(True)
flip = base.copy()
fields = flip[1999].split()
fields[-1] = f"{int(fields[-1], 16) ^ 1:08x}"
flip[1999] = " ".join(fields) + "\n"
cases = {"one output bit flipped (line 2000)": flip, "truncated to 4095 lines": base[:4095],
         "malformed field (line 10)": base[:9] + ["zz" + base[9][2:]] + base[10:], "empty file": []}
for name, lines in cases.items():
    p = os.path.join(WORK, "v.hex")
    open(p, "w").write("".join(lines))
    res = run_tb(orig, "bfly", "koalabear", 1, p, "v")
    results.append((name, False, verdict(res), res))
res = run_tb(orig, "bfly", "koalabear", 1, os.path.join(WORK, "does-not-exist.hex"), "v")
results.append(("missing file", False, verdict(res), res))

# SPARSE parameter guard: wrong NPRIME, wrong K, K out of range must refuse to elaborate
for name, params in (("guard wrong NPRIME", ".P(32'h7f000001), .NPRIME(32'h7f000000), .SPARSE(1), .K(24)"),
                     ("guard wrong K", ".P(32'h7f000001), .NPRIME(32'h7effffff), .SPARSE(1), .K(25)"),
                     ("guard K=15 field", ".P(32'h7fff8001), .NPRIME(32'h7fff7fff), .SPARSE(1), .K(15)")):
    w = os.path.join(WORK, "g.v")
    open(w, "w").write("`default_nettype none\nmodule g(input wire [30:0] a, input wire [30:0] b, output wire [30:0] r);\n"
                       f"  mont_mul_comb #({params}) u(.a(a), .b(b), .r(r));\nendmodule\n")
    c = subprocess.run(IVERILOG + ["-s", "g", "-o", os.path.join(WORK, "g.vvp"), orig, w], capture_output=True,
                       text=True, timeout=300)
    refused = c.returncode != 0 and "SPEC_PARAMETER_CHECK_FAILED" in (c.stdout + c.stderr)
    results.append((name, False, not refused, f"rc={c.returncode} refused={refused}"))
# the guard must NOT fire for the two real fields
for name, params in (("guard KoalaBear accepted", ".P(32'h7f000001), .NPRIME(32'h7effffff), .SPARSE(1), .K(24)"),
                     ("guard BabyBear accepted", ".P(32'h78000001), .NPRIME(32'h77ffffff), .SPARSE(1), .K(27)")):
    w = os.path.join(WORK, "g.v")
    open(w, "w").write("`default_nettype none\nmodule g(input wire [30:0] a, input wire [30:0] b, output wire [30:0] r);\n"
                       f"  mont_mul_comb #({params}) u(.a(a), .b(b), .r(r));\nendmodule\n")
    c = subprocess.run(IVERILOG + ["-s", "g", "-o", os.path.join(WORK, "g.vvp"), orig, w], capture_output=True,
                       text=True, timeout=300)
    results.append((name, False, c.returncode != 0, f"rc={c.returncode}"))  # 'passes' (bad) if it fails to build

bad = 0
with open(os.path.join(OUT, "mut_rtl.txt"), "x") as fo:
    for name, equiv, passed, res in results:
        # passed == the check let this case through; for real mutants and bad inputs that is a hole
        status = ("SURVIVED(equivalent)" if passed else "KILLED(equivalent?)") if equiv else ("HOLE" if passed else "OK")
        if not equiv and passed:
            bad += 1
        line = f"{status:22s} {name}: {res}"
        print(line)
        fo.write(line + "\n")
    tail = f"MUT-SUMMARY cases={len(results)} non-equivalent-survivors={bad}"
    print(tail)
    fo.write(tail + "\n")
sys.exit(1 if bad else 0)
