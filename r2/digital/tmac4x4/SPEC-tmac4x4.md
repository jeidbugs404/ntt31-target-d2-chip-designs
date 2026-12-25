# SPEC-tmac4x4 r1: 4x4 Signed INT8 Weight-Stationary Systolic Tensor-MAC Tile

## 1. Purpose
`tmac4x4_top` is a 4x4 weight-stationary systolic tensor-arithmetic tile computing 16 signed
INT8 x INT8 -> INT24 multiply-accumulate operations per clock cycle (32 OPs/cycle). It is
designed as an open, synthesizable Verilog-2005 block (zero vendor primitives, zero `initial`
blocks) portable across open 130 nm standard-cell processes (`ihp-sg13g2` and `sky130hd`),
with all arithmetic paths strictly register-to-register.

## 2. Interface (`tmac4x4_top`)
| Port | Dir | Width | Meaning |
|---|---|---|---|
| `clk` | in | 1 | Rising-edge clock |
| `rst_n` | in | 1 | Active-low synchronous reset (clears all registers on `posedge clk`) |
| `w_load_en` | in | 1 | When 1 (after input reg), loads `w_in` into row `w_row_sel` and clears all PE `a_q`/`p_q` |
| `w_row_sel` | in | 2 | Target weight row `r` in `{0, 1, 2, 3}` when `w_load_en == 1` |
| `w_in` | in | 32 | Packed 4x signed INT8 weights for row `r`: column `c` at `w_in[8*c +: 8]` |
| `a_in` | in | 32 | Packed 4x signed INT8 activations entering West edge: row `r` at `a_in[8*r +: 8]` |
| `p_in` | in | 96 | Packed 4x signed INT24 partial sums entering North edge: col `c` at `p_in[24*c +: 24]` |
| `p_out` | out | 96 | Packed 4x signed INT24 partial sums exiting South edge (row 3 PE `p_q` registers) |
| `a_out` | out | 32 | Packed 4x signed INT8 activations exiting East edge (col 3 PE `a_q` registers) |

## 3. Cycle-Exact Semantics
1. **Input register stage (Stage 0):** On `posedge clk`, if `!rst_n`, `w_load_en_q`, `w_row_sel_q`,
   `w_in_q`, `a_in_q`, `p_in_q` all clear to `0`. Otherwise they sample the top-level inputs.
2. **4x4 PE array (`r in 0..3`, `c in 0..3`):** Each PE `(r, c)` holds three registers:
   `w_q` (signed 8-bit), `a_q` (signed 8-bit), `p_q` (signed 24-bit).
   - Activation input `a_west(r, c)`: `a_in_q[8*r +: 8]` if `c == 0`, else `a_q(r, c-1)`.
   - Partial-sum input `p_north(r, c)`: `p_in_q[24*c +: 24]` if `r == 0`, else `p_q(r-1, c)`.
   - On `posedge clk`:
     - If `!rst_n`: `w_q <= 0`, `a_q <= 0`, `p_q <= 0`.
     - Else if `w_load_en_q`:
       - If `w_row_sel_q == r`: `w_q <= w_in_q[8*c +: 8]` (other rows hold `w_q`).
       - All PEs clear `a_q <= 0`, `p_q <= 0` so no stale pipeline state leaks across weight reloads.
     - Else (`!w_load_en_q`):
       - `a_q <= a_west(r, c)`
       - `p_q <= (p_north(r, c) + sign_ext_24(signed8(a_west(r, c)) * signed8(w_q))) mod 2^24`
         (exact two's-complement 24-bit wrapping addition; no signed 24-bit overflow for up to 127 worst-case cascaded tiles = 508 MACs, since 127 * 4 * 128^2 = 8,323,072 < 2^23).
3. **Outputs:**
   - `p_out[24*c +: 24] = p_q(3, c)` for `c in 0..3`.
   - `a_out[8*r +: 8] = a_q(r, 3)` for `r in 0..3`.

## 4. Matrix Multiplication Schedule (`C = A * W + P0`)
Load weights `W[r][c]` over 4 cycles (`w_load_en=1`, `w_row_sel=0..3`). Then with `w_load_en=0`,
feed skewed activations `a_in[r]` at cycle `t_0 + r + k` (`A[k][r]`) and skewed initial partial sums
`p_in[c]` at cycle `t_0 + c + k` (`P0[k][c]`). Because of the 1-cycle input register + 4 PE stages,
output column `c` emits `C[k][c] = P0[k][c] + sum_{r=0..3} A[k][r] * W[r][c]` at cycle `t_0 + 5 + c + k`.
