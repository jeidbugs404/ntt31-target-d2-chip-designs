#!/usr/bin/env python3
"""Inputs for the LVS re-alignment check (flow-r1). Writes into OUTDIR (must not exist):
  sg13g2_lvs_realign.py  ORFS's IHP SG13G2 LVS deck with one change: after the simplification step the deck aligns
                         the two netlists again and simplifies again. Simplification removes a layout circuit whose
                         devices the extractor placed in its parent (the antenna diode cell), while the schematic
                         keeps that circuit; the second alignment flattens it in the schematic too, and the second
                         simplification combines the flattened devices as on the layout side.
  realign.diff           the change as a unified diff against the shipped deck
  ctl_antenna_net.cdl    negative control: the CDL with the first antenna diode instance moved to another net
  ctl_gate_swap.cdl      negative control: the CDL with input and output of one inverter instance swapped
usage: lvs_realign_prep.py DECK.py CONCAT.cdl OUTDIR"""
import difflib
import os
import re
import sys

deck_path, cdl_path, out = sys.argv[1:4]
os.mkdir(out, 0o700)
deck = open(deck_path, encoding="utf-8").read()
anchor = ("    if SIMPLIFY:\n        netlist.simplify()\n        schematic.simplify()\n")
assert deck.count(anchor) == 1, deck.count(anchor)
added = ("    # flow-r1: align again after simplification, then simplify again (see lvs_realign_prep.py).\n"
         "    deck.info(\"flow-r1: second alignment after simplification\")\n"
         "    deck.align()\n" + anchor)
new = deck.replace(anchor, anchor + added)
with open(os.path.join(out, "sg13g2_lvs_realign.py"), "x", encoding="utf-8") as f:
    f.write(new)
diff = difflib.unified_diff(deck.splitlines(True), new.splitlines(True), "sg13g2_lvs.py", "sg13g2_lvs_realign.py")
with open(os.path.join(out, "realign.diff"), "x", encoding="utf-8") as f:
    f.writelines(diff)

cdl = open(cdl_path, encoding="utf-8").read().splitlines(True)
ant = [i for i, l in enumerate(cdl) if re.match(r"XANTENNA_\S+ \S+ VDD VSS sg13g2_antennanp$", l.strip())]
inv = [i for i, l in enumerate(cdl) if re.match(r"X\S+ \S+ \S+ VDD VSS sg13g2_inv_1$", l.strip())]
assert ant and inv, (len(ant), len(inv))
a = cdl[ant[0]].split()
other = cdl[inv[0]].split()[1]  # an existing net that is not the antenna net
assert other != a[1]
c1 = cdl.copy()
c1[ant[0]] = " ".join([a[0], other] + a[2:]) + "\n"
v = cdl[inv[0]].split()
c2 = cdl.copy()
c2[inv[0]] = " ".join([v[0], v[2], v[1]] + v[3:]) + "\n"
for name, lines, what in (("ctl_antenna_net.cdl", c1, f"{a[0]}: {a[1]} -> {other}"),
                          ("ctl_gate_swap.cdl", c2, f"{v[0]}: pins 1 and 2 swapped ({v[1]} <-> {v[2]})")):
    with open(os.path.join(out, name), "x", encoding="utf-8") as f:
        f.writelines(lines)
    print(f"{name}: {what}")
print(f"deck: {len(added.splitlines())} lines added after the simplification block")
