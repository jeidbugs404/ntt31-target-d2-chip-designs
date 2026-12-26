// Source: IHP-Open-PDK (https://github.com/IHP-GmbH/IHP-Open-PDK, Apache-2.0)
// Derived from sg13g2_stdcell_typ_1p20V_25C.lib via r2/digital/formal/lib_to_behav.py.
// Auto-generated behavioral Verilog cell models from Liberty for Yosys formal equivalence.
`default_nettype none
module sg13g2_a21o_1 (X, A1, A2, B1);
  output wire X;
  input wire A1;
  input wire A2;
  input wire B1;
  assign X = ( ( A1 & A2 ) | B1 );
endmodule
module sg13g2_a21o_2 (X, A1, A2, B1);
  output wire X;
  input wire A1;
  input wire A2;
  input wire B1;
  assign X = ( ( A1 & A2 ) | B1 );
endmodule
module sg13g2_a21oi_1 (Y, A1, A2, B1);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  assign Y = ~ ( ( A1 & A2 ) | B1 );
endmodule
module sg13g2_a21oi_2 (Y, A1, A2, B1);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  assign Y = ~ ( ( A1 & A2 ) | B1 );
endmodule
module sg13g2_a221oi_1 (Y, A1, A2, B1, B2, C1);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C1;
  assign Y = ~ ( ( A1 & A2 ) | ( B1 & B2 ) | C1 );
endmodule
module sg13g2_a22oi_1 (Y, A1, A2, B1, B2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  assign Y = ~ ( ( A1 & A2 ) | ( B1 & B2 ) );
endmodule
module sg13g2_and2_1 (X, A, B);
  output wire X;
  input wire A;
  input wire B;
  assign X = ( A & B );
endmodule
module sg13g2_and2_2 (X, A, B);
  output wire X;
  input wire A;
  input wire B;
  assign X = ( A & B );
endmodule
module sg13g2_and3_1 (X, A, B, C);
  output wire X;
  input wire A;
  input wire B;
  input wire C;
  assign X = ( A & B & C );
endmodule
module sg13g2_and3_2 (X, A, B, C);
  output wire X;
  input wire A;
  input wire B;
  input wire C;
  assign X = ( A & B & C );
endmodule
module sg13g2_and4_1 (X, A, B, C, D);
  output wire X;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign X = ( A & B & C & D );
endmodule
module sg13g2_and4_2 (X, A, B, C, D);
  output wire X;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign X = ( A & B & C & D );
endmodule
module sg13g2_antennanp (A);
  input wire A;
endmodule
module sg13g2_buf_1 (X, A);
  output wire X;
  input wire A;
  assign X = A;
endmodule
module sg13g2_buf_16 (X, A);
  output wire X;
  input wire A;
  assign X = A;
endmodule
module sg13g2_buf_2 (X, A);
  output wire X;
  input wire A;
  assign X = A;
endmodule
module sg13g2_buf_4 (X, A);
  output wire X;
  input wire A;
  assign X = A;
endmodule
module sg13g2_buf_8 (X, A);
  output wire X;
  input wire A;
  assign X = A;
endmodule
module sg13g2_dfrbp_1 (Q, Q_N, CLK, D, RESET_B);
  output wire Q;
  output wire Q_N;
  input wire CLK;
  input wire D;
  input wire RESET_B;
  reg IQ;
  wire IQN = ~IQ;
  always @(posedge CLK or negedge RESET_B) begin
    if (~RESET_B) IQ <= 1'b0;
    else IQ <= D;
  end
  assign Q = IQ;
  assign Q_N = IQN;
endmodule
module sg13g2_dfrbp_2 (Q, Q_N, CLK, D, RESET_B);
  output wire Q;
  output wire Q_N;
  input wire CLK;
  input wire D;
  input wire RESET_B;
  reg IQ;
  wire IQN = ~IQ;
  always @(posedge CLK or negedge RESET_B) begin
    if (~RESET_B) IQ <= 1'b0;
    else IQ <= D;
  end
  assign Q = IQ;
  assign Q_N = IQN;
endmodule
module sg13g2_dfrbpq_1 (Q, CLK, D, RESET_B);
  output wire Q;
  input wire CLK;
  input wire D;
  input wire RESET_B;
  reg IQ;
  wire IQN = ~IQ;
  always @(posedge CLK or negedge RESET_B) begin
    if (~RESET_B) IQ <= 1'b0;
    else IQ <= D;
  end
  assign Q = IQ;
endmodule
module sg13g2_dfrbpq_2 (Q, CLK, D, RESET_B);
  output wire Q;
  input wire CLK;
  input wire D;
  input wire RESET_B;
  reg IQ;
  wire IQN = ~IQ;
  always @(posedge CLK or negedge RESET_B) begin
    if (~RESET_B) IQ <= 1'b0;
    else IQ <= D;
  end
  assign Q = IQ;
endmodule
module sg13g2_dlhq_1 (Q, D, GATE);
  output wire Q;
  input wire D;
  input wire GATE;
  reg IQ;
  wire IQN = ~IQ;
  always @* if (GATE) IQ = D;
  assign Q = IQ;
endmodule
module sg13g2_dlhr_1 (Q, Q_N, D, GATE, RESET_B);
  output wire Q;
  output wire Q_N;
  input wire D;
  input wire GATE;
  input wire RESET_B;
  reg IQ;
  wire IQN = ~IQ;
  always @* if (GATE) IQ = D;
  assign Q = IQ;
  assign Q_N = IQN;
endmodule
module sg13g2_dlhrq_1 (Q, D, GATE, RESET_B);
  output wire Q;
  input wire D;
  input wire GATE;
  input wire RESET_B;
  reg IQ;
  wire IQN = ~IQ;
  always @* if (GATE) IQ = D;
  assign Q = IQ;
endmodule
module sg13g2_dllr_1 (Q, Q_N, D, GATE_N, RESET_B);
  output wire Q;
  output wire Q_N;
  input wire D;
  input wire GATE_N;
  input wire RESET_B;
  reg IQ;
  wire IQN = ~IQ;
  always @* if (~ GATE_N) IQ = D;
  assign Q = IQ;
  assign Q_N = IQN;
endmodule
module sg13g2_dllrq_1 (Q, D, GATE_N, RESET_B);
  output wire Q;
  input wire D;
  input wire GATE_N;
  input wire RESET_B;
  reg IQ;
  wire IQN = ~IQ;
  always @* if (~ GATE_N) IQ = D;
  assign Q = IQ;
endmodule
module sg13g2_dlygate4sd1_1 (X, A);
  output wire X;
  input wire A;
  assign X = A;
endmodule
module sg13g2_dlygate4sd2_1 (X, A);
  output wire X;
  input wire A;
  assign X = A;
endmodule
module sg13g2_dlygate4sd3_1 (X, A);
  output wire X;
  input wire A;
  assign X = A;
endmodule
module sg13g2_ebufn_2 (Z, A, TE_B);
  output wire Z;
  input wire A;
  input wire TE_B;
  assign Z = A;
endmodule
module sg13g2_ebufn_4 (Z, A, TE_B);
  output wire Z;
  input wire A;
  input wire TE_B;
  assign Z = A;
endmodule
module sg13g2_ebufn_8 (Z, A, TE_B);
  output wire Z;
  input wire A;
  input wire TE_B;
  assign Z = A;
endmodule
module sg13g2_einvn_2 (Z, A, TE_B);
  output wire Z;
  input wire A;
  input wire TE_B;
  assign Z = ~ ( A );
endmodule
module sg13g2_einvn_4 (Z, A, TE_B);
  output wire Z;
  input wire A;
  input wire TE_B;
  assign Z = ~ ( A );
endmodule
module sg13g2_einvn_8 (Z, A, TE_B);
  output wire Z;
  input wire A;
  input wire TE_B;
  assign Z = ~ ( A );
endmodule
module sg13g2_inv_1 (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ ( A );
endmodule
module sg13g2_inv_16 (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ ( A );
endmodule
module sg13g2_inv_2 (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ ( A );
endmodule
module sg13g2_inv_4 (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ ( A );
endmodule
module sg13g2_inv_8 (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ ( A );
endmodule
module sg13g2_lgcp_1 (GCLK, CLK, GATE);
  output wire GCLK;
  input wire CLK;
  input wire GATE;
endmodule
module sg13g2_mux2_1 (X, A0, A1, S);
  output wire X;
  input wire A0;
  input wire A1;
  input wire S;
  assign X = ( ~ S & A0 ) | ( S & A1 );
endmodule
module sg13g2_mux2_2 (X, A0, A1, S);
  output wire X;
  input wire A0;
  input wire A1;
  input wire S;
  assign X = ( ~ S & A0 ) | ( S & A1 );
endmodule
module sg13g2_mux4_1 (X, A0, A1, A2, A3, S0, S1);
  output wire X;
  input wire A0;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire S0;
  input wire S1;
  assign X = ( A0 & ( ~ S0 & ~ S1 ) ) | ( A1 & ( S0 & ~ S1 ) ) | ( A2 & ( ~ S0 & S1 ) ) | ( A3 & ( S0 & S1 ) );
endmodule
module sg13g2_nand2_1 (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ~ ( A & B );
endmodule
module sg13g2_nand2_2 (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ~ ( A & B );
endmodule
module sg13g2_nand2b_1 (Y, A_N, B);
  output wire Y;
  input wire A_N;
  input wire B;
  assign Y = ~ ( ~ A_N & B );
endmodule
module sg13g2_nand2b_2 (Y, A_N, B);
  output wire Y;
  input wire A_N;
  input wire B;
  assign Y = ~ ( ~ A_N & B );
endmodule
module sg13g2_nand3_1 (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ~ ( A & B & C );
endmodule
module sg13g2_nand3b_1 (Y, A_N, B, C);
  output wire Y;
  input wire A_N;
  input wire B;
  input wire C;
  assign Y = ~ ( ~ A_N & B & C );
endmodule
module sg13g2_nand4_1 (Y, A, B, C, D);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign Y = ~ ( A & B & C & D );
endmodule
module sg13g2_nor2_1 (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ~ ( A | B );
endmodule
module sg13g2_nor2_2 (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ~ ( A | B );
endmodule
module sg13g2_nor2b_1 (Y, A, B_N);
  output wire Y;
  input wire A;
  input wire B_N;
  assign Y = ~ ( A | ~ B_N );
endmodule
module sg13g2_nor2b_2 (Y, A, B_N);
  output wire Y;
  input wire A;
  input wire B_N;
  assign Y = ~ ( A | ~ B_N );
endmodule
module sg13g2_nor3_1 (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ~ ( A | B | C );
endmodule
module sg13g2_nor3_2 (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ~ ( A | B | C );
endmodule
module sg13g2_nor4_1 (Y, A, B, C, D);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign Y = ~ ( A | B | C | D );
endmodule
module sg13g2_nor4_2 (Y, A, B, C, D);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign Y = ~ ( A | B | C | D );
endmodule
module sg13g2_o21ai_1 (Y, A1, A2, B1);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  assign Y = ~ ( ( A1 | A2 ) & B1 );
endmodule
module sg13g2_or2_1 (X, A, B);
  output wire X;
  input wire A;
  input wire B;
  assign X = ( A | B );
endmodule
module sg13g2_or2_2 (X, A, B);
  output wire X;
  input wire A;
  input wire B;
  assign X = ( A | B );
endmodule
module sg13g2_or3_1 (X, A, B, C);
  output wire X;
  input wire A;
  input wire B;
  input wire C;
  assign X = ( A | B | C );
endmodule
module sg13g2_or3_2 (X, A, B, C);
  output wire X;
  input wire A;
  input wire B;
  input wire C;
  assign X = ( A | B | C );
endmodule
module sg13g2_or4_1 (X, A, B, C, D);
  output wire X;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign X = ( A | B | C | D );
endmodule
module sg13g2_or4_2 (X, A, B, C, D);
  output wire X;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign X = ( A | B | C | D );
endmodule
module sg13g2_sdfbbp_1 (Q, Q_N, CLK, D, RESET_B, SCD, SCE, SET_B);
  output wire Q;
  output wire Q_N;
  input wire CLK;
  input wire D;
  input wire RESET_B;
  input wire SCD;
  input wire SCE;
  input wire SET_B;
  reg IQ;
  wire IQN = ~IQ;
  always @(posedge CLK or negedge RESET_B or negedge SET_B) begin
    if (~RESET_B) IQ <= 1'b0;
    else if (~SET_B) IQ <= 1'b1;
    else IQ <= ( SCE & SCD ) | ( ~ SCE & D );
  end
  assign Q = IQ;
  assign Q_N = IQN;
endmodule
module sg13g2_sdfrbp_1 (Q, Q_N, CLK, D, RESET_B, SCD, SCE);
  output wire Q;
  output wire Q_N;
  input wire CLK;
  input wire D;
  input wire RESET_B;
  input wire SCD;
  input wire SCE;
  reg IQ;
  wire IQN = ~IQ;
  always @(posedge CLK or negedge RESET_B) begin
    if (~RESET_B) IQ <= 1'b0;
    else IQ <= ( SCE & SCD ) | ( ~ SCE & D );
  end
  assign Q = IQ;
  assign Q_N = IQN;
endmodule
module sg13g2_sdfrbp_2 (Q, Q_N, CLK, D, RESET_B, SCD, SCE);
  output wire Q;
  output wire Q_N;
  input wire CLK;
  input wire D;
  input wire RESET_B;
  input wire SCD;
  input wire SCE;
  reg IQ;
  wire IQN = ~IQ;
  always @(posedge CLK or negedge RESET_B) begin
    if (~RESET_B) IQ <= 1'b0;
    else IQ <= ( SCE & SCD ) | ( ~ SCE & D );
  end
  assign Q = IQ;
  assign Q_N = IQN;
endmodule
module sg13g2_sdfrbpq_1 (Q, CLK, D, RESET_B, SCD, SCE);
  output wire Q;
  input wire CLK;
  input wire D;
  input wire RESET_B;
  input wire SCD;
  input wire SCE;
  reg IQ;
  wire IQN = ~IQ;
  always @(posedge CLK or negedge RESET_B) begin
    if (~RESET_B) IQ <= 1'b0;
    else IQ <= ( SCE & SCD ) | ( ~ SCE & D );
  end
  assign Q = IQ;
endmodule
module sg13g2_sdfrbpq_2 (Q, CLK, D, RESET_B, SCD, SCE);
  output wire Q;
  input wire CLK;
  input wire D;
  input wire RESET_B;
  input wire SCD;
  input wire SCE;
  reg IQ;
  wire IQN = ~IQ;
  always @(posedge CLK or negedge RESET_B) begin
    if (~RESET_B) IQ <= 1'b0;
    else IQ <= ( SCE & SCD ) | ( ~ SCE & D );
  end
  assign Q = IQ;
endmodule
module sg13g2_sighold (SH);
  inout wire SH;
endmodule
module sg13g2_slgcp_1 (GCLK, CLK, GATE, SCE);
  output wire GCLK;
  input wire CLK;
  input wire GATE;
  input wire SCE;
endmodule
module sg13g2_tiehi (L_HI);
  output wire L_HI;
  assign L_HI = 1'b1;
endmodule
module sg13g2_tielo (L_LO);
  output wire L_LO;
  assign L_LO = 1'b0;
endmodule
module sg13g2_xnor2_1 (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ~ ( A ^ B );
endmodule
module sg13g2_xor2_1 (X, A, B);
  output wire X;
  input wire A;
  input wire B;
  assign X = ( A ^ B );
endmodule
