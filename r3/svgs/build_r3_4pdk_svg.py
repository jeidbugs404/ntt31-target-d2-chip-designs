#!/usr/bin/python3 -I
"""Generate publication-grade 2-panel SVG for the 4-PDK tmac4x4_top silicon scaling ladder
(180 nm GF180 -> 130 nm IHP -> 130 nm SKY130 -> 7 nm ASAP7) directly from tmac4x4_4pdk_summary.json."""
from __future__ import annotations

import json
import math

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
B = REPO
SUM_JSON = f"{REPO}/r3/digital/tmac4x4_4pdk/results/tmac4x4_4pdk_summary.json"
OUT_SVG = f"{REPO}/r3/svgs/fig-r3-4pdk-tmac-scaling.svg"


def main() -> None:
    d = json.load(open(SUM_JSON, encoding="utf-8"))
    rows = d["nodes"]
    assert len(rows) == 4, len(rows)

    W, H = 980, 440
    lx0, lx1, ly0, ly1 = 76.0, 448.0, 86.0, 336.0
    rx0, rx1, ry0, ry1 = 564.0, 936.0, 86.0, 336.0

    labels = ["GF180\n180 nm (5.0V)", "IHP SG13G2\n130 nm (1.2V)", "SKY130HD\n130 nm (1.8V)", "ASAP7\n7 nm (0.7V)"]
    colors = ["#475569", "#1d4ed8", "#0b8176", "#ae5f05"]

    # Panel A: Log10 Fmax (MHz) from 10 to 3000 MHz (log10 in [1.0, 3.5])
    def map_fmax(v: float) -> float:
        lg = math.log10(max(v, 10.0))
        return ly1 - (lg - 1.0) / (3.5 - 1.0) * (ly1 - ly0)

    # Panel B: Log10 Die Area (mm^2) from 1e-3 to 10 mm^2 (log10 in [-3.0, 1.0])
    def map_area(v: float) -> float:
        lg = math.log10(max(v, 1e-3))
        return ry1 - (lg - (-3.0)) / (1.0 - (-3.0)) * (ry1 - ry0)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        '<title>4-PDK Silicon Scaling Ladder for Unmodified tmac4x4_top RTL</title>',
        '<desc>Post-route Fmax (MHz) and Die Area (mm2) for identical tmac4x4_top Verilog synthesized and routed across GF180 (180 nm), IHP SG13G2 (130 nm), SKY130HD (130 nm), and ASAP7 (7 nm FinFET) at Typical Corner.</desc>',
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>',
        '<text x="490" y="28" text-anchor="middle" font-family="system-ui, sans-serif" font-size="16" font-weight="700" fill="#111827">4-PDK Silicon Scaling Ladder: Identical tmac4x4_top RTL (180 nm to 7 nm)</text>',
        '<text x="490" y="48" text-anchor="middle" font-family="system-ui, sans-serif" font-size="12" fill="#4b5563">Unmodified 4x4 INT8 systolic MAC routed at Typical (TT) corner with PDNSim IR-drop, SDF 3.0 &amp; Kepler LEC</text>',
    ]

    # Panel A: Fmax
    parts.append(f'<rect x="{lx0}" y="{ly0}" width="{lx1-lx0}" height="{ly1-ly0}" fill="#f9fafb" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append(f'<text x="{(lx0+lx1)/2:.1f}" y="72" text-anchor="middle" font-family="system-ui, sans-serif" font-size="13" font-weight="700" fill="#1f2937">A. Post-Route Max Clock Fmax (MHz, log scale)</text>')
    for v, lbl in ((10, "10"), (30, "30"), (100, "100"), (300, "300"), (1000, "1000"), (3000, "3000")):
        yy = map_fmax(v)
        parts.append(f'<line x1="{lx0}" y1="{yy:.1f}" x2="{lx1}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{lx0-8:.1f}" y="{yy+4:.1f}" text-anchor="end" font-family="system-ui, sans-serif" font-size="10.5" fill="#374151">{lbl}</text>')
    parts.append(f'<text x="24" y="{(ly0+ly1)/2:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="12" fill="#1f2937" transform="rotate(-90 24 {(ly0+ly1)/2:.1f})">Fmax (MHz)</text>')

    bar_w = 54.0
    for i, r in enumerate(rows):
        cx = lx0 + (i + 0.5) * (lx1 - lx0) / 4.0
        yy = map_fmax(r["fmax_mhz"])
        parts.append(f'<rect x="{cx-bar_w/2:.1f}" y="{yy:.1f}" width="{bar_w:.1f}" height="{ly1-yy:.1f}" rx="3" fill="{colors[i]}" opacity="0.88"/>')
        parts.append(f'<text x="{cx:.1f}" y="{yy-8:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="{colors[i]}">{r["fmax_mhz"]:.1f}</text>')
        l1, l2 = labels[i].split("\n")
        parts.append(f'<text x="{cx:.1f}" y="{ly1+17:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="10.5" font-weight="600" fill="#1f2937">{l1}</text>')
        parts.append(f'<text x="{cx:.1f}" y="{ly1+31:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="9.5" fill="#4b5563">{l2}</text>')

    # Panel B: Die Area (mm2, log scale)
    parts.append(f'<rect x="{rx0}" y="{ry0}" width="{rx1-rx0}" height="{ry1-ry0}" fill="#f9fafb" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append(f'<text x="{(rx0+rx1)/2:.1f}" y="72" text-anchor="middle" font-family="system-ui, sans-serif" font-size="13" font-weight="700" fill="#1f2937">B. Post-Route Die Area (mm2, log scale)</text>')
    for v, lbl in ((1e-3, "0.001"), (1e-2, "0.01"), (1e-1, "0.1"), (1.0, "1.0"), (10.0, "10")):
        yy = map_area(v)
        parts.append(f'<line x1="{rx0}" y1="{yy:.1f}" x2="{rx1}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{rx0-8:.1f}" y="{yy+4:.1f}" text-anchor="end" font-family="system-ui, sans-serif" font-size="10.5" fill="#374151">{lbl}</text>')
    parts.append(f'<text x="510" y="{(ry0+ry1)/2:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="12" fill="#1f2937" transform="rotate(-90 510 {(ry0+ry1)/2:.1f})">Die Area (mm2)</text>')

    for i, r in enumerate(rows):
        cx = rx0 + (i + 0.5) * (rx1 - rx0) / 4.0
        yy = map_area(r["die_area_mm2"])
        parts.append(f'<rect x="{cx-bar_w/2:.1f}" y="{yy:.1f}" width="{bar_w:.1f}" height="{ry1-yy:.1f}" rx="3" fill="{colors[i]}" opacity="0.88"/>')
        area_lbl = f"{r['die_area_mm2']:.4f}" if r["die_area_mm2"] < 0.01 else f"{r['die_area_mm2']:.3f}"
        parts.append(f'<text x="{cx:.1f}" y="{yy-8:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="11" font-weight="700" fill="{colors[i]}">{area_lbl}</text>')
        l1, l2 = labels[i].split("\n")
        parts.append(f'<text x="{cx:.1f}" y="{ry1+17:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="10.5" font-weight="600" fill="#1f2937">{l1}</text>')
        parts.append(f'<text x="{cx:.1f}" y="{ry1+31:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="9.5" fill="#4b5563">{l2}</text>')

    rat = d["scaling_ratios"]
    foot = (
        f"180 nm -> 7 nm span: {rat['asap7_vs_gf180_fmax_x']:.1f}x Fmax, "
        f"{rat['gf180_vs_asap7_area_x']:.0f}x smaller die, "
        f"{rat['asap7_vs_gf180_gops_per_mm2_x']:.0f}x higher compute density (GOPS/mm2) on identical RTL"
    )
    parts.append(f'<rect x="76" y="388" width="860" height="34" rx="5" fill="#eff6ff" stroke="#bfdbfe" stroke-width="1"/>')
    parts.append(f'<text x="506" y="409" text-anchor="middle" font-family="system-ui, sans-serif" font-size="11.5" font-weight="600" fill="#1e3a8a">{foot}</text>')
    parts.append("</svg>")

    with open(OUT_SVG, "w", encoding="utf-8") as fh:
        fh.write("\n".join(parts) + "\n")
    print(f"BUILD-4PDK-SVG OK -> {OUT_SVG}")


if __name__ == "__main__":
    main()
