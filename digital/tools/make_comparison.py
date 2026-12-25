#!/usr/bin/env python3
"""Write COMPARISON.md: what the two layouts gave against what our models predicted, misses first.

Reads only the recorded results inside the release folder; every result number printed is read from those files or
computed from what they hold.
usage: python3 make_comparison.py RELEASE_DIR [--headline] > COMPARISON.md        (stdlib only)
A prediction counts as missed when the layout's value differs from it by more than 10 % (stated in the output).
The rule is applied to every pair of numbers the first table shows. Sentences that give a verdict or a cause were
written for the results recorded here: the script stops (fits) instead of printing one they no longer support.
--headline prints only the short list of headline results that README.md carries.
"""
import hashlib
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

REL = sys.argv[1]
DR = os.path.join(REL, "digital", "results")
OP = os.path.join(REL, "optical")
TOL = 0.10
RUNS = ["mont_mul_top-koalabear-s1-r1", "ntt_bfly_top-koalabear-s1-r1",
        "mont_mul_top-babybear-s1-r1", "mont_mul_top-babybear-s0-r1"]
NAME = {"mont_mul_top": "Montgomery multiplier", "ntt_bfly_top": "NTT butterfly"}
# the IHP SG13G2 cell families exp03 built its netlists from (cells_by_op of ihp_sg13g2_typ in exp03's Liberty parser)
EXP03_FAM = ("and2", "buf", "inv", "mux2", "nand2", "nor2", "or2", "xnor2", "xor2")
EM_RUNS = ("run-SA", "run-B", "run-45A", "run-45B")


def load(*p):
    with open(os.path.join(*p), encoding="utf-8") as f:
        return json.load(f)


def text(*p):
    with open(os.path.join(*p), encoding="utf-8", errors="replace") as f:
        return f.read()


FIELD = {"koalabear": "KoalaBear", "babybear": "BabyBear"}


def label(m):
    return f"{NAME[m['top']]}, {FIELD[m['field']]}, {'sparse' if m['sparse'] else 'generic'} reduction"


def pct(x):
    return f"{(x - 1) * 100:+.2f} %"


def at_most(x, nd=2):
    """A share as a percentage, rounded up: an "at most", or the upper end of a range, must not be exceeded."""
    return f"{math.ceil(x * 10 ** (nd + 2) - 1e-9) / 10 ** nd:.{nd}f}%"


def at_least(x, nd=1):
    """A share as a percentage, rounded down: the lower end of a range must not lie above its smallest value."""
    return f"{math.floor(x * 10 ** (nd + 2) + 1e-9) / 10 ** nd:.{nd}f}%"


def fits(cond, what):
    """Stop instead of printing a sentence that the recorded results no longer support."""
    if not cond:
        sys.exit(f"make_comparison.py: the recorded results no longer support the text about {what}; rewrite it")


def census(run):
    """Standard cells of a final netlist: (in exp03's families, {other logic family: count}, flip-flops, tie cells)."""
    fam = cells[run]
    aside = ("df", "sdf", "tie")
    return (sum(fam.get(k, 0) for k in EXP03_FAM),
            {k: n for k, n in fam.items() if k not in EXP03_FAM and not k.startswith(aside)},
            sum(n for k, n in fam.items() if k.startswith(aside[:2])),
            sum(n for k, n in fam.items() if k.startswith("tie")))


metrics = load(DR, "metrics.json")
assert sorted(metrics) == sorted(RUNS), sorted(metrics)
rs = text(REL, "repeat.sh")


def stage(name):
    """The lines of one stage of repeat.sh."""
    m = re.search(rf"^  {re.escape(name)}\)\n(.*?)(?=^  [a-z0-9*_-]+\)|\Z)", rs, re.M | re.S)
    return m.group(1) if m else ""


gl, drc_cats, drc_desc, dens, cells, clock, antenna, nfill, nicks = {}, {}, {}, {}, {}, {}, {}, {}, {}
for run in RUNS:
    gl_log = text(DR, "gl-sim", run + ".log")
    rows = re.findall(r"^(netlist|control_\w+) \| compile-warnings=(\d+) \| RESULT (PASS|FAIL) vectors=(\d+) "
                      r"mismatches=(\d+) \| result-lines=1$", gl_log, re.M)
    gl[run] = {r[0]: (r[2], int(r[3]), int(r[4])) for r in rows}
    # the netlist and three negative controls, and no result line in another shape. The text below ("correctness
    # rests on the gate-level simulations", "each must fail") was written for a netlist that passes and controls
    # that fail.
    fits(len(rows) == len(gl[run]) == len(re.findall(r"RESULT (?:PASS|FAIL)", gl_log)) == 4
         and gl[run].get("netlist", ("", 0, 1))[0] == "PASS" and gl[run]["netlist"][2] == 0
         and all(v[0] == "FAIL" and v[2] > 0 for k, v in gl[run].items() if k != "netlist"),
         f"the gate-level simulations of {run}")
    base = os.path.join(DR, "orfs-runs", run, "reports", "ihp-sg13g2")
    fits(len(os.listdir(base)) == 1, f"the report folder of {run}")
    nick = nicks[run] = os.listdir(base)[0]
    root = ET.parse(os.path.join(base, nick, "base", "6_drc.lyrdb")).getroot()
    cats, items = {}, root.find("items")
    for it in (items.findall("item") if items is not None else []):
        k = (it.findtext("category") or "").strip("'")
        cats[k] = cats.get(k, 0) + 1
    for c in root.iter("category"):
        nm = (c.findtext("name") or "").strip("'")
        if nm:
            drc_desc[nm] = (c.findtext("description") or "").strip()
    drc_cats[run] = cats
    fits(sum(cats.values()) == metrics[run]["orfs_drc_count"], f"the DRC marker count of {run}")
    # the maximum clock formed from period and slack against the one the flow's own report gives
    fits(math.isclose(metrics[run]["fmax_mhz"], metrics[run]["orfs_fmax_mhz"], rel_tol=1e-4),
         f"the maximum clock of {run}")
    dens[run] = {m.group(1): (float(m.group(2)), float(m.group(3)), float(m.group(4))) for m in re.finditer(
        r"^DENSITY (\S+) drawn=\S+ fill=\S+ drawn_pct=([\d.]+) fill_pct=([\d.]+) union_pct=([\d.]+)",
        text(DR, "density", run + ".txt"), re.M)}
    # cell families (sg13g2_<family>_<drive>) of the instances in the final netlist
    fam = {}
    for cell in re.findall(r"^\s*sg13g2_(\w+)\s+\S+\s*\(", text(DR, "orfs-runs", run, "results", "ihp-sg13g2", nick,
                                                             "base", "6_final.v"), re.M):
        k = re.sub(r"_\d+$", "", cell)
        fam[k] = fam.get(k, 0) + 1
    cells[run] = fam
    rep = load(DR, "orfs-runs", run, "logs", "ihp-sg13g2", nick, "base", "6_report.json")
    clock[run] = sum(rep.get(f"finish__design__instance__count__class:{c}", 0) for c in ("clock_buffer", "clock_inverter"))
    antenna[run] = rep.get("finish__design__instance__count__class:antenna_cell", 0)
    # "the router added antenna diodes": the routing logs report as many inserted diodes as the layout holds
    routed = "".join(text(DR, "orfs-runs", run, "logs", "ihp-sg13g2", nick, "base", f) for f in
                     ("5_1_grt.log", "5_2_route.log"))
    fits(sum(map(int, re.findall(r"^\[INFO GRT-0015\] Inserted (\d+) diodes\.$", routed, re.M))) == antenna[run],
         f"where the antenna diodes of {run} come from")
    nfill[run] = (rep["finish__design__instance__count__class:fill_cell"], rep["finish__design__instance__count"])
    # "includes leakage": the flow's total power is its internal, switching and leakage power together, and
    # metrics.json carries that total and that leakage
    fits(math.isclose(rep["finish__power__total"], sum(rep[f"finish__power__{k}__total"] for k in
                                                       ("internal", "switching", "leakage")), rel_tol=1e-5)
         and math.isclose(rep["finish__power__total"] * 1e3, metrics[run]["power_mw_at_clock"], rel_tol=1e-5)
         and math.isclose(rep["finish__power__leakage__total"] * 1e6, metrics[run]["leakage_uw"], rel_tol=1e-5),
         f"what the flow's total power of {run} includes")
lvs_re = {m.group(1): (m.group(2), m.group(3), m.group(5)) for m in re.finditer(
    r"^CASE (\S+) expect=(\S+) got=(\S+) rc=(\d+) (PASS|FAIL)$", text(DR, "lvs-realign", "lvs.log"), re.M)}
lvs_sum = re.search(r"^LVS-REALIGN-SUMMARY .*$", text(DR, "lvs-realign", "lvs.log"), re.M).group(0)

d3 = load(OP, "drc", "drc_summary.json")
d2 = load(OP, "drc", "r2-before-fills", "drc_summary.json")
fills = load(OP, "build", "fills.json")["summary"]
clo = load(OP, "closure", "closure.json")
mw = load(OP, "metal-width", "metal_width_pair.json")
em = {}
for mesh, run in (("A", "run-SA"), ("B", "run-B")):
    r = load(OP, "em", "results", run, "results.json")["results"][mesh]["orientations"]
    em[mesh] = [r["0deg"]["per_wavelength"]["1.55"]["fundamental"]["neff"],
                load(OP, "em", "results", "run-45" + mesh, "results45.json")["neff_1550"],
                r["90deg"]["per_wavelength"]["1.55"]["fundamental"]["neff"]]
n06 = clo["exp06_neff_0_45_90"]
# the EMpy records against our first run of the same solves: compare_json.py listings at atol 0
fr_n, fr_diff, fr_max = 0, 0, 0.0
for run in EM_RUNS:
    t = text(OP, "em", "first-run-compare", run + ".txt")
    m = re.match(r"DIFFERENT (\d+) of (\d+) values|SAME (\d+) values", t)
    d = [abs(float(x)) for x in re.findall(r"\(diff (-?[0-9.]+(?:e[-+]?[0-9]+)?)\)", t)]
    assert m and len(d) == int(m.group(1) or 0) == len(t.splitlines()) - 1, (run, t[:80])
    fr_n, fr_diff, fr_max = fr_n + int(m.group(2) or m.group(3)), fr_diff + len(d), max([fr_max] + d)


def first_run(run, path, shipped):
    """The first run's value of one recorded number: the listing's left side where the two runs differ."""
    m = re.search(rf"^\s*{re.escape(path)}: (\S+) != (\S+) \(diff ", text(OP, "em", "first-run-compare", run + ".txt"),
                  re.M)
    fits(not m or float(m.group(2)) == shipped, f"the first-run listing of {run}")
    return float(m.group(1)) if m else shipped


# "The closure below was computed with the first run's indices": the indices closure.json says it used are the
# first run's values of the records the index table shows
for mesh, run in (("A", "run-SA"), ("B", "run-B")):
    q = f"/results/{mesh}/orientations/%s/per_wavelength/1.55/fundamental/neff"
    fits(clo["runs"]["empy" + mesh]["neff_0_45_90"] == [
        first_run(run, q % "0deg", em[mesh][0]), first_run("run-45" + mesh, "/neff_1550", em[mesh][1]),
        first_run(run, q % "90deg", em[mesh][2])], f"the mode indices the closure used on mesh {mesh}")
fits(clo["runs"]["exp06"]["neff_0_45_90"] == n06, "the mode indices the closure used for our solver")
F1, F2, F4 = ("chiplet_1x_zero_bias_fid_vs_DFT16", "cascade_2x_monarch2_with_link_skew_calib_fid",
              "cascade_4x_monarch4_64param_fid")
p = []
w = p.append
# every quantity exp03 predicted that the layout also gives: (name, layout's key, exp03's key, key of layout / exp03)
QTY = (("combinational area", "combinational_area_um2", "area_um2", "comb_area_over_exp03"),
       ("combinational cells", "combinational_count", "reachable_cells", "comb_count_over_exp03"),
       ("maximum clock", "fmax_mhz", "fmax_MHz", "fmax_over_exp03"),
       ("energy per cycle", "energy_pj_per_cycle_default_activity", "e_total_pJ", "energy_over_exp03"),
       ("leakage", "leakage_uw", "leakage_uW", "leakage_over_exp03"))
LEAK_NOTE = "not like for like, see the note under the first table"
for m in metrics.values():
    if "exp03" in m:
        # metrics.json holds the first four ratios; the leakage ratio is formed here and rounded the same way
        m["leakage_over_exp03"] = round(m["leakage_uw"] / m["exp03"]["leakage_uW"], 4)
        for _, lk, xk, rk in QTY:
            fits(m[rk] == round(m[lk] / m["exp03"][xk], 4), f"the recorded ratio {rk}")
            fits(abs(abs(m[rk] - 1) - TOL) > 1e-4, f"{rk}, which rounding puts on the {TOL:.0%} limit")
s1, s0 = metrics["mont_mul_top-babybear-s1-r1"], metrics["mont_mul_top-babybear-s0-r1"]
# sparse / generic for each of these quantities: (name, as exp03 predicted, in the layouts)
sg = [(what, s1["exp03"][xk] / s0["exp03"][xk], s1[lk] / s0[lk]) for what, lk, xk, _ in QTY]
fits(all(abs(abs(b / a - 1) - TOL) > 1e-4 for _, a, b in sg), f"a sparse / generic ratio on the {TOL:.0%} limit")
ra_pred, ra_lay = sg[0][1], sg[0][2]
e = clo["runs"]
if "--headline" in sys.argv[2:]:
    for run in RUNS:
        m, nl = metrics[run], gl[run]["netlist"]
        rr = lvs_re.get(run[:-3], ("-", "-", "-"))
        w(f"- **{label(m)}**: {m['combinational_area_um2']} um2 of logic in {m['combinational_count']} cells "
          f"({m['stdcell_area_um2']} um2 in {m['stdcell_count']} standard cells with the flip-flops and the clock "
          f"tree), maximum clock {m['fmax_mhz']} MHz; final netlist "
          f"{nl[1] - nl[2]} of {nl[1]} vectors right; LVS with the flow's deck "
          f"{'match' if m['lvs_match'] else 'NO MATCH'}, with the re-aligned deck {rr[1]}.")
    w(f"- **Sparse against generic reduction (BabyBear multiplier)**: logic area ratio {ra_lay:.4f} in the layouts; "
      f"our earlier model predicted {ra_pred:.4f}.")
    w(f"- **Target-D2**: our rule deck passes {d3['n_pass']} of {d3['n_rules']} rules on the final layout (r3); the "
      f"layout as first carried over (r2) had {sum(v['violations'] for v in d2['rules'].values())} markers. 16 x 16 "
      f"closure {e['exp06'][F1]} with our solver's mode indices, {e['empyA'][F1]} and {e['empyB'][F1]} with the "
      "second solver's (two meshes).")
    print("\n".join(p))
    sys.exit(0)

# ---------------------------------------------------------------- misses
miss = []
ctl = {k: v for k, v in lvs_re.items() if k.startswith("ctl-")}
for run in RUNS:
    m = metrics[run]
    if not m["lvs_match"]:
        rr = lvs_re.get(run[:-3])
        # The cause named here was found on a layout with antenna diodes, and the layouts that match hold none.
        # The logs show it. Before the simplification the flow's deck pairs the diode cell on both sides: it is
        # not among the cells it flattens for want of a partner. After it, the second alignment of the re-aligned
        # deck finds the diode cell, and nothing else, in the schematic alone.
        flow = text(DR, "orfs-runs", run, "logs", "ihp-sg13g2", nicks[run], "base", "6_lvs.log").split(
            "Starting SG13G2 LVS Simplification", 1)
        again = text(DR, "lvs-realign", "runs", run[:-3] + ".log").split("second alignment after simplification", 1)
        lost = re.findall(r"Flatten (schematic circuit \(no layout\)|layout cell \(no schematic\)): (\S+)",
                          again[-1]) if len(again) == 2 else []
        fits(antenna[run] > 0 and all(antenna[r] == 0 for r in RUNS if metrics[r]["lvs_match"]) and rr and ctl
             and len(flow) == 2 and "Starting SG13G2 LVS Alignment" in flow[0]
             and not re.search(r"Flatten [^\n]*antenna", flow[0], re.I)
             and lost and all(side.startswith("schematic") and "ANTENNA" in c.upper() for side, c in lost),
             f"the cause of the LVS failure of {run}")
        caught = sum(v[1] == "nomatch" for v in ctl.values())
        miss.append(f"**LVS with the flow's own IHP deck fails on the {label(m)}** (`{run}`): the router added "
                    f"antenna diodes ({antenna[run]} in this layout, none in the layouts that match), and the deck's "
                    "netlist simplification removes the diode cell on the layout side "
                    f"only. With one added step (align the netlists again after simplifying) the same layout "
                    f"{'matches' if rr[1] == 'match' else 'still does not match'}; "
                    + (f"the {len(ctl)} planted netlist errors are still caught" if caught == len(ctl) else
                       f"only {caught} of the {len(ctl)} planted netlist errors are still caught")
                    + f" ({lvs_sum.split(' ', 1)[1]}). See `digital/results/lvs-realign/`.")
vac = [run for run in RUNS if metrics[run]["lec_vacuous"]]
if vac:
    miss.append(f"**The flow's logic-equivalence check compared nothing** on {len(vac)} of {len(RUNS)} layouts "
                f"(outputs collected per design: " + ", ".join(f"{metrics[r]['lec_outputs_collected']}" for r in vac)
                + "). Correctness after layout rests on the gate-level simulations below instead.")
dirty = [run for run in RUNS if metrics[run]["orfs_drc_count"]]
if dirty:
    cats = sorted({c for r in dirty for c in drc_cats[r]})
    dens_only = all(re.search(r"density|coverage", drc_desc.get(c, ""), re.I) for c in cats)
    # "stays below the minimum density": each such rule gives a range for one metal layer, and that layer's
    # density in the table below is under the range's lower end in every layout that has the marker
    lim = {c: re.search(r"\b((?:Top)?Metal\d)\b.*?= ([\d.]+) \.\. ([\d.]+)", drc_desc.get(c, "")) for c in cats}
    fits(not dens_only or all(lim[c] and dens[r][lim[c].group(1)][2] < float(lim[c].group(2))
                              for r in dirty for c in drc_cats[r]), "the metal densities under the density rules")
    miss.append(f"**DRC is not clean on {len(dirty)} of {len(RUNS)} layouts**: " + ", ".join(
        f"`{r}` {metrics[r]['orfs_drc_count']}" for r in dirty) + " markers, in the rules " + "; ".join(
        f"`{c}` ({drc_desc.get(c) or 'no description in the report'})" for c in cats) + "." + (
        " All of them are metal density rules, which apply to a whole chip: a block this small, with the flow's "
        "fill, stays below the minimum density (table below)." if dens_only else ""))
for run in RUNS:
    m = metrics[run]
    if "exp03" not in m:
        continue
    parts = [f"{what} {m[rk]} ({pct(m[rk])}" + ("; " + LEAK_NOTE if what == "leakage" else "") + ")"
             for what, _, _, rk in QTY if abs(m[rk] - 1) > TOL]
    if parts:
        miss.append(f"**exp03 against the layout, {label(m)}** (layout / prediction): " + ", ".join(parts) + ".")
sg_off = [f"{what} {a:.4f} predicted, {b:.4f} in the layouts" + (f" ({LEAK_NOTE})" if what == "leakage" else "")
          for what, a, b in sg if abs(b / a - 1) > TOL]
if sg_off:
    miss.append("**What the sparse reduction saves (BabyBear multiplier)**, sparse / generic: " + "; ".join(sg_off)
                + (f". In combinational area the generic layout came out at {s0['comb_area_over_exp03']} of its own "
                   f"prediction and the sparse one at {s1['comb_area_over_exp03']}."
                   if abs(ra_lay / ra_pred - 1) > TOL else "."))
if d2["verdict"] != "PASS":
    bad = {k: v["violations"] for k, v in d2["rules"].items() if not v["pass"]}
    r5 = d2["rules"]["R5"]
    # "notches where ridge shapes meet" and the fills that close them were written for rule R5 alone: as many
    # notch markers as ridge fills, as many spacing markers, no other kind, and none of them left in r3
    fits(list(bad) == ["R5"] and r5["space_markers"] + r5["notches"] + r5["touches"] == bad["R5"]
         and r5["notches"] == r5["space_markers"] == fills["2/0"]["fills"] and d3["rules"]["R5"]["violations"] == 0,
         "the rule the first optical layout failed")
    miss.append(f"**The optical die as first carried over (r2) failed our rule deck**: R5 ({r5['rule']}): "
                f"{bad['R5']} markers, {r5['space_markers']} for spacing and {r5['notches']} for notches. They sit "
                f"in sharp notches where ridge shapes meet; r3 adds {fills['2/0']['fills']} small ridge fills "
                f"({fills['2/0']['fill_area_um2']} um2 in all) and {fills['3/0']['fills']} slab fills "
                f"({fills['3/0']['fill_area_um2']} um2), and passes {d3['n_pass']} of {d3['n_rules']} rules.")
gaps = [abs(em[x][i] - n06[i]) for x in "AB" for i in range(3)]
shift4 = [v[F1] for k, v in clo["uniform_shift"].items() if math.isclose(float(k.split("=")[1]), 1e-4)]
fid_em = [e["empyA"][F1], e["empyB"][F1]]
trims = [e[k][t] for k in ("empyA", "empyB") for t in ("chiplet_1x_out_trim_fid", "chiplet_1x_gauge_fid")]
if any(abs(f / e["exp06"][F1] - 1) > TOL for f in fid_em):
    # "collapses", "already lowers" and "did not recover it" were written for fidelities far below ours
    fits(max(fid_em + trims) < 0.5 * e["exp06"][F1] and all(x < e["exp06"][F1] for x in shift4),
         "the optical closure with the second solver's indices")
    miss.append(f"**The 16x16 optical closure collapses with the second solver's mode indices**: zero-bias fidelity "
                f"{e['exp06'][F1]} with our solver's indices, {e['empyA'][F1]} (mesh A) and {e['empyB'][F1]} (mesh B) "
                f"with EMpy's. The two solvers' indices differ by {min(gaps):.1e} to {max(gaps):.1e} (table below), and "
                + (f"a uniform index shift of only 1e-4 already lowers the fidelity to {shift4[0]}. " if shift4 else "")
                + "Re-setting the phases at the chip's edges (the re-trims in the table below) did not recover it: best "
                "values reached "
                f"{e['empyA']['chiplet_1x_out_trim_fid']} / {e['empyB']['chiplet_1x_out_trim_fid']} (output phases only) and "
                f"{e['empyA']['chiplet_1x_gauge_fid']} / {e['empyB']['chiplet_1x_gauge_fid']} (input and output phases); "
                "these are values reached, not bounds.")
if mw["rows_whose_distance_equals_exp07_width"]:
    x07, r7 = re.fullmatch(r"min ([0-9.]+)", mw["rule_detail"]), d3["rules"]["R7"]
    # "was a measuring artefact" holds when every width exp07 reported is such a distance
    fits(x07 and mw["rows_whose_distance_equals_exp07_width"] == mw["n_metal_polygons"], "exp07's metal width reading")
    miss.append(f"**exp07's metal minimum width ({x07.group(1)} um) was a measuring artefact**: for "
                f"{mw['rows_whose_distance_equals_exp07_width']} of {mw['n_metal_polygons']} metal polygons the width "
                f"exp07 reported equals a vertex-to-edge distance from its fallback path, not a width across the metal. "
                f"The KLayout deck's width check (rule R7, >= {r7['threshold']} um) "
                f"{'passes' if r7['pass'] and not r7['width_markers'] else 'does not pass'}.")

w("# What the layouts gave, against what our models predicted\n")
w("Generated by `digital/tools/make_comparison.py` from the recorded results in this folder; every result number is "
  "read from those files or computed from what they hold. "
  f"A prediction counts as missed when the layout differs from it by more than {TOL:.0%}. The "
  "list of misses also holds checks that failed or compared nothing, and one earlier result of ours that was "
  "wrong.\n")
w("Names: exp03, exp06, exp07 and exp09 are earlier studies of ours. exp03 estimated the multipliers' area, cell "
  "count, timing, energy and leakage before any layout; exp06 holds the mode indices from our own mode solver; "
  "exp07 is our own layout "
  "rule checker; exp09 drew Target-D2 and computes its transfer matrix from the drawn routes. The reduction is "
  "Montgomery's reduction step (REDC): the generic form multiplies by two constants with general multipliers, the "
  "sparse form replaces both products by shifts and adds, which primes of the form 2^31 - 2^K + 1 allow. DRC is "
  "the design-rule check, LVS the layout-versus-schematic check, LEC the logic-equivalence check.\n")
w("## Misses\n")
for i, t in enumerate(miss, 1):
    w(f"{i}. {t}")
w("")

# ---------------------------------------------------------------- digital
w("## Digital: ntt31 on IHP SG13G2, OpenROAD-flow-scripts\n")
per = sorted({m["clock_period_ns"] for m in metrics.values()})
w(f"Clock constraint {' / '.join(f'{x:g} ns' for x in per)} ({' / '.join(f'{1e3 / x:g} MHz' for x in per)}); "
  "maximum clock = 1 / (period - worst setup slack). exp03 is our earlier model: Liberty timing and area of the "
  "same cell library, no placement or wires from a real layout, on netlists that it built itself from simple "
  "gates (the cell families of both are counted below). Its energy is dynamic energy at its own switching "
  "activity; the flow's power uses default activity and includes leakage (at most "
  f"{at_most(max(m['leakage_uw'] * 1e-3 / m['power_mw_at_clock'] for m in metrics.values()))} of it in these "
  "runs), so the energy ratio is indicative only.\n")
w("| Run | Design | Comb. area um2 (exp03) | Comb. cells (exp03) | Max clock MHz (exp03) | Energy pJ/cycle (exp03) "
  "| Leakage uW (exp03) | Stdcell area um2 | Die um2 | Hold slack ns |")
w("|---|---|---|---|---|---|---|---|---|---|")
for run in RUNS:
    m = metrics[run]
    x = m.get("exp03", {})
    w(f"| `{run}` | {label(m)} | {m['combinational_area_um2']} ({x.get('area_um2', '-')}) | "
      f"{m['combinational_count']} ({x.get('reachable_cells', '-')}) | {m['fmax_mhz']} ({x.get('fmax_MHz', '-')}) | "
      f"{m['energy_pj_per_cycle_default_activity']} ({x.get('e_total_pJ', '-')}) | "
      f"{m['leakage_uw']} ({x.get('leakage_uW', '-')}) | {m['stdcell_area_um2']} | "
      f"{m['die_area_um2']} | {m['hold_wns_ns']} |")
w("")
fsh = [a / b for a, b in nfill.values()]
w("Leakage is not like for like. exp03 summed the library's leakage over the cells of its own netlist. The flow's "
  f"figure is its total for the placed design, in which {at_least(min(fsh))} to {at_most(max(fsh), 1)} of the placed "
  "cells are "
  "fill cells; the flow's fill for this process includes decoupling cells, which have a leakage value in the "
  "library. We did not break the flow's figure down by kind of cell, so its ratio to exp03's says little about "
  "the logic.\n")
w("Sparse against generic reduction, BabyBear multiplier, sparse / generic as exp03 predicted it and in the "
  "layouts: " + "; ".join(f"{what} {a:.4f} and {b:.4f}" for what, a, b in sg) + ".\n")
pred = [r for r in RUNS if "exp03" in metrics[r]]
if pred:
    w("### What the multipliers are built from\n")
    w(f"exp03 built its netlists from {len(EXP03_FAM)} cell families of the library ({', '.join(EXP03_FAM)}). The "
      "flow synthesizes its netlist from the RTL with Yosys and ABC, which restructure the logic and use the "
      "library's other cells as well. Standard cells in each multiplier's final netlist (`6_final.v`), by family:\n")
    w("| Run | Standard cells | In exp03's families | In other logic families | Most common other families "
      "| Flip-flops | Tie cells |")
    w("|---|---|---|---|---|---|---|")
    share, by_class = [], True
    for run in pred:
        m = metrics[run]
        same, other, ff, tie = census(run)
        no = sum(other.values())
        assert same + no + ff + tie == m["stdcell_count"] and ff == m["sequential_count"], (run, same, no, ff, tie)
        share.append(no / (same + no))
        by_class = by_class and m["combinational_count"] == same + no + tie - clock[run]
        w(f"| `{run}` | {same + no + ff + tie} | {same} | {no} ({share[-1]:.1%} of the logic cells) | "
          + ", ".join(f"{k} {n}" for k, n in sorted(other.items(), key=lambda t: (-t[1], t[0]))[:3])
          + f" | {ff} | {tie} |")
    w("")
    fits(by_class, "the two ways of counting cells")
    w("These counts go by cell name. The flow's count of combinational cells in the first table goes by "
      "OpenROAD's cell classes: it includes the tie cells and leaves out the clock tree's buffers and "
      "inverters.\n")
    ms = [metrics[r] for r in pred]
    w((f"All {len(pred)} multiplier layouts are smaller and faster than exp03 predicted, and each holds fewer "
       "combinational cells than exp03's netlist (first table). " if all(
           m["comb_area_over_exp03"] < 1 < m["fmax_over_exp03"]
           and m["combinational_count"] < m["exp03"]["reachable_cells"] for m in ms) else "")
      + f"{min(share):.1%} to {max(share):.1%} of the layouts' logic cells are of families that exp03 never used. "
      "We did not measure how much of each miss this difference between the netlists explains.\n")
w("### Checks on each layout\n")
nvec = sorted({v[1] for g in gl.values() for v in g.values()})
fits(len(nvec) == 1, "the number of vectors in the gate-level simulations")
w(f"| Run | Gate-level sim ({nvec[0]} vectors) | Negative controls (mismatches; each must fail) | Flow DRC markers | "
  "LVS, flow's deck | LVS, re-aligned deck | LEC outputs compared |")
w("|---|---|---|---|---|---|---|")
for run in RUNS:
    m, g = metrics[run], gl[run]
    nl = g["netlist"]
    ctl = ", ".join(f"{k[8:]} {v[0]} {v[2]}" for k, v in sorted(g.items()) if k != "netlist")
    rr = lvs_re.get(run[:-3], ("-", "-", "-"))
    w(f"| `{run}` | {nl[0]} ({nl[2]} mismatches of {nl[1]}) | {ctl} | {m['orfs_drc_count']} | "
      f"{'match' if m['lvs_match'] else 'NO MATCH'} | {rr[1]} | {m['lec_outputs_collected']} |")
w("")
# "on the butterfly layout": repeat.sh builds every planted case from the butterfly's run, and the log holds them all
bf = re.search(r"^\s*design (\S+); BF=", stage("lvs-realign"), re.M)
planted = re.findall(r"\b(ctl-[a-z-]+)=(\S+?)/", stage("lvs-realign"))
fits(bf and metrics.get(bf.group(1) + "-r1", {}).get("top") == "ntt_bfly_top" and all(src == "$BF" for _, src in planted)
     and sorted(k for k, _ in planted) == sorted(k for k in lvs_re if k.startswith("ctl-")) != [],
     "the layout the LVS errors were planted on")
w("Planted LVS errors on the butterfly layout (must not match): " + ", ".join(
    f"{k} -> {v[1]}" for k, v in lvs_re.items() if k.startswith("ctl-")) + f". {lvs_sum}.\n")
w("### Metal density, drawn plus fill (percent of die)\n")
layers = list(dens[RUNS[0]])
w("| Run | " + " | ".join(layers) + " |")
w("|---|" + "---|" * len(layers))
for run in RUNS:
    w(f"| `{run}` | " + " | ".join(f"{dens[run][x][2]}" for x in layers) + " |")
w("")

# ---------------------------------------------------------------- optical
w("## Optical: Target-D2 16x16 chiplet on Luxtelligence LNOI400\n")
w(f"Rule deck (ours, written from the PDK files): r2 {d2['verdict']} {d2['n_pass']}/{d2['n_rules']}, "
  f"r3 {d3['verdict']} {d3['n_pass']}/{d3['n_rules']}.\n")
w("| Rule | Threshold | r2 markers | r3 markers |")
w("|---|---|---|---|")
for k, v in d3["rules"].items():
    w(f"| {k}: {v['rule']} | {v['threshold']} | {d2['rules'][k]['violations']} | {v['violations']} |")
w("")
w("Mode index of the rib at 1.55 um: our solver (exp06) against EMpy, a full-vectorial solver from another code "
  "base, on two meshes.\n")
w("| Orientation | exp06 | EMpy mesh A | A - exp06 | EMpy mesh B | B - exp06 |")
w("|---|---|---|---|---|---|")
for i, o in enumerate(("0 deg", "45 deg", "90 deg")):
    w(f"| {o} | {n06[i]} | {em['A'][i]:.6f} | {em['A'][i] - n06[i]:+.2e} | {em['B'][i]:.6f} | "
      f"{em['B'][i] - n06[i]:+.2e} |")
w("")
# each tolerance named below stands in its own stage of repeat.sh, and no other one does
fits(set(re.findall(r"--atol (\S+)", stage("optical-em"))) == {"1e-7"}
     and set(re.findall(r"--atol (\S+)", stage("optical-closure"))) == {"2e-6"}, "the tolerances repeat.sh compares with")
# "made with the scripts shipped here": the two records that name their script name the shipped one
with open(os.path.join(OP, "em", "empy_rib.py"), "rb") as f:
    rib = hashlib.sha256(f.read()).hexdigest()
fits(all(load(OP, "em", "results", "run-45" + x, "results45.json")["empy_rib_sha256"] == rib for x in "AB"),
     "the script the EMpy records name")
w("The EMpy records in this folder come from a second run of these solves, made with the scripts shipped here. "
  "Our first run used an earlier copy of `empy_rib.py`, which differs from the shipped one only in the lines that "
  "find its Python packages. "
  + (f"Against the first run {fr_diff} of {fr_n} recorded values differ, in their last digits: the largest "
     f"difference is {fr_max:.1e} (`optical/em/first-run-compare/`). We have not established why they differ. "
     if fr_diff else
     f"All {fr_n} recorded values equal those of the first run (`optical/em/first-run-compare/`). ")
  + "The closure below was computed with the first run's indices. The `optical-em` stage of `repeat.sh` compares "
  "rebuilt values with the recorded ones within 1e-7; the `optical-closure` stage then computes the closure again "
  "from the rebuilt indices and compares it with the recorded one within 2e-6.\n")
w("Closure: the exp09 verifier, unchanged since that study, reads the drawn routes, turns their lengths into phases "
  "with a set of mode "
  "indices, chains the mesh's 2 x 2 transfer matrices into the 16 x 16 matrix T and compares T with its target V "
  "by the fidelity |tr(T^H V)|^2 / (|T|^2 |V|^2), which is 1 for a perfect match. The columns: one chiplet against "
  "the 16-point DFT; two chiplets in series (Monarch-2) and four in series (Monarch-4), each against its own "
  "target; then the best fidelity of one chiplet that re-set phases reached, at the outputs only (where the "
  "chip's phase shifters sit) and at inputs and outputs.\n")
w(f"16x16 closure of the routes drawn in {re.search(r'_(r[0-9]+)[.]gds$', clo['layout']).group(1)}, the layout before "
  "the fills (KLayout path lengths, the unchanged exp09 verifier):\n")
w("| Index set | 1x chiplet vs DFT16 | 2x Monarch-2 | 4x Monarch-4 | best output re-trim | best in+out re-trim |")
w("|---|---|---|---|---|---|")
for k in ("exp06", "empyA", "empyB"):
    r = e[k]
    w(f"| {k} | {r[F1]} | {r[F2]} | {r[F4]} | {r['chiplet_1x_out_trim_fid']} | {r['chiplet_1x_gauge_fid']} |")
w("")
w("Sensitivity of the 1x fidelity to a uniform index shift: " + ", ".join(
    f"{k.split('=')[1]} -> {v[F1]}" for k, v in clo["uniform_shift"].items()) + ".\n")
rl = clo["route_lengths"]
w(f"Route lengths: {rl['matched']} of {rl['route_polygons']} routes matched between KLayout and our parser; mean "
  f"drawn width from area / length {rl['width_from_area_over_length_um']['mean']} um.\n")
print("\n".join(p))
