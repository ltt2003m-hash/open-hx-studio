"""Authoritative unit tests & Python-vs-JS cross-language parity tests for the 5 mechanical solvers and 12-type process selector."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from open_hx import (
    HX_CATALOG_12,
    calc_external_pressure_buckling,
    calc_flange_bolt_gasket_waters,
    calc_nozzle_reinforcement,
    calc_saddle_zick_stress,
    calc_tubesheet_stress_uhx,
    format_mechanical_calc_report,
    recommend_heat_exchangers,
)

ROOT = Path(__file__).resolve().parent.parent


def test_five_mechanical_solvers_engineering_sanity():
    # 1. External pressure / full vacuum buckling: 616x8 mm L=3000 should pass vacuum, thin 616x3 mm should fail
    ext_ok = calc_external_pressure_buckling(616.0, 8.0, 3000.0, 0.1013, 150.0, "304", 1.5)
    assert ext_ok["passed"] is True and ext_ok["full_vacuum_ok"] is True
    ext_fail = calc_external_pressure_buckling(1200.0, 4.0, 4000.0, 0.1013, 150.0, "304", 1.0)
    assert ext_fail["passed"] is False and ext_fail["stiffener_rings_recommended"] >= 1

    # 2. Nozzle equal-area reinforcement: small DN50 self-reinforces, large DN300 on thin high-P shell requires pad
    noz_small = calc_nozzle_reinforcement(600.0, 10.0, 57.0, 4.5, 0.6, 150.0, "304", "304")
    assert noz_small["self_reinforced_pass"] is True
    noz_large = calc_nozzle_reinforcement(800.0, 8.0, 325.0, 8.0, 1.6, 150.0, "304", "304")
    assert noz_large["self_reinforced_pass"] is False and noz_large["recommended_pad_od_mm"] > 325.0 and noz_large["recommended_pad_thk_mm"] >= 6.0

    # 3. Fixed tubesheet UHX: large 130 C shell-tube delta-T without bellows triggers REQUIRE_EXPANSION_JOINT; adding bellows passes
    ts_hot = calc_tubesheet_stress_uhx(600.0, 8.0, 25.0, 2.0, 32.0, 236, 3000.0, 32.0, 1.0, 185.0, 55.0, "316L", "304", "304", 650.0, False)
    assert ts_hot["recommend_expansion_joint"] is True
    ts_bellows = calc_tubesheet_stress_uhx(600.0, 8.0, 25.0, 2.0, 32.0, 236, 3000.0, 32.0, 1.0, 185.0, 55.0, "316L", "304", "304", 650.0, True)
    assert ts_bellows["passed"] is True and ts_bellows["sigma_tube_mpa"] < ts_hot["sigma_tube_mpa"]

    # 4. Bolted flange Waters: HG/T 20610 DN100 PN16 8xM16 spiral-wound sealing ring (142/118 mm) passes & computes torque
    fl_ok = calc_flange_bolt_gasket_waters(1.6, 142.0, 118.0, 8, 16, "spiral_wound_ss_graphite")
    assert fl_ok["passed"] is True and 30.0 <= fl_ok["target_bolt_torque_nm"] <= 350.0

    # 5. Horizontal twin-saddle Zick: standard 4200 kg vessel on 8 mm shell passes; 45000 kg on 5 mm shell flags wear plate
    sad_ok = calc_saddle_zick_stress(616.0, 8.0, 3000.0, 600.0, 4200.0, 150.0, "304")
    assert sad_ok["passed"] is True
    sad_heavy = calc_saddle_zick_stress(1200.0, 5.0, 5000.0, 1200.0, 45000.0, 150.0, "304")
    assert sad_heavy["wear_plate_recommended"] is True

    rep = format_mechanical_calc_report(ext_ok, noz_small, ts_bellows, fl_ok, sad_ok, "AEL-600")
    assert "EXTERNAL PRESSURE & VACUUM BUCKLING" in rep and "HORIZONTAL TWIN-SADDLE LOCAL STRESS" in rep


def test_12_type_process_recommender_domain_routing():
    assert len(HX_CATALOG_12) == 12

    # High-temp acid flue gas to air (<0.1 MPa) -> preheater should be top 1
    r_acid = recommend_heat_exchangers(
        hot_fluid="flue_gas", cold_fluid="air", t_hot_in_c=240, t_hot_out_c=145,
        t_cold_in_c=25, t_cold_out_c=120, duty_kw=400, design_pressure_mpa=0.05, corrosive_acid=True,
    )
    assert r_acid["top3"][0]["id"] == "preheater"

    # Viscous fouling slurry liquid-liquid with temperature cross -> spiral should be top 1
    r_slurry = recommend_heat_exchangers(
        hot_fluid="viscous_slurry", cold_fluid="water", t_hot_in_c=110, t_hot_out_c=50,
        t_cold_in_c=25, t_cold_out_c=75, duty_kw=300, design_pressure_mpa=0.8, fouling_level="heavy", need_mech_clean=True,
    )
    assert r_slurry["top3"][0]["id"] == "spiral"

    # High-pressure 8 MPa large-dT liquid-liquid -> BEU or double_pipe on top (PHE/AEL ineligible)
    r_hp = recommend_heat_exchangers(
        hot_fluid="thermal_oil", cold_fluid="water", t_hot_in_c=260, t_hot_out_c=120,
        t_cold_in_c=30, t_cold_out_c=90, duty_kw=800, design_pressure_mpa=8.0,
    )
    assert r_hp["top3"][0]["id"] in ("beu", "double_pipe")
    phe_entry = next(x for x in r_hp["all_12"] if x["id"] == "phe")
    assert phe_entry["eligible"] is False


def test_python_vs_js_mechanical_parity():
    py_out = {
        "ext": calc_external_pressure_buckling(616.0, 8.0, 3000.0, 0.1013, 150.0, "304", 1.5),
        "noz": calc_nozzle_reinforcement(800.0, 8.0, 325.0, 8.0, 1.6, 150.0, "304", "304"),
        "ts": calc_tubesheet_stress_uhx(600.0, 8.0, 25.0, 2.0, 32.0, 236, 3000.0, 32.0, 1.0, 185.0, 55.0, "316L", "304", "304", 650.0, False),
        "fl": calc_flange_bolt_gasket_waters(1.6, 158.0, 114.0, 8, 16, "spiral_wound_ss_graphite"),
        "sad": calc_saddle_zick_stress(616.0, 8.0, 3000.0, 600.0, 4200.0, 150.0, "304"),
        "rec": recommend_heat_exchangers("flue_gas", "air", 240, 145, 25, 120, 400, 0.05, "moderate", True),
    }
    js_url = (ROOT / "web" / "js" / "mechanical_design.mjs").resolve().as_uri()
    script = f"""
import * as M from "{js_url}";
const out = {{
  ext: M.calcExternalPressureBuckling({{shell_od_mm:616,shell_thickness_mm:8,unsupported_length_mm:3000,external_pressure_mpa:0.1013,design_temp_c:150,material:'304',corrosion_allowance_mm:1.5}}),
  noz: M.calcNozzleReinforcement({{shell_id_mm:800,shell_thickness_mm:8,nozzle_od_mm:325,nozzle_thickness_mm:8,design_pressure_mpa:1.6,design_temp_c:150,shell_material:'304',nozzle_material:'304'}}),
  ts: M.calcTubesheetStressUhx({{shell_id_mm:600,shell_thickness_mm:8,tube_od_mm:25,tube_wall_mm:2,tube_pitch_mm:32,tube_count:236,tube_length_mm:3000,tubesheet_thickness_mm:32,design_pressure_mpa:1.0,t_tube_mean_c:185,t_shell_mean_c:55,tube_material:'316L',shell_material:'304',tubesheet_material:'304',unsupported_span_mm:650,has_expansion_joint:false}}),
  fl: M.calcFlangeBoltGasketWaters({{design_pressure_mpa:1.6,gasket_od_mm:158,gasket_id_mm:114,bolt_count:8,bolt_nom_dia_mm:16,gasket_type:'spiral_wound_ss_graphite'}}),
  sad: M.calcSaddleZickStress({{shell_od_mm:616,shell_thickness_mm:8,shell_tangent_length_mm:3000,saddle_offset_a_mm:600,flooded_mass_kg:4200,design_temp_c:150,shell_material:'304'}}),
  rec: M.recommendHeatExchangers({{hot_fluid:'flue_gas',cold_fluid:'air',t_hot_in_c:240,t_hot_out_c:145,t_cold_in_c:25,t_cold_out_c:120,duty_kw:400,design_pressure_mpa:0.05,fouling_level:'moderate',corrosive_acid:true}}),
}};
console.log(JSON.stringify(out));
"""
    res = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    js_out = json.loads(res.stdout)

    for k, field in [
        ("ext", "allowable_ext_pressure_mpa"),
        ("noz", "a_req_mm2"),
        ("noz", "recommended_pad_thk_mm"),
        ("ts", "t_ts_req_mm"),
        ("ts", "sigma_tube_mpa"),
        ("fl", "target_bolt_torque_nm"),
        ("sad", "sigma4_horn_mpa"),
    ]:
        assert abs(py_out[k][field] - js_out[k][field]) <= 1e-3, f"Parity mismatch {k}.{field}: {py_out[k][field]} vs {js_out[k][field]}"
    assert py_out["rec"]["top3"][0]["id"] == js_out["rec"]["top3"][0]["id"] == "preheater"
