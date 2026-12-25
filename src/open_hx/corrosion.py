"""Multi-acid flue-gas dew point correlations, 5-material selection matrix, and statutory scope boundaries."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

DATA_PATH = Path(__file__).resolve().parent / "data" / "materials_5std.json"


def _is_finite_num(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val))


def load_materials_matrix() -> Dict[str, Any]:
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def calc_multi_acid_dew_point(
    h2o_vol_pct: float,
    so3_ppm_vol: float,
    gas_pressure_atm: float = 1.0,
    hcl_ppmv: float = 0.0,
) -> Dict[str, Any]:
    """Compute H2SO4 dew points (Verhoff-Banchero 1974, Okkes 1987, ZareNezhad 2009) and HCl dew point (Kiang 1981)."""
    if not (_is_finite_num(h2o_vol_pct) and _is_finite_num(so3_ppm_vol) and _is_finite_num(gas_pressure_atm) and _is_finite_num(hcl_ppmv)):
        raise ValueError("All dew-point inputs must be finite numbers.")
    if not (0.0 < h2o_vol_pct < 100.0) or not (0.0 < so3_ppm_vol <= 10000.0) or gas_pressure_atm <= 0.0 or hcl_ppmv < 0.0:
        raise ValueError("Require 0 < h2o_vol_pct < 100, 0 < so3_ppm_vol <= 10000, gas_pressure_atm > 0, hcl_ppmv >= 0.")

    p_h2o_atm = (h2o_vol_pct / 100.0) * gas_pressure_atm
    p_so3_atm = (so3_ppm_vol / 1e6) * gas_pressure_atm
    p_h2o_mmhg = p_h2o_atm * 760.0
    p_so3_mmhg = p_so3_atm * 760.0
    ln_h2o = math.log(p_h2o_mmhg)
    ln_so3 = math.log(p_so3_mmhg)

    inv_t_k = 2.276 - 0.02943 * ln_h2o - 0.0858 * ln_so3 + 0.0062 * ln_h2o * ln_so3
    if inv_t_k <= 0.0:
        raise ValueError("Inputs outside Verhoff-Banchero domain.")
    t_k = 1000.0 / inv_t_k
    t_vb_c = t_k - 273.15

    p_h2o_bar = p_h2o_atm * 1.01325
    p_so3_bar = p_so3_atm * 1.01325
    t_okkes_c = (
        203.25
        + 27.6 * math.log10(p_h2o_bar)
        + 10.83 * math.log10(p_so3_bar)
        + 1.06 * (max(1e-6, math.log10(p_so3_bar) + 8.0) ** 2.19)
    )
    t_zn_c = 150.0 + 11.664 * ln_so3 + 8.1328 * ln_h2o - 0.383226 * ln_so3 * ln_h2o

    pw_kpa = p_h2o_atm * 101.325
    ln_r = math.log(max(1e-9, pw_kpa) / 0.61121)
    t_water_dp_c = (243.04 * ln_r) / (17.625 - ln_r)

    t_hcl_c: Optional[float] = None
    if hcl_ppmv > 0.0:
        p_hcl_mmhg = (hcl_ppmv / 1e6) * gas_pressure_atm * 760.0
        ln_hcl = math.log(p_hcl_mmhg)
        inv_t_hcl = 3.7368 - 0.1591 * ln_h2o - 0.0326 * ln_hcl + 0.00269 * ln_h2o * ln_hcl
        if inv_t_hcl <= 0.0:
            raise ValueError("Inputs outside Kiang (1981) HCl dew-point domain.")
        t_hcl_c = round(max(t_water_dp_c, 1000.0 / inv_t_hcl - 273.15), 2)

    return {
        "verhoff_banchero_c": round(t_vb_c, 2),
        "verhoff_banchero_k": round(t_k, 2),
        "okkes_1987_c": round(t_okkes_c, 2),
        "zarenezhad_2009_c": round(t_zn_c, 2),
        "water_dew_point_c": round(t_water_dp_c, 2),
        "hcl_dew_point_c": t_hcl_c,
        "p_h2o_mmhg": round(p_h2o_mmhg, 4),
        "p_so3_mmhg": round(p_so3_mmhg, 6),
    }


def select_corrosion_material(
    *,
    h2o_vol_pct: float,
    so3_ppm_vol: float,
    coldest_wall_temp_c: float,
    gas_pressure_atm: float = 1.0,
    chloride_ppm: float = 0.0,
    hcl_ppmv: float = 0.0,
) -> Dict[str, Any]:
    """Select optimal whitelist material (TP2 copper, 304, 316L, 20#, 09CrCuSb ND steel) for atmospheric (< 0.1 MPa) duty."""
    if not (_is_finite_num(coldest_wall_temp_c) and _is_finite_num(chloride_ppm) and _is_finite_num(hcl_ppmv)):
        raise ValueError("coldest_wall_temp_c, chloride_ppm, and hcl_ppmv must be finite numbers.")
    if chloride_ppm < 0.0 or hcl_ppmv < 0.0:
        raise ValueError("chloride_ppm and hcl_ppmv must be >= 0.")

    dp = calc_multi_acid_dew_point(h2o_vol_pct, so3_ppm_vol, gas_pressure_atm, hcl_ppmv)
    t_dp = dp["verhoff_banchero_c"]
    margin = round(coldest_wall_temp_c - t_dp, 2)
    t_hcl = dp["hcl_dew_point_c"]

    if t_hcl is not None and (coldest_wall_temp_c - t_hcl) <= 10.0:
        recommended = "PREHEAT_REQUIRED_HCL_VETO"
        risk_zone = "HCL_CONDENSATION_METALLURGICAL_VETO"
        rationale = (
            f"Condensing HCl risk (T_dp,HCl={t_hcl:.1f} C) attacks 09CrCuSb ND steel, 304, 316L, and TP2 copper. "
            f"Preheat inlet air so wall temperature exceeds {t_hcl + 15.0:.0f} C."
        )
    elif margin <= 20.0:
        if chloride_ppm > 150.0:
            recommended = "09CrCuSb (ND Steel)"
            risk_zone = "SEVERE_H2SO4_AND_CHLORIDE"
            rationale = (
                "Wall temp is near/below H2SO4 dew point with >150 ppm chloride; avoid 304/316L SCC and TP2 copper. "
                "Specify 09CrCuSb ND steel cold-end bundle (< 0.1 MPa)."
            )
        else:
            recommended = "09CrCuSb (ND Steel)"
            risk_zone = "CONDENSING_H2SO4_ZONE"
            rationale = (
                f"Margin ({margin:+.1f} C) is within +20 C of Verhoff-Banchero acid dew point ({t_dp:.1f} C). "
                "09CrCuSb ND steel delivers optimal resistance in < 0.1 MPa flue-gas air preheaters."
            )
    elif margin <= 35.0:
        if chloride_ppm > 50.0:
            recommended = "SUS316L"
            risk_zone = "TRANSITION_CHLORIDE_ZONE"
            rationale = "Moderate H2SO4 margin (+20..+35 C) with elevated chlorides (>50 ppm): select SUS316L over 304."
        else:
            recommended = "09CrCuSb (ND Steel) / SUS316L"
            risk_zone = "TRANSITION_BUFFER_ZONE"
            rationale = "Moderate margin (+20..+35 C) above H2SO4 dew point; 09CrCuSb ND steel or SUS316L recommended."
    else:
        if chloride_ppm > 50.0:
            recommended = "SUS316L"
            risk_zone = "DRY_HIGH_CHLORIDE"
            rationale = "Safe dry margin (>+35 C) above acid dew point, with chlorides >50 ppm favoring SUS316L."
        elif coldest_wall_temp_c <= 180.0 and so3_ppm_vol <= 2.0:
            recommended = "TP2 Copper / SUS304 / 20# Carbon Steel"
            risk_zone = "CLEAN_DRY_AIR_OR_STEAM"
            rationale = "Low-sulfur clean stream well above acid dew point; TP2 copper, SUS304, or 20# carbon steel suitable."
        else:
            recommended = "SUS304 / 20# Carbon Steel"
            risk_zone = "DRY_FLUE_GAS_ZONE"
            rationale = "Safe margin (>+35 C) above Verhoff-Banchero acid dew point; SUS304 or 20# carbon steel suitable."

    return {
        "recommended_material": recommended,
        "risk_zone": risk_zone,
        "margin_above_h2so4_dp_c": margin,
        "dew_points": dp,
        "rationale": rationale,
        "scope_note": "Atmospheric / non-pressurized (< 0.1 MPa) replacement cores and air preheaters; excludes statutory boiler pressure parts.",
    }


def check_regulatory_scope(
    *,
    equipment_type: str,
    design_pressure_mpa: float,
    dn_mm: Optional[float] = None,
    market: str = "EU",
) -> Dict[str, Any]:
    """Verify non-statutory < 0.1 MPa / EU-UK PS <= 0.5 bar or <= DN25 SEP scope boundaries."""
    eq = equipment_type.strip().lower()
    mkt = market.strip().upper()
    p = float(design_pressure_mpa)

    if eq in ("boiler_economizer", "boiler_pressure_part") or ("boiler" in eq and "non_boiler" not in eq):
        return {
            "eligible": False,
            "rule_basis": "TSG 11-2020 Statutory Boiler Exclusion",
            "reason": "Fired boiler pressure parts and pressurized boiler economizers are strictly out of scope.",
        }

    if mkt in ("EU", "UK", "EEA"):
        if p <= 0.05:
            return {
                "eligible": True,
                "rule_basis": "EU 2014/68/EU Art. 1(1) / UK PESR 2016: PS <= 0.5 bar exempt",
                "reason": "Design pressure <= 0.05 MPa (0.5 bar) falls outside PED pressure-equipment conformity; do NOT affix CE/UKCA pressure marks.",
            }
        if dn_mm is not None and dn_mm <= 25:
            return {
                "eligible": True,
                "rule_basis": "EU 2014/68/EU Art. 4(3) / UK PESR 2016 Reg. 8: SEP (DN <= 25)",
                "reason": "Small-bore replacement coil <= DN25 within Sound Engineering Practice (SEP); must NOT bear CE/UKCA pressure marks.",
            }
        return {
            "eligible": False,
            "rule_basis": "EU 2014/68/EU / UK PESR 2016 Boundary",
            "reason": "Export pressure > 0.5 bar (0.05 MPa) with DN > 25 falls outside non-certificated SEP scope.",
        }

    if p < 0.1:
        return {
            "eligible": True,
            "rule_basis": "Atmospheric / Micro-Pressure (< 0.1 MPa) Non-Statutory Scope",
            "reason": "Design pressure < 0.1 MPa falls outside stationary pressure vessel licensing scope.",
        }
    return {
        "eligible": False,
        "rule_basis": "Pressure >= 0.1 MPa Boundary",
        "reason": "Requires project-specific pressure-boundary verification; standard workshop scope is < 0.1 MPa.",
    }
