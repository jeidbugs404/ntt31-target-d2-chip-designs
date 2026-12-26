// Auto-generated behavioral Verilog cell models from GF180MCU mcu9t5v0 TT 25C 5.0V Liberty
// (OpenROAD-flow-scripts flow/platforms/gf180/lib/gf180mcu_fd_sc_mcu9t5v0__tt_025C_5v00.lib.gz, Apache-2.0)
`default_nettype none
module gf180mcu_fd_sc_mcu9t5v0__addf_1 (A, B, CI, CO, S);
  input wire A;
  input wire B;
  input wire CI;
  output wire CO;
  output wire S;
  assign CO = ( ( A & B ) | ( A & CI ) | ( B & CI ) );
  assign S = ( A ^ B ^ CI );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__addf_2 (A, B, CI, CO, S);
  input wire A;
  input wire B;
  input wire CI;
  output wire CO;
  output wire S;
  assign CO = ( ( A & B ) | ( A & CI ) | ( B & CI ) );
  assign S = ( A ^ B ^ CI );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__addf_4 (A, B, CI, CO, S);
  input wire A;
  input wire B;
  input wire CI;
  output wire CO;
  output wire S;
  assign CO = ( ( A & B ) | ( A & CI ) | ( B & CI ) );
  assign S = ( A ^ B ^ CI );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__addh_1 (A, B, CO, S);
  input wire A;
  input wire B;
  output wire CO;
  output wire S;
  assign CO = ( A & B );
  assign S = ( A ^ B );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__addh_2 (A, B, CO, S);
  input wire A;
  input wire B;
  output wire CO;
  output wire S;
  assign CO = ( A & B );
  assign S = ( A ^ B );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__addh_4 (A, B, CO, S);
  input wire A;
  input wire B;
  output wire CO;
  output wire S;
  assign CO = ( A & B );
  assign S = ( A ^ B );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__and2_1 (A1, A2, Z);
  input wire A1;
  input wire A2;
  output wire Z;
  assign Z = ( A1 & A2 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__and2_2 (A1, A2, Z);
  input wire A1;
  input wire A2;
  output wire Z;
  assign Z = ( A1 & A2 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__and2_4 (A1, A2, Z);
  input wire A1;
  input wire A2;
  output wire Z;
  assign Z = ( A1 & A2 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__and3_1 (A1, A2, A3, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire Z;
  assign Z = ( A1 & A2 & A3 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__and3_2 (A1, A2, A3, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire Z;
  assign Z = ( A1 & A2 & A3 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__and3_4 (A1, A2, A3, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire Z;
  assign Z = ( A1 & A2 & A3 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__and4_1 (A1, A2, A3, A4, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire A4;
  output wire Z;
  assign Z = ( A1 & A2 & A3 & A4 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__and4_2 (A1, A2, A3, A4, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire A4;
  output wire Z;
  assign Z = ( A1 & A2 & A3 & A4 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__and4_4 (A1, A2, A3, A4, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire A4;
  output wire Z;
  assign Z = ( A1 & A2 & A3 & A4 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__antenna (I);
  input wire I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi21_1 (A1, A2, B, ZN);
  input wire A1;
  input wire A2;
  input wire B;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B ) ) | ( ( ~ A2 ) & ( ~ B ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi21_2 (A1, A2, B, ZN);
  input wire A1;
  input wire A2;
  input wire B;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B ) ) | ( ( ~ A2 ) & ( ~ B ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi21_4 (A1, A2, B, ZN);
  input wire A1;
  input wire A2;
  input wire B;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B ) ) | ( ( ~ A2 ) & ( ~ B ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi211_1 (A1, A2, B, C, ZN);
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B ) & ( ~ C ) ) | ( ( ~ A2 ) & ( ~ B ) & ( ~ C ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi211_2 (A1, A2, B, C, ZN);
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B ) & ( ~ C ) ) | ( ( ~ A2 ) & ( ~ B ) & ( ~ C ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi211_4 (A1, A2, B, C, ZN);
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B ) & ( ~ C ) ) | ( ( ~ A2 ) & ( ~ B ) & ( ~ C ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi22_1 (A1, A2, B1, B2, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B1 ) ) | ( ( ~ A1 ) & ( ~ B2 ) ) | ( ( ~ A2 ) & ( ~ B1 ) ) | ( ( ~ A2 ) & ( ~ B2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi22_2 (A1, A2, B1, B2, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B1 ) ) | ( ( ~ A1 ) & ( ~ B2 ) ) | ( ( ~ A2 ) & ( ~ B1 ) ) | ( ( ~ A2 ) & ( ~ B2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi22_4 (A1, A2, B1, B2, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B1 ) ) | ( ( ~ A1 ) & ( ~ B2 ) ) | ( ( ~ A2 ) & ( ~ B1 ) ) | ( ( ~ A2 ) & ( ~ B2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi221_1 (A1, A2, B1, B2, C, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B1 ) & ( ~ C ) ) | ( ( ~ A1 ) & ( ~ B2 ) & ( ~ C ) ) | ( ( ~ A2 ) & ( ~ B1 ) & ( ~ C ) ) | ( ( ~ A2 ) & ( ~ B2 ) & ( ~ C ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi221_2 (A1, A2, B1, B2, C, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B1 ) & ( ~ C ) ) | ( ( ~ A1 ) & ( ~ B2 ) & ( ~ C ) ) | ( ( ~ A2 ) & ( ~ B1 ) & ( ~ C ) ) | ( ( ~ A2 ) & ( ~ B2 ) & ( ~ C ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi221_4 (A1, A2, B1, B2, C, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B1 ) & ( ~ C ) ) | ( ( ~ A1 ) & ( ~ B2 ) & ( ~ C ) ) | ( ( ~ A2 ) & ( ~ B1 ) & ( ~ C ) ) | ( ( ~ A2 ) & ( ~ B2 ) & ( ~ C ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi222_1 (A1, A2, B1, B2, C1, C2, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C1;
  input wire C2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B1 ) & ( ~ C1 ) ) | ( ( ~ A1 ) & ( ~ B1 ) & ( ~ C2 ) ) | ( ( ~ A1 ) & ( ~ B2 ) & ( ~ C1 ) ) | ( ( ~ A1 ) & ( ~ B2 ) & ( ~ C2 ) ) | ( ( ~ A2 ) & ( ~ B1 ) & ( ~ C1 ) ) | ( ( ~ A2 ) & ( ~ B1 ) & ( ~ C2 ) ) | ( ( ~ A2 ) & ( ~ B2 ) & ( ~ C1 ) ) | ( ( ~ A2 ) & ( ~ B2 ) & ( ~ C2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi222_2 (A1, A2, B1, B2, C1, C2, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C1;
  input wire C2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B1 ) & ( ~ C1 ) ) | ( ( ~ A1 ) & ( ~ B1 ) & ( ~ C2 ) ) | ( ( ~ A1 ) & ( ~ B2 ) & ( ~ C1 ) ) | ( ( ~ A1 ) & ( ~ B2 ) & ( ~ C2 ) ) | ( ( ~ A2 ) & ( ~ B1 ) & ( ~ C1 ) ) | ( ( ~ A2 ) & ( ~ B1 ) & ( ~ C2 ) ) | ( ( ~ A2 ) & ( ~ B2 ) & ( ~ C1 ) ) | ( ( ~ A2 ) & ( ~ B2 ) & ( ~ C2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__aoi222_4 (A1, A2, B1, B2, C1, C2, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C1;
  input wire C2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ B1 ) & ( ~ C1 ) ) | ( ( ~ A1 ) & ( ~ B1 ) & ( ~ C2 ) ) | ( ( ~ A1 ) & ( ~ B2 ) & ( ~ C1 ) ) | ( ( ~ A1 ) & ( ~ B2 ) & ( ~ C2 ) ) | ( ( ~ A2 ) & ( ~ B1 ) & ( ~ C1 ) ) | ( ( ~ A2 ) & ( ~ B1 ) & ( ~ C2 ) ) | ( ( ~ A2 ) & ( ~ B2 ) & ( ~ C1 ) ) | ( ( ~ A2 ) & ( ~ B2 ) & ( ~ C2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__buf_12 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__buf_16 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__buf_1 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__buf_20 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__buf_2 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__buf_3 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__buf_4 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__buf_8 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__bufz_12 (EN, I, Z);
  input wire EN;
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__bufz_16 (EN, I, Z);
  input wire EN;
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__bufz_1 (EN, I, Z);
  input wire EN;
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__bufz_2 (EN, I, Z);
  input wire EN;
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__bufz_3 (EN, I, Z);
  input wire EN;
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__bufz_4 (EN, I, Z);
  input wire EN;
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__bufz_8 (EN, I, Z);
  input wire EN;
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkbuf_12 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkbuf_16 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkbuf_1 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkbuf_20 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkbuf_2 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkbuf_3 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkbuf_4 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkbuf_8 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkinv_12 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkinv_16 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkinv_1 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkinv_20 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkinv_2 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkinv_3 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkinv_4 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__clkinv_8 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffnq_1 (CLKN, D, Q);
  input wire CLKN;
  input wire D;
  output wire Q;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge (!CLKN)) begin
    IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffnq_2 (CLKN, D, Q);
  input wire CLKN;
  input wire D;
  output wire Q;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge (!CLKN)) begin
    IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffnq_4 (CLKN, D, Q);
  input wire CLKN;
  input wire D;
  output wire Q;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge (!CLKN)) begin
    IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffnrnq_1 (CLKN, D, Q, RN);
  input wire CLKN;
  input wire D;
  output wire Q;
  input wire RN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge (!CLKN) or posedge (!RN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffnrnq_2 (CLKN, D, Q, RN);
  input wire CLKN;
  input wire D;
  output wire Q;
  input wire RN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge (!CLKN) or posedge (!RN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffnrnq_4 (CLKN, D, Q, RN);
  input wire CLKN;
  input wire D;
  output wire Q;
  input wire RN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge (!CLKN) or posedge (!RN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffnrsnq_1 (CLKN, D, Q, RN, SETN);
  input wire CLKN;
  input wire D;
  output wire Q;
  input wire RN;
  input wire SETN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge (!CLKN) or posedge (!RN) or posedge (!SETN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffnrsnq_2 (CLKN, D, Q, RN, SETN);
  input wire CLKN;
  input wire D;
  output wire Q;
  input wire RN;
  input wire SETN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge (!CLKN) or posedge (!RN) or posedge (!SETN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffnrsnq_4 (CLKN, D, Q, RN, SETN);
  input wire CLKN;
  input wire D;
  output wire Q;
  input wire RN;
  input wire SETN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge (!CLKN) or posedge (!RN) or posedge (!SETN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffnsnq_1 (CLKN, D, Q, SETN);
  input wire CLKN;
  input wire D;
  output wire Q;
  input wire SETN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge (!CLKN) or posedge (!SETN)) begin
    if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffnsnq_2 (CLKN, D, Q, SETN);
  input wire CLKN;
  input wire D;
  output wire Q;
  input wire SETN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge (!CLKN) or posedge (!SETN)) begin
    if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffnsnq_4 (CLKN, D, Q, SETN);
  input wire CLKN;
  input wire D;
  output wire Q;
  input wire SETN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge (!CLKN) or posedge (!SETN)) begin
    if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffq_1 (CLK, D, Q);
  input wire CLK;
  input wire D;
  output wire Q;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK) begin
    IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffq_2 (CLK, D, Q);
  input wire CLK;
  input wire D;
  output wire Q;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK) begin
    IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffq_4 (CLK, D, Q);
  input wire CLK;
  input wire D;
  output wire Q;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK) begin
    IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffrnq_1 (CLK, D, Q, RN);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire RN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!RN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffrnq_2 (CLK, D, Q, RN);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire RN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!RN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffrnq_4 (CLK, D, Q, RN);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire RN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!RN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffrsnq_1 (CLK, D, Q, RN, SETN);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire RN;
  input wire SETN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!RN) or posedge (!SETN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffrsnq_2 (CLK, D, Q, RN, SETN);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire RN;
  input wire SETN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!RN) or posedge (!SETN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffrsnq_4 (CLK, D, Q, RN, SETN);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire RN;
  input wire SETN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!RN) or posedge (!SETN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffsnq_1 (CLK, D, Q, SETN);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire SETN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!SETN)) begin
    if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffsnq_2 (CLK, D, Q, SETN);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire SETN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!SETN)) begin
    if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dffsnq_4 (CLK, D, Q, SETN);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire SETN;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!SETN)) begin
    if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= D;
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dlya_1 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dlya_2 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dlya_4 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dlyb_1 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dlyb_2 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dlyb_4 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dlyc_1 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dlyc_2 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dlyc_4 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dlyd_1 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dlyd_2 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__dlyd_4 (I, Z);
  input wire I;
  output wire Z;
  assign Z = I;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__hold (Z);
  inout wire Z;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__icgtn_1 (CLKN, E, Q, TE);
  input wire CLKN;
  input wire E;
  output wire Q;
  input wire TE;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__icgtn_2 (CLKN, E, Q, TE);
  input wire CLKN;
  input wire E;
  output wire Q;
  input wire TE;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__icgtn_4 (CLKN, E, Q, TE);
  input wire CLKN;
  input wire E;
  output wire Q;
  input wire TE;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__icgtp_1 (CLK, E, Q, TE);
  input wire CLK;
  input wire E;
  output wire Q;
  input wire TE;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__icgtp_2 (CLK, E, Q, TE);
  input wire CLK;
  input wire E;
  output wire Q;
  input wire TE;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__icgtp_4 (CLK, E, Q, TE);
  input wire CLK;
  input wire E;
  output wire Q;
  input wire TE;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__inv_12 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__inv_16 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__inv_1 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__inv_20 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__inv_2 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__inv_3 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__inv_4 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__inv_8 (I, ZN);
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__invz_12 (EN, I, ZN);
  input wire EN;
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__invz_16 (EN, I, ZN);
  input wire EN;
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__invz_1 (EN, I, ZN);
  input wire EN;
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__invz_2 (EN, I, ZN);
  input wire EN;
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__invz_3 (EN, I, ZN);
  input wire EN;
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__invz_4 (EN, I, ZN);
  input wire EN;
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__invz_8 (EN, I, ZN);
  input wire EN;
  input wire I;
  output wire ZN;
  assign ZN = ( ~ I );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__latq_1 (D, E, Q);
  input wire D;
  input wire E;
  output wire Q;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @* if (E) IQ1 = ( ~ D );
  assign Q = IQN1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__latq_2 (D, E, Q);
  input wire D;
  input wire E;
  output wire Q;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @* if (E) IQ1 = ( ~ D );
  assign Q = IQN1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__latq_4 (D, E, Q);
  input wire D;
  input wire E;
  output wire Q;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @* if (E) IQ1 = ( ~ D );
  assign Q = IQN1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__latrnq_1 (D, E, Q, RN);
  input wire D;
  input wire E;
  output wire Q;
  input wire RN;
  reg IQ2;
  wire IQN2 = ~IQ2;
  always @* if (E) IQ2 = D;
  assign Q = IQ2;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__latrnq_2 (D, E, Q, RN);
  input wire D;
  input wire E;
  output wire Q;
  input wire RN;
  reg IQ2;
  wire IQN2 = ~IQ2;
  always @* if (E) IQ2 = D;
  assign Q = IQ2;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__latrnq_4 (D, E, Q, RN);
  input wire D;
  input wire E;
  output wire Q;
  input wire RN;
  reg IQ2;
  wire IQN2 = ~IQ2;
  always @* if (E) IQ2 = D;
  assign Q = IQ2;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__latrsnq_1 (D, E, Q, RN, SETN);
  input wire D;
  input wire E;
  output wire Q;
  input wire RN;
  input wire SETN;
  reg IQ2;
  wire IQN2 = ~IQ2;
  always @* if (E) IQ2 = D;
  assign Q = IQ2;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__latrsnq_2 (D, E, Q, RN, SETN);
  input wire D;
  input wire E;
  output wire Q;
  input wire RN;
  input wire SETN;
  reg IQ2;
  wire IQN2 = ~IQ2;
  always @* if (E) IQ2 = D;
  assign Q = IQ2;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__latrsnq_4 (D, E, Q, RN, SETN);
  input wire D;
  input wire E;
  output wire Q;
  input wire RN;
  input wire SETN;
  reg IQ2;
  wire IQN2 = ~IQ2;
  always @* if (E) IQ2 = D;
  assign Q = IQ2;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__latsnq_1 (D, E, Q, SETN);
  input wire D;
  input wire E;
  output wire Q;
  input wire SETN;
  reg IQ2;
  wire IQN2 = ~IQ2;
  always @* if (E) IQ2 = D;
  assign Q = IQ2;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__latsnq_2 (D, E, Q, SETN);
  input wire D;
  input wire E;
  output wire Q;
  input wire SETN;
  reg IQ2;
  wire IQN2 = ~IQ2;
  always @* if (E) IQ2 = D;
  assign Q = IQ2;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__latsnq_4 (D, E, Q, SETN);
  input wire D;
  input wire E;
  output wire Q;
  input wire SETN;
  reg IQ2;
  wire IQN2 = ~IQ2;
  always @* if (E) IQ2 = D;
  assign Q = IQ2;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__mux2_1 (I0, I1, S, Z);
  input wire I0;
  input wire I1;
  input wire S;
  output wire Z;
  assign Z = ( ( I0 & ( ~ S ) ) | ( I1 & S ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__mux2_2 (I0, I1, S, Z);
  input wire I0;
  input wire I1;
  input wire S;
  output wire Z;
  assign Z = ( ( I0 & ( ~ S ) ) | ( I1 & S ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__mux2_4 (I0, I1, S, Z);
  input wire I0;
  input wire I1;
  input wire S;
  output wire Z;
  assign Z = ( ( I0 & ( ~ S ) ) | ( I1 & S ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__mux4_1 (I0, I1, I2, I3, S0, S1, Z);
  input wire I0;
  input wire I1;
  input wire I2;
  input wire I3;
  input wire S0;
  input wire S1;
  output wire Z;
  assign Z = ( ( I0 & ( ~ S0 ) & ( ~ S1 ) ) | ( I1 & S0 & ( ~ S1 ) ) | ( I2 & ( ~ S0 ) & S1 ) | ( I3 & S0 & S1 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__mux4_2 (I0, I1, I2, I3, S0, S1, Z);
  input wire I0;
  input wire I1;
  input wire I2;
  input wire I3;
  input wire S0;
  input wire S1;
  output wire Z;
  assign Z = ( ( I0 & ( ~ S0 ) & ( ~ S1 ) ) | ( I1 & S0 & ( ~ S1 ) ) | ( I2 & ( ~ S0 ) & S1 ) | ( I3 & S0 & S1 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__mux4_4 (I0, I1, I2, I3, S0, S1, Z);
  input wire I0;
  input wire I1;
  input wire I2;
  input wire I3;
  input wire S0;
  input wire S1;
  output wire Z;
  assign Z = ( ( I0 & ( ~ S0 ) & ( ~ S1 ) ) | ( I1 & S0 & ( ~ S1 ) ) | ( I2 & ( ~ S0 ) & S1 ) | ( I3 & S0 & S1 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nand2_1 (A1, A2, ZN);
  input wire A1;
  input wire A2;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) | ( ~ A2 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nand2_2 (A1, A2, ZN);
  input wire A1;
  input wire A2;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) | ( ~ A2 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nand2_4 (A1, A2, ZN);
  input wire A1;
  input wire A2;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) | ( ~ A2 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nand3_1 (A1, A2, A3, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) | ( ~ A2 ) | ( ~ A3 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nand3_2 (A1, A2, A3, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) | ( ~ A2 ) | ( ~ A3 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nand3_4 (A1, A2, A3, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) | ( ~ A2 ) | ( ~ A3 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nand4_1 (A1, A2, A3, A4, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire A4;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) | ( ~ A2 ) | ( ~ A3 ) | ( ~ A4 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nand4_2 (A1, A2, A3, A4, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire A4;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) | ( ~ A2 ) | ( ~ A3 ) | ( ~ A4 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nand4_4 (A1, A2, A3, A4, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire A4;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) | ( ~ A2 ) | ( ~ A3 ) | ( ~ A4 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nor2_1 (A1, A2, ZN);
  input wire A1;
  input wire A2;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) & ( ~ A2 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nor2_2 (A1, A2, ZN);
  input wire A1;
  input wire A2;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) & ( ~ A2 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nor2_4 (A1, A2, ZN);
  input wire A1;
  input wire A2;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) & ( ~ A2 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nor3_1 (A1, A2, A3, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nor3_2 (A1, A2, A3, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nor3_4 (A1, A2, A3, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nor4_1 (A1, A2, A3, A4, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire A4;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) & ( ~ A4 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nor4_2 (A1, A2, A3, A4, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire A4;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) & ( ~ A4 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__nor4_4 (A1, A2, A3, A4, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire A4;
  output wire ZN;
  assign ZN = ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) & ( ~ A4 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai21_1 (A1, A2, B, ZN);
  input wire A1;
  input wire A2;
  input wire B;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ~ B ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai21_2 (A1, A2, B, ZN);
  input wire A1;
  input wire A2;
  input wire B;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ~ B ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai21_4 (A1, A2, B, ZN);
  input wire A1;
  input wire A2;
  input wire B;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ~ B ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai211_1 (A1, A2, B, C, ZN);
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ~ B ) | ( ~ C ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai211_2 (A1, A2, B, C, ZN);
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ~ B ) | ( ~ C ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai211_4 (A1, A2, B, C, ZN);
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ~ B ) | ( ~ C ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai22_1 (A1, A2, B1, B2, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ( ~ B1 ) & ( ~ B2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai22_2 (A1, A2, B1, B2, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ( ~ B1 ) & ( ~ B2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai22_4 (A1, A2, B1, B2, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ( ~ B1 ) & ( ~ B2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai221_1 (A1, A2, B1, B2, C, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ( ~ B1 ) & ( ~ B2 ) ) | ( ~ C ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai221_2 (A1, A2, B1, B2, C, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ( ~ B1 ) & ( ~ B2 ) ) | ( ~ C ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai221_4 (A1, A2, B1, B2, C, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ( ~ B1 ) & ( ~ B2 ) ) | ( ~ C ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai222_1 (A1, A2, B1, B2, C1, C2, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C1;
  input wire C2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ( ~ B1 ) & ( ~ B2 ) ) | ( ( ~ C1 ) & ( ~ C2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai222_2 (A1, A2, B1, B2, C1, C2, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C1;
  input wire C2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ( ~ B1 ) & ( ~ B2 ) ) | ( ( ~ C1 ) & ( ~ C2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai222_4 (A1, A2, B1, B2, C1, C2, ZN);
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C1;
  input wire C2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) ) | ( ( ~ B1 ) & ( ~ B2 ) ) | ( ( ~ C1 ) & ( ~ C2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai31_1 (A1, A2, A3, B, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) ) | ( ~ B ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai31_2 (A1, A2, A3, B, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) ) | ( ~ B ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai31_4 (A1, A2, A3, B, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) ) | ( ~ B ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai32_1 (A1, A2, A3, B1, B2, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) ) | ( ( ~ B1 ) & ( ~ B2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai32_2 (A1, A2, A3, B1, B2, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) ) | ( ( ~ B1 ) & ( ~ B2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai32_4 (A1, A2, A3, B1, B2, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) ) | ( ( ~ B1 ) & ( ~ B2 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai33_1 (A1, A2, A3, B1, B2, B3, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) ) | ( ( ~ B1 ) & ( ~ B2 ) & ( ~ B3 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai33_2 (A1, A2, A3, B1, B2, B3, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) ) | ( ( ~ B1 ) & ( ~ B2 ) & ( ~ B3 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__oai33_4 (A1, A2, A3, B1, B2, B3, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  output wire ZN;
  assign ZN = ( ( ( ~ A1 ) & ( ~ A2 ) & ( ~ A3 ) ) | ( ( ~ B1 ) & ( ~ B2 ) & ( ~ B3 ) ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__or2_1 (A1, A2, Z);
  input wire A1;
  input wire A2;
  output wire Z;
  assign Z = ( A1 | A2 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__or2_2 (A1, A2, Z);
  input wire A1;
  input wire A2;
  output wire Z;
  assign Z = ( A1 | A2 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__or2_4 (A1, A2, Z);
  input wire A1;
  input wire A2;
  output wire Z;
  assign Z = ( A1 | A2 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__or3_1 (A1, A2, A3, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire Z;
  assign Z = ( A1 | A2 | A3 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__or3_2 (A1, A2, A3, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire Z;
  assign Z = ( A1 | A2 | A3 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__or3_4 (A1, A2, A3, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire Z;
  assign Z = ( A1 | A2 | A3 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__or4_1 (A1, A2, A3, A4, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire A4;
  output wire Z;
  assign Z = ( A1 | A2 | A3 | A4 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__or4_2 (A1, A2, A3, A4, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire A4;
  output wire Z;
  assign Z = ( A1 | A2 | A3 | A4 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__or4_4 (A1, A2, A3, A4, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  input wire A4;
  output wire Z;
  assign Z = ( A1 | A2 | A3 | A4 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__sdffq_1 (CLK, D, Q, SE, SI);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire SE;
  input wire SI;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK) begin
    IQ1 <= ( ( D & ( ~ SE ) ) | ( SE & SI ) );
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__sdffq_2 (CLK, D, Q, SE, SI);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire SE;
  input wire SI;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK) begin
    IQ1 <= ( ( D & ( ~ SE ) ) | ( SE & SI ) );
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__sdffq_4 (CLK, D, Q, SE, SI);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire SE;
  input wire SI;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK) begin
    IQ1 <= ( ( D & ( ~ SE ) ) | ( SE & SI ) );
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__sdffrnq_1 (CLK, D, Q, RN, SE, SI);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire RN;
  input wire SE;
  input wire SI;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!RN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else IQ1 <= ( ( D & ( ~ SE ) ) | ( SE & SI ) );
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__sdffrnq_2 (CLK, D, Q, RN, SE, SI);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire RN;
  input wire SE;
  input wire SI;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!RN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else IQ1 <= ( ( D & ( ~ SE ) ) | ( SE & SI ) );
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__sdffrnq_4 (CLK, D, Q, RN, SE, SI);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire RN;
  input wire SE;
  input wire SI;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!RN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else IQ1 <= ( ( D & ( ~ SE ) ) | ( SE & SI ) );
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__sdffrsnq_1 (CLK, D, Q, RN, SE, SETN, SI);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire RN;
  input wire SE;
  input wire SETN;
  input wire SI;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!RN) or posedge (!SETN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= ( ( D & ( ~ SE ) ) | ( SE & SI ) );
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__sdffrsnq_2 (CLK, D, Q, RN, SE, SETN, SI);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire RN;
  input wire SE;
  input wire SETN;
  input wire SI;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!RN) or posedge (!SETN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= ( ( D & ( ~ SE ) ) | ( SE & SI ) );
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__sdffrsnq_4 (CLK, D, Q, RN, SE, SETN, SI);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire RN;
  input wire SE;
  input wire SETN;
  input wire SI;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!RN) or posedge (!SETN)) begin
    if ((!RN)) IQ1 <= 1'b0;
    else if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= ( ( D & ( ~ SE ) ) | ( SE & SI ) );
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__sdffsnq_1 (CLK, D, Q, SE, SETN, SI);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire SE;
  input wire SETN;
  input wire SI;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!SETN)) begin
    if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= ( ( D & ( ~ SE ) ) | ( SE & SI ) );
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__sdffsnq_2 (CLK, D, Q, SE, SETN, SI);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire SE;
  input wire SETN;
  input wire SI;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!SETN)) begin
    if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= ( ( D & ( ~ SE ) ) | ( SE & SI ) );
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__sdffsnq_4 (CLK, D, Q, SE, SETN, SI);
  input wire CLK;
  input wire D;
  output wire Q;
  input wire SE;
  input wire SETN;
  input wire SI;
  reg IQ1;
  wire IQN1 = ~IQ1;
  always @(posedge CLK or posedge (!SETN)) begin
    if ((!SETN)) IQ1 <= 1'b1;
    else IQ1 <= ( ( D & ( ~ SE ) ) | ( SE & SI ) );
  end
  assign Q = IQ1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__tieh (Z);
  output wire Z;
  assign Z = 1'b1;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__tiel (ZN);
  output wire ZN;
  assign ZN = 1'b0;
endmodule
module gf180mcu_fd_sc_mcu9t5v0__xnor2_1 (A1, A2, ZN);
  input wire A1;
  input wire A2;
  output wire ZN;
  assign ZN = ( ~ ( A1 ^ A2 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__xnor2_2 (A1, A2, ZN);
  input wire A1;
  input wire A2;
  output wire ZN;
  assign ZN = ( ~ ( A1 ^ A2 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__xnor2_4 (A1, A2, ZN);
  input wire A1;
  input wire A2;
  output wire ZN;
  assign ZN = ( ~ ( A1 ^ A2 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__xnor3_1 (A1, A2, A3, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire ZN;
  assign ZN = ( ~ ( A1 ^ A2 ^ A3 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__xnor3_2 (A1, A2, A3, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire ZN;
  assign ZN = ( ~ ( A1 ^ A2 ^ A3 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__xnor3_4 (A1, A2, A3, ZN);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire ZN;
  assign ZN = ( ~ ( A1 ^ A2 ^ A3 ) );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__xor2_1 (A1, A2, Z);
  input wire A1;
  input wire A2;
  output wire Z;
  assign Z = ( A1 ^ A2 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__xor2_2 (A1, A2, Z);
  input wire A1;
  input wire A2;
  output wire Z;
  assign Z = ( A1 ^ A2 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__xor2_4 (A1, A2, Z);
  input wire A1;
  input wire A2;
  output wire Z;
  assign Z = ( A1 ^ A2 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__xor3_1 (A1, A2, A3, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire Z;
  assign Z = ( A1 ^ A2 ^ A3 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__xor3_2 (A1, A2, A3, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire Z;
  assign Z = ( A1 ^ A2 ^ A3 );
endmodule
module gf180mcu_fd_sc_mcu9t5v0__xor3_4 (A1, A2, A3, Z);
  input wire A1;
  input wire A2;
  input wire A3;
  output wire Z;
  assign Z = ( A1 ^ A2 ^ A3 );
endmodule
