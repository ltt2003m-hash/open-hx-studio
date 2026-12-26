"""Multi-acid flue-gas dew point correlations, 5-alloy SSOT industrial selection matrix, and statutory scope boundaries."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, Optional

from .materials import load_industrial_materials

DATA_PATH = Path(__file__).resolve().parent / "data" / "materials_5std.json"


def _is_finite_num(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val))


def load_materials_matrix(strict_5alloy_mode: bool = False) -> Dict[str, Any]:
    """Load 5-alloy SSOT industrial matrix (Copper, 304, 316L, 20#, 09CrCuSb)."""
    return load_industrial_materials(strict_5alloy_mode=strict_5alloy_mode)


def _make_dp_warning(
    code: str,
    parameter: str,
    value: float,
    valid_range: list[float],
    severity: str,
    message: str,
    citation: str,
) -> Dict[str, Any]:
    return {
        "code": code,
        "parameter": parameter,
        "value": 0.0 if abs(value) < 1e-12 else round(float(value), 6),
        "valid_range": [float(valid_range[0]), float(valid_range[1])],
        "severity": severity,
        "citation": citation,
        "message": message,
    }


def calc_multi_acid_dew_point(
    h2o_vol_pct: float,
    so3_ppm_vol: float,
    gas_pressure_atm: float = 1.0,
    hcl_ppmv: float = 0.0,
    *,
    strict_domain_check: bool = False,
) -> Dict[str, Any]:
    """Compute H2SO4 dew points (Verhoff-Banchero 1974, Okkes 1987 [atm], ZareNezhad 2009) and HCl dew point (Kiang 1981).

    Includes 3-model consensus (median), spread check (> 12 C triggers ACID_DP_MODEL_SPREAD_HIGH),
    and partial-pressure validity warnings. Allows so3_ppm_vol == 0.0 for sulfur-free streams.
    """
    if not (
        _is_finite_num(h2o_vol_pct)
        and _is_finite_num(so3_ppm_vol)
        and _is_finite_num(gas_pressure_atm)
        and _is_finite_num(hcl_ppmv)
    ):
        raise ValueError("All dew-point inputs must be finite real numbers.")
    if not isinstance(strict_domain_check, bool):
        raise ValueError("strict_domain_check must be a boolean.")
    if (
        not (0.0 < float(h2o_vol_pct) < 100.0)
        or not (0.0 <= float(so3_ppm_vol) <= 10000.0)
        or float(gas_pressure_atm) <= 0.0
        or float(hcl_ppmv) < 0.0
    ):
        raise ValueError(
            "Require 0 < h2o_vol_pct < 100, 0 <= so3_ppm_vol <= 10000, gas_pressure_atm > 0, hcl_ppmv >= 0."
        )

    h2o = float(h2o_vol_pct)
    so3 = float(so3_ppm_vol)
    patm = float(gas_pressure_atm)
    hcl = float(hcl_ppmv)

    p_h2o_atm = (h2o / 100.0) * patm
    p_h2o_mmhg = p_h2o_atm * 760.0
    ln_h2o = math.log(p_h2o_mmhg)

    pw_kpa = p_h2o_atm * 101.325
    ln_r = math.log(max(1e-9, pw_kpa) / 0.61121)
    denom_w = 17.625 - ln_r
    if denom_w <= 0.5:
        raise ValueError("Water vapor partial pressure exceeds Magnus correlation validity bound.")
    t_water_dp_c = (243.04 * ln_r) / denom_w

    t_vb_c: Optional[float] = None
    t_vb_k: Optional[float] = None
    t_okkes_c: Optional[float] = None
    t_zn_c: Optional[float] = None
    h2so4_consensus_c: Optional[float] = None
    h2so4_spread_c: float = 0.0
    p_so3_mmhg = 0.0
    validity_warnings: list[Dict[str, Any]] = []

    if so3 > 0.0:
        p_so3_atm = (so3 / 1e6) * patm
        p_so3_mmhg = p_so3_atm * 760.0
        ln_so3 = math.log(p_so3_mmhg)

        inv_t_k = 2.276 - 0.02943 * ln_h2o - 0.0858 * ln_so3 + 0.0062 * ln_h2o * ln_so3
        if inv_t_k <= 0.0:
            raise ValueError("Inputs outside Verhoff-Banchero valid domain.")
        t_k_raw = 1000.0 / inv_t_k
        t_vb_raw = t_k_raw - 273.15
        if t_vb_raw < t_water_dp_c - 0.5:
            raise ValueError(
                f"Inputs outside Verhoff-Banchero valid domain (predicted {t_vb_raw:.2f} C below pure water dew point {t_water_dp_c:.2f} C)."
            )
        t_vb_val = max(t_water_dp_c, t_vb_raw)
        t_vb_c = round(t_vb_val, 2)
        t_vb_k = round(t_vb_val + 273.15, 2)

        # Okkes (1987) original correlation uses partial pressures in atm
        t_okkes_raw = (
            203.25
            + 27.6 * math.log10(p_h2o_atm)
            + 10.83 * math.log10(p_so3_atm)
            + 1.06 * (max(1e-6, math.log10(p_so3_atm) + 8.0) ** 2.19)
        )
        t_okkes_c = round(max(t_water_dp_c, t_okkes_raw), 2)

        t_zn_raw = 150.0 + 11.664 * ln_so3 + 8.1328 * ln_h2o - 0.383226 * ln_so3 * ln_h2o
        t_zn_c = round(max(t_water_dp_c, t_zn_raw), 2)

        vals_sorted = sorted((t_vb_c, t_okkes_c, t_zn_c))
        h2so4_consensus_c = vals_sorted[1]
        h2so4_spread_c = round(vals_sorted[2] - vals_sorted[0], 2)

        if h2so4_spread_c > 12.0:
            validity_warnings.append(
                _make_dp_warning(
                    "ACID_DP_MODEL_SPREAD_HIGH",
                    "h2so4_spread_c",
                    h2so4_spread_c,
                    [0.0, 12.0],
                    "WARN",
                    f"H2SO4 dew-point 3-model spread ({h2so4_spread_c:.2f} C) exceeds 12 C; verify SO3/H2O partial pressure domain.",
                    "Verhoff-Banchero (1974) / Okkes (1987) / ZareNezhad (2009)",
                )
            )
        if p_h2o_mmhg < 2.0 or p_h2o_mmhg > 380.0:
            validity_warnings.append(
                _make_dp_warning(
                    "ACID_DP_H2O_OUT_OF_RANGE",
                    "p_h2o_mmhg",
                    p_h2o_mmhg,
                    [2.0, 380.0],
                    "WARN",
                    f"P_H2O={p_h2o_mmhg:.2f} mmHg is outside typical flue-gas correlation domain [2, 380] mmHg.",
                    "Verhoff & Banchero (1974)",
                )
            )
        if so3 < 0.5 or so3 > 500.0:
            validity_warnings.append(
                _make_dp_warning(
                    "ACID_DP_SO3_OUT_OF_RANGE",
                    "so3_ppm_vol",
                    so3,
                    [0.5, 500.0],
                    "WARN",
                    f"SO3={so3:.2f} ppmv is outside typical flue-gas correlation domain [0.5, 500] ppmv.",
                    "Okkes (1987) / ZareNezhad (2009)",
                )
            )

    t_hcl_c: Optional[float] = None
    if hcl > 0.0:
        p_hcl_mmhg = (hcl / 1e6) * patm * 760.0
        ln_hcl = math.log(p_hcl_mmhg)
        inv_t_hcl = 3.7368 - 0.1591 * ln_h2o - 0.0326 * ln_hcl + 0.00269 * ln_h2o * ln_hcl
        if inv_t_hcl <= 0.0:
            raise ValueError("Inputs outside Kiang (1981) HCl dew-point domain.")
        t_hcl_c = round(max(t_water_dp_c, 1000.0 / inv_t_hcl - 273.15), 2)

    if strict_domain_check and validity_warnings:
        raise ValueError(f"STRICT_DOMAIN_CHECK_BLOCK: {validity_warnings[0]['message']}")

    return {
        "verhoff_banchero_c": t_vb_c,
        "verhoff_banchero_k": t_vb_k,
        "okkes_1987_c": t_okkes_c,
        "zarenezhad_2009_c": t_zn_c,
        "h2so4_consensus_c": h2so4_consensus_c,
        "h2so4_spread_c": h2so4_spread_c,
        "water_dew_point_c": round(t_water_dp_c, 2),
        "hcl_dew_point_c": t_hcl_c,
        "p_h2o_mmhg": round(p_h2o_mmhg, 4),
        "p_so3_mmhg": round(p_so3_mmhg, 6),
        "validity_warnings": validity_warnings,
    }


def select_corrosion_material(
    *,
    h2o_vol_pct: float,
    so3_ppm_vol: float,
    coldest_wall_temp_c: float,
    gas_pressure_atm: float = 1.0,
    chloride_ppm: float = 0.0,
    hcl_ppmv: float = 0.0,
    seawater_service: bool = False,
    fluoride_present: bool = False,
    ammonia_present: bool = False,
    strict_5alloy_mode: bool = False,
) -> Dict[str, Any]:
    """Select optimal material across the 5-alloy SSOT industrial library (Copper, 304, 316L, 20#, 09CrCuSb)."""
    if not (_is_finite_num(coldest_wall_temp_c) and _is_finite_num(chloride_ppm) and _is_finite_num(hcl_ppmv)):
        raise ValueError("coldest_wall_temp_c, chloride_ppm, and hcl_ppmv must be finite real numbers.")
    for flag_val, flag_name in (
        (seawater_service, "seawater_service"),
        (fluoride_present, "fluoride_present"),
        (ammonia_present, "ammonia_present"),
        (strict_5alloy_mode, "strict_5alloy_mode"),
    ):
        if not isinstance(flag_val, bool):
            raise ValueError(f"{flag_name} must be a boolean.")
    if float(chloride_ppm) < 0.0 or float(hcl_ppmv) < 0.0:
        raise ValueError("chloride_ppm and hcl_ppmv must be >= 0.")

    twall = float(coldest_wall_temp_c)
    cl_ppm = float(chloride_ppm)
    so3 = float(so3_ppm_vol)

    dp = calc_multi_acid_dew_point(h2o_vol_pct, so3_ppm_vol, gas_pressure_atm, hcl_ppmv)
    t_dp_ref = dp["verhoff_banchero_c"] if dp["verhoff_banchero_c"] is not None else dp["water_dew_point_c"]
    margin = round(twall - t_dp_ref, 2)
    t_hcl = dp["hcl_dew_point_c"]

    if t_hcl is not None and (twall - t_hcl) <= 10.0:
        if strict_5alloy_mode:
            recommended = "PREHEAT_REQUIRED_HCL_VETO"
            risk_zone = "HCL_CONDENSATION_METALLURGICAL_VETO"
            rationale = (
                f"Condensing HCl risk (T_dp,HCl={t_hcl:.1f} C) attacks 09CrCuSb ND steel, 304, 316L, and TP2 copper. "
                f"Preheat inlet air so wall temperature exceeds {t_hcl + 15.0:.0f} C."
            )
        else:
            recommended = "Hastelloy C-276"
            risk_zone = "HCL_CONDENSATION_SUPERALLOY_ZONE"
            rationale = (
                f"Condensing HCl risk (T_dp,HCl={t_hcl:.1f} C) attacks carbon/ND steel, 304, 316L, and copper; "
                f"specify Hastelloy C-276 (UNS N10276) or preheat wall above {t_hcl + 15.0:.0f} C."
            )
    elif seawater_service or cl_ppm > 5000.0:
        if strict_5alloy_mode:
            recommended = "SUS316L"
            risk_zone = "SEAWATER_EXCEEDS_5ALLOY_LIMIT"
            rationale = (
                f"Seawater / high-chloride ({cl_ppm:.0f} ppm Cl-) exceeds standard 5-alloy corrosion envelope; "
                "SUS316L shown as baseline only — reduce chloride concentration or consult specialty marine metallurgy."
            )
        elif fluoride_present:
            recommended = "Inconel 625 / Hastelloy C-276"
            risk_zone = "SEAWATER_FLUORIDE_SUPERALLOY_ZONE"
            rationale = (
                f"Seawater/high-chloride ({cl_ppm:.0f} ppm Cl-) combined with fluorides/HF attacks titanium (TA2); "
                "specify Inconel 625 (UNS N06625) or Hastelloy C-276."
            )
        elif ammonia_present:
            recommended = "TA2 (Titanium Gr.2)"
            risk_zone = "SEAWATER_AMMONIA_TITANIUM_ZONE"
            rationale = (
                f"Seawater/high-chloride ({cl_ppm:.0f} ppm Cl-) with ammonia excludes CuNi 90/10 (SCC risk); "
                "specify TA2 (ASME SB-338 Gr.2, Cl- > 20000 ppm)."
            )
        else:
            recommended = "TA2 (Titanium Gr.2) / CuNi 90/10"
            risk_zone = "SEAWATER_MARINE_ALLOY_ZONE"
            rationale = (
                f"Seawater / high-chloride service ({cl_ppm:.0f} ppm Cl-) requires marine metallurgy: "
                "TA2 (ASME SB-338 Gr.2, v <= 6.0 m/s) or CuNi 90/10 (C70600, anti-biofouling, v <= 2.5 m/s)."
            )
    elif dp["verhoff_banchero_c"] is None:
        if fluoride_present:
            if strict_5alloy_mode:
                recommended = "SUS316L"
                risk_zone = "FLUORIDE_EXCEEDS_5ALLOY_LIMIT"
                rationale = "Fluoride-bearing gas/liquid stream exceeds the 5-alloy shop envelope; SUS316L shown as baseline only — mitigate HF/fluorides before contact."
            else:
                recommended = "Inconel 625 / Hastelloy C-276"
                risk_zone = "FLUORIDE_SUPERALLOY_ZONE"
                rationale = "Fluoride/HF-bearing stream requires Ni-Cr-Mo alloy (Inconel 625 or Hastelloy C-276); avoid titanium (TA2)."
        elif cl_ppm > 250.0:
            if strict_5alloy_mode:
                recommended = "SUS316L"
                risk_zone = "HIGH_CHLORIDE_EXCEEDS_5ALLOY_LIMIT"
                rationale = f"Chlorides ({cl_ppm:.0f} ppm) exceed SUS316L 250 ppm threshold; lower temperature/chloride or pretreat water."
            elif cl_ppm <= 2000.0 and twall <= 315.0:
                recommended = "2205 Duplex Stainless Steel"
                risk_zone = "HIGH_CHLORIDE_DUPLEX_ZONE"
                rationale = f"Elevated chlorides ({cl_ppm:.0f} ppm, 250..2000 ppm) favor 2205 Duplex (UNS S32205) for chloride-SCC resistance."
            else:
                recommended = "TA2 (Titanium Gr.2)"
                risk_zone = "HIGH_CHLORIDE_TITANIUM_ZONE"
                rationale = f"High chlorides ({cl_ppm:.0f} ppm) exceed duplex stainless limit; specify TA2 (Titanium Gr.2)."
        elif margin <= 10.0:
            recommended = "SUS316L" if cl_ppm > 50.0 else "SUS304 / SUS316L"
            risk_zone = "WATER_CONDENSATION_ZONE"
            rationale = (
                f"Sulfur-free stream near water dew point ({dp['water_dew_point_c']:.1f} C, margin {margin:+.1f} C); "
                "specify austenitic stainless steel (316L if chloride >50 ppm)."
            )
        elif cl_ppm > 50.0:
            recommended = "SUS316L"
            risk_zone = "DRY_HIGH_CHLORIDE"
            rationale = "Sulfur-free dry gas with elevated chlorides (>50 ppm): select SUS316L."
        elif twall > 450.0 and not strict_5alloy_mode:
            recommended = "Inconel 625"
            risk_zone = "HIGH_TEMP_SUPERALLOY_ZONE"
            rationale = f"Wall temp ({twall:.1f} C) exceeds 316L 450 C ceiling; specify Inconel 625 (up to 649 C)."
        elif twall <= 180.0 and not ammonia_present:
            recommended = "TP2 Copper / SUS304 / 20# Carbon Steel"
            risk_zone = "CLEAN_DRY_AIR_OR_STEAM"
            rationale = "Sulfur-free clean stream well above water dew point; TP2 copper, SUS304, or 20# carbon steel suitable."
        else:
            recommended = "SUS304 / 20# Carbon Steel"
            risk_zone = "DRY_FLUE_GAS_ZONE"
            rationale = "Sulfur-free dry stream above 180 C (or ammonia-bearing); SUS304 or 20# carbon steel suitable."
    elif margin <= 20.0:
        if twall > 400.0:
            if strict_5alloy_mode:
                recommended = "SUS316L"
                risk_zone = "HIGH_TEMP_H2SO4_EXCEEDS_ND_LIMIT"
                rationale = f"Wall temp ({twall:.1f} C) exceeds 09CrCuSb 400 C limit under sulfur gas; SUS316L shown up to 450 C with acid-margin monitoring."
            else:
                recommended = "Inconel 625"
                risk_zone = "HIGH_TEMP_SULFUR_SUPERALLOY_ZONE"
                rationale = f"Wall temp ({twall:.1f} C) exceeds 09CrCuSb 400 C limit under sulfur gas; specify Inconel 625 (up to 649 C)."
        elif cl_ppm > 150.0:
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
                f"Margin ({margin:+.1f} C) is within +20 C of Verhoff-Banchero acid dew point ({t_dp_ref:.1f} C). "
                "09CrCuSb ND steel delivers optimal resistance in < 0.1 MPa flue-gas air preheaters."
            )
    elif margin <= 35.0:
        if cl_ppm > 50.0:
            recommended = "SUS316L"
            risk_zone = "TRANSITION_CHLORIDE_ZONE"
            rationale = "Moderate H2SO4 margin (+20..+35 C) with elevated chlorides (>50 ppm): select SUS316L over 304."
        else:
            recommended = "09CrCuSb (ND Steel) / SUS316L"
            risk_zone = "TRANSITION_BUFFER_ZONE"
            rationale = "Moderate margin (+20..+35 C) above H2SO4 dew point; 09CrCuSb ND steel or SUS316L recommended."
    else:
        if twall > 450.0:
            if strict_5alloy_mode:
                recommended = "SUS316L"
                risk_zone = "TEMP_EXCEEDS_316L_LIMIT"
                rationale = f"Wall temp ({twall:.1f} C) exceeds 316L 450 C limit in the 5-alloy shop envelope; reduce gas temperature before tube contact."
            else:
                recommended = "Inconel 625"
                risk_zone = "HIGH_TEMP_SUPERALLOY_ZONE"
                rationale = f"Wall temp ({twall:.1f} C) exceeds 316L 450 C limit; specify Inconel 625 (up to 649 C)."
        elif cl_ppm > 50.0:
            recommended = "SUS316L"
            risk_zone = "DRY_HIGH_CHLORIDE"
            rationale = "Safe dry margin (>+35 C) above acid dew point, with chlorides >50 ppm favoring SUS316L."
        elif twall <= 180.0 and so3 <= 2.0 and not ammonia_present:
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
        "strict_5alloy_mode": strict_5alloy_mode,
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
    if not isinstance(equipment_type, str) or not equipment_type.strip():
        raise ValueError("equipment_type must be a non-empty string.")
    if not isinstance(market, str) or not market.strip():
        raise ValueError("market must be a non-empty string.")
    if not _is_finite_num(design_pressure_mpa) or float(design_pressure_mpa) < 0.0:
        raise ValueError("design_pressure_mpa must be a finite number >= 0.")
    if dn_mm is not None:
        if not _is_finite_num(dn_mm) or float(dn_mm) <= 0.0:
            raise ValueError("dn_mm must be a finite positive number when provided.")
        dn_val: Optional[float] = float(dn_mm)
    else:
        dn_val = None

    eq = equipment_type.strip().lower()
    mkt = market.strip().upper()
    p = float(design_pressure_mpa)

    if (
        eq in ("boiler_economizer", "boiler_pressure_part", "statutory_high_pressure_check")
        or ("boiler" in eq and "non_boiler" not in eq)
        or "statutory" in eq
        or "high_pressure" in eq
    ):
        return {
            "eligible": False,
            "rule_basis": "TSG 11-2020 / PED Statutory Exclusion",
            "reason": "Fired boiler pressure parts and statutory high-pressure vessels are strictly out of non-statutory workshop scope.",
        }

    if mkt in ("EU", "UK", "EEA"):
        if p <= 0.05:
            return {
                "eligible": True,
                "rule_basis": "EU 2014/68/EU Art. 1(1) / UK PESR 2016: PS <= 0.5 bar exempt",
                "reason": "Design pressure <= 0.05 MPa (0.5 bar) falls outside PED pressure-equipment conformity; do NOT affix CE/UKCA pressure marks.",
            }
        if dn_val is not None and dn_val <= 25.0:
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
