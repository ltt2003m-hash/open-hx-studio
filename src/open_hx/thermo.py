"""Deterministic thermo-hydraulic heat-exchanger solver.

Includes:
- Counterflow, parallel-flow, and crossflow LMTD with symmetric continuous Bowman F-factor & Second-Law traps
- epsilon-NTU across counterflow, parallel, crossflow (unmixed/mixed), and isothermal condensation
- Psychrometric moist-air wet-coil enthalpy method (Buck 1981 + ASHRAE / GB/T 14294) strictly obeying First & Second Laws
- IAPWS-IF97 Region 4 saturated steam pressure-temperature interlock & latent heat
- Tube-side Petukhov/Gnielinski Nu (smooth transitional interpolation) + Idelchik U-bend loss + velocity erosion bounds
- Air-side Briggs-Young (1963) + Robinson-Briggs (1966) + Schmidt (1949) finned-bank solver
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

_IF97_N = (
    0.11670521452767e4,
    -0.72421316703206e6,
    -0.17073846940092e2,
    0.12020824702470e5,
    -0.32325550322333e7,
    0.14915108613530e2,
    -0.48232657361591e4,
    0.40511340542057e6,
    -0.23855557567849e0,
    0.65017534844798e3,
)

_THERMAL_CONDUCTIVITY_W_MK: Dict[str, float] = {
    "copper": 390.0,
    "tp2": 390.0,
    "304": 16.2,
    "ss304": 16.2,
    "316l": 16.3,
    "ss316l": 16.3,
    "20#": 50.0,
    "carbon_steel_20": 50.0,
    "09crcusb": 46.0,
    "nd": 46.0,
    "aluminum": 205.0,
}

_TUBE_VELOCITY_LIMITS_M_S: Dict[str, tuple[float, float]] = {
    "copper": (0.6, 1.8),
    "tp2": (0.6, 1.8),
    "304": (0.8, 3.0),
    "ss304": (0.8, 3.0),
    "316l": (0.8, 3.5),
    "ss316l": (0.8, 3.5),
    "20#": (0.8, 2.8),
    "carbon_steel_20": (0.8, 2.8),
    "09crcusb": (0.8, 2.8),
    "nd": (0.8, 2.8),
}

_FIN_BOND_CONTACT_MODEL: Dict[str, tuple[float, float]] = {
    "hf_welded": (0.0, 450.0),
    "brazed": (0.0, 400.0),
    "bimetallic_extruded": (2.0e-5, 280.0),
    "g_embedded": (3.5e-5, 350.0),
    "plate_collar": (5.5e-5, 160.0),
    "tension_wound": (9.0e-5, 120.0),
}


def _require_finite(val: Any, name: str) -> float:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"{name} must be a finite real number.")
    f = float(val)
    if not math.isfinite(f):
        raise ValueError(f"{name} must be finite (got {val!r}).")
    return f


def _require_pos_float(val: Any, name: str) -> float:
    f = _require_finite(val, name)
    if f <= 0.0:
        raise ValueError(f"{name} must be > 0 (got {val!r}).")
    return f


def _require_pos_int(val: Any, name: str, min_val: int = 1) -> int:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"{name} must be an integer >= {min_val}.")
    f = float(val)
    if not math.isfinite(f) or int(f) != f or int(f) < min_val:
        raise ValueError(f"{name} must be an integer >= {min_val} (got {val!r}).")
    return int(f)


def if97_psat_mpa(temp_c: float) -> float:
    """IAPWS-IF97 Region 4 saturation pressure (MPa abs) for 0.01 <= T <= 373.946 C."""
    t_c = _require_finite(temp_c, "temp_c")
    if t_c < 0.01 or t_c > 373.946:
        raise ValueError("temp_c must be within [0.01, 373.946] C for IAPWS-IF97 Region 4.")
    t_k = t_c + 273.15
    n = _IF97_N
    theta = t_k + n[8] / (t_k - n[9])
    a = theta * theta + n[0] * theta + n[1]
    b = n[2] * theta * theta + n[3] * theta + n[4]
    c = n[5] * theta * theta + n[6] * theta + n[7]
    disc = b * b - 4.0 * a * c
    if disc < 0.0:
        raise ValueError("IAPWS-IF97 discriminant became negative.")
    return ((2.0 * c) / (-b + math.sqrt(disc))) ** 4


def if97_tsat_c(p_abs_mpa: float) -> float:
    """IAPWS-IF97 Region 4 saturation temperature (C) for 0.000611657 <= P <= 22.064 MPa."""
    p = _require_finite(p_abs_mpa, "p_abs_mpa")
    if p < 0.000611657 or p > 22.064:
        raise ValueError("p_abs_mpa must be within [0.000611657, 22.064] MPa for IAPWS-IF97 Region 4.")
    n = _IF97_N
    beta = p ** 0.25
    e = beta * beta + n[2] * beta + n[5]
    f = n[0] * beta * beta + n[3] * beta + n[6]
    g = n[1] * beta * beta + n[4] * beta + n[7]
    d = (2.0 * g) / (-f - math.sqrt(f * f - 4.0 * e * g))
    t_k = 0.5 * (n[9] + d - math.sqrt((n[9] + d) ** 2 - 4.0 * (n[8] + n[9] * d)))
    return t_k - 273.15


def if97_hfg_kj_kg(temp_c: float) -> float:
    """Saturated steam enthalpy of vaporization h_fg (kJ/kg) from 0.01 C to 350 C."""
    t_c = _require_finite(temp_c, "temp_c")
    if t_c < 0.01 or t_c > 350.0:
        raise ValueError("temp_c must be within [0.01, 350.0] C for h_fg correlation.")
    t_crit_k = 647.096
    t_k = t_c + 273.15
    tr_term = max(1e-6, (t_crit_k - t_k) / (t_crit_k - 373.15))
    return 2256.4 * (tr_term ** 0.378)


def _saturated_vapor_density(p_abs_mpa: float, t_sat_c: float) -> float:
    t_k = t_sat_c + 273.15
    z_fac = max(0.70, 1.0 - 0.022 * p_abs_mpa)
    return (p_abs_mpa * 1e6) / (z_fac * 461.52 * t_k)


def steam_properties_from_gauge(p_gauge_mpa: float, p_atm_mpa: float = 0.101325) -> Dict[str, float]:
    """Compute saturated steam T_sat, P_abs, h_fg, and vapor density from gauge pressure."""
    pg = _require_finite(p_gauge_mpa, "p_gauge_mpa")
    patm = _require_pos_float(p_atm_mpa, "p_atm_mpa")
    p_abs = pg + patm
    if p_abs < 0.001 or p_abs > 22.0:
        raise ValueError("Absolute steam pressure must be within [0.001, 22.0] MPa.")
    t_sat = if97_tsat_c(p_abs)
    h_fg = if97_hfg_kj_kg(t_sat)
    rho_v = _saturated_vapor_density(p_abs, t_sat)
    return {
        "p_gauge_mpa": round(pg, 6),
        "p_abs_mpa": round(p_abs, 6),
        "t_sat_c": round(t_sat, 3),
        "h_fg_kj_kg": round(h_fg, 2),
        "rho_vapor_kg_m3": round(rho_v, 4),
    }


def _bowman_f_crossflow_both_unmixed(p: float, r: float) -> float:
    """Symmetric, continuous Bowman F-factor for 1-pass crossflow (both fluids unmixed) via exact NTU inversion."""
    if p <= 1e-9 or r <= 1e-9:
        return 1.0
    # Canonicalize to (eps, cr) so F(P, R) == F(R*P, 1/R) identically
    if r <= 1.0:
        eps = p
        cr = r
    else:
        eps = r * p
        cr = 1.0 / r
    if eps <= 1e-9:
        return 1.0
    if eps >= 0.9995:
        return 0.50

    if abs(1.0 - cr) < 1e-7:
        ntu_cf = eps / (1.0 - eps)
    else:
        ntu_cf = math.log((1.0 - eps * cr) / (1.0 - eps)) / (1.0 - cr)
    if ntu_cf <= 1e-12:
        return 1.0

    # Invert crossflow_unmixed effectiveness(ntu, cr) = eps via monotonic bisection
    lo = ntu_cf
    hi = max(ntu_cf * 2.0, 1.0)
    while calc_epsilon_ntu(hi, cr, "crossflow_unmixed") < eps and hi < 500.0:
        hi *= 2.0
    if calc_epsilon_ntu(hi, cr, "crossflow_unmixed") < eps:
        return max(0.50, min(1.0, ntu_cf / hi))

    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if calc_epsilon_ntu(mid, cr, "crossflow_unmixed") < eps:
            lo = mid
        else:
            hi = mid
    ntu_xf = 0.5 * (lo + hi)
    return max(0.50, min(1.0, ntu_cf / max(ntu_cf, ntu_xf)))


def calc_lmtd(
    t_hot_in: float,
    t_hot_out: float,
    t_cold_in: float,
    t_cold_out: float,
    flow_arrangement: str = "counterflow",
) -> Dict[str, Any]:
    """Compute LMTD, symmetric Bowman F-factor, effective delta-T, and Second-Law feasibility check."""
    thi = _require_finite(t_hot_in, "t_hot_in")
    tho = _require_finite(t_hot_out, "t_hot_out")
    tci = _require_finite(t_cold_in, "t_cold_in")
    tco = _require_finite(t_cold_out, "t_cold_out")
    if not isinstance(flow_arrangement, str):
        raise ValueError("flow_arrangement must be a string.")
    arr = flow_arrangement.strip().lower()

    if tho > thi + 1e-9:
        raise ValueError(f"Unphysical hot stream: t_hot_out ({tho:.2f} C) > t_hot_in ({thi:.2f} C).")
    if tco < tci - 1e-9:
        raise ValueError(f"Unphysical cold stream: t_cold_out ({tco:.2f} C) < t_cold_in ({tci:.2f} C).")

    if arr == "parallelflow":
        dt1 = thi - tci
        dt2 = tho - tco
    else:
        dt1 = thi - tco
        dt2 = tho - tci

    if dt1 <= 0.0 or dt2 <= 0.0:
        raise ValueError(
            f"Second-Law temperature cross detected ({arr}): dt1={dt1:.2f} K, dt2={dt2:.2f} K must both be > 0."
        )

    if abs(dt1 - dt2) < 1e-9:
        lmtd_cf = float(dt1)
    else:
        lmtd_cf = (dt1 - dt2) / math.log(dt1 / dt2)

    f_factor = 1.0
    if arr in ("crossflow", "crossflow_unmixed"):
        denom = thi - tci
        p_eff = (tco - tci) / denom if denom > 1e-9 else 0.0
        r_cap = (thi - tho) / (tco - tci) if abs(tco - tci) > 1e-9 else 0.0
        f_factor = _bowman_f_crossflow_both_unmixed(p_eff, r_cap)
    elif arr not in ("counterflow", "parallelflow", "cross_counterflow"):
        raise ValueError(f"Unsupported flow_arrangement: {flow_arrangement!r}")

    effective_dt = lmtd_cf * f_factor
    return {
        "flow_arrangement": arr,
        "dt1_c": round(dt1, 4),
        "dt2_c": round(dt2, 4),
        "lmtd_c": round(lmtd_cf, 4),
        "bowman_f_factor": round(f_factor, 4),
        "effective_mtd_c": round(effective_dt, 4),
    }


def calc_epsilon_ntu(
    ntu: float,
    c_ratio: float,
    flow_arrangement: str = "counterflow",
    rows: int = 4,
) -> float:
    """Compute heat exchanger effectiveness epsilon for given NTU and Cr = C_min / C_max."""
    ntu_v = _require_finite(ntu, "ntu")
    cr = _require_finite(c_ratio, "c_ratio")
    rows_i = _require_pos_int(rows, "rows", min_val=1)
    if ntu_v < 0.0:
        raise ValueError("ntu must be >= 0.")
    if cr < 0.0 or cr > 1.0:
        raise ValueError("c_ratio must be within [0, 1].")
    if ntu_v == 0.0:
        return 0.0

    arr = flow_arrangement.strip().lower()
    if cr < 1e-6 or arr == "isothermal_condensing":
        return 1.0 - math.exp(-ntu_v)

    if arr == "parallelflow":
        return (1.0 - math.exp(-ntu_v * (1.0 + cr))) / (1.0 + cr)

    if arr in ("crossflow", "crossflow_unmixed"):
        return 1.0 - math.exp((ntu_v ** 0.22 / cr) * (math.exp(-cr * (ntu_v ** 0.78)) - 1.0))

    if arr == "crossflow_mixed_unmixed":
        return (1.0 / cr) * (1.0 - math.exp(-cr * (1.0 - math.exp(-ntu_v))))

    if arr in ("counterflow", "cross_counterflow"):
        if abs(1.0 - cr) < 1e-5:
            eff_cf = ntu_v / (1.0 + ntu_v)
        else:
            eff_cf = (1.0 - math.exp(-ntu_v * (1.0 - cr))) / (1.0 - cr * math.exp(-ntu_v * (1.0 - cr)))
        if arr == "cross_counterflow":
            if rows_i == 1:
                return (1.0 / cr) * (1.0 - math.exp(-cr * (1.0 - math.exp(-ntu_v))))
            if rows_i == 2:
                return eff_cf * 0.945
            if rows_i == 3:
                return eff_cf * 0.980
        return eff_cf

    raise ValueError(f"Unsupported flow_arrangement: {flow_arrangement!r}")


def _buck_sat_vapor_pressure_kpa(temp_c: float) -> float:
    t = _require_finite(temp_c, "temp_c")
    return 0.61121 * math.exp((18.678 - t / 234.5) * (t / (257.14 + t)))


def _sat_humidity_ratio(temp_c: float, p_kpa: float, rh_frac: float = 1.0) -> float:
    pws = _buck_sat_vapor_pressure_kpa(temp_c)
    pw = min(p_kpa * 0.95, rh_frac * pws)
    return 0.621945 * pw / max(1e-6, p_kpa - pw)


def _moist_air_enthalpy_kj_kg(temp_c: float, w: float) -> float:
    return 1.006 * temp_c + w * (2501.0 + 1.86 * temp_c)


def _dew_point_from_pw_kpa(pw_kpa: float) -> float:
    if pw_kpa <= 1e-9:
        return -60.0
    ln_r = math.log(pw_kpa / 0.61121)
    denom = 17.625 - ln_r
    if denom <= 0.5:
        raise ValueError("Water vapor partial pressure exceeds dew-point correlation validity bound.")
    return (243.04 * ln_r) / denom


def calc_wet_coil_psychrometrics(
    airflow_m3_h: float,
    t_air_in_c: float,
    rh_in_pct: float,
    t_air_out_c: float,
    rh_out_pct: float = 95.0,
    pressure_kpa: float = 101.325,
    finned_height_mm: Optional[float] = None,
    finned_length_mm: Optional[float] = None,
) -> Dict[str, Any]:
    """Compute sensible, latent, and total wet-coil cooling duty + condensate rate."""
    v_m3h = _require_pos_float(airflow_m3_h, "airflow_m3_h")
    tin = _require_finite(t_air_in_c, "t_air_in_c")
    tout = _require_finite(t_air_out_c, "t_air_out_c")
    rh_in = _require_finite(rh_in_pct, "rh_in_pct")
    rh_out = _require_finite(rh_out_pct, "rh_out_pct")
    p_kpa = _require_finite(pressure_kpa, "pressure_kpa")

    if p_kpa <= 20.0:
        raise ValueError("pressure_kpa must be > 20 kPa.")
    if not (0.0 < rh_in <= 100.0) or not (0.0 < rh_out <= 100.0):
        raise ValueError("Relative humidity must be within (0, 100].")
    if tout >= tin:
        raise ValueError("Wet cooling coil requires t_air_out_c < t_air_in_c.")

    pws_in = _buck_sat_vapor_pressure_kpa(tin)
    pw_in = (rh_in / 100.0) * pws_in
    if pw_in >= p_kpa * 0.95:
        raise ValueError("Vapor partial pressure approaches or exceeds total pressure.")
    w_in = 0.621945 * pw_in / (p_kpa - pw_in)
    t_dp_in = _dew_point_from_pw_kpa(pw_in)

    is_condensing = tout < t_dp_in
    if is_condensing:
        pws_out = _buck_sat_vapor_pressure_kpa(tout)
        pw_out = min(pw_in, (rh_out / 100.0) * pws_out)
        w_out = min(w_in, 0.621945 * pw_out / (p_kpa - pw_out))
    else:
        w_out = w_in

    v_spec_in = 0.287042 * (tin + 273.15) * (1.0 + 1.607858 * w_in) / p_kpa
    m_da_kg_s = (v_m3h / 3600.0) / v_spec_in

    h_in = _moist_air_enthalpy_kj_kg(tin, w_in)
    h_out = _moist_air_enthalpy_kj_kg(tout, w_out)
    h_out_sensible = _moist_air_enthalpy_kj_kg(tout, w_in)

    q_total_kw = max(0.0, m_da_kg_s * (h_in - h_out))
    q_sensible_kw = max(0.0, m_da_kg_s * (h_in - h_out_sensible))
    q_latent_kw = max(0.0, q_total_kw - q_sensible_kw)
    shr = max(0.0, min(1.0, q_sensible_kw / q_total_kw)) if q_total_kw > 0.0 else 1.0
    xi_factor = q_total_kw / q_sensible_kw if q_sensible_kw > 0.0 else 1.0
    condensate_kg_h = max(0.0, m_da_kg_s * (w_in - w_out) * 3600.0)

    carryover_alert: Optional[str] = None
    if finned_height_mm is not None and finned_length_mm is not None:
        fh_v = _require_pos_float(finned_height_mm, "finned_height_mm")
        fl_v = _require_pos_float(finned_length_mm, "finned_length_mm")
        face_vel = (v_m3h / 3600.0) / ((fh_v / 1000.0) * (fl_v / 1000.0))
        if is_condensing and face_vel > 2.6:
            carryover_alert = (
                f"Condensate blow-off risk: face velocity {face_vel:.2f} m/s exceeds 2.6 m/s wet-coil limit."
            )

    return {
        "dry_air_mass_flow_kg_s": round(m_da_kg_s, 4),
        "inlet_dew_point_c": round(t_dp_in, 2),
        "is_condensing": is_condensing,
        "humidity_ratio_in_g_kg": round(w_in * 1000.0, 2),
        "humidity_ratio_out_g_kg": round(w_out * 1000.0, 2),
        "enthalpy_in_kj_kg": round(h_in, 2),
        "enthalpy_out_kj_kg": round(h_out, 2),
        "sensible_duty_kw": round(q_sensible_kw, 3),
        "latent_duty_kw": round(q_latent_kw, 3),
        "total_wet_duty_kw": round(q_total_kw, 3),
        "sensible_heat_ratio_shr": round(shr, 3),
        "dehumidification_multiplier_xi": round(xi_factor, 3),
        "condensate_kg_h": round(condensate_kg_h, 2),
        "carryover_alert": carryover_alert,
    }


def _liquid_properties(temp_c: float, glycol_wt_pct: float = 0.0) -> Dict[str, float]:
    t = max(-35.0, min(140.0, _require_finite(temp_c, "liquid_mean_temp_c")))
    g_raw = _require_finite(glycol_wt_pct, "glycol_wt_pct")
    if g_raw < 0.0 or g_raw > 60.0:
        raise ValueError("glycol_wt_pct must be within [0, 60].")
    g = g_raw / 100.0
    rho_w = 1000.0 - 0.0178 * ((t - 4.0) ** 1.7) if t >= 4.0 else 999.8
    rho = rho_w * (1.0 - g) + (1113.0 - 0.72 * t) * g
    cp = 4.184 * (1.0 - 0.42 * g) + 0.0005 * t
    mu_w = 0.00179 / (1.0 + 0.03368 * t + 0.000221 * t * t)
    mu = mu_w * math.exp(g * (3.1 - 0.018 * min(80.0, t)))
    k_w = 0.569 + 0.0018 * t - 6.5e-6 * t * t
    k = k_w * (1.0 - 0.52 * g)
    pr = (mu * cp * 1000.0) / k
    freezing_c = -0.35 * (g * 100.0) - 0.0085 * ((g * 100.0) ** 2) if g > 0.0 else 0.0
    return {
        "rho_kg_m3": rho,
        "cp_kj_kg_k": cp,
        "mu_pa_s": mu,
        "k_w_mk": k,
        "prandtl": pr,
        "freezing_point_c": round(freezing_c, 1),
    }


def calc_tubeside_gnielinski(
    *,
    finned_length_mm: float,
    finned_height_mm: float,
    rows: int,
    tube_pitch_mm: float,
    tube_od_mm: float,
    tube_wall_mm: float,
    tube_material: str,
    liquid_flow_m3_h: float,
    liquid_mean_temp_c: float = 45.0,
    glycol_wt_pct: float = 0.0,
    circuits: Optional[int] = None,
    max_water_dp_kpa: float = 50.0,
) -> Dict[str, Any]:
    """Gnielinski (1976) tube-side HTC (smooth transition), Petukhov friction, Idelchik bends, and erosion alert."""
    if not isinstance(tube_material, str):
        raise ValueError("tube_material must be a string.")
    mat_key = tube_material.strip().lower()
    if mat_key not in _TUBE_VELOCITY_LIMITS_M_S:
        raise ValueError(f"Unsupported tube_material {tube_material!r}.")

    fl = _require_pos_float(finned_length_mm, "finned_length_mm")
    fh = _require_pos_float(finned_height_mm, "finned_height_mm")
    rows_i = _require_pos_int(rows, "rows", min_val=1)
    pt = _require_pos_float(tube_pitch_mm, "tube_pitch_mm")
    od = _require_pos_float(tube_od_mm, "tube_od_mm")
    wt = _require_pos_float(tube_wall_mm, "tube_wall_mm")
    q_m3h = _require_pos_float(liquid_flow_m3_h, "liquid_flow_m3_h")
    max_dp = _require_pos_float(max_water_dp_kpa, "max_water_dp_kpa")

    if pt <= od:
        raise ValueError("tube_pitch_mm must exceed tube_od_mm.")
    if od <= 2.0 * wt:
        raise ValueError("tube_od_mm must exceed 2 * tube_wall_mm.")

    tubes_per_row = max(1, int(math.floor((fh + 1e-6) / pt)))
    total_tubes = tubes_per_row * rows_i
    di_m = (od - 2.0 * wt) / 1000.0
    area_one_tube_m2 = math.pi * (di_m ** 2) / 4.0
    l_pass_m = fl / 1000.0
    props = _liquid_properties(liquid_mean_temp_c, glycol_wt_pct)
    q_m3_s = q_m3h / 3600.0
    v_min, v_max = _TUBE_VELOCITY_LIMITS_M_S[mat_key]
    valid_divisors = [c for c in range(1, total_tubes + 1) if total_tubes % c == 0]

    def _laminar_nu(re_val: float, pass_len_m: float, pr_val: float) -> float:
        gz = (di_m / max(0.2, pass_len_m)) * re_val * pr_val
        return 3.66 + (0.0668 * gz) / (1.0 + 0.04 * (gz ** (2.0 / 3.0)))

    def _turbulent_f_nu(re_val: float, pr_val: float) -> tuple[float, float]:
        f_t = (0.790 * math.log(re_val) - 1.64) ** -2
        nu_t = ((f_t / 8.0) * (re_val - 1000.0) * pr_val) / (
            1.0 + 12.7 * math.sqrt(f_t / 8.0) * ((pr_val ** (2.0 / 3.0)) - 1.0)
        )
        return f_t, nu_t

    def _eval_circuit(nc: int) -> Dict[str, Any]:
        # Use ceiling of total_tubes/nc for longest branch hydraulic path to prevent under-predicting dP
        passes_max = int(math.ceil(total_tubes / nc))
        passes_eff = total_tubes / nc
        vel = q_m3_s / (nc * area_one_tube_m2)
        re_i = props["rho_kg_m3"] * vel * di_m / props["mu_pa_s"]
        pr_i = props["prandtl"]

        if re_i < 2300.0:
            f_darcy = 64.0 / max(10.0, re_i)
            nu_i = _laminar_nu(re_i, passes_eff * l_pass_m, pr_i)
            regime = "LAMINAR_LOW_HTC_RISK"
        elif re_i < 4000.0:
            alpha = (re_i - 2300.0) / 1700.0
            f_lam_2300 = 64.0 / 2300.0
            nu_lam_2300 = _laminar_nu(2300.0, passes_eff * l_pass_m, pr_i)
            f_turb_4000, nu_turb_4000 = _turbulent_f_nu(4000.0, pr_i)
            f_darcy = (1.0 - alpha) * f_lam_2300 + alpha * f_turb_4000
            nu_i = (1.0 - alpha) * nu_lam_2300 + alpha * nu_turb_4000
            regime = "TRANSITIONAL"
        else:
            f_darcy, nu_i = _turbulent_f_nu(re_i, pr_i)
            regime = "TURBULENT_OPTIMAL"

        h_i = nu_i * props["k_w_mk"] / di_m
        n_bends = max(0, passes_max - 1)
        k_total = f_darcy * (passes_max * l_pass_m / di_m) + n_bends * 0.45 + 1.50
        dp_kpa = (k_total * 0.5 * props["rho_kg_m3"] * (vel ** 2)) / 1000.0

        return {
            "circuits": nc,
            "passes_per_circuit": passes_max,
            "tube_velocity_m_s": round(vel, 3),
            "reynolds_inside": round(re_i, 0),
            "nusselt_inside": round(nu_i, 2),
            "flow_regime": regime,
            "darcy_friction_f": round(f_darcy, 4),
            "inside_htc_gnielinski_w_m2k": round(h_i, 1),
            "water_pressure_drop_kpa": round(dp_kpa, 2),
        }

    if circuits is not None:
        nc_req = _require_pos_int(circuits, "circuits", min_val=1)
        if nc_req > total_tubes:
            raise ValueError(f"circuits must be within 1..{total_tubes}.")
        chosen = _eval_circuit(nc_req)
        unbalanced = (total_tubes % nc_req) != 0
    else:
        unbalanced = False
        candidates = [_eval_circuit(c) for c in valid_divisors]

        def _score(item: Dict[str, Any]) -> float:
            v = item["tube_velocity_m_s"]
            dp = item["water_pressure_drop_kpa"]
            pen = abs(v - 1.25)
            if v < v_min:
                pen += (v_min - v) * 25.0 + 10.0
            if v > v_max:
                pen += (v - v_max) * 35.0 + 15.0
            if dp > max_dp:
                pen += (dp - max_dp) * 0.6
            if item["reynolds_inside"] < 2300:
                pen += 12.0
            return pen

        candidates.sort(key=_score)
        chosen = candidates[0]

    alerts: List[str] = []
    if unbalanced:
        alerts.append(
            f"SHOP-FLOOR DFM ERROR: total_tubes ({total_tubes}) not divisible by circuits ({circuits})."
        )
    if chosen["tube_velocity_m_s"] > v_max:
        alerts.append(
            f"EROSION-CORROSION ALERT: Tube velocity {chosen['tube_velocity_m_s']:.2f} m/s exceeds {tube_material} limit ({v_max:.2f} m/s)."
        )
    elif chosen["tube_velocity_m_s"] < v_min:
        alerts.append(
            f"LOW-VELOCITY / FOULING ALERT: Tube velocity {chosen['tube_velocity_m_s']:.2f} m/s is below {v_min:.2f} m/s."
        )
    if chosen["water_pressure_drop_kpa"] > max_dp:
        alerts.append(
            f"HIGH HYDRAULIC LOSS: Tube pressure drop {chosen['water_pressure_drop_kpa']:.1f} kPa > {max_dp:.1f} kPa."
        )

    return {
        "tubes_per_row": tubes_per_row,
        "total_tubes": total_tubes,
        "tube_id_mm": round(di_m * 1000.0, 2),
        "fluid_properties": {
            "glycol_wt_pct": float(glycol_wt_pct),
            "freezing_point_c": props["freezing_point_c"],
            "density_kg_m3": round(props["rho_kg_m3"], 1),
            "cp_kj_kg_k": round(props["cp_kj_kg_k"], 3),
            "prandtl": round(props["prandtl"], 2),
        },
        **chosen,
        "velocity_limits_m_s": [v_min, v_max],
        "valid_balanced_circuit_options": valid_divisors,
        "alerts": alerts,
    }


def _solve_wet_outlet_state(
    h_out: float,
    w_in: float,
    t_low: float,
    t_high: float,
    p_kpa: float,
    rh_out_frac: float = 0.95,
) -> tuple[float, float]:
    """Invert h(T, min(w_in, w_sat(T, rh=95%))) == h_out monotonically on [t_low, t_high]."""

    def _h_at(t_c: float) -> tuple[float, float]:
        w_cap = _sat_humidity_ratio(t_c, p_kpa, rh_out_frac)
        w_eff = min(w_in, w_cap)
        return _moist_air_enthalpy_kj_kg(t_c, w_eff), w_eff

    h_lo, w_lo = _h_at(t_low)
    if h_out <= h_lo:
        return t_low, w_lo
    h_hi, w_hi = _h_at(t_high)
    if h_out >= h_hi:
        return t_high, w_hi

    lo, hi = t_low, t_high
    for _ in range(55):
        mid = 0.5 * (lo + hi)
        h_mid, _ = _h_at(mid)
        if h_mid < h_out:
            lo = mid
        else:
            hi = mid
    t_res = 0.5 * (lo + hi)
    _, w_res = _h_at(t_res)
    return t_res, w_res


def rate_finned_coil(
    *,
    finned_length_mm: float = 1200.0,
    finned_height_mm: float = 800.0,
    rows: int = 4,
    tube_pitch_mm: float = 50.0,
    tube_od_mm: float = 21.3,
    tube_wall_mm: float = 2.0,
    tube_material: str = "304",
    fin_od_mm: float = 43.0,
    fin_pitch_mm: float = 3.2,
    fin_thickness_mm: float = 0.35,
    fin_material: str = "Aluminum",
    fin_bond_method: str = "bimetallic_extruded",
    airflow_m3_h: float = 15000.0,
    t_air_in_c: float = 20.0,
    rh_air_in_pct: float = 55.0,
    tube_fluid: str = "saturated_steam",
    t_tube_in_c: float = 143.6,
    steam_gauge_mpa: Optional[float] = None,
    liquid_flow_m3_h: float = 12.0,
    glycol_wt_pct: float = 0.0,
    circuits: Optional[int] = None,
    flow_arrangement: str = "cross_counterflow",
) -> Dict[str, Any]:
    """Full coupled air-side + tube-side rating for steam, water/glycol heating, or wet/dry cooling."""
    if not isinstance(tube_material, str) or not isinstance(fin_material, str) or not isinstance(fin_bond_method, str):
        raise ValueError("tube_material, fin_material, and fin_bond_method must be strings.")
    t_key = tube_material.strip().lower()
    f_key = fin_material.strip().lower()
    bond_key = fin_bond_method.strip().lower()
    if t_key not in _THERMAL_CONDUCTIVITY_W_MK or f_key not in _THERMAL_CONDUCTIVITY_W_MK:
        raise ValueError(f"Unsupported material key ({tube_material!r}, {fin_material!r}).")
    if bond_key not in _FIN_BOND_CONTACT_MODEL:
        raise ValueError(f"Unsupported fin_bond_method {fin_bond_method!r}.")

    fl = _require_pos_float(finned_length_mm, "finned_length_mm")
    fh = _require_pos_float(finned_height_mm, "finned_height_mm")
    rows_i = _require_pos_int(rows, "rows", min_val=1)
    pt = _require_pos_float(tube_pitch_mm, "tube_pitch_mm")
    od = _require_pos_float(tube_od_mm, "tube_od_mm")
    wt = _require_pos_float(tube_wall_mm, "tube_wall_mm")
    fod = _require_pos_float(fin_od_mm, "fin_od_mm")
    fp = _require_pos_float(fin_pitch_mm, "fin_pitch_mm")
    ft = _require_pos_float(fin_thickness_mm, "fin_thickness_mm")
    v_air = _require_pos_float(airflow_m3_h, "airflow_m3_h")
    t_air = _require_finite(t_air_in_c, "t_air_in_c")
    rh_in = _require_finite(rh_air_in_pct, "rh_air_in_pct")
    if not (0.0 < rh_in <= 100.0):
        raise ValueError("rh_air_in_pct must be within (0, 100].")
    if pt <= od:
        raise ValueError(f"tube_pitch_mm ({pt}) must exceed tube_od_mm ({od}).")
    if od <= 2.0 * wt:
        raise ValueError(f"tube_od_mm ({od}) must exceed 2 * tube_wall_mm ({2.0 * wt}).")
    if fod <= od:
        raise ValueError(f"fin_od_mm ({fod}) must exceed tube_od_mm ({od}).")
    if fp <= ft:
        raise ValueError(f"fin_pitch_mm ({fp}) must exceed fin_thickness_mm ({ft}).")

    flow_arr = flow_arrangement.strip().lower()
    if flow_arr == "crossflow":
        flow_arr = "crossflow_unmixed"
    if flow_arr not in ("counterflow", "cross_counterflow", "crossflow_unmixed", "parallelflow"):
        raise ValueError(f"Unsupported flow_arrangement: {flow_arrangement!r}")

    mode = tube_fluid.strip().lower()
    if mode not in ("saturated_steam", "chilled_water", "hot_water"):
        raise ValueError(f"Unsupported tube_fluid: {tube_fluid!r}")

    steam_props: Optional[Dict[str, float]] = None
    if mode == "saturated_steam":
        if steam_gauge_mpa is not None:
            steam_props = steam_properties_from_gauge(steam_gauge_mpa)
            t_tube_eff = steam_props["t_sat_c"]
        else:
            t_tube_eff = _require_finite(t_tube_in_c, "t_tube_in_c")
            p_abs = if97_psat_mpa(t_tube_eff)
            steam_props = {
                "p_gauge_mpa": round(p_abs - 0.101325, 6),
                "p_abs_mpa": round(p_abs, 6),
                "t_sat_c": round(t_tube_eff, 3),
                "h_fg_kj_kg": round(if97_hfg_kj_kg(t_tube_eff), 2),
                "rho_vapor_kg_m3": round(_saturated_vapor_density(p_abs, t_tube_eff), 4),
            }
        if t_tube_eff <= t_air:
            raise ValueError(f"Saturated steam T_sat ({t_tube_eff:.1f} C) must exceed t_air_in_c ({t_air:.1f} C).")
        inside_htc = 6500.0
        tubeside = {
            "circuits": max(1, int(math.floor((fh + 1e-6) / pt))),
            "passes_per_circuit": rows_i,
            "inside_htc_gnielinski_w_m2k": inside_htc,
            "water_pressure_drop_kpa": 0.0,
            "tube_velocity_m_s": 0.0,
            "alerts": [],
        }
        liq_cp = 0.0
        m_liq_kg_s = 0.0
    else:
        t_tube_eff = _require_finite(t_tube_in_c, "t_tube_in_c")
        if mode == "chilled_water" and t_tube_eff >= t_air:
            raise ValueError(
                f"Chilled-water inlet temp ({t_tube_eff:.1f} C) must be lower than inlet air temp ({t_air:.1f} C)."
            )
        if mode == "hot_water" and t_tube_eff <= t_air:
            raise ValueError(
                f"Hot-water inlet temp ({t_tube_eff:.1f} C) must be higher than inlet air temp ({t_air:.1f} C)."
            )
        q_liq = _require_pos_float(liquid_flow_m3_h, "liquid_flow_m3_h")
        tubeside = calc_tubeside_gnielinski(
            finned_length_mm=fl,
            finned_height_mm=fh,
            rows=rows_i,
            tube_pitch_mm=pt,
            tube_od_mm=od,
            tube_wall_mm=wt,
            tube_material=tube_material,
            liquid_flow_m3_h=q_liq,
            liquid_mean_temp_c=t_tube_eff + (2.5 if t_tube_eff < t_air else -5.0),
            glycol_wt_pct=glycol_wt_pct,
            circuits=circuits,
        )
        inside_htc = float(tubeside["inside_htc_gnielinski_w_m2k"])
        liq_cp = float(tubeside["fluid_properties"]["cp_kj_kg_k"])
        m_liq_kg_s = (q_liq / 3600.0) * float(tubeside["fluid_properties"]["density_kg_m3"])

    # Moist air inlet properties with strict saturation/partial-pressure bound
    p_kpa = 101.325
    pws_in = _buck_sat_vapor_pressure_kpa(t_air)
    pw_in = (rh_in / 100.0) * pws_in
    if pw_in >= p_kpa * 0.95:
        raise ValueError(
            f"Inlet moist-air vapor partial pressure ({pw_in:.2f} kPa at {t_air:.1f} C, {rh_in:.0f}% RH) approaches/exceeds atmospheric pressure ({p_kpa} kPa)."
        )
    w_in = 0.621945 * pw_in / (p_kpa - pw_in)
    t_dp_in = _dew_point_from_pw_kpa(pw_in)
    v_spec_in = 0.287042 * (t_air + 273.15) * (1.0 + 1.607858 * w_in) / p_kpa
    m_da_kg_s = (v_air / 3600.0) / v_spec_in
    c_air_kw_k = m_da_kg_s * (1.006 + 1.86 * w_in)

    # Air-side Briggs & Young + Robinson & Briggs + Schmidt
    l_m = fl / 1000.0
    h_m = fh / 1000.0
    pt_m = pt / 1000.0
    pl_m = pt_m * 0.8660254
    do_m = od / 1000.0
    di_m = (od - 2.0 * wt) / 1000.0
    df_m = fod / 1000.0
    pf_m = fp / 1000.0
    tf_m = ft / 1000.0
    hf_m = (df_m - do_m) / 2.0
    sf_m = pf_m - tf_m

    tubes_per_row = max(1, int(math.floor((fh + 1e-6) / pt)))
    total_tubes = tubes_per_row * rows_i

    fins_per_m = 1.0 / pf_m
    fin_ring_area = math.pi * (df_m * df_m - do_m * do_m) / 4.0
    fin_area_per_m = fins_per_m * (2.0 * fin_ring_area + math.pi * df_m * tf_m)
    bare_exposed_per_m = max(0.0, 1.0 - fins_per_m * tf_m) * (math.pi * do_m)
    total_per_m = bare_exposed_per_m + fin_area_per_m
    ext_area_m2 = total_tubes * l_m * total_per_m
    finning_ratio = total_per_m / (math.pi * do_m)

    air_mean_c = 0.7 * t_air + 0.3 * t_tube_eff
    t_k = air_mean_c + 273.15
    rho_air = 101325.0 / (287.058 * t_k)
    mu_air = 1.716e-5 * ((t_k / 273.15) ** 1.5) * (273.15 + 110.4) / (t_k + 110.4)
    k_air = 0.0241 * ((t_k / 273.15) ** 0.82)
    pr_air = 0.71

    face_area_m2 = l_m * h_m
    u_face = (v_air / 3600.0) / face_area_m2
    eff_fin_span_m = max(0.0, min(df_m, pt_m) - do_m)
    sigma = max(0.12, 1.0 - (do_m / pt_m) - (eff_fin_span_m / pt_m) * (tf_m / pf_m))
    u_max = u_face / sigma
    re_d = max(100.0, rho_air * u_max * do_m / mu_air)

    nu_a = (
        0.134
        * (re_d ** 0.681)
        * (pr_air ** (1.0 / 3.0))
        * ((sf_m / hf_m) ** 0.200)
        * ((sf_m / tf_m) ** 0.1134)
    )
    h_air = nu_a * k_air / do_m

    k_fin = _THERMAL_CONDUCTIVITY_W_MK[f_key]
    m_fin = math.sqrt(max(1e-9, (2.0 * h_air) / (k_fin * tf_m)))
    ro_m = do_m / 2.0
    rf_m = df_m / 2.0
    phi = (rf_m / ro_m - 1.0) * (1.0 + 0.35 * math.log(rf_m / ro_m))
    m_ro_phi = m_fin * ro_m * phi
    eta_fin = math.tanh(m_ro_phi) / m_ro_phi if m_ro_phi > 1e-6 else 1.0
    eta_overall = 1.0 - (fin_area_per_m / total_per_m) * (1.0 - eta_fin)

    rc_base, t_limit = _FIN_BOND_CONTACT_MODEL[bond_key]
    op_temp = max(t_tube_eff, t_air)
    rc_eff = rc_base
    alerts = list(tubeside.get("alerts", []))
    if fod >= pt:
        alerts.append(
            f"FIN INTERFERENCE WARNING: Fin OD ({fod:.1f} mm) >= Tube Pitch ({pt:.1f} mm); increase tube pitch or reduce fin height."
        )
    if op_temp > t_limit and rc_base > 0.0:
        rc_eff = rc_base * (1.0 + 0.045 * (op_temp - t_limit))
        alerts.append(
            f"FIN-BOND THERMAL LIMIT: Operating temp {op_temp:.1f} C exceeds {bond_key} limit ({t_limit:.0f} C)."
        )

    k_tube = _THERMAL_CONDUCTIVITY_W_MK[t_key]
    r_wall = (do_m * math.log(do_m / di_m)) / (2.0 * k_tube)
    r_inside = (do_m / di_m) * (0.9e-4 + 1.0 / max(50.0, inside_htc))
    inv_uo = (1.0 / (eta_overall * h_air)) + 1.8e-4 + finning_ratio * (rc_eff + r_wall + r_inside)
    u_overall = 1.0 / inv_uo
    ua_kw_k = (u_overall * ext_area_m2) / 1000.0

    p_diag_m = math.hypot(pt_m / 2.0, pl_m)
    two_f_rb = 18.93 * (re_d ** -0.316) * ((pt_m / do_m) ** -0.927) * ((pt_m / p_diag_m) ** 0.515)
    dp_air_pa = rows_i * two_f_rb * rho_air * (u_max ** 2)

    is_cooling = t_tube_eff < t_air
    is_wet_coil = is_cooling and (t_tube_eff < t_dp_in - 0.5) and mode != "saturated_steam"

    if mode == "saturated_steam":
        eff = 1.0 - math.exp(-ua_kw_k / c_air_kw_k)
        q_total_kw = eff * c_air_kw_k * (t_tube_eff - t_air)
        q_sensible_kw = q_total_kw
        q_latent_kw = 0.0
        t_air_out = t_air + q_total_kw / c_air_kw_k
        t_tube_out = t_tube_eff
        h_fg = steam_props["h_fg_kj_kg"]
        steam_cond_kg_h = (q_total_kw * 3600.0) / h_fg
        air_cond_kg_h = 0.0
        regime = "SATURATED_STEAM_HEATING"
    else:
        c_liq_kw_k = m_liq_kg_s * liq_cp
        c_min = min(c_air_kw_k, c_liq_kw_k)
        c_max = max(c_air_kw_k, c_liq_kw_k)
        eff = calc_epsilon_ntu(ua_kw_k / c_min, c_min / c_max, flow_arr, rows=rows_i)
        if not is_wet_coil:
            q_total_kw = eff * c_min * abs(t_air - t_tube_eff)
            q_sensible_kw = q_total_kw
            q_latent_kw = 0.0
            t_air_out = t_air - (q_total_kw / c_air_kw_k) if is_cooling else t_air + (q_total_kw / c_air_kw_k)
            t_tube_out = t_tube_eff + (q_total_kw / c_liq_kw_k) if is_cooling else t_tube_eff - (q_total_kw / c_liq_kw_k)
            air_cond_kg_h = 0.0
            regime = "DRY_COOLING" if is_cooling else "DRY_HEATING"
        else:
            # Thermodynamically rigorous wet-coil enthalpy-potential iteration (ASHRAE / Threlkeld)
            h_in = _moist_air_enthalpy_kj_kg(t_air, w_in)
            w_t_sat = _sat_humidity_ratio(t_tube_eff, p_kpa, 1.0)
            h_sat_t = _moist_air_enthalpy_kj_kg(t_tube_eff, w_t_sat)
            q_max_air = max(0.0, m_da_kg_s * (h_in - h_sat_t))
            q_max_liq = max(0.0, c_liq_kw_k * (t_air - t_tube_eff))

            t_s = 0.5 * (t_tube_eff + min(t_air, t_dp_in))
            eff_h = eff
            q_total_kw = 0.0
            t_air_out = t_air
            w_out = w_in
            for _ in range(8):
                w_s_sat = _sat_humidity_ratio(t_s, p_kpa, 1.0)
                h_sat_s = _moist_air_enthalpy_kj_kg(t_s, w_s_sat)
                dt_s = max(0.5, t_s - t_tube_eff)
                c_sat = max(1.006, (h_sat_s - h_sat_t) / dt_s)
                c_air_eff = m_da_kg_s * c_sat
                c_min_w = min(c_air_eff, c_liq_kw_k)
                c_max_w = max(c_air_eff, c_liq_kw_k)
                # Overall enthalpy-side UA scales with c_sat / cp_air on air film while water film stays fixed
                r_air_wet = (1.0 / (eta_overall * h_air)) * (1.006 / c_sat)
                u_wet = 1.0 / (r_air_wet + 1.8e-4 + finning_ratio * (rc_eff + r_wall + r_inside))
                ua_wet_kw_k = (u_wet * ext_area_m2) / 1000.0
                ntu_w = ua_wet_kw_k / c_min_w
                eff_h = calc_epsilon_ntu(ntu_w, c_min_w / c_max_w, flow_arr, rows=rows_i)

                # Potential bounded strictly by both air enthalpy capacity and liquid sensible capacity
                q_potential = min(q_max_air, q_max_liq)
                q_cand = eff_h * (c_min_w / c_air_eff) * q_max_air
                if flow_arr == "parallelflow":
                    # Parallel-flow outlet equilibrium cap: t_air_out > t_tube_out
                    q_par_cap = 0.995 * (c_air_eff * c_liq_kw_k / (c_air_eff + c_liq_kw_k)) * (t_air - t_tube_eff)
                    q_total_kw = max(0.0, min(q_cand, q_potential * 0.995, q_par_cap))
                else:
                    q_total_kw = max(0.0, min(q_cand, q_potential * 0.995))

                h_out = h_in - q_total_kw / m_da_kg_s
                t_air_out, w_out = _solve_wet_outlet_state(h_out, w_in, t_tube_eff + 0.05, t_air, p_kpa, 0.95)
                t_tube_out_tmp = t_tube_eff + q_total_kw / c_liq_kw_k
                # Enforce strict parallelflow Second-Law outlet ordering if needed
                if flow_arr == "parallelflow" and t_tube_out_tmp >= t_air_out - 0.05:
                    # Bisect q_total_kw down until t_air_out - t_tube_out >= 0.1 C
                    q_lo, q_hi = 0.0, q_total_kw
                    for _b in range(30):
                        qm = 0.5 * (q_lo + q_hi)
                        ta_m, _ = _solve_wet_outlet_state(h_in - qm / m_da_kg_s, w_in, t_tube_eff + 0.05, t_air, p_kpa, 0.95)
                        tw_m = t_tube_eff + qm / c_liq_kw_k
                        if ta_m - tw_m > 0.15:
                            q_lo = qm
                        else:
                            q_hi = qm
                    q_total_kw = q_lo
                    h_out = h_in - q_total_kw / m_da_kg_s
                    t_air_out, w_out = _solve_wet_outlet_state(h_out, w_in, t_tube_eff + 0.05, t_air, p_kpa, 0.95)
                t_s = max(t_tube_eff + 0.5, 0.5 * (t_tube_eff + t_air_out))

            eff = eff_h
            q_sensible_kw = min(q_total_kw, max(0.0, m_da_kg_s * (1.006 + 1.86 * w_in) * (t_air - t_air_out)))
            q_latent_kw = max(0.0, q_total_kw - q_sensible_kw)
            t_tube_out = t_tube_eff + q_total_kw / c_liq_kw_k
            air_cond_kg_h = max(0.0, m_da_kg_s * (w_in - w_out) * 3600.0)
            dp_air_pa *= 1.18  # McQuiston wet-surface film air-side pressure drop multiplier
            if u_face > 2.6:
                alerts.append(f"CARRYOVER RISK: Wet-coil face velocity {u_face:.2f} m/s > 2.6 m/s.")
            regime = "WET_DEHUMIDIFYING_COIL"
        steam_cond_kg_h = 0.0

    shr = max(0.0, min(1.0, q_sensible_kw / q_total_kw)) if q_total_kw > 0.0 else 1.0

    return {
        "surface_regime": regime,
        "flow_arrangement": flow_arr,
        "tubes_per_row": tubes_per_row,
        "total_tubes": total_tubes,
        "external_area_m2": round(ext_area_m2, 2),
        "finning_ratio": round(finning_ratio, 2),
        "face_velocity_m_s": round(u_face, 3),
        "air_htc_w_m2k": round(h_air, 2),
        "inside_htc_w_m2k": round(inside_htc, 1),
        "fin_efficiency_pct": round(eta_fin * 100.0, 2),
        "overall_u_ext_w_m2k": round(u_overall, 2),
        "ua_kw_k": round(ua_kw_k, 3),
        "effectiveness": round(eff, 4),
        "total_duty_kw": round(q_total_kw, 3),
        "sensible_duty_kw": round(q_sensible_kw, 3),
        "latent_duty_kw": round(q_latent_kw, 3),
        "sensible_heat_ratio": round(shr, 3),
        "air_inlet_c": round(t_air, 2),
        "air_outlet_c": round(t_air_out, 2),
        "tube_inlet_c": round(t_tube_eff, 2),
        "tube_outlet_c": round(t_tube_out, 2),
        "inlet_dew_point_c": round(t_dp_in, 2),
        "air_pressure_drop_pa": round(dp_air_pa, 1),
        "water_pressure_drop_kpa": tubeside["water_pressure_drop_kpa"],
        "circuits": tubeside["circuits"],
        "tube_velocity_m_s": tubeside.get("tube_velocity_m_s", 0.0),
        "air_condensate_kg_h": round(air_cond_kg_h, 2),
        "steam_condensate_kg_h": round(steam_cond_kg_h, 2),
        "steam_properties": steam_props,
        "alerts": alerts,
    }
