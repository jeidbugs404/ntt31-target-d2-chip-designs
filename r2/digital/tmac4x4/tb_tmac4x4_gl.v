// =============================================================================
// tb_tmac4x4_gl.v -- Post-route gate-level testbench for tmac4x4_top.
// Applies 2 synchronous power-on reset edges (rst_n=0) before streaming all
// 2,137 vector cycles to clear 4-state X-pessimism through synthesized
// synchronous-reset combinational cones on libraries without async-reset DFFs
// (e.g., sky130_fd_sc_hd__dfxtp_1), matching r1's tb_bfly_top.v convention.
// =============================================================================
`timescale 1ns/1ps
`default_nettype none

module tb_tmac4x4_gl;
    reg         clk;
    reg         rst_n;
    reg         w_load_en;
    reg  [1:0]  w_row_sel;
    reg  [31:0] w_in;
    reg  [31:0] a_in;
    reg  [95:0] p_in;
    wire [95:0] p_out;
    wire [31:0] a_out;

    tmac4x4_top dut (
        .clk       (clk),
        .rst_n     (rst_n),
        .w_load_en (w_load_en),
        .w_row_sel (w_row_sel),
        .w_in      (w_in),
        .a_in      (a_in),
        .p_in      (p_in),
        .p_out     (p_out),
        .a_out     (a_out)
    );

    integer fd, rc, cyc, errs;
    reg         v_rst_n, v_w_load_en;
    reg  [1:0]  v_w_row_sel;
    reg  [31:0] v_w_in, v_a_in, exp_a_out;
    reg  [95:0] v_p_in, exp_p_out;
    reg [1023:0] vec_file;

    initial begin
        clk = 1'b0;
        rst_n = 1'b0;
        w_load_en = 1'b0;
        w_row_sel = 2'd0;
        w_in = 32'd0;
        a_in = 32'd0;
        p_in = 96'd0;
        cyc = 0;
        errs = 0;

        if (!$value$plusargs("VEC=%s", vec_file)) begin
            $display("ERROR: missing +VEC=<path>");
            $finish_and_return(2);
        end
        fd = $fopen(vec_file, "r");
        if (fd == 0) begin
            $display("ERROR: cannot open %0s", vec_file);
            $finish_and_return(2);
        end

        // 2 synchronous power-on reset edges to clear initial 4-state X-pessimism
        repeat (2) begin
            #5 clk = 1'b1;
            #5 clk = 1'b0;
        end

        while (!$feof(fd)) begin
            rc = $fscanf(fd, "%d %d %d %h %h %h %h %h\n",
                         v_rst_n, v_w_load_en, v_w_row_sel, v_w_in, v_a_in, v_p_in, exp_p_out, exp_a_out);
            if (rc == 8) begin
                rst_n     = v_rst_n;
                w_load_en = v_w_load_en;
                w_row_sel = v_w_row_sel;
                w_in      = v_w_in;
                a_in      = v_a_in;
                p_in      = v_p_in;
                #5 clk = 1'b1;
                #5 clk = 1'b0;
                if (p_out !== exp_p_out || a_out !== exp_a_out) begin
                    if (errs < 10) begin
                        $display("MISMATCH cyc=%0d p_out=%024x exp=%024x a_out=%08x exp=%08x",
                                 cyc, p_out, exp_p_out, a_out, exp_a_out);
                    end
                    errs = errs + 1;
                end
                cyc = cyc + 1;
            end
        end
        $fclose(fd);
        if (cyc == 0) begin
            $display("ERROR: 0 cycles read");
            $finish_and_return(2);
        end
        if (errs == 0) begin
            $display("TB-TMAC4X4 PASS cycles=%0d mismatches=0", cyc);
            $finish_and_return(0);
        end else begin
            $display("TB-TMAC4X4 FAIL cycles=%0d mismatches=%0d", cyc, errs);
            $finish_and_return(1);
        end
    end
endmodule
