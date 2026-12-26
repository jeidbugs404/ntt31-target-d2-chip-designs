# Derived from OpenROAD-flow-scripts flow/platforms/ihp-sg13g2/pdn.tcl
# (upstream sha256 23948fba518097ce45cbe202e97b6c7efcdc92c4d9fe811e847224c0a78be172 in ORFS container image
#  docker.io/openroad/orfs@sha256:d2a795471b95afc3e967874255d5e2c5d8b1605161a64e5c92e35cb8ba419071;
#  IHP-Open-PDK Apache License 2.0 / OpenROAD-flow-scripts BSD 3-Clause, see
#  r3/LICENSES/ORFS-LICENSE_BUILD_RUN_SCRIPTS.txt and NOTICE).
# Modifications (2026-12-26): added add_global_connection + global_connect for
# IHP SRAM macro power/ground pins (VDD!, VDDARRAY!, VSS!) and added
# CORE_macro_grid_1 connecting macro Metal4 stripes to TopMetal1.
####################################
# voltage domains & global connections (including IHP SRAM VDD!, VDDARRAY!, VSS!)
####################################
set_voltage_domain -name {CORE} -power {VDD} -ground {VSS}
add_global_connection -net {VDD} -inst_pattern {.*} -pin_pattern {^VDD$|^VDD!$|^VDDARRAY!$} -power
add_global_connection -net {VSS} -inst_pattern {.*} -pin_pattern {^VSS$|^VSS!$} -ground
global_connect
####################################
# standard cell grid (matches ihp-sg13g2/pdn.tcl)
####################################
define_pdn_grid -name {grid} -voltage_domains {CORE} -pins {TopMetal1 TopMetal2}
add_pdn_ring -grid {grid} -layers {TopMetal1 TopMetal2} -widths {5.0} -spacings {2.0} \
  -core_offsets {4.5} -connect_to_pads
add_pdn_stripe -grid {grid} -layer {Metal1} -width {0.44} -pitch {7.56} -offset {0} -followpins \
  -extend_to_core_ring
add_pdn_stripe -grid {grid} -layer {TopMetal1} -width {2.200} -pitch {75.6} -offset {13.600} \
  -extend_to_core_ring
add_pdn_stripe -grid {grid} -layer {TopMetal2} -width {2.200} -pitch {75.6} -offset {13.600} \
  -extend_to_core_ring
add_pdn_connect -grid {grid} -layers {Metal1 TopMetal1}
add_pdn_connect -grid {grid} -layers {TopMetal1 TopMetal2}
####################################
# macro power grid (connects SRAM Metal4 VDD!/VDDARRAY!/VSS! stripes up to TopMetal1)
####################################
define_pdn_grid -name {CORE_macro_grid_1} -voltage_domains {CORE} -macro \
  -orient {R0 R180 MX MY} -halo {2.0 2.0 2.0 2.0} -default -grid_over_boundary
add_pdn_connect -grid {CORE_macro_grid_1} -layers {Metal4 TopMetal1}
