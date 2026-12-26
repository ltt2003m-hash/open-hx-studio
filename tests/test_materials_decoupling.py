"""Comprehensive tests for 13-material industrial library, T-dependent k(T)/E(T)/alpha(T)/S(T), corrosion boundaries, and Strict 5-Alloy Shop Mode."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from open_hx import (
    INDUSTRIAL_13_KEYS,
    SHOP_5ALLOY_KEYS,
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


def test_13_materials_schema_aliases_and_backward_compat():
    # Backward compatibility: materials_5std.json stays intact on disk
    legacy_path = ROOT / "src" / "open_hx" / "data" / "materials_5std.json"
    assert legacy_path.is_file()
    legacy_raw = json.loads(legacy_path.read_text(encoding="utf-8"))
    assert [m["key"] for m in legacy_raw["materials"]] == list(SHOP_5ALLOY_KEYS)

    all_mats = list_materials(strict_5alloy_mode=False)
    assert len(all_mats) == 13
    assert tuple(m["key"] for m in all_mats) == INDUSTRIAL_13_KEYS

    shop_mats = list_materials(strict_5alloy_mode=True)
    assert len(shop_mats) == 5
    assert tuple(m["key"] for m in shop_mats) == SHOP_5ALLOY_KEYS

    # Alias resolution across international designations
    alias_expectations = {
        "TP2": "Copper",
        "C12200": "Copper",
        "紫铜": "Copper",
        "SUS304": "304",
        "S30400": "304",
        "S31603": "316L",
        "SA-106B": "20#",
        "ND钢": "09CrCuSb",
        "1060": "Al1060",
        "铝翅片": "Al1060",
        "Aluminum": "Al1100",
        "1100": "Al1100",
        "AA3003": "Al3003",
        "Gr.2": "TA2",
        "UNS R50400": "TA2",
        "S32205": "2205",
        "C-276": "Hastelloy C-276",
        "N10276": "Hastelloy C-276",
        "Alloy 625": "Inconel 625",
        "UNS N06625": "Inconel 625",
        "C70600": "CuNi 90/10",
        "BFe10-1-1": "CuNi 90/10",
    }
    for alias, expected in alias_expectations.items():
        assert resolve_material_key(alias) == expected
        spec = get_material_spec(alias)
        assert spec["key"] == expected
        assert len(spec["standards"]) >= 2

    # JS materials_data.mjs matches Python 13-material list 1:1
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
    assert tuple(json.loads(js_out)) == INDUSTRIAL_13_KEYS


def test_temperature_dependent_k_e_alpha_s_and_physics_linkage():
    # Verify T-dependent trends for representative alloys
    p625_20 = get_material_props_at_temp("Inconel 625", 20.0)
    p625_600 = get_material_props_at_temp("Inconel 625", 600.0)
    assert p625_600["k_w_mk"] > p625_20["k_w_mk"]
    assert p625_600["e_gpa"] < p625_20["e_gpa"]
    assert p625_600["alpha_1e6_k"] > p625_20["alpha_1e6_k"]
    assert p625_600["allowable_stress_mpa"] < p625_20["allowable_stress_mpa"]

    # Exceeding T_max without clamp_temp=True raises ValueError
    with pytest.raises(ValueError, match="exceeds allowable range"):
        get_material_props_at_temp("Al1060", 180.0, clamp_temp=False)

    # FIV uses E(T) and alpha(T): higher design_temp_c lowers natural frequency and increases expansion
    vib_cold = calc_tube_vibration_tema(
        tube_od_mm=25.0, tube_wall_mm=2.0, tube_pitch_mm=32.0, unsupported_span_mm=800.0,
        crossflow_velocity_m_s=1.0, shell_fluid_rho_kg_m3=990.0, tube_material="TA2", design_temp_c=20.0,
    )
    vib_hot = calc_tube_vibration_tema(
        tube_od_mm=25.0, tube_wall_mm=2.0, tube_pitch_mm=32.0, unsupported_span_mm=800.0,
        crossflow_velocity_m_s=1.0, shell_fluid_rho_kg_m3=990.0, tube_material="TA2", design_temp_c=250.0,
    )
    assert vib_hot["youngs_modulus_gpa"] < vib_cold["youngs_modulus_gpa"]
    assert vib_hot["natural_frequency_hz"] < vib_cold["natural_frequency_hz"]
    assert vib_hot["thermal_expansion_mm"] > vib_cold["thermal_expansion_mm"] == 0.0

    # Fin efficiency & weight audit reflect Al1060 vs Copper vs Stainless
    coil_al = rate_finned_coil(fin_material="Al1060", tube_material="Copper")
    coil_ss = rate_finned_coil(fin_material="304", tube_material="304")
    assert coil_al["k_fin_w_mk"] > 220.0
    assert coil_al["fin_efficiency_pct"] > coil_ss["fin_efficiency_pct"]
    assert coil_al["tube_thermal_expansion_mm"] > 0.0

    wt_ti_al = compute_bare_core_weight(
        finned_length_mm=1500.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="TA2", fin_od_mm=43.0,
        fin_pitch_mm=3.2, fin_material="Al1100",
    )
    wt_cu_ss = compute_bare_core_weight(
        finned_length_mm=1500.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="304", fin_od_mm=43.0,
        fin_pitch_mm=3.2, fin_material="Copper",
    )
    assert wt_ti_al["bare_core_mass_kg"] < wt_cu_ss["bare_core_mass_kg"]

    # Tube velocity limits: CuNi 90/10 flags >2.5 m/s erosion, while TA2 permits 4.0 m/s
    cuni_fast = calc_tubeside_gnielinski(
        finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="CuNi 90/10", liquid_flow_m3_h=30.0, circuits=8,
    )
    assert cuni_fast["velocity_limits_m_s"] == [0.8, 2.5]
    assert any("EROSION-CORROSION" in a for a in cuni_fast["alerts"])

    ta2_fast = calc_tubeside_gnielinski(
        finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="TA2", liquid_flow_m3_h=30.0, circuits=8,
    )
    assert ta2_fast["velocity_limits_m_s"] == [1.0, 6.0]
    assert not any("EROSION-CORROSION" in a for a in ta2_fast["alerts"])

    # Thin-wall precheck for Inconel 625 at 600 C succeeds, while 316L at 600 C is blocked
    p_625 = calc_thin_wall_precheck(
        standard="ASME_VIII_DIV1", material="Inconel 625", design_pressure_mpa=1.5,
        design_temp_c=600.0, shell_id_mm=600.0, shell_thickness_mm=10.0,
    )
    assert p_625["overall_pass"] is True and p_625["allowable_stress_mpa"] > 200.0
    with pytest.raises(ValueError, match="exceeds allowable range"):
        calc_thin_wall_precheck(
            standard="ASME_VIII_DIV1", material="316L", design_pressure_mpa=1.5,
            design_temp_c=600.0, shell_id_mm=600.0, shell_thickness_mm=10.0,
        )


def test_corrosion_boundaries_and_selection_rules():
    # Cold-end flue-gas H2SO4 dew point still prioritizes 09CrCuSb for backward compatibility
    nd = select_corrosion_material(h2o_vol_pct=8.0, so3_ppm_vol=10.0, coldest_wall_temp_c=120.0)
    assert "09CrCuSb" in nd["recommended_material"]

    # Seawater -> TA2 / CuNi 90/10; with ammonia -> TA2 only; with fluoride -> Inconel 625 / Hastelloy C-276
    sw = select_corrosion_material(
        h2o_vol_pct=3.0, so3_ppm_vol=0.0, coldest_wall_temp_c=35.0, chloride_ppm=19000.0, seawater_service=True
    )
    assert "TA2" in sw["recommended_material"] and "CuNi 90/10" in sw["recommended_material"]

    sw_nh3 = select_corrosion_material(
        h2o_vol_pct=3.0, so3_ppm_vol=0.0, coldest_wall_temp_c=35.0, chloride_ppm=19000.0,
        seawater_service=True, ammonia_present=True,
    )
    assert sw_nh3["recommended_material"] == "TA2 (Titanium Gr.2)"

    sw_hf = select_corrosion_material(
        h2o_vol_pct=3.0, so3_ppm_vol=0.0, coldest_wall_temp_c=35.0, chloride_ppm=19000.0,
        seawater_service=True, fluoride_present=True,
    )
    assert "Inconel 625" in sw_hf["recommended_material"]

    # Condensing HCl: Hastelloy C-276 in 13-material mode vs PREHEAT_REQUIRED_HCL_VETO in Strict 5-Alloy Shop Mode
    hcl_13 = select_corrosion_material(
        h2o_vol_pct=10.0, so3_ppm_vol=5.0, coldest_wall_temp_c=50.0, hcl_ppmv=25.0, strict_5alloy_mode=False
    )
    assert "Hastelloy C-276" in hcl_13["recommended_material"]
    hcl_5 = select_corrosion_material(
        h2o_vol_pct=10.0, so3_ppm_vol=5.0, coldest_wall_temp_c=50.0, hcl_ppmv=25.0, strict_5alloy_mode=True
    )
    assert hcl_5["recommended_material"] == "PREHEAT_REQUIRED_HCL_VETO"

    # Compatibility checker catches ammonia on Cu/CuNi and fluoride on TA2
    assert check_material_corrosion_compatibility("Copper", ammonia_present=True)["compatible"] is False
    assert check_material_corrosion_compatibility("TA2", fluoride_present=True)["compatible"] is False
    assert check_material_corrosion_compatibility("TA2", seawater=True, chloride_ppm=20000.0)["compatible"] is True
    assert check_material_corrosion_compatibility("Hastelloy C-276", condensing_hcl=True, fluoride_present=True)["compatible"] is True


def test_cli_and_mcp_materials_and_strict_5alloy_switch(tmp_path: Path, capsys):
    # CLI `materials` in default vs --strict-5alloy
    mat_json = tmp_path / "mats13.json"
    assert cli_main(["materials", "--temp", "150", "--out", str(mat_json)]) == 0
    d13 = json.loads(mat_json.read_text(encoding="utf-8"))
    assert d13["count"] == 13 and d13["strict_5alloy_mode"] is False

    mat5_md = tmp_path / "mats5.md"
    assert cli_main(["materials", "--strict-5alloy", "--format", "md", "--out", str(mat5_md)]) == 0
    md_txt = mat5_md.read_text(encoding="utf-8")
    assert "Strict 5-Alloy Shop Mode" in md_txt
    assert "Al1060" not in md_txt and "09CrCuSb" in md_txt

    # CLI subcommands allow 13 alloys by default and return exit code 2 under --strict-5alloy
    assert cli_main(["weight", "--tube-mat", "TA2", "--fin-mat", "Al1100"]) == 0
    assert cli_main(["weight", "--tube-mat", "TA2", "--fin-mat", "Al1100", "--strict-5alloy"]) == 2
    assert cli_main(["wps", "--tube-mat", "Inconel 625", "--shell-mat", "316L"]) == 0
    assert cli_main(["wps", "--tube-mat", "Inconel 625", "--shell-mat", "316L", "--strict-5alloy"]) == 2
    assert cli_main(["pressure-check", "--material", "2205", "--pressure", "0.08", "--shell-id", "600", "--shell-thk", "8"]) == 0
    assert cli_main(["pressure-check", "--material", "2205", "--pressure", "0.08", "--shell-id", "600", "--shell-thk", "8", "--strict-5alloy"]) == 2
    assert cli_main(["pressure-test", "--pressure", "0.08", "--tube-mat", "2205"]) == 0
    assert cli_main(["pressure-test", "--pressure", "0.08", "--tube-mat", "2205", "--strict-5alloy"]) == 2
    capsys.readouterr()

    # audit_competing_quotes forwards strict_5alloy_mode
    spec_ti = dict(
        finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="TA2", fin_od_mm=43.0, fin_pitch_mm=3.2, fin_material="Al1100",
    )
    assert audit_competing_quotes(spec_ti, spec_ti)["verdict"] == "SPEC_PARITY_OK"
    with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
        audit_competing_quotes(spec_ti, spec_ti, strict_5alloy_mode=True)

    # MCP list_industrial_materials + strict_5alloy_mode tool enforcement
    m_resp = handle_jsonrpc_message({
        "jsonrpc": "2.0",
        "id": 77,
        "method": "tools/call",
        "params": {"name": "list_industrial_materials", "arguments": {"temp_c": 200.0}},
    })
    assert m_resp is not None and m_resp["result"]["isError"] is False
    m_payload = json.loads(m_resp["result"]["content"][0]["text"])
    assert m_payload["count"] == 13

    m_strict = handle_jsonrpc_message({
        "jsonrpc": "2.0",
        "id": 78,
        "method": "tools/call",
        "params": {"name": "list_industrial_materials", "arguments": {"strict_5alloy_mode": True}},
    })
    assert json.loads(m_strict["result"]["content"][0]["text"])["count"] == 5

    # Workshop & vibration tools work in 13-alloy mode and reject in strict_5alloy_mode
    assert calc_welding_wps_card("2205", "2205", 25.0, 40)["filler_metal"] == "ER2209"
    assert generate_cnc_drilling_gcode([{"x": 0.0, "y": 0.0, "d": 20.0}], 20.0, material="Hastelloy C-276")["material"] == "Hastelloy C-276"
    assert "Cl- <= 50 mg/L" in generate_pressure_test_record("HX-2205", 0.08, tube_material="2205", shell_material="2205")["record_text"]
    assert "Cl- <= 25 mg/L" in generate_pressure_test_record("HX-2205-MIX", 0.08, tube_material="2205", shell_material="304")["record_text"]
