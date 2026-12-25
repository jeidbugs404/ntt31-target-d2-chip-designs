# OpenROAD-flow-scripts config for tmac4x4_top on SkyWater 130 nm SKY130HD (r2 cross-PDK).
export PLATFORM        = sky130hd
export DESIGN_NAME     = tmac4x4_top
export DESIGN_NICKNAME = tmac4x4_sky130hd
export VERILOG_FILES   = $(R2_HOME)/digital/tmac4x4/tmac4x4.v
export SDC_FILE        = $(R2_HOME)/digital/tmac4x4/orfs/constraint.sdc

export LEC_CHECK        = 1
export CORE_UTILIZATION = 30
export TNS_END_PERCENT  = 100
