// Auto-generated behavioral Verilog cell models from ASAP7 RVT TT NLDM Liberty
// (OpenROAD-flow-scripts flow/platforms/asap7/lib/NLDM/*_RVT_TT_nldm_*.lib*, BSD-3-Clause)
`default_nettype none
module A2O1A1Ixp33_ASAP7_75t_R (Y, A1, A2, B, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  assign Y = ( ~ A1 & ~ B ) | ( ~ A2 & ~ B ) | ( ~ C );
endmodule
module A2O1A1O1Ixp25_ASAP7_75t_R (Y, A1, A2, B, C, D);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  input wire D;
  assign Y = ( ~ A1 & ~ B & ~ D ) | ( ~ A2 & ~ B & ~ D ) | ( ~ C & ~ D );
endmodule
module AO211x2_ASAP7_75t_R (Y, A1, A2, B, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  assign Y = ( A1 & A2 ) | ( B ) | ( C );
endmodule
module AO21x1_ASAP7_75t_R (Y, A1, A2, B);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  assign Y = ( A1 & A2 ) | ( B );
endmodule
module AO21x2_ASAP7_75t_R (Y, A1, A2, B);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  assign Y = ( A1 & A2 ) | ( B );
endmodule
module AO221x1_ASAP7_75t_R (Y, A1, A2, B1, B2, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C;
  assign Y = ( A1 & A2 ) | ( B1 & B2 ) | ( C );
endmodule
module AO221x2_ASAP7_75t_R (Y, A1, A2, B1, B2, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C;
  assign Y = ( A1 & A2 ) | ( B1 & B2 ) | ( C );
endmodule
module AO222x2_ASAP7_75t_R (Y, A1, A2, B1, B2, C1, C2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C1;
  input wire C2;
  assign Y = ( A1 & A2 ) | ( B1 & B2 ) | ( C1 & C2 );
endmodule
module AO22x1_ASAP7_75t_R (Y, A1, A2, B1, B2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  assign Y = ( A1 & A2 ) | ( B1 & B2 );
endmodule
module AO22x2_ASAP7_75t_R (Y, A1, A2, B1, B2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  assign Y = ( A1 & A2 ) | ( B1 & B2 );
endmodule
module AO31x2_ASAP7_75t_R (Y, A1, A2, A3, B);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B;
  assign Y = ( A1 & A2 & A3 ) | ( B );
endmodule
module AO322x2_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, C1, C2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire C1;
  input wire C2;
  assign Y = ( A1 & A2 & A3 ) | ( B1 & B2 ) | ( C1 & C2 );
endmodule
module AO32x1_ASAP7_75t_R (Y, A1, A2, A3, B1, B2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  assign Y = ( A1 & A2 & A3 ) | ( B1 & B2 );
endmodule
module AO32x2_ASAP7_75t_R (Y, A1, A2, A3, B1, B2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  assign Y = ( A1 & A2 & A3 ) | ( B1 & B2 );
endmodule
module AO331x1_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C;
  assign Y = ( A1 & A2 & A3 ) | ( B1 & B2 & B3 ) | ( C );
endmodule
module AO331x2_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C;
  assign Y = ( A1 & A2 & A3 ) | ( B1 & B2 & B3 ) | ( C );
endmodule
module AO332x1_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1, C2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  input wire C2;
  assign Y = ( A1 & A2 & A3 ) | ( B1 & B2 & B3 ) | ( C1 & C2 );
endmodule
module AO332x2_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1, C2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  input wire C2;
  assign Y = ( A1 & A2 & A3 ) | ( B1 & B2 & B3 ) | ( C1 & C2 );
endmodule
module AO333x1_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1, C2, C3);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  input wire C2;
  input wire C3;
  assign Y = ( A1 & A2 & A3 ) | ( B1 & B2 & B3 ) | ( C1 & C2 & C3 );
endmodule
module AO333x2_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1, C2, C3);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  input wire C2;
  input wire C3;
  assign Y = ( A1 & A2 & A3 ) | ( B1 & B2 & B3 ) | ( C1 & C2 & C3 );
endmodule
module AO33x2_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  assign Y = ( A1 & A2 & A3 ) | ( B1 & B2 & B3 );
endmodule
module AOI211x1_ASAP7_75t_R (Y, A1, A2, B, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  assign Y = ( ~ A1 & ~ B & ~ C ) | ( ~ A2 & ~ B & ~ C );
endmodule
module AOI211xp5_ASAP7_75t_R (Y, A1, A2, B, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  assign Y = ( ~ A1 & ~ B & ~ C ) | ( ~ A2 & ~ B & ~ C );
endmodule
module AOI21x1_ASAP7_75t_R (Y, A1, A2, B);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  assign Y = ( ~ A1 & ~ B ) | ( ~ A2 & ~ B );
endmodule
module AOI21xp33_ASAP7_75t_R (Y, A1, A2, B);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  assign Y = ( ~ A1 & ~ B ) | ( ~ A2 & ~ B );
endmodule
module AOI21xp5_ASAP7_75t_R (Y, A1, A2, B);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  assign Y = ( ~ A1 & ~ B ) | ( ~ A2 & ~ B );
endmodule
module AOI221x1_ASAP7_75t_R (Y, A1, A2, B1, B2, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C;
  assign Y = ( ~ A1 & ~ B1 & ~ C ) | ( ~ A1 & ~ B2 & ~ C ) | ( ~ A2 & ~ B1 & ~ C ) | ( ~ A2 & ~ B2 & ~ C );
endmodule
module AOI221xp5_ASAP7_75t_R (Y, A1, A2, B1, B2, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C;
  assign Y = ( ~ A1 & ~ B1 & ~ C ) | ( ~ A1 & ~ B2 & ~ C ) | ( ~ A2 & ~ B1 & ~ C ) | ( ~ A2 & ~ B2 & ~ C );
endmodule
module AOI222xp33_ASAP7_75t_R (Y, A1, A2, B1, B2, C1, C2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C1;
  input wire C2;
  assign Y = ( ~ A1 & ~ B1 & ~ C1 ) | ( ~ A1 & ~ B1 & ~ C2 ) | ( ~ A1 & ~ B2 & ~ C1 ) | ( ~ A1 & ~ B2 & ~ C2 ) | ( ~ A2 & ~ B1 & ~ C1 ) | ( ~ A2 & ~ B1 & ~ C2 ) | ( ~ A2 & ~ B2 & ~ C1 ) | ( ~ A2 & ~ B2 & ~ C2 );
endmodule
module AOI22x1_ASAP7_75t_R (Y, A1, A2, B1, B2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  assign Y = ( ~ A1 & ~ B1 ) | ( ~ A1 & ~ B2 ) | ( ~ A2 & ~ B1 ) | ( ~ A2 & ~ B2 );
endmodule
module AOI22xp33_ASAP7_75t_R (Y, A1, A2, B1, B2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  assign Y = ( ~ A1 & ~ B1 ) | ( ~ A1 & ~ B2 ) | ( ~ A2 & ~ B1 ) | ( ~ A2 & ~ B2 );
endmodule
module AOI22xp5_ASAP7_75t_R (Y, A1, A2, B1, B2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  assign Y = ( ~ A1 & ~ B1 ) | ( ~ A1 & ~ B2 ) | ( ~ A2 & ~ B1 ) | ( ~ A2 & ~ B2 );
endmodule
module AOI311xp33_ASAP7_75t_R (Y, A1, A2, A3, B, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B;
  input wire C;
  assign Y = ( ~ A1 & ~ B & ~ C ) | ( ~ A2 & ~ B & ~ C ) | ( ~ A3 & ~ B & ~ C );
endmodule
module AOI31xp33_ASAP7_75t_R (Y, A1, A2, A3, B);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B;
  assign Y = ( ~ A1 & ~ B ) | ( ~ A2 & ~ B ) | ( ~ A3 & ~ B );
endmodule
module AOI31xp67_ASAP7_75t_R (Y, A1, A2, A3, B);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B;
  assign Y = ( ~ A1 & ~ B ) | ( ~ A2 & ~ B ) | ( ~ A3 & ~ B );
endmodule
module AOI321xp33_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire C;
  assign Y = ( ~ A1 & ~ B1 & ~ C ) | ( ~ A1 & ~ B2 & ~ C ) | ( ~ A2 & ~ B1 & ~ C ) | ( ~ A2 & ~ B2 & ~ C ) | ( ~ A3 & ~ B1 & ~ C ) | ( ~ A3 & ~ B2 & ~ C );
endmodule
module AOI322xp5_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, C1, C2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire C1;
  input wire C2;
  assign Y = ( ~ A1 & ~ B1 & ~ C1 ) | ( ~ A1 & ~ B1 & ~ C2 ) | ( ~ A1 & ~ B2 & ~ C1 ) | ( ~ A1 & ~ B2 & ~ C2 ) | ( ~ A2 & ~ B1 & ~ C1 ) | ( ~ A2 & ~ B1 & ~ C2 ) | ( ~ A2 & ~ B2 & ~ C1 ) | ( ~ A2 & ~ B2 & ~ C2 ) | ( ~ A3 & ~ B1 & ~ C1 ) | ( ~ A3 & ~ B1 & ~ C2 ) | ( ~ A3 & ~ B2 & ~ C1 ) | ( ~ A3 & ~ B2 & ~ C2 );
endmodule
module AOI32xp33_ASAP7_75t_R (Y, A1, A2, A3, B1, B2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  assign Y = ( ~ A1 & ~ B1 ) | ( ~ A1 & ~ B2 ) | ( ~ A2 & ~ B1 ) | ( ~ A2 & ~ B2 ) | ( ~ A3 & ~ B1 ) | ( ~ A3 & ~ B2 );
endmodule
module AOI331xp33_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  assign Y = ( ~ A1 & ~ B1 & ~ C1 ) | ( ~ A1 & ~ B2 & ~ C1 ) | ( ~ A1 & ~ B3 & ~ C1 ) | ( ~ A2 & ~ B1 & ~ C1 ) | ( ~ A2 & ~ B2 & ~ C1 ) | ( ~ A2 & ~ B3 & ~ C1 ) | ( ~ A3 & ~ B1 & ~ C1 ) | ( ~ A3 & ~ B2 & ~ C1 ) | ( ~ A3 & ~ B3 & ~ C1 );
endmodule
module AOI332xp33_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1, C2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  input wire C2;
  assign Y = ( ~ A1 & ~ B1 & ~ C1 ) | ( ~ A1 & ~ B1 & ~ C2 ) | ( ~ A1 & ~ B2 & ~ C1 ) | ( ~ A1 & ~ B2 & ~ C2 ) | ( ~ A1 & ~ B3 & ~ C1 ) | ( ~ A1 & ~ B3 & ~ C2 ) | ( ~ A2 & ~ B1 & ~ C1 ) | ( ~ A2 & ~ B1 & ~ C2 ) | ( ~ A2 & ~ B2 & ~ C1 ) | ( ~ A2 & ~ B2 & ~ C2 ) | ( ~ A2 & ~ B3 & ~ C1 ) | ( ~ A2 & ~ B3 & ~ C2 ) | ( ~ A3 & ~ B1 & ~ C1 ) | ( ~ A3 & ~ B1 & ~ C2 ) | ( ~ A3 & ~ B2 & ~ C1 ) | ( ~ A3 & ~ B2 & ~ C2 ) | ( ~ A3 & ~ B3 & ~ C1 ) | ( ~ A3 & ~ B3 & ~ C2 );
endmodule
module AOI333xp33_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1, C2, C3);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  input wire C2;
  input wire C3;
  assign Y = ( ~ A1 & ~ B1 & ~ C1 ) | ( ~ A1 & ~ B1 & ~ C2 ) | ( ~ A1 & ~ B1 & ~ C3 ) | ( ~ A1 & ~ B2 & ~ C1 ) | ( ~ A1 & ~ B2 & ~ C2 ) | ( ~ A1 & ~ B2 & ~ C3 ) | ( ~ A1 & ~ B3 & ~ C1 ) | ( ~ A1 & ~ B3 & ~ C2 ) | ( ~ A1 & ~ B3 & ~ C3 ) | ( ~ A2 & ~ B1 & ~ C1 ) | ( ~ A2 & ~ B1 & ~ C2 ) | ( ~ A2 & ~ B1 & ~ C3 ) | ( ~ A2 & ~ B2 & ~ C1 ) | ( ~ A2 & ~ B2 & ~ C2 ) | ( ~ A2 & ~ B2 & ~ C3 ) | ( ~ A2 & ~ B3 & ~ C1 ) | ( ~ A2 & ~ B3 & ~ C2 ) | ( ~ A2 & ~ B3 & ~ C3 ) | ( ~ A3 & ~ B1 & ~ C1 ) | ( ~ A3 & ~ B1 & ~ C2 ) | ( ~ A3 & ~ B1 & ~ C3 ) | ( ~ A3 & ~ B2 & ~ C1 ) | ( ~ A3 & ~ B2 & ~ C2 ) | ( ~ A3 & ~ B2 & ~ C3 ) | ( ~ A3 & ~ B3 & ~ C1 ) | ( ~ A3 & ~ B3 & ~ C2 ) | ( ~ A3 & ~ B3 & ~ C3 );
endmodule
module AOI33xp33_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  assign Y = ( ~ A1 & ~ B1 ) | ( ~ A1 & ~ B2 ) | ( ~ A1 & ~ B3 ) | ( ~ A2 & ~ B1 ) | ( ~ A2 & ~ B2 ) | ( ~ A2 & ~ B3 ) | ( ~ A3 & ~ B1 ) | ( ~ A3 & ~ B2 ) | ( ~ A3 & ~ B3 );
endmodule
module BUFx10_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module BUFx12_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module BUFx12f_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module BUFx16f_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module BUFx24_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module BUFx2_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module BUFx3_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module BUFx4_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module BUFx4f_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module BUFx5_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module BUFx6f_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module BUFx8_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module CKINVDCx10_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module CKINVDCx11_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module CKINVDCx12_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module CKINVDCx14_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module CKINVDCx16_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module CKINVDCx20_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module CKINVDCx5p33_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module CKINVDCx6p67_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module CKINVDCx8_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module CKINVDCx9p33_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module HB1xp67_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module HB2xp67_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module HB3xp67_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module HB4xp67_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = A;
endmodule
module INVx11_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module INVx13_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module INVx1_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module INVx2_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module INVx3_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module INVx4_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module INVx5_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module INVx6_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module INVx8_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module INVxp33_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module INVxp67_ASAP7_75t_R (Y, A);
  output wire Y;
  input wire A;
  assign Y = ~ A;
endmodule
module O2A1O1Ixp33_ASAP7_75t_R (Y, A1, A2, B, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  assign Y = ( ~ A1 & ~ A2 & ~ C ) | ( ~ B & ~ C );
endmodule
module O2A1O1Ixp5_ASAP7_75t_R (Y, A1, A2, B, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  assign Y = ( ~ A1 & ~ A2 & ~ C ) | ( ~ B & ~ C );
endmodule
module OA211x2_ASAP7_75t_R (Y, A1, A2, B, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  assign Y = ( A1 & B & C ) | ( A2 & B & C );
endmodule
module OA21x2_ASAP7_75t_R (Y, A1, A2, B);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  assign Y = ( A1 & B ) | ( A2 & B );
endmodule
module OA221x2_ASAP7_75t_R (Y, A1, A2, B1, B2, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C;
  assign Y = ( A1 & B1 & C ) | ( A1 & B2 & C ) | ( A2 & B1 & C ) | ( A2 & B2 & C );
endmodule
module OA222x2_ASAP7_75t_R (Y, A1, A2, B1, B2, C1, C2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C1;
  input wire C2;
  assign Y = ( A1 & B1 & C1 ) | ( A1 & B1 & C2 ) | ( A1 & B2 & C1 ) | ( A1 & B2 & C2 ) | ( A2 & B1 & C1 ) | ( A2 & B1 & C2 ) | ( A2 & B2 & C1 ) | ( A2 & B2 & C2 );
endmodule
module OA22x2_ASAP7_75t_R (Y, A1, A2, B1, B2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  assign Y = ( A1 & B1 ) | ( A1 & B2 ) | ( A2 & B1 ) | ( A2 & B2 );
endmodule
module OA31x2_ASAP7_75t_R (Y, A1, A2, A3, B1);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  assign Y = ( A1 & B1 ) | ( A2 & B1 ) | ( A3 & B1 );
endmodule
module OA331x1_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  assign Y = ( A1 & B1 & C1 ) | ( A1 & B2 & C1 ) | ( A1 & B3 & C1 ) | ( A2 & B1 & C1 ) | ( A2 & B2 & C1 ) | ( A2 & B3 & C1 ) | ( A3 & B1 & C1 ) | ( A3 & B2 & C1 ) | ( A3 & B3 & C1 );
endmodule
module OA331x2_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  assign Y = ( A1 & B1 & C1 ) | ( A1 & B2 & C1 ) | ( A1 & B3 & C1 ) | ( A2 & B1 & C1 ) | ( A2 & B2 & C1 ) | ( A2 & B3 & C1 ) | ( A3 & B1 & C1 ) | ( A3 & B2 & C1 ) | ( A3 & B3 & C1 );
endmodule
module OA332x1_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1, C2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  input wire C2;
  assign Y = ( A1 & B1 & C1 ) | ( A1 & B1 & C2 ) | ( A1 & B2 & C1 ) | ( A1 & B2 & C2 ) | ( A1 & B3 & C1 ) | ( A1 & B3 & C2 ) | ( A2 & B1 & C1 ) | ( A2 & B1 & C2 ) | ( A2 & B2 & C1 ) | ( A2 & B2 & C2 ) | ( A2 & B3 & C1 ) | ( A2 & B3 & C2 ) | ( A3 & B1 & C1 ) | ( A3 & B1 & C2 ) | ( A3 & B2 & C1 ) | ( A3 & B2 & C2 ) | ( A3 & B3 & C1 ) | ( A3 & B3 & C2 );
endmodule
module OA332x2_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1, C2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  input wire C2;
  assign Y = ( A1 & B1 & C1 ) | ( A1 & B1 & C2 ) | ( A1 & B2 & C1 ) | ( A1 & B2 & C2 ) | ( A1 & B3 & C1 ) | ( A1 & B3 & C2 ) | ( A2 & B1 & C1 ) | ( A2 & B1 & C2 ) | ( A2 & B2 & C1 ) | ( A2 & B2 & C2 ) | ( A2 & B3 & C1 ) | ( A2 & B3 & C2 ) | ( A3 & B1 & C1 ) | ( A3 & B1 & C2 ) | ( A3 & B2 & C1 ) | ( A3 & B2 & C2 ) | ( A3 & B3 & C1 ) | ( A3 & B3 & C2 );
endmodule
module OA333x1_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1, C2, C3);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  input wire C2;
  input wire C3;
  assign Y = ( A1 & B1 & C1 ) | ( A1 & B1 & C2 ) | ( A1 & B1 & C3 ) | ( A1 & B2 & C1 ) | ( A1 & B2 & C2 ) | ( A1 & B2 & C3 ) | ( A1 & B3 & C1 ) | ( A1 & B3 & C2 ) | ( A1 & B3 & C3 ) | ( A2 & B1 & C1 ) | ( A2 & B1 & C2 ) | ( A2 & B1 & C3 ) | ( A2 & B2 & C1 ) | ( A2 & B2 & C2 ) | ( A2 & B2 & C3 ) | ( A2 & B3 & C1 ) | ( A2 & B3 & C2 ) | ( A2 & B3 & C3 ) | ( A3 & B1 & C1 ) | ( A3 & B1 & C2 ) | ( A3 & B1 & C3 ) | ( A3 & B2 & C1 ) | ( A3 & B2 & C2 ) | ( A3 & B2 & C3 ) | ( A3 & B3 & C1 ) | ( A3 & B3 & C2 ) | ( A3 & B3 & C3 );
endmodule
module OA333x2_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1, C2, C3);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  input wire C2;
  input wire C3;
  assign Y = ( A1 & B1 & C1 ) | ( A1 & B1 & C2 ) | ( A1 & B1 & C3 ) | ( A1 & B2 & C1 ) | ( A1 & B2 & C2 ) | ( A1 & B2 & C3 ) | ( A1 & B3 & C1 ) | ( A1 & B3 & C2 ) | ( A1 & B3 & C3 ) | ( A2 & B1 & C1 ) | ( A2 & B1 & C2 ) | ( A2 & B1 & C3 ) | ( A2 & B2 & C1 ) | ( A2 & B2 & C2 ) | ( A2 & B2 & C3 ) | ( A2 & B3 & C1 ) | ( A2 & B3 & C2 ) | ( A2 & B3 & C3 ) | ( A3 & B1 & C1 ) | ( A3 & B1 & C2 ) | ( A3 & B1 & C3 ) | ( A3 & B2 & C1 ) | ( A3 & B2 & C2 ) | ( A3 & B2 & C3 ) | ( A3 & B3 & C1 ) | ( A3 & B3 & C2 ) | ( A3 & B3 & C3 );
endmodule
module OA33x2_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  assign Y = ( A1 & B1 ) | ( A1 & B2 ) | ( A1 & B3 ) | ( A2 & B1 ) | ( A2 & B2 ) | ( A2 & B3 ) | ( A3 & B1 ) | ( A3 & B2 ) | ( A3 & B3 );
endmodule
module OAI211xp5_ASAP7_75t_R (Y, A1, A2, B, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  input wire C;
  assign Y = ( ~ A1 & ~ A2 ) | ( ~ B ) | ( ~ C );
endmodule
module OAI21x1_ASAP7_75t_R (Y, A1, A2, B);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  assign Y = ( ~ A1 & ~ A2 ) | ( ~ B );
endmodule
module OAI21xp33_ASAP7_75t_R (Y, A1, A2, B);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  assign Y = ( ~ A1 & ~ A2 ) | ( ~ B );
endmodule
module OAI21xp5_ASAP7_75t_R (Y, A1, A2, B);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B;
  assign Y = ( ~ A1 & ~ A2 ) | ( ~ B );
endmodule
module OAI221xp5_ASAP7_75t_R (Y, A1, A2, B1, B2, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C;
  assign Y = ( ~ A1 & ~ A2 ) | ( ~ B1 & ~ B2 ) | ( ~ C );
endmodule
module OAI222xp33_ASAP7_75t_R (Y, A1, A2, B1, B2, C1, C2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  input wire C1;
  input wire C2;
  assign Y = ( ~ A1 & ~ A2 ) | ( ~ B1 & ~ B2 ) | ( ~ C1 & ~ C2 );
endmodule
module OAI22x1_ASAP7_75t_R (Y, A1, A2, B1, B2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  assign Y = ( ~ A1 & ~ A2 ) | ( ~ B1 & ~ B2 );
endmodule
module OAI22xp33_ASAP7_75t_R (Y, A1, A2, B1, B2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  assign Y = ( ~ A1 & ~ A2 ) | ( ~ B1 & ~ B2 );
endmodule
module OAI22xp5_ASAP7_75t_R (Y, A1, A2, B1, B2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire B1;
  input wire B2;
  assign Y = ( ~ A1 & ~ A2 ) | ( ~ B1 & ~ B2 );
endmodule
module OAI311xp33_ASAP7_75t_R (Y, A1, A2, A3, B1, C1);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire C1;
  assign Y = ( ~ A1 & ~ A2 & ~ A3 ) | ( ~ B1 ) | ( ~ C1 );
endmodule
module OAI31xp33_ASAP7_75t_R (Y, A1, A2, A3, B);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B;
  assign Y = ( ~ A1 & ~ A2 & ~ A3 ) | ( ~ B );
endmodule
module OAI31xp67_ASAP7_75t_R (Y, A1, A2, A3, B);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B;
  assign Y = ( ~ A1 & ~ A2 & ~ A3 ) | ( ~ B );
endmodule
module OAI321xp33_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, C);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire C;
  assign Y = ( ~ A1 & ~ A2 & ~ A3 ) | ( ~ B1 & ~ B2 ) | ( ~ C );
endmodule
module OAI322xp33_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, C1, C2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire C1;
  input wire C2;
  assign Y = ( ~ A1 & ~ A2 & ~ A3 ) | ( ~ B1 & ~ B2 ) | ( ~ C1 & ~ C2 );
endmodule
module OAI32xp33_ASAP7_75t_R (Y, A1, A2, A3, B1, B2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  assign Y = ( ~ A1 & ~ A2 & ~ A3 ) | ( ~ B1 & ~ B2 );
endmodule
module OAI331xp33_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  assign Y = ( ~ A1 & ~ A2 & ~ A3 ) | ( ~ B1 & ~ B2 & ~ B3 ) | ( ~ C1 );
endmodule
module OAI332xp33_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1, C2);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  input wire C2;
  assign Y = ( ~ A1 & ~ A2 & ~ A3 ) | ( ~ B1 & ~ B2 & ~ B3 ) | ( ~ C1 & ~ C2 );
endmodule
module OAI333xp33_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3, C1, C2, C3);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  input wire C1;
  input wire C2;
  input wire C3;
  assign Y = ( ~ A1 & ~ A2 & ~ A3 ) | ( ~ B1 & ~ B2 & ~ B3 ) | ( ~ C1 & ~ C2 & ~ C3 );
endmodule
module OAI33xp33_ASAP7_75t_R (Y, A1, A2, A3, B1, B2, B3);
  output wire Y;
  input wire A1;
  input wire A2;
  input wire A3;
  input wire B1;
  input wire B2;
  input wire B3;
  assign Y = ( ~ A1 & ~ A2 & ~ A3 ) | ( ~ B1 & ~ B2 & ~ B3 );
endmodule
module AND2x2_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( A & B );
endmodule
module AND2x4_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( A & B );
endmodule
module AND2x6_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( A & B );
endmodule
module AND3x1_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( A & B & C );
endmodule
module AND3x2_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( A & B & C );
endmodule
module AND3x4_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( A & B & C );
endmodule
module AND4x1_ASAP7_75t_R (Y, A, B, C, D);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign Y = ( A & B & C & D );
endmodule
module AND4x2_ASAP7_75t_R (Y, A, B, C, D);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign Y = ( A & B & C & D );
endmodule
module AND5x1_ASAP7_75t_R (Y, A, B, C, D, E);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  input wire E;
  assign Y = ( A & B & C & D & E );
endmodule
module AND5x2_ASAP7_75t_R (Y, A, B, C, D, E);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  input wire E;
  assign Y = ( A & B & C & D & E );
endmodule
module FAx1_ASAP7_75t_R (CON, SN, A, B, CI);
  output wire CON;
  output wire SN;
  input wire A;
  input wire B;
  input wire CI;
  assign CON = ( ~ A & ~ B ) | ( ~ A & ~ CI ) | ( ~ B & ~ CI );
  assign SN = ( A & B & ~ CI ) | ( A & ~ B & CI ) | ( ~ A & B & CI ) | ( ~ A & ~ B & ~ CI );
endmodule
module HAxp5_ASAP7_75t_R (CON, SN, A, B);
  output wire CON;
  output wire SN;
  input wire A;
  input wire B;
  assign CON = ( ~ A ) | ( ~ B );
  assign SN = ( A & B ) | ( ~ A & ~ B );
endmodule
module MAJIxp5_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( ~ A & ~ B ) | ( ~ A & ~ C ) | ( ~ B & ~ C );
endmodule
module MAJx2_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( A & B ) | ( A & C ) | ( B & C );
endmodule
module MAJx3_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( A & B ) | ( A & C ) | ( B & C );
endmodule
module NAND2x1_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( ~ A ) | ( ~ B );
endmodule
module NAND2x1p5_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( ~ A ) | ( ~ B );
endmodule
module NAND2x2_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( ~ A ) | ( ~ B );
endmodule
module NAND2xp33_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( ~ A ) | ( ~ B );
endmodule
module NAND2xp5_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( ~ A ) | ( ~ B );
endmodule
module NAND2xp67_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( ~ A ) | ( ~ B );
endmodule
module NAND3x1_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( ~ A ) | ( ~ B ) | ( ~ C );
endmodule
module NAND3x2_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( ~ A ) | ( ~ B ) | ( ~ C );
endmodule
module NAND3xp33_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( ~ A ) | ( ~ B ) | ( ~ C );
endmodule
module NAND4xp25_ASAP7_75t_R (Y, A, B, C, D);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign Y = ( ~ A ) | ( ~ B ) | ( ~ C ) | ( ~ D );
endmodule
module NAND4xp75_ASAP7_75t_R (Y, A, B, C, D);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign Y = ( ~ A ) | ( ~ B ) | ( ~ C ) | ( ~ D );
endmodule
module NAND5xp2_ASAP7_75t_R (Y, A, B, C, D, E);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  input wire E;
  assign Y = ( ~ A ) | ( ~ B ) | ( ~ C ) | ( ~ D ) | ( ~ E );
endmodule
module NOR2x1_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( ~ A & ~ B );
endmodule
module NOR2x1p5_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( ~ A & ~ B );
endmodule
module NOR2x2_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( ~ A & ~ B );
endmodule
module NOR2xp33_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( ~ A & ~ B );
endmodule
module NOR2xp67_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( ~ A & ~ B );
endmodule
module NOR3x1_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( ~ A & ~ B & ~ C );
endmodule
module NOR3x2_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( ~ A & ~ B & ~ C );
endmodule
module NOR3xp33_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( ~ A & ~ B & ~ C );
endmodule
module NOR4xp25_ASAP7_75t_R (Y, A, B, C, D);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign Y = ( ~ A & ~ B & ~ C & ~ D );
endmodule
module NOR4xp75_ASAP7_75t_R (Y, A, B, C, D);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign Y = ( ~ A & ~ B & ~ C & ~ D );
endmodule
module NOR5xp2_ASAP7_75t_R (Y, A, B, C, D, E);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  input wire E;
  assign Y = ( ~ A & ~ B & ~ C & ~ D & ~ E );
endmodule
module OR2x2_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( A ) | ( B );
endmodule
module OR2x4_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( A ) | ( B );
endmodule
module OR2x6_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( A ) | ( B );
endmodule
module OR3x1_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( A ) | ( B ) | ( C );
endmodule
module OR3x2_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( A ) | ( B ) | ( C );
endmodule
module OR3x4_ASAP7_75t_R (Y, A, B, C);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  assign Y = ( A ) | ( B ) | ( C );
endmodule
module OR4x1_ASAP7_75t_R (Y, A, B, C, D);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign Y = ( A ) | ( B ) | ( C ) | ( D );
endmodule
module OR4x2_ASAP7_75t_R (Y, A, B, C, D);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  assign Y = ( A ) | ( B ) | ( C ) | ( D );
endmodule
module OR5x1_ASAP7_75t_R (Y, A, B, C, D, E);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  input wire E;
  assign Y = ( A ) | ( B ) | ( C ) | ( D ) | ( E );
endmodule
module OR5x2_ASAP7_75t_R (Y, A, B, C, D, E);
  output wire Y;
  input wire A;
  input wire B;
  input wire C;
  input wire D;
  input wire E;
  assign Y = ( A ) | ( B ) | ( C ) | ( D ) | ( E );
endmodule
module TIEHIx1_ASAP7_75t_R (H);
  output wire H;
  assign H = 1'b1;
endmodule
module TIELOx1_ASAP7_75t_R (L);
  output wire L;
  assign L = 1'b0;
endmodule
module XNOR2x1_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( A & B ) | ( ~ A & ~ B );
endmodule
module XNOR2x2_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( A & B ) | ( ~ A & ~ B );
endmodule
module XNOR2xp5_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( A & B ) | ( ~ A & ~ B );
endmodule
module XOR2x1_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( A & ~ B ) | ( ~ A & B );
endmodule
module XOR2x2_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( A & ~ B ) | ( ~ A & B );
endmodule
module XOR2xp5_ASAP7_75t_R (Y, A, B);
  output wire Y;
  input wire A;
  input wire B;
  assign Y = ( A & ~ B ) | ( ~ A & B );
endmodule
module DFFASRHQNx1_ASAP7_75t_R (QN, CLK, D, RESETN, SETN);
  output wire QN;
  input wire CLK;
  input wire D;
  input wire RESETN;
  input wire SETN;
  reg IQN;
  wire IQNN = ~IQN;
  always @(posedge CLK or negedge SETN or negedge RESETN) begin
    if (~SETN) IQN <= 1'b0;
    else if (~RESETN) IQN <= 1'b1;
    else IQN <= ~ D;
  end
  assign QN = IQN;
endmodule
module DFFHQNx1_ASAP7_75t_R (QN, CLK, D);
  output wire QN;
  input wire CLK;
  input wire D;
  reg IQN;
  wire IQNN = ~IQN;
  always @(posedge CLK) begin
    IQN <= ~ D;
  end
  assign QN = IQN;
endmodule
module DFFHQNx2_ASAP7_75t_R (QN, CLK, D);
  output wire QN;
  input wire CLK;
  input wire D;
  reg IQN;
  wire IQNN = ~IQN;
  always @(posedge CLK) begin
    IQN <= ~ D;
  end
  assign QN = IQN;
endmodule
module DFFHQNx3_ASAP7_75t_R (QN, CLK, D);
  output wire QN;
  input wire CLK;
  input wire D;
  reg IQN;
  wire IQNN = ~IQN;
  always @(posedge CLK) begin
    IQN <= ~ D;
  end
  assign QN = IQN;
endmodule
module DFFHQx4_ASAP7_75t_R (Q, CLK, D);
  output wire Q;
  input wire CLK;
  input wire D;
  reg IQ;
  wire IQN = ~IQ;
  always @(posedge CLK) begin
    IQ <= D;
  end
  assign Q = IQ;
endmodule
module DFFLQNx1_ASAP7_75t_R (QN, CLK, D);
  output wire QN;
  input wire CLK;
  input wire D;
  reg IQN;
  wire IQNN = ~IQN;
  always @(negedge CLK) begin
    IQN <= ~ D;
  end
  assign QN = IQN;
endmodule
module DFFLQNx2_ASAP7_75t_R (QN, CLK, D);
  output wire QN;
  input wire CLK;
  input wire D;
  reg IQN;
  wire IQNN = ~IQN;
  always @(negedge CLK) begin
    IQN <= ~ D;
  end
  assign QN = IQN;
endmodule
module DFFLQNx3_ASAP7_75t_R (QN, CLK, D);
  output wire QN;
  input wire CLK;
  input wire D;
  reg IQN;
  wire IQNN = ~IQN;
  always @(negedge CLK) begin
    IQN <= ~ D;
  end
  assign QN = IQN;
endmodule
module DFFLQx4_ASAP7_75t_R (Q, CLK, D);
  output wire Q;
  input wire CLK;
  input wire D;
  reg IQ;
  wire IQN = ~IQ;
  always @(negedge CLK) begin
    IQ <= D;
  end
  assign Q = IQ;
endmodule
module DHLx1_ASAP7_75t_R (Q, CLK, D);
  output wire Q;
  input wire CLK;
  input wire D;
  reg IQ;
  wire IQN = ~IQ;
  always @* if (CLK) IQ = D;
  assign Q = IQ;
endmodule
module DHLx2_ASAP7_75t_R (Q, CLK, D);
  output wire Q;
  input wire CLK;
  input wire D;
  reg IQ;
  wire IQN = ~IQ;
  always @* if (CLK) IQ = D;
  assign Q = IQ;
endmodule
module DHLx3_ASAP7_75t_R (Q, CLK, D);
  output wire Q;
  input wire CLK;
  input wire D;
  reg IQ;
  wire IQN = ~IQ;
  always @* if (CLK) IQ = D;
  assign Q = IQ;
endmodule
module DLLx1_ASAP7_75t_R (Q, CLK, D);
  output wire Q;
  input wire CLK;
  input wire D;
  reg IQ;
  wire IQN = ~IQ;
  always @* if (~ CLK) IQ = D;
  assign Q = IQ;
endmodule
module DLLx2_ASAP7_75t_R (Q, CLK, D);
  output wire Q;
  input wire CLK;
  input wire D;
  reg IQ;
  wire IQN = ~IQ;
  always @* if (~ CLK) IQ = D;
  assign Q = IQ;
endmodule
module DLLx3_ASAP7_75t_R (Q, CLK, D);
  output wire Q;
  input wire CLK;
  input wire D;
  reg IQ;
  wire IQN = ~IQ;
  always @* if (~ CLK) IQ = D;
  assign Q = IQ;
endmodule
module ICGx1_ASAP7_75t_R (GCLK, CLK, ENA, SE);
  output wire GCLK;
  input wire CLK;
  input wire ENA;
  input wire SE;
endmodule
module ICGx2_ASAP7_75t_R (GCLK, CLK, ENA, SE);
  output wire GCLK;
  input wire CLK;
  input wire ENA;
  input wire SE;
endmodule
module ICGx2p67DC_ASAP7_75t_R (GCLK, CLK, ENA, SE);
  output wire GCLK;
  input wire CLK;
  input wire ENA;
  input wire SE;
endmodule
module ICGx3_ASAP7_75t_R (GCLK, CLK, ENA, SE);
  output wire GCLK;
  input wire CLK;
  input wire ENA;
  input wire SE;
endmodule
module ICGx4DC_ASAP7_75t_R (GCLK, CLK, ENA, SE);
  output wire GCLK;
  input wire CLK;
  input wire ENA;
  input wire SE;
endmodule
module ICGx4_ASAP7_75t_R (GCLK, CLK, ENA, SE);
  output wire GCLK;
  input wire CLK;
  input wire ENA;
  input wire SE;
endmodule
module ICGx5_ASAP7_75t_R (GCLK, CLK, ENA, SE);
  output wire GCLK;
  input wire CLK;
  input wire ENA;
  input wire SE;
endmodule
module ICGx5p33DC_ASAP7_75t_R (GCLK, CLK, ENA, SE);
  output wire GCLK;
  input wire CLK;
  input wire ENA;
  input wire SE;
endmodule
module ICGx6p67DC_ASAP7_75t_R (GCLK, CLK, ENA, SE);
  output wire GCLK;
  input wire CLK;
  input wire ENA;
  input wire SE;
endmodule
module ICGx8DC_ASAP7_75t_R (GCLK, CLK, ENA, SE);
  output wire GCLK;
  input wire CLK;
  input wire ENA;
  input wire SE;
endmodule
module SDFHx1_ASAP7_75t_R (QN, CLK, D, SE, SI);
  output wire QN;
  input wire CLK;
  input wire D;
  input wire SE;
  input wire SI;
  reg IQN;
  wire IQNN = ~IQN;
  always @(posedge CLK) begin
    IQN <= ( ~ D & ~ SE ) | ( ~ D & ~ SI ) | ( SE & ~ SI );
  end
  assign QN = IQN;
endmodule
module SDFHx2_ASAP7_75t_R (QN, CLK, D, SE, SI);
  output wire QN;
  input wire CLK;
  input wire D;
  input wire SE;
  input wire SI;
  reg IQN;
  wire IQNN = ~IQN;
  always @(posedge CLK) begin
    IQN <= ( ~ D & ~ SE ) | ( ~ D & ~ SI ) | ( SE & ~ SI );
  end
  assign QN = IQN;
endmodule
module SDFHx3_ASAP7_75t_R (QN, CLK, D, SE, SI);
  output wire QN;
  input wire CLK;
  input wire D;
  input wire SE;
  input wire SI;
  reg IQN;
  wire IQNN = ~IQN;
  always @(posedge CLK) begin
    IQN <= ( ~ D & ~ SE ) | ( ~ D & ~ SI ) | ( SE & ~ SI );
  end
  assign QN = IQN;
endmodule
module SDFHx4_ASAP7_75t_R (QN, CLK, D, SE, SI);
  output wire QN;
  input wire CLK;
  input wire D;
  input wire SE;
  input wire SI;
  reg IQN;
  wire IQNN = ~IQN;
  always @(posedge CLK) begin
    IQN <= ( ~ D & ~ SE ) | ( ~ D & ~ SI ) | ( SE & ~ SI );
  end
  assign QN = IQN;
endmodule
module SDFLx1_ASAP7_75t_R (QN, CLK, D, SE, SI);
  output wire QN;
  input wire CLK;
  input wire D;
  input wire SE;
  input wire SI;
  reg IQN;
  wire IQNN = ~IQN;
  always @(negedge CLK) begin
    IQN <= ( ~ D & ~ SE ) | ( ~ D & ~ SI ) | ( SE & ~ SI );
  end
  assign QN = IQN;
endmodule
module SDFLx2_ASAP7_75t_R (QN, CLK, D, SE, SI);
  output wire QN;
  input wire CLK;
  input wire D;
  input wire SE;
  input wire SI;
  reg IQN;
  wire IQNN = ~IQN;
  always @(negedge CLK) begin
    IQN <= ( ~ D & ~ SE ) | ( ~ D & ~ SI ) | ( SE & ~ SI );
  end
  assign QN = IQN;
endmodule
module SDFLx3_ASAP7_75t_R (QN, CLK, D, SE, SI);
  output wire QN;
  input wire CLK;
  input wire D;
  input wire SE;
  input wire SI;
  reg IQN;
  wire IQNN = ~IQN;
  always @(negedge CLK) begin
    IQN <= ( ~ D & ~ SE ) | ( ~ D & ~ SI ) | ( SE & ~ SI );
  end
  assign QN = IQN;
endmodule
module SDFLx4_ASAP7_75t_R (QN, CLK, D, SE, SI);
  output wire QN;
  input wire CLK;
  input wire D;
  input wire SE;
  input wire SI;
  reg IQN;
  wire IQNN = ~IQN;
  always @(negedge CLK) begin
    IQN <= ( ~ D & ~ SE ) | ( ~ D & ~ SI ) | ( SE & ~ SI );
  end
  assign QN = IQN;
endmodule
