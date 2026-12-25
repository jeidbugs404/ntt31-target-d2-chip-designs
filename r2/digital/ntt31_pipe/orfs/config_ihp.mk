# OpenROAD-flow-scripts config for 6-cycle pipelined ntt_bfly_pipe_top (KoalaBear SPARSE=1) on IHP SG13G2.
export PLATFORM        = ihp-sg13g2
export DESIGN_NAME     = ntt_bfly_pipe_top
export DESIGN_NICKNAME = ntt31_bfly_pipe_koalabear_s1
export VERILOG_FILES   = $(R2_HOME)/digital/ntt31_pipe/ntt31_pipe.v
export SDC_FILE        = $(R2_HOME)/digital/ntt31_pipe/orfs/constraint.sdc

export VERILOG_TOP_PARAMS = P 2130706433 NPRIME 2130706431 SPARSE 1 K 24

export REMOVE_CELLS_FOR_LEC = bondpad_70* sg13g2_IOPad*
export KLAYOUT_LVS_FILE     = $(R2_HOME)/digital/lvs/sg13g2_lvs_realign.py
export LEC_CHECK            = 1

export CORE_UTILIZATION = 40
export TNS_END_PERCENT  = 100
export USE_FILL         = 1
