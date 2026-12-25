// =============================================================================
// tb_bfly_top.v -- Icarus Verilog 12 testbench for ntt_bfly_top (SPEC-ntt31 r1
// section 5).  Same vector file ("a b w mode x y") and RESULT contract as
// tb_bfly.v, driven through the registered top.
//
// Latency accounting: the top registers every input once (a, b, w, mode) and
// every output once (x, y), so results appear two posedges after the inputs
// are first sampled.  Per vector: stimulus is applied just after a negedge,
// then the TB waits two posedges and samples #1 later.  One vector is in
// flight per iteration (serialised for unambiguous checking; the DUT still
// accepts a new operation every cycle).  rst_n is driven as an active-low
// synchronous reset: held low over three posedges (clearing all registers),
// then released at a negedge.
//
// Field selected by -DFIELD_KOALABEAR or -DFIELD_BABYBEAR (exactly one);
// SPARSE parameter by the compile-time SPARSE_SEL macro (default 1; use
// -DSPARSE_SEL=0 for the GENERIC variant).
// =============================================================================
`timescale 1ns/1ps
`default_nettype none

`ifndef SPARSE_SEL
  `define SPARSE_SEL 1
`endif

module tb_bfly_top;

`ifdef FIELD_KOALABEAR
  localparam [31:0] P_FIELD      = 32'h7f00_0001; // KoalaBear p
  localparam [31:0] NPRIME_FIELD = 32'h7eff_ffff; // KoalaBear -p^-1 mod 2^32
  localparam [31:0] K_FIELD      = 32'd24;
  localparam        FIELD_OK     = 1;
`elsif FIELD_BABYBEAR
  localparam [31:0] P_FIELD      = 32'h7800_0001; // BabyBear p
  localparam [31:0] NPRIME_FIELD = 32'h77ff_ffff; // BabyBear -p^-1 mod 2^32
  localparam [31:0] K_FIELD      = 32'd27;
  localparam        FIELD_OK     = 1;
`else
  // Neither field selected: elaboratable dummy parameters (valid KoalaBear
  // values so the DUT always elaborates) that are never used for a real
  // check.  The main initial block prints an error line and finishes
  // without emitting any RESULT/PASS line.
  localparam [31:0] P_FIELD      = 32'h7f00_0001;
  localparam [31:0] NPRIME_FIELD = 32'h7eff_ffff;
  localparam [31:0] K_FIELD      = 32'd24;
  localparam        FIELD_OK     = 0;
`endif

  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg         rst_n;
  reg  [30:0] a_r;
  reg  [30:0] b_r;
  reg  [30:0] w_r;
  reg         mode_r;
  wire [30:0] x_w;
  wire [30:0] y_w;

  ntt_bfly_top #(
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

  integer       fd;
  integer       nvec;
  integer       nmis;
  integer       idx;
  reg  [1023:0] vecfile;
  reg  [31:0]   va;
  reg  [31:0]   vb;
  reg  [31:0]   vw;
  reg  [31:0]   vm;
  reg  [31:0]   vx;
  reg  [31:0]   vy;

  initial begin : main
    if (FIELD_OK == 0) begin
      $display("TB-ERROR: define exactly one field: -DFIELD_KOALABEAR or -DFIELD_BABYBEAR");
      $finish;
    end
    if (!$value$plusargs("VEC=%s", vecfile)) begin
      $display("TB-ERROR: missing +VEC=<path> plusarg");
      $display("RESULT FAIL vectors=%0d mismatches=%0d", 0, 0);
      $finish;
    end
    fd = $fopen(vecfile, "r");
    if (fd == 0) begin
      $display("TB-ERROR: cannot open vector file named by +VEC");
      $display("RESULT FAIL vectors=%0d mismatches=%0d", 0, 0);
      $finish;
    end

    // Synchronous active-low reset: hold rst_n low over three posedges so
    // every register in the DUT is cleared, then release at a negedge.
    rst_n  = 1'b0;
    a_r    = 31'd0;
    b_r    = 31'd0;
    w_r    = 31'd0;
    mode_r = 1'b0;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst_n = 1'b1;

    // Count only vectors fully read (6 hex items per line), so a missing,
    // short or malformed file yields n < 4096 and therefore FAIL.
    nvec = 0;
    nmis = 0;
    idx  = 0;
    while ($fscanf(fd, "%h %h %h %h %h %h", va, vb, vw, vm, vx, vy) == 6) begin
      @(negedge clk);
      a_r    = va[30:0];
      b_r    = vb[30:0];
      w_r    = vw[30:0];
      mode_r = vm[0];
      @(posedge clk);   // stage 1: inputs a, b, w, mode registered
      @(posedge clk);   // stage 2: results x, y registered (2-cycle latency)
      #1;
      nvec = nvec + 1;
      if (x_w !== vx[30:0]) begin
        $display("MISMATCH vec=%0d out=x a=%08h b=%08h w=%08h mode=%0d exp=%08h got=%08h",
                 idx, va, vb, vw, vm[0], vx, {1'b0, x_w});
        nmis = nmis + 1;
      end
      if (y_w !== vy[30:0]) begin
        $display("MISMATCH vec=%0d out=y a=%08h b=%08h w=%08h mode=%0d exp=%08h got=%08h",
                 idx, va, vb, vw, vm[0], vy, {1'b0, y_w});
        nmis = nmis + 1;
      end
      idx = idx + 1;
    end
    $fclose(fd);

    if ((nvec == 4096) && (nmis == 0)) begin
      $display("RESULT PASS vectors=%0d mismatches=%0d", nvec, nmis);
    end else begin
      $display("RESULT FAIL vectors=%0d mismatches=%0d", nvec, nmis);
    end
    $finish;
  end

endmodule
