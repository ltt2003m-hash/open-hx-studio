"""高湿表冷工况下热力学第二定律与守恒闭环回归测试（Gate 2 Challenger 发现）。

复现问题：
当入口空气相对湿度 > 95%（如 98%~100% RH）且冷水热容量较小（高风量/低水流量）时，
`_solve_wet_outlet_state(..., rh_out_frac=0.95)` 的上界截断导致 `h_out_actual`
人为压低，进而使 `q_total_kw = m_da * (h_in - h_out_actual)` 超越 `q_max_liq`，
造成冷水出口温度高于热空气入口温度（`dt_min < 0`、`s_gen < 0`、`all_passed = False`）。
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from open_hx.thermo import rate_finned_coil

JS_KERNEL_URL = (Path(__file__).resolve().parent.parent / "web" / "js" / "hx_kernel.mjs").as_uri()


@pytest.mark.parametrize("rh_pct", [98.0, 100.0])
def test_wet_coil_high_rh_low_water_flow_obeys_second_law_python(rh_pct: float) -> None:
    """高湿表冷器即使在低冷水流量下也绝不可输出违反热力学第二定律的温度交叉解。"""
    res = rate_finned_coil(
        tube_fluid="chilled_water",
        t_tube_in_c=10.0,
        t_air_in_c=45.0,
        rh_air_in_pct=rh_pct,
        airflow_m3_h=30000.0,
        liquid_flow_m3_h=0.5,
        flow_arrangement="counterflow",
        rows=8,
    )
    audit = res["conservation_audit"]
    assert res["tube_outlet_c"] < res["air_inlet_c"], (
        f"冷水出口 {res['tube_outlet_c']} C 超过热空气入口 {res['air_inlet_c']} C，违反热力学第二定律"
    )
    assert audit["second_law_dt_min_c"] > 0.0
    assert audit["second_law_s_gen_kw_k"] >= -1e-9
    assert audit["all_passed"] is True


@pytest.mark.parametrize("rh_pct", [98.0, 100.0])
def test_wet_coil_high_rh_low_water_flow_obeys_second_law_js(rh_pct: float) -> None:
    """浏览器/Node ESM 内核 `rateFinnedCoil` 必须同步遵守热力学第二定律。"""
    payload = {
        "tube_fluid": "chilled_water",
        "t_tube_in_c": 10.0,
        "t_air_in_c": 45.0,
        "rh_air_in_pct": rh_pct,
        "airflow_m3_h": 30000.0,
        "liquid_flow_m3_h": 0.5,
        "flow_arrangement": "counterflow",
        "rows": 8,
    }
    js_code = (
        f"import * as k from {json.dumps(JS_KERNEL_URL)}; "
        f"console.log(JSON.stringify(k.rateFinnedCoil({json.dumps(payload)})));"
    )
    out = subprocess.check_output(["node", "--input-type=module", "-e", js_code], text=True, encoding="utf-8")
    res = json.loads(out)
    audit = res["conservation_audit"]
    assert res["tube_outlet_c"] < res["air_inlet_c"]
    assert audit["second_law_dt_min_c"] > 0.0
    assert audit["second_law_s_gen_kw_k"] >= -1e-9
    assert audit["all_passed"] is True
