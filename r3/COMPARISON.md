# Release r3 — Results & Comparison Tables

## 1. Macro-SRAM 256-Point KoalaBear ZK-NTT Accelerator (`ntt256_sram_top`, IHP 130 nm SG13G2)

| Metric | Value |
|---|---|
| Architecture | 256-pt Pease constant-geometry ping-pong (`II=1`, `1,089` cycles/NTT, FWD + INV w/ multiplier-free `div256_koalabear`) |
| Hardened SRAM macros | `2x RM_IHPSG13_1P_256x64_c2_bm_bist` (`186,361 um2`, `CoreSite`-aligned) |
| Standard cells | `15,393` (`182,044 um2`) |
| Die area | `1.1025 mm2` (`1,050 x 1,050 um`) |
| Post-route Fmax | **`163.75 MHz`** (`+1.8932 ns` setup, `+0.0943 ns` hold on `8.0 ns` clock) |
| Throughput | `150.4k` 256-pt NTT/s (`6.65 us/NTT`) |
| Total power / PDNSim IR drop | `16.02 mW` / **`6.26 mV` (`0.52%`) VDD**, `3.76 mV` VSS |
| SDF 3.0 arcs | `33,101` interconnect + `50,546` IOPATH (`1ns`) |
| Routing & DRC | `0` DRT violations (`656,669 um` wirelength), `0` geometric DRC (`11` global density-fill markers only) |
| In-flow Kepler LEC | PASS (`3013` POs IDENTICAL at `4_rsz` & `6_final`) |
| Hierarchical SRAM LVS | PASS (`44`-layer foundry SRAM GDS XOR `0` diffs + planted XOR control killed; `347` pin-exact tags/bank; `3/3` controls killed) |
| Post-route 256-pt GL sim | PASS (`1,024/1,024` FWD/INV elements, `3` netlist mutants killed) |

## 2. 4-PDK Silicon Scaling Ladder (`tmac4x4_top`, identical unmodified Verilog, Typical Corner)

| PDK | Supply (V) | Std cells | Die (mm2) | Fmax (MHz) | Peak INT8 (GOPS) | Power (mW) | VDD IR (mV) | SDF IC arcs | LEC POs | GL mutants |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| GF180MCU (180 nm) | 5.00 | 8,968 | 1.06756 | **53.52** | 1.71 | 54.10 | 0.21 | 17,531 | 1734 | 3/3 |
| IHP SG13G2 (130 nm) | 1.20 | 18,915 | 0.79745 | **159.94** | 5.12 | 4.23 | 1.54 | 42,665 | 2537 | 3/3 |
| SKY130HD (130 nm) | 1.80 | 11,317 | 0.28057 | **152.33** | 4.88 | 3.79 | 0.08 | 17,923 | 1734 | 3/3 |
| ASAP7 (7 nm FinFET) | 0.70 | 12,705 | 0.00277 | **1100.67** | 35.22 | 2.41 | 1.69 | 22,272 | 1734 | 3/3 |

Scaling across 180 nm -> 7 nm on identical RTL: **`20.57x` Fmax**, **`385.4x` smaller die**, **`7947x` higher INT8 GOPS/mm2**.

## 3. Active EO Target-D4 Chiplet & First-Principles LNOI400 Physics

- **Target-D4 (`LNOI400_TLG_TargetD4_ActiveEO_M16.gds`):** 49 East-edge planar `21/0 TL` wirebond/RF probe pads (`32` signal `145x50 um` + `17` ground + `80 um` common ground bus), **`9/9` official LNOI400 DRC PASS** (`0.0 um2` overlap, `3/3` planted R7/R8/R9 metal DRC mutants caught), 3-solver optical closure `>= 0.999082`, C-band `1.52-1.58 um` closure `>= 0.992827`.
- **Coupled 2D Anisotropic Laplace + Complex-Au `fv3x3` EO:** Buried `tech.py` `21/0 TL` (`z=1.40 um`, `G=4.0 um`) gives `V_pi*L(PP) = 3.0527 V*cm` (`1-arm = 6.1053 V*cm`, `C_gsg = 0.0810 pF/mm`) and `alpha_Au = 3.1e-05 dB/cm` (vs `516.61 dB/cm` for on-slab `z=0.20 um`, `G=2.0 um`).
- **2D TE Maxwell FDFD Crossing:** Resonant MMI crossing (`Wm=2.00, Lm=13.50, Lt=1.50 um`) reaches `IL=0.1857 dB`, `XT=-72.72 dB` (vs `-43.70 dB` bare), `RL=-57.47 dB` (vs `-41.68 dB` bare).
- **Monarch-16 Thermal EO Compensation:** Across `+/-20 K` linear spatial thermal gradient, passive fidelity `0.0804` recovers to **`0.999958`** with 8-bit wrapped EO trim (`V_pi_PP = 14.28 V`; planted sign-flip bug drops to `0.0079`), plus `16/16` exact Hankel reflection permutations (`1.000000`).
