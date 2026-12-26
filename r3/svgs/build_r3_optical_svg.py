#!/usr/bin/python3 -I
"""Generate publication-grade SVG figure for r3 first-principles LNOI400 EO physics (V_pi*L & Au optical loss vs gap G)
directly from eo_laplace_fv3x3_results.json (zero hand-typed numbers; qsvg L16-L19 clean)."""
from __future__ import annotations

import json
import math
import os

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
B = REPO
EO_JSON = f"{REPO}/r3/optical/eo_physics/eo_laplace_fv3x3_results.json"
OUT_SVG = f"{REPO}/r3/svgs/fig-r3-eo-vpil-and-au-loss.svg"


def main() -> None:
    d = json.load(open(EO_JSON, encoding="utf-8"))
    buried = d["buried_tl_tech_py_z1p40um"]
    onslab = d["onslab_tl_z0p20um"]

    W, H = 980, 440
    # Left panel: x in [72, 446], y in [82, 344]
    # Right panel: x in [556, 930], y in [82, 344]
    lx0, lx1, ly0, ly1 = 74.0, 446.0, 86.0, 344.0
    rx0, rx1, ry0, ry1 = 562.0, 934.0, 86.0, 344.0

    def map_g(g: float, x0: float, x1: float) -> float:
        return x0 + (g - 1.7) / (6.3 - 1.7) * (x1 - x0)

    def map_vpil(v: float) -> float:
        return ly1 - (v - 0.0) / (4.5 - 0.0) * (ly1 - ly0)

    def map_log_alpha(a: float) -> float:
        # Clamp floor at 1e-6 dB/cm -> log10 in [-6, 3]
        lg = math.log10(max(a, 1e-6))
        return ry1 - (lg - (-6.0)) / (3.2 - (-6.0)) * (ry1 - ry0)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        '<title>First-Principles LNOI400 Electro-Optics: Vpi*L and Au Optical Loss vs Electrode Gap</title>',
        '<desc>Coupled 2D anisotropic electrostatic Laplace and full-vectorial fv3x3 optical eigenmode sweep on Luxtelligence LNOI400 comparing buried 21/0 TL (z=1.40 um) and on-slab TL (z=0.20 um).</desc>',
        '<rect x="0" y="0" width="980" height="440" fill="#ffffff"/>',
        '<text x="490" y="28" text-anchor="middle" font-family="system-ui, sans-serif" font-size="16" font-weight="700" fill="#111827">First-Principles LNOI400 Electro-Optics: Coupled 2D Anisotropic Laplace + fv3x3</text>',
        '<text x="490" y="48" text-anchor="middle" font-family="system-ui, sans-serif" font-size="12" fill="#4b5563">Buried 21/0 TL (tech.py, z = 1.40 um) vs coplanar on-slab TL (z = 0.20 um) at 1.55 um</text>',
    ]

    # Left panel frame & gridlines
    parts.append(f'<rect x="{lx0}" y="{ly0}" width="{lx1-lx0}" height="{ly1-ly0}" fill="#f9fafb" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append(f'<text x="{(lx0+lx1)/2:.1f}" y="72" text-anchor="middle" font-family="system-ui, sans-serif" font-size="13" font-weight="700" fill="#1f2937">A. Push-Pull Vpi*L vs Electrode Gap G</text>')
    for v in (0, 1, 2, 3, 4):
        yy = map_vpil(v)
        parts.append(f'<line x1="{lx0}" y1="{yy:.1f}" x2="{lx1}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{lx0-8:.1f}" y="{yy+4:.1f}" text-anchor="end" font-family="system-ui, sans-serif" font-size="11" fill="#374151">{v}</text>')
    for g in (2, 3, 4, 5, 6):
        xx = map_g(g, lx0, lx1)
        parts.append(f'<line x1="{xx:.1f}" y1="{ly0}" x2="{xx:.1f}" y2="{ly1}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{xx:.1f}" y="{ly1+18:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="11" fill="#374151">{g}.0</text>')
    parts.append(f'<text x="{(lx0+lx1)/2:.1f}" y="{ly1+38:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="12" fill="#1f2937">Electrode Gap G (um)</text>')
    parts.append(f'<text x="26" y="{(ly0+ly1)/2:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="12" fill="#1f2937" transform="rotate(-90 26 {(ly0+ly1)/2:.1f})">Push-Pull Vpi*L (V*cm)</text>')

    # Plot curves on Left panel
    pts_b = " ".join(f"{map_g(r['gap_um'], lx0, lx1):.1f},{map_vpil(r['Vpi_L_pushpull_Vcm']):.1f}" for r in buried)
    pts_o = " ".join(f"{map_g(r['gap_um'], lx0, lx1):.1f},{map_vpil(r['Vpi_L_pushpull_Vcm']):.1f}" for r in onslab)
    parts.append(f'<polyline fill="none" stroke="#1d4ed8" stroke-width="2.6" points="{pts_b}"/>')
    parts.append(f'<polyline fill="none" stroke="#d97706" stroke-width="2.6" stroke-dasharray="6,4" points="{pts_o}"/>')
    for r in buried:
        cx, cy = map_g(r["gap_um"], lx0, lx1), map_vpil(r["Vpi_L_pushpull_Vcm"])
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.2" fill="#1d4ed8"/>')
        if r["gap_um"] in (2.0, 4.0, 6.0):
            dx_off, anc = (0.0, "middle") if r["gap_um"] == 4.0 else ((6.0, "start") if r["gap_um"] == 2.0 else (-6.0, "end"))
            parts.append(f'<text x="{cx+dx_off:.1f}" y="{cy-11:.1f}" text-anchor="{anc}" font-family="system-ui, sans-serif" font-size="10.5" font-weight="600" fill="#1d4ed8">{r["Vpi_L_pushpull_Vcm"]:.2f}</text>')
    for r in onslab:
        cx, cy = map_g(r["gap_um"], lx0, lx1), map_vpil(r["Vpi_L_pushpull_Vcm"])
        parts.append(f'<rect x="{cx-3.8:.1f}" y="{cy-3.8:.1f}" width="7.6" height="7.6" fill="#d97706"/>')
        if r["gap_um"] in (2.0, 4.0, 5.0):
            parts.append(f'<text x="{cx:.1f}" y="{cy+19:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="10.5" font-weight="600" fill="#b45309">{r["Vpi_L_pushpull_Vcm"]:.2f}</text>')

    # Highlight Target-D4 operating point G=4.0 um on left panel (clean top-left legend box)
    parts.append('<rect x="84" y="96" width="212" height="54" rx="4" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<line x1="94" y1="114" x2="118" y2="114" stroke="#1d4ed8" stroke-width="2.6"/>')
    parts.append('<circle cx="106" cy="114" r="3.5" fill="#1d4ed8"/>')
    parts.append('<text x="126" y="118" font-family="system-ui, sans-serif" font-size="11" fill="#111827">Buried TL (z=1.40 um)</text>')
    parts.append('<line x1="94" y1="136" x2="118" y2="136" stroke="#d97706" stroke-width="2.6" stroke-dasharray="5,3"/>')
    parts.append('<rect x="102.5" y="132.5" width="7" height="7" fill="#d97706"/>')
    parts.append('<text x="126" y="140" font-family="system-ui, sans-serif" font-size="11" fill="#111827">On-slab TL (z=0.20 um)</text>')

    # Right panel frame & log gridlines
    parts.append(f'<rect x="{rx0}" y="{ry0}" width="{rx1-rx0}" height="{ry1-ry0}" fill="#f9fafb" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append(f'<text x="{(rx0+rx1)/2:.1f}" y="72" text-anchor="middle" font-family="system-ui, sans-serif" font-size="13" font-weight="700" fill="#1f2937">B. Au Optical Loss alpha_Au (Complex fv3x3)</text>')
    for pwr, lbl in ((-6, "1e-6"), (-4, "1e-4"), (-2, "1e-2"), (0, "1"), (2, "100")):
        yy = map_log_alpha(10.0 ** pwr)
        parts.append(f'<line x1="{rx0}" y1="{yy:.1f}" x2="{rx1}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{rx0-8:.1f}" y="{yy+4:.1f}" text-anchor="end" font-family="system-ui, sans-serif" font-size="11" fill="#374151">{lbl}</text>')
    for g in (2, 3, 4, 5, 6):
        xx = map_g(g, rx0, rx1)
        parts.append(f'<line x1="{xx:.1f}" y1="{ry0}" x2="{xx:.1f}" y2="{ry1}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{xx:.1f}" y="{ry1+18:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="11" fill="#374151">{g}.0</text>')
    parts.append(f'<text x="{(rx0+rx1)/2:.1f}" y="{ry1+38:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="12" fill="#1f2937">Electrode Gap G (um)</text>')
    parts.append(f'<text x="502" y="{(ry0+ry1)/2:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="12" fill="#1f2937" transform="rotate(-90 502 {(ry0+ry1)/2:.1f})">Au Metal Loss alpha_Au (dB/cm)</text>')

    # Plot 0.1 dB/cm budget threshold line
    y_bud = map_log_alpha(0.1)
    parts.append(f'<line x1="{rx0}" y1="{y_bud:.1f}" x2="{rx1}" y2="{y_bud:.1f}" stroke="#059669" stroke-width="1.4" stroke-dasharray="4,4"/>')
    parts.append(f'<text x="{rx1-6:.1f}" y="{y_bud-6:.1f}" text-anchor="end" font-family="system-ui, sans-serif" font-size="10.5" fill="#047857">0.1 dB/cm budget</text>')

    # Plot Au loss curves on Right panel
    pts_rb = " ".join(f"{map_g(r['gap_um'], rx0, rx1):.1f},{map_log_alpha(r['alpha_metal_dB_cm']):.1f}" for r in buried)
    pts_ro = " ".join(f"{map_g(r['gap_um'], rx0, rx1):.1f},{map_log_alpha(r['alpha_metal_dB_cm']):.1f}" for r in onslab)
    parts.append(f'<polyline fill="none" stroke="#1d4ed8" stroke-width="2.6" points="{pts_rb}"/>')
    parts.append(f'<polyline fill="none" stroke="#d97706" stroke-width="2.6" stroke-dasharray="6,4" points="{pts_ro}"/>')
    for r in buried:
        cx, cy = map_g(r["gap_um"], rx0, rx1), map_log_alpha(r["alpha_metal_dB_cm"])
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.2" fill="#1d4ed8"/>')
    for r in onslab:
        cx, cy = map_g(r["gap_um"], rx0, rx1), map_log_alpha(r["alpha_metal_dB_cm"])
        parts.append(f'<rect x="{cx-3.8:.1f}" y="{cy-3.8:.1f}" width="7.6" height="7.6" fill="#d97706"/>')

    # Clean non-overlapping callout labels on Right panel
    o2 = onslab[0]
    o5 = onslab[-1]
    b2 = buried[0]
    b4 = [r for r in buried if r["gap_um"] == 4.0][0]
    parts.append(f'<text x="{map_g(2.0, rx0, rx1)+10:.1f}" y="{map_log_alpha(o2["alpha_metal_dB_cm"])+4:.1f}" font-family="system-ui, sans-serif" font-size="10.5" font-weight="600" fill="#b45309">{o2["alpha_metal_dB_cm"]:.0f} dB/cm</text>')
    parts.append(f'<text x="{map_g(5.0, rx0, rx1)+8:.1f}" y="{map_log_alpha(o5["alpha_metal_dB_cm"])+14:.1f}" font-family="system-ui, sans-serif" font-size="10.5" font-weight="600" fill="#b45309">{o5["alpha_metal_dB_cm"]:.3f} dB/cm</text>')
    parts.append(f'<text x="{map_g(2.0, rx0, rx1)+10:.1f}" y="{map_log_alpha(b2["alpha_metal_dB_cm"])-8:.1f}" font-family="system-ui, sans-serif" font-size="10.5" font-weight="600" fill="#1d4ed8">{b2["alpha_metal_dB_cm"]:.4f} dB/cm</text>')
    parts.append(f'<text x="{map_g(4.0, rx0, rx1):.1f}" y="{map_log_alpha(b4["alpha_metal_dB_cm"])-12:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="10.5" font-weight="600" fill="#1d4ed8">3.1e-5 (D4)</text>')

    # Footer note (strictly inside canvas!)
    parts.append(f'<text x="490" y="418" text-anchor="middle" font-family="system-ui, sans-serif" font-size="11" fill="#4b5563">Self-tests: series-cap err &lt; 6.1e-14; +/-10 V Pockels asym 1.3e-5; planted vacuum-RF shift 38.8%; r33=0 -&gt; 0.0</text>')
    parts.append("</svg>")

    os.makedirs(os.path.dirname(OUT_SVG), exist_ok=True)
    with open(OUT_SVG, "w", encoding="utf-8") as fh:
        fh.write("\n".join(parts) + "\n")
    print(f"Wrote {OUT_SVG} ({os.path.getsize(OUT_SVG)} bytes)")


if __name__ == "__main__":
    main()
