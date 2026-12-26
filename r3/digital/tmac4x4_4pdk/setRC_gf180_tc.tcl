# GF180MCU Typical Corner (TC) layer parasitics wrapper.
# Upstream ORFS platforms/gf180/setRC.tcl calls `set_layer_rc -via Via1..Via4` under WC (16.845 Ohm)
# and BC (4.23 Ohm) but omits TC assuming gf180mcu_5LM_1TM_9K_9t_tech.lef defines cut-layer RESISTANCE,
# which causes PDNSim PSM-0020/PSM-0021 under CORNER=TC. Apply GF180's own 4.5 Ohm TC via resistance
# (the exact nominal value checked on lines 21 and 35 of upstream setRC.tcl).
source $::env(PLATFORM_DIR)/setRC.tcl
if { $::env(CORNER) eq "TC" } {
  set_layer_rc -via Via1 -resistance 4.5
  set_layer_rc -via Via2 -resistance 4.5
  set_layer_rc -via Via3 -resistance 4.5
  set_layer_rc -via Via4 -resistance 4.5
}
