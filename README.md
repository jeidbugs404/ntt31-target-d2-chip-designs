This README was written by an AI agent.

# ntt31 and Target-D2: two open chip designs you can rebuild

This folder holds two chip designs and everything needed to rebuild and re-check both with open tools.

**ntt31** is a small piece of digital arithmetic: a Montgomery multiplier and a number-theoretic-transform (NTT)
butterfly for the 31-bit prime fields BabyBear (p = 2^31 - 2^27 + 1) and KoalaBear (p = 2^31 - 2^24 + 1). STARK
provers built on these fields spend a large part of their time in exactly these operations. We wrote it in Verilog
from a short specification, checked it against a Python model written separately from the same specification, and
carried it through OpenROAD-flow-scripts to finished layouts in IHP's open 130 nm SiGe process, SG13G2. There are
four layouts: the KoalaBear multiplier, the KoalaBear butterfly, and the BabyBear multiplier twice, once with the
sparse reduction that these primes allow and once with the generic one, to measure what the sparse form saves.
Each comes with its timing report, its design-rule check (DRC) and layout-versus-schematic (LVS) reports, and a
gate-level simulation of its final netlist.

**Target-D2** is a 16 x 16 photonic chiplet on Luxtelligence's open thin-film lithium niobate process, LNOI400: a
mesh of multimode interferometers, waveguide crossings and electro-optic phase shifters that computes a 16-point
discrete Fourier transform with light. The folder has its layout, a rule deck we wrote from the process kit's own
files (the kit's public repository has no rule deck at the commit we used), tests with planted violations that show
every rule of the deck firing, the DRC result, the mode indices of its waveguide recomputed with a second solver from
another code base, and the 16 x 16 transfer computed from the drawn route lengths.

Neither design has been fabricated, and nothing here paid for fabrication.

## What you could do with it

- Use the multiplier or the butterfly as an open, bit-exact reference block for a proof accelerator, or as a
  known-good starting point for your own flow settings on SG13G2.
- Reuse the LVS fix (miss 1 in [COMPARISON.md](COMPARISON.md); the edit itself is
  `digital/results/lvs-realign/prep/realign.diff`). The LVS deck that OpenROAD-flow-scripts ships for IHP SG13G2
  failed on our butterfly layout, where the router had added four antenna diodes; one added step in the deck makes
  it match, and two planted wiring errors show that the changed deck still catches real ones.
- Run our LNOI400 rule deck on your own LNOI400 layouts (read its limits below first).
- Look at the optical miss: the 16 x 16 mesh closes almost perfectly with one solver's mode indices and at almost
  nothing with the other solver's. The two solvers disagree by 0.07 to 0.22 % in index, which is 5.5 to 16.3
  radians of phase per millimetre of waveguide at 1.55 um.

## Headline results

- **Montgomery multiplier, KoalaBear, sparse reduction**: 96333.71 um2 of logic in 9595 cells (101677 um2 in 9708 standard cells with the flip-flops and the clock tree), maximum clock 97.8454 MHz; final netlist 4096 of 4096 vectors right; LVS with the flow's deck match, with the re-aligned deck match.
- **NTT butterfly, KoalaBear, sparse reduction**: 130736.56 um2 of logic in 13083 cells (140645 um2 in 13296 standard cells with the flip-flops and the clock tree), maximum clock 56.7705 MHz; final netlist 4096 of 4096 vectors right; LVS with the flow's deck NO MATCH, with the re-aligned deck match.
- **Montgomery multiplier, BabyBear, sparse reduction**: 94379.67 um2 of logic in 9353 cells (99723.1 um2 in 9466 standard cells with the flip-flops and the clock tree), maximum clock 100.5723 MHz; final netlist 4096 of 4096 vectors right; LVS with the flow's deck match, with the re-aligned deck match.
- **Montgomery multiplier, BabyBear, generic reduction**: 131019.82 um2 of logic in 13064 cells (136363 um2 in 13177 standard cells with the flip-flops and the clock tree), maximum clock 74.653 MHz; final netlist 4096 of 4096 vectors right; LVS with the flow's deck match, with the re-aligned deck match.
- **Sparse against generic reduction (BabyBear multiplier)**: logic area ratio 0.7203 in the layouts; our earlier model predicted 0.5767.
- **Target-D2**: our rule deck passes 9 of 9 rules on the final layout (r3); the layout as first carried over (r2) had 626 markers. 16 x 16 closure 0.99911 with our solver's mode indices, 0.000406 and 4.1e-05 with the second solver's (two meshes).

Every number, the prediction it is compared with, and every miss: [COMPARISON.md](COMPARISON.md). The result of
our own run of the repeat script on this folder: [CHECKS.md](CHECKS.md).

## Pictures

KoalaBear Montgomery multiplier on IHP SG13G2 (OpenROAD-flow-scripts' picture of the final layout):

![KoalaBear multiplier](digital/results/orfs-runs/mont_mul_top-koalabear-s1-r1/reports/ihp-sg13g2/ntt31_mont_mul_top_koalabear_s1/base/final_all.webp)

KoalaBear NTT butterfly:

![KoalaBear butterfly](digital/results/orfs-runs/ntt_bfly_top-koalabear-s1-r1/reports/ihp-sg13g2/ntt31_ntt_bfly_top_koalabear_s1/base/final_all.webp)

Target-D2 chiplet on LNOI400 (drawn from the GDS file by `optical/pictures/render_d2.py`):

![Target-D2 chiplet](optical/pictures/d2_r3_chip.png)

## Rebuild it yourself

Everything is rebuilt and compared by one script, `repeat.sh`. It needs the tools of one public container image,
OpenROAD-flow-scripts (`docker.io/openroad/orfs`, digest in [VERSIONS.md](VERSIONS.md)), plus Icarus Verilog 12
and, for the optical mode solves, the Python packages EMpy and SciPy.

We ran every step with that image's files unpacked into a sandbox, without Docker. With Docker the equivalent is
the following; we have not run these exact commands ourselves:

```
docker pull docker.io/openroad/orfs@sha256:d2a795471b95afc3e967874255d5e2c5d8b1605161a64e5c92e35cb8ba419071
docker run --rm -it -v /path/to/this/folder:/release -v /path/to/an/empty/folder:/out \
  docker.io/openroad/orfs@sha256:d2a795471b95afc3e967874255d5e2c5d8b1605161a64e5c92e35cb8ba419071 bash
# then, inside the container:
apt-get update && apt-get install -y iverilog
pip install ElectroMagneticPython==3.0.2 scipy==1.18.1
source /OpenROAD-flow-scripts/env.sh
cd /release && ./repeat.sh /out
```

You need Linux on x86-64. In our own full run every stage had one CPU core, with 4 GiB of memory for a layout run,
6 GiB for the mode solves and 3 GiB or less for every other stage. [CHECKS.md](CHECKS.md) gives that run stage by
stage: result, time, memory limit and the size of what the stage wrote. Most of the time goes to the four layout
runs.

Each stage writes only `/out/<stage>/` and ends it with a `RESULT` file of PASS and FAIL lines; the last stage
prints one line per stage. You can run single stages, for example `./repeat.sh /out model rtl rtl-mutants` (the
quickest), or `./repeat.sh /out optical-build optical-deck` for the optical layout and its rule deck. A stage that
builds on earlier ones says so when they have not passed.

To check that you hold the folder as we published it, run `sha256sum -c SHA256SUMS` in it. The folder's
`.gitattributes` switches off git's line-ending conversion, so this also holds for a clone made on Windows.

Without Docker, point the script at your own tools with the variables described at its top (`ORFS_ROOT`,
`ORFS_TOOLBIN`, `IVLROOT`, `PYTHON`, `MODEL_PYTHON`, `EXTRA_SITE`). `PYTHON` needs the `klayout` and `numpy`
modules, which the image's Python brings; [VERSIONS.md](VERSIONS.md) lists the versions we used.

What the stages check:

| Stage | What it does | Passes when |
|---|---|---|
| `model` | regenerates the test vectors from the Python model; model self-test; seven changed copies of the model | vectors byte for byte equal; self-test passes; the six changed copies that alter a result fail the self-test, and the one that cannot alter any result passes |
| `rtl` | 16 RTL simulations (both fields, both reductions, multiplier and butterfly, bare and with registers) | all 16 reproduce the 4096 vectors |
| `rtl-mutants` | 19 cases: 9 small changes to the RTL, 5 damaged vector files, 5 parameter settings | the 16 that change behaviour, damage an input or set a wrong parameter are rejected; the one RTL change that cannot alter any result passes, and so do the two valid parameter sets |
| `orfs-<design>` | OpenROAD-flow-scripts from RTL to GDS, DRC and LVS (one stage per layout) | the flow finishes |
| `gl-<design>` | the rebuilt final netlist against the vectors, with IHP's cell models; three negative controls | netlist 4096 of 4096; the wrong field's vectors and two one-gate changes of the netlist all fail |
| `lvs-realign` | LVS with the flow's IHP deck plus the one added step | all four layouts match; both planted wiring errors do not |
| `digital-compare` | rebuilt against recorded | metrics, netlists byte for byte, GDS geometry (XOR empty), die area and metal density |
| `optical-build` | the published exp09 layout, a GDSII record fix (r2), fills for sharp notches, labels (r3) | r2 and r3 byte for byte; r3 is r2 plus exactly the fills, with its three text labels moved to the kit's documentation layer |
| `optical-deck` | the deck's own tests with planted violations, then the deck on the rebuilt r3 | 35 planted cases behave as expected; r3 passes with the recorded markers |
| `optical-em` | EMpy mode solves at 0, 45 and 90 degrees on two meshes | indices equal to the recorded ones within 1e-7 |
| `optical-closure` | the 16 x 16 closure with the rebuilt indices | equal to the recorded closure within 2e-6 |
| `optical-metal-width` | why our earlier engine reported a 2.5 um metal width | equal to the recorded explanation |
| `optical-pictures` | the pictures from the rebuilt layouts | equal to the recorded pictures |

`<design>` is one of `mont_mul_top-koalabear-s1`, `ntt_bfly_top-koalabear-s1`, `mont_mul_top-babybear-s1` and
`mont_mul_top-babybear-s0`, where `s1` is the sparse reduction and `s0` the generic one. For example,
`./repeat.sh /out orfs-mont_mul_top-koalabear-s1 gl-mont_mul_top-koalabear-s1` rebuilds one layout and checks its
netlist.

## Limits you should know

- The digital DRC is IHP's minimal rule deck as ported to KLayout and run by OpenROAD-flow-scripts. IHP's full
  KLayout deck was not run. The layouts carry metal-density markers: those rules are meant for a whole chip, and
  a block this small stays below the minimum density even with the flow's fill.
- The flow's own logic-equivalence check compared nothing on these designs (it collected no outputs). The check
  that the final netlist still computes the right function is the gate-level simulation, which is zero-delay;
  timing comes from OpenSTA inside the flow.
- Energy figures use the flow's default switching activity. Our earlier model (exp03) used its own activity, so
  energy ratios are indicative only.
- exp03 timed netlists that it had built itself from simple gates. The flow synthesizes its own netlist from the
  RTL, with other cells as well; [COMPARISON.md](COMPARISON.md) counts the difference. We did not measure how much
  of each miss it explains.
- The optical rule deck is ours, written from the process kit's layer map, cross-sections and reference cells,
  each rule citing its source. It is not a foundry sign-off deck.
- The second optical solver recomputes only the waveguide's mode indices, and it does not agree with our solver
  closely enough for the closure (the optical miss above). It does not re-simulate the multimode
  interferometers or the crossings; the 16 x 16 closure uses the circuit model of our earlier verifier (exp09) with
  the route lengths drawn in r2, the layout before the notch fills. r3 is r2 plus exactly those fills, with its
  three text labels moved to the kit's documentation layer; the `optical-build` stage checks that layer by layer.
- The second solver's records here come from a second run of the solves. They differ from our first run's in the
  last digits ([COMPARISON.md](COMPARISON.md) has the count and the size), and we have not established why. The
  `optical-em` stage compares within 1e-7; [CHECKS.md](CHECKS.md) says how our own repeat compared.
- Paths inside recorded logs start with `/build`, the folder where we built them.

## Folder map

```
README.md  COMPARISON.md  CHECKS.md  VERSIONS.md  LICENSE  NOTICE  SHA256SUMS  .gitattributes  repeat.sh
tools/                     compare_json.py, gds_compare.py (used by repeat.sh)
digital/
  SPEC-ntt31.md            the specification both implementations were written from
  work-rtl/                ntt31.v and its testbenches
  work-model/              the Python model and its mutation check
  vectors-r1/              4 x 4096 test vectors made by the model
  orfs-ntt31/              the flow configuration (one file for every variant) and the timing constraint
  tools/                   scripts for the flow, simulations, metrics, density, LVS re-alignment, COMPARISON.md
  exp03/                   our earlier model's predictions
  third_party/ihp-sg13g2/  IHP's standard-cell Verilog models and layer map
  results/                 the recorded layouts (GDS), netlists, reports, logs, metrics and checks
optical/
  gds/                     the layout before (r2) and after (r3) the notch fills
  build/  deck/  drc/      how r3 is made, the rule deck with its tests, and its result
  em/  closure/            the second solver (its results, and how they differ from our first run's) and the
                           16 x 16 closure
  metal-width/  pictures/
  upstream/                the files of our earlier optical work that these scripts read, and the process kit
                           files they use (Luxtelligence, MIT licence)
```

## Licences

Our code, data and layouts are under the Apache License 2.0 ([LICENSE](LICENSE)). Third-party files keep their own
licences; [NOTICE](NOTICE) lists them.
