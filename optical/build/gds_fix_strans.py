#!/usr/bin/env python3
"""Repair the one GDSII defect our shared writer (exp04_gds_target_b.encode_sref) put into every layout with a
rotated or mirrored cell reference: it wrote STRANS records with data type 0x02 (int16) where the GDSII Stream
Format requires 0x01 (bit array). The 16-bit payload is the same in both, so the repair changes exactly one byte
per STRANS record and nothing else. Strict readers such as KLayout refuse the unrepaired file
("XY record expected" at the ANGLE record that follows).
usage: gds_fix_strans.py IN.gds OUT.gds      (OUT is created exclusively)"""
import struct
import sys

src, dst = sys.argv[1], sys.argv[2]
data = bytearray(open(src, "rb").read())
pos, fixed = 0, []
while pos < len(data):
    ln, rt, dt = struct.unpack(">HBB", data[pos:pos + 4])
    if ln < 4:
        raise SystemExit(f"bad record length {ln} at byte {pos}")
    if rt == 0x1A:
        if ln != 6:
            raise SystemExit(f"STRANS at byte {pos} has length {ln}, expected 6")
        if dt == 0x02:
            data[pos + 3] = 0x01
            fixed.append(pos + 3)
        elif dt != 0x01:
            raise SystemExit(f"STRANS at byte {pos} has data type 0x{dt:02X}")
    if rt == 0x04:
        break
    pos += ln
orig = open(src, "rb").read()
diff = [i for i in range(len(orig)) if orig[i] != data[i]]
assert len(orig) == len(data) and diff == fixed, "repair changed something other than STRANS data-type bytes"
with open(dst, "xb") as f:
    f.write(bytes(data))
print(f"repaired {len(fixed)} STRANS records; bytes changed at {fixed[:4]}{'...' if len(fixed) > 4 else ''}; size {len(data)}")
