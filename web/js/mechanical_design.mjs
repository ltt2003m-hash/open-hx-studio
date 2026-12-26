/**
 * OpenHX-Studio Authoritative Mechanical Solvers & 12-Type Industrial HX Process Selector (ESM)
 * Exact 1:1 mirror of src/open_hx/mechanical_design.py (<= 1e-6 cross-language parity).
 */
import { getMaterialPropsAtTemp, resolveMaterialKey } from "./hx_kernel.mjs";

export const METRIC_BOLT_STRESS_AREA_MM2 = {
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
};

export const GASKET_FACTORS = {
  spiral_wound_ss_graphite: {
    label: "304/316L Flexible Graphite Spiral-Wound (金属缠绕垫)",
    m: 3.0,
    y_mpa: 69.0,
    max_stress_mpa: 210.0,
  },
  ptfe_filled: {
    label: "Filled PTFE Sheet 3mm (改性聚四氟乙烯垫)",
    m: 2.75,
    y_mpa: 25.5,
    max_stress_mpa: 95.0,
  },
  non_asbestos_fiber: {
    label: "Non-Asbestos Aramid Fiber 3mm (无石棉耐油垫)",
    m: 2.5,
    y_mpa: 20.0,
    max_stress_mpa: 80.0,
  },
  copper_ring: {
    label: "Solid Soft Copper Flat Ring (紫铜平垫)",
    m: 4.75,
    y_mpa: 89.6,
    max_stress_mpa: 240.0,
  },
};

const YIELD_20C_MPA = {
  Copper: 70.0,
  "304": 205.0,
  "316L": 170.0,
  "20#": 245.0,
  "09CrCuSb": 245.0,
};

export const HX_CATALOG_12 = [
  {
    id: "ael",
    family: "shell_tube",
    name_en: "Fixed Tubesheet Shell & Tube (TEMA AEL/BEM)",
    name_zh: "固定管板管壳式换热器 (TEMA AEL/BEM)",
    max_p_mpa: 4.0,
    max_t_c: 350.0,
    typical_u_liq_liq: 1150.0,
    typical_u_steam_liq: 2200.0,
    typical_u_gas_liq: 85.0,
    mech_clean_shell: false,
    mech_clean_tube: true,
    handles_high_dt: false,
    acid_flue_ready: false,
    compactness_kg_m2: 36.0,
    summary_zh: "结构紧凑、造价低，管程可机械捅刷清洗；壳管温差>50°C时须校核管板温差应力或加膨胀节。",
    summary_en: "Low cost & rigid; tube-side mechanically cleanable; needs expansion joint when shell-tube dT > 50 C.",
  },
  {
    id: "beu",
    family: "shell_tube",
    name_en: "U-Tube Shell & Tube (TEMA BEU/AEU)",
    name_zh: "U型管管壳式换热器 (TEMA BEU/AEU)",
    max_p_mpa: 10.0,
    max_t_c: 420.0,
    typical_u_liq_liq: 1100.0,
    typical_u_steam_liq: 2100.0,
    typical_u_gas_liq: 80.0,
    mech_clean_shell: true,
    mech_clean_tube: false,
    handles_high_dt: true,
    acid_flue_ready: false,
    compactness_kg_m2: 38.0,
    summary_zh: "单管板自由热膨胀，无须膨胀节，高压高温与大温差工况首选；U弯处管内不易机械清洗。",
    summary_en: "Free thermal expansion without bellows; ideal for high pressure & large dT; U-bend needs clean tube fluid.",
  },
  {
    id: "aes",
    family: "shell_tube",
    name_en: "Floating-Head Shell & Tube (TEMA AES)",
    name_zh: "浮头式管壳换热器 (TEMA AES 可抽芯)",
    max_p_mpa: 6.4,
    max_t_c: 400.0,
    typical_u_liq_liq: 1080.0,
    typical_u_steam_liq: 2000.0,
    typical_u_gas_liq: 78.0,
    mech_clean_shell: true,
    mech_clean_tube: true,
    handles_high_dt: true,
    acid_flue_ready: false,
    compactness_kg_m2: 48.0,
    summary_zh: "管束可整芯抽出、壳程管程双侧均可机械清洗且消除温差应力，炼化/易结垢重工况主力。",
    summary_en: "Removable bundle allows mechanical cleaning on both sides and free thermal expansion; heavier shell.",
  },
  {
    id: "akt",
    family: "shell_tube",
    name_en: "Kettle Reboiler / Vaporizer (TEMA AKT)",
    name_zh: "釜式重沸器 / 蒸发器 (TEMA AKT)",
    max_p_mpa: 4.0,
    max_t_c: 380.0,
    typical_u_liq_liq: 950.0,
    typical_u_steam_liq: 2400.0,
    typical_u_gas_liq: 75.0,
    mech_clean_shell: true,
    mech_clean_tube: false,
    handles_high_dt: true,
    acid_flue_ready: false,
    compactness_kg_m2: 58.0,
    summary_zh: "扩径釜体自带汽液分离空间与溢流堰，专用于池沸腾汽化、精馏塔底重沸与低雾沫夹带工况。",
    summary_en: "Enlarged kettle shell provides integrated vapor disengagement space & weir for boiling/reboiling duty.",
  },
  {
    id: "coil",
    family: "finned_air",
    name_en: "Finned-Tube Duct Coil / Cooler (SRZ/SRL/GLII)",
    name_zh: "翅片管热风盘管 / 表冷器 (风道式)",
    max_p_mpa: 1.6,
    max_t_c: 260.0,
    typical_u_liq_liq: 55.0,
    typical_u_steam_liq: 48.0,
    typical_u_gas_liq: 44.0,
    mech_clean_shell: false,
    mech_clean_tube: false,
    handles_high_dt: true,
    acid_flue_ready: false,
    compactness_kg_m2: 3.4,
    summary_zh: "空气/烘道加热与空调表冷除湿主力，扩展翅片面积比 8–16×，支持 6 种成型工艺与 5 材质。",
    summary_en: "Primary choice for air heating/drying & chilled wet-coil dehumidification with 8-16x fin extension.",
  },
  {
    id: "air_cooled",
    family: "finned_air",
    name_en: "Forced-Draft Air-Cooled HX (API 661 Fin-Fan)",
    name_zh: "工业鼓风/引风空冷器 (API 661 空冷管束)",
    max_p_mpa: 6.4,
    max_t_c: 320.0,
    typical_u_liq_liq: 45.0,
    typical_u_steam_liq: 42.0,
    typical_u_gas_liq: 38.0,
    mech_clean_shell: true,
    mech_clean_tube: true,
    handles_high_dt: true,
    acid_flue_ready: false,
    compactness_kg_m2: 4.8,
    summary_zh: "无需冷却水塔，自带轴流风机群与可拆丝堵管箱，缺水地区高温工艺油/蒸汽冷凝冷却首选。",
    summary_en: "Zero cooling water required; axial fan plenum + removable plug headers for high-temp process cooling.",
  },
  {
    id: "economizer",
    family: "finned_air",
    name_en: "H-Fin Flue Gas Waste-Heat Economizer",
    name_zh: "H型鳍片烟气余热回收省煤器",
    max_p_mpa: 2.5,
    max_t_c: 420.0,
    typical_u_liq_liq: 42.0,
    typical_u_steam_liq: 40.0,
    typical_u_gas_liq: 36.0,
    mech_clean_shell: true,
    mech_clean_tube: false,
    handles_high_dt: true,
    acid_flue_ready: true,
    compactness_kg_m2: 6.2,
    summary_zh: "宽通道顺列 H 型双联鳍片抗积灰磨损，可配 ND 钢低温段，锅炉/窑炉含尘烟气余热回收首选。",
    summary_en: "Inline H-fin channels resist fly-ash fouling & erosion; ND steel cold-end handles acid dew point.",
  },
  {
    id: "spiral",
    family: "plate_compact",
    name_en: "Spiral Plate Heat Exchanger (NB/T 47004.2)",
    name_zh: "螺旋板换热器 (I型不可拆 / II型可拆)",
    max_p_mpa: 1.6,
    max_t_c: 260.0,
    typical_u_liq_liq: 1950.0,
    typical_u_steam_liq: 2400.0,
    typical_u_gas_liq: 120.0,
    mech_clean_shell: true,
    mech_clean_tube: true,
    handles_high_dt: true,
    acid_flue_ready: false,
    compactness_kg_m2: 40.0,
    summary_zh: "单通道纯逆流自冲刷防结垢、无温度交叉，高粘度/含纤维悬浮浆料与废水余热回收王者。",
    summary_en: "True counterflow single-channel self-scrubbing action; excels on viscous/fouling slurries & heat recovery.",
  },
  {
    id: "phe",
    family: "plate_compact",
    name_en: "Gasketed Plate Heat Exchanger (PHE)",
    name_zh: "可拆式板式换热器 (人字波纹板片)",
    max_p_mpa: 1.6,
    max_t_c: 160.0,
    typical_u_liq_liq: 4200.0,
    typical_u_steam_liq: 3600.0,
    typical_u_gas_liq: 140.0,
    mech_clean_shell: true,
    mech_clean_tube: true,
    handles_high_dt: true,
    acid_flue_ready: false,
    compactness_kg_m2: 14.5,
    summary_zh: "传热系数高达管壳式 3–5 倍、拆洗/增减板片极方便；受胶垫限制仅适用于 <=160°C、<=1.6 MPa 清洁液-液。",
    summary_en: "3-5x U-value of shell-tube, compact & fully cleanable; elastomer gaskets limit T <= 160 C & P <= 1.6 MPa.",
  },
  {
    id: "bphe",
    family: "plate_compact",
    name_en: "Copper-Brazed Plate HX (BPHE)",
    name_zh: "铜钎焊紧凑板式换热器 (BPHE)",
    max_p_mpa: 3.0,
    max_t_c: 200.0,
    typical_u_liq_liq: 4500.0,
    typical_u_steam_liq: 3900.0,
    typical_u_gas_liq: 130.0,
    mech_clean_shell: false,
    mech_clean_tube: false,
    handles_high_dt: true,
    acid_flue_ready: false,
    compactness_kg_m2: 6.5,
    summary_zh: "无胶垫全紫铜真空钎焊，极轻极紧凑耐 3.0 MPa，适合洁净制冷剂/液压油/热水机组，不可拆洗。",
    summary_en: "Gasket-free copper-brazed 316L stack up to 3.0 MPa; ultra-compact for clean oil/water/refrigerant, non-cleanable.",
  },
  {
    id: "double_pipe",
    family: "tubular_special",
    name_en: "Double-Pipe Hairpin HX (套管式/发夹式)",
    name_zh: "套管式 / 发夹式换热器 (高压纯逆流)",
    max_p_mpa: 16.0,
    max_t_c: 420.0,
    typical_u_liq_liq: 1350.0,
    typical_u_steam_liq: 2100.0,
    typical_u_gas_liq: 95.0,
    mech_clean_shell: true,
    mech_clean_tube: true,
    handles_high_dt: true,
    acid_flue_ready: false,
    compactness_kg_m2: 52.0,
    summary_zh: "纯逆流无温度交叉、耐超高压 (可达 16 MPa) 且支持模块化串联扩容，适合小面积高压与高粘工况。",
    summary_en: "Pure counterflow handles severe temperature crosses and high pressure (up to 16 MPa) for small/modular duties.",
  },
  {
    id: "preheater",
    family: "finned_air",
    name_en: "ND Steel Acid-Resistant Air Preheater (<0.1 MPa)",
    name_zh: "ND钢耐酸露点管式空气预热器 (常微压)",
    max_p_mpa: 0.099,
    max_t_c: 380.0,
    typical_u_liq_liq: 28.0,
    typical_u_steam_liq: 26.0,
    typical_u_gas_liq: 22.0,
    mech_clean_shell: true,
    mech_clean_tube: true,
    handles_high_dt: true,
    acid_flue_ready: true,
    compactness_kg_m2: 44.0,
    summary_zh: "常微压 (<100 kPa) 气-气烟气预热助燃空气专机，采用 09CrCuSb ND 钢抵御 H₂SO₄/HCl 酸露点腐蚀。",
    summary_en: "Atmospheric (<100 kPa) flue-gas-to-air preheater using 09CrCuSb ND steel against sulfuric acid dew-point corrosion.",
  },
];

function r(val, digits = 2) {
  const f = 10 ** digits;
  return Math.round((Number(val) + Number.EPSILON) * f) / f;
}

function getYieldAtTemp(material, tempC) {
  const key = resolveMaterialKey(material, true);
  const sy20 = YIELD_20C_MPA[key] ?? 205.0;
  const derate = Math.max(0.58, 1.0 - 0.00085 * Math.max(0.0, Number(tempC) - 20.0));
  return r(sy20 * derate, 2);
}

export function calcExternalPressureBuckling({
  shell_od_mm = 616.0,
  shell_thickness_mm = 8.0,
  unsupported_length_mm = 3000.0,
  external_pressure_mpa = 0.1013,
  design_temp_c = 150.0,
  material = "304",
  corrosion_allowance_mm = 1.5,
} = {}) {
  const doMm = Number(shell_od_mm);
  const tNom = Number(shell_thickness_mm);
  const L = Number(unsupported_length_mm);
  const pExt = Number(external_pressure_mpa);
  const ca = Number(corrosion_allowance_mm);
  const tE = tNom - ca;
  if (!(doMm > 0 && tNom > 0 && L > 0 && pExt >= 0 && tE > 0.2)) {
    throw new Error("Invalid external pressure shell geometry or thickness after corrosion.");
  }
  const props = getMaterialPropsAtTemp(material, design_temp_c, true);
  const eMpa = Number(props.e_gpa) * 1000.0;
  const nu = 0.30;
  const syT = getYieldAtTemp(material, design_temp_c);

  const doT = doMm / tE;
  const lDo = L / doMm;
  const lCrDo = 1.11 * Math.sqrt(doT);

  let regime;
  let pCrElastic;
  if (lDo < lCrDo) {
    regime = "INTERMEDIATE_CYLINDER_WINDENBURG_TRILLING";
    const denom = Math.max(0.05, lDo - 0.45 * Math.pow(tE / doMm, 0.5));
    pCrElastic = (2.60 * eMpa * Math.pow(tE / doMm, 2.5)) / denom;
  } else {
    regime = "LONG_CYLINDER_TIMOSHENKO";
    pCrElastic = ((2.0 * eMpa) / (1.0 - nu * nu)) * Math.pow(tE / doMm, 3.0);
  }

  const factorA = (pCrElastic * doT) / (2.0 * eMpa);
  const factorBMpa = Math.min(0.5 * factorA * eMpa, 0.5 * syT);
  const pAllowUg28 = (4.0 * factorBMpa) / (3.0 * doT);
  const pAllowMpa = Math.min(pAllowUg28, pCrElastic / 3.0);

  let maxUnstiffenedLenMm;
  if (pExt > 0) {
    const lMaxDo = (2.60 * eMpa * Math.pow(tE / doMm, 2.5)) / (3.0 * pExt) + 0.45 * Math.pow(tE / doMm, 0.5);
    maxUnstiffenedLenMm = r(Math.min(L * 10.0, lMaxDo * doMm), 1);
  } else {
    maxUnstiffenedLenMm = r(lCrDo * doMm, 1);
  }

  const passed = pAllowMpa >= pExt;
  const fullVacuumOk = pAllowMpa >= 0.1013;
  const rings = passed ? 0 : Math.max(1, Math.ceil(L / Math.max(150.0, maxUnstiffenedLenMm * 0.9)) - 1);

  return {
    standard: "ASME VIII-1 UG-28 / GB/T 150.3 Ch. 4",
    material: props.key,
    regime,
    effective_thickness_mm: r(tE, 3),
    do_over_t: r(doT, 2),
    l_over_do: r(lDo, 3),
    critical_l_over_do: r(lCrDo, 3),
    elastic_modulus_mpa: r(eMpa, 1),
    yield_at_temp_mpa: syT,
    factor_a: r(factorA, 6),
    factor_b_mpa: r(factorBMpa, 2),
    p_cr_elastic_mpa: r(pCrElastic, 4),
    allowable_ext_pressure_mpa: r(pAllowMpa, 4),
    design_ext_pressure_mpa: r(pExt, 4),
    safety_margin: r(pAllowMpa / Math.max(1e-6, pExt), 3),
    full_vacuum_ok: fullVacuumOk,
    max_unstiffened_length_mm: maxUnstiffenedLenMm,
    stiffener_rings_recommended: rings,
    passed,
    status: passed ? "PASS" : "FAIL_ADD_STIFFENER_OR_THICKEN",
  };
}

export function calcNozzleReinforcement({
  shell_id_mm = 600.0,
  shell_thickness_mm = 8.0,
  nozzle_od_mm = 133.0,
  nozzle_thickness_mm = 6.0,
  design_pressure_mpa = 1.0,
  design_temp_c = 150.0,
  shell_material = "304",
  nozzle_material = "304",
  weld_joint_efficiency = 0.85,
  corrosion_allowance_mm = 1.5,
  nozzle_ext_proj_mm = 120.0,
  nozzle_int_proj_mm = 0.0,
  fillet_weld_leg_mm = 6.0,
} = {}) {
  const di = Number(shell_id_mm);
  const tn = Number(shell_thickness_mm);
  const doN = Number(nozzle_od_mm);
  const tnt = Number(nozzle_thickness_mm);
  const p = Number(design_pressure_mpa);
  const ca = Number(corrosion_allowance_mm);
  const ew = Number(weld_joint_efficiency);
  const te = tn - ca;
  const tet = tnt - ca;
  if (!(di > 0 && te > 0.2 && doN > 0 && tet > 0.2 && p > 0)) {
    throw new Error("Invalid positive geometry/pressure parameters for nozzle reinforcement.");
  }

  const sShell = Number(getMaterialPropsAtTemp(shell_material, design_temp_c, true).allowable_stress_mpa);
  const sNoz = Number(getMaterialPropsAtTemp(nozzle_material, design_temp_c, true).allowable_stress_mpa);
  const fr1 = Math.min(1.0, sNoz / sShell);
  const fr2 = fr1;

  const tr = (p * di) / Math.max(1.0, 2.0 * sShell * ew - 1.2 * p);
  const dInner = doN - 2.0 * tet;
  const trn = (p * dInner) / Math.max(1.0, 2.0 * sNoz - 1.2 * p);
  const d = Math.max(1.0, dInner);

  const aReq = d * tr + 2.0 * tet * tr * (1.0 - fr1);
  const bLimit = Math.max(2.0 * d, d + 2.0 * (te + tet));
  const h1Eff = Math.min(Number(nozzle_ext_proj_mm), 2.5 * te, 2.5 * tet);
  const h2Eff = Math.min(Number(nozzle_int_proj_mm), 2.5 * te, 2.5 * tet);

  const a1Opt1 = d * (te - tr) - 2.0 * tet * (te - tr) * (1.0 - fr1);
  const a1Opt2 = 2.0 * (te + tet) * (te - tr) - 2.0 * tet * (te - tr) * (1.0 - fr1);
  const a1 = Math.max(0.0, Math.max(a1Opt1, a1Opt2));
  const a2 = Math.max(0.0, 2.0 * h1Eff * (tet - trn) * fr2) + Math.max(0.0, 2.0 * h2Eff * Math.max(0.0, tet - ca) * fr2);
  const a3 = Math.max(0.0, Number(fillet_weld_leg_mm) ** 2 * fr2);
  const aAvail = a1 + a2 + a3;
  const deficit = Math.max(0.0, aReq - aAvail);
  const passedSelf = deficit <= 1e-6;

  let padOd = 0.0;
  let padThk = 0.0;
  if (!passedSelf) {
    padOd = r(Math.min(bLimit, doN + 2.0 * Math.max(50.0, 0.45 * doN)), 1);
    const effW = Math.max(20.0, padOd - doN);
    padThk = r(Math.max(6.0, Math.min(te * 1.5, deficit / effW)), 2);
  }

  return {
    standard: "ASME VIII-1 UG-37 / GB/T 150.3 Ch. 6",
    d_opening_mm: r(d, 2),
    t_shell_req_mm: r(tr, 3),
    t_nozzle_req_mm: r(trn, 3),
    b_limit_mm: r(bLimit, 1),
    a_req_mm2: r(aReq, 2),
    a1_shell_mm2: r(a1, 2),
    a2_nozzle_mm2: r(a2, 2),
    a3_weld_mm2: r(a3, 2),
    a_avail_mm2: r(aAvail, 2),
    a_deficit_mm2: r(deficit, 2),
    reinforcement_ratio: r(aAvail / Math.max(1e-6, aReq), 3),
    self_reinforced_pass: passedSelf,
    recommended_pad_od_mm: padOd,
    recommended_pad_thk_mm: padThk,
    status: passedSelf ? "PASS_SELF_REINFORCED" : `ADD_PAD_OD${padOd}x${padThk}mm`,
  };
}

export function calcTubesheetStressUhx({
  shell_id_mm = 600.0,
  shell_thickness_mm = 8.0,
  tube_od_mm = 25.0,
  tube_wall_mm = 2.0,
  tube_pitch_mm = 32.0,
  tube_count = 236,
  tube_length_mm = 3000.0,
  tubesheet_thickness_mm = 28.0,
  design_pressure_mpa = 1.0,
  t_tube_mean_c = 110.0,
  t_shell_mean_c = 65.0,
  tube_material = "316L",
  shell_material = "304",
  tubesheet_material = "304",
  unsupported_span_mm = 650.0,
  has_expansion_joint = false,
  layout_angle_deg = 30,
  corrosion_allowance_mm = 1.5,
} = {}) {
  const di = Number(shell_id_mm);
  const tsShell = Number(shell_thickness_mm);
  const doT = Number(tube_od_mm);
  const tw = Number(tube_wall_mm);
  const pt = Number(tube_pitch_mm);
  const nt = Math.round(Number(tube_count));
  const L = Number(tube_length_mm);
  const tTs = Number(tubesheet_thickness_mm);
  const p = Number(design_pressure_mpa);
  const ca = Number(corrosion_allowance_mm);
  if (!(pt > doT && nt > 0 && L > 0 && tw < doT * 0.5)) {
    throw new Error("Invalid tubesheet geometry parameters.");
  }

  const pTube = getMaterialPropsAtTemp(tube_material, t_tube_mean_c, true);
  const pShell = getMaterialPropsAtTemp(shell_material, t_shell_mean_c, true);
  const pTs = getMaterialPropsAtTemp(tubesheet_material, Math.max(t_tube_mean_c, t_shell_mean_c), true);

  const eT = Number(pTube.e_gpa) * 1000.0;
  const eS = Number(pShell.e_gpa) * 1000.0;
  const alphaT = Number(pTube.alpha_1e6_k) * 1e-6;
  const alphaS = Number(pShell.alpha_1e6_k) * 1e-6;
  const sT = Number(pTube.allowable_stress_mpa);
  const sTs = Number(pTs.allowable_stress_mpa);

  const muStar = (pt - doT) / pt;
  const etaFac = [30, 60].includes(Math.round(Number(layout_angle_deg))) ? 0.907 : 0.785;
  const etaTema = Math.max(0.25, 1.0 - etaFac / ((pt / doT) ** 2));
  const tTsBend = (di / 3.0) * Math.sqrt(Math.max(0.01, p) / (etaTema * sTs)) + ca;
  const tTsShear = (0.31 * di * Math.max(0.01, p)) / (sTs * muStar) + ca;
  const tTsReq = Math.max(tTsBend, tTsShear, 16.0);

  const dlTube = L * alphaT * (Number(t_tube_mean_c) - 20.0);
  const dlShell = L * alphaS * (Number(t_shell_mean_c) - 20.0);
  const deltaLMm = dlTube - dlShell;

  const diT = doT - 2.0 * tw;
  const aTube1 = 0.25 * Math.PI * (doT ** 2 - diT ** 2);
  const aShell = Math.PI * (di + tsShell) * tsShell;
  const kTubes = (nt * aTube1 * eT) / L;
  const kShell = (aShell * eS) / L;
  const kShellEff = has_expansion_joint ? kShell * 0.08 : kShell;
  const kEq = (kTubes * kShellEff) / Math.max(1.0, kTubes + kShellEff);

  const fThermalTotalN = kEq * Math.abs(deltaLMm);
  const sigmaTubeMpa = fThermalTotalN / Math.max(1.0, nt * aTube1);
  const tubeInComp = deltaLMm > 0.0;

  const rg = 0.25 * Math.sqrt(doT ** 2 + diT ** 2);
  const slenderness = Number(unsupported_span_mm) / Math.max(0.5, rg);
  const syT = getYieldAtTemp(tube_material, t_tube_mean_c);
  const cTrans = Math.sqrt((2.0 * Math.PI ** 2 * eT) / Math.max(10.0, syT));
  const sigmaCr =
    slenderness >= cTrans
      ? (Math.PI ** 2 * eT) / (slenderness ** 2)
      : syT * (1.0 - (slenderness ** 2) / (2.0 * cTrans ** 2));
  const sigmaAllowComp = Math.min(sT, sigmaCr / 2.0);

  const jointLoadN = sigmaTubeMpa * aTube1;
  const allowJointLoadN = aTube1 * sT * 0.80;

  const tsThkPass = tTs >= tTsReq;
  const tubeStressPass = tubeInComp ? sigmaTubeMpa <= sigmaAllowComp : sigmaTubeMpa <= sT;
  const jointPulloutPass = jointLoadN <= allowJointLoadN;
  const overallPass = tsThkPass && tubeStressPass && jointPulloutPass;
  const recommendBellows = !has_expansion_joint && (!tubeStressPass || !jointPulloutPass);

  return {
    standard: "TEMA RCB-7.13 / ASME VIII-1 UHX & App. A",
    ligament_efficiency: r(muStar, 4),
    t_ts_bend_mm: r(tTsBend, 2),
    t_ts_shear_mm: r(tTsShear, 2),
    t_ts_req_mm: r(tTsReq, 2),
    t_ts_provided_mm: r(tTs, 2),
    delta_l_thermal_mm: r(deltaLMm, 3),
    tube_stress_state: tubeInComp ? "COMPRESSION" : "TENSION",
    sigma_tube_mpa: r(sigmaTubeMpa, 2),
    sigma_allow_mpa: r(tubeInComp ? sigmaAllowComp : sT, 2),
    sigma_cr_buckling_mpa: r(sigmaCr, 2),
    joint_load_n: r(jointLoadN, 1),
    allow_joint_load_n: r(allowJointLoadN, 1),
    has_expansion_joint: Boolean(has_expansion_joint),
    recommend_expansion_joint: recommendBellows,
    ts_thk_pass: tsThkPass,
    tube_stress_pass: tubeStressPass,
    joint_pullout_pass: jointPulloutPass,
    passed: overallPass,
    status: overallPass ? "PASS" : recommendBellows ? "REQUIRE_EXPANSION_JOINT" : "INCREASE_TUBESHEET_THICKNESS",
  };
}

export function calcFlangeBoltGasketWaters({
  design_pressure_mpa = 1.6,
  gasket_od_mm = 142.0,
  gasket_id_mm = 118.0,
  bolt_count = 8,
  bolt_nom_dia_mm = 16,
  gasket_type = "spiral_wound_ss_graphite",
  bolt_allowable_ambient_mpa = 172.0,
  bolt_allowable_design_mpa = 160.0,
  nut_factor_k = 0.20,
} = {}) {
  const p = Number(design_pressure_mpa);
  const gOd = Number(gasket_od_mm);
  const gId = Number(gasket_id_mm);
  const nb = Math.round(Number(bolt_count));
  const db = Math.round(Number(bolt_nom_dia_mm));
  if (!(gOd > gId && nb >= 4 && p >= 0)) {
    throw new Error("Invalid flange gasket/bolt dimensions.");
  }

  const gSpec = GASKET_FACTORS[gasket_type] || GASKET_FACTORS.spiral_wound_ss_graphite;
  const mFac = Number(gSpec.m);
  const yMpa = Number(gSpec.y_mpa);

  const nWidth = 0.5 * (gOd - gId);
  const b0 = 0.5 * nWidth;
  const bEff = b0 <= 6.35 ? b0 : 2.52 * Math.sqrt(b0);
  const gDia = b0 <= 6.35 ? 0.5 * (gOd + gId) : gOd - 2.0 * bEff;

  const hHydroN = 0.25 * Math.PI * (gDia ** 2) * p;
  const hpGasketN = 2.0 * bEff * Math.PI * gDia * mFac * p;
  const wm1N = hHydroN + hpGasketN;
  const wm2N = Math.PI * bEff * gDia * yMpa;

  const am1 = wm1N / Math.max(1.0, Number(bolt_allowable_design_mpa));
  const am2 = wm2N / Math.max(1.0, Number(bolt_allowable_ambient_mpa));
  const amReqMm2 = Math.max(am1, am2);

  const aBolt1 = METRIC_BOLT_STRESS_AREA_MM2[db] ?? r(0.7854 * (db - 0.9382 * 2.0) ** 2, 1);
  const abActualMm2 = nb * aBolt1;
  const boltRatio = abActualMm2 / Math.max(1e-6, amReqMm2);

  const wSeatingN = 0.5 * (amReqMm2 + abActualMm2) * Number(bolt_allowable_ambient_mpa);
  const gAreaMm2 = 0.25 * Math.PI * (gOd ** 2 - gId ** 2);
  const seatingStress = wSeatingN / Math.max(1.0, gAreaMm2);
  const crushRisk = seatingStress > Number(gSpec.max_stress_mpa);

  const fTargetTotalN = Math.min(0.70 * abActualMm2 * Number(bolt_allowable_ambient_mpa), 1.25 * Math.max(wm1N, wm2N));
  const fPerBoltN = fTargetTotalN / nb;
  const targetTorqueNm = Number(nut_factor_k) * fPerBoltN * (db / 1000.0);
  const passed = abActualMm2 >= amReqMm2 && !crushRisk;

  return {
    standard: "ASME VIII-1 Appendix 2 / GB/T 150.3 Ch. 7 (Waters)",
    gasket_type,
    gasket_label: gSpec.label,
    m_factor: mFac,
    y_seating_mpa: yMpa,
    b_eff_mm: r(bEff, 2),
    g_reaction_dia_mm: r(gDia, 2),
    wm1_operating_kn: r(wm1N / 1000.0, 2),
    wm2_seating_kn: r(wm2N / 1000.0, 2),
    am_required_mm2: r(amReqMm2, 1),
    ab_provided_mm2: r(abActualMm2, 1),
    bolt_area_ratio: r(boltRatio, 3),
    gasket_seating_stress_mpa: r(seatingStress, 2),
    gasket_crush_risk: crushRisk,
    target_bolt_torque_nm: r(targetTorqueNm, 1),
    passed,
    status: passed ? "PASS" : crushRisk ? "GASKET_CRUSH_RISK" : "UPGRADE_BOLT_SIZE_OR_GRADE",
  };
}

export function calcSaddleZickStress({
  shell_od_mm = 616.0,
  shell_thickness_mm = 8.0,
  shell_tangent_length_mm = 3000.0,
  saddle_offset_a_mm = 600.0,
  flooded_mass_kg = 4200.0,
  design_temp_c = 150.0,
  shell_material = "304",
  saddle_width_mm = 200.0,
  corrosion_allowance_mm = 1.5,
  head_depth_mm = null,
} = {}) {
  const doMm = Number(shell_od_mm);
  const tn = Number(shell_thickness_mm);
  const L = Number(shell_tangent_length_mm);
  const A = Number(saddle_offset_a_mm);
  const wKg = Number(flooded_mass_kg);
  const bs = Number(saddle_width_mm);
  const ca = Number(corrosion_allowance_mm);
  const te = tn - ca;
  const R = 0.5 * (doMm - te);
  const H = head_depth_mm != null ? Number(head_depth_mm) : 0.25 * doMm;
  if (!(R > 0 && te > 0.2 && L > 0 && wKg > 0)) {
    throw new Error("Invalid vessel dimensions or mass for Zick saddle analysis.");
  }

  const props = getMaterialPropsAtTemp(shell_material, design_temp_c, true);
  const sAllow = Number(props.allowable_stress_mpa);
  const qN = 0.5 * wKg * 9.80665;

  // Zick (1951) Table 1 exact coefficients for 120-degree saddle contact angle (unstiffened shell)
  const k2 = 1.171;
  const k7 = L / R >= 8.0 ? 0.0528 : Math.max(0.0132, 0.0132 + (0.0528 - 0.0132) * (L / (8.0 * R)));

  const termSpan = (1.0 + (2.0 * (R ** 2 - H ** 2)) / (L ** 2)) / (1.0 + (4.0 * H) / (3.0 * L)) - (4.0 * A) / L;
  const sigma1 = ((qN * L) / (4.0 * Math.PI * R ** 2 * te)) * Math.abs(termSpan);

  const termSad = 1.0 - (1.0 - A / L + (R ** 2 - H ** 2) / Math.max(1.0, 2.0 * A * L)) / (1.0 + (4.0 * H) / (3.0 * L));
  const sigma2 = ((qN * A) / (Math.PI * R ** 2 * te)) * Math.abs(termSad);

  const tauShear = ((k2 * qN) / (R * te)) * ((L - 2.0 * A) / (L + (4.0 * H) / 3.0));

  const effW = bs + 1.56 * Math.sqrt(R * te);
  const sigma4Comp = qN / (4.0 * te * effW);
  const sigma4Bend = A > 0.5 * R ? (3.0 * k7 * qN) / (2.0 * te ** 2) : (3.0 * k7 * 0.25 * qN) / (2.0 * te ** 2);
  const sigma4 = sigma4Comp + sigma4Bend;

  const sHornAllow = 1.25 * sAllow;
  const tauAllow = 0.80 * sAllow;
  const passed = sigma1 <= sAllow && sigma2 <= sAllow && tauShear <= tauAllow && sigma4 <= sHornAllow;
  const wearPlate = sigma4 > sHornAllow;

  return {
    standard: "L.P. Zick (1951) / NB/T 47042 (120° Twin Saddle)",
    saddle_reaction_kn: r(qN / 1000.0, 2),
    a_over_l: r(A / L, 3),
    sigma1_midspan_mpa: r(sigma1, 2),
    sigma2_saddle_mpa: r(sigma2, 2),
    tau_shear_mpa: r(tauShear, 2),
    sigma4_horn_mpa: r(sigma4, 2),
    allowable_stress_mpa: r(sAllow, 2),
    allowable_horn_mpa: r(sHornAllow, 2),
    allowable_shear_mpa: r(tauAllow, 2),
    wear_plate_recommended: wearPlate,
    passed,
    status: passed ? "PASS" : wearPlate ? "ADD_SADDLE_WEAR_PLATE" : "INCREASE_SHELL_THICKNESS",
  };
}

export function recommendHeatExchangers({
  hot_fluid = "steam",
  cold_fluid = "water",
  t_hot_in_c = 150.0,
  t_hot_out_c = 110.0,
  t_cold_in_c = 25.0,
  t_cold_out_c = 75.0,
  duty_kw = 500.0,
  design_pressure_mpa = 0.6,
  fouling_level = "moderate",
  corrosive_acid = false,
  need_mech_clean = false,
  tube_material = "316L",
  shell_material = "304",
} = {}) {
  const dt1 = Number(t_hot_in_c) - Number(t_cold_out_c);
  const dt2 = Number(t_hot_out_c) - Number(t_cold_in_c);
  if (dt1 <= 0.1 || dt2 <= 0.1) {
    throw new Error(`Second-Law temperature cross violation: hot (${t_hot_in_c}->${t_hot_out_c} C) vs cold (${t_cold_in_c}->${t_cold_out_c} C).`);
  }
  const lmtd = Math.abs(dt1 - dt2) < 1e-4 ? dt1 : (dt1 - dt2) / Math.log(dt1 / dt2);
  const qW = Math.max(1.0, Number(duty_kw)) * 1000.0;
  const tMax = Math.max(Number(t_hot_in_c), Number(t_cold_out_c));
  const dtShellTube = Math.abs(0.5 * (Number(t_hot_in_c) + Number(t_hot_out_c)) - 0.5 * (Number(t_cold_in_c) + Number(t_cold_out_c)));
  const tempCross = Number(t_cold_out_c) > Number(t_hot_out_c);

  const hotIsGas = hot_fluid === "flue_gas" || hot_fluid === "air";
  const coldIsGas = cold_fluid === "flue_gas" || cold_fluid === "air";
  const isGasGas = hotIsGas && coldIsGas;
  const isGasLiq = hotIsGas !== coldIsGas;
  const isSteamLiq = (hot_fluid === "steam" && !coldIsGas) || (cold_fluid === "steam" && !hotIsGas);
  const isBoiling = cold_fluid === "boiling_process";
  const isSlurry = hot_fluid === "viscous_slurry" || cold_fluid === "viscous_slurry";
  const foulingMult = { clean: 1.0, moderate: 0.86, heavy: 0.70 }[fouling_level] ?? 0.86;
  const p = Number(design_pressure_mpa);

  const ranked = HX_CATALOG_12.map((item) => {
    let score = 52.0;
    const reasons = [];
    const warnings = [];
    let eligible = true;

    let uBase;
    if (isGasGas) uBase = item.typical_u_gas_liq * 0.65;
    else if (isGasLiq) uBase = item.typical_u_gas_liq;
    else if (isSteamLiq) uBase = item.typical_u_steam_liq;
    else uBase = item.typical_u_liq_liq;
    const uEff = Math.max(12.0, uBase * foulingMult);
    const ft = tempCross && item.family === "shell_tube" ? 0.82 : 0.96;
    const areaM2 = qW / (uEff * lmtd * ft);
    const estMassKg = Math.max(35.0, areaM2 * item.compactness_kg_m2);

    if (p > item.max_p_mpa) {
      eligible = false;
      score -= 45;
      warnings.push(`设计压力 ${p} MPa 超出该机型上限 ${item.max_p_mpa} MPa`);
    }
    if (tMax > item.max_t_c) {
      eligible = false;
      score -= 40;
      warnings.push(`最高温度 ${tMax}°C 超出该机型上限 ${item.max_t_c}°C`);
    }

    if (isGasGas) {
      if (item.id === "preheater") {
        score += 36;
        reasons.push("气-气烟气预热专机，压降低且支持 ND 钢抗酸露点");
      } else if (item.id === "economizer") {
        score += 10;
        warnings.push("省煤器多用于烟气-水，气-气传热推荐优先采用管式空预器");
      } else {
        score -= 22;
      }
    } else if (isGasLiq) {
      if (["coil", "air_cooled", "economizer"].includes(item.id)) {
        score += 26;
        reasons.push("扩展翅片面积比高，完美补偿气侧低传热系数");
        if (hot_fluid === "flue_gas" && item.id === "economizer") {
          score += 12;
          reasons.push("H型顺列鳍片抗烟灰堵塞与冲刷磨损");
        }
        if (hot_fluid === "flue_gas" && item.id === "coil") {
          score -= 10;
          warnings.push("密片距普通盘管用于含尘烟气易积灰，优先选 H 型省煤器");
        }
      } else {
        score -= 25;
        warnings.push("光管/板式用于气液换热气侧阻力过大、体积笨重");
      }
    } else {
      if (item.family === "finned_air") {
        eligible = false;
        score -= 50;
        warnings.push("翅片空冷/空预机型不适用于液-液或纯蒸汽-液换热");
      }
      if (isBoiling && item.id === "akt") {
        score += 32;
        reasons.push("釜式大汽液空间防止沸腾夹带");
      }
      if (isSlurry) {
        if (item.id === "spiral") {
          score += 32;
          reasons.push("单流道自冲刷特性极度适合高粘/含固浆料");
        } else if (item.id === "phe" || item.id === "bphe") {
          score -= 30;
          warnings.push("窄板片流道极易被纤维/颗粒堵塞");
        }
      }
      if (!isSlurry && !isBoiling && (item.id === "phe" || item.id === "bphe")) {
        score += fouling_level === "clean" ? 22 : 8;
        reasons.push(`超高传热系数 U≈${Math.round(uEff)} W/m²K，占地与金属重量极省`);
      }
    }

    if (dtShellTube > 50.0 && !item.handles_high_dt) {
      score -= 12;
      warnings.push(`管壳温差 ${dtShellTube.toFixed(0)}°C > 50°C，固定管板须增设膨胀节`);
    } else if (dtShellTube > 50.0 && ["beu", "aes", "spiral"].includes(item.id)) {
      score += 10;
      reasons.push("天然适应大温差热膨胀，免额外膨胀节");
    }

    if (tempCross && ["spiral", "phe", "bphe", "double_pipe"].includes(item.id)) {
      score += 10;
      reasons.push("纯逆流布置支持温度交叉 (T_cold_out > T_hot_out)");
    } else if (tempCross && item.family === "shell_tube") {
      score -= 8;
      warnings.push("存在温度交叉，多管程管壳需降额 F_T 或双壳串联");
    }

    if (need_mech_clean || fouling_level === "heavy") {
      if (item.mech_clean_shell && item.mech_clean_tube) {
        score += 14;
        reasons.push("双侧可拆机械清洗，适应重结垢");
      } else if (!item.mech_clean_tube) {
        score -= 16;
        warnings.push("不可机械拆洗，重结垢工况慎用");
      }
    }

    if (corrosive_acid) {
      if (item.acid_flue_ready) {
        score += 18;
        reasons.push("支持 09CrCuSb ND 钢抗多酸露点腐蚀");
      }
      if (item.id === "bphe") {
        score -= 25;
        warnings.push("紫铜钎料不耐酸/含氨强腐蚀");
      }
    }

    if (p >= 4.0 && ["beu", "double_pipe", "aes"].includes(item.id)) {
      score += 12;
      reasons.push("高压工况强度裕度充足");
    }
    if (areaM2 < 12.0 && item.id === "double_pipe") {
      score += 14;
      reasons.push("小面积模块化套管造价与交期优势明显");
    }

    return {
      id: item.id,
      name_zh: item.name_zh,
      name_en: item.name_en,
      family: item.family,
      eligible,
      score: r(Math.max(5.0, Math.min(99.0, score)), 1),
      u_est_w_m2k: r(uEff, 1),
      area_est_m2: r(areaM2, 2),
      est_mass_kg: r(estMassKg, 1),
      max_p_mpa: item.max_p_mpa,
      max_t_c: item.max_t_c,
      reasons: reasons.length ? reasons : [item.summary_zh],
      warnings,
      summary_zh: item.summary_zh,
      summary_en: item.summary_en,
      recommended_tube_mat: corrosive_acid ? "09CrCuSb" : tube_material,
      recommended_shell_mat: corrosive_acid && item.id === "preheater" ? "09CrCuSb" : shell_material,
    };
  });

  ranked.sort((a, b) => Number(b.eligible) - Number(a.eligible) || b.score - a.score);
  return {
    lmtd_c: r(lmtd, 2),
    temp_cross: tempCross,
    dt_shell_tube_c: r(dtShellTube, 1),
    duty_kw: r(duty_kw, 2),
    top3: ranked.slice(0, 3),
    all_12: ranked,
  };
}

export function formatMechanicalCalcReport(extBuckling, nozzleReinf, tubesheetUhx, flangeWaters, saddleZick, equipmentTag = "HX-001") {
  return [
    "==============================================================================",
    `OPENHX-STUDIO MECHANICAL INTEGRITY CALCULATION SHEET | TAG: ${equipmentTag}`,
    "Standards: ASME BPVC Sec. VIII Div. 1 (UG-28/UG-37/UHX/App.2) | GB/T 150.3 | TEMA | Zick",
    "DISCLAIMER: Engineering calculation report; statutory pressure vessel stamp",
    "(>= 0.1 MPa) requires review & seal by a licensed pressure vessel design unit.",
    "==============================================================================",
    "",
    "[1] EXTERNAL PRESSURE & VACUUM BUCKLING (UG-28 / GB/T 150.3 Ch. 4)",
    `    Status: ${extBuckling.status} | Regime: ${extBuckling.regime}`,
    `    Do/t=${extBuckling.do_over_t} | L/Do=${extBuckling.l_over_do} | A=${extBuckling.factor_a} | B=${extBuckling.factor_b_mpa} MPa`,
    `    P_cr_elastic=${extBuckling.p_cr_elastic_mpa} MPa | [P]_ext=${extBuckling.allowable_ext_pressure_mpa} MPa vs P_ext=${extBuckling.design_ext_pressure_mpa} MPa`,
    `    Full Vacuum OK: ${extBuckling.full_vacuum_ok} | Max Unstiffened L=${extBuckling.max_unstiffened_length_mm} mm | Rings=${extBuckling.stiffener_rings_recommended}`,
    "",
    "[2] NOZZLE OPENING EQUAL-AREA REINFORCEMENT (UG-37 / GB/T 150.3 Ch. 6)",
    `    Status: ${nozzleReinf.status} | Opening d=${nozzleReinf.d_opening_mm} mm`,
    `    A_req=${nozzleReinf.a_req_mm2} mm2 | A_avail=${nozzleReinf.a_avail_mm2} mm2 (A1=${nozzleReinf.a1_shell_mm2}, A2=${nozzleReinf.a2_nozzle_mm2}, A3=${nozzleReinf.a3_weld_mm2})`,
    `    Reinforcement Ratio=${nozzleReinf.reinforcement_ratio} | Pad=${nozzleReinf.recommended_pad_od_mm} x ${nozzleReinf.recommended_pad_thk_mm} mm`,
    "",
    "[3] FIXED TUBESHEET BENDING, THERMAL EXPANSION & PULL-OUT (TEMA / UHX)",
    `    Status: ${tubesheetUhx.status} | Ligament mu*=${tubesheetUhx.ligament_efficiency}`,
    `    Tubesheet t_req=${tubesheetUhx.t_ts_req_mm} mm (bend=${tubesheetUhx.t_ts_bend_mm}, shear=${tubesheetUhx.t_ts_shear_mm}) vs provided ${tubesheetUhx.t_ts_provided_mm} mm`,
    `    Differential dL=${tubesheetUhx.delta_l_thermal_mm} mm | Tube Stress=${tubesheetUhx.sigma_tube_mpa} MPa (${tubesheetUhx.tube_stress_state}) vs Allow ${tubesheetUhx.sigma_allow_mpa} MPa`,
    `    Joint Pull-Out=${tubesheetUhx.joint_load_n} N vs Allow ${tubesheetUhx.allow_joint_load_n} N | Recommend Bellows: ${tubesheetUhx.recommend_expansion_joint}`,
    "",
    "[4] BOLTED FLANGE GASKET & TORQUE (ASME App. 2 / Waters)",
    `    Status: ${flangeWaters.status} | Gasket: ${flangeWaters.gasket_label}`,
    `    Wm1(op)=${flangeWaters.wm1_operating_kn} kN | Wm2(seat)=${flangeWaters.wm2_seating_kn} kN`,
    `    Bolt Area Am_req=${flangeWaters.am_required_mm2} mm2 vs Ab_prov=${flangeWaters.ab_provided_mm2} mm2 (ratio=${flangeWaters.bolt_area_ratio})`,
    `    Seating Stress=${flangeWaters.gasket_seating_stress_mpa} MPa | Target Assembly Torque=${flangeWaters.target_bolt_torque_nm} N·m`,
    "",
    "[5] HORIZONTAL TWIN-SADDLE LOCAL STRESS (L.P. Zick 1951 / 120 deg)",
    `    Status: ${saddleZick.status} | Reaction Q=${saddleZick.saddle_reaction_kn} kN | A/L=${saddleZick.a_over_l}`,
    `    sigma1(mid)=${saddleZick.sigma1_midspan_mpa} MPa | sigma2(sad)=${saddleZick.sigma2_saddle_mpa} MPa | tau=${saddleZick.tau_shear_mpa} MPa`,
    `    sigma4(horn)=${saddleZick.sigma4_horn_mpa} MPa vs 1.25*S=${saddleZick.allowable_horn_mpa} MPa | Wear Plate Needed: ${saddleZick.wear_plate_recommended}`,
    "==============================================================================",
  ].join("\n") + "\n";
}
