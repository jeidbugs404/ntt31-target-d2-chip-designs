export PLATFORM         = ihp-sg13g2
export DESIGN_NAME      = ntt256_sram_top
export DESIGN_NICKNAME  = ntt256_sram_ihp_sg13g2
export VERILOG_FILES    = $(NTT256_HOME)/ntt256_sram_top.v \
                          $(NTT256_HOME)/ntt256_twiddle_rom.v \
                          $(NTT31_PIPE_HOME)/ntt31_pipe.v
export SDC_FILE         = $(NTT256_HOME)/orfs/constraint.sdc

# Hardened IHP SG13G2 256x64 single-port SRAM macro (all views: LEF, LIB, GDS, CDL)
SRAM_NAME               = RM_IHPSG13_1P_256x64_c2_bm_bist
export ADDITIONAL_LEFS  += $(PLATFORM_DIR)/lef/$(SRAM_NAME).lef
export ADDITIONAL_GDS   += $(PLATFORM_DIR)/gds/$(SRAM_NAME).gds
export ADDITIONAL_CDLS  += $(PLATFORM_DIR)/cdl/$(SRAM_NAME).cdl
export ADDITIONAL_TYP_LIBS  += $(PLATFORM_DIR)/lib/$(SRAM_NAME)_typ_1p20V_25C.lib
export ADDITIONAL_SLOW_LIBS += $(PLATFORM_DIR)/lib/$(SRAM_NAME)_slow_1p08V_125C.lib
export ADDITIONAL_FAST_LIBS += $(PLATFORM_DIR)/lib/$(SRAM_NAME)_fast_1p32V_m55C.lib

# Explicit symmetric die floorplan (1050 x 1050 um = 1.1025 mm2) with top/bottom facing SRAM macros
export DIE_AREA         = 0 0 1050 1050
export CORE_AREA        = 20 20 1030 1030
export MACRO_PLACEMENT_TCL = $(NTT256_HOME)/orfs/macro_place.tcl
export PDN_TCL          = $(NTT256_HOME)/orfs/pdn_sram.tcl
export MACRO_PLACE_HALO = 20 32
export PLACE_DENSITY    = 0.38
export ROUTING_LAYER_ADJUSTMENT = 0.25
export TNS_END_PERCENT  = 100
export USE_FILL         = 1

# Non-vacuous in-flow LEC (keeps all sg13g2 stdcells, blackboxes SRAM macros cleanly) + in-flow realigned LVS
export LEC_CHECK        = 1
export REMOVE_CELLS_FOR_LEC = bondpad_70* sg13g2_IOPad*
export KLAYOUT_LVS_FILE = $(R2_LVS_HOME)/sg13g2_lvs_realign.py
