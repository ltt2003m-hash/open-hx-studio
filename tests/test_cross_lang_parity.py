"""Cross-language Golden Parity tests: Python core vs Browser/Node ESM kernel <= 1e-6 with strict key parity."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from open_hx import (
    SHOP_5ALLOY_KEYS,
    SSOT_5ALLOY_KEYS,
    audit_competing_quotes,
    calc_epsilon_ntu,
    calc_lmtd,
    calc_multi_acid_dew_point,
    calc_thin_wall_precheck,
    calc_tube_vibration_tema,
    calc_tubeside_gnielinski,
    calc_welding_wps_card,
    calc_wet_coil_psychrometrics,
    check_flange_collision,
    check_regulatory_scope,
    check_stl_watertight,
    chord_to_pcd_mm,
    compute_bare_core_weight,
    generate_cnc_drilling_gcode,
    generate_coil_dxf,
    generate_coil_scad,
    generate_coil_stl,
    generate_flange_dxf,
    generate_flange_stl,
    generate_pressure_test_record,
    get_material_props_at_temp,
    load_flange_records,
    match_flange_caliper,
    rate_finned_coil,
    select_corrosion_material,
    steam_properties_from_gauge,
    validate_r12_dxf,
)

ROOT = Path(__file__).resolve().parent.parent
JS_KERNEL_URL = (ROOT / "web" / "js" / "hx_kernel.mjs").as_uri()
JS_CAD_URL = (ROOT / "web" / "js" / "cad_export.mjs").as_uri()
JS_WORKSHOP_URL = (ROOT / "web" / "js" / "workshop_pkg.mjs").as_uri()


def _run_node_parity(cases: dict) -> dict:
    script = f"""
import * as k from {json.dumps(JS_KERNEL_URL)};
import * as c from {json.dumps(JS_CAD_URL)};

const payload = {json.dumps(cases)};
const en100 = k.matchFlangeCaliper({{ dn_mm: 100, standard: "EN 1092-1", pressure_class: "PN16" }})[0];
const ansi100 = k.matchFlangeCaliper({{ dn_mm: 100, standard: "ANSI", pressure_class: "Class 150" }})[0];
const gost100 = k.matchFlangeCaliper({{ od_mm: 215.0, pcd_mm: 180.0, bolt_count: 8, bolt_hole_mm: 18.0 }})[0];
const flangeDxf = c.generateFlangeDxf(gost100);
const flangeStl = c.generateFlangeStl(gost100);

const out = {{
  flange_records: k.FLANGE_RECORDS,
  steam_03: k.steamPropertiesFromGauge(0.3),
  lmtd_xf: k.calcLmtd(120.0, 60.0, 20.0, 80.0, "crossflow_unmixed"),
  eps_ntu: k.calcEpsilonNtu(1.85, 0.42, "cross_counterflow", 3),
  wet_coil: k.calcWetCoilPsychrometrics(payload.wet_input),
  rated_steam: k.rateFinnedCoil(payload.rated_steam_input),
  rated_wet: k.rateFinnedCoil(payload.rated_wet_input),
  rated_wet_lowflow: k.rateFinnedCoil(payload.rated_wet_lowflow),
  dew_point: k.calcMultiAcidDewPoint(8.5, 12.0, 1.0, 18.0),
  dew_point_so3_zero: k.calcMultiAcidDewPoint(8.5, 0.0, 1.0, 18.0),
  corr_mat: k.selectCorrosionMaterial(payload.corr_input),
  reg_scope: k.checkRegulatoryScope({{ equipment_type: "statutory_high_pressure_check", design_pressure_mpa: 0.04, dn_mm: 100, market: "EU" }}),
  chord_pcd: k.chordToPcdMm(68.88, 8),
  gost_match: gost100,
  collision: k.checkFlangeCollision(en100, ansi100),
  quote_audit: k.auditCompetingQuotes(payload.spec_a, payload.spec_b),
  bare_weight_zh: k.computeBareCoreWeight(payload.spec_zh),
  rated_zh: k.rateFinnedCoil(payload.rated_zh),
  flange_dxf: flangeDxf,
  flange_dxf_valid: c.validateR12Dxf(flangeDxf),
  flange_stl: flangeStl,
  flange_stl_wt: c.checkStlWatertight(flangeStl),
  coil_dxf: c.generateCoilDxf(payload.spec_a),
  coil_stl: c.generateCoilStl(payload.spec_a),
  coil_scad: c.generateCoilScad(payload.spec_a, gost100),
}};
console.log(JSON.stringify(out));
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(proc.stdout)


def _assert_close(py_val, js_val, path="root", tol=1e-6):
    if isinstance(py_val, bool):
        assert py_val is js_val, f"Bool mismatch at {path}: {py_val} vs {js_val}"
    elif isinstance(py_val, (int, float)):
        assert isinstance(js_val, (int, float)) and not isinstance(js_val, bool), f"Type mismatch at {path}: {type(py_val)} vs {type(js_val)}"
        assert abs(float(py_val) - float(js_val)) <= tol, f"Numeric drift at {path}: py={py_val} vs js={js_val}"
    elif isinstance(py_val, dict):
        assert isinstance(js_val, dict), f"Dict type mismatch at {path}"
        assert set(py_val.keys()) == set(js_val.keys()), (
            f"Key set mismatch at {path}: only_py={set(py_val) - set(js_val)}, only_js={set(js_val) - set(py_val)}"
        )
        for k, v in py_val.items():
            _assert_close(v, js_val[k], f"{path}.{k}", tol)
    elif isinstance(py_val, list):
        assert len(py_val) == len(js_val), f"Length mismatch at {path}: {len(py_val)} vs {len(js_val)}"
        for idx, (a, b) in enumerate(zip(py_val, js_val)):
            _assert_close(a, b, f"{path}[{idx}]", tol)
    else:
        assert py_val == js_val, f"Value mismatch at {path}: {py_val!r} vs {js_val!r}"


def test_python_vs_esm_golden_parity():
    wet_input = dict(airflow_m3_h=12000.0, t_air_in_c=32.0, rh_in_pct=65.0, t_air_out_c=14.0, finned_height_mm=800.0, finned_length_mm=1200.0)
    rated_steam_input = dict(
        finned_length_mm=1400.0, finned_height_mm=900.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="304", fin_od_mm=43.0, fin_pitch_mm=3.2,
        fin_thickness_mm=0.35, fin_material="Copper", fin_bond_method="integral_rolled",
        airflow_m3_h=18000.0, t_air_in_c=15.0, tube_fluid="saturated_steam", steam_gauge_mpa=0.35,
    )
    rated_wet_input = dict(
        finned_length_mm=1200.0, finned_height_mm=800.0, rows=6, tube_pitch_mm=38.0,
        tube_od_mm=16.0, tube_wall_mm=1.0, tube_material="Copper", fin_od_mm=34.0, fin_pitch_mm=2.5,
        fin_thickness_mm=0.25, fin_material="Copper", fin_bond_method="plate_collar",
        airflow_m3_h=10000.0, t_air_in_c=34.0, rh_air_in_pct=70.0, tube_fluid="chilled_water",
        t_tube_in_c=7.0, liquid_flow_m3_h=16.0, glycol_wt_pct=15.0, flow_arrangement="cross_counterflow",
    )
    rated_wet_lowflow = {**rated_wet_input, "liquid_flow_m3_h": 1.0, "flow_arrangement": "parallelflow"}
    corr_input = dict(h2o_vol_pct=8.5, so3_ppm_vol=12.0, coldest_wall_temp_c=125.0, chloride_ppm=80.0, hcl_ppmv=5.0)
    spec_a = dict(
        finned_length_mm=1500.0, finned_height_mm=1000.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="316L", fin_od_mm=43.0,
        fin_pitch_mm=3.2, fin_thickness_mm=0.35, fin_material="316L",
    )
    spec_b = dict(
        finned_length_mm=1500.0, finned_height_mm=1000.0, rows=3, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=1.2, tube_material="304", fin_od_mm=43.0,
        fin_pitch_mm=4.2, fin_thickness_mm=0.30, fin_material="Copper",
    )
    spec_zh = dict(
        finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="ND钢", fin_od_mm=43.0,
        fin_pitch_mm=3.2, fin_thickness_mm=0.35, fin_material="紫铜",
    )
    rated_zh = dict(
        finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="ND钢", fin_od_mm=43.0,
        fin_pitch_mm=3.2, fin_thickness_mm=0.35, fin_material="紫铜", fin_bond_method="整体轧制",
    )

    js_res = _run_node_parity({
        "wet_input": wet_input,
        "rated_steam_input": rated_steam_input,
        "rated_wet_input": rated_wet_input,
        "rated_wet_lowflow": rated_wet_lowflow,
        "corr_input": corr_input,
        "spec_a": spec_a,
        "spec_b": spec_b,
        "spec_zh": spec_zh,
        "rated_zh": rated_zh,
    })

    py_flanges = load_flange_records()
    assert py_flanges == js_res["flange_records"], "flanges_dn15_dn600_5std.json and web/js/flange_data.mjs drifted!"

    en100 = match_flange_caliper(dn_mm=100, standard="EN 1092-1", pressure_class="PN16")[0]
    ansi100 = match_flange_caliper(dn_mm=100, standard="ANSI", pressure_class="Class 150")[0]
    gost100 = match_flange_caliper(od_mm=215.0, pcd_mm=180.0, bolt_count=8, bolt_hole_mm=18.0)[0]

    _assert_close(steam_properties_from_gauge(0.3), js_res["steam_03"], "steam_03")
    _assert_close(calc_lmtd(120.0, 60.0, 20.0, 80.0, "crossflow_unmixed"), js_res["lmtd_xf"], "lmtd_xf")
    _assert_close(calc_epsilon_ntu(1.85, 0.42, "cross_counterflow", 3), js_res["eps_ntu"], "eps_ntu")
    _assert_close(calc_wet_coil_psychrometrics(**wet_input), js_res["wet_coil"], "wet_coil")
    _assert_close(rate_finned_coil(**rated_steam_input), js_res["rated_steam"], "rated_steam")
    _assert_close(rate_finned_coil(**rated_wet_input), js_res["rated_wet"], "rated_wet")
    _assert_close(rate_finned_coil(**rated_wet_lowflow), js_res["rated_wet_lowflow"], "rated_wet_lowflow")
    _assert_close(calc_multi_acid_dew_point(8.5, 12.0, 1.0, 18.0), js_res["dew_point"], "dew_point")
    _assert_close(calc_multi_acid_dew_point(8.5, 0.0, 1.0, 18.0), js_res["dew_point_so3_zero"], "dew_point_so3_zero")
    _assert_close(select_corrosion_material(**corr_input), js_res["corr_mat"], "corr_mat")
    _assert_close(
        check_regulatory_scope(equipment_type="statutory_high_pressure_check", design_pressure_mpa=0.04, dn_mm=100, market="EU"),
        js_res["reg_scope"],
        "reg_scope",
    )
    _assert_close(chord_to_pcd_mm(68.88, 8), js_res["chord_pcd"], "chord_pcd")
    _assert_close(gost100, js_res["gost_match"], "gost_match")
    _assert_close(check_flange_collision(en100, ansi100), js_res["collision"], "collision")
    _assert_close(audit_competing_quotes(spec_a, spec_b), js_res["quote_audit"], "quote_audit")
    _assert_close(compute_bare_core_weight(**spec_zh), js_res["bare_weight_zh"], "bare_weight_zh")
    _assert_close(rate_finned_coil(**rated_zh), js_res["rated_zh"], "rated_zh")

    # Byte-exact CAD output parity
    py_flange_dxf = generate_flange_dxf(gost100)
    py_flange_stl = generate_flange_stl(gost100)
    assert py_flange_dxf == js_res["flange_dxf"]
    _assert_close(validate_r12_dxf(py_flange_dxf), js_res["flange_dxf_valid"], "flange_dxf_valid")
    assert py_flange_stl == js_res["flange_stl"]
    _assert_close(check_stl_watertight(py_flange_stl), js_res["flange_stl_wt"], "flange_stl_wt")
    assert generate_coil_dxf(spec_a) == js_res["coil_dxf"]
    assert generate_coil_stl(spec_a) == js_res["coil_stl"]
    assert generate_coil_scad(spec_a, gost100) == js_res["coil_scad"]


def test_python_vs_esm_5_materials_exact_parity():
    """Verify <= 1e-6 parity between Python and ESM across all 5 SSOT alloys and solvers."""
    test_temps = [20.0, 125.0, 220.0]
    py_props = {}
    for key in SSOT_5ALLOY_KEYS:
        py_props[key] = [get_material_props_at_temp(key, t, clamp_temp=True) for t in test_temps]

    py_solvers = {
        "coil_cu_304": rate_finned_coil(
            tube_material="304", fin_material="Copper", fin_bond_method="integral_rolled",
            t_air_in_c=25.0, t_tube_in_c=120.0, tube_fluid="hot_water", liquid_flow_m3_h=14.0,
        ),
        "coil_nd_cu": rate_finned_coil(
            tube_material="09CrCuSb", fin_material="Copper", fin_bond_method="brazed",
            t_air_in_c=35.0, rh_air_in_pct=70.0, t_tube_in_c=8.0, tube_fluid="chilled_water", liquid_flow_m3_h=16.0,
        ),
        "tube_316l": calc_tubeside_gnielinski(
            finned_length_mm=1400.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
            tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="316L", liquid_flow_m3_h=18.0,
        ),
        "vib_304": calc_tube_vibration_tema(
            tube_od_mm=25.0, tube_wall_mm=2.0, tube_pitch_mm=32.0, unsupported_span_mm=850.0,
            crossflow_velocity_m_s=1.1, shell_fluid_rho_kg_m3=990.0,
            tube_material="304", design_temp_c=250.0,
        ),
        "press_nd": calc_thin_wall_precheck(
            standard="GB_T_150", material="09CrCuSb", design_pressure_mpa=0.05,
            design_temp_c=250.0, shell_id_mm=600.0, shell_thickness_mm=8.0,
        ),
        "wt_nd_cu": compute_bare_core_weight(
            finned_length_mm=1500.0, finned_height_mm=900.0, rows=4, tube_pitch_mm=50.0,
            tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="09CrCuSb", fin_od_mm=43.0,
            fin_pitch_mm=3.0, fin_material="Copper",
        ),
        "corr_seawater": select_corrosion_material(
            h2o_vol_pct=5.0, so3_ppm_vol=0.0, coldest_wall_temp_c=45.0,
            chloride_ppm=19500.0, seawater_service=True,
        ),
        "corr_hcl": select_corrosion_material(
            h2o_vol_pct=10.0, so3_ppm_vol=5.0, coldest_wall_temp_c=65.0, hcl_ppmv=25.0,
        ),
        "wps_316_20": calc_welding_wps_card("316L", "20#", 25.0, 80, 2.0),
        "cnc_nd": generate_cnc_drilling_gcode(
            [{"x": -50.0, "y": -50.0, "d": 20.0}, {"x": 50.0, "y": 50.0, "d": 20.0}],
            28.0,
            material="09CrCuSb",
        ),
        "pt_316l": generate_pressure_test_record("HX-SS", 0.08, "hydrostatic", "316L", "304"),
    }

    script = f"""
import * as k from {json.dumps(JS_KERNEL_URL)};
import * as w from {json.dumps(JS_WORKSHOP_URL)};
const props = {{}};
for (const key of {json.dumps(list(SSOT_5ALLOY_KEYS))}) {{
  props[key] = {json.dumps(test_temps)}.map((t) => k.getMaterialPropsAtTemp(key, t, {{ clamp_temp: true }}));
}}
const solvers = {{
  coil_cu_304: k.rateFinnedCoil({{
    tube_material: "304", fin_material: "Copper", fin_bond_method: "integral_rolled",
    t_air_in_c: 25.0, t_tube_in_c: 120.0, tube_fluid: "hot_water", liquid_flow_m3_h: 14.0,
  }}),
  coil_nd_cu: k.rateFinnedCoil({{
    tube_material: "09CrCuSb", fin_material: "Copper", fin_bond_method: "brazed",
    t_air_in_c: 35.0, rh_air_in_pct: 70.0, t_tube_in_c: 8.0, tube_fluid: "chilled_water", liquid_flow_m3_h: 16.0,
  }}),
  tube_316l: k.calcTubesideGnielinski({{
    finned_length_mm: 1400.0, finned_height_mm: 800.0, rows: 4, tube_pitch_mm: 50.0,
    tube_od_mm: 21.3, tube_wall_mm: 2.0, tube_material: "316L", liquid_flow_m3_h: 18.0,
  }}),
  vib_304: k.calcTubeVibrationTema({{
    tube_od_mm: 25.0, tube_wall_mm: 2.0, tube_pitch_mm: 32.0, unsupported_span_mm: 850.0,
    crossflow_velocity_m_s: 1.1, shell_fluid_rho_kg_m3: 990.0,
    tube_material: "304", design_temp_c: 250.0,
  }}),
  press_nd: k.calcThinWallPrecheck({{
    standard: "GB_T_150", material: "09CrCuSb", design_pressure_mpa: 0.05,
    design_temp_c: 250.0, shell_id_mm: 600.0, shell_thickness_mm: 8.0,
  }}),
  wt_nd_cu: k.computeBareCoreWeight({{
    finned_length_mm: 1500.0, finned_height_mm: 900.0, rows: 4, tube_pitch_mm: 50.0,
    tube_od_mm: 21.3, tube_wall_mm: 2.0, tube_material: "09CrCuSb", fin_od_mm: 43.0,
    fin_pitch_mm: 3.0, fin_material: "Copper",
  }}),
  corr_seawater: k.selectCorrosionMaterial({{
    h2o_vol_pct: 5.0, so3_ppm_vol: 0.0, coldest_wall_temp_c: 45.0,
    chloride_ppm: 19500.0, seawater_service: true,
  }}),
  corr_hcl: k.selectCorrosionMaterial({{
    h2o_vol_pct: 10.0, so3_ppm_vol: 5.0, coldest_wall_temp_c: 65.0, hcl_ppmv: 25.0,
  }}),
  wps_316_20: w.calcWeldingWpsCard({{
    tube_material: "316L", sheet_or_shell_material: "20#", tube_od_mm: 25.0, tube_count: 80, tube_wall_mm: 2.0,
  }}),
  cnc_nd: w.generateCncDrillingGcode({{
    holes: [{{ x: -50.0, y: -50.0, d: 20.0 }}, {{ x: 50.0, y: 50.0, d: 20.0 }}],
    plate_thickness_mm: 28.0, material: "09CrCuSb",
  }}),
  pt_316l: w.generatePressureTestRecord({{
    equipment_name: "HX-SS", design_pressure_mpa: 0.08, test_mode: "hydrostatic", tube_material: "316L", shell_material: "304",
  }}),
}};
console.log(JSON.stringify({{ props, solvers }}));
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    js_out = json.loads(proc.stdout)
    _assert_close(py_props, js_out["props"], "materials_5_props")
    _assert_close(py_solvers, js_out["solvers"], "materials_5_solvers")


def test_m1_11col_calibrator_and_17_benchmarks_parity():
    """验证 Python 与 Node ESM 在 11 列标定引擎与 17 个独立基准上实现 <= 1e-6 全键与数值对齐。"""
    from open_hx.benchmarks import run_literature_benchmarks
    from open_hx.thermo import compare_experimental_data, parse_calibration_csv

    csv_text = "\n".join([
        "case_id,equipment_type,primary_flow_m3_h,secondary_flow_m3_h,t_hot_in_c,t_hot_out_c,t_cold_in_c,t_cold_out_c,measured_duty_kw,measured_dp_kpa,measured_mass_kg",
        "PAR-AEL,ael,45.0,45.0,85.0,,25.0,55.0,,18.5,3050.0",
        "PAR-SP,spiral,30.0,30.0,80.0,,20.0,48.0,,16.2,805.0",
        "PAR-PH,preheater,14000.0,11000.0,180.0,,25.0,115.0,,0.75,2450.0",
    ])
    recs = parse_calibration_csv(csv_text)
    base_spec = {"u_clean_w_m2k": 1200.0, "area_m2": 80.0, "theoretical_mass_kg": 3047.5}
    py_comp = compare_experimental_data(base_spec, recs, strict_5alloy=True)
    py_bench = run_literature_benchmarks()

    script = f"""
import * as k from {json.dumps(JS_KERNEL_URL)};
const recs = k.parseCalibrationCsv({json.dumps(csv_text)});
const comp = k.compareExperimentalData({json.dumps(base_spec)}, recs, true);
const bench = k.runLiteratureBenchmarks();
console.log(JSON.stringify({{ recs, comp, bench }}));
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    js = json.loads(proc.stdout)
    _assert_close(recs, js["recs"], "parse_calibration_csv")
    _assert_close(py_comp, js["comp"], "compare_experimental_data_11col")
    _assert_close(py_bench, js["bench"], "run_literature_benchmarks_17")

