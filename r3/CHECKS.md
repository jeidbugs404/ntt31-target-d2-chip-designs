# Release r3 — Verification & Planted-Control Matrix

| Subsystem | Clean Check | Planted Controls Killed | Evidence File |
|---|---|---|---|
| `ntt256_sram_top` Z3 & RTL | `div256_2p31=unsat`, `pease_bijection_256=unsat`; 1,024 FWD/INV outputs (`1,089` cycles) | 2/2 Z3 planted SAT + 7/7 RTL mutants | `r3/digital/ntt256_sram/model_and_z3_ntt256.py`, `mut_ntt256_sram.py` |
| `ntt256_sram_top` Silicon & LEC | `163.75 MHz`, `0` DRT, `6.26 mV` VDD IR, `33,101` SDF IC arcs, `3,013` POs Kepler LEC | 3/3 post-route GL mutants | `r3/digital/ntt256_sram/results/audit_ntt256_sram.json`, `gl_sim_r3.json` |
| `ntt256_sram_top` Hierarchical SRAM LVS | 44-layer foundry SRAM GDS XOR `0` diffs; `347` pin-exact tags/bank MATCH (`46/46` circuits) | 1/1 planted 100 nm XOR box + 3/3 LVS mutants (`gate_swap`, `sram0_wen_ren_swap`, `sram1_addr01_swap`) | `r3/digital/ntt256_sram/results/lvs_sram_r3.json` |
| 4-PDK `tmac4x4_top` Scaling | GF180 (`53.52 MHz`), IHP (`159.94 MHz`), SKY130 (`152.33 MHz`), ASAP7 (`1100.67 MHz`); PDNSim IR + SDF 3.0 + Kepler LEC all 4 | 3/3 post-route GL mutants on all 4 PDKs | `r3/digital/tmac4x4_4pdk/results/tmac4x4_4pdk_summary.json` |
| Coupled EO Laplace + `fv3x3` | Analytic series capacitor err `< 1e-13`; `+/-10 V` asymmetry `1.28e-5` | 3/3 controls (`zero_r33`, `vacuum_rf_eps`, monotonic Au loss) | `r3/optical/eo_physics/eo_laplace_fv3x3_results.json` |
| 2D Maxwell FDFD Crossing | Straight `T=1.00012`, `RL=-83.2 dB`; MMI `XT=-72.72 dB` | Planted `1.125 um` air trench (`IL=1.66 dB`, `RL=-6.70 dB`) | `r3/optical/eo_physics/fdfd_crossing_results.json` |
| Active EO Target-D4 + Monarch-16 | `9/9` official LNOI400 DRC; 3-solver & C-band closure; 7/7 Monarch-16 checks | 3/3 planted R7/R8/R9 metal DRC mutants + thermal sign-flip bug | `r3/optical/target-d4/results/target_d4_verification.json`, `monarch_thermal_eo_results.json` |
