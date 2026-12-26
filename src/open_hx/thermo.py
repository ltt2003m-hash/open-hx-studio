"""Deterministic thermo-hydraulic heat-exchanger solver.

Includes:
- Counterflow, parallel-flow, and crossflow LMTD with symmetric continuous Bowman F-factor & Second-Law traps
- epsilon-NTU across counterflow, parallel, crossflow (unmixed/mixed), Shah & Sekulic (2003) multi-row cross-counterflow, and isothermal condensation
- Psychrometric moist-air wet-coil enthalpy method (ASHRAE 2021 Ch. 1 + Hyland-Wexler 1983) strictly obeying First & Second Laws
- IAPWS-IF97 Region 1 & Region 4 + IAPWS 2008/2011 water + Melinder (2010) ethylene glycol-water properties
- Tube-side VDI Heat Atlas Ch. G1 Gnielinski + Petukhov/Haaland/Colebrook rough-pipe friction + wall Pr correction
- Air-side Wang et al. (2000), Gray & Webb (1986), Briggs & Young (1963) + Robinson & Briggs (1966)
- Shell-side Bell-Delaware (Taborek 1983) + Kern (1950) Ch. 7
- Flow-induced vibration TEMA 10th Ed. RGP-RCB-4.53 + Connors (Kc=2.4) + Pettigrew & Taylor (1991/1994, Kc=3.0) damping & acoustic resonance
"""

from __future__ import annotations

import csv
import io
import json
import math
from typing import Any, Dict, List, Optional

from .fluid_props import (
    dry_air_properties,
    glycol_water_properties,
    hyland_wexler_dew_point_c,
    hyland_wexler_pws_kpa,
    if97_hfg_kj_kg,
    if97_psat_mpa,
    if97_tsat_c,
    saturated_vapor_density_kg_m3,
)
from .materials import get_material_props_at_temp, get_material_spec, resolve_material_key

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


def _normalize_material_key(val: Any, name: str = "material", *, strict_5alloy_mode: bool = False) -> str:
    return resolve_material_key(val, strict_5alloy_mode=strict_5alloy_mode, field_name=name)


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
    citation: str = "",
) -> Dict[str, Any]:
    """构建结构化物理适用域越界告警对象。"""
    return {
        "code": code,
        "parameter": parameter,
        "value": _norm_zero(round(float(value), 6)),
        "valid_range": [_norm_zero(float(valid_range[0])), _norm_zero(float(valid_range[1]))],
        "severity": severity,
        "citation": citation,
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


def _saturated_vapor_density(p_abs_mpa: float, t_sat_c: float) -> float:
    return saturated_vapor_density_kg_m3(p_abs_mpa, t_sat_c)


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
        if arr == "cross_counterflow":
            # Shah & Sekulic (2003), Ch. 3, Eq. (3.112) / Domingos (1969):
            # N-pass overall counterflow with each pass crossflow (unmixed air / mixed tube-row)
            ntu_p = ntu_v / rows_i
            eps_p = (1.0 / cr) * (1.0 - math.exp(-cr * (1.0 - math.exp(-ntu_p))))
            if abs(1.0 - cr) < 1e-5:
                return (rows_i * eps_p) / (1.0 + (rows_i - 1) * eps_p)
            ratio = (1.0 - eps_p * cr) / max(1e-12, 1.0 - eps_p)
            rn = ratio ** rows_i
            return (rn - 1.0) / (rn - cr)
        if abs(1.0 - cr) < 1e-5:
            return ntu_v / (1.0 + ntu_v)
        return (1.0 - math.exp(-ntu_v * (1.0 - cr))) / (1.0 - cr * math.exp(-ntu_v * (1.0 - cr)))

    raise ValueError(f"Unsupported flow_arrangement: {flow_arrangement!r}")


def _buck_sat_vapor_pressure_kpa(temp_c: float) -> float:
    return hyland_wexler_pws_kpa(temp_c)


def _sat_humidity_ratio(temp_c: float, p_kpa: float, rh_frac: float = 1.0) -> float:
    pws = hyland_wexler_pws_kpa(temp_c)
    pw = min(p_kpa * 0.95, rh_frac * pws)
    return 0.621945 * pw / max(1e-6, p_kpa - pw)


def _moist_air_enthalpy_kj_kg(temp_c: float, w: float) -> float:
    cp_da_kj = dry_air_properties(temp_c)["cp_kj_kg_k"]
    return cp_da_kj * temp_c + w * (2501.0 + 1.86 * temp_c)


def _dew_point_from_pw_kpa(pw_kpa: float) -> float:
    return hyland_wexler_dew_point_c(pw_kpa)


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


def _liquid_properties(
    temp_c: float,
    glycol_wt_pct: float = 0.0,
    strict_domain_check: bool = False,
) -> Dict[str, Any]:
    t = _require_finite(temp_c, "liquid_mean_temp_c")
    return glycol_water_properties(t, glycol_wt_pct, strict_domain_check=strict_domain_check)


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
    pr_wall: Optional[float] = None,
    strict_domain_check: bool = False,
    strict_5alloy_mode: bool = False,
) -> Dict[str, Any]:
    """VDI Heat Atlas (2nd Ed.) Ch. G1 Gnielinski (1976) 管程传热系数、Petukhov/Haaland/Colebrook 摩阻、壁温Pr修正与冲蚀校核。"""
    mat_key = _normalize_material_key(tube_material, "tube_material", strict_5alloy_mode=strict_5alloy_mode)

    if not isinstance(friction_model, str):
        raise ValueError("friction_model must be a string.")
    f_model = friction_model.strip().lower()
    if f_model not in ("petukhov", "haaland", "colebrook"):
        raise ValueError(f"Unsupported friction_model {friction_model!r}; expected petukhov|haaland|colebrook.")
    if not isinstance(apply_entrance_factor, bool) or not isinstance(strict_domain_check, bool):
        raise ValueError("apply_entrance_factor and strict_domain_check must be booleans.")
    pr_w = None if pr_wall is None else _require_pos_float(pr_wall, "pr_wall")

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
    props = _liquid_properties(liquid_mean_temp_c, glycol_wt_pct, strict_domain_check=strict_domain_check)
    pr_wall_corr = ((props["prandtl"] / pr_w) ** 0.11) if pr_w is not None else 1.0
    q_m3_s = q_m3h / 3600.0
    mat_spec = get_material_spec(mat_key)
    v_min, v_max = float(mat_spec["velocity_min_m_s"]), float(mat_spec["velocity_max_m_s"])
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
        nu_t *= pr_wall_corr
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
            nu_i = _laminar_nu(re_i, pass_len_m, pr_i) * pr_wall_corr
            regime = "LAMINAR_LOW_HTC_RISK"
        elif re_i < 4000.0:
            alpha = (re_i - 2300.0) / 1700.0
            f_lam_2300 = 64.0 / 2300.0
            nu_lam_2300 = _laminar_nu(2300.0, pass_len_m, pr_i) * pr_wall_corr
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

    validity_warnings: List[Dict[str, Any]] = list(props.get("validity_warnings", []))
    if re_raw < 2300.0:
        validity_warnings.append(
            _make_warning(
                "RE_LOW_LAMINAR",
                "reynolds_inside",
                re_raw,
                [3000.0, 5000000.0],
                "WARN",
                f"Tube-side Reynolds number {re_raw:.1f} < 2300 (laminar regime; Gnielinski correlation requires turbulent flow).",
                "VDI Heat Atlas (2nd Ed.), Ch. G1",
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
                "VDI Heat Atlas (2nd Ed.), Ch. G1",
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
                "VDI Heat Atlas (2nd Ed.), Ch. G1",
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
                "VDI Heat Atlas (2nd Ed.), Ch. G1",
            )
        )

    if strict_domain_check and validity_warnings:
        raise ValueError(f"STRICT_DOMAIN_CHECK_BLOCK: {validity_warnings[0]['message']}")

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
        "pr_wall_correction": _round_norm(pr_wall_corr, 4),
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
    strict_domain_check: bool = False,
) -> Dict[str, Any]:
    """Gray & Webb (1986) 平直套片翅片管空气侧传热 j 因子与叠加摩擦系数 f 关联式。"""
    if not isinstance(strict_domain_check, bool):
        raise ValueError("strict_domain_check must be a boolean.")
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

    if strict_domain_check and validity_warnings:
        raise ValueError(f"STRICT_DOMAIN_CHECK_BLOCK: {validity_warnings[0]['message']}")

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


def calc_airside_wang_2000(
    *,
    tube_od_mm: float,
    tube_pitch_mm: float,
    row_pitch_mm: Optional[float] = None,
    fin_od_mm: float,
    fin_pitch_mm: float,
    fin_thickness_mm: float,
    rows: int,
    re_dc: Optional[float] = None,
    re_d: Optional[float] = None,
    rho_air_kg_m3: float = 1.2,
    u_max_m_s: float = 5.0,
    sigma: Optional[float] = None,
    pr_air: float = 0.708,
    cp_air_j_kg_k: float = 1006.1,
    finned_length_mm: float = 1200.0,
    finned_height_mm: float = 800.0,
    tubes_per_row: Optional[int] = None,
    strict_domain_check: bool = False,
) -> Dict[str, Any]:
    """Wang, Chi & Chang (2000), Int. J. Heat Mass Transfer 43(15): 2693-2700, Eqs. (10)-(18).

    Plain fin-and-tube air-side Colburn j-factor and Fanning friction factor f based on
    fin collar outside diameter Dc = d_o + 2 * t_f and hydraulic diameter D_h.
    """
    if not isinstance(strict_domain_check, bool):
        raise ValueError("strict_domain_check must be a boolean.")
    od = _require_pos_float(tube_od_mm, "tube_od_mm")
    pt = _require_pos_float(tube_pitch_mm, "tube_pitch_mm")
    fod = _require_pos_float(fin_od_mm, "fin_od_mm")
    fp = _require_pos_float(fin_pitch_mm, "fin_pitch_mm")
    ft = _require_pos_float(fin_thickness_mm, "fin_thickness_mm")
    rows_i = _require_pos_int(rows, "rows", min_val=1)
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

    dc = od + 2.0 * ft
    if dc >= pt:
        raise ValueError(f"Fin collar OD Dc ({dc:.2f} mm) must be < tube_pitch_mm ({pt:.2f} mm).")

    if re_dc is not None:
        re_dc_v = _require_pos_float(re_dc, "re_dc")
    elif re_d is not None:
        re_dc_v = _require_pos_float(re_d, "re_d") * (dc / od)
    else:
        raise ValueError("Provide either re_dc or re_d for calc_airside_wang_2000.")

    # Compact plain-fin hydraulic diameter D_h = 4 * A_min * L_row / A_tot_1row (mm)
    a_min_unit = (pt - dc) * (fp - ft)
    a_tot_1row = 2.0 * (pt * pl - 0.25 * math.pi * (dc ** 2)) + math.pi * dc * (fp - ft)
    dh_mm = (4.0 * a_min_unit * pl) / max(1e-9, a_tot_1row)

    ln_re = math.log(max(10.0, re_dc_v))
    if rows_i == 1:
        p1 = 1.9 - 0.23 * ln_re
        p2 = -0.236 + 0.126 * ln_re
        j_val = (
            0.108
            * (re_dc_v ** -0.29)
            * ((pt / pl) ** p1)
            * ((fp / dc) ** -1.084)
            * ((fp / dh_mm) ** -0.786)
            * ((fp / pt) ** p2)
        )
    else:
        p3 = -0.361 - (0.042 * rows_i) / ln_re + 0.158 * math.log(rows_i * ((fp / dc) ** 0.41))
        p4 = -1.224 - (0.076 * ((pl / dh_mm) ** 1.42)) / ln_re
        p5 = -0.083 + (0.058 * rows_i) / ln_re
        p6 = -5.735 + 1.21 * math.log(re_dc_v / rows_i)
        j_val = (
            0.086
            * (re_dc_v ** p3)
            * (rows_i ** p4)
            * ((fp / dc) ** p5)
            * ((fp / dh_mm) ** p6)
            * ((fp / pt) ** -0.93)
        )

    f1 = -0.764 + 0.739 * (pt / pl) + 0.177 * (fp / dc) - 0.00758 / rows_i
    f2 = -15.689 + 64.021 / ln_re
    f3 = 1.696 - 15.695 / ln_re
    f_val = 0.0267 * (re_dc_v ** f1) * ((pt / pl) ** f2) * ((fp / dc) ** f3)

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
    a_tot_over_a_min = (total_tubes * l_m * total_per_m) / (sig_v * l_m * h_m)

    h_air = j_val * rho_v * u_v * cp_v * (pr_v ** (-2.0 / 3.0))
    dp_air_pa = f_val * a_tot_over_a_min * 0.5 * rho_v * (u_v ** 2)

    validity_warnings: List[Dict[str, Any]] = []
    if re_dc_v < 300.0 or re_dc_v > 10000.0:
        validity_warnings.append(
            _make_warning(
                "WANG_RE_OUT_OF_RANGE",
                "re_dc",
                re_dc_v,
                [300.0, 10000.0],
                "WARN",
                f"Air-side Re_Dc={re_dc_v:.1f} is outside Wang et al. (2000) valid range [300, 10000].",
                "Wang, Chi & Chang (2000), Int. J. Heat Mass Transfer 43: 2693-2700",
            )
        )
    if (pt / dc) < 1.4 or (pt / dc) > 4.0:
        validity_warnings.append(
            _make_warning(
                "WANG_PT_DC_OUT_OF_RANGE",
                "pt_over_dc",
                pt / dc,
                [1.4, 4.0],
                "WARN",
                f"Transverse pitch ratio Pt/Dc={pt / dc:.3f} is outside Wang et al. (2000) range [1.4, 4.0].",
                "Wang, Chi & Chang (2000)",
            )
        )
    if (fp / dc) < 0.08 or (fp / dc) > 0.90:
        validity_warnings.append(
            _make_warning(
                "WANG_FP_DC_OUT_OF_RANGE",
                "fp_over_dc",
                fp / dc,
                [0.08, 0.90],
                "WARN",
                f"Fin pitch ratio Fp/Dc={fp / dc:.3f} is outside Wang et al. (2000) range [0.08, 0.90].",
                "Wang, Chi & Chang (2000)",
            )
        )

    if strict_domain_check and validity_warnings:
        raise ValueError(f"STRICT_DOMAIN_CHECK_BLOCK: {validity_warnings[0]['message']}")

    return {
        "collar_diameter_mm": _round_norm(dc, 3),
        "hydraulic_diameter_mm": _round_norm(dh_mm, 4),
        "re_dc": _round_norm(re_dc_v, 2),
        "re_regime_split": "low_re_lt_1000" if re_dc_v < 1000.0 else "high_re_ge_1000",
        "j": _round_norm(j_val, 7),
        "f": _round_norm(f_val, 7),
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
    strict_domain_check: bool = False,
    strict_5alloy_mode: bool = False,
) -> Dict[str, Any]:
    """蒸汽/热水/表冷翅片管换热器空气侧与管内耦合热工水力校核（含 ASHRAE 变温物性、5 材质 SSOT k(T)/alpha(T) 与第一/二定律守恒校核）。"""
    if not isinstance(air_correlation, str) or not isinstance(equipment_type, str):
        raise ValueError("air_correlation and equipment_type must be strings.")
    if not isinstance(strict_domain_check, bool) or not isinstance(strict_5alloy_mode, bool):
        raise ValueError("strict_domain_check and strict_5alloy_mode must be booleans.")
    t_key = _normalize_material_key(tube_material, "tube_material", strict_5alloy_mode=strict_5alloy_mode)
    f_key = _normalize_material_key(fin_material, "fin_material", strict_5alloy_mode=strict_5alloy_mode)
    bond_key = _normalize_fin_bond(fin_bond_method)
    corr_key = air_correlation.strip().lower()
    eq_key = equipment_type.strip().lower()
    if corr_key not in ("briggs_young", "gray_webb", "wang_2000"):
        raise ValueError(f"Unsupported air_correlation {air_correlation!r}; expected briggs_young|gray_webb|wang_2000.")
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
            strict_domain_check=strict_domain_check,
            strict_5alloy_mode=strict_5alloy_mode,
        )
        inside_htc = float(tubeside["inside_htc_gnielinski_w_m2k"])
        liq_cp = float(tubeside["fluid_properties"]["cp_kj_kg_k"])
        m_liq_kg_s = (q_liq / 3600.0) * float(tubeside["fluid_properties"]["density_kg_m3"])

    # 湿空气入口物性与饱和分压硬边界校验 (ASHRAE 2021 Ch. 1 + Hyland-Wexler 1983)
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

    # 空气侧几何与传热/压降求解（Wang 2000 / Gray-Webb / Briggs-Young）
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
    air_props = dry_air_properties(air_mean_c, p_kpa, strict_domain_check=strict_domain_check)
    rho_air = air_props["rho_kg_m3"]
    mu_air = air_props["mu_pa_s"]
    k_air = air_props["k_w_mk"]
    pr_air = air_props["prandtl"]
    cp_air_j = air_props["cp_j_kg_k"]
    cp_da_kj = air_props["cp_kj_kg_k"]
    c_air_kw_k = m_da_kg_s * (cp_da_kj + 1.86 * w_in)

    face_area_m2 = l_m * h_m
    u_face = (v_air / 3600.0) / face_area_m2
    eff_fin_span_m = max(0.0, min(df_m, pt_m) - do_m)
    sigma = max(0.12, 1.0 - (do_m / pt_m) - (eff_fin_span_m / pt_m) * (tf_m / pf_m))
    u_max = u_face / sigma
    re_d = max(100.0, rho_air * u_max * do_m / mu_air)

    air_warnings: List[Dict[str, Any]] = list(air_props["validity_warnings"])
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
            cp_air_j_kg_k=cp_air_j,
            finned_length_mm=fl,
            finned_height_mm=fh,
            tubes_per_row=tubes_per_row,
        )
        h_air = float(gw["air_htc_w_m2k"])
        dp_air_pa = float(gw["air_pressure_drop_pa"])
        air_warnings.extend(gw["validity_warnings"])
    elif corr_key == "wang_2000":
        wg = calc_airside_wang_2000(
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
            cp_air_j_kg_k=cp_air_j,
            finned_length_mm=fl,
            finned_height_mm=fh,
            tubes_per_row=tubes_per_row,
        )
        h_air = float(wg["air_htc_w_m2k"])
        dp_air_pa = float(wg["air_pressure_drop_pa"])
        air_warnings.extend(wg["validity_warnings"])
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
                    "Briggs & Young (1963)",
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
                    "Briggs & Young (1963)",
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
                    "Briggs & Young (1963)",
                )
            )

    t_wall_est = 0.5 * (t_tube_eff + air_mean_c)
    fin_mat_props = get_material_props_at_temp(f_key, air_mean_c, clamp_temp=True)
    tube_mat_props = get_material_props_at_temp(t_key, t_wall_est, clamp_temp=True)
    k_fin = fin_mat_props["k_w_mk"]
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
    if op_temp > tube_mat_props["max_temp_c"]:
        alerts.append(
            f"TUBE MATERIAL THERMAL LIMIT: Operating temp {op_temp:.1f} C exceeds {t_key} T_max ({tube_mat_props['max_temp_c']:.0f} C)."
        )
    if op_temp > fin_mat_props["max_temp_c"]:
        alerts.append(
            f"FIN MATERIAL THERMAL LIMIT: Operating temp {op_temp:.1f} C exceeds {f_key} T_max ({fin_mat_props['max_temp_c']:.0f} C)."
        )

    k_tube = tube_mat_props["k_w_mk"]
    tube_thermal_expansion_mm = tube_mat_props["alpha_1e6_k"] * 1e-6 * (t_wall_est - 20.0) * fl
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
        q_hot_kw = (steam_cond_kg_h / 3600.0) * h_fg
        q_cold_kw = c_air_kw_k * (t_air_out - t_air)
        dt_min_c = min(t_tube_eff - t_air, t_tube_eff - t_air_out)
        s_gen_kw_k = c_air_kw_k * math.log((t_air_out + 273.15) / (t_air + 273.15)) - q_total_kw / (t_tube_eff + 273.15)
        mass_balance_rel_err = 0.0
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
            q_hot_kw = c_air_kw_k * (t_air - t_air_out) if is_cooling else c_liq_kw_k * (t_tube_eff - t_tube_out)
            q_cold_kw = c_liq_kw_k * (t_tube_out - t_tube_eff) if is_cooling else c_air_kw_k * (t_air_out - t_air)
            if flow_arr == "parallelflow":
                dt_min_c = min(abs(t_air - t_tube_eff), abs(t_air_out - t_tube_out))
            else:
                dt_min_c = min(abs(t_air - t_tube_out), abs(t_air_out - t_tube_eff))
            s_gen_kw_k = (
                c_air_kw_k * math.log((t_air_out + 273.15) / (t_air + 273.15))
                + c_liq_kw_k * math.log((t_tube_out + 273.15) / (t_tube_eff + 273.15))
            )
            mass_balance_rel_err = 0.0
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
            rh_out_bound = max(0.95, min(1.0, rh_in / 100.0))
            for _ in range(8):
                w_s_sat = _sat_humidity_ratio(t_s, p_kpa, 1.0)
                h_sat_s = _moist_air_enthalpy_kj_kg(t_s, w_s_sat)
                dt_s = max(0.5, t_s - t_tube_eff)
                c_sat = max(cp_da_kj, (h_sat_s - h_sat_t) / dt_s)
                c_air_eff = m_da_kg_s * c_sat
                c_min_w = min(c_air_eff, c_liq_kw_k)
                c_max_w = max(c_air_eff, c_liq_kw_k)
                r_air_wet = (1.0 / (eta_overall * h_air)) * (cp_da_kj / c_sat)
                u_wet = 1.0 / (r_air_wet + 1.8e-4 + finning_ratio * (rc_eff + r_wall + r_inside))
                ua_wet_kw_k = (u_wet * ext_area_m2) / 1000.0
                ntu_w = ua_wet_kw_k / c_min_w
                eff_h = calc_epsilon_ntu(ntu_w, c_min_w / c_max_w, flow_arr, rows=rows_i)

                q_potential = min(q_max_air, q_max_liq)
                q_cand = eff_h * (c_min_w / c_air_eff) * q_max_air
                if flow_arr == "parallelflow":
                    q_par_cap = 0.995 * (c_air_eff * c_liq_kw_k / (c_air_eff + c_liq_kw_k)) * (t_air - t_tube_eff)
                    q_total_kw = max(0.0, min(q_cand, q_potential * 0.995, q_par_cap))
                else:
                    q_total_kw = max(0.0, min(q_cand, q_potential * 0.995))

                h_out = h_in - q_total_kw / m_da_kg_s
                t_air_out, w_out = _solve_wet_outlet_state(h_out, w_in, t_tube_eff + 0.05, t_air, p_kpa, rh_out_bound)
                t_tube_out_tmp = t_tube_eff + q_total_kw / c_liq_kw_k
                if flow_arr == "parallelflow" and t_tube_out_tmp >= t_air_out - 0.05:
                    q_lo, q_hi = 0.0, q_total_kw
                    for _b in range(30):
                        qm = 0.5 * (q_lo + q_hi)
                        ta_m, _ = _solve_wet_outlet_state(h_in - qm / m_da_kg_s, w_in, t_tube_eff + 0.05, t_air, p_kpa, rh_out_bound)
                        tw_m = t_tube_eff + qm / c_liq_kw_k
                        if ta_m - tw_m > 0.15:
                            q_lo = qm
                        else:
                            q_hi = qm
                    q_total_kw = q_lo
                    h_out = h_in - q_total_kw / m_da_kg_s
                    t_air_out, w_out = _solve_wet_outlet_state(h_out, w_in, t_tube_eff + 0.05, t_air, p_kpa, rh_out_bound)
                t_s = max(t_tube_eff + 0.5, 0.5 * (t_tube_eff + t_air_out))

            eff = eff_h
            h_out_actual = _moist_air_enthalpy_kj_kg(t_air_out, w_out)
            q_total_kw = max(0.0, m_da_kg_s * (h_in - h_out_actual))
            q_ceiling = min(q_max_air, q_max_liq) * 0.995
            if q_total_kw > q_ceiling:
                t_air_out, w_out = _solve_wet_outlet_state(
                    h_in - q_ceiling / m_da_kg_s, w_in, t_tube_eff + 0.05, t_air, p_kpa, rh_out_bound
                )
                h_out_actual = _moist_air_enthalpy_kj_kg(t_air_out, w_out)
                q_total_kw = max(0.0, m_da_kg_s * (h_in - h_out_actual))
            q_sensible_kw = min(q_total_kw, max(0.0, m_da_kg_s * (cp_da_kj + 1.86 * w_in) * (t_air - t_air_out)))
            q_latent_kw = max(0.0, q_total_kw - q_sensible_kw)
            t_tube_out = t_tube_eff + q_total_kw / c_liq_kw_k
            air_cond_kg_h = max(0.0, m_da_kg_s * (w_in - w_out) * 3600.0)
            dp_air_pa *= 1.18  # McQuiston wet-surface film air-side pressure drop multiplier
            if u_face > 2.6:
                alerts.append(f"CARRYOVER RISK: Wet-coil face velocity {u_face:.2f} m/s > 2.6 m/s.")
            regime = "WET_DEHUMIDIFYING_COIL"
            q_hot_kw = q_total_kw
            q_cold_kw = c_liq_kw_k * (t_tube_out - t_tube_eff)
            if flow_arr == "parallelflow":
                dt_min_c = min(t_air - t_tube_eff, t_air_out - t_tube_out)
            else:
                dt_min_c = min(t_air - t_tube_out, t_air_out - t_tube_eff)
            t_air_lm_k = (
                (t_air - t_air_out) / math.log((t_air + 273.15) / (t_air_out + 273.15))
                if abs(t_air - t_air_out) > 1e-6
                else (t_air + 273.15)
            )
            s_gen_kw_k = c_liq_kw_k * math.log((t_tube_out + 273.15) / (t_tube_eff + 273.15)) - (q_total_kw / t_air_lm_k)
            cond_expected = max(0.0, m_da_kg_s * (w_in - w_out) * 3600.0)
            mass_balance_rel_err = abs(air_cond_kg_h - cond_expected) / max(1.0, m_da_kg_s * 3600.0)
        steam_cond_kg_h = 0.0

    shr = max(0.0, min(1.0, q_sensible_kw / q_total_kw)) if q_total_kw > 0.0 else 1.0
    if eq_key == "preheater" and dp_air_pa >= min(100.0, max_air_dp) * 1000.0:
        raise ValueError(
            f"PREHEATER_DP_EXCEEDS_100KPA: Preheater air-side pressure drop {dp_air_pa / 1000.0:.2f} kPa >= {min(100.0, max_air_dp):.1f} kPa regulatory limit."
        )

    first_law_rel_err = abs(q_hot_kw - q_cold_kw) / max(1e-9, q_total_kw)
    first_law_pass = first_law_rel_err <= 1e-6
    second_law_pass = (dt_min_c > 0.0) and (0.0 <= eff <= 1.0) and (s_gen_kw_k >= -1e-9)
    mass_balance_pass = mass_balance_rel_err <= 1e-6
    momentum_dp_positive = (dp_air_pa > 0.0) and (mode == "saturated_steam" or float(tubeside["water_pressure_drop_kpa"]) > 0.0)
    conservation_audit = {
        "first_law_rel_err": _round_norm(first_law_rel_err, 10),
        "first_law_pass": first_law_pass,
        "second_law_dt_min_c": _round_norm(dt_min_c, 4),
        "second_law_s_gen_kw_k": _round_norm(s_gen_kw_k, 6),
        "second_law_pass": second_law_pass,
        "mass_balance_rel_err": _round_norm(mass_balance_rel_err, 10),
        "mass_balance_pass": mass_balance_pass,
        "momentum_dp_positive": momentum_dp_positive,
        "all_passed": first_law_pass and second_law_pass and mass_balance_pass and momentum_dp_positive,
    }

    all_warnings = air_warnings + list(tubeside.get("validity_warnings", []))
    if strict_domain_check and all_warnings:
        raise ValueError(f"STRICT_DOMAIN_CHECK_BLOCK: {all_warnings[0]['message']}")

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
        "k_tube_w_mk": _round_norm(k_tube, 2),
        "k_fin_w_mk": _round_norm(k_fin, 2),
        "tube_thermal_expansion_mm": _round_norm(tube_thermal_expansion_mm, 4),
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
        "conservation_audit": conservation_audit,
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
    strict_domain_check: bool = False,
) -> Dict[str, Any]:
    """Bell-Delaware (1963) / Taborek (1983) 壳程传热与压降完整关联式（含 Jc/Jl/Jb/Js/Jr 与 Rl/Rb/Rs）。

    注：Sieder-Tate 黏度修正项 (mu_s/mu_w)^0.14 主要适用于液相；当省略 mu_wall_pa_s 时默认等温/气相壁温比=1.0。
    """
    if not isinstance(strict_domain_check, bool):
        raise ValueError("strict_domain_check must be a boolean.")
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

    if strict_domain_check and validity_warnings:
        raise ValueError(f"STRICT_DOMAIN_CHECK_BLOCK: {validity_warnings[0]['message']}")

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


def calc_shellside_kern(
    *,
    di_mm: float,
    tube_od_mm: float,
    tube_pitch_mm: float,
    layout_angle_deg: int = 30,
    baffle_spacing_mm: float,
    n_baffles: int,
    mass_flow_kg_s: float,
    rho_kg_m3: float,
    cp_kj_kg_k: float,
    mu_pa_s: float,
    k_w_mk: float,
    mu_wall_pa_s: Optional[float] = None,
    strict_domain_check: bool = False,
) -> Dict[str, Any]:
    """D.Q. Kern (1950), Process Heat Transfer, Ch. 7 shell-side heat transfer & pressure drop correlation.

    Formulas (25% baffle cut benchmark):
    - D_e (square 90/45 deg) = 4*(P_t^2 - pi/4 * d_o^2) / (pi * d_o)
    - D_e (triangular 30 deg) = 4*(sqrt(3)/4 * P_t^2 - pi/8 * d_o^2) / (pi/2 * d_o)
    - S_m = D_s * (P_t - d_o) * L_bc / P_t
    - j_H = 0.36 * Re_s^0.55  (2000 <= Re_s <= 1e6), h_s = j_H * (k / D_e) * Pr^(1/3) * (mu / mu_w)^0.14
    - f_s = exp(0.576 - 0.19 * ln(Re_s)), dP_s = f_s * G_s^2 * D_s * (N_b + 1) / (2 * rho * D_e * phi_s)
    """
    if not isinstance(strict_domain_check, bool):
        raise ValueError("strict_domain_check must be a boolean.")
    di = _require_pos_float(di_mm, "di_mm")
    od = _require_pos_float(tube_od_mm, "tube_od_mm")
    pt = _require_pos_float(tube_pitch_mm, "tube_pitch_mm")
    if pt <= od:
        raise ValueError(f"tube_pitch_mm ({pt}) must exceed tube_od_mm ({od}).")
    angle = _require_pos_int(layout_angle_deg, "layout_angle_deg", min_val=30)
    if angle not in (30, 45, 90):
        raise ValueError(f"layout_angle_deg must be one of {{30, 45, 90}} (got {layout_angle_deg!r}).")
    l_bc_mm = _require_pos_float(baffle_spacing_mm, "baffle_spacing_mm")
    nb = _require_pos_int(n_baffles, "n_baffles", min_val=1)
    m_dot = _require_pos_float(mass_flow_kg_s, "mass_flow_kg_s")
    rho = _require_pos_float(rho_kg_m3, "rho_kg_m3")
    cp = _require_pos_float(cp_kj_kg_k, "cp_kj_kg_k")
    mu = _require_pos_float(mu_pa_s, "mu_pa_s")
    k_f = _require_pos_float(k_w_mk, "k_w_mk")
    mu_w = mu if mu_wall_pa_s is None else _require_pos_float(mu_wall_pa_s, "mu_wall_pa_s")

    d_s = di / 1000.0
    d_o = od / 1000.0
    p_t = pt / 1000.0
    l_bc = l_bc_mm / 1000.0

    if angle == 30:
        d_e = 4.0 * ((math.sqrt(3.0) / 4.0) * (p_t ** 2) - (math.pi / 8.0) * (d_o ** 2)) / (0.5 * math.pi * d_o)
    else:
        d_e = 4.0 * ((p_t ** 2) - (math.pi / 4.0) * (d_o ** 2)) / (math.pi * d_o)

    clearance = p_t - d_o
    s_m = d_s * clearance * l_bc / p_t
    g_s = m_dot / s_m
    v_cross = g_s / rho
    re_s = d_e * g_s / mu
    pr_s = (cp * 1000.0) * mu / k_f
    phi_s = (mu / mu_w) ** 0.14

    j_h = 0.36 * (re_s ** 0.55)
    h_s = j_h * (k_f / d_e) * (pr_s ** (1.0 / 3.0)) * phi_s

    f_s = math.exp(0.576 - 0.19 * math.log(max(10.0, re_s)))
    dp_s_pa = (f_s * (g_s ** 2) * d_s * (nb + 1)) / (2.0 * rho * d_e * phi_s)
    dp_s_kpa = dp_s_pa / 1000.0

    validity_warnings: List[Dict[str, Any]] = []
    if re_s < 2000.0 or re_s > 1.0e6:
        validity_warnings.append(
            _make_warning(
                "KERN_RE_OUT_OF_RANGE",
                "reynolds_shell",
                re_s,
                [2000.0, 1000000.0],
                "WARN",
                f"Kern shell-side Re_s={re_s:.1f} is outside valid domain [2000, 1e6].",
                "D.Q. Kern (1950), Process Heat Transfer, Ch. 7",
            )
        )
    pt_do = p_t / d_o
    if pt_do < 1.20 or pt_do > 2.50:
        validity_warnings.append(
            _make_warning(
                "KERN_PT_DO_OUT_OF_RANGE",
                "pt_over_do",
                pt_do,
                [1.20, 2.50],
                "WARN",
                f"Pitch ratio pt/do={pt_do:.3f} is outside typical Kern tube-bank range [1.20, 2.50].",
                "D.Q. Kern (1950), Process Heat Transfer, Ch. 7",
            )
        )

    if strict_domain_check and validity_warnings:
        raise ValueError(f"STRICT_DOMAIN_CHECK_BLOCK: {validity_warnings[0]['message']}")

    return {
        "equivalent_diameter_mm": _round_norm(d_e * 1000.0, 3),
        "crossflow_area_m2": _round_norm(s_m, 6),
        "mass_flux_kg_m2s": _round_norm(g_s, 3),
        "crossflow_velocity_m_s": _round_norm(v_cross, 4),
        "reynolds_shell": _round_norm(re_s, 2),
        "prandtl_shell": _round_norm(pr_s, 3),
        "j_h": _round_norm(j_h, 4),
        "f_kern": _round_norm(f_s, 6),
        "shell_htc_w_m2k": _round_norm(h_s, 2),
        "shell_pressure_drop_kpa": _round_norm(dp_s_kpa, 4),
        "validity_warnings": validity_warnings,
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
    design_temp_c: float = 20.0,
    youngs_modulus_gpa: Optional[float] = None,
    tube_density_kg_m3: Optional[float] = None,
    support_condition: str = "fixed_pinned",
    connors_k: float = 2.4,
    log_decrement: Optional[float] = None,
    eval_baffle_window: bool = False,
    baffle_thickness_mm: float = 10.0,
    n_spans: int = 4,
    shell_fluid_mu_pa_s: Optional[float] = None,
    shell_id_mm: Optional[float] = None,
    speed_of_sound_m_s: Optional[float] = None,
    strict_domain_check: bool = False,
    strict_5alloy_mode: bool = False,
) -> Dict[str, Any]:
    """TEMA 10th Ed. RGP-RCB-4.53、Connors (Kc=2.4) 与 Pettigrew & Taylor (1991/1994, Kc=3.0) 阻尼分解、E(T)/alpha(T)、声学驻波及 Strouhal 涡激校核。"""
    if not isinstance(support_condition, str):
        raise ValueError("support_condition must be a string.")
    if not isinstance(eval_baffle_window, bool) or not isinstance(strict_domain_check, bool) or not isinstance(strict_5alloy_mode, bool):
        raise ValueError("eval_baffle_window, strict_domain_check, and strict_5alloy_mode must be booleans.")
    mat_key = _normalize_material_key(tube_material, "tube_material", strict_5alloy_mode=strict_5alloy_mode)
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
    t_b_mm = _require_pos_float(baffle_thickness_mm, "baffle_thickness_mm")
    n_sp = _require_pos_int(n_spans, "n_spans", min_val=1)
    is_gas = rho_s < 50.0
    mu_s = (1.8e-5 if is_gas else 6.5e-4) if shell_fluid_mu_pa_s is None else _require_pos_float(shell_fluid_mu_pa_s, "shell_fluid_mu_pa_s")
    nu_s = mu_s / rho_s
    c_sound = (343.0 if is_gas else 1480.0) if speed_of_sound_m_s is None else _require_pos_float(speed_of_sound_m_s, "speed_of_sound_m_s")
    sh_id_mm = None if shell_id_mm is None else _require_pos_float(shell_id_mm, "shell_id_mm")

    if od <= 2.0 * wt:
        raise ValueError(f"tube_od_mm ({od}) must exceed 2 * tube_wall_mm ({2.0 * wt}).")
    if pt <= od:
        raise ValueError(f"tube_pitch_mm ({pt}) must exceed tube_od_mm ({od}).")

    t_vib_c = _require_finite(design_temp_c, "design_temp_c")
    mat_props = get_material_props_at_temp(mat_key, t_vib_c, clamp_temp=True)
    def_e = float(mat_props["e_gpa"])
    def_rho = float(mat_props["density_kg_m3"])
    e_gpa = def_e if youngs_modulus_gpa is None else _require_pos_float(youngs_modulus_gpa, "youngs_modulus_gpa")
    rho_t = def_rho if tube_density_kg_m3 is None else _require_pos_float(tube_density_kg_m3, "tube_density_kg_m3")
    explicit_delta = None if log_decrement is None else _require_pos_float(log_decrement, "log_decrement")
    thermal_expansion_mm = float(mat_props["alpha_1e6_k"]) * 1e-6 * (t_vib_c - 20.0) * l_span_mm

    d_o = od / 1000.0
    d_i = (od - 2.0 * wt) / 1000.0
    p_t = pt / 1000.0
    t_b_m = t_b_mm / 1000.0
    e_pa = e_gpa * 1.0e9

    i_area = (math.pi / 64.0) * ((d_o ** 4) - (d_i ** 4))
    m_tube = rho_t * (math.pi / 4.0) * ((d_o ** 2) - (d_i ** 2))
    m_fluid = rho_tf * (math.pi / 4.0) * (d_i ** 2)

    pt_do = p_t / d_o
    de_over_do = (1.07 + 0.56 * pt_do) * pt_do
    c_m = ((de_over_do ** 2) + 1.0) / ((de_over_do ** 2) - 1.0)
    m_added = c_m * rho_s * (math.pi / 4.0) * (d_o ** 2)
    m_eff = m_tube + m_fluid + m_added

    def _eval_span(span_mm: float, cond: str) -> Dict[str, Any]:
        l_m = span_mm / 1000.0
        f_nat = (_LAMBDA1_SQ[cond] / (2.0 * math.pi * (l_m ** 2))) * math.sqrt((e_pa * i_area) / m_eff)
        # Pettigrew & Taylor (1991, 1994) decomposed logarithmic decrement
        if n_sp >= 2:
            span_factor = (n_sp - 1) / n_sp
            delta_s = 2.0 * math.pi * 0.005 * span_factor * math.sqrt(t_b_m / l_m)
        else:
            delta_s = max(0.005, 2.0 * math.pi * 0.0025 * math.sqrt(t_b_m / l_m))
        if is_gas:
            delta_v = 0.0
            delta_sf = 0.0
            delta_pt = delta_s
        else:
            delta_v = (math.pi / math.sqrt(8.0)) * ((rho_s * (d_o ** 2)) / m_eff) * math.sqrt((2.0 * nu_s) / (math.pi * f_nat * (d_o ** 2)))
            delta_sf = (
                2.0 * math.pi * 0.01 * ((n_sp - 1) / n_sp) * (1460.0 / f_nat) * ((rho_s * (d_o ** 2)) / m_eff) * math.sqrt(t_b_m / l_m)
                if n_sp >= 2
                else 0.0
            )
            delta_pt = delta_s + delta_v + delta_sf

        delta_used = explicit_delta if explicit_delta is not None else delta_pt
        mass_damp = (m_eff * delta_used) / (rho_s * (d_o ** 2))
        v_cr = k_c * f_nat * d_o * math.sqrt(mass_damp)
        v_cr_connors = 2.4 * f_nat * d_o * math.sqrt(mass_damp)
        v_cr_pettigrew = 3.0 * f_nat * d_o * math.sqrt(mass_damp)
        return {
            "f_nat": f_nat,
            "v_cr": v_cr,
            "v_cr_connors": v_cr_connors,
            "v_cr_pettigrew": v_cr_pettigrew,
            "delta_s": delta_s,
            "delta_v": delta_v,
            "delta_sf": delta_sf,
            "delta_used": delta_used,
            "mass_damp": mass_damp,
        }

    gov_eval = _eval_span(l_span_mm, cond_key)
    gov_span_mm = l_span_mm
    gov_cond = cond_key
    if eval_baffle_window:
        win_eval = _eval_span(2.0 * l_span_mm, "pinned_pinned")
        if win_eval["f_nat"] < gov_eval["f_nat"]:
            gov_eval = win_eval
            gov_span_mm = 2.0 * l_span_mm
            gov_cond = "pinned_pinned"

    f_n = gov_eval["f_nat"]
    v_crit = gov_eval["v_cr"]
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

    f_ac: Optional[float] = None
    ac_ratio: Optional[float] = None
    ac_risk = False
    if sh_id_mm is not None:
        f_ac = c_sound / (2.0 * (sh_id_mm / 1000.0))
        ac_ratio = f_vs / f_ac
        ac_risk = is_gas and (v_gap > 0.0) and (0.8 <= ac_ratio <= 1.2)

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
                "TEMA 10th Ed. RGP-RCB-4.53 / Connors (1970)",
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
                "TEMA 10th Ed. RGP-RCB-4.53",
            )
        )
    if ac_risk and f_ac is not None and ac_ratio is not None:
        validity_warnings.append(
            _make_warning(
                "ACOUSTIC_RESONANCE_RISK",
                "acoustic_freq_ratio",
                ac_ratio,
                [0.0, 0.8],
                "WARN",
                f"Gas vortex frequency f_vs={f_vs:.2f} Hz approaches shell acoustic standing-wave f_ac={f_ac:.2f} Hz (ratio={ac_ratio:.2f}).",
                "TEMA 10th Ed. RGP-RCB-4.53",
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
                "TEMA 10th Ed. RGP-RCB-4.53",
            )
        )

    if strict_domain_check and validity_warnings:
        raise ValueError(f"STRICT_DOMAIN_CHECK_BLOCK: {validity_warnings[0]['message']}")

    return {
        "design_temp_c": _round_norm(t_vib_c, 2),
        "youngs_modulus_gpa": _round_norm(e_gpa, 2),
        "thermal_expansion_mm": _round_norm(thermal_expansion_mm, 4),
        "added_mass_coeff_cm": _round_norm(c_m, 4),
        "effective_mass_kg_m": _round_norm(m_eff, 4),
        "natural_frequency_hz": _round_norm(f_n, 2),
        "mass_damping_parameter": _round_norm(gov_eval["mass_damp"], 4),
        "damping_breakdown": {
            "delta_structural": _round_norm(gov_eval["delta_s"], 6),
            "delta_viscous": _round_norm(gov_eval["delta_v"], 6),
            "delta_squeeze_film": _round_norm(gov_eval["delta_sf"], 6),
            "delta_total_used": _round_norm(gov_eval["delta_used"], 6),
        },
        "critical_velocity_m_s": _round_norm(v_crit, 3),
        "critical_velocity_connors_m_s": _round_norm(gov_eval["v_cr_connors"], 3),
        "critical_velocity_pettigrew_m_s": _round_norm(gov_eval["v_cr_pettigrew"], 3),
        "stability_ratio_rfe": _round_norm(r_fe, 4),
        "stability_status": status,
        "strouhal_number": _round_norm(strouhal, 4),
        "vortex_shedding_hz": _round_norm(f_vs, 2),
        "vortex_freq_ratio": _round_norm(freq_ratio, 4),
        "vortex_resonance_risk": vortex_risk,
        "acoustic_frequency_hz": None if f_ac is None else _round_norm(f_ac, 2),
        "acoustic_freq_ratio": None if ac_ratio is None else _round_norm(ac_ratio, 4),
        "acoustic_resonance_risk": ac_risk,
        "governing_span_mm": _round_norm(gov_span_mm, 2),
        "governing_support_condition": gov_cond,
        "window_span_evaluated": eval_baffle_window,
        "validity_warnings": validity_warnings,
    }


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
    strict_domain_check: bool = False,
    strict_5alloy_mode: bool = False,
) -> Dict[str, Any]:
    """ASME Sec VIII Div.1 / GB/T 150 薄壁内压预校核（5 材质 SSOT 温度相关 S(T)/E(T)/alpha(T)，严禁替代法定压力容器设计签章，不含外压失稳）。"""
    if not isinstance(standard, str) or not isinstance(material, str) or not isinstance(head_type, str) or not isinstance(equipment_type, str):
        raise ValueError("standard, material, head_type, and equipment_type must be strings.")
    if not isinstance(strict_domain_check, bool) or not isinstance(strict_5alloy_mode, bool):
        raise ValueError("strict_domain_check and strict_5alloy_mode must be booleans.")

    std_key = standard.strip().upper()
    if std_key not in ("ASME_VIII_DIV1", "GB_T_150"):
        raise ValueError(f"Unsupported standard {standard!r}; expected ASME_VIII_DIV1|GB_T_150.")

    mat_key = _normalize_material_key(material, "material", strict_5alloy_mode=strict_5alloy_mode)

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

    mat_props = get_material_props_at_temp(mat_key, t_c, clamp_temp=False)
    s_mpa = float(mat_props["allowable_stress_mpa"])
    t_max_c = float(mat_props["max_temp_c"])
    e_gpa_t = float(mat_props["e_gpa"])
    alpha_t = float(mat_props["alpha_1e6_k"])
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

    if strict_domain_check and validity_warnings:
        raise ValueError(f"STRICT_DOMAIN_CHECK_BLOCK: {validity_warnings[0]['message']}")

    return {
        "standard": std_key,
        "material": material,
        "equipment_type": eq_key,
        "head_type": ht_key,
        "design_pressure_mpa": _round_norm(p_mpa, 4),
        "design_temp_c": _round_norm(t_c, 2),
        "max_allowable_temp_c": _round_norm(t_max_c, 1),
        "allowable_stress_mpa": _round_norm(s_mpa, 2),
        "youngs_modulus_gpa": _round_norm(e_gpa_t, 2),
        "thermal_expansion_coeff_1e6_k": _round_norm(alpha_t, 2),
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
            strict_5alloy_mode=bool(clean_spec.get("strict_5alloy_mode", False)),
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
    strict_5alloy_mode: Optional[bool] = None,
) -> Dict[str, Any]:
    """沿指定工程参数执行敏感性扫描并标注物理可行性边界。"""
    if not isinstance(base_spec, dict):
        raise ValueError("base_spec must be a dict.")
    if not isinstance(param_name, str) or not param_name.strip():
        raise ValueError("param_name must be a non-empty string.")
    if not isinstance(values, (list, tuple)) or len(values) == 0:
        raise ValueError("values must be a non-empty sequence.")
    if strict_5alloy_mode is not None and not isinstance(strict_5alloy_mode, bool):
        raise ValueError("strict_5alloy_mode must be a boolean.")

    p_name = param_name.strip()
    points: List[Dict[str, Any]] = []
    feasible_vals: List[float] = []
    for raw_v in values:
        val = _require_finite(raw_v, f"values[{p_name}]")
        spec_i = {**base_spec, p_name: val}
        if strict_5alloy_mode is not None:
            spec_i["strict_5alloy_mode"] = strict_5alloy_mode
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


def parse_calibration_csv(csv_text: str) -> List[Dict[str, Any]]:
    """解析 5 列经典 CSV 或 11 列全品类车间台架标定 CSV 文本为记录字典列表。"""
    if not isinstance(csv_text, str) or not csv_text.strip():
        raise ValueError("csv_text must be a non-empty CSV string.")
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames:
        raise ValueError("CSV header row is missing.")
    rows: List[Dict[str, Any]] = []
    str_cols = {
        "case_id",
        "equipment_type",
        "air_correlation",
        "tube_fluid",
        "hot_fluid",
        "cold_fluid",
        "tube_material",
        "fin_material",
        "shell_material",
        "plate_material",
        "casing_material",
        "flow_arrangement",
    }
    for raw in reader:
        rec: Dict[str, Any] = {}
        for k, v in raw.items():
            if k is None:
                continue
            key = k.strip()
            if not key:
                continue
            val_s = "" if v is None else str(v).strip()
            if val_s == "":
                continue
            if key in str_cols:
                rec[key] = val_s
            else:
                try:
                    num = float(val_s)
                    if not math.isfinite(num):
                        raise ValueError(f"Non-finite numeric value in CSV column {key!r}: {val_s!r}")
                    rec[key] = num
                except ValueError as exc:
                    raise ValueError(f"Invalid numeric value in CSV column {key!r}: {val_s!r}") from exc
        if rec:
            rows.append(rec)
    if not rows:
        raise ValueError("No data rows found in CSV.")
    return rows


def _grade_fouling_status(rf_val: Optional[float], u_meas: Optional[float], u_clean: Optional[float]) -> str:
    """根据反算污垢热阻与传热系数比对判定污垢状态或传感器异常。"""
    if u_meas is not None and u_clean is not None and u_clean > 0.0 and u_meas > 1.15 * u_clean:
        return "SENSOR_OR_BOUNDARY_ANOMALY"
    if rf_val is None:
        return "CLEAN"
    if rf_val < 0.0002:
        return "CLEAN"
    if rf_val <= 0.0006:
        return "MODERATE_FOULING"
    return "FOULED_CLEANING_RECOMMENDED"


def _grade_weighbridge_alert(delta_mass_pct: Optional[float]) -> str:
    """依据 ±3% 车间过磅偏差阈值返回称重预警级别。"""
    if delta_mass_pct is None:
        return "NOT_PROVIDED"
    if delta_mass_pct < -3.0:
        return "UNDERWEIGHT_ALERT"
    if delta_mass_pct > 3.0:
        return "OVERWEIGHT_AUDIT"
    return "PASS"


def _calib_stream_cp_rho(fluid_kind: str, temp_c: float, pressure_mpa: float = 0.1) -> tuple[float, float]:
    """获取标定流股平均温度下的密度 (kg/m³) 与定压比热 (kJ/(kg·K))。"""
    from .fluid_props import if97_region1_water, moist_air_properties

    fk = (fluid_kind or "water").strip().lower()
    if fk in ("air", "moist_air", "flue_gas", "gas"):
        ma = moist_air_properties(temp_c=max(-40.0, min(115.0, temp_c)), rh_pct=30.0, pressure_kpa=101.325)
        if fk in ("flue_gas", "gas") or temp_c > 115.0:
            t_k = max(200.0, temp_c + 273.15)
            rho = (101325.0 * 0.029) / (8.31446 * t_k)
            cp = 1.005 + max(0.0, temp_c - 20.0) * 0.00022
            return rho, cp
        return float(ma["rho_dry_kg_m3"]), float(ma["cp_moist_j_kg_k"]) / 1000.0
    t_clamped = max(0.5, min(300.0, temp_c))
    w = if97_region1_water(t_clamped, max(0.1, pressure_mpa))
    return float(w["rho_kg_m3"]), float(w["cp_kj_kg_k"])


def _estimate_extended_clean_u_dp(
    eq_type: str,
    merged: Dict[str, Any],
    thi: float,
    tho: float,
    tci: float,
    tco: float,
    m_hot: float,
    cp_hot: float,
    m_cold: float,
    cp_cold: float,
    eff_mtd: float,
) -> Dict[str, float]:
    """针对 11 列扩展车间标定计算清洁态总传热系数 U_clean、面积、预测换热量与压降。"""
    from .fluid_props import if97_region1_water, moist_air_properties

    # 若调用方显式指定基准洁净设计值 U_clean 与面积，则作为洁净比对基准并执行能量守恒核算
    if merged.get("u_clean_w_m2k") is not None and merged.get("area_m2") is not None:
        u_clean = _require_pos_float(merged["u_clean_w_m2k"], "u_clean_w_m2k")
        area_m2 = _require_pos_float(merged["area_m2"], "area_m2")
        pred_duty_kw = u_clean * area_m2 * eff_mtd / 1000.0
        pred_dp_kpa = float(merged.get("pred_dp_kpa", 15.0))
        return {
            "u_clean_w_m2k": u_clean,
            "area_m2": area_m2,
            "pred_duty_kw": pred_duty_kw,
            "pred_dp_kpa": pred_dp_kpa,
        }

    if eq_type == "coil":
        t_air_m = 0.5 * (tci + tco)
        ma = moist_air_properties(temp_c=max(-40.0, min(115.0, t_air_m)), rh_pct=float(merged.get("rh_air_in_pct", 50.0)))
        rho_air = float(ma["rho_dry_kg_m3"])
        airflow_m3_h = float(merged.get("airflow_m3_h") or (m_cold / max(1e-6, rho_air) * 3600.0))
        rho_liq, _ = _calib_stream_cp_rho("water", 0.5 * (thi + tho))
        liq_m3_h = float(merged.get("liquid_flow_m3_h") or (m_hot / max(1e-6, rho_liq) * 3600.0))
        coil_res = rate_finned_coil(
            finned_length_mm=float(merged.get("finned_length_mm", 1200.0)),
            finned_height_mm=float(merged.get("finned_height_mm", 800.0)),
            rows=int(merged.get("rows", 4)),
            tube_pitch_mm=float(merged.get("tube_pitch_mm", 38.0)),
            tube_od_mm=float(merged.get("tube_od_mm", 16.0)),
            tube_wall_mm=float(merged.get("tube_wall_mm", 1.0)),
            tube_material=str(merged.get("tube_material", "304")),
            fin_od_mm=float(merged.get("fin_od_mm", 34.0)),
            fin_pitch_mm=float(merged.get("fin_pitch_mm", 2.5)),
            fin_thickness_mm=float(merged.get("fin_thickness_mm", 0.25)),
            fin_material=str(merged.get("fin_material", "Copper")),
            airflow_m3_h=airflow_m3_h,
            t_air_in_c=tci,
            rh_air_in_pct=float(merged.get("rh_air_in_pct", 50.0)),
            tube_fluid=str(merged.get("tube_fluid", "hot_water")),
            t_tube_in_c=thi,
            liquid_flow_m3_h=liq_m3_h,
            air_correlation=str(merged.get("air_correlation", "wang_2000")),
        )
        return {
            "u_clean_w_m2k": float(coil_res["overall_u_ext_w_m2k"]),
            "area_m2": float(coil_res["external_area_m2"]),
            "pred_duty_kw": float(coil_res["total_duty_kw"]),
            "pred_dp_kpa": float(coil_res["air_pressure_drop_pa"]) / 1000.0,
        }

    if eq_type == "ael":
        di_mm = float(merged.get("di_mm", merged.get("shell_id_mm", 800.0)))
        tube_od = float(merged.get("tube_od_mm", 25.0))
        tube_wall = float(merged.get("tube_wall_mm", 2.0))
        tube_pitch = float(merged.get("tube_pitch_mm", 32.0))
        baffle_sp = float(merged.get("baffle_spacing_mm", 280.0))
        n_baffles = int(merged.get("n_baffles", 11))
        area_m2 = float(merged.get("area_m2", merged.get("area_effective_m2", 108.37)))
        w_hot = if97_region1_water(max(0.5, min(300.0, 0.5 * (thi + tho))), 0.2)
        w_cold = if97_region1_water(max(0.5, min(300.0, 0.5 * (tci + tco))), 0.2)
        kern = calc_shellside_kern(
            di_mm=di_mm,
            tube_od_mm=tube_od,
            tube_pitch_mm=tube_pitch,
            layout_angle_deg=int(merged.get("layout_angle_deg", 30)),
            baffle_spacing_mm=baffle_sp,
            n_baffles=n_baffles,
            mass_flow_kg_s=m_hot,
            rho_kg_m3=float(w_hot["rho_kg_m3"]),
            cp_kj_kg_k=float(w_hot["cp_kj_kg_k"]),
            mu_pa_s=float(w_hot["mu_pa_s"]),
            k_w_mk=float(w_hot["k_w_mk"]),
        )
        # 管程 Dittus-Boelter / Gnielinski 湍流换热系数估算
        d_i_m = max(1e-4, (tube_od - 2.0 * tube_wall) / 1000.0)
        n_tubes = max(4, int(merged.get("tube_count", round(area_m2 / (math.pi * (tube_od / 1000.0) * 3.9)))))
        passes = max(1, int(merged.get("tube_passes", 2)))
        tubes_per_pass = max(1.0, n_tubes / passes)
        vel_t = m_cold / (float(w_cold["rho_kg_m3"]) * tubes_per_pass * math.pi * 0.25 * d_i_m**2)
        re_t = max(2500.0, float(w_cold["rho_kg_m3"]) * vel_t * d_i_m / float(w_cold["mu_pa_s"]))
        nu_t = 0.023 * (re_t ** 0.8) * (float(w_cold["prandtl"]) ** 0.4)
        h_i = nu_t * float(w_cold["k_w_mk"]) / d_i_m
        h_o = float(kern["shell_htc_w_m2k"])
        r_wall = ((tube_od / 1000.0) * math.log(tube_od / max(0.5, tube_od - 2.0 * tube_wall))) / (2.0 * 16.0)
        u_clean = 1.0 / ((1.0 / h_o) + r_wall + (tube_od / max(0.5, tube_od - 2.0 * tube_wall)) / h_i)
        pred_duty_kw = u_clean * area_m2 * eff_mtd / 1000.0
        return {
            "u_clean_w_m2k": u_clean,
            "area_m2": area_m2,
            "pred_duty_kw": pred_duty_kw,
            "pred_dp_kpa": float(kern["shell_pressure_drop_kpa"]),
        }

    if eq_type == "spiral":
        area_m2 = float(merged.get("area_m2", 30.0))
        b_w = float(merged.get("width_mm", 800.0)) / 1000.0
        g_h = float(merged.get("gap_hot_mm", 12.0)) / 1000.0
        g_c = float(merged.get("gap_cold_mm", 12.0)) / 1000.0
        p_thk = float(merged.get("plate_thk_mm", 3.0)) / 1000.0
        d_avg = float(merged.get("diameter_mm", 900.0)) / 1000.0
        w_hot = if97_region1_water(max(0.5, min(300.0, 0.5 * (thi + tho))), 0.2)
        w_cold = if97_region1_water(max(0.5, min(300.0, 0.5 * (tci + tco))), 0.2)
        dh_h = 2.0 * b_w * g_h / max(1e-5, b_w + g_h)
        dh_c = 2.0 * b_w * g_c / max(1e-5, b_w + g_c)
        vel_h = m_hot / (float(w_hot["rho_kg_m3"]) * b_w * g_h)
        vel_c = m_cold / (float(w_cold["rho_kg_m3"]) * b_w * g_c)
        re_h = max(1500.0, float(w_hot["rho_kg_m3"]) * vel_h * dh_h / float(w_hot["mu_pa_s"]))
        re_c = max(1500.0, float(w_cold["rho_kg_m3"]) * vel_c * dh_c / float(w_cold["mu_pa_s"]))
        curv_h = 1.0 + 3.5 * dh_h / max(0.1, d_avg)
        curv_c = 1.0 + 3.5 * dh_c / max(0.1, d_avg)
        h_h = (0.023 * (re_h ** 0.8) * (float(w_hot["prandtl"]) ** 0.3) * curv_h) * float(w_hot["k_w_mk"]) / dh_h
        h_c = (0.023 * (re_c ** 0.8) * (float(w_cold["prandtl"]) ** 0.4) * curv_c) * float(w_cold["k_w_mk"]) / dh_c
        u_clean = 1.0 / ((1.0 / h_h) + (p_thk / 16.0) + (1.0 / h_c))
        pred_duty_kw = u_clean * area_m2 * eff_mtd / 1000.0
        l_ch = area_m2 / max(0.1, 2.0 * b_w)
        f_h = 0.316 * (re_h ** -0.25) * curv_h
        dp_kpa = f_h * (l_ch / dh_h) * 0.5 * float(w_hot["rho_kg_m3"]) * vel_h**2 / 1000.0
        return {
            "u_clean_w_m2k": u_clean,
            "area_m2": area_m2,
            "pred_duty_kw": pred_duty_kw,
            "pred_dp_kpa": dp_kpa,
        }

    # eq_type == "preheater"：烟气-空气管式预热器（烟气纵向冲刷 + 空气横掠管束）
    area_m2 = float(merged.get("area_m2", 80.0))
    od_m = float(merged.get("tube_od_mm", 38.0)) / 1000.0
    thk_m = float(merged.get("tube_wall_mm", 2.5)) / 1000.0
    id_m = max(0.005, od_m - 2.0 * thk_m)
    n_tubes = max(12, int(merged.get("tube_count", 180)))
    rho_h, _ = _calib_stream_cp_rho("flue_gas", 0.5 * (thi + tho))
    rho_c, _ = _calib_stream_cp_rho("air", 0.5 * (tci + tco))
    mu_g = 2.4e-5
    k_g = 0.036
    vel_h = m_hot / (rho_h * n_tubes * math.pi * 0.25 * id_m**2)
    re_h = max(2500.0, rho_h * vel_h * id_m / mu_g)
    h_gas = 0.023 * (re_h ** 0.8) * (0.70 ** 0.3) * k_g / id_m
    face_area = float(merged.get("air_face_area_m2", max(0.3, area_m2 * 0.012)))
    vel_c = m_cold / (rho_c * face_area * 0.45)
    re_c = max(1000.0, rho_c * vel_c * od_m / 2.0e-5)
    h_air = (0.27 * (re_c ** 0.63) * (0.70 ** 0.36)) * 0.030 / od_m
    u_clean = 1.0 / ((1.0 / h_air) + (thk_m / 45.0) + (od_m / id_m) / h_gas)
    pred_duty_kw = u_clean * area_m2 * eff_mtd / 1000.0
    dp_kpa = max(0.15, (0.04 * 12 * 0.5 * rho_c * vel_c**2) / 1000.0)
    return {
        "u_clean_w_m2k": u_clean,
        "area_m2": area_m2,
        "pred_duty_kw": pred_duty_kw,
        "pred_dp_kpa": dp_kpa,
    }


def compare_experimental_data(
    base_spec: Dict[str, Any],
    records: List[Dict[str, Any]],
    strict_5alloy: bool = False,
) -> Dict[str, Any]:
    """将模型预测换热量/压降与台架实测对标，支持 5 列经典 CSV 与 11 列全品类 CSV、Rf 反算及 ±3% 过磅校验。"""
    if not isinstance(base_spec, dict):
        raise ValueError("base_spec must be a dict.")
    if not isinstance(records, (list, tuple)) or len(records) == 0:
        raise ValueError("records must be a non-empty list.")
    if not isinstance(strict_5alloy, bool):
        raise ValueError("strict_5alloy must be a boolean.")

    from .materials import SHOP_5ALLOY_KEYS, resolve_material_key
    from .weight_audit import compute_bare_core_weight

    pos_dim_keys = (
        "finned_length_mm",
        "finned_height_mm",
        "rows",
        "tube_pitch_mm",
        "tube_od_mm",
        "tube_wall_mm",
        "fin_od_mm",
        "fin_pitch_mm",
        "fin_thickness_mm",
        "di_mm",
        "shell_id_mm",
        "baffle_spacing_mm",
        "area_m2",
        "area_effective_m2",
        "width_mm",
        "gap_hot_mm",
        "gap_cold_mm",
        "diameter_mm",
        "length_mm",
        "height_mm",
        "theoretical_mass_kg",
        "dry_mass_kg",
    )
    pos_flow_keys = (
        "airflow_m3_h",
        "liquid_flow_m3_h",
        "primary_flow_m3_h",
        "secondary_flow_m3_h",
        "mass_flow_kg_s",
    )
    mat_keys = ("tube_material", "fin_material", "shell_material", "plate_material", "casing_material")

    rows: List[Dict[str, Any]] = []
    abs_errs: List[float] = []
    sq_errs: List[float] = []
    pct_errs: List[float] = []
    dp_pct_errs: List[float] = []
    rf_vals: List[float] = []
    mass_deltas: List[float] = []
    statutory_notices: List[str] = []
    anomaly_detected = False

    def _normalize_eq(raw: Any) -> str:
        s = str(raw or "finned_coil").strip().lower()
        if s in ("coil", "finned_coil", "air_heater", "air_cooler"):
            return "coil"
        if s in ("ael", "shell_and_tube", "shell_tube", "st"):
            return "ael"
        if s in ("spiral", "spiral_plate"):
            return "spiral"
        if s in ("preheater", "air_preheater", "nd_preheater", "flue_preheater"):
            return "preheater"
        raise ValueError(f"Unsupported equipment_type: {raw!r}")

    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            raise ValueError(f"records[{idx}] must be a dict.")
        merged = {**base_spec, **rec}
        eq_type = _normalize_eq(merged.get("equipment_type", "finned_coil"))

        # R5 物理正值门控：尺寸与质量/体积流量必须严格 > 0
        for dk in pos_dim_keys:
            if dk in merged and merged[dk] is not None:
                _require_pos_float(merged[dk], f"records[{idx}].{dk}")
        for fk in pos_flow_keys:
            if fk in merged and merged[fk] is not None:
                _require_pos_float(merged[fk], f"records[{idx}].{fk}")

        # R5 材质 5 合金白名单严格校验
        if strict_5alloy:
            for mk in mat_keys:
                if mk in merged and merged[mk] is not None and str(merged[mk]).strip():
                    mkey = resolve_material_key(str(merged[mk]))
                    if mkey not in SHOP_5ALLOY_KEYS:
                        raise ValueError(
                            f"records[{idx}].{mk}={merged[mk]!r} (resolved={mkey!r}) "
                            f"is outside the 5-alloy shop whitelist {SHOP_5ALLOY_KEYS}."
                        )

        # R5 承压法定红线校验（预热器 >= 100 kPa / 0.1 MPa 强制拦截，其他品类给出法定声明）
        p_mpa_val: Optional[float] = None
        if merged.get("design_pressure_mpa") is not None:
            p_mpa_val = _require_finite(merged["design_pressure_mpa"], f"records[{idx}].design_pressure_mpa")
        elif merged.get("design_pressure_kpa") is not None:
            p_mpa_val = _require_finite(merged["design_pressure_kpa"], f"records[{idx}].design_pressure_kpa") / 1000.0
        elif merged.get("pressure_kpa") is not None and eq_type == "preheater":
            p_mpa_val = _require_finite(merged["pressure_kpa"], f"records[{idx}].pressure_kpa") / 1000.0

        if p_mpa_val is not None:
            if p_mpa_val < 0.0:
                raise ValueError(f"records[{idx}]: design pressure must be >= 0 MPa, got {p_mpa_val}.")
            if eq_type == "preheater" and p_mpa_val >= 0.1 - 1e-12:
                raise ValueError(
                    f"records[{idx}]: 烟气-空气预热器严格限定常压/微正压 (< 100 kPa / 0.1 MPa)，"
                    f"当前 {p_mpa_val * 1000.0:.1f} kPa 已触发 TSG 21 特种承压红线拦截！"
                )
            if p_mpa_val >= 0.1 - 1e-12:
                statutory_notices.append(
                    f"records[{idx}]: 设计压力 {p_mpa_val:.3f} MPa >= 0.1 MPa，须执行 TSG 21 / ASME VIII-1 法定承压设备核查。"
                )

        # 判断是否走 11 列扩展流股标定路径或 5 列经典翅片管路径
        has_stream_cols = any(
            k in rec for k in ("t_hot_in_c", "t_hot_out_c", "t_cold_in_c", "t_cold_out_c", "primary_flow_m3_h", "secondary_flow_m3_h")
        )
        has_legacy_coil = ("finned_length_mm" in merged and "finned_height_mm" in merged and "airflow_m3_h" in merged and not has_stream_cols)
        use_extended = has_stream_cols or (eq_type != "coil" and not has_legacy_coil)

        row_rf: Optional[float] = None
        row_u_clean: Optional[float] = None
        row_u_meas: Optional[float] = None
        row_fouling: str = "CLEAN"
        row_delta_mass_pct: Optional[float] = None
        row_weighbridge: str = "NOT_PROVIDED"

        if not use_extended:
            # 5 列经典表冷器/加热器对标分支（全向后兼容）
            meas_duty = _require_pos_float(rec.get("measured_duty_kw"), f"records[{idx}].measured_duty_kw")
            meas_dp_raw = rec.get("measured_air_dp_pa", rec.get("measured_dp_pa"))
            meas_dp_pa = None if meas_dp_raw is None else _require_pos_float(meas_dp_raw, f"records[{idx}].measured_air_dp_pa")
            if meas_dp_pa is None and rec.get("measured_dp_kpa") is not None:
                meas_dp_pa = _require_pos_float(rec["measured_dp_kpa"], f"records[{idx}].measured_dp_kpa") * 1000.0

            skip_keys = {
                "case_id",
                "measured_duty_kw",
                "measured_air_dp_pa",
                "measured_dp_pa",
                "measured_dp_kpa",
                "measured_mass_kg",
                "theoretical_mass_kg",
                "unsupported_span_mm",
                "design_pressure_mpa",
                "design_pressure_kpa",
                "u_clean_w_m2k",
                "area_m2",
                "dry_mass_kg",
            }
            overrides = {k: v for k, v in rec.items() if k not in skip_keys}
            clean_base = {k: v for k, v in base_spec.items() if k not in skip_keys}
            pred = rate_finned_coil(**{**clean_base, **overrides})
            pred_duty = float(pred["total_duty_kw"])
            pred_dp_pa = float(pred["air_pressure_drop_pa"])
            pred_dp_display = pred_dp_pa
            meas_dp_display = meas_dp_pa

            # 污垢热阻反算（若能构成合法正逆/交叉流温差）
            row_u_clean = float(pred["overall_u_ext_w_m2k"])
            area_m2 = float(pred["external_area_m2"])
            try:
                if float(pred["tube_inlet_c"]) > float(pred["air_inlet_c"]):
                    lmtd_d = calc_lmtd(
                        float(pred["tube_inlet_c"]),
                        float(pred["tube_outlet_c"]),
                        float(pred["air_inlet_c"]),
                        float(pred["air_outlet_c"]),
                        str(pred["flow_arrangement"]),
                    )
                else:
                    lmtd_d = calc_lmtd(
                        float(pred["air_inlet_c"]),
                        float(pred["air_outlet_c"]),
                        float(pred["tube_inlet_c"]),
                        float(pred["tube_outlet_c"]),
                        str(pred["flow_arrangement"]),
                    )
                eff_mtd = max(1e-6, float(lmtd_d["effective_mtd_c"]))
                row_u_meas = (meas_duty * 1000.0) / (max(1e-6, area_m2) * eff_mtd)
                row_rf = (1.0 / max(1e-6, row_u_meas)) - (1.0 / max(1e-6, row_u_clean))
                row_fouling = _grade_fouling_status(row_rf, row_u_meas, row_u_clean)
                rf_vals.append(row_rf)
                if row_fouling == "SENSOR_OR_BOUNDARY_ANOMALY":
                    anomaly_detected = True
            except ValueError:
                pass
        else:
            # 11 列扩展台架/车间实测标定分支（支持 coil / ael / spiral / preheater）
            thi = _require_finite(merged.get("t_hot_in_c"), f"records[{idx}].t_hot_in_c")
            tci = _require_finite(merged.get("t_cold_in_c"), f"records[{idx}].t_cold_in_c")
            tho_raw = merged.get("t_hot_out_c")
            tco_raw = merged.get("t_cold_out_c")
            if tho_raw is None and tco_raw is None:
                raise ValueError(f"records[{idx}]: at least one of t_hot_out_c or t_cold_out_c is required.")

            p_flow = merged.get("primary_flow_m3_h")
            s_flow = merged.get("secondary_flow_m3_h")
            if p_flow is None and merged.get("liquid_flow_m3_h") is not None:
                p_flow = merged["liquid_flow_m3_h"]
            if s_flow is None and merged.get("airflow_m3_h") is not None:
                s_flow = merged["airflow_m3_h"]

            hot_fluid = str(merged.get("hot_fluid") or ("flue_gas" if eq_type == "preheater" else "water"))
            cold_fluid = str(merged.get("cold_fluid") or ("air" if eq_type in ("coil", "preheater") else "water"))

            rho_h, cp_h = _calib_stream_cp_rho(hot_fluid, thi)
            rho_c, cp_c = _calib_stream_cp_rho(cold_fluid, tci)
            m_hot = (_require_pos_float(p_flow, f"records[{idx}].primary_flow_m3_h") / 3600.0) * rho_h
            m_cold = (_require_pos_float(s_flow, f"records[{idx}].secondary_flow_m3_h") / 3600.0) * rho_c

            # 自动补全缺失出口温度或执行 <= 2% 热平衡红线拦截
            if tho_raw is not None and tco_raw is not None:
                tho = _require_finite(tho_raw, f"records[{idx}].t_hot_out_c")
                tco = _require_finite(tco_raw, f"records[{idx}].t_cold_out_c")
                q_hot = m_hot * cp_h * (thi - tho)
                q_cold = m_cold * cp_c * (tco - tci)
                if q_hot <= 0.0 or q_cold <= 0.0:
                    raise ValueError(
                        f"records[{idx}]: unphysical stream duties q_hot={q_hot:.3f} kW, q_cold={q_cold:.3f} kW."
                    )
                eb_err_pct = abs(q_hot - q_cold) / max(q_hot, q_cold) * 100.0
                if eb_err_pct > 2.0:
                    raise ValueError(
                        f"records[{idx}]: First-Law energy balance mismatch {eb_err_pct:.2f}% > 2.0% guardrail "
                        f"(q_hot={q_hot:.3f} kW vs q_cold={q_cold:.3f} kW)."
                    )
                q_bal = 0.5 * (q_hot + q_cold)
            elif tho_raw is None:
                tco = _require_finite(tco_raw, f"records[{idx}].t_cold_out_c")
                q_cold = m_cold * cp_c * (tco - tci)
                if q_cold <= 0.0:
                    raise ValueError(f"records[{idx}]: cold stream must absorb heat (t_cold_out_c > t_cold_in_c).")
                tho = thi - q_cold / max(1e-9, m_hot * cp_h)
                q_bal = q_cold
            else:
                tho = _require_finite(tho_raw, f"records[{idx}].t_hot_out_c")
                q_hot = m_hot * cp_h * (thi - tho)
                if q_hot <= 0.0:
                    raise ValueError(f"records[{idx}]: hot stream must release heat (t_hot_in_c > t_hot_out_c).")
                tco = tci + q_hot / max(1e-9, m_cold * cp_c)
                q_bal = q_hot

            meas_duty_raw = rec.get("measured_duty_kw")
            if meas_duty_raw is not None:
                meas_duty = _require_pos_float(meas_duty_raw, f"records[{idx}].measured_duty_kw")
                meas_eb_pct = abs(meas_duty - q_bal) / max(meas_duty, q_bal) * 100.0
                if meas_eb_pct > 2.0:
                    raise ValueError(
                        f"records[{idx}]: measured_duty_kw ({meas_duty:.3f} kW) deviates {meas_eb_pct:.2f}% > 2.0% "
                        f"from thermodynamic stream balance ({q_bal:.3f} kW)."
                    )
            else:
                meas_duty = q_bal

            arr = str(merged.get("flow_arrangement") or ("crossflow" if eq_type in ("coil", "preheater") else "counterflow"))
            # Second-Law Pinch 强制校核（温差交叉将抛 ValueError）
            lmtd_res = calc_lmtd(thi, tho, tci, tco, arr)
            eff_mtd = max(1e-6, float(lmtd_res["effective_mtd_c"]))

            clean = _estimate_extended_clean_u_dp(
                eq_type, merged, thi, tho, tci, tco, m_hot, cp_h, m_cold, cp_c, eff_mtd
            )
            pred_duty = float(clean["pred_duty_kw"])
            row_u_clean = float(clean["u_clean_w_m2k"])
            area_m2 = float(clean["area_m2"])
            row_u_meas = (meas_duty * 1000.0) / (max(1e-6, area_m2) * eff_mtd)
            row_rf = (1.0 / max(1e-6, row_u_meas)) - (1.0 / max(1e-6, row_u_clean))
            row_fouling = _grade_fouling_status(row_rf, row_u_meas, row_u_clean)
            rf_vals.append(row_rf)
            if row_fouling == "SENSOR_OR_BOUNDARY_ANOMALY":
                anomaly_detected = True

            # 压降处理（统一支持 kPa 与 Pa）
            meas_dp_kpa: Optional[float] = None
            if rec.get("measured_dp_kpa") is not None:
                meas_dp_kpa = _require_pos_float(rec["measured_dp_kpa"], f"records[{idx}].measured_dp_kpa")
            elif rec.get("measured_air_dp_pa", rec.get("measured_dp_pa")) is not None:
                meas_dp_kpa = _require_pos_float(
                    rec.get("measured_air_dp_pa", rec.get("measured_dp_pa")), f"records[{idx}].measured_dp_pa"
                ) / 1000.0

            pred_dp_kpa = float(clean["pred_dp_kpa"])
            pred_dp_pa = pred_dp_kpa * 1000.0
            meas_dp_pa = None if meas_dp_kpa is None else meas_dp_kpa * 1000.0
            pred_dp_display = pred_dp_pa if eq_type == "coil" else pred_dp_kpa
            meas_dp_display = meas_dp_pa if eq_type == "coil" else meas_dp_kpa

        # ±3% 车间过磅质量审计
        if rec.get("measured_mass_kg") is not None:
            meas_mass = _require_pos_float(rec["measured_mass_kg"], f"records[{idx}].measured_mass_kg")
            theo_raw = rec.get("theoretical_mass_kg") or base_spec.get("theoretical_mass_kg") or base_spec.get("dry_mass_kg")
            if theo_raw is not None:
                theo_mass = _require_pos_float(theo_raw, f"records[{idx}].theoretical_mass_kg")
            elif eq_type == "coil" and merged.get("finned_length_mm") is not None and merged.get("finned_height_mm") is not None:
                w_info = compute_bare_core_weight(
                    finned_length_mm=float(merged["finned_length_mm"]),
                    finned_height_mm=float(merged["finned_height_mm"]),
                    rows=int(merged.get("rows", 4)),
                    tube_pitch_mm=float(merged.get("tube_pitch_mm", 38.0)),
                    tube_od_mm=float(merged.get("tube_od_mm", 16.0)),
                    tube_wall_mm=float(merged.get("tube_wall_mm", 1.0)),
                    tube_material=str(merged.get("tube_material", "304")),
                    fin_od_mm=float(merged.get("fin_od_mm", 34.0)),
                    fin_pitch_mm=float(merged.get("fin_pitch_mm", 2.5)),
                    fin_thickness_mm=float(merged.get("fin_thickness_mm", 0.25)),
                    fin_material=str(merged.get("fin_material", "Copper")),
                    strict_5alloy_mode=strict_5alloy,
                )
                theo_mass = float(w_info["bare_core_mass_kg"])
            else:
                theo_mass = None
            if theo_mass is not None and theo_mass > 0.0:
                row_delta_mass_pct = (meas_mass - theo_mass) / theo_mass * 100.0
                row_weighbridge = _grade_weighbridge_alert(row_delta_mass_pct)
                mass_deltas.append(row_delta_mass_pct)

        err_kw = pred_duty - meas_duty
        abs_err = abs(err_kw)
        rel_err_pct = (abs_err / meas_duty) * 100.0
        abs_errs.append(abs_err)
        sq_errs.append(err_kw * err_kw)
        pct_errs.append(rel_err_pct)

        dp_rel_pct: Optional[float] = None
        if meas_dp_display is not None and meas_dp_display > 0.0:
            dp_rel_pct = (abs(pred_dp_display - meas_dp_display) / meas_dp_display) * 100.0
            dp_pct_errs.append(dp_rel_pct)

        rows.append(
            {
                "case_id": str(rec.get("case_id", f"CASE-{idx + 1}")),
                "equipment_type": eq_type,
                "measured_duty_kw": _round_norm(meas_duty, 3),
                "predicted_duty_kw": _round_norm(pred_duty, 3),
                "abs_err_kw": _round_norm(abs_err, 3),
                "rel_err_pct": _round_norm(rel_err_pct, 2),
                "measured_air_dp_pa": None if meas_dp_pa is None else _round_norm(meas_dp_pa, 1),
                "predicted_air_dp_pa": _round_norm(pred_dp_pa, 1),
                "dp_rel_err_pct": None if dp_rel_pct is None else _round_norm(dp_rel_pct, 2),
                "u_clean_w_m2k": None if row_u_clean is None else _round_norm(row_u_clean, 2),
                "u_meas_w_m2k": None if row_u_meas is None else _round_norm(row_u_meas, 2),
                "rf_backcalc_m2k_w": None if row_rf is None else _round_norm(row_rf, 6),
                "fouling_status": row_fouling,
                "delta_mass_pct": None if row_delta_mass_pct is None else _round_norm(row_delta_mass_pct, 2),
                "weighbridge_alert": row_weighbridge,
            }
        )

    n = len(rows)
    mae = sum(abs_errs) / n
    rmse = math.sqrt(sum(sq_errs) / n)
    mape = sum(pct_errs) / n
    max_rel = max(pct_errs)
    dp_mape = (sum(dp_pct_errs) / len(dp_pct_errs)) if dp_pct_errs else None
    mean_rf = (sum(rf_vals) / len(rf_vals)) if rf_vals else None
    overall_fouling = (
        "SENSOR_OR_BOUNDARY_ANOMALY"
        if anomaly_detected
        else _grade_fouling_status(mean_rf, None, None)
    )
    worst_delta_mass: Optional[float] = max(mass_deltas, key=lambda x: abs(x)) if mass_deltas else None
    overall_weighbridge = _grade_weighbridge_alert(worst_delta_mass)

    return {
        "rows": rows,
        "duty_mae_kw": _round_norm(mae, 3),
        "duty_rmse_kw": _round_norm(rmse, 3),
        "duty_mape_pct": _round_norm(mape, 2),
        "duty_max_rel_err_pct": _round_norm(max_rel, 2),
        "mape_pct": _round_norm(mape, 2),
        "max_rel_err_pct": _round_norm(max_rel, 2),
        "dp_mape_pct": None if dp_mape is None else _round_norm(dp_mape, 2),
        "rf_backcalc_m2k_w": None if mean_rf is None else _round_norm(mean_rf, 6),
        "fouling_status": overall_fouling,
        "delta_mass_pct": None if worst_delta_mass is None else _round_norm(worst_delta_mass, 2),
        "weighbridge_alert": overall_weighbridge,
        "statutory_notice": " ".join(statutory_notices) if statutory_notices else None,
        "physical_guardrails_passed": True,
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
