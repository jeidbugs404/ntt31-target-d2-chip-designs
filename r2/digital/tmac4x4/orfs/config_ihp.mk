# OpenROAD-flow-scripts config for tmac4x4_top on IHP 130 nm SG13G2 (r2).
export PLATFORM        = ihp-sg13g2
export DESIGN_NAME     = tmac4x4_top
export DESIGN_NICKNAME = tmac4x4_ihp_sg13g2
export VERILOG_FILES   = $(R2_HOME)/digital/tmac4x4/tmac4x4.v
export SDC_FILE        = $(R2_HOME)/digital/tmac4x4/orfs/constraint.sdc

# Close r1 misses natively in-flow:
export REMOVE_CELLS_FOR_LEC = bondpad_70* sg13g2_IOPad*
export KLAYOUT_LVS_FILE     = $(R2_HOME)/digital/lvs/sg13g2_lvs_realign.py
export LEC_CHECK            = 1

export CORE_UTILIZATION = 30
export TNS_END_PERCENT  = 100
export USE_FILL         = 1
