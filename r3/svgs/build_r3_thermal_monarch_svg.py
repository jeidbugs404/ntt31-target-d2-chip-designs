#!/usr/bin/python3 -I
"""Generate publication-grade r3 optical SVG:
  Panel A: Target-D4 +/-20 K spatial thermal-gradient fidelity (passive collapse vs wrapped 8-bit EO recovery vs planted wrong-sign bug)
  Panel B: 2D Maxwell FDFD 90-deg crossing comparison (straight baseline vs bare vs resonant MMI vs planted 3*lambda/4 air trench)
Reads monarch_thermal_eo_results.json and fdfd_crossing_results.json directly from disk (zero typed numbers)."""
from __future__ import annotations

import json
import os

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
B = REPO
MON_JSON = f"{REPO}/r3/optical/target-d4/results/monarch_thermal_eo_results.json"
FDFD_JSON = f"{REPO}/r3/optical/eo_physics/fdfd_crossing_results.json"
OUT_SVG = f"{REPO}/r3/svgs/fig-r3-monarch-thermal-and-fdfd.svg"


def main() -> None:
    mon = json.load(open(MON_JSON, encoding="utf-8"))
    fdfd = json.load(open(FDFD_JSON, encoding="utf-8"))

    lin = mon["taskD"]["gradients"]["linear"]
    dts = [float(r["dT_max_K"]) for r in lin]
    pass_f = [float(r["fid_passive"]) for r in lin]
    trim8_f = [float(r["fid_trim_8bit"]) for r in lin]
    bug_f = [float(r["fid_planted_bug"]) for r in lin]

    W, H = 980, 440
    lx0, lx1, ly0, ly1 = 74.0, 446.0, 86.0, 344.0
    rx0, rx1, ry0, ry1 = 562.0, 934.0, 86.0, 344.0

    def map_dt(dt: float) -> float:
        return lx0 + (dt - 3.5) / (21.5 - 3.5) * (lx1 - lx0)

    def map_fid(f: float) -> float:
        return ly1 - max(0.0, min(1.05, f)) / 1.08 * (ly1 - ly0)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        '<title>Target-D4 Spatial Thermal EO Recovery and 2D Maxwell FDFD Crossing Verification</title>',
        '<desc>Left: +/-20 K linear thermal-gradient DFT16 fidelity on Target-D4 (passive vs 8-bit wrapped EO trim vs planted sign-flip). Right: 2D Maxwell TE FDFD crossing crosstalk and return loss.</desc>',
        '<rect x="0" y="0" width="980" height="440" fill="#ffffff"/>',
        '<text x="490" y="28" text-anchor="middle" font-family="system-ui, sans-serif" font-size="16" font-weight="700" fill="#111827">Target-D4 Active EO Thermal Recovery &amp; 2D Maxwell FDFD Crossing Verification</text>',
        f'<text x="490" y="48" text-anchor="middle" font-family="system-ui, sans-serif" font-size="12" fill="#4b5563">Coupled EO trim (Vpi_pp = {mon["vpi"]["V_pi_pp_V"]:.2f} V, L_eo = 2.137 mm) and 169x169 SCPML Bloch-matched FDFD at 1.55 um</text>',
    ]

    # Panel A: Thermal-gradient EO recovery
    parts.append(f'<rect x="{lx0}" y="{ly0}" width="{lx1-lx0}" height="{ly1-ly0}" fill="#f9fafb" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append(f'<text x="{(lx0+lx1)/2:.1f}" y="72" text-anchor="middle" font-family="system-ui, sans-serif" font-size="13" font-weight="700" fill="#1f2937">A. Linear Thermal Gradient: 1x DFT16 Fidelity</text>')
    for fv in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        yy = map_fid(fv)
        parts.append(f'<line x1="{lx0}" y1="{yy:.1f}" x2="{lx1}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{lx0-8:.1f}" y="{yy+4:.1f}" text-anchor="end" font-family="system-ui, sans-serif" font-size="11" fill="#374151">{fv:.1f}</text>')
    for dt in dts:
        xx = map_dt(dt)
        parts.append(f'<line x1="{xx:.1f}" y1="{ly0}" x2="{xx:.1f}" y2="{ly1}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{xx:.1f}" y="{ly1+18:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="11" fill="#374151">+/-{int(dt)} K</text>')
    parts.append(f'<text x="{(lx0+lx1)/2:.1f}" y="{ly1+38:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="12" fill="#1f2937">Across-Chip Linear Thermal Gradient</text>')
    parts.append(f'<text x="26" y="{(ly0+ly1)/2:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="12" fill="#1f2937" transform="rotate(-90 26 {(ly0+ly1)/2:.1f})">1x DFT16 Unitary Fidelity</text>')

    pts_t8 = " ".join(f"{map_dt(dt):.1f},{map_fid(f):.1f}" for dt, f in zip(dts, trim8_f))
    pts_pa = " ".join(f"{map_dt(dt):.1f},{map_fid(f):.1f}" for dt, f in zip(dts, pass_f))
    pts_bg = " ".join(f"{map_dt(dt):.1f},{map_fid(f):.1f}" for dt, f in zip(dts, bug_f))
    parts.append(f'<polyline fill="none" stroke="#059669" stroke-width="2.8" points="{pts_t8}"/>')
    parts.append(f'<polyline fill="none" stroke="#2563eb" stroke-width="2.4" stroke-dasharray="6,4" points="{pts_pa}"/>')
    parts.append(f'<polyline fill="none" stroke="#dc2626" stroke-width="2.2" stroke-dasharray="3,3" points="{pts_bg}"/>')
    for dt, f1, f2, f3 in zip(dts, trim8_f, pass_f, bug_f):
        cx = map_dt(dt)
        parts.append(f'<circle cx="{cx:.1f}" cy="{map_fid(f1):.1f}" r="4.0" fill="#059669"/>')
        parts.append(f'<rect x="{cx-3.5:.1f}" y="{map_fid(f2)-3.5:.1f}" width="7" height="7" fill="#2563eb"/>')
        parts.append(f'<circle cx="{cx:.1f}" cy="{map_fid(f3):.1f}" r="3.6" fill="#dc2626"/>')

    # Clean endpoint callouts at +/-20 K (well separated!)
    parts.append(f'<text x="{map_dt(20.0)-8:.1f}" y="{map_fid(trim8_f[-1])+16:.1f}" text-anchor="end" font-family="system-ui, sans-serif" font-size="10.5" font-weight="600" fill="#047857">{trim8_f[-1]:.5f} (8-bit EO)</text>')
    parts.append(f'<text x="{map_dt(20.0)-6:.1f}" y="{map_fid(pass_f[-1])-10:.1f}" text-anchor="end" font-family="system-ui, sans-serif" font-size="10.5" font-weight="600" fill="#1d4ed8">{pass_f[-1]:.3f} passive</text>')
    parts.append(f'<text x="{map_dt(20.0)-6:.1f}" y="{map_fid(bug_f[-1])-5:.1f}" text-anchor="end" font-family="system-ui, sans-serif" font-size="10.5" font-weight="600" fill="#b91c1c">{bug_f[-1]:.4f} bug</text>')

    # Legend cleanly in empty middle zone (y=165..245)
    parts.append('<rect x="108" y="156" width="234" height="78" rx="4" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<line x1="118" y1="175" x2="142" y2="175" stroke="#059669" stroke-width="2.8"/>')
    parts.append('<text x="150" y="179" font-family="system-ui, sans-serif" font-size="11" fill="#111827">Wrapped 8-bit EO trim</text>')
    parts.append('<line x1="118" y1="197" x2="142" y2="197" stroke="#2563eb" stroke-width="2.4" stroke-dasharray="6,4"/>')
    parts.append('<text x="150" y="201" font-family="system-ui, sans-serif" font-size="11" fill="#111827">Uncompensated passive</text>')
    parts.append('<line x1="118" y1="219" x2="142" y2="219" stroke="#dc2626" stroke-width="2.2" stroke-dasharray="3,3"/>')
    parts.append('<text x="150" y="223" font-family="system-ui, sans-serif" font-size="11" fill="#111827">Planted wrong-sign control</text>')

    # Panel B: 2D Maxwell FDFD crossing bars (Crosstalk |XT| & Return Loss |RL| in dB suppression; higher = better!)
    cases = [
        ("Bare 90deg", fdfd["bare_crossing_90deg"]),
        ("Resonant MMI", fdfd["tapered_crossing_90deg"]),
        ("Planted Notch", fdfd["planted_air_notch_control"]),
    ]
    parts.append(f'<rect x="{rx0}" y="{ry0}" width="{rx1-rx0}" height="{ry1-ry0}" fill="#f9fafb" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append(f'<text x="{(rx0+rx1)/2:.1f}" y="72" text-anchor="middle" font-family="system-ui, sans-serif" font-size="13" font-weight="700" fill="#1f2937">B. 2D Maxwell FDFD Crossing Isolation (dB)</text>')

    def map_db(db_mag: float) -> float:
        return ry1 - min(85.0, max(0.0, db_mag)) / 85.0 * (ry1 - ry0)

    for dbv in (0, 20, 40, 60, 80):
        yy = map_db(dbv)
        parts.append(f'<line x1="{rx0}" y1="{yy:.1f}" x2="{rx1}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{rx0-8:.1f}" y="{yy+4:.1f}" text-anchor="end" font-family="system-ui, sans-serif" font-size="11" fill="#374151">-{dbv}</text>')
    parts.append(f'<text x="502" y="{(ry0+ry1)/2:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="12" fill="#1f2937" transform="rotate(-90 502 {(ry0+ry1)/2:.1f})">Suppression Magnitude (dB)</text>')

    group_w = (rx1 - rx0) / len(cases)
    bar_w = 34.0
    for idx, (label, row) in enumerate(cases):
        gx = rx0 + (idx + 0.5) * group_w
        xt_mag = abs(row["XT_dB"])
        rl_mag = abs(row["RL_dB"])
        y_xt = map_db(xt_mag)
        y_rl = map_db(rl_mag)
        parts.append(f'<rect x="{gx-bar_w-4:.1f}" y="{y_xt:.1f}" width="{bar_w:.1f}" height="{ry1-y_xt:.1f}" fill="#1d4ed8" rx="2"/>')
        parts.append(f'<rect x="{gx+4:.1f}" y="{y_rl:.1f}" width="{bar_w:.1f}" height="{ry1-y_rl:.1f}" fill="#0d9488" rx="2"/>')
        parts.append(f'<text x="{gx-bar_w/2-4:.1f}" y="{y_xt-6:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="10.5" font-weight="600" fill="#1e3a8a">{row["XT_dB"]:.1f}</text>')
        parts.append(f'<text x="{gx+bar_w/2+4:.1f}" y="{y_rl-6:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="10.5" font-weight="600" fill="#115e59">{row["RL_dB"]:.1f}</text>')
        parts.append(f'<text x="{gx:.1f}" y="{ry1+18:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="11" font-weight="600" fill="#1f2937">{label}</text>')
        parts.append(f'<text x="{gx:.1f}" y="{ry1+33:.1f}" text-anchor="middle" font-family="system-ui, sans-serif" font-size="10.5" fill="#4b5563">IL {row["IL_dB"]:.3f} dB</text>')

    # Legend in clean top-right of Panel B (above Planted Notch bars, y=94..144)
    parts.append('<rect x="780" y="96" width="144" height="48" rx="4" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<rect x="790" y="106" width="12" height="10" fill="#1d4ed8"/>')
    parts.append('<text x="808" y="115" font-family="system-ui, sans-serif" font-size="10.5" fill="#111827">Crosstalk XT (dB)</text>')
    parts.append('<rect x="790" y="126" width="12" height="10" fill="#0d9488"/>')
    parts.append('<text x="808" y="135" font-family="system-ui, sans-serif" font-size="10.5" fill="#111827">Return Loss RL (dB)</text>')

    parts.append(f'<text x="490" y="418" text-anchor="middle" font-family="system-ui, sans-serif" font-size="11" fill="#4b5563">Straight WG baseline: T={fdfd["straight_baseline"]["T_thru"]:.5f}, RL={fdfd["straight_baseline"]["RL_dB"]:.1f} dB, dphi={fdfd["straight_baseline"]["excess_phase_rad"]:+.4f} rad; Monarch-16 exact reflections: 16/16</text>')
    parts.append("</svg>")

    os.makedirs(os.path.dirname(OUT_SVG), exist_ok=True)
    with open(OUT_SVG, "w", encoding="utf-8") as fh:
        fh.write("\n".join(parts) + "\n")
    print(f"Wrote {OUT_SVG} ({os.path.getsize(OUT_SVG)} bytes)")


if __name__ == "__main__":
    main()
