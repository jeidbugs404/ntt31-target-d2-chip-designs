# SPEC-ntt31-pipe r1: 6-Cycle Pipelined Radix-2 Montgomery NTT Butterfly

## 1. Purpose
Upgrades `r1`'s single-cycle combinational `ntt_bfly_top` (100.6 MHz post-route on IHP 130 nm SG13G2) into a 6-cycle, 1-butterfly-per-cycle pipelined architecture (`ntt_bfly_pipe_top`) that preserves bit-for-bit mathematical equivalence to `SPEC-ntt31.md` across both STARK primes:
- **KoalaBear:** $P = 2^{31} - 2^{24} + 1 = \text{0x7f00\_0001}$, $K = 24$, $N' = P - 2 = \text{0x7eff\_ffff}$
- **BabyBear:** $P = 2^{31} - 2^{27} + 1 = \text{0x7800\_0001}$, $K = 27$, $N' = P - 2 = \text{0x77ff\_ffff}$

## 2. Interface (Pin-Compatible with `ntt_bfly_top`)
| Port | Dir | Width | Description |
|---|---|---:|---|
| `clk` | in | 1 | Rising-edge clock |
| `rst_n` | in | 1 | Active-low synchronous reset (clears all 6 register stages to 0) |
| `a`, `b`, `w` | in | 31 | Canonical field elements in $[0, P)$ |
| `mode` | in | 1 | `0`: Cooley-Tukey; `1`: Gentleman-Sande |
| `x`, `y` | out | 31 | Canonical butterfly outputs in $[0, P)$, 6 cycles after input capture |

## 3. Pipeline Stages (Latency = 6 Clock Cycles, II = 1)
- **Stage 0 (Input register):** captures `a, b, w, mode`.
- **Stage 1 (Pre-butterfly mod-P):** computes `d = (a - b) mod P`, `x_gs = (a + b) mod P`, and selects multiplier operand `m_op = mode ? d : b`.
- **Stage 2 (Partial products):** computes four parallel unsigned partial products of `w` (`15b || 16b`) and `m_op` (`15b || 16b`): `pp_ll` (32b), `pp_lh` (31b), `pp_hl` (31b), `pp_hh` (30b).
- **Stage 3 (Product assembly + REDC `m`):** sums partial products into exact 62-bit `t = w * m_op` (`mid = pp_lh + pp_hl < 2^32`, zero overflow) and computes `m = (t[31:0] * N') mod 2^32` (shift/add when `SPARSE=1`, general product when `SPARSE=0`).
- **Stage 4 (REDC `s` + canonical `q`):** computes `s = t + m * P` (`< 2^64`), `u = s[63:32]`, and canonical `q = (u >= P) ? (u - P) : u`.
- **Stage 5 (Output register, post-butterfly mod-P):** computes `x_ct = (a + q) mod P`, `y_ct = (a - q) mod P`, and registers `x = mode ? x_gs : x_ct`, `y = mode ? q : y_ct`.

## 4. Verification Requirements
1. Bit-exact RTL simulation against `r1`'s pinned 4,096-vector suites (`vec_bfly_koalabear.hex` and `vec_bfly_babybear.hex`, `SPARSE=1` and `SPARSE=0`) with reset-during-flight tests.
2. Planted RTL mutation suite (>= 6 distinct mutants + damaged vector) all caught (`FAIL`).
3. Z3 `QF_BV` proof that the 16x16/15x16/15x15 partial-product split + `mid` 32-bit sum + sparse REDC equals exact mathematical `(w * m_op * R^-1) mod P` with zero overflow across all $w, m_{\text{op}} \in [0, P)$.
4. Full IHP 130 nm SG13G2 ORFS flow (`finish`, `drc`, `lvs` via `sg13g2_lvs_realign.py`, non-vacuous `kepler-formal` LEC, Yosys/ABC `bmc3`+`dsec`, post-route gate-level sim + planted negative controls).
