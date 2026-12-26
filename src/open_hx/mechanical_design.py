"""Authoritative Pressure-Vessel Mechanical Solvers & 12-Type Industrial HX Process Selector.

Implements 5 engineering mechanical solvers per published ASME BPVC Sec. VIII Div. 1,
GB/T 150.3-2011, TEMA 10th Ed., and L.P. Zick (1951):
  1. External-Pressure & Vacuum Buckling (ASME UG-28 / GB/T 150.3 Ch. 4 / Windenburg-Trilling)
  2. Nozzle Opening Equal-Area Reinforcement (ASME UG-37 / GB/T 150.3 Ch. 6)
  3. Fixed Tubesheet Bending, Differential Thermal Expansion, Buckling & Pull-Out (TEMA RCB-7 / ASME UHX)
  4. Bolted Flange Waters Gasket & Bolt Load + Assembly Torque (ASME VIII-1 App. 2 / GB/T 150.3 Ch. 7)
  5. Horizontal Vessel Twin-Saddle Local Stress Analysis (L.P. Zick 1951 / NB/T 47042)

Plus a Process-First 12-Type Industrial Heat-Exchanger Auto-Selector & Unified Sizing Engine covering:
  ael, beu, aes, akt, coil, air_cooled, economizer, spiral, phe, bphe, double_pipe, preheater.
"""

from __future__ import annotations

import math
from typing import Any

from .materials import get_material_props_at_temp, resolve_material_key

# Exact ASME / ISO coarse-thread bolt root tensile stress area (mm^2)
METRIC_BOLT_STRESS_AREA_MM2: dict[int, float] = {
    12: 84.3,
    14: 115.0,
    16: 157.0,
    18: 192.0,
    20: 245.0,
    22: 303.0,
    24: 353.0,
    27: 459.0,
    30: 561.0,
    33: 694.0,
    36: 817.0,
}

# ASME VIII-1 Appendix 2 Table 2-5.1 gasket factors (m, y_mpa, max_seating_mpa)
GASKET_FACTORS: dict[str, dict[str, Any]] = {
    "spiral_wound_ss_graphite": {
        "label": "304/316L Flexible Graphite Spiral-Wound (金属缠绕垫)",
        "m": 3.0,
        "y_mpa": 69.0,
        "max_stress_mpa": 210.0,
    },
    "ptfe_filled": {
        "label": "Filled PTFE Sheet 3mm (改性聚四氟乙烯垫)",
        "m": 2.75,
        "y_mpa": 25.5,
        "max_stress_mpa": 95.0,
    },
    "non_asbestos_fiber": {
        "label": "Non-Asbestos Aramid Fiber 3mm (无石棉耐油垫)",
        "m": 2.5,
        "y_mpa": 20.0,
        "max_stress_mpa": 80.0,
    },
    "copper_ring": {
        "label": "Solid Soft Copper Flat Ring (紫铜平垫)",
        "m": 4.75,
        "y_mpa": 89.6,
        "max_stress_mpa": 240.0,
    },
}

# Yield strength reference at 20 C (MPa) for 5 shop alloys (ASME II-D / GB/T 150.2)
_YIELD_20C_MPA: dict[str, float] = {
    "Copper": 70.0,
    "304": 205.0,
    "316L": 170.0,
    "20#": 245.0,
    "09CrCuSb": 245.0,
}

# Unified 12-Type Industrial Heat-Exchanger Catalog
HX_CATALOG_12: list[dict[str, Any]] = [
    {
        "id": "ael",
        "family": "shell_tube",
        "name_en": "Fixed Tubesheet Shell & Tube (TEMA AEL/BEM)",
        "name_zh": "固定管板管壳式换热器 (TEMA AEL/BEM)",
        "max_p_mpa": 4.0,
        "max_t_c": 350.0,
        "typical_u_liq_liq": 1150.0,
        "typical_u_steam_liq": 2200.0,
        "typical_u_gas_liq": 85.0,
        "mech_clean_shell": False,
        "mech_clean_tube": True,
        "handles_high_dt": False,
        "acid_flue_ready": False,
        "compactness_kg_m2": 36.0,
        "summary_zh": "结构紧凑、造价低，管程可机械捅刷清洗；壳管温差>50°C时须校核管板温差应力或加膨胀节。",
        "summary_en": "Low cost & rigid; tube-side mechanically cleanable; needs expansion joint when shell-tube dT > 50 C.",
    },
    {
        "id": "beu",
        "family": "shell_tube",
        "name_en": "U-Tube Shell & Tube (TEMA BEU/AEU)",
        "name_zh": "U型管管壳式换热器 (TEMA BEU/AEU)",
        "max_p_mpa": 10.0,
        "max_t_c": 420.0,
        "typical_u_liq_liq": 1100.0,
        "typical_u_steam_liq": 2100.0,
        "typical_u_gas_liq": 80.0,
        "mech_clean_shell": True,
        "mech_clean_tube": False,
        "handles_high_dt": True,
        "acid_flue_ready": False,
        "compactness_kg_m2": 38.0,
        "summary_zh": "单管板自由热膨胀，无须膨胀节，高压高温与大温差工况首选；U弯处管内不易机械清洗。",
        "summary_en": "Free thermal expansion without bellows; ideal for high pressure & large dT; U-bend needs clean tube fluid.",
    },
    {
        "id": "aes",
        "family": "shell_tube",
        "name_en": "Floating-Head Shell & Tube (TEMA AES)",
        "name_zh": "浮头式管壳换热器 (TEMA AES 可抽芯)",
        "max_p_mpa": 6.4,
        "max_t_c": 400.0,
        "typical_u_liq_liq": 1080.0,
        "typical_u_steam_liq": 2000.0,
        "typical_u_gas_liq": 78.0,
        "mech_clean_shell": True,
        "mech_clean_tube": True,
        "handles_high_dt": True,
        "acid_flue_ready": False,
        "compactness_kg_m2": 48.0,
        "summary_zh": "管束可整芯抽出、壳程管程双侧均可机械清洗且消除温差应力，炼化/易结垢重工况主力。",
        "summary_en": "Removable bundle allows mechanical cleaning on both sides and free thermal expansion; heavier shell.",
    },
    {
        "id": "akt",
        "family": "shell_tube",
        "name_en": "Kettle Reboiler / Vaporizer (TEMA AKT)",
        "name_zh": "釜式重沸器 / 蒸发器 (TEMA AKT)",
        "max_p_mpa": 4.0,
        "max_t_c": 380.0,
        "typical_u_liq_liq": 950.0,
        "typical_u_steam_liq": 2400.0,
        "typical_u_gas_liq": 75.0,
        "mech_clean_shell": True,
        "mech_clean_tube": False,
        "handles_high_dt": True,
        "acid_flue_ready": False,
        "compactness_kg_m2": 58.0,
        "summary_zh": "扩径釜体自带汽液分离空间与溢流堰，专用于池沸腾汽化、精馏塔底重沸与低雾沫夹带工况。",
        "summary_en": "Enlarged kettle shell provides integrated vapor disengagement space & weir for boiling/reboiling duty.",
    },
    {
        "id": "coil",
        "family": "finned_air",
        "name_en": "Finned-Tube Duct Coil / Cooler (SRZ/SRL/GLII)",
        "name_zh": "翅片管热风盘管 / 表冷器 (风道式)",
        "max_p_mpa": 1.6,
        "max_t_c": 260.0,
        "typical_u_liq_liq": 55.0,
        "typical_u_steam_liq": 48.0,
        "typical_u_gas_liq": 44.0,
        "mech_clean_shell": False,
        "mech_clean_tube": False,
        "handles_high_dt": True,
        "acid_flue_ready": False,
        "compactness_kg_m2": 3.4,
        "summary_zh": "空气/烘道加热与空调表冷除湿主力，扩展翅片面积比 8–16×，支持 6 种成型工艺与 5 材质。",
        "summary_en": "Primary choice for air heating/drying & chilled wet-coil dehumidification with 8-16x fin extension.",
    },
    {
        "id": "air_cooled",
        "family": "finned_air",
        "name_en": "Forced-Draft Air-Cooled HX (API 661 Fin-Fan)",
        "name_zh": "工业鼓风/引风空冷器 (API 661 空冷管束)",
        "max_p_mpa": 6.4,
        "max_t_c": 320.0,
        "typical_u_liq_liq": 45.0,
        "typical_u_steam_liq": 42.0,
        "typical_u_gas_liq": 38.0,
        "mech_clean_shell": True,
        "mech_clean_tube": True,
        "handles_high_dt": True,
        "acid_flue_ready": False,
        "compactness_kg_m2": 4.8,
        "summary_zh": "无需冷却水塔，自带轴流风机群与可拆丝堵管箱，缺水地区高温工艺油/蒸汽冷凝冷却首选。",
        "summary_en": "Zero cooling water required; axial fan plenum + removable plug headers for high-temp process cooling.",
    },
    {
        "id": "economizer",
        "family": "finned_air",
        "name_en": "H-Fin Flue Gas Waste-Heat Economizer",
        "name_zh": "H型鳍片烟气余热回收省煤器",
        "max_p_mpa": 2.5,
        "max_t_c": 420.0,
        "typical_u_liq_liq": 42.0,
        "typical_u_steam_liq": 40.0,
        "typical_u_gas_liq": 36.0,
        "mech_clean_shell": True,
        "mech_clean_tube": False,
        "handles_high_dt": True,
        "acid_flue_ready": True,
        "compactness_kg_m2": 6.2,
        "summary_zh": "宽通道顺列 H 型双联鳍片抗积灰磨损，可配 ND 钢低温段，锅炉/窑炉含尘烟气余热回收首选。",
        "summary_en": "Inline H-fin channels resist fly-ash fouling & erosion; ND steel cold-end handles acid dew point.",
    },
    {
        "id": "spiral",
        "family": "plate_compact",
        "name_en": "Spiral Plate Heat Exchanger (NB/T 47004.2)",
        "name_zh": "螺旋板换热器 (I型不可拆 / II型可拆)",
        "max_p_mpa": 1.6,
        "max_t_c": 260.0,
        "typical_u_liq_liq": 1950.0,
        "typical_u_steam_liq": 2400.0,
        "typical_u_gas_liq": 120.0,
        "mech_clean_shell": True,
        "mech_clean_tube": True,
        "handles_high_dt": True,
        "acid_flue_ready": False,
        "compactness_kg_m2": 40.0,
        "summary_zh": "单通道纯逆流自冲刷防结垢、无温度交叉，高粘度/含纤维悬浮浆料与废水余热回收王者。",
        "summary_en": "True counterflow single-channel self-scrubbing action; excels on viscous/fouling slurries & heat recovery.",
    },
    {
        "id": "phe",
        "family": "plate_compact",
        "name_en": "Gasketed Plate Heat Exchanger (PHE)",
        "name_zh": "可拆式板式换热器 (人字波纹板片)",
        "max_p_mpa": 1.6,
        "max_t_c": 160.0,
        "typical_u_liq_liq": 4200.0,
        "typical_u_steam_liq": 3600.0,
        "typical_u_gas_liq": 140.0,
        "mech_clean_shell": True,
        "mech_clean_tube": True,
        "handles_high_dt": True,
        "acid_flue_ready": False,
        "compactness_kg_m2": 14.5,
        "summary_zh": "传热系数高达管壳式 3–5 倍、拆洗/增减板片极方便；受胶垫限制仅适用于 <=160°C、<=1.6 MPa 清洁液-液。",
        "summary_en": "3-5x U-value of shell-tube, compact & fully cleanable; elastomer gaskets limit T <= 160 C & P <= 1.6 MPa.",
    },
    {
        "id": "bphe",
        "family": "plate_compact",
        "name_en": "Copper-Brazed Plate HX (BPHE)",
        "name_zh": "铜钎焊紧凑板式换热器 (BPHE)",
        "max_p_mpa": 3.0,
        "max_t_c": 200.0,
        "typical_u_liq_liq": 4500.0,
        "typical_u_steam_liq": 3900.0,
        "typical_u_gas_liq": 130.0,
        "mech_clean_shell": False,
        "mech_clean_tube": False,
        "handles_high_dt": True,
        "acid_flue_ready": False,
        "compactness_kg_m2": 6.5,
        "summary_zh": "无胶垫全紫铜真空钎焊，极轻极紧凑耐 3.0 MPa，适合洁净制冷剂/液压油/热水机组，不可拆洗。",
        "summary_en": "Gasket-free copper-brazed 316L stack up to 3.0 MPa; ultra-compact for clean oil/water/refrigerant, non-cleanable.",
    },
    {
        "id": "double_pipe",
        "family": "tubular_special",
        "name_en": "Double-Pipe Hairpin HX (套管式/发夹式)",
        "name_zh": "套管式 / 发夹式换热器 (高压纯逆流)",
        "max_p_mpa": 16.0,
        "max_t_c": 420.0,
        "typical_u_liq_liq": 1350.0,
        "typical_u_steam_liq": 2100.0,
        "typical_u_gas_liq": 95.0,
        "mech_clean_shell": True,
        "mech_clean_tube": True,
        "handles_high_dt": True,
        "acid_flue_ready": False,
        "compactness_kg_m2": 52.0,
        "summary_zh": "纯逆流无温度交叉、耐超高压 (可达 16 MPa) 且支持模块化串联扩容，适合小面积高压与高粘工况。",
        "summary_en": "Pure counterflow handles severe temperature crosses and high pressure (up to 16 MPa) for small/modular duties.",
    },
    {
        "id": "preheater",
        "family": "finned_air",
        "name_en": "ND Steel Acid-Resistant Air Preheater (<0.1 MPa)",
        "name_zh": "ND钢耐酸露点管式空气预热器 (常微压)",
        "max_p_mpa": 0.099,
        "max_t_c": 380.0,
        "typical_u_liq_liq": 28.0,
        "typical_u_steam_liq": 26.0,
        "typical_u_gas_liq": 22.0,
        "mech_clean_shell": True,
        "mech_clean_tube": True,
        "handles_high_dt": True,
        "acid_flue_ready": True,
        "compactness_kg_m2": 44.0,
        "summary_zh": "常微压 (<100 kPa) 气-气烟气预热助燃空气专机，采用 09CrCuSb ND 钢抵御 H₂SO₄/HCl 酸露点腐蚀。",
        "summary_en": "Atmospheric (<100 kPa) flue-gas-to-air preheater using 09CrCuSb ND steel against sulfuric acid dew-point corrosion.",
    },
]


def _get_yield_at_temp(material: str, temp_c: float) -> float:
    key = resolve_material_key(material, strict_5alloy_mode=True)
    sy20 = _YIELD_20C_MPA.get(key, 205.0)
    # Conservative temperature derating factor per ASME II-D / GB/T 150.2
    derate = max(0.58, 1.0 - 0.00085 * max(0.0, float(temp_c) - 20.0))
    return round(sy20 * derate, 2)


def calc_external_pressure_buckling(
    shell_od_mm: float,
    shell_thickness_mm: float,
    unsupported_length_mm: float,
    external_pressure_mpa: float = 0.1013,
    design_temp_c: float = 150.0,
    material: str = "304",
    corrosion_allowance_mm: float = 1.5,
) -> dict[str, Any]:
    """External-pressure / vacuum cylindrical shell buckling check (ASME VIII-1 UG-28 / GB/T 150.3 Ch. 4).

    Uses Windenburg-Trilling (1934) elastic buckling pressure for intermediate cylinders and
    Timoshenko long-cylinder formula, bounded by material tangent-modulus yield plateau (Factor B)
    with standard code safety factor SF = 3.0.
    """
    do = float(shell_od_mm)
    t_nom = float(shell_thickness_mm)
    L = float(unsupported_length_mm)
    p_ext = float(external_pressure_mpa)
    ca = float(corrosion_allowance_mm)
    if do <= 0 or t_nom <= 0 or L <= 0 or p_ext < 0:
        raise ValueError("shell_od_mm, shell_thickness_mm, unsupported_length_mm must be > 0 and external_pressure_mpa >= 0.")
    t_e = t_nom - ca
    if t_e <= 0.2:
        raise ValueError(f"Effective thickness t_e = {t_e:.2f} mm after corrosion allowance is <= 0.2 mm.")

    props = get_material_props_at_temp(material, design_temp_c, strict_5alloy_mode=True)
    e_mpa = float(props["e_gpa"]) * 1000.0
    nu = 0.30
    sy_t = _get_yield_at_temp(material, design_temp_c)

    do_t = do / t_e
    l_do = L / do
    l_cr_do = 1.11 * math.sqrt(do_t)

    if l_do < l_cr_do:
        regime = "INTERMEDIATE_CYLINDER_WINDENBURG_TRILLING"
        denom = max(0.05, l_do - 0.45 * math.pow(t_e / do, 0.5))
        p_cr_elastic = (2.60 * e_mpa * math.pow(t_e / do, 2.5)) / denom
    else:
        regime = "LONG_CYLINDER_TIMOSHENKO"
        p_cr_elastic = (2.0 * e_mpa / (1.0 - nu * nu)) * math.pow(t_e / do, 3.0)

    # ASME UG-28 strain factor A and inelastic stress factor B
    factor_a = (p_cr_elastic * do_t) / (2.0 * e_mpa)
    b_elastic = 0.5 * factor_a * e_mpa
    b_plastic_cap = 0.5 * sy_t
    factor_b_mpa = min(b_elastic, b_plastic_cap)
    p_allow_ug28 = (4.0 * factor_b_mpa) / (3.0 * do_t)
    p_allow_elastic = p_cr_elastic / 3.0
    p_allow_mpa = min(p_allow_ug28, p_allow_elastic)

    # Back-calculate max unsupported length before needing stiffening rings at p_ext
    if p_ext > 0:
        l_max_do = (2.60 * e_mpa * math.pow(t_e / do, 2.5)) / (3.0 * p_ext) + 0.45 * math.pow(t_e / do, 0.5)
        max_unstiffened_len_mm = round(min(L * 10.0, l_max_do * do), 1)
    else:
        max_unstiffened_len_mm = round(l_cr_do * do, 1)

    passed = p_allow_mpa >= p_ext
    full_vacuum_ok = p_allow_mpa >= 0.1013
    stiffener_rings_needed = 0 if passed else max(1, int(math.ceil(L / max(150.0, max_unstiffened_len_mm * 0.9))) - 1)

    return {
        "standard": "ASME VIII-1 UG-28 / GB/T 150.3 Ch. 4",
        "material": props["key"],
        "regime": regime,
        "effective_thickness_mm": round(t_e, 3),
        "do_over_t": round(do_t, 2),
        "l_over_do": round(l_do, 3),
        "critical_l_over_do": round(l_cr_do, 3),
        "elastic_modulus_mpa": round(e_mpa, 1),
        "yield_at_temp_mpa": sy_t,
        "factor_a": round(factor_a, 6),
        "factor_b_mpa": round(factor_b_mpa, 2),
        "p_cr_elastic_mpa": round(p_cr_elastic, 4),
        "allowable_ext_pressure_mpa": round(p_allow_mpa, 4),
        "design_ext_pressure_mpa": round(p_ext, 4),
        "safety_margin": round(p_allow_mpa / max(1e-6, p_ext), 3),
        "full_vacuum_ok": full_vacuum_ok,
        "max_unstiffened_length_mm": max_unstiffened_len_mm,
        "stiffener_rings_recommended": stiffener_rings_needed,
        "passed": passed,
        "status": "PASS" if passed else "FAIL_ADD_STIFFENER_OR_THICKEN",
    }


def calc_nozzle_reinforcement(
    shell_id_mm: float,
    shell_thickness_mm: float,
    nozzle_od_mm: float,
    nozzle_thickness_mm: float,
    design_pressure_mpa: float,
    design_temp_c: float = 150.0,
    shell_material: str = "304",
    nozzle_material: str = "304",
    weld_joint_efficiency: float = 0.85,
    corrosion_allowance_mm: float = 1.5,
    nozzle_ext_proj_mm: float = 120.0,
    nozzle_int_proj_mm: float = 0.0,
    fillet_weld_leg_mm: float = 6.0,
) -> dict[str, Any]:
    """Nozzle opening equal-area reinforcement calculation (ASME VIII-1 UG-37 / GB/T 150.3 Ch. 6)."""
    di = float(shell_id_mm)
    tn = float(shell_thickness_mm)
    do_n = float(nozzle_od_mm)
    tnt = float(nozzle_thickness_mm)
    p = float(design_pressure_mpa)
    ca = float(corrosion_allowance_mm)
    ew = float(weld_joint_efficiency)

    te = tn - ca
    tet = tnt - ca
    if di <= 0 or te <= 0.2 or do_n <= 0 or tet <= 0.2 or p <= 0:
        raise ValueError("Invalid positive geometry/pressure parameters for nozzle reinforcement.")

    s_shell = float(get_material_props_at_temp(shell_material, design_temp_c, strict_5alloy_mode=True)["allowable_stress_mpa"])
    s_noz = float(get_material_props_at_temp(nozzle_material, design_temp_c, strict_5alloy_mode=True)["allowable_stress_mpa"])
    fr1 = min(1.0, s_noz / s_shell)
    fr2 = fr1

    # Shell required thickness (E=1.0 when nozzle does not intersect main longitudinal seam, else ew)
    tr = (p * di) / max(1.0, 2.0 * s_shell * ew - 1.2 * p)
    d_inner_corr = do_n - 2.0 * tet
    trn = (p * d_inner_corr) / max(1.0, 2.0 * s_noz * 1.0 - 1.2 * p)
    d = max(1.0, d_inner_corr)

    # Required reinforcement area A_req (UG-37(c))
    a_req = d * tr * 1.0 + 2.0 * tet * tr * (1.0 - fr1)

    # Reinforcement boundary width B and effective heights h1, h2
    b_limit = max(2.0 * d, d + 2.0 * (te + tet))
    h1_eff = min(float(nozzle_ext_proj_mm), 2.5 * te, 2.5 * tet)
    h2_eff = min(float(nozzle_int_proj_mm), 2.5 * te, 2.5 * tet)

    # Available areas A1 (shell), A2 (nozzle), A3 (fillet welds)
    a1_opt1 = d * (te - tr) - 2.0 * tet * (te - tr) * (1.0 - fr1)
    a1_opt2 = 2.0 * (te + tet) * (te - tr) - 2.0 * tet * (te - tr) * (1.0 - fr1)
    a1 = max(0.0, max(a1_opt1, a1_opt2))
    a2 = max(0.0, 2.0 * h1_eff * (tet - trn) * fr2) + max(0.0, 2.0 * h2_eff * max(0.0, tet - ca) * fr2)
    a3 = max(0.0, float(fillet_weld_leg_mm) ** 2 * fr2)
    a_avail = a1 + a2 + a3

    deficit = max(0.0, a_req - a_avail)
    passed_self = deficit <= 1e-6

    # Auto-size reinforcing pad if required
    if not passed_self:
        pad_od = round(min(b_limit, do_n + 2.0 * max(50.0, 0.45 * do_n)), 1)
        eff_pad_width = max(20.0, pad_od - do_n)
        pad_thk_req = round(max(6.0, min(te * 1.5, deficit / eff_pad_width)), 2)
    else:
        pad_od = 0.0
        pad_thk_req = 0.0

    return {
        "standard": "ASME VIII-1 UG-37 / GB/T 150.3 Ch. 6",
        "d_opening_mm": round(d, 2),
        "t_shell_req_mm": round(tr, 3),
        "t_nozzle_req_mm": round(trn, 3),
        "b_limit_mm": round(b_limit, 1),
        "a_req_mm2": round(a_req, 2),
        "a1_shell_mm2": round(a1, 2),
        "a2_nozzle_mm2": round(a2, 2),
        "a3_weld_mm2": round(a3, 2),
        "a_avail_mm2": round(a_avail, 2),
        "a_deficit_mm2": round(deficit, 2),
        "reinforcement_ratio": round(a_avail / max(1e-6, a_req), 3),
        "self_reinforced_pass": passed_self,
        "recommended_pad_od_mm": pad_od,
        "recommended_pad_thk_mm": pad_thk_req,
        "status": "PASS_SELF_REINFORCED" if passed_self else f"ADD_PAD_OD{pad_od:g}x{pad_thk_req:g}mm",
    }


def calc_tubesheet_stress_uhx(
    shell_id_mm: float,
    shell_thickness_mm: float,
    tube_od_mm: float,
    tube_wall_mm: float,
    tube_pitch_mm: float,
    tube_count: int,
    tube_length_mm: float,
    tubesheet_thickness_mm: float,
    design_pressure_mpa: float,
    t_tube_mean_c: float = 110.0,
    t_shell_mean_c: float = 65.0,
    tube_material: str = "316L",
    shell_material: str = "304",
    tubesheet_material: str = "304",
    unsupported_span_mm: float = 650.0,
    has_expansion_joint: bool = False,
    layout_angle_deg: int = 30,
    corrosion_allowance_mm: float = 1.5,
) -> dict[str, Any]:
    """Fixed tubesheet bending, differential thermal expansion, tube buckling & pull-out check (TEMA RCB-7 / ASME UHX)."""
    di = float(shell_id_mm)
    ts_shell = float(shell_thickness_mm)
    do_t = float(tube_od_mm)
    tw = float(tube_wall_mm)
    pt = float(tube_pitch_mm)
    nt = int(tube_count)
    L = float(tube_length_mm)
    t_ts = float(tubesheet_thickness_mm)
    p = float(design_pressure_mpa)
    ca = float(corrosion_allowance_mm)

    if pt <= do_t or nt <= 0 or L <= 0 or tw >= do_t * 0.5:
        raise ValueError("Invalid tubesheet geometry parameters.")

    p_tube = get_material_props_at_temp(tube_material, t_tube_mean_c, strict_5alloy_mode=True)
    p_shell = get_material_props_at_temp(shell_material, t_shell_mean_c, strict_5alloy_mode=True)
    p_ts = get_material_props_at_temp(tubesheet_material, max(t_tube_mean_c, t_shell_mean_c), strict_5alloy_mode=True)

    e_t = float(p_tube["e_gpa"]) * 1000.0
    e_s = float(p_shell["e_gpa"]) * 1000.0
    alpha_t = float(p_tube["alpha_1e6_k"]) * 1e-6
    alpha_s = float(p_shell["alpha_1e6_k"]) * 1e-6
    s_t = float(p_tube["allowable_stress_mpa"])
    s_ts = float(p_ts["allowable_stress_mpa"])

    # Ligament efficiency & TEMA RCB-7.13 bending + shear thickness
    mu_star = (pt - do_t) / pt
    eta_factor = 0.907 if int(layout_angle_deg) in (30, 60) else 0.785
    eta_tema = max(0.25, 1.0 - eta_factor / ((pt / do_t) ** 2))
    f_tema = 1.0
    t_ts_bend = (f_tema * di / 3.0) * math.sqrt(max(0.01, p) / (eta_tema * s_ts)) + ca
    t_ts_shear = (0.31 * di * max(0.01, p)) / (s_ts * mu_star) + ca
    t_ts_req = max(t_ts_bend, t_ts_shear, 16.0)

    # Differential thermal expansion delta_L (mm)
    dl_tube = L * alpha_t * (float(t_tube_mean_c) - 20.0)
    dl_shell = L * alpha_s * (float(t_shell_mean_c) - 20.0)
    delta_l_mm = dl_tube - dl_shell  # >0 means tubes hotter (in compression)

    # Axial spring stiffness coupling (N/mm)
    di_t = do_t - 2.0 * tw
    a_tube_1 = 0.25 * math.pi * (do_t ** 2 - di_t ** 2)
    a_shell = math.pi * (di + ts_shell) * ts_shell
    k_tubes = (nt * a_tube_1 * e_t) / L
    k_shell = (a_shell * e_s) / L
    # Expansion joint reduces shell axial stiffness by ~92% (typical 2-ply bellows)
    k_shell_eff = k_shell * 0.08 if has_expansion_joint else k_shell
    k_eq = (k_tubes * k_shell_eff) / max(1.0, k_tubes + k_shell_eff)

    f_thermal_total_n = k_eq * abs(delta_l_mm)
    sigma_tube_mpa = f_thermal_total_n / max(1.0, nt * a_tube_1)
    tube_in_compression = delta_l_mm > 0.0

    # Tube Euler/Johnson buckling check when tubes are in compression
    rg = 0.25 * math.sqrt(do_t ** 2 + di_t ** 2)
    slenderness = float(unsupported_span_mm) / max(0.5, rg)
    sy_t = _get_yield_at_temp(tube_material, t_tube_mean_c)
    c_trans = math.sqrt(2.0 * (math.pi ** 2) * e_t / max(10.0, sy_t))
    if slenderness >= c_trans:
        sigma_cr_buckling = (math.pi ** 2 * e_t) / (slenderness ** 2)
    else:
        sigma_cr_buckling = sy_t * (1.0 - (slenderness ** 2) / (2.0 * c_trans ** 2))
    # ASME UHX safety factor FS = 2.0 on buckling
    sigma_allow_comp = min(s_t, sigma_cr_buckling / 2.0)

    # Tube-to-tubesheet joint pull-out force (ASME VIII-1 App. A, strength-welded + light-expanded f_r=0.80)
    joint_load_n = sigma_tube_mpa * a_tube_1
    allow_joint_load_n = a_tube_1 * s_t * 0.80

    ts_thk_pass = t_ts >= t_ts_req
    tube_stress_pass = (sigma_tube_mpa <= sigma_allow_comp) if tube_in_compression else (sigma_tube_mpa <= s_t)
    joint_pullout_pass = joint_load_n <= allow_joint_load_n
    overall_pass = ts_thk_pass and tube_stress_pass and joint_pullout_pass
    recommend_bellows = (not has_expansion_joint) and (not tube_stress_pass or not joint_pullout_pass)

    return {
        "standard": "TEMA RCB-7.13 / ASME VIII-1 UHX & App. A",
        "ligament_efficiency": round(mu_star, 4),
        "t_ts_bend_mm": round(t_ts_bend, 2),
        "t_ts_shear_mm": round(t_ts_shear, 2),
        "t_ts_req_mm": round(t_ts_req, 2),
        "t_ts_provided_mm": round(t_ts, 2),
        "delta_l_thermal_mm": round(delta_l_mm, 3),
        "tube_stress_state": "COMPRESSION" if tube_in_compression else "TENSION",
        "sigma_tube_mpa": round(sigma_tube_mpa, 2),
        "sigma_allow_mpa": round(sigma_allow_comp if tube_in_compression else s_t, 2),
        "sigma_cr_buckling_mpa": round(sigma_cr_buckling, 2),
        "joint_load_n": round(joint_load_n, 1),
        "allow_joint_load_n": round(allow_joint_load_n, 1),
        "has_expansion_joint": bool(has_expansion_joint),
        "recommend_expansion_joint": recommend_bellows,
        "ts_thk_pass": ts_thk_pass,
        "tube_stress_pass": tube_stress_pass,
        "joint_pullout_pass": joint_pullout_pass,
        "passed": overall_pass,
        "status": "PASS" if overall_pass else ("REQUIRE_EXPANSION_JOINT" if recommend_bellows else "INCREASE_TUBESHEET_THICKNESS"),
    }


def calc_flange_bolt_gasket_waters(
    design_pressure_mpa: float,
    gasket_od_mm: float,
    gasket_id_mm: float,
    bolt_count: int,
    bolt_nom_dia_mm: int,
    gasket_type: str = "spiral_wound_ss_graphite",
    bolt_allowable_ambient_mpa: float = 172.0,
    bolt_allowable_design_mpa: float = 160.0,
    nut_factor_k: float = 0.20,
) -> dict[str, Any]:
    """Bolted flange gasket seating, operating bolt load & target torque (ASME VIII-1 App. 2 / Waters)."""
    p = float(design_pressure_mpa)
    g_od = float(gasket_od_mm)
    g_id = float(gasket_id_mm)
    nb = int(bolt_count)
    db = int(bolt_nom_dia_mm)

    if g_od <= g_id or nb < 4 or p < 0:
        raise ValueError("Invalid flange gasket/bolt dimensions.")

    g_spec = GASKET_FACTORS.get(gasket_type, GASKET_FACTORS["spiral_wound_ss_graphite"])
    m_fac = float(g_spec["m"])
    y_mpa = float(g_spec["y_mpa"])

    n_width = 0.5 * (g_od - g_id)
    b0 = 0.5 * n_width
    b_eff = b0 if b0 <= 6.35 else 2.52 * math.sqrt(b0)
    g_dia = 0.5 * (g_od + g_id) if b0 <= 6.35 else (g_od - 2.0 * b_eff)

    # Operating & gasket seating loads (N)
    h_hydro_n = 0.25 * math.pi * (g_dia ** 2) * p
    hp_gasket_n = 2.0 * b_eff * math.pi * g_dia * m_fac * p
    wm1_operating_n = h_hydro_n + hp_gasket_n
    wm2_seating_n = math.pi * b_eff * g_dia * y_mpa

    am1 = wm1_operating_n / max(1.0, float(bolt_allowable_design_mpa))
    am2 = wm2_seating_n / max(1.0, float(bolt_allowable_ambient_mpa))
    am_req_mm2 = max(am1, am2)

    # Lookup exact ISO metric bolt root area or compute approximate
    a_bolt_1 = METRIC_BOLT_STRESS_AREA_MM2.get(db, round(0.7854 * (db - 0.9382 * 2.0) ** 2, 1))
    ab_actual_mm2 = nb * a_bolt_1
    bolt_ratio = ab_actual_mm2 / max(1e-6, am_req_mm2)

    # ASME Appendix 2 seating design load W = 0.5 * (Am + Ab) * Sa
    w_seating_design_n = 0.5 * (am_req_mm2 + ab_actual_mm2) * float(bolt_allowable_ambient_mpa)
    gasket_contact_area_mm2 = 0.25 * math.pi * (g_od ** 2 - g_id ** 2)
    seating_stress_mpa = w_seating_design_n / max(1.0, gasket_contact_area_mm2)
    crush_risk = seating_stress_mpa > float(g_spec["max_stress_mpa"])

    # Recommended workshop assembly bolt preload (1.25x controlling load, capped at 0.70*Ab*Sa)
    f_target_total_n = min(0.70 * ab_actual_mm2 * float(bolt_allowable_ambient_mpa), 1.25 * max(wm1_operating_n, wm2_seating_n))
    f_per_bolt_n = f_target_total_n / nb
    target_torque_nm = float(nut_factor_k) * f_per_bolt_n * (db / 1000.0)

    passed = (ab_actual_mm2 >= am_req_mm2) and (not crush_risk)
    return {
        "standard": "ASME VIII-1 Appendix 2 / GB/T 150.3 Ch. 7 (Waters)",
        "gasket_type": gasket_type,
        "gasket_label": g_spec["label"],
        "m_factor": m_fac,
        "y_seating_mpa": y_mpa,
        "b_eff_mm": round(b_eff, 2),
        "g_reaction_dia_mm": round(g_dia, 2),
        "wm1_operating_kn": round(wm1_operating_n / 1000.0, 2),
        "wm2_seating_kn": round(wm2_seating_n / 1000.0, 2),
        "am_required_mm2": round(am_req_mm2, 1),
        "ab_provided_mm2": round(ab_actual_mm2, 1),
        "bolt_area_ratio": round(bolt_ratio, 3),
        "gasket_seating_stress_mpa": round(seating_stress_mpa, 2),
        "gasket_crush_risk": crush_risk,
        "target_bolt_torque_nm": round(target_torque_nm, 1),
        "passed": passed,
        "status": "PASS" if passed else ("GASKET_CRUSH_RISK" if crush_risk else "UPGRADE_BOLT_SIZE_OR_GRADE"),
    }


def calc_saddle_zick_stress(
    shell_od_mm: float,
    shell_thickness_mm: float,
    shell_tangent_length_mm: float,
    saddle_offset_a_mm: float,
    flooded_mass_kg: float,
    design_temp_c: float = 150.0,
    shell_material: str = "304",
    saddle_width_mm: float = 200.0,
    corrosion_allowance_mm: float = 1.5,
    head_depth_mm: float | None = None,
) -> dict[str, Any]:
    """Horizontal twin-saddle local stress analysis (L.P. Zick 1951 / NB/T 47042, 120 deg contact angle)."""
    do = float(shell_od_mm)
    tn = float(shell_thickness_mm)
    L = float(shell_tangent_length_mm)
    A = float(saddle_offset_a_mm)
    w_kg = float(flooded_mass_kg)
    bs = float(saddle_width_mm)
    ca = float(corrosion_allowance_mm)

    te = tn - ca
    R = 0.5 * (do - te)
    H = float(head_depth_mm) if head_depth_mm is not None else (0.25 * do)
    if R <= 0 or te <= 0.2 or L <= 0 or w_kg <= 0:
        raise ValueError("Invalid vessel dimensions or mass for Zick saddle analysis.")

    props = get_material_props_at_temp(shell_material, design_temp_c, strict_5alloy_mode=True)
    s_allow = float(props["allowable_stress_mpa"])
    q_n = 0.5 * w_kg * 9.80665  # Reaction force per saddle (N)

    # Zick (1951) Table 1 exact coefficients for 120-degree saddle contact angle (unstiffened shell)
    k2 = 1.171
    k7 = 0.0528 if (L / R) >= 8.0 else max(0.0132, 0.0132 + (0.0528 - 0.0132) * (L / (8.0 * R)))

    # 1. Longitudinal bending stress at midspan sigma_1 (MPa)
    term_span = (1.0 + 2.0 * (R ** 2 - H ** 2) / (L ** 2)) / (1.0 + 4.0 * H / (3.0 * L)) - 4.0 * A / L
    sigma_1 = (q_n * L / (4.0 * math.pi * (R ** 2) * te)) * abs(term_span)

    # 2. Longitudinal bending stress over saddle sigma_2 (MPa)
    term_sad = 1.0 - (1.0 - A / L + (R ** 2 - H ** 2) / max(1.0, 2.0 * A * L)) / (1.0 + 4.0 * H / (3.0 * L))
    sigma_2 = (q_n * A / (math.pi * (R ** 2) * te)) * abs(term_sad)

    # 3. Tangential shear stress in shell at saddle tau (MPa)
    tau_shear = (k2 * q_n / (R * te)) * ((L - 2.0 * A) / (L + 4.0 * H / 3.0))

    # 4. Circumferential combined stress at saddle horn sigma_4 (MPa)
    eff_w = bs + 1.56 * math.sqrt(R * te)
    sigma_4_comp = q_n / (4.0 * te * eff_w)
    sigma_4_bend = (3.0 * k7 * q_n) / (2.0 * (te ** 2)) if A > 0.5 * R else (3.0 * k7 * 0.25 * q_n) / (2.0 * (te ** 2))
    sigma_4 = sigma_4_comp + sigma_4_bend

    s_horn_allow = 1.25 * s_allow
    tau_allow = 0.80 * s_allow
    passed = (sigma_1 <= s_allow) and (sigma_2 <= s_allow) and (tau_shear <= tau_allow) and (sigma_4 <= s_horn_allow)
    wear_plate_needed = sigma_4 > s_horn_allow

    return {
        "standard": "L.P. Zick (1951) / NB/T 47042 (120° Twin Saddle)",
        "saddle_reaction_kn": round(q_n / 1000.0, 2),
        "a_over_l": round(A / L, 3),
        "sigma1_midspan_mpa": round(sigma_1, 2),
        "sigma2_saddle_mpa": round(sigma_2, 2),
        "tau_shear_mpa": round(tau_shear, 2),
        "sigma4_horn_mpa": round(sigma_4, 2),
        "allowable_stress_mpa": round(s_allow, 2),
        "allowable_horn_mpa": round(s_horn_allow, 2),
        "allowable_shear_mpa": round(tau_allow, 2),
        "wear_plate_recommended": wear_plate_needed,
        "passed": passed,
        "status": "PASS" if passed else ("ADD_SADDLE_WEAR_PLATE" if wear_plate_needed else "INCREASE_SHELL_THICKNESS"),
    }


def _calc_counterflow_lmtd(thi: float, tho: float, tci: float, tco: float) -> float:
    dt1 = thi - tco
    dt2 = tho - tci
    if dt1 <= 0.1 or dt2 <= 0.1:
        raise ValueError(f"Second-Law temperature cross violation: hot ({thi}->{tho} C) vs cold ({tci}->{tco} C).")
    if abs(dt1 - dt2) < 1e-4:
        return dt1
    return (dt1 - dt2) / math.log(dt1 / dt2)


def recommend_heat_exchangers(
    hot_fluid: str = "steam",
    cold_fluid: str = "water",
    t_hot_in_c: float = 150.0,
    t_hot_out_c: float = 110.0,
    t_cold_in_c: float = 25.0,
    t_cold_out_c: float = 75.0,
    duty_kw: float = 500.0,
    design_pressure_mpa: float = 0.6,
    fouling_level: str = "moderate",
    corrosive_acid: bool = False,
    need_mech_clean: bool = False,
    tube_material: str = "316L",
    shell_material: str = "304",
) -> dict[str, Any]:
    """Process-first 12-type industrial heat exchanger selector & comparative sizing engine."""
    lmtd = _calc_counterflow_lmtd(float(t_hot_in_c), float(t_hot_out_c), float(t_cold_in_c), float(t_cold_out_c))
    q_w = max(1.0, float(duty_kw)) * 1000.0
    t_max = max(float(t_hot_in_c), float(t_cold_out_c))
    dt_shell_tube = abs(0.5 * (float(t_hot_in_c) + float(t_hot_out_c)) - 0.5 * (float(t_cold_in_c) + float(t_cold_out_c)))
    temp_cross = float(t_cold_out_c) > float(t_hot_out_c)

    hot_is_gas = hot_fluid in ("flue_gas", "air")
    cold_is_gas = cold_fluid in ("flue_gas", "air")
    is_gas_gas = hot_is_gas and cold_is_gas
    is_gas_liq = hot_is_gas != cold_is_gas
    is_steam_liq = (hot_fluid == "steam" and not cold_is_gas) or (cold_fluid == "steam" and not hot_is_gas)
    is_boiling = cold_fluid == "boiling_process"
    is_slurry = hot_fluid == "viscous_slurry" or cold_fluid == "viscous_slurry"

    fouling_mult = {"clean": 1.0, "moderate": 0.86, "heavy": 0.70}.get(fouling_level, 0.86)
    p = float(design_pressure_mpa)

    ranked: list[dict[str, Any]] = []
    for item in HX_CATALOG_12:
        score = 52.0
        reasons: list[str] = []
        warnings: list[str] = []
        eligible = True

        # Select realistic overall U (W/m2K) based on phase pairing
        if is_gas_gas:
            u_base = item["typical_u_gas_liq"] * 0.65
        elif is_gas_liq:
            u_base = item["typical_u_gas_liq"]
        elif is_steam_liq:
            u_base = item["typical_u_steam_liq"]
        else:
            u_base = item["typical_u_liq_liq"]
        u_eff = max(12.0, u_base * fouling_mult)

        # Temperature cross correction F_T (multipass shell-tube drops when t_cold_out > t_hot_out)
        ft = 0.82 if (temp_cross and item["family"] == "shell_tube") else 0.96
        area_m2 = q_w / (u_eff * lmtd * ft)
        est_mass_kg = max(35.0, area_m2 * item["compactness_kg_m2"])

        # Hard physical & regulatory boundaries
        if p > item["max_p_mpa"]:
            eligible = False
            score -= 45
            warnings.append(f"设计压力 {p:g} MPa 超出该机型上限 {item['max_p_mpa']:g} MPa")
        if t_max > item["max_t_c"]:
            eligible = False
            score -= 40
            warnings.append(f"最高温度 {t_max:g}°C 超出该机型上限 {item['max_t_c']:g}°C")

        # Domain suitability scoring
        if is_gas_gas:
            if item["id"] == "preheater":
                score += 36
                reasons.append("气-气烟气预热专机，压降低且支持 ND 钢抗酸露点")
            elif item["id"] == "economizer":
                score += 10
                warnings.append("省煤器多用于烟气-水，气-气传热推荐优先采用管式空预器")
            else:
                score -= 22
        elif is_gas_liq:
            if item["id"] in ("coil", "air_cooled", "economizer"):
                score += 26
                reasons.append("扩展翅片面积比高，完美补偿气侧低传热系数")
                if hot_fluid == "flue_gas" and item["id"] == "economizer":
                    score += 12
                    reasons.append("H型顺列鳍片抗烟灰堵塞与冲刷磨损")
                if hot_fluid == "flue_gas" and item["id"] == "coil":
                    score -= 10
                    warnings.append("密片距普通盘管用于含尘烟气易积灰，优先选 H 型省煤器")
            else:
                score -= 25
                warnings.append("光管/板式用于气液换热气侧阻力过大、体积笨重")
        else:
            # Liquid-liquid or steam-liquid
            if item["family"] == "finned_air":
                eligible = False
                score -= 50
                warnings.append("翅片空冷/空预机型不适用于液-液或纯蒸汽-液换热")
            if is_boiling and item["id"] == "akt":
                score += 32
                reasons.append("釜式大汽液空间防止沸腾夹带")
            if is_slurry:
                if item["id"] == "spiral":
                    score += 32
                    reasons.append("单流道自冲刷特性极度适合高粘/含固浆料")
                elif item["id"] in ("phe", "bphe"):
                    score -= 30
                    warnings.append("窄板片流道极易被纤维/颗粒堵塞")
            if not is_slurry and not is_boiling and item["id"] in ("phe", "bphe"):
                score += 22 if fouling_level == "clean" else 8
                reasons.append(f"超高传热系数 U≈{u_eff:.0f} W/m²K，占地与金属重量极省")

        if dt_shell_tube > 50.0 and not item["handles_high_dt"]:
            score -= 12
            warnings.append(f"管壳温差 {dt_shell_tube:.0f}°C > 50°C，固定管板须增设膨胀节")
        elif dt_shell_tube > 50.0 and item["id"] in ("beu", "aes", "spiral"):
            score += 10
            reasons.append("天然适应大温差热膨胀，免额外膨胀节")

        if temp_cross and item["id"] in ("spiral", "phe", "bphe", "double_pipe"):
            score += 10
            reasons.append("纯逆流布置支持温度交叉 (T_cold_out > T_hot_out)")
        elif temp_cross and item["family"] == "shell_tube":
            score -= 8
            warnings.append("存在温度交叉，多管程管壳需降额 F_T 或双壳串联")

        if need_mech_clean or fouling_level == "heavy":
            if item["mech_clean_shell"] and item["mech_clean_tube"]:
                score += 14
                reasons.append("双侧可拆机械清洗，适应重结垢")
            elif not item["mech_clean_tube"]:
                score -= 16
                warnings.append("不可机械拆洗，重结垢工况慎用")

        if corrosive_acid:
            if item["acid_flue_ready"]:
                score += 18
                reasons.append("支持 09CrCuSb ND 钢抗多酸露点腐蚀")
            if item["id"] == "bphe":
                score -= 25
                warnings.append("紫铜钎料不耐酸/含氨强腐蚀")

        if p >= 4.0 and item["id"] in ("beu", "double_pipe", "aes"):
            score += 12
            reasons.append("高压工况强度裕度充足")

        if area_m2 < 12.0 and item["id"] == "double_pipe":
            score += 14
            reasons.append("小面积模块化套管造价与交期优势明显")

        score = round(max(5.0, min(99.0, score)), 1)
        ranked.append({
            "id": item["id"],
            "name_zh": item["name_zh"],
            "name_en": item["name_en"],
            "family": item["family"],
            "eligible": eligible,
            "score": score,
            "u_est_w_m2k": round(u_eff, 1),
            "area_est_m2": round(area_m2, 2),
            "est_mass_kg": round(est_mass_kg, 1),
            "max_p_mpa": item["max_p_mpa"],
            "max_t_c": item["max_t_c"],
            "reasons": reasons or [item["summary_zh"]],
            "warnings": warnings,
            "summary_zh": item["summary_zh"],
            "summary_en": item["summary_en"],
            "recommended_tube_mat": "09CrCuSb" if corrosive_acid else tube_material,
            "recommended_shell_mat": "09CrCuSb" if (corrosive_acid and item["id"] == "preheater") else shell_material,
        })

    ranked.sort(key=lambda x: (x["eligible"], x["score"]), reverse=True)
    return {
        "lmtd_c": round(lmtd, 2),
        "temp_cross": temp_cross,
        "dt_shell_tube_c": round(dt_shell_tube, 1),
        "duty_kw": round(float(duty_kw), 2),
        "top3": ranked[:3],
        "all_12": ranked,
    }


def format_mechanical_calc_report(
    ext_buckling: dict[str, Any],
    nozzle_reinf: dict[str, Any],
    tubesheet_uhx: dict[str, Any],
    flange_waters: dict[str, Any],
    saddle_zick: dict[str, Any],
    equipment_tag: str = "HX-001",
) -> str:
    """Generate structured workshop & engineering mechanical calculation sheet (.TXT)."""
    lines = [
        "=" * 78,
        f"OPENHX-STUDIO MECHANICAL INTEGRITY CALCULATION SHEET | TAG: {equipment_tag}",
        "Standards: ASME BPVC Sec. VIII Div. 1 (UG-28/UG-37/UHX/App.2) | GB/T 150.3 | TEMA | Zick",
        "DISCLAIMER: Engineering pre-design & workshop verification report; statutory",
        "pressure vessel stamp (>= 0.1 MPa) requires licensed design institution review.",
        "=" * 78,
        "",
        "[1] EXTERNAL PRESSURE & VACUUM BUCKLING (UG-28 / GB/T 150.3 Ch. 4)",
        f"    Status: {ext_buckling['status']} | Regime: {ext_buckling['regime']}",
        f"    Do/t={ext_buckling['do_over_t']} | L/Do={ext_buckling['l_over_do']} | A={ext_buckling['factor_a']} | B={ext_buckling['factor_b_mpa']} MPa",
        f"    P_cr_elastic={ext_buckling['p_cr_elastic_mpa']} MPa | [P]_ext={ext_buckling['allowable_ext_pressure_mpa']} MPa vs P_ext={ext_buckling['design_ext_pressure_mpa']} MPa",
        f"    Full Vacuum OK: {ext_buckling['full_vacuum_ok']} | Max Unstiffened L={ext_buckling['max_unstiffened_length_mm']} mm | Rings={ext_buckling['stiffener_rings_recommended']}",
        "",
        "[2] NOZZLE OPENING EQUAL-AREA REINFORCEMENT (UG-37 / GB/T 150.3 Ch. 6)",
        f"    Status: {nozzle_reinf['status']} | Opening d={nozzle_reinf['d_opening_mm']} mm",
        f"    A_req={nozzle_reinf['a_req_mm2']} mm2 | A_avail={nozzle_reinf['a_avail_mm2']} mm2 (A1={nozzle_reinf['a1_shell_mm2']}, A2={nozzle_reinf['a2_nozzle_mm2']}, A3={nozzle_reinf['a3_weld_mm2']})",
        f"    Reinforcement Ratio={nozzle_reinf['reinforcement_ratio']} | Pad={nozzle_reinf['recommended_pad_od_mm']} x {nozzle_reinf['recommended_pad_thk_mm']} mm",
        "",
        "[3] FIXED TUBESHEET BENDING, THERMAL EXPANSION & PULL-OUT (TEMA / UHX)",
        f"    Status: {tubesheet_uhx['status']} | Ligament mu*={tubesheet_uhx['ligament_efficiency']}",
        f"    Tubesheet t_req={tubesheet_uhx['t_ts_req_mm']} mm (bend={tubesheet_uhx['t_ts_bend_mm']}, shear={tubesheet_uhx['t_ts_shear_mm']}) vs provided {tubesheet_uhx['t_ts_provided_mm']} mm",
        f"    Differential dL={tubesheet_uhx['delta_l_thermal_mm']} mm | Tube Stress={tubesheet_uhx['sigma_tube_mpa']} MPa ({tubesheet_uhx['tube_stress_state']}) vs Allow {tubesheet_uhx['sigma_allow_mpa']} MPa",
        f"    Joint Pull-Out={tubesheet_uhx['joint_load_n']} N vs Allow {tubesheet_uhx['allow_joint_load_n']} N | Recommend Bellows: {tubesheet_uhx['recommend_expansion_joint']}",
        "",
        "[4] BOLTED FLANGE GASKET & TORQUE (ASME App. 2 / Waters)",
        f"    Status: {flange_waters['status']} | Gasket: {flange_waters['gasket_label']}",
        f"    Wm1(op)={flange_waters['wm1_operating_kn']} kN | Wm2(seat)={flange_waters['wm2_seating_kn']} kN",
        f"    Bolt Area Am_req={flange_waters['am_required_mm2']} mm2 vs Ab_prov={flange_waters['ab_provided_mm2']} mm2 (ratio={flange_waters['bolt_area_ratio']})",
        f"    Seating Stress={flange_waters['gasket_seating_stress_mpa']} MPa | Target Assembly Torque={flange_waters['target_bolt_torque_nm']} N·m",
        "",
        "[5] HORIZONTAL TWIN-SADDLE LOCAL STRESS (L.P. Zick 1951 / 120 deg)",
        f"    Status: {saddle_zick['status']} | Reaction Q={saddle_zick['saddle_reaction_kn']} kN | A/L={saddle_zick['a_over_l']}",
        f"    sigma1(mid)={saddle_zick['sigma1_midspan_mpa']} MPa | sigma2(sad)={saddle_zick['sigma2_saddle_mpa']} MPa | tau={saddle_zick['tau_shear_mpa']} MPa",
        f"    sigma4(horn)={saddle_zick['sigma4_horn_mpa']} MPa vs 1.25*S={saddle_zick['allowable_horn_mpa']} MPa | Wear Plate Needed: {saddle_zick['wear_plate_recommended']}",
        "=" * 78,
    ]
    return "\n".join(lines) + "\n"
