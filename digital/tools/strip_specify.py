#!/usr/bin/env python3
"""Functional (zero-delay) copy of a standard-cell Verilog library for Icarus Verilog 12.

Icarus 12 rejects the IHP SG13G2 models' 'ifnone' conditions on edge-sensitive paths inside 'specify' blocks, so each
'specify ... endspecify' block is replaced. Those blocks hold only timing: path delays (all 0.0 in these models) and
timing checks. One thing in them is functional: the delayed-signal arguments of $setuphold and $recrem drive the
module's 'delayed_*' nets, which feed the flip-flop and latch primitives. Each block is therefore replaced by one
'assign delayed_X = X;' per delayed net its checks name (the zero-delay value of a timing check with 0.0 limits).
Everything outside the blocks is kept byte for byte.

Checks: every delayed net maps to exactly one signal, consistently within a module; every 'delayed_*' net a module
declares gets exactly one assign; no block is left open.
usage: strip_specify.py IN.v OUT.v   (OUT created exclusively)"""
import re
import sys

src, dst = sys.argv[1], sys.argv[2]
lines = open(src, encoding="utf-8").read().splitlines(keepends=True)
CHECK = re.compile(r"\$(setuphold|recrem)\s*\((.*)\)\s*;")
out, block, module = [], None, None
declared, stats = {}, {"modules": 0, "blocks": 0, "lines_removed": 0, "assigns": 0}


def strip_edge(sig):
    return re.sub(r"^(posedge|negedge)\s+", "", sig.strip()).split("&&&")[0].strip()


for ln in lines:
    m = re.match(r"\s*module\s+(\w+)", ln)
    if m and block is None:
        module = m.group(1)
        stats["modules"] += 1
        declared[module] = set()
    if block is None and re.match(r"\s*wire\b", ln):
        declared[module].update(re.findall(r"\bdelayed_\w+", ln))
    if block is None and re.match(r"\s*specify\b", ln):
        block = {}
        stats["blocks"] += 1
    if block is None:
        out.append(ln)
        continue
    stats["lines_removed"] += 1
    c = CHECK.search(ln)
    if c:
        args = [a.strip() for a in c.group(2).split(",")]
        assert len(args) == 9, (module, ln)
        for sig, dly in ((args[0], args[7]), (args[1], args[8])):
            if dly:
                s = strip_edge(sig)
                assert dly == "delayed_" + s and block.get(dly, s) == s, (module, ln)
                block[dly] = s
    if re.match(r"\s*endspecify\b", ln):
        assert set(block) == declared[module], (module, sorted(block), sorted(declared[module]))
        for dly in sorted(block):
            out.append(f"\tassign {dly} = {block[dly]};\n")
            stats["assigns"] += 1
        block = None
assert block is None, "unterminated specify block"
with open(dst, "x", encoding="utf-8") as fh:
    fh.writelines(out)
print(f"STRIP {src} -> {dst}: " + " ".join(f"{k}={v}" for k, v in stats.items())
      + f" modules_with_delayed_nets={sum(1 for v in declared.values() if v)}")
