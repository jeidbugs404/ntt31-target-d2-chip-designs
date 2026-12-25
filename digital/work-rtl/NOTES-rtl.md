# NOTES-rtl.md — RTL deliverables for SPEC-ntt31 r1, section 5

Directory: `flow-r1/work-rtl/`. Written from `SPEC-ntt31.md` alone
(sha256 b350bf399047f7ebeb68c6b6cf62d472096190e7071e5ef52a8e42032d2aee2c);
no other file was read. Verilog-2005 throughout; `default_nettype none` in
every file; no vendor primitives; no `initial` blocks in the synthesizable
modules (initial blocks appear only in the four testbenches).

## Files

- `ntt31.v` — `mont_mul_comb`, `ntt_bfly_comb`, `mont_mul_top`, `ntt_bfly_top`.
- `tb_mul.v`, `tb_bfly.v` — combinational-DUT testbenches.
- `tb_mul_top.v`, `tb_bfly_top.v` — registered-top testbenches.

## mont_mul_comb

Implements r = a*b*R^-1 mod P (R = 2^32) by REDC exactly as section 2, in two
elaboration-time-selected forms. GENERIC (`SPARSE=0`): t = a*b computed as an
explicit 64-bit product (`{33'b0,a} * {33'b0,b}`, exact since t < 2^62);
m = (t_lo*NPRIME) mod 2^32 as an explicit 64-bit product whose low 32 bits are
selected explicitly; s = t + m*P as an explicit 64-bit product plus 64-bit
sum (m*P < 2^63, so s < 2^64 and the wrapping arithmetic is exact); u = s>>32
(< 2P < 2^32); r = u-P if u >= P else u, giving a canonical [0,P) result for
canonical inputs. SPARSE (`SPARSE=1`): the same t; m = ((t_lo<<31) -
(t_lo<<K) - t_lo) mod 2^32 with every term an explicit 32-bit unsigned wire
(wrapping is the required mod-2^32 reduction); s = (t + (m<<31) - (m<<K) + m)
mod 2^64 with m zero-extended to 64 bits before the shifts (the true s lies in
[0,2^64), so the 64-bit result is exact); the same u/conditional-subtract
finalisation. No `*` operator is used on the REDC constants in SPARSE (only
the data product a*b uses `*` in both forms). The SPARSE elaboration check is
a generate-time `if` that instantiates the undefined module
`SPEC_PARAMETER_CHECK_FAILED` unless P == 2^31-2^K+1, 16 <= K <= 30 and
NPRIME == P-2, exactly the mechanism the spec proposes; the check exists only
in the SPARSE==1 generate branch, so GENERIC never fails elaboration. Ports,
parameter names and order are as in section 5.

## ntt_bfly_comb

Implements section 3 with exactly one `mont_mul_comb` instance (`u_mul`).
The shared multiplier's second operand is `b` when mode=0 and `sub(a,b)` when
mode=1 (a canonical 31-bit wire). mode=0: x = add(a,q), y = sub(a,q) with
q = mul(w,b); mode=1: x = add(a,b), y = q with q = mul(w, sub(a,b)). All
modular add/sub are canonical: a 32-bit sum of two canonical values is < 2^32
and < 2P, so one conditional subtract of P yields [0,P); a 32-bit difference
wraps (bit31 set) exactly when negative, and one add of P (mod 2^32) yields
P-(b-a) = (a-b) mod P in [1,P-1]. This relies only on 2^30 < P < 2^31, which
holds for both fields (and for the whole GENERIC parameter range the spec
states).

## mont_mul_top

Physical-design top: `mont_mul_comb` with two register stages — stage 1
registers inputs a,b; stage 2 registers the multiplier result — giving 2-cycle
latency from input pins to output pins with a new operation accepted every
cycle. `rst_n` is an active-low SYNCHRONOUS reset: inside `always @(posedge
clk)`, `if (!rst_n)` clears every register (a_q, b_q, r_q) on each posedge
while low. No combinational path bypasses a register stage. Same parameters
as `mont_mul_comb`, plus clk and rst_n.

## ntt_bfly_top

Same structure for the butterfly: stage 1 registers a, b, w and mode;
`ntt_bfly_comb`; stage 2 registers x and y. 2-cycle latency, one operation
per cycle, synchronous active-low reset clearing a_q, b_q, w_q, mode_q, x_q,
y_q. Same parameters plus clk and rst_n.

## Testbenches (all four)

- Field by compile-time define: `FIELD_KOALABEAR` (P=0x7f000001,
  NPRIME=0x7effffff, K=24) or `FIELD_BABYBEAR` (P=0x78000001,
  NPRIME=0x77ffffff, K=27). If neither is defined the TB still elaborates
  (dummy but valid KoalaBear parameters) and the single main initial block
  prints one `TB-ERROR` line and `$finish`s without any RESULT/PASS line.
- SPARSE via the compile-time `SPARSE_SEL` macro, default 1 (`ifndef` guard),
  overridable with `-DSPARSE_SEL=0`; it is passed straight to the DUT's
  `.SPARSE(...)`.
- Vector file from `+VEC=<path>` via `$value$plusargs` into a 1024-bit reg
  (standard Icarus `%s` idiom), opened with `$fopen`. Missing plusarg or
  unopenable file prints an error line plus one `RESULT FAIL vectors=0
  mismatches=0` line.
- Vectors are counted only when `$fscanf` fully reads a line (3 hex items for
  mul, 6 for bfly); a missing, short or malformed file therefore gives
  n < 4096 and FAIL, never PASS. No reliance on a trailing newline (no `\n`
  in the scan format).
- Every output bit is compared with `!==` (catches x/z too); one line per
  mismatching output; the run ends with exactly one
  `RESULT <PASS|FAIL> vectors=<n> mismatches=<k>` line, PASS only when
  n=4096 and k=0, then `$finish`.
- Comb TBs: no clock; inputs applied, `#1`, compare. Top TBs: 10 ns clock;
  rst_n held low over 3 posedges then released at a negedge; per vector,
  stimulus applied just after a negedge, two posedges awaited (stage 1 +
  stage 2 = the 2-cycle latency), sample `#1` later. Serialised one vector
  per iteration.

## Expected iverilog command lines (parent)

Run from the directory holding `ntt31.v` and the four vector files (names per
section 4; any path works via +VEC). Template:

    iverilog -g2005 -Wall -D<FIELD> -DSPARSE_SEL=<0|1> -o <bin> <tb>.v ntt31.v
    vvp <bin> +VEC=<vecfile>

The 16 required runs (4 TBs x 2 fields x 2 SPARSE):

    # KoalaBear, SPARSE=1
    iverilog -g2005 -Wall -DFIELD_KOALABEAR -DSPARSE_SEL=1 -o tb_mul_kb_s1    ntt31.v tb_mul.v       && vvp tb_mul_kb_s1    +VEC=vec_mul_koalabear.hex
    iverilog -g2005 -Wall -DFIELD_KOALABEAR -DSPARSE_SEL=1 -o tb_bfly_kb_s1   ntt31.v tb_bfly.v      && vvp tb_bfly_kb_s1   +VEC=vec_bfly_koalabear.hex
    iverilog -g2005 -Wall -DFIELD_KOALABEAR -DSPARSE_SEL=1 -o tb_multop_kb_s1 ntt31.v tb_mul_top.v   && vvp tb_multop_kb_s1 +VEC=vec_mul_koalabear.hex
    iverilog -g2005 -Wall -DFIELD_KOALABEAR -DSPARSE_SEL=1 -o tb_bflytop_kb_s1 ntt31.v tb_bfly_top.v && vvp tb_bflytop_kb_s1 +VEC=vec_bfly_koalabear.hex
    # KoalaBear, SPARSE=0 (GENERIC)
    iverilog -g2005 -Wall -DFIELD_KOALABEAR -DSPARSE_SEL=0 -o tb_mul_kb_s0    ntt31.v tb_mul.v       && vvp tb_mul_kb_s0    +VEC=vec_mul_koalabear.hex
    iverilog -g2005 -Wall -DFIELD_KOALABEAR -DSPARSE_SEL=0 -o tb_bfly_kb_s0   ntt31.v tb_bfly.v      && vvp tb_bfly_kb_s0   +VEC=vec_bfly_koalabear.hex
    iverilog -g2005 -Wall -DFIELD_KOALABEAR -DSPARSE_SEL=0 -o tb_multop_kb_s0 ntt31.v tb_mul_top.v   && vvp tb_multop_kb_s0 +VEC=vec_mul_koalabear.hex
    iverilog -g2005 -Wall -DFIELD_KOALABEAR -DSPARSE_SEL=0 -o tb_bflytop_kb_s0 ntt31.v tb_bfly_top.v && vvp tb_bflytop_kb_s0 +VEC=vec_bfly_koalabear.hex
    # BabyBear, SPARSE=1
    iverilog -g2005 -Wall -DFIELD_BABYBEAR -DSPARSE_SEL=1 -o tb_mul_bb_s1    ntt31.v tb_mul.v       && vvp tb_mul_bb_s1    +VEC=vec_mul_babybear.hex
    iverilog -g2005 -Wall -DFIELD_BABYBEAR -DSPARSE_SEL=1 -o tb_bfly_bb_s1   ntt31.v tb_bfly.v      && vvp tb_bfly_bb_s1   +VEC=vec_bfly_babybear.hex
    iverilog -g2005 -Wall -DFIELD_BABYBEAR -DSPARSE_SEL=1 -o tb_multop_bb_s1 ntt31.v tb_mul_top.v   && vvp tb_multop_bb_s1 +VEC=vec_mul_babybear.hex
    iverilog -g2005 -Wall -DFIELD_BABYBEAR -DSPARSE_SEL=1 -o tb_bflytop_bb_s1 ntt31.v tb_bfly_top.v && vvp tb_bflytop_bb_s1 +VEC=vec_bfly_babybear.hex
    # BabyBear, SPARSE=0 (GENERIC)
    iverilog -g2005 -Wall -DFIELD_BABYBEAR -DSPARSE_SEL=0 -o tb_mul_bb_s0    ntt31.v tb_mul.v       && vvp tb_mul_bb_s0    +VEC=vec_mul_babybear.hex
    iverilog -g2005 -Wall -DFIELD_BABYBEAR -DSPARSE_SEL=0 -o tb_bfly_bb_s0   ntt31.v tb_bfly.v      && vvp tb_bfly_bb_s0   +VEC=vec_bfly_babybear.hex
    iverilog -g2005 -Wall -DFIELD_BABYBEAR -DSPARSE_SEL=0 -o tb_multop_bb_s0 ntt31.v tb_mul_top.v   && vvp tb_multop_bb_s0 +VEC=vec_mul_babybear.hex
    iverilog -g2005 -Wall -DFIELD_BABYBEAR -DSPARSE_SEL=0 -o tb_bflytop_bb_s0 ntt31.v tb_bfly_top.v && vvp tb_bflytop_bb_s0 +VEC=vec_bfly_babybear.hex

`-DSPARSE_SEL=1` is redundant (built-in default) but harmless; omit it for
the default-SPARSE runs if preferred. Each run must print exactly one
`RESULT PASS vectors=4096 mismatches=0` line.

Yosys acceptance (unmodified ntt31.v):

    yosys -p "read_verilog ntt31.v; hierarchy -top mont_mul_top"
    yosys -p "read_verilog ntt31.v; hierarchy -top ntt_bfly_top"

Optional negative check of the SPARSE parameter guard (must FAIL elaboration,
naming SPEC_PARAMETER_CHECK_FAILED):

    printf 'module w;\nmont_mul_comb #(.P(32'"'"'h78000001), .NPRIME(32'"'"'h7effffff), .SPARSE(1), .K(24)) u ();\nendmodule\n' > w.v
    iverilog -g2005 -o /dev/null ntt31.v w.v

## Assumptions

1. P/NPRIME parameter defaults: section 5's signature shows `parameter
   [31:0] P, parameter [31:0] NPRIME` with no defaults, but the acceptance
   criterion requires Yosys to accept `ntt31.v` unmodified with `mont_mul_top`
   and `ntt_bfly_top` as tops, and a top-level parameter without a default
   cannot elaborate standalone. Defaults were therefore added, set to the
   KoalaBear constants (consistent with the spec's own `K = 24` default). All
   testbench instantiations override every parameter by name, so behaviour is
   unchanged; the SPARSE guard still rejects wrong parameters.
2. K is kept untyped (`parameter K = 24`) per the spec signature. It is used
   only as a shift amount and inside the constant SPARSE check; no signed
   arithmetic is performed on it, and the check's comparisons use 32-bit
   unsigned literals, so an out-of-range K (including negative) still fails
   the check.
3. Canonical add/sub correctness relies on 2^30 < P < 2^31 (true for both
   fields and for the entire GENERIC range the spec allows).
4. Icarus 12 `$fscanf` returns a value != 3/6 at EOF (0 or -1); the loop test
   handles either. `%h` parses the spec's 8-digit lowercase hex.
5. Vector-file contents (corner block, RNG seed/generator) are the model
   author's responsibility per section 4; the TBs apply every line they can
   read and count it.
6. No simulator, synthesiser or third-party program was run on this host
   (write-only deliverable per the task rules); correctness rests on the
   width/semantics analysis in NOTES and the parent's compile+run.

## Spec ambiguities and how they were resolved

1. P/NPRIME defaults (assumption 1 above): literal signature vs standalone
   top elaboration — resolved in favour of the acceptance criterion; flagged
   here because it deviates from the printed signature.
2. The spec allows SPARSE for K up to 30, which would imply
   p = 2^31-2^30+1 > 2^31 and hence 31-bit ports too narrow for canonical
   values. The guard accepts 16 <= K <= 30 literally as written; both shipped
   fields use K=24/27. Flagged, not "fixed".
3. "s = ... mod 2^64" (SPARSE) and the exactness argument for GENERIC: both
   implemented as explicit-width wrapping 64-bit arithmetic; the true values
   lie in [0, 2^64) so wrapping is exact, as the spec states.
4. The butterfly's note that mul(w,...) argument order is irrelevant: the
   shared instance is wired `.a(w)`, `.b(second_operand)` per section 3's
   explicit statement about the second operand.
5. Mismatch counting in tb_bfly: one line and one increment per mismatching
   output (x and y counted separately); the spec only requires "one line per
   mismatch" and k=0 for PASS.

## Open points

- None blocking. Items to watch at integration: (a) assumption 1 (parameter
  defaults added — if the parent's Yosys run proves defaults unnecessary it
  may be reverted to the literal signature without any other change);
  (b) the vector files must exist at the +VEC paths the parent chooses;
  (c) first real `iverilog -g2005 -Wall` run may surface cosmetic warnings
  only — any warning that changes behaviour would be a genuine defect to fix.
