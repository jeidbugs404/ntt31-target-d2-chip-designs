#!/bin/bash
# Portable OpenROAD-flow-scripts runner for r2 digital layouts.
# usage: run_orfs.sh ORFS_ROOT TOOLBIN KEPLER_FORMAL_EXE R2_HOME DESIGN_CONFIG WORK_HOME -- TARGET ...
set -u
R=$1; TB=$2; KF=$3; R2_HOME=$4; CFG=$5; W=$6; shift 6
[ "${1:-}" = "--" ] || { echo "usage: missing -- before targets"; exit 2; }
shift
F=$R/OpenROAD-flow-scripts/flow
export PATH=$TB:/usr/bin:/bin
export KEPLER_FORMAL_EXE=$KF
mkdir -p "$W" || exit 2
cd "$W" || exit 2
echo "ORFS-START $(date -u +%FT%TZ) cfg=$CFG targets=$*"
first=0
for t in "$@"; do
  make -C "$F" --no-print-directory     DESIGN_CONFIG="$CFG" R2_HOME="$R2_HOME" WORK_HOME="$W" FLOW_HOME="$F"     PYTHON_EXE="$TB/python3" YOSYS_EXE="$TB/yosys" OPENROAD_EXE="$TB/openroad"     KEPLER_FORMAL_EXE="$KF" KLAYOUT_CMD= NUM_CORES="${NUM_CORES:-4}" "$t"
  rc=$?
  echo "TARGET-END $t rc=$rc $(date -u +%FT%TZ)"
  [ $rc -ne 0 ] && [ $first -eq 0 ] && first=$rc
  if [ $rc -ne 0 ]; then case $t in drc|lvs) ;; *) break ;; esac; fi
done
echo "ORFS-END $(date -u +%FT%TZ) rc=$first"
exit $first
