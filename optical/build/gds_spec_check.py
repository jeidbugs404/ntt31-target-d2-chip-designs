#!/usr/bin/env python3
"""Check a GDSII stream file record by record against the data type the GDSII Stream Format (Calma, release 6)
assigns to each record type. stdlib only. Prints one summary line per file and every distinct violation.
usage: gds_spec_check.py GDS...      exit 1 if any file has a violation."""
import collections
import struct
import sys

# record type -> (name, required data type); 0 = no data, 1 = bit array, 2 = int16, 3 = int32, 5 = real8, 6 = ASCII
SPEC = {0x00: ("HEADER", 2), 0x01: ("BGNLIB", 2), 0x02: ("LIBNAME", 6), 0x03: ("UNITS", 5), 0x04: ("ENDLIB", 0),
        0x05: ("BGNSTR", 2), 0x06: ("STRNAME", 6), 0x07: ("ENDSTR", 0), 0x08: ("BOUNDARY", 0), 0x09: ("PATH", 0),
        0x0A: ("SREF", 0), 0x0B: ("AREF", 0), 0x0C: ("TEXT", 0), 0x0D: ("LAYER", 2), 0x0E: ("DATATYPE", 2),
        0x0F: ("WIDTH", 3), 0x10: ("XY", 3), 0x11: ("ENDEL", 0), 0x12: ("SNAME", 6), 0x13: ("COLROW", 2),
        0x15: ("NODE", 0), 0x16: ("TEXTTYPE", 2), 0x17: ("PRESENTATION", 1), 0x19: ("STRING", 6), 0x1A: ("STRANS", 1),
        0x1B: ("MAG", 5), 0x1C: ("ANGLE", 5), 0x1F: ("REFLIBS", 6), 0x20: ("FONTS", 6), 0x21: ("PATHTYPE", 2),
        0x22: ("GENERATIONS", 2), 0x23: ("ATTRTABLE", 6), 0x26: ("ELFLAGS", 1), 0x2A: ("NODETYPE", 2),
        0x2B: ("PROPATTR", 2), 0x2C: ("PROPVALUE", 6), 0x2D: ("BOX", 0), 0x2E: ("BOXTYPE", 2), 0x2F: ("PLEX", 3),
        0x30: ("BGNEXTN", 3), 0x31: ("ENDEXTN", 3)}
SIZE = {0: None, 1: 2, 2: 2, 3: 4, 5: 8, 6: 1}


def check(path):
    data = open(path, "rb").read()
    pos, n, bad = 0, 0, collections.Counter()
    first = {}
    while pos < len(data):
        if pos + 4 > len(data):
            bad["truncated record header"] += 1
            break
        ln, rt, dt = struct.unpack(">HBB", data[pos:pos + 4])
        if ln < 4 or ln % 2:
            bad[f"bad record length {ln}"] += 1
            break
        n += 1
        name, want = SPEC.get(rt, (f"0x{rt:02X}", None))
        if want is None:
            key = f"unknown record type {name}"
        elif dt != want:
            key = f"{name} has data type 0x{dt:02X}, spec 0x{want:02X}"
        elif want == 0 and ln != 4:
            key = f"{name} carries {ln - 4} data bytes, spec none"
        elif want in (1, 2, 3, 5) and (ln - 4) % SIZE[want]:
            key = f"{name} payload {ln - 4} B not a multiple of {SIZE[want]}"
        else:
            key = None
        if key:
            bad[key] += 1
            first.setdefault(key, pos)
        if rt == 0x04:
            pos += ln
            break
        pos += ln
    trailing = data[pos:]
    if trailing.strip(b"\0"):
        bad["non-zero bytes after ENDLIB"] += 1
    return n, len(data), bad, first


rc = 0
for p in sys.argv[1:]:
    n, size, bad, first = check(p)
    print(f"{'OK  ' if not bad else 'FAIL'} {p.rsplit('/', 1)[-1]} records={n} bytes={size} violations={sum(bad.values())}")
    for k, v in sorted(bad.items()):
        print(f"     {v:6d} x {k} (first at byte {first.get(k, '?')})")
    rc |= bool(bad)
sys.exit(1 if rc else 0)
