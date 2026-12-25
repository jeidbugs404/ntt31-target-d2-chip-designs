#!/usr/bin/env python3
"""
Stage 4 (exp04) Module 4: Full 8x8 CORNERSTONE 300 nm SiN Circuit, Fabrication-Corner,
Crossing-Model, and Coupled 8-Rail Thermal-Crosstalk Bake-Off (Butterfly vs Clements).

Zero guessed parameters: consumes first-principles outputs directly from:
  - exp04/fde_results.json      (2D semi-vectorial TE FDE supermodes & dispersion)
  - exp04/crossing_results.json (2D-EIM TE FDTD crossing S-matrices & corners)
  - exp04/thermal_results.json  (2D steady-state heat conduction P_pi & crosstalk)

Evaluates on exact 8x8 unitary DFT U_DFT8 across 5 C-band wavelengths (1520-1580 nm)
and 5 official MPW #14 fabrication corners (dw = +-20 nm, dh = +-15 nm):
  1. B8_passive_12BDC        : 8x8 planar Butterfly (12 SiN-BDCs + 8 crossings, 0 W)
  2. B8_MZI_R180             : 8x8 planar Butterfly 12-MZI with R0+R180 SiN-BDC pairs (24 BDCs + 8 crossings)
  3. B8_MZI_R0_uninverted    : 8x8 planar Butterfly 12-MZI un-inverted R0+R0 control
  4. C8_MZI_R180_straight_bp : 8x8 Clements 28-MZI (R0+R180) with phase-matched straight bypass on odd columns
  5. C8_MZI_R180_dummyBDC_bp : 8x8 Clements 28-MZI (R0+R180) with dummy-BDC bypass on odd columns (apples-to-apples)

Key physics controls & rigor:
  - Exact zero-error ideal synthesis control (fid_proj == 1.00000000000000, ||U_sim - U_DFT8||_F < 1e-13)
  - Minimal signed differential drawn path offsets (-pi, +pi] via common-pedestal (pi+delta, pi) shifters in MZIs
    and minimum-circular-span non-negative stage offsets for 8-rail twiddles/screens (shared identically with GDSII
    compiler exp04_gds_target_b.py; cuts chromatic drift 2x-3x vs [0, 2*pi) wrapping: <= +-0.038 rad at pi/2, <= +-0.076 rad at pi over 1.52-1.58 um)
  - Exact 8-column physical Clements packing with balanced outer-rail bypass phase & loss (matching both 2*L_bdc and MZI pedestal dispersion)
  - Full 4-port coupled crossing propagation using complex FDTD S21 and S31 (amplitude AND phase from crossing_results.json)
  - Explicit 3D vertical-radiation derating sweep (+0.03 dB, +0.05 dB) + CS Legacy (0.205 dB) + Direct 90deg (0.308 dB)
  - Exact full 8-rail coupled thermal crosstalk (open-loop AND closed-loop P >= 0 pre-compensation validated end-to-end
    through the circuit simulators on BOTH DFT8 and 20 Haar-random 8x8 unitaries; requires 8 heaters/column for full cancellation)
  - 400-draw Monte Carlo yield under official MPW #14 (+-15 nm h, +-20 nm w) + local 0.025 rad phase roughness
"""

from __future__ import annotations

import cmath
import json
import math
import os
import time
from typing import Dict, List, Sequence, Tuple

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Official MPW #14 Table 5 propagation loss spec: < 0.6 dB/cm (0.50 dB/cm nominal)
PROP_LOSS_DB_PER_CM_NOM = 0.50


# ---------------------------------------------------------------------------
# 1. Exact 8x8 DFT Target, Random Haar Unitaries & Fidelity Metrics
# ---------------------------------------------------------------------------
def dft_matrix(M: int) -> np.ndarray:
    j = np.arange(M)[:, None]
    k = np.arange(M)[None, :]
    return np.exp(-2j * math.pi * j * k / M) / math.sqrt(M)


def random_haar_unitary(M: int, rng: np.random.Generator) -> np.ndarray:
    Z = (rng.normal(size=(M, M)) + 1j * rng.normal(size=(M, M))) / math.sqrt(2.0)
    Q, R = np.linalg.qr(Z)
    d = np.diag(R)
    ph = np.where(np.abs(d) > 0, d / np.abs(d), 1.0 + 0j)
    return Q * ph[None, :]


def fid_proj(M_sim: np.ndarray, U_tgt: np.ndarray) -> float:
    """Strict projective PU(M) fidelity (factors out ONLY one global scalar phase)."""
    M = U_tgt.shape[0]
    p_tot = float(np.real(np.trace(M_sim.conj().T @ M_sim)))
    if p_tot <= 1e-18:
        return 0.0
    ov = abs(complex(np.trace(U_tgt.conj().T @ M_sim))) ** 2
    return float(ov / (M * p_tot))


def fid_gauge(M_sim: np.ndarray, U_tgt: np.ndarray, iters: int = 30) -> float:
    """Gauge-invariant fidelity up to diagonal input/output U(1)^M phases."""
    M = U_tgt.shape[0]
    p_tot = float(np.real(np.trace(M_sim.conj().T @ M_sim)))
    if p_tot <= 1e-18:
        return 0.0
    d_in = np.ones(M, dtype=np.complex128)
    d_out = np.ones(M, dtype=np.complex128)
    best = 0.0
    for _ in range(iters):
        A = U_tgt.conj() * (M_sim * d_in[None, :])
        s_out = np.sum(A, axis=1)
        d_out = np.where(np.abs(s_out) > 1e-15, np.conj(s_out) / np.abs(s_out), 1.0 + 0j)
        B = (U_tgt.conj() * d_out[:, None]) * M_sim
        s_in = np.sum(B, axis=0)
        d_in = np.where(np.abs(s_in) > 1e-15, np.conj(s_in) / np.abs(s_in), 1.0 + 0j)
        ov = abs(complex(np.sum((d_out[:, None] * M_sim * d_in[None, :]) * U_tgt.conj()))) ** 2
        best = max(best, float(ov / (M * p_tot)))
    return best


def loss_metrics(M_sim: np.ndarray) -> Tuple[float, float]:
    col_p = np.real(np.sum(np.abs(M_sim) ** 2, axis=0))
    mean_p = float(np.mean(col_p))
    mean_il = -10.0 * math.log10(max(1e-15, mean_p))
    imb = 10.0 * math.log10(max(1e-15, float(np.max(col_p))) / max(1e-15, float(np.min(col_p))))
    return mean_il, imb


# ---------------------------------------------------------------------------
# 2. First-Principles Component Transfer Matrices (from FDE & FDTD JSONs)
# ---------------------------------------------------------------------------
def build_sin_bdc_matrix(
    fde: Dict[str, object],
    corner: str,
    wl_idx: int,
    loss_dB_cm: float = PROP_LOSS_DB_PER_CM_NOM,
) -> Tuple[np.ndarray, float]:
    """
    2x2 complex transfer matrix of the 76.928 um SiN-BDC (Study 4A-3) from exact
    2D FDE supermodes (n_even, n_odd) and asymmetric arm indices (n_hi, n_lo).
    Also returns total active length L_tot_um for matched bypass calibration.
    """
    s3 = fde["study_4a3_sin_bdc_and_r180"]
    des = s3["sin_bdc_design"]
    L_c1 = float(des["L_c1_um"])
    L_c2 = float(des["L_c2_um"])
    L_p = float(des["L_p_um"])
    L_tot = float(des["total_active_length_um"])

    st = s3["supermode_tables"][corner]
    at_hi = s3["asym_arm_tables"][f"hi_{corner}"]
    at_lo = s3["asym_arm_tables"][f"lo_{corner}"]
    wl = float(st["wls_um"][wl_idx])
    k0 = 2.0 * math.pi / wl

    ne = float(st["n_even"][wl_idx])
    no = float(st["n_odd"][wl_idx])
    nh = float(at_hi["neff"][wl_idx])
    nl = float(at_lo["neff"][wl_idx])

    def dc_mat(L: float) -> np.ndarray:
        ep = cmath.exp(1j * k0 * ne * L)
        eo = cmath.exp(1j * k0 * no * L)
        t = 0.5 * (ep + eo)
        c = 0.5 * (ep - eo)
        return np.array([[t, c], [c, t]], dtype=np.complex128)

    P_arm = np.array(
        [[cmath.exp(1j * k0 * nh * L_p), 0.0], [0.0, cmath.exp(1j * k0 * nl * L_p)]],
        dtype=np.complex128,
    )
    T = dc_mat(L_c2) @ P_arm @ dc_mat(L_c1)
    amp_loss = 10.0 ** (-(loss_dB_cm * (L_tot * 1e-4)) / 20.0)
    return T * amp_loss, L_tot


def orient_bdc(T: np.ndarray, orientation: str) -> np.ndarray:
    if orientation == "R0":
        return T
    if orientation == "R180":
        P = np.array([[0.0, 1.0], [1.0, 0.0]], dtype=np.complex128)
        return P @ T.T @ P
    raise ValueError(orientation)


def _wrap_signed(phi: float) -> float:
    """Wrap angle to minimal signed interval (-pi, pi] to avoid artificial 2*pi chromatic length."""
    w = (phi + math.pi) % (2.0 * math.pi) - math.pi
    return math.pi if abs(w + math.pi) < 1e-15 else w


def minimal_nonneg_stage_phases(target_phases: Sequence[float]) -> List[float]:
    """
    Shift an N-rail target phase vector by ONE uniform global offset so every rail has
    a non-negative drawn phase p_r >= 0 with min(p_r) == 0 and MINIMUM possible circular span
    on S^1 (strictly <= 2*pi, e.g. [0, pi/2] for Butterfly stage 2 and [0, 3*pi/4] for stage 3).
    Shared verbatim by exp04_circuit_8x8.py and exp04_gds_target_b.py so GDS & sim never diverge.
    """
    two_pi = 2.0 * math.pi
    mods = [float(p) % two_pi for p in target_phases]
    uniq = sorted(set(round(m, 12) for m in mods))
    if len(uniq) <= 1:
        return [0.0 for _ in mods]
    # Find largest circular gap between sorted angles on [0, 2*pi)
    best_gap = -1.0
    start_ang = 0.0
    for i in range(len(uniq)):
        a = uniq[i]
        b = uniq[(i + 1) % len(uniq)]
        gap = (b - a) if i + 1 < len(uniq) else (b + two_pi - a)
        if gap > best_gap + 1e-12:
            best_gap = gap
            start_ang = b % two_pi
    out = [((m - start_ang) % two_pi) for m in mods]
    return [0.0 if abs(v) < 1e-12 or abs(v - two_pi) < 1e-12 else v for v in out]


def mzi_arm_phases_pedestal(target_rad: float) -> Tuple[float, float]:
    """
    Realize differential phase target_rad on arm 0 relative to arm 1 with:
      - strictly non-negative drawn lengths on both arms: (pi + delta, pi) where delta in (-pi, +pi]
      - minimal differential chromatic length |delta| <= pi (max +-0.038 rad at pi/2, +-0.076 rad at pi over 1.52-1.58 um)
      - CONSTANT common-mode phase pedestal pi, independent of target_rad (preserves column-wide phase alignment in Clements!).
    Shared verbatim by exp04_circuit_8x8.py and exp04_gds_target_b.py.
    """
    delta = _wrap_signed(target_rad)
    return (math.pi + delta, math.pi)


def minimal_nonneg_pair(phi0_rad: float, phi1_rad: float) -> Tuple[float, float]:
    """
    Minimal non-negative drawn phase pair realizing relative phase (phi1 - phi0) in (-pi, +pi]
    for a uniform per-block trim (such as BDC psi_out or MZI out1_trim) identical across all blocks in a stage.
    """
    delta = _wrap_signed(phi1_rad - phi0_rad)
    if delta >= 0.0:
        return (0.0, delta)
    return (-delta, 0.0)


def apply_2x2(U: np.ndarray, i: int, j: int, block: np.ndarray) -> np.ndarray:
    out = U.copy()
    out[[i, j], :] = block @ out[[i, j], :]
    return out


def apply_4port_crossing_pair(U: np.ndarray, i: int, j: int, s_thru: complex, s_xt: complex) -> np.ndarray:
    C = np.array([[s_xt, s_thru], [s_thru, s_xt]], dtype=np.complex128)
    return apply_2x2(U, i, j, C)


# ---------------------------------------------------------------------------
# 3. Exact 8x8 Butterfly & Clements Decompositions (Verified < 1e-13)
# ---------------------------------------------------------------------------
def build_butterfly_dft8_spec() -> Dict[str, object]:
    shuf12 = [(1, 2), (5, 6)]  # 2 planar crossings
    shuf23 = [(3, 4), (2, 3), (4, 5), (1, 2), (3, 4), (5, 6)]  # 6 planar crossings
    in_perm = [0, 4, 2, 6, 1, 5, 3, 7]
    out_perm = [0, 4, 2, 6, 1, 5, 3, 7]
    twiddles = [
        [0.0, 0.0, 0.0, 0.0],
        [0.0, -0.5 * math.pi, 0.0, -0.5 * math.pi],
        [0.0, -0.5 * math.pi, -0.25 * math.pi, -0.75 * math.pi],
    ]
    return {
        "in_perm": in_perm,
        "out_perm": out_perm,
        "shuf12": shuf12,
        "shuf23": shuf23,
        "twiddles": twiddles,
    }


def _mzi_ideal(theta: float, phi: float) -> np.ndarray:
    B = np.array([[1.0, 1j], [1j, 1.0]], dtype=np.complex128) / math.sqrt(2.0)
    return B @ np.diag([cmath.exp(1j * theta), 1.0]) @ B @ np.diag([cmath.exp(1j * phi), 1.0])


def synthesize_clements_8x8(U_target: np.ndarray) -> Dict[str, object]:
    """
    Exact Clements et al. (Optica 2016) decomposition of an 8x8 unitary into
    8 physical rectangular depth columns (28 MZIs total, 4 MZIs on even columns
    0,2,4,6 and 3 MZIs + 2 outer bypass rails on odd columns 1,3,5,7).
    """
    M = U_target.shape[0]
    U = U_target.astype(np.complex128).copy()
    left_mzis: List[Tuple[int, float, float]] = []
    right_mzis: List[Tuple[int, float, float]] = []

    for i in range(1, M):
        if i % 2 == 1:
            for j in range(i):
                r = M - 1 - j
                c = i - 1 - j
                a, b = U[r, c], U[r, c + 1]
                if abs(a) < 1e-15:
                    theta, phi = math.pi, 0.0
                elif abs(b) < 1e-15:
                    theta, phi = 0.0, 0.0
                else:
                    theta = 2.0 * math.atan2(abs(b), abs(a))
                    phi = cmath.phase(a) - cmath.phase(-b)
                T = _mzi_ideal(theta, phi)
                U[:, [c, c + 1]] = U[:, [c, c + 1]] @ T.conj().T
                right_mzis.append((c, theta, phi))
        else:
            for j in range(i):
                r = M - i + j
                c = j
                a, b = U[r - 1, c], U[r, c]
                if abs(b) < 1e-15:
                    theta, phi = math.pi, 0.0
                elif abs(a) < 1e-15:
                    theta, phi = 0.0, 0.0
                else:
                    theta = 2.0 * math.atan2(abs(a), abs(b))
                    phi = cmath.phase(b) - cmath.phase(a)
                T = _mzi_ideal(theta, phi)
                U[[r - 1, r], :] = T @ U[[r - 1, r], :]
                left_mzis.append((r - 1, theta, phi))

    cur_D = np.diag(U).copy()
    pushed_left: List[Tuple[int, float, float]] = []
    for m, theta, phi in reversed(left_mzis):
        T = _mzi_ideal(theta, phi)
        M2 = T.conj().T @ np.diag([cur_D[m], cur_D[m + 1]])
        th_n = 2.0 * math.atan2(abs(M2[0, 0]), abs(M2[0, 1]))
        if abs(M2[0, 1]) > 1e-12:
            a0 = cmath.phase(M2[0, 1]) - (0.5 * math.pi + 0.5 * th_n)
            ph_n = (cmath.phase(M2[0, 0]) - (a0 + 0.5 * math.pi + 0.5 * th_n)) if abs(M2[0, 0]) > 1e-12 else 0.0
            a1 = (
                (cmath.phase(M2[1, 0]) - (0.5 * math.pi + 0.5 * th_n + ph_n))
                if abs(M2[1, 0]) > 1e-12
                else (cmath.phase(M2[1, 1]) - (-0.5 * math.pi + 0.5 * th_n))
            )
        else:
            th_n, ph_n = math.pi, 0.0
            a0 = cmath.phase(M2[0, 0]) - (0.5 * math.pi + 0.5 * th_n)
            a1 = cmath.phase(M2[1, 1]) - (-0.5 * math.pi + 0.5 * th_n)
        T_n = _mzi_ideal(th_n, ph_n)
        if np.linalg.norm(np.diag([cmath.exp(1j * a0), cmath.exp(1j * a1)]) @ T_n - M2) > 1e-10:
            a1 += math.pi
            assert np.linalg.norm(np.diag([cmath.exp(1j * a0), cmath.exp(1j * a1)]) @ T_n - M2) < 1e-10
        cur_D[m] = cmath.exp(1j * a0)
        cur_D[m + 1] = cmath.exp(1j * a1)
        pushed_left.append((m, th_n, ph_n))

    all_mzis = list(right_mzis) + list(pushed_left)

    # Pack into exact chronological rectangular depth columns (each rail used <= once per column!)
    # Because adjacent-rail MZIs on disjoint rails commute, greedy earliest-column packing yields
    # exact rectangular depth = M = 8 columns (4 MZIs on even cols, 3 MZIs on odd cols)!
    rail_depth = [0] * M
    columns: List[List[Tuple[int, int, float, float]]] = []
    for idx, (m, th, ph) in enumerate(all_mzis):
        c_idx = max(rail_depth[m], rail_depth[m + 1])
        # Enforce Clements checkerboard parity so even cols use even rails, odd cols use odd rails
        if (c_idx % 2) != (m % 2):
            c_idx += 1
        while len(columns) <= c_idx:
            columns.append([])
        columns[c_idx].append((idx, m, th, ph))
        rail_depth[m] = c_idx + 1
        rail_depth[m + 1] = c_idx + 1

    # Verify packed column execution matches U_target identically!
    U_chk = np.eye(M, dtype=np.complex128)
    for col in columns:
        for _, m, th, ph in col:
            U_chk = apply_2x2(U_chk, m, m + 1, _mzi_ideal(th, ph))
    U_chk = np.diag(cur_D) @ U_chk
    synth_err = float(np.linalg.norm(U_chk - U_target))
    assert synth_err < 1e-12, f"Packed Clements synthesis failed: err={synth_err}"
    assert len(columns) == M, f"Expected {M} rectangular Clements columns, got {len(columns)}"
    return {
        "mzis": all_mzis,
        "columns": columns,
        "out_phases": [float(cmath.phase(d)) for d in cur_D],
        "ideal_frob_err": synth_err,
    }


# ---------------------------------------------------------------------------
# 4. Physical Circuit Simulators (Matched Bypass & Minimal Signed Offsets)
# ---------------------------------------------------------------------------
def _eval_bdc_phase_offset_1550(T_nom_1550: np.ndarray) -> Tuple[float, float]:
    psi_in = cmath.phase(T_nom_1550[0, 0]) - cmath.phase(T_nom_1550[0, 1])
    psi_out = cmath.phase(T_nom_1550[0, 0]) - cmath.phase(T_nom_1550[1, 0])
    chk = T_nom_1550[1, 1] * cmath.exp(1j * (psi_in + psi_out)) / T_nom_1550[0, 0]
    assert abs(chk + 1.0) < 0.05
    return psi_in, psi_out


def _eval_mzi_zero_offset_1550(T1_nom: np.ndarray, T2_nom: np.ndarray) -> Tuple[float, float, float, float]:
    """
    Calibrate nominal 1550 nm internal offset (th0), external offset (phi0), output trim (out1_trim),
    and MZI common-mode phase reference g_ref (including the minimal_nonneg_pair out1_trim scalar shift
    and common pi pedestals so matched bypass rails share exact phase at 1550 nm).
    """
    ratio = -(T2_nom[0, 1] * T1_nom[1, 0]) / (T2_nom[0, 0] * T1_nom[0, 0])
    th0 = _wrap_signed(cmath.phase(ratio))
    M_half = T2_nom @ np.diag([cmath.exp(1j * (0.5 * math.pi + th0)), 1.0]) @ T1_nom
    phi0 = _wrap_signed(cmath.phase(M_half[0, 1]) - cmath.phase(M_half[0, 0]))
    out1_trim = _wrap_signed(cmath.phase(M_half[0, 1]) - cmath.phase(M_half[1, 0]) - phi0)
    M_cal = _mzi_block_phys(
        T1_nom, T2_nom, 0.5 * math.pi, 0.0, th0, phi0, out1_trim, 1.6, 1.6, 1.55
    )
    M_id = _mzi_ideal(0.5 * math.pi, 0.0)
    g_ref = cmath.phase(M_cal[0, 1] / M_id[0, 1])
    return th0, phi0, out1_trim, g_ref


def mzi_common_pedestal_rad(out1_trim: float) -> float:
    """Common strip-waveguide phase length (rad at 1550 nm) shared by every MZI in a column."""
    p_out0, _ = minimal_nonneg_pair(0.0, out1_trim)
    return 2.0 * math.pi + p_out0


def _mzi_block_phys(
    T1: np.ndarray,
    T2: np.ndarray,
    theta_tgt: float,
    phi_tgt: float,
    th0: float,
    phi0: float,
    out1_trim: float,
    neff_cur: float,
    neff_nom: float,
    wl_cur: float,
    dphi_int_pair: Tuple[float, float] = (0.0, 0.0),
    dphi_ext_pair: Tuple[float, float] = (0.0, 0.0),
) -> np.ndarray:
    """
    Physical 2x2 MZI with minimal signed differential drawn offsets (-pi, +pi] via common-pedestal
    (pi + delta, pi) shifters AND explicit 2-arm phase perturbations (full 8-rail thermal crosstalk!).

    Exact chromatic drift over 1.52-1.58 um (scale - 1 in [-0.0232, +0.0242]):
      - Differential error |scale - 1| * |delta| <= 0.038 rad at |delta| = pi/2, <= 0.076 rad at |delta| = pi
        (2x-3x tighter than [0, 2*pi) wrapping, which reaches +-0.114 rad at 3*pi/2 and +-0.152 rad at 2*pi).
      - Common-mode pedestal phase (2*pi + p_out0) is strictly IDENTICAL across every MZI in a column,
        independent of (theta_tgt, phi_tgt), and cancels identically against Clements bypass rails.
    """
    scale = (neff_cur / wl_cur) / (neff_nom / 1.55)

    p_int0, p_int1 = mzi_arm_phases_pedestal(theta_tgt + th0)
    p_ext0, p_ext1 = mzi_arm_phases_pedestal(phi_tgt + phi0)
    p_out0, p_out1 = minimal_nonneg_pair(0.0, out1_trim)

    e_int0 = cmath.exp(1j * (scale * p_int0 + dphi_int_pair[0]))
    e_int1 = cmath.exp(1j * (scale * p_int1 + dphi_int_pair[1]))
    e_ext0 = cmath.exp(1j * (scale * p_ext0 + dphi_ext_pair[0]))
    e_ext1 = cmath.exp(1j * (scale * p_ext1 + dphi_ext_pair[1]))
    e_out0 = cmath.exp(1j * (scale * p_out0))
    e_out1 = cmath.exp(1j * (scale * p_out1))

    return (
        np.diag([e_out0, e_out1])
        @ T2
        @ np.diag([e_int0, e_int1])
        @ T1
        @ np.diag([e_ext0, e_ext1])
    )


def sim_butterfly_passive_12bdc(
    bf_spec: Dict[str, object],
    T_bdc: np.ndarray,
    T_bdc_nom: np.ndarray,
    neff_cur: float,
    neff_nom: float,
    wl_um: float,
    s_thru: complex,
    s_xt: complex,
    routing_L_cm: float = 0.24,
    loss_dB_cm: float = PROP_LOSS_DB_PER_CM_NOM,
    extra_phase_noise: np.ndarray | None = None,
) -> np.ndarray:
    psi_in, psi_out = _eval_bdc_phase_offset_1550(T_bdc_nom)
    scale = (neff_cur / wl_um) / (neff_nom / 1.55)
    p_out0, p_out1 = minimal_nonneg_pair(0.0, psi_out)
    H_out = np.diag([cmath.exp(1j * scale * p_out0), cmath.exp(1j * scale * p_out1)]) @ T_bdc

    U = np.zeros((8, 8), dtype=np.complex128)
    for rail, col in enumerate(bf_spec["in_perm"]):
        U[rail, col] = 1.0

    n_idx = 0
    for stg in range(3):
        # Combine stage twiddle (lower rail 2p+1) + BDC input trim psi_in (lower rail 2p+1)
        # into ONE minimum-circular-span non-negative 8-rail phase screen (shared verbatim with GDS Site B1!)
        raw_in_8 = []
        for p in range(4):
            raw_in_8.append(0.0)
            raw_in_8.append(float(bf_spec["twiddles"][stg][p]) + psi_in)
        p_in_8 = minimal_nonneg_stage_phases(raw_in_8)

        for p in range(4):
            ph0 = scale * p_in_8[2 * p]
            ph1 = scale * p_in_8[2 * p + 1]
            if extra_phase_noise is not None:
                ph1 += float(extra_phase_noise[n_idx])
                n_idx += 1
            U = apply_2x2(U, 2 * p, 2 * p + 1, H_out @ np.diag([cmath.exp(1j * ph0), cmath.exp(1j * ph1)]))
        if stg == 0:
            for a, b in bf_spec["shuf12"]:
                U = apply_4port_crossing_pair(U, a, b, s_thru, s_xt)
        elif stg == 1:
            for a, b in bf_spec["shuf23"]:
                U = apply_4port_crossing_pair(U, a, b, s_thru, s_xt)

    U_nat = np.zeros((8, 8), dtype=np.complex128)
    for rail, row in enumerate(bf_spec["out_perm"]):
        U_nat[row, :] = U[rail, :]
    U_nat *= 10.0 ** (-(loss_dB_cm * routing_L_cm) / 20.0)
    return U_nat


def sim_butterfly_12mzi(
    bf_spec: Dict[str, object],
    T1: np.ndarray,
    T2: np.ndarray,
    T1_nom: np.ndarray,
    T2_nom: np.ndarray,
    neff_cur: float,
    neff_nom: float,
    wl_um: float,
    s_thru: complex,
    s_xt: complex,
    routing_L_cm: float = 0.36,
    loss_dB_cm: float = PROP_LOSS_DB_PER_CM_NOM,
    thermal_int_rails: List[np.ndarray] | None = None,  # 3 arrays of len 8
    thermal_ext_rails: List[np.ndarray] | None = None,  # 3 arrays of len 8
    extra_phase_noise: np.ndarray | None = None,
) -> np.ndarray:
    th0, phi0, out1_trim, _ = _eval_mzi_zero_offset_1550(T1_nom, T2_nom)
    scale = (neff_cur / wl_um) / (neff_nom / 1.55)

    U = np.zeros((8, 8), dtype=np.complex128)
    for rail, col in enumerate(bf_spec["in_perm"]):
        U[rail, col] = 1.0

    mzi_idx = 0
    for stg in range(3):
        # Full 8-rail external thermal phase error (before stage MZIs; by diagonal commutativity,
        # dphi_ext_pair[1] = ext_err[2p+1] shifts the twiddle rail 2p+1 directly — applied ONCE, not doubled!)
        ext_err = thermal_ext_rails[stg] if thermal_ext_rails is not None else np.zeros(8)
        int_err = thermal_int_rails[stg] if thermal_int_rails is not None else np.zeros(8)
        raw_tw_8 = []
        for p in range(4):
            raw_tw_8.append(0.0)
            raw_tw_8.append(float(bf_spec["twiddles"][stg][p]))
        p_tw_8 = minimal_nonneg_stage_phases(raw_tw_8)

        for p in range(4):
            ph_tw0 = scale * p_tw_8[2 * p]
            ph_tw1 = scale * p_tw_8[2 * p + 1]
            n_i = float(extra_phase_noise[2 * mzi_idx]) if extra_phase_noise is not None else 0.0
            n_e = float(extra_phase_noise[2 * mzi_idx + 1]) if extra_phase_noise is not None else 0.0
            blk = _mzi_block_phys(
                T1, T2, 0.5 * math.pi, 0.0, th0, phi0, out1_trim, neff_cur, neff_nom, wl_um,
                dphi_int_pair=(float(int_err[2 * p]) + n_i, float(int_err[2 * p + 1])),
                dphi_ext_pair=(float(ext_err[2 * p]), float(ext_err[2 * p + 1]) + n_e),
            ) @ np.diag([cmath.exp(1j * ph_tw0), cmath.exp(1j * ph_tw1)])
            U = apply_2x2(U, 2 * p, 2 * p + 1, blk)
            mzi_idx += 1
        if stg == 0:
            for a, b in bf_spec["shuf12"]:
                U = apply_4port_crossing_pair(U, a, b, s_thru, s_xt)
        elif stg == 1:
            for a, b in bf_spec["shuf23"]:
                U = apply_4port_crossing_pair(U, a, b, s_thru, s_xt)

    U_nat = np.zeros((8, 8), dtype=np.complex128)
    for rail, row in enumerate(bf_spec["out_perm"]):
        U_nat[row, :] = U[rail, :]
    U_nat *= 10.0 ** (-(loss_dB_cm * routing_L_cm) / 20.0)
    return U_nat


def clements_straight_bypass_length_um(
    L_bdc_um: float, g_ref: float, out1_trim: float, neff_nom: float, wl_nom: float = 1.55
) -> float:
    """
    Exact active+pedestal straight-waveguide bypass length L_bp_um for Clements odd columns:
      - matches the MZI's active length (2 * L_bdc_um) PLUS common strip pedestal length (2*pi + p_out0)/k_nom
      - trimmed by <= lambda/(2*neff) so k_nom * L_bp_um == g_ref (mod 2*pi) identically at 1550 nm.
    Shared verbatim by sim_clements_8x8 and exp04_gds_target_b.py (Site B3)!
    """
    k_nom = 2.0 * math.pi * neff_nom / wl_nom
    L_ped = mzi_common_pedestal_rad(out1_trim) / k_nom
    L_ref = 2.0 * L_bdc_um + L_ped
    dphi = _wrap_signed(g_ref - k_nom * L_ref)
    return L_ref + dphi / k_nom


def sim_clements_8x8(
    cl_spec: Dict[str, object],
    T1: np.ndarray,
    T2: np.ndarray,
    T1_nom: np.ndarray,
    T2_nom: np.ndarray,
    neff_cur: float,
    neff_nom: float,
    wl_um: float,
    L_bdc_um: float,
    bypass_mode: str = "straight_matched",  # "straight_matched" or "dummy_bdc"
    routing_L_cm: float = 0.56,
    loss_dB_cm: float = PROP_LOSS_DB_PER_CM_NOM,
    thermal_int_cols: List[np.ndarray] | None = None,  # 8 arrays of len 8
    thermal_ext_cols: List[np.ndarray] | None = None,  # 8 arrays of len 8
    extra_phase_noise: np.ndarray | None = None,
) -> np.ndarray:
    """
    Physically balanced 8x8 Clements mesh (8 columns, 28 MZIs).
    On odd columns (where rails 0 and 7 are idle), those 2 outer rails pass through a physical
    bypass path matched in optical phase & length to one MZI column (2 * L_bdc_um + pedestal):
      - "straight_matched": 1.20 um strip waveguide of optical length matching MZI common phase at 1550 nm
        (captures genuine waveguide-vs-BDC group-index & fab-corner dispersion; shared with GDS Site B3!)
      - "dummy_bdc": pass-through dummy BDC pair (cancels BDC common phase identically across all corners!)
    """
    th0, phi0, out1_trim, g_ref = _eval_mzi_zero_offset_1550(T1_nom, T2_nom)
    scale = (neff_cur / wl_um) / (neff_nom / 1.55)
    k_cur = 2.0 * math.pi * neff_cur / wl_um

    # Compute physical bypass transmission factor for idle rails on odd columns
    amp_bdc2 = 10.0 ** (-(loss_dB_cm * (2.0 * L_bdc_um * 1e-4)) / 20.0)
    if bypass_mode == "dummy_bdc":
        # Exact MZI-matched dummy-BDC pass-through (same phase dispersion as 2 BDCs + pedestal!)
        M_cur_ref = _mzi_block_phys(T1, T2, 0.5 * math.pi, 0.0, th0, phi0, out1_trim, neff_cur, neff_nom, wl_um)
        M_id_ref = _mzi_ideal(0.5 * math.pi, 0.0)
        g_cur = cmath.phase(M_cur_ref[0, 1] / M_id_ref[0, 1])
        bp_factor = amp_bdc2 * cmath.exp(1j * g_cur)
    elif bypass_mode == "straight_matched":
        if L_bdc_um <= 0.0:
            # Ideal control (L_bdc_um == 0): match exact common pedestal dispersion + g_ref
            bp_factor = cmath.exp(1j * (g_ref + (scale - 1.0) * mzi_common_pedestal_rad(out1_trim)))
        else:
            L_bp = clements_straight_bypass_length_um(L_bdc_um, g_ref, out1_trim, neff_nom, 1.55)
            bp_factor = amp_bdc2 * cmath.exp(1j * k_cur * L_bp)
    else:
        raise ValueError(bypass_mode)

    U = np.eye(8, dtype=np.complex128)
    for c_idx, col in enumerate(cl_spec["columns"]):
        int_err = thermal_int_cols[c_idx] if thermal_int_cols is not None else np.zeros(8)
        ext_err = thermal_ext_cols[c_idx] if thermal_ext_cols is not None else np.zeros(8)
        active_rails = set()
        for idx, m, th, ph in col:
            active_rails.add(m)
            active_rails.add(m + 1)
            n_i = float(extra_phase_noise[2 * idx]) if extra_phase_noise is not None else 0.0
            n_e = float(extra_phase_noise[2 * idx + 1]) if extra_phase_noise is not None else 0.0
            blk = _mzi_block_phys(
                T1, T2, th, ph, th0, phi0, out1_trim, neff_cur, neff_nom, wl_um,
                dphi_int_pair=(float(int_err[m]) + n_i, float(int_err[m + 1])),
                dphi_ext_pair=(float(ext_err[m]) + n_e, float(ext_err[m + 1])),
            )
            U = apply_2x2(U, m, m + 1, blk)
        # Idle bypass rails get exact physical bypass phase + thermal crosstalk from this column's heaters!
        for r in range(8):
            if r not in active_rails:
                U[r, :] *= bp_factor * cmath.exp(1j * (float(int_err[r]) + float(ext_err[r])))

    # Output phase screen: minimum-circular-span non-negative offsets (shared verbatim with GDS Site B3!)
    p_out_8 = minimal_nonneg_stage_phases(cl_spec["out_phases"])
    out_diag = np.array([cmath.exp(1j * scale * p) for p in p_out_8], dtype=np.complex128)
    U = np.diag(out_diag) @ U
    U *= 10.0 ** (-(loss_dB_cm * routing_L_cm) / 20.0)
    return U


# ---------------------------------------------------------------------------
# 5. Exact Full 8-Rail Coupled Thermal Crosstalk (DFT8 & 20 Haar Unitaries)
# ---------------------------------------------------------------------------
def build_rail_thermal_matrix(ct_by_pitch: Dict[str, float], pitch_um: float, n_rails: int = 8) -> np.ndarray:
    pts_x = np.array(sorted(float(k) for k in ct_by_pitch.keys()), dtype=np.float64)
    pts_y = np.array([float(ct_by_pitch[str(int(x))]) for x in pts_x], dtype=np.float64)
    log_x = np.log(pts_x)

    def ct_at(d_um: float) -> float:
        if d_um <= pts_x[0]:
            return float(pts_y[0])
        if d_um >= pts_x[-1]:
            slope = (pts_y[-1] - pts_y[-2]) / (log_x[-1] - log_x[-2])
            return max(0.0, float(pts_y[-1] + slope * (math.log(d_um) - log_x[-1])))
        return float(np.interp(math.log(d_um), log_x, pts_y))

    C = np.eye(n_rails, dtype=np.float64)
    for i in range(n_rails):
        for j in range(n_rails):
            if i != j:
                C[i, j] = ct_at(abs(i - j) * pitch_um)
    return C


def solve_nonneg_precomp(
    C8_inv: np.ndarray, target_phases: np.ndarray, P_pi_W: float
) -> Tuple[float, float, np.ndarray, float]:
    """
    Given desired 8-rail phase vector target_phases (>= 0), find exact non-negative
    heater drive vector x_pc >= 0 in R^8 solving C8 @ x_pc = target_phases + c_ped * 1
    with minimal global phase pedestal c_ped >= 0.
    Returns (naive_power_W, precomp_power_W, x_pc_rad, c_ped_rad).
    Note: physical realization of x_pc in R^8 requires a thermo-optic heater on every rail
    (8 heaters/column, including lower MZI arms and odd-column bypass rails).
    """
    naive_W = float(np.sum(target_phases) / math.pi) * P_pi_W
    if float(np.max(target_phases)) < 1e-12:
        return 0.0, 0.0, np.zeros(8, dtype=np.float64), 0.0
    x0 = C8_inv @ target_phases
    u1 = C8_inv @ np.ones(8, dtype=np.float64)
    c_ped = 0.0
    for r in range(8):
        if x0[r] < 0.0 and u1[r] > 1e-12:
            c_ped = max(c_ped, -x0[r] / u1[r])
    x_pc = np.maximum(0.0, x0 + c_ped * u1)
    assert float(np.min(x0 + c_ped * u1)) >= -1e-10
    precomp_W = float(np.sum(x_pc) / math.pi) * P_pi_W
    return naive_W, precomp_W, x_pc, float(c_ped)


def _nonneg_precomp_power_W(C8_inv: np.ndarray, target_phases: np.ndarray, P_pi_W: float) -> Tuple[float, float]:
    nw, pw, _, _ = solve_nonneg_precomp(C8_inv, target_phases, P_pi_W)
    return nw, pw


def eval_active_thermal_crosstalk(
    bf_spec: Dict[str, object],
    cl_spec_dft: Dict[str, object],
    T1_nom: np.ndarray,
    T2_nom: np.ndarray,
    L_bdc_um: float,
    neff_nom: float,
    s_thru: complex,
    s_xt: complex,
    therm: Dict[str, object],
    U_dft: np.ndarray,
) -> Dict[str, object]:
    """
    Full 8-rail thermal crosstalk study — BOTH open-loop fidelity collapse AND closed-loop
    P >= 0 pre-compensation validated end-to-end through the circuit simulators (plugging
    realized phase perturbations err_pc = C8 @ x_pc - target directly into sim_butterfly_12mzi
    and sim_clements_8x8):
      - DFT8 workload (Butterfly 12-MZI vs Clements 28-MZI)
      - 20 Haar-random 8x8 unitaries (general programmable photonic tensor core: Clements 28-MZI)
    across waveguide pitches [30, 60, 100, 150, 200] um on MPW #14 (P_pi = 160.44 mW)
    vs custom Si-undercut (P_pi = 5.11 mW).
    """
    st_mpw = therm["stacks"]["sin300_mpw14_rec_2um"]
    st_cut = therm["stacks"]["sin300_custom_si_undercut_15um"]

    # Pre-synthesize 20 Haar-random 8x8 Clements unitaries once (deterministic seed)
    rng_h = np.random.default_rng(20261218)
    haar_cases = []
    for _ in range(20):
        Uh = random_haar_unitary(8, rng_h)
        haar_cases.append((Uh, synthesize_clements_8x8(Uh)))

    results: Dict[str, object] = {
        "hardware_assumption": (
            "Full 8-rail non-negative (P >= 0) thermal pre-compensation requires a compensation heater "
            "on all 8 rails per heater column (including lower MZI arms and odd-column Clements bypass rails) "
            "so x_pc >= 0 in R^8 solves C8 @ x_pc = target + c_ped * 1; the uniform pedestal c_ped * 1 "
            "is verified closed-loop through sim_butterfly_12mzi and sim_clements_8x8."
        )
    }
    for stack_name, st_data in (
        ("sin300_mpw14_rec_2um", st_mpw),
        ("sin300_custom_si_undercut_15um", st_cut),
    ):
        P_pi_W = float(st_data["P_pi_2D_mW"]) * 1e-3
        ct_map = st_data["ct_ratio_by_pitch_um"]
        pitch_out: Dict[str, object] = {}

        for pitch_um in (30.0, 60.0, 100.0, 150.0, 200.0):
            C8 = build_rail_thermal_matrix(ct_map, pitch_um, 8)
            C8_inv = np.linalg.inv(C8)

            # --- 1. DFT8: Active Butterfly (3 stages) ---
            bf_int_ol: List[np.ndarray] = []
            bf_ext_ol: List[np.ndarray] = []
            bf_int_pc: List[np.ndarray] = []
            bf_ext_pc: List[np.ndarray] = []
            bf_naive_W = 0.0
            bf_pre_W = 0.0
            for stg in range(3):
                p_int = np.zeros(8, dtype=np.float64)
                for p in range(4):
                    p_int[2 * p] = 0.5 * math.pi
                raw_tw = []
                for p in range(4):
                    raw_tw.extend([0.0, float(bf_spec["twiddles"][stg][p])])
                p_ext = np.array(minimal_nonneg_stage_phases(raw_tw), dtype=np.float64)
                # Open-loop drive x_ol = p_target -> realized error = C8 @ p_target - p_target
                bf_int_ol.append((C8 @ p_int) - p_int)
                bf_ext_ol.append((C8 @ p_ext) - p_ext)
                # Closed-loop P >= 0 precomp drive x_pc -> realized error = C8 @ x_pc - p_target
                nw_i, pw_i, x_i, _ = solve_nonneg_precomp(C8_inv, p_int, P_pi_W)
                nw_e, pw_e, x_e, _ = solve_nonneg_precomp(C8_inv, p_ext, P_pi_W)
                bf_int_pc.append((C8 @ x_i) - p_int)
                bf_ext_pc.append((C8 @ x_e) - p_ext)
                bf_naive_W += nw_i + nw_e
                bf_pre_W += pw_i + pw_e

            U_bf_ol = sim_butterfly_12mzi(
                bf_spec, T1_nom, T2_nom, T1_nom, T2_nom, neff_nom, neff_nom, 1.55, s_thru, s_xt,
                thermal_int_rails=bf_int_ol, thermal_ext_rails=bf_ext_ol,
            )
            U_bf_pc = sim_butterfly_12mzi(
                bf_spec, T1_nom, T2_nom, T1_nom, T2_nom, neff_nom, neff_nom, 1.55, s_thru, s_xt,
                thermal_int_rails=bf_int_pc, thermal_ext_rails=bf_ext_pc,
            )
            f_bf_ol = fid_proj(U_bf_ol, U_dft)
            f_bf_pc = fid_proj(U_bf_pc, U_dft)

            # --- 2. DFT8: Active Clements (8 columns) ---
            def eval_clements_case(U_t: np.ndarray, cs: Dict[str, object]) -> Tuple[float, float, float, float]:
                c_int_ol: List[np.ndarray] = []
                c_ext_ol: List[np.ndarray] = []
                c_int_pc: List[np.ndarray] = []
                c_ext_pc: List[np.ndarray] = []
                nw_tot = 0.0
                pw_tot = 0.0
                for col in cs["columns"]:
                    p_i = np.zeros(8, dtype=np.float64)
                    p_e = np.zeros(8, dtype=np.float64)
                    for _, m, th, ph in col:
                        p_i[m] = th % (2.0 * math.pi)
                        p_e[m] = ph % (2.0 * math.pi)
                    c_int_ol.append((C8 @ p_i) - p_i)
                    c_ext_ol.append((C8 @ p_e) - p_e)
                    nwi, pwi, xi, _ = solve_nonneg_precomp(C8_inv, p_i, P_pi_W)
                    nwe, pwe, xe, _ = solve_nonneg_precomp(C8_inv, p_e, P_pi_W)
                    c_int_pc.append((C8 @ xi) - p_i)
                    c_ext_pc.append((C8 @ xe) - p_e)
                    nw_tot += nwi + nwe
                    pw_tot += pwi + pwe
                # Output phase screen (8 rails, minimal circular span)
                p_out = np.array(minimal_nonneg_stage_phases(cs["out_phases"]), dtype=np.float64)
                nwo, pwo, xo, _ = solve_nonneg_precomp(C8_inv, p_out, P_pi_W)
                nw_tot += nwo
                pw_tot += pwo
                U_ol = sim_clements_8x8(
                    cs, T1_nom, T2_nom, T1_nom, T2_nom, neff_nom, neff_nom, 1.55, L_bdc_um,
                    bypass_mode="dummy_bdc", thermal_int_cols=c_int_ol, thermal_ext_cols=c_ext_ol,
                )
                U_ol = np.diag(np.exp(1j * ((C8 @ p_out) - p_out))) @ U_ol
                U_pc = sim_clements_8x8(
                    cs, T1_nom, T2_nom, T1_nom, T2_nom, neff_nom, neff_nom, 1.55, L_bdc_um,
                    bypass_mode="dummy_bdc", thermal_int_cols=c_int_pc, thermal_ext_cols=c_ext_pc,
                )
                U_pc = np.diag(np.exp(1j * ((C8 @ xo) - p_out))) @ U_pc
                return fid_proj(U_ol, U_t), fid_proj(U_pc, U_t), nw_tot, pw_tot

            f_cl_dft_ol, f_cl_dft_pc, cl_dft_nw, cl_dft_pw = eval_clements_case(U_dft, cl_spec_dft)

            # --- 3. 20 Haar-random 8x8 unitaries (general programmable Clements mesh) ---
            haar_fids, haar_pc_fids, haar_nws, haar_pws = [], [], [], []
            for Uh, csh in haar_cases:
                fh_i, fpc_i, nwh_i, pwh_i = eval_clements_case(Uh, csh)
                haar_fids.append(fh_i); haar_pc_fids.append(fpc_i); haar_nws.append(nwh_i); haar_pws.append(pwh_i)

            pitch_out[f"pitch_{int(pitch_um)}um"] = {
                "dft8_butterfly_open_loop_fid_proj": round(f_bf_ol, 5),
                "dft8_butterfly_precomp_closed_loop_fid_proj": round(f_bf_pc, 6),
                "dft8_clements_open_loop_fid_proj": round(f_cl_dft_ol, 5),
                "dft8_clements_precomp_closed_loop_fid_proj": round(f_cl_dft_pc, 6),
                "haar20_clements_mean_open_loop_fid_proj": round(float(np.mean(haar_fids)), 5),
                "haar20_clements_p05_open_loop_fid_proj": round(float(np.percentile(haar_fids, 5)), 5),
                "haar20_clements_min_precomp_closed_loop_fid_proj": round(float(np.min(haar_pc_fids)), 6),
                "dft8_butterfly_naive_power_W": round(bf_naive_W, 3),
                "dft8_butterfly_precomp_power_W": round(bf_pre_W, 3),
                "dft8_butterfly_precomp_overhead_pct": round(100.0 * (bf_pre_W / max(1e-9, bf_naive_W) - 1.0), 2),
                "dft8_clements_naive_power_W": round(cl_dft_nw, 3),
                "dft8_clements_precomp_power_W": round(cl_dft_pw, 3),
                "dft8_clements_precomp_overhead_pct": round(100.0 * (cl_dft_pw / max(1e-9, cl_dft_nw) - 1.0), 2),
                "haar20_clements_mean_naive_power_W": round(float(np.mean(haar_nws)), 3),
                "haar20_clements_mean_precomp_power_W": round(float(np.mean(haar_pws)), 3),
                "haar20_clements_precomp_overhead_pct": round(
                    100.0 * (float(np.mean(haar_pws)) / max(1e-9, float(np.mean(haar_nws))) - 1.0), 2
                ),
            }
        results[stack_name] = pitch_out
    return results


# ---------------------------------------------------------------------------
# 6. Full Stage-4 Module 4 Driver
# ---------------------------------------------------------------------------
def run_all() -> Dict[str, object]:
    t0 = time.perf_counter()
    with open(os.path.join(BASE_DIR, "fde_results.json"), "r", encoding="utf-8") as fh:
        fde = json.load(fh)
    with open(os.path.join(BASE_DIR, "crossing_results.json"), "r", encoding="utf-8") as fh:
        xing = json.load(fh)
    with open(os.path.join(BASE_DIR, "thermal_results.json"), "r", encoding="utf-8") as fh:
        therm = json.load(fh)

    U_dft = dft_matrix(8)
    bf_spec = build_butterfly_dft8_spec()
    cl_spec = synthesize_clements_8x8(U_dft)

    # Exact zero-error ideal controls for EVERY simulator
    B_id = np.array([[1.0, 1j], [1j, 1.0]], dtype=np.complex128) / math.sqrt(2.0)
    U_bf_id_12 = sim_butterfly_passive_12bdc(bf_spec, B_id, B_id, 1.6, 1.6, 1.55, 1.0 + 0j, 0.0 + 0j, 0.0, 0.0)
    U_bf_id_mzi = sim_butterfly_12mzi(bf_spec, B_id, B_id, B_id, B_id, 1.6, 1.6, 1.55, 1.0 + 0j, 0.0 + 0j, 0.0, 0.0)
    U_cl_id_str = sim_clements_8x8(cl_spec, B_id, B_id, B_id, B_id, 1.6, 1.6, 1.55, 0.0, "straight_matched", 0.0, 0.0)
    U_cl_id_dum = sim_clements_8x8(cl_spec, B_id, B_id, B_id, B_id, 1.6, 1.6, 1.55, 0.0, "dummy_bdc", 0.0, 0.0)
    ctrl_bf_12 = fid_proj(U_bf_id_12, U_dft)
    ctrl_bf_mzi = fid_proj(U_bf_id_mzi, U_dft)
    ctrl_cl_str = fid_proj(U_cl_id_str, U_dft)
    ctrl_cl_dum = fid_proj(U_cl_id_dum, U_dft)
    for nm, val in (("bf12", ctrl_bf_12), ("bfmzi", ctrl_bf_mzi), ("cl_str", ctrl_cl_str), ("cl_dum", ctrl_cl_dum)):
        assert abs(val - 1.0) < 1e-13, f"Ideal control {nm} failed: {val}"

    wls_c = fde["study_4a2_dispersion_and_tolerances"]["wls_um"]
    neff_nom_wls = fde["study_4a2_dispersion_and_tolerances"]["neff_nominal_cband"]
    neff_nom_1550 = float(neff_nom_wls[2])
    dn_dw = float(fde["study_4a2_dispersion_and_tolerances"]["dn_eff_dw_per_nm"])
    dn_dh = float(fde["study_4a2_dispersion_and_tolerances"]["dn_eff_dh_per_nm"])

    corners = [
        ("dw+0_dh+0", 0.0, 0.0),
        ("dw-20_dh+0", -20.0, 0.0),
        ("dw+20_dh+0", +20.0, 0.0),
        ("dw+0_dh-15", 0.0, -15.0),
        ("dw+0_dh+15", 0.0, +15.0),
    ]

    T_nom_1550_R0, L_bdc_um = build_sin_bdc_matrix(fde, "dw+0_dh+0", 2, loss_dB_cm=PROP_LOSS_DB_PER_CM_NOM)
    T_nom_1550_R180 = orient_bdc(T_nom_1550_R0, "R180")

    def get_xing_S(model: str, corner: str, wl_idx: int) -> Tuple[complex, complex]:
        if model == "tlg_mmi_2d":
            c_rec, derate_dB = xing["tlg_mmi_corners"][corner], 0.0
        elif model == "tlg_mmi_3d_cons":
            c_rec, derate_dB = xing["tlg_mmi_corners"][corner], 0.03
        elif model == "tlg_mmi_3d_pess":
            c_rec, derate_dB = xing["tlg_mmi_corners"][corner], 0.05
        elif model == "cs_legacy_9um":
            c_rec, derate_dB = xing["baselines"]["cornerstone_legacy_9um"], 0.0
        elif model == "direct_90deg":
            c_rec, derate_dB = xing["baselines"]["direct_90deg_1200nm"], 0.0
        else:
            raise ValueError(model)
        wl = wls_c[wl_idx]
        rwls = c_rec["wls_um"]
        amps = [math.hypot(r, im) for r, im in zip(c_rec["S21_re"], c_rec["S21_im"])]
        phs = list(np.unwrap(c_rec["S21_phase_rad"]))
        a21 = float(np.interp(wl, rwls, amps)) * (10.0 ** (-derate_dB / 20.0))
        p21 = float(np.interp(wl, rwls, phs))
        c_nom = xing["tlg_mmi_corners"]["dw+0_dh+0"] if model.startswith("tlg_mmi") else c_rec
        p_nom_1550 = float(np.interp(1.55, c_nom["wls_um"], np.unwrap(c_nom["S21_phase_rad"])))
        s21_ref = a21 * cmath.exp(1j * (p21 - p_nom_1550))
        if "S31_re" in c_rec and "S31_im" in c_rec:
            # True complex FDTD orthogonal leakage S31 (amplitude AND phase referenced to p_nom_1550!)
            s31_re = float(np.interp(wl, rwls, c_rec["S31_re"]))
            s31_im = float(np.interp(wl, rwls, c_rec["S31_im"]))
            s31_ref = complex(s31_re, s31_im) * cmath.exp(-1j * p_nom_1550)
        else:
            s31_ref = complex(0.0, float(np.interp(wl, rwls, c_rec["S31_abs"])))
        return s21_ref, s31_ref

    # 1. Full 5-corner x 5-wavelength bake-off (TLG-MMI 3D-conservative +0.03 dB derated)
    arch_keys = (
        "B8_passive_12BDC",
        "B8_MZI_R180",
        "B8_MZI_R0_uninverted",
        "C8_MZI_R180_straight_bp",
        "C8_MZI_R180_dummyBDC_bp",
    )
    bakeoff: Dict[str, Dict[str, object]] = {k: {} for k in arch_keys}
    for cname, dw_nm, dh_nm in corners:
        for k in arch_keys:
            bakeoff[k][cname] = {"fid_proj": [], "fid_gauge": [], "IL_dB": [], "imb_dB": []}
        for wi, wl in enumerate(wls_c):
            neff_c = float(neff_nom_wls[wi]) + dn_dw * dw_nm + dn_dh * dh_nm
            T_r0, _ = build_sin_bdc_matrix(fde, cname, wi, loss_dB_cm=PROP_LOSS_DB_PER_CM_NOM)
            T_r180 = orient_bdc(T_r0, "R180")
            s_th, s_xt = get_xing_S("tlg_mmi_3d_cons", cname, wi)

            mats_u = {
                "B8_passive_12BDC": sim_butterfly_passive_12bdc(bf_spec, T_r0, T_nom_1550_R0, neff_c, neff_nom_1550, wl, s_th, s_xt),
                "B8_MZI_R180": sim_butterfly_12mzi(bf_spec, T_r0, T_r180, T_nom_1550_R0, T_nom_1550_R180, neff_c, neff_nom_1550, wl, s_th, s_xt),
                "B8_MZI_R0_uninverted": sim_butterfly_12mzi(bf_spec, T_r0, T_r0, T_nom_1550_R0, T_nom_1550_R0, neff_c, neff_nom_1550, wl, s_th, s_xt),
                "C8_MZI_R180_straight_bp": sim_clements_8x8(cl_spec, T_r0, T_r180, T_nom_1550_R0, T_nom_1550_R180, neff_c, neff_nom_1550, wl, L_bdc_um, "straight_matched"),
                "C8_MZI_R180_dummyBDC_bp": sim_clements_8x8(cl_spec, T_r0, T_r180, T_nom_1550_R0, T_nom_1550_R180, neff_c, neff_nom_1550, wl, L_bdc_um, "dummy_bdc"),
            }
            for k, U_m in mats_u.items():
                il, imb = loss_metrics(U_m)
                bakeoff[k][cname]["fid_proj"].append(round(fid_proj(U_m, U_dft), 6))
                bakeoff[k][cname]["fid_gauge"].append(round(fid_gauge(U_m, U_dft), 6))
                bakeoff[k][cname]["IL_dB"].append(round(il, 4))
                bakeoff[k][cname]["imb_dB"].append(round(imb, 4))

    bakeoff_summary: Dict[str, object] = {}
    for k, cdict in bakeoff.items():
        all_fp = [v for cd in cdict.values() for v in cd["fid_proj"]]
        all_fg = [v for cd in cdict.values() for v in cd["fid_gauge"]]
        all_il = [v for cd in cdict.values() for v in cd["IL_dB"]]
        all_imb = [v for cd in cdict.values() for v in cd["imb_dB"]]
        bakeoff_summary[k] = {
            "nom_1550_fid_proj": cdict["dw+0_dh+0"]["fid_proj"][2],
            "nom_60nm_min_fid_proj": min(cdict["dw+0_dh+0"]["fid_proj"]),
            "all_5corner_1550_min_fid_proj": min(cd["fid_proj"][2] for cd in cdict.values()),
            "all_5corner_60nm_min_fid_proj": min(all_fp),
            "all_5corner_60nm_min_fid_gauge": min(all_fg),
            "nom_1550_IL_dB": cdict["dw+0_dh+0"]["IL_dB"][2],
            "worst_IL_dB": max(all_il),
            "worst_channel_imbalance_dB": max(all_imb),
        }

    # 2. Crossing-model sensitivity sweep on B8_MZI_R180 & B8_passive_12BDC
    crossing_sweep: Dict[str, object] = {}
    for xmod in ("tlg_mmi_2d", "tlg_mmi_3d_cons", "tlg_mmi_3d_pess", "cs_legacy_9um", "direct_90deg"):
        fps_12, ils_12, imbs_12 = [], [], []
        fps_mzi, ils_mzi, imbs_mzi = [], [], []
        for wi, wl in enumerate(wls_c):
            neff_c = float(neff_nom_wls[wi])
            T_r0, _ = build_sin_bdc_matrix(fde, "dw+0_dh+0", wi)
            T_r180 = orient_bdc(T_r0, "R180")
            s_th, s_xt = get_xing_S(xmod, "dw+0_dh+0", wi)
            U12 = sim_butterfly_passive_12bdc(bf_spec, T_r0, T_nom_1550_R0, neff_c, neff_nom_1550, wl, s_th, s_xt)
            Umz = sim_butterfly_12mzi(bf_spec, T_r0, T_r180, T_nom_1550_R0, T_nom_1550_R180, neff_c, neff_nom_1550, wl, s_th, s_xt)
            il12, ib12 = loss_metrics(U12); ilm, ibm = loss_metrics(Umz)
            fps_12.append(fid_proj(U12, U_dft)); ils_12.append(il12); imbs_12.append(ib12)
            fps_mzi.append(fid_proj(Umz, U_dft)); ils_mzi.append(ilm); imbs_mzi.append(ibm)
        crossing_sweep[xmod] = {
            "B8_passive_12BDC_1550_fid_proj": round(fps_12[2], 6),
            "B8_passive_12BDC_60nm_min_fid_proj": round(min(fps_12), 6),
            "B8_passive_12BDC_1550_IL_dB": round(ils_12[2], 4),
            "B8_passive_12BDC_1550_imb_dB": round(imbs_12[2], 4),
            "B8_MZI_R180_1550_fid_proj": round(fps_mzi[2], 6),
            "B8_MZI_R180_60nm_min_fid_proj": round(min(fps_mzi), 6),
            "B8_MZI_R180_1550_IL_dB": round(ils_mzi[2], 4),
            "B8_MZI_R180_1550_imb_dB": round(imbs_mzi[2], 4),
        }

    # 3. Full 8-rail thermal crosstalk study (DFT8 & 20 Haar-random 8x8 unitaries)
    s_th_nom, s_xt_nom = get_xing_S("tlg_mmi_3d_cons", "dw+0_dh+0", 2)
    thermal_crosstalk_8x8 = eval_active_thermal_crosstalk(
        bf_spec, cl_spec, T_nom_1550_R0, T_nom_1550_R180, L_bdc_um, neff_nom_1550, s_th_nom, s_xt_nom, therm, U_dft
    )

    # 4. 400-draw Monte Carlo Fabrication Yield (1550 nm, official MPW #14 +-15 nm h / +-20 nm w + 0.025 rad local)
    # Interpolate smooth real modal indices (n_even, n_odd, n_hi, n_lo) in (dw, dh) rather than complex T,
    # preserving exact unitary phase propagation exp(i * k0 * n * L) across multi-radian thickness shifts!
    s3 = fde["study_4a3_sin_bdc_and_r180"]
    des = s3["sin_bdc_design"]
    L_c1_mc, L_c2_mc, L_p_mc = float(des["L_c1_um"]), float(des["L_c2_um"]), float(des["L_p_um"])
    amp_bdc_mc = 10.0 ** (-(PROP_LOSS_DB_PER_CM_NOM * (L_bdc_um * 1e-4)) / 20.0)
    k0_155 = 2.0 * math.pi / 1.55

    def _idx_4(c: str) -> Tuple[float, float, float, float]:
        return (
            float(s3["supermode_tables"][c]["n_even"][2]),
            float(s3["supermode_tables"][c]["n_odd"][2]),
            float(s3["asym_arm_tables"][f"hi_{c}"]["neff"][2]),
            float(s3["asym_arm_tables"][f"lo_{c}"]["neff"][2]),
        )

    i0 = np.array(_idx_4("dw+0_dh+0"))
    di_dw = (np.array(_idx_4("dw+20_dh+0")) - np.array(_idx_4("dw-20_dh+0"))) / 40.0
    di_dh = (np.array(_idx_4("dw+0_dh+15")) - np.array(_idx_4("dw+0_dh-15"))) / 30.0

    def _bdc_from_dwdh(dw_nm: float, dh_nm: float) -> np.ndarray:
        ne, no, nh, nl = i0 + di_dw * dw_nm + di_dh * dh_nm
        def _dc(L: float) -> np.ndarray:
            ep, eo = cmath.exp(1j * k0_155 * ne * L), cmath.exp(1j * k0_155 * no * L)
            t, c = 0.5 * (ep + eo), 0.5 * (ep - eo)
            return np.array([[t, c], [c, t]], dtype=np.complex128)
        P_a = np.array([[cmath.exp(1j * k0_155 * nh * L_p_mc), 0.0], [0.0, cmath.exp(1j * k0_155 * nl * L_p_mc)]], dtype=np.complex128)
        return (_dc(L_c2_mc) @ P_a @ _dc(L_c1_mc)) * amp_bdc_mc

    rng = np.random.default_rng(20261217)
    n_mc = 400
    mc_res: Dict[str, List[float]] = {k: [] for k in arch_keys}
    for _ in range(n_mc):
        dw = float(np.clip(rng.normal(0.0, 6.67), -20.0, 20.0))
        dh = float(np.clip(rng.normal(0.0, 5.00), -15.0, 15.0))
        n_bf12 = rng.normal(0.0, 0.025, size=12)
        n_bfm = rng.normal(0.0, 0.025, size=24)
        n_cl = rng.normal(0.0, 0.025, size=56)

        T_r0 = _bdc_from_dwdh(dw, dh)
        T_r180 = orient_bdc(T_r0, "R180")
        neff_c = neff_nom_1550 + dn_dw * dw + dn_dh * dh

        mc_res["B8_passive_12BDC"].append(fid_proj(sim_butterfly_passive_12bdc(bf_spec, T_r0, T_nom_1550_R0, neff_c, neff_nom_1550, 1.55, s_th_nom, s_xt_nom, extra_phase_noise=n_bf12), U_dft))
        mc_res["B8_MZI_R180"].append(fid_proj(sim_butterfly_12mzi(bf_spec, T_r0, T_r180, T_nom_1550_R0, T_nom_1550_R180, neff_c, neff_nom_1550, 1.55, s_th_nom, s_xt_nom, extra_phase_noise=n_bfm), U_dft))
        mc_res["B8_MZI_R0_uninverted"].append(fid_proj(sim_butterfly_12mzi(bf_spec, T_r0, T_r0, T_nom_1550_R0, T_nom_1550_R0, neff_c, neff_nom_1550, 1.55, s_th_nom, s_xt_nom, extra_phase_noise=n_bfm), U_dft))
        mc_res["C8_MZI_R180_straight_bp"].append(fid_proj(sim_clements_8x8(cl_spec, T_r0, T_r180, T_nom_1550_R0, T_nom_1550_R180, neff_c, neff_nom_1550, 1.55, L_bdc_um, "straight_matched", extra_phase_noise=n_cl), U_dft))
        mc_res["C8_MZI_R180_dummyBDC_bp"].append(fid_proj(sim_clements_8x8(cl_spec, T_r0, T_r180, T_nom_1550_R0, T_nom_1550_R180, neff_c, neff_nom_1550, 1.55, L_bdc_um, "dummy_bdc", extra_phase_noise=n_cl), U_dft))

    mc_summary: Dict[str, object] = {}
    for k, vals in mc_res.items():
        arr = np.array(vals, dtype=np.float64)
        mc_summary[k] = {
            "n_draws": n_mc,
            "mean_fid_proj": round(float(np.mean(arr)), 5),
            "p05_fid_proj": round(float(np.percentile(arr, 5)), 5),
            "median_fid_proj": round(float(np.median(arr)), 5),
            "yield_ge_0p99_pct": round(100.0 * float(np.mean(arr >= 0.99)), 2),
            "yield_ge_0p98_pct": round(100.0 * float(np.mean(arr >= 0.98)), 2),
            "yield_ge_0p95_pct": round(100.0 * float(np.mean(arr >= 0.95)), 2),
        }

    footprint_and_cost = {
        "B8_passive_12BDC_core_length_mm": round((3 * 0.077 + 0.65 + 0.95), 2),
        "B8_MZI_R180_core_length_mm": round((3 * 0.28 + 0.65 + 0.95), 2),
        "C8_MZI_SiNBDC_core_length_mm": round((8 * 0.28 + 7 * 0.20), 2),
        "C8_MZI_official_332um_MMI_core_length_mm": round((8 * (2 * 0.332 + 0.20) + 7 * 0.20), 2),
        "mpw_pricing_provenance": "Public CORNERSTONE SiN 300 nm MPW call schedule cited in slices/S2-open-photonic-stack.md §2.4 (not inside MPW #14 GDS/PDF package; verify formal quote before booking)",
        "mpw14_passive_access_gbp": 9470,
        "mpw14_metallised_access_gbp": 19980,
        "passive_cost_reduction_x": round(19980 / 9470, 2),
    }

    out = {
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "ideal_controls": {
            "butterfly_12bdc_fid_proj": ctrl_bf_12,
            "butterfly_12mzi_fid_proj": ctrl_bf_mzi,
            "clements_straight_bp_fid_proj": ctrl_cl_str,
            "clements_dummy_bp_fid_proj": ctrl_cl_dum,
            "clements_synth_frob_err": cl_spec["ideal_frob_err"],
            "clements_depth_columns": len(cl_spec["columns"]),
            "butterfly_planar_crossings": len(bf_spec["shuf12"]) + len(bf_spec["shuf23"]),
            "clements_planar_crossings": 0,
        },
        "wls_um": wls_c,
        "bakeoff_summary": bakeoff_summary,
        "bakeoff_detailed": bakeoff,
        "crossing_model_sweep": crossing_sweep,
        "thermal_crosstalk_8x8": thermal_crosstalk_8x8,
        "monte_carlo_400": mc_summary,
        "footprint_and_cost": footprint_and_cost,
        "clements_8x8_synthesis_params": {
            "num_mzis": len(cl_spec["mzis"]),
            "mzis_rail_theta_phi": [[m, round(th, 6), round(ph, 6)] for m, th, ph in cl_spec["mzis"]],
            "out_phases_rad": [round(p, 6) for p in cl_spec["out_phases"]],
        },
    }

    out_path = os.path.join(BASE_DIR, "circuit_8x8_results.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    return out


if __name__ == "__main__":
    res = run_all()
    print(f"Wrote exp04/circuit_8x8_results.json in {res['elapsed_s']}s")
    print("  Ideal controls:", res["ideal_controls"])
    print("  5-Corner x 60nm Bake-Off (TLG-MMI 3D-cons +0.03dB):")
    for k, s in res["bakeoff_summary"].items():
        print(
            f"    {k:24s}: 1550={s['nom_1550_fid_proj']:.5f} | 60nm={s['nom_60nm_min_fid_proj']:.5f} "
            f"| 5c@1550={s['all_5corner_1550_min_fid_proj']:.5f} | 5c*60nm={s['all_5corner_60nm_min_fid_proj']:.5f} "
            f"(gauge {s['all_5corner_60nm_min_fid_gauge']:.5f}) | IL={s['nom_1550_IL_dB']:.3f}dB | imb={s['worst_channel_imbalance_dB']:.3f}dB"
        )
    print("  Crossing sweep (B8_MZI_R180 @ 1550nm):")
    for xm, d in res["crossing_model_sweep"].items():
        print(
            f"    {xm:18s}: fid={d['B8_MZI_R180_1550_fid_proj']:.5f} (60nm min {d['B8_MZI_R180_60nm_min_fid_proj']:.5f}) "
            f"IL={d['B8_MZI_R180_1550_IL_dB']:.3f}dB imb={d['B8_MZI_R180_1550_imb_dB']:.3f}dB"
        )
    print("  400-draw MC Yield (1550nm, MPW14 +-15nm h / +-20nm w / 0.025rad):")
    for k, m in res["monte_carlo_400"].items():
        print(
            f"    {k:24s}: mean={m['mean_fid_proj']:.5f} p05={m['p05_fid_proj']:.5f} "
            f"Y>=0.99={m['yield_ge_0p99_pct']:5.1f}% Y>=0.98={m['yield_ge_0p98_pct']:5.1f}%"
        )
    print("  Thermal crosstalk (MPW14 2um heater vs Si-undercut):")
    for sk in ("sin300_mpw14_rec_2um", "sin300_custom_si_undercut_15um"):
        print(f"   [{sk}]")
        for pk in ("pitch_30um", "pitch_60um", "pitch_150um"):
            t = res["thermal_crosstalk_8x8"][sk][pk]
            print(
                f"    {pk:11s}: OL fid DFT(BF={t['dft8_butterfly_open_loop_fid_proj']:.4f}, CL={t['dft8_clements_open_loop_fid_proj']:.4f}) "
                f"Haar20(CL={t['haar20_clements_mean_open_loop_fid_proj']:.4f}, p05={t['haar20_clements_p05_open_loop_fid_proj']:.4f}) | "
                f"Precomp P: DFT(BF={t['dft8_butterfly_precomp_power_W']:.2f}W +{t['dft8_butterfly_precomp_overhead_pct']:.1f}%, "
                f"CL={t['dft8_clements_precomp_power_W']:.2f}W +{t['dft8_clements_precomp_overhead_pct']:.1f}%) "
                f"Haar20(CL={t['haar20_clements_mean_precomp_power_W']:.2f}W +{t['haar20_clements_precomp_overhead_pct']:.1f}%)"
            )
