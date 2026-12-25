"""OpenHX-Studio: Deterministic Industrial Heat-Exchanger Engineering Engine."""

from .cad_export import (
    check_stl_watertight,
    generate_coil_dxf,
    generate_coil_scad,
    generate_coil_stl,
    generate_confirmation_svg,
    generate_datasheet_csv,
    generate_datasheet_json,
    generate_flange_dxf,
    generate_flange_stl,
    validate_r12_dxf,
)
from .corrosion import calc_multi_acid_dew_point, check_regulatory_scope, select_corrosion_material
from .flange import check_flange_collision, chord_to_pcd_mm, load_flange_records, match_flange_caliper, render_flange_collision_svg
from .thermo import (
    calc_epsilon_ntu,
    calc_lmtd,
    calc_tubeside_gnielinski,
    calc_wet_coil_psychrometrics,
    if97_hfg_kj_kg,
    if97_psat_mpa,
    if97_tsat_c,
    rate_finned_coil,
    steam_properties_from_gauge,
)
from .weight_audit import audit_competing_quotes, compute_bare_core_weight

__version__ = "1.0.0"

__all__ = [
    "__version__",
    "calc_lmtd",
    "calc_epsilon_ntu",
    "calc_wet_coil_psychrometrics",
    "calc_tubeside_gnielinski",
    "rate_finned_coil",
    "if97_psat_mpa",
    "if97_tsat_c",
    "if97_hfg_kj_kg",
    "steam_properties_from_gauge",
    "calc_multi_acid_dew_point",
    "select_corrosion_material",
    "check_regulatory_scope",
    "load_flange_records",
    "chord_to_pcd_mm",
    "match_flange_caliper",
    "check_flange_collision",
    "render_flange_collision_svg",
    "compute_bare_core_weight",
    "audit_competing_quotes",
    "generate_flange_dxf",
    "generate_coil_dxf",
    "validate_r12_dxf",
    "generate_flange_stl",
    "generate_coil_stl",
    "check_stl_watertight",
    "generate_coil_scad",
    "generate_confirmation_svg",
    "generate_datasheet_json",
    "generate_datasheet_csv",
]
