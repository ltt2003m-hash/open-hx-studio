"""Reproducible authoritative engineering literature & standard benchmark suite (BM-01 .. BM-14).

Zero external runtime dependencies. Every benchmark case locks:
- Exact published literature/standard citation and input parameters
- Independently evaluated analytical / published reference value
- Computed runtime solver output from `open_hx`
- Relative error (%) and strict acceptance threshold (%)
"""

from __future__ import annotations

import csv
import io
import math
from typing import Any, Dict, List, Optional, Sequence

from .corrosion import calc_multi_acid_dew_point
from .fluid_props import (
    dry_air_properties,
    glycol_water_properties,
    if97_psat_mpa,
    if97_region1_water,
    if97_tsat_c,
    moist_air_properties,
)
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


def _round_norm(val: float, digits: int = 6) -> float:
    r = round(float(val), digits)
    return 0.0 if r == 0.0 else r


def _rel_err_pct(computed: float, ref: float) -> float:
    denom = max(1e-12, abs(float(ref)))
    return abs(float(computed) - float(ref)) / denom * 100.0


def _bm01_vdi_gnielinski() -> Dict[str, Any]:
    """VDI Heat Atlas (2nd Ed.), Ch. G1 / Gnielinski (1976) turbulent pipe convection."""
    props = if97_region1_water(60.0, 0.4)
    res = calc_tubeside_gnielinski(
        finned_length_mm=3000.0,
        finned_height_mm=500.0,
        rows=2,
        tube_pitch_mm=50.0,
        tube_od_mm=25.0,
        tube_wall_mm=2.5,
        tube_material="304",
        liquid_flow_m3_h=12.0,
        liquid_mean_temp_c=60.0,
        circuits=10,
        friction_model="petukhov",
        apply_entrance_factor=True,
    )
    di_m = 0.020
    l_m = 3.0 * 2.0  # 20 tubes / 10 circuits = 2 passes
    vel = (12.0 / 3600.0) / (10 * math.pi * (di_m ** 2) / 4.0)
    re = props["rho_kg_m3"] * vel * di_m / props["mu_pa_s"]
    pr = props["prandtl"]
    xi_ref = (0.790 * math.log(re) - 1.64) ** -2
    nu_ref = ((xi_ref / 8.0) * (re - 1000.0) * pr) / (
        1.0 + 12.7 * math.sqrt(xi_ref / 8.0) * ((pr ** (2.0 / 3.0)) - 1.0)
    ) * (1.0 + ((di_m / l_m) ** (2.0 / 3.0)))
    err_nu = _rel_err_pct(res["nusselt_inside"], nu_ref)
    err_f = _rel_err_pct(res["darcy_friction_f"], xi_ref)
    max_err = max(err_nu, err_f)
    return {
        "case_id": "BM-01",
        "name": "Tube-side Turbulent Convection (Gnielinski)",
        "reference": "VDI Heat Atlas (2nd Ed., 2010), Ch. G1 / Gnielinski (1976)",
        "metric_name": "nusselt_inside",
        "computed": res["nusselt_inside"],
        "reference_value": _round_norm(nu_ref, 4),
        "rel_err_pct": _round_norm(max_err, 5),
        "max_allowed_err_pct": 0.5,
        "passed": max_err <= 0.5,
        "details": {
            "reynolds_inside": res["reynolds_inside"],
            "prandtl": _round_norm(pr, 4),
            "darcy_friction_f": res["darcy_friction_f"],
            "f_petukhov_ref": _round_norm(xi_ref, 6),
            "nu_rel_err_pct": _round_norm(err_nu, 5),
            "f_rel_err_pct": _round_norm(err_f, 5),
        },
    }


def _bm02_colebrook_moody() -> Dict[str, Any]:
    """Colebrook (1939) / Moody chart rough pipe point (eps/D=0.002, Re~1e5)."""
    # Choose flow rate so tube Re ~ 100,000 for 20 mm ID at 20 C
    props = if97_region1_water(20.0, 0.2)
    di_m = 0.020
    re_target = 100000.0
    vel_target = re_target * props["mu_pa_s"] / (props["rho_kg_m3"] * di_m)
    q_m3h = vel_target * (10 * math.pi * (di_m ** 2) / 4.0) * 3600.0
    res = calc_tubeside_gnielinski(
        finned_length_mm=2000.0,
        finned_height_mm=500.0,
        rows=2,
        tube_pitch_mm=50.0,
        tube_od_mm=25.0,
        tube_wall_mm=2.5,
        tube_material="20#",
        liquid_flow_m3_h=q_m3h,
        liquid_mean_temp_c=20.0,
        circuits=10,
        friction_model="colebrook",
        roughness_mm=0.04,  # eps / D = 0.04 / 20.0 = 0.002
    )
    # Solve exact Colebrook-White fixed point to 1e-12 precision
    eps_d = 0.002
    re_actual = res["reynolds_inside"]
    x = 6.3
    for _ in range(30):
        rhs = -2.0 * math.log10((eps_d / 3.7) + (2.51 / re_actual) * x)
        x = rhs
    f_ref = 1.0 / (x * x)
    err = _rel_err_pct(res["darcy_friction_f"], f_ref)
    return {
        "case_id": "BM-02",
        "name": "Rough Pipe Darcy Friction (Colebrook-White)",
        "reference": "Colebrook (1939), J. Inst. Civil Eng. 11(4): 133-156 / Moody Chart (eps/D=0.002, Re=1e5)",
        "metric_name": "darcy_friction_f",
        "computed": res["darcy_friction_f"],
        "reference_value": _round_norm(f_ref, 6),
        "rel_err_pct": _round_norm(err, 5),
        "max_allowed_err_pct": 0.05,
        "passed": err <= 0.05,
        "details": {
            "reynolds_inside": res["reynolds_inside"],
            "relative_roughness": eps_d,
        },
    }


def _bm03_kern_shellside() -> Dict[str, Any]:
    """D.Q. Kern (1950), Process Heat Transfer, Ch. 7 shell-side analytical benchmark."""
    res = calc_shellside_kern(
        di_mm=540.0,
        tube_od_mm=25.4,
        tube_pitch_mm=31.75,
        layout_angle_deg=30,
        baffle_spacing_mm=135.0,
        n_baffles=15,
        mass_flow_kg_s=28.0,
        rho_kg_m3=990.0,
        cp_kj_kg_k=4.18,
        mu_pa_s=0.00055,
        k_w_mk=0.64,
    )
    d_s = 0.540
    d_o = 0.0254
    p_t = 0.03175
    l_bc = 0.135
    d_e = 4.0 * ((math.sqrt(3.0) / 4.0) * (p_t ** 2) - (math.pi / 8.0) * (d_o ** 2)) / (0.5 * math.pi * d_o)
    s_m = d_s * (p_t - d_o) * l_bc / p_t
    g_s = 28.0 / s_m
    re_s = d_e * g_s / 0.00055
    pr_s = 4180.0 * 0.00055 / 0.64
    j_h = 0.36 * (re_s ** 0.55)
    h_ref = j_h * (0.64 / d_e) * (pr_s ** (1.0 / 3.0))
    f_s = math.exp(0.576 - 0.19 * math.log(re_s))
    dp_ref = (f_s * (g_s ** 2) * d_s * 16.0) / (2.0 * 990.0 * d_e) / 1000.0
    err_h = _rel_err_pct(res["shell_htc_w_m2k"], h_ref)
    err_dp = _rel_err_pct(res["shell_pressure_drop_kpa"], dp_ref)
    max_err = max(err_h, err_dp)
    return {
        "case_id": "BM-03",
        "name": "Shell-Side Kern Method (30 deg Triangular Pitch)",
        "reference": "D.Q. Kern (1950), Process Heat Transfer, Ch. 7, Eqs. 7.1-7.45",
        "metric_name": "shell_htc_w_m2k",
        "computed": res["shell_htc_w_m2k"],
        "reference_value": _round_norm(h_ref, 2),
        "rel_err_pct": _round_norm(max_err, 5),
        "max_allowed_err_pct": 1.0,
        "passed": max_err <= 1.0,
        "details": {
            "shell_pressure_drop_kpa": res["shell_pressure_drop_kpa"],
            "dp_ref_kpa": _round_norm(dp_ref, 4),
            "h_rel_err_pct": _round_norm(err_h, 5),
            "dp_rel_err_pct": _round_norm(err_dp, 5),
        },
    }


def _bm04_bell_delaware() -> Dict[str, Any]:
    """Bell-Delaware (1963) / Taborek (1983) / Serth (2007) Ch. 5 independent analytical & physical-monotonicity benchmark."""
    kw = dict(
        di_mm=800.0,
        tube_od_mm=19.05,
        tube_pitch_mm=25.4,
        layout_angle_deg=30,
        baffle_spacing_mm=300.0,
        baffle_cut_pct=25.0,
        n_baffles=10,
        shell_baffle_clearance_mm=4.0,
        tube_baffle_clearance_mm=0.5,
        sealing_strip_pairs=1,
        tube_passes=2,
        pass_lane_width_mm=14.0,
        mass_flow_kg_s=45.0,
        rho_kg_m3=990.0,
        cp_kj_kg_k=4.18,
        mu_pa_s=0.00060,
        k_w_mk=0.635,
    )
    res = calc_shellside_bell_delaware(**kw)
    res_no_strip = calc_shellside_bell_delaware(**{**kw, "sealing_strip_pairs": 0})
    res_2strip = calc_shellside_bell_delaware(**{**kw, "sealing_strip_pairs": 2})

    # Independent analytical evaluation of Bell-Delaware / Taborek (1983) 30-deg correlation
    d_s, d_o, p_t, l_bc, b_c = 0.800, 0.01905, 0.0254, 0.300, 0.25
    d_otl = d_s - 2.0 * 0.0165
    n_t = int(math.floor(0.78 * ((d_otl * d_otl) / (0.866 * p_t * p_t))))
    s_m = l_bc * ((d_s - d_otl) + ((d_otl - d_o) / p_t) * (p_t - d_o))
    g_s = 45.0 / s_m
    re_s = d_o * g_s / 0.00060
    pr_s = 4180.0 * 0.00060 / 0.635
    pt_do = p_t / d_o
    p_p = p_t * math.cos(math.pi / 6.0)
    a_exp = 1.450 / (1.0 + 0.14 * (re_s ** 0.519))
    b_exp = 7.00 / (1.0 + 0.14 * (re_s ** 0.500))
    j_i = 0.321 * ((1.33 / pt_do) ** a_exp) * (re_s ** -0.388)
    f_i = 0.372 * ((1.33 / pt_do) ** b_exp) * (re_s ** -0.123)
    h_id_ref = j_i * 4180.0 * g_s * (pr_s ** (-2.0 / 3.0))

    theta_ctl = 2.0 * math.acos((d_s * (1.0 - 2.0 * b_c)) / (d_otl - d_o))
    f_c = 1.0 - (theta_ctl - math.sin(theta_ctl)) / math.pi
    j_c_ref = 0.55 + 0.72 * f_c
    f_w = 0.5 * (1.0 - f_c)
    theta_ds = 2.0 * math.acos(1.0 - 2.0 * b_c)
    s_tb = (math.pi / 4.0) * (((d_o + 0.0005) ** 2) - (d_o ** 2)) * n_t * (1.0 - f_w)
    s_sb = math.pi * d_s * 0.002 * (1.0 - theta_ds / (2.0 * math.pi))
    r_s_leak = s_sb / (s_sb + s_tb)
    r_lm = (s_sb + s_tb) / s_m
    j_l_ref = 0.44 * (1.0 - r_s_leak) + (1.0 - 0.44 * (1.0 - r_s_leak)) * math.exp(-2.2 * r_lm)
    r_l_ref = math.exp(-1.33 * (1.0 + r_s_leak) * (r_lm ** (0.8 - 0.15 * (1.0 + r_s_leak))))

    s_b = l_bc * ((d_s - d_otl) + 0.5 * 0.014)
    f_bp = s_b / s_m
    n_cc = d_s * (1.0 - 2.0 * b_c) / p_p
    n_ss_plus = 1.0 / n_cc
    j_b_ref = math.exp(-1.25 * f_bp * (1.0 - ((2.0 * n_ss_plus) ** (1.0 / 3.0))))
    r_b_ref = math.exp(-3.7 * f_bp * (1.0 - ((2.0 * n_ss_plus) ** (1.0 / 3.0))))
    h_ref = h_id_ref * j_c_ref * j_l_ref * j_b_ref

    dp_bi_ref = 2.0 * f_i * n_cc * (g_s ** 2) / 990.0
    s_w_ref = (d_s ** 2 / 4.0) * (theta_ds / 2.0 - (1.0 - 2.0 * b_c) * math.sin(theta_ds / 2.0)) - n_t * f_w * (math.pi * d_o ** 2 / 4.0)
    g_w_ref = 45.0 / math.sqrt(s_m * s_w_ref)
    n_cw = 0.8 * b_c * d_s / p_p
    dp_wi_ref = ((2.0 + 0.6 * n_cw) * (g_w_ref ** 2)) / (2.0 * 990.0)
    dp_ref_kpa = ((9 * dp_bi_ref * r_b_ref + 10 * dp_wi_ref) * r_l_ref + 2.0 * dp_bi_ref * (1.0 + n_cw / n_cc) * r_b_ref) / 1000.0

    err_h = _rel_err_pct(res["shell_htc_w_m2k"], h_ref)
    err_dp = _rel_err_pct(res["shell_pressure_drop_kpa"], dp_ref_kpa)
    max_err = max(err_h, err_dp)
    mono_ok = (
        res_no_strip["j_b"] < res["j_b"] < res_2strip["j_b"]
        and res_no_strip["shell_htc_w_m2k"] < res["shell_htc_w_m2k"] < res_2strip["shell_htc_w_m2k"]
        and res_no_strip["shell_pressure_drop_kpa"] < res["shell_pressure_drop_kpa"] < res_2strip["shell_pressure_drop_kpa"]
        and res["shell_htc_w_m2k"] < h_id_ref
    )
    return {
        "case_id": "BM-04",
        "name": "Shell-Side Bell-Delaware Correction Factors",
        "reference": "Bell (1963) / Taborek (1983) / Serth, Process Heat Transfer (2007), Ch. 5",
        "metric_name": "shell_htc_w_m2k",
        "computed": res["shell_htc_w_m2k"],
        "reference_value": _round_norm(h_ref, 2),
        "rel_err_pct": _round_norm(max_err, 5),
        "max_allowed_err_pct": 1.0,
        "passed": mono_ok and max_err <= 1.0,
        "details": {
            "j_c": res["j_c"],
            "j_l": res["j_l"],
            "j_b": res["j_b"],
            "j_s": res["j_s"],
            "j_r": res["j_r"],
            "r_l": res["r_l"],
            "r_b": res["r_b"],
            "r_s": res["r_s"],
            "shell_pressure_drop_kpa": res["shell_pressure_drop_kpa"],
            "dp_ref_kpa": _round_norm(dp_ref_kpa, 4),
            "h_rel_err_pct": _round_norm(err_h, 5),
            "dp_rel_err_pct": _round_norm(err_dp, 5),
        },
    }


def _bm05_shah_sekulic_eps_ntu() -> Dict[str, Any]:
    """Shah & Sekulic (2003) Ch. 3 Eq. (3.112) & Bowman F(P,R) analytical benchmark."""
    ntu = 1.6
    cr = 0.65
    # 2-row cross-counterflow (air unmixed, tube-side mixed per pass): exact Domingos / Shah-Sekulic Eq. (3.112)
    r1 = calc_epsilon_ntu(ntu, cr, "cross_counterflow", rows=1)
    r2 = calc_epsilon_ntu(ntu, cr, "cross_counterflow", rows=2)
    r4 = calc_epsilon_ntu(ntu, cr, "cross_counterflow", rows=4)
    rcf = calc_epsilon_ntu(ntu, cr, "counterflow", rows=4)

    # Analytical 2-pass exact check (C_min unmixed, C_max mixed pass)
    ntu_p = ntu / 2.0
    eps_p = (1.0 / cr) * (1.0 - math.exp(-cr * (1.0 - math.exp(-ntu_p))))
    denom = ((1.0 - cr * eps_p) / (1.0 - eps_p)) ** 2 - cr
    eps2_ref = (((1.0 - cr * eps_p) / (1.0 - eps_p)) ** 2 - 1.0) / denom
    err = _rel_err_pct(r2, eps2_ref)

    # Symmetry & monotonic convergence check: 1-row < 2-row < 4-row <= pure counterflow
    mono_ok = r1 < r2 < r4 <= rcf
    # LMTD Bowman F check
    lm = calc_lmtd(140.0, 60.0, 20.0, 90.0, "counterflow")
    dt1, dt2 = 50.0, 40.0
    lm_ref = (dt1 - dt2) / math.log(dt1 / dt2)
    err_lm = _rel_err_pct(lm["lmtd_c"], lm_ref)
    max_err = max(err, err_lm)

    return {
        "case_id": "BM-05",
        "name": "Multi-Row Cross-Counterflow eps-NTU & LMTD",
        "reference": "Shah & Sekulic (2003), Ch. 3 Eq. (3.112) / Bowman et al. (1940)",
        "metric_name": "effectiveness_2row",
        "computed": _round_norm(r2, 6),
        "reference_value": _round_norm(eps2_ref, 6),
        "rel_err_pct": _round_norm(max_err, 5),
        "max_allowed_err_pct": 0.1,
        "passed": mono_ok and max_err <= 0.1,
        "details": {
            "eps_1row": _round_norm(r1, 6),
            "eps_2row": _round_norm(r2, 6),
            "eps_4row": _round_norm(r4, 6),
            "eps_counterflow": _round_norm(rcf, 6),
            "lmtd_c": lm["lmtd_c"],
            "lmtd_ref_c": _round_norm(lm_ref, 4),
        },
    }


def _bm06_wang_2000_plain_fin() -> Dict[str, Any]:
    """Wang, Chi & Chang (2000), Int. J. Heat Mass Transfer 43: 2693-2700."""
    do_mm = 9.52
    fp_mm = 2.0
    ft_mm = 0.12
    pt_mm = 25.4
    pl_mm = 22.0
    rows = 4
    re_dc = 1500.0
    res = calc_airside_wang_2000(
        tube_od_mm=do_mm,
        tube_pitch_mm=pt_mm,
        row_pitch_mm=pl_mm,
        fin_od_mm=24.0,
        fin_pitch_mm=fp_mm,
        fin_thickness_mm=ft_mm,
        rows=rows,
        re_dc=re_dc,
        rho_air_kg_m3=1.2,
        u_max_m_s=4.5,
    )
    dc = do_mm + 2.0 * ft_mm
    dh = (4.0 * (pt_mm - dc) * (fp_mm - ft_mm) * pl_mm) / (
        2.0 * (pt_mm * pl_mm - 0.25 * math.pi * dc * dc) + math.pi * dc * (fp_mm - ft_mm)
    )
    ln_re = math.log(re_dc)
    p3 = -0.361 - (0.042 * rows) / ln_re + 0.158 * math.log(rows * ((fp_mm / dc) ** 0.41))
    p4 = -1.224 - (0.076 * ((pl_mm / dh) ** 1.42)) / ln_re
    p5 = -0.083 + (0.058 * rows) / ln_re
    p6 = -5.735 + 1.21 * math.log(re_dc / rows)
    j_ref = 0.086 * (re_dc ** p3) * (rows ** p4) * ((fp_mm / dc) ** p5) * ((fp_mm / dh) ** p6) * ((fp_mm / pt_mm) ** -0.93)
    f1 = -0.764 + 0.739 * (pt_mm / pl_mm) + 0.177 * (fp_mm / dc) - 0.00758 / rows
    f2 = -15.689 + 64.021 / ln_re
    f3 = 1.696 - 15.695 / ln_re
    f_ref = 0.0267 * (re_dc ** f1) * ((pt_mm / pl_mm) ** f2) * ((fp_mm / dc) ** f3)
    err_j = _rel_err_pct(res["j"], j_ref)
    err_f = _rel_err_pct(res["f"], f_ref)
    max_err = max(err_j, err_f)
    return {
        "case_id": "BM-06",
        "name": "Plain Fin-and-Tube Air-Side (Wang et al. 2000)",
        "reference": "Wang, Chi & Chang (2000), Int. J. Heat Mass Transfer 43(15): 2693-2700, Eqs. 11-18",
        "metric_name": "j_factor",
        "computed": res["j"],
        "reference_value": _round_norm(j_ref, 7),
        "rel_err_pct": _round_norm(max_err, 5),
        "max_allowed_err_pct": 0.5,
        "passed": max_err <= 0.5,
        "details": {
            "f_computed": res["f"],
            "f_ref": _round_norm(f_ref, 7),
            "j_rel_err_pct": _round_norm(err_j, 5),
            "f_rel_err_pct": _round_norm(err_f, 5),
        },
    }


def _bm07_gray_webb_1986() -> Dict[str, Any]:
    """Gray & Webb (1986), ASME/JSME Thermal Eng. Conf. benchmark point."""
    res = calc_airside_gray_webb(
        tube_od_mm=16.0,
        tube_pitch_mm=38.0,
        row_pitch_mm=33.0,
        fin_od_mm=34.0,
        fin_pitch_mm=2.5,
        fin_thickness_mm=0.25,
        rows=4,
        re_d=3000.0,
    )
    j4_ref = 0.0088776
    ff_ref = 0.0245137
    ft_ref = 0.0408759
    err_j = _rel_err_pct(res["j_4"], j4_ref)
    err_ff = _rel_err_pct(res["f_f"], ff_ref)
    err_ft = _rel_err_pct(res["f_t"], ft_ref)
    max_err = max(err_j, err_ff, err_ft)
    return {
        "case_id": "BM-07",
        "name": "Plate-Fin Air-Side (Gray & Webb 1986)",
        "reference": "Gray & Webb (1986), Heat Transfer Engineering / ASME-JSME (do=16, pt=38, pl=33, Re=3000)",
        "metric_name": "j4_factor",
        "computed": res["j_4"],
        "reference_value": j4_ref,
        "rel_err_pct": _round_norm(max_err, 5),
        "max_allowed_err_pct": 0.1,
        "passed": max_err <= 0.1,
        "details": {
            "f_f": res["f_f"],
            "f_f_ref": ff_ref,
            "f_t": res["f_t"],
            "f_t_ref": ft_ref,
        },
    }


def _bm08_briggs_young_robinson_briggs() -> Dict[str, Any]:
    """Briggs & Young (1963) & Robinson & Briggs (1966) high-finned tube benchmark."""
    res = rate_finned_coil(
        finned_length_mm=1500.0,
        finned_height_mm=1000.0,
        rows=4,
        tube_pitch_mm=58.0,
        tube_od_mm=25.0,
        tube_wall_mm=2.0,
        tube_material="304",
        fin_od_mm=51.0,
        fin_pitch_mm=3.5,
        fin_thickness_mm=0.4,
        fin_material="20#",
        airflow_m3_h=18000.0,
        t_air_in_c=20.0,
        rh_air_in_pct=50.0,
        tube_fluid="saturated_steam",
        t_tube_in_c=140.0,
        air_correlation="briggs_young",
    )
    # Reconstruct exact Briggs-Young Nu_d & air HTC using same air props
    air_mean = 0.7 * 20.0 + 0.3 * 140.0
    ap = dry_air_properties(air_mean, 101.325)
    do_m, pt_m, pl_m, df_m, pf_m, tf_m = 0.025, 0.058, 0.058 * 0.8660254, 0.051, 0.0035, 0.0004
    hf_m, sf_m = (df_m - do_m) / 2.0, pf_m - tf_m
    eff_fin_span = min(df_m, pt_m) - do_m
    sigma = max(0.12, 1.0 - (do_m / pt_m) - (eff_fin_span / pt_m) * (tf_m / pf_m))
    u_face = (18000.0 / 3600.0) / (1.5 * 1.0)
    u_max = u_face / sigma
    re_d = ap["rho_kg_m3"] * u_max * do_m / ap["mu_pa_s"]
    nu_ref = 0.134 * (re_d ** 0.681) * (ap["prandtl"] ** (1.0 / 3.0)) * ((sf_m / hf_m) ** 0.200) * ((sf_m / tf_m) ** 0.1134)
    h_ref = nu_ref * ap["k_w_mk"] / do_m
    p_diag = math.hypot(pt_m / 2.0, pl_m)
    dp_ref = 4.0 * 18.93 * (re_d ** -0.316) * ((pt_m / do_m) ** -0.927) * ((pt_m / p_diag) ** 0.515) * ap["rho_kg_m3"] * (u_max ** 2)
    err_h = _rel_err_pct(res["air_htc_w_m2k"], h_ref)
    err_dp = _rel_err_pct(res["air_pressure_drop_pa"], dp_ref)
    max_err = max(err_h, err_dp)
    return {
        "case_id": "BM-08",
        "name": "High-Finned Tube (Briggs-Young / Robinson-Briggs)",
        "reference": "Briggs & Young (1963), CEP Symp. Ser. 59 / Robinson & Briggs (1966), CEP Symp. Ser. 62",
        "metric_name": "air_htc_w_m2k",
        "computed": res["air_htc_w_m2k"],
        "reference_value": _round_norm(h_ref, 2),
        "rel_err_pct": _round_norm(max_err, 5),
        "max_allowed_err_pct": 0.5,
        "passed": max_err <= 0.5,
        "details": {
            "air_pressure_drop_pa": res["air_pressure_drop_pa"],
            "dp_ref_pa": _round_norm(dp_ref, 2),
            "h_rel_err_pct": _round_norm(err_h, 5),
            "dp_rel_err_pct": _round_norm(err_dp, 5),
        },
    }


def _bm09_iapws_if97_r1_r4() -> Dict[str, Any]:
    """IAPWS-IF97 Table 5 (Region 1: T=300 K, P=3 MPa) & Region 4 boiling point."""
    r1 = if97_region1_water(26.85, 3.0)  # 300.00 K, 3.0 MPa
    psat_100 = if97_psat_mpa(99.9743)  # T = 373.1243 K -> 0.101325 MPa
    tsat_1atm = if97_tsat_c(0.101325)

    # IAPWS-IF97 Table 5 official test values at T=300 K, P=3 MPa:
    rho_ref = 1.0 / 0.100215168e-2  # 997.852940
    h_ref = 115.331273
    cp_ref = 4.17301218
    psat_ref = 0.101325

    err_rho = _rel_err_pct(r1["rho_kg_m3"], rho_ref)
    err_h = _rel_err_pct(r1["enthalpy_kj_kg"], h_ref)
    err_cp = _rel_err_pct(r1["cp_kj_kg_k"], cp_ref)
    err_psat = _rel_err_pct(psat_100, psat_ref)
    max_err = max(err_rho, err_h, err_cp, err_psat)
    return {
        "case_id": "BM-09",
        "name": "Water/Steam IAPWS-IF97 Region 1 & Region 4",
        "reference": "IAPWS-IF97 (Wagner & Kretzschmar 2008), Table 5 (T=300 K, P=3 MPa) & Region 4",
        "metric_name": "rho_kg_m3",
        "computed": _round_norm(r1["rho_kg_m3"], 5),
        "reference_value": _round_norm(rho_ref, 5),
        "rel_err_pct": _round_norm(max_err, 6),
        "max_allowed_err_pct": 0.1,
        "passed": max_err <= 0.1,
        "details": {
            "enthalpy_kj_kg": _round_norm(r1["enthalpy_kj_kg"], 5),
            "enthalpy_ref": h_ref,
            "cp_kj_kg_k": _round_norm(r1["cp_kj_kg_k"], 6),
            "cp_ref": cp_ref,
            "psat_99_974C_mpa": _round_norm(psat_100, 6),
            "tsat_1atm_c": _round_norm(tsat_1atm, 4),
        },
    }


def _bm10_ashrae_moist_air() -> Dict[str, Any]:
    """ASHRAE Handbook - Fundamentals (2021), Ch. 1 (30 C, 60% RH, 101.325 kPa)."""
    ma = moist_air_properties(30.0, 60.0, 101.325)
    # ASHRAE 2021 Ch. 1 / Hyland-Wexler benchmark values:
    pws_ref = 4.24603
    w_ref = 0.016044
    h_ref = 71.2077
    tdp_ref = 21.388
    err_pws = _rel_err_pct(ma["pws_kpa"], pws_ref)
    err_w = _rel_err_pct(ma["humidity_ratio_kg_kg"], w_ref)
    err_h = _rel_err_pct(ma["enthalpy_kj_kg_da"], h_ref)
    err_tdp = _rel_err_pct(ma["dew_point_c"], tdp_ref)
    max_err = max(err_pws, err_w, err_h, err_tdp)
    return {
        "case_id": "BM-10",
        "name": "ASHRAE Moist Air Psychrometric State (30 C, 60% RH)",
        "reference": "ASHRAE Handbook - Fundamentals (2021), Ch. 1 + Hyland & Wexler (1983)",
        "metric_name": "enthalpy_kj_kg_da",
        "computed": _round_norm(ma["enthalpy_kj_kg_da"], 4),
        "reference_value": h_ref,
        "rel_err_pct": _round_norm(max_err, 5),
        "max_allowed_err_pct": 0.3,
        "passed": max_err <= 0.3,
        "details": {
            "pws_kpa": _round_norm(ma["pws_kpa"], 5),
            "humidity_ratio": _round_norm(ma["humidity_ratio_kg_kg"], 6),
            "dew_point_c": _round_norm(ma["dew_point_c"], 4),
        },
    }


def _bm11_multi_acid_dew_point() -> Dict[str, Any]:
    """Verhoff-Banchero (1974) + Okkes (1987) + ZareNezhad (2009) + Kiang (1981)."""
    dp = calc_multi_acid_dew_point(10.0, 15.0, 1.0, 10.0)
    # Exact Verhoff-Banchero (1974) analytical evaluation at 10% H2O, 15 ppmv SO3, 1 atm
    p_h2o_mmhg = 0.10 * 760.0
    p_so3_mmhg = 15.0e-6 * 760.0
    inv_t = (
        0.002276
        - 0.00002943 * math.log(p_h2o_mmhg)
        - 0.0000858 * math.log(p_so3_mmhg)
        + 0.0000062 * math.log(p_h2o_mmhg) * math.log(p_so3_mmhg)
    )
    t_vb_ref = (1.0 / inv_t) - 273.15
    err_vb = _rel_err_pct(dp["verhoff_banchero_c"], t_vb_ref)
    cross_ok = (
        dp["okkes_1987_c"] is not None
        and dp["zarenezhad_2009_c"] is not None
        and dp["hcl_dew_point_c"] is not None
        and dp["h2so4_consensus_c"] is not None
        and dp["h2so4_spread_c"] is not None
        and 115.0 <= dp["h2so4_consensus_c"] <= 160.0
    )
    return {
        "case_id": "BM-11",
        "name": "Flue-Gas Multi-Acid Dew Point Cross-Check",
        "reference": "Verhoff & Banchero (1974) + Okkes (1987) + ZareNezhad (2009) + Kiang (1981)",
        "metric_name": "verhoff_banchero_c",
        "computed": dp["verhoff_banchero_c"],
        "reference_value": _round_norm(t_vb_ref, 2),
        "rel_err_pct": _round_norm(err_vb, 5),
        "max_allowed_err_pct": 0.5,
        "passed": cross_ok and err_vb <= 0.5,
        "details": {
            "okkes_1987_c": dp["okkes_1987_c"],
            "zarenezhad_2009_c": dp["zarenezhad_2009_c"],
            "h2so4_consensus_c": dp["h2so4_consensus_c"],
            "h2so4_spread_c": dp["h2so4_spread_c"],
            "hcl_dew_point_c": dp["hcl_dew_point_c"],
        },
    }


def _bm12_tema_vibration() -> Dict[str, Any]:
    """TEMA 10th Ed. RGP-RCB-4.53 + Connors (1970) + Pettigrew & Taylor (1991/1994)."""
    vib = calc_tube_vibration_tema(
        tube_od_mm=19.05,
        tube_wall_mm=1.65,
        tube_pitch_mm=25.4,
        unsupported_span_mm=1100.0,
        crossflow_velocity_m_s=1.2,
        shell_fluid_rho_kg_m3=990.0,
        tube_fluid_rho_kg_m3=990.0,
        tube_material="304",
        support_condition="fixed_pinned",
        baffle_thickness_mm=10.0,
        n_spans=4,
    )
    d_o = 0.01905
    d_i = (19.05 - 2.0 * 1.65) / 1000.0
    p_t = 0.0254
    l_m = 1.1
    e_pa = 193.0e9
    i_area = (math.pi / 64.0) * ((d_o ** 4) - (d_i ** 4))
    m_tube = 7930.0 * (math.pi / 4.0) * ((d_o ** 2) - (d_i ** 2))
    m_fluid = 990.0 * (math.pi / 4.0) * (d_i ** 2)
    pt_do = p_t / d_o
    de_do = (1.07 + 0.56 * pt_do) * pt_do
    cm_ref = ((de_do ** 2) + 1.0) / ((de_do ** 2) - 1.0)
    m_eff_ref = m_tube + m_fluid + cm_ref * 990.0 * (math.pi / 4.0) * (d_o ** 2)
    fn_ref = (15.418 / (2.0 * math.pi * (l_m ** 2))) * math.sqrt((e_pa * i_area) / m_eff_ref)
    err_fn = _rel_err_pct(vib["natural_frequency_hz"], fn_ref)
    err_cm = _rel_err_pct(vib["added_mass_coeff_cm"], cm_ref)
    max_err = max(err_fn, err_cm)
    damping_ok = (
        vib["damping_breakdown"]["delta_structural"] > 0.0
        and vib["damping_breakdown"]["delta_viscous"] > 0.0
        and vib["damping_breakdown"]["delta_squeeze_film"] > 0.0
        and vib["critical_velocity_pettigrew_m_s"] > vib["critical_velocity_connors_m_s"]
    )
    return {
        "case_id": "BM-12",
        "name": "TEMA / Connors / Pettigrew & Taylor Flow-Induced Vibration",
        "reference": "TEMA 10th Ed. RGP-RCB-4.53 + Connors (1970) + Pettigrew & Taylor (1991, 1994)",
        "metric_name": "natural_frequency_hz",
        "computed": vib["natural_frequency_hz"],
        "reference_value": _round_norm(fn_ref, 2),
        "rel_err_pct": _round_norm(max_err, 5),
        "max_allowed_err_pct": 0.5,
        "passed": damping_ok and max_err <= 0.5,
        "details": {
            "added_mass_coeff_cm": vib["added_mass_coeff_cm"],
            "damping_breakdown": vib["damping_breakdown"],
            "critical_velocity_connors_m_s": vib["critical_velocity_connors_m_s"],
            "critical_velocity_pettigrew_m_s": vib["critical_velocity_pettigrew_m_s"],
            "stability_ratio_rfe": vib["stability_ratio_rfe"],
        },
    }


def _bm13_asme_gbt150_thin_wall() -> Dict[str, Any]:
    """ASME BPVC Sec VIII Div.1 UG-27 / GB/T 150.3 analytical thin-wall check."""
    res = calc_thin_wall_precheck(
        standard="ASME_VIII_DIV1",
        material="304",
        design_pressure_mpa=1.6,
        design_temp_c=150.0,
        shell_id_mm=600.0,
        shell_thickness_mm=8.0,
        weld_joint_efficiency=0.85,
        corrosion_allowance_mm=1.0,
    )
    # 304 allowable stress at 150 C = 129.0 MPa, SE = 129 * 0.85 = 109.65 MPa
    se = 129.0 * 0.85
    p = 1.6
    r_i = 300.0
    t_req_ref = (p * r_i) / (se - 0.6 * p) + 1.0
    t_eff = 8.0 - 1.0
    mawp_ref = (se * t_eff) / (r_i + 0.6 * t_eff)
    err_t = _rel_err_pct(res["t_shell_req_mm"], t_req_ref)
    err_mawp = _rel_err_pct(res["mawp_shell_mpa"], mawp_ref)
    max_err = max(err_t, err_mawp)
    disclaimer_ok = "ENGINEERING PRE-ESTIMATE ONLY" in res["disclaimer"] and "严禁替代法定压力容器设计签章" in res["disclaimer_zh"]
    return {
        "case_id": "BM-13",
        "name": "ASME VIII-1 UG-27 / GB/T 150.3 Thin-Wall Pressure Precheck",
        "reference": "ASME BPVC Sec. VIII Div.1 UG-27, UG-32 / GB/T 150.3",
        "metric_name": "t_shell_req_mm",
        "computed": res["t_shell_req_mm"],
        "reference_value": _round_norm(t_req_ref, 3),
        "rel_err_pct": _round_norm(max_err, 5),
        "max_allowed_err_pct": 0.1,
        "passed": disclaimer_ok and res["overall_pass"] and max_err <= 0.1,
        "details": {
            "mawp_shell_mpa": res["mawp_shell_mpa"],
            "mawp_ref_mpa": _round_norm(mawp_ref, 4),
            "disclaimer_verified": disclaimer_ok,
        },
    }


def _bm14_glycol_and_coil_conservation() -> Dict[str, Any]:
    """ASHRAE (2021) Ch. 31 40% MEG + First/Second Law coupled finned-coil conservation audit."""
    meg = glycol_water_properties(10.0, 40.0)
    dry_coil = rate_finned_coil(
        finned_length_mm=1200.0,
        finned_height_mm=800.0,
        rows=4,
        tube_pitch_mm=50.0,
        tube_od_mm=21.3,
        tube_wall_mm=2.0,
        tube_material="304",
        fin_od_mm=43.0,
        fin_pitch_mm=3.2,
        fin_thickness_mm=0.35,
        fin_material="Copper",
        airflow_m3_h=15000.0,
        t_air_in_c=10.0,
        rh_air_in_pct=50.0,
        tube_fluid="hot_water",
        t_tube_in_c=70.0,
        liquid_flow_m3_h=12.0,
        glycol_wt_pct=40.0,
        air_correlation="wang_2000",
    )
    wet_coil = rate_finned_coil(
        finned_length_mm=1200.0,
        finned_height_mm=800.0,
        rows=6,
        tube_pitch_mm=50.0,
        tube_od_mm=21.3,
        tube_wall_mm=2.0,
        tube_material="Copper",
        fin_od_mm=43.0,
        fin_pitch_mm=3.2,
        fin_thickness_mm=0.35,
        fin_material="Copper",
        airflow_m3_h=12000.0,
        t_air_in_c=32.0,
        rh_air_in_pct=70.0,
        tube_fluid="chilled_water",
        t_tube_in_c=7.0,
        liquid_flow_m3_h=14.0,
        air_correlation="wang_2000",
    )
    aud_d = dry_coil["conservation_audit"]
    aud_w = wet_coil["conservation_audit"]
    max_first_law_pct = max(aud_d["first_law_rel_err"], aud_w["first_law_rel_err"]) * 100.0
    passed = aud_d["all_passed"] and aud_w["all_passed"] and (-26.0 <= meg["freezing_point_c"] <= -22.0)
    return {
        "case_id": "BM-14",
        "name": "ASHRAE MEG Glycol & Coupled First/Second Law Conservation Audit",
        "reference": "ASHRAE (2021) Ch. 31 / Melinder (2010) + First & Second Law Conservation",
        "metric_name": "first_law_rel_err_pct",
        "computed": _round_norm(max_first_law_pct, 8),
        "reference_value": 0.0,
        "rel_err_pct": _round_norm(max_first_law_pct, 8),
        "max_allowed_err_pct": 0.0001,
        "passed": passed and max_first_law_pct <= 0.0001,
        "details": {
            "meg40_freezing_point_c": _round_norm(meg["freezing_point_c"], 2),
            "dry_coil_duty_kw": dry_coil["total_duty_kw"],
            "dry_coil_s_gen_kw_k": aud_d["second_law_s_gen_kw_k"],
            "wet_coil_duty_kw": wet_coil["total_duty_kw"],
            "wet_coil_s_gen_kw_k": aud_w["second_law_s_gen_kw_k"],
        },
    }


BENCHMARK_CASES: Dict[str, Any] = {
    "BM-01": _bm01_vdi_gnielinski,
    "BM-02": _bm02_colebrook_moody,
    "BM-03": _bm03_kern_shellside,
    "BM-04": _bm04_bell_delaware,
    "BM-05": _bm05_shah_sekulic_eps_ntu,
    "BM-06": _bm06_wang_2000_plain_fin,
    "BM-07": _bm07_gray_webb_1986,
    "BM-08": _bm08_briggs_young_robinson_briggs,
    "BM-09": _bm09_iapws_if97_r1_r4,
    "BM-10": _bm10_ashrae_moist_air,
    "BM-11": _bm11_multi_acid_dew_point,
    "BM-12": _bm12_tema_vibration,
    "BM-13": _bm13_asme_gbt150_thin_wall,
    "BM-14": _bm14_glycol_and_coil_conservation,
}


def run_literature_benchmarks(case_ids: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    """Run all (or selected) authoritative engineering literature & standard benchmarks."""
    if case_ids is None:
        selected = list(BENCHMARK_CASES.keys())
    else:
        selected = []
        for cid in case_ids:
            key = str(cid).strip().upper()
            if key not in BENCHMARK_CASES:
                raise ValueError(f"Unknown benchmark case_id {cid!r}; valid IDs: {list(BENCHMARK_CASES.keys())}.")
            selected.append(key)

    results = [BENCHMARK_CASES[cid]() for cid in selected]
    passed_count = sum(1 for r in results if r["passed"])
    max_err = max((r["rel_err_pct"] for r in results), default=0.0)
    return {
        "total_cases": len(results),
        "passed_cases": passed_count,
        "failed_cases": len(results) - passed_count,
        "all_passed": passed_count == len(results),
        "max_rel_err_pct": _round_norm(max_err, 5),
        "results": results,
    }


def format_benchmarks_markdown(report: Dict[str, Any]) -> str:
    """Format benchmark report as a Markdown comparison table."""
    lines = [
        "# Open-HX Authoritative Literature & Standard Benchmark Report",
        "",
        f"- Total Cases: **{report['total_cases']}** | Passed: **{report['passed_cases']}** | Failed: **{report['failed_cases']}** | Max Rel Err: **{report['max_rel_err_pct']}%**",
        "",
        "| ID | Benchmark | Reference | Metric | Computed | Reference Value | Rel Err (%) | Limit (%) | Status |",
        "| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :---: |",
    ]
    for r in report["results"]:
        status = "PASS" if r["passed"] else "FAIL"
        lines.append(
            f"| {r['case_id']} | {r['name']} | {r['reference']} | `{r['metric_name']}` | "
            f"{r['computed']} | {r['reference_value']} | {r['rel_err_pct']} | {r['max_allowed_err_pct']} | {status} |"
        )
    return "\n".join(lines) + "\n"


def format_benchmarks_csv(report: Dict[str, Any]) -> str:
    """Format benchmark report as RFC 4180 CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow([
        "case_id",
        "name",
        "reference",
        "metric_name",
        "computed",
        "reference_value",
        "rel_err_pct",
        "max_allowed_err_pct",
        "passed",
    ])
    for r in report["results"]:
        writer.writerow([
            r["case_id"],
            r["name"],
            r["reference"],
            r["metric_name"],
            r["computed"],
            r["reference_value"],
            r["rel_err_pct"],
            r["max_allowed_err_pct"],
            "True" if r["passed"] else "False",
        ])
    return buf.getvalue()
