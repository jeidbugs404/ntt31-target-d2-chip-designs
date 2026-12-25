#!/usr/bin/python3 -I
"""Z3 4.16.0 QF_BV formal proof for tmac_pe and 4-PE systolic column accumulation:
  1. Single PE exact mod-2^24 equivalence across all 2^40 states.
  2. 4-PE column exact mod-2^24 equivalence across all 2^88 states.
  3. Explicit signed 24-bit zero-overflow proof for 4-PE column when |p0| <= 2^22 (sext32(p_rtl) == p_math).
  4. Three planted-bug controls: PE zero-extend bug, 4-PE column dropped-tap bug, and |p0| <= 2^23-1 overflow violation.
"""
import subprocess
import time

import os
Z3 = os.environ.get("Z3_BIN", "z3")


def run_z3(smt: str) -> tuple[str, float]:
    t0 = time.perf_counter()
    p = subprocess.run([Z3, "-smt2", "-in"], input=smt, capture_output=True, text=True, timeout=60)
    dt = round(time.perf_counter() - t0, 3)
    assert p.returncode == 0, p.stderr
    return p.stdout.strip().splitlines()[-1], dt


def main() -> None:
    # 1. Exact PE two's-complement signed 8x8 -> 16 -> sign_ext 24 + 24 matches exact 32-bit signed arithmetic mod 2^24
    smt_pe = """(set-logic QF_BV)
(declare-const a (_ BitVec 8))
(declare-const w (_ BitVec 8))
(declare-const p (_ BitVec 24))
(define-fun a16 () (_ BitVec 16) ((_ sign_extend 8) a))
(define-fun w16 () (_ BitVec 16) ((_ sign_extend 8) w))
(define-fun prod16 () (_ BitVec 16) (bvmul a16 w16))
(define-fun prod24 () (_ BitVec 24) ((_ sign_extend 8) prod16))
(define-fun p_rtl () (_ BitVec 24) (bvadd p prod24))
(define-fun a32 () (_ BitVec 32) ((_ sign_extend 24) a))
(define-fun w32 () (_ BitVec 32) ((_ sign_extend 24) w))
(define-fun p32 () (_ BitVec 32) ((_ sign_extend 8) p))
(define-fun p_math () (_ BitVec 32) (bvadd p32 (bvmul a32 w32)))
(assert (not (= p_rtl ((_ extract 23 0) p_math))))
(check-sat)
"""
    r1, t1 = run_z3(smt_pe)
    assert r1 == "unsat", r1

    # 2. 4-PE column dot-product accumulation: exact mod-2^24 equivalence for ALL 2^88 inputs
    col_defs = """(set-logic QF_BV)
(declare-const a0 (_ BitVec 8)) (declare-const w0 (_ BitVec 8))
(declare-const a1 (_ BitVec 8)) (declare-const w1 (_ BitVec 8))
(declare-const a2 (_ BitVec 8)) (declare-const w2 (_ BitVec 8))
(declare-const a3 (_ BitVec 8)) (declare-const w3 (_ BitVec 8))
(declare-const p0 (_ BitVec 24))
(define-fun pe ((pin (_ BitVec 24)) (ai (_ BitVec 8)) (wi (_ BitVec 8))) (_ BitVec 24)
  (bvadd pin ((_ sign_extend 8) (bvmul ((_ sign_extend 8) ai) ((_ sign_extend 8) wi)))))
(define-fun p_rtl () (_ BitVec 24) (pe (pe (pe (pe p0 a0 w0) a1 w1) a2 w2) a3 w3))
(define-fun m32 ((ai (_ BitVec 8)) (wi (_ BitVec 8))) (_ BitVec 32)
  (bvmul ((_ sign_extend 24) ai) ((_ sign_extend 24) wi)))
(define-fun p0_32 () (_ BitVec 32) ((_ sign_extend 8) p0))
(define-fun p_math () (_ BitVec 32)
  (bvadd p0_32 (bvadd (m32 a0 w0) (bvadd (m32 a1 w1) (bvadd (m32 a2 w2) (m32 a3 w3))))))
"""
    smt_col = col_defs + "(assert (not (= p_rtl ((_ extract 23 0) p_math))))\n(check-sat)\n"
    r2, t2 = run_z3(smt_col)
    assert r2 == "unsat", r2

    # 3. Explicit signed 24-bit zero-overflow proof when |p0| <= 2^22 (-4,194,304 <= p0 <= +4,194,304):
    # proves p_math stays strictly in [-2^23, +2^23 - 1] AND sext32(p_rtl) == p_math (no wrap at any tap).
    smt_no_ovf = col_defs + """
(assert (bvsge p0_32 #xffc00000)) ; p0 >= -2^22
(assert (bvsle p0_32 #x00400000)) ; p0 <= +2^22
(assert (or
  (bvslt p_math #xff800000)       ; < -2^23
  (bvsgt p_math #x007fffff)       ; > +2^23 - 1
  (not (= ((_ sign_extend 8) p_rtl) p_math))
))
(check-sat)
"""
    r3, t3 = run_z3(smt_no_ovf)
    assert r3 == "unsat", r3

    # 4. Planted bug controls:
    # 4a. PE zero-extend instead of sign-extend prod16 -> must return SAT
    smt_bug_pe = smt_pe.replace("((_ sign_extend 8) prod16)", "((_ zero_extend 8) prod16)")
    rb1, tb1 = run_z3(smt_bug_pe)
    assert rb1 == "sat", rb1

    # 4b. 4-PE column wiring bug (PE 3 drops a3*w3) -> must return SAT
    smt_bug_col = smt_col.replace("(pe (pe (pe (pe p0 a0 w0) a1 w1) a2 w2) a3 w3)", "(pe (pe (pe p0 a0 w0) a1 w1) a2 w2)")
    rb2, tb2 = run_z3(smt_bug_col)
    assert rb2 == "sat", rb2

    # 4c. Relaxed p0 bound (|p0| <= 2^23 - 1) CAN overflow signed 24-bit -> must return SAT
    smt_bug_ovf = smt_no_ovf.replace("#x00400000", "#x007fffff")
    rb3, tb3 = run_z3(smt_bug_ovf)
    assert rb3 == "sat", rb3

    print(
        f"Z3-TMAC4X4 PASS pe_2p40={r1}({t1}s) col4_2p88={r2}({t2}s) col4_no_ovf_2p22={r3}({t3}s) "
        f"planted_bugs=zext:{rb1}({tb1}s),col_drop:{rb2}({tb2}s),ovf_bound:{rb3}({tb3}s)"
    )


if __name__ == "__main__":
    main()
