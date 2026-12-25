# Release r2 Verification & Comparison Tables

Every number below is extracted programmatically from the recorded JSON files in this repository.

## 1. Digital Silicon Summary (Post-Route OpenROAD-flow-scripts)

| Block | Process | Std cells | Die (mm2) | Max clock (MHz) | DRC | LVS | Formal LEC |
|---|---|---:|---:|---:|---|---|---|
| `ntt_bfly_top` (r1, 1-cycle) | IHP SG13G2 | 13,296 | 0.421 | 56.77 | 0 geom (4 dens) | PASS (realign) | PASS (530 POs, r2 fix) |
| `ntt_bfly_pipe_top` (r2, 6-cycle) | IHP SG13G2 | 13,588 | 0.446 | 209.44 | 0 geom (5 dens) | PASS in-flow (+2/2 mut) | PASS in-flow (2216 POs) |
| `tmac4x4_top` (r2, 4x4 INT8 MAC) | IHP SG13G2 | 18,915 | 0.797 | 159.94 | 0 geom (10 dens) | PASS in-flow (+2/2 mut) | PASS in-flow (2537 POs) |
| `tmac4x4_top` (r2, cross-PDK) | SkyWater SKY130HD | 11,317 | 0.281 | 152.33 | 0 geom (0 total) | PASS in-flow (+2/2 mut) | PASS in-flow (1734 POs) |

## 2. Optical Mode-Index Discrepancy Decomposition (1.55 um LNOI400 Rib)

| Term | 0 deg | 90 deg |
|---|---:|---:|
| `exp06` (semi-vec isotropic, 4x4 subpixel) | 1.791290 | 1.855420 |
| `EMpy - exp06` total | +0.004017 | -0.001494 |
| Longitudinal `eps_zz` anisotropy (`n_o^2` vs `n_e^2`) | +0.002666 | -0.002891 |
| Vertical `eps_yy` anisotropy | +0.000166 | 0.000000 |
| 4x4 subpixel vs staircase | -0.000306 | -0.000326 |
| Full-vectorial vs semi-vectorial Stern (isotropic, subpix4) | +0.000896 | +0.001057 |
| 3rd solver `fv3x3` (12.5 nm graded, full 3x3 tensor) | 1.795159 | 1.853760 |

At 45 deg, off-diagonal `eps_xz` with lateral walk-off confinement shifts `n_eff` by `+0.000374` relative to diagonal-only (`fv3x3` 30 nm), independently confirmed by exact 4x4 Berreman transfer-matrix theory (`+0.000436` at `kx*/k0 = +0.066228`).

## 3. Target-D2 (r1) vs Target-D3 (r2) Cross-Solver 16x16 Closure

| Solver / Perturbation | Target-D2 1x | Target-D3 1x | Target-D3 2x |
|---|---:|---:|---:|
| `exp06` (semi-vec isotropic) | 0.999110 | 0.999082 | 0.997096 |
| `EMpy` A (full-vec diagonal, 25 nm) | 0.000406 | 0.999195 | 0.997315 |
| `EMpy` B (full-vec diagonal, 12.5 nm) | 0.000041 | 0.999195 | 0.997315 |
| `fv3x3` (3rd solver, full 3x3 incl. `eps_xz`) | — | 0.998837 | 0.996619 |
| Uniform shift `+0.005` / `-0.005` | collapsed | 0.999119 / 0.999131 | 0.997167 / 0.997191 |
| Anisotropy `+20%` | collapsed | 0.997834 | 0.994665 |
| Broadband `1.52 / 1.55 / 1.58 um` | — | 0.992827 / 0.999195 / 0.993299 | 0.984941 / 0.997315 / 0.985822 |
| Planted 1-lane pi phase bug | — | 0.765406 | 0.585503 |
