#!/usr/bin/env python3
"""Make the next layout revision from a GDSII stream by two small, checked edits (Python standard library only):
  1. insert the fill polygons of a notch_fills.py JSON as BOUNDARY elements into the top structure, just before its
     ENDSTR record (layer/datatype from the JSON keys);
  2. move every TEXT element on layer FROM to layer TO (--text-layer FROM:TO; default 100:201, the PDK's DOC layer).
Every other byte of the input is kept: the output is input[:k] + new elements + input[k:], with only the 2-byte
LAYER payloads of the moved TEXT elements changed, and the script asserts exactly that before writing.
usage: gds_insert_r3.py IN.gds FILLS.json OUT.gds [--text-layer 100:201] [--expect-texts 3]
OUT is created exclusively. The JSON must name IN by its sha256 (field input_sha256)."""
import argparse
import hashlib
import json
import struct
import sys


def records(data):
    pos = 0
    while pos < len(data):
        ln, rt, dt = struct.unpack(">HBB", data[pos:pos + 4])
        if ln < 4 or pos + ln > len(data):
            raise SystemExit(f"bad record at byte {pos}")
        yield pos, ln, rt, dt
        if rt == 0x04:  # ENDLIB
            return
        pos += ln


def rec(rt, dt, payload=b""):
    if len(payload) + 4 > 0xFFFF:
        raise SystemExit("record too long")
    return struct.pack(">HBB", 4 + len(payload), rt, dt) + payload


def boundary(layer, datatype, pts):
    if pts[0] != pts[-1]:
        pts = pts + [pts[0]]
    if len(pts) > 8191:
        raise SystemExit("polygon too large for one XY record")
    xy = b"".join(struct.pack(">ii", int(x), int(y)) for x, y in pts)
    return (rec(0x08, 0x00) + rec(0x0D, 0x02, struct.pack(">h", layer)) + rec(0x0E, 0x02, struct.pack(">h", datatype))
            + rec(0x10, 0x03, xy) + rec(0x11, 0x00))


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("gds_in")
    ap.add_argument("fills_json")
    ap.add_argument("gds_out")
    ap.add_argument("--text-layer", default="100:201")
    ap.add_argument("--expect-texts", type=int, default=3)
    a = ap.parse_args(argv)
    data = open(a.gds_in, "rb").read()
    fills = json.load(open(a.fills_json))
    sha_in = hashlib.sha256(data).hexdigest()
    if fills.get("input_sha256") != sha_in:
        raise SystemExit(f"fills JSON was computed for {fills.get('input_sha256')}, input is {sha_in}")
    t_from, t_to = (int(x) for x in a.text_layer.split(":"))
    top = fills["top_cell"]

    # locate the top structure's ENDSTR and the LAYER records of TEXT elements on t_from
    cur, in_text, endstr_pos, text_layer_pos = None, False, None, []
    for pos, ln, rt, dt in records(data):
        if rt == 0x06:  # STRNAME
            cur = data[pos + 4:pos + ln].rstrip(b"\0").decode("ascii")
        elif rt == 0x0C:  # TEXT
            in_text = True
        elif rt == 0x0D and in_text:
            if struct.unpack(">h", data[pos + 4:pos + 6])[0] == t_from:
                text_layer_pos.append(pos + 4)
            in_text = False
        elif rt == 0x11:  # ENDEL
            in_text = False
        elif rt == 0x07 and cur == top:  # ENDSTR of the top structure
            endstr_pos = pos
    if endstr_pos is None:
        raise SystemExit(f"top structure {top} not found")
    if len(text_layer_pos) != a.expect_texts:
        raise SystemExit(f"found {len(text_layer_pos)} TEXT elements on layer {t_from}, expected {a.expect_texts}")

    new = bytearray(data)
    for p in text_layer_pos:
        new[p:p + 2] = struct.pack(">h", t_to)
    ins = b""
    counts = {}
    for spec, polys in sorted(fills["layers"].items()):
        L, T = (int(x) for x in spec.split("/"))
        for pts in polys:
            ins += boundary(L, T, [tuple(q) for q in pts])
        counts[spec] = len(polys)
    out = bytes(new[:endstr_pos]) + ins + bytes(new[endstr_pos:])

    # checks: head identical except the moved TEXT layer payloads; tail identical; nothing else changed
    changed = [i for i in range(endstr_pos) if out[i] != data[i]]
    allowed = {p + 1 for p in text_layer_pos} | {p for p in text_layer_pos}
    assert set(changed) <= allowed and len(changed) >= len(text_layer_pos), changed[:10]
    assert out[endstr_pos + len(ins):] == data[endstr_pos:]
    assert len(out) == len(data) + len(ins)
    with open(a.gds_out, "xb") as f:
        f.write(out)
    print(json.dumps({"in": a.gds_in, "in_sha256": sha_in, "out": a.gds_out,
                      "out_sha256": hashlib.sha256(out).hexdigest(), "bytes_in": len(data), "bytes_out": len(out),
                      "inserted_bytes": len(ins), "insert_at_byte": endstr_pos, "boundaries_added": counts,
                      "text_layer_moved": f"{t_from}->{t_to}", "texts_moved": len(text_layer_pos),
                      "changed_head_bytes": changed}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
