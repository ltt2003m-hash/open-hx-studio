"""R2 Authoritative Literature Physics Benchmarks, Conservation Laws, Cross-Verification (CoolProp/iapws), and Python-ESM Parity."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from open_hx import (
    BENCHMARK_CASES,
    calc_airside_wang_2000,
    calc_epsilon_ntu,
    calc_multi_acid_dew_point,
    calc_shellside_kern,
    calc_thin_wall_precheck,
    calc_tube_vibration_tema,
    calc_tubeside_gnielinski,
    dry_air_properties,
    format_benchmarks_csv,
    format_benchmarks_markdown,
    glycol_freezing_point_c,
    glycol_water_properties,
    if97_hfg_kj_kg,
    if97_psat_mpa,
    if97_region1_water,
    if97_tsat_c,
    moist_air_properties,
    rate_finned_coil,
    run_literature_benchmarks,
    water_properties,
)
from open_hx.cli import main as cli_main
from open_hx.mcp_server import MCP_TOOLS, handle_jsonrpc_message

ROOT = Path(__file__).resolve().parent.parent


def _rel_err_pct(val: float, ref: float) -> float:
    return abs(float(val) - float(ref)) / max(1e-12, abs(float(ref))) * 100.0


def test_zero_heavy_runtime_imports_in_open_hx_src():
    """Ensure src/open_hx runtime modules never import CoolProp, iapws, or numpy."""
    src_dir = ROOT / "src" / "open_hx"
    for py_file in src_dir.glob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        for forbidden in ("import CoolProp", "from CoolProp", "import iapws", "from iapws", "import numpy", "from numpy"):
            assert forbidden not in text, f"Forbidden runtime dependency {forbidden!r} found in {py_file.name}"


def test_if97_region1_and_region4_against_iapws_and_coolprop():
    """Cross-check pure Python IAPWS-IF97 Region 1 & Region 4 against iapws and CoolProp."""
    CoolProp = pytest.importorskip("CoolProp.CoolProp")
    IAPWS97 = pytest.importorskip("iapws").IAPWS97
    points = [
        (5.0, 0.5),
        (26.85, 3.0),
        (90.0, 1.0),
        (180.0, 5.0),
        (280.0, 12.0),
        (340.0, 20.0),
    ]
    for t_c, p_mpa in points:
        t_k = t_c + 273.15
        res = if97_region1_water(t_c, p_mpa)
        st = IAPWS97(T=t_k, P=p_mpa)
        cp_rho = CoolProp.PropsSI("D", "T", t_k, "P", p_mpa * 1e6, "Water")
        cp_cp = CoolProp.PropsSI("Cpmass", "T", t_k, "P", p_mpa * 1e6, "Water") / 1000.0
        cp_h = CoolProp.PropsSI("H", "T", t_k, "P", p_mpa * 1e6, "Water") / 1000.0
        cp_mu = CoolProp.PropsSI("V", "T", t_k, "P", p_mpa * 1e6, "Water")
        cp_k = CoolProp.PropsSI("L", "T", t_k, "P", p_mpa * 1e6, "Water")

        assert _rel_err_pct(res["rho_kg_m3"], st.rho) <= 0.01
        assert _rel_err_pct(res["rho_kg_m3"], cp_rho) <= 0.1
        assert _rel_err_pct(res["cp_kj_kg_k"], st.cp) <= 0.01
        assert _rel_err_pct(res["cp_kj_kg_k"], cp_cp) <= 0.1
        assert _rel_err_pct(res["enthalpy_kj_kg"], st.h) <= 0.01
        assert _rel_err_pct(res["enthalpy_kj_kg"], cp_h) <= 0.1
        assert _rel_err_pct(res["mu_pa_s"], cp_mu) <= 0.1
        assert _rel_err_pct(res["k_w_mk"], cp_k) <= 0.1

    for t_sat in (20.0, 99.9743, 180.0, 300.0):
        st_sat = IAPWS97(T=t_sat + 273.15, x=0.0)
        st_vap = IAPWS97(T=t_sat + 273.15, x=1.0)
        ps = if97_psat_mpa(t_sat)
        assert _rel_err_pct(ps, st_sat.P) <= 0.01
        assert abs(if97_tsat_c(ps) - t_sat) <= 0.01
        assert _rel_err_pct(if97_hfg_kj_kg(t_sat), st_vap.h - st_sat.h) <= 0.1

    # Sub-saturation pressure triggers IF97_SUB_SATURATION warning and strict block
    sub = if97_region1_water(150.0, 0.2)
    assert any(w["code"] == "IF97_SUB_SATURATION" for w in sub["validity_warnings"])
    with pytest.raises(ValueError, match="STRICT_DOMAIN_CHECK_BLOCK"):
        if97_region1_water(150.0, 0.2, strict_domain_check=True)


def test_meg_glycol_and_freeze_boundary_against_coolprop():
    """Verify ASHRAE Ch. 31 / Melinder (2010) MEG 0-60 wt% against CoolProp INCOMP::MEG."""
    CoolProp = pytest.importorskip("CoolProp.CoolProp")
    for wt_pct, temps in ((20.0, (0.0, 40.0, 80.0)), (40.0, (-15.0, 20.0, 80.0)), (55.0, (-30.0, 10.0, 90.0))):
        fluid = f"INCOMP::MEG[{wt_pct / 100.0:.2f}]"
        for t_c in temps:
            t_k = t_c + 273.15
            res = glycol_water_properties(t_c, wt_pct)
            cp_rho = CoolProp.PropsSI("D", "T", t_k, "P", 300000.0, fluid)
            cp_cp = CoolProp.PropsSI("C", "T", t_k, "P", 300000.0, fluid) / 1000.0
            cp_mu = CoolProp.PropsSI("V", "T", t_k, "P", 300000.0, fluid)
            cp_k = CoolProp.PropsSI("L", "T", t_k, "P", 300000.0, fluid)
            assert _rel_err_pct(res["rho_kg_m3"], cp_rho) <= 0.2
            assert _rel_err_pct(res["cp_kj_kg_k"], cp_cp) <= 0.2
            assert _rel_err_pct(res["mu_pa_s"], cp_mu) <= 0.5
            assert _rel_err_pct(res["k_w_mk"], cp_k) <= 0.2

    t_freeze = glycol_freezing_point_c(40.0)
    assert -26.0 <= t_freeze <= -22.0
    # Freezing violation hard block
    with pytest.raises(ValueError, match="GLYCOL_FREEZE_VIOLATION"):
        glycol_water_properties(t_freeze - 0.5, 40.0)
    # Within +2 C safety margin raises BLOCK warning and trips strict_domain_check
    near_frz = glycol_water_properties(t_freeze + 1.5, 40.0)
    assert any(w["code"] == "GLYCOL_FREEZE_MARGIN_LOW" for w in near_frz["validity_warnings"])
    with pytest.raises(ValueError, match="STRICT_DOMAIN_CHECK_BLOCK"):
        glycol_water_properties(t_freeze + 1.5, 40.0, strict_domain_check=True)


def test_ashrae_moist_air_and_variable_dry_air_against_coolprop():
    """Verify Hyland-Wexler moist air & temperature-dependent dry air properties against CoolProp."""
    CoolProp = pytest.importorskip("CoolProp.CoolProp")
    HAPropsSI = pytest.importorskip("CoolProp.HumidAirProp").HAPropsSI
    for t_c in (-20.0, 20.0, 100.0, 250.0):
        t_k = t_c + 273.15
        da = dry_air_properties(t_c, 101.325)
        cp_air = CoolProp.PropsSI("Cpmass", "T", t_k, "P", 101325.0, "Air")
        mu_air = CoolProp.PropsSI("V", "T", t_k, "P", 101325.0, "Air")
        k_air = CoolProp.PropsSI("L", "T", t_k, "P", 101325.0, "Air")
        assert _rel_err_pct(da["cp_j_kg_k"], cp_air) <= 0.1
        assert _rel_err_pct(da["mu_pa_s"], mu_air) <= 0.2
        assert _rel_err_pct(da["k_w_mk"], k_air) <= 0.2

    ma = moist_air_properties(30.0, 60.0, 101.325)
    # Ideal-gas ASHRAE Ch. 1 vs CoolProp real-gas virial enhancement (~0.45% from f_w=1.0044)
    w_cp = HAPropsSI("W", "T", 303.15, "P", 101325.0, "RH", 0.60)
    h_cp = HAPropsSI("Hda", "T", 303.15, "P", 101325.0, "RH", 0.60) / 1000.0
    tdp_cp = HAPropsSI("D", "T", 303.15, "P", 101325.0, "RH", 0.60) - 273.15
    assert _rel_err_pct(ma["humidity_ratio_kg_kg"], w_cp) <= 0.5
    assert _rel_err_pct(ma["enthalpy_kj_kg_da"], h_cp) <= 0.5
    assert abs(ma["dew_point_c"] - tdp_cp) <= 0.15


def test_all_17_literature_benchmarks_and_cli_mcp_interfaces(tmp_path: Path):
    """Run all 17 BENCHMARK_CASES via API, CLI (json/md/csv), and MCP server."""
    assert len(BENCHMARK_CASES) == 17
    rep = run_literature_benchmarks()
    assert rep["total_cases"] == 17
    assert rep["passed_cases"] == 17
    assert rep["all_passed"] is True
    assert rep["mape_pct"] <= 0.5
    assert rep["max_rel_err_pct"] <= 2.0

    required_keys = {
        "case_id", "name", "source_type", "reference", "metric_name",
        "computed", "reference_value", "residual", "rel_err_pct",
        "mape_pct", "max_rel_err_pct", "max_allowed_err_pct",
        "domain_bounds", "in_domain", "physical_consistency_passed", "passed",
    }
    for row in rep["results"]:
        assert required_keys.issubset(row.keys())
        assert row["in_domain"] is True
        assert row["physical_consistency_passed"] is True

    md = format_benchmarks_markdown(rep)
    assert "| BM-01 |" in md and "| BM-14 |" in md and "| BM-17 |" in md
    csv_txt = format_benchmarks_csv(rep)
    assert "BM-01" in csv_txt and "BM-14" in csv_txt and "BM-17" in csv_txt

    out_md = tmp_path / "bench.md"
    assert cli_main(["benchmark", "--format", "md", "--out", str(out_md)]) == 0
    assert out_md.read_text(encoding="utf-8") == md

    out_csv = tmp_path / "bench.csv"
    assert cli_main(["benchmark", "--format", "csv", "--cases", "BM-01,BM-09", "--out", str(out_csv)]) == 0
    assert "BM-01" in out_csv.read_text(encoding="utf-8")
    assert "BM-09" in out_csv.read_text(encoding="utf-8")

    # MCP server has run_literature_benchmarks (18th tool)
    assert any(t["name"] == "run_literature_benchmarks" for t in MCP_TOOLS)
    resp = handle_jsonrpc_message({
        "jsonrpc": "2.0",
        "id": 99,
        "method": "tools/call",
        "params": {"name": "run_literature_benchmarks", "arguments": {"case_ids": ["BM-06", "BM-12"]}},
    })
    assert resp is not None
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert payload["total_cases"] == 2
    assert payload["all_passed"] is True


def test_r2_correlations_conservation_and_strict_domain_blocks():
    """Verify Wang 2000, Kern 1950, Shah-Sekulic, Pettigrew damping, multi-acid spread, and conservation audit."""
    # 1. Shah & Sekulic multi-row cross_counterflow monotonic convergence (no 0.945/0.980 discontinuity)
    eps_seq = [calc_epsilon_ntu(1.8, 0.7, "cross_counterflow", rows=r) for r in (1, 2, 3, 4, 6)]
    assert all(eps_seq[i] < eps_seq[i + 1] for i in range(len(eps_seq) - 1))

    # 2. Wang 2000 coupled into rate_finned_coil + conservation audit
    coil_w = rate_finned_coil(
        finned_length_mm=1000.0,
        finned_height_mm=600.0,
        rows=4,
        tube_pitch_mm=25.4,
        row_pitch_mm=22.0,
        tube_od_mm=9.52,
        tube_wall_mm=0.6,
        tube_material="Copper",
        fin_od_mm=22.0,
        fin_pitch_mm=2.1,
        fin_thickness_mm=0.15,
        fin_material="Copper",
        airflow_m3_h=6500.0,
        t_air_in_c=20.0,
        rh_air_in_pct=50.0,
        tube_fluid="chilled_water",
        t_tube_in_c=7.0,
        liquid_flow_m3_h=6.0,
        air_correlation="wang_2000",
    )
    assert coil_w["air_correlation"] == "wang_2000"
    assert coil_w["conservation_audit"]["all_passed"] is True
    assert coil_w["conservation_audit"]["first_law_rel_err"] <= 1e-6
    assert coil_w["conservation_audit"]["second_law_s_gen_kw_k"] > 0.0

    # 3. Gnielinski (Pr/Pr_w)^0.11 wall correction
    g_iso = calc_tubeside_gnielinski(
        finned_length_mm=1500.0, finned_height_mm=600.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="304", liquid_flow_m3_h=12.0,
    )
    g_heat = calc_tubeside_gnielinski(
        finned_length_mm=1500.0, finned_height_mm=600.0, rows=4, tube_pitch_mm=50.0,
        tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="304", liquid_flow_m3_h=12.0,
        pr_wall=1.8,
    )
    assert g_heat["pr_wall_correction"] > 1.0
    assert g_heat["nusselt_inside"] > g_iso["nusselt_inside"]

    # 4. Acid dew point high-spread warning & strict block
    dp_hi = calc_multi_acid_dew_point(10.0, 800.0)
    assert any(w["code"] == "ACID_DP_SO3_OUT_OF_RANGE" for w in dp_hi["validity_warnings"])
    with pytest.raises(ValueError, match="STRICT_DOMAIN_CHECK_BLOCK"):
        calc_multi_acid_dew_point(10.0, 800.0, strict_domain_check=True)

    # 5. Pettigrew & Taylor gas vs liquid damping & acoustic resonance
    vib_gas = calc_tube_vibration_tema(
        tube_od_mm=25.0, tube_wall_mm=2.0, tube_pitch_mm=34.0, unsupported_span_mm=900.0,
        crossflow_velocity_m_s=15.0, shell_fluid_rho_kg_m3=1.2, tube_fluid_rho_kg_m3=1.2,
        tube_material="304", shell_id_mm=900.0,
    )
    assert vib_gas["damping_breakdown"]["delta_viscous"] == 0.0
    assert vib_gas["damping_breakdown"]["delta_squeeze_film"] == 0.0
    assert vib_gas["acoustic_frequency_hz"] is not None

    # 6. Kern domain warning & strict block
    kern_low = calc_shellside_kern(
        di_mm=500.0, tube_od_mm=25.4, tube_pitch_mm=31.75, baffle_spacing_mm=200.0,
        n_baffles=6, mass_flow_kg_s=0.4, rho_kg_m3=990.0, cp_kj_kg_k=4.18, mu_pa_s=0.0008, k_w_mk=0.63,
    )
    assert any(w["code"] == "KERN_RE_OUT_OF_RANGE" for w in kern_low["validity_warnings"])
    with pytest.raises(ValueError, match="STRICT_DOMAIN_CHECK_BLOCK"):
        calc_shellside_kern(
            di_mm=500.0, tube_od_mm=25.4, tube_pitch_mm=31.75, baffle_spacing_mm=200.0,
            n_baffles=6, mass_flow_kg_s=0.4, rho_kg_m3=990.0, cp_kj_kg_k=4.18, mu_pa_s=0.0008, k_w_mk=0.63,
            strict_domain_check=True,
        )


def test_r2_python_esm_cross_language_parity_1e_6():
    """Verify <= 1e-6 numerical & exact key parity between Python and hx_kernel.mjs for all new R2 functions."""
    py_payload = {
        "if97_r1": if97_region1_water(120.0, 4.0),
        "meg40": glycol_water_properties(10.0, 40.0),
        "dry_air": dry_air_properties(85.0, 101.325),
        "moist_air": moist_air_properties(30.0, 60.0, 101.325),
        "wang": calc_airside_wang_2000(
            tube_od_mm=9.52, tube_pitch_mm=25.4, row_pitch_mm=22.0, fin_od_mm=24.0,
            fin_pitch_mm=2.0, fin_thickness_mm=0.12, rows=4, re_dc=1800.0,
        ),
        "kern": calc_shellside_kern(
            di_mm=540.0, tube_od_mm=25.4, tube_pitch_mm=31.75, baffle_spacing_mm=135.0,
            n_baffles=15, mass_flow_kg_s=28.0, rho_kg_m3=990.0, cp_kj_kg_k=4.18, mu_pa_s=0.00055, k_w_mk=0.64,
        ),
        "coil_wang": rate_finned_coil(
            finned_length_mm=1000.0, finned_height_mm=600.0, rows=4, tube_pitch_mm=25.4,
            row_pitch_mm=22.0, tube_od_mm=9.52, tube_wall_mm=0.6, tube_material="Copper",
            fin_od_mm=22.0, fin_pitch_mm=2.1, fin_thickness_mm=0.15, fin_material="Copper",
            airflow_m3_h=6500.0, t_air_in_c=20.0, rh_air_in_pct=50.0, tube_fluid="hot_water",
            t_tube_in_c=65.0, liquid_flow_m3_h=6.0, glycol_wt_pct=30.0, air_correlation="wang_2000",
        ),
        "dp": calc_multi_acid_dew_point(10.0, 15.0, 1.0, 10.0),
        "vib": calc_tube_vibration_tema(
            tube_od_mm=19.05, tube_wall_mm=1.65, tube_pitch_mm=25.4, unsupported_span_mm=1100.0,
            crossflow_velocity_m_s=1.2, shell_fluid_rho_kg_m3=990.0, tube_material="304",
            shell_id_mm=600.0,
        ),
        "benchmarks": run_literature_benchmarks(),
    }

    js_script = """
import * as k from './web/js/hx_kernel.mjs';
const out = {
  if97_r1: k.if97Region1Water(120.0, 4.0),
  meg40: k.glycolWaterProperties(10.0, 40.0),
  dry_air: k.dryAirProperties(85.0, 101.325),
  moist_air: k.moistAirProperties(30.0, 60.0, 101.325),
  wang: k.calcAirsideWang2000({
    tube_od_mm: 9.52, tube_pitch_mm: 25.4, row_pitch_mm: 22.0, fin_od_mm: 24.0,
    fin_pitch_mm: 2.0, fin_thickness_mm: 0.12, rows: 4, re_dc: 1800.0,
  }),
  kern: k.calcShellsideKern({
    di_mm: 540.0, tube_od_mm: 25.4, tube_pitch_mm: 31.75, baffle_spacing_mm: 135.0,
    n_baffles: 15, mass_flow_kg_s: 28.0, rho_kg_m3: 990.0, cp_kj_kg_k: 4.18, mu_pa_s: 0.00055, k_w_mk: 0.64,
  }),
  coil_wang: k.rateFinnedCoil({
    finned_length_mm: 1000.0, finned_height_mm: 600.0, rows: 4, tube_pitch_mm: 25.4,
    row_pitch_mm: 22.0, tube_od_mm: 9.52, tube_wall_mm: 0.6, tube_material: "Copper",
    fin_od_mm: 22.0, fin_pitch_mm: 2.1, fin_thickness_mm: 0.15, fin_material: "Copper",
    airflow_m3_h: 6500.0, t_air_in_c: 20.0, rh_air_in_pct: 50.0, tube_fluid: "hot_water",
    t_tube_in_c: 65.0, liquid_flow_m3_h: 6.0, glycol_wt_pct: 30.0, air_correlation: "wang_2000",
  }),
  dp: k.calcMultiAcidDewPoint(10.0, 15.0, 1.0, 10.0),
  vib: k.calcTubeVibrationTema({
    tube_od_mm: 19.05, tube_wall_mm: 1.65, tube_pitch_mm: 25.4, unsupported_span_mm: 1100.0,
    crossflow_velocity_m_s: 1.2, shell_fluid_rho_kg_m3: 990.0, tube_material: "304",
    shell_id_mm: 600.0,
  }),
  benchmarks: k.runLiteratureBenchmarks(),
};
console.log(JSON.stringify(out));
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", js_script],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    js_payload = json.loads(proc.stdout)

    def _assert_equal_tree(a, b, path=""):
        if isinstance(a, dict):
            assert isinstance(b, dict), f"Type mismatch at {path}"
            assert set(a.keys()) == set(b.keys()), f"Key mismatch at {path}: {set(a.keys()) ^ set(b.keys())}"
            for key in a:
                _assert_equal_tree(a[key], b[key], f"{path}.{key}")
        elif isinstance(a, list):
            assert isinstance(b, list) and len(a) == len(b), f"List mismatch at {path}"
            for idx, (xa, xb) in enumerate(zip(a, b)):
                _assert_equal_tree(xa, xb, f"{path}[{idx}]")
        elif isinstance(a, (int, float)) and not isinstance(a, bool):
            assert isinstance(b, (int, float)) and not isinstance(b, bool), f"Num type mismatch at {path}"
            tol = max(1e-6, abs(a) * 1e-6)
            assert abs(a - b) <= tol, f"Value mismatch at {path}: py={a} vs js={b}"
        else:
            assert a == b, f"Mismatch at {path}: py={a!r} vs js={b!r}"

    _assert_equal_tree(py_payload, js_payload, "root")


def test_r1_zero_self_inversion_and_static_benchmark_integrity():
    """验证所有 17 个基准参考值静态读取自 JSON 且与 ThermalEquip-Bench 确定性核对一致。"""
    from open_hx.benchmarks import evaluate_thermalequip_item

    static_path = ROOT / "src" / "open_hx" / "data" / "experimental_benchmarks.json"
    static_data = json.loads(static_path.read_text(encoding="utf-8"))["benchmarks"]
    assert set(static_data.keys()) == {f"BM-{i:02d}" for i in range(1, 18)}

    rep = run_literature_benchmarks()
    by_id = {r["case_id"]: r for r in rep["results"]}

    # 检验核心非自反演基准值严格等于静态 JSON 存储值（严禁运行期反算真值）
    assert by_id["BM-01"]["reference_value"] == static_data["BM-01"]["reference_points"][0]["ref_nusselt"]
    assert by_id["BM-03"]["reference_value"] == static_data["BM-03"]["reference_points"][0]["ref_shell_htc_w_m2k"]
    assert by_id["BM-04"]["reference_value"] == static_data["BM-04"]["reference_points"][0]["ref_shell_htc_w_m2k"]
    assert by_id["BM-09"]["reference_value"] == static_data["BM-09"]["region1_table5"][0]["ref_rho_kg_m3"]
    assert by_id["BM-10"]["reference_value"] == static_data["BM-10"]["reference_points"][0]["ref_h_kj_kg_da"]
    assert by_id["BM-12"]["reference_value"] == static_data["BM-12"]["reference_points"][0]["ref_natural_frequency_hz"]
    assert by_id["BM-16"]["details"]["survey_coil_count"] == 12
    assert by_id["BM-17"]["details"]["passed_items"] == 20

    # 条件性全量验证本地 ThermalEquip-Bench 500 题库文件存在与结构完整性
    teb_jsonl = Path(r"C:\Users\lshy\Desktop\网页玛泽路\offsite_geo_v1\repos\ThermalEquip-Bench\data\thermalequip_bench_v1.0.jsonl")
    if teb_jsonl.exists():
        lines = [json.loads(ln) for ln in teb_jsonl.read_text(encoding="utf-8").splitlines() if ln.strip()]
        assert len(lines) == 500
        # 全量验证嵌入的代表性 20 题确定性子集 100% 通过
        for item in static_data["BM-17"]["subset_items"]:
            ev = evaluate_thermalequip_item(item)
            assert ev["passed"] is True, f"ThermalEquip-Bench subset failed: {ev}"

