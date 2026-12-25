#!/bin/bash
# r2/repeat.sh: rebuild and re-check every r2 digital and optical deliverable, gating every step on exit status.
#
# usage: ./r2/repeat.sh OUT_DIR [STAGE ...]
# Fast stages (minutes, no ORFS P&R):
#   tmac-model tmac-rtl tmac-z3 ntt-pipe-rtl ntt-pipe-z3 optical-em3 optical-d3-build optical-d3-drc
# Full ORFS layout stages (require ORFS_ROOT + ORFS_TOOLBIN + KEPLER_FORMAL_EXE):
#   orfs-ntt31-pipe orfs-tmac4x4-ihp orfs-tmac4x4-sky130
#
# Environment:
#   PYTHON        python3 with klayout, numpy, scipy (default: python3)
#   IVLROOT       root holding usr/bin/iverilog & usr/lib/x86_64-linux-gnu/ivl (default: /)
#   Z3_BIN        z3 binary (default: z3)
#   ORFS_ROOT     root holding OpenROAD-flow-scripts/flow (default: /)
#   ORFS_TOOLBIN  dir with openroad, yosys, yosys-abc, python3 (default: /usr/bin)
#   KEPLER_FORMAL_EXE path to kepler-formal binary
#   EXTRA_SITE    optional colon-separated extra Python site-packages (scipy/EMpy)
set -u
R2=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd "$R2/.." && pwd)
[ $# -ge 1 ] || { sed -n '2,18p' "${BASH_SOURCE[0]}"; exit 2; }
mkdir -p "$1" || exit 2
OUT=$(cd "$1" && pwd); shift
PY=${PYTHON:-python3}
export IVLROOT=${IVLROOT:-/}
export Z3_BIN=${Z3_BIN:-z3}
export ORFS_ROOT=${ORFS_ROOT:-/}
export ORFS_TOOLBIN=${ORFS_TOOLBIN:-/usr/bin}
export KEPLER_FORMAL_EXE=${KEPLER_FORMAL_EXE:-$ORFS_ROOT/OpenROAD-flow-scripts/tools/install/kepler-formal/bin/kepler-formal}
export EXTRA_SITE=${EXTRA_SITE:-}

FAST="tmac-model tmac-rtl tmac-z3 ntt-pipe-rtl ntt-pipe-z3 optical-em3 optical-d3-build optical-d3-drc"
LXT=$REPO/optical/upstream/tensor-light-geometry/exp05/refs/lxt_pdk_gf

say() { echo "$1 ${*:2}" | tee -a "$S/RESULT"; }
run_step() {
  local n=$1 log=$2; shift 2
  "$@" > "$log" 2>&1
  local rc=$?
  if [ "$rc" -eq 0 ]; then say PASS "$n (exit 0)"; else say FAIL "$n (exit $rc)"; fi
  return "$rc"
}
check() { local n=$1; shift; if "$@" > /dev/null 2>&1; then say PASS "$n"; else say FAIL "$n"; fi; }
has() { grep -q -- "$1" "$2"; }

stage() {
  STAGE=$1; S=$OUT/$STAGE
  if [ -d "$S" ] && [ -n "$(ls -A "$S")" ]; then echo "stage $STAGE: $S not empty"; return 2; fi
  mkdir -p "$S" || return 2
  echo "== $STAGE start $(date -u +%FT%TZ)"
  case "$STAGE" in
  tmac-model)
    run_step "model_tmac4x4.py" "$S/model.log" "$PY" -B "$R2/digital/tmac4x4/model_tmac4x4.py" --self-test --gen "$S/vec_tmac4x4.txt"
    check "tmac4x4 model self-test + 2/2 model mutants" has "MODEL-SELFTEST PASS trials=10 model_mutants_killed=2/2" "$S/model.log"
    check "tmac4x4 regenerated vectors match recorded byte-for-byte" cmp "$R2/digital/tmac4x4/vec_tmac4x4.txt" "$S/vec_tmac4x4.txt" ;;
  tmac-rtl)
    run_step "mut_tmac4x4.py" "$S/mut.log" "$PY" -B "$R2/digital/tmac4x4/mut_tmac4x4.py"
    check "tmac4x4 RTL sim PASS + 8/8 planted mutants killed" has "TMAC4X4-MUTANTS-SUMMARY clean=PASS killed=8/8" "$S/mut.log" ;;
  tmac-z3)
    run_step "z3_prove_tmac4x4.py" "$S/z3.log" "$PY" -B "$R2/digital/tmac4x4/z3_prove_tmac4x4.py"
    check "tmac4x4 Z3 QF_BV 2^40 & 2^88 UNSAT + planted bug SAT" has "Z3-TMAC4X4 PASS" "$S/z3.log" ;;
  ntt-pipe-rtl)
    run_step "mut_ntt31_pipe.py" "$S/mut.log" "$PY" -B "$R2/digital/ntt31_pipe/mut_ntt31_pipe.py"
    check "ntt31_pipe 4/4 variants (4096 vec II=1) + 8/8 mutants killed" has "NTT31-PIPE-MUTANTS-SUMMARY clean=4/4 killed=8/8" "$S/mut.log" ;;
  ntt-pipe-z3)
    run_step "z3_prove_ntt31_pipe.py" "$S/z3.log" "$PY" -B "$R2/digital/ntt31_pipe/z3_prove_ntt31_pipe.py"
    check "ntt31_pipe Z3 bounds + exact t_asm==w*m + KoalaBear/BabyBear REDC UNSAT + 4/4 bugs SAT" has "Z3-NTT31-PIPE PASS" "$S/z3.log" ;;
  optical-em3)
    run_step "fv3x3_mode_solver.py --self-test" "$S/fv3x3.log" "$PY" -B "$R2/optical/em3/fv3x3_mode_solver.py" --self-test
    check "fv3x3 4-component J-Hermitian mode solver self-test PASS" has "FV3X3-SELFTEST PASS" "$S/fv3x3.log"
    run_step "berreman_4x4_check.py" "$S/berreman.log" "$PY" -B "$R2/optical/em3/berreman_4x4_check.py" "$S/berreman.json"
    check "exact 4x4 Berreman 45 deg anisotropic slab check PASS" has "BERREMAN-4X4 PASS" "$S/berreman.log" ;;
  optical-d3-build)
    run_step "compile_target_d3.py" "$S/compile.log" "$PY" -B "$R2/optical/target-d3/compile_target_d3.py" "$S"
    check "Target-D3 compiled GDS matches recorded byte-for-byte" cmp "$R2/optical/target-d3/LNOI400_TLG_TargetD3_ZeroSkew_M16_empyB.gds" "$S/LNOI400_TLG_TargetD3_ZeroSkew_M16_empyB.gds"
    check "Target-D3 >0.999 exp06 cross-solver closure" has "CLOSURE exp06_semivec       : 1x=0.999" "$S/compile.log"
    check "Target-D3 broadband C-band 1.52/1.55/1.58 um computed" has "BROADBAND wl=1.58um: 1x=0.993" "$S/compile.log"
    check "Target-D3 verification JSON written" test -s "$S/target_d3_empyB_verification.json" ;;
  optical-d3-drc)
    run_step "test_deck.py" "$S/test_deck.log" "$PY" -B "$REPO/optical/deck/test_deck.py" "$REPO/optical/deck/lnoi400_deck.py" "$LXT/gds_ref/lnoi400" "$LXT/lnoi400/layers.yaml" "$LXT/lnoi400/tech.py"
    check "LNOI400 DRC deck self-test (35 planted cases, 0 failures)" has "^TEST-SUMMARY cases=35 failures=0$" "$S/test_deck.log"
    mkdir -p "$S/drc"
    run_step "lnoi400_deck.py Target-D3" "$S/drc.log" "$PY" -B "$REPO/optical/deck/lnoi400_deck.py" "$R2/optical/target-d3/LNOI400_TLG_TargetD3_ZeroSkew_M16_empyB.gds" "$S/drc" --pdk-gds-dir "$LXT/gds_ref/lnoi400" --pdk-layers "$LXT/lnoi400/layers.yaml" "$LXT/lnoi400/tech.py"
    check "Target-D3 official LNOI400 DRC verdict PASS 9/9 (0 violations)" has "^VERDICT PASS 9/9" "$S/drc.log" ;;
  orfs-ntt31-pipe)
    run_step "ORFS ntt31_pipe IHP" "$S/orfs.log" bash "$R2/digital/tools/run_orfs.sh" "$ORFS_ROOT" "$ORFS_TOOLBIN" "$KEPLER_FORMAL_EXE" "$R2" "$R2/digital/ntt31_pipe/orfs/config_ihp.mk" "$S/flow" -- finish drc lvs
    check "ntt_bfly_pipe_top IHP SG13G2 ORFS finish+drc+lvs rc=0" has "ORFS-END .* rc=0" "$S/orfs.log" ;;
  orfs-tmac4x4-ihp)
    run_step "ORFS tmac4x4 IHP" "$S/orfs.log" bash "$R2/digital/tools/run_orfs.sh" "$ORFS_ROOT" "$ORFS_TOOLBIN" "$KEPLER_FORMAL_EXE" "$R2" "$R2/digital/tmac4x4/orfs/config_ihp.mk" "$S/flow" -- finish drc lvs
    check "tmac4x4_top IHP SG13G2 ORFS finish+drc+lvs rc=0" has "ORFS-END .* rc=0" "$S/orfs.log" ;;
  orfs-tmac4x4-sky130)
    run_step "ORFS tmac4x4 SKY130" "$S/orfs.log" bash "$R2/digital/tools/run_orfs.sh" "$ORFS_ROOT" "$ORFS_TOOLBIN" "$KEPLER_FORMAL_EXE" "$R2" "$R2/digital/tmac4x4/orfs/config_sky130.mk" "$S/flow" -- finish drc lvs
    check "tmac4x4_top SKY130HD ORFS finish+drc+lvs rc=0" has "ORFS-END .* rc=0" "$S/orfs.log" ;;
  summary)
    n=0; bad=0
    for st in $FAST; do
      n=$((n + 1))
      if [ ! -f "$OUT/$st/RESULT" ]; then echo "NOT-RUN $st" >> "$S/RESULT"; bad=$((bad + 1))
      elif grep -q '^FAIL' "$OUT/$st/RESULT"; then echo "FAIL $st" >> "$S/RESULT"; bad=$((bad + 1))
      else echo "PASS $st ($(grep -c '^PASS' "$OUT/$st/RESULT") checks)" >> "$S/RESULT"; fi
    done
    cat "$S/RESULT"
    echo "REPEAT-R2-SUMMARY stages=$n not-passed=$bad"
    [ $bad = 0 ] && return 0 || return 1 ;;
  *) echo "unknown stage $STAGE"; return 2 ;;
  esac
  echo "== $STAGE end $(date -u +%FT%TZ)"
  ! grep -q '^FAIL' "$S/RESULT"
}

if [ $# -eq 0 ]; then set -- $FAST summary; fi
rc=0
for st in "$@"; do stage "$st" || rc=1; done
exit $rc
