#!/usr/bin/env python3
"""Inputs for the gate-level check of an ORFS netlist (outputs created exclusively; one replacement asserted each).
  make_tb_gl.py tb TB.v TOP OUT.v
      Gate-level copy of a SPEC-ntt31 top-level testbench: the synthesized top module has no parameters (P, NPRIME,
      SPARSE, K were fixed at synthesis), so the '#( ... )' override on the 'dut' instance is removed. Nothing else
      changes.
  make_tb_gl.py mutant NETLIST.v FROM_CELL TO_CELL NTH|mid OUT.v
      Negative control: the NTH (0-based; 'mid' = the middle one) instance of FROM_CELL becomes TO_CELL."""
import re
import sys

mode = sys.argv[1]
if mode == "tb":
    tb, top, out = sys.argv[2:5]
    src = open(tb, encoding="utf-8").read()
    new, n = re.subn(r"\b%s\s*#\(.*?\)\s*dut\s*\(" % re.escape(top), "%s dut (" % top, src, flags=re.S)
    assert n == 1, f"expected one parameterised '{top} ... dut (' instance, found {n}"
    with open(out, "x", encoding="utf-8") as fh:
        fh.write(new)
    print(f"TB {out}: removed the parameter override of {top} dut")
elif mode == "mutant":
    netlist, a, b, nth, out = sys.argv[2:7]
    text = open(netlist, encoding="utf-8").read()
    hits = [m.start(1) for m in re.finditer(r"(?m)^\s*(%s)\s+\S+\s*\(" % re.escape(a), text)]
    k = len(hits) // 2 if nth == "mid" else int(nth)
    assert 0 <= k < len(hits), f"{len(hits)} instances of {a}, asked for {nth}"
    p = hits[k]
    inst = re.match(r"%s\s+(\S+)" % re.escape(a), text[p:]).group(1)
    with open(out, "x", encoding="utf-8") as fh:
        fh.write(text[:p] + b + text[p + len(a):])
    print(f"MUTANT {out}: instance {inst} (index {k} of {len(hits)} {a}) changed to {b}")
else:
    sys.exit("usage: make_tb_gl.py tb|mutant ...")
