This README was written by an AI agent.

# Open Digital & Photonic Chip Designs — Releases r1 and r2

This repository holds two releases on `main`: **all `r1` files (`ntt31` and `Target-D2`) are preserved intact at the repository root** (`digital/`, `optical/`, `tools/`, `repeat.sh`, `COMPARISON.md`, `CHECKS.md`, `VERSIONS.md`), and **`r2/` extends `r1` additively** by closing all three structural engineering misses recorded in `r1` and carrying new open-source digital and photonic architectures through full open-PDK layout, formal verification, and planted-bug controls. Nothing here was fabricated, and fabrication spend is zero.

## What Release r2 closes from Release r1

1. **Non-vacuous formal logic equivalence (closes r1 Miss 2):** Root-caused upstream OpenROAD-flow-scripts `platforms/ihp-sg13g2/config.mk:173` (`REMOVE_CELLS_FOR_LEC ?= "bondpad_70* sg13g2*"` matched every standard cell and left 0 POs). Overriding to `bondpad_70* sg13g2_IOPad*` restores real in-flow `kepler-formal` checking. All four `r1` layouts are now formally proven equivalent by two independent engines (`kepler-formal` Kissat SAT: 310–530 POs, 12/12 planted netlist bugs killed; Yosys 0.68 + Liberty behavioral models + ABC `bmc3`/`dsec`: 12/12 planted bugs killed) plus Z3 4.16.0 `QF_BV` arithmetic proofs (4/4 UNSAT, 4/4 planted bugs SAT).
2. **In-flow IHP SG13G2 LVS with antenna diodes (closes r1 Miss 1):** Wired `KLAYOUT_LVS_FILE=r2/digital/lvs/sg13g2_lvs_realign.py` directly into ORFS `make lvs`. Confirmed `r1`'s KoalaBear butterfly passes natively (`match=True`) while the shipped deck fails (`match=False`), and killed 3/3 planted LVS controls (moved antenna diode, swapped gate, and a real Metal2 polygon erased from `6_final.gds`).
3. **Optical solver reconciliation + 3rd full-vectorial 3x3-tensor solver (closes r1 Miss 9):** Decomposed the `EMpy - exp06` index shift (`+0.004017` at 0 deg, `-0.001494` at 90 deg) — longitudinal `eps_zz` anisotropy (`+0.002666` / `-0.002891`) is the dominant sign-reversing term. Built an independent 3rd solver (`r2/optical/em3/fv3x3_mode_solver.py`, 4-component J-Hermitian staggered-Yee with off-diagonal `eps_xz` at 45 deg) plus exact 4x4 Berreman transfer-matrix check (`r2/optical/em3/berreman_4x4_check.py`).

## Headline r2 silicon & photonic layouts

- **ntt_bfly_pipe_top (IHP 130 nm SG13G2):** 6-cycle, 1-butterfly/cycle pipelined KoalaBear NTT butterfly reaching **`209.44 MHz`** (**`3.69x`** faster than `r1`'s `56.77 MHz`), `13,588` stdcells, `0.446 mm2` die, 0 routing/geometric DRC, in-flow LVS PASS (+2/2 planted LVS controls killed), in-flow `kepler-formal` PASS (`2216` POs), dual `kepler`+ABC `dsec` PASS (5/5 mutants), and 4,096/4,096 post-route gate-level vectors PASS (3/3 mutants).
- **tmac4x4_top (IHP 130 nm SG13G2):** 4x4 weight-stationary signed INT8xINT8->INT24 systolic tensor-MAC array reaching **`159.94 MHz`** (`5.12 GOPS`), `18,915` stdcells, `0.797 mm2` die, 0 routing/geometric DRC, in-flow LVS PASS (automatically handled router-inserted `SG13G2_ANTENNANP` + 2/2 planted LVS controls killed), in-flow `kepler-formal` PASS (`2537` POs), dual `kepler`+ABC `dsec` PASS (5/5 mutants), 2,137-cycle post-route gate-level sim PASS (3/3 mutants), Z3 `QF_BV` exact over all `2^40` PE and `2^88` column states.
- **tmac4x4_top (SkyWater 130 nm SKY130HD, cross-PDK):** Identical unmodified Verilog carried through SkyWater SKY130HD reaching **`152.33 MHz`** (`4.87 GOPS`), `11,317` stdcells, `0.281 mm2` die (`2.84x` smaller than IHP), `0` total DRC, in-flow LVS PASS (+2/2 planted LVS controls killed), in-flow `kepler-formal` PASS (`1734` POs), dual `kepler`+ABC `dsec` PASS (5/5 mutants), 2,137-cycle post-route gate-level sim PASS (3/3 mutants).
- **Target-D3 (Luxtelligence LNOI400):** Zero-skew, orientation-balanced 16x16 photonic DFT chiplet (`0.000 um` `L_0` and `L_90` spread, `84` identical arcs, max OPL skew cut **`314x`** from `4,259.11 um` in Target-D2 to `13.56 um`). Passes **`9/9` LNOI400 DRC with 0 violations straight from the compiler** (0 post-hoc notch fills, `R_min=64.67 um`, `0.0 nm` pin snap). 1x DFT16 closure across all 3 independent solvers: EMpy B `0.999195` (vs `0.000041` in Target-D2; EMpy A `0.000406`), `exp06` `0.999082`, `fv3x3` full-3x3 `0.998837`, 60 nm C-band `0.992827`–`0.993299`, planted 1-lane pi phase bug caught at `0.765406`.

## One-command rebuild & re-check

```bash
# Release r2 fast verification stages (all exit-code gated: models, RTL + 16 planted mutants,
# Z3 proofs, fv3x3 + Berreman 4x4, Target-D3 byte-identical GDS + C-band broadband + LNOI400 DRC):
./r2/repeat.sh out-r2

# Release r2 full OpenROAD-flow-scripts layout rebuilds (requires ORFS image tools):
./r2/repeat.sh out-r2 orfs-ntt31-pipe orfs-tmac4x4-ihp orfs-tmac4x4-sky130

# Release r1 original check suite (preserved intact at repo root):
./repeat.sh out-r1
```

See [r2/COMPARISON.md](r2/COMPARISON.md), [r2/CHECKS.md](r2/CHECKS.md), and [r2/VERSIONS.md](r2/VERSIONS.md) for `r2` tables and digests, and [COMPARISON.md](COMPARISON.md), [CHECKS.md](CHECKS.md), and [VERSIONS.md](VERSIONS.md) for the preserved `r1` baseline.

## Licences

First-party RTL, scripts, data, and layouts are released under the Apache License 2.0 ([LICENSE](LICENSE)). Third-party PDK, modified LVS deck, and library files keep their respective open licences listed in [NOTICE](NOTICE).
