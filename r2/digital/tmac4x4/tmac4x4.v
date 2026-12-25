// =============================================================================
// tmac4x4.v -- SPEC-tmac4x4 r1: 4x4 Signed INT8 Weight-Stationary Systolic
// Tensor-MAC Tile (16 PEs, INT8 x INT8 -> INT24 exact two's-complement MAC).
// Verilog-2005, synthesizable, no vendor primitives, no initial blocks.
// =============================================================================
`default_nettype none

// -----------------------------------------------------------------------------
// tmac_pe: single weight-stationary processing element.
//   When !rst_n:      clears w_q, a_q, p_q to 0.
//   When w_clear:     clears a_q, p_q to 0; if w_en, loads w_q <= w_in.
//   Otherwise:        registers a_q <= a_in and p_q <= p_in + a_in * w_q.
// -----------------------------------------------------------------------------
module tmac_pe (
    input  wire               clk,
    input  wire               rst_n,
    input  wire               w_clear,
    input  wire               w_en,
    input  wire signed [7:0]  w_in,
    input  wire signed [7:0]  a_in,
    input  wire signed [23:0] p_in,
    output wire signed [7:0]  a_out,
    output wire signed [23:0] p_out
);
    reg signed [7:0]  w_q;
    reg signed [7:0]  a_q;
    reg signed [23:0] p_q;

    // Exact signed 8x8 -> 16-bit product, explicitly sign-extended to 24 bits.
    wire signed [15:0] prod     = a_in * w_q;
    wire signed [23:0] prod_ext = {{8{prod[15]}}, prod};
    wire signed [23:0] p_next   = p_in + prod_ext;

    always @(posedge clk) begin
        if (!rst_n) begin
            w_q <= 8'sd0;
            a_q <= 8'sd0;
            p_q <= 24'sd0;
        end else if (w_clear) begin
            if (w_en) begin
                w_q <= w_in;
            end
            a_q <= 8'sd0;
            p_q <= 24'sd0;
        end else begin
            a_q <= a_in;
            p_q <= p_next;
        end
    end

    assign a_out = a_q;
    assign p_out = p_q;
endmodule

// -----------------------------------------------------------------------------
// tmac4x4_top: registered 4x4 weight-stationary systolic array top.
// Every top-level input is registered once (Stage 0) and every PE registers
// both activation (East) and partial sum (South), so 100% of arithmetic paths
// are strictly register-to-register.
// -----------------------------------------------------------------------------
module tmac4x4_top (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        w_load_en,
    input  wire [1:0]  w_row_sel,
    input  wire [31:0] w_in,
    input  wire [31:0] a_in,
    input  wire [95:0] p_in,
    output wire [95:0] p_out,
    output wire [31:0] a_out
);
    // Stage 0: input registers
    reg        w_load_en_q;
    reg [1:0]  w_row_sel_q;
    reg [31:0] w_in_q;
    reg [31:0] a_in_q;
    reg [95:0] p_in_q;

    always @(posedge clk) begin
        if (!rst_n) begin
            w_load_en_q <= 1'b0;
            w_row_sel_q <= 2'd0;
            w_in_q      <= 32'd0;
            a_in_q      <= 32'd0;
            p_in_q      <= 96'd0;
        end else begin
            w_load_en_q <= w_load_en;
            w_row_sel_q <= w_row_sel;
            w_in_q      <= w_in;
            a_in_q      <= a_in;
            p_in_q      <= p_in;
        end
    end

    // Inter-PE mesh wires: a_mesh[r][c] exits PE(r,c) East; p_mesh[r][c] exits South.
    wire signed [7:0]  a_mesh [0:3][0:3];
    wire signed [23:0] p_mesh [0:3][0:3];

    genvar r, c;
    generate
        for (r = 0; r < 4; r = r + 1) begin : g_row
            wire row_w_en = w_load_en_q && (w_row_sel_q == r[1:0]);
            for (c = 0; c < 4; c = c + 1) begin : g_col
                wire signed [7:0]  pe_w_in = $signed(w_in_q[8*c +: 8]);
                wire signed [7:0]  pe_a_in = (c == 0) ? $signed(a_in_q[8*r +: 8]) : a_mesh[r][c-1];
                wire signed [23:0] pe_p_in = (r == 0) ? $signed(p_in_q[24*c +: 24]) : p_mesh[r-1][c];

                tmac_pe u_pe (
                    .clk     (clk),
                    .rst_n   (rst_n),
                    .w_clear (w_load_en_q),
                    .w_en    (row_w_en),
                    .w_in    (pe_w_in),
                    .a_in    (pe_a_in),
                    .p_in    (pe_p_in),
                    .a_out   (a_mesh[r][c]),
                    .p_out   (p_mesh[r][c])
                );
            end
            assign a_out[8*r +: 8] = a_mesh[r][3];
        end

        for (c = 0; c < 4; c = c + 1) begin : g_pout
            assign p_out[24*c +: 24] = p_mesh[3][c];
        end
    endgenerate
endmodule
