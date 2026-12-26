"""OpenHX-Studio 零依赖标准 MCP (Model Context Protocol) stdio JSON-RPC 2.0 服务端。"""

from __future__ import annotations

import json
import sys
from typing import Any, BinaryIO, Callable, Dict, List, Optional

from .benchmarks import run_literature_benchmarks
from .cad_export import calc_sheet_metal_bend_allowance
from .corrosion import select_corrosion_material
from .flange import check_flange_collision, match_flange_caliper
from .materials import get_material_props_at_temp, list_materials
from .step_export import generate_coil_step, generate_flange_step, validate_step_ap214
from .thermo import (
    calc_shellside_bell_delaware,
    calc_thin_wall_precheck,
    calc_tube_vibration_tema,
    calc_tubeside_gnielinski,
    compare_experimental_data,
    rate_finned_coil,
    sweep_parameter,
)
from .weight_audit import compute_bare_core_weight, generate_weighbridge_sheet
from .workshop_pkg import (
    calc_welding_wps_card,
    generate_caliper_gauge_card,
    generate_cnc_drilling_gcode,
    generate_pressure_test_record,
    generate_skip_welding_plan,
    optimize_cutting_stock_1d,
)

SERVER_NAME = "open-hx-studio"
SERVER_VERSION = "1.1.0"
PROTOCOL_VERSION = "2024-11-05"


def _resolve_flange_record(args: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
    rec = args.get(f"{prefix}record")
    if isinstance(rec, dict):
        return rec
    dn_mm = args.get(f"{prefix}dn_mm")
    standard = args.get(f"{prefix}standard")
    pressure_class = args.get(f"{prefix}pressure_class")
    if dn_mm is None and standard is None:
        raise ValueError(f"Provide either '{prefix}record' dict or '{prefix}dn_mm' + '{prefix}standard'.")
    matches = match_flange_caliper(
        dn_mm=int(dn_mm) if dn_mm is not None else None,
        standard=standard,
        pressure_class=pressure_class,
        top_k=1,
    )
    if not matches:
        raise ValueError(f"No flange record matched dn_mm={dn_mm}, standard={standard}, pressure_class={pressure_class}.")
    return matches[0]


def _tool_check_flange_collision(args: Dict[str, Any]) -> Dict[str, Any]:
    if "rec_a" in args and "rec_b" in args:
        return check_flange_collision(args["rec_a"], args["rec_b"])
    dn_mm = args.get("dn_mm")
    std_a = args.get("std_a")
    std_b = args.get("std_b")
    if dn_mm is None or not std_a or not std_b:
        raise ValueError("Provide either (rec_a, rec_b) or (dn_mm, std_a, std_b).")
    ma = match_flange_caliper(dn_mm=int(dn_mm), standard=str(std_a), pressure_class=args.get("class_a"), top_k=1)
    mb = match_flange_caliper(dn_mm=int(dn_mm), standard=str(std_b), pressure_class=args.get("class_b"), top_k=1)
    if not ma or not mb:
        raise ValueError(f"Could not match flange pair for DN{dn_mm}: {std_a} vs {std_b}.")
    return check_flange_collision(ma[0], mb[0])


def _tool_generate_flange_step(args: Dict[str, Any]) -> Dict[str, Any]:
    rec = _resolve_flange_record(args)
    step_text = generate_flange_step(
        rec,
        thickness_mm=args.get("thickness_mm"),
        bore_mm=args.get("bore_mm"),
    )
    return {
        "flange": {"dn": rec.get("dn"), "standard": rec.get("standard"), "pressure_class": rec.get("pressure_class")},
        "validation": validate_step_ap214(step_text),
        "step_text": step_text,
    }


def _tool_generate_coil_step(args: Dict[str, Any]) -> Dict[str, Any]:
    spec = args.get("spec") if isinstance(args.get("spec"), dict) else {
        k: v for k, v in args.items()
        if k in ("finned_length_mm", "finned_height_mm", "rows", "tube_pitch_mm", "tube_od_mm", "fin_od_mm", "fin_pitch_mm")
    }
    if not spec:
        spec = {"finned_length_mm": 1200.0, "finned_height_mm": 800.0, "rows": 4, "tube_pitch_mm": 50.0, "tube_od_mm": 21.3}
    flange_rec = None
    if isinstance(args.get("flange_record"), dict):
        flange_rec = args["flange_record"]
    elif args.get("dn_mm") is not None and args.get("standard"):
        flange_rec = _resolve_flange_record(args)
    step_text = generate_coil_step(spec, flange_rec)
    return {
        "validation": validate_step_ap214(step_text),
        "step_text": step_text,
    }


def _tool_list_industrial_materials(args: Dict[str, Any]) -> Dict[str, Any]:
    strict_raw = args.get("strict_5alloy_mode", False)
    if not isinstance(strict_raw, bool):
        raise ValueError("strict_5alloy_mode must be a boolean.")
    strict_mode = strict_raw
    mat = args.get("material")
    temp_c = args.get("temp_c")
    if mat:
        t_eval = 20.0 if temp_c is None else float(temp_c)
        return {
            "strict_5alloy_mode": strict_mode,
            "material": get_material_props_at_temp(
                str(mat),
                t_eval,
                strict_5alloy_mode=strict_mode,
                clamp_temp=True,
            ),
        }
    mats = list_materials(strict_5alloy_mode=strict_mode)
    if temp_c is not None:
        mats = [
            get_material_props_at_temp(m["key"], float(temp_c), strict_5alloy_mode=strict_mode, clamp_temp=True)
            for m in mats
        ]
    return {
        "strict_5alloy_mode": strict_mode,
        "count": len(mats),
        "materials": mats,
    }


MCP_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "rate_finned_coil",
        "description": "Coupled finned-tube heat exchanger thermo-hydraulic solver (Briggs-Young / Gray-Webb air-side, Gnielinski tube-side, wet-coil psychrometrics, preheater <100 kPa gate).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "finned_length_mm": {"type": "number", "default": 1200.0},
                "finned_height_mm": {"type": "number", "default": 800.0},
                "rows": {"type": "integer", "default": 4},
                "tube_pitch_mm": {"type": "number", "default": 50.0},
                "tube_od_mm": {"type": "number", "default": 21.3},
                "tube_wall_mm": {"type": "number", "default": 2.0},
                "tube_material": {"type": "string", "default": "304"},
                "fin_od_mm": {"type": "number", "default": 43.0},
                "fin_pitch_mm": {"type": "number", "default": 3.2},
                "fin_thickness_mm": {"type": "number", "default": 0.35},
                "fin_material": {"type": "string", "default": "Copper"},
                "fin_bond_method": {"type": "string", "default": "integral_rolled"},
                "airflow_m3_h": {"type": "number", "default": 15000.0},
                "t_air_in_c": {"type": "number", "default": 20.0},
                "rh_air_in_pct": {"type": "number", "default": 55.0},
                "tube_fluid": {"type": "string", "default": "saturated_steam"},
                "t_tube_in_c": {"type": "number", "default": 143.6},
                "steam_gauge_mpa": {"type": "number"},
                "liquid_flow_m3_h": {"type": "number", "default": 12.0},
                "glycol_wt_pct": {"type": "number", "default": 0.0},
                "circuits": {"type": "integer"},
                "flow_arrangement": {"type": "string", "default": "cross_counterflow"},
                "row_pitch_mm": {"type": "number"},
                "air_correlation": {"type": "string", "default": "briggs_young"},
                "equipment_type": {"type": "string", "default": "finned_coil"},
                "max_air_dp_kpa": {"type": "number", "default": 100.0},
                "strict_5alloy_mode": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "calc_shellside_bell_delaware",
        "description": "Bell-Delaware (1963) / Taborek (1983) shell-side heat transfer and pressure drop solver with Jc/Jl/Jb/Js/Jr and Rl/Rb/Rs corrections.",
        "inputSchema": {
            "type": "object",
            "required": ["di_mm", "tube_od_mm", "tube_pitch_mm", "baffle_spacing_mm", "n_baffles", "mass_flow_kg_s", "rho_kg_m3", "cp_kj_kg_k", "mu_pa_s", "k_w_mk"],
            "properties": {
                "di_mm": {"type": "number"},
                "tube_od_mm": {"type": "number"},
                "tube_pitch_mm": {"type": "number"},
                "layout_angle_deg": {"type": "integer", "enum": [30, 45, 90], "default": 30},
                "baffle_spacing_mm": {"type": "number"},
                "baffle_cut_pct": {"type": "number", "default": 22.0},
                "n_baffles": {"type": "integer"},
                "otl_mm": {"type": "number"},
                "sealing_strip_pairs": {"type": "integer", "default": 0},
                "mass_flow_kg_s": {"type": "number"},
                "rho_kg_m3": {"type": "number"},
                "cp_kj_kg_k": {"type": "number"},
                "mu_pa_s": {"type": "number"},
                "k_w_mk": {"type": "number"},
            },
        },
    },
    {
        "name": "calc_tubeside_gnielinski",
        "description": "Tube-side Gnielinski heat transfer, Petukhov/Haaland/Colebrook rough-pipe friction, and velocity erosion check.",
        "inputSchema": {
            "type": "object",
            "required": ["finned_length_mm", "finned_height_mm", "rows", "tube_pitch_mm", "tube_od_mm", "tube_wall_mm", "tube_material", "liquid_flow_m3_h"],
            "properties": {
                "finned_length_mm": {"type": "number"},
                "finned_height_mm": {"type": "number"},
                "rows": {"type": "integer"},
                "tube_pitch_mm": {"type": "number"},
                "tube_od_mm": {"type": "number"},
                "tube_wall_mm": {"type": "number"},
                "tube_material": {"type": "string"},
                "liquid_flow_m3_h": {"type": "number"},
                "liquid_mean_temp_c": {"type": "number", "default": 45.0},
                "glycol_wt_pct": {"type": "number", "default": 0.0},
                "circuits": {"type": "integer"},
                "roughness_mm": {"type": "number", "default": 0.0},
                "friction_model": {"type": "string", "enum": ["petukhov", "haaland", "colebrook"], "default": "petukhov"},
                "apply_entrance_factor": {"type": "boolean", "default": False},
                "strict_5alloy_mode": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "calc_tube_vibration_tema",
        "description": "TEMA RGP-RCB-4.53 & Connors fluid-elastic instability critical velocity and Strouhal vortex-shedding check.",
        "inputSchema": {
            "type": "object",
            "required": ["tube_od_mm", "tube_wall_mm", "tube_pitch_mm", "unsupported_span_mm", "crossflow_velocity_m_s", "shell_fluid_rho_kg_m3"],
            "properties": {
                "tube_od_mm": {"type": "number"},
                "tube_wall_mm": {"type": "number"},
                "tube_pitch_mm": {"type": "number"},
                "unsupported_span_mm": {"type": "number"},
                "crossflow_velocity_m_s": {"type": "number"},
                "shell_fluid_rho_kg_m3": {"type": "number"},
                "tube_fluid_rho_kg_m3": {"type": "number", "default": 1000.0},
                "tube_material": {"type": "string", "default": "304"},
                "design_temp_c": {"type": "number", "default": 20.0},
                "support_condition": {"type": "string", "enum": ["fixed_fixed", "fixed_pinned", "pinned_pinned"], "default": "fixed_pinned"},
                "eval_baffle_window": {"type": "boolean", "default": False},
                "strict_5alloy_mode": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "calc_thin_wall_precheck",
        "description": "ASME Sec VIII Div.1 / GB/T 150 thin-wall internal pressure engineering pre-estimate (non-statutory; enforces <0.1 MPa / <100 kPa preheater redline).",
        "inputSchema": {
            "type": "object",
            "required": ["design_pressure_mpa", "shell_id_mm", "shell_thickness_mm"],
            "properties": {
                "standard": {"type": "string", "enum": ["GB_T_150", "ASME_VIII_DIV1"], "default": "GB_T_150"},
                "material": {"type": "string", "default": "304"},
                "design_pressure_mpa": {"type": "number"},
                "design_temp_c": {"type": "number", "default": 100.0},
                "shell_id_mm": {"type": "number"},
                "shell_thickness_mm": {"type": "number"},
                "head_type": {"type": "string", "enum": ["ellipsoidal_2_1", "flat_cover"], "default": "ellipsoidal_2_1"},
                "head_thickness_mm": {"type": "number"},
                "weld_joint_efficiency": {"type": "number", "default": 0.85},
                "corrosion_allowance_mm": {"type": "number", "default": 1.0},
                "equipment_type": {"type": "string", "default": "shell_and_tube"},
                "dp_kpa": {"type": "number"},
                "strict_5alloy_mode": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "sweep_parameter",
        "description": "Run 1D engineering parameter sensitivity sweep with physical feasibility boundary flags.",
        "inputSchema": {
            "type": "object",
            "required": ["base_spec", "param_name", "values"],
            "properties": {
                "base_spec": {"type": "object"},
                "param_name": {"type": "string"},
                "values": {"type": "array", "items": {"type": "number"}},
                "strict_5alloy_mode": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "select_corrosion_material",
        "description": "Multi-acid dew point calculation (Verhoff-Banchero, Okkes, ZareNezhad, Kiang HCl) and 5-alloy SSOT material selection.",
        "inputSchema": {
            "type": "object",
            "required": ["h2o_vol_pct", "so3_ppm_vol", "coldest_wall_temp_c"],
            "properties": {
                "h2o_vol_pct": {"type": "number"},
                "so3_ppm_vol": {"type": "number"},
                "coldest_wall_temp_c": {"type": "number"},
                "gas_pressure_atm": {"type": "number", "default": 1.0},
                "chloride_ppm": {"type": "number", "default": 0.0},
                "hcl_ppmv": {"type": "number", "default": 0.0},
                "seawater_service": {"type": "boolean", "default": False},
                "fluoride_present": {"type": "boolean", "default": False},
                "ammonia_present": {"type": "boolean", "default": False},
                "strict_5alloy_mode": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "match_flange_caliper",
        "description": "Reverse-lookup DN15-DN600 flanges across 5 international standards (HG/T 20592, EN 1092-1, ANSI B16.5, JIS B2220, GOST 33259) from caliper dimensions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "od_mm": {"type": "number"},
                "pcd_mm": {"type": "number"},
                "adjacent_hole_mm": {"type": "number"},
                "bolt_count": {"type": "integer"},
                "bolt_hole_mm": {"type": "number"},
                "dn_mm": {"type": "integer"},
                "standard": {"type": "string"},
                "pressure_class": {"type": "string"},
                "top_k": {"type": "integer", "default": 5},
            },
        },
    },
    {
        "name": "check_flange_collision",
        "description": "Analyze bolt-hole collision and PCD/OD interchangeability between two flange standards.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "rec_a": {"type": "object"},
                "rec_b": {"type": "object"},
                "dn_mm": {"type": "integer"},
                "std_a": {"type": "string"},
                "class_a": {"type": "string"},
                "std_b": {"type": "string"},
                "class_b": {"type": "string"},
            },
        },
    },
    {
        "name": "compute_bare_core_weight",
        "description": "Calculate bare-core theoretical dry metal weight, external area, and 6m stock tube cut-list.",
        "inputSchema": {
            "type": "object",
            "required": ["finned_length_mm", "finned_height_mm", "rows", "tube_pitch_mm", "tube_od_mm", "tube_wall_mm", "tube_material", "fin_od_mm"],
            "properties": {
                "finned_length_mm": {"type": "number"},
                "finned_height_mm": {"type": "number"},
                "rows": {"type": "integer"},
                "tube_pitch_mm": {"type": "number"},
                "tube_od_mm": {"type": "number"},
                "tube_wall_mm": {"type": "number"},
                "tube_material": {"type": "string"},
                "fin_od_mm": {"type": "number"},
                "fin_pitch_mm": {"type": "number"},
                "fin_thickness_mm": {"type": "number", "default": 0.35},
                "fin_material": {"type": "string", "default": "Copper"},
                "fpi": {"type": "number"},
                "strict_5alloy_mode": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "generate_flange_step",
        "description": "Generate zero-dependency ISO 10303-21 AP214 solid B-Rep .step file for a flange with topology validation.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "record": {"type": "object"},
                "dn_mm": {"type": "integer"},
                "standard": {"type": "string"},
                "pressure_class": {"type": "string"},
                "thickness_mm": {"type": "number"},
                "bore_mm": {"type": "number"},
            },
        },
    },
    {
        "name": "generate_coil_step",
        "description": "Generate zero-dependency ISO 10303-21 AP214 multi-solid B-Rep .step assembly for a finned-tube coil with topology validation.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spec": {"type": "object"},
                "flange_record": {"type": "object"},
                "dn_mm": {"type": "integer"},
                "standard": {"type": "string"},
                "pressure_class": {"type": "string"},
            },
        },
    },
    {
        "name": "optimize_cutting_stock_1d",
        "description": "6m standard stock 1D optimal cutting-stock nesting (BFD + Branch-and-Bound) with kerf, reusable offcut, and splice warnings.",
        "inputSchema": {
            "type": "object",
            "required": ["demands"],
            "properties": {
                "demands": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["part_id", "length_mm", "qty"],
                        "properties": {
                            "part_id": {"type": "string"},
                            "length_mm": {"type": "number"},
                            "qty": {"type": "integer"},
                        },
                    },
                },
                "stock_length_mm": {"type": "number", "default": 6000.0},
                "kerf_mm": {"type": "number", "default": 4.0},
                "min_reusable_offcut_mm": {"type": "number", "default": 300.0},
            },
        },
    },
    {
        "name": "calc_welding_wps_card",
        "description": "Welding consumables & TIG/SAW WPS card generator (includes dissimilar SS<->CS ER309L transition control).",
        "inputSchema": {
            "type": "object",
            "required": ["tube_material", "sheet_or_shell_material", "tube_od_mm", "tube_count"],
            "properties": {
                "tube_material": {"type": "string"},
                "sheet_or_shell_material": {"type": "string"},
                "tube_od_mm": {"type": "number"},
                "tube_count": {"type": "integer"},
                "tube_wall_mm": {"type": "number", "default": 2.0},
                "weld_length_m": {"type": "number"},
                "process": {"type": "string", "enum": ["TIG", "SAW"], "default": "TIG"},
                "joint_type": {"type": "string", "default": "tube_to_tubesheet"},
                "strict_5alloy_mode": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "generate_cnc_drilling_gcode",
        "description": "Generate Fanuc G83/G81 CNC drilling .nc G-Code with margin/overlap check and NN+2-opt path optimization.",
        "inputSchema": {
            "type": "object",
            "required": ["holes", "plate_thickness_mm"],
            "properties": {
                "holes": {"type": "array", "items": {"type": "object"}},
                "plate_thickness_mm": {"type": "number"},
                "material": {"type": "string", "default": "304"},
                "bounds": {"type": "object"},
                "program_no": {"type": "integer", "default": 1001},
                "optimize_path": {"type": "boolean", "default": True},
                "strict_5alloy_mode": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "generate_pressure_test_record",
        "description": "Generate dual-mode hydrostatic / pneumatic-leak pressure test record template with Cl- limit and hold verification.",
        "inputSchema": {
            "type": "object",
            "required": ["equipment_name", "design_pressure_mpa"],
            "properties": {
                "equipment_name": {"type": "string"},
                "design_pressure_mpa": {"type": "number"},
                "test_mode": {"type": "string", "enum": ["hydrostatic", "pneumatic_leak"], "default": "hydrostatic"},
                "tube_material": {"type": "string", "default": "304"},
                "shell_material": {"type": "string", "default": "304"},
                "equipment_type": {"type": "string", "default": "general"},
                "hold_minutes": {"type": "integer", "default": 30},
                "strict_5alloy_mode": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "generate_caliper_gauge_card",
        "description": "Generate shop-floor caliper GO/NO-GO tolerance gauge card with 5-standard flange retrofit warnings.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "equipment_type": {"type": "string", "default": "coil"},
                "specs": {"type": "object"},
            },
        },
    },
    {
        "name": "run_literature_benchmarks",
        "description": "Run authoritative engineering literature & standard benchmarks (BM-01..BM-14: VDI Gnielinski, Colebrook, Kern, Bell-Delaware, Shah-Sekulic, Wang 2000, Gray-Webb, Briggs-Young, IAPWS-IF97, ASHRAE, Acid Dew Point, TEMA/Pettigrew FIV, ASME VIII-1/GB150, Conservation).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "case_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional list of benchmark IDs (e.g. ['BM-01', 'BM-09']). Omit to run all.",
                },
            },
        },
    },
    {
        "name": "list_industrial_materials",
        "description": "Query the 5-alloy SSOT industrial library (Copper, 304, 316L, 20#, 09CrCuSb) with temperature-dependent k(T), E(T), alpha(T), S(T) and corrosion limits.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "strict_5alloy_mode": {"type": "boolean", "default": False},
                "material": {"type": "string"},
                "temp_c": {"type": "number"},
            },
        },
    },
    {
        "name": "calc_sheet_metal_bend_allowance",
        "description": "Calculate sheet-metal K-factor bend allowance/deduction and laser kerf compensation.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "thickness_mm": {"type": "number"},
                "material": {"type": "string", "default": "304"},
                "bend_angle_deg": {"type": "number", "default": 90.0},
                "inside_radius_mm": {"type": "number"},
            },
            "required": ["thickness_mm"],
        },
    },
    {
        "name": "generate_skip_welding_plan",
        "description": "Generate symmetric 4-quadrant (Q1->Q3->Q2->Q4) tube-to-tubesheet skip-welding sequence and SVG.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "holes": {"type": "array"},
                "pass_count": {"type": "integer", "default": 1},
                "interpass_max_c": {"type": "number", "default": 150.0},
                "ring_count": {"type": "integer", "default": 2},
            },
            "required": ["holes"],
        },
    },
    {
        "name": "generate_weighbridge_sheet",
        "description": "Generate +/-3% dry weighbridge acceptance sheet comparing theoretical vs actual dry mass.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "theoretical_mass_kg": {"type": "number"},
                "measured_mass_kg": {"type": "number"},
                "tolerance_pct": {"type": "number", "default": 3.0},
                "equipment_tag": {"type": "string", "default": "HX-COIL-01"},
                "spare_accessories_kg": {"type": "number", "default": 0.0},
            },
            "required": ["theoretical_mass_kg"],
        },
    },
    {
        "name": "compare_experimental_data",
        "description": "Compare solver thermal-hydraulic predictions against measured test-bench runs (MAE, RMSE, parity check).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "base_spec": {"type": "object", "default": {}},
                "records": {"type": "array"},
                "experimental_runs": {"type": "array"},
            },
        },
    },
]

_TOOL_HANDLERS: Dict[str, Callable[[Dict[str, Any]], Any]] = {
    "rate_finned_coil": lambda a: rate_finned_coil(**a),
    "calc_shellside_bell_delaware": lambda a: calc_shellside_bell_delaware(**a),
    "calc_tubeside_gnielinski": lambda a: calc_tubeside_gnielinski(**a),
    "calc_tube_vibration_tema": lambda a: calc_tube_vibration_tema(**a),
    "calc_thin_wall_precheck": lambda a: calc_thin_wall_precheck(**a),
    "sweep_parameter": lambda a: sweep_parameter(**a),
    "select_corrosion_material": lambda a: select_corrosion_material(**a),
    "match_flange_caliper": lambda a: match_flange_caliper(**a),
    "check_flange_collision": _tool_check_flange_collision,
    "compute_bare_core_weight": lambda a: compute_bare_core_weight(**a),
    "generate_flange_step": _tool_generate_flange_step,
    "generate_coil_step": _tool_generate_coil_step,
    "optimize_cutting_stock_1d": lambda a: optimize_cutting_stock_1d(**a),
    "calc_welding_wps_card": lambda a: calc_welding_wps_card(**a),
    "generate_cnc_drilling_gcode": lambda a: generate_cnc_drilling_gcode(**a),
    "generate_pressure_test_record": lambda a: generate_pressure_test_record(**a),
    "generate_caliper_gauge_card": lambda a: generate_caliper_gauge_card(**a),
    "run_literature_benchmarks": lambda a: run_literature_benchmarks(**a),
    "list_industrial_materials": _tool_list_industrial_materials,
    "calc_sheet_metal_bend_allowance": lambda a: calc_sheet_metal_bend_allowance(**a),
    "generate_skip_welding_plan": lambda a: generate_skip_welding_plan(**a),
    "generate_weighbridge_sheet": lambda a: generate_weighbridge_sheet(**a),
    "compare_experimental_data": lambda a: compare_experimental_data(
        a.get("base_spec", {}),
        a.get("records", a.get("experimental_runs", [])),
    ),
}


def handle_jsonrpc_message(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """处理单条 JSON-RPC 2.0 MCP 消息；通知类消息返回 None。"""
    if not isinstance(msg, dict):
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32600, "message": "Invalid Request: expected JSON object."},
        }

    req_id = msg.get("id")
    method = msg.get("method")
    params = msg.get("params")

    if not isinstance(method, str) or not method:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32600, "message": "Invalid Request: missing method."},
        }

    # 通知消息无 id，不返回响应
    if req_id is None or method.startswith("notifications/"):
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}

    if method == "tools/call":
        if not isinstance(params, dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid params: expected object."},
            }
        tool_name = params.get("name")
        arguments = params.get("arguments", {})
        if not isinstance(tool_name, str) or tool_name not in _TOOL_HANDLERS:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: Unknown tool {tool_name!r}."}],
                    "isError": True,
                },
            }
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": "Error: tool arguments must be a JSON object."}],
                    "isError": True,
                },
            }
        try:
            res = _TOOL_HANDLERS[tool_name](arguments)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}],
                    "isError": False,
                },
            }
        except (ValueError, TypeError, KeyError) as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def _read_framed_message(stdin: BinaryIO) -> tuple[Optional[Dict[str, Any]], str]:
    """同时兼容 Content-Length 头帧格式与按行分隔 JSON-RPC 格式。"""
    while True:
        line = stdin.readline()
        if not line:
            return None, "jsonl"
        stripped = line.strip()
        if not stripped:
            continue

        lower = stripped.lower()
        if lower.startswith(b"content-length:"):
            length = int(stripped.split(b":", 1)[1].strip())
            while True:
                hdr = stdin.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
                if hdr.strip().lower().startswith(b"content-length:"):
                    length = int(hdr.strip().split(b":", 1)[1].strip())
            body = stdin.read(length)
            if not body:
                return None, "content-length"
            return json.loads(body.decode("utf-8-sig")), "content-length"

        return json.loads(stripped.decode("utf-8-sig")), "jsonl"


def _write_framed_message(stdout: BinaryIO, payload: Dict[str, Any], framing: str) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if framing == "content-length":
        header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
        stdout.write(header + body)
    else:
        stdout.write(body + b"\n")
    stdout.flush()


def run_mcp_server(stdin: Optional[BinaryIO] = None, stdout: Optional[BinaryIO] = None) -> int:
    """运行 stdio JSON-RPC 2.0 MCP 服务循环直到 EOF。"""
    in_stream = stdin if stdin is not None else sys.stdin.buffer
    out_stream = stdout if stdout is not None else sys.stdout.buffer

    while True:
        try:
            msg, framing = _read_framed_message(in_stream)
        except json.JSONDecodeError as exc:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            _write_framed_message(out_stream, err, "jsonl")
            continue

        if msg is None:
            break

        resp = handle_jsonrpc_message(msg)
        if resp is not None:
            _write_framed_message(out_stream, resp, framing)
    return 0


def main() -> int:
    return run_mcp_server()


if __name__ == "__main__":
    sys.exit(main())
