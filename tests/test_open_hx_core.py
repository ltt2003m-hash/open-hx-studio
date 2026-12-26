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
            fin_pitch_mm=2.5, fin_thickness_mm=0.25, fin_material="Copper",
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
        fin_od_mm=43.0, fin_pitch_mm=4.2, fin_thickness_mm=0.30, fin_material="Copper",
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
    assert "videos" not in manifest, "Non-video workbench must not ship videos in manifest"
    assert not (ROOT / "web" / "assets" / "videos").exists(), "web/assets/videos/ must be removed to stay under 35 MB"

    checked = 0
    for key in ("models", "renders", "anchors", "community", "flow_plates"):
        for item in manifest.get(key, []):
            for field in ("path", "poster"):
                if item.get(field):
                    rel_path = item[field].lstrip("./")
                    assert "mzl-" not in rel_path.lower() and "mzl_" not in rel_path.lower(), f"Legacy brand filename in manifest: {rel_path}"
                    assert "hudai" not in rel_path.lower(), f"Legacy workshop name in manifest: {rel_path}"
                    p = ROOT / "web" / rel_path
                    assert p.exists(), f"Missing manifest asset: {p}"
                    checked += 1
    if manifest.get("demo_gif"):
        assert (ROOT / "web" / manifest["demo_gif"].lstrip("./")).exists()
        checked += 1
    assert len(manifest.get("flow_plates", [])) == 7
    assert checked >= 77
    flow_manifest = json.loads((ROOT / "web" / "assets" / "flow_plates" / "flow_plates_manifest.json").read_text(encoding="utf-8"))
    assert ("alum" + "inum") not in json.dumps(flow_manifest).lower()

    total_assets_bytes = sum(
        p.stat().st_size for p in (ROOT / "web" / "assets").rglob("*") if p.is_file()
    )
    assert total_assets_bytes <= 35 * 1024 * 1024, f"web/assets/ exceeds 35 MB: {total_assets_bytes}"

    # Ensure renamed workshop & hx-* assets exist and no legacy mzl-* / hudai files remain
    assert (ROOT / "web" / "assets" / "anchors" / "01_workshop_aerial_base.webp").exists()
    assert (ROOT / "web" / "assets" / "anchors" / "10_workshop_crating.webp").exists()
    assert (ROOT / "web" / "assets" / "models" / "hx-acc_official_3d.glb").exists()
    assert not list((ROOT / "web" / "assets" / "models").glob("mzl*"))
    assert not list((ROOT / "web" / "assets" / "renders").glob("mzl*"))
    assert not list((ROOT / "web" / "assets" / "anchors").glob("*hudai*"))

    # Ensure zero leaked internal marketing/frozen-domain/Aluminum/20G markers in public web files & datasets
    web_files = [
        "web/index.html", "web/app.js", "web/telemetry.html", "web/styles.css",
        "web/data/telemetry_snapshot.json", "web/assets/assets_manifest.json",
        "web/assets/data/colab_1800cu_repro.json", "web/assets/data/coolprop_100k_summary.json",
        "web/assets/data/coolprop_sample_500.csv",
    ]
    for rel in web_files:
        txt = (ROOT / rel).read_text(encoding="utf-8").lower()
        assert "github_10k_launch" not in txt, f"Internal campaign marker leaked in {rel}"
        assert "frontier_acquisition_engine" not in txt, f"Internal local path leaked in {rel}"
        assert "wxmzlkj" not in txt and "ksmzljx" not in txt, f"Frozen domain leaked in {rel}"
        assert "mzl-" not in txt and "mzl_" not in txt, f"Legacy mzl- asset token leaked in {rel}"
        assert ("alum" + "inum") not in txt, f"Aluminum leak in {rel}"
        assert "v2.0.0-rc1" not in txt, f"Stale v* tag leaked in {rel}"
        for tok in (
            "\u739b\u6cfd\u8def", "\u80e1\u5830", "\u6606\u5c71", "\u4e01\u9999\u4e1c\u8def",
            "hud" + "ai", "colab.research.google.com",
        ):
            assert tok.lower() not in txt, f"R4 forbidden token {tok!r} leaked in {rel}"

    # Verify non-video Module 5 and official manufacturing RFQ handoff + offline fallback in compiled UI bundle
    idx_html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert "http://" not in idx_html and "https://" not in idx_html, "External CDN URL leaked in web/index.html"
    ui_js_files = sorted((ROOT / "web" / "ui-assets").glob("index-*.js"))
    assert ui_js_files, "Missing compiled Vite UI bundle in web/ui-assets/"
    bundle_txt = "\n".join(p.read_text(encoding="utf-8") for p in ui_js_files)
    for tok in (
        "github_10k_launch", "frontier_acquisition_engine", "wxmzlkj", "ksmzljx",
        "mzl-", "mzl_", "v2.0.0-rc1", "\u739b\u6cfd\u8def", "\u80e1\u5830", "\u6606\u5c71",
        "\u4e01\u9999\u4e1c\u8def", "hud" + "ai", "colab.research.google.com", "alum" + "inum",
    ):
        assert tok.lower() not in bundle_txt.lower(), f"Forbidden token {tok!r} leaked in compiled UI bundle"
    assert "flowPlatesGrid" in bundle_txt and "tabBtnVideos" not in bundle_txt
    assert "btnCopyBuyerRfq" in bundle_txt and "btnHandoffWxjnhr" in bundle_txt
    assert "quick-rfq-builder.html" in bundle_txt
    assert "btnDlReceiptTxt" in bundle_txt and "btnDlReceiptJson" in bundle_txt

    # Verify coolprop_100k_summary.json integrity against coolprop_sample_500.csv
    import hashlib
    summary = json.loads((ROOT / "web" / "assets" / "data" / "coolprop_100k_summary.json").read_text(encoding="utf-8"))
    csv_bytes = (ROOT / "web" / "assets" / "data" / "coolprop_sample_500.csv").read_bytes().replace(b"\r\n", b"\n")
    csv_sha = hashlib.sha256(csv_bytes).hexdigest()
    assert summary["source_csv_sha256"] == csv_sha
    assert set(summary["tube_alloy_distribution"].keys()) == {"Copper", "304", "316L", "20#", "09CrCuSb"}
    assert set(summary["fin_material_distribution"].keys()).issubset({"Copper", "304", "316L", "20#", "09CrCuSb"})


def test_r4_whitelist_and_aluminum_rejection_closure():
    from open_hx import (
        SHOP_5ALLOY_KEYS,
        SSOT_5ALLOY_KEYS,
        calc_thin_wall_precheck,
        calc_tube_vibration_tema,
        calc_welding_wps_card,
        generate_cnc_drilling_gcode,
        generate_pressure_test_record,
        load_materials_matrix,
    )

    mat_data = load_materials_matrix()
    fin_keys = [m["key"] for m in mat_data["fin_materials"]]
    assert fin_keys == list(SSOT_5ALLOY_KEYS)
    shop_data = load_materials_matrix(strict_5alloy_mode=True)
    assert [m["key"] for m in shop_data["fin_materials"]] == list(SHOP_5ALLOY_KEYS)
    proc_keys = [p["key"] for p in mat_data["fin_processes"]]
    assert proc_keys == ["tension_wound", "plate_collar", "g_embedded", "integral_rolled", "hf_welded", "brazed"]

    # Chinese and standard aliases resolve cleanly within the 5-alloy SSOT library
    res_zh = rate_finned_coil(tube_material="ND钢", fin_material="紫铜", fin_bond_method="整体轧制")
    assert res_zh["total_duty_kw"] > 0.0
    wt_zh = compute_bare_core_weight(
        finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="20#碳钢", fin_od_mm=43.0,
        fin_pitch_mm=3.2, fin_material="TP2",
    )
    assert wt_zh["bare_core_mass_kg"] > 100.0

    # All non-whitelist materials are rejected in both default 5-alloy SSOT and Strict 5-Alloy Shop Mode
    for non_shop_mat in (
        "Aluminum", "铝", "铝翅片", "1060铝", "1100", "Al3003",
        "TA2", "钛", "2205", "双相钢", "哈氏合金", "Hastelloy", "Inconel 625", "CuNi 90/10", "Bronze-C95400",
    ):
        with pytest.raises(ValueError, match="Unsupported"):
            rate_finned_coil(fin_material=non_shop_mat)
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            rate_finned_coil(fin_material=non_shop_mat, strict_5alloy_mode=True)
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            rate_finned_coil(tube_material=non_shop_mat, strict_5alloy_mode=True)
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            calc_tubeside_gnielinski(
                finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
                tube_od_mm=21.3, tube_wall_mm=2.0, tube_material=non_shop_mat, liquid_flow_m3_h=12.0,
                strict_5alloy_mode=True,
            )
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            calc_tube_vibration_tema(
                tube_od_mm=25.0, tube_wall_mm=2.0, tube_pitch_mm=32.0, unsupported_span_mm=500.0,
                crossflow_velocity_m_s=0.9, shell_fluid_rho_kg_m3=995.0, tube_material=non_shop_mat,
                strict_5alloy_mode=True,
            )
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            calc_thin_wall_precheck(
                standard="GB_T_150", material=non_shop_mat, design_pressure_mpa=0.05,
                shell_id_mm=400.0, shell_thickness_mm=6.0, strict_5alloy_mode=True,
            )
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            compute_bare_core_weight(
                finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
                tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="304", fin_od_mm=43.0,
                fin_pitch_mm=3.2, fin_material=non_shop_mat, strict_5alloy_mode=True,
            )
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            calc_welding_wps_card(non_shop_mat, "304", 21.3, 40, strict_5alloy_mode=True)
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            generate_cnc_drilling_gcode(
                [{"x": 0.0, "y": 0.0, "d": 20.0}], 20.0, material=non_shop_mat, strict_5alloy_mode=True,
            )
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            generate_pressure_test_record(
                "HX-TEST", 0.05, tube_material=non_shop_mat, strict_5alloy_mode=True,
            )

    # Statutory boiler tube steel 20G remains rejected in all modes
    for bad_boiler in ("20G", "20g"):
        with pytest.raises(ValueError):
            rate_finned_coil(tube_material=bad_boiler)

    with pytest.raises(ValueError):
        rate_finned_coil(fin_bond_method="adhesive_epoxy")

    # Zero-brand-token & zero-20G scan across core source files
    forbidden_brand = (
        "\u739b\u6cfd\u8def", "\u80e1\u5830", "mzl" + "-", "\u6606\u5c71",
        "\u4e01\u9999\u4e1c\u8def", "wx" + "jnhr", "187956" + "13962", "sal" + "es@", "maz" + "elu",
    )
    m3_files = (
        "src/open_hx/__init__.py",
        "src/open_hx/cli.py",
        "src/open_hx/mcp_server.py",
        "src/open_hx/corrosion.py",
        "src/open_hx/materials.py",
        "src/open_hx/weight_audit.py",
        "src/open_hx/thermo.py",
        "src/open_hx/data/materials_5std.json",
        "src/open_hx/data/materials_industrial.json",
        "web/js/hx_kernel.mjs",
        "web/js/materials_data.mjs",
        "pyproject.toml",
    )
    for rel in m3_files:
        txt = (ROOT / rel).read_text(encoding="utf-8").lower()
        assert "20g" not in txt, f"20G veto leak in {rel}"
        for tok in forbidden_brand:
            assert tok.lower() not in txt, f"Brand token {tok!r} leaked in {rel}"


def test_cli_new_r1_r2_subcommands_and_exit_codes(tmp_path: Path):
    from open_hx.step_export import validate_step_ap214
    from open_hx.workshop_pkg import parse_and_validate_gcode

    sh_out = tmp_path / "shell.json"
    assert cli_main(["shellside", "--di", "500", "--n-baffles", "10", "--out", str(sh_out)]) == 0
    assert json.loads(sh_out.read_text(encoding="utf-8"))["shell_htc_w_m2k"] > 1000.0

    vib_out = tmp_path / "vib.json"
    assert cli_main(["vibration", "--eval-baffle-window", "--out", str(vib_out)]) == 0
    assert json.loads(vib_out.read_text(encoding="utf-8"))["governing_span_mm"] == 1000.0

    pc_out = tmp_path / "press.json"
    assert cli_main(["pressure-check", "--pressure", "0.08", "--shell-id", "600", "--shell-thk", "8", "--out", str(pc_out)]) == 0
    assert json.loads(pc_out.read_text(encoding="utf-8"))["overall_pass"] is True

    sw_out = tmp_path / "sweep.csv"
    assert cli_main(["sweep", "--param", "airflow_m3_h", "--values", "8000,12000,16000", "--format", "csv", "--out", str(sw_out)]) == 0
    assert "airflow_m3_h" in sw_out.read_text(encoding="utf-8")

    step_coil = tmp_path / "coil.step"
    assert cli_main(["export-step", "--target", "coil", "--out", str(step_coil)]) == 0
    assert validate_step_ap214(step_coil.read_text(encoding="utf-8"))["valid"] is True

    step_fl = tmp_path / "flange.step"
    assert cli_main(["export-step", "--target", "flange", "--dn", "100", "--standard", "GOST", "--out", str(step_fl)]) == 0
    assert validate_step_ap214(step_fl.read_text(encoding="utf-8"))["valid"] is True

    nest_out = tmp_path / "nesting.csv"
    assert cli_main(["nesting", "--part", "T1:2400:4", "--part", "T2:1180:4", "--format", "csv", "--out", str(nest_out)]) == 0
    assert "bar_no,stock_length_mm" in nest_out.read_text(encoding="utf-8")

    wps_out = tmp_path / "wps.txt"
    assert cli_main(["wps", "--tube-mat", "316L", "--shell-mat", "20#", "--format", "txt", "--out", str(wps_out)]) == 0
    assert "ER309L" in wps_out.read_text(encoding="utf-8")

    nc_out = tmp_path / "flange.nc"
    assert cli_main(["gcode", "--dn", "100", "--standard", "GOST", "--plate-thk", "22", "--material", "304", "--format", "nc", "--out", str(nc_out)]) == 0
    assert parse_and_validate_gcode(nc_out.read_text(encoding="utf-8"))["holes_parsed"] == 8

    pt_out = tmp_path / "hydro.txt"
    assert cli_main(["pressure-test", "--pressure", "0.08", "--tube-mat", "316L", "--format", "txt", "--out", str(pt_out)]) == 0
    assert "按合同约定" in pt_out.read_text(encoding="utf-8")

    cc_out = tmp_path / "gauge.txt"
    assert cli_main(["caliper-card", "--ts-hole", "21.6", "--flange-od", "215", "--format", "txt", "--out", str(cc_out)]) == 0
    assert "GOST 33259" in cc_out.read_text(encoding="utf-8")

    # Non-whitelist materials (Aluminum, 20G) return exit code 2
    assert cli_main(["rate", "--fin-mat", "Copper"]) == 0
    assert cli_main(["rate", "--fin-mat", "Aluminum"]) == 2
    assert cli_main(["rate", "--fin-mat", "Aluminum", "--strict-5alloy"]) == 2
    assert cli_main(["rate", "--fin-mat", "20G"]) == 2
    assert cli_main(["materials", "--format", "md"]) == 0
    assert cli_main(["materials", "--strict-5alloy"]) == 0
    assert cli_main(["pressure-check", "--pressure", "0.12", "--shell-id", "600", "--shell-thk", "8", "--equipment-type", "preheater"]) == 2


def test_mcp_server_jsonrpc_and_stdio_framing():
    import io
    from open_hx import MCP_TOOLS, handle_jsonrpc_message, run_mcp_server

    init_resp = handle_jsonrpc_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init_resp is not None and init_resp["result"]["serverInfo"]["name"] == "open-hx-studio"
    assert handle_jsonrpc_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None

    list_resp = handle_jsonrpc_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    assert list_resp is not None
    names = {t["name"] for t in list_resp["result"]["tools"]}
    assert len(MCP_TOOLS) >= 18
    for expected in (
        "rate_finned_coil", "calc_shellside_bell_delaware", "calc_tubeside_gnielinski",
        "calc_tube_vibration_tema", "calc_thin_wall_precheck", "sweep_parameter",
        "select_corrosion_material", "match_flange_caliper", "check_flange_collision",
        "compute_bare_core_weight", "generate_flange_step", "generate_coil_step",
        "optimize_cutting_stock_1d", "calc_welding_wps_card", "generate_cnc_drilling_gcode",
        "generate_pressure_test_record", "generate_caliper_gauge_card",
        "run_literature_benchmarks", "list_industrial_materials",
    ):
        assert expected in names

    # Call R1 & R2 tools via handle_jsonrpc_message
    r1_call = handle_jsonrpc_message({
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {
            "name": "calc_shellside_bell_delaware",
            "arguments": {
                "di_mm": 500.0, "tube_od_mm": 25.0, "tube_pitch_mm": 32.0,
                "baffle_spacing_mm": 250.0, "n_baffles": 10,
                "mass_flow_kg_s": 18.0, "rho_kg_m3": 995.0, "cp_kj_kg_k": 4.18,
                "mu_pa_s": 0.00065, "k_w_mk": 0.64,
            },
        },
    })
    assert r1_call is not None and r1_call["result"]["isError"] is False
    assert json.loads(r1_call["result"]["content"][0]["text"])["shell_htc_w_m2k"] > 1000.0

    r2_step = handle_jsonrpc_message({
        "jsonrpc": "2.0",
        "id": 4,
        "method": "tools/call",
        "params": {
            "name": "generate_flange_step",
            "arguments": {"dn_mm": 100, "standard": "GOST", "pressure_class": "PN16"},
        },
    })
    assert r2_step is not None and r2_step["result"]["isError"] is False
    step_payload = json.loads(r2_step["result"]["content"][0]["text"])
    assert step_payload["validation"]["valid"] is True

    # Canonical 5-alloy SSOT accepts Copper; non-whitelist Aluminum returns isError=True
    ok_cu = handle_jsonrpc_message({
        "jsonrpc": "2.0",
        "id": 50,
        "method": "tools/call",
        "params": {"name": "rate_finned_coil", "arguments": {"fin_material": "Copper"}},
    })
    assert ok_cu is not None and ok_cu["result"]["isError"] is False

    err_def = handle_jsonrpc_message({
        "jsonrpc": "2.0",
        "id": 51,
        "method": "tools/call",
        "params": {"name": "rate_finned_coil", "arguments": {"fin_material": "Aluminum"}},
    })
    assert err_def is not None and err_def["result"]["isError"] is True

    err_call = handle_jsonrpc_message({
        "jsonrpc": "2.0",
        "id": 5,
        "method": "tools/call",
        "params": {"name": "rate_finned_coil", "arguments": {"fin_material": "Aluminum", "strict_5alloy_mode": True}},
    })
    assert err_call is not None and err_call["result"]["isError"] is True
    assert "STRICT_5ALLOY_SHOP_MODE_VIOLATION" in err_call["result"]["content"][0]["text"]

    # Unknown method returns JSON-RPC -32601
    unk = handle_jsonrpc_message({"jsonrpc": "2.0", "id": 6, "method": "no/such/method"})
    assert unk is not None and unk["error"]["code"] == -32601

    # Test both Content-Length framing and newline-delimited JSON-RPC stdio
    msg1 = json.dumps({"jsonrpc": "2.0", "id": 10, "method": "initialize", "params": {}}).encode("utf-8")
    msg2 = json.dumps({
        "jsonrpc": "2.0",
        "id": 11,
        "method": "tools/call",
        "params": {
            "name": "calc_welding_wps_card",
            "arguments": {"tube_material": "316L", "sheet_or_shell_material": "20#", "tube_od_mm": 25.0, "tube_count": 40},
        },
    }).encode("utf-8")

    framed_in = io.BytesIO(
        f"Content-Length: {len(msg1)}\r\n\r\n".encode("ascii") + msg1
        + f"Content-Length: {len(msg2)}\r\n\r\n".encode("ascii") + msg2
    )
    framed_out = io.BytesIO()
    assert run_mcp_server(framed_in, framed_out) == 0
    out_bytes = framed_out.getvalue()
    assert b"Content-Length:" in out_bytes and b"ER309L" in out_bytes

    jsonl_in = io.BytesIO(msg1 + b"\n" + msg2 + b"\n")
    jsonl_out = io.BytesIO()
    assert run_mcp_server(jsonl_in, jsonl_out) == 0
    lines = [json.loads(ln) for ln in jsonl_out.getvalue().decode("utf-8").splitlines() if ln.strip()]
    assert len(lines) == 2 and lines[0]["id"] == 10 and "ER309L" in lines[1]["result"]["content"][0]["text"]


def test_desktop_shell_http_history_bridge_and_lazy_import(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys):
    import base64
    import sys
    import urllib.request

    monkeypatch.setenv("OPEN_HX_DATA_DIR", str(tmp_path / "openhx_data"))
    monkeypatch.setenv("OPEN_HX_HEADLESS_TEST", "1")

    for heavy in ("webview", "OCP", "CoolProp", "iapws", "numpy"):
        sys.modules.pop(heavy, None)

    import open_hx.desktop_shell as ds

    for heavy in ("webview", "OCP", "CoolProp", "iapws", "numpy"):
        assert heavy not in sys.modules, f"Heavy module {heavy} imported at top level!"

    # 1. Headless CLI check
    assert ds.main(["--headless-check"]) == 0
    meta = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert meta["ok"] is True
    assert meta["web_exists"] is True
    assert Path(meta["data_dir"]) == tmp_path / "openhx_data"

    # 2. Static HTTP server serving index.html & .mjs with proper MIME types
    server, base_url, _thread = ds.start_static_server()
    try:
        with urllib.request.urlopen(f"{base_url}/index.html", timeout=5.0) as resp:
            assert resp.status == 200
            assert "text/html" in resp.headers.get("Content-Type", "").lower()
            html = resp.read().decode("utf-8")
            assert "OpenHX" in html
        with urllib.request.urlopen(f"{base_url}/js/hx_kernel.mjs", timeout=5.0) as resp_js:
            assert resp_js.status == 200
            assert "javascript" in resp_js.headers.get("Content-Type", "").lower()
    finally:
        server.shutdown()
        server.server_close()

    # 3. SQLite history CRUD + DesktopApi save_file (text & base64) + choose_output_dir + open_folder
    target_txt = tmp_path / "exports" / "coil.step"
    target_bin = tmp_path / "exports" / "bundle.bin"
    custom_dir = tmp_path / "custom_out"
    custom_dir.mkdir()

    class FakeWindow:
        def create_file_dialog(self, dialog_type, directory="", allow_multiple=False, save_filename="", file_types=()):
            if save_filename.endswith(".bin"):
                return (str(target_bin),)
            if save_filename:
                return (str(target_txt),)
            return (str(custom_dir),)

    api = ds.DesktopApi()
    api.attach_window(FakeWindow())

    res_txt = api.save_file("coil.step", "ISO-10303-21;\nEND-ISO-10303-21;", is_base64=False)
    assert res_txt["saved"] is True
    assert "ISO-10303-21;" in target_txt.read_text(encoding="utf-8")

    payload = b"\x00\x01OPENHX_BINARY"
    res_b64 = api.save_file("bundle.bin", base64.b64encode(payload).decode("ascii"), is_base64=True)
    assert res_b64["saved"] is True
    assert target_bin.read_bytes() == payload

    assert api.choose_output_dir()["ok"] is True
    assert api.open_folder(str(custom_dir))["ok"] is True

    saved = api.history_save({
        "id": "hx-1",
        "title": "Finned Coil Baseline",
        "params": {"rows": 4, "tube_material": "304"},
        "summary": {"duty_kw": 88.5},
        "output_dir": str(custom_dir),
    })
    assert saved["ok"] is True and saved["item"]["params"]["rows"] == 4
    listed = api.history_list()
    assert len(listed["items"]) == 1
    assert api.history_delete("hx-1")["found"] is True
    assert api.history_list()["items"] == []

    # 4. None stdout/stderr redirect safeguard & spec check
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    log_file = ds.ensure_stdio_streams()
    try:
        assert log_file == tmp_path / "openhx_data" / "app.log"
        assert sys.stdout is not None and sys.stderr is not None
        assert sys.stderr.isatty() is False
    finally:
        for s in {sys.stdout, sys.stderr}:
            if s is not None and hasattr(s, "close"):
                s.close()

    spec_txt = (ROOT / "scripts" / "open_hx_desktop.spec").read_text(encoding="utf-8")
    assert "console=False" in spec_txt
    assert 'collect_data_files("webview")' in spec_txt
