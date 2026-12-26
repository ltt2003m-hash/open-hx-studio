"""Pure-physics bare-core weight calculator, 6m stock tube cut-list, and anti-corner-cutting quote auditor.

Strictly excludes all pricing or cost formulas.
"""

from __future__ import annotations

import math
from typing import Any, Dict, Optional

TUBE_DENSITIES_KG_M3: Dict[str, float] = {
    "Copper": 8960.0,
    "304": 7930.0,
    "316L": 7980.0,
    "20#": 7850.0,
    "09CrCuSb": 7850.0,
}

FIN_DENSITIES_KG_M3: Dict[str, float] = dict(TUBE_DENSITIES_KG_M3)

_CANON_MATERIALS: Dict[str, str] = {
    "COPPER": "Copper",
    "TP2": "Copper",
    "CU": "Copper",
    "紫铜": "Copper",
    "304": "304",
    "SUS304": "304",
    "S30408": "304",
    "316L": "316L",
    "SUS316L": "316L",
    "S31603": "316L",
    "20#": "20#",
    "20#碳钢": "20#",
    "CARBON_STEEL_20": "20#",
    "09CRCUSB": "09CrCuSb",
    "ND": "09CrCuSb",
    "ND钢": "09CrCuSb",
}


def _canon_material(val: Any, name: str) -> str:
    if not isinstance(val, str) or not val.strip():
        raise ValueError(f"{name} must be a non-empty whitelist material string.")
    key = val.strip().upper().replace(" ", "")
    if key in _CANON_MATERIALS:
        return _CANON_MATERIALS[key]
    raise ValueError(
        f"Unsupported {name} {val!r}. Allowed whitelist: Copper/TP2/紫铜, 304, 316L, 20#/20#碳钢, 09CrCuSb/ND钢."
    )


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
) -> Dict[str, Any]:
    """Compute theoretical bare-core dry metal weight (kg), 6m stock tube cut-list, and surface area (m2)."""
    t_mat = _canon_material(tube_material, "tube_material")
    f_mat = _canon_material(fin_material, "fin_material")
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


def audit_competing_quotes(quote_a_spec: Dict[str, Any], quote_b_spec: Dict[str, Any]) -> Dict[str, Any]:
    """Compare Quote A vs Quote B bare-core metal weight and surface area to flag corner-cutting."""
    a = compute_bare_core_weight(**quote_a_spec)
    b = compute_bare_core_weight(**quote_b_spec)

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
