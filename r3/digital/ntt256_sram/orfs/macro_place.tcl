# Symmetric inward-facing placement for the two RM_IHPSG13_1P_256x64_c2_bm_bist macros (784.48 x 118.78 um)
# Bank 0 at bottom flipped MX (pins at y=158.78 facing up into central butterfly core)
# Bank 1 at top in R0 (pins at y=870.0 facing down into central butterfly core)
# Exact CoreSite (0.48 x 3.78 um) & Metal2 (0.48 x 0.42 um) track-aligned coordinates:
#   x = 270 * 0.48 = 129.60, y0 = 11 * 3.78 = 41.58, y1 = 231 * 3.78 = 873.18
place_macro -macro_name u_sram_bank0 -location {129.60 41.58} -orientation MX
place_macro -macro_name u_sram_bank1 -location {129.60 873.18} -orientation R0
