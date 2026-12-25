// =============================================================================
// ntt31.v -- SPEC-ntt31 r1 (flow-r1) section 5 hardware deliverables.
// Montgomery multiplier (GENERIC + SPARSE REDC) and radix-2 NTT butterfly
// over the 31-bit STARK primes BabyBear (K=27, p=0x78000001) and KoalaBear
// (K=24, p=0x7f000001).  Verilog-2005, synthesizable, no vendor primitives,
// no initial blocks in these modules.
// =============================================================================
`default_nettype none

// -----------------------------------------------------------------------------
// mont_mul_comb: r = a * b * R^-1 mod P with R = 2^32, computed by REDC
// (SPEC section 2).
//   SPARSE=1: both constant products replaced by shifts/adds; elaboration
//             fails unless P == 2^31 - 2^K + 1, 16 <= K <= 30 and
//             NPRIME == P - 2.
//   SPARSE=0: GENERIC, general products for (t mod 2^32)*NPRIME and m*P.
//   For canonical inputs a, b in [0, P) the output r is canonical in [0, P).
// -----------------------------------------------------------------------------
module mont_mul_comb #(
    parameter [31:0] P      = 32'h7f00_0001, // default: KoalaBear p
    parameter [31:0] NPRIME = 32'h7eff_ffff, // default: KoalaBear -p^-1 mod 2^32
    parameter SPARSE = 1,
    parameter K      = 24
) (
    input  wire [30:0] a,
    input  wire [30:0] b,
    output wire [30:0] r
);
    generate
        if (SPARSE == 1) begin : g_sparse
            // --- SPARSE parameter validity (SPEC section 5): refuse to
            // elaborate on wrong P/NPRIME/K by instantiating an undefined
            // module name, per the example given in the spec.
            if ((K < 32'd16) || (K > 32'd30) ||
                (P != (32'h8000_0000 - (32'd1 << K) + 32'd1)) ||
                (NPRIME != (P - 32'd2))) begin
                SPEC_PARAMETER_CHECK_FAILED u_param_check (
                    .a (a),
                    .b (b),
                    .r (r)
                );
            end

            // t = a * b (< 2^62).  Both operands are explicitly zero-extended
            // to 64 bits so the product is exact and nothing is implicitly
            // sized or truncated.
            wire [63:0] t = {33'b0, a} * {33'b0, b};
            wire [31:0] t_lo = t[31:0];

            // m = ((t_lo << 31) - (t_lo << K) - t_lo) mod 2^32, using
            // NPRIME = 2^31 - 2^K - 1.  Every term is a 32-bit unsigned
            // wire, so all intermediate arithmetic wraps mod 2^32 exactly as
            // the formula requires.
            wire [31:0] m_sh1 = t_lo << 31;
            wire [31:0] m_shK = t_lo << K;
            wire [31:0] m     = m_sh1 - m_shK - t_lo;

            // s = (t + (m << 31) - (m << K) + m) mod 2^64, using
            // P = 2^31 - 2^K + 1.  m is zero-extended to 64 bits before the
            // shifts; the true value of s lies in [0, 2^64), so the wrapping
            // 64-bit arithmetic reproduces it exactly.
            wire [63:0] m64   = {32'b0, m};
            wire [63:0] s_sh1 = m64 << 31;
            wire [63:0] s_shK = m64 << K;
            wire [63:0] s     = t + s_sh1 - s_shK + m64;

            // u = s / 2^32 (exact, u < 2P < 2^32); one conditional subtract
            // canonicalises into [0, P).  All terms are 32-bit unsigned and
            // P < 2^31, so u - P never borrows in the taken branch.
            wire [31:0] u   = s[63:32];
            wire [31:0] r32 = (u >= P) ? (u - P) : u;
            assign r = r32[30:0];
        end else begin : g_generic
            // t = a * b (< 2^62), explicit 64-bit product.
            wire [63:0] t = {33'b0, a} * {33'b0, b};
            wire [31:0] t_lo = t[31:0];

            // m = (t_lo * NPRIME) mod 2^32: explicit 64-bit product, low half
            // selected explicitly (no context-dependent truncation).
            wire [63:0] m_full = {32'b0, t_lo} * {32'b0, NPRIME};
            wire [31:0] m      = m_full[31:0];

            // s = t + m*P: explicit 64-bit product (m*P < 2^63); the sum is
            // exact and < 2^64.
            wire [63:0] mp = {32'b0, m} * {32'b0, P};
            wire [63:0] s  = t + mp;

            // u = s / 2^32 (exact, u < 2P < 2^32); one conditional subtract.
            wire [31:0] u   = s[63:32];
            wire [31:0] r32 = (u >= P) ? (u - P) : u;
            assign r = r32[30:0];
        end
    endgenerate
endmodule

// -----------------------------------------------------------------------------
// ntt_bfly_comb: radix-2 butterfly (SPEC section 3) with exactly ONE shared
// mont_mul_comb instance.
//   mode 0 (Cooley-Tukey):      x = add(a, mul(w, b)), y = sub(a, mul(w, b))
//   mode 1 (Gentleman-Sande):   x = add(a, b),         y = mul(w, sub(a, b))
// add/sub are canonical mod-P: for canonical inputs the results lie in [0, P).
// -----------------------------------------------------------------------------
module ntt_bfly_comb #(
    parameter [31:0] P      = 32'h7f00_0001,
    parameter [31:0] NPRIME = 32'h7eff_ffff,
    parameter SPARSE = 1,
    parameter K      = 24
) (
    input  wire [30:0] a,
    input  wire [30:0] b,
    input  wire [30:0] w,
    input  wire        mode,
    output wire [30:0] x,
    output wire [30:0] y
);
    // 32-bit zero-extended views.  P < 2^31 (SPEC parameter range), so P
    // carries bit31 = 0 and can be used directly in 32-bit arithmetic.
    wire [31:0] a32 = {1'b0, a};
    wire [31:0] b32 = {1'b0, b};

    // d = sub(a, b) = (a - b) mod P, canonical.  a32 - b32 wraps (bit31 set)
    // iff a < b; adding P once (mod 2^32) then yields P - (b - a), which is
    // exactly (a - b) mod P and lies in [1, P-1].
    wire [31:0] d_raw = a32 - b32;
    wire [31:0] d32   = d_raw[31] ? (d_raw + P) : d_raw;

    // Shared multiplier: operand 2 is b for mode 0, sub(a, b) for mode 1.
    wire [30:0] m_op = mode ? d32[30:0] : b;
    wire [30:0] q;
    mont_mul_comb #(
        .P      (P),
        .NPRIME (NPRIME),
        .SPARSE (SPARSE),
        .K      (K)
    ) u_mul (
        .a (w),
        .b (m_op),
        .r (q)
    );

    // x: mode 0 -> add(a, q); mode 1 -> add(a, b).  Both operands are < P <
    // 2^31, so the 32-bit sum is < 2P and one conditional subtract
    // canonicalises it.
    wire [30:0] x_op  = mode ? b : q;
    wire [31:0] x_sum = a32 + {1'b0, x_op};
    wire [31:0] x32   = (x_sum >= P) ? (x_sum - P) : x_sum;

    // y: mode 0 -> sub(a, q); mode 1 -> the multiplier output q itself.
    wire [31:0] y_raw = a32 - {1'b0, q};
    wire [31:0] y32   = y_raw[31] ? (y_raw + P) : y_raw;

    assign x = x32[30:0];
    assign y = mode ? q : y32[30:0];
endmodule

// -----------------------------------------------------------------------------
// mont_mul_top: registered mont_mul_comb (physical-design top).  Every input
// is registered once, every output once: 2-cycle latency from input pins to
// output pins, a new operation accepted every cycle.  rst_n is an active-low
// SYNCHRONOUS reset clearing all registers at each posedge while low.
// -----------------------------------------------------------------------------
module mont_mul_top #(
    parameter [31:0] P      = 32'h7f00_0001,
    parameter [31:0] NPRIME = 32'h7eff_ffff,
    parameter SPARSE = 1,
    parameter K      = 24
) (
    input  wire        clk,
    input  wire        rst_n,
    input  wire [30:0] a,
    input  wire [30:0] b,
    output wire [30:0] r
);
    // Stage 1: input registers (cleared by rst_n).
    reg [30:0] a_q;
    reg [30:0] b_q;
    always @(posedge clk) begin
        if (!rst_n) begin
            a_q <= 31'd0;
            b_q <= 31'd0;
        end else begin
            a_q <= a;
            b_q <= b;
        end
    end

    wire [30:0] mul_r;
    mont_mul_comb #(
        .P      (P),
        .NPRIME (NPRIME),
        .SPARSE (SPARSE),
        .K      (K)
    ) u_mul (
        .a (a_q),
        .b (b_q),
        .r (mul_r)
    );

    // Stage 2: output register (cleared by rst_n).
    reg [30:0] r_q;
    always @(posedge clk) begin
        if (!rst_n) begin
            r_q <= 31'd0;
        end else begin
            r_q <= mul_r;
        end
    end

    assign r = r_q;
endmodule

// -----------------------------------------------------------------------------
// ntt_bfly_top: registered ntt_bfly_comb (physical-design top).  Every input
// (a, b, w, mode) registered once, every output (x, y) registered once:
// 2-cycle latency, new operation every cycle.  rst_n: active-low synchronous
// reset clearing all registers.
// -----------------------------------------------------------------------------
module ntt_bfly_top #(
    parameter [31:0] P      = 32'h7f00_0001,
    parameter [31:0] NPRIME = 32'h7eff_ffff,
    parameter SPARSE = 1,
    parameter K      = 24
) (
    input  wire        clk,
    input  wire        rst_n,
    input  wire [30:0] a,
    input  wire [30:0] b,
    input  wire [30:0] w,
    input  wire        mode,
    output wire [30:0] x,
    output wire [30:0] y
);
    // Stage 1: input registers (cleared by rst_n).
    reg [30:0] a_q;
    reg [30:0] b_q;
    reg [30:0] w_q;
    reg        mode_q;
    always @(posedge clk) begin
        if (!rst_n) begin
            a_q    <= 31'd0;
            b_q    <= 31'd0;
            w_q    <= 31'd0;
            mode_q <= 1'b0;
        end else begin
            a_q    <= a;
            b_q    <= b;
            w_q    <= w;
            mode_q <= mode;
        end
    end

    wire [30:0] x_c;
    wire [30:0] y_c;
    ntt_bfly_comb #(
        .P      (P),
        .NPRIME (NPRIME),
        .SPARSE (SPARSE),
        .K      (K)
    ) u_bfly (
        .a    (a_q),
        .b    (b_q),
        .w    (w_q),
        .mode (mode_q),
        .x    (x_c),
        .y    (y_c)
    );

    // Stage 2: output registers (cleared by rst_n).
    reg [30:0] x_q;
    reg [30:0] y_q;
    always @(posedge clk) begin
        if (!rst_n) begin
            x_q <= 31'd0;
            y_q <= 31'd0;
        end else begin
            x_q <= x_c;
            y_q <= y_c;
        end
    end

    assign x = x_q;
    assign y = y_q;
endmodule
