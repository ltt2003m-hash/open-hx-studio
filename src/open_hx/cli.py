"""Command-line interface for OpenHX-Studio."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

from . import __version__
from .cad_export import (
    generate_coil_dxf,
    generate_coil_scad,
    generate_coil_stl,
    generate_flange_dxf,
    generate_flange_stl,
)
from .corrosion import select_corrosion_material
from .flange import check_flange_collision, match_flange_caliper
from .thermo import rate_finned_coil
from .weight_audit import audit_competing_quotes, compute_bare_core_weight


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
    p_rate.add_argument("--fin-mat", default="Aluminum")
    p_rate.add_argument("--fin-bond", default="bimetallic_extruded")
    p_rate.add_argument("--airflow", type=float, default=15000.0)
    p_rate.add_argument("--t-air-in", type=float, default=20.0)
    p_rate.add_argument("--rh-air-in", type=float, default=55.0)
    p_rate.add_argument("--fluid", default="saturated_steam")
    p_rate.add_argument("--flow-arrangement", default="cross_counterflow")
    p_rate.add_argument("--t-tube-in", type=float, default=143.6)
    p_rate.add_argument("--steam-gauge", type=float, default=None)
    p_rate.add_argument("--liquid-flow", type=float, default=12.0)
    p_rate.add_argument("--glycol", type=float, default=0.0)

    p_dp = sub.add_parser("dewpoint", help="Compute multi-acid dew point & material selection")
    p_dp.add_argument("--h2o", type=float, default=8.0)
    p_dp.add_argument("--so3", type=float, default=10.0)
    p_dp.add_argument("--wall-temp", type=float, default=120.0)
    p_dp.add_argument("--hcl", type=float, default=0.0)
    p_dp.add_argument("--chloride", type=float, default=0.0)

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

    p_col = sub.add_parser("collision", help="Compare two flanges for bolt-hole collision")
    p_col.add_argument("--dn", type=int, required=True)
    p_col.add_argument("--std-a", required=True)
    p_col.add_argument("--class-a", default=None)
    p_col.add_argument("--std-b", required=True)
    p_col.add_argument("--class-b", default=None)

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
    p_wt.add_argument("--fin-mat", default="Aluminum")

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

    p_cad = sub.add_parser("export-coil", help="Export coil DXF, STL, or SCAD")
    p_cad.add_argument("--format", choices=["dxf", "stl", "scad"], default="dxf")
    p_cad.add_argument("--out", type=Path, required=True)
    p_cad.add_argument("--length", type=float, default=1200.0)
    p_cad.add_argument("--height", type=float, default=800.0)
    p_cad.add_argument("--rows", type=int, default=4)
    p_cad.add_argument("--tube-pitch", type=float, default=50.0)
    p_cad.add_argument("--tube-od", type=float, default=21.3)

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
            )
            print(json.dumps(res, indent=2))
        elif args.cmd == "dewpoint":
            res = select_corrosion_material(
                h2o_vol_pct=args.h2o,
                so3_ppm_vol=args.so3,
                coldest_wall_temp_c=args.wall_temp,
                hcl_ppmv=args.hcl,
                chloride_ppm=args.chloride,
            )
            print(json.dumps(res, indent=2))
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
                args.dxf_out.write_text(generate_flange_dxf(matches[0]), encoding="utf-8")
            if args.stl_out and matches:
                args.stl_out.write_text(generate_flange_stl(matches[0]), encoding="utf-8")
            print(json.dumps(matches, indent=2))
        elif args.cmd == "collision":
            ma = match_flange_caliper(dn_mm=args.dn, standard=args.std_a, pressure_class=args.class_a, top_k=1)
            mb = match_flange_caliper(dn_mm=args.dn, standard=args.std_b, pressure_class=args.class_b, top_k=1)
            if not ma or not mb:
                raise ValueError(f"Could not find matching flange records for DN{args.dn} ({args.std_a} vs {args.std_b}).")
            print(json.dumps(check_flange_collision(ma[0], mb[0]), indent=2))
        elif args.cmd == "export-flange":
            matches = match_flange_caliper(dn_mm=args.dn, standard=args.standard, pressure_class=args.pressure_class, top_k=1)
            if not matches:
                raise ValueError(f"No flange record matched DN{args.dn} / {args.standard}.")
            txt = generate_flange_dxf(matches[0]) if args.format == "dxf" else generate_flange_stl(matches[0])
            args.out.write_text(txt, encoding="utf-8")
            print(f"Wrote {args.out}")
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
            )
            print(json.dumps(res, indent=2))
        elif args.cmd == "audit-quotes":
            base = dict(
                finned_length_mm=args.length,
                finned_height_mm=args.height,
                tube_pitch_mm=50.0,
                tube_od_mm=21.3,
                fin_od_mm=43.0,
                fin_thickness_mm=0.35,
                fin_material="Aluminum",
            )
            spec_a = {**base, "rows": args.rows_a, "tube_wall_mm": args.wall_a, "tube_material": args.mat_a, "fin_pitch_mm": args.fin_pitch_a}
            spec_b = {**base, "rows": args.rows_b, "tube_wall_mm": args.wall_b, "tube_material": args.mat_b, "fin_pitch_mm": args.fin_pitch_b}
            print(json.dumps(audit_competing_quotes(spec_a, spec_b), indent=2))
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
            args.out.write_text(txt, encoding="utf-8")
            print(f"Wrote {args.out}")
        return 0
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
