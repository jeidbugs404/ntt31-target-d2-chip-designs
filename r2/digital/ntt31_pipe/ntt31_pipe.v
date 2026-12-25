// =============================================================================
// ntt31_pipe.v -- SPEC-ntt31-pipe r1: 6-Cycle Pipelined Radix-2 Montgomery
// NTT Butterfly over 31-bit STARK primes (KoalaBear K=24, BabyBear K=27).
// Throughput: 1 butterfly / cycle (II=1). Pin-compatible with ntt_bfly_top.
// Verilog-2005, synthesizable, no vendor primitives, no initial blocks.
// =============================================================================
`default_nettype none

module ntt_bfly_pipe_top #(
    parameter [31:0] P      = 32'h7f00_0001, // default: KoalaBear p
    parameter [31:0] NPRIME = 32'h7eff_ffff, // default: KoalaBear -p^-1 mod 2^32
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
    // SPARSE parameter validity guard (SPEC-ntt31 section 5)
    generate
        if (SPARSE == 1) begin : g_param_guard
            if ((K < 32'd16) || (K > 32'd30) ||
                (P != (32'h8000_0000 - (32'd1 << K) + 32'd1)) ||
                (NPRIME != (P - 32'd2))) begin
                SPEC_PARAMETER_CHECK_FAILED u_param_check (
                    .a (a),
                    .b (b),
                    .w (w)
                );
            end
        end
    endgenerate

    // -------------------------------------------------------------------------
    // Stage 0: Input capture registers
    // -------------------------------------------------------------------------
    reg [30:0] a_0;
    reg [30:0] b_0;
    reg [30:0] w_0;
    reg        mode_0;

    always @(posedge clk) begin
        if (!rst_n) begin
            a_0    <= 31'd0;
            b_0    <= 31'd0;
            w_0    <= 31'd0;
            mode_0 <= 1'b0;
        end else begin
            a_0    <= a;
            b_0    <= b;
            w_0    <= w;
            mode_0 <= mode;
        end
    end

    // -------------------------------------------------------------------------
    // Stage 1: Pre-butterfly mod-P sub/add & multiplier operand select
    // -------------------------------------------------------------------------
    wire [31:0] a0_32   = {1'b0, a_0};
    wire [31:0] b0_32   = {1'b0, b_0};
    wire [31:0] d_raw   = a0_32 - b0_32;
    wire [31:0] d_mod   = d_raw[31] ? (d_raw + P) : d_raw;
    wire [31:0] xgs_sum = a0_32 + b0_32;
    wire [31:0] xgs_mod = (xgs_sum >= P) ? (xgs_sum - P) : xgs_sum;
    wire [30:0] m_op_c  = mode_0 ? d_mod[30:0] : b_0;

    reg [30:0] w_1;
    reg [30:0] m_op_1;
    reg [30:0] a_1;
    reg [30:0] x_gs_1;
    reg        mode_1;

    always @(posedge clk) begin
        if (!rst_n) begin
            w_1    <= 31'd0;
            m_op_1 <= 31'd0;
            a_1    <= 31'd0;
            x_gs_1 <= 31'd0;
            mode_1 <= 1'b0;
        end else begin
            w_1    <= w_0;
            m_op_1 <= m_op_c;
            a_1    <= a_0;
            x_gs_1 <= xgs_mod[30:0];
            mode_1 <= mode_0;
        end
    end

    // -------------------------------------------------------------------------
    // Stage 2: Four parallel 16x16 / 16x15 / 15x15 unsigned partial products
    // -------------------------------------------------------------------------
    wire [15:0] w_lo = w_1[15:0];
    wire [14:0] w_hi = w_1[30:16];
    wire [15:0] m_lo = m_op_1[15:0];
    wire [14:0] m_hi = m_op_1[30:16];

    wire [31:0] pp_ll_c = {16'd0, w_lo} * {16'd0, m_lo};
    wire [30:0] pp_lh_c = {15'd0, w_lo} * {16'd0, m_hi};
    wire [30:0] pp_hl_c = {16'd0, w_hi} * {15'd0, m_lo};
    wire [29:0] pp_hh_c = {15'd0, w_hi} * {15'd0, m_hi};

    reg [31:0] pp_ll_2;
    reg [30:0] pp_lh_2;
    reg [30:0] pp_hl_2;
    reg [29:0] pp_hh_2;
    reg [30:0] a_2;
    reg [30:0] x_gs_2;
    reg        mode_2;

    always @(posedge clk) begin
        if (!rst_n) begin
            pp_ll_2 <= 32'd0;
            pp_lh_2 <= 31'd0;
            pp_hl_2 <= 31'd0;
            pp_hh_2 <= 30'd0;
            a_2     <= 31'd0;
            x_gs_2  <= 31'd0;
            mode_2  <= 1'b0;
        end else begin
            pp_ll_2 <= pp_ll_c;
            pp_lh_2 <= pp_lh_c;
            pp_hl_2 <= pp_hl_c;
            pp_hh_2 <= pp_hh_c;
            a_2     <= a_1;
            x_gs_2  <= x_gs_1;
            mode_2  <= mode_1;
        end
    end

    // -------------------------------------------------------------------------
    // Stage 3: Assemble exact 62-bit product t and REDC quotient m
    //   max(pp_lh_2 + pp_hl_2) = 2 * 65535 * 32767 = 4,294,770,690 < 2^32
    // -------------------------------------------------------------------------
    wire [31:0] mid_sum = {1'b0, pp_lh_2} + {1'b0, pp_hl_2};
    wire [63:0] t_full  = {32'd0, pp_ll_2} + {16'd0, mid_sum, 16'd0} + {2'd0, pp_hh_2, 32'd0};
    wire [31:0] t_lo_c  = t_full[31:0];
    wire [31:0] m_c;

    generate
        if (SPARSE == 1) begin : g_m_sparse
            wire [31:0] m_sh1 = t_lo_c << 31;
            wire [31:0] m_shK = t_lo_c << K;
            assign m_c = m_sh1 - m_shK - t_lo_c;
        end else begin : g_m_generic
            wire [63:0] m_prod = {32'd0, t_lo_c} * {32'd0, NPRIME};
            assign m_c = m_prod[31:0];
        end
    endgenerate

    reg [61:0] t_3;
    reg [31:0] m_3;
    reg [30:0] a_3;
    reg [30:0] x_gs_3;
    reg        mode_3;

    always @(posedge clk) begin
        if (!rst_n) begin
            t_3    <= 62'd0;
            m_3    <= 32'd0;
            a_3    <= 31'd0;
            x_gs_3 <= 31'd0;
            mode_3 <= 1'b0;
        end else begin
            t_3    <= t_full[61:0];
            m_3    <= m_c;
            a_3    <= a_2;
            x_gs_3 <= x_gs_2;
            mode_3 <= mode_2;
        end
    end

    // -------------------------------------------------------------------------
    // Stage 4: REDC s = t + m*P (< 2^64), divide by 2^32, canonicalize q < P
    // -------------------------------------------------------------------------
    wire [63:0] t3_64 = {2'd0, t_3};
    wire [63:0] m3_64 = {32'd0, m_3};
    wire [63:0] s_c;

    generate
        if (SPARSE == 1) begin : g_s_sparse
            wire [63:0] s_sh1 = m3_64 << 31;
            wire [63:0] s_shK = m3_64 << K;
            assign s_c = t3_64 + s_sh1 - s_shK + m3_64;
        end else begin : g_s_generic
            wire [63:0] mp = m3_64 * {32'd0, P};
            assign s_c = t3_64 + mp;
        end
    endgenerate

    wire [31:0] u_c = s_c[63:32];
    wire [31:0] q_c = (u_c >= P) ? (u_c - P) : u_c;

    reg [30:0] q_4;
    reg [30:0] a_4;
    reg [30:0] x_gs_4;
    reg        mode_4;

    always @(posedge clk) begin
        if (!rst_n) begin
            q_4    <= 31'd0;
            a_4    <= 31'd0;
            x_gs_4 <= 31'd0;
            mode_4 <= 1'b0;
        end else begin
            q_4    <= q_c[30:0];
            a_4    <= a_3;
            x_gs_4 <= x_gs_3;
            mode_4 <= mode_3;
        end
    end

    // -------------------------------------------------------------------------
    // Stage 5: Post-butterfly mod-P add/sub and output capture registers
    // -------------------------------------------------------------------------
    wire [31:0] a4_32   = {1'b0, a_4};
    wire [31:0] q4_32   = {1'b0, q_4};
    wire [31:0] xct_sum = a4_32 + q4_32;
    wire [31:0] xct_mod = (xct_sum >= P) ? (xct_sum - P) : xct_sum;
    wire [31:0] yct_raw = a4_32 - q4_32;
    wire [31:0] yct_mod = yct_raw[31] ? (yct_raw + P) : yct_raw;

    reg [30:0] x_q;
    reg [30:0] y_q;

    always @(posedge clk) begin
        if (!rst_n) begin
            x_q <= 31'd0;
            y_q <= 31'd0;
        end else begin
            x_q <= mode_4 ? x_gs_4 : xct_mod[30:0];
            y_q <= mode_4 ? q_4    : yct_mod[30:0];
        end
    end

    assign x = x_q;
    assign y = y_q;
endmodule
