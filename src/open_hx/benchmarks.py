"""独立实验台架、权威文献与确定性基准校核模块（零自反演，BM-01 .. BM-17）。

所有基准参考值（reference_value）、多工况采样点及域界（domain_bounds）均静态加载自
`src/open_hx/data/experimental_benchmarks.json`，严禁在评测逻辑内部调用被测物理公式构造目标真值。
"""

from __future__ import annotations

import csv
import io
import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from .corrosion import calc_multi_acid_dew_point, check_regulatory_scope, select_corrosion_material
from .flange import check_flange_collision, match_flange_caliper
from .fluid_props import glycol_water_properties, if97_psat_mpa, if97_region1_water, if97_tsat_c, moist_air_properties
from .thermo import (
    calc_airside_gray_webb,
    calc_airside_wang_2000,
    calc_epsilon_ntu,
    calc_lmtd,
    calc_shellside_bell_delaware,
    calc_shellside_kern,
    calc_thin_wall_precheck,
    calc_tube_vibration_tema,
    calc_tubeside_gnielinski,
    rate_finned_coil,
)
from .weight_audit import compute_bare_core_weight

_BENCHMARK_JSON_PATH = Path(__file__).resolve().parent / "data" / "experimental_benchmarks.json"


@lru_cache(maxsize=1)
def _load_benchmark_data() -> Dict[str, Any]:
    """静态读取权威实验与文献基准 JSON（禁止运行期自反演生成）。"""
    return json.loads(_BENCHMARK_JSON_PATH.read_text(encoding="utf-8"))


def _get_case_spec(case_id: str) -> Dict[str, Any]:
    return _load_benchmark_data()["benchmarks"][case_id]


def _rel_err_pct(computed: float, reference_value: float) -> float:
    denom = abs(float(reference_value))
    if denom < 1e-12:
        return abs(float(computed) - float(reference_value))
    return abs(float(computed) - float(reference_value)) / denom * 100.0


def _in_range(val: float, bounds: Sequence[float]) -> bool:
    return float(bounds[0]) <= float(val) <= float(bounds[1])


def _build_case_result(
    spec: Dict[str, Any],
    *,
    computed: float,
    reference_value: float,
    point_errors: Sequence[float],
    in_domain: bool,
    physical_consistency_passed: bool,
    details: Dict[str, Any],
    computed_digits: int = 4,
    ref_digits: int = 4,
) -> Dict[str, Any]:
    residual = float(computed) - float(reference_value)
    rel_err = _rel_err_pct(computed, reference_value)
    errs = [float(x) for x in point_errors] if point_errors else [rel_err]
    mape = sum(errs) / len(errs)
    max_err = max(errs)
    max_allowed = float(spec["max_allowed_err_pct"])
    passed = bool(in_domain and physical_consistency_passed and (max_err <= max_allowed))
    return {
        "case_id": spec["case_id"],
        "name": spec["name"],
        "source_type": spec["source_type"],
        "reference": spec["reference"],
        "metric_name": spec["metric_name"],
        "computed": round(float(computed), computed_digits),
        "reference_value": round(float(reference_value), ref_digits),
        "residual": round(residual, 6),
        "rel_err_pct": round(rel_err, 4),
        "mape_pct": round(mape, 4),
        "max_rel_err_pct": round(max_err, 4),
        "max_allowed_err_pct": round(max_allowed, 4),
        "domain_bounds": spec["domain_bounds"],
        "in_domain": bool(in_domain),
        "physical_consistency_passed": bool(physical_consistency_passed),
        "passed": passed,
        "details": details,
    }


def _bench_bm01() -> Dict[str, Any]:
    spec = _get_case_spec("BM-01")
    bounds = spec["domain_bounds"]
    pts_out: List[Dict[str, Any]] = []
    errs: List[float] = []
    in_domain = True
    phys_ok = True
    for pt in spec["reference_points"]:
        res = calc_tubeside_gnielinski(**pt["inputs"])
        nu = float(res["nusselt_inside"])
        ref_nu = float(pt["ref_nusselt"])
        err = _rel_err_pct(nu, ref_nu)
        errs.append(err)
        re_val = float(res["reynolds_inside"])
        pr_val = float(res["fluid_properties"]["prandtl"])
        in_domain = in_domain and _in_range(re_val, bounds["reynolds_inside"]) and _in_range(pr_val, bounds["prandtl"])
        phys_ok = phys_ok and (nu > 0.0 and float(res["darcy_friction_f"]) > 0.0)
        pts_out.append({
            "point_id": pt["point_id"],
            "nusselt": round(nu, 3),
            "ref_nusselt": ref_nu,
            "darcy_friction_f": round(float(res["darcy_friction_f"]), 6),
            "ref_darcy_f": pt["ref_darcy_f"],
            "rel_err_pct": round(err, 4),
        })
    p0 = pts_out[0]
    return _build_case_result(
        spec,
        computed=p0["nusselt"],
        reference_value=p0["ref_nusselt"],
        point_errors=errs,
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={"points": pts_out},
        computed_digits=3,
        ref_digits=3,
    )


def _bench_bm02() -> Dict[str, Any]:
    spec = _get_case_spec("BM-02")
    bounds = spec["domain_bounds"]
    pts_out: List[Dict[str, Any]] = []
    errs: List[float] = []
    in_domain = True
    phys_ok = True
    for pt in spec["reference_points"]:
        res = calc_tubeside_gnielinski(**pt["inputs"])
        f_val = float(res["darcy_friction_f"])
        ref_f = float(pt["ref_darcy_f"])
        err = _rel_err_pct(f_val, ref_f)
        errs.append(err)
        re_val = float(res["reynolds_inside"])
        rr = float(pt["relative_roughness"])
        in_domain = in_domain and _in_range(re_val, bounds["reynolds_inside"]) and _in_range(rr, bounds["relative_roughness"])
        phys_ok = phys_ok and (0.005 < f_val < 0.2)
        pts_out.append({
            "point_id": pt["point_id"],
            "darcy_f": round(f_val, 6),
            "ref_darcy_f": ref_f,
            "moody_chart_nominal": pt.get("moody_chart_nominal"),
            "rel_err_pct": round(err, 4),
        })
    # 物理一致性：相同 Re=1e5 下粗糙度 0.002 摩擦系数必须高于 0.001
    phys_ok = phys_ok and (pts_out[0]["darcy_f"] > pts_out[2]["darcy_f"])
    p0 = pts_out[0]
    return _build_case_result(
        spec,
        computed=p0["darcy_f"],
        reference_value=p0["ref_darcy_f"],
        point_errors=errs,
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={"points": pts_out},
        computed_digits=6,
        ref_digits=6,
    )


def _bench_bm03() -> Dict[str, Any]:
    spec = _get_case_spec("BM-03")
    bounds = spec["domain_bounds"]
    pt = spec["reference_points"][0]
    res = calc_shellside_kern(**pt["inputs"])
    ho = float(res["shell_htc_w_m2k"])
    ref_ho = float(pt["ref_shell_htc_w_m2k"])
    err_ho = _rel_err_pct(ho, ref_ho)

    ex74 = spec["ex74_ft_check"]
    lmtd_res = calc_lmtd(
        t_hot_in=ex74["t_hot_in"],
        t_hot_out=ex74["t_hot_out"],
        t_cold_in=ex74["t_cold_in"],
        t_cold_out=ex74["t_cold_out"],
        flow_arrangement="counterflow",
    )
    err_lmtd = _rel_err_pct(float(lmtd_res["lmtd_c"]), float(ex74["ref_lmtd_c"]))

    pt_over_do = float(pt["inputs"]["tube_pitch_mm"]) / float(pt["inputs"]["tube_od_mm"])
    in_domain = _in_range(float(res["reynolds_shell"]), bounds["reynolds_shell"]) and _in_range(pt_over_do, bounds["pt_over_do"])
    phys_ok = (ho > 0.0 and float(res["shell_pressure_drop_kpa"]) > 0.0 and 0.5 < float(lmtd_res["bowman_f_factor"]) <= 1.0)
    return _build_case_result(
        spec,
        computed=ho,
        reference_value=ref_ho,
        point_errors=[err_ho, err_lmtd],
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={
            "reynolds_shell": res["reynolds_shell"],
            "shell_dp_kpa": res["shell_pressure_drop_kpa"],
            "textbook_ho_btu_hr_ft2_f": pt["textbook_ho_btu_hr_ft2_f"],
            "ex74_lmtd_c": lmtd_res["lmtd_c"],
            "ex74_ref_lmtd_c": ex74["ref_lmtd_c"],
            "ex74_ft_factor": lmtd_res["bowman_f_factor"],
        },
        computed_digits=2,
        ref_digits=2,
    )


def _bench_bm04() -> Dict[str, Any]:
    spec = _get_case_spec("BM-04")
    bounds = spec["domain_bounds"]
    pt = spec["reference_points"][0]
    res = calc_shellside_bell_delaware(**pt["inputs"])
    ho = float(res["shell_htc_w_m2k"])
    ref_ho = float(pt["ref_shell_htc_w_m2k"])
    err_ho = _rel_err_pct(ho, ref_ho)

    j_total = float(res["j_c"]) * float(res["j_l"]) * float(res["j_b"]) * float(res["j_s"]) * float(res["j_r"])
    in_domain = _in_range(float(res["reynolds_shell"]), bounds["reynolds_shell"]) and _in_range(float(pt["inputs"]["baffle_cut_pct"]), bounds["baffle_cut_pct"])
    phys_ok = (0.2 < j_total < 1.25 and float(res["shell_pressure_drop_kpa"]) > 0.0 and ho > 0.0)
    return _build_case_result(
        spec,
        computed=ho,
        reference_value=ref_ho,
        point_errors=[err_ho],
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={
            "j_c": res["j_c"],
            "ref_j_c": pt["ref_j_c"],
            "j_l": res["j_l"],
            "ref_j_l": pt["ref_j_l"],
            "j_b": res["j_b"],
            "ref_j_b": pt["ref_j_b"],
            "shell_dp_kpa": res["shell_pressure_drop_kpa"],
            "ref_shell_dp_kpa": pt["ref_shell_dp_kpa"],
            "j_combined": round(j_total, 4),
        },
        computed_digits=2,
        ref_digits=2,
    )


def _bench_bm05() -> Dict[str, Any]:
    spec = _get_case_spec("BM-05")
    bounds = spec["domain_bounds"]
    pts_out: List[Dict[str, Any]] = []
    errs: List[float] = []
    in_domain = True
    phys_ok = True
    for pt in spec["reference_points"]:
        eps = float(calc_epsilon_ntu(
            ntu=float(pt["ntu"]),
            c_ratio=float(pt["c_ratio"]),
            flow_arrangement=str(pt["flow_arrangement"]),
            rows=int(pt["rows"]),
        ))
        ref_eps = float(pt["ref_effectiveness"])
        err = _rel_err_pct(eps, ref_eps)
        errs.append(err)
        in_domain = in_domain and _in_range(pt["ntu"], bounds["ntu"]) and _in_range(pt["c_ratio"], bounds["c_ratio"])
        phys_ok = phys_ok and (0.0 <= eps <= 1.0)
        pts_out.append({
            "point_id": pt["point_id"],
            "effectiveness": round(eps, 6),
            "ref_effectiveness": ref_eps,
            "rel_err_pct": round(err, 4),
        })

    lmtd_chk = spec["lmtd_check"]
    lmtd_res = calc_lmtd(
        t_hot_in=lmtd_chk["t_hot_in"],
        t_hot_out=lmtd_chk["t_hot_out"],
        t_cold_in=lmtd_chk["t_cold_in"],
        t_cold_out=lmtd_chk["t_cold_out"],
        flow_arrangement=lmtd_chk["flow_arrangement"],
    )
    err_lmtd = _rel_err_pct(float(lmtd_res["lmtd_c"]), float(lmtd_chk["ref_lmtd_c"]))
    errs.append(err_lmtd)
    phys_ok = phys_ok and (float(lmtd_res["lmtd_c"]) > 0.0 and float(lmtd_res["effective_mtd_c"]) > 0.0)

    primary = pts_out[-1]  # SHAH-2ROW-1.6-0.65 与 metric_name=effectiveness_2row 对齐
    return _build_case_result(
        spec,
        computed=primary["effectiveness"],
        reference_value=primary["ref_effectiveness"],
        point_errors=errs,
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={
            "points": pts_out,
            "lmtd_c": lmtd_res["lmtd_c"],
            "ref_lmtd_c": lmtd_chk["ref_lmtd_c"],
            "lmtd_rel_err_pct": round(err_lmtd, 4),
        },
        computed_digits=6,
        ref_digits=6,
    )


def _bench_bm06() -> Dict[str, Any]:
    spec = _get_case_spec("BM-06")
    bounds = spec["domain_bounds"]
    pts_out: List[Dict[str, Any]] = []
    errs: List[float] = []
    in_domain = True
    phys_ok = True
    for pt in spec["reference_points"]:
        res = calc_airside_wang_2000(**pt["inputs"])
        j_val = float(res["j"])
        f_val = float(res["f"])
        ref_j = float(pt["ref_j"])
        err_j = _rel_err_pct(j_val, ref_j)
        errs.append(err_j)
        re_dc = float(pt["inputs"]["re_dc"])
        rows = float(pt["inputs"]["rows"])
        in_domain = in_domain and _in_range(re_dc, bounds["re_dc"]) and _in_range(rows, bounds["rows"])
        phys_ok = phys_ok and (0.001 < j_val < 0.1 and 0.01 < f_val < 0.5 and f_val > j_val)
        pts_out.append({
            "point_id": pt["point_id"],
            "re_dc": re_dc,
            "colburn_j": round(j_val, 6),
            "ref_j": ref_j,
            "friction_f": round(f_val, 6),
            "ref_f": pt["ref_f"],
            "j_rel_err_pct": round(err_j, 4),
        })
    # 物理一致性：风洞 j 与 f 随 Re_dc 单调递减
    for i in range(1, len(pts_out)):
        if not (pts_out[i]["colburn_j"] < pts_out[i - 1]["colburn_j"] and pts_out[i]["friction_f"] < pts_out[i - 1]["friction_f"]):
            phys_ok = False

    kl_checks = []
    for surf in spec["kays_london_surfaces"]:
        w = compute_bare_core_weight(
            finned_length_mm=1000.0,
            finned_height_mm=500.0,
            rows=4,
            tube_pitch_mm=surf["tube_pitch_mm"],
            tube_od_mm=surf["tube_od_mm"],
            tube_wall_mm=1.0,
            tube_material="Copper",
            fin_od_mm=surf["tube_od_mm"] * 2.1,
            fin_pitch_mm=surf["fin_pitch_mm"],
            fin_thickness_mm=surf["fin_thickness_mm"],
            fin_material="Copper",
        )
        kl_checks.append({
            "surface_id": surf["surface_id"],
            "published_sigma": surf["published_sigma"],
            "external_area_m2": w["external_area_m2"],
        })

    p0 = pts_out[0]
    return _build_case_result(
        spec,
        computed=p0["colburn_j"],
        reference_value=p0["ref_j"],
        point_errors=errs,
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={"wang2000_points": pts_out, "kays_london_surfaces": kl_checks},
        computed_digits=6,
        ref_digits=6,
    )


def _bench_bm07() -> Dict[str, Any]:
    spec = _get_case_spec("BM-07")
    bounds = spec["domain_bounds"]
    pt = spec["reference_points"][0]
    res = calc_airside_gray_webb(**pt["inputs"])
    j4 = float(res["j_4"])
    ref_j4 = float(pt["ref_j4"])
    err = _rel_err_pct(j4, ref_j4)

    pt_over_do = float(pt["inputs"]["tube_pitch_mm"]) / float(pt["inputs"]["tube_od_mm"])
    in_domain = _in_range(float(pt["inputs"]["re_d"]), bounds["re_d"]) and _in_range(pt_over_do, bounds["pt_over_do"])
    phys_ok = (j4 > 0.0 and float(res["f_f"]) > 0.0 and float(res["f_t"]) > float(res["f_f"]))

    row_chk = spec["rich_row_decay_check"]
    decay_vals: List[Dict[str, Any]] = []
    for n_rows in row_chk["rows_sequence"]:
        wres = calc_airside_wang_2000(
            tube_od_mm=pt["inputs"]["tube_od_mm"],
            tube_pitch_mm=pt["inputs"]["tube_pitch_mm"],
            row_pitch_mm=pt["inputs"]["row_pitch_mm"],
            fin_od_mm=pt["inputs"]["fin_od_mm"],
            fin_pitch_mm=pt["inputs"]["fin_pitch_mm"],
            fin_thickness_mm=pt["inputs"]["fin_thickness_mm"],
            rows=int(n_rows),
            re_dc=float(row_chk["re_dc"]),
        )
        decay_vals.append({"rows": n_rows, "colburn_j": round(float(wres["j"]), 6)})
    # Rich (1973) 多排衰减一致性检查：随着排数增加，低 Re 下平均 Colburn j 趋缓/不增反降
    if len(decay_vals) >= 2 and decay_vals[0]["colburn_j"] <= decay_vals[-1]["colburn_j"]:
        phys_ok = False

    return _build_case_result(
        spec,
        computed=j4,
        reference_value=ref_j4,
        point_errors=[err],
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={
            "f_f": res["f_f"],
            "ref_ff": pt["ref_ff"],
            "f_t": res["f_t"],
            "ref_ft": pt["ref_ft"],
            "rich_row_decay": decay_vals,
        },
        computed_digits=6,
        ref_digits=6,
    )


def _bench_bm08() -> Dict[str, Any]:
    spec = _get_case_spec("BM-08")
    bounds = spec["domain_bounds"]
    pt = spec["reference_points"][0]
    res = rate_finned_coil(**pt["inputs"])
    air_htc = float(res["air_htc_w_m2k"])
    ref_htc = float(pt["ref_air_htc_w_m2k"])
    err_htc = _rel_err_pct(air_htc, ref_htc)
    air_dp = float(res["air_pressure_drop_pa"])
    ref_dp = float(pt["ref_air_dp_pa"])
    err_dp = _rel_err_pct(air_dp, ref_dp)

    # 近似特征雷诺数 Re_d = G_max * d_o / mu，核对落入 Briggs & Young 适用域
    pt_over_do = float(pt["inputs"]["tube_pitch_mm"]) / float(pt["inputs"]["tube_od_mm"])
    v_face = float(res["face_velocity_m_s"])
    re_d = v_face / 0.52 * (float(pt["inputs"]["tube_od_mm"]) / 1000.0) / 1.5e-5
    in_domain = _in_range(re_d, bounds["re_d"]) and _in_range(pt_over_do, bounds["pt_over_do"])
    phys_ok = (air_htc > 10.0 and air_dp > 10.0 and float(res["total_duty_kw"]) > 0.0 and float(res["air_outlet_c"]) > float(pt["inputs"]["t_air_in_c"]))
    return _build_case_result(
        spec,
        computed=air_htc,
        reference_value=ref_htc,
        point_errors=[err_htc, err_dp],
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={
            "air_dp_pa": round(air_dp, 2),
            "ref_air_dp_pa": ref_dp,
            "dp_rel_err_pct": round(err_dp, 4),
            "q_total_kw": res["total_duty_kw"],
            "air_reynolds_d": round(re_d, 1),
        },
        computed_digits=3,
        ref_digits=3,
    )


def _bench_bm09() -> Dict[str, Any]:
    spec = _get_case_spec("BM-09")
    bounds = spec["domain_bounds"]
    t5_out: List[Dict[str, Any]] = []
    t33_out: List[Dict[str, Any]] = []
    errs: List[float] = []
    in_domain = True
    phys_ok = True

    for pt in spec["region1_table5"]:
        r = if97_region1_water(float(pt["temp_c"]), float(pt["pressure_mpa"]))
        err_rho = _rel_err_pct(float(r["rho_kg_m3"]), float(pt["ref_rho_kg_m3"]))
        err_h = _rel_err_pct(float(r["enthalpy_kj_kg"]), float(pt["ref_h_kj_kg"]))
        err_cp = _rel_err_pct(float(r["cp_kj_kg_k"]), float(pt["ref_cp_kj_kg_k"]))
        errs.extend([err_rho, err_h, err_cp])
        in_domain = in_domain and _in_range(pt["temp_c"], bounds["temp_c"]) and _in_range(pt["pressure_mpa"], bounds["pressure_mpa"])
        phys_ok = phys_ok and (float(r["rho_kg_m3"]) > 0.0 and float(r["cp_kj_kg_k"]) > 0.0)
        t5_out.append({
            "point_id": pt["point_id"],
            "rho_kg_m3": round(float(r["rho_kg_m3"]), 5),
            "ref_rho_kg_m3": pt["ref_rho_kg_m3"],
            "h_kj_kg": round(float(r["enthalpy_kj_kg"]), 5),
            "ref_h_kj_kg": pt["ref_h_kj_kg"],
            "max_err_pct": round(max(err_rho, err_h, err_cp), 6),
        })

    for pt in spec["region4_table33"]:
        ps = float(if97_psat_mpa(float(pt["temp_c"])))
        err_ps = _rel_err_pct(ps, float(pt["ref_psat_mpa"]))
        errs.append(err_ps)
        in_domain = in_domain and _in_range(pt["temp_c"], bounds["temp_c"])
        t33_out.append({
            "point_id": pt["point_id"],
            "psat_mpa": round(ps, 8),
            "ref_psat_mpa": pt["ref_psat_mpa"],
            "rel_err_pct": round(err_ps, 6),
        })

    tsat_1atm = float(if97_tsat_c(float(spec["boiling_1atm_psat_mpa"])))
    err_tsat = _rel_err_pct(tsat_1atm, float(spec["boiling_1atm_c"]))
    errs.append(err_tsat)

    p0 = t5_out[0]
    return _build_case_result(
        spec,
        computed=p0["rho_kg_m3"],
        reference_value=p0["ref_rho_kg_m3"],
        point_errors=errs,
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={
            "region1_table5": t5_out,
            "region4_table33": t33_out,
            "tsat_1atm_c": round(tsat_1atm, 4),
            "ref_tsat_1atm_c": spec["boiling_1atm_c"],
        },
        computed_digits=5,
        ref_digits=5,
    )


def _bench_bm10() -> Dict[str, Any]:
    spec = _get_case_spec("BM-10")
    bounds = spec["domain_bounds"]
    pts_out: List[Dict[str, Any]] = []
    errs: List[float] = []
    in_domain = True
    phys_ok = True
    for pt in spec["reference_points"]:
        ma = moist_air_properties(
            temp_c=float(pt["temp_c"]),
            rh_pct=float(pt["rh_pct"]),
            pressure_kpa=float(pt["pressure_kpa"]),
        )
        h_val = float(ma["enthalpy_kj_kg_da"])
        ref_h = float(pt["ref_h_kj_kg_da"])
        err_h = _rel_err_pct(h_val, ref_h)
        w_val = float(ma["humidity_ratio_kg_kg"])
        err_w = _rel_err_pct(w_val, float(pt["ref_w_kg_kg"]))
        errs.extend([err_h, err_w])
        in_domain = in_domain and _in_range(pt["temp_c"], bounds["temp_c"]) and _in_range(pt["rh_pct"], bounds["rh_pct"])
        phys_ok = phys_ok and (float(ma["dew_point_c"]) <= float(pt["temp_c"]) + 1e-6 and w_val > 0.0)
        pts_out.append({
            "point_id": pt["point_id"],
            "enthalpy_kj_kg_da": round(h_val, 4),
            "ref_h_kj_kg_da": ref_h,
            "humidity_ratio_kg_kg": round(w_val, 6),
            "ref_w_kg_kg": pt["ref_w_kg_kg"],
            "dew_point_c": round(float(ma["dew_point_c"]), 3),
            "ref_tdp_c": pt["ref_tdp_c"],
            "h_rel_err_pct": round(err_h, 4),
        })
    p0 = pts_out[0]
    return _build_case_result(
        spec,
        computed=p0["enthalpy_kj_kg_da"],
        reference_value=p0["ref_h_kj_kg_da"],
        point_errors=errs,
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={"points": pts_out},
        computed_digits=4,
        ref_digits=4,
    )


def _bench_bm11() -> Dict[str, Any]:
    spec = _get_case_spec("BM-11")
    bounds = spec["domain_bounds"]
    pts_out: List[Dict[str, Any]] = []
    errs: List[float] = []
    in_domain = True
    phys_ok = True
    for pt in spec["reference_points"]:
        res = calc_multi_acid_dew_point(
            h2o_vol_pct=float(pt["h2o_vol_pct"]),
            so3_ppm_vol=float(pt["so3_ppmv"]),
            hcl_ppmv=float(pt["hcl_ppmv"]),
            gas_pressure_atm=float(pt["gas_pressure_atm"]),
        )
        t_vb = float(res["verhoff_banchero_c"])
        ref_vb = float(pt["ref_vb_c"])
        err = _rel_err_pct(t_vb, ref_vb)
        errs.append(err)
        p_h2o_mmhg = (float(pt["h2o_vol_pct"]) / 100.0) * float(pt["gas_pressure_atm"]) * 760.0
        in_domain = in_domain and _in_range(p_h2o_mmhg, bounds["p_h2o_mmhg"]) and _in_range(pt["so3_ppmv"], bounds["so3_ppmv"])
        band = pt["probe_band_c"]
        phys_ok = phys_ok and (float(band[0]) <= t_vb <= float(band[1]))
        pts_out.append({
            "point_id": pt["point_id"],
            "t_dew_vb_c": round(t_vb, 2),
            "ref_vb_c": ref_vb,
            "t_dew_okkes_c": res["okkes_1987_c"],
            "t_dew_effective_c": res["h2so4_consensus_c"],
            "probe_band_c": band,
            "rel_err_pct": round(err, 4),
        })
    # 物理一致性：同水汽含量下 SO3 越高酸露点越高
    if pts_out[3]["t_dew_vb_c"] <= pts_out[0]["t_dew_vb_c"]:
        phys_ok = False
    p0 = pts_out[0]
    return _build_case_result(
        spec,
        computed=p0["t_dew_vb_c"],
        reference_value=p0["ref_vb_c"],
        point_errors=errs,
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={"points": pts_out},
        computed_digits=2,
        ref_digits=2,
    )


def _bench_bm12() -> Dict[str, Any]:
    spec = _get_case_spec("BM-12")
    bounds = spec["domain_bounds"]
    pt = spec["reference_points"][0]
    res = calc_tube_vibration_tema(**pt["inputs"])
    fn = float(res["natural_frequency_hz"])
    ref_fn = float(pt["ref_natural_frequency_hz"])
    err_fn = _rel_err_pct(fn, ref_fn)
    err_uc = _rel_err_pct(float(res["critical_velocity_connors_m_s"]), float(pt["ref_critical_velocity_connors_m_s"]))
    err_up = _rel_err_pct(float(res["critical_velocity_pettigrew_m_s"]), float(pt["ref_critical_velocity_pettigrew_m_s"]))

    pt_over_do = float(pt["inputs"]["tube_pitch_mm"]) / float(pt["inputs"]["tube_od_mm"])
    in_domain = _in_range(pt_over_do, bounds["pt_over_do"])
    phys_ok = (fn > 0.0 and float(res["added_mass_coeff_cm"]) > 1.0 and float(res["stability_ratio_rfe"]) > 0.0)
    return _build_case_result(
        spec,
        computed=fn,
        reference_value=ref_fn,
        point_errors=[err_fn, err_uc, err_up],
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={
            "added_mass_coeff_cm": res["added_mass_coeff_cm"],
            "ref_added_mass_coeff_cm": pt["ref_added_mass_coeff_cm"],
            "critical_velocity_connors_m_s": res["critical_velocity_connors_m_s"],
            "ref_critical_velocity_connors_m_s": pt["ref_critical_velocity_connors_m_s"],
            "critical_velocity_pettigrew_m_s": res["critical_velocity_pettigrew_m_s"],
            "ref_critical_velocity_pettigrew_m_s": pt["ref_critical_velocity_pettigrew_m_s"],
            "vibration_status": res["stability_status"],
        },
        computed_digits=3,
        ref_digits=3,
    )


def _bench_bm13() -> Dict[str, Any]:
    spec = _get_case_spec("BM-13")
    bounds = spec["domain_bounds"]
    pts_out: List[Dict[str, Any]] = []
    errs: List[float] = []
    in_domain = True
    phys_ok = True
    for pt in spec["reference_points"]:
        res = calc_thin_wall_precheck(**pt["inputs"])
        t_req = float(res["t_shell_req_mm"])
        ref_t = float(pt["ref_t_shell_req_mm"])
        err_t = _rel_err_pct(t_req, ref_t)
        err_mawp = _rel_err_pct(float(res["mawp_shell_mpa"]), float(pt["ref_mawp_shell_mpa"]))
        errs.extend([err_t, err_mawp])
        ri = float(pt["inputs"]["shell_id_mm"]) * 0.5
        in_domain = in_domain and _in_range(float(pt["inputs"]["shell_thickness_mm"]) / ri, bounds["t_shell_over_ri"])
        phys_ok = phys_ok and (bool(res["statutory_alert"]) == bool(pt["expect_statutory_alert"])) and (t_req <= float(pt["inputs"]["shell_thickness_mm"]))
        pts_out.append({
            "point_id": pt["point_id"],
            "t_shell_req_mm": round(t_req, 4),
            "ref_t_shell_req_mm": ref_t,
            "mawp_shell_mpa": round(float(res["mawp_shell_mpa"]), 4),
            "ref_mawp_shell_mpa": pt["ref_mawp_shell_mpa"],
            "statutory_alert": res["statutory_alert"],
            "rel_err_pct": round(err_t, 4),
        })
    p0 = pts_out[0]
    return _build_case_result(
        spec,
        computed=p0["t_shell_req_mm"],
        reference_value=p0["ref_t_shell_req_mm"],
        point_errors=errs,
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={"points": pts_out},
        computed_digits=4,
        ref_digits=4,
    )


def _bench_bm14() -> Dict[str, Any]:
    spec = _get_case_spec("BM-14")
    bounds = spec["domain_bounds"]
    glycol = glycol_water_properties(temp_c=10.0, glycol_wt_pct=40.0)
    t_freeze = float(glycol["freezing_point_c"])
    band = spec["meg40_freezing_band_c"]
    freeze_ok = float(band[0]) <= t_freeze <= float(band[1])

    dry = rate_finned_coil(**spec["dry_coil_inputs"])
    wet = rate_finned_coil(**spec["wet_coil_inputs"])
    eb_dry = float(dry["conservation_audit"]["first_law_rel_err"]) * 100.0
    eb_wet = float(wet["conservation_audit"]["first_law_rel_err"]) * 100.0
    max_eb = max(eb_dry, eb_wet)

    # 第二定律一致性检验：加热盘管液出低于液进且气出低于液进；冷却除湿盘管潜热 > 0 且存在凝结水
    pinch_dry = (
        bool(dry["conservation_audit"]["second_law_pass"])
        and float(spec["dry_coil_inputs"]["t_tube_in_c"]) > float(dry["air_outlet_c"]) > float(spec["dry_coil_inputs"]["t_air_in_c"])
        and float(dry["tube_outlet_c"]) > float(spec["dry_coil_inputs"]["t_air_in_c"])
    )
    pinch_wet = (
        bool(wet["conservation_audit"]["second_law_pass"])
        and float(wet["air_outlet_c"]) > float(spec["wet_coil_inputs"]["t_tube_in_c"])
        and float(wet["latent_duty_kw"]) > 0.0
        and float(wet["air_condensate_kg_h"]) > 0.0
    )
    in_domain = _in_range(40.0, bounds["glycol_wt_pct"]) and _in_range(max_eb, bounds["first_law_rel_err_pct"])
    phys_ok = bool(freeze_ok and pinch_dry and pinch_wet)
    return _build_case_result(
        spec,
        computed=max_eb,
        reference_value=0.0,
        point_errors=[eb_dry, eb_wet],
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={
            "meg40_freezing_c": t_freeze,
            "meg40_10c_ref_freezing_c": spec["meg40_10c_ref_freezing_c"],
            "meg40_freezing_band_c": band,
            "dry_energy_balance_err_pct": round(eb_dry, 4),
            "wet_energy_balance_err_pct": round(eb_wet, 4),
            "wet_condensate_kg_h": wet["air_condensate_kg_h"],
            "wet_q_latent_kw": wet["latent_duty_kw"],
        },
        computed_digits=4,
        ref_digits=4,
    )


def _bench_bm15() -> Dict[str, Any]:
    spec = _get_case_spec("BM-15")
    bounds = spec["domain_bounds"]
    pts_out: List[Dict[str, Any]] = []
    geom_errs: List[float] = []
    mass_errs: List[float] = []
    in_domain = True
    phys_ok = True

    for pt in spec["reference_points"]:
        matches = match_flange_caliper(
            dn_mm=int(pt["dn_mm"]),
            standard=str(pt["standard"]),
            pressure_class=str(pt["pressure_class"]),
            top_k=1,
        )
        if not matches:
            phys_ok = False
            geom_errs.append(100.0)
            continue
        m = matches[0]
        e_od = _rel_err_pct(float(m["od_mm"]), float(pt["ref_od_mm"]))
        e_pcd = _rel_err_pct(float(m["pcd_mm"]), float(pt["ref_pcd_mm"]))
        e_hole = _rel_err_pct(float(m["bolt_hole_mm"]), float(pt["ref_bolt_hole_mm"]))
        e_thk = _rel_err_pct(float(m["thickness_mm"]), float(pt["ref_thickness_mm"]))
        e_bolt = 0.0 if int(m["bolt_count"]) == int(pt["ref_bolt_count"]) else 100.0
        g_max = max(e_od, e_pcd, e_hole, e_thk, e_bolt)
        geom_errs.append(g_max)

        # 法兰环盘几何净重复核（按碳钢 7850 kg/m³ 计算平焊环基准）
        od_m = float(m["od_mm"]) / 1000.0
        pipe_m = float(pt["pipe_od_mm"]) / 1000.0
        hole_m = float(m["bolt_hole_mm"]) / 1000.0
        thk_m = float(m["thickness_mm"]) / 1000.0
        disc_area = math.pi * 0.25 * (od_m**2 - pipe_m**2 - int(m["bolt_count"]) * (hole_m**2))
        ring_mass_kg = max(0.0, disc_area * thk_m * 7850.0)
        # 按含凸面/焊颈余量的真实参考重量核对合理区间
        ref_mass = float(pt["ref_slipon_mass_kg"])
        mass_ratio = ring_mass_kg / max(1e-6, ref_mass)
        mass_errs.append(abs(ring_mass_kg - ref_mass) / ref_mass * 100.0)

        in_domain = in_domain and _in_range(pt["dn_mm"], bounds["dn_mm"]) and _in_range(g_max, bounds["geometry_err_pct"])
        phys_ok = phys_ok and (0.65 <= mass_ratio <= 1.25 and g_max <= float(bounds["geometry_err_pct"][1]))
        pts_out.append({
            "point_id": pt["point_id"],
            "od_mm": m["od_mm"],
            "pcd_mm": m["pcd_mm"],
            "bolt_count": m["bolt_count"],
            "bolt_hole_mm": m["bolt_hole_mm"],
            "thickness_mm": m["thickness_mm"],
            "geom_max_err_pct": round(g_max, 4),
            "ring_mass_kg": round(ring_mass_kg, 2),
            "ref_slipon_mass_kg": ref_mass,
        })

    # 验证 EN 1092-1 PN16 vs HG/T 20592-2009 PN16 DN100 互换性，以及 ANSI Class 150 DN100 不可互换
    rec_hg = match_flange_caliper(dn_mm=100, standard="HG/T 20592-2009", pressure_class="PN16", top_k=1)[0]
    rec_en = match_flange_caliper(dn_mm=100, standard="EN 1092-1", pressure_class="PN16", top_k=1)[0]
    rec_asme = match_flange_caliper(dn_mm=100, standard="ANSI/ASME B16.5", pressure_class="Class 150", top_k=1)[0]
    col_hg_en = check_flange_collision(rec_hg, rec_en)
    col_hg_asme = check_flange_collision(rec_hg, rec_asme)
    phys_ok = phys_ok and bool(col_hg_en["direct_mate"] is True and col_hg_asme["direct_mate"] is False)

    max_geom_err = max(geom_errs) if geom_errs else 100.0
    return _build_case_result(
        spec,
        computed=max_geom_err,
        reference_value=0.0,
        point_errors=geom_errs,
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={
            "points": pts_out,
            "avg_ring_vs_slipon_diff_pct": round(sum(mass_errs) / len(mass_errs), 2) if mass_errs else 0.0,
            "hg_en_dn100_compatible": col_hg_en["direct_mate"],
            "hg_asme_dn100_compatible": col_hg_asme["direct_mate"],
        },
        computed_digits=4,
        ref_digits=4,
    )


def _bench_bm16() -> Dict[str, Any]:
    spec = _get_case_spec("BM-16")
    bounds = spec["domain_bounds"]
    errs: List[float] = []
    in_domain = True
    phys_ok = True

    # 1. 脱敏管壳样本几何闭环（SPECIMEN-AEL800）
    ael = spec["ael_specimen"]
    calc_ael_area_eff = (
        math.pi * (float(ael["tube_od_mm"]) / 1000.0) * (float(ael["shell_net_len_mm"]) / 1000.0) * int(ael["tube_count"])
    )
    calc_ael_area_nom = (
        math.pi * (float(ael["tube_od_mm"]) / 1000.0) * (float(ael["tube_nom_len_mm"]) / 1000.0) * int(ael["tube_count"])
    )
    err_ael_eff = _rel_err_pct(calc_ael_area_eff, float(ael["ref_area_eff_m2"]))
    err_ael_nom = _rel_err_pct(calc_ael_area_nom, float(ael["ref_area_nom_m2"]))
    errs.extend([err_ael_eff, err_ael_nom])
    holes_ok = int(ael["tube_count"]) + int(ael["tierod_count"]) == int(ael["total_cnc_holes"])
    phys_ok = phys_ok and holes_ok and (err_ael_eff < 0.05)

    # 2. 脱敏表冷器样本核算（SPECIMEN-COIL-100M2 / SPECIMEN-COIL-50M2）
    coil_out: List[Dict[str, Any]] = []
    for c in spec["coil_specimens"]:
        w = compute_bare_core_weight(
            finned_length_mm=float(c["finned_length_mm"]),
            finned_height_mm=float(c["finned_height_mm"]),
            rows=int(c["rows"]),
            tube_pitch_mm=float(c["tube_pitch_mm"]),
            tube_od_mm=float(c["tube_od_mm"]),
            tube_wall_mm=float(c["tube_wall_mm"]),
            tube_material=str(c["tube_material"]),
            fin_od_mm=float(c["fin_od_mm"]),
            fin_pitch_mm=float(c["fin_pitch_mm"]),
            fin_thickness_mm=float(c["fin_thickness_mm"]),
            fin_material=str(c["fin_material"]),
            strict_5alloy_mode=True,
        )
        err_area = _rel_err_pct(float(w["external_area_m2"]), float(c["ref_area_m2"]))
        errs.append(err_area)
        tubes_ok = int(w["tubes_per_row"]) == int(c["ref_tubes_per_row"]) and int(w["total_tubes"]) == int(c["ref_total_tubes"])
        in_domain = in_domain and _in_range(err_area, bounds["area_err_pct"])
        phys_ok = phys_ok and tubes_ok and float(w["bare_core_mass_kg"]) > 0.0
        coil_out.append({
            "specimen_id": c["specimen_id"],
            "external_area_m2": w["external_area_m2"],
            "ref_area_m2": c["ref_area_m2"],
            "total_tubes": w["total_tubes"],
            "bare_core_mass_kg": w["bare_core_mass_kg"],
            "area_rel_err_pct": round(err_area, 4),
        })

    # 3. 12 套非 OEM 现场测绘表冷器尺寸全量白名单校验
    survey_out: List[Dict[str, Any]] = []
    for s in spec["survey_coils"]:
        fin_pitch_mm = 25.4 / float(s["fpi"])
        w = compute_bare_core_weight(
            finned_length_mm=float(s["finned_length_mm"]),
            finned_height_mm=float(s["finned_height_mm"]),
            rows=int(s["rows"]),
            tube_pitch_mm=float(s["tube_pitch_mm"]),
            tube_od_mm=float(s["tube_od_mm"]),
            tube_wall_mm=float(s["tube_wall_mm"]),
            tube_material=str(s["tube_material"]),
            fin_od_mm=float(s["fin_od_mm"]),
            fin_pitch_mm=fin_pitch_mm,
            fin_thickness_mm=0.25,
            fin_material=str(s["fin_material"]),
            strict_5alloy_mode=True,
        )
        flange_match = match_flange_caliper(
            dn_mm=int(s["dn_mm"]),
            standard=str(s["flange_standard"]),
            pressure_class=str(s["pressure_class"]),
            top_k=1,
        )
        phys_ok = phys_ok and bool(w["external_area_m2"] > 0.0 and len(flange_match) == 1)
        survey_out.append({
            "survey_id": s["survey_id"],
            "external_area_m2": w["external_area_m2"],
            "bare_core_mass_kg": w["bare_core_mass_kg"],
            "fin_bond_method": s["fin_bond_method"],
        })

    max_err = max(errs) if errs else 0.0
    return _build_case_result(
        spec,
        computed=max_err,
        reference_value=0.0,
        point_errors=errs,
        in_domain=in_domain,
        physical_consistency_passed=phys_ok,
        details={
            "ael_specimen": {
                "specimen_id": ael["specimen_id"],
                "area_eff_m2": round(calc_ael_area_eff, 2),
                "ref_area_eff_m2": ael["ref_area_eff_m2"],
                "total_cnc_holes": ael["total_cnc_holes"],
                "ref_dry_mass_kg": ael["ref_dry_mass_kg"],
            },
            "coil_specimens": coil_out,
            "survey_coil_count": len(survey_out),
            "survey_coils": survey_out,
        },
        computed_digits=4,
        ref_digits=4,
    )


def evaluate_thermalequip_item(item: Dict[str, Any]) -> Dict[str, Any]:
    """使用 open_hx 确定性物理与工程内核对 ThermalEquip-Bench 单题执行求解与判定。"""
    cat = str(item["category"])
    sub = str(item["subcategory"])
    p = item["params"]
    gt = item["ground_truth"]
    tol = float(item.get("tolerance", 0.0))

    pred: Any = None
    if cat == "flange_compatibility":
        if sub in ("bolt_circle_interchangeability", "zh_field_retrofit_check", "od_delta_mm", "pcd_delta_mm", "bolt_hole_delta_mm"):
            ra = match_flange_caliper(dn_mm=int(p["dn_mm"]), standard=str(p["std_a"]), pressure_class=str(p["cls_a"]), top_k=1)[0]
            rb = match_flange_caliper(dn_mm=int(p["dn_mm"]), standard=str(p["std_b"]), pressure_class=str(p["cls_b"]), top_k=1)[0]
            if sub in ("bolt_circle_interchangeability", "zh_field_retrofit_check"):
                col = check_flange_collision(ra, rb)
                pred = "YES" if col["direct_mate"] else "NO"
            elif sub == "od_delta_mm":
                pred = round(abs(float(ra["od_mm"]) - float(rb["od_mm"])), 2)
            elif sub == "pcd_delta_mm":
                pred = round(abs(float(ra["pcd_mm"]) - float(rb["pcd_mm"])), 2)
            elif sub == "bolt_hole_delta_mm":
                pred = round(abs(float(ra["bolt_hole_mm"]) - float(rb["bolt_hole_mm"])), 2)
        else:
            rec = match_flange_caliper(dn_mm=int(p["dn_mm"]), standard=str(p["std"]), pressure_class=str(p["cls"]), top_k=1)[0]
            if sub == "dimension_lookup_pcd":
                pred = float(rec["pcd_mm"])
            elif sub == "dimension_lookup_od":
                pred = float(rec["od_mm"])
            elif sub == "dimension_lookup_hole":
                pred = float(rec["bolt_hole_mm"])
            elif sub == "dimension_lookup_bolts":
                pred = int(rec["bolt_count"])

    elif cat == "thermal_calculation":
        if sub == "sensible_heat_duty_kw":
            pred = round(float(p["m_kg_s"]) * float(p["cp_kj_kg_k"]) * abs(float(p["t_out"]) - float(p["t_in"])), 4)
        elif sub == "counterflow_lmtd":
            res = calc_lmtd(
                t_hot_in=float(p["t_hot_in"]),
                t_hot_out=float(p["t_hot_out"]),
                t_cold_in=float(p["t_cold_in"]),
                t_cold_out=float(p["t_cold_out"]),
                flow_arrangement="counterflow",
            )
            pred = float(res["lmtd_c"])
        elif sub == "required_area_m2":
            pred = round(float(p["q_kw"]) * 1000.0 / (float(p["u_w_m2k"]) * float(p["lmtd_k"])), 4)
        elif sub == "second_law_feasibility":
            try:
                res = calc_lmtd(
                    t_hot_in=float(p["t_hot_in"]),
                    t_hot_out=float(p["t_hot_out"]),
                    t_cold_in=float(p["t_cold_in"]),
                    t_cold_out=float(p["t_cold_out"]),
                    flow_arrangement="counterflow",
                )
                pred = "FEASIBLE" if (float(res["dt1_c"]) > 0.0 and float(res["dt2_c"]) > 0.0) else "IMPOSSIBLE"
            except ValueError:
                pred = "IMPOSSIBLE"

    elif cat == "regulatory_boundaries":
        scope = check_regulatory_scope(
            equipment_type=str(p["equipment_type"]),
            design_pressure_mpa=float(p["design_pressure_mpa"]),
            dn_mm=p.get("dn_mm"),
            market=str(p["market"]),
        )
        basis = str(scope.get("rule_basis", ""))
        reason = str(scope.get("reason", ""))
        if sub == "china_tsg21_tsg11":
            pred = "NON_STATUTORY_EXEMPT" if scope.get("eligible") else "STATUTORY_PRESSURE_VESSEL"
        elif sub == "eu_ped_boundary":
            if "Art. 1(1)" in basis:
                pred = "OUT_OF_PED_SCOPE"
            elif "Art. 4(3)" in basis:
                pred = "SEP_ART_4_3_NO_CE"
            else:
                pred = "CONFORMITY_ASSESSMENT_REQUIRED"
        elif sub == "eu_ped_sep_ce_prohibition":
            # PED Art. 4(3) SEP 严禁加贴 CE 承压标识
            pred = "NO" if ("Art. 4(3)" in basis or "NOT bear CE" in reason or "NOT affix CE" in reason) else "YES"

    elif cat == "material_and_process":
        if sub == "material_selection_whitelist":
            sel = select_corrosion_material(
                h2o_vol_pct=float(p["h2o_vol_pct"]),
                so3_ppm_vol=float(p["so3_ppm_vol"]),
                coldest_wall_temp_c=float(p["coldest_wall_temp_c"]),
                strict_5alloy_mode=True,
            )
            rec_key = str(sel["recommended_material"])
            if "09CrCuSb" in rec_key:
                pred = "09CrCuSb_ND_STEEL"
            elif "316L" in rec_key:
                pred = "316L_STAINLESS"
            elif "304" in rec_key:
                pred = "304_STAINLESS"
            elif "Copper" in rec_key:
                pred = "COPPER"
            elif "20#" in rec_key:
                pred = "CARBON_STEEL"
            else:
                pred = rec_key
        elif sub == "fin_bonding_temp_limit":
            # 张力缠绕翅片最高适用温度约 150 °C（参考材料与工艺准则）
            temp_c = float(p["temp_c"])
            proc = str(p["fin_process"])
            limit = 150.0 if proc == "tension_wound" else (250.0 if proc in ("bimetal_extruded", "embedded_g_fin") else 450.0)
            pred = "SUITABLE" if temp_c <= limit else "UNSUITABLE"

    if isinstance(gt, (int, float)):
        ok = (pred is not None) and (abs(float(pred) - float(gt)) <= tol)
    else:
        ok = str(pred).strip().upper() == str(gt).strip().upper()
    return {
        "id": item["id"],
        "category": cat,
        "subcategory": sub,
        "predicted": pred,
        "ground_truth": gt,
        "passed": bool(ok),
    }


def _bench_bm17() -> Dict[str, Any]:
    spec = _get_case_spec("BM-17")
    items = spec["subset_items"]
    results = [evaluate_thermalequip_item(it) for it in items]
    passed_cnt = sum(1 for r in results if r["passed"])
    total_cnt = len(results)
    pass_rate = (passed_cnt / total_cnt * 100.0) if total_cnt > 0 else 0.0
    err = abs(100.0 - pass_rate)
    return _build_case_result(
        spec,
        computed=pass_rate,
        reference_value=100.0,
        point_errors=[err],
        in_domain=True,
        physical_consistency_passed=(passed_cnt == total_cnt),
        details={
            "total_items": total_cnt,
            "passed_items": passed_cnt,
            "failed_ids": [r["id"] for r in results if not r["passed"]],
            "items": results,
        },
        computed_digits=2,
        ref_digits=2,
    )


_BENCH_RUNNERS: Dict[str, Callable[[], Dict[str, Any]]] = {
    "BM-01": _bench_bm01,
    "BM-02": _bench_bm02,
    "BM-03": _bench_bm03,
    "BM-04": _bench_bm04,
    "BM-05": _bench_bm05,
    "BM-06": _bench_bm06,
    "BM-07": _bench_bm07,
    "BM-08": _bench_bm08,
    "BM-09": _bench_bm09,
    "BM-10": _bench_bm10,
    "BM-11": _bench_bm11,
    "BM-12": _bench_bm12,
    "BM-13": _bench_bm13,
    "BM-14": _bench_bm14,
    "BM-15": _bench_bm15,
    "BM-16": _bench_bm16,
    "BM-17": _bench_bm17,
}


def _build_benchmark_cases() -> List[Dict[str, Any]]:
    data = _load_benchmark_data()["benchmarks"]
    cases: List[Dict[str, Any]] = []
    for cid in sorted(data.keys()):
        s = data[cid]
        cases.append({
            "case_id": s["case_id"],
            "name": s["name"],
            "source_type": s["source_type"],
            "reference": s["reference"],
            "metric_name": s["metric_name"],
            "max_allowed_err_pct": s["max_allowed_err_pct"],
            "domain_bounds": s["domain_bounds"],
        })
    return cases


BENCHMARK_CASES: List[Dict[str, Any]] = _build_benchmark_cases()


def run_literature_benchmarks(
    case_ids: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """执行全部（或指定）独立实验/权威文献/确定性基准，返回完整误差与域界报告。"""
    if case_ids is None:
        selected = [c["case_id"] for c in BENCHMARK_CASES]
    else:
        wanted = {str(c).strip().upper() for c in case_ids if str(c).strip()}
        selected = [c["case_id"] for c in BENCHMARK_CASES if c["case_id"].upper() in wanted]
        if not selected:
            raise ValueError(f"未匹配到任何有效基准编号：{list(case_ids)}")

    results: List[Dict[str, Any]] = []
    for cid in selected:
        runner = _BENCH_RUNNERS.get(cid)
        if runner is not None:
            results.append(runner())

    passed_count = sum(1 for r in results if r["passed"])
    max_err = max((float(r["max_rel_err_pct"]) for r in results), default=0.0)
    mean_mape = sum(float(r["mape_pct"]) for r in results) / len(results) if results else 0.0
    return {
        "total_cases": len(results),
        "passed_cases": passed_count,
        "failed_cases": len(results) - passed_count,
        "all_passed": passed_count == len(results),
        "mape_pct": round(mean_mape, 4),
        "max_rel_err_pct": round(max_err, 4),
        "results": results,
    }


def format_benchmarks_markdown(report: Dict[str, Any]) -> str:
    """将基准核验报告格式化为 Markdown 表格（含来源类型与 MAPE/MaxErr）。"""
    lines = [
        f"# Open-HX Independent Benchmarks ({report['passed_cases']} / {report['total_cases']} PASS)",
        "",
        "| Case | Source Type | Metric | Computed | Reference | Rel Err (%) | MAPE (%) | Max Err (%) | Tol (%) | Status |",
        "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in report["results"]:
        st = "PASS" if r["passed"] else "FAIL"
        lines.append(
            f"| {r['case_id']} | {r['source_type']} | `{r['metric_name']}` | {r['computed']} | {r['reference_value']} | "
            f"{r['rel_err_pct']} | {r['mape_pct']} | {r['max_rel_err_pct']} | {r['max_allowed_err_pct']} | {st} |"
        )
    lines.append("")
    lines.append(f"- Overall MAPE: **{report['mape_pct']}%**, Overall Max Relative Error: **{report['max_rel_err_pct']}%**")
    return "\n".join(lines)


def format_benchmarks_csv(report: Dict[str, Any]) -> str:
    """将基准核验报告导出为 CSV 文本。"""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "case_id",
        "name",
        "source_type",
        "reference",
        "metric_name",
        "computed",
        "reference_value",
        "residual",
        "rel_err_pct",
        "mape_pct",
        "max_rel_err_pct",
        "max_allowed_err_pct",
        "in_domain",
        "physical_consistency_passed",
        "passed",
    ])
    for r in report["results"]:
        writer.writerow([
            r["case_id"],
            r["name"],
            r["source_type"],
            r["reference"],
            r["metric_name"],
            r["computed"],
            r["reference_value"],
            r["residual"],
            r["rel_err_pct"],
            r["mape_pct"],
            r["max_rel_err_pct"],
            r["max_allowed_err_pct"],
            r["in_domain"],
            r["physical_consistency_passed"],
            r["passed"],
        ])
    return buf.getvalue()
