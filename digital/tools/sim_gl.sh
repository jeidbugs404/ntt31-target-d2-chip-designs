#!/bin/bash
# Gate-level simulation of an ORFS netlist (6_final.v) against the Python model's vectors with Icarus Verilog 12
# (inside lab-sbx). Zero-delay functional simulation (no SDF); CELLS are the cell model files (functional stdcell
# copy and the IHP primitives file).
# usage: sim_gl.sh NETLIST TB_GL.v FIELD SPARSE KIND VECDIR IVLROOT OUTDIR TAG CELLS...   (compiled simulation in
#   $WORK, default /work)
#   FIELD = KOALABEAR | BABYBEAR (selects the testbench's expected field), KIND = mul | bfly (vector file)
set -u
N=$1; TB=$2; FIELD=$3; SP=$4; KIND=$5; VEC=$6; IR=$7/usr; OUT=$8; TAG=$9; shift 9; W=${WORK:-/work}
IV="$IR/bin/iverilog -B $IR/lib/x86_64-linux-gnu/ivl"
VVP="$IR/bin/vvp -M $IR/lib/x86_64-linux-gnu/ivl"
f=$(echo "$FIELD" | tr A-Z a-z)
if $IV -g2005 -DFIELD_$FIELD -DSPARSE_SEL=$SP -o "$W/$TAG.vvp" "$@" "$N" "$TB" > "$OUT/$TAG.compile.log" 2>&1; then
  $VVP "$W/$TAG.vvp" +VEC=$VEC/vec_${KIND}_$f.hex > "$OUT/$TAG.run.log" 2>&1
  echo "$TAG | compile-warnings=$(grep -c -i warning "$OUT/$TAG.compile.log") | $(grep '^RESULT' "$OUT/$TAG.run.log" | tr '\n' ' ')| result-lines=$(grep -c '^RESULT' "$OUT/$TAG.run.log")"
else
  echo "$TAG | COMPILE FAILED: $(head -c 600 "$OUT/$TAG.compile.log")"
fi
