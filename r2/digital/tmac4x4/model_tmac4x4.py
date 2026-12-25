#!/usr/bin/python3 -I
"""Independent cycle-accurate reference model & deterministic test-vector generator for SPEC-tmac4x4 r1.

Written strictly from SPEC-tmac4x4.md (pure Python stdlib). Generates deterministic vectors covering:
  - reset & idle cycles
  - exact skewed 4x4 matrix multiplications C = A @ W + P0 (corner values -128, 127, 0, -1, 1; identity;
    negative extremes -128*-128=+16384; mixed signs; non-zero P0 cascade)
  - mid-stream weight reload (verifying pipeline clear on w_load_en)
  - mid-stream synchronous reset
  - 2,048 pseudo-random streaming cycles (fixed seed)
Also includes a model self-test verifying exact matrix equality C == A @ W + P0 AND a model-mutant check.

Usage:
  model_tmac4x4.py --self-test
  model_tmac4x4.py --gen OUT_VEC.txt
"""
from __future__ import annotations

import argparse
import hashlib
import random
import sys
from typing import List, Tuple


def s8(x: int) -> int:
    x &= 0xFF
    return x - 256 if x >= 128 else x


def u8(x: int) -> int:
    return x & 0xFF


def s24(x: int) -> int:
    x &= 0xFFFFFF
    return x - 0x1000000 if x >= 0x800000 else x


def u24(x: int) -> int:
    return x & 0xFFFFFF


def pack4_s8(vals: List[int]) -> int:
    assert len(vals) == 4
    out = 0
    for i, v in enumerate(vals):
        out |= u8(v) << (8 * i)
    return out


def pack4_s24(vals: List[int]) -> int:
    assert len(vals) == 4
    out = 0
    for i, v in enumerate(vals):
        out |= u24(v) << (24 * i)
    return out


class Tmac4x4Model:
    def __init__(self, bug: str | None = None) -> None:
        self.bug = bug
        self.reset_state()

    def reset_state(self) -> None:
        self.w_load_en_q = 0
        self.w_row_sel_q = 0
        self.w_in_q = [0, 0, 0, 0]
        self.a_in_q = [0, 0, 0, 0]
        self.p_in_q = [0, 0, 0, 0]
        self.w = [[0] * 4 for _ in range(4)]
        self.a = [[0] * 4 for _ in range(4)]
        self.p = [[0] * 4 for _ in range(4)]

    def outputs(self) -> Tuple[List[int], List[int]]:
        p_out = [self.p[3][c] for c in range(4)]
        a_out = [self.a[r][3] for r in range(4)]
        return p_out, a_out

    def step(self, rst_n: int, w_load_en: int, w_row_sel: int, w_in: List[int], a_in: List[int], p_in: List[int]) -> Tuple[List[int], List[int]]:
        if rst_n == 0:
            self.reset_state()
            return self.outputs()

        # Snapshot current registered state for synchronous posedge update
        wl_q = self.w_load_en_q
        wr_q = self.w_row_sel_q
        wi_q = list(self.w_in_q)
        ai_q = list(self.a_in_q)
        pi_q = list(self.p_in_q)
        old_w = [list(row) for row in self.w]
        old_a = [list(row) for row in self.a]
        old_p = [list(row) for row in self.p]

        # Stage 0 registers sample top inputs
        self.w_load_en_q = w_load_en & 1
        self.w_row_sel_q = w_row_sel & 3
        self.w_in_q = [s8(x) for x in w_in]
        self.a_in_q = [s8(x) for x in a_in]
        self.p_in_q = [s24(x) for x in p_in]

        # PE updates driven by Stage 0 registers + previous PE registers
        for r in range(4):
            for c in range(4):
                if wl_q:
                    if wr_q == r:
                        self.w[r][c] = wi_q[c]
                    self.a[r][c] = 0
                    self.p[r][c] = 0
                else:
                    aw = ai_q[r] if c == 0 else old_a[r][c - 1]
                    pn = pi_q[c] if r == 0 else old_p[r - 1][c]
                    wv = old_w[r][c]
                    if self.bug == "unsigned_mul":
                        prod = u8(aw) * u8(wv)
                    elif self.bug == "drop_pin":
                        prod = aw * wv
                        pn = 0
                    else:
                        prod = aw * wv
                    self.a[r][c] = aw
                    self.p[r][c] = s24(pn + prod)
        return self.outputs()


def run_matmul_check(W: List[List[int]], A: List[List[int]], P0: List[List[int]], bug: str | None = None) -> List[List[int]]:
    """Run an exact skewed Kx4 * 4x4 + Kx4 matrix multiplication through Tmac4x4Model."""
    K = len(A)
    m = Tmac4x4Model(bug=bug)
    m.step(0, 0, 0, [0] * 4, [0] * 4, [0] * 4)
    # Load 4 weight rows (note: 1 extra cycle for Stage 0 -> PE commit)
    for r in range(4):
        m.step(1, 1, r, W[r], [0] * 4, [0] * 4)
    # Stream skewed activations & P0 for K + 10 cycles
    # Input presented at stream step t (0-indexed) arrives at Stage 0 on step t+1,
    # enters PE(0,c) on step t+2, exits PE(3,c) on step t+5 -> so C[k][c] appears at step t = k + c + 4!
    # Wait: let's track exact cycle index carefully:
    # Step 0: feed row 0 of A[0] (r=0, k=0) and P0[0][0] (c=0, k=0).
    # At end of step 0: Stage 0 holds A[0][0], P0[0][0]; PE(3,0) still 0.
    # At end of step 1: PE(0,0) holds P0[0][0] + A[0][0]*W[0][0].
    # At end of step 2: PE(1,0) holds + A[0][1]*W[1][0].
    # At end of step 3: PE(2,0) holds + A[0][2]*W[2][0].
    # At end of step 4: PE(3,0) holds C[0][0]!!
    # Generally: C[k][c] is on p_out[c] after stream step t = k + c + 4 (i.e., 5 clock edges after input presentation!).
    # Wait: at end of step 0 after w_load_en=1 for r=3, Stage 0 STILL holds w_load_en_q=1 for r=3!
    # So on stream step 0 (w_load_en=0), PE row 3 loads W[3] and clears a,p, while Stage 0 captures stream step 0 inputs!
    # Then on stream step 1, Stage 0 has w_load_en_q=0 and stream step 0 inputs enter PE(0,0)!
    # So C[k][c] is on p_out[c] right after stream step t = k + c + 4!
    C = [[0] * 4 for _ in range(K)]
    total_t = K + 9
    for t in range(total_t):
        a_vec = [0] * 4
        p_vec = [0] * 4
        for r in range(4):
            k = t - r
            if 0 <= k < K:
                a_vec[r] = A[k][r]
        for c in range(4):
            k = t - c
            if 0 <= k < K:
                p_vec[c] = P0[k][c]
        p_out, _ = m.step(1, 0, 0, [0] * 4, a_vec, p_vec)
        for c in range(4):
            k_out = t - c - 4
            if 0 <= k_out < K:
                C[k_out][c] = p_out[c]
    return C


def exact_matmul(A: List[List[int]], W: List[List[int]], P0: List[List[int]]) -> List[List[int]]:
    K = len(A)
    return [
        [s24(P0[k][c] + sum(s8(A[k][r]) * s8(W[r][c]) for r in range(4))) for c in range(4)]
        for k in range(K)
    ]


def generate_stream(seed: int = 20261225) -> List[Tuple[int, int, int, int, int, int, int, int]]:
    """Return list of (rst_n, w_load_en, w_row_sel, w_in_u32, a_in_u32, p_in_u96, exp_p_out_u96, exp_a_out_u32)."""
    rng = random.Random(seed)
    m = Tmac4x4Model()
    rows: List[Tuple[int, int, int, int, int, int, int, int]] = []

    def emit(rst_n: int, w_load_en: int, w_row_sel: int, w_in: List[int], a_in: List[int], p_in: List[int]) -> None:
        p_out, a_out = m.step(rst_n, w_load_en, w_row_sel, w_in, a_in, p_in)
        rows.append((
            rst_n,
            w_load_en,
            w_row_sel,
            pack4_s8(w_in),
            pack4_s8(a_in),
            pack4_s24(p_in),
            pack4_s24(p_out),
            pack4_s8(a_out),
        ))

    # 1. Reset cycles
    for _ in range(3):
        emit(0, 0, 0, [0] * 4, [0] * 4, [0] * 4)

    # 2. Corner-case matrix multiplications: extremes (-128, 127), identity, negative cascade, non-zero P0
    corner_Ws = [
        [[-128, 127, -1, 1], [127, -128, 1, -1], [-128, -128, 127, 127], [0, 1, -1, -128]],
        [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]],
        [[rng.randint(-128, 127) for _ in range(4)] for _ in range(4)],
    ]
    for idx, W in enumerate(corner_Ws):
        for r in range(4):
            emit(1, 1, r, W[r], [rng.randint(-128, 127) for _ in range(4)], [rng.randint(-100000, 100000) for _ in range(4)])
        K = 8
        A = [[-128, 127, -128, 127] if k == 0 else [127, -128, 1, -1] if k == 1 else [rng.randint(-128, 127) for _ in range(4)] for k in range(K)]
        P0 = [[0x7FFFFF if (k == 0 and c == 0) else -0x800000 if (k == 0 and c == 1) else rng.randint(-500000, 500000) for c in range(4)] for k in range(K)]
        for t in range(K + 8):
            av = [A[t - r][r] if 0 <= t - r < K else 0 for r in range(4)]
            pv = [P0[t - c][c] if 0 <= t - c < K else 0 for c in range(4)]
            emit(1, 0, 0, [0] * 4, av, pv)
        if idx == 1:
            # Mid-stream reset check
            emit(0, 0, 0, [0] * 4, [12, 34, -56, 78], [1, 2, 3, 4])
            emit(0, 0, 0, [0] * 4, [0] * 4, [0] * 4)

    # 3. 2,048 random streaming cycles with occasional weight reloads and resets
    for cyc in range(2048):
        if cyc % 256 == 0:
            for r in range(4):
                emit(1, 1, r, [rng.randint(-128, 127) for _ in range(4)], [0] * 4, [0] * 4)
        elif cyc == 1000:
            emit(0, 0, 0, [0] * 4, [0] * 4, [0] * 4)
        else:
            emit(
                1,
                0,
                rng.randint(0, 3),
                [rng.randint(-128, 127) for _ in range(4)],
                [rng.randint(-128, 127) for _ in range(4)],
                [rng.randint(-0x800000, 0x7FFFFF) for _ in range(4)],
            )
    return rows


def self_test() -> None:
    rng = random.Random(42)
    for trial in range(10):
        W = [[-128, 127, -1, 0], [127, -128, 1, -128], [-128, -128, 127, 127], [1, -1, 0, 127]] if trial == 0 else [
            [rng.randint(-128, 127) for _ in range(4)] for _ in range(4)
        ]
        A = [[rng.randint(-128, 127) for _ in range(4)] for _ in range(6)]
        P0 = [[rng.randint(-0x700000, 0x700000) for _ in range(4)] for _ in range(6)]
        exp = exact_matmul(A, W, P0)
        got = run_matmul_check(W, A, P0)
        assert got == exp, (trial, got, exp)
        # Planted model-bug controls must fail!
        for b in ("unsigned_mul", "drop_pin"):
            bad = run_matmul_check(W, A, P0, bug=b)
            if trial == 0:
                assert bad != exp, f"model mutant {b} unexpectedly matched!"
    print("MODEL-SELFTEST PASS trials=10 model_mutants_killed=2/2")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--gen", default="")
    args = ap.parse_args()
    if args.self_test:
        self_test()
    if args.gen:
        rows = generate_stream()
        lines = [f"{r} {wl} {wr} {wi:08x} {ai:08x} {pi:024x} {po:024x} {ao:08x}\n" for (r, wl, wr, wi, ai, pi, po, ao) in rows]
        txt = "".join(lines)
        with open(args.gen, "w", encoding="utf-8") as fh:
            fh.write(txt)
        h = hashlib.sha256(txt.encode("utf-8")).hexdigest()
        print(f"VECTORS-GEN cycles={len(rows)} sha256={h} path={args.gen}")


if __name__ == "__main__":
    main()
