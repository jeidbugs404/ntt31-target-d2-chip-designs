#!/usr/bin/env python3
"""Count the markers per rule in KLayout report databases (.lyrdb). Prints one line per rule with markers, the
rule's description, and a total per file; rules with no markers are counted but not listed. The TOTAL line counts
the markers of the readable files and the files that could not be read; exit 1 when any file could not be read.
usage: lyrdb_summary.py REPORT.lyrdb [...]"""
import sys
import xml.etree.ElementTree as ET

grand, unreadable = 0, 0
for path in sys.argv[1:]:
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as e:
        print(f"FILE {path} UNREADABLE {type(e).__name__}")
        unreadable += 1
        continue
    desc = {}

    def walk(node, prefix):
        for c in node.findall("category"):
            name = (c.findtext("name") or "").strip("'")
            full = f"{prefix}.{name}" if prefix else name
            desc[full] = (c.findtext("description") or "").strip()
            sub = c.find("categories")
            if sub is not None:
                walk(sub, full)

    cats = root.find("categories")
    if cats is not None:
        walk(cats, "")
    counts = {}
    items = root.find("items")
    for it in (items.findall("item") if items is not None else []):
        key = ".".join(part.strip("'") for part in (it.findtext("category") or "").split("'.'"))
        counts[key] = counts.get(key, 0) + 1
    total = sum(counts.values())
    print(f"FILE {path} rules={len(desc)} rules_with_markers={len(counts)} markers={total}")
    for k in sorted(counts):
        print(f"  {k}\t{counts[k]}\t{desc.get(k, '?')[:150]}")
    grand += total
print(f"TOTAL markers={grand} unreadable_files={unreadable}")
sys.exit(1 if unreadable else 0)
