"""Comprehensive unit, physics, boundary-fuzz, CAD, CLI, and hygiene tests for OpenHX-Studio."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from open_hx import (
    audit_competing_quotes,
    calc_epsilon_ntu,
    calc_lmtd,
    calc_multi_acid_dew_point,
    calc_tubeside_gnielinski,
    calc_wet_coil_psychrometrics,
    check_flange_collision,
    check_regulatory_scope,
    check_stl_watertight,
    chord_to_pcd_mm,
    compute_bare_core_weight,
    generate_coil_dxf,
    generate_coil_scad,
    generate_coil_stl,
    generate_confirmation_svg,
    generate_flange_dxf,
    generate_flange_stl,
    if97_hfg_kj_kg,
    if97_psat_mpa,
    if97_tsat_c,
    load_flange_records,
    match_flange_caliper,
    rate_finned_coil,
    render_flange_collision_svg,
    select_corrosion_material,
    steam_properties_from_gauge,
    validate_r12_dxf,
)
from open_hx.cli import main as cli_main
from open_hx.units import (
    c_to_f,
    cfm_to_m3h,
    f_to_c,
    fin_pitch_mm_to_fpi,
    fpi_to_fin_pitch_mm,
    kg_to_lb,
    lb_to_kg,
    m3h_to_cfm,
    mpa_gauge_to_psig,
    psig_to_mpa_gauge,
)

ROOT = Path(__file__).resolve().parent.parent


def test_units_roundtrip_and_invalid():
    assert abs(f_to_c(c_to_f(143.6)) - 143.6) < 1e-9
    assert abs(cfm_to_m3h(m3h_to_cfm(15000.0)) - 15000.0) < 1e-9
    assert abs(psig_to_mpa_gauge(mpa_gauge_to_psig(0.3)) - 0.3) < 1e-9
    assert abs(lb_to_kg(kg_to_lb(125.4)) - 125.4) < 1e-9
    assert abs(fin_pitch_mm_to_fpi(fpi_to_fin_pitch_mm(10.0)) - 10.0) < 1e-9
    with pytest.raises(ValueError):
        fpi_to_fin_pitch_mm(0.0)
    with pytest.raises(ValueError):
        fpi_to_fin_pitch_mm(-5.0)
    with pytest.raises(ValueError):
        c_to_f(True)  # type: ignore[arg-type]


def test_iapws_if97_saturation_and_steam():
    p_100 = if97_psat_mpa(100.0)
    assert abs(p_100 - 0.101418) < 0.0005
    t_sat = if97_tsat_c(p_100)
    assert abs(t_sat - 100.0) < 1e-3
    assert abs(if97_hfg_kj_kg(100.0) - 2256.4) < 0.5
    st = steam_properties_from_gauge(0.3)
    assert 143.0 < st["t_sat_c"] < 144.2
    # Vapor density consistency between pressure-based and temperature-based calls
    r_p = rate_finned_coil(tube_fluid="saturated_steam", steam_gauge_mpa=0.3)
    r_t = rate_finned_coil(tube_fluid="saturated_steam", t_tube_in_c=st["t_sat_c"])
    assert abs(r_p["steam_properties"]["rho_vapor_kg_m3"] - r_t["steam_properties"]["rho_vapor_kg_m3"]) < 0.01


def test_lmtd_bowman_continuity_symmetry_and_second_law():
    cf = calc_lmtd(120.0, 60.0, 20.0, 80.0, "counterflow")
    assert abs(cf["lmtd_c"] - 40.0) < 1e-6
    assert cf["bowman_f_factor"] == 1.0

    # Continuity across R = 1.0
    f_l = calc_lmtd(100.0, 52.05, 20.0, 68.0, "crossflow_unmixed")["bowman_f_factor"]
    f_m = calc_lmtd(100.0, 52.00, 20.0, 68.0, "crossflow_unmixed")["bowman_f_factor"]
    f_r = calc_lmtd(100.0, 51.95, 20.0, 68.0, "crossflow_unmixed")["bowman_f_factor"]
    assert abs(f_l - f_m) < 0.002 and abs(f_r - f_m) < 0.002

    # Symmetry F(P, R) == F(R*P, 1/R)
    f_s1 = calc_lmtd(100.0, 20.0, 0.0, 10.0, "crossflow_unmixed")["bowman_f_factor"]
    f_s2 = calc_lmtd(100.0, 90.0, 0.0, 80.0, "crossflow_unmixed")["bowman_f_factor"]
    assert abs(f_s1 - f_s2) < 1e-4

    # Second-law temperature cross and unphysical heating/cooling traps
    with pytest.raises(ValueError, match="Second-Law"):
        calc_lmtd(90.0, 50.0, 20.0, 95.0, "counterflow")
    with pytest.raises(ValueError, match="Unphysical"):
        calc_lmtd(60.0, 120.0, 20.0, 40.0, "crossflow_unmixed")


def test_wet_coil_thermodynamic_second_law_and_supersaturation():
    assert abs(calc_epsilon_ntu(2.0, 0.0, "isothermal_condensing") - (1.0 - math.exp(-2.0))) < 1e-6
    wet = calc_wet_coil_psychrometrics(12000.0, 32.0, 65.0, 14.0, finned_height_mm=800.0, finned_length_mm=1200.0)
    assert wet["is_condensing"] is True
    assert wet["latent_duty_kw"] > 0.0 and wet["condensate_kg_h"] > 0.0
    assert wet["carryover_alert"] is not None

    # Low water flow wet-coil MUST NOT violate Second Law (air must cool, water must stay below air inlet)
    for arr in ("cross_counterflow", "counterflow", "crossflow_unmixed", "parallelflow"):
        res = rate_finned_coil(
            finned_length_mm=1200.0, finned_height_mm=800.0, rows=6, tube_pitch_mm=38.0,
            tube_od_mm=16.0, tube_wall_mm=1.0, tube_material="Copper", fin_od_mm=34.0,
            fin_pitch_mm=2.5, fin_thickness_mm=0.25, fin_material="Aluminum",
            fin_bond_method="plate_collar", airflow_m3_h=10000.0, t_air_in_c=34.0,
            rh_air_in_pct=70.0, tube_fluid="chilled_water", t_tube_in_c=7.0,
            liquid_flow_m3_h=1.0, flow_arrangement=arr,
        )
        assert 7.0 < res["air_outlet_c"] < 34.0
        assert 7.0 < res["tube_outlet_c"] < 34.0
        assert 0.0 <= res["sensible_heat_ratio"] <= 1.0
        if arr == "parallelflow":
            assert res["air_outlet_c"] > res["tube_outlet_c"]
        # LMTD check must succeed with matching flow_arrangement
        calc_lmtd(res["air_inlet_c"], res["air_outlet_c"], res["tube_inlet_c"], res["tube_outlet_c"], arr)

    # High-temp supersaturated moist air must be rejected
    with pytest.raises(ValueError, match="vapor partial pressure"):
        rate_finned_coil(t_air_in_c=110.0, rh_air_in_pct=80.0, steam_gauge_mpa=0.5)


def test_gnielinski_and_boundary_fuzz_validation():
    ts = calc_tubeside_gnielinski(
        finned_length_mm=1500.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=16.0, tube_wall_mm=1.0, tube_material="Copper", liquid_flow_m3_h=24.0, circuits=8,
    )
    assert ts["total_tubes"] == 64
    assert ts["flow_regime"] == "TURBULENT_OPTIMAL"
    assert any("EROSION-CORROSION" in a for a in ts["alerts"])

    # Invalid / NaN / bool / negative / complex-triggering geometry must raise ValueError
    with pytest.raises(ValueError):
        rate_finned_coil(finned_length_mm=0.0)
    with pytest.raises(ValueError):
        rate_finned_coil(rows=0)
    with pytest.raises(ValueError):
        rate_finned_coil(airflow_m3_h=-100.0)
    with pytest.raises(ValueError):
        rate_finned_coil(fin_od_mm=20.0, tube_od_mm=21.3)
    with pytest.raises(ValueError):
        rate_finned_coil(fin_pitch_mm=0.3, fin_thickness_mm=0.35)
    with pytest.raises(ValueError):
        rate_finned_coil(finned_length_mm=float("nan"))
    with pytest.raises(ValueError):
        compute_bare_core_weight(
            finned_length_mm=float("nan"), finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
            tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="304", fin_od_mm=43.0, fin_pitch_mm=3.2,
        )
    with pytest.raises(ValueError):
        compute_bare_core_weight(
            finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
            tube_od_mm=True, tube_wall_mm=0.2, tube_material="304", fin_od_mm=43.0, fin_pitch_mm=3.2,  # type: ignore[arg-type]
        )


def test_acid_dew_point_and_regulatory_scope():
    dp = calc_multi_acid_dew_point(8.0, 10.0, 1.0, hcl_ppmv=20.0)
    assert 130.0 < dp["verhoff_banchero_c"] < 140.0
    assert dp["hcl_dew_point_c"] is not None

    # Sulfur-free stream (so3=0) allowed
    dp0 = calc_multi_acid_dew_point(8.0, 0.0, 1.0, hcl_ppmv=20.0)
    assert dp0["verhoff_banchero_c"] is None and dp0["water_dew_point_c"] > 35.0 and dp0["hcl_dew_point_c"] is not None

    sel = select_corrosion_material(h2o_vol_pct=8.0, so3_ppm_vol=10.0, coldest_wall_temp_c=120.0)
    assert "09CrCuSb" in sel["recommended_material"]

    assert check_regulatory_scope(equipment_type="boiler_economizer", design_pressure_mpa=0.05)["eligible"] is False
    assert check_regulatory_scope(equipment_type="statutory_high_pressure_check", design_pressure_mpa=0.04, market="EU")["eligible"] is False
    assert check_regulatory_scope(equipment_type="finned_air_heater", design_pressure_mpa=0.04, market="EU")["eligible"] is True
    assert check_regulatory_scope(equipment_type="finned_air_heater", design_pressure_mpa=0.08, dn_mm=25, market="EU")["eligible"] is True
    assert check_regulatory_scope(equipment_type="finned_air_heater", design_pressure_mpa=0.08, dn_mm=100, market="EU")["eligible"] is False
    with pytest.raises(ValueError):
        check_regulatory_scope(equipment_type="finned_air_heater", design_pressure_mpa=-0.1, market="EU")


def test_flange_dn15_to_dn600_standards_and_collision():
    records = load_flange_records()
    assert len(records) == 160
    dns = sorted({r["dn_mm"] for r in records})
    assert dns[0] == 15 and dns[-1] == 600 and len(dns) == 19
    assert all("thickness_mm" in r and "bolt_size" in r for r in records)

    # HG/T 20592-2009 DN65 PN16 and EN 1092-1 DN65 PN16 must both be 8 holes
    hg65 = match_flange_caliper(dn_mm=65, standard="HG/T 20592-2009", pressure_class="PN16")[0]
    en65 = match_flange_caliper(dn_mm=65, standard="EN 1092-1", pressure_class="PN16")[0]
    assert hg65["bolt_count"] == 8 and en65["bolt_count"] == 8
    assert check_flange_collision(hg65, en65)["direct_mate"] is True

    # Non-existent filter returns [] instead of silently dropping filter
    assert match_flange_caliper(standard="NONEXISTENT_STD") == []
    assert match_flange_caliper(dn_mm=999) == []

    # Hole-size mismatch caught even when PCD and bolt count match
    jis125 = match_flange_caliper(dn_mm=125, standard="JIS B2220", pressure_class="10K")[0]
    en125 = match_flange_caliper(dn_mm=125, standard="EN 1092-1", pressure_class="PN16")[0]
    coll_hole = check_flange_collision(en125, jis125)
    assert coll_hole["direct_mate"] is False and coll_hole["status"] == "BOLT_HOLE_SIZE_MISMATCH"

    # GOST DN100 OD=215 vs ANSI DN100
    gost_hits = match_flange_caliper(od_mm=215.0, pcd_mm=180.0, bolt_count=8, bolt_hole_mm=18.0)
    assert gost_hits[0]["standard"] == "GOST 33259-2015" and gost_hits[0]["exact_caliper_match"] is True
    assert abs(chord_to_pcd_mm(68.88, 8) - 180.0) < 0.1

    en100 = match_flange_caliper(dn_mm=100, standard="EN 1092-1", pressure_class="PN16")[0]
    ansi100 = match_flange_caliper(dn_mm=100, standard="ANSI", pressure_class="Class 150")[0]
    coll = check_flange_collision(en100, ansi100)
    assert coll["direct_mate"] is False and "INCOMPATIBLE" in coll["status"]
    assert "<svg" in render_flange_collision_svg(en100, ansi100)


def test_weight_6m_cutlist_strict_r12_bolted_stl_and_cli(tmp_path: Path):
    spec_a = dict(
        finned_length_mm=1500.0, finned_height_mm=1000.0, rows=4,
        tube_pitch_mm=50.0, tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="316L",
        fin_od_mm=43.0, fin_pitch_mm=3.2, fin_thickness_mm=0.35, fin_material="316L",
    )
    spec_b = dict(
        finned_length_mm=1500.0, finned_height_mm=1000.0, rows=3,
        tube_pitch_mm=50.0, tube_od_mm=21.3, tube_wall_mm=1.2, tube_material="304",
        fin_od_mm=43.0, fin_pitch_mm=4.2, fin_thickness_mm=0.30, fin_material="Aluminum",
    )
    audit = audit_competing_quotes(spec_a, spec_b)
    assert audit["verdict"] == "HIGH_RISK_SPEC_DOWNGRADE"
    assert audit["quote_a"]["pcs_per_6m_bar"] == 3 and audit["quote_a"]["bars_6m_required"] > 0

    # Long coil > 6000 mm handled cleanly
    long_wt = compute_bare_core_weight(**{**spec_a, "finned_length_mm": 6500.0})
    assert long_wt["exceeds_6m_stock"] is True and long_wt["bars_6m_required"] > long_wt["total_tubes"]

    # Every single flange produces valid R12 DXF (with layer '0') and strictly 2-manifold bolted STL
    for rec in load_flange_records():
        dxf = generate_flange_dxf(rec)
        vd = validate_r12_dxf(dxf)
        assert vd["valid"] is True, f"DXF invalid for {rec['dn']} {rec['standard']}: {vd}"
        stl = generate_flange_stl(rec)
        wt = check_stl_watertight(stl)
        assert wt["watertight"] is True and wt["signed_volume_mm3"] > 0.0, f"STL invalid for {rec['dn']}: {wt}"

    # Strict R12 validator catches missing layer "0"
    coil_dxf = generate_coil_dxf(spec_a)
    assert validate_r12_dxf(coil_dxf)["valid"] is True
    broken_dxf = coil_dxf.replace("0\nLAYER\n2\n0\n70\n0\n62\n7\n6\nCONTINUOUS\n", "")
    assert validate_r12_dxf(broken_dxf)["valid"] is False

    # Strict STL checker catches non-manifold 4-face edge
    bad_stl = "solid bad\n" + (
        "  facet normal 0 0 1\n    outer loop\n      vertex 0 0 0\n      vertex 1 0 0\n      vertex 0 1 0\n    endloop\n  endfacet\n"
        "  facet normal 0 0 -1\n    outer loop\n      vertex 0 0 0\n      vertex 0 1 0\n      vertex 1 0 0\n    endloop\n  endfacet\n"
    ) * 2 + "endsolid bad\n"
    assert check_stl_watertight(bad_stl)["watertight"] is False

    assert check_stl_watertight(generate_coil_stl(spec_a))["watertight"] is True
    assert "flange_thickness" in generate_coil_scad(spec_a)
    assert "2D CONFIRMATION DRAWING" in generate_confirmation_svg(spec_a)

    # CLI subcommands & clean exit code 2 on ValueError
    dxf_out = tmp_path / "coil.dxf"
    fl_stl_out = tmp_path / "flange.stl"
    assert cli_main(["export-coil", "--format", "dxf", "--out", str(dxf_out)]) == 0
    assert validate_r12_dxf(dxf_out.read_text(encoding="utf-8"))["valid"] is True
    assert cli_main(["export-flange", "--dn", "100", "--standard", "GOST", "--format", "stl", "--out", str(fl_stl_out)]) == 0
    assert check_stl_watertight(fl_stl_out.read_text(encoding="utf-8"))["watertight"] is True
    assert cli_main(["collision", "--dn", "100", "--std-a", "EN 1092-1", "--std-b", "ANSI"]) == 0
    assert cli_main(["audit-quotes"]) == 0
    assert cli_main(["rate", "--length", "0"]) == 2


def test_web_assets_manifest_and_public_boundary_hygiene():
    manifest = json.loads((ROOT / "web" / "assets" / "assets_manifest.json").read_text(encoding="utf-8"))
    checked = 0
    for key in ("models", "renders", "anchors", "community", "videos"):
        for item in manifest.get(key, []):
            for field in ("path", "poster", "vtt", "srt"):
                if item.get(field):
                    p = ROOT / "web" / item[field].lstrip("./")
                    assert p.exists(), f"Missing manifest asset: {p}"
                    checked += 1
    if manifest.get("demo_webm"):
        assert (ROOT / "web" / manifest["demo_webm"].lstrip("./")).exists()
        checked += 1
    assert checked >= 90

    # Ensure zero leaked internal marketing/directory markers in public web files
    for rel in ("web/index.html", "web/app.js", "web/telemetry.html", "web/data/telemetry_snapshot.json", "web/assets/data/colab_1800cu_repro.json"):
        txt = (ROOT / rel).read_text(encoding="utf-8")
        assert "github_10k_launch" not in txt, f"Internal campaign marker leaked in {rel}"
        assert "frontier_acquisition_engine" not in txt, f"Internal local path leaked in {rel}"
