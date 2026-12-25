"""Core unit tests for OpenHX-Studio Python engineering kernel."""

from __future__ import annotations

import json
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


def test_units_roundtrip():
    assert abs(f_to_c(c_to_f(143.6)) - 143.6) < 1e-9
    assert abs(cfm_to_m3h(m3h_to_cfm(15000.0)) - 15000.0) < 1e-9
    assert abs(psig_to_mpa_gauge(mpa_gauge_to_psig(0.3)) - 0.3) < 1e-9
    assert abs(lb_to_kg(kg_to_lb(125.4)) - 125.4) < 1e-9
    assert abs(fin_pitch_mm_to_fpi(fpi_to_fin_pitch_mm(10.0)) - 10.0) < 1e-9


def test_iapws_if97_saturation_and_steam():
    p_100 = if97_psat_mpa(100.0)
    assert abs(p_100 - 0.101418) < 0.0005
    t_sat = if97_tsat_c(p_100)
    assert abs(t_sat - 100.0) < 1e-3
    assert abs(if97_hfg_kj_kg(100.0) - 2256.4) < 0.5
    st = steam_properties_from_gauge(0.3)
    assert 143.0 < st["t_sat_c"] < 144.2


def test_lmtd_bowman_and_second_law_trap():
    cf = calc_lmtd(120.0, 60.0, 20.0, 80.0, "counterflow")
    assert abs(cf["lmtd_c"] - 40.0) < 1e-6
    assert cf["bowman_f_factor"] == 1.0
    xf = calc_lmtd(120.0, 60.0, 20.0, 80.0, "crossflow_unmixed")
    assert 0.55 <= xf["bowman_f_factor"] < 1.0
    with pytest.raises(ValueError, match="Second-Law"):
        calc_lmtd(90.0, 50.0, 20.0, 95.0, "counterflow")


def test_epsilon_ntu_and_wet_coil_psychrometrics():
    assert abs(calc_epsilon_ntu(2.0, 0.0, "isothermal_condensing") - (1.0 - 2.718281828459045 ** -2.0)) < 1e-6
    wet = calc_wet_coil_psychrometrics(12000.0, 32.0, 65.0, 14.0, finned_height_mm=800.0, finned_length_mm=1200.0)
    assert wet["is_condensing"] is True
    assert wet["latent_duty_kw"] > 0.0
    assert wet["condensate_kg_h"] > 0.0
    assert wet["carryover_alert"] is not None  # 12000/3600/(0.8*1.2) = 3.47 m/s > 2.6 m/s


def test_gnielinski_and_coupled_rating():
    ts = calc_tubeside_gnielinski(
        finned_length_mm=1500.0,
        finned_height_mm=800.0,
        rows=4,
        tube_pitch_mm=50.0,
        tube_od_mm=16.0,
        tube_wall_mm=1.0,
        tube_material="Copper",
        liquid_flow_m3_h=24.0,
        circuits=8,
    )
    assert ts["total_tubes"] == 64
    assert ts["flow_regime"] == "TURBULENT_OPTIMAL"
    assert any("EROSION-CORROSION" in a for a in ts["alerts"])  # velocity > 1.8 m/s for Copper

    rated = rate_finned_coil(tube_fluid="saturated_steam", steam_gauge_mpa=0.3)
    assert rated["surface_regime"] == "SATURATED_STEAM_HEATING"
    assert rated["total_duty_kw"] > 50.0
    assert rated["steam_condensate_kg_h"] > 50.0


def test_acid_dew_point_and_regulatory_scope():
    dp = calc_multi_acid_dew_point(8.0, 10.0, 1.0, hcl_ppmv=20.0)
    assert 130.0 < dp["verhoff_banchero_c"] < 140.0
    assert dp["hcl_dew_point_c"] is not None
    sel = select_corrosion_material(h2o_vol_pct=8.0, so3_ppm_vol=10.0, coldest_wall_temp_c=120.0)
    assert "09CrCuSb" in sel["recommended_material"]

    assert check_regulatory_scope(equipment_type="boiler_economizer", design_pressure_mpa=0.05)["eligible"] is False
    assert check_regulatory_scope(equipment_type="finned_air_heater", design_pressure_mpa=0.04, market="EU")["eligible"] is True
    assert check_regulatory_scope(equipment_type="finned_air_heater", design_pressure_mpa=0.08, dn_mm=25, market="EU")["eligible"] is True
    assert check_regulatory_scope(equipment_type="finned_air_heater", design_pressure_mpa=0.08, dn_mm=100, market="EU")["eligible"] is False


def test_flange_dn15_to_dn600_and_collision():
    records = load_flange_records()
    dns = sorted({r["dn_mm"] for r in records})
    assert dns[0] == 15 and dns[-1] == 600
    assert len(dns) == 19

    # GOST DN100 OD=215 vs EN DN100 OD=220
    gost_hits = match_flange_caliper(od_mm=215.0, pcd_mm=180.0, bolt_count=8, bolt_hole_mm=18.0)
    assert gost_hits[0]["standard"] == "GOST 33259-2015"
    assert gost_hits[0]["exact_caliper_match"] is True

    # Chord-to-PCD for 8 holes on 180 mm PCD -> chord = 180 * sin(pi/8) = 68.88 mm
    pcd = chord_to_pcd_mm(68.88, 8)
    assert abs(pcd - 180.0) < 0.1

    en100 = match_flange_caliper(dn_mm=100, standard="EN 1092-1", pressure_class="PN16")[0]
    ansi100 = match_flange_caliper(dn_mm=100, standard="ANSI", pressure_class="Class 150")[0]
    coll = check_flange_collision(en100, ansi100)
    assert coll["direct_mate"] is False
    assert "INCOMPATIBLE" in coll["status"]
    svg = render_flange_collision_svg(en100, ansi100)
    assert "<svg" in svg and coll["status"] in svg


def test_weight_audit_and_cad_exporters_watertight(tmp_path: Path):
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
    assert audit["mass_delta_kg"] < -150.0

    rec = match_flange_caliper(dn_mm=100, standard="GOST", pressure_class="PN16")[0]
    flange_dxf = generate_flange_dxf(rec)
    coil_dxf = generate_coil_dxf(spec_a)
    assert validate_r12_dxf(flange_dxf)["valid"] is True
    assert validate_r12_dxf(coil_dxf)["valid"] is True

    flange_stl = generate_flange_stl(rec)
    coil_stl = generate_coil_stl(spec_a)
    assert check_stl_watertight(flange_stl)["watertight"] is True
    assert check_stl_watertight(coil_stl)["watertight"] is True

    scad = generate_coil_scad(spec_a, rec)
    assert "module flange_ring()" in scad
    svg = generate_confirmation_svg(spec_a, {"total_duty_kw": 120.5, "bare_core_mass_kg": audit["quote_a"]["bare_core_mass_kg"]})
    assert "2D CONFIRMATION DRAWING" in svg

    dxf_out = tmp_path / "coil.dxf"
    assert cli_main(["export-coil", "--format", "dxf", "--out", str(dxf_out)]) == 0
    assert validate_r12_dxf(dxf_out.read_text(encoding="utf-8"))["valid"] is True
