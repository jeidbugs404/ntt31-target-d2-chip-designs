# Pictures of Target D2 for the release and the /chip-design/ page (flow-r1), with the klayout Python module.
# usage: python3 render_d2.py R2.gds R3.gds FILLS.json OUTDIR
# Writes (exclusively) PNGs: the whole chip (r3), and for the largest fill on each of 2/0 (ridge) and 3/0 (slab) a
# close-up before (r2) and after (r2's shapes plus the added fill shapes of both layers, r3 minus r2, in red), plus
# render.json with the boxes used. Colours: 3/0 slab light blue, 2/0 ridge dark blue, 21/0 metal gold, 6/0 and 6/1
# frames outlined.
import json
import os
import sys

import klayout.db as pya_db
import klayout.lay as pya_lay


class pya:  # the few names this script uses, from the two modules
    LayoutView = pya_lay.LayoutView
    LayerPropertiesNode = pya_lay.LayerPropertiesNode
    DBox = pya_db.DBox
    DVector = pya_db.DVector
    Region = pya_db.Region


r2, r3, fills_path, out = sys.argv[1:5]
info = {"r2": r2, "r3": r3, "pictures": {}}


def new_view(paths):
    v = pya.LayoutView()
    for p in paths:
        v.load_layout(p, True)
    v.max_hier()
    v.clear_layers()
    v.set_config("background-color", "#ffffff")
    v.set_config("grid-visible", "false")
    v.set_config("text-visible", "false")
    return v


def add_layer(v, source, color, fill=True, width=1):
    lp = pya.LayerPropertiesNode()
    lp.source = source
    lp.frame_color = color
    lp.fill_color = color
    lp.dither_pattern = 0 if fill else 1
    lp.width = width
    v.insert_layer(v.end_layers(), lp)


def save(v, name, box, w, h):
    path = os.path.join(out, name)
    assert not os.path.exists(path), path
    v.save_image_with_options(path, w, h, 0, 0, 0, box, False)
    info["pictures"][name] = {"box_um": [box.left, box.bottom, box.right, box.top], "pixels": [w, h]}


# whole chip
v = new_view([r3])
add_layer(v, "3/0@1", 0xBFD7EA)
add_layer(v, "2/0@1", 0x1F3A93)
add_layer(v, "21/0@1", 0xD4A017)
add_layer(v, "6/0@1", 0x000000, fill=False, width=2)
add_layer(v, "6/1@1", 0x808080, fill=False)
chip = v.cellview(0).layout().top_cell().dbbox()
save(v, "d2_r3_chip.png", chip.enlarged(pya.DVector(chip.width() * 0.01, chip.height() * 0.02)), 2400, 1200)

# close-ups of the largest fill per layer
fills = json.load(open(fills_path))
dbu = fills["dbu_um"]
for layer, tag, span in (("2/0", "ridge", 1.0), ("3/0", "slab", 3.0)):
    polys = fills["layers"][layer]

    def area(p):
        return abs(sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))) / 2

    best = max(polys, key=area)
    xs, ys = [q[0] * dbu for q in best], [q[1] * dbu for q in best]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    box = pya.DBox(cx - span / 2, cy - span / 2, cx + span / 2, cy + span / 2)
    info["pictures"][f"{tag}_fill"] = {"layer": layer, "fill_points_um": [[x, y] for x, y in zip(xs, ys)],
                                       "fill_area_um2": area(best) * dbu * dbu}
    for rev in ("r2", "r3"):
        v = new_view([r2, r3])
        if rev == "r3":
            ly, old = v.cellview(1).layout(), v.cellview(0).layout()
            top = ly.top_cell()
            for (l, d), mark in (((2, 0), 999), ((3, 0), 998)):
                added = pya.Region(top.begin_shapes_rec(ly.layer(l, d))) - pya.Region(
                    old.top_cell().begin_shapes_rec(old.layer(l, d)))
                top.shapes(ly.layer(mark, 0)).insert(added)
                info["pictures"][f"{tag}_fill"][f"added_area_total_{l}_{d}_um2"] = added.area() * ly.dbu * ly.dbu
        add_layer(v, "3/0@1", 0xBFD7EA)
        add_layer(v, "2/0@1", 0x1F3A93)
        if rev == "r3":
            add_layer(v, "998/0@2", 0xE0201B)
            add_layer(v, "999/0@2", 0xE0201B)
        save(v, f"d2_{tag}_notch_{rev}.png", box, 900, 900)

with open(os.path.join(out, "render.json"), "x") as fh:
    json.dump(info, fh, indent=1)
print("RENDER-DONE", sorted(info["pictures"]))
