#!/bin/bash
# Gate-level check of one finished layout's netlist (6_final.v) with Icarus Verilog 12: the netlist must reproduce
# the Python model's 4096 vectors, and three negative controls must FAIL: the other field's vectors, and two one-gate
# mutants of the netlist (first sg13g2_nand2_1 -> sg13g2_nor2_1, middle sg13g2_nor2_1 -> sg13g2_nand2_1).
# Cell models: IHP-Open-PDK's sg13g2_stdcell.v made zero-delay by strip_specify.py, plus sg13g2_udp.v unchanged.
# usage: gl_sim.sh NETLIST TOP FIELD SPARSE KIND TB_RTL VECDIR IVLROOT IHP_VERILOG_DIR OUTDIR
#   TOP = mont_mul_top | ntt_bfly_top; FIELD = koalabear | babybear; SPARSE = 0 | 1; KIND = mul | bfly
#   TB_RTL = the RTL testbench (tb_mul_top.v or tb_bfly_top.v); IVLROOT/usr/bin/iverilog is the simulator (/ for a
#   system install); OUTDIR must be new or empty. Python runs as ${PYTHON:-python3}.
# Exit 0 only when the netlist passes and every control fails.
set -u
N=$1; TOP=$2; FIELD=$3; SP=$4; KIND=$5; TB=$6; VEC=$7; IR=$8; V=$9; O=${10}
T=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
PY=${PYTHON:-python3}
[ -f "$N" ] || { echo "GL-SIM REFUSED: no netlist $N"; exit 2; }
[ -d "$O" ] && [ -n "$(ls -A "$O")" ] && { echo "GL-SIM REFUSED: $O is not empty"; exit 2; }
case $FIELD in koalabear) F=KOALABEAR; X=BABYBEAR;; babybear) F=BABYBEAR; X=KOALABEAR;; *) exit 2;; esac
mkdir -p "$O/in" "$O/work" || exit 2
(cd "$O/in" && $PY -B "$T/strip_specify.py" "$V/sg13g2_stdcell.v" sg13g2_stdcell.functional.v) || exit 2
$PY -B "$T/make_tb_gl.py" tb "$TB" "$TOP" "$O/in/tb_gl.v" || exit 2
$PY -B "$T/make_tb_gl.py" mutant "$N" sg13g2_nand2_1 sg13g2_nor2_1 0 "$O/in/mut0.v" || exit 2
$PY -B "$T/make_tb_gl.py" mutant "$N" sg13g2_nor2_1 sg13g2_nand2_1 mid "$O/in/mut1.v" || exit 2
CELLS="$O/in/sg13g2_stdcell.functional.v $V/sg13g2_udp.v"
export WORK=$O/work
S="bash $T/sim_gl.sh"
{
  $S "$N" "$O/in/tb_gl.v" $F $SP $KIND "$VEC" "$IR" "$O" netlist $CELLS
  $S "$N" "$O/in/tb_gl.v" $X $SP $KIND "$VEC" "$IR" "$O" control_other_field $CELLS
  $S "$O/in/mut0.v" "$O/in/tb_gl.v" $F $SP $KIND "$VEC" "$IR" "$O" control_mut0 $CELLS
  $S "$O/in/mut1.v" "$O/in/tb_gl.v" $F $SP $KIND "$VEC" "$IR" "$O" control_mut1 $CELLS
} > "$O/gl_sim.log" 2>&1
cat "$O/gl_sim.log"
ok=1
grep -q '^netlist |.*RESULT PASS vectors=4096 mismatches=0 | result-lines=1$' "$O/gl_sim.log" || ok=0
for c in control_other_field control_mut0 control_mut1; do
  grep -q "^$c |.*RESULT FAIL vectors=4096 mismatches=[1-9][0-9]* | result-lines=1\$" "$O/gl_sim.log" || ok=0
done
[ $ok = 1 ] && echo "GL-SIM PASS (netlist 4096/4096, 3/3 controls fail)" && exit 0
echo "GL-SIM FAIL"; exit 1
