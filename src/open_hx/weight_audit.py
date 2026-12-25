"""Pure-physics bare-core weight calculator and anti-corner-cutting quote auditor.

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

FIN_DENSITIES_KG_M3: Dict[str, float] = {
    **TUBE_DENSITIES_KG_M3,
    "Aluminum": 2700.0,
}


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
    fin_material: str = "Aluminum",
    fpi: Optional[float] = None,
) -> Dict[str, Any]:
    """Compute theoretical bare-core dry metal weight (kg), header/casing reference weight, and surface area (m2)."""
    if tube_material not in TUBE_DENSITIES_KG_M3:
        raise ValueError(f"Unsupported tube_material {tube_material!r}. Allowed: {tuple(TUBE_DENSITIES_KG_M3)}")
    if fin_material not in FIN_DENSITIES_KG_M3:
        raise ValueError(f"Unsupported fin_material {fin_material!r}. Allowed: {tuple(FIN_DENSITIES_KG_M3)}")
    if isinstance(rows, bool) or not isinstance(rows, int) or rows < 1:
        raise ValueError("rows must be an integer >= 1.")

    if fin_pitch_mm is None:
        if fpi is None or float(fpi) <= 0.0:
            raise ValueError("Either fin_pitch_mm > 0 or fpi > 0 is required.")
        fin_pitch_mm = 25.4 / float(fpi)

    if finned_length_mm <= 0.0 or finned_height_mm <= 0.0 or tube_pitch_mm <= tube_od_mm:
        raise ValueError("Invalid coil geometry or tube_pitch_mm <= tube_od_mm.")
    if tube_wall_mm <= 0.0 or tube_od_mm <= 2.0 * tube_wall_mm:
        raise ValueError("tube_od_mm must exceed 2 * tube_wall_mm.")
    if fin_od_mm <= tube_od_mm or fin_pitch_mm <= fin_thickness_mm or fin_thickness_mm <= 0.0:
        raise ValueError("Invalid fin geometry.")

    l_m = finned_length_mm / 1000.0
    h_m = finned_height_mm / 1000.0
    pt_m = tube_pitch_mm / 1000.0
    od_m = tube_od_mm / 1000.0
    wt_m = tube_wall_mm / 1000.0
    id_m = od_m - 2.0 * wt_m
    fod_m = fin_od_mm / 1000.0
    fp_m = fin_pitch_mm / 1000.0
    ft_m = fin_thickness_mm / 1000.0

    tubes_per_row = max(1, int(math.floor((float(finned_height_mm) + 1e-6) / float(tube_pitch_mm))))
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

    tube_rho = TUBE_DENSITIES_KG_M3[tube_material]
    fin_rho = FIN_DENSITIES_KG_M3[fin_material]
    tube_mass_kg = total_tubes * l_m * tube_vol_per_m * tube_rho
    fin_mass_kg = total_tubes * l_m * fins_per_m * fin_ring_area * ft_m * fin_rho
    bare_core_mass_kg = tube_mass_kg + fin_mass_kg

    depth_m = max(0.12, rows * pt_m * 0.866 + 0.08)
    ubend_allowance_kg = total_tubes * (0.5 * math.pi * pt_m) * tube_vol_per_m * tube_rho
    header_allowance_kg = 2.0 * (h_m + 0.14) * 0.018 * 7900.0 * 0.55
    casing_allowance_kg = 2.0 * (l_m + h_m) * depth_m * 0.0025 * 7900.0
    assembly_min_kg = bare_core_mass_kg + ubend_allowance_kg + header_allowance_kg + casing_allowance_kg * 0.8
    assembly_max_kg = bare_core_mass_kg + ubend_allowance_kg * 1.15 + header_allowance_kg * 1.35 + casing_allowance_kg * 1.45

    return {
        "tubes_per_row": tubes_per_row,
        "total_tubes": total_tubes,
        "fin_pitch_mm": round(fin_pitch_mm, 3),
        "fpi": round(25.4 / fin_pitch_mm, 2),
        "external_area_m2": round(total_ext_area_m2, 2),
        "tube_outer_area_m2": round(tube_outer_area_m2, 2),
        "finning_ratio": round(finning_ratio, 2),
        "tube_mass_kg": round(tube_mass_kg, 2),
        "fin_mass_kg": round(fin_mass_kg, 2),
        "bare_core_mass_kg": round(bare_core_mass_kg, 2),
        "assembly_mass_min_kg": round(assembly_min_kg, 2),
        "assembly_mass_max_kg": round(assembly_max_kg, 2),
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
