`timescale 1ns/1ps
module tb_ntt256_sram;
    reg         clk = 1'b0;
    reg         rst_n = 1'b0;
    reg         start = 1'b0;
    reg         inv = 1'b0;
    wire        busy, done;
    reg         host_we = 1'b0;
    reg         host_re = 1'b0;
    reg  [7:0]  host_addr = 8'd0;
    reg  [30:0] host_wdata = 31'd0;
    wire [30:0] host_rdata;
    wire        host_rvalid;

    always #5 clk = ~clk;

    ntt256_sram_top dut (
        .clk(clk), .rst_n(rst_n), .start(start), .inv(inv),
        .busy(busy), .done(done),
        .host_we(host_we), .host_re(host_re),
        .host_addr(host_addr), .host_wdata(host_wdata),
        .host_rdata(host_rdata), .host_rvalid(host_rvalid)
    );

    // 4 full 256-pt suites x (1 inv_flag + 256 in + 256 exp) = 4 * 513 = 2052 words
    reg [31:0] vecs [0:2051];
    integer suite, i, base, cyc_cnt, mismatches, total_checked;

    initial begin
        $readmemh(`VEC_PATH, vecs);
        mismatches = 0;
        total_checked = 0;
        rst_n = 1'b0;
        repeat (4) @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        for (suite = 0; suite < 4; suite = suite + 1) begin
            base = suite * 513;
            // Load 256 elements into Bank 0 (automatic bit-reversal inside DUT)
            for (i = 0; i < 256; i = i + 1) begin
                @(negedge clk);
                host_we    = 1'b1;
                host_re    = 1'b0;
                host_addr  = i[7:0];
                host_wdata = vecs[base + 1 + i][30:0];
            end
            @(negedge clk);
            host_we = 1'b0;
            inv     = vecs[base][0];
            start   = 1'b1;
            @(negedge clk);
            start   = 1'b0;

            cyc_cnt = 0;
            while (!done && cyc_cnt < 2000) begin
                @(posedge clk);
                cyc_cnt = cyc_cnt + 1;
            end
            if (!done) begin
                $display("TIMEOUT suite=%0d cyc=%0d", suite, cyc_cnt);
                $fatal(1);
            end
            if (cyc_cnt != 1089) begin
                // 1 cycle to register busy=1 + 1088 compute cycles = 1089 posedges to done=1
                $display("INFO suite=%0d inv=%0d cycles=%0d", suite, vecs[base][0], cyc_cnt);
            end

            // Read back all 256 elements in natural order and compare against golden reference
            for (i = 0; i < 256; i = i + 1) begin
                @(negedge clk);
                host_re   = 1'b1;
                host_addr = i[7:0];
                @(negedge clk);
                host_re   = 1'b0;
                @(posedge clk);
                #1;
                if (!host_rvalid || host_rdata !== vecs[base + 257 + i][30:0]) begin
                    if (mismatches < 10)
                        $display("MISMATCH suite=%0d idx=%0d rvalid=%b got=%08x exp=%08x",
                                 suite, i, host_rvalid, host_rdata, vecs[base + 257 + i][30:0]);
                    mismatches = mismatches + 1;
                end
                total_checked = total_checked + 1;
            end
        end

        if (mismatches == 0) begin
            $display("TB-NTT256-SRAM PASS suites=4 elements=%0d mismatches=0 cycles_per_ntt=%0d", total_checked, cyc_cnt);
            $finish;
        end else begin
            $display("TB-NTT256-SRAM FAIL suites=4 elements=%0d mismatches=%0d", total_checked, mismatches);
            $fatal(1);
        end
    end
endmodule
