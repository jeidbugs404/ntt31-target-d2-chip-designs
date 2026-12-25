# Tool Versions (Release r2, 2026-12-25)

- OpenROAD-flow-scripts container image: `docker.io/openroad/orfs@sha256:d2a795471b95afc3e967874255d5e2c5d8b1605161a64e5c92e35cb8ba419071`
  - OpenROAD: `26Q4-4490-g51b519df38`
  - Yosys: `0.68` (with `yosys-abc` `1.01`)
  - Kepler Formal: bundled in ORFS image (`kepler-formal`, Kissat SAT solver)
  - KLayout Python module: `0.30.14`
  - Python (ORFS image): `3.14.4` with `numpy 2.5.5`
- Additional open-source verification tools:
  - Icarus Verilog: `12.0`
  - Z3 Theorem Prover: `4.16.0`
  - SciPy: `1.18.1`
  - EMpy: `3.0.2`
