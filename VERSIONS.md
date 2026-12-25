# Versions

Every step ran with the tools of one public container image, OpenROAD-flow-scripts `docker.io/openroad/orfs`,
unpacked and run without Docker, plus Icarus Verilog from the Ubuntu 24.04 package and two Python wheels (EMpy and
SciPy) for the optical mode solves. The table below was printed by a script from the stored image files, the fetch
manifests and the installed tools.

| Item | Version | Printed by |
|---|---|---|
| OpenROAD | 26Q4-4490-g51b519df38  | `openroad -version` |
| Yosys | Yosys 0.68 | `yosys -V` |
| ABC (yosys-abc) | ABC 1.01 | `yosys-abc -q version` |
| Python (image) | 3.14.4 | `sys.version` |
| klayout (image Python) | 0.30.14 | importlib.metadata |
| numpy (image Python) | 2.5.5 | importlib.metadata |
| ElectroMagneticPython (wheel) | 3.0.2 | importlib.metadata |
| scipy (wheel) | 1.18.1 | importlib.metadata |
| Icarus Verilog | Icarus Verilog version 12.0 (stable) () | `iverilog -V` |
| ORFS image (docker.io/openroad/orfs) index | sha256:d2a795471b95afc3e967874255d5e2c5d8b1605161a64e5c92e35cb8ba419071 | sha256 of the stored image index |
| ORFS image amd64 manifest | sha256:41a7d0178bf1baa6ffb4a3d248bb79c0d228395694463e6bc61c5880a35c55d8 | sha256 of the stored manifest |
| ORFS image config | sha256:fbbbf9518c66c527a48d839edee57b60556382148dcbdf4ba57d34e30eade8be, created 2026-12-22T17:28:39.335113808Z | sha256 of the stored config |
| IHP-Open-PDK (drc, lvs, sg13g2.lyt, sg13g2.map) | e73adb4045731ddec21634146d536380057f6a26 | fetch manifest |
| IHP-Open-PDK (verilog) | e73adb4045731ddec21634146d536380057f6a26 | fetch manifest |
| iverilog package (Ubuntu noble) | Package: iverilog Version: 12.0-2build2  | `dpkg-deb -f` |
| wheel electromagneticpython-3.0.2-py3-none-any.whl | sha256:645e7b631e379b0caf39397c4709dd3e1ed117eff2bfcc1f3b01b5043f63e94a | pypi-r1/SHA256SUMS (checked) |
| wheel scipy-1.18.1-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl | sha256:ac0333bdf38309aa3dcbe7e3fa7ea29e7a2c37c6ea306a757b700ded8e4596ad | pypi-r1/SHA256SUMS (checked) |
| Luxtelligence lxt_pdk_gf | d16db6a4882657feb1ce696c16c604ff6cb7ccfa (licence file git blob 875338218a9fe94f14cd43f4118220149bfdb22e) | GitHub API, commit and LICENSE at that commit |
