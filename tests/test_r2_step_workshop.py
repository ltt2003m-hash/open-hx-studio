"""R2 零依赖 ISO 10303-21 (.step) B-Rep 实体导出、车间制造工艺包、品牌脱敏及 Python↔JS ESM 一致性全量测试。"""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import pytest

from open_hx.cad_export import (
    calc_sheet_metal_bend_allowance,
    check_stl_watertight,
    generate_coil_dxf,
    generate_coil_stl,
    generate_confirmation_svg,
    generate_flange_dxf,
    generate_flange_stl,
    validate_r12_dxf,
)
from open_hx.flange import load_flange_records, match_flange_caliper
from open_hx.step_export import (
    compute_coil_step_layout,
    generate_coil_step,
    generate_flange_step,
    validate_step_ap214,
)
from open_hx.weight_audit import generate_weighbridge_sheet
from open_hx.workshop_pkg import (
    calc_welding_wps_card,
    generate_caliper_gauge_card,
    generate_cnc_drilling_gcode,
    generate_pressure_test_record,
    generate_skip_welding_plan,
    optimize_cutting_stock_1d,
    parse_and_validate_gcode,
)

ROOT = Path(__file__).resolve().parent.parent
JS_STEP_URL = (ROOT / "web" / "js" / "step_export.mjs").as_uri()
JS_WORKSHOP_URL = (ROOT / "web" / "js" / "workshop_pkg.mjs").as_uri()
JS_CAD_URL = (ROOT / "web" / "js" / "cad_export.mjs").as_uri()

FORBIDDEN_BRAND_TOKENS = (
    "玛泽路",
    "胡埭",
    "MZL-",
    "昆山",
    "丁香东路",
    "wxjnhr",
    "18795613962",
    "sales@",
    "MAZELU",
)


def test_step_flange_and_coil_topology_volume_conservation():
    records = load_flange_records()
    sample_indices = [0, 5, 10, 25, 45, 80, 120, len(records) - 1]
    for idx in sample_indices:
        rec = records[idx]
        step_txt = generate_flange_step(rec)
        res = validate_step_ap214(step_txt)
        assert res["valid"] is True, f"Flange STEP invalid for {rec}: {res['errors']}"
        assert res["solid_count"] == 1
        assert res["max_vertex_residual_mm"] < 1e-5

        solid = res["solids"][0]
        assert solid["inner_rings"] == 2 * (1 + rec["bolt_count"])
        assert solid["genus"] == 1 + rec["bolt_count"]
        assert solid["euler_characteristic"] == 2 * (1 - solid["genus"])

        thk = float(rec.get("thickness_mm", 20.0))
        exp_vol = (math.pi / 4.0) * (
            rec["od_mm"] ** 2 - rec["dn_mm"] ** 2 - rec["bolt_count"] * rec["bolt_hole_mm"] ** 2
        ) * thk
        assert math.isclose(solid["signed_volume_mm3"], exp_vol, rel_tol=0.002)
        r_out = 0.5 * rec["od_mm"]
        assert math.isclose(solid["bbox_mm"]["x_max"] - solid["bbox_mm"]["x_min"], 2.0 * r_out, abs_tol=1e-3)
        assert math.isclose(solid["bbox_mm"]["z_max"] - solid["bbox_mm"]["z_min"], thk, abs_tol=1e-4)

    # Multi-solid production coil assembly (without & with flange)
    coil_spec = {
        "finned_length_mm": 1200.0,
        "finned_height_mm": 800.0,
        "rows": 4,
        "tube_pitch_mm": 50.0,
        "tube_od_mm": 21.3,
    }
    lay_bare = compute_coil_step_layout(coil_spec)
    coil_step = generate_coil_step(coil_spec)
    vc = validate_step_ap214(coil_step)
    assert vc["valid"] is True and vc["solid_count"] == lay_bare["expected_solid_count"]
    assert math.isclose(vc["total_signed_volume_mm3"], lay_bare["expected_volume_mm3"], rel_tol=1e-4)

    coil_stl = generate_coil_stl(coil_spec)
    wt_stl = check_stl_watertight(coil_stl)
    assert wt_stl["watertight"] is True

    gost100 = match_flange_caliper(dn_mm=100, standard="GOST", pressure_class="PN16")[0]
    lay_fl = compute_coil_step_layout(coil_spec, gost100)
    coil_with_flange = generate_coil_step(coil_spec, gost100)
    vcf = validate_step_ap214(coil_with_flange)
    assert vcf["valid"] is True and vcf["solid_count"] == lay_fl["expected_solid_count"]
    assert math.isclose(vcf["total_signed_volume_mm3"], lay_fl["expected_volume_mm3"], rel_tol=1e-4)


def test_step_validator_rejects_corrupted_topology_and_syntax():
    gost100 = match_flange_caliper(dn_mm=100, standard="GOST", pressure_class="PN16")[0]
    valid_step = generate_flange_step(gost100)

    # 1. Flipped ORIENTED_EDGE breaks 1.T.+1.F. pairing
    lines_oe = valid_step.splitlines()
    flipped_oe = False
    for i, ln in enumerate(lines_oe):
        if "ORIENTED_EDGE(" in ln and ",.T.);" in ln:
            lines_oe[i] = ln.replace(",.T.);", ",.F.);")
            flipped_oe = True
            break
    assert flipped_oe
    assert validate_step_ap214("\n".join(lines_oe) + "\n")["valid"] is False

    # 2. Flipped face same_sense on outer cylinder
    bad_sense = valid_step.replace("CYLINDRICAL_SURFACE", "CYLINDRICAL_SURFACE", 1)
    lines = bad_sense.splitlines()
    for i, ln in enumerate(lines):
        if "ADVANCED_FACE(" in ln and ln.endswith(",.T.);"):
            lines[i] = ln[:-5] + ",.F.);"
            break
    assert validate_step_ap214("\n".join(lines) + "\n")["valid"] is False

    # 3. Unresolved reference
    assert validate_step_ap214(valid_step.replace("#1=", "#999999=", 1))["valid"] is False

    # 4. NaN injection
    assert validate_step_ap214(valid_step.replace("0.000000", "NaN", 1))["valid"] is False

    # 5. Duplicate entity ID
    assert validate_step_ap214(valid_step.replace("#2=", "#1=", 1))["valid"] is False


def test_dxf_stl_coexistence_and_brand_scrub():
    gost100 = match_flange_caliper(dn_mm=100, standard="GOST", pressure_class="PN16")[0]
    assert validate_r12_dxf(generate_flange_dxf(gost100))["valid"] is True
    assert check_stl_watertight(generate_flange_stl(gost100))["watertight"] is True

    spec = {"finned_length_mm": 1200.0, "finned_height_mm": 800.0, "rows": 4, "tube_pitch_mm": 50.0, "tube_od_mm": 21.3}
    assert validate_r12_dxf(generate_coil_dxf(spec))["valid"] is True
    assert check_stl_watertight(generate_coil_stl(spec))["watertight"] is True

    svg = generate_confirmation_svg(spec)
    assert "Generated by OpenHX-Studio" in svg
    for tok in FORBIDDEN_BRAND_TOKENS:
        assert tok.lower() not in svg.lower()

    # Source hygiene check across M2 owned files in open-hx-studio
    for rel in (
        "src/open_hx/cad_export.py",
        "src/open_hx/step_export.py",
        "src/open_hx/workshop_pkg.py",
        "web/js/cad_export.mjs",
        "web/js/step_export.mjs",
        "web/js/workshop_pkg.mjs",
    ):
        txt = (ROOT / rel).read_text(encoding="utf-8")
        for tok in FORBIDDEN_BRAND_TOKENS:
            assert tok.lower() not in txt.lower(), f"Brand token {tok!r} leaked in {rel}"


def test_cutting_stock_1d_nesting_and_splice():
    demands = [
        {"part_id": "TUBE_A", "length_mm": 2400.0, "qty": 4},
        {"part_id": "TUBE_B", "length_mm": 1180.0, "qty": 4},
    ]
    res = optimize_cutting_stock_1d(demands, stock_length_mm=6000.0, kerf_mm=4.0, min_reusable_offcut_mm=300.0)
    # 2x2400 + 1180 + 2x4 = 5988 <= 6000 -> 2 bars can hold 4x2400 + 2x1180, leaving 2x1180 on 3rd bar!
    assert res["bars_required"] == 3
    assert res["splice_required"] is False
    assert "bar_no,stock_length_mm" in res["csv_text"]

    # Oversize demand > 6000mm triggers splice warning instead of crash
    oversize = optimize_cutting_stock_1d([{"part_id": "TIE_LONG", "length_mm": 6500.0, "qty": 2}])
    assert oversize["splice_required"] is True
    assert any("SPLICE_BUTT_WELD_REQUIRED" in w for w in oversize["warnings"])
    assert oversize["bars_required"] >= 3


def test_welding_wps_dissimilar_er309l_and_whitelist():
    diss = calc_welding_wps_card("316L", "20#", tube_od_mm=25.0, tube_count=120, tube_wall_mm=2.0, process="TIG")
    assert diss["filler_metal"] == "ER309L"
    assert diss["dissimilar_ss_cs_transition"] is True
    assert diss["deposition_efficiency"] == 0.92
    assert diss["inspection_claim"] == "按合同约定"
    assert "ER309L" in diss["card_text"]

    saw_nd = calc_welding_wps_card("09CrCuSb", "09CrCuSb", tube_od_mm=42.0, tube_count=180, tube_wall_mm=2.5, process="SAW")
    assert saw_nd["filler_metal"] == "ER50-ND"
    assert saw_nd["deposition_efficiency"] == 0.97

    cu_wps = calc_welding_wps_card("Copper", "Copper", 16.0, 40)
    assert cu_wps["filler_metal"] == "ERCu / HSCu"
    cs_wps = calc_welding_wps_card("20#", "20#", 21.3, 40)
    assert cs_wps["filler_metal"] == "ER70S-6"

    with pytest.raises(ValueError, match="Unsupported"):
        calc_welding_wps_card("Aluminum", "304", 21.3, 40)
    with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
        calc_welding_wps_card("Aluminum", "304", 21.3, 40, strict_5alloy_mode=True)
    with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
        calc_welding_wps_card("TA2", "304", 21.3, 40, strict_5alloy_mode=True)


def test_cnc_drilling_gcode_2opt_bounds_and_parser():
    # Intentionally scrambled traversal order to guarantee measurable 2-opt savings
    holes = [
        {"x": -80.0, "y": -80.0, "d": 20.0},
        {"x": 80.0, "y": 80.0, "d": 20.0},
        {"x": -75.0, "y": 75.0, "d": 20.0},
        {"x": 75.0, "y": -75.0, "d": 20.0},
        {"x": 0.0, "y": 60.0, "d": 20.0},
        {"x": 0.0, "y": -60.0, "d": 20.0},
    ]
    nc = generate_cnc_drilling_gcode(
        holes, plate_thickness_mm=36.0, material="304",
        bounds={"shape": "circle", "diameter_mm": 260.0},
    )
    assert nc["optimized_travel_mm"] < nc["unoptimized_travel_mm"]
    assert nc["travel_saved_pct"] > 10.0
    assert [t["tool"] for t in nc["tools"]] == ["T01", "T02", "T03"]
    assert nc["tools"][0]["cycle"] == "G81"
    assert nc["tools"][1]["cycle"] == "G83"
    assert nc["tools"][2]["cycle"] == "G82"
    assert "P200" in nc["gcode_text"]
    assert "EST_CYCLE_TIME_MIN=" in nc["gcode_text"]
    assert "G28 G91 Z0" in nc["gcode_text"]
    # Vc=14, fr=0.09, D=20 -> S = round(1000*14/(pi*20)) = 223 -> clamped 350, F = round(350*0.09) = 32 -> clamped 35
    assert nc["tools"][1]["spindle_rpm"] == 350
    assert nc["tools"][1]["feed_mm_min"] == 35
    assert nc["z_depth_mm"] == -40.0

    parsed = parse_and_validate_gcode(nc["gcode_text"], holes)
    assert parsed["valid"] is True and parsed["holes_parsed"] == len(holes)
    assert parsed["total_cycle_hits"] == 3 * len(holes)
    assert parsed["tools"] == ["T01", "T02", "T03"]

    # Single-op shallow plate triggers G81 directly
    shallow = generate_cnc_drilling_gcode(holes, plate_thickness_mm=12.0, material="Copper", enable_multi_op=False)
    assert shallow["tools"][0]["cycle"] == "G81"
    assert shallow["tools"][0]["spindle_rpm"] == 605

    # Boundary margin violation
    with pytest.raises(ValueError, match="margin"):
        generate_cnc_drilling_gcode([{"x": 95.0, "y": 0.0, "d": 20.0}], 20.0, "304", bounds={"shape": "circle", "diameter_mm": 200.0})

    # Hole overlap violation
    with pytest.raises(ValueError, match="overlap"):
        generate_cnc_drilling_gcode([{"x": 0.0, "y": 0.0, "d": 20.0}, {"x": 20.5, "y": 0.0, "d": 20.0}], 20.0, "304")


def test_pressure_test_and_caliper_gauge_card():
    hydro = generate_pressure_test_record("HX-COIL-01", 0.08, "hydrostatic", "316L", "304", "coil")
    assert hydro["is_micro_pressure"] is True
    assert "Cl- <= 25 mg/L" in hydro["record_text"]
    assert "按合同约定" in hydro["record_text"]
    assert ">= 30 min" in hydro["record_text"]

    pneu = generate_pressure_test_record("HX-NDPH-01", 0.005, "pneumatic_leak", "09CrCuSb", "20#", "preheater")
    assert pneu["is_micro_pressure"] is True
    assert "煤油" in pneu["record_text"]
    assert "按合同约定" in pneu["record_text"]

    with pytest.raises(ValueError):
        generate_pressure_test_record("HX-01", 0.05, hold_minutes=15)

    card = generate_caliper_gauge_card("coil", {"ts_hole_mm": 21.6, "flange_od_mm": 220.0, "pcd_mm": 180.0})
    assert len(card["items"]) == 3
    assert any("GOST 33259" in w for w in card["trap_warnings"])
    assert any("DN65" in w for w in card["trap_warnings"])


def test_r2_python_vs_js_esm_exact_parity():
    gost100 = match_flange_caliper(dn_mm=100, standard="GOST", pressure_class="PN16")[0]
    coil_spec = {"finned_length_mm": 1200.0, "finned_height_mm": 800.0, "rows": 4, "tube_pitch_mm": 50.0, "tube_od_mm": 21.3}
    demands = [
        {"part_id": "TUBE_A", "length_mm": 1580.0, "qty": 6},
        {"part_id": "TUBE_B", "length_mm": 2200.0, "qty": 3},
        {"part_id": "TIE_LONG", "length_mm": 6400.0, "qty": 1},
    ]
    holes = [
        {"x": -60.0, "y": -60.0, "d": 20.0},
        {"x": 60.0, "y": 60.0, "d": 20.0},
        {"x": -60.0, "y": 60.0, "d": 20.0},
        {"x": 60.0, "y": -60.0, "d": 20.0},
    ]

    py_fl_step = generate_flange_step(gost100)
    py_cl_step = generate_coil_step(coil_spec, gost100)
    py_v_fl = validate_step_ap214(py_fl_step)
    py_v_cl = validate_step_ap214(py_cl_step)
    py_svg = generate_confirmation_svg(coil_spec)
    py_nest = optimize_cutting_stock_1d(demands)
    py_wps = calc_welding_wps_card("316L", "20#", 25.0, 120, 2.0, process="TIG")
    py_wps_half_25 = calc_welding_wps_card("316L", "09CrCuSb", 25.0, 80, 2.5, process="SAW")
    py_wps_half_21 = calc_welding_wps_card("316L", "09CrCuSb", 25.0, 80, 2.1, process="SAW")
    assert py_wps_half_25["weld_leg_mm"] == 3.12
    assert "K=3.12 mm" in py_wps_half_25["card_text"]
    assert py_wps_half_21["weld_leg_mm"] == 2.62
    assert "K=2.62 mm" in py_wps_half_21["card_text"]
    py_nc = generate_cnc_drilling_gcode(holes, 36.0, "304", bounds={"shape": "circle", "diameter_mm": 220.0})
    py_parsed = parse_and_validate_gcode(py_nc["gcode_text"], holes)
    py_pt = generate_pressure_test_record("HX-TEST", 0.08, "hydrostatic", "316L", "304", "coil")
    py_cg = generate_caliper_gauge_card("coil", {"a_len_mm": 1200.0, "flange_od_mm": 215.0})
    py_bend = calc_sheet_metal_bend_allowance(3.0, "304")
    assert py_bend["k_factor"] == 0.42 and py_bend["laser_kerf_mm"] == 0.15
    assert "<svg" in py_nest["svg_text"]
    py_sw = generate_skip_welding_plan(holes, pass_count=2)
    assert py_sw["quadrant_order"] == ["Q1", "Q3", "Q2", "Q4"]
    assert py_sw["total_joints"] == len(holes) and len(py_sw["sequence"]) == 2 * len(holes)
    py_wb_pass = generate_weighbridge_sheet(420.0, 428.0)
    assert py_wb_pass["verdict"] == "PASS"
    assert generate_weighbridge_sheet(420.0, 400.0)["verdict"] == "UNDERWEIGHT_ALERT"
    assert generate_weighbridge_sheet(420.0, 440.0)["verdict"] == "OVERWEIGHT_AUDIT"
    py_wb = {k: v for k, v in py_wb_pass.items() if k not in ("bare_core_audit", "sheet_text")}
    py_cdxf = generate_coil_dxf(coil_spec)
    py_fdxf = generate_flange_dxf(gost100)

    js_script = f"""
import * as s from {json.dumps(JS_STEP_URL)};
import * as w from {json.dumps(JS_WORKSHOP_URL)};
import * as c from {json.dumps(JS_CAD_URL)};

const gost = {json.dumps(gost100)};
const spec = {json.dumps(coil_spec)};
const demands = {json.dumps(demands)};
const holes = {json.dumps(holes)};

const flStep = s.generateFlangeStep(gost);
const clStep = s.generateCoilStep(spec, gost);
const nc = w.generateCncDrillingGcode({{holes, plate_thickness_mm: 36.0, material: "304", bounds: {{shape: "circle", diameter_mm: 220.0}}}});

console.log(JSON.stringify({{
  flStep,
  clStep,
  vFl: s.validateStepAp214(flStep),
  vCl: s.validateStepAp214(clStep),
  svg: c.generateConfirmationSvg(spec),
  cdxf: c.generateCoilDxf(spec),
  fdxf: c.generateFlangeDxf(gost),
  bend: c.calcSheetMetalBendAllowance(3.0, "304"),
  nest: w.optimizeCuttingStock1d(demands),
  wps: w.calcWeldingWpsCard({{tube_material: "316L", sheet_or_shell_material: "20#", tube_od_mm: 25.0, tube_count: 120, tube_wall_mm: 2.0, process: "TIG"}}),
  wpsHalf25: w.calcWeldingWpsCard({{tube_material: "316L", sheet_or_shell_material: "09CrCuSb", tube_od_mm: 25.0, tube_count: 80, tube_wall_mm: 2.5, process: "SAW"}}),
  wpsHalf21: w.calcWeldingWpsCard({{tube_material: "316L", sheet_or_shell_material: "09CrCuSb", tube_od_mm: 25.0, tube_count: 80, tube_wall_mm: 2.1, process: "SAW"}}),
  nc,
  parsed: w.parseAndValidateGcode(nc.gcode_text, holes),
  pt: w.generatePressureTestRecord({{equipment_name: "HX-TEST", design_pressure_mpa: 0.08, test_mode: "hydrostatic", tube_material: "316L", shell_material: "304", equipment_type: "coil"}}),
  cg: w.generateCaliperGaugeCard("coil", {{a_len_mm: 1200.0, flange_od_mm: 215.0}}),
  sw: w.generateSkipWeldingPlan(holes, 2),
  wb: w.generateWeighbridgeSheet({{theoretical_mass_kg: 420.0, measured_mass_kg: 428.0}}),
}}));
"""
    js_out = json.loads(
        subprocess.check_output(["node", "--input-type=module", "-e", js_script], text=True, encoding="utf-8")
    )

    assert py_fl_step == js_out["flStep"]
    assert py_cl_step == js_out["clStep"]
    assert py_v_fl == js_out["vFl"]
    assert py_v_cl == js_out["vCl"]
    assert py_svg == js_out["svg"]
    assert py_cdxf == js_out["cdxf"]
    assert py_fdxf == js_out["fdxf"]
    assert py_bend == js_out["bend"]
    assert py_nest == js_out["nest"]
    assert py_wps == js_out["wps"]
    assert py_wps_half_25 == js_out["wpsHalf25"]
    assert py_wps_half_21 == js_out["wpsHalf21"]
    assert py_nc == js_out["nc"]
    assert py_parsed == js_out["parsed"]
    assert py_pt == js_out["pt"]
    assert py_cg == js_out["cg"]
    assert py_sw == js_out["sw"]
    assert py_wb == js_out["wb"]
