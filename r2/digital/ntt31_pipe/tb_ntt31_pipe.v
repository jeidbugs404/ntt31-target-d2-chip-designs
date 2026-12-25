// =============================================================================
// tb_ntt31_pipe.v -- Full-throughput (II=1, 6 in-flight) + mid-flight reset
// testbench for ntt_bfly_pipe_top (SPEC-ntt31-pipe r1).
// Uses exact pinned r1 vector files ("a b w mode x y" hex, 4096 rows).
// =============================================================================
`timescale 1ns/1ps
`default_nettype none

`ifndef SPARSE_SEL
  `define SPARSE_SEL 1
`endif

module tb_ntt31_pipe;

`ifdef FIELD_KOALABEAR
  localparam [31:0] P_FIELD      = 32'h7f00_0001;
  localparam [31:0] NPRIME_FIELD = 32'h7eff_ffff;
  localparam [31:0] K_FIELD      = 32'd24;
  localparam        FIELD_OK     = 1;
`elsif FIELD_BABYBEAR
  localparam [31:0] P_FIELD      = 32'h7800_0001;
  localparam [31:0] NPRIME_FIELD = 32'h77ff_ffff;
  localparam [31:0] K_FIELD      = 32'd27;
  localparam        FIELD_OK     = 1;
`else
  localparam [31:0] P_FIELD      = 32'h7f00_0001;
  localparam [31:0] NPRIME_FIELD = 32'h7eff_ffff;
  localparam [31:0] K_FIELD      = 32'd24;
  localparam        FIELD_OK     = 0;
`endif

  localparam integer LATENCY = 6;
  localparam integer MAX_VEC = 4096;

  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg         rst_n;
  reg  [30:0] a_r;
  reg  [30:0] b_r;
  reg  [30:0] w_r;
  reg         mode_r;
  wire [30:0] x_w;
  wire [30:0] y_w;

  ntt_bfly_pipe_top #(
      .P      (P_FIELD),
      .NPRIME (NPRIME_FIELD),
      .SPARSE (`SPARSE_SEL),
      .K      (K_FIELD)
  ) dut (
      .clk   (clk),
      .rst_n (rst_n),
      .a     (a_r),
      .b     (b_r),
      .w     (w_r),
      .mode  (mode_r),
      .x     (x_w),
      .y     (y_w)
  );

  reg [30:0] mem_a  [0:MAX_VEC-1];
  reg [30:0] mem_b  [0:MAX_VEC-1];
  reg [30:0] mem_w  [0:MAX_VEC-1];
  reg        mem_m  [0:MAX_VEC-1];
  reg [30:0] mem_ex [0:MAX_VEC-1];
  reg [30:0] mem_ey [0:MAX_VEC-1];

  integer fd, nvec, nmis, cyc, i;
  reg [1023:0] vecfile;
  reg [31:0] va, vb, vw, vm, vx, vy;

  initial begin : main
    if (FIELD_OK == 0) begin
      $display("TB-ERROR: define -DFIELD_KOALABEAR or -DFIELD_BABYBEAR");
      $finish_and_return(2);
    end
    if (!$value$plusargs("VEC=%s", vecfile)) begin
      $display("TB-ERROR: missing +VEC=<path>");
      $finish_and_return(2);
    end
    fd = $fopen(vecfile, "r");
    if (fd == 0) begin
      $display("TB-ERROR: cannot open +VEC");
      $finish_and_return(2);
    end

    nvec = 0;
    while ((nvec < MAX_VEC) && ($fscanf(fd, "%h %h %h %h %h %h", va, vb, vw, vm, vx, vy) == 6)) begin
      mem_a[nvec]  = va[30:0];
      mem_b[nvec]  = vb[30:0];
      mem_w[nvec]  = vw[30:0];
      mem_m[nvec]  = vm[0];
      mem_ex[nvec] = vx[30:0];
      mem_ey[nvec] = vy[30:0];
      nvec = nvec + 1;
    end
    $fclose(fd);

    // 1. Synchronous active-low reset check
    rst_n  = 1'b0;
    a_r    = 31'd0;
    b_r    = 31'd0;
    w_r    = 31'd0;
    mode_r = 1'b0;
    repeat (3) @(posedge clk);
    #1;
    nmis = 0;
    if ((x_w !== 31'd0) || (y_w !== 31'd0)) begin
      $display("MISMATCH reset x=%08h y=%08h", {1'b0, x_w}, {1'b0, y_w});
      nmis = nmis + 1;
    end

    // 2. Full-pipeline active reset test: fill ALL 6 stages with nonzero traffic so outputs
    //    (x_w, y_w) are nonzero, then pulse rst_n low for 1 cycle and confirm instant clear + flush.
    @(negedge clk);
    rst_n = 1'b1;
    for (i = 0; i < LATENCY + 2; i = i + 1) begin
      a_r    = 31'd12345 + i[30:0];
      b_r    = 31'd67890 + i[30:0];
      w_r    = 31'd11111 + i[30:0];
      mode_r = i[0];
      @(posedge clk);
      @(negedge clk);
    end
    if ((x_w === 31'd0) && (y_w === 31'd0)) begin
      $display("MISMATCH expected nonzero pipeline output before reset");
      nmis = nmis + 1;
    end
    rst_n = 1'b0;
    a_r = 31'd1; b_r = 31'd2; w_r = 31'd3; mode_r = 1'b0;
    @(posedge clk);
    #1;
    if ((x_w !== 31'd0) || (y_w !== 31'd0)) begin
      $display("MISMATCH midflight-reset x=%08h y=%08h", {1'b0, x_w}, {1'b0, y_w});
      nmis = nmis + 1;
    end
    a_r = 31'd0; b_r = 31'd0; w_r = 31'd0; mode_r = 1'b0;
    // Release reset and confirm all 6 flushed stages produce 0 while idle
    @(negedge clk);
    rst_n = 1'b1;
    for (i = 0; i < LATENCY; i = i + 1) begin
      @(posedge clk);
      #1;
      if ((x_w !== 31'd0) || (y_w !== 31'd0)) begin
        $display("MISMATCH post-flush stage=%0d x=%08h y=%08h", i, {1'b0, x_w}, {1'b0, y_w});
        nmis = nmis + 1;
      end
    end

    // 3. Full II=1 back-to-back streaming of all 4096 vectors (6 in-flight simultaneously!)
    for (cyc = 0; cyc < nvec + LATENCY; cyc = cyc + 1) begin
      @(negedge clk);
      if (cyc < nvec) begin
        a_r    = mem_a[cyc];
        b_r    = mem_b[cyc];
        w_r    = mem_w[cyc];
        mode_r = mem_m[cyc];
      end else begin
        a_r    = 31'd0;
        b_r    = 31'd0;
        w_r    = 31'd0;
        mode_r = 1'b0;
      end
      @(posedge clk);
      #1;
      if (cyc >= LATENCY - 1) begin
        i = cyc - (LATENCY - 1);
        if (i < nvec) begin
          if ((x_w !== mem_ex[i]) || (y_w !== mem_ey[i])) begin
            if (nmis < 12) begin
              $display("MISMATCH vec=%0d exp=(%08h,%08h) got=(%08h,%08h)",
                       i, {1'b0, mem_ex[i]}, {1'b0, mem_ey[i]}, {1'b0, x_w}, {1'b0, y_w});
            end
            nmis = nmis + 1;
          end
        end
      end
    end

    if ((nvec == MAX_VEC) && (nmis == 0)) begin
      $display("RESULT PASS vectors=%0d mismatches=%0d latency=%0d ii=1", nvec, nmis, LATENCY);
      $finish_and_return(0);
    end else begin
      $display("RESULT FAIL vectors=%0d mismatches=%0d latency=%0d ii=1", nvec, nmis, LATENCY);
      $finish_and_return(1);
    end
  end
endmodule
