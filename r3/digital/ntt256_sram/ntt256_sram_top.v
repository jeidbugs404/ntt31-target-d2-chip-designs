// ntt256_sram_top.v — Complete 256-point KoalaBear (P = 2^31 - 2^24 + 1) Forward/Inverse NTT Accelerator
// Uses 2x hardened IHP SG13G2 single-port SRAM macros (RM_IHPSG13_1P_256x64_c2_bm_bist) in Pease constant-geometry
// 64-bit pair-packed ping-pong mode (II=1, 0 stalls, 0 bank conflicts, 1,088 cycles per full 256-pt NTT/INTT)
// coupled to the 6-cycle II=1 pipelined butterfly core (ntt_bfly_pipe_top) and a single 128x31 Montgomery twiddle ROM.
`timescale 1ns/1ps

module ntt256_sram_top (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        start,
    input  wire        inv,
    output reg         busy,
    output reg         done,
    // Host port (active when busy == 0; loads natural-order input with automatic bit-reversal into Bank 0,
    // reads natural-order output from Bank 0 with 1-cycle latency)
    input  wire        host_we,
    input  wire        host_re,
    input  wire [7:0]  host_addr,
    input  wire [30:0] host_wdata,
    output reg  [30:0] host_rdata,
    output reg         host_rvalid
);
    localparam [30:0] P = 31'h7f00_0001;

    // -------------------------------------------------------------------------
    // Stage/cycle FSM: 8 Pease DIT stages x 136 cycles/stage = 1,088 cycles
    //   c = 0..127   : issue SRAM read addr = c from rd_bank
    //   c = 1..128   : SRAM A_DOUT valid -> feed ntt_bfly_pipe_top with twiddle(stage, c-1)
    //   c = 7..134   : butterfly output valid for k_out = c - 7 (0..127)
    //   c = 135      : flush final upper-half 64-bit word to wr_bank[127]; advance stage
    // -------------------------------------------------------------------------
    reg        inv_q;
    reg [2:0]  stage_q;
    reg [7:0]  cyc_q;

    wire       rd_is_b1 = stage_q[0]; // even stages read Bank 0 & write Bank 1; odd stages read Bank 1 & write Bank 0

    // Pease DIT twiddle index for read-issue index k = cyc_q[6:0]:
    //   idx = (k >> (7 - stage)) << (7 - stage) = k & mask(stage)
    reg [6:0]  stage_mask;
    always @(*) begin
        case (stage_q)
            3'd0: stage_mask = 7'b000_0000;
            3'd1: stage_mask = 7'b100_0000;
            3'd2: stage_mask = 7'b110_0000;
            3'd3: stage_mask = 7'b111_0000;
            3'd4: stage_mask = 7'b111_1000;
            3'd5: stage_mask = 7'b111_1100;
            3'd6: stage_mask = 7'b111_1110;
            3'd7: stage_mask = 7'b111_1111;
        endcase
    end

    wire [6:0] tw_idx_c    = cyc_q[6:0] & stage_mask;
    wire       tw_neg_c    = inv_q && (tw_idx_c != 7'd0);
    wire [6:0] tw_rom_ad_c = tw_neg_c ? (7'd0 - tw_idx_c) : tw_idx_c; // 128 - idx mod 128

    // Register ROM lookup 1 cycle to align with 1-cycle SRAM A_DOUT read latency
    reg [6:0]  tw_rom_ad_q;
    reg        tw_neg_q;
    wire [30:0] tw_rom_raw;
    ntt256_twiddle_rom u_tw_rom (
        .addr(tw_rom_ad_q),
        .dout(tw_rom_raw)
    );
    wire [30:0] tw_w_in = (tw_neg_q && (tw_rom_raw != 31'd0)) ? (P - tw_rom_raw) : tw_rom_raw;

    // -------------------------------------------------------------------------
    // Two hardened IHP SG13G2 256x64 single-port SRAM macros (Bank 0 & Bank 1)
    // -------------------------------------------------------------------------
    wire [63:0] b0_dout, b1_dout;

    // Host bit-reversal for Bank 0 write load
    wire [7:0]  host_bitrev = {
        host_addr[0], host_addr[1], host_addr[2], host_addr[3],
        host_addr[4], host_addr[5], host_addr[6], host_addr[7]
    };

    // Host read-lane pipeline (1-cycle SRAM read latency)
    reg         host_rvalid_d1;
    reg         host_rlane_d1;

    // Butterfly core (6-cycle II=1 pipelined KoalaBear CT/GS butterfly from r2)
    wire [63:0] rd_word = rd_is_b1 ? b1_dout : b0_dout;
    wire [30:0] bfly_a  = rd_word[30:0];
    wire [30:0] bfly_b  = rd_word[62:32];
    wire [30:0] bfly_x, bfly_y;

    ntt_bfly_pipe_top #(
        .P(31'h7f00_0001),
        .NPRIME(32'h7eff_ffff),
        .SPARSE(1),
        .K(24)
    ) u_bfly (
        .clk  (clk),
        .rst_n(rst_n),
        .mode (1'b0),    // Cooley-Tukey DIT (exact Pease DIT for both FWD and INV)
        .a    (bfly_a),
        .b    (bfly_b),
        .w    (tw_w_in),
        .x    (bfly_x),
        .y    (bfly_y)
    );

    // Multiplier-free exact div256_mod_P(v) for KoalaBear P = 2^31 - 2^24 + 1:
    //   256^-1 == -(2^23 - 2^16) mod P -> q - ((r<<23) - (r<<16)) (+ P if negative)
    function [30:0] div256_koalabear;
        input [30:0] v;
        reg signed [32:0] q_s, term_s, d_s, res_s;
        begin
            q_s    = {10'd0, v[30:8]};
            term_s = ({2'd0, v[7:0], 23'd0}) - ({9'd0, v[7:0], 16'd0});
            d_s    = q_s - term_s;
            res_s  = d_s[32] ? (d_s + 33'sd2130706433) : d_s;
            div256_koalabear = res_s[30:0];
        end
    endfunction

    wire        do_scale = inv_q && (stage_q == 3'd7);
    wire [30:0] out_x    = do_scale ? div256_koalabear(bfly_x) : bfly_x;
    wire [30:0] out_y    = do_scale ? div256_koalabear(bfly_y) : bfly_y;

    // -------------------------------------------------------------------------
    // Write packer (4 x 31-bit registers -> 1 full 64-bit SRAM write/cyc, 0 conflicts)
    // -------------------------------------------------------------------------
    reg [30:0]  x_hold_q, y_hold_q, y_prev_lo_q, y_prev_hi_q;

    wire        in_out_win = busy && (cyc_q >= 8'd7) && (cyc_q <= 8'd134);
    wire [6:0]  k_out      = cyc_q[6:0] - 7'd7; // valid when in_out_win (0..127)
    wire [5:0]  m_out      = k_out[6:1];        // 0..63
    wire        is_flush   = busy && (cyc_q == 8'd135);

    reg         wr_en_c;
    reg [7:0]   wr_addr_c;
    reg [63:0]  wr_data_c;

    always @(*) begin
        wr_en_c   = 1'b0;
        wr_addr_c = 8'd0;
        wr_data_c = 64'd0;
        if (is_flush) begin
            wr_en_c   = 1'b1;
            wr_addr_c = 8'd127;
            wr_data_c = {1'b0, y_prev_hi_q, 1'b0, y_prev_lo_q};
        end else if (in_out_win) begin
            if (k_out[0] == 1'b1) begin
                // Odd k_out = 2m+1: write lower-half pair {out_x, x_hold_q} to word m
                wr_en_c   = 1'b1;
                wr_addr_c = {2'b00, m_out};
                wr_data_c = {1'b0, out_x, 1'b0, x_hold_q};
            end else if (m_out != 6'd0) begin
                // Even k_out = 2m (m > 0): write prior upper-half pair {y_prev_hi, y_prev_lo} to word 64 + m - 1
                wr_en_c   = 1'b1;
                wr_addr_c = 8'd64 + {2'b00, (m_out - 6'd1)};
                wr_data_c = {1'b0, y_prev_hi_q, 1'b0, y_prev_lo_q};
            end
        end
    end

    // Read-issue control during compute
    wire        rd_en_c   = busy && (cyc_q < 8'd128);
    wire [7:0]  rd_addr_c = {1'b0, cyc_q[6:0]};

    // Bank 0 control mux (Compute read on even stages, Compute write on odd stages, Host when idle)
    reg         b0_men, b0_wen, b0_ren;
    reg [7:0]   b0_addr;
    reg [63:0]  b0_din, b0_bm;

    always @(*) begin
        b0_men  = 1'b0;
        b0_wen  = 1'b0;
        b0_ren  = 1'b0;
        b0_addr = 8'd0;
        b0_din  = 64'd0;
        b0_bm   = 64'hFFFF_FFFF_FFFF_FFFF;
        if (busy) begin
            if (!rd_is_b1) begin
                b0_men  = rd_en_c;
                b0_ren  = rd_en_c;
                b0_addr = rd_addr_c;
            end else begin
                b0_men  = wr_en_c;
                b0_wen  = wr_en_c;
                b0_addr = wr_addr_c;
                b0_din  = wr_data_c;
            end
        end else if (host_we) begin
            b0_men  = 1'b1;
            b0_wen  = 1'b1;
            b0_addr = {1'b0, host_bitrev[7:1]};
            b0_din  = host_bitrev[0] ? {1'b0, host_wdata, 32'd0} : {32'd0, 1'b0, host_wdata};
            b0_bm   = host_bitrev[0] ? 64'hFFFF_FFFF_0000_0000 : 64'h0000_0000_FFFF_FFFF;
        end else if (host_re) begin
            b0_men  = 1'b1;
            b0_ren  = 1'b1;
            b0_addr = {1'b0, host_addr[7:1]};
        end
    end

    // Bank 1 control mux (Compute write on even stages, Compute read on odd stages, Idle otherwise)
    reg         b1_men, b1_wen, b1_ren;
    reg [7:0]   b1_addr;
    reg [63:0]  b1_din;

    always @(*) begin
        b1_men  = 1'b0;
        b1_wen  = 1'b0;
        b1_ren  = 1'b0;
        b1_addr = 8'd0;
        b1_din  = 64'd0;
        if (busy) begin
            if (rd_is_b1) begin
                b1_men  = rd_en_c;
                b1_ren  = rd_en_c;
                b1_addr = rd_addr_c;
            end else begin
                b1_men  = wr_en_c;
                b1_wen  = wr_en_c;
                b1_addr = wr_addr_c;
                b1_din  = wr_data_c;
            end
        end
    end

    // Hardened IHP SG13G2 SRAM macro instantiations (A_DLY tied 1'b1 per IHP spec; BIST tied 0)
    RM_IHPSG13_1P_256x64_c2_bm_bist u_sram_bank0 (
        .A_CLK      (clk),
        .A_MEN      (b0_men),
        .A_WEN      (b0_wen),
        .A_REN      (b0_ren),
        .A_ADDR     (b0_addr),
        .A_DIN      (b0_din),
        .A_DLY      (1'b1),
        .A_DOUT     (b0_dout),
        .A_BM       (b0_bm),
        .A_BIST_CLK (1'b0),
        .A_BIST_EN  (1'b0),
        .A_BIST_MEN (1'b0),
        .A_BIST_WEN (1'b0),
        .A_BIST_REN (1'b0),
        .A_BIST_ADDR(8'd0),
        .A_BIST_DIN (64'd0),
        .A_BIST_BM  (64'd0)
    );

    RM_IHPSG13_1P_256x64_c2_bm_bist u_sram_bank1 (
        .A_CLK      (clk),
        .A_MEN      (b1_men),
        .A_WEN      (b1_wen),
        .A_REN      (b1_ren),
        .A_ADDR     (b1_addr),
        .A_DIN      (b1_din),
        .A_DLY      (1'b1),
        .A_DOUT     (b1_dout),
        .A_BM       (64'hFFFF_FFFF_FFFF_FFFF),
        .A_BIST_CLK (1'b0),
        .A_BIST_EN  (1'b0),
        .A_BIST_MEN (1'b0),
        .A_BIST_WEN (1'b0),
        .A_BIST_REN (1'b0),
        .A_BIST_ADDR(8'd0),
        .A_BIST_DIN (64'd0),
        .A_BIST_BM  (64'd0)
    );

    // Sequential control, packer registers, and host readback register
    always @(posedge clk) begin
        if (!rst_n) begin
            busy           <= 1'b0;
            done           <= 1'b0;
            inv_q          <= 1'b0;
            stage_q        <= 3'd0;
            cyc_q          <= 8'd0;
            tw_rom_ad_q    <= 7'd0;
            tw_neg_q       <= 1'b0;
            x_hold_q       <= 31'd0;
            y_hold_q       <= 31'd0;
            y_prev_lo_q    <= 31'd0;
            y_prev_hi_q    <= 31'd0;
            host_rvalid_d1 <= 1'b0;
            host_rlane_d1  <= 1'b0;
            host_rvalid    <= 1'b0;
            host_rdata     <= 31'd0;
        end else begin
            done <= 1'b0;

            // Host 1-cycle SRAM read -> registered output (total 2 cycles from host_re to host_rdata/host_rvalid)
            host_rvalid_d1 <= (!busy && !host_we && host_re);
            host_rlane_d1  <= host_addr[0];
            host_rvalid    <= host_rvalid_d1;
            if (host_rvalid_d1) begin
                host_rdata <= host_rlane_d1 ? b0_dout[62:32] : b0_dout[30:0];
            end

            if (!busy) begin
                if (start) begin
                    busy    <= 1'b1;
                    inv_q   <= inv;
                    stage_q <= 3'd0;
                    cyc_q   <= 8'd0;
                end
            end else begin
                // Delay twiddle lookup by 1 cycle to align with SRAM A_DOUT
                tw_rom_ad_q <= tw_rom_ad_c;
                tw_neg_q    <= tw_neg_c;

                // Update write-packer holding registers
                if (in_out_win) begin
                    if (k_out[0] == 1'b0) begin
                        x_hold_q <= out_x;
                        y_hold_q <= out_y;
                    end else begin
                        y_prev_lo_q <= y_hold_q;
                        y_prev_hi_q <= out_y;
                    end
                end

                // Advance cycle / stage
                if (cyc_q == 8'd135) begin
                    cyc_q <= 8'd0;
                    if (stage_q == 3'd7) begin
                        busy <= 1'b0;
                        done <= 1'b1;
                    end else begin
                        stage_q <= stage_q + 3'd1;
                    end
                end else begin
                    cyc_q <= cyc_q + 8'd1;
                end
            end
        end
    end
endmodule
