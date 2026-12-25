#!/bin/bash
# Simulate the SPEC-ntt31 RTL testbenches against the Python model's vectors with Icarus Verilog 12 (inside lab-sbx).
# usage: sim_rtl.sh RTLDIR VECDIR IVLROOT OUTDIR      (compiled simulations go to $WORK, default /work)
set -u
RTL=$1; VEC=$2; IR=$3/usr; OUT=$4; W=${WORK:-/work}
IV="$IR/bin/iverilog -B $IR/lib/x86_64-linux-gnu/ivl"
VVP="$IR/bin/vvp -M $IR/lib/x86_64-linux-gnu/ivl"
pass=0; total=0
for field in KOALABEAR BABYBEAR; do
  f=$(echo $field | tr A-Z a-z)
  for sp in 1 0; do
    for tb in mul bfly mul_top bfly_top; do
      kind=${tb%_top}
      tag="${tb}_${f}_sparse${sp}"
      total=$((total+1))
      if $IV -g2005 -Wall -DFIELD_$field -DSPARSE_SEL=$sp -o $W/$tag.vvp $RTL/ntt31.v $RTL/tb_$tb.v > $OUT/$tag.compile.log 2>&1; then
        $VVP $W/$tag.vvp +VEC=$VEC/vec_${kind}_$f.hex > $OUT/$tag.run.log 2>&1
        r=$(grep '^RESULT' $OUT/$tag.run.log | tr '\n' ' ')
        nres=$(grep -c '^RESULT' $OUT/$tag.run.log)
        case "$r" in "RESULT PASS vectors=4096 mismatches=0 ") [ "$nres" = 1 ] && pass=$((pass+1));; esac
        echo "$tag | compile-warnings=$(grep -c -i warning $OUT/$tag.compile.log) | $r| result-lines=$nres"
      else
        echo "$tag | COMPILE FAILED: $(head -c 300 $OUT/$tag.compile.log)"
      fi
    done
  done
done
echo "SIM-SUMMARY pass=$pass total=$total"
