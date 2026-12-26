"""Command-line interface for OpenHX-Studio."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import __version__
from .benchmarks import (
    format_benchmarks_csv,
    format_benchmarks_markdown,
    run_literature_benchmarks,
)
from .cad_export import (
    generate_coil_dxf,
    generate_coil_scad,
    generate_coil_stl,
    generate_flange_dxf,
    generate_flange_stl,
)
from .corrosion import select_corrosion_material
from .flange import check_flange_collision, match_flange_caliper
from .materials import format_materials_markdown, get_material_props_at_temp, list_materials
from .mcp_server import run_mcp_server
from .step_export import generate_coil_step, generate_flange_step
from .thermo import (
    calc_shellside_bell_delaware,
    calc_thin_wall_precheck,
    calc_tube_vibration_tema,
    compare_experimental_data,
    export_experimental_comparison_csv,
    export_sweep_csv,
    rate_finned_coil,
    sweep_parameter,
)
from .weight_audit import (
    audit_competing_quotes,
    compute_bare_core_weight,
    generate_weighbridge_sheet,
)
from .workshop_pkg import (
    calc_welding_wps_card,
    generate_caliper_gauge_card,
    generate_cnc_drilling_gcode,
    generate_pressure_test_record,
    generate_skip_welding_plan,
    optimize_cutting_stock_1d,
)


def _load_json_arg(raw: str) -> Any:
    s = raw.strip()
    if s.startswith("@"):
        return json.loads(Path(s[1:]).read_text(encoding="utf-8"))
    return json.loads(s)


def _emit_output(text: str, out_path: Optional[Path]) -> None:
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"Wrote {out_path}")
    else:
        print(text, end="" if text.endswith("\n") else "\n")


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="open-hx", description="OpenHX-Studio deterministic heat-exchanger CLI")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_rate = sub.add_parser("rate", help="Rate finned-tube heat exchanger")
    p_rate.add_argument("--length", type=float, default=1200.0)
    p_rate.add_argument("--height", type=float, default=800.0)
    p_rate.add_argument("--rows", type=int, default=4)
    p_rate.add_argument("--tube-pitch", type=float, default=50.0)
    p_rate.add_argument("--tube-od", type=float, default=21.3)
    p_rate.add_argument("--tube-wall", type=float, default=2.0)
    p_rate.add_argument("--tube-mat", default="304")
    p_rate.add_argument("--fin-od", type=float, default=43.0)
    p_rate.add_argument("--fin-pitch", type=float, default=3.2)
    p_rate.add_argument("--fin-thk", type=float, default=0.35)
    p_rate.add_argument("--fin-mat", default="Copper")
    p_rate.add_argument("--fin-bond", default="integral_rolled")
    p_rate.add_argument("--airflow", type=float, default=15000.0)
    p_rate.add_argument("--t-air-in", type=float, default=20.0)
    p_rate.add_argument("--rh-air-in", type=float, default=55.0)
    p_rate.add_argument("--fluid", default="saturated_steam")
    p_rate.add_argument("--flow-arrangement", default="cross_counterflow")
    p_rate.add_argument("--t-tube-in", type=float, default=143.6)
    p_rate.add_argument("--steam-gauge", type=float, default=None)
    p_rate.add_argument("--liquid-flow", type=float, default=12.0)
    p_rate.add_argument("--glycol", type=float, default=0.0)
    p_rate.add_argument("--row-pitch", type=float, default=None)
    p_rate.add_argument("--air-correlation", default="briggs_young")
    p_rate.add_argument("--equipment-type", default="finned_coil")
    p_rate.add_argument("--strict-5alloy", action="store_true", help="Enforce Strict 5-Alloy Shop Mode")
    p_rate.add_argument("--out", type=Path, default=None)

    p_dp = sub.add_parser("dewpoint", help="Compute multi-acid dew point & material selection")
    p_dp.add_argument("--h2o", type=float, default=8.0)
    p_dp.add_argument("--so3", type=float, default=10.0)
    p_dp.add_argument("--wall-temp", type=float, default=120.0)
    p_dp.add_argument("--hcl", type=float, default=0.0)
    p_dp.add_argument("--chloride", type=float, default=0.0)
    p_dp.add_argument("--seawater", action="store_true")
    p_dp.add_argument("--fluoride", action="store_true")
    p_dp.add_argument("--ammonia", action="store_true")
    p_dp.add_argument("--strict-5alloy", action="store_true", help="Enforce Strict 5-Alloy Shop Mode")
    p_dp.add_argument("--out", type=Path, default=None)

    p_fl = sub.add_parser("flange", help="Lookup 5-standard flange by caliper dimensions")
    p_fl.add_argument("--dn", type=int, default=None)
    p_fl.add_argument("--standard", default=None)
    p_fl.add_argument("--pressure-class", default=None)
    p_fl.add_argument("--od", type=float, default=None)
    p_fl.add_argument("--pcd", type=float, default=None)
    p_fl.add_argument("--chord", type=float, default=None)
    p_fl.add_argument("--bolts", type=int, default=None)
    p_fl.add_argument("--hole", type=float, default=None)
    p_fl.add_argument("--dxf-out", type=Path, default=None)
    p_fl.add_argument("--stl-out", type=Path, default=None)
    p_fl.add_argument("--out", type=Path, default=None)

    p_col = sub.add_parser("collision", help="Compare two flanges for bolt-hole collision")
    p_col.add_argument("--dn", type=int, required=True)
    p_col.add_argument("--std-a", required=True)
    p_col.add_argument("--class-a", default=None)
    p_col.add_argument("--std-b", required=True)
    p_col.add_argument("--class-b", default=None)
    p_col.add_argument("--out", type=Path, default=None)

    p_ef = sub.add_parser("export-flange", help="Export standard flange 1:1 DXF or bolted STL")
    p_ef.add_argument("--dn", type=int, required=True)
    p_ef.add_argument("--standard", required=True)
    p_ef.add_argument("--pressure-class", default=None)
    p_ef.add_argument("--format", choices=["dxf", "stl"], default="dxf")
    p_ef.add_argument("--out", type=Path, required=True)

    p_wt = sub.add_parser("weight", help="Compute bare-core theoretical dry metal weight & 6m stock cut-list")
    p_wt.add_argument("--length", type=float, default=1200.0)
    p_wt.add_argument("--height", type=float, default=800.0)
    p_wt.add_argument("--rows", type=int, default=4)
    p_wt.add_argument("--tube-pitch", type=float, default=50.0)
    p_wt.add_argument("--tube-od", type=float, default=21.3)
    p_wt.add_argument("--tube-wall", type=float, default=2.0)
    p_wt.add_argument("--tube-mat", default="304")
    p_wt.add_argument("--fin-od", type=float, default=43.0)
    p_wt.add_argument("--fin-pitch", type=float, default=3.2)
    p_wt.add_argument("--fin-thk", type=float, default=0.35)
    p_wt.add_argument("--fin-mat", default="Copper")
    p_wt.add_argument("--strict-5alloy", action="store_true", help="Enforce Strict 5-Alloy Shop Mode")
    p_wt.add_argument("--out", type=Path, default=None)

    p_aq = sub.add_parser("audit-quotes", help="Compare Quote A vs Quote B bare-core metal weights")
    p_aq.add_argument("--length", type=float, default=1500.0)
    p_aq.add_argument("--height", type=float, default=1000.0)
    p_aq.add_argument("--rows-a", type=int, default=4)
    p_aq.add_argument("--wall-a", type=float, default=2.0)
    p_aq.add_argument("--mat-a", default="316L")
    p_aq.add_argument("--fin-pitch-a", type=float, default=3.2)
    p_aq.add_argument("--rows-b", type=int, default=3)
    p_aq.add_argument("--wall-b", type=float, default=1.2)
    p_aq.add_argument("--mat-b", default="304")
    p_aq.add_argument("--fin-pitch-b", type=float, default=4.2)
    p_aq.add_argument("--strict-5alloy", action="store_true", help="Enforce Strict 5-Alloy Shop Mode")
    p_aq.add_argument("--out", type=Path, default=None)

    p_cad = sub.add_parser("export-coil", help="Export coil DXF, STL, or SCAD")
    p_cad.add_argument("--format", choices=["dxf", "stl", "scad"], default="dxf")
    p_cad.add_argument("--out", type=Path, required=True)
    p_cad.add_argument("--length", type=float, default=1200.0)
    p_cad.add_argument("--height", type=float, default=800.0)
    p_cad.add_argument("--rows", type=int, default=4)
    p_cad.add_argument("--tube-pitch", type=float, default=50.0)
    p_cad.add_argument("--tube-od", type=float, default=21.3)

    # === R1 / R2 / R3 New Subcommands ===
    p_sh = sub.add_parser("shellside", help="Bell-Delaware shell-side heat transfer & pressure drop")
    p_sh.add_argument("--di", type=float, default=500.0)
    p_sh.add_argument("--tube-od", type=float, default=25.0)
    p_sh.add_argument("--tube-pitch", type=float, default=32.0)
    p_sh.add_argument("--layout-angle", type=int, choices=[30, 45, 90], default=30)
    p_sh.add_argument("--baffle-spacing", type=float, default=250.0)
    p_sh.add_argument("--baffle-cut", type=float, default=22.0)
    p_sh.add_argument("--n-baffles", type=int, default=10)
    p_sh.add_argument("--otl", type=float, default=None)
    p_sh.add_argument("--sealing-strips", type=int, default=0)
    p_sh.add_argument("--tube-passes", type=int, default=4)
    p_sh.add_argument("--mass-flow", type=float, default=18.0)
    p_sh.add_argument("--rho", type=float, default=995.0)
    p_sh.add_argument("--cp", type=float, default=4.18)
    p_sh.add_argument("--mu", type=float, default=0.00065)
    p_sh.add_argument("--k", type=float, default=0.64)
    p_sh.add_argument("--mu-wall", type=float, default=None)
    p_sh.add_argument("--n-tubes", type=int, default=None)
    p_sh.add_argument("--out", type=Path, default=None)

    p_vib = sub.add_parser("vibration", help="TEMA / Connors tube fluid-elastic & vortex-shedding check")
    p_vib.add_argument("--tube-od", type=float, default=25.0)
    p_vib.add_argument("--tube-wall", type=float, default=2.0)
    p_vib.add_argument("--tube-pitch", type=float, default=32.0)
    p_vib.add_argument("--span", type=float, default=500.0)
    p_vib.add_argument("--velocity", type=float, default=0.9)
    p_vib.add_argument("--shell-rho", type=float, default=995.0)
    p_vib.add_argument("--tube-fluid-rho", type=float, default=1000.0)
    p_vib.add_argument("--tube-mat", default="304")
    p_vib.add_argument("--design-temp", type=float, default=20.0)
    p_vib.add_argument("--support", choices=["fixed_fixed", "fixed_pinned", "pinned_pinned"], default="fixed_pinned")
    p_vib.add_argument("--eval-baffle-window", action="store_true")
    p_vib.add_argument("--strict-5alloy", action="store_true", help="Enforce Strict 5-Alloy Shop Mode")
    p_vib.add_argument("--out", type=Path, default=None)

    p_pc = sub.add_parser("pressure-check", help="ASME Sec VIII Div.1 / GB/T 150 thin-wall pre-check")
    p_pc.add_argument("--standard", choices=["GB_T_150", "ASME_VIII_DIV1"], default="GB_T_150")
    p_pc.add_argument("--material", default="304")
    p_pc.add_argument("--pressure", type=float, required=True)
    p_pc.add_argument("--temp", type=float, default=100.0)
    p_pc.add_argument("--shell-id", type=float, required=True)
    p_pc.add_argument("--shell-thk", type=float, required=True)
    p_pc.add_argument("--head-type", choices=["ellipsoidal_2_1", "flat_cover"], default="ellipsoidal_2_1")
    p_pc.add_argument("--head-thk", type=float, default=None)
    p_pc.add_argument("--weld-eff", type=float, default=0.85)
    p_pc.add_argument("--ca", type=float, default=1.0)
    p_pc.add_argument("--equipment-type", default="shell_and_tube")
    p_pc.add_argument("--dp-kpa", type=float, default=None)
    p_pc.add_argument("--strict-5alloy", action="store_true", help="Enforce Strict 5-Alloy Shop Mode")
    p_pc.add_argument("--out", type=Path, default=None)

    p_sw = sub.add_parser("sweep", help="Run 1D parameter sensitivity sweep with physical feasibility flags")
    p_sw.add_argument("--param", default="airflow_m3_h")
    p_sw.add_argument("--values", required=True, help="Comma-separated numeric values, e.g. 8000,12000,16000")
    p_sw.add_argument("--length", type=float, default=1200.0)
    p_sw.add_argument("--height", type=float, default=800.0)
    p_sw.add_argument("--rows", type=int, default=4)
    p_sw.add_argument("--tube-pitch", type=float, default=50.0)
    p_sw.add_argument("--tube-od", type=float, default=21.3)
    p_sw.add_argument("--tube-wall", type=float, default=2.0)
    p_sw.add_argument("--tube-mat", default="304")
    p_sw.add_argument("--fin-od", type=float, default=43.0)
    p_sw.add_argument("--fin-pitch", type=float, default=3.2)
    p_sw.add_argument("--fin-thk", type=float, default=0.35)
    p_sw.add_argument("--fin-mat", default="Copper")
    p_sw.add_argument("--fin-bond", default="integral_rolled")
    p_sw.add_argument("--airflow", type=float, default=15000.0)
    p_sw.add_argument("--t-air-in", type=float, default=20.0)
    p_sw.add_argument("--fluid", default="saturated_steam")
    p_sw.add_argument("--t-tube-in", type=float, default=143.6)
    p_sw.add_argument("--steam-gauge", type=float, default=None)
    p_sw.add_argument("--liquid-flow", type=float, default=12.0)
    p_sw.add_argument("--equipment-type", default="finned_coil")
    p_sw.add_argument("--strict-5alloy", action="store_true", help="Enforce Strict 5-Alloy Shop Mode")
    p_sw.add_argument("--format", choices=["json", "csv"], default="json")
    p_sw.add_argument("--out", type=Path, default=None)

    p_step = sub.add_parser("export-step", help="Export ISO 10303-21 AP214 solid B-Rep .step file")
    p_step.add_argument("--target", choices=["coil", "flange"], default="coil")
    p_step.add_argument("--out", type=Path, required=True)
    p_step.add_argument("--length", type=float, default=1200.0)
    p_step.add_argument("--height", type=float, default=800.0)
    p_step.add_argument("--rows", type=int, default=4)
    p_step.add_argument("--tube-pitch", type=float, default=50.0)
    p_step.add_argument("--tube-od", type=float, default=21.3)
    p_step.add_argument("--dn", type=int, default=None)
    p_step.add_argument("--standard", default=None)
    p_step.add_argument("--pressure-class", default=None)
    p_step.add_argument("--thickness", type=float, default=None)
    p_step.add_argument("--bore", type=float, default=None)

    p_nest = sub.add_parser("nesting", help="Optimize 6m stock 1D cutting-stock nesting")
    p_nest.add_argument("--demands", default=None, help="JSON list or @path/to/demands.json")
    p_nest.add_argument("--part", action="append", default=[], help="Repeatable PART_ID:LENGTH_MM:QTY")
    p_nest.add_argument("--stock-length", type=float, default=6000.0)
    p_nest.add_argument("--kerf", type=float, default=4.0)
    p_nest.add_argument("--min-offcut", type=float, default=300.0)
    p_nest.add_argument("--format", choices=["json", "csv", "svg"], default="json")
    p_nest.add_argument("--out", type=Path, default=None)

    p_wps = sub.add_parser("wps", help="Generate welding consumables & TIG/SAW WPS card")
    p_wps.add_argument("--tube-mat", required=True)
    p_wps.add_argument("--shell-mat", required=True)
    p_wps.add_argument("--tube-od", type=float, default=21.3)
    p_wps.add_argument("--tube-count", type=int, default=64)
    p_wps.add_argument("--tube-wall", type=float, default=2.0)
    p_wps.add_argument("--weld-length", type=float, default=None)
    p_wps.add_argument("--process", choices=["TIG", "SAW"], default="TIG")
    p_wps.add_argument("--joint-type", default="tube_to_tubesheet")
    p_wps.add_argument("--strict-5alloy", action="store_true", help="Enforce Strict 5-Alloy Shop Mode")
    p_wps.add_argument("--format", choices=["json", "txt"], default="json")
    p_wps.add_argument("--out", type=Path, default=None)

    p_gc = sub.add_parser("gcode", help="Generate NN+2-opt Fanuc CNC drilling G-Code (.nc)")
    p_gc.add_argument("--holes", default=None, help="JSON list of {x,y,d} or @path/to/holes.json")
    p_gc.add_argument("--dn", type=int, default=None, help="Auto-generate flange bolt pattern for DN")
    p_gc.add_argument("--standard", default="EN 1092-1")
    p_gc.add_argument("--pressure-class", default=None)
    p_gc.add_argument("--plate-thk", type=float, default=20.0)
    p_gc.add_argument("--material", default="304")
    p_gc.add_argument("--program-no", type=int, default=1001)
    p_gc.add_argument("--no-optimize", action="store_true")
    p_gc.add_argument("--strict-5alloy", action="store_true", help="Enforce Strict 5-Alloy Shop Mode")
    p_gc.add_argument("--format", choices=["json", "nc"], default="json")
    p_gc.add_argument("--out", type=Path, default=None)

    p_pt = sub.add_parser("pressure-test", help="Generate hydrostatic/pneumatic pressure test record template")
    p_pt.add_argument("--name", default="HX-UNIT-01")
    p_pt.add_argument("--pressure", type=float, required=True)
    p_pt.add_argument("--mode", choices=["hydrostatic", "pneumatic_leak"], default="hydrostatic")
    p_pt.add_argument("--tube-mat", default="304")
    p_pt.add_argument("--shell-mat", default="304")
    p_pt.add_argument("--equipment-type", default="general")
    p_pt.add_argument("--hold-minutes", type=int, default=30)
    p_pt.add_argument("--strict-5alloy", action="store_true", help="Enforce Strict 5-Alloy Shop Mode")
    p_pt.add_argument("--format", choices=["json", "txt"], default="json")
    p_pt.add_argument("--out", type=Path, default=None)

    p_cc = sub.add_parser("caliper-card", help="Generate field caliper GO/NO-GO tolerance gauge card")
    p_cc.add_argument("--equipment-type", default="coil")
    p_cc.add_argument("--specs", default=None, help="JSON dict or @path/to/specs.json")
    p_cc.add_argument("--ts-hole", type=float, default=None)
    p_cc.add_argument("--bf-hole", type=float, default=None)
    p_cc.add_argument("--flange-od", type=float, default=None)
    p_cc.add_argument("--pcd", type=float, default=None)
    p_cc.add_argument("--bolt-hole", type=float, default=None)
    p_cc.add_argument("--a-len", type=float, default=None)
    p_cc.add_argument("--b-height", type=float, default=None)
    p_cc.add_argument("--c-frame", type=float, default=None)
    p_cc.add_argument("--d-pitch", type=float, default=None)
    p_cc.add_argument("--format", choices=["json", "txt"], default="json")
    p_cc.add_argument("--out", type=Path, default=None)

    p_bm = sub.add_parser("benchmark", help="Run reproducible authoritative literature benchmarks (BM-01..BM-14)")
    p_bm.add_argument("--cases", default=None, help="Comma-separated benchmark IDs (e.g. BM-01,BM-09)")
    p_bm.add_argument("--format", choices=["json", "md", "csv"], default="json")
    p_bm.add_argument("--out", type=Path, default=None)

    p_mat = sub.add_parser("materials", help="List 5-alloy SSOT industrial standard library or Strict 5-Alloy Shop Mode whitelist")
    p_mat.add_argument("--strict-5alloy", action="store_true", help="Restrict output to Strict 5-Alloy Shop Mode")
    p_mat.add_argument("--material", default=None, help="Optional single material name or alias")
    p_mat.add_argument("--temp", type=float, default=None, help="Evaluate k(T), E(T), alpha(T), S(T) at temp_c")
    p_mat.add_argument("--format", choices=["json", "md"], default="json")
    p_mat.add_argument("--out", type=Path, default=None)

    p_swp = sub.add_parser("skip-weld", help="Generate symmetric 4-quadrant skip-welding sequence & SVG")
    p_swp.add_argument("--holes", default=None, help="JSON list of {x,y,d} or @path/to/holes.json")
    p_swp.add_argument("--dn", type=int, default=100, help="Flange DN to auto-generate pattern if --holes omitted")
    p_swp.add_argument("--standard", default="EN 1092-1")
    p_swp.add_argument("--pressure-class", default=None)
    p_swp.add_argument("--passes", type=int, default=1)
    p_swp.add_argument("--interpass-max", type=float, default=150.0)
    p_swp.add_argument("--rings", type=int, default=2)
    p_swp.add_argument("--format", choices=["json", "svg"], default="json")
    p_swp.add_argument("--out", type=Path, default=None)

    p_wb = sub.add_parser("weighbridge", help="Generate +/-3 pct dry weighbridge acceptance sheet")
    p_wb.add_argument("--theoretical", type=float, required=True, help="Theoretical dry mass (kg)")
    p_wb.add_argument("--measured", type=float, default=None, help="Actual weighbridge reading (kg)")
    p_wb.add_argument("--tol", type=float, default=3.0)
    p_wb.add_argument("--tag", default="HX-COIL-01")
    p_wb.add_argument("--accessories", type=float, default=0.0)
    p_wb.add_argument("--format", choices=["json", "txt"], default="json")
    p_wb.add_argument("--out", type=Path, default=None)

    p_cal = sub.add_parser("calibrate", help="Compare solver predictions against experimental runs")
    p_cal.add_argument("--runs", required=True, help="JSON array of experimental runs or @path/to/runs.json")
    p_cal.add_argument("--format", choices=["json", "csv"], default="json")
    p_cal.add_argument("--out", type=Path, default=None)

    sub.add_parser("mcp", help="Run zero-dependency stdio JSON-RPC 2.0 MCP server")
    p_desk = sub.add_parser("desktop", help="Launch OpenHX-Studio native desktop client (pywebview Edge WebView2)")
    p_desk.add_argument("--headless-check", action="store_true", help="Print JSON self-check and exit 0")
    p_desk.add_argument("--web", action="store_true", help="Serve locally in default web browser")
    p_desk.add_argument("--port", type=int, default=0, help="Loopback HTTP port (0 = ephemeral)")
    p_desk.add_argument("--no-browser", action="store_true", help="Do not auto-open browser in --web mode")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "rate":
            res = rate_finned_coil(
                finned_length_mm=args.length,
                finned_height_mm=args.height,
                rows=args.rows,
                tube_pitch_mm=args.tube_pitch,
                tube_od_mm=args.tube_od,
                tube_wall_mm=args.tube_wall,
                tube_material=args.tube_mat,
                fin_od_mm=args.fin_od,
                fin_pitch_mm=args.fin_pitch,
                fin_thickness_mm=args.fin_thk,
                fin_material=args.fin_mat,
                fin_bond_method=args.fin_bond,
                airflow_m3_h=args.airflow,
                t_air_in_c=args.t_air_in,
                rh_air_in_pct=args.rh_air_in,
                tube_fluid=args.fluid,
                t_tube_in_c=args.t_tube_in,
                steam_gauge_mpa=args.steam_gauge,
                liquid_flow_m3_h=args.liquid_flow,
                glycol_wt_pct=args.glycol,
                flow_arrangement=args.flow_arrangement,
                row_pitch_mm=args.row_pitch,
                air_correlation=args.air_correlation,
                equipment_type=args.equipment_type,
                strict_5alloy_mode=args.strict_5alloy,
            )
            _emit_output(json.dumps(res, ensure_ascii=False, indent=2), args.out)
        elif args.cmd == "dewpoint":
            res = select_corrosion_material(
                h2o_vol_pct=args.h2o,
                so3_ppm_vol=args.so3,
                coldest_wall_temp_c=args.wall_temp,
                hcl_ppmv=args.hcl,
                chloride_ppm=args.chloride,
                seawater_service=args.seawater,
                fluoride_present=args.fluoride,
                ammonia_present=args.ammonia,
                strict_5alloy_mode=args.strict_5alloy,
            )
            _emit_output(json.dumps(res, ensure_ascii=False, indent=2), args.out)
        elif args.cmd == "flange":
            matches = match_flange_caliper(
                od_mm=args.od,
                pcd_mm=args.pcd,
                adjacent_hole_mm=args.chord,
                bolt_count=args.bolts,
                bolt_hole_mm=args.hole,
                dn_mm=args.dn,
                standard=args.standard,
                pressure_class=args.pressure_class,
            )
            if args.dxf_out and matches:
                args.dxf_out.parent.mkdir(parents=True, exist_ok=True)
                args.dxf_out.write_text(generate_flange_dxf(matches[0]), encoding="utf-8")
            if args.stl_out and matches:
                args.stl_out.parent.mkdir(parents=True, exist_ok=True)
                args.stl_out.write_text(generate_flange_stl(matches[0]), encoding="utf-8")
            _emit_output(json.dumps(matches, ensure_ascii=False, indent=2), args.out)
        elif args.cmd == "collision":
            ma = match_flange_caliper(dn_mm=args.dn, standard=args.std_a, pressure_class=args.class_a, top_k=1)
            mb = match_flange_caliper(dn_mm=args.dn, standard=args.std_b, pressure_class=args.class_b, top_k=1)
            if not ma or not mb:
                raise ValueError(f"Could not find matching flange records for DN{args.dn} ({args.std_a} vs {args.std_b}).")
            _emit_output(json.dumps(check_flange_collision(ma[0], mb[0]), ensure_ascii=False, indent=2), args.out)
        elif args.cmd == "export-flange":
            matches = match_flange_caliper(dn_mm=args.dn, standard=args.standard, pressure_class=args.pressure_class, top_k=1)
            if not matches:
                raise ValueError(f"No flange record matched DN{args.dn} / {args.standard}.")
            txt = generate_flange_dxf(matches[0]) if args.format == "dxf" else generate_flange_stl(matches[0])
            _emit_output(txt, args.out)
        elif args.cmd == "weight":
            res = compute_bare_core_weight(
                finned_length_mm=args.length,
                finned_height_mm=args.height,
                rows=args.rows,
                tube_pitch_mm=args.tube_pitch,
                tube_od_mm=args.tube_od,
                tube_wall_mm=args.tube_wall,
                tube_material=args.tube_mat,
                fin_od_mm=args.fin_od,
                fin_pitch_mm=args.fin_pitch,
                fin_thickness_mm=args.fin_thk,
                fin_material=args.fin_mat,
                strict_5alloy_mode=args.strict_5alloy,
            )
            _emit_output(json.dumps(res, ensure_ascii=False, indent=2), args.out)
        elif args.cmd == "audit-quotes":
            base = dict(
                finned_length_mm=args.length,
                finned_height_mm=args.height,
                tube_pitch_mm=50.0,
                tube_od_mm=21.3,
                fin_od_mm=43.0,
                fin_thickness_mm=0.35,
                fin_material="Copper",
            )
            spec_a = {**base, "rows": args.rows_a, "tube_wall_mm": args.wall_a, "tube_material": args.mat_a, "fin_pitch_mm": args.fin_pitch_a}
            spec_b = {**base, "rows": args.rows_b, "tube_wall_mm": args.wall_b, "tube_material": args.mat_b, "fin_pitch_mm": args.fin_pitch_b}
            _emit_output(json.dumps(audit_competing_quotes(spec_a, spec_b, strict_5alloy_mode=args.strict_5alloy), ensure_ascii=False, indent=2), args.out)
        elif args.cmd == "export-coil":
            spec = {
                "finned_length_mm": args.length,
                "finned_height_mm": args.height,
                "rows": args.rows,
                "tube_pitch_mm": args.tube_pitch,
                "tube_od_mm": args.tube_od,
            }
            if args.format == "dxf":
                txt = generate_coil_dxf(spec)
            elif args.format == "stl":
                txt = generate_coil_stl(spec)
            else:
                txt = generate_coil_scad(spec)
            _emit_output(txt, args.out)
        elif args.cmd == "shellside":
            res = calc_shellside_bell_delaware(
                di_mm=args.di,
                tube_od_mm=args.tube_od,
                tube_pitch_mm=args.tube_pitch,
                layout_angle_deg=args.layout_angle,
                baffle_spacing_mm=args.baffle_spacing,
                baffle_cut_pct=args.baffle_cut,
                n_baffles=args.n_baffles,
                otl_mm=args.otl,
                sealing_strip_pairs=args.sealing_strips,
                tube_passes=args.tube_passes,
                mass_flow_kg_s=args.mass_flow,
                rho_kg_m3=args.rho,
                cp_kj_kg_k=args.cp,
                mu_pa_s=args.mu,
                k_w_mk=args.k,
                mu_wall_pa_s=args.mu_wall,
                n_tubes=args.n_tubes,
            )
            _emit_output(json.dumps(res, ensure_ascii=False, indent=2), args.out)
        elif args.cmd == "vibration":
            res = calc_tube_vibration_tema(
                tube_od_mm=args.tube_od,
                tube_wall_mm=args.tube_wall,
                tube_pitch_mm=args.tube_pitch,
                unsupported_span_mm=args.span,
                crossflow_velocity_m_s=args.velocity,
                shell_fluid_rho_kg_m3=args.shell_rho,
                tube_fluid_rho_kg_m3=args.tube_fluid_rho,
                tube_material=args.tube_mat,
                design_temp_c=args.design_temp,
                support_condition=args.support,
                eval_baffle_window=args.eval_baffle_window,
                strict_5alloy_mode=args.strict_5alloy,
            )
            _emit_output(json.dumps(res, ensure_ascii=False, indent=2), args.out)
        elif args.cmd == "pressure-check":
            res = calc_thin_wall_precheck(
                standard=args.standard,
                material=args.material,
                design_pressure_mpa=args.pressure,
                design_temp_c=args.temp,
                shell_id_mm=args.shell_id,
                shell_thickness_mm=args.shell_thk,
                head_type=args.head_type,
                head_thickness_mm=args.head_thk,
                weld_joint_efficiency=args.weld_eff,
                corrosion_allowance_mm=args.ca,
                equipment_type=args.equipment_type,
                dp_kpa=args.dp_kpa,
                strict_5alloy_mode=args.strict_5alloy,
            )
            _emit_output(json.dumps(res, ensure_ascii=False, indent=2), args.out)
        elif args.cmd == "sweep":
            vals = [float(x.strip()) for x in args.values.split(",") if x.strip()]
            base_spec = {
                "finned_length_mm": args.length,
                "finned_height_mm": args.height,
                "rows": args.rows,
                "tube_pitch_mm": args.tube_pitch,
                "tube_od_mm": args.tube_od,
                "tube_wall_mm": args.tube_wall,
                "tube_material": args.tube_mat,
                "fin_od_mm": args.fin_od,
                "fin_pitch_mm": args.fin_pitch,
                "fin_thickness_mm": args.fin_thk,
                "fin_material": args.fin_mat,
                "fin_bond_method": args.fin_bond,
                "airflow_m3_h": args.airflow,
                "t_air_in_c": args.t_air_in,
                "tube_fluid": args.fluid,
                "t_tube_in_c": args.t_tube_in,
                "steam_gauge_mpa": args.steam_gauge,
                "liquid_flow_m3_h": args.liquid_flow,
                "equipment_type": args.equipment_type,
            }
            res = sweep_parameter(base_spec, args.param, vals, strict_5alloy_mode=args.strict_5alloy)
            txt = export_sweep_csv(res) if args.format == "csv" else json.dumps(res, ensure_ascii=False, indent=2)
            _emit_output(txt, args.out)
        elif args.cmd == "export-step":
            if args.target == "flange":
                if args.dn is None or not args.standard:
                    raise ValueError("--dn and --standard are required when --target flange.")
                matches = match_flange_caliper(dn_mm=args.dn, standard=args.standard, pressure_class=args.pressure_class, top_k=1)
                if not matches:
                    raise ValueError(f"No flange record matched DN{args.dn} / {args.standard}.")
                txt = generate_flange_step(matches[0], thickness_mm=args.thickness, bore_mm=args.bore)
            else:
                spec = {
                    "finned_length_mm": args.length,
                    "finned_height_mm": args.height,
                    "rows": args.rows,
                    "tube_pitch_mm": args.tube_pitch,
                    "tube_od_mm": args.tube_od,
                }
                fl_rec = None
                if args.dn is not None and args.standard:
                    matches = match_flange_caliper(dn_mm=args.dn, standard=args.standard, pressure_class=args.pressure_class, top_k=1)
                    if not matches:
                        raise ValueError(f"No flange record matched DN{args.dn} / {args.standard}.")
                    fl_rec = matches[0]
                txt = generate_coil_step(spec, fl_rec)
            _emit_output(txt, args.out)
        elif args.cmd == "nesting":
            demands: List[Dict[str, Any]] = []
            if args.demands:
                loaded = _load_json_arg(args.demands)
                if not isinstance(loaded, list):
                    raise ValueError("--demands must decode to a JSON array.")
                demands.extend(loaded)
            for p_raw in args.part:
                parts = p_raw.split(":")
                if len(parts) != 3:
                    raise ValueError(f"Invalid --part format {p_raw!r}; expected PART_ID:LENGTH_MM:QTY.")
                demands.append({"part_id": parts[0], "length_mm": float(parts[1]), "qty": int(parts[2])})
            res = optimize_cutting_stock_1d(
                demands,
                stock_length_mm=args.stock_length,
                kerf_mm=args.kerf,
                min_reusable_offcut_mm=args.min_offcut,
            )
            if args.format == "csv":
                txt = res["csv_text"]
            elif args.format == "svg":
                txt = res["svg_text"]
            else:
                txt = json.dumps(res, ensure_ascii=False, indent=2)
            _emit_output(txt, args.out)
        elif args.cmd == "wps":
            res = calc_welding_wps_card(
                tube_material=args.tube_mat,
                sheet_or_shell_material=args.shell_mat,
                tube_od_mm=args.tube_od,
                tube_count=args.tube_count,
                tube_wall_mm=args.tube_wall,
                weld_length_m=args.weld_length,
                process=args.process,
                joint_type=args.joint_type,
                strict_5alloy_mode=args.strict_5alloy,
            )
            txt = res["card_text"] if args.format == "txt" else json.dumps(res, ensure_ascii=False, indent=2)
            _emit_output(txt, args.out)
        elif args.cmd == "gcode":
            bounds: Optional[Dict[str, Any]] = None
            if args.holes:
                holes = _load_json_arg(args.holes)
            elif args.dn is not None:
                matches = match_flange_caliper(dn_mm=args.dn, standard=args.standard, pressure_class=args.pressure_class, top_k=1)
                if not matches:
                    raise ValueError(f"No flange record matched DN{args.dn} / {args.standard}.")
                rec = matches[0]
                n_b = int(rec["bolt_count"])
                r_pcd = 0.5 * float(rec["pcd_mm"])
                d_h = float(rec["bolt_hole_mm"])
                holes = [
                    {
                        "x": round(r_pcd * math.cos(2.0 * math.pi * (i + 0.5) / n_b), 3),
                        "y": round(r_pcd * math.sin(2.0 * math.pi * (i + 0.5) / n_b), 3),
                        "d": d_h,
                    }
                    for i in range(n_b)
                ]
                bounds = {"shape": "circle", "diameter_mm": float(rec["od_mm"])}
            else:
                raise ValueError("Provide either --holes JSON/@file or --dn (+ --standard) to generate G-Code.")
            res = generate_cnc_drilling_gcode(
                holes=holes,
                plate_thickness_mm=args.plate_thk,
                material=args.material,
                bounds=bounds,
                program_no=args.program_no,
                optimize_path=not args.no_optimize,
                strict_5alloy_mode=args.strict_5alloy,
            )
            txt = res["gcode_text"] if args.format == "nc" else json.dumps(res, ensure_ascii=False, indent=2)
            _emit_output(txt, args.out)
        elif args.cmd == "pressure-test":
            res = generate_pressure_test_record(
                equipment_name=args.name,
                design_pressure_mpa=args.pressure,
                test_mode=args.mode,
                tube_material=args.tube_mat,
                shell_material=args.shell_mat,
                equipment_type=args.equipment_type,
                hold_minutes=args.hold_minutes,
                strict_5alloy_mode=args.strict_5alloy,
            )
            txt = res["record_text"] if args.format == "txt" else json.dumps(res, ensure_ascii=False, indent=2)
            _emit_output(txt, args.out)
        elif args.cmd == "caliper-card":
            specs: Dict[str, Any] = _load_json_arg(args.specs) if args.specs else {}
            if not isinstance(specs, dict):
                raise ValueError("--specs must decode to a JSON object.")
            for cli_val, sp_key in (
                (args.ts_hole, "ts_hole_mm"),
                (args.bf_hole, "bf_hole_mm"),
                (args.flange_od, "flange_od_mm"),
                (args.pcd, "pcd_mm"),
                (args.bolt_hole, "bolt_hole_mm"),
                (args.a_len, "a_len_mm"),
                (args.b_height, "b_height_mm"),
                (args.c_frame, "c_frame_mm"),
                (args.d_pitch, "d_nozzle_pitch_mm"),
            ):
                if cli_val is not None:
                    specs[sp_key] = cli_val
            res = generate_caliper_gauge_card(equipment_type=args.equipment_type, specs=specs)
            txt = res["card_text"] if args.format == "txt" else json.dumps(res, ensure_ascii=False, indent=2)
            _emit_output(txt, args.out)
        elif args.cmd == "benchmark":
            case_ids = [c.strip() for c in args.cases.split(",") if c.strip()] if args.cases else None
            report = run_literature_benchmarks(case_ids=case_ids)
            if args.format == "md":
                txt = format_benchmarks_markdown(report)
            elif args.format == "csv":
                txt = format_benchmarks_csv(report)
            else:
                txt = json.dumps(report, ensure_ascii=False, indent=2)
            _emit_output(txt, args.out)
            return 0 if report["all_passed"] else 2
        elif args.cmd == "materials":
            if args.format == "md":
                txt = format_materials_markdown(strict_5alloy_mode=args.strict_5alloy, temp_c=args.temp)
            elif args.material:
                t_eval = 20.0 if args.temp is None else args.temp
                payload = get_material_props_at_temp(
                    args.material,
                    t_eval,
                    strict_5alloy_mode=args.strict_5alloy,
                    clamp_temp=True,
                )
                txt = json.dumps(payload, ensure_ascii=False, indent=2)
            else:
                mats = list_materials(strict_5alloy_mode=args.strict_5alloy)
                if args.temp is not None:
                    mats_out = [
                        get_material_props_at_temp(
                            m["key"],
                            args.temp,
                            strict_5alloy_mode=args.strict_5alloy,
                            clamp_temp=True,
                        )
                        for m in mats
                    ]
                else:
                    mats_out = mats
                txt = json.dumps(
                    {
                        "strict_5alloy_mode": args.strict_5alloy,
                        "count": len(mats_out),
                        "materials": mats_out,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            _emit_output(txt, args.out)
        elif args.cmd == "skip-weld":
            if args.holes:
                holes = _load_json_arg(args.holes)
            else:
                matches = match_flange_caliper(dn_mm=args.dn, standard=args.standard, pressure_class=args.pressure_class, top_k=1)
                if not matches:
                    raise ValueError(f"No flange record matched DN{args.dn} / {args.standard}.")
                rec = matches[0]
                n_b = int(rec["bolt_count"])
                r_pcd = 0.5 * float(rec["pcd_mm"])
                d_h = float(rec["bolt_hole_mm"])
                holes = [
                    {"x": round(r_pcd * math.cos(2.0 * math.pi * (i + 0.5) / n_b), 3), "y": round(r_pcd * math.sin(2.0 * math.pi * (i + 0.5) / n_b), 3), "d": d_h}
                    for i in range(n_b)
                ]
            res = generate_skip_welding_plan(holes, pass_count=args.passes, interpass_max_c=args.interpass_max, ring_count=args.rings)
            txt = res["svg_text"] if args.format == "svg" else json.dumps(res, ensure_ascii=False, indent=2)
            _emit_output(txt, args.out)
        elif args.cmd == "weighbridge":
            res = generate_weighbridge_sheet(
                theoretical_mass_kg=args.theoretical,
                measured_mass_kg=args.measured,
                tolerance_pct=args.tol,
                equipment_tag=args.tag,
                spare_accessories_kg=args.accessories,
            )
            txt = res["sheet_text"] if args.format == "txt" else json.dumps(res, ensure_ascii=False, indent=2)
            _emit_output(txt, args.out)
        elif args.cmd == "calibrate":
            runs = _load_json_arg(args.runs)
            if isinstance(runs, dict):
                res = compare_experimental_data(
                    runs.get("base_spec", {}),
                    runs.get("records", runs.get("experimental_runs", [])),
                )
            else:
                res = compare_experimental_data({}, runs)
            txt = export_experimental_comparison_csv(res) if args.format == "csv" else json.dumps(res, ensure_ascii=False, indent=2)
            _emit_output(txt, args.out)
        elif args.cmd == "mcp":
            return run_mcp_server()
        elif args.cmd == "desktop":
            from .desktop_shell import main as desktop_main

            d_argv: list[str] = []
            if args.headless_check:
                d_argv.append("--headless-check")
            if args.web:
                d_argv.append("--web")
            if args.port:
                d_argv.extend(["--port", str(args.port)])
            if args.no_browser:
                d_argv.append("--no-browser")
            return desktop_main(d_argv)
        return 0
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
