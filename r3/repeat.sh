#!/bin/bash
# Exit-code-gated fast offline reproducibility suite for Release r3.
# Runs cleanly inside a networkless sandbox with stdlib + numpy + scipy + klayout + iverilog + z3.
# Usage: ./r3/repeat.sh <OUT_DIR> [stage ...]
set -u
REPO=$(cd "$(dirname "$0")/.." && pwd)
OUT=${1:-"$REPO/out-r3"}
shift || true
mkdir -p "$OUT"

PY=${PYTHON_EXE:-python3}
PASS=0
FAIL=0

run_step() {
  local stage="$1" label="$2" log="$3"
  shift 3
  echo "== $stage: $label start $(date -u +%FT%TZ)"
  mkdir -p "$(dirname "$log")"
  "$@" > "$log" 2>&1
  local rc=$?
  if [ "$rc" -eq 0 ]; then
    echo "PASS $label (exit 0)"
    PASS=$((PASS + 1))
  else
    echo "FAIL $label (exit $rc)"
    tail -n 20 "$log" >&2 || true
    FAIL=$((FAIL + 1))
  fi
  return "$rc"
}

check_grep() {
  local label="$1" pat="$2" file="$3"
  if grep -qE "$pat" "$file"; then
    echo "PASS $label"
    PASS=$((PASS + 1))
  else
    echo "FAIL $label (pattern '$pat' missing in $file)"
    FAIL=$((FAIL + 1))
  fi
}

STAGES=("$@")
[ "${#STAGES[@]}" -eq 0 ] && STAGES=(ntt256-z3 ntt256-rtl monarch-thermal fdfd-crossing target-d4-compile)

for st in "${STAGES[@]}"; do
  case "$st" in
    ntt256-z3)
      run_step "$st" "model_and_z3_ntt256.py" "$OUT/ntt256-z3.log"         "$PY" -B "$REPO/r3/digital/ntt256_sram/model_and_z3_ntt256.py" "$OUT/vec_ntt256_regen.hex"
      check_grep "ntt256 Z3 div256 & Pease bijection UNSAT + planted SAT" "NTT256-MODEL-AND-Z3 PASS" "$OUT/ntt256-z3.log"
      if cmp -s "$OUT/vec_ntt256_regen.hex" "$REPO/r3/digital/ntt256_sram/vec_ntt256.hex"; then
        echo "PASS ntt256 regenerated vectors byte-identical to recorded"
        PASS=$((PASS + 1))
      else
        echo "FAIL ntt256 regenerated vectors differ from recorded"
        FAIL=$((FAIL + 1))
      fi
      ;;
    ntt256-rtl)
      run_step "$st" "mut_ntt256_sram.py" "$OUT/ntt256-rtl.log"         "$PY" -B "$REPO/r3/digital/ntt256_sram/mut_ntt256_sram.py"
      check_grep "ntt256 RTL 1024 outputs + 7/7 mutants killed" "MUT-NTT256-SRAM PASS" "$OUT/ntt256-rtl.log"
      ;;
    monarch-thermal)
      run_step "$st" "monarch_thermal_eo.py" "$OUT/monarch-thermal.log"         "$PY" -B "$REPO/r3/optical/target-d4/monarch_thermal_eo.py"           --eo-json "$REPO/r3/optical/eo_physics/eo_laplace_fv3x3_results.json"           --out-json "$OUT/monarch_thermal_eo_regen.json"
      check_grep "Monarch-16 +/-20K thermal EO 7/7 checks" "MONARCH-THERMAL-EO PASS" "$OUT/monarch-thermal.log"
      ;;
    fdfd-crossing)
      OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1       run_step "$st" "fdfd_crossing_check.py" "$OUT/fdfd-crossing.log"         "$PY" -B "$REPO/r3/optical/eo_physics/fdfd_crossing_check.py" "$OUT/fdfd_regen.json"
      check_grep "2D TE FDFD crossing + planted air-trench control" "FDFD-CROSSING-2D PASS" "$OUT/fdfd-crossing.log"
      ;;
    target-d4-compile)
      run_step "$st" "compile_target_d4.py" "$OUT/target-d4-compile.log"         "$PY" -B "$REPO/r3/optical/target-d4/compile_target_d4.py" "$OUT/target-d4-regen"
      check_grep "Target-D4 compiled" "TARGET-D4 COMPILED" "$OUT/target-d4-compile.log"
      if cmp -s "$OUT/target-d4-regen/LNOI400_TLG_TargetD4_ActiveEO_M16.gds" "$REPO/r3/optical/target-d4/LNOI400_TLG_TargetD4_ActiveEO_M16.gds"; then
        echo "PASS Target-D4 regenerated GDS byte-identical to recorded"
        PASS=$((PASS + 1))
      else
        echo "FAIL Target-D4 regenerated GDS differs from recorded"
        FAIL=$((FAIL + 1))
      fi
      ;;
    *)
      echo "Unknown stage: $st" >&2
      exit 2
      ;;
  esac
done

echo "R3-REPEAT SUMMARY pass=$PASS fail=$FAIL"
[ "$FAIL" -eq 0 ]
