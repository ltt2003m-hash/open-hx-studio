"""R1 第一性原理工程物理内核基准测试、适用域边界、硬门禁与 Python↔JS ESM 一致性验证。"""

from __future__ import annotations

import csv
import io
import json
import math
import subprocess
from pathlib import Path

import pytest

from open_hx.thermo import (
    analyze_operating_envelope,
    calc_airside_gray_webb,
    calc_shellside_bell_delaware,
    calc_thin_wall_precheck,
    calc_tube_vibration_tema,
    calc_tubeside_gnielinski,
    compare_experimental_data,
    export_experimental_comparison_csv,
    export_experimental_comparison_json,
    export_sweep_csv,
    rate_finned_coil,
    sweep_parameter,
)

ROOT = Path(__file__).resolve().parent.parent
JS_KERNEL_URL = (ROOT / "web" / "js" / "hx_kernel.mjs").as_uri()


def _assert_close(py_val, js_val, path="root", tol=1e-6):
    if isinstance(py_val, bool):
        assert py_val is js_val, f"Bool mismatch at {path}: {py_val} vs {js_val}"
    elif isinstance(py_val, (int, float)):
        assert isinstance(js_val, (int, float)) and not isinstance(js_val, bool), f"Type mismatch at {path}"
        assert abs(float(py_val) - float(js_val)) <= tol, f"Drift at {path}: py={py_val} vs js={js_val}"
    elif isinstance(py_val, dict):
        assert isinstance(js_val, dict), f"Dict type mismatch at {path}"
        assert set(py_val.keys()) == set(js_val.keys()), (
            f"Key mismatch at {path}: py_only={set(py_val) - set(js_val)}, js_only={set(js_val) - set(py_val)}"
        )
        for k, v in py_val.items():
            _assert_close(v, js_val[k], f"{path}.{k}", tol)
    elif isinstance(py_val, list):
        assert len(py_val) == len(js_val), f"Len mismatch at {path}: {len(py_val)} vs {len(js_val)}"
        for idx, (a, b) in enumerate(zip(py_val, js_val)):
            _assert_close(a, b, f"{path}[{idx}]", tol)
    else:
        assert py_val == js_val, f"Value mismatch at {path}: {py_val!r} vs {js_val!r}"


def test_bell_delaware_benchmarks_regimes_and_monotonicity():
    base = dict(
        di_mm=500.0,
        tube_od_mm=25.0,
        tube_pitch_mm=32.0,
        layout_angle_deg=30,
        baffle_spacing_mm=250.0,
        baffle_cut_pct=22.0,
        n_baffles=10,
        mass_flow_kg_s=18.0,
        rho_kg_m3=995.0,
        cp_kj_kg_k=4.18,
        mu_pa_s=0.00065,
        k_w_mk=0.64,
    )
    res = calc_shellside_bell_delaware(**base)
    assert res["reynolds_shell"] > 1e4
    assert 0.5 < res["j_c"] <= 1.3
    assert 0.3 < res["j_l"] <= 1.0
    assert 0.3 < res["j_b"] <= 1.0
    assert 0.5 < res["j_s"] <= 1.0
    assert res["j_r"] == 1.0
    assert res["shell_htc_w_m2k"] > 1000.0
    assert res["shell_pressure_drop_kpa"] > 0.1
    assert res["validity_warnings"] == []

    # 单调性：流量增大 -> 传热系数与压降单调升高；加装密封条 -> J_b 与 R_b 升高
    hi_flow = calc_shellside_bell_delaware(**{**base, "mass_flow_kg_s": 28.0})
    assert hi_flow["shell_htc_w_m2k"] > res["shell_htc_w_m2k"]
    assert hi_flow["shell_pressure_drop_kpa"] > res["shell_pressure_drop_kpa"]

    sealed = calc_shellside_bell_delaware(**{**base, "sealing_strip_pairs": 2})
    assert sealed["j_b"] > res["j_b"]
    assert sealed["r_b"] > res["r_b"]

    # 覆盖 45° [10, 100) a1=1.498 区间与低 Re 层流 J_r < 1.0 及零旁路泄漏保护
    low_re_45 = calc_shellside_bell_delaware(
        **{
            **base,
            "layout_angle_deg": 45,
            "mass_flow_kg_s": 1.2,
            "mu_pa_s": 0.020,
            "shell_baffle_clearance_mm": 0.0,
            "tube_baffle_clearance_mm": 0.0,
            "mu_wall_pa_s": 0.015,
        }
    )
    assert 10.0 <= low_re_45["reynolds_shell"] < 100.0
    assert low_re_45["j_l"] == 1.0 and low_re_45["r_l"] == 1.0
    assert 0.2 < low_re_45["j_r"] <= 1.0
    # 校验 45° [10, 100) 系数 a1=1.498
    expected_ji = 1.498 * (low_re_45["reynolds_shell"] ** -0.656)
    assert abs(low_re_45["j_ideal"] - expected_ji) < 0.002

    # 90° 布局与越界告警校验
    warn_90 = calc_shellside_bell_delaware(
        **{**base, "layout_angle_deg": 90, "baffle_cut_pct": 12.0, "baffle_spacing_mm": 80.0}
    )
    codes = {w["code"] for w in warn_90["validity_warnings"]}
    assert "BELL_BAFFLE_CUT_OUT_OF_RANGE" in codes
    assert "BELL_BAFFLE_SPACING_OUT_OF_RANGE" in codes

    # 参数硬校验
    with pytest.raises(ValueError):
        calc_shellside_bell_delaware(**{**base, "n_baffles": 0})
    with pytest.raises(ValueError):
        calc_shellside_bell_delaware(**{**base, "layout_angle_deg": 60})
    with pytest.raises(ValueError):
        calc_shellside_bell_delaware(**{**base, "baffle_cut_pct": 52.0})
    with pytest.raises(ValueError):
        calc_shellside_bell_delaware(**{**base, "otl_mm": 510.0})
    with pytest.raises(ValueError):
        calc_shellside_bell_delaware(**{**base, "end_spacing_in_mm": 0.0})


def test_tubeside_haaland_colebrook_entrance_and_warnings():
    common = dict(
        finned_length_mm=1500.0,
        finned_height_mm=800.0,
        rows=4,
        tube_pitch_mm=50.0,
        tube_od_mm=21.3,
        tube_wall_mm=2.0,
        tube_material="304",
        liquid_flow_m3_h=16.0,
        circuits=8,
    )
    res_pet = calc_tubeside_gnielinski(**common, friction_model="petukhov")
    res_haa = calc_tubeside_gnielinski(**common, friction_model="haaland", roughness_mm=0.05)
    res_col = calc_tubeside_gnielinski(**common, friction_model="colebrook", roughness_mm=0.05)
    res_ent = calc_tubeside_gnielinski(**common, friction_model="colebrook", roughness_mm=0.05, apply_entrance_factor=True)

    # 粗糙管摩阻因子与压降应大于光滑管，且 Haaland 与 Colebrook 高度接近
    assert res_col["darcy_friction_f"] > res_pet["darcy_friction_f"]
    assert res_col["water_pressure_drop_kpa"] > res_pet["water_pressure_drop_kpa"]
    assert abs(res_col["darcy_friction_f"] - res_haa["darcy_friction_f"]) <= 0.001
    assert res_ent["nusselt_inside"] > res_col["nusselt_inside"]
    assert res_col["friction_model"] == "colebrook"
    assert res_col["roughness_mm"] == 0.05

    # 层流与过渡区物理告警
    lam = calc_tubeside_gnielinski(**{**common, "liquid_flow_m3_h": 0.4, "circuits": 16})
    assert lam["flow_regime"] == "LAMINAR_LOW_HTC_RISK"
    assert any(w["code"] == "RE_LOW_LAMINAR" for w in lam["validity_warnings"])

    trans = calc_tubeside_gnielinski(**{**common, "liquid_flow_m3_h": 1.2, "circuits": 16})
    assert trans["flow_regime"] == "TRANSITIONAL"
    assert any(w["code"] == "RE_TRANSITIONAL" for w in trans["validity_warnings"])

    with pytest.raises(ValueError):
        calc_tubeside_gnielinski(**common, roughness_mm=-0.01)
    with pytest.raises(ValueError):
        calc_tubeside_gnielinski(**common, roughness_mm=18.0)
    with pytest.raises(ValueError):
        calc_tubeside_gnielinski(**common, friction_model="unknown")


def test_gray_webb_benchmark_and_preheater_100kpa_gate():
    # Gray & Webb (1986) 基准几何点验证
    gw = calc_airside_gray_webb(
        tube_od_mm=16.0,
        tube_pitch_mm=38.0,
        row_pitch_mm=33.0,
        fin_od_mm=34.0,
        fin_pitch_mm=2.5,
        fin_thickness_mm=0.25,
        rows=4,
        re_d=3000.0,
    )
    sf = 2.5 - 0.25
    expected_j4 = 0.14 * (3000.0 ** -0.328) * ((38.0 / 33.0) ** -0.502) * ((sf / 16.0) ** 0.0312)
    expected_ff = 0.508 * (3000.0 ** -0.521) * ((38.0 / 16.0) ** 1.318)
    expected_ft = 0.192 * ((38.0 / 16.0) ** -0.40) * (3000.0 ** -0.15)
    assert abs(gw["j_4"] - 0.0088776) < 1e-6
    assert abs(gw["f_f"] - 0.0245137) < 1e-6
    assert abs(gw["f_t"] - 0.0408759) < 1e-6
    assert abs(gw["j_4"] - expected_j4) < 1e-6
    assert abs(gw["j_n"] - gw["j_4"]) < 1e-7
    assert abs(gw["f_f"] - expected_ff) < 1e-6
    assert abs(gw["f_t"] - expected_ft) < 1e-6
    assert gw["validity_warnings"] == []

    # 少于 4 排时存在排数修正
    gw2 = calc_airside_gray_webb(
        tube_od_mm=16.0, tube_pitch_mm=38.0, row_pitch_mm=33.0, fin_od_mm=34.0,
        fin_pitch_mm=2.5, fin_thickness_mm=0.25, rows=2, re_d=3000.0,
    )
    assert gw2["j_n"] != gw2["j_4"]

    # 耦合盘管求解器支持 gray_webb 与 preheater < 100 kPa 硬门禁
    rated_gw = rate_finned_coil(
        finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=38.0,
        row_pitch_mm=33.0, tube_od_mm=16.0, tube_wall_mm=1.0, tube_material="Copper",
        fin_od_mm=34.0, fin_pitch_mm=2.5, fin_thickness_mm=0.25, fin_material="Copper",
        fin_bond_method="brazed", airflow_m3_h=12000.0, t_air_in_c=20.0,
        air_correlation="gray_webb", equipment_type="preheater",
    )
    assert rated_gw["air_correlation"] == "gray_webb"
    assert rated_gw["air_pressure_drop_pa"] < 100000.0

    # 超大风量导致预热器空气侧压降 >= 100 kPa 必须硬拦截
    with pytest.raises(ValueError, match="PREHEATER_DP_EXCEEDS_100KPA"):
        rate_finned_coil(
            finned_length_mm=800.0, finned_height_mm=500.0, rows=10, tube_pitch_mm=38.0,
            row_pitch_mm=33.0, tube_od_mm=16.0, tube_wall_mm=1.0, tube_material="304",
            fin_od_mm=34.0, fin_pitch_mm=2.0, fin_thickness_mm=0.25, fin_material="304",
            fin_bond_method="hf_welded", airflow_m3_h=320000.0, t_air_in_c=20.0,
            air_correlation="gray_webb", equipment_type="preheater",
        )


def test_tema_vibration_and_baffle_window_linkage():
    v_int = calc_tube_vibration_tema(
        tube_od_mm=25.0, tube_wall_mm=2.0, tube_pitch_mm=32.0,
        unsupported_span_mm=500.0, crossflow_velocity_m_s=0.9,
        shell_fluid_rho_kg_m3=995.0, tube_material="304",
        support_condition="fixed_pinned", eval_baffle_window=False,
    )
    v_win = calc_tube_vibration_tema(
        tube_od_mm=25.0, tube_wall_mm=2.0, tube_pitch_mm=32.0,
        unsupported_span_mm=500.0, crossflow_velocity_m_s=0.9,
        shell_fluid_rho_kg_m3=995.0, tube_material="304",
        support_condition="fixed_pinned", eval_baffle_window=True,
    )
    assert v_int["added_mass_coeff_cm"] > 1.0
    assert v_win["governing_span_mm"] == 1000.0
    assert v_win["governing_support_condition"] == "pinned_pinned"
    assert v_win["natural_frequency_hz"] < v_int["natural_frequency_hz"]
    assert v_win["critical_velocity_m_s"] < v_int["critical_velocity_m_s"]

    # 高流速应触发 FAIL 与涡激共振告警
    v_fail = calc_tube_vibration_tema(
        tube_od_mm=19.0, tube_wall_mm=1.5, tube_pitch_mm=25.0,
        unsupported_span_mm=1200.0, crossflow_velocity_m_s=3.5,
        shell_fluid_rho_kg_m3=995.0, tube_material="Copper",
    )
    assert v_fail["stability_status"] == "FAIL"
    assert any(w["code"] == "FLUID_ELASTIC_INSTABILITY_RISK" for w in v_fail["validity_warnings"])


def test_thin_wall_asme_gb150_temp_stress_and_disclaimers():
    p_gb = calc_thin_wall_precheck(
        standard="GB_T_150", material="304", design_pressure_mpa=0.08,
        design_temp_c=150.0, shell_id_mm=600.0, shell_thickness_mm=8.0,
    )
    p_asme = calc_thin_wall_precheck(
        standard="ASME_VIII_DIV1", material="304", design_pressure_mpa=0.08,
        design_temp_c=150.0, shell_id_mm=600.0, shell_thickness_mm=8.0,
    )
    assert p_gb["allowable_stress_mpa"] == 129.0
    assert p_gb["is_atmospheric_micro_pressure"] is True
    assert p_gb["statutory_alert"] is None
    assert "DOES NOT REPLACE STATUTORY" in p_gb["disclaimer"]
    assert "严禁替代法定压力容器设计签章" in p_gb["disclaimer_zh"]
    assert p_gb["overall_pass"] is True and p_asme["overall_pass"] is True

    # 超出材质最高许用温度应拦截（紫铜 Tmax = 220 C）
    with pytest.raises(ValueError):
        calc_thin_wall_precheck(
            standard="GB_T_150", material="Copper", design_pressure_mpa=0.05,
            design_temp_c=250.0, shell_id_mm=300.0, shell_thickness_mm=6.0,
        )

    # 预热器 >= 0.1 MPa 或 dp >= 100 kPa 必须硬门禁拦截
    with pytest.raises(ValueError, match="PREHEATER_REGULATORY_HARD_BLOCK"):
        calc_thin_wall_precheck(
            standard="GB_T_150", material="09CrCuSb", design_pressure_mpa=0.10,
            design_temp_c=200.0, shell_id_mm=1000.0, shell_thickness_mm=6.0,
            equipment_type="preheater",
        )
    with pytest.raises(ValueError, match="PREHEATER_REGULATORY_HARD_BLOCK"):
        calc_thin_wall_precheck(
            standard="GB_T_150", material="09CrCuSb", design_pressure_mpa=0.02,
            design_temp_c=200.0, shell_id_mm=1000.0, shell_thickness_mm=6.0,
            equipment_type="preheater", dp_kpa=100.0,
        )


def test_sweep_envelope_experimental_and_csv_json_exports():
    base_spec = dict(
        finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="304", fin_od_mm=43.0,
        fin_pitch_mm=3.2, fin_thickness_mm=0.35, fin_material="304",
        fin_bond_method="hf_welded", airflow_m3_h=12000.0, t_air_in_c=20.0,
        tube_fluid="saturated_steam", steam_gauge_mpa=0.3,
    )
    sw = sweep_parameter(base_spec, "airflow_m3_h", [6000.0, 12000.0, 18000.0])
    assert sw["total_count"] == 3 and sw["feasible_count"] == 3
    duties = [pt["total_duty_kw"] for pt in sw["points"]]
    assert duties[0] < duties[1] < duties[2]
    csv_txt = export_sweep_csv(sw)
    parsed_rows = list(csv.reader(io.StringIO(csv_txt)))
    assert len(parsed_rows) == 4 and parsed_rows[0][0] == "airflow_m3_h"

    env = analyze_operating_envelope(base_spec, [8000.0, 14000.0], [10.0, 25.0])
    assert env["total_count"] == 4 and env["feasible_count"] == 4

    r1 = rate_finned_coil(**base_spec)
    r2 = rate_finned_coil(**{**base_spec, "airflow_m3_h": 16000.0})
    comp = compare_experimental_data(
        base_spec,
        [
            {"case_id": "EXP-1", "airflow_m3_h": 12000.0, "measured_duty_kw": r1["total_duty_kw"] * 1.02, "measured_air_dp_pa": r1["air_pressure_drop_pa"]},
            {"case_id": "EXP-2", "airflow_m3_h": 16000.0, "measured_duty_kw": r2["total_duty_kw"] * 0.98, "measured_air_dp_pa": r2["air_pressure_drop_pa"]},
        ],
    )
    assert comp["duty_max_rel_err_pct"] < 3.0
    assert comp["dp_mape_pct"] == 0.0
    assert "EXP-1" in export_experimental_comparison_csv(comp)
    assert json.loads(export_experimental_comparison_json(comp))["duty_mape_pct"] == comp["duty_mape_pct"]


def test_r1_python_vs_js_esm_parity():
    bell_kw = dict(
        di_mm=500.0, tube_od_mm=25.0, tube_pitch_mm=32.0, layout_angle_deg=45,
        baffle_spacing_mm=240.0, baffle_cut_pct=22.0, n_baffles=8, sealing_strip_pairs=1,
        mass_flow_kg_s=15.0, rho_kg_m3=990.0, cp_kj_kg_k=4.18, mu_pa_s=0.00055, k_w_mk=0.65,
    )
    tube_kw = dict(
        finned_length_mm=1500.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="304", liquid_flow_m3_h=14.0,
        circuits=8, roughness_mm=0.045, friction_model="colebrook", apply_entrance_factor=True,
    )
    gw_kw = dict(
        tube_od_mm=16.0, tube_pitch_mm=38.0, row_pitch_mm=33.0, fin_od_mm=34.0,
        fin_pitch_mm=2.5, fin_thickness_mm=0.25, rows=3, re_d=2500.0,
    )
    coil_gw_kw = dict(
        finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=38.0,
        row_pitch_mm=33.0, tube_od_mm=16.0, tube_wall_mm=1.0, tube_material="Copper",
        fin_od_mm=34.0, fin_pitch_mm=2.5, fin_thickness_mm=0.25, fin_material="Copper",
        fin_bond_method="brazed", airflow_m3_h=12000.0, t_air_in_c=20.0,
        air_correlation="gray_webb", equipment_type="preheater",
    )
    vib_kw = dict(
        tube_od_mm=25.0, tube_wall_mm=2.0, tube_pitch_mm=32.0,
        unsupported_span_mm=500.0, crossflow_velocity_m_s=0.95,
        shell_fluid_rho_kg_m3=990.0, tube_material="304", eval_baffle_window=True,
    )
    press_kw = dict(
        standard="ASME_VIII_DIV1", material="316L", design_pressure_mpa=0.085,
        design_temp_c=180.0, shell_id_mm=600.0, shell_thickness_mm=8.0,
    )
    sweep_vals = [8000.0, 12000.0, 16000.0]
    exp_recs = [{"case_id": "C1", "airflow_m3_h": 12000.0, "measured_duty_kw": 250.0, "measured_air_dp_pa": 180.0}]

    payload = {
        "bell": bell_kw,
        "tube": tube_kw,
        "gw": gw_kw,
        "coil_gw": coil_gw_kw,
        "vib": vib_kw,
        "press": press_kw,
        "sweep_vals": sweep_vals,
        "exp_recs": exp_recs,
    }
    script = f"""
import * as k from {json.dumps(JS_KERNEL_URL)};
const p = {json.dumps(payload)};
const sw = k.sweepParameter(p.coil_gw, "airflow_m3_h", p.sweep_vals);
const env = k.analyzeOperatingEnvelope(p.coil_gw, [8000, 12000], [15, 25]);
const comp = k.compareExperimentalData(p.coil_gw, p.exp_recs);
console.log(JSON.stringify({{
  bell: k.calcShellsideBellDelaware(p.bell),
  tube: k.calcTubesideGnielinski(p.tube),
  gw: k.calcAirsideGrayWebb(p.gw),
  coil_gw: k.rateFinnedCoil(p.coil_gw),
  vib: k.calcTubeVibrationTema(p.vib),
  press: k.calcThinWallPrecheck(p.press),
  sweep: sw,
  sweep_csv: k.exportSweepCsv(sw),
  envelope: env,
  comp: comp,
  comp_csv: k.exportExperimentalComparisonCsv(comp),
}}));
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    js = json.loads(proc.stdout)

    py_sw = sweep_parameter(coil_gw_kw, "airflow_m3_h", sweep_vals)
    py_env = analyze_operating_envelope(coil_gw_kw, [8000.0, 12000.0], [15.0, 25.0])
    py_comp = compare_experimental_data(coil_gw_kw, exp_recs)

    _assert_close(calc_shellside_bell_delaware(**bell_kw), js["bell"], "bell")
    _assert_close(calc_tubeside_gnielinski(**tube_kw), js["tube"], "tube")
    _assert_close(calc_airside_gray_webb(**gw_kw), js["gw"], "gw")
    _assert_close(rate_finned_coil(**coil_gw_kw), js["coil_gw"], "coil_gw")
    _assert_close(calc_tube_vibration_tema(**vib_kw), js["vib"], "vib")
    _assert_close(calc_thin_wall_precheck(**press_kw), js["press"], "press")
    _assert_close(py_sw, js["sweep"], "sweep")
    assert export_sweep_csv(py_sw) == js["sweep_csv"]
    _assert_close(py_env, js["envelope"], "envelope")
    _assert_close(py_comp, js["comp"], "comp")
    assert export_experimental_comparison_csv(py_comp) == js["comp_csv"]


def test_r1_files_zero_factory_brand_leak():
    forbidden = (
        "\u739b\u6cfd\u8def",
        "\u80e1\u5830",
        "mzl" + "-",
        "\u6606\u5c71",
        "\u4e01\u9999\u4e1c\u8def",
        "wx" + "jnhr",
        "187956" + "13962",
        "sal" + "es@",
    )
    for rel in ("src/open_hx/thermo.py", "web/js/hx_kernel.mjs", "tests/test_r1_physics_benchmarks.py"):
        txt = (ROOT / rel).read_text(encoding="utf-8").lower()
        for tok in forbidden:
            assert tok.lower() not in txt, f"Forbidden token {tok!r} found in {rel}"


def test_r1_forbidden_material_rejection_python_and_js():
    non_whitelist = ("Aluminum", "铝翅片", "TA2", "2205", "Hastelloy", "Inconel 625", "CuNi 90/10", "20G", "Bronze-C95400")
    for mat in non_whitelist:
        with pytest.raises(ValueError, match="Unsupported"):
            rate_finned_coil(fin_material=mat)
        with pytest.raises(ValueError, match="Unsupported"):
            calc_thin_wall_precheck(
                standard="GB_T_150", material=mat, design_pressure_mpa=0.05,
                shell_id_mm=400.0, shell_thickness_mm=6.0,
            )

        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            rate_finned_coil(fin_material=mat, strict_5alloy_mode=True)
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            calc_thin_wall_precheck(
                standard="GB_T_150", material=mat, design_pressure_mpa=0.05,
                shell_id_mm=400.0, shell_thickness_mm=6.0, strict_5alloy_mode=True,
            )

    script = f"""
import * as k from {json.dumps(JS_KERNEL_URL)};
for (const mat of ["Aluminum", "铝翅片", "TA2", "2205", "Hastelloy", "Inconel 625", "CuNi 90/10", "20G", "Bronze-C95400"]) {{
  let threwDef1 = false, threwDef2 = false;
  try {{ k.rateFinnedCoil({{ fin_material: mat }}); }} catch {{ threwDef1 = true; }}
  try {{ k.calcThinWallPrecheck({{ material: mat, design_pressure_mpa: 0.05, shell_id_mm: 400, shell_thickness_mm: 6 }}); }} catch {{ threwDef2 = true; }}
  if (!threwDef1 || !threwDef2) throw new Error("Failed default whitelist reject " + mat);

  let threw1 = false, threw2 = false;
  try {{ k.rateFinnedCoil({{ fin_material: mat, strict_5alloy_mode: true }}); }} catch (e) {{
    if (String(e.message).includes("STRICT_5ALLOY_SHOP_MODE_VIOLATION")) threw1 = true;
  }}
  try {{ k.calcThinWallPrecheck({{ material: mat, design_pressure_mpa: 0.05, shell_id_mm: 400, shell_thickness_mm: 6, strict_5alloy_mode: true }}); }} catch (e) {{
    if (String(e.message).includes("STRICT_5ALLOY_SHOP_MODE_VIOLATION")) threw2 = true;
  }}
  if (!threw1 || !threw2) throw new Error("Failed strict_5alloy_mode reject " + mat);
}}
console.log("OK");
"""
    out = subprocess.check_output(["node", "--input-type=module", "-e", script], text=True, encoding="utf-8")
    assert out.strip() == "OK"


def test_r1_11col_calibrator_rf_weighbridge_and_r5_guardrails():
    """R1 全品类 11 列车间标定引擎（Rf 反算、±3% 过磅校验）与 R5 物理守恒硬拦截测试。"""
    from open_hx.corrosion import select_corrosion_material
    from open_hx.thermo import parse_calibration_csv

    csv_text = "\n".join([
        "case_id,equipment_type,primary_flow_m3_h,secondary_flow_m3_h,t_hot_in_c,t_hot_out_c,t_cold_in_c,t_cold_out_c,measured_duty_kw,measured_dp_kpa,measured_mass_kg",
        "COIL-CLEAN,coil,8.0,12000.0,70.0,,20.0,40.0,,0.14,128.0",
        "AEL-MOD,ael,45.0,42.0,85.0,,25.0,45.0,,18.5,3050.0",
        "SP-FOUL,spiral,25.0,25.0,90.0,,20.0,52.0,,22.0,890.0",
        "PH-OK,preheater,14000.0,11000.0,180.0,,25.0,120.0,,0.8,2450.0",
    ])
    parsed = parse_calibration_csv(csv_text)
    assert len(parsed) == 4

    # 1. Coil 11-col + 自动补全 t_hot_out_c + 称重预警 (±3%)
    res_coil = compare_experimental_data(
        {
            "finned_length_mm": 1200.0, "finned_height_mm": 800.0, "rows": 4,
            "tube_pitch_mm": 38.0, "tube_od_mm": 16.0, "tube_wall_mm": 1.0,
            "tube_material": "304", "fin_od_mm": 34.0, "fin_pitch_mm": 2.5,
            "fin_thickness_mm": 0.25, "fin_material": "Copper",
            "u_clean_w_m2k": 45.0, "area_m2": 95.0, "theoretical_mass_kg": 135.0,
        },
        [parsed[0]],
        strict_5alloy=True,
    )
    assert res_coil["physical_guardrails_passed"] is True
    assert res_coil["weighbridge_alert"] == "UNDERWEIGHT_ALERT"  # 128 vs 135 -> -5.19%
    assert res_coil["delta_mass_pct"] < -3.0
    assert res_coil["rf_backcalc_m2k_w"] is not None

    # 2. AEL / Spiral / Preheater 多品类污垢评级分级测试
    ael_res = compare_experimental_data(
        {"equipment_type": "ael", "u_clean_w_m2k": 1400.0, "area_m2": 108.37, "theoretical_mass_kg": 3047.5},
        [
            {"case_id": "A-CLEAN", "equipment_type": "ael", "primary_flow_m3_h": 45.0, "secondary_flow_m3_h": 45.0, "t_hot_in_c": 85.0, "t_cold_in_c": 25.0, "t_cold_out_c": 64.0, "measured_dp_kpa": 18.0, "measured_mass_kg": 3050.0},
        ],
    )
    assert ael_res["weighbridge_alert"] == "PASS"  # +0.08%

    mod_res = compare_experimental_data(
        {"equipment_type": "spiral", "u_clean_w_m2k": 2000.0, "area_m2": 40.0, "theoretical_mass_kg": 800.0},
        [
            {"case_id": "S-MOD", "equipment_type": "spiral", "primary_flow_m3_h": 30.0, "secondary_flow_m3_h": 30.0, "t_hot_in_c": 80.0, "t_cold_in_c": 20.0, "t_cold_out_c": 52.0, "measured_duty_kw": 1116.0, "measured_mass_kg": 860.0},
        ],
    )
    assert mod_res["weighbridge_alert"] == "OVERWEIGHT_AUDIT"  # +7.5%
    assert mod_res["fouling_status"] in ("CLEAN", "MODERATE_FOULING", "FOULED_CLEANING_RECOMMENDED")

    # 3. 明确验证 Rf 三级分类与异常传感器检测
    anom = compare_experimental_data(
        {"equipment_type": "ael", "u_clean_w_m2k": 800.0, "area_m2": 50.0},
        [{"case_id": "ANOM", "equipment_type": "ael", "primary_flow_m3_h": 40.0, "secondary_flow_m3_h": 40.0, "t_hot_in_c": 90.0, "t_cold_in_c": 20.0, "t_cold_out_c": 70.0, "measured_duty_kw": 2320.0}],
    )
    assert anom["fouling_status"] == "SENSOR_OR_BOUNDARY_ANOMALY"

    # 4. 法定承压声明 (>= 0.1 MPa) 与 Preheater >= 100 kPa 硬拦截
    stat_res = compare_experimental_data(
        {"equipment_type": "ael", "u_clean_w_m2k": 1200.0, "area_m2": 60.0, "design_pressure_mpa": 0.15},
        [{"case_id": "STAT", "equipment_type": "ael", "primary_flow_m3_h": 30.0, "secondary_flow_m3_h": 30.0, "t_hot_in_c": 80.0, "t_cold_in_c": 20.0, "t_cold_out_c": 45.0}],
    )
    assert stat_res["statutory_notice"] is not None and "0.1 MPa" in stat_res["statutory_notice"]

    with pytest.raises(ValueError, match="100 kPa|0.1 MPa"):
        compare_experimental_data(
            {"equipment_type": "preheater", "design_pressure_kpa": 100.0},
            [{"case_id": "PH-OVER", "equipment_type": "preheater", "primary_flow_m3_h": 5000.0, "secondary_flow_m3_h": 4000.0, "t_hot_in_c": 180.0, "t_cold_in_c": 25.0, "t_cold_out_c": 90.0}],
        )

    # 5. R5 负流量 / 第二定律交叉 / >2% 热平衡失配 / 绝对零度拦截
    with pytest.raises(ValueError):
        compare_experimental_data(
            {"equipment_type": "ael"},
            [{"case_id": "NEG-FLOW", "primary_flow_m3_h": -5.0, "secondary_flow_m3_h": 10.0, "t_hot_in_c": 80.0, "t_cold_in_c": 20.0, "t_cold_out_c": 40.0}],
        )
    with pytest.raises(ValueError, match="Second-Law"):
        compare_experimental_data(
            {"equipment_type": "ael"},
            [{"case_id": "CROSS", "primary_flow_m3_h": 20.0, "secondary_flow_m3_h": 20.0, "t_hot_in_c": 70.0, "t_cold_in_c": 20.0, "t_cold_out_c": 75.0}],
        )
    with pytest.raises(ValueError, match="2.0%"):
        compare_experimental_data(
            {"equipment_type": "ael"},
            [{"case_id": "EB-BAD", "primary_flow_m3_h": 20.0, "secondary_flow_m3_h": 20.0, "t_hot_in_c": 80.0, "t_hot_out_c": 60.0, "t_cold_in_c": 20.0, "t_cold_out_c": 50.0}],
        )
    with pytest.raises(ValueError, match="absolute zero"):
        select_corrosion_material(h2o_vol_pct=8.0, so3_ppm_vol=10.0, coldest_wall_temp_c=-280.0)

