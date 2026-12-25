#!/bin/bash
# Run OpenROAD-flow-scripts targets with the unpacked image's tools (tools-r3 wrappers). Run inside lab-sbx.
# usage: run_orfs.sh ROOTFS TOOLBIN DESIGN_CONFIG WORK_HOME [MAKEVAR=VALUE ...] -- TARGET ...
# Targets run one make call each, in order. A failed flow target (anything but drc/lvs) stops the run, so a later
# target never silently rebuilds a failed stage; a failed drc or lvs is reported and the next target still runs.
# Exit status: 0 when every target passed, else the status of the first failed target.
set -u
R=$1; T=$2; CFG=$3; W=$4; shift 4
VARS=()
while [ $# -gt 0 ] && [ "$1" != "--" ]; do VARS+=("$1"); shift; done
[ "${1:-}" = "--" ] || { echo "usage: missing -- before targets"; exit 2; }
shift
F=$R/OpenROAD-flow-scripts/flow
export PATH=$T:/usr/bin:/bin
cd "$W" || exit 2
echo "ORFS-START $(date -u +%FT%TZ) cfg=$CFG vars=${VARS[*]} targets=$*"
first=0
for t in "$@"; do
  make -C "$F" --no-print-directory DESIGN_CONFIG="$CFG" WORK_HOME="$W" FLOW_HOME="$F" \
    PYTHON_EXE="$T/python3" YOSYS_EXE="$T/yosys" OPENROAD_EXE="$T/openroad" KLAYOUT_CMD= NUM_CORES=1 "${VARS[@]}" "$t"
  rc=$?
  echo "TARGET-END $t rc=$rc $(date -u +%FT%TZ)"
  [ $rc -ne 0 ] && [ $first -eq 0 ] && first=$rc
  if [ $rc -ne 0 ]; then case $t in drc|lvs) ;; *) break ;; esac; fi
done
echo "ORFS-END $(date -u +%FT%TZ) rc=$first"
exit $first
