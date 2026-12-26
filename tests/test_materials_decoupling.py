"""Comprehensive tests for 13-material industrial library, T-dependent k(T)/E(T)/alpha(T)/S(T), corrosion boundaries, and Strict 5-Alloy Shop Mode."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from open_hx import (
    SHOP_5ALLOY_KEYS,
    SSOT_5ALLOY_KEYS,
    audit_competing_quotes,
    calc_thin_wall_precheck,
    calc_tube_vibration_tema,
    calc_tubeside_gnielinski,
    calc_welding_wps_card,
    check_material_corrosion_compatibility,
    compute_bare_core_weight,
    generate_cnc_drilling_gcode,
    generate_pressure_test_record,
    get_material_props_at_temp,
    get_material_spec,
    handle_jsonrpc_message,
    list_materials,
    load_materials_matrix,
    rate_finned_coil,
    resolve_material_key,
    select_corrosion_material,
)
from open_hx.cli import main as cli_main

ROOT = Path(__file__).resolve().parent.parent


def test_5_materials_schema_aliases_and_backward_compat():
    # Backward compatibility: materials_5std.json stays intact on disk
    legacy_path = ROOT / "src" / "open_hx" / "data" / "materials_5std.json"
    assert legacy_path.is_file()
    legacy_raw = json.loads(legacy_path.read_text(encoding="utf-8"))
    assert [m["key"] for m in legacy_raw["materials"]] == list(SHOP_5ALLOY_KEYS)

    all_mats = list_materials(strict_5alloy_mode=False)
    assert len(all_mats) == 5
    assert tuple(m["key"] for m in all_mats) == SSOT_5ALLOY_KEYS

    shop_mats = list_materials(strict_5alloy_mode=True)
    assert len(shop_mats) == 5
    assert tuple(m["key"] for m in shop_mats) == SHOP_5ALLOY_KEYS

    # Alias resolution across the 5 SSOT designations
    alias_expectations = {
        "TP2": "Copper",
        "C12200": "Copper",
        "紫铜": "Copper",
        "SUS304": "304",
        "S30400": "304",
        "S31603": "316L",
        "SA-106B": "20#",
        "ND钢": "09CrCuSb",
    }
    for alias, expected in alias_expectations.items():
        assert resolve_material_key(alias) == expected
        spec = get_material_spec(alias)
        assert spec["key"] == expected
        assert len(spec["standards"]) >= 2

    # Non-whitelist materials are rejected in both modes
    for bad in ("Al1060", "Aluminum", "铝翅片", "TA2", "2205", "Hastelloy C-276", "Inconel 625", "CuNi 90/10", "20G"):
        with pytest.raises(ValueError, match="Unsupported"):
            resolve_material_key(bad, strict_5alloy_mode=False)
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            resolve_material_key(bad, strict_5alloy_mode=True)

    # JS materials_data.mjs matches Python 5-material SSOT list 1:1
    js_out = subprocess.check_output(
        [
            "node",
            "--input-type=module",
            "-e",
            "import * as m from './web/js/materials_data.mjs'; console.log(JSON.stringify(m.INDUSTRIAL_MATERIALS.map(x => x.key)));",
        ],
        cwd=str(ROOT),
        text=True,
        encoding="utf-8",
    )
    assert tuple(json.loads(js_out)) == SSOT_5ALLOY_KEYS


def test_temperature_dependent_k_e_alpha_s_and_physics_linkage():
    # Verify T-dependent trends for representative SSOT alloys
    p316_20 = get_material_props_at_temp("316L", 20.0)
    p316_450 = get_material_props_at_temp("316L", 450.0)
    assert p316_450["k_w_mk"] > p316_20["k_w_mk"]
    assert p316_450["e_gpa"] < p316_20["e_gpa"]
    assert p316_450["alpha_1e6_k"] > p316_20["alpha_1e6_k"]
    assert p316_450["allowable_stress_mpa"] < p316_20["allowable_stress_mpa"]

    # Exceeding T_max without clamp_temp=True raises ValueError
    with pytest.raises(ValueError, match="exceeds allowable range"):
        get_material_props_at_temp("Copper", 260.0, clamp_temp=False)

    # FIV uses E(T) and alpha(T): higher design_temp_c lowers natural frequency and increases expansion
    vib_cold = calc_tube_vibration_tema(
        tube_od_mm=25.0, tube_wall_mm=2.0, tube_pitch_mm=32.0, unsupported_span_mm=800.0,
        crossflow_velocity_m_s=1.0, shell_fluid_rho_kg_m3=990.0, tube_material="304", design_temp_c=20.0,
    )
    vib_hot = calc_tube_vibration_tema(
        tube_od_mm=25.0, tube_wall_mm=2.0, tube_pitch_mm=32.0, unsupported_span_mm=800.0,
        crossflow_velocity_m_s=1.0, shell_fluid_rho_kg_m3=990.0, tube_material="304", design_temp_c=250.0,
    )
    assert vib_hot["youngs_modulus_gpa"] < vib_cold["youngs_modulus_gpa"]
    assert vib_hot["natural_frequency_hz"] < vib_cold["natural_frequency_hz"]
    assert vib_hot["thermal_expansion_mm"] > vib_cold["thermal_expansion_mm"] == 0.0

    # Fin efficiency & weight audit reflect Copper vs Stainless
    coil_cu = rate_finned_coil(fin_material="Copper", tube_material="Copper")
    coil_ss = rate_finned_coil(fin_material="304", tube_material="304")
    assert coil_cu["k_fin_w_mk"] > 350.0
    assert coil_cu["fin_efficiency_pct"] > coil_ss["fin_efficiency_pct"]
    assert coil_cu["tube_thermal_expansion_mm"] > 0.0

    wt_nd = compute_bare_core_weight(
        finned_length_mm=1500.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="09CrCuSb", fin_od_mm=43.0,
        fin_pitch_mm=3.2, fin_material="09CrCuSb",
    )
    wt_cu_ss = compute_bare_core_weight(
        finned_length_mm=1500.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="304", fin_od_mm=43.0,
        fin_pitch_mm=3.2, fin_material="Copper",
    )
    assert wt_nd["bare_core_mass_kg"] < wt_cu_ss["bare_core_mass_kg"]

    # Tube velocity limits: Copper flags >1.8 m/s erosion, while 316L permits up to 3.5 m/s
    cu_fast = calc_tubeside_gnielinski(
        finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="Copper", liquid_flow_m3_h=22.0, circuits=8,
    )
    assert cu_fast["velocity_limits_m_s"] == [0.6, 1.8]
    assert any("EROSION-CORROSION" in a for a in cu_fast["alerts"])

    ss_fast = calc_tubeside_gnielinski(
        finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="316L", liquid_flow_m3_h=22.0, circuits=8,
    )
    assert ss_fast["velocity_limits_m_s"] == [0.8, 3.5]
    assert not any("EROSION-CORROSION" in a for a in ss_fast["alerts"])

    # Thin-wall precheck for 316L at 450 C succeeds, while 600 C is blocked
    p_316 = calc_thin_wall_precheck(
        standard="ASME_VIII_DIV1", material="316L", design_pressure_mpa=1.2,
        design_temp_c=450.0, shell_id_mm=600.0, shell_thickness_mm=10.0,
    )
    assert p_316["overall_pass"] is True and p_316["allowable_stress_mpa"] > 80.0
    with pytest.raises(ValueError, match="exceeds allowable range"):
        calc_thin_wall_precheck(
            standard="ASME_VIII_DIV1", material="316L", design_pressure_mpa=1.5,
            design_temp_c=600.0, shell_id_mm=600.0, shell_thickness_mm=10.0,
        )


def test_corrosion_boundaries_and_selection_rules():
    # Cold-end flue-gas H2SO4 dew point prioritizes 09CrCuSb
    nd = select_corrosion_material(h2o_vol_pct=8.0, so3_ppm_vol=10.0, coldest_wall_temp_c=120.0)
    assert "09CrCuSb" in nd["recommended_material"]

    # Seawater / high chloride / fluoride flag 5-alloy envelope exceedance cleanly with SUS316L baseline
    sw = select_corrosion_material(
        h2o_vol_pct=3.0, so3_ppm_vol=0.0, coldest_wall_temp_c=35.0, chloride_ppm=19000.0, seawater_service=True
    )
    assert sw["recommended_material"] == "SUS316L" and sw["risk_zone"] == "SEAWATER_EXCEEDS_5ALLOY_LIMIT"

    sw_hf = select_corrosion_material(
        h2o_vol_pct=3.0, so3_ppm_vol=0.0, coldest_wall_temp_c=35.0, chloride_ppm=19000.0,
        seawater_service=False, fluoride_present=True,
    )
    assert sw_hf["recommended_material"] == "SUS316L"

    # Condensing HCl always triggers PREHEAT_REQUIRED_HCL_VETO inside the 5-alloy SSOT envelope
    hcl_default = select_corrosion_material(
        h2o_vol_pct=10.0, so3_ppm_vol=5.0, coldest_wall_temp_c=50.0, hcl_ppmv=25.0, strict_5alloy_mode=False
    )
    assert hcl_default["recommended_material"] == "PREHEAT_REQUIRED_HCL_VETO"
    hcl_5 = select_corrosion_material(
        h2o_vol_pct=10.0, so3_ppm_vol=5.0, coldest_wall_temp_c=50.0, hcl_ppmv=25.0, strict_5alloy_mode=True
    )
    assert hcl_5["recommended_material"] == "PREHEAT_REQUIRED_HCL_VETO"

    # Compatibility checker catches ammonia on Copper and chlorides on 304 vs 316L
    assert check_material_corrosion_compatibility("Copper", ammonia_present=True)["compatible"] is False
    assert check_material_corrosion_compatibility("304", temp_c=80.0, chloride_ppm=100.0)["compatible"] is False
    assert check_material_corrosion_compatibility("316L", temp_c=80.0, chloride_ppm=100.0)["compatible"] is True
    assert check_material_corrosion_compatibility("09CrCuSb", condensing_h2so4=True)["compatible"] is True


def test_cli_and_mcp_materials_and_strict_5alloy_switch(tmp_path: Path, capsys):
    # CLI `materials` in default vs --strict-5alloy
    mat_json = tmp_path / "mats5.json"
    assert cli_main(["materials", "--temp", "150", "--out", str(mat_json)]) == 0
    d5 = json.loads(mat_json.read_text(encoding="utf-8"))
    assert d5["count"] == 5 and d5["strict_5alloy_mode"] is False

    mat5_md = tmp_path / "mats5.md"
    assert cli_main(["materials", "--strict-5alloy", "--format", "md", "--out", str(mat5_md)]) == 0
    md_txt = mat5_md.read_text(encoding="utf-8")
    assert "Strict 5-Alloy Shop Mode" in md_txt
    assert "09CrCuSb" in md_txt

    # CLI subcommands enforce 5-alloy SSOT whitelist in both default and --strict-5alloy modes
    assert cli_main(["weight", "--tube-mat", "Copper", "--fin-mat", "304"]) == 0
    assert cli_main(["weight", "--tube-mat", "TA2", "--fin-mat", "Al1100"]) == 2
    assert cli_main(["weight", "--tube-mat", "TA2", "--fin-mat", "Al1100", "--strict-5alloy"]) == 2
    assert cli_main(["wps", "--tube-mat", "316L", "--shell-mat", "20#"]) == 0
    assert cli_main(["wps", "--tube-mat", "Inconel 625", "--shell-mat", "316L", "--strict-5alloy"]) == 2
    assert cli_main(["pressure-check", "--material", "09CrCuSb", "--pressure", "0.08", "--shell-id", "600", "--shell-thk", "8"]) == 0
    assert cli_main(["pressure-check", "--material", "2205", "--pressure", "0.08", "--shell-id", "600", "--shell-thk", "8", "--strict-5alloy"]) == 2
    assert cli_main(["pressure-test", "--pressure", "0.08", "--tube-mat", "304"]) == 0
    assert cli_main(["pressure-test", "--pressure", "0.08", "--tube-mat", "2205", "--strict-5alloy"]) == 2
    capsys.readouterr()

    # audit_competing_quotes forwards strict_5alloy_mode
    spec_ok = dict(
        finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="304", fin_od_mm=43.0, fin_pitch_mm=3.2, fin_material="Copper",
    )
    assert audit_competing_quotes(spec_ok, spec_ok)["verdict"] == "SPEC_PARITY_OK"
    spec_bad = {**spec_ok, "tube_material": "Bronze-C95400"}
    with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
        audit_competing_quotes(spec_bad, spec_ok, strict_5alloy_mode=True)

    # MCP list_industrial_materials + strict_5alloy_mode tool enforcement
    m_resp = handle_jsonrpc_message({
        "jsonrpc": "2.0",
        "id": 77,
        "method": "tools/call",
        "params": {"name": "list_industrial_materials", "arguments": {"temp_c": 200.0}},
    })
    assert m_resp is not None and m_resp["result"]["isError"] is False
    m_payload = json.loads(m_resp["result"]["content"][0]["text"])
    assert m_payload["count"] == 5

    m_strict = handle_jsonrpc_message({
        "jsonrpc": "2.0",
        "id": 78,
        "method": "tools/call",
        "params": {"name": "list_industrial_materials", "arguments": {"strict_5alloy_mode": True}},
    })
    assert json.loads(m_strict["result"]["content"][0]["text"])["count"] == 5

    # Workshop tools across 5-alloy SSOT
    assert calc_welding_wps_card("316L", "20#", 25.0, 40)["filler_metal"] == "ER309L"
    assert generate_cnc_drilling_gcode([{"x": 0.0, "y": 0.0, "d": 20.0}], 20.0, material="09CrCuSb")["material"] == "09CrCuSb"
    assert "Cl- <= 25 mg/L" in generate_pressure_test_record("HX-SS", 0.08, tube_material="316L", shell_material="304")["record_text"]
