#!/usr/bin/env python3
"""Mutation check for ntt31_model.py selftest: each mutant must make --selftest exit non-zero (or is equivalent).

The unmodified model is first run through the same command as the mutants and must pass, so a mutant counts as
killed only by a failing selftest, never by an interpreter that cannot start. Children run with this interpreter and
-B, plus -I when this script itself runs isolated (python3 -I), since some packaged interpreters need their
environment. Ends with MODEL-MUT-SUMMARY and exits 1 when the control fails or a non-equivalent mutant survives."""
import os, subprocess, sys, tempfile
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ntt31_model.py")
PY = [sys.executable] + (["-I"] if sys.flags.isolated else []) + ["-B"]
MUT = [
    ("sparse m sign", "m = ((t_lo << 31) - (t_lo << k) - t_lo) & M32", "m = ((t_lo << 31) - (t_lo << k) + t_lo) & M32"),
    ("final subtract strict (equivalent: u == p unreachable)", "return u - p if u >= p else u\n\n\ndef mont_mul_sparse", "return u - p if u > p else u\n\n\ndef mont_mul_sparse"),
    ("ct y operand order", "return (a + prod) % p, (a - prod) % p", "return (a + prod) % p, (prod - a) % p"),
    ("gs x no reduction", "return (a + b) % p, mont_mul(w, (a - b) % p, p, nprime)", "return (a + b), mont_mul(w, (a - b) % p, p, nprime)"),
    ("gs y operand swap", "return (a + b) % p, mont_mul(w, (a - b) % p, p, nprime)", "return (a + b) % p, mont_mul(w, (b - a) % p, p, nprime)"),
    ("sparse s shift k off by one", "s = (t + (m << 31) - (m << k) + m) & M64", "s = (t + (m << 31) - (m << (k + 1)) + m) & M64"),
    ("generic skip final subtract", "return u - p if u >= p else u\n\n\ndef mont_mul_sparse", "return u\n\n\ndef mont_mul_sparse"),
]
src = open(SRC).read()
res = []
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "control.py")
    open(p, "w").write(src)
    r = subprocess.run(PY + [p, "--selftest"], capture_output=True, text=True, timeout=300)
    control_ok = r.returncode == 0 and "SELFTEST PASS" in r.stdout
    print(f"{'CONTROL-OK  ' if control_ok else 'CONTROL-FAIL'} rc={r.returncode} unmodified model, same command")
    for name, old, new in MUT:
        if src.count(old) != 1:
            print(f"BADMUTANT {name}: anchor count {src.count(old)}"); sys.exit(2)
        p = os.path.join(d, "m.py")
        open(p, "w").write(src.replace(old, new))
        r = subprocess.run(PY + [p, "--selftest"], capture_output=True, text=True, timeout=300)
        killed = r.returncode != 0
        res.append((name, killed))
        print(f"{'KILLED ' if killed else 'SURVIVED'} rc={r.returncode} {name}")
holes = [n for n, k in res if not k and "(equivalent" not in n]
print(f"MODEL-MUT-SUMMARY control={'ok' if control_ok else 'FAIL'} mutants={len(res)} "
      f"killed={sum(k for _, k in res)} non-equivalent-survivors={len(holes)}")
sys.exit(0 if control_ok and not holes else 1)
