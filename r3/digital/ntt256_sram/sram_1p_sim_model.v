// sram_1p_sim_model.v — Behavioral model of IHP SG13G2 SRAM_1P_behavioral_bm_bist for RTL & GL simulation.
// Matches RM_IHPSG13_1P_256x64_c2_bm_bist_typ_1p20V_25C.lib active-high A_MEN, A_WEN, A_REN, A_BM polarity.
`timescale 1ns/1ps

module SRAM_1P_behavioral_bm_bist #(
    parameter P_DATA_WIDTH = 64,
    parameter P_ADDR_WIDTH = 8
) (
    input  wire                    A_CLK,
    input  wire                    A_MEN,
    input  wire                    A_WEN,
    input  wire                    A_REN,
    input  wire [P_ADDR_WIDTH-1:0] A_ADDR,
    input  wire                    A_DLY,
    input  wire [P_DATA_WIDTH-1:0] A_DIN,
    output reg  [P_DATA_WIDTH-1:0] A_DOUT,
    input  wire [P_DATA_WIDTH-1:0] A_BM,
    input  wire                    A_BIST_CLK,
    input  wire                    A_BIST_EN,
    input  wire                    A_BIST_MEN,
    input  wire                    A_BIST_WEN,
    input  wire                    A_BIST_REN,
    input  wire [P_ADDR_WIDTH-1:0] A_BIST_ADDR,
    input  wire [P_DATA_WIDTH-1:0] A_BIST_DIN,
    input  wire [P_DATA_WIDTH-1:0] A_BIST_BM
);
    localparam DEPTH = (1 << P_ADDR_WIDTH);
    reg [P_DATA_WIDTH-1:0] mem [0:DEPTH-1];
    integer i;
    initial begin
        A_DOUT = {P_DATA_WIDTH{1'b0}};
        for (i = 0; i < DEPTH; i = i + 1) mem[i] = {P_DATA_WIDTH{1'b0}};
    end

    always @(posedge A_CLK) begin
        if (A_MEN && !A_BIST_EN) begin
            if (A_WEN) begin
                mem[A_ADDR] <= (mem[A_ADDR] & ~A_BM) | (A_DIN & A_BM);
            end else if (A_REN) begin
                A_DOUT <= mem[A_ADDR];
            end
        end
    end
endmodule
