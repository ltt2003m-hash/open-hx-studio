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

import csv
import io
import json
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
    "304": 16.2,
    "316l": 16.3,
    "20#": 50.0,
    "09crcusb": 46.0,
}

_TUBE_VELOCITY_LIMITS_M_S: Dict[str, tuple[float, float]] = {
    "copper": (0.6, 1.8),
    "304": (0.8, 3.0),
    "316l": (0.8, 3.5),
    "20#": (0.8, 2.8),
    "09crcusb": (0.8, 2.8),
}

_CANON_MATERIAL_LOWER: Dict[str, str] = {
    "copper": "copper",
    "tp2": "copper",
    "cu": "copper",
    "紫铜": "copper",
    "304": "304",
    "sus304": "304",
    "s30408": "304",
    "316l": "316l",
    "sus316l": "316l",
    "s31603": "316l",
    "20#": "20#",
    "20#碳钢": "20#",
    "carbon_steel_20": "20#",
    "09crcusb": "09crcusb",
    "nd": "09crcusb",
    "nd钢": "09crcusb",
}

_FIN_BOND_CONTACT_MODEL: Dict[str, tuple[float, float]] = {
    "hf_welded": (0.0, 450.0),
    "brazed": (0.0, 400.0),
    "integral_rolled": (2.0e-5, 280.0),
    "g_embedded": (3.5e-5, 350.0),
    "plate_collar": (5.5e-5, 160.0),
    "tension_wound": (9.0e-5, 120.0),
}

_FIN_BOND_ALIASES: Dict[str, str] = {
    "hf_welded": "hf_welded",
    "高频焊": "hf_welded",
    "brazed": "brazed",
    "钎焊": "brazed",
    "integral_rolled": "integral_rolled",
    "整体轧制": "integral_rolled",
    "bimetallic_extruded": "integral_rolled",
    "g_embedded": "g_embedded",
    "镶嵌": "g_embedded",
    "plate_collar": "plate_collar",
    "套片": "plate_collar",
    "tension_wound": "tension_wound",
    "缠绕": "tension_wound",
}


def _normalize_material_key(val: Any, name: str = "material") -> str:
    if not isinstance(val, str) or not val.strip():
        raise ValueError(f"{name} must be a non-empty whitelist material string.")
    key = val.strip().lower().replace(" ", "")
    if key in _CANON_MATERIAL_LOWER:
        return _CANON_MATERIAL_LOWER[key]
    raise ValueError(
        f"Unsupported {name} {val!r}. Allowed whitelist: Copper/TP2/紫铜, 304, 316L, 20#/20#碳钢, 09CrCuSb/ND钢."
    )


def _normalize_fin_bond(val: Any) -> str:
    if not isinstance(val, str) or not val.strip():
        raise ValueError("fin_bond_method must be a non-empty string.")
    key = val.strip().lower().replace(" ", "")
    if key in _FIN_BOND_ALIASES:
        return _FIN_BOND_ALIASES[key]
    raise ValueError(
        f"Unsupported fin_bond_method {val!r}. Allowed whitelist: tension_wound/缠绕, plate_collar/套片, g_embedded/镶嵌, integral_rolled/整体轧制, hf_welded/高频焊, brazed/钎焊."
    )


def _norm_zero(val: float) -> float:
    """将 -0.0 与极小浮点残差归一化为 +0.0。"""
    return 0.0 if abs(val) < 1e-12 else float(val)


def _round_norm(val: float, digits: int) -> float:
    """四舍五入并归一化 -0.0 为 +0.0。"""
    return _norm_zero(round(float(val), digits))


def _make_warning(
    code: str,
    parameter: str,
    value: float,
    valid_range: List[float],
    severity: str,
    message: str,
) -> Dict[str, Any]:
    """构建结构化物理适用域越界告警对象。"""
    return {
        "code": code,
        "parameter": parameter,
        "value": _norm_zero(round(float(value), 6)),
        "valid_range": [_norm_zero(float(valid_range[0])), _norm_zero(float(valid_range[1]))],
        "severity": severity,
        "message": message,
    }


def _require_finite(val: Any, name: str) -> float:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"{name} must be a finite real number.")
    f = float(val)
    if not math.isfinite(f):
        raise ValueError(f"{name} must be finite (got {val!r}).")
    return _norm_zero(f)


def _require_nonneg_float(val: Any, name: str) -> float:
    f = _require_finite(val, name)
    if f < 0.0:
        raise ValueError(f"{name} must be >= 0 (got {val!r}).")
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
    roughness_mm: float = 0.0,
    friction_model: str = "petukhov",
    apply_entrance_factor: bool = False,
) -> Dict[str, Any]:
    """Gnielinski (1976) 管程传热系数（过渡区平滑插值）、Petukhov/Haaland/Colebrook 摩阻、Idelchik 弯头阻力与冲蚀校核。"""
    mat_key = _normalize_material_key(tube_material, "tube_material")

    if not isinstance(friction_model, str):
        raise ValueError("friction_model must be a string.")
    f_model = friction_model.strip().lower()
    if f_model not in ("petukhov", "haaland", "colebrook"):
        raise ValueError(f"Unsupported friction_model {friction_model!r}; expected petukhov|haaland|colebrook.")
    if not isinstance(apply_entrance_factor, bool):
        raise ValueError("apply_entrance_factor must be a boolean.")

    fl = _require_pos_float(finned_length_mm, "finned_length_mm")
    fh = _require_pos_float(finned_height_mm, "finned_height_mm")
    rows_i = _require_pos_int(rows, "rows", min_val=1)
    pt = _require_pos_float(tube_pitch_mm, "tube_pitch_mm")
    od = _require_pos_float(tube_od_mm, "tube_od_mm")
    wt = _require_pos_float(tube_wall_mm, "tube_wall_mm")
    q_m3h = _require_pos_float(liquid_flow_m3_h, "liquid_flow_m3_h")
    max_dp = _require_pos_float(max_water_dp_kpa, "max_water_dp_kpa")
    rough = _require_nonneg_float(roughness_mm, "roughness_mm")

    if pt <= od:
        raise ValueError("tube_pitch_mm must exceed tube_od_mm.")
    if od <= 2.0 * wt:
        raise ValueError("tube_od_mm must exceed 2 * tube_wall_mm.")
    di_mm_val = od - 2.0 * wt
    if rough >= di_mm_val:
        raise ValueError(f"roughness_mm ({rough}) must be < tube ID ({di_mm_val:.2f} mm).")

    tubes_per_row = max(1, int(math.floor((fh + 1e-6) / pt)))
    total_tubes = tubes_per_row * rows_i
    di_m = di_mm_val / 1000.0
    rel_rough = rough / di_mm_val
    area_one_tube_m2 = math.pi * (di_m ** 2) / 4.0
    l_pass_m = fl / 1000.0
    props = _liquid_properties(liquid_mean_temp_c, glycol_wt_pct)
    q_m3_s = q_m3h / 3600.0
    v_min, v_max = _TUBE_VELOCITY_LIMITS_M_S[mat_key]
    valid_divisors = [c for c in range(1, total_tubes + 1) if total_tubes % c == 0]

    def _laminar_nu(re_val: float, pass_len_m: float, pr_val: float) -> float:
        gz = (di_m / max(0.2, pass_len_m)) * re_val * pr_val
        return 3.66 + (0.0668 * gz) / (1.0 + 0.04 * (gz ** (2.0 / 3.0)))

    def _turbulent_friction(re_val: float) -> float:
        if f_model == "petukhov":
            return (0.790 * math.log(re_val) - 1.64) ** -2
        f_haaland = (-1.8 * math.log10(((rel_rough / 3.7) ** 1.11) + (6.9 / re_val))) ** -2
        if f_model == "haaland":
            return f_haaland
        # Colebrook-White 8 步 Newton-Raphson 迭代（以 Haaland 为初值）
        x = 1.0 / math.sqrt(f_haaland)
        ln10 = math.log(10.0)
        for _ in range(8):
            arg = (rel_rough / 3.7) + (2.51 / re_val) * x
            g = x + 2.0 * math.log10(arg)
            dg = 1.0 + (2.0 / ln10) * (2.51 / re_val) / arg
            x = x - g / dg
        return 1.0 / (x * x)

    def _turbulent_f_nu(re_val: float, pass_len_m: float, pr_val: float) -> tuple[float, float]:
        f_t = _turbulent_friction(re_val)
        nu_t = ((f_t / 8.0) * (re_val - 1000.0) * pr_val) / (
            1.0 + 12.7 * math.sqrt(f_t / 8.0) * ((pr_val ** (2.0 / 3.0)) - 1.0)
        )
        if apply_entrance_factor:
            l_eff_m = max(0.2, pass_len_m)
            nu_t *= 1.0 + ((di_m / l_eff_m) ** (2.0 / 3.0))
        return f_t, nu_t

    def _eval_circuit(nc: int) -> Dict[str, Any]:
        # 采用 ceil(total_tubes/nc) 作为最长支路水力长度，避免低估压降
        passes_max = int(math.ceil(total_tubes / nc))
        passes_eff = total_tubes / nc
        vel = q_m3_s / (nc * area_one_tube_m2)
        re_i = props["rho_kg_m3"] * vel * di_m / props["mu_pa_s"]
        pr_i = props["prandtl"]
        pass_len_m = passes_eff * l_pass_m

        if re_i < 2300.0:
            f_darcy = 64.0 / max(10.0, re_i)
            nu_i = _laminar_nu(re_i, pass_len_m, pr_i)
            regime = "LAMINAR_LOW_HTC_RISK"
        elif re_i < 4000.0:
            alpha = (re_i - 2300.0) / 1700.0
            f_lam_2300 = 64.0 / 2300.0
            nu_lam_2300 = _laminar_nu(2300.0, pass_len_m, pr_i)
            f_turb_4000, nu_turb_4000 = _turbulent_f_nu(4000.0, pass_len_m, pr_i)
            f_darcy = (1.0 - alpha) * f_lam_2300 + alpha * f_turb_4000
            nu_i = (1.0 - alpha) * nu_lam_2300 + alpha * nu_turb_4000
            regime = "TRANSITIONAL"
        else:
            f_darcy, nu_i = _turbulent_f_nu(re_i, pass_len_m, pr_i)
            regime = "TURBULENT_OPTIMAL"

        h_i = nu_i * props["k_w_mk"] / di_m
        n_bends = max(0, passes_max - 1)
        k_total = f_darcy * (passes_max * l_pass_m / di_m) + n_bends * 0.45 + 1.50
        dp_kpa = (k_total * 0.5 * props["rho_kg_m3"] * (vel ** 2)) / 1000.0

        return {
            "circuits": nc,
            "passes_per_circuit": passes_max,
            "tube_velocity_m_s": _round_norm(vel, 3),
            "reynolds_inside": _round_norm(re_i, 0),
            "nusselt_inside": _round_norm(nu_i, 2),
            "flow_regime": regime,
            "darcy_friction_f": _round_norm(f_darcy, 4),
            "inside_htc_gnielinski_w_m2k": _round_norm(h_i, 1),
            "water_pressure_drop_kpa": _round_norm(dp_kpa, 2),
            "_re_raw": re_i,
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

    re_raw = float(chosen.pop("_re_raw"))
    pr_raw = float(props["prandtl"])

    validity_warnings: List[Dict[str, Any]] = []
    if re_raw < 2300.0:
        validity_warnings.append(
            _make_warning(
                "RE_LOW_LAMINAR",
                "reynolds_inside",
                re_raw,
                [3000.0, 5000000.0],
                "WARN",
                f"Tube-side Reynolds number {re_raw:.1f} < 2300 (laminar regime; Gnielinski correlation requires turbulent flow).",
            )
        )
    elif re_raw < 3000.0:
        validity_warnings.append(
            _make_warning(
                "RE_TRANSITIONAL",
                "reynolds_inside",
                re_raw,
                [3000.0, 5000000.0],
                "WARN",
                f"Tube-side Reynolds number {re_raw:.1f} is in transitional zone [2300, 3000) below Gnielinski Re >= 3000 bound.",
            )
        )
    elif re_raw > 5.0e6:
        validity_warnings.append(
            _make_warning(
                "RE_HIGH_OUT_OF_RANGE",
                "reynolds_inside",
                re_raw,
                [3000.0, 5000000.0],
                "WARN",
                f"Tube-side Reynolds number {re_raw:.1f} exceeds Gnielinski upper bound 5e6.",
            )
        )
    if pr_raw < 0.5 or pr_raw > 2000.0:
        validity_warnings.append(
            _make_warning(
                "PR_OUT_OF_RANGE",
                "prandtl",
                pr_raw,
                [0.5, 2000.0],
                "WARN",
                f"Tube-side Prandtl number {pr_raw:.2f} is outside Gnielinski valid range [0.5, 2000].",
            )
        )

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
        "tube_id_mm": _round_norm(di_m * 1000.0, 2),
        "friction_model": f_model,
        "roughness_mm": _round_norm(rough, 4),
        "fluid_properties": {
            "glycol_wt_pct": _norm_zero(float(glycol_wt_pct)),
            "freezing_point_c": _norm_zero(props["freezing_point_c"]),
            "density_kg_m3": _round_norm(props["rho_kg_m3"], 1),
            "cp_kj_kg_k": _round_norm(props["cp_kj_kg_k"], 3),
            "prandtl": _round_norm(props["prandtl"], 2),
        },
        **chosen,
        "velocity_limits_m_s": [v_min, v_max],
        "valid_balanced_circuit_options": valid_divisors,
        "alerts": alerts,
        "validity_warnings": validity_warnings,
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


def calc_airside_gray_webb(
    *,
    tube_od_mm: float,
    tube_pitch_mm: float,
    row_pitch_mm: Optional[float] = None,
    fin_od_mm: float,
    fin_pitch_mm: float,
    fin_thickness_mm: float,
    rows: int,
    re_d: float,
    rho_air_kg_m3: float = 1.2,
    u_max_m_s: float = 5.0,
    sigma: Optional[float] = None,
    pr_air: float = 0.71,
    cp_air_j_kg_k: float = 1006.0,
    finned_length_mm: float = 1200.0,
    finned_height_mm: float = 800.0,
    tubes_per_row: Optional[int] = None,
) -> Dict[str, Any]:
    """Gray & Webb (1986) 平直套片翅片管空气侧传热 j 因子与叠加摩擦系数 f 关联式。"""
    od = _require_pos_float(tube_od_mm, "tube_od_mm")
    pt = _require_pos_float(tube_pitch_mm, "tube_pitch_mm")
    fod = _require_pos_float(fin_od_mm, "fin_od_mm")
    fp = _require_pos_float(fin_pitch_mm, "fin_pitch_mm")
    ft = _require_pos_float(fin_thickness_mm, "fin_thickness_mm")
    rows_i = _require_pos_int(rows, "rows", min_val=1)
    re_v = _require_pos_float(re_d, "re_d")
    rho_v = _require_pos_float(rho_air_kg_m3, "rho_air_kg_m3")
    u_v = _require_pos_float(u_max_m_s, "u_max_m_s")
    pr_v = _require_pos_float(pr_air, "pr_air")
    cp_v = _require_pos_float(cp_air_j_kg_k, "cp_air_j_kg_k")
    fl = _require_pos_float(finned_length_mm, "finned_length_mm")
    fh = _require_pos_float(finned_height_mm, "finned_height_mm")

    if pt <= od:
        raise ValueError(f"tube_pitch_mm ({pt}) must exceed tube_od_mm ({od}).")
    if fod <= od:
        raise ValueError(f"fin_od_mm ({fod}) must exceed tube_od_mm ({od}).")
    if fp <= ft:
        raise ValueError(f"fin_pitch_mm ({fp}) must exceed fin_thickness_mm ({ft}).")

    pl = pt * 0.8660254 if row_pitch_mm is None else _require_pos_float(row_pitch_mm, "row_pitch_mm")
    if pl <= 0.5 * od or math.hypot(0.5 * pt, pl) <= od:
        raise ValueError(
            f"row_pitch_mm ({pl:.2f}) violates staggered tube-bank clearance (require pl > 0.5*do and diag > do)."
        )

    sf = fp - ft
    do_m = od / 1000.0
    pt_m = pt / 1000.0
    df_m = fod / 1000.0
    pf_m = fp / 1000.0
    tf_m = ft / 1000.0
    l_m = fl / 1000.0
    h_m = fh / 1000.0

    if sigma is None:
        eff_fin_span_m = max(0.0, min(df_m, pt_m) - do_m)
        sig_v = max(0.12, 1.0 - (do_m / pt_m) - (eff_fin_span_m / pt_m) * (tf_m / pf_m))
    else:
        sig_v = _require_pos_float(sigma, "sigma")
        if sig_v > 1.0:
            raise ValueError("sigma must be within (0, 1].")

    tpr = max(1, int(math.floor((fh + 1e-6) / pt))) if tubes_per_row is None else _require_pos_int(tubes_per_row, "tubes_per_row", min_val=1)
    total_tubes = tpr * rows_i

    fins_per_m = 1.0 / pf_m
    fin_ring_area = math.pi * (df_m * df_m - do_m * do_m) / 4.0
    fin_area_per_m = fins_per_m * (2.0 * fin_ring_area + math.pi * df_m * tf_m)
    bare_exposed_per_m = max(0.0, 1.0 - fins_per_m * tf_m) * (math.pi * do_m)
    total_per_m = bare_exposed_per_m + fin_area_per_m
    fin_area_ratio = fin_area_per_m / total_per_m
    a_tot_over_a_min = (total_tubes * l_m * total_per_m) / (sig_v * l_m * h_m)

    # Gray & Webb (1986) Colburn j 因子与分排修正
    j_4 = 0.14 * (re_v ** -0.328) * ((pt / pl) ** -0.502) * ((sf / od) ** 0.0312)
    if rows_i < 4:
        j_n = j_4 * 0.991 * ((2.24 * (re_v ** -0.092) * ((rows_i / 4.0) ** -0.031)) ** (0.607 * (4 - rows_i)))
    else:
        j_n = j_4

    h_air = j_n * rho_v * u_v * cp_v * (pr_v ** (-2.0 / 3.0))

    # 翅片摩擦因子 f_f + 基管摩擦因子 f_t 的面积加权叠加（无双重扣减厚度）
    f_f = 0.508 * (re_v ** -0.521) * ((pt / od) ** 1.318)
    f_t = 0.192 * ((pt / od) ** -0.40) * (re_v ** -0.15)
    f_total = f_f * fin_area_ratio + f_t * (1.0 - fin_area_ratio)
    dp_air_pa = f_total * a_tot_over_a_min * 0.5 * rho_v * (u_v ** 2)

    validity_warnings: List[Dict[str, Any]] = []
    if re_v < 500.0 or re_v > 24700.0:
        validity_warnings.append(
            _make_warning(
                "GW_RE_OUT_OF_RANGE",
                "re_d",
                re_v,
                [500.0, 24700.0],
                "WARN",
                f"Air-side Re_d={re_v:.1f} is outside Gray-Webb (1986) valid range [500, 24700].",
            )
        )
    pt_do = pt / od
    if pt_do < 1.97 or pt_do > 2.55:
        validity_warnings.append(
            _make_warning(
                "GW_PT_DO_OUT_OF_RANGE",
                "pt_over_do",
                pt_do,
                [1.97, 2.55],
                "WARN",
                f"Transverse pitch ratio pt/do={pt_do:.3f} is outside Gray-Webb valid range [1.97, 2.55].",
            )
        )
    pl_do = pl / od
    if pl_do < 1.70 or pl_do > 2.58:
        validity_warnings.append(
            _make_warning(
                "GW_PL_DO_OUT_OF_RANGE",
                "pl_over_do",
                pl_do,
                [1.70, 2.58],
                "WARN",
                f"Longitudinal pitch ratio pl/do={pl_do:.3f} is outside Gray-Webb valid range [1.70, 2.58].",
            )
        )
    sf_do = sf / od
    if sf_do < 0.08 or sf_do > 0.64:
        validity_warnings.append(
            _make_warning(
                "GW_SF_DO_OUT_OF_RANGE",
                "sf_over_do",
                sf_do,
                [0.08, 0.64],
                "WARN",
                f"Fin spacing ratio sf/do={sf_do:.3f} is outside Gray-Webb valid range [0.08, 0.64].",
            )
        )

    return {
        "j_4": _round_norm(j_4, 7),
        "j_n": _round_norm(j_n, 7),
        "f_f": _round_norm(f_f, 7),
        "f_t": _round_norm(f_t, 7),
        "f_total": _round_norm(f_total, 7),
        "fin_area_ratio": _round_norm(fin_area_ratio, 6),
        "a_tot_over_a_min": _round_norm(a_tot_over_a_min, 4),
        "air_htc_w_m2k": _round_norm(h_air, 2),
        "air_pressure_drop_pa": _round_norm(dp_air_pa, 2),
        "row_pitch_mm": _round_norm(pl, 3),
        "validity_warnings": validity_warnings,
    }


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
    fin_material: str = "Copper",
    fin_bond_method: str = "integral_rolled",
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
    row_pitch_mm: Optional[float] = None,
    air_correlation: str = "briggs_young",
    equipment_type: str = "finned_coil",
    max_air_dp_kpa: float = 100.0,
) -> Dict[str, Any]:
    """蒸汽/热水/表冷翅片管换热器空气侧与管内耦合热工水力校核。"""
    if not isinstance(air_correlation, str) or not isinstance(equipment_type, str):
        raise ValueError("air_correlation and equipment_type must be strings.")
    t_key = _normalize_material_key(tube_material, "tube_material")
    f_key = _normalize_material_key(fin_material, "fin_material")
    bond_key = _normalize_fin_bond(fin_bond_method)
    corr_key = air_correlation.strip().lower()
    eq_key = equipment_type.strip().lower()
    if corr_key not in ("briggs_young", "gray_webb"):
        raise ValueError(f"Unsupported air_correlation {air_correlation!r}; expected briggs_young|gray_webb.")
    if eq_key not in ("finned_coil", "preheater"):
        raise ValueError(f"Unsupported equipment_type {equipment_type!r}; expected finned_coil|preheater.")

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
    max_air_dp = _require_pos_float(max_air_dp_kpa, "max_air_dp_kpa")
    pl_mm = pt * 0.8660254 if row_pitch_mm is None else _require_pos_float(row_pitch_mm, "row_pitch_mm")
    if pl_mm <= 0.5 * od or math.hypot(0.5 * pt, pl_mm) <= od:
        raise ValueError(
            f"row_pitch_mm ({pl_mm:.2f}) violates staggered tube-bank clearance (require pl > 0.5*do and diag > do)."
        )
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
            "validity_warnings": [],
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

    # 湿空气入口物性与饱和分压硬边界校验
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

    # 空气侧几何与传热/压降求解（Briggs-Young/Robinson-Briggs 或 Gray-Webb）
    l_m = fl / 1000.0
    h_m = fh / 1000.0
    pt_m = pt / 1000.0
    pl_m = pl_mm / 1000.0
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

    air_warnings: List[Dict[str, Any]] = []
    if corr_key == "gray_webb":
        gw = calc_airside_gray_webb(
            tube_od_mm=od,
            tube_pitch_mm=pt,
            row_pitch_mm=pl_mm,
            fin_od_mm=fod,
            fin_pitch_mm=fp,
            fin_thickness_mm=ft,
            rows=rows_i,
            re_d=re_d,
            rho_air_kg_m3=rho_air,
            u_max_m_s=u_max,
            sigma=sigma,
            pr_air=pr_air,
            cp_air_j_kg_k=1006.0,
            finned_length_mm=fl,
            finned_height_mm=fh,
            tubes_per_row=tubes_per_row,
        )
        h_air = float(gw["air_htc_w_m2k"])
        dp_air_pa = float(gw["air_pressure_drop_pa"])
        air_warnings.extend(gw["validity_warnings"])
    else:
        nu_a = (
            0.134
            * (re_d ** 0.681)
            * (pr_air ** (1.0 / 3.0))
            * ((sf_m / hf_m) ** 0.200)
            * ((sf_m / tf_m) ** 0.1134)
        )
        h_air = nu_a * k_air / do_m
        p_diag_m = math.hypot(pt_m / 2.0, pl_m)
        two_f_rb = 18.93 * (re_d ** -0.316) * ((pt_m / do_m) ** -0.927) * ((pt_m / p_diag_m) ** 0.515)
        dp_air_pa = rows_i * two_f_rb * rho_air * (u_max ** 2)

        if re_d < 1100.0 or re_d > 18000.0:
            air_warnings.append(
                _make_warning(
                    "BY_RE_OUT_OF_RANGE",
                    "re_d",
                    re_d,
                    [1100.0, 18000.0],
                    "WARN",
                    f"Air-side Re_d={re_d:.1f} is outside Briggs-Young (1963) valid range [1100, 18000].",
                )
            )
        if (pt / od) < 1.5 or (pt / od) > 4.0:
            air_warnings.append(
                _make_warning(
                    "BY_PT_DO_OUT_OF_RANGE",
                    "pt_over_do",
                    pt / od,
                    [1.5, 4.0],
                    "WARN",
                    f"Pitch ratio pt/do={pt / od:.3f} is outside Briggs-Young valid range [1.5, 4.0].",
                )
            )
        if (hf_m / do_m) < 0.1 or (hf_m / do_m) > 1.0:
            air_warnings.append(
                _make_warning(
                    "BY_HF_DO_OUT_OF_RANGE",
                    "hf_over_do",
                    hf_m / do_m,
                    [0.1, 1.0],
                    "WARN",
                    f"Fin height ratio hf/do={hf_m / do_m:.3f} is outside Briggs-Young valid range [0.1, 1.0].",
                )
            )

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
    if eq_key == "preheater" and dp_air_pa >= min(100.0, max_air_dp) * 1000.0:
        raise ValueError(
            f"PREHEATER_DP_EXCEEDS_100KPA: Preheater air-side pressure drop {dp_air_pa / 1000.0:.2f} kPa >= {min(100.0, max_air_dp):.1f} kPa regulatory limit."
        )

    all_warnings = air_warnings + list(tubeside.get("validity_warnings", []))

    return {
        "surface_regime": regime,
        "flow_arrangement": flow_arr,
        "air_correlation": corr_key,
        "equipment_type": eq_key,
        "tubes_per_row": tubes_per_row,
        "total_tubes": total_tubes,
        "external_area_m2": _round_norm(ext_area_m2, 2),
        "finning_ratio": _round_norm(finning_ratio, 2),
        "face_velocity_m_s": _round_norm(u_face, 3),
        "air_htc_w_m2k": _round_norm(h_air, 2),
        "inside_htc_w_m2k": _round_norm(inside_htc, 1),
        "fin_efficiency_pct": _round_norm(eta_fin * 100.0, 2),
        "overall_u_ext_w_m2k": _round_norm(u_overall, 2),
        "ua_kw_k": _round_norm(ua_kw_k, 3),
        "effectiveness": _round_norm(eff, 4),
        "total_duty_kw": _round_norm(q_total_kw, 3),
        "sensible_duty_kw": _round_norm(q_sensible_kw, 3),
        "latent_duty_kw": _round_norm(q_latent_kw, 3),
        "sensible_heat_ratio": _round_norm(shr, 3),
        "air_inlet_c": _round_norm(t_air, 2),
        "air_outlet_c": _round_norm(t_air_out, 2),
        "tube_inlet_c": _round_norm(t_tube_eff, 2),
        "tube_outlet_c": _round_norm(t_tube_out, 2),
        "inlet_dew_point_c": _round_norm(t_dp_in, 2),
        "air_pressure_drop_pa": _round_norm(dp_air_pa, 1),
        "water_pressure_drop_kpa": _norm_zero(tubeside["water_pressure_drop_kpa"]),
        "circuits": tubeside["circuits"],
        "tube_velocity_m_s": _norm_zero(tubeside.get("tube_velocity_m_s", 0.0)),
        "air_condensate_kg_h": _round_norm(air_cond_kg_h, 2),
        "steam_condensate_kg_h": _round_norm(steam_cond_kg_h, 2),
        "steam_properties": steam_props,
        "alerts": alerts,
        "validity_warnings": all_warnings,
    }


_TABOREK_COEFFS: Dict[int, List[tuple[float, tuple[float, float, float, float], tuple[float, float, float, float]]]] = {
    30: [
        (1e4, (0.321, -0.388, 1.450, 0.519), (0.372, -0.123, 7.00, 0.500)),
        (1e3, (0.321, -0.388, 0.0, 0.0), (0.486, -0.152, 0.0, 0.0)),
        (1e2, (0.593, -0.477, 0.0, 0.0), (4.570, -0.476, 0.0, 0.0)),
        (10.0, (1.360, -0.657, 0.0, 0.0), (45.10, -0.973, 0.0, 0.0)),
        (0.0, (1.400, -0.667, 0.0, 0.0), (48.00, -1.000, 0.0, 0.0)),
    ],
    45: [
        (1e4, (0.370, -0.396, 1.930, 0.500), (0.303, -0.126, 6.59, 0.520)),
        (1e3, (0.370, -0.396, 0.0, 0.0), (0.333, -0.136, 0.0, 0.0)),
        (1e2, (0.730, -0.500, 0.0, 0.0), (3.500, -0.476, 0.0, 0.0)),
        (10.0, (1.498, -0.656, 0.0, 0.0), (26.20, -0.913, 0.0, 0.0)),
        (0.0, (1.550, -0.667, 0.0, 0.0), (32.00, -1.000, 0.0, 0.0)),
    ],
    90: [
        (1e4, (0.370, -0.395, 1.187, 0.370), (0.391, -0.148, 6.30, 0.378)),
        (1e3, (0.107, -0.266, 0.0, 0.0), (0.0815, 0.022, 0.0, 0.0)),
        (1e2, (0.408, -0.460, 0.0, 0.0), (6.090, -0.602, 0.0, 0.0)),
        (10.0, (0.900, -0.631, 0.0, 0.0), (32.10, -0.963, 0.0, 0.0)),
        (0.0, (0.970, -0.667, 0.0, 0.0), (35.00, -1.000, 0.0, 0.0)),
    ],
}


def calc_shellside_bell_delaware(
    *,
    di_mm: float,
    tube_od_mm: float,
    tube_pitch_mm: float,
    layout_angle_deg: int = 30,
    baffle_spacing_mm: float,
    baffle_cut_pct: float = 22.0,
    n_baffles: int,
    otl_mm: Optional[float] = None,
    end_spacing_in_mm: Optional[float] = None,
    end_spacing_out_mm: Optional[float] = None,
    shell_baffle_clearance_mm: float = 4.0,
    tube_baffle_clearance_mm: float = 0.5,
    sealing_strip_pairs: int = 0,
    tube_passes: int = 4,
    pass_lane_width_mm: float = 14.0,
    mass_flow_kg_s: float,
    rho_kg_m3: float,
    cp_kj_kg_k: float,
    mu_pa_s: float,
    k_w_mk: float,
    mu_wall_pa_s: Optional[float] = None,
    n_tubes: Optional[int] = None,
) -> Dict[str, Any]:
    """Bell-Delaware (1963) / Taborek (1983) 壳程传热与压降完整关联式（含 Jc/Jl/Jb/Js/Jr 与 Rl/Rb/Rs）。

    注：Sieder-Tate 黏度修正项 (mu_s/mu_w)^0.14 主要适用于液相；当省略 mu_wall_pa_s 时默认等温/气相壁温比=1.0。
    """
    di = _require_pos_float(di_mm, "di_mm")
    od = _require_pos_float(tube_od_mm, "tube_od_mm")
    pt = _require_pos_float(tube_pitch_mm, "tube_pitch_mm")
    if pt <= od:
        raise ValueError(f"tube_pitch_mm ({pt}) must exceed tube_od_mm ({od}).")

    angle = _require_pos_int(layout_angle_deg, "layout_angle_deg", min_val=30)
    if angle not in (30, 45, 90):
        raise ValueError(f"layout_angle_deg must be one of {{30, 45, 90}} (got {layout_angle_deg!r}).")

    l_bc_mm = _require_pos_float(baffle_spacing_mm, "baffle_spacing_mm")
    b_cut_pct = _require_finite(baffle_cut_pct, "baffle_cut_pct")
    if b_cut_pct <= 0.0 or b_cut_pct >= 50.0:
        raise ValueError(f"baffle_cut_pct must be within (0, 50) (got {b_cut_pct}).")

    nb = _require_pos_int(n_baffles, "n_baffles", min_val=1)
    nss = _require_pos_int(sealing_strip_pairs, "sealing_strip_pairs", min_val=0)
    n_pass = _require_pos_int(tube_passes, "tube_passes", min_val=1)
    d_sb_mm = _require_nonneg_float(shell_baffle_clearance_mm, "shell_baffle_clearance_mm")
    d_tb_mm = _require_nonneg_float(tube_baffle_clearance_mm, "tube_baffle_clearance_mm")
    w_lane_mm = _require_nonneg_float(pass_lane_width_mm, "pass_lane_width_mm")

    m_dot = _require_pos_float(mass_flow_kg_s, "mass_flow_kg_s")
    rho = _require_pos_float(rho_kg_m3, "rho_kg_m3")
    cp = _require_pos_float(cp_kj_kg_k, "cp_kj_kg_k")
    mu = _require_pos_float(mu_pa_s, "mu_pa_s")
    k_f = _require_pos_float(k_w_mk, "k_w_mk")
    mu_w = mu if mu_wall_pa_s is None else _require_pos_float(mu_wall_pa_s, "mu_wall_pa_s")

    l_bi_mm = l_bc_mm if end_spacing_in_mm is None else _require_pos_float(end_spacing_in_mm, "end_spacing_in_mm")
    l_bo_mm = l_bc_mm if end_spacing_out_mm is None else _require_pos_float(end_spacing_out_mm, "end_spacing_out_mm")

    d_s = di / 1000.0
    d_o = od / 1000.0
    p_t = pt / 1000.0
    l_bc = l_bc_mm / 1000.0
    l_bi = l_bi_mm / 1000.0
    l_bo = l_bo_mm / 1000.0
    delta_sb = d_sb_mm / 1000.0
    delta_tb = d_tb_mm / 1000.0
    w_lane = w_lane_mm / 1000.0
    b_c = b_cut_pct / 100.0

    if otl_mm is None:
        d_otl = d_s - 2.0 * max(0.0115, 0.0165 if d_s >= 0.7 else 0.0145)
        otl_val = d_otl * 1000.0
    else:
        otl_val = _require_pos_float(otl_mm, "otl_mm")
        d_otl = otl_val / 1000.0
    if not (od < otl_val < di):
        raise ValueError(f"Must satisfy tube_od_mm ({od}) < otl_mm ({otl_val:.2f}) < di_mm ({di}).")

    if angle == 30:
        p_n = p_t
        p_p = p_t * math.cos(math.pi / 6.0)
        c1 = 0.866
    elif angle == 45:
        p_n = math.sqrt(2.0) * p_t
        p_p = p_t / math.sqrt(2.0)
        c1 = 1.0
    else:
        p_n = p_t
        p_p = p_t
        c1 = 1.0

    if n_tubes is None:
        n_t = max(4, int(math.floor(0.78 * ((d_otl * d_otl) / (c1 * p_t * p_t)))))
    else:
        n_t = _require_pos_int(n_tubes, "n_tubes", min_val=1)

    if angle in (30, 90):
        s_m = l_bc * ((d_s - d_otl) + ((d_otl - d_o) / p_t) * (p_t - d_o))
    else:
        s_m = l_bc * ((d_s - d_otl) + ((d_otl - d_o) / p_n) * 2.0 * (p_t - d_o))

    g_s = m_dot / s_m
    v_cross = g_s / rho
    re_s = d_o * g_s / mu
    pr_s = (cp * 1000.0) * mu / k_f

    # Taborek 5 区间分片关联式
    a_tup = (0.0, 0.0, 0.0, 0.0)
    b_tup = (0.0, 0.0, 0.0, 0.0)
    for threshold, ac, bc_c in _TABOREK_COEFFS[angle]:
        if re_s >= threshold:
            a_tup = ac
            b_tup = bc_c
            break
    a1, a2, a3, a4 = a_tup
    b1, b2, b3, b4 = b_tup
    pt_do = p_t / d_o
    a_exp = a3 / (1.0 + 0.14 * (re_s ** a4)) if a3 != 0.0 else 0.0
    b_exp = b3 / (1.0 + 0.14 * (re_s ** b4)) if b3 != 0.0 else 0.0
    j_i = a1 * ((1.33 / pt_do) ** a_exp) * (re_s ** a2)
    f_i = b1 * ((1.33 / pt_do) ** b_exp) * (re_s ** b2)

    visc_ratio = mu / mu_w
    h_id = j_i * (cp * 1000.0) * g_s * (pr_s ** (-2.0 / 3.0)) * (visc_ratio ** 0.14)

    # 五大修正系数 Jc, Jl, Jb, Js, Jr
    arg_ctl = max(-1.0, min(1.0, (d_s * (1.0 - 2.0 * b_c)) / (d_otl - d_o)))
    theta_ctl = 2.0 * math.acos(arg_ctl)
    f_c = 1.0 - (theta_ctl - math.sin(theta_ctl)) / math.pi
    j_c = 0.55 + 0.72 * f_c

    f_w = 0.5 * (1.0 - f_c)
    theta_ds = 2.0 * math.acos(max(-1.0, min(1.0, 1.0 - 2.0 * b_c)))
    s_tb = (math.pi / 4.0) * (((d_o + delta_tb) ** 2) - (d_o ** 2)) * n_t * (1.0 - f_w)
    s_sb = math.pi * d_s * (delta_sb / 2.0) * (1.0 - theta_ds / (2.0 * math.pi))

    if s_sb + s_tb > 0.0:
        r_s_leak = s_sb / (s_sb + s_tb)
        r_lm = (s_sb + s_tb) / s_m
        j_l = 0.44 * (1.0 - r_s_leak) + (1.0 - 0.44 * (1.0 - r_s_leak)) * math.exp(-2.2 * r_lm)
        r_l = math.exp(-1.33 * (1.0 + r_s_leak) * (r_lm ** (0.8 - 0.15 * (1.0 + r_s_leak))))
    else:
        j_l = 1.0
        r_l = 1.0

    s_b = l_bc * ((d_s - d_otl) + (0.5 * w_lane if n_pass >= 2 else 0.0))
    f_bp = s_b / s_m
    n_cc = max(1.0, d_s * (1.0 - 2.0 * b_c) / p_p)
    n_ss_plus = nss / n_cc
    c_bh = 1.35 if re_s < 100.0 else 1.25
    j_b = math.exp(-c_bh * f_bp * (1.0 - ((2.0 * n_ss_plus) ** (1.0 / 3.0)))) if n_ss_plus < 0.5 else 1.0

    n_s = (1.0 / 3.0) if re_s < 100.0 else 0.6
    j_s = (
        (nb - 1 + ((l_bi / l_bc) ** (1.0 - n_s)) + ((l_bo / l_bc) ** (1.0 - n_s)))
        / (nb - 1 + (l_bi / l_bc) + (l_bo / l_bc))
    )

    n_cw = 0.8 * b_c * d_s / p_p
    n_c = n_cc + n_cw
    j_r_20 = min(1.0, (10.0 / ((nb + 1) * n_c)) ** 0.18)
    if re_s >= 100.0:
        j_r = 1.0
    elif re_s <= 20.0:
        j_r = j_r_20
    else:
        alpha_r = (re_s - 20.0) / 80.0
        j_r = (1.0 - alpha_r) * j_r_20 + alpha_r * 1.0

    h_s = h_id * j_c * j_l * j_b * j_s * j_r

    # 壳程压降计算
    dp_bi = (2.0 * f_i * n_cc * (g_s ** 2) / rho) * (visc_ratio ** -0.14)
    s_w_raw = (d_s ** 2 / 4.0) * (theta_ds / 2.0 - (1.0 - 2.0 * b_c) * math.sin(theta_ds / 2.0)) - n_t * f_w * (math.pi * d_o ** 2 / 4.0)
    s_w = max(1e-6, s_w_raw)
    d_w = (4.0 * s_w) / (math.pi * d_o * n_t * f_w + d_s * theta_ds / 2.0)
    g_w = m_dot / math.sqrt(s_m * s_w)
    if re_s >= 100.0:
        dp_wi = ((2.0 + 0.6 * n_cw) * (g_w ** 2)) / (2.0 * rho)
    else:
        dp_wi = 26.0 * (mu * g_w / rho) * (n_cw / (p_t - d_o) + l_bc / (d_w ** 2)) + (g_w ** 2) / rho

    c_bp = 4.5 if re_s < 100.0 else 3.7
    r_b = math.exp(-c_bp * f_bp * (1.0 - ((2.0 * n_ss_plus) ** (1.0 / 3.0)))) if n_ss_plus < 0.5 else 1.0
    n_prime = 1.0 if re_s < 100.0 else 0.2
    r_s = 0.5 * (((l_bc / l_bi) ** (2.0 - n_prime)) + ((l_bc / l_bo) ** (2.0 - n_prime)))

    dp_s_pa = ((nb - 1) * dp_bi * r_b + nb * dp_wi) * r_l + 2.0 * dp_bi * (1.0 + n_cw / n_cc) * r_b * r_s
    dp_s_kpa = dp_s_pa / 1000.0

    # 物理适用域边界告警
    validity_warnings: List[Dict[str, Any]] = []
    if re_s < 10.0 or re_s > 1.0e5:
        validity_warnings.append(
            _make_warning(
                "BELL_RE_OUT_OF_RANGE",
                "reynolds_shell",
                re_s,
                [10.0, 100000.0],
                "WARN",
                f"Shell-side Re_s={re_s:.1f} is outside Bell-Delaware Taborek domain [10, 1e5].",
            )
        )
    if pr_s < 0.5 or pr_s > 1000.0:
        validity_warnings.append(
            _make_warning(
                "BELL_PR_OUT_OF_RANGE",
                "prandtl_shell",
                pr_s,
                [0.5, 1000.0],
                "WARN",
                f"Shell-side Pr_s={pr_s:.2f} is outside Bell-Delaware domain [0.5, 1000].",
            )
        )
    if pt_do < 1.20 or pt_do > 2.50:
        validity_warnings.append(
            _make_warning(
                "BELL_PT_DO_OUT_OF_RANGE",
                "pt_over_do",
                pt_do,
                [1.20, 2.50],
                "WARN",
                f"Pitch ratio pt/do={pt_do:.3f} is outside Taborek tube-bank range [1.20, 2.50].",
            )
        )
    if b_cut_pct < 15.0 or b_cut_pct > 45.0:
        validity_warnings.append(
            _make_warning(
                "BELL_BAFFLE_CUT_OUT_OF_RANGE",
                "baffle_cut_pct",
                b_cut_pct,
                [15.0, 45.0],
                "WARN",
                f"Baffle cut {b_cut_pct:.1f}% is outside recommended Bell-Delaware range [15, 45]%.",
            )
        )
    if l_bc < 0.2 * d_s or l_bc > 1.0 * d_s:
        validity_warnings.append(
            _make_warning(
                "BELL_BAFFLE_SPACING_OUT_OF_RANGE",
                "baffle_spacing_mm",
                l_bc_mm,
                [0.2 * di, 1.0 * di],
                "WARN",
                f"Baffle spacing {l_bc_mm:.1f} mm is outside recommended [0.2*Di, 1.0*Di] ({0.2*di:.1f}..{di:.1f} mm).",
            )
        )

    return {
        "reynolds_shell": _round_norm(re_s, 2),
        "prandtl_shell": _round_norm(pr_s, 3),
        "crossflow_area_m2": _round_norm(s_m, 6),
        "window_area_m2": _round_norm(s_w, 6),
        "crossflow_velocity_m_s": _round_norm(v_cross, 4),
        "j_ideal": _round_norm(j_i, 6),
        "f_ideal": _round_norm(f_i, 6),
        "h_ideal_w_m2k": _round_norm(h_id, 2),
        "j_c": _round_norm(j_c, 5),
        "j_l": _round_norm(j_l, 5),
        "j_b": _round_norm(j_b, 5),
        "j_s": _round_norm(j_s, 5),
        "j_r": _round_norm(j_r, 5),
        "shell_htc_w_m2k": _round_norm(h_s, 2),
        "r_l": _round_norm(r_l, 5),
        "r_b": _round_norm(r_b, 5),
        "r_s": _round_norm(r_s, 5),
        "dp_ideal_bay_pa": _round_norm(dp_bi, 2),
        "dp_window_pa": _round_norm(dp_wi, 2),
        "shell_pressure_drop_kpa": _round_norm(dp_s_kpa, 4),
        "validity_warnings": validity_warnings,
    }


_VIBRATION_MAT_PROPS: Dict[str, tuple[float, float]] = {
    "copper": (115.0, 8960.0),
    "304": (193.0, 7930.0),
    "316l": (193.0, 7980.0),
    "20#": (205.0, 7850.0),
    "09crcusb": (205.0, 7850.0),
}

_LAMBDA1_SQ: Dict[str, float] = {
    "fixed_fixed": 22.373,
    "fixed_pinned": 15.418,
    "pinned_pinned": 9.8696,
}


def calc_tube_vibration_tema(
    *,
    tube_od_mm: float,
    tube_wall_mm: float,
    tube_pitch_mm: float,
    unsupported_span_mm: float,
    crossflow_velocity_m_s: float,
    shell_fluid_rho_kg_m3: float,
    tube_fluid_rho_kg_m3: float = 1000.0,
    tube_material: str = "304",
    youngs_modulus_gpa: Optional[float] = None,
    tube_density_kg_m3: Optional[float] = None,
    support_condition: str = "fixed_pinned",
    connors_k: float = 2.4,
    log_decrement: Optional[float] = None,
    eval_baffle_window: bool = False,
) -> Dict[str, Any]:
    """TEMA RGP-RCB-4.53 与 Connors 流致弹振临界流速及 Strouhal 涡激脱落频率校核。

    注：对于带折流板切口的壳管束，穿过折流板缺口窗区的换热管无支承跨距为 2*L_bc（pinned_pinned）；
    将 eval_baffle_window=True 时将同时评估 L_bc 与 2*L_bc 并取控制性的最小固有频率 f_n 与临界流速 V_crit。
    """
    if not isinstance(support_condition, str):
        raise ValueError("support_condition must be a string.")
    if not isinstance(eval_baffle_window, bool):
        raise ValueError("eval_baffle_window must be a boolean.")
    mat_key = _normalize_material_key(tube_material, "tube_material")
    cond_key = support_condition.strip().lower()
    if cond_key not in _LAMBDA1_SQ:
        raise ValueError(f"Unsupported support_condition {support_condition!r}; expected fixed_fixed|fixed_pinned|pinned_pinned.")

    od = _require_pos_float(tube_od_mm, "tube_od_mm")
    wt = _require_pos_float(tube_wall_mm, "tube_wall_mm")
    pt = _require_pos_float(tube_pitch_mm, "tube_pitch_mm")
    l_span_mm = _require_pos_float(unsupported_span_mm, "unsupported_span_mm")
    v_gap = _require_nonneg_float(crossflow_velocity_m_s, "crossflow_velocity_m_s")
    rho_s = _require_pos_float(shell_fluid_rho_kg_m3, "shell_fluid_rho_kg_m3")
    rho_tf = _require_nonneg_float(tube_fluid_rho_kg_m3, "tube_fluid_rho_kg_m3")
    k_c = _require_pos_float(connors_k, "connors_k")

    if od <= 2.0 * wt:
        raise ValueError(f"tube_od_mm ({od}) must exceed 2 * tube_wall_mm ({2.0 * wt}).")
    if pt <= od:
        raise ValueError(f"tube_pitch_mm ({pt}) must exceed tube_od_mm ({od}).")

    def_e, def_rho = _VIBRATION_MAT_PROPS.get(mat_key, (193.0, 7930.0))
    e_gpa = def_e if youngs_modulus_gpa is None else _require_pos_float(youngs_modulus_gpa, "youngs_modulus_gpa")
    rho_t = def_rho if tube_density_kg_m3 is None else _require_pos_float(tube_density_kg_m3, "tube_density_kg_m3")
    delta_n = (0.03 if rho_s < 50.0 else 0.08) if log_decrement is None else _require_pos_float(log_decrement, "log_decrement")

    d_o = od / 1000.0
    d_i = (od - 2.0 * wt) / 1000.0
    p_t = pt / 1000.0
    e_pa = e_gpa * 1.0e9

    i_area = (math.pi / 64.0) * ((d_o ** 4) - (d_i ** 4))
    m_tube = rho_t * (math.pi / 4.0) * ((d_o ** 2) - (d_i ** 2))
    m_fluid = rho_tf * (math.pi / 4.0) * (d_i ** 2)

    pt_do = p_t / d_o
    de_over_do = (1.07 + 0.56 * pt_do) * pt_do
    c_m = ((de_over_do ** 2) + 1.0) / ((de_over_do ** 2) - 1.0)
    m_added = c_m * rho_s * (math.pi / 4.0) * (d_o ** 2)
    m_eff = m_tube + m_fluid + m_added

    def _eval_span(span_mm: float, cond: str) -> tuple[float, float]:
        l_m = span_mm / 1000.0
        f_nat = (_LAMBDA1_SQ[cond] / (2.0 * math.pi * (l_m ** 2))) * math.sqrt((e_pa * i_area) / m_eff)
        v_cr = k_c * f_nat * d_o * math.sqrt((m_eff * delta_n) / (rho_s * (d_o ** 2)))
        return f_nat, v_cr

    f_n, v_crit = _eval_span(l_span_mm, cond_key)
    gov_span_mm = l_span_mm
    gov_cond = cond_key
    if eval_baffle_window:
        f_win, v_win = _eval_span(2.0 * l_span_mm, "pinned_pinned")
        if f_win < f_n:
            f_n, v_crit = f_win, v_win
            gov_span_mm = 2.0 * l_span_mm
            gov_cond = "pinned_pinned"

    r_fe = v_gap / v_crit
    if r_fe < 0.70:
        status = "PASS"
    elif r_fe < 0.85:
        status = "WARN"
    else:
        status = "FAIL"

    strouhal = max(0.15, min(0.35, 0.21 * ((1.33 / pt_do) ** 0.25)))
    f_vs = strouhal * v_gap / d_o
    freq_ratio = f_vs / f_n
    vortex_risk = (v_gap > 0.0) and (0.5 <= freq_ratio <= 1.5)

    validity_warnings: List[Dict[str, Any]] = []
    if status in ("WARN", "FAIL"):
        validity_warnings.append(
            _make_warning(
                "FLUID_ELASTIC_INSTABILITY_RISK",
                "stability_ratio_rfe",
                r_fe,
                [0.0, 0.70],
                "BLOCK" if status == "FAIL" else "WARN",
                f"Connors fluid-elastic stability ratio R_FE={r_fe:.3f} ({status}); V_gap={v_gap:.2f} m/s vs V_crit={v_crit:.2f} m/s.",
            )
        )
    if vortex_risk:
        validity_warnings.append(
            _make_warning(
                "VORTEX_RESONANCE_RISK",
                "vortex_freq_ratio",
                freq_ratio,
                [0.0, 0.5],
                "WARN",
                f"Vortex shedding frequency f_vs={f_vs:.2f} Hz approaches natural frequency f_n={f_n:.2f} Hz (ratio={freq_ratio:.2f} in [0.5, 1.5]).",
            )
        )
    if pt_do < 1.20 or pt_do > 2.50:
        validity_warnings.append(
            _make_warning(
                "TEMA_PT_DO_OUT_OF_RANGE",
                "pt_over_do",
                pt_do,
                [1.20, 2.50],
                "WARN",
                f"Pitch ratio pt/do={pt_do:.3f} is outside typical TEMA added-mass validation range [1.20, 2.50].",
            )
        )

    return {
        "added_mass_coeff_cm": _round_norm(c_m, 4),
        "effective_mass_kg_m": _round_norm(m_eff, 4),
        "natural_frequency_hz": _round_norm(f_n, 2),
        "critical_velocity_m_s": _round_norm(v_crit, 3),
        "stability_ratio_rfe": _round_norm(r_fe, 4),
        "stability_status": status,
        "strouhal_number": _round_norm(strouhal, 4),
        "vortex_shedding_hz": _round_norm(f_vs, 2),
        "vortex_freq_ratio": _round_norm(freq_ratio, 4),
        "vortex_resonance_risk": vortex_risk,
        "governing_span_mm": _round_norm(gov_span_mm, 2),
        "governing_support_condition": gov_cond,
        "window_span_evaluated": eval_baffle_window,
        "validity_warnings": validity_warnings,
    }


_MATERIAL_ALLOWABLE_STRESS_MPA: Dict[str, tuple[float, List[tuple[float, float]]]] = {
    "copper": (220.0, [(20.0, 41.0), (100.0, 41.0), (150.0, 39.0), (200.0, 34.0), (220.0, 29.0)]),
    "304": (420.0, [(20.0, 137.0), (100.0, 137.0), (150.0, 129.0), (200.0, 121.0), (300.0, 110.0), (420.0, 102.0)]),
    "316l": (450.0, [(20.0, 115.0), (100.0, 115.0), (150.0, 107.0), (200.0, 100.0), (300.0, 91.0), (450.0, 84.0)]),
    "20#": (380.0, [(20.0, 130.0), (100.0, 130.0), (150.0, 127.0), (200.0, 122.0), (300.0, 110.0), (380.0, 95.0)]),
    "09crcusb": (400.0, [(20.0, 135.0), (100.0, 135.0), (150.0, 131.0), (200.0, 126.0), (300.0, 115.0), (400.0, 102.0)]),
}


def _interp_allowable_stress_mpa(mat_key: str, temp_c: float) -> tuple[float, float]:
    t_max, pts = _MATERIAL_ALLOWABLE_STRESS_MPA[mat_key]
    if temp_c < -40.0 or temp_c > t_max:
        raise ValueError(
            f"design_temp_c ({temp_c:.1f} C) exceeds allowable range [-40.0, {t_max:.1f}] C for material {mat_key!r}."
        )
    if temp_c <= pts[0][0]:
        return pts[0][1], t_max
    for idx in range(len(pts) - 1):
        t0, s0 = pts[idx]
        t1, s1 = pts[idx + 1]
        if t0 <= temp_c <= t1:
            frac = (temp_c - t0) / (t1 - t0)
            return s0 + frac * (s1 - s0), t_max
    return pts[-1][1], t_max


def calc_thin_wall_precheck(
    *,
    standard: str = "GB_T_150",
    material: str = "304",
    design_pressure_mpa: float,
    design_temp_c: float = 100.0,
    shell_id_mm: float,
    shell_thickness_mm: float,
    head_type: str = "ellipsoidal_2_1",
    head_thickness_mm: Optional[float] = None,
    weld_joint_efficiency: float = 0.85,
    corrosion_allowance_mm: float = 1.0,
    equipment_type: str = "shell_and_tube",
    dp_kpa: Optional[float] = None,
) -> Dict[str, Any]:
    """ASME Sec VIII Div.1 / GB/T 150 薄壁内压预校核（严禁替代法定压力容器设计签章，不含外压失稳）。"""
    if not isinstance(standard, str) or not isinstance(material, str) or not isinstance(head_type, str) or not isinstance(equipment_type, str):
        raise ValueError("standard, material, head_type, and equipment_type must be strings.")

    std_key = standard.strip().upper()
    if std_key not in ("ASME_VIII_DIV1", "GB_T_150"):
        raise ValueError(f"Unsupported standard {standard!r}; expected ASME_VIII_DIV1|GB_T_150.")

    mat_key = _normalize_material_key(material, "material")

    ht_key = head_type.strip().lower()
    if ht_key not in ("ellipsoidal_2_1", "flat_cover"):
        raise ValueError(f"Unsupported head_type {head_type!r}; expected ellipsoidal_2_1|flat_cover.")

    eq_key = equipment_type.strip().lower()
    p_mpa = _require_nonneg_float(design_pressure_mpa, "design_pressure_mpa")
    t_c = _require_finite(design_temp_c, "design_temp_c")
    d_i = _require_pos_float(shell_id_mm, "shell_id_mm")
    t_shell = _require_pos_float(shell_thickness_mm, "shell_thickness_mm")
    t_head = t_shell if head_thickness_mm is None else _require_pos_float(head_thickness_mm, "head_thickness_mm")
    e_weld = _require_pos_float(weld_joint_efficiency, "weld_joint_efficiency")
    if e_weld > 1.0:
        raise ValueError("weld_joint_efficiency must be within (0, 1].")
    ca = _require_nonneg_float(corrosion_allowance_mm, "corrosion_allowance_mm")
    dp_val = None if dp_kpa is None else _require_nonneg_float(dp_kpa, "dp_kpa")

    # 预热器常微压 < 0.1 MPa 与压降 < 100 kPa 硬门禁
    if eq_key == "preheater" and (p_mpa >= 0.1 or (dp_val is not None and dp_val >= 100.0)):
        raise ValueError(
            f"PREHEATER_REGULATORY_HARD_BLOCK: Preheater design_pressure_mpa={p_mpa:.4f} MPa / dp_kpa={dp_val} kPa violates < 0.1 MPa (< 100 kPa) non-statutory limit."
        )

    s_mpa, t_max_c = _interp_allowable_stress_mpa(mat_key, t_c)
    r_i = d_i / 2.0
    se = s_mpa * e_weld
    t_eff_shell = max(0.0, t_shell - ca)

    if std_key == "ASME_VIII_DIV1":
        denom_s = se - 0.6 * p_mpa
        denom_h = 2.0 * se - 0.2 * p_mpa
        if denom_s <= 0.0 or denom_h <= 0.0:
            raise ValueError("Design pressure exceeds thin-wall ASME membrane validity limit.")
        t_shell_req = (p_mpa * r_i) / denom_s + ca
        mawp_shell = (se * t_eff_shell) / (r_i + 0.6 * t_eff_shell)
        if ht_key == "ellipsoidal_2_1":
            t_head_req = (p_mpa * d_i) / denom_h + ca
        else:
            t_head_req = d_i * math.sqrt((0.33 * p_mpa) / se) + ca
    else:
        denom_s = 2.0 * se - p_mpa
        denom_h = 2.0 * se - 0.5 * p_mpa
        if denom_s <= 0.0 or denom_h <= 0.0:
            raise ValueError("Design pressure exceeds thin-wall GB/T 150 membrane validity limit.")
        t_shell_req = (p_mpa * d_i) / denom_s + ca
        mawp_shell = (2.0 * se * t_eff_shell) / (d_i + t_eff_shell)
        if ht_key == "ellipsoidal_2_1":
            t_head_req = (p_mpa * d_i) / denom_h + ca
        else:
            t_head_req = d_i * math.sqrt((0.33 * p_mpa) / se) + ca

    shell_pass = t_shell >= t_shell_req
    head_pass = t_head >= t_head_req
    overall_pass = shell_pass and head_pass
    is_micro = p_mpa < 0.1
    statutory_alert = (
        None
        if is_micro
        else f"STATUTORY PRESSURE ALERT: design_pressure_mpa={p_mpa:.3f} MPa >= 0.1 MPa enters TSG 21 / ASME Sec VIII / PED statutory pressure vessel scope."
    )

    validity_warnings: List[Dict[str, Any]] = []
    if (t_shell / r_i) > 0.5 or p_mpa > 0.385 * se:
        validity_warnings.append(
            _make_warning(
                "THICK_WALL_BEYOND_THIN_FORMULA",
                "t_shell_over_ri",
                t_shell / r_i,
                [0.0, 0.5],
                "WARN",
                f"Geometry/pressure (t/Ri={t_shell / r_i:.3f}, P={p_mpa:.3f} MPa vs 0.385*S*E={0.385 * se:.2f} MPa) exceeds thin-wall membrane limit.",
            )
        )
    if not shell_pass:
        validity_warnings.append(
            _make_warning(
                "SHELL_THICKNESS_UNDER_MIN",
                "shell_thickness_mm",
                t_shell,
                [t_shell_req, 1000.0],
                "BLOCK",
                f"Shell thickness {t_shell:.2f} mm < required {t_shell_req:.2f} mm.",
            )
        )
    if not head_pass:
        validity_warnings.append(
            _make_warning(
                "HEAD_THICKNESS_UNDER_MIN",
                "head_thickness_mm",
                t_head,
                [t_head_req, 1000.0],
                "BLOCK",
                f"Head thickness {t_head:.2f} mm < required {t_head_req:.2f} mm.",
            )
        )

    return {
        "standard": std_key,
        "material": material,
        "equipment_type": eq_key,
        "head_type": ht_key,
        "design_pressure_mpa": _round_norm(p_mpa, 4),
        "design_temp_c": _round_norm(t_c, 2),
        "max_allowable_temp_c": _round_norm(t_max_c, 1),
        "allowable_stress_mpa": _round_norm(s_mpa, 2),
        "weld_joint_efficiency": _round_norm(e_weld, 3),
        "corrosion_allowance_mm": _round_norm(ca, 2),
        "t_shell_req_mm": _round_norm(t_shell_req, 3),
        "t_head_req_mm": _round_norm(t_head_req, 3),
        "mawp_shell_mpa": _round_norm(mawp_shell, 4),
        "shell_pass": shell_pass,
        "head_pass": head_pass,
        "overall_pass": overall_pass,
        "is_atmospheric_micro_pressure": is_micro,
        "statutory_alert": statutory_alert,
        "disclaimer": (
            "ENGINEERING PRE-ESTIMATE ONLY — DOES NOT REPLACE STATUTORY PRESSURE VESSEL DESIGN STAMP "
            "(ASME Sec VIII / GB/T 150 / TSG 21). Internal-pressure membrane pre-check only; external-pressure/vacuum buckling is excluded."
        ),
        "disclaimer_zh": (
            "仅供工程预估校核参考，严禁替代法定压力容器设计签章与特种设备监检（仅含内压薄膜预估，未含外压/真空失稳校核）。"
        ),
        "validity_warnings": validity_warnings,
    }


def _evaluate_coil_point_feasibility(spec: Dict[str, Any]) -> Dict[str, Any]:
    """评估单点工况的热工性能与物理可行性边界。"""
    vib_span = spec.get("unsupported_span_mm")
    clean_spec = {k: v for k, v in spec.items() if k != "unsupported_span_mm"}
    try:
        res = rate_finned_coil(**clean_spec)
    except ValueError as exc:
        return {
            "feasible": False,
            "limiting_constraint": str(exc),
            "total_duty_kw": None,
            "air_pressure_drop_pa": None,
            "water_pressure_drop_kpa": None,
            "face_velocity_m_s": None,
            "tube_velocity_m_s": None,
            "air_outlet_c": None,
            "tube_outlet_c": None,
        }

    limiting: Optional[str] = None
    if res["surface_regime"] == "WET_DEHUMIDIFYING_COIL" and res["face_velocity_m_s"] > 2.6:
        limiting = "WET_CARRYOVER_GT_2_6_MS"
    elif any("EROSION-CORROSION" in a for a in res["alerts"]):
        limiting = "TUBE_EROSION_VELOCITY_EXCEEDED"
    elif any("LOW-VELOCITY" in a for a in res["alerts"]):
        limiting = "TUBE_LOW_VELOCITY_FOULING"
    elif clean_spec.get("equipment_type") == "preheater" and res["air_pressure_drop_pa"] >= 100000.0:
        limiting = "PREHEATER_DP_EXCEEDS_100KPA"

    if limiting is None and vib_span is not None:
        od = float(clean_spec.get("tube_od_mm", 21.3))
        wt = float(clean_spec.get("tube_wall_mm", 2.0))
        pt = float(clean_spec.get("tube_pitch_mm", 50.0))
        t_mat = str(clean_spec.get("tube_material", "304"))
        vib = calc_tube_vibration_tema(
            tube_od_mm=od,
            tube_wall_mm=wt,
            tube_pitch_mm=pt,
            unsupported_span_mm=float(vib_span),
            crossflow_velocity_m_s=float(res["face_velocity_m_s"]) * 1.5,
            shell_fluid_rho_kg_m3=1.2,
            tube_fluid_rho_kg_m3=1000.0,
            tube_material=t_mat,
        )
        if vib["stability_ratio_rfe"] >= 0.85:
            limiting = "TUBE_VIBRATION_RFE_FAIL"

    return {
        "feasible": limiting is None,
        "limiting_constraint": limiting,
        "total_duty_kw": res["total_duty_kw"],
        "air_pressure_drop_pa": res["air_pressure_drop_pa"],
        "water_pressure_drop_kpa": res["water_pressure_drop_kpa"],
        "face_velocity_m_s": res["face_velocity_m_s"],
        "tube_velocity_m_s": res["tube_velocity_m_s"],
        "air_outlet_c": res["air_outlet_c"],
        "tube_outlet_c": res["tube_outlet_c"],
    }


def sweep_parameter(
    base_spec: Dict[str, Any],
    param_name: str,
    values: List[float],
) -> Dict[str, Any]:
    """沿指定工程参数执行敏感性扫描并标注物理可行性边界。"""
    if not isinstance(base_spec, dict):
        raise ValueError("base_spec must be a dict.")
    if not isinstance(param_name, str) or not param_name.strip():
        raise ValueError("param_name must be a non-empty string.")
    if not isinstance(values, (list, tuple)) or len(values) == 0:
        raise ValueError("values must be a non-empty sequence.")

    p_name = param_name.strip()
    points: List[Dict[str, Any]] = []
    feasible_vals: List[float] = []
    for raw_v in values:
        val = _require_finite(raw_v, f"values[{p_name}]")
        spec_i = {**base_spec, p_name: val}
        ev = _evaluate_coil_point_feasibility(spec_i)
        if ev["feasible"]:
            feasible_vals.append(val)
        points.append({"value": val, **ev})

    feasible_bounds = [min(feasible_vals), max(feasible_vals)] if feasible_vals else None
    return {
        "param_name": p_name,
        "points": points,
        "feasible_count": len(feasible_vals),
        "total_count": len(points),
        "feasible_bounds": feasible_bounds,
    }


def analyze_operating_envelope(
    base_spec: Dict[str, Any],
    airflow_values: List[float],
    temp_values: List[float],
) -> Dict[str, Any]:
    """二维风量 × 入口温度工况包络分析（标记受限物理约束）。"""
    if not isinstance(base_spec, dict):
        raise ValueError("base_spec must be a dict.")
    if not airflow_values or not temp_values:
        raise ValueError("airflow_values and temp_values must be non-empty.")

    afs = [_require_finite(v, "airflow_values") for v in airflow_values]
    ts = [_require_finite(v, "temp_values") for v in temp_values]
    matrix: List[List[Dict[str, Any]]] = []
    feasible_count = 0
    total_count = 0
    for af in afs:
        row_cells: List[Dict[str, Any]] = []
        for t_in in ts:
            total_count += 1
            spec_ij = {**base_spec, "airflow_m3_h": af, "t_air_in_c": t_in}
            ev = _evaluate_coil_point_feasibility(spec_ij)
            if ev["feasible"]:
                feasible_count += 1
            row_cells.append(
                {
                    "airflow_m3_h": af,
                    "t_air_in_c": t_in,
                    "feasible": ev["feasible"],
                    "limiting_constraint": ev["limiting_constraint"],
                    "total_duty_kw": ev["total_duty_kw"],
                    "air_pressure_drop_pa": ev["air_pressure_drop_pa"],
                    "face_velocity_m_s": ev["face_velocity_m_s"],
                }
            )
        matrix.append(row_cells)

    return {
        "airflow_values": afs,
        "temp_values": ts,
        "matrix": matrix,
        "feasible_count": feasible_count,
        "total_count": total_count,
    }


def compare_experimental_data(
    base_spec: Dict[str, Any],
    records: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """将模型预测换热量/压降与台架试验实测数据进行误差对标分析（MAE/RMSE/MAPE）。"""
    if not isinstance(base_spec, dict):
        raise ValueError("base_spec must be a dict.")
    if not isinstance(records, (list, tuple)) or len(records) == 0:
        raise ValueError("records must be a non-empty list.")

    rows: List[Dict[str, Any]] = []
    abs_errs: List[float] = []
    sq_errs: List[float] = []
    pct_errs: List[float] = []
    dp_pct_errs: List[float] = []

    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            raise ValueError(f"records[{idx}] must be a dict.")
        meas_duty = _require_pos_float(rec.get("measured_duty_kw"), f"records[{idx}].measured_duty_kw")
        meas_dp_raw = rec.get("measured_air_dp_pa", rec.get("measured_dp_pa"))
        meas_dp = None if meas_dp_raw is None else _require_pos_float(meas_dp_raw, f"records[{idx}].measured_air_dp_pa")

        overrides = {
            k: v
            for k, v in rec.items()
            if k not in ("case_id", "measured_duty_kw", "measured_air_dp_pa", "measured_dp_pa", "unsupported_span_mm")
        }
        clean_base = {k: v for k, v in base_spec.items() if k != "unsupported_span_mm"}
        pred = rate_finned_coil(**{**clean_base, **overrides})
        pred_duty = float(pred["total_duty_kw"])
        pred_dp = float(pred["air_pressure_drop_pa"])

        err_kw = pred_duty - meas_duty
        abs_err = abs(err_kw)
        rel_err_pct = (abs_err / meas_duty) * 100.0
        abs_errs.append(abs_err)
        sq_errs.append(err_kw * err_kw)
        pct_errs.append(rel_err_pct)

        dp_rel_pct: Optional[float] = None
        if meas_dp is not None:
            dp_rel_pct = (abs(pred_dp - meas_dp) / meas_dp) * 100.0
            dp_pct_errs.append(dp_rel_pct)

        rows.append(
            {
                "case_id": str(rec.get("case_id", f"CASE-{idx + 1}")),
                "measured_duty_kw": _round_norm(meas_duty, 3),
                "predicted_duty_kw": _round_norm(pred_duty, 3),
                "abs_err_kw": _round_norm(abs_err, 3),
                "rel_err_pct": _round_norm(rel_err_pct, 2),
                "measured_air_dp_pa": None if meas_dp is None else _round_norm(meas_dp, 1),
                "predicted_air_dp_pa": _round_norm(pred_dp, 1),
                "dp_rel_err_pct": None if dp_rel_pct is None else _round_norm(dp_rel_pct, 2),
            }
        )

    n = len(rows)
    mae = sum(abs_errs) / n
    rmse = math.sqrt(sum(sq_errs) / n)
    mape = sum(pct_errs) / n
    max_rel = max(pct_errs)
    dp_mape = (sum(dp_pct_errs) / len(dp_pct_errs)) if dp_pct_errs else None

    return {
        "rows": rows,
        "duty_mae_kw": _round_norm(mae, 3),
        "duty_rmse_kw": _round_norm(rmse, 3),
        "duty_mape_pct": _round_norm(mape, 2),
        "duty_max_rel_err_pct": _round_norm(max_rel, 2),
        "dp_mape_pct": None if dp_mape is None else _round_norm(dp_mape, 2),
    }


def _fmt_csv_val(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, (int, float)):
        f = _norm_zero(float(v))
        return str(int(f)) if f.is_integer() else str(f)
    return str(v)


def export_sweep_csv(sweep_result: Dict[str, Any]) -> str:
    """将参数敏感性扫描结果导出为 CSV 字符串。"""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    p_name = sweep_result["param_name"]
    writer.writerow([
        p_name,
        "feasible",
        "limiting_constraint",
        "total_duty_kw",
        "air_pressure_drop_pa",
        "water_pressure_drop_kpa",
        "face_velocity_m_s",
        "tube_velocity_m_s",
        "air_outlet_c",
        "tube_outlet_c",
    ])
    for pt in sweep_result["points"]:
        writer.writerow([
            _fmt_csv_val(pt["value"]),
            _fmt_csv_val(pt["feasible"]),
            pt["limiting_constraint"] or "",
            _fmt_csv_val(pt["total_duty_kw"]),
            _fmt_csv_val(pt["air_pressure_drop_pa"]),
            _fmt_csv_val(pt["water_pressure_drop_kpa"]),
            _fmt_csv_val(pt["face_velocity_m_s"]),
            _fmt_csv_val(pt["tube_velocity_m_s"]),
            _fmt_csv_val(pt["air_outlet_c"]),
            _fmt_csv_val(pt["tube_outlet_c"]),
        ])
    return buf.getvalue()


def export_experimental_comparison_csv(comp_result: Dict[str, Any]) -> str:
    """将试验对标结果导出为 CSV 字符串。"""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow([
        "case_id",
        "measured_duty_kw",
        "predicted_duty_kw",
        "abs_err_kw",
        "rel_err_pct",
        "measured_air_dp_pa",
        "predicted_air_dp_pa",
        "dp_rel_err_pct",
    ])
    for r in comp_result["rows"]:
        writer.writerow([
            r["case_id"],
            _fmt_csv_val(r["measured_duty_kw"]),
            _fmt_csv_val(r["predicted_duty_kw"]),
            _fmt_csv_val(r["abs_err_kw"]),
            _fmt_csv_val(r["rel_err_pct"]),
            _fmt_csv_val(r["measured_air_dp_pa"]),
            _fmt_csv_val(r["predicted_air_dp_pa"]),
            _fmt_csv_val(r["dp_rel_err_pct"]),
        ])
    return buf.getvalue()


def export_experimental_comparison_json(comp_result: Dict[str, Any]) -> str:
    """将试验对标结果导出为规范化 JSON 字符串。"""
    return json.dumps(comp_result, ensure_ascii=False, indent=2)
