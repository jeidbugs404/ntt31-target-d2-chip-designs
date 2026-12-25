#!/usr/bin/env python3
"""What a KLayout LVS database (.lvsdb) says does not match. Prints the status of every circuit pair, then for each
pair that is not a plain match: the count of nets, pins, devices and subcircuits per status, and up to MAX entries
per kind whose status is not Match, with the layout and schematic names and, for nets, what each side connects to.
usage: lvsdb_mismatch.py RUN.lvsdb [MAX]      (runs with the klayout Python module)"""
import collections
import sys

import klayout.db as db

path = sys.argv[1]
mx = int(sys.argv[2]) if len(sys.argv) > 2 else 30
lvs = db.LayoutVsSchematic()
lvs.read(path)
xref = lvs.xref()


def nm(o):
    if o is None:
        return "-"
    for f in ("expanded_name", "name"):
        if hasattr(o, f):
            v = getattr(o, f)
            v = v() if callable(v) else v
            if v:
                return str(v)
    return "?"


def net_links(net, k=8):
    if net is None:
        return ""
    out = [f"pin:{nm(p.pin())}" for p in net.each_pin()]
    for sp in net.each_subcircuit_pin():
        sc = sp.subcircuit()
        out.append(f"{nm(sc)}({sc.circuit_ref().name}).{nm(sp.pin())}")
    for t in net.each_terminal():
        out.append(f"dev:{nm(t.device())}.{t.terminal_def().name}")
    more = f" +{len(out) - k}" if len(out) > k else ""
    return " ".join(out[:k]) + more


for cp in xref.each_circuit_pair():
    a, b = cp.first(), cp.second()
    st = str(cp.status())
    print(f"CIRCUIT layout={nm(a)} schematic={nm(b)} status={st}")
    if st.endswith("Match") and not st.endswith("NoMatch") or a is None or b is None:
        continue
    for kind, it in (("net", xref.each_net_pair), ("pin", xref.each_pin_pair), ("device", xref.each_device_pair),
                     ("subcircuit", xref.each_subcircuit_pair)):
        pairs = list(it(cp))
        cnt = collections.Counter(str(p.status()) for p in pairs)
        print(f"  {kind}s {len(pairs)}: " + ", ".join(f"{s}={n}" for s, n in sorted(cnt.items())))
        shown = 0
        for p in pairs:
            s = str(p.status())
            if s.endswith("Match") and not s.endswith("NoMatch"):
                continue
            if shown >= mx:
                break
            shown += 1
            msg = p.msg() if hasattr(p, "msg") else ""
            line = f"    {s} {kind} layout={nm(p.first())} schematic={nm(p.second())}" + (f" msg={msg}" if msg else "")
            print(line)
            if kind == "net":
                print(f"      L: {net_links(p.first())}")
                print(f"      S: {net_links(p.second())}")
