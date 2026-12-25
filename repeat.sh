#!/bin/bash
# repeat.sh: rebuild and re-check both designs in this folder, and compare every result with the recorded one.
#
# usage: ./repeat.sh OUT_DIR [STAGE ...]
#   With no STAGE every stage runs, in the order below (several hours on one CPU core; CHECKS.md has our times).
#   Each stage writes only OUT_DIR/<stage>/ (which must be new or empty) and ends it with a RESULT file (PASS or
#   FAIL lines); later stages read earlier stages' folders. The exit status is 0 only when every stage that ran passed.
#
# Stages:
#   model                 regenerate the test vectors from the Python model (byte compare), model self-test, and
#                         the model's mutants (each must make the self-test fail)
#   rtl                   16 RTL simulations of ntt31.v against the vectors (Icarus Verilog)
#   rtl-mutants           19 cases (changed RTL, damaged vectors, parameter settings): every wrong one must be
#                         rejected by the RTL check
#   orfs-<design>         OpenROAD-flow-scripts from RTL to GDS, then DRC and LVS, for each design in DESIGNS
#   gl-<design>           the rebuilt netlist against the vectors, plus three negative controls that must fail
#   lvs-realign           ORFS's IHP LVS deck with one added step (align again after simplifying), made from the
#                         flow's own deck: every rebuilt layout must match, two planted netlist errors must not
#   digital-compare       rebuilt against recorded: metrics, netlists byte for byte, GDS geometry, metal density
#   optical-build         exp09 layout -> r2 (GDSII record fix) -> joint fills -> r3, each compared byte for byte
#   optical-deck          the rule deck's own tests (planted violations), then the deck on the rebuilt r3
#   optical-em            EMpy mode solves (0/90 and 45 degrees, meshes A and B) against the recorded indices
#   optical-closure       the 16x16 closure with the rebuilt indices, against the recorded closure
#   optical-metal-width   the explanation of the exp07 metal 'minimum width', against the recorded one
#   optical-pictures      the layout pictures, against the recorded ones
#   summary               one line per stage
#
# Environment (the defaults fit the OpenROAD-flow-scripts docker image named in VERSIONS.md):
#   ORFS_ROOT     folder that holds OpenROAD-flow-scripts/flow (default /)
#   ORFS_TOOLBIN  folder with openroad, yosys and python3 for the flow (default: links made from PATH)
#   IVLROOT       Icarus Verilog 12 is IVLROOT/usr/bin/iverilog with IVLROOT/usr/lib/x86_64-linux-gnu/ivl (default /)
#   PYTHON        python3 with the klayout and numpy modules (default python3)
#   MODEL_PYTHON  a python3 that honours -I, for the model and its mutants (default: PYTHON)
#   EXTRA_SITE    colon-separated folders put first on Python's path for EMpy and scipy (default: none)
set -u
REL=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
[ $# -ge 1 ] || { sed -n '2,34p' "${BASH_SOURCE[0]}"; exit 2; }
mkdir -p "$1" || exit 2
OUT=$(cd "$1" && pwd); shift
PY=${PYTHON:-python3}; MPY=${MODEL_PYTHON:-$PY}; IVL=${IVLROOT:-/}; ORFS_ROOT=${ORFS_ROOT:-/}
export EXTRA_SITE=${EXTRA_SITE:-}
DG=$REL/digital; OP=$REL/optical; TLG=$OP/upstream/tensor-light-geometry; LXT=$TLG/exp05/refs/lxt_pdk_gf
R2=LNOI400_TLG_TargetD2_Chiplet_M16_r2.gds; R3=LNOI400_TLG_TargetD2_Chiplet_M16_r3.gds
CMP="$PY -B $REL/tools/compare_json.py"
DESIGNS="mont_mul_top-koalabear-s1 ntt_bfly_top-koalabear-s1 mont_mul_top-babybear-s1 mont_mul_top-babybear-s0"
ALL="model rtl rtl-mutants"
for d in $DESIGNS; do ALL="$ALL orfs-$d"; done
for d in $DESIGNS; do ALL="$ALL gl-$d"; done
ALL="$ALL lvs-realign digital-compare optical-build optical-deck optical-em optical-closure optical-metal-width"
ALL="$ALL optical-pictures"

say() { echo "$1 ${*:2}" | tee -a "$S/RESULT"; }
# check NAME CONDITION...: run the condition (a command), record PASS or FAIL for NAME
check() { local n=$1; shift; if "$@" > /dev/null 2>&1; then say PASS "$n"; else say FAIL "$n"; fi; }
has() { grep -q -- "$1" "$2"; }
needs() { for x in "$@"; do grep -q '^PASS' "$OUT/$x/RESULT" 2>/dev/null && ! grep -q '^FAIL' "$OUT/$x/RESULT" ||
  { say FAIL "needs stage $x to have passed"; return 1; }; done; }
design() {  # sets top field sp kind tb nick run for design name $1
  top=${1%%-*}; local rest=${1#*-}; field=${rest%-s*}; sp=${1##*-s}
  case $top in mont_mul_top) kind=mul;; ntt_bfly_top) kind=bfly;; *) return 1;; esac
  tb=tb_${kind}_top.v; nick=ntt31_${top}_${field}_s$sp; run=$1-r1
}
toolbin() {
  if [ -n "${ORFS_TOOLBIN:-}" ]; then TB=$ORFS_TOOLBIN; return; fi
  TB=$S/toolbin; mkdir -p "$TB"
  for t in openroad yosys python3; do ln -sf "$(command -v $t)" "$TB/$t"; done
}

stage() {
  STAGE=$1; S=$OUT/$STAGE
  if [ -d "$S" ] && [ -n "$(ls -A "$S")" ]; then echo "stage $STAGE: $S is not empty, refusing"; return 2; fi
  mkdir -p "$S" || return 2
  echo "== $STAGE start $(date -u +%FT%TZ)"
  case $STAGE in
  model)
    (cd "$S" && $MPY -I -B "$DG/work-model/ntt31_model.py" --selftest > selftest.log 2>&1)
    check "model self-test" has '^SELFTEST PASS' "$S/selftest.log"
    (cd "$S" && $MPY -I -B "$DG/work-model/mutants.py" > mutants.log 2>&1)
    check "model mutants (control passes, every non-equivalent mutant killed)" \
      has '^MODEL-MUT-SUMMARY control=ok mutants=7 killed=6 non-equivalent-survivors=0$' "$S/mutants.log"
    mkdir -p "$S/vectors" && $MPY -I -B "$DG/work-model/ntt31_model.py" --write-vectors "$S/vectors" > "$S/vectors.log" 2>&1
    (cd "$S/vectors" && sha256sum vec_*.hex | sort -k2) > "$S/vectors.sha256"
    (cd "$DG/vectors-r1" && sha256sum vec_*.hex | sort -k2) > "$S/recorded.sha256"
    check "vectors regenerated byte for byte (4 files)" cmp "$S/vectors.sha256" "$S/recorded.sha256" ;;
  rtl)
    mkdir -p "$S/logs" "$S/work"
    WORK=$S/work bash "$DG/tools/sim_rtl.sh" "$DG/work-rtl" "$DG/vectors-r1" "$IVL" "$S/logs" > "$S/sim_rtl.log" 2>&1
    check "RTL simulations 16/16 pass" has '^SIM-SUMMARY pass=16 total=16$' "$S/sim_rtl.log" ;;
  rtl-mutants)
    mkdir -p "$S/work"
    WORK=$S/work $PY -B "$DG/tools/mut_rtl.py" "$DG/work-rtl" "$DG/vectors-r1" "$IVL" "$S" > "$S/mut_rtl.log" 2>&1
    check "RTL check: 19 cases, every wrong one rejected" \
      has '^MUT-SUMMARY cases=19 non-equivalent-survivors=0$' "$S/mut_rtl.log" ;;
  orfs-*)
    design "${STAGE#orfs-}" || { say FAIL "unknown design"; return 1; }
    toolbin; mkdir -p "$S/flow"
    bash "$DG/tools/run_orfs.sh" "$ORFS_ROOT" "$TB" "$DG/orfs-ntt31/config.mk" "$S/flow" NTT31_HOME="$DG" \
      NTT31_TOP=$top NTT31_FIELD=$field NTT31_SPARSE=$sp -- finish drc lvs > "$S/orfs.log" 2>&1
    check "ORFS finish, drc and lvs targets ran (rc 0)" has 'ORFS-END .* rc=0$' "$S/orfs.log"
    check "6_final.gds written" test -s "$S/flow/results/ihp-sg13g2/$nick/base/6_final.gds" ;;
  gl-*)
    design "${STAGE#gl-}" || { say FAIL "unknown design"; return 1; }
    needs "orfs-${STAGE#gl-}" || return 1
    PYTHON=$PY bash "$DG/tools/gl_sim.sh" "$OUT/orfs-${STAGE#gl-}/flow/results/ihp-sg13g2/$nick/base/6_final.v" \
      $top $field $sp $kind "$DG/work-rtl/$tb" "$DG/vectors-r1" "$IVL" "$DG/third_party/ihp-sg13g2" "$S/sim" \
      > "$S/gl.log" 2>&1
    check "rebuilt netlist 4096/4096, 3/3 negative controls fail" has '^GL-SIM PASS' "$S/gl.log" ;;
  lvs-realign)
    for d in $DESIGNS; do needs "orfs-$d" || return 1; done
    FL=$ORFS_ROOT/OpenROAD-flow-scripts/flow
    design ntt_bfly_top-koalabear-s1; BF=$OUT/orfs-ntt_bfly_top-koalabear-s1/flow
    $PY -B "$DG/tools/lvs_realign_prep.py" "$FL/platforms/ihp-sg13g2/lvs/sg13g2_lvs.py" \
      "$BF/objects/ihp-sg13g2/$nick/base/6_final_concat.cdl" "$S/prep" > "$S/prep.log" 2>&1
    check "re-aligned deck: the same edit of the flow's deck as recorded" \
      cmp "$DG/results/lvs-realign/prep/realign.diff" "$S/prep/realign.diff"
    cases="ctl-antenna-net=$BF/results/ihp-sg13g2/$nick/base/6_final.gds,$S/prep/ctl_antenna_net.cdl,$top,nomatch"
    cases="$cases ctl-gate-swap=$BF/results/ihp-sg13g2/$nick/base/6_final.gds,$S/prep/ctl_gate_swap.cdl,$top,nomatch"
    for d in $DESIGNS; do
      design $d; b=$OUT/orfs-$d/flow
      cases="$cases $d=$b/results/ihp-sg13g2/$nick/base/6_final.gds,$b/objects/ihp-sg13g2/$nick/base/6_final_concat.cdl,$top,match"
    done
    mkdir -p "$S/runs"
    PYTHON=$PY bash "$DG/tools/lvs_realign.sh" "$FL/util" "$S/prep" "$S/runs" $cases > "$S/lvs.log" 2>&1
    check "re-aligned LVS: all 4 layouts match, both planted netlist errors found" \
      has '^LVS-REALIGN-SUMMARY cases=6 not-as-expected=0$' "$S/lvs.log" ;;
  digital-compare)
    mkdir -p "$S/flow/orfs-runs"; runs=""
    for d in $DESIGNS; do
      needs "orfs-$d" || return 1
      design $d; ln -s "$OUT/orfs-$d/flow" "$S/flow/orfs-runs/$run"; runs="$runs $run"
    done
    $PY -B "$DG/tools/orfs_metrics.py" "$S/flow" "$DG/exp03/exp03_liberty_signoff.json" "$S/metrics.json" $runs \
      > "$S/metrics.log" 2>&1
    $CMP "$DG/results/metrics.json" "$S/metrics.json" > "$S/metrics.cmp" 2>&1
    check "metrics (area, timing, power, DRC count, LVS) equal to recorded" has '^SAME' "$S/metrics.cmp"
    for d in $DESIGNS; do
      design $d
      new=$OUT/orfs-$d/flow/results/ihp-sg13g2/$nick/base; old=$DG/results/orfs-runs/$run/results/ihp-sg13g2/$nick/base
      check "$d netlist 6_final.v byte for byte" cmp "$old/6_final.v" "$new/6_final.v"
      $PY -B "$REL/tools/gds_compare.py" "$old/6_final.gds.gz" "$new/6_final.gds" > "$S/gds-$d.log" 2>&1
      check "$d GDS geometry equal (XOR empty on every layer)" has '^GDS-SAME' "$S/gds-$d.log"
      $PY -B "$DG/tools/metal_density.py" "$new/6_final.gds" "$DG/third_party/ihp-sg13g2/sg13g2.map" \
        "$OUT/orfs-$d/flow/logs/ihp-sg13g2/$nick/base/6_report.json" | grep -E '^(DIE|DENSITY) ' > "$S/density-$d.txt"
      grep -E '^(DIE|DENSITY) ' "$DG/results/density/$run.txt" > "$S/density-$d.recorded"
      check "$d die area and metal density equal to recorded" cmp "$S/density-$d.recorded" "$S/density-$d.txt"
      check "$d drawn die equals the flow's reported die" grep -q '^DIE .* match=yes$' "$S/density-$d.txt"
    done ;;
  optical-build)
    $PY -B "$OP/build/gds_fix_strans.py" "$TLG/exp09/LNOI400_TLG_TargetD2_Chiplet_M16.gds" "$S/$R2" > "$S/strans.log" 2>&1
    check "r2 (STRANS fix of the exp09 layout) byte for byte" cmp "$OP/gds/$R2" "$S/$R2"
    $PY -B "$OP/build/notch_fills.py" "$S/$R2" "$S/fills.json" > "$S/fills.log" 2>&1
    $CMP "$OP/build/fills.json" "$S/fills.json" --ignore input > "$S/fills.cmp" 2>&1
    check "joint fills equal to recorded" has '^SAME' "$S/fills.cmp"
    $PY -B "$OP/build/gds_insert_r3.py" "$S/$R2" "$S/fills.json" "$S/$R3" > "$S/insert.log" 2>&1
    check "r3 (fills and labels inserted) byte for byte" cmp "$OP/gds/$R3" "$S/$R3"
    $PY -B "$OP/build/xor_check.py" "$S/$R2" "$S/$R3" "$S/fills.json" > "$S/xor.log" 2>&1
    check "r3 differs from r2 by exactly the fills (XOR check)" has 'XOR-CHECK PASS' "$S/xor.log" ;;
  optical-deck)
    needs optical-build || return 1
    $PY -B "$OP/deck/test_deck.py" "$OP/deck/lnoi400_deck.py" "$LXT/gds_ref/lnoi400" "$LXT/lnoi400/layers.yaml" \
      "$LXT/lnoi400/tech.py" > "$S/test_deck.log" 2>&1
    check "deck tests: 35 planted cases, 0 failures" has '^TEST-SUMMARY cases=35 failures=0$' "$S/test_deck.log"
    mkdir -p "$S/drc"
    bash "$OP/deck/run_deck.sh" "$OP/deck/lnoi400_deck.py" "$OUT/optical-build/$R3" "$S/drc" "$LXT/gds_ref/lnoi400" \
      "$LXT/lnoi400/layers.yaml" "$LXT/lnoi400/tech.py" > "$S/deck.log" 2>&1
    $CMP "$OP/drc/drc_summary.json" "$S/drc/drc_summary.json" --ignore elapsed_s,pdk_layers_sha256 > "$S/drc.cmp" 2>&1
    check "deck on rebuilt r3: same verdict and markers as recorded (PASS 9/9)" has '^SAME' "$S/drc.cmp"
    check "deck read the shipped process-kit files (same sha256 as recorded)" $PY -B -c '
import json, sys
a, b = (sorted(json.load(open(f))["pdk_layers_sha256"].values()) for f in sys.argv[1:3])
sys.exit(not a or a != b)' "$OP/drc/drc_summary.json" "$S/drc/drc_summary.json"
    check "deck verdict PASS" has '"verdict": "PASS"' "$S/drc/drc_summary.json" ;;
  optical-em)
    IGN=runtime_s,runtime_s_total,runtime_total_s,empy_version,numpy_version,scipy_version,python_version,empy_rib_sha256
    for r in SA:S,A B:B; do
      mkdir -p "$S/run-${r%%:*}"
      $PY -B "$OP/em/empy_rib.py" "$S/run-${r%%:*}" "${r#*:}" > "$S/run-${r%%:*}.log" 2>&1
      $CMP "$OP/em/results/run-${r%%:*}/results.json" "$S/run-${r%%:*}/results.json" --atol 1e-7 --ignore $IGN \
        > "$S/run-${r%%:*}.cmp" 2>&1
      check "EMpy ${r#*:} (0/90 deg) indices equal to recorded within 1e-7" has '^SAME' "$S/run-${r%%:*}.cmp"
    done
    for c in A B; do
      mkdir -p "$S/run-45$c"
      $PY -B "$OP/em/empy_45.py" "$OP/em/empy_rib.py" "$S/run-45$c" $c > "$S/run-45$c.log" 2>&1
      $CMP "$OP/em/results/run-45$c/results45.json" "$S/run-45$c/results45.json" --atol 1e-7 --ignore $IGN \
        > "$S/run-45$c.cmp" 2>&1
      check "EMpy 45 deg mesh $c index equal to recorded within 1e-7" has '^SAME' "$S/run-45$c.cmp"
    done ;;
  optical-closure)
    needs optical-build optical-em || return 1
    set -- $($PY -B -c '
import json, sys
o = sys.argv[1]
for m, s in (("A", "SA"), ("B", "B")):
    r = json.load(open(o + "/run-" + s + "/results.json"))["results"][m]["orientations"]
    n45 = json.load(open(o + "/run-45" + m + "/results45.json"))["neff_1550"]
    n0 = r["0deg"]["per_wavelength"]["1.55"]["fundamental"]["neff"]
    n90 = r["90deg"]["per_wavelength"]["1.55"]["fundamental"]["neff"]
    print("empy%s=%r,%r,%r" % (m, n0, n45, n90))
' "$OUT/optical-em")
    echo "indices: $*" > "$S/indices.txt"
    $PY -B "$OP/closure/closure_empy.py" "$TLG" "$OUT/optical-build/$R2" "$S" "$@" > "$S/closure.log" 2>&1
    $CMP "$OP/closure/closure.json" "$S/closure.json" --atol 2e-6 --ignore layout,verify_s > "$S/closure.cmp" 2>&1
    check "closure (fidelities, trims, sensitivity, route lengths) equal to recorded within 2e-6" has '^SAME' "$S/closure.cmp" ;;
  optical-metal-width)
    needs optical-build || return 1
    $PY -B "$OP/metal-width/metal_width_pair.py" "$TLG" "$OUT/optical-build/$R2" "$S/metal_width_pair.json" \
      > "$S/metal_width.log" 2>&1
    $CMP "$OP/metal-width/metal_width_pair.json" "$S/metal_width_pair.json" --ignore layout > "$S/metal_width.cmp" 2>&1
    check "metal-width explanation equal to recorded" has '^SAME' "$S/metal_width.cmp" ;;
  optical-pictures)
    needs optical-build || return 1
    $PY -B "$OP/pictures/render_d2.py" "$OUT/optical-build/$R2" "$OUT/optical-build/$R3" "$OUT/optical-build/fills.json" \
      "$S" > "$S/render.log" 2>&1
    $CMP "$OP/pictures/render.json" "$S/render.json" --ignore r2,r3 > "$S/render.cmp" 2>&1
    check "picture boxes and fill areas equal to recorded" has '^SAME' "$S/render.cmp"
    for p in "$OP"/pictures/*.png; do check "picture $(basename "$p") pixel for pixel" cmp "$p" "$S/$(basename "$p")"; done ;;
  summary)
    n=0; bad=0
    for st in $ALL; do
      n=$((n + 1))
      if [ ! -f "$OUT/$st/RESULT" ]; then echo "NOT-RUN $st" >> "$S/RESULT"; bad=$((bad + 1))
      elif grep -q '^FAIL' "$OUT/$st/RESULT"; then echo "FAIL $st" >> "$S/RESULT"; bad=$((bad + 1))
      else echo "PASS $st ($(grep -c '^PASS' "$OUT/$st/RESULT") checks)" >> "$S/RESULT"; fi
    done
    cat "$S/RESULT"
    echo "REPEAT-SUMMARY stages=$n not-passed=$bad"
    [ $bad = 0 ] && return 0 || return 1 ;;
  *) echo "unknown stage $STAGE"; return 2 ;;
  esac
  echo "== $STAGE end $(date -u +%FT%TZ)"
  ! grep -q '^FAIL' "$S/RESULT"
}

if [ $# -eq 0 ]; then set -- $ALL summary; fi
rc=0
for st in "$@"; do stage "$st" || rc=1; done
exit $rc
