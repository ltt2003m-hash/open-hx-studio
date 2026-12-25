"""Command-line interface for OpenHX-Studio."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

from .cad_export import generate_coil_dxf, generate_coil_stl, generate_flange_dxf
from .corrosion import select_corrosion_material
from .flange import match_flange_caliper
from .thermo import rate_finned_coil
from .weight_audit import compute_bare_core_weight


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="open-hx", description="OpenHX-Studio deterministic heat-exchanger CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_rate = sub.add_parser("rate", help="Rate finned-tube heat exchanger")
    p_rate.add_argument("--length", type=float, default=1200.0)
    p_rate.add_argument("--height", type=float, default=800.0)
    p_rate.add_argument("--rows", type=int, default=4)
    p_rate.add_argument("--airflow", type=float, default=15000.0)
    p_rate.add_argument("--t-air-in", type=float, default=20.0)
    p_rate.add_argument("--fluid", default="saturated_steam")
    p_rate.add_argument("--t-tube-in", type=float, default=143.6)

    p_dp = sub.add_parser("dewpoint", help="Compute multi-acid dew point & material selection")
    p_dp.add_argument("--h2o", type=float, default=8.0)
    p_dp.add_argument("--so3", type=float, default=10.0)
    p_dp.add_argument("--wall-temp", type=float, default=120.0)
    p_dp.add_argument("--hcl", type=float, default=0.0)

    p_fl = sub.add_parser("flange", help="Lookup 5-standard flange by caliper dimensions")
    p_fl.add_argument("--dn", type=int, default=None)
    p_fl.add_argument("--od", type=float, default=None)
    p_fl.add_argument("--pcd", type=float, default=None)
    p_fl.add_argument("--bolts", type=int, default=None)
    p_fl.add_argument("--hole", type=float, default=None)
    p_fl.add_argument("--dxf-out", type=Path, default=None)

    p_wt = sub.add_parser("weight", help="Compute bare-core theoretical dry metal weight")
    p_wt.add_argument("--length", type=float, default=1200.0)
    p_wt.add_argument("--height", type=float, default=800.0)
    p_wt.add_argument("--rows", type=int, default=4)
    p_wt.add_argument("--tube-mat", default="304")
    p_wt.add_argument("--fin-mat", default="Aluminum")

    p_cad = sub.add_parser("export-coil", help="Export coil DXF or STL")
    p_cad.add_argument("--format", choices=["dxf", "stl"], default="dxf")
    p_cad.add_argument("--out", type=Path, required=True)
    p_cad.add_argument("--length", type=float, default=1200.0)
    p_cad.add_argument("--height", type=float, default=800.0)
    p_cad.add_argument("--rows", type=int, default=4)

    args = parser.parse_args(argv)
    if args.cmd == "rate":
        res = rate_finned_coil(
            finned_length_mm=args.length,
            finned_height_mm=args.height,
            rows=args.rows,
            airflow_m3_h=args.airflow,
            t_air_in_c=args.t_air_in,
            tube_fluid=args.fluid,
            t_tube_in_c=args.t_tube_in,
        )
        print(json.dumps(res, indent=2))
    elif args.cmd == "dewpoint":
        res = select_corrosion_material(
            h2o_vol_pct=args.h2o,
            so3_ppm_vol=args.so3,
            coldest_wall_temp_c=args.wall_temp,
            hcl_ppmv=args.hcl,
        )
        print(json.dumps(res, indent=2))
    elif args.cmd == "flange":
        matches = match_flange_caliper(
            od_mm=args.od, pcd_mm=args.pcd, bolt_count=args.bolts, bolt_hole_mm=args.hole, dn_mm=args.dn
        )
        if args.dxf_out and matches:
            args.dxf_out.write_text(generate_flange_dxf(matches[0]), encoding="utf-8")
        print(json.dumps(matches, indent=2))
    elif args.cmd == "weight":
        res = compute_bare_core_weight(
            finned_length_mm=args.length,
            finned_height_mm=args.height,
            rows=args.rows,
            tube_pitch_mm=50.0,
            tube_od_mm=21.3,
            tube_wall_mm=2.0,
            tube_material=args.tube_mat,
            fin_od_mm=43.0,
            fin_pitch_mm=3.2,
            fin_material=args.fin_mat,
        )
        print(json.dumps(res, indent=2))
    elif args.cmd == "export-coil":
        spec = {"finned_length_mm": args.length, "finned_height_mm": args.height, "rows": args.rows}
        txt = generate_coil_dxf(spec) if args.format == "dxf" else generate_coil_stl(spec)
        args.out.write_text(txt, encoding="utf-8")
        print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
