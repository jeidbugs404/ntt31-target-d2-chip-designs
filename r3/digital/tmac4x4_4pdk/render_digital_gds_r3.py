#!/usr/bin/python3 -I
"""Render high-contrast GDSII layout PNGs across all 4 open PDKs (gf180, ihp-sg13g2, sky130hd, asap7)
using klayout.db + numpy, with optional macro-instance outline highlights (e.g. IHP SG13G2 SRAM macros)."""
from __future__ import annotations

import argparse
import os
import struct
import zlib

import klayout.db as db
import numpy as np

PALETTES = {
    "gf180": [
        ((22, 0),  (34, 82, 54),   0.45, "COMP"),
        ((30, 0),  (150, 48, 48),  0.50, "Poly2"),
        ((34, 0),  (56, 138, 224), 0.72, "Metal1"),
        ((36, 0),  (214, 72, 132), 0.74, "Metal2"),
        ((42, 0),  (46, 196, 166), 0.76, "Metal3"),
        ((46, 0),  (234, 174, 52), 0.80, "Metal4"),
        ((81, 0),  (166, 114, 240), 0.82, "Metal5"),
        ((53, 0),  (242, 118, 62), 0.86, "MetalTop"),
    ],
    "ihp-sg13g2": [
        ((1, 0),   (34, 82, 54),   0.45, "Activ"),
        ((5, 0),   (150, 48, 48),  0.50, "GatPoly"),
        ((8, 0),   (56, 138, 224), 0.72, "Metal1"),
        ((10, 0),  (214, 72, 132), 0.72, "Metal2"),
        ((30, 0),  (46, 196, 166), 0.76, "Metal3"),
        ((50, 0),  (234, 174, 52), 0.78, "Metal4"),
        ((67, 0),  (166, 114, 240), 0.80, "Metal5"),
        ((126, 0), (242, 118, 62), 0.85, "TopMetal1"),
        ((134, 0), (246, 232, 172), 0.88, "TopMetal2"),
    ],
    "sky130hd": [
        ((65, 20), (34, 82, 54),   0.45, "diff"),
        ((66, 20), (150, 48, 48),  0.50, "poly"),
        ((67, 20), (112, 162, 74), 0.62, "li1"),
        ((68, 20), (56, 138, 224), 0.72, "met1"),
        ((69, 20), (214, 72, 132), 0.74, "met2"),
        ((70, 20), (46, 196, 166), 0.76, "met3"),
        ((71, 20), (234, 174, 52), 0.80, "met4"),
        ((72, 20), (242, 118, 62), 0.86, "met5"),
    ],
    "asap7": [
        ((11, 0),  (34, 82, 54),   0.45, "Active"),
        ((7, 0),   (150, 48, 48),  0.50, "Gate"),
        ((16, 0),  (112, 162, 74), 0.58, "LIG"),
        ((17, 0),  (92, 178, 122), 0.60, "LISD"),
        ((19, 0),  (56, 138, 224), 0.72, "M1"),
        ((20, 0),  (214, 72, 132), 0.74, "M2"),
        ((30, 0),  (46, 196, 166), 0.76, "M3"),
        ((40, 0),  (234, 174, 52), 0.78, "M4"),
        ((50, 0),  (166, 114, 240), 0.80, "M5"),
        ((60, 0),  (242, 118, 62), 0.84, "M6"),
        ((70, 0),  (246, 208, 108), 0.86, "M7"),
        ((80, 0),  (140, 228, 250), 0.88, "M8"),
        ((90, 0),  (246, 232, 172), 0.90, "M9"),
    ],
}


def write_png(path: str, rgb: np.ndarray) -> None:
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def draw_rect_outline(img: np.ndarray, px0: int, py0: int, px1: int, py1: int, color, thick: int = 2) -> None:
    H, W, _ = img.shape
    c = np.array(color, dtype=np.float32)
    px0, px1 = max(0, px0), min(W - 1, px1)
    py0, py1 = max(0, py0), min(H - 1, py1)
    img[py0 : min(H, py0 + thick), px0 : px1 + 1] = c
    img[max(0, py1 - thick + 1) : py1 + 1, px0 : px1 + 1] = c
    img[py0 : py1 + 1, px0 : min(W, px0 + thick)] = c
    img[py0 : py1 + 1, max(0, px1 - thick + 1) : px1 + 1] = c


def render_gds(gds_path: str, platform: str, out_png: str, max_px: int = 1200, macro_prefix: str = "RM_IHPSG13") -> dict:
    ly = db.Layout()
    ly.read(gds_path)
    top = ly.top_cell()
    dbu = ly.dbu
    bb = top.bbox()
    w_um = bb.width() * dbu
    h_um = bb.height() * dbu
    pad = 0.03 * max(w_um, h_um)
    x0, x1 = bb.left * dbu - pad, bb.right * dbu + pad
    y0, y1 = bb.bottom * dbu - pad, bb.top * dbu + pad
    span_x, span_y = x1 - x0, y1 - y0
    if span_x >= span_y:
        W = max_px
        H = max(200, int(round(max_px * span_y / span_x)))
    else:
        H = max_px
        W = max(200, int(round(max_px * span_x / span_y)))

    img = np.full((H, W, 3), (14, 17, 23), dtype=np.float32)
    sx = (W - 1) / span_x
    sy = (H - 1) / span_y

    layer_counts = {}
    for (ln, dt), rgb_c, alpha, lname in PALETTES[platform]:
        li = ly.find_layer(ln, dt)
        if li is None or li < 0:
            continue
        reg = db.Region(top.begin_shapes_rec(li))
        cnt = reg.count()
        if cnt == 0:
            continue
        layer_counts[lname] = cnt
        mask = np.zeros((H, W), dtype=bool)
        for p in reg.each():
            b = p.bbox()
            px0 = max(0, int((b.left * dbu - x0) * sx))
            px1 = min(W - 1, int((b.right * dbu - x0) * sx))
            py0 = max(0, int((y1 - b.top * dbu) * sy))
            py1 = min(H - 1, int((y1 - b.bottom * dbu) * sy))
            if px1 >= px0 and py1 >= py0:
                mask[py0 : py1 + 1, px0 : px1 + 1] = True
        c = np.array(rgb_c, dtype=np.float32)
        img[mask] = (1.0 - alpha) * img[mask] + alpha * c

    # Highlight any hardened macro instances (e.g. RM_IHPSG13_1P_256x64_c2_bm_bist) with a crisp cyan border
    macro_boxes = []
    if macro_prefix:
        for inst in top.each_inst():
            cname = ly.cell(inst.cell_index).name
            if cname.startswith(macro_prefix):
                mb = inst.bbox()
                macro_boxes.append({"cell": cname, "bbox_um": [round(mb.left * dbu, 2), round(mb.bottom * dbu, 2), round(mb.right * dbu, 2), round(mb.top * dbu, 2)]})
                px0 = int((mb.left * dbu - x0) * sx)
                px1 = int((mb.right * dbu - x0) * sx)
                py0 = int((y1 - mb.top * dbu) * sy)
                py1 = int((y1 - mb.bottom * dbu) * sy)
                draw_rect_outline(img, px0, py0, px1, py1, (90, 240, 255), thick=3)

    # Crisp 2px border around die bbox
    bx0 = int((bb.left * dbu - x0) * sx)
    bx1 = int((bb.right * dbu - x0) * sx)
    by0 = int((y1 - bb.top * dbu) * sy)
    by1 = int((y1 - bb.bottom * dbu) * sy)
    draw_rect_outline(img, bx0, by0, bx1, by1, (210, 220, 235), thick=2)

    out_rgb = np.clip(img, 0, 255).astype(np.uint8)
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    write_png(out_png, out_rgb)
    return {"png": out_png, "px": [W, H], "die_um": [round(w_um, 2), round(h_um, 2)], "layers": layer_counts, "macros": macro_boxes}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gds", required=True)
    ap.add_argument("--platform", required=True, choices=list(PALETTES))
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-px", type=int, default=1200)
    args = ap.parse_args()
    info = render_gds(args.gds, args.platform, args.out, args.max_px)
    print("RENDER-GDS-OK", info)


if __name__ == "__main__":
    main()
