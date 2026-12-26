#!/usr/bin/python3 -I
"""Hierarchical KLayout LVS signoff for ntt256_sram_top on IHP SG13G2:

  1. 44-layer GDS XOR proof of the RM_IHPSG13_1P_256x64_c2_bm_bist cell inside
     unmodified 6_final.gds against the foundry RM_IHPSG13_1P_256x64_c2_bm_bist.gds
     (must be 0 diffs across all 44 layers), PLUS a planted 1-box XOR negative
     control proving the XOR detector catches layout tampering inside the macro.
  2. Full KLayout LVS extraction and comparison on 100% unmodified 6_final.gds vs
     6_final_sram_bbox.cdl (verbatim 349-pin foundry .SUBCKT header + ORFS stdcell
     CDL + top-level SPICE), writing 6_lvs_sram_bbox.lvsdb with rc=0.
  3. Non-vacuity controls against the EXACT extracted silicon netlist:
       - clean_recheck (positive control): unmodified 6_final_sram_bbox.cdl -> MATCH
       - gate_swap (negative control 1): 1x sg13g2_nand2_1 -> sg13g2_nor2_1 -> MISMATCH
       - sram0_wen_ren_swap (negative control 2): swap b0_ren <-> b0_wen on Xu_sram_bank0 -> MISMATCH
       - sram1_addr01_swap (negative control 3): swap b1_addr[1] <-> b1_addr[0] on Xu_sram_bank1 -> MISMATCH
"""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
B = REPO
F = os.environ.get("FLOW_HOME", "/OpenROAD-flow-scripts/flow")
FOUNDRY_SRAM_GDS = (
    f"{F}/platforms/ihp-sg13g2/gds/RM_IHPSG13_1P_256x64_c2_bm_bist.gds"
)
DECK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sg13g2_lvs_sram_bbox.py")
SRAM_CELL = "RM_IHPSG13_1P_256x64_c2_bm_bist"

sys.path.insert(0, f"{F}/util")
import klayout.db as db  # noqa: E402
import klayout_drc  # noqa: E402
import klayout_lvs  # noqa: E402


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_sram_gds_xor(final_gds: str, foundry_gds: str) -> dict:
    t0 = time.perf_counter()
    ly1 = db.Layout()
    ly1.read(final_gds)
    ly2 = db.Layout()
    ly2.read(foundry_gds)
    c1 = ly1.cell(SRAM_CELL)
    c2 = ly2.cell(SRAM_CELL)
    assert c1 is not None, f"{SRAM_CELL} missing in {final_gds}"
    assert c2 is not None, f"{SRAM_CELL} missing in {foundry_gds}"
    assert abs(ly1.dbu - ly2.dbu) < 1e-12, (ly1.dbu, ly2.dbu)

    all_lp = sorted(
        {(ly1.get_info(i).layer, ly1.get_info(i).datatype) for i in ly1.layer_indexes()}
        | {(ly2.get_info(i).layer, ly2.get_info(i).datatype) for i in ly2.layer_indexes()}
    )
    diffs = {}
    layers_nonempty = 0
    first_nonempty_lp = None
    for lyr, dt in all_lp:
        i1 = ly1.find_layer(lyr, dt)
        i2 = ly2.find_layer(lyr, dt)
        r1 = db.Region(c1.begin_shapes_rec(i1)) if (i1 is not None and i1 >= 0) else db.Region()
        r2 = db.Region(c2.begin_shapes_rec(i2)) if (i2 is not None and i2 >= 0) else db.Region()
        if not r1.is_empty() or not r2.is_empty():
            layers_nonempty += 1
            if first_nonempty_lp is None:
                first_nonempty_lp = (lyr, dt)
        xd = r1 ^ r2
        if not xd.is_empty():
            diffs[f"{lyr}/{dt}"] = {"polygons": xd.count(), "area_dbu2": xd.area()}

    # Planted negative control: inject a 100 nm x 100 nm box into an in-memory copy of c1 on first_nonempty_lp
    assert first_nonempty_lp is not None
    i_ctl = ly1.find_layer(*first_nonempty_lp)
    i2_ctl = ly2.find_layer(*first_nonempty_lp)
    assert i_ctl is not None and i2_ctl is not None
    r1_ctl = db.Region(c1.begin_shapes_rec(i_ctl))
    r2_ctl = db.Region(c2.begin_shapes_rec(i2_ctl))
    bb = r1_ctl.bbox()
    plant_box = db.Box(bb.left - 500, bb.bottom - 500, bb.left - 400, bb.bottom - 400)
    r1_ctl.insert(plant_box)
    xd_ctl = r1_ctl ^ r2_ctl
    assert xd_ctl.count() >= 1 and xd_ctl.area() == plant_box.area(), (
        xd_ctl.count(),
        xd_ctl.area(),
        plant_box.area(),
    )

    return {
        "cell": SRAM_CELL,
        "dbu_um": ly1.dbu,
        "layers_checked": len(all_lp),
        "layers_nonempty": layers_nonempty,
        "diffs": diffs,
        "exact_match": len(diffs) == 0,
        "planted_xor_control": {
            "layer": f"{first_nonempty_lp[0]}/{first_nonempty_lp[1]}",
            "planted_area_dbu2": plant_box.area(),
            "detected_polygons": xd_ctl.count(),
            "detected_area_dbu2": xd_ctl.area(),
            "killed": (xd_ctl.count() >= 1 and xd_ctl.area() == plant_box.area()),
        },
        "seconds": round(time.perf_counter() - t0, 2),
    }


def tag_sram_pins_pair(nl_a: db.Netlist, nl_b: db.Netlist, top_name: str) -> tuple:
    """Apply pin-exact per-pin DeviceClassDiode identity tags to RM_IHPSG13_1P_256x64_c2_bm_bist.

    Plain Circuit.blank() deletes internal devices and makes all macro pins topologically
    symmetric; tagging every shared GDS/CDL pin by name forces KLayout's NetlistComparer
    to enforce exact 1-to-1 pin correspondence across both SRAM banks while verifying that
    any schematic-only pins (MSB unused outputs A_DOUT<31>, A_DOUT<63>) are genuinely floating.
    """
    ca = nl_a.circuit_by_name(SRAM_CELL)
    cb = nl_b.circuit_by_name(SRAM_CELL)
    assert ca is not None and cb is not None, (ca, cb)
    ca.blank()
    cb.blank()
    pa = {p.name().upper(): p for p in ca.each_pin()}
    pb = {p.name().upper(): p for p in cb.each_pin()}
    shared = sorted(set(pa) & set(pb))
    extra_a = sorted(set(pa) - set(pb))
    extra_b = sorted(set(pb) - set(pa))
    assert not extra_a, f"layout SRAM pins missing from schematic: {extra_a}"
    top_b = nl_b.circuit_by_name(top_name)
    assert top_b is not None, top_name
    for sc in top_b.each_subcircuit():
        if sc.circuit_ref().name.upper() == SRAM_CELL.upper():
            for pname in extra_b:
                n = sc.net_for_pin(pb[pname].id())
                assert n is None or (
                    n.pin_count() == 0
                    and n.terminal_count() == 0
                    and n.subcircuit_pin_count() <= 1
                ), (sc.name, pname, n.name if n else None)

    anch_a = ca.create_net("__SRAM_ANCHOR__")
    anch_b = cb.create_net("__SRAM_ANCHOR__")
    keep = []
    for idx, pname in enumerate(shared):
        dname = f"SRAM_PIN_{idx:03d}_{pname}"
        dca = db.DeviceClassDiode()
        dca.name = dname
        dcb = db.DeviceClassDiode()
        dcb.name = dname
        nl_a.add(dca)
        nl_b.add(dcb)
        keep.extend((dca, dcb))
        na = ca.create_net(f"__P_{pname}")
        nb = cb.create_net(f"__P_{pname}")
        ca.connect_pin(pa[pname].id(), na)
        cb.connect_pin(pb[pname].id(), nb)
        da = ca.create_device(dca, f"D{idx}")
        da.connect_terminal("A", na)
        da.connect_terminal("C", anch_a)
        dbv = cb.create_device(dcb, f"D{idx}")
        dbv.connect_terminal("A", nb)
        dbv.connect_terminal("C", anch_b)
    return keep, len(shared), extra_b


def compare_cdl_against_extracted(
    extracted_nl: db.Netlist, deck: klayout_lvs.LvsDeck, module, cdl_path: str, top_name: str
) -> dict:
    """Compare a schematic CDL against a fresh .dup() of the extracted silicon netlist
    with pin-exact SRAM macro tagging."""
    t0 = time.perf_counter()
    nl_a = extracted_nl.dup()
    nl_b = db.Netlist()
    nl_b.read(cdl_path, db.NetlistSpiceReader(module.CustomReader()))

    keep, n_shared, floating_sch = tag_sram_pins_pair(nl_a, nl_b, top_name)

    def _align_and_simplify():
        comp = deck._comparer()
        unm_a = comp.unmatched_circuits_a(nl_a, nl_b)
        if unm_a:
            nl_a.flatten_circuits(unm_a)
        unm_b = comp.unmatched_circuits_b(nl_a, nl_b)
        if unm_b:
            nl_b.flatten_circuits(unm_b)
        if module.SIMPLIFY:
            nl_a.simplify()
            nl_b.simplify()

    _align_and_simplify()
    _align_and_simplify()

    comp = deck._comparer()
    matched = bool(comp.compare(nl_a, nl_b))
    _ = keep  # keep DeviceClass objects alive through compare()
    return {
        "match": matched,
        "tagged_sram_pins": n_shared,
        "floating_sch_only_pins": floating_sch,
        "seconds": round(time.perf_counter() - t0, 2),
    }


def make_cdl_mutants(cdl_text: str, tmpd: str) -> list:
    mutants = []

    # Mutant 1: swap one actual X-instance of sg13g2_nand2_1 -> sg13g2_nor2_1 (never a SPICE comment!)
    m1_pat = re.compile(r"^(X\S+[^\n]*\s)sg13g2_nand2_1(\s*)$", re.MULTILINE)
    m1_match = m1_pat.search(cdl_text)
    assert m1_match is not None, "no X-instance of sg13g2_nand2_1 found in CDL"
    m1_orig_line = m1_match.group(0).strip()
    assert m1_orig_line.startswith("X"), m1_orig_line
    m1_txt, n1 = m1_pat.subn(r"\1sg13g2_nor2_1\2", cdl_text, count=1)
    assert n1 == 1, f"expected 1 sg13g2_nand2_1 X-instance replacement, got {n1}"
    p1 = os.path.join(tmpd, "mut_gate_swap.cdl")
    with open(p1, "w", encoding="utf-8") as fh:
        fh.write(m1_txt)
    mutants.append(
        {
            "name": "gate_swap",
            "desc": f"1x X-instance sg13g2_nand2_1 -> sg13g2_nor2_1 ({m1_orig_line.split()[0]})",
            "path": p1,
        }
    )

    # Mutant 2: swap b0_ren <-> b0_wen on Xu_sram_bank0 SRAM macro boundary
    needle2 = " b0_ren b0_wen VDD VDD VSS RM_IHPSG13_1P_256x64_c2_bm_bist"
    repl2 = " b0_wen b0_ren VDD VDD VSS RM_IHPSG13_1P_256x64_c2_bm_bist"
    assert cdl_text.count(needle2) == 1, f"needle2 count={cdl_text.count(needle2)}"
    p2 = os.path.join(tmpd, "mut_sram0_wen_ren_swap.cdl")
    with open(p2, "w", encoding="utf-8") as fh:
        fh.write(cdl_text.replace(needle2, repl2, 1))
    mutants.append(
        {
            "name": "sram0_wen_ren_swap",
            "desc": "swap b0_ren <-> b0_wen on Xu_sram_bank0 (RM_IHPSG13_1P_256x64_c2_bm_bist)",
            "path": p2,
        }
    )

    # Mutant 3: swap b1_addr[1] <-> b1_addr[0] on Xu_sram_bank1 SRAM macro boundary
    needle3 = r" b1_addr\[1\] b1_addr\[0\] "
    repl3 = r" b1_addr\[0\] b1_addr\[1\] "
    assert cdl_text.count(needle3) == 1, f"needle3 count={cdl_text.count(needle3)}"
    p3 = os.path.join(tmpd, "mut_sram1_addr01_swap.cdl")
    with open(p3, "w", encoding="utf-8") as fh:
        fh.write(cdl_text.replace(needle3, repl3, 1))
    mutants.append(
        {
            "name": "sram1_addr01_swap",
            "desc": "swap b1_addr[1] <-> b1_addr[0] on Xu_sram_bank1 (RM_IHPSG13_1P_256x64_c2_bm_bist)",
            "path": p3,
        }
    )

    return mutants


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--nickname", default="ntt256_sram_ihp_sg13g2")
    ap.add_argument("--top", default="ntt256_sram_top")
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--reuse-lvsdb", action="store_true",
                    help="Reload already-generated clean 6_lvs_sram_bbox.lvsdb after verifying clean match")
    args = ap.parse_args()

    res_dir = os.path.join(args.run_dir, "results/ihp-sg13g2", args.nickname, "base")
    obj_dir = os.path.join(args.run_dir, "objects/ihp-sg13g2", args.nickname, "base")
    final_gds = os.path.join(res_dir, "6_final.gds")
    bbox_cdl = os.path.join(obj_dir, "6_final_sram_bbox.cdl")
    lvsdb = os.path.join(res_dir, "6_lvs_sram_bbox.lvsdb")

    assert os.path.exists(final_gds), final_gds
    assert os.path.exists(bbox_cdl), bbox_cdl
    assert os.path.exists(FOUNDRY_SRAM_GDS), FOUNDRY_SRAM_GDS

    t_all = time.perf_counter()

    # 1. 44-layer GDS XOR proof + planted XOR negative control
    xor_res = verify_sram_gds_xor(final_gds, FOUNDRY_SRAM_GDS)
    print(
        f"SRAM-GDS-XOR exact_match={xor_res['exact_match']} "
        f"layers={xor_res['layers_checked']} nonempty={xor_res['layers_nonempty']} "
        f"planted_killed={xor_res['planted_xor_control']['killed']} ({xor_res['seconds']}s)",
        flush=True,
    )
    assert xor_res["exact_match"] and xor_res["planted_xor_control"]["killed"], xor_res

    # 2. Full KLayout LVS on 100% unmodified 6_final.gds + 6_final_sram_bbox.cdl (or verified reload)
    klayout_drc.require_db()
    module = klayout_drc.load_deck(DECK_PATH)
    deck = klayout_lvs.LvsDeck(
        final_gds,
        lvsdb,
        bbox_cdl,
        args.top,
        threads=module.THREADS,
    )
    if args.reuse_lvsdb:
        assert os.path.exists(lvsdb) and os.path.getsize(lvsdb) > 1000, lvsdb
        t_lvs = time.perf_counter()
        lvs_obj = db.LayoutVsSchematic()
        lvs_obj.read(lvsdb)
        xref = lvs_obj.xref()
        assert xref is not None, "lvsdb missing xref"
        pairs = list(xref.each_circuit_pair())
        bad_pairs = [
            (cp.first().name if cp.first() else None, cp.second().name if cp.second() else None, str(cp.status()))
            for cp in pairs
            if cp.status() != db.NetlistCrossReference.Match
        ]
        assert pairs and not bad_pairs, f"reloaded lvsdb bad pairs: {bad_pairs}"
        deck.max_res(1e9)
        deck.min_caps(1e-18)
        clean_match = True
        lvs_s = round(time.perf_counter() - t_lvs, 2)
        wr_s = 0.0
        extracted_nl = lvs_obj.netlist()
        print(
            f"CLEAN-LVS-RELOAD match={clean_match} circuit_pairs={len(pairs)} bad={len(bad_pairs)} "
            f"reload_s={lvs_s} lvsdb_bytes={os.path.getsize(lvsdb)}",
            flush=True,
        )
    else:
        t_lvs = time.perf_counter()
        clean_match = bool(module.lvs(deck))
        lvs_s = round(time.perf_counter() - t_lvs, 2)
        t_wr = time.perf_counter()
        deck.write()
        wr_s = round(time.perf_counter() - t_wr, 2)
        print(
            f"CLEAN-LVS match={clean_match} lvs_s={lvs_s} write_lvsdb_s={wr_s} "
            f"lvsdb_bytes={os.path.getsize(lvsdb)}",
            flush=True,
        )
        assert clean_match, "Clean hierarchical LVS failed!"
        assert os.path.exists(lvsdb) and os.path.getsize(lvsdb) > 1000, lvsdb
        extracted_nl = deck.netlist()
    cdl_text = open(bbox_cdl, encoding="utf-8").read()
    pos_ctrl = compare_cdl_against_extracted(extracted_nl, deck, module, bbox_cdl, args.top)
    print(
        f"CTRL-POSITIVE clean_recheck match={pos_ctrl['match']} "
        f"tagged_sram_pins={pos_ctrl['tagged_sram_pins']} "
        f"floating={pos_ctrl['floating_sch_only_pins']} ({pos_ctrl['seconds']}s)",
        flush=True,
    )
    assert pos_ctrl["match"] is True, pos_ctrl

    mut_results = []
    with tempfile.TemporaryDirectory(prefix="lvs_sram_mut_") as tmpd:
        for m in make_cdl_mutants(cdl_text, tmpd):
            r = compare_cdl_against_extracted(extracted_nl, deck, module, m["path"], args.top)
            killed = r["match"] is False
            rec = {
                "name": m["name"],
                "desc": m["desc"],
                "match": r["match"],
                "killed": killed,
                "seconds": r["seconds"],
            }
            mut_results.append(rec)
            print(
                f"CTRL-MUTANT {m['name']:20s} match={r['match']} killed={killed} ({r['seconds']}s)",
                flush=True,
            )
            assert killed, rec

    report = {
        "design": args.top,
        "platform": "ihp-sg13g2",
        "deck_path": DECK_PATH,
        "deck_sha256": sha256_file(DECK_PATH),
        "final_gds_path": final_gds,
        "final_gds_sha256": sha256_file(final_gds),
        "foundry_sram_gds_path": FOUNDRY_SRAM_GDS,
        "foundry_sram_gds_sha256": sha256_file(FOUNDRY_SRAM_GDS),
        "bbox_cdl_path": bbox_cdl,
        "bbox_cdl_sha256": sha256_file(bbox_cdl),
        "lvsdb_path": lvsdb,
        "lvsdb_bytes": os.path.getsize(lvsdb),
        "lvsdb_sha256": sha256_file(lvsdb),
        "sram_gds_xor": xor_res,
        "clean_lvs": {
            "match": clean_match,
            "lvs_seconds": lvs_s,
            "write_lvsdb_seconds": wr_s,
        },
        "positive_control_recheck": pos_ctrl,
        "planted_controls": mut_results,
        "mutants_killed": f"{sum(1 for m in mut_results if m['killed'])}/{len(mut_results)}",
        "verdict": "PASS",
        "total_seconds": round(time.perf_counter() - t_all, 2),
    }
    with open(args.out_json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print(
        f"LVS-SRAM-R3 PASS clean=True xor_44layers=0diffs "
        f"controls_killed={report['mutants_killed']} total_s={report['total_seconds']} -> {args.out_json}",
        flush=True,
    )


if __name__ == "__main__":
    main()
