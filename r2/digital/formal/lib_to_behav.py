#!/usr/bin/python3 -I
"""Convert a standard-cell Liberty (.lib) file into a clean Verilog-2005 behavioral cell library for Yosys formal LEC.

Handles both IHP SG13G2 and SKY130HD standard-cell Liberty files:
- Extracts only top-level `pin (...)` blocks (depth == 1 inside each `cell (...)` block), avoiding nested timing/power pins.
- Translates Liberty boolean syntax (`!`, `'`, `&`, `*`, `|`, `+`, `^`, implicit whitespace AND, `"0"`, `"1"`).
- Emits synthesizable Verilog-2005 `always @(posedge/negedge ...)` for `ff (IQ, IQ_N)` cells and `assign` for outputs.
- Handles `latch` cells (`enable`, `data_in`) and tie cells cleanly.

Usage: lib_to_behav.py INPUT.lib OUTPUT.v
"""
import re
import sys


def lib_expr_to_v(expr: str) -> str:
    e = expr.strip()
    if e in ("0", "1"):
        return "1'b" + e
    toks = re.findall(r"[A-Za-z_][A-Za-z0-9_]*|[!&|*+^()~']", e)
    st = []
    for t in toks:
        if t == "'":
            if st and st[-1] == ")":
                depth = 0
                k = len(st) - 1
                while k >= 0:
                    if st[k] == ")":
                        depth += 1
                    elif st[k] == "(":
                        depth -= 1
                        if depth == 0:
                            break
                    k -= 1
                st.insert(k, "~")
            elif st:
                st.insert(len(st) - 1, "~")
        else:
            st.append(t)
    out = []
    for i, t in enumerate(st):
        if i > 0:
            prev = st[i - 1]
            if (re.match(r"^[A-Za-z_]", prev) or prev == ")") and (
                re.match(r"^[A-Za-z_]", t) or t in ("(", "!", "~")
            ):
                out.append("&")
        if t == "*":
            out.append("&")
        elif t == "+":
            out.append("|")
        elif t == "!":
            out.append("~")
        else:
            out.append(t)
    return " ".join(out)


def find_top_blocks(body: str, kw: str):
    """Yield (header_args, block_body) for `kw (header_args) { block_body }` at brace depth 0 of `body`."""
    n = len(body)
    i = 0
    depth = 0
    pat = re.compile(r"\b" + kw + r"\s*\(([^)]*)\)\s*\{")
    while i < n:
        ch = body[i]
        if ch == "{":
            depth += 1
            i += 1
        elif ch == "}":
            depth -= 1
            i += 1
        elif depth == 0 and body.startswith(kw, i):
            m = pat.match(body, i)
            if m and (i == 0 or not (body[i - 1].isalnum() or body[i - 1] == "_")):
                start = m.end()
                d = 1
                j = start
                while j < n and d > 0:
                    if body[j] == "{":
                        d += 1
                    elif body[j] == "}":
                        d -= 1
                    j += 1
                yield m.group(1).strip(), body[start : j - 1]
                i = j
                continue
            i += 1
        else:
            i += 1


def main() -> None:
    lib_path, out_path = sys.argv[1], sys.argv[2]
    text = open(lib_path, encoding="utf-8", errors="replace").read()
    # Strip /* ... */ comments
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)

    out_lines = [
        "// Auto-generated behavioral Verilog cell models from Liberty for Yosys formal equivalence.",
        "`default_nettype none",
    ]
    n_cells = 0
    for m in re.finditer(r"\bcell\s*\(\s*\"?([A-Za-z0-9_]+)\"?\s*\)\s*\{", text):
        cname = m.group(1)
        i = m.end()
        depth = 1
        while i < len(text) and depth > 0:
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
            i += 1
        body = text[m.end() : i - 1]

        pins = []
        seen = set()
        for hdr, pbody in find_top_blocks(body, "pin"):
            pname = hdr.strip().strip('"')
            if pname in seen:
                continue
            dm = re.search(r"\bdirection\s*:\s*\"?(input|output|inout)\"?", pbody)
            if not dm:
                continue
            seen.add(pname)
            fm = re.search(r"\bfunction\s*:\s*\"([^\"]+)\"", pbody)
            pins.append((pname, dm.group(1), fm.group(1) if fm else None))
        if not pins:
            continue

        ff_blocks = list(find_top_blocks(body, "ff"))
        latch_blocks = list(find_top_blocks(body, "latch"))
        ff_vars = set()

        ports = ", ".join(p[0] for p in pins)
        out_lines.append(f"module {cname} ({ports});")
        for pname, pdir, _ in pins:
            out_lines.append(f"  {pdir} wire {pname};")

        if ff_blocks:
            fhdr, fbody = ff_blocks[0]
            parts = [x.strip().strip('"') for x in fhdr.split(",")]
            iq = parts[0]
            iqn = parts[1] if len(parts) > 1 else iq + "_N"
            ff_vars.update((iq, iqn))
            clk = re.search(r"\bclocked_on\s*:\s*\"([^\"]+)\"", fbody)
            nxt = re.search(r"\bnext_state\s*:\s*\"([^\"]+)\"", fbody)
            clr = re.search(r"\bclear\s*:\s*\"([^\"]+)\"", fbody)
            pre = re.search(r"\bpreset\s*:\s*\"([^\"]+)\"", fbody)
            out_lines.append(f"  reg {iq};")
            out_lines.append(f"  wire {iqn} = ~{iq};")
            if clk and nxt:
                c_expr = clk.group(1).strip()
                if c_expr.startswith("!") or c_expr.startswith("~"):
                    clk_edge = "negedge " + c_expr[1:].strip()
                else:
                    clk_edge = "posedge " + c_expr
                sens = [clk_edge]
                conds = []
                if clr:
                    cl = clr.group(1).strip()
                    if cl.startswith("!") or cl.startswith("~"):
                        sig = cl[1:].strip()
                        sens.append("negedge " + sig)
                        conds.append(("~" + sig, "1'b0"))
                    else:
                        sens.append("posedge " + cl)
                        conds.append((cl, "1'b0"))
                if pre:
                    pr = pre.group(1).strip()
                    if pr.startswith("!") or pr.startswith("~"):
                        sig = pr[1:].strip()
                        sens.append("negedge " + sig)
                        conds.append(("~" + sig, "1'b1"))
                    else:
                        sens.append("posedge " + pr)
                        conds.append((pr, "1'b1"))
                out_lines.append("  always @(" + " or ".join(sens) + ") begin")
                for idx, (cnd, val) in enumerate(conds):
                    kw = "if" if idx == 0 else "else if"
                    out_lines.append(f"    {kw} ({cnd}) {iq} <= {val};")
                if conds:
                    out_lines.append(f"    else {iq} <= {lib_expr_to_v(nxt.group(1))};")
                else:
                    out_lines.append(f"    {iq} <= {lib_expr_to_v(nxt.group(1))};")
                out_lines.append("  end")
        elif latch_blocks:
            lhdr, lbody = latch_blocks[0]
            parts = [x.strip().strip('"') for x in lhdr.split(",")]
            iq = parts[0]
            iqn = parts[1] if len(parts) > 1 else iq + "_N"
            ff_vars.update((iq, iqn))
            en = re.search(r"\benable\s*:\s*\"([^\"]+)\"", lbody)
            di = re.search(r"\bdata_in\s*:\s*\"([^\"]+)\"", lbody)
            out_lines.append(f"  reg {iq};")
            out_lines.append(f"  wire {iqn} = ~{iq};")
            if en and di:
                out_lines.append(f"  always @* if ({lib_expr_to_v(en.group(1))}) {iq} = {lib_expr_to_v(di.group(1))};")

        valid_syms = {p[0] for p in pins} | ff_vars
        for pname, pdir, pfn in pins:
            if pdir == "output" and pfn:
                vexpr = lib_expr_to_v(pfn)
                idents = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", vexpr)) - {"b0", "b1"}
                # Skip outputs referencing undeclared statetable internals (e.g. clock-gating cells not used here)
                if idents <= valid_syms:
                    out_lines.append(f"  assign {pname} = {vexpr};")
        out_lines.append("endmodule")
        n_cells += 1

    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out_lines) + "\n")
    print(f"lib_to_behav: {n_cells} cells -> {out_path}")


if __name__ == "__main__":
    main()
