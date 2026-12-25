#!/usr/bin/python3 -I
"""Z3 4.16.0 formal proof of ntt31_pipe.v:
  1. Stage 2 & Stage 3 partial-product bit-width / zero-overflow bounds (QF_BV over all 31x31 inputs).
  2. Exact algebraic assembly identity t_asm == w * m (QF_NIA over all 31x31 inputs) + planted wrong-shift mutant.
  3. Stage 3 & Stage 4 sparse REDC equivalence (QF_BV for KoalaBear K=24 and BabyBear K=27 over all t < P^2):
     m_sparse == (t_lo * N') mod 2^32, s_sparse == t + m*P with zero 64-bit overflow, s[31:0] == 0,
     u = s >> 32 < 2*P, canonical q < P (implying q * 2^32 == t mod P), plus planted K+1 REDC bug control.
"""
import subprocess
import time

import os
Z3 = os.environ.get("Z3_BIN", "z3")


def run_z3(smt: str, timeout_s: int = 30) -> tuple[str, float]:
    t0 = time.perf_counter()
    p = subprocess.run([Z3, "-smt2", "-in"], input=smt, capture_output=True, text=True, timeout=timeout_s)
    dt = round(time.perf_counter() - t0, 3)
    assert p.returncode == 0, p.stderr
    return p.stdout.strip().splitlines()[0], dt


def prove_sparse_redc(name: str, p_val: int, nprime: int, k_shift: int) -> tuple[str, float, str, float]:
    p_hex = f"#x{p_val:016x}"
    np_hex = f"#x{nprime:08x}"
    k32 = f"#x{k_shift:08x}"
    k64 = f"#x{k_shift:016x}"
    k64_bad = f"#x{k_shift + 1:016x}"
    p2_hex = f"#x{p_val * p_val:016x}"
    two_p_hex = f"#x{2 * p_val:016x}"
    smt_tmpl = f"""(set-logic QF_BV)
(declare-const t (_ BitVec 64))
(assert (bvult t {p2_hex}))
(define-fun t_lo () (_ BitVec 32) ((_ extract 31 0) t))
(define-fun m_sparse () (_ BitVec 32)
  (bvsub (bvsub (bvshl t_lo #x0000001f) (bvshl t_lo {k32})) t_lo))
(define-fun m_gen () (_ BitVec 32) (bvmul t_lo {np_hex}))
(define-fun m64 () (_ BitVec 64) ((_ zero_extend 32) m_sparse))
(define-fun s_sparse () (_ BitVec 64)
  (bvadd (bvsub (bvadd t (bvshl m64 #x000000000000001f)) (bvshl m64 __K64__)) m64))
(define-fun mp64 () (_ BitVec 64) (bvmul m64 {p_hex}))
(define-fun s_gen () (_ BitVec 64) (bvadd t mp64))
; Check zero 64-bit unsigned overflow on t + m*P via 65-bit sum:
(define-fun s65 () (_ BitVec 65)
  (bvadd ((_ zero_extend 1) t) ((_ zero_extend 1) mp64)))
(define-fun u64 () (_ BitVec 64) ((_ zero_extend 32) ((_ extract 63 32) s_sparse)))
(define-fun q64 () (_ BitVec 64)
  (ite (bvuge u64 {p_hex}) (bvsub u64 {p_hex}) u64))
(assert (or
  (not (= m_sparse m_gen))
  (not (= s_sparse s_gen))
  (not (= ((_ extract 64 64) s65) #b0))
  (not (= ((_ extract 31 0) s_sparse) #x00000000))
  (bvuge u64 {two_p_hex})
  (bvuge q64 {p_hex})
))
(check-sat)
"""
    r_ok, dt_ok = run_z3(smt_tmpl.replace("__K64__", k64))
    assert r_ok == "unsat", (name, r_ok)
    r_bad, dt_bad = run_z3(smt_tmpl.replace("__K64__", k64_bad))
    assert r_bad == "sat", (name, r_bad)
    return r_ok, dt_ok, r_bad, dt_bad


def main() -> None:
    # 1. Exact bit-width / zero-overflow bounds of Stage 2 & Stage 3 partial-product assembly (all 31x31 inputs)
    smt_bounds = """(set-logic QF_BV)
(declare-const w_lo (_ BitVec 16))
(declare-const w_hi (_ BitVec 15))
(declare-const m_lo (_ BitVec 16))
(declare-const m_hi (_ BitVec 15))

(define-fun pp_ll () (_ BitVec 64) (bvmul ((_ zero_extend 48) w_lo) ((_ zero_extend 48) m_lo)))
(define-fun pp_lh () (_ BitVec 64) (bvmul ((_ zero_extend 48) w_lo) ((_ zero_extend 49) m_hi)))
(define-fun pp_hl () (_ BitVec 64) (bvmul ((_ zero_extend 49) w_hi) ((_ zero_extend 48) m_lo)))
(define-fun pp_hh () (_ BitVec 64) (bvmul ((_ zero_extend 49) w_hi) ((_ zero_extend 49) m_hi)))

(define-fun mid64 () (_ BitVec 64) (bvadd pp_lh pp_hl))
(define-fun t_asm () (_ BitVec 64) (bvadd (bvadd pp_ll (bvshl mid64 #x0000000000000010)) (bvshl pp_hh #x0000000000000020)))

(assert (or
  (bvuge pp_ll #x0000000100000000)
  (bvuge pp_lh #x0000000080000000)
  (bvuge pp_hl #x0000000080000000)
  (bvuge pp_hh #x0000000040000000)
  (bvuge mid64 #x0000000100000000)
  (bvuge t_asm #x4000000000000000)
))
(check-sat)
"""
    r_b, dt_b = run_z3(smt_bounds)
    assert r_b == "unsat", r_b

    # 2. Exact algebraic equality t_asm == w * m over all 31x31 inputs (QF_NIA) + planted wrong-shift control
    smt_alg_tmpl = """(set-logic QF_NIA)
(declare-const w_lo Int) (declare-const w_hi Int)
(declare-const m_lo Int) (declare-const m_hi Int)
(assert (and (<= 0 w_lo) (< w_lo 65536) (<= 0 w_hi) (< w_hi 32768)))
(assert (and (<= 0 m_lo) (< m_lo 65536) (<= 0 m_hi) (< m_hi 32768)))
(define-fun w () Int (+ w_lo (* 65536 w_hi)))
(define-fun m () Int (+ m_lo (* 65536 m_hi)))
(define-fun t_asm () Int (+ (* w_lo m_lo) (* __MID_SHIFT__ (+ (* w_lo m_hi) (* w_hi m_lo))) (* 4294967296 (* w_hi m_hi))))
(assert (not (= t_asm (* w m))))
(check-sat)
"""
    r_alg, dt_alg = run_z3(smt_alg_tmpl.replace("__MID_SHIFT__", "65536"))
    assert r_alg == "unsat", r_alg
    r_alg_bug, dt_alg_bug = run_z3(smt_alg_tmpl.replace("__MID_SHIFT__", "32768"))
    assert r_alg_bug == "sat", r_alg_bug

    # 3. Planted 32x32 mid_sum overflow control
    smt_bug = """(set-logic QF_BV)
(declare-const w_lo (_ BitVec 16))
(declare-const w_hi (_ BitVec 16))
(declare-const m_lo (_ BitVec 16))
(declare-const m_hi (_ BitVec 16))
(define-fun pp_lh () (_ BitVec 64) (bvmul ((_ zero_extend 48) w_lo) ((_ zero_extend 48) m_hi)))
(define-fun pp_hl () (_ BitVec 64) (bvmul ((_ zero_extend 48) w_hi) ((_ zero_extend 48) m_lo)))
(assert (bvuge (bvadd pp_lh pp_hl) #x0000000100000000))
(check-sat)
"""
    r_bug, dt_bug = run_z3(smt_bug)
    assert r_bug == "sat", r_bug

    # 4. Full Stage 3 & Stage 4 sparse REDC equivalence for KoalaBear (K=24) & BabyBear (K=27) + planted K+1 bug
    r_kb, dt_kb, r_kb_b, dt_kb_b = prove_sparse_redc("koalabear", 2130706433, 2130706431, 24)
    r_bb, dt_bb, r_bb_b, dt_bb_b = prove_sparse_redc("babybear", 2013265921, 2013265919, 27)

    print(
        f"Z3-NTT31-PIPE PASS bounds={r_b}({dt_b}s) alg_eq={r_alg}({dt_alg}s) "
        f"redc_kb={r_kb}({dt_kb}s) redc_bb={r_bb}({dt_bb}s) "
        f"planted_bugs=32x32:{r_bug}({dt_bug}s),shift:{r_alg_bug}({dt_alg_bug}s),kb_k1:{r_kb_b}({dt_kb_b}s),bb_k1:{r_bb_b}({dt_bb_b}s)"
    )


if __name__ == "__main__":
    main()
