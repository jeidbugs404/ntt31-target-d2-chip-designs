# OpenROAD-flow-scripts design config for SPEC-ntt31 (flow-r1). One file serves every variant:
#   NTT31_TOP=mont_mul_top|ntt_bfly_top   NTT31_FIELD=koalabear|babybear   NTT31_SPARSE=1|0
# NTT31_HOME is the flow-r1 folder; the RTL is NTT31_HOME/work-rtl/ntt31.v (simulated against the model's vectors).
export PLATFORM        = ihp-sg13g2
export DESIGN_NAME     = $(NTT31_TOP)
export DESIGN_NICKNAME = ntt31_$(NTT31_TOP)_$(NTT31_FIELD)_s$(NTT31_SPARSE)
export VERILOG_FILES   = $(NTT31_HOME)/work-rtl/ntt31.v
export SDC_FILE        = $(NTT31_HOME)/orfs-ntt31/constraint.sdc

# SPEC-ntt31: p = 2^31 - 2^K + 1 and NPRIME = -p^-1 mod 2^32 = p - 2, written in decimal so no quote reaches a shell.
ifeq ($(NTT31_FIELD),koalabear)
export VERILOG_TOP_PARAMS = P 2130706433 NPRIME 2130706431 SPARSE $(NTT31_SPARSE) K 24
else ifeq ($(NTT31_FIELD),babybear)
export VERILOG_TOP_PARAMS = P 2013265921 NPRIME 2013265919 SPARSE $(NTT31_SPARSE) K 27
else
$(error NTT31_FIELD must be koalabear or babybear)
endif

# Same recipe for every variant; settings follow the platform's gcd example where they apply.
export CORE_UTILIZATION = 40
export TNS_END_PERCENT  = 100
export USE_FILL         = 1
