"""Pure-physics bare-core weight calculator, 6m stock tube cut-list, and anti-corner-cutting quote auditor.

Strictly excludes all pricing or cost formulas.
"""

from __future__ import annotations

import math
from typing import Any, Dict, Optional

from .materials import list_materials, resolve_material_key

TUBE_DENSITIES_KG_M3: Dict[str, float] = {
    m["key"]: float(m["density_kg_m3"]) for m in list_materials(strict_5alloy_mode=False)
}

FIN_DENSITIES_KG_M3: Dict[str, float] = dict(TUBE_DENSITIES_KG_M3)


def _canon_material(val: Any, name: str, *, strict_5alloy_mode: bool = False) -> str:
    return resolve_material_key(val, strict_5alloy_mode=strict_5alloy_mode, field_name=name)


def _pos_float(val: Any, name: str) -> float:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"{name} must be a positive finite number.")
    f = float(val)
    if not math.isfinite(f) or f <= 0.0:
        raise ValueError(f"{name} must be finite and > 0 (got {val!r}).")
    return f


def compute_bare_core_weight(
    *,
    finned_length_mm: float,
    finned_height_mm: float,
    rows: int,
    tube_pitch_mm: float,
    tube_od_mm: float,
    tube_wall_mm: float,
    tube_material: str,
    fin_od_mm: float,
    fin_pitch_mm: Optional[float] = None,
    fin_thickness_mm: float = 0.35,
    fin_material: str = "Copper",
    fpi: Optional[float] = None,
    strict_5alloy_mode: bool = False,
) -> Dict[str, Any]:
    """Compute theoretical bare-core dry metal weight (kg), 6m stock tube cut-list, and surface area (m2)."""
    t_mat = _canon_material(tube_material, "tube_material", strict_5alloy_mode=strict_5alloy_mode)
    f_mat = _canon_material(fin_material, "fin_material", strict_5alloy_mode=strict_5alloy_mode)
    if isinstance(rows, bool) or not isinstance(rows, int) or rows < 1:
        raise ValueError("rows must be an integer >= 1.")

    fl = _pos_float(finned_length_mm, "finned_length_mm")
    fh = _pos_float(finned_height_mm, "finned_height_mm")
    pt = _pos_float(tube_pitch_mm, "tube_pitch_mm")
    od = _pos_float(tube_od_mm, "tube_od_mm")
    wt = _pos_float(tube_wall_mm, "tube_wall_mm")
    fod = _pos_float(fin_od_mm, "fin_od_mm")
    ft = _pos_float(fin_thickness_mm, "fin_thickness_mm")

    if fin_pitch_mm is None:
        if fpi is None:
            raise ValueError("Either fin_pitch_mm > 0 or fpi > 0 is required.")
        fpi_val = _pos_float(fpi, "fpi")
        fp = 25.4 / fpi_val
    else:
        fp = _pos_float(fin_pitch_mm, "fin_pitch_mm")

    if pt <= od:
        raise ValueError(f"tube_pitch_mm ({pt}) must exceed tube_od_mm ({od}).")
    if od <= 2.0 * wt:
        raise ValueError(f"tube_od_mm ({od}) must exceed 2 * tube_wall_mm ({2.0 * wt}).")
    if fod <= od:
        raise ValueError(f"fin_od_mm ({fod}) must exceed tube_od_mm ({od}).")
    if fp <= ft:
        raise ValueError(f"fin_pitch_mm ({fp}) must exceed fin_thickness_mm ({ft}).")

    l_m = fl / 1000.0
    h_m = fh / 1000.0
    pt_m = pt / 1000.0
    od_m = od / 1000.0
    wt_m = wt / 1000.0
    id_m = od_m - 2.0 * wt_m
    fod_m = fod / 1000.0
    fp_m = fp / 1000.0
    ft_m = ft / 1000.0

    tubes_per_row = max(1, int(math.floor((fh + 1e-6) / pt)))
    total_tubes = tubes_per_row * int(rows)

    tube_area_per_m = math.pi * od_m
    tube_vol_per_m = math.pi * (od_m * od_m - id_m * id_m) / 4.0

    fins_per_m = 1.0 / fp_m
    fin_ring_area = math.pi * (fod_m * fod_m - od_m * od_m) / 4.0
    fin_surf_per_m = fins_per_m * (2.0 * fin_ring_area + math.pi * fod_m * ft_m)
    bare_exposed_per_m = max(0.0, 1.0 - fins_per_m * ft_m) * tube_area_per_m

    total_ext_area_m2 = total_tubes * l_m * (bare_exposed_per_m + fin_surf_per_m)
    tube_outer_area_m2 = total_tubes * l_m * tube_area_per_m
    finning_ratio = total_ext_area_m2 / tube_outer_area_m2 if tube_outer_area_m2 > 0.0 else 1.0

    tube_rho = TUBE_DENSITIES_KG_M3[t_mat]
    fin_rho = FIN_DENSITIES_KG_M3[f_mat]
    tube_mass_kg = total_tubes * l_m * tube_vol_per_m * tube_rho
    fin_mass_kg = total_tubes * l_m * fins_per_m * fin_ring_area * ft_m * fin_rho
    bare_core_mass_kg = tube_mass_kg + fin_mass_kg

    # Shop-floor 6m stock tube cut-list (with 80 mm tube-sheet/kerf allowance)
    saw_cut_len_mm = round(fl + 80.0, 1)
    u_bends_count = max(0, total_tubes - tubes_per_row)
    exceeds_6m_stock = saw_cut_len_mm > 6000.0
    if exceeds_6m_stock:
        pcs_per_6m_bar = 0
        bars_6m_required = int(math.ceil((total_tubes * saw_cut_len_mm) / 6000.0))
        offcut_scrap_pct = round(((bars_6m_required * 6000.0 - total_tubes * saw_cut_len_mm) / (bars_6m_required * 6000.0)) * 100.0, 2)
    else:
        pcs_per_6m_bar = max(1, int(math.floor(6000.0 / (saw_cut_len_mm + 4.0))))
        bars_6m_required = int(math.ceil(total_tubes / pcs_per_6m_bar))
        offcut_scrap_pct = round(((bars_6m_required * 6000.0 - total_tubes * saw_cut_len_mm) / (bars_6m_required * 6000.0)) * 100.0, 2)

    depth_m = max(0.12, rows * pt_m * 0.8660254 + 0.08)
    ubend_allowance_kg = total_tubes * (0.5 * math.pi * pt_m) * tube_vol_per_m * tube_rho
    header_allowance_kg = 2.0 * (h_m + 0.14) * 0.018 * 7900.0 * 0.55
    casing_allowance_kg = 2.0 * (l_m + h_m) * depth_m * 0.0025 * 7900.0
    assembly_min_kg = bare_core_mass_kg + ubend_allowance_kg + header_allowance_kg + casing_allowance_kg * 0.8
    assembly_max_kg = bare_core_mass_kg + ubend_allowance_kg * 1.15 + header_allowance_kg * 1.35 + casing_allowance_kg * 1.45

    return {
        "tubes_per_row": tubes_per_row,
        "total_tubes": total_tubes,
        "fin_pitch_mm": round(fp, 3),
        "fpi": round(25.4 / fp, 2),
        "external_area_m2": round(total_ext_area_m2, 2),
        "tube_outer_area_m2": round(tube_outer_area_m2, 2),
        "finning_ratio": round(finning_ratio, 2),
        "tube_mass_kg": round(tube_mass_kg, 2),
        "fin_mass_kg": round(fin_mass_kg, 2),
        "bare_core_mass_kg": round(bare_core_mass_kg, 2),
        "assembly_mass_min_kg": round(assembly_min_kg, 2),
        "assembly_mass_max_kg": round(assembly_max_kg, 2),
        "saw_cut_len_mm": saw_cut_len_mm,
        "pcs_per_6m_bar": pcs_per_6m_bar,
        "bars_6m_required": bars_6m_required,
        "u_bends_count": u_bends_count,
        "offcut_scrap_pct": max(0.0, offcut_scrap_pct),
        "exceeds_6m_stock": exceeds_6m_stock,
    }


def audit_competing_quotes(
    quote_a_spec: Dict[str, Any],
    quote_b_spec: Dict[str, Any],
    *,
    strict_5alloy_mode: bool = False,
) -> Dict[str, Any]:
    """Compare Quote A vs Quote B bare-core metal weight and surface area to flag corner-cutting."""
    spec_a = {**quote_a_spec, "strict_5alloy_mode": bool(quote_a_spec.get("strict_5alloy_mode", strict_5alloy_mode))}
    spec_b = {**quote_b_spec, "strict_5alloy_mode": bool(quote_b_spec.get("strict_5alloy_mode", strict_5alloy_mode))}
    a = compute_bare_core_weight(**spec_a)
    b = compute_bare_core_weight(**spec_b)

    mass_delta_kg = round(b["bare_core_mass_kg"] - a["bare_core_mass_kg"], 2)
    mass_delta_pct = round((mass_delta_kg / a["bare_core_mass_kg"]) * 100.0, 2) if a["bare_core_mass_kg"] > 0 else 0.0
    area_delta_m2 = round(b["external_area_m2"] - a["external_area_m2"], 2)
    area_delta_pct = round((area_delta_m2 / a["external_area_m2"]) * 100.0, 2) if a["external_area_m2"] > 0 else 0.0

    if mass_delta_pct <= -15.0 or area_delta_pct <= -15.0:
        verdict = "HIGH_RISK_SPEC_DOWNGRADE"
    elif abs(mass_delta_pct) >= 5.0 or abs(area_delta_pct) >= 5.0:
        verdict = "MINOR_VARIANCE"
    else:
        verdict = "SPEC_PARITY_OK"

    return {
        "verdict": verdict,
        "quote_a": a,
        "quote_b": b,
        "mass_delta_kg": mass_delta_kg,
        "mass_delta_pct": mass_delta_pct,
        "area_delta_m2": area_delta_m2,
        "area_delta_pct": area_delta_pct,
    }


def generate_weighbridge_sheet(
    theoretical_mass_kg: Optional[float] = None,
    measured_mass_kg: Optional[float] = None,
    tolerance_pct: float = 3.0,
    equipment_tag: str = "HX-COIL-01",
    spec: Optional[Dict[str, Any]] = None,
    spare_accessories_kg: float = 0.0,
) -> Dict[str, Any]:
    """生成±3%地磅出厂过磅核重验收单（核对理论干重、附件、实测过磅重量及偏差预警）。"""
    bare_core_audit: Optional[Dict[str, Any]] = None
    if spec is not None:
        bare_core_audit = compute_bare_core_weight(**spec)
        if theoretical_mass_kg is None:
            theoretical_mass_kg = 0.5 * (
                float(bare_core_audit["assembly_mass_min_kg"]) + float(bare_core_audit["assembly_mass_max_kg"])
            )

    if theoretical_mass_kg is None or float(theoretical_mass_kg) <= 0.0:
        raise ValueError("theoretical_mass_kg (or valid spec) must be positive.")

    base_kg = float(theoretical_mass_kg)
    acc_kg = max(0.0, float(spare_accessories_kg))
    target_kg = round(base_kg + acc_kg, 2)
    tol = max(0.5, min(15.0, float(tolerance_pct)))
    lower_kg = round(target_kg * (1.0 - tol / 100.0), 2)
    upper_kg = round(target_kg * (1.0 + tol / 100.0), 2)

    measured_val: Optional[float] = None
    delta_kg: Optional[float] = None
    delta_pct: Optional[float] = None
    if measured_mass_kg is not None:
        measured_val = round(float(measured_mass_kg), 2)
        if measured_val <= 0.0:
            raise ValueError("measured_mass_kg must be > 0.")
        delta_kg = round(measured_val - target_kg, 2)
        delta_pct = round((delta_kg / target_kg) * 100.0, 2)
        if measured_val < lower_kg:
            verdict = "UNDERWEIGHT_ALERT"
            note = f"Measured mass {measured_val:.2f} kg < -{tol:.1f}% limit ({lower_kg:.2f} kg): audit tube wall / missing rows or headers."
        elif measured_val > upper_kg:
            verdict = "OVERWEIGHT_AUDIT"
            note = f"Measured mass {measured_val:.2f} kg > +{tol:.1f}% limit ({upper_kg:.2f} kg): verify scale tare or unlogged heavy nozzles."
        else:
            verdict = "PASS"
            note = f"Measured mass {measured_val:.2f} kg is within +/-{tol:.1f}% acceptance band [{lower_kg:.2f}, {upper_kg:.2f}] kg."
    else:
        verdict = "PENDING_WEIGHBRIDGE"
        note = f"Awaiting final dry weighbridge reading; valid pass window [{lower_kg:.2f}, {upper_kg:.2f}] kg (+/-{tol:.1f}%)."

    lines = [
        "====================================================================",
        f"FINISHED EQUIPMENT WEIGHBRIDGE ACCEPTANCE SHEET ({equipment_tag})",
        "====================================================================",
        f"Theoretical Dry Mass (kg)   : {base_kg:>10.2f}",
        f"Included Accessories (kg)   : {acc_kg:>10.2f}",
        f"Target Gross Dry Mass (kg)  : {target_kg:>10.2f}",
        f"Acceptance Band (+/-{tol:.1f}%)  : [{lower_kg:.2f}, {upper_kg:.2f}] kg",
        f"Measured Weighbridge (kg)   : {f'{measured_val:.2f}' if measured_val is not None else '[   __________   ]':>10}",
        f"Variance (kg / %)           : {f'{delta_kg:+.2f} kg ({delta_pct:+.2f}%)' if delta_kg is not None else 'PENDING'}",
        f"Audit Verdict               : {verdict}",
        "--------------------------------------------------------------------",
        f"Remark: {note}",
        "QA Inspector: _____________   Date: _____________",
        "====================================================================",
    ]

    return {
        "equipment_tag": str(equipment_tag),
        "theoretical_mass_kg": round(base_kg, 2),
        "spare_accessories_kg": round(acc_kg, 2),
        "target_gross_kg": target_kg,
        "tolerance_pct": round(tol, 2),
        "lower_limit_kg": lower_kg,
        "upper_limit_kg": upper_kg,
        "measured_mass_kg": measured_val,
        "delta_kg": delta_kg,
        "delta_pct": delta_pct,
        "verdict": verdict,
        "note": note,
        "bare_core_audit": bare_core_audit,
        "sheet_text": "\n".join(lines) + "\n",
    }
