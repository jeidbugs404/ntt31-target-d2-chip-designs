#!/usr/bin/python3 -I
"""Render full-chip and East active EO + 49-pad GSGSG bay close-up PNGs of Target-D4 using klayout.lay."""
from __future__ import annotations

import argparse
import os

import klayout.db as pya_db
import klayout.lay as pya_lay


def new_view(gds_path: str) -> pya_lay.LayoutView:
    v = pya_lay.LayoutView()
    v.load_layout(gds_path, True)
    v.max_hier()
    v.clear_layers()
    v.set_config("background-color", "#ffffff")
    v.set_config("grid-visible", "false")
    v.set_config("text-visible", "false")
    return v


def add_layer(v: pya_lay.LayoutView, source: str, color: int, fill: bool = True, width: int = 1) -> None:
    lp = pya_lay.LayerPropertiesNode()
    lp.source = source
    lp.frame_color = color
    lp.fill_color = color
    lp.dither_pattern = 0 if fill else 1
    lp.width = width
    v.insert_layer(v.end_layers(), lp)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gds", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    v = new_view(args.gds)
    add_layer(v, "3/0@1", 0xBFD7EA)   # LN slab light blue
    add_layer(v, "2/0@1", 0x1F3A93)   # LN ridge deep blue
    add_layer(v, "21/0@1", 0xD4A017)  # Au TL metal gold
    add_layer(v, "6/0@1", 0x000000, fill=False, width=2)
    add_layer(v, "6/1@1", 0x808080, fill=False)

    chip = v.cellview(0).layout().top_cell().dbbox()
    full_p = os.path.join(args.out_dir, "target_d4_chip.png")
    v.save_image_with_options(
        full_p, 2400, 1200, 0, 0, 0,
        chip.enlarged(pya_db.DVector(chip.width() * 0.01, chip.height() * 0.02)), False,
    )

    # Close-up of channels 6..9 (y around -500 .. +450 um), x = 4150 .. 4960 um: T-rails -> GC bypass -> GSGSG pads -> bus
    zoom_box = pya_db.DBox(4140.0, -560.0, 4960.0, 420.0)
    zoom_p = os.path.join(args.out_dir, "target_d4_rf_pads_zoom.png")
    v.save_image_with_options(zoom_p, 1640, 1960, 0, 0, 0, zoom_box, False)

    print("RENDER-TARGET-D4-OK", {"full": full_p, "zoom": zoom_p})


if __name__ == "__main__":
    main()
