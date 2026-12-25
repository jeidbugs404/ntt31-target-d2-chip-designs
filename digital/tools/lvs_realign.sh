#!/bin/bash
# LVS with the re-aligned deck (see lvs_realign_prep.py): ORFS's own LVS runner, util/klayout_lvs.py, with the deck
# copy PREP_DIR/sg13g2_lvs_realign.py, once per CASE, each with the verdict it must give.
# usage: lvs_realign.sh UTIL_DIR PREP_DIR OUTDIR CASE...
#   CASE = NAME=LAYOUT.gds,NETLIST.cdl,TOP_CELL,EXPECT    EXPECT = match | nomatch
#   Python runs as ${PYTHON:-python3}. Prints one CASE line each and LVS-REALIGN-SUMMARY; exit 0 only when every case
#   gave its expected verdict.
set -u
U=$1; P=$2; O=$3; shift 3
PY=${PYTHON:-python3}
n=0; bad=0
for c in "$@"; do
  name=${c%%=*}; IFS=, read -r gds cdl top expect <<< "${c#*=}"
  $PY -B "$U/klayout_lvs.py" --deck="$P/sg13g2_lvs_realign.py" --in-gds="$gds" --cdl-file="$cdl" --top-cell="$top" \
    --report-file="$O/$name.lvsdb" > "$O/$name.log" 2>&1
  rc=$?
  if grep -q '^INFO : Congratulations! Netlists match.$' "$O/$name.log"; then got=match
  elif grep -q "^ERROR : Netlists don't match$" "$O/$name.log"; then got=nomatch
  else got=none; fi
  n=$((n + 1)); ok=PASS
  [ "$got" = "$expect" ] && [ $rc = 0 ] || { ok=FAIL; bad=$((bad + 1)); }
  echo "CASE $name expect=$expect got=$got rc=$rc $ok"
done
echo "LVS-REALIGN-SUMMARY cases=$n not-as-expected=$bad"
[ $bad = 0 ]
