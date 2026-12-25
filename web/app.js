import * as THREE from "./vendor/three.module.min.js";
import { OrbitControls } from "./vendor/OrbitControls.js";
import { GLTFLoader } from "./vendor/GLTFLoader.js";
import {
  FLANGE_RECORDS,
  auditCompetingQuotes,
  cToF,
  calcLmtd,
  cfmToM3h,
  checkFlangeCollision,
  checkRegulatoryScope,
  fToC,
  finPitchMmToFpi,
  fpiToFinPitchMm,
  gpmToM3h,
  inToMm,
  kgToLb,
  kpaToPsi,
  kwToBtuh,
  m2ToFt2,
  m3hToCfm,
  m3hToGpm,
  matchFlangeCaliper,
  mmToIn,
  mpaGaugeToPsig,
  msToFpm,
  msToFts,
  paToInh2o,
  psigToMpaGauge,
  rateFinnedCoil,
  renderFlangeCollisionSvg,
  selectCorrosionMaterial,
} from "./js/hx_kernel.mjs";
import {
  generateCoilDxf,
  generateCoilScad,
  generateCoilStl,
  generateConfirmationSvg,
  generateDatasheetCsv,
  generateFlangeDxf,
  generateFlangeStl,
} from "./js/cad_export.mjs";

const WEB3FORMS_KEY = "938f8241-1abf-44d0-8da5-da3386f542cb";
const OFFICIAL_RFQ_URL = "https://www.wxjnhr.com/geo/quick-rfq-builder.html";

let unitSystem = "SI"; // "SI" | "IP"
let lang = "en"; // "en" | "zh"
let explodeMode = false;
let wireMode = false;
let lastState = {};
let glbOriginalPositions = new Map();

const $ = (id) => document.getElementById(id);

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const I18N = {
  en: {
    brand_sub: "Deterministic Thermal & CAD Engine · MAZELU Heat Exchange",
    nav_1: "1. Thermo",
    nav_2: "2. Acid & Alloy",
    nav_3: "3. 5-Std Flange",
    nav_4: "4. Weight & CAD",
    nav_5: "5. 3D & Videos",
    nav_6: "6. Custom RFQ",
    nav_status: "Status",
    btn_quote: "Request Quote",
    hero_kicker: "PYTHON + BROWSER ESM KERNEL (PARITY <= 1E-6) · ZERO EXTERNAL CDN",
    hero_title: "Industrial Heat-Exchanger Sizing, Corrosion Matrix & Instant R12 DXF / Bolted STL CAD",
    hero_desc: "100% browser-side deterministic physics with zero CAD software required. Computes IAPWS-IF97 steam, wet-coil dehumidification, multi-acid dew point (H2SO4 + HCl), DN15–DN600 five-standard flange caliper matching, 6m stock tube cut-lists, and anti-corner-cutting bare-core weight audits.",
    kpi_duty: "THERMAL DUTY",
    kpi_mass: "BARE CORE MASS",
    kpi_flange: "FLANGE / ALLOY",
    btn_dl_dxf: "Download R12 DXF (Laser / AutoCAD)",
    btn_dl_stl: "Download 3D STL (Fit Check)",
    btn_dl_svg: "A4 Confirmation SVG (Sign-Off)",
    qs_kicker: "30-SECOND BUYER QUICK-START · NO CAD OR THERMAL BACKGROUND REQUIRED",
    qs_title: "Click a Common Scenario to Auto-Fill Verified Parameters & Read Plain-Language Verdicts",
    qs_desc: "Step 1: Pick a preset below (or enter tape-measure A×B dimensions & flange caliper values). Step 2: Check the 4 traffic-light verdicts. Step 3: Download production-ready DXF/STL/SVG or copy the buyer specification sheet.",
    preset_steam: "1. Industrial Dryer Steam Heater (304/Al)",
    preset_ahu: "2. Commercial AHU Wet Cooling Coil (Cu/Al)",
    preset_nd: "3. Boiler/Kiln Flue-Gas ND Steel Preheater",
    preset_flange: "4. Check Old DN100 GOST vs EN/ANSI Flange",
    preset_audit: "5. Audit Two Competing Vendor Quotes (Anti-Downgrade)",
    vc_h1: "1. THERMAL & VELOCITY",
    vc_h2: "2. CORROSION & SCOPE",
    vc_h3: "3. FLANGE FIT CHECK",
    vc_h4: "4. QUOTE WEIGHT AUDIT",
    m1_kicker: "MODULE 01 · THERMO-HYDRAULIC SOLVER",
    m1_title: "Air-Side Briggs-Young, Tube-Side Gnielinski, Psychrometric Wet-Coil & IAPWS-IF97 Steam",
    m1_out: "Thermo-Hydraulic Outputs",
    lbl_fluid_mode: "Heating / Cooling Medium",
    lbl_flow_arr: "Flow Arrangement (LMTD / F)",
    hint_len: "Tape-measure finned core width along tubes",
    hint_ht: "Tape-measure finned window height",
    lbl_rows: "Tube Rows (Deep)",
    lbl_tube_mat: "Base Tube Material (5 Whitelist)",
    lbl_fin_mat: "Fin Material",
    lbl_fin_bond: "Fin Bonding Process (6 Verified)",
    lbl_air_rh: "Inlet Air RH (%)",
    lbl_glycol: "Glycol Concentration (wt%)",
    m2_kicker: "MODULE 02 · MULTI-ACID DEW POINT & METALLURGY",
    m2_title: "Verhoff-Banchero / Okkes / ZareNezhad H2SO4 + Kiang HCl & Atmospheric Scope Guard",
    m2_out: "Dew-Point & Material Matrix",
    lbl_h2o: "Flue Gas H2O (vol%)",
    lbl_so3: "SO3 Concentration (ppmv, 0=Sulfur-Free)",
    lbl_hcl: "HCl Concentration (ppmv)",
    lbl_cl: "Chloride (ppm)",
    lbl_scope_dn: "Nozzle Nominal DN (Scope Check)",
    lbl_market: "Target Regulatory Market",
    lbl_equip: "Equipment Type",
    m3_kicker: "MODULE 03 · DN15–DN600 FIVE-STANDARD FLANGE INTERCHANGEABILITY",
    m3_title: "Caliper Reverse-Lookup (HG/T, EN, ANSI, JIS, GOST 33259) & Bolt-Collision Overlay",
    m3_out: "Top Caliper Matches & Collision Audit",
    lbl_fl_dn: "Filter Nominal DN",
    hint_od: "Outer flange rim diameter (clear to ignore)",
    hint_pcd: "Center-to-center distance of opposite bolt holes",
    hint_chord: "Pipe blocking tape? Measure 2 adjacent holes",
    lbl_fl_bolts: "Bolt Count (N)",
    lbl_fl_cmp: "Compare Mating Standard B (Bolt-Collision Check)",
    btn_fl_dxf: "Download Flange R12 DXF (1:1 Laser/CNC)",
    btn_fl_stl: "Download Bolted Flange STL (3D Print/CAD)",
    m4_kicker: "MODULE 04 · BARE-CORE WEIGHT AUDIT, 6M CUT-LIST & CAD EXPORTS",
    m4_title: "Pure-Physics Net Metal Mass Audit (Zero Pricing Formulas) & Quote Parity Checker",
    m4_sub: "Quote B (Competing Vendor Spec) Comparison",
    m4_out: "Quote A (Current Model) vs Quote B Weight Audit",
    lbl_qb_rows: "Quote B Rows",
    lbl_qb_mat: "Quote B Tube Material",
    exp_dxf: "Coil R12 .DXF (CAD/Laser)",
    exp_stl: "Watertight .STL (3D Fit)",
    exp_scad: "Parametric .SCAD",
    exp_svg: "A4 Sign-Off .SVG",
    m5_kicker: "MODULE 05 · 3D SHOWROOM, TECHNICAL VIDEO LAB & OPEN DATASET",
    m5_title: "19 Interactive CAD GLBs, 38 4K Cycles Renders, 5 Technical Explainers & 100K CoolProp Dataset",
    m6_kicker: "MODULE 06 · CUSTOM FABRICATION & BUYER SPECIFICATION SHEET",
    m6_title: "Submit Engineering Inquiry or Copy Structured Buyer RFQ Specification Sheet",
    m6_out: "Live Calculation Payload & RFQ Receipt",
    lbl_rfq_contact: "Reply Email or WhatsApp / WeChat *",
    lbl_rfq_company: "Company / Plant Name",
    lbl_rfq_market: "Destination Region",
    lbl_rfq_series: "Target Equipment Series",
    lbl_rfq_notes: "Additional Field Notes (No-Drawing A×B×C×D / Handing / Flange)",
    btn_rfq_submit: "Submit Engineering RFQ",
    btn_rfq_copy: "Copy Bilingual Buyer Spec Sheet",
    btn_rfq_portal: "Open Official Quote Portal",
    rfq_ready: "Ready: Submit directly for an instant RFQ tracking receipt, or click Copy Bilingual Buyer Spec Sheet to paste into email/WeChat.",
  },
  zh: {
    brand_sub: "确定性工业热工与 CAD 引擎 · MAZELU Heat Exchange (玛泽路换热)",
    nav_1: "1. 热工选型",
    nav_2: "2. 酸露点选材",
    nav_3: "3. 五国法兰核孔",
    nav_4: "4. 过磅审重与CAD",
    nav_5: "5. 3D与视频实证",
    nav_6: "6. 生成采购单",
    nav_status: "项目状态",
    btn_quote: "发技术询价",
    hero_kicker: "PYTHON + 浏览器双内核 (误差 <= 1E-6) · 零外部依赖 · 免装 CAD",
    hero_title: "工业换热器零门槛选型、防酸腐选材与一键导出 1:1 R12 DXF / 带孔 STL 图纸",
    hero_desc: "不懂热工公式、没装 AutoCAD 也能 30 秒上手：自动核算饱和蒸汽/表冷除湿负荷、烟气硫酸+盐酸露点选材、五国法兰卡尺反查防撞栓、6 米原管下料清单与两家报价防偷工减料核重。",
    kpi_duty: "换热量 (负荷)",
    kpi_mass: "裸芯纯金属重",
    kpi_flange: "匹配法兰 / 管材",
    btn_dl_dxf: "下载 R12 DXF 图纸 (发工厂/AutoCAD)",
    btn_dl_stl: "下载 3D STL 模型 (装配核查)",
    btn_dl_svg: "下载 A4 确认蓝图 SVG (打印签字)",
    qs_kicker: "普通采购 30 秒零门槛向导 · 不懂技术点一下场景即可",
    qs_title: "点击下方典型采购场景自动填好参数，一眼看懂 4 格红绿灯结论",
    qs_desc: "第 1 步：点选常见场景（或按卷尺量出的长 A×高 B、法兰外径/孔距改数字）；第 2 步：看下方 4 张红绿灯体检卡避坑；第 3 步：直接下载图纸发工厂，或一键复制双语采购技术单。",
    preset_steam: "① 工业烘房/车间蒸汽加热器 (304/铝)",
    preset_ahu: "② 商用空调冷水表冷除湿盘管 (紫铜/铝)",
    preset_nd: "③ 锅炉/窑炉尾气 ND 钢防酸预热器",
    preset_flange: "④ 老旧 DN100 俄标/欧标/美标法兰防撞栓核孔",
    preset_audit: "⑤ 两家供应商报价防偷工减料过磅审重",
    vc_h1: "1. 热力负荷与吹水/冲刷体检",
    vc_h2: "2. 烟气酸腐选材与常压边界",
    vc_h3: "3. 法兰直装 / 撞栓避坑判定",
    vc_h4: "4. 两家报价防偷轻核重结论",
    m1_kicker: "模块 01 · 热工与水力计算引擎",
    m1_title: "风侧传热压降、管内流速冲刷、表冷湿工况除湿与饱和蒸汽核算",
    m1_out: "热工与水力计算结果",
    lbl_fluid_mode: "加热 / 冷却介质类型",
    lbl_flow_arr: "冷热流向布置 (逆流/错流/顺流)",
    hint_len: "卷尺量翅片有效宽度 A（沿管子方向）",
    hint_ht: "卷尺量迎风面翅片有效高度 B",
    lbl_rows: "管排数 (沿风吹方向深几排)",
    lbl_tube_mat: "基管材质 (5大白名单)",
    lbl_fin_mat: "翅片材质",
    lbl_fin_bond: "翅片结合工艺 (6种标准工艺)",
    lbl_air_rh: "进风相对湿度 RH (%)",
    lbl_glycol: "乙二醇防冻液浓度 (wt%)",
    m2_kicker: "模块 02 · 多酸露点腐蚀与常压法规边界",
    m2_title: "硫酸/盐酸露点预测、09CrCuSb ND 钢选材与 <0.1 MPa 范围核查",
    m2_out: "酸露点温度与推荐材质结论",
    lbl_h2o: "烟气水蒸气含量 H2O (vol%)",
    lbl_so3: "三氧化硫 SO3 (ppmv，无硫填 0)",
    lbl_hcl: "氯化氢 HCl 浓度 (ppmv)",
    lbl_cl: "氯离子含量 Chloride (ppm)",
    lbl_scope_dn: "接管公称通径 DN (范围核查)",
    lbl_market: "出口 / 适用法规市场",
    lbl_equip: "设备用途分类",
    m3_kicker: "模块 03 · DN15–DN600 五国法兰卡尺反查与防撞栓叠加",
    m3_title: "国标/欧标/美标/日标/俄标卡尺反查（支持清空部分尺寸或测相邻孔距）",
    m3_out: "最匹配法兰标准与螺栓干涉判定",
    lbl_fl_dn: "按通径 DN 筛选 (可选)",
    hint_od: "法兰最外圈总直径（留空可忽略）",
    hint_pcd: "两颗正对角螺丝孔中心距（留空可忽略）",
    hint_chord: "中间有管子拉不直尺子？量相邻两孔中心距自动换算",
    lbl_fl_bolts: "螺栓孔总数 N (留空可忽略)",
    lbl_fl_cmp: "对比要对接的另一片法兰 B (查会不会撞螺丝孔)",
    btn_fl_dxf: "下载法兰 1:1 R12 DXF (激光/数控)",
    btn_fl_stl: "下载真实带孔法兰 3D STL (打印/装配)",
    m4_kicker: "模块 04 · 裸芯纯金属核重、6米原管下料清单与全格式 CAD",
    m4_title: "纯物理干重与面积横向审计（不含虚价，专查偷薄减排）",
    m4_sub: "竞争对手报价 B 规格参数 (与当前模型 A 对比)",
    m4_out: "报价 A (当前规格) vs 报价 B 过磅审重与下料明细",
    lbl_qb_rows: "报价 B 管排数",
    lbl_qb_mat: "报价 B 基管材质",
    exp_dxf: "盘管 R12 .DXF (发车间)",
    exp_stl: "水密 3D .STL (查干涉)",
    exp_scad: "参数化 .SCAD",
    exp_svg: "A4 签字确认图 .SVG",
    m5_kicker: "模块 05 · 3D 展厅、技术科普视频与 10 万条开源物性基准",
    m5_title: "19 个交互 3D 模型、38 张 4K 渲染图、科普视频与 CoolProp 基准数据",
    m6_kicker: "模块 06 · 非标定制询价与一键复制采购技术清单",
    m6_title: "直接提交工程询价，或一键复制中英双语采购技术规格单",
    m6_out: "实时结构化参数包与询价回执",
    lbl_rfq_contact: "回复邮箱或微信 / WhatsApp *",
    lbl_rfq_company: "公司 / 工厂名称 (选填)",
    lbl_rfq_market: "项目所在地区",
    lbl_rfq_series: "意向设备系列",
    lbl_rfq_notes: "现场补充说明 (无图 A×B×C×D / 面对进风面左右向 / 法兰)",
    btn_rfq_submit: "提交工程询价单",
    btn_rfq_copy: "一键复制双语采购技术清单",
    btn_rfq_portal: "前往官方选型报价台",
    rfq_ready: "就绪：可直接提交生成追踪回执号，或点击“一键复制双语采购技术清单”直接粘给供应商/车间。",
  },
};

const t = (key) => I18N[lang]?.[key] || I18N.en[key] || key;

function showToast(msg) {
  const el = $("toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => el.classList.remove("show"), 4200);
}

function downloadText(filename, content, mime = "text/plain;charset=utf-8") {
  const blob = new Blob([content], { type: mime });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => {
    URL.revokeObjectURL(a.href);
    a.remove();
  }, 400);
}

function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    return navigator.clipboard.writeText(text).then(() => true).catch(() => fallbackCopy(text));
  }
  return Promise.resolve(fallbackCopy(text));
}

function fallbackCopy(text) {
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.setAttribute("readonly", "");
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.focus({ preventScroll: true });
  ta.select();
  let ok = false;
  try {
    ok = document.execCommand("copy");
  } catch (_) {}
  ta.remove();
  return ok;
}

function genRfqId() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  const chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  let rnd = "";
  for (let i = 0; i < 4; i++) rnd += chars.charAt(Math.floor(Math.random() * chars.length));
  return `RFQ-${y}${m}${day}-${rnd}`;
}

function recordLocalEvent(type, extra = {}) {
  try {
    const key = "open_hx_rfq_events";
    const list = JSON.parse(localStorage.getItem(key) || "[]");
    list.unshift({
      ts: new Date().toISOString(),
      type,
      source: "open-hx-studio",
      ...extra,
    });
    localStorage.setItem(key, JSON.stringify(list.slice(0, 50)));
  } catch (_) {}
}

function parseOptionalNumber(id) {
  const el = $(id);
  if (!el) return null;
  const raw = el.value.trim();
  if (raw === "") return null;
  const num = Number(raw);
  return Number.isFinite(num) ? num : NaN;
}

function parseRequiredNumber(id) {
  const el = $(id);
  if (!el || el.value.trim() === "") return NaN;
  const num = Number(el.value);
  return Number.isFinite(num) ? num : NaN;
}

function safeConvert(fn, val) {
  if (!Number.isFinite(val)) return NaN;
  try {
    return fn(val);
  } catch (_) {
    return NaN;
  }
}

function readSiInputs() {
  const isIp = unitSystem === "IP";
  const len = parseRequiredNumber("inLength");
  const ht = parseRequiredNumber("inHeight");
  const rowsRaw = parseRequiredNumber("inRows");
  const pt = parseRequiredNumber("inTubePitch");
  const od = parseRequiredNumber("inTubeOd");
  const wall = parseRequiredNumber("inTubeWall");
  const finOd = parseRequiredNumber("inFinOd");
  const finThk = parseRequiredNumber("inFinThk");
  const fpOrFpi = parseRequiredNumber("inFinPitch");
  const airflow = parseRequiredNumber("inAirflow");
  const airT = parseRequiredNumber("inAirTemp");
  const steamP = parseRequiredNumber("inSteamGauge");
  const liqT = parseRequiredNumber("inLiqTemp");
  const liqFlow = parseRequiredNumber("inLiqFlow");
  const glycol = parseRequiredNumber("inGlycol");
  const wallT = parseRequiredNumber("inWallTemp");
  const desP = parseRequiredNumber("inDesignPress");

  const flOd = parseOptionalNumber("inFlangeOd");
  const flPcd = parseOptionalNumber("inFlangePcd");
  const flChord = parseOptionalNumber("inFlangeChord");
  const flBolts = parseOptionalNumber("inFlangeBolts");
  const flHole = parseOptionalNumber("inFlangeHole");

  const qBRowsRaw = parseRequiredNumber("inQuoteBRows");
  const qBWall = parseRequiredNumber("inQuoteBWall");
  const qBFpOrFpi = parseRequiredNumber("inQuoteBFinPitch");

  const convLen = (v) => (v === null ? null : (isIp ? safeConvert(inToMm, v) : v));

  return {
    finned_length_mm: convLen(len),
    finned_height_mm: convLen(ht),
    rows: Number.isFinite(rowsRaw) ? Math.round(rowsRaw) : NaN,
    tube_pitch_mm: convLen(pt),
    tube_od_mm: convLen(od),
    tube_wall_mm: convLen(wall),
    fin_od_mm: convLen(finOd),
    fin_thickness_mm: convLen(finThk),
    tube_material: $("inTubeMat").value,
    fin_pitch_mm: isIp ? safeConvert(fpiToFinPitchMm, fpOrFpi) : fpOrFpi,
    fin_material: $("inFinMat").value,
    fin_bond_method: $("inFinBond").value,
    airflow_m3_h: isIp ? safeConvert(cfmToM3h, airflow) : airflow,
    t_air_in_c: isIp ? safeConvert(fToC, airT) : airT,
    rh_air_in_pct: parseRequiredNumber("inAirRh"),
    tube_fluid: $("inFluidMode").value,
    flow_arrangement: $("inFlowArrangement").value,
    steam_gauge_mpa: isIp ? safeConvert(psigToMpaGauge, steamP) : steamP,
    t_tube_in_c: isIp ? safeConvert(fToC, liqT) : liqT,
    liquid_flow_m3_h: isIp ? safeConvert(gpmToM3h, liqFlow) : liqFlow,
    glycol_wt_pct: Number.isFinite(glycol) ? glycol : 0.0,
    h2o_vol_pct: parseRequiredNumber("inH2o"),
    so3_ppm_vol: parseRequiredNumber("inSo3"),
    hcl_ppmv: parseRequiredNumber("inHcl"),
    coldest_wall_temp_c: isIp ? safeConvert(fToC, wallT) : wallT,
    chloride_ppm: parseRequiredNumber("inChloride"),
    design_pressure_mpa: isIp ? safeConvert(psigToMpaGauge, desP) : desP,
    scope_dn_mm: $("inScopeDn").value ? Number($("inScopeDn").value) : 100,
    market: $("inMarket").value,
    equipment_type: $("inEquipType").value,
    flange_dn: $("inFlangeDn").value ? Number($("inFlangeDn").value) : null,
    flange_od_mm: convLen(flOd),
    flange_pcd_mm: flChord !== null ? null : convLen(flPcd),
    flange_chord_mm: convLen(flChord),
    flange_bolts: flBolts,
    flange_hole_mm: convLen(flHole),
    quote_b_rows: Number.isFinite(qBRowsRaw) ? Math.round(qBRowsRaw) : NaN,
    quote_b_wall_mm: convLen(qBWall),
    quote_b_mat: $("inQuoteBMat").value,
    quote_b_fin_pitch_mm: isIp ? safeConvert(fpiToFinPitchMm, qBFpOrFpi) : qBFpOrFpi,
  };
}

function updateUnitLabels() {
  const toIp = unitSystem === "IP";
  const zh = lang === "zh";
  const setL = (id, enSi, enIp, zhSi, zhIp) => {
    const el = $(id);
    if (el) el.textContent = zh ? (toIp ? zhIp : zhSi) : (toIp ? enIp : enSi);
  };
  setL("lblLength", "Finned Length A (mm)", "Finned Length A (in)", "翅片有效长 A (mm)", "翅片有效长 A (in)");
  setL("lblHeight", "Finned Height B (mm)", "Finned Height B (in)", "翅片迎风高 B (mm)", "翅片迎风高 B (in)");
  setL("lblTubePitch", "Tube Pitch Pt (mm)", "Tube Pitch Pt (in)", "管中心距 Pt (mm)", "管中心距 Pt (in)");
  setL("lblTubeOd", "Tube OD (mm)", "Tube OD (in)", "基管外径 OD (mm)", "基管外径 OD (in)");
  setL("lblTubeWall", "Tube Wall (mm)", "Tube Wall (in)", "基管壁厚 (mm)", "基管壁厚 (in)");
  setL("lblFinOd", "Fin OD (mm)", "Fin OD (in)", "翅片外径 (mm)", "翅片外径 (in)");
  setL("lblFinThk", "Fin Thickness (mm)", "Fin Thickness (in)", "翅片片厚 (mm)", "翅片片厚 (in)");
  setL("lblFinPitch", "Fin Pitch (mm)", "Fin Density (FPI)", "翅片片距 (mm)", "翅片密度 (FPI 片/寸)");
  setL("lblAirflow", "Airflow (m3/h)", "Airflow (CFM)", "处理风量 (m3/h)", "处理风量 (CFM)");
  setL("lblAirTemp", "Inlet Air Temp (C)", "Inlet Air Temp (F)", "进风温度 (C)", "进风温度 (F)");
  setL("lblSteamGauge", "Steam Gauge Pressure (MPa)", "Steam Gauge Pressure (psig)", "蒸汽表压 (MPa)", "蒸汽表压 (psig)");
  setL("lblLiqTemp", "Liquid Inlet Temp (C)", "Liquid Inlet Temp (F)", "进水/介质温度 (C)", "进水/介质温度 (F)");
  setL("lblLiqFlow", "Liquid Flow (m3/h)", "Liquid Flow (GPM)", "水/液流量 (m3/h)", "水/液流量 (GPM)");
  setL("lblWallTemp", "Coldest Wall Temp (C)", "Coldest Wall Temp (F)", "最低金属壁温 (C)", "最低金属壁温 (F)");
  setL("lblDesignPress", "Design Gauge Pressure (MPa)", "Design Gauge Pressure (psig)", "设计表压 (MPa)", "设计表压 (psig)");
  setL("lblFlangeOd", "Measured OD (mm)", "Measured OD (in)", "实测法兰外径 OD (mm)", "实测法兰外径 OD (in)");
  setL("lblFlangePcd", "Measured PCD (mm)", "Measured PCD (in)", "实测对角孔距 PCD (mm)", "实测对角孔距 PCD (in)");
  setL("lblFlangeChord", "Or Adj. Hole Chord (mm)", "Or Adj. Hole Chord (in)", "或相邻两孔中心距 (mm)", "或相邻两孔中心距 (in)");
  setL("lblFlangeHole", "Bolt Hole Dia (mm)", "Bolt Hole Dia (in)", "螺栓孔径 (mm)", "螺栓孔径 (in)");
  setL("lblQuoteBWall", "Quote B Tube Wall (mm)", "Quote B Tube Wall (in)", "报价 B 管壁厚 (mm)", "报价 B 管壁厚 (in)");
  setL("lblQuoteBFinPitch", "Quote B Fin Pitch (mm)", "Quote B Fin Density (FPI)", "报价 B 翅片片距 (mm)", "报价 B 翅片密度 (FPI)");
  if ($("thFlOd")) $("thFlOd").textContent = toIp ? "OD (in)" : "OD (mm)";
  if ($("thFlPcd")) $("thFlPcd").textContent = toIp ? "PCD (in)" : "PCD (mm)";
}

function applyLanguage(targetLang) {
  lang = targetLang === "zh" ? "zh" : "en";
  document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
  $("btnLangEN").classList.toggle("active", lang === "en");
  $("btnLangZH").classList.toggle("active", lang === "zh");
  try { localStorage.setItem("open_hx_lang", lang); } catch (_) {}
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (key && I18N[lang][key]) el.textContent = I18N[lang][key];
  });
  updateUnitLabels();
  recomputeAll();
}

function switchUnitSystem(target) {
  if (target === unitSystem) return;
  const toIp = target === "IP";
  const convVal = (id, fn, dec = 2, positiveOnly = false) => {
    const el = $(id);
    if (!el || el.value.trim() === "") return;
    const raw = Number(el.value);
    if (!Number.isFinite(raw) || (positiveOnly && raw <= 0)) return;
    try {
      const converted = fn(raw);
      if (Number.isFinite(converted)) el.value = converted.toFixed(dec);
    } catch (_) {}
  };
  if (toIp) {
    convVal("inLength", mmToIn, 3, true);
    convVal("inHeight", mmToIn, 3, true);
    convVal("inTubePitch", mmToIn, 4, true);
    convVal("inTubeOd", mmToIn, 4, true);
    convVal("inTubeWall", mmToIn, 4, true);
    convVal("inFinOd", mmToIn, 4, true);
    convVal("inFinThk", mmToIn, 4, true);
    convVal("inFinPitch", finPitchMmToFpi, 2, true);
    convVal("inAirflow", m3hToCfm, 1, true);
    convVal("inAirTemp", cToF, 2, false);
    convVal("inSteamGauge", mpaGaugeToPsig, 2, false);
    convVal("inLiqTemp", cToF, 2, false);
    convVal("inLiqFlow", m3hToGpm, 2, true);
    convVal("inWallTemp", cToF, 2, false);
    convVal("inDesignPress", mpaGaugeToPsig, 2, false);
    convVal("inFlangeOd", mmToIn, 3, true);
    convVal("inFlangePcd", mmToIn, 3, true);
    convVal("inFlangeChord", mmToIn, 3, true);
    convVal("inFlangeHole", mmToIn, 4, true);
    convVal("inQuoteBWall", mmToIn, 4, true);
    convVal("inQuoteBFinPitch", finPitchMmToFpi, 2, true);
  } else {
    convVal("inLength", inToMm, 1, true);
    convVal("inHeight", inToMm, 1, true);
    convVal("inTubePitch", inToMm, 2, true);
    convVal("inTubeOd", inToMm, 2, true);
    convVal("inTubeWall", inToMm, 2, true);
    convVal("inFinOd", inToMm, 2, true);
    convVal("inFinThk", inToMm, 2, true);
    convVal("inFinPitch", fpiToFinPitchMm, 2, true);
    convVal("inAirflow", cfmToM3h, 0, true);
    convVal("inAirTemp", fToC, 1, false);
    convVal("inSteamGauge", psigToMpaGauge, 3, false);
    convVal("inLiqTemp", fToC, 1, false);
    convVal("inLiqFlow", gpmToM3h, 1, true);
    convVal("inWallTemp", fToC, 1, false);
    convVal("inDesignPress", psigToMpaGauge, 3, false);
    convVal("inFlangeOd", inToMm, 1, true);
    convVal("inFlangePcd", inToMm, 1, true);
    convVal("inFlangeChord", inToMm, 1, true);
    convVal("inFlangeHole", inToMm, 1, true);
    convVal("inQuoteBWall", inToMm, 2, true);
    convVal("inQuoteBFinPitch", fpiToFinPitchMm, 2, true);
  }
  unitSystem = target;
  $("btnUnitSI").classList.toggle("active", !toIp);
  $("btnUnitIP").classList.toggle("active", toIp);
  updateUnitLabels();
  recomputeAll();
}

function applyPreset(presetKey) {
  if (unitSystem === "IP") switchUnitSystem("SI");
  document.querySelectorAll(".preset-btn").forEach((b) => b.classList.toggle("active", b.dataset.preset === presetKey));

  const setV = (id, v) => { const el = $(id); if (el) el.value = String(v); };

  if (presetKey === "steam_dryer") {
    setV("inFluidMode", "saturated_steam");
    setV("inFlowArrangement", "cross_counterflow");
    setV("inLength", 1200); setV("inHeight", 800); setV("inRows", 4);
    setV("inTubePitch", 50); setV("inTubeOd", 21.3); setV("inTubeWall", 2.0);
    setV("inFinOd", 43.0); setV("inFinThk", 0.35); setV("inFinPitch", 3.6);
    setV("inTubeMat", "304"); setV("inFinMat", "Aluminum"); setV("inFinBond", "bimetallic_extruded");
    setV("inAirflow", 15000); setV("inAirTemp", 20); setV("inAirRh", 55); setV("inSteamGauge", 0.30);
    setV("rfqSeries", "SRH-STEAM-HEATER");
  } else if (presetKey === "ahu_cooling") {
    setV("inFluidMode", "chilled_water");
    setV("inFlowArrangement", "cross_counterflow");
    setV("inLength", 1500); setV("inHeight", 900); setV("inRows", 6);
    setV("inTubePitch", 38); setV("inTubeOd", 15.88); setV("inTubeWall", 1.0);
    setV("inFinOd", 33.0); setV("inFinThk", 0.25); setV("inFinPitch", 2.1);
    setV("inTubeMat", "Copper"); setV("inFinMat", "Aluminum"); setV("inFinBond", "plate_collar");
    setV("inAirflow", 11000); setV("inAirTemp", 34); setV("inAirRh", 70);
    setV("inLiqTemp", 7.0); setV("inLiqFlow", 18.0); setV("inGlycol", 0);
    setV("rfqSeries", "SAC-AHU-COIL");
  } else if (presetKey === "flue_nd") {
    setV("inFluidMode", "hot_water");
    setV("inFlowArrangement", "counterflow");
    setV("inLength", 1600); setV("inHeight", 1200); setV("inRows", 4);
    setV("inTubePitch", 60); setV("inTubeOd", 25.0); setV("inTubeWall", 2.5);
    setV("inFinOd", 50.0); setV("inFinThk", 1.0); setV("inFinPitch", 4.5);
    setV("inTubeMat", "09CrCuSb"); setV("inFinMat", "09CrCuSb"); setV("inFinBond", "hf_welded");
    setV("inAirflow", 18000); setV("inAirTemp", 25); setV("inAirRh", 50);
    setV("inLiqTemp", 130); setV("inLiqFlow", 24.0); setV("inGlycol", 0);
    setV("inH2o", 10.0); setV("inSo3", 18.0); setV("inHcl", 0); setV("inWallTemp", 118.0);
    setV("inChloride", 60); setV("inDesignPress", 0.02); setV("inMarket", "CN");
    setV("inEquipType", "atmospheric_air_preheater");
    setV("rfqSeries", "ECO-ND-PREHEATER");
    $("mod-corrosion")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } else if (presetKey === "gost_flange") {
    setV("inFlangeDn", "100");
    setV("inFlangeOd", "215.0"); setV("inFlangePcd", "180.0"); setV("inFlangeChord", "");
    setV("inFlangeBolts", "8"); setV("inFlangeHole", "18.0");
    const ansi100Idx = FLANGE_RECORDS.findIndex((r) => r.dn_mm === 100 && r.standard === "ANSI/ASME B16.5" && r.pressure_class === "Class 150");
    if (ansi100Idx >= 0) setV("inCompareFlange", ansi100Idx);
    $("mod-flange")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } else if (presetKey === "quote_audit") {
    setV("inLength", 1500); setV("inHeight", 1000); setV("inRows", 4);
    setV("inTubePitch", 50); setV("inTubeOd", 21.3); setV("inTubeWall", 2.0);
    setV("inFinOd", 43.0); setV("inFinThk", 0.35); setV("inFinPitch", 3.2);
    setV("inTubeMat", "316L"); setV("inFinMat", "316L");
    setV("inQuoteBRows", 3); setV("inQuoteBWall", 1.2); setV("inQuoteBMat", "304"); setV("inQuoteBFinPitch", 4.2);
    $("mod-cad")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  recomputeAll();
  showToast(lang === "zh" ? "已自动填入推荐采购场景参数，请查看红绿灯体检结论。" : "Preset applied — review the 4 traffic-light verdicts above.");
}

function populateFlangeSelectors() {
  const dnSel = $("inFlangeDn");
  const scopeDnSel = $("inScopeDn");
  const dns = [...new Set(FLANGE_RECORDS.map((r) => r.dn_mm))].sort((a, b) => a - b);
  dnSel.innerHTML = `<option value="">All DN15–DN600</option>` + dns.map((d) => `<option value="${d}">DN${d}</option>`).join("");
  if (scopeDnSel) {
    scopeDnSel.innerHTML = dns.map((d) => `<option value="${d}"${d === 100 ? " selected" : ""}>DN${d}</option>`).join("");
  }

  const cmpSel = $("inCompareFlange");
  cmpSel.innerHTML = FLANGE_RECORDS.map((r, idx) =>
    `<option value="${idx}">${escapeHtml(r.dn)} · ${escapeHtml(r.standard)} · ${escapeHtml(r.pressure_class)} (OD ${r.od_mm} / PCD ${r.pcd_mm})</option>`
  ).join("");
  const ansi100Idx = FLANGE_RECORDS.findIndex((r) => r.dn_mm === 100 && r.standard === "ANSI/ASME B16.5" && r.pressure_class === "Class 150");
  if (ansi100Idx >= 0) cmpSel.value = String(ansi100Idx);
}

function setVerdictCard(cardId, titleId, descId, level, title, desc) {
  const card = $(cardId);
  if (!card) return;
  card.classList.remove("status-ok", "status-warn", "status-danger");
  card.classList.add(level === "danger" ? "status-danger" : (level === "warn" ? "status-warn" : "status-ok"));
  $(titleId).textContent = title;
  $(descId).textContent = desc;
}

function setButtonsDisabled(ids, disabled) {
  ids.forEach((id) => {
    const el = $(id);
    if (el) el.disabled = Boolean(disabled);
  });
}

function friendlyErr(rawMsg) {
  if (lang !== "zh") return rawMsg;
  if (rawMsg.includes("Chilled-water inlet temp")) return "冷水进水温度必须低于进风温度，请调低进水温度（例如 7°C）。";
  if (rawMsg.includes("Hot-water inlet temp")) return "热水进水温度必须高于进风温度，请调高进水温度（例如 85°C）。";
  if (rawMsg.includes("Saturated steam T_sat")) return "蒸汽饱和温度必须高于进风温度，请提高蒸汽压力或降低进风温度。";
  if (rawMsg.includes("must exceed 2 * tube_wall_mm")) return "管外径必须大于 2 倍壁厚，请检查管径与壁厚输入。";
  if (rawMsg.includes("tube_pitch_mm")) return "管中心距必须大于基管外径，请调大管中心距 Pt。";
  if (rawMsg.includes("fin_od_mm")) return "翅片外径必须大于基管外径，请调大翅片外径。";
  if (rawMsg.includes("Invalid caliper geometry")) return `法兰尺寸逻辑矛盾（孔距 PCD 必须小于外径 OD）：${rawMsg}`;
  return rawMsg;
}

function recomputeAll() {
  const s = readSiInputs();
  const isSteam = s.tube_fluid === "saturated_steam";
  $("grpSteamPress").style.display = isSteam ? "" : "none";
  $("grpLiqTemp").style.display = isSteam ? "none" : "";
  $("grpLiqFlow").style.display = isSteam ? "none" : "";
  $("grpGlycol").style.display = isSteam ? "none" : "";

  if ($("hintFinFpi") && Number.isFinite(s.fin_pitch_mm) && s.fin_pitch_mm > 0) {
    const fpiVal = (25.4 / s.fin_pitch_mm).toFixed(1);
    $("hintFinFpi").textContent = lang === "zh"
      ? `≈ ${fpiVal} FPI（烘干防堵推荐 6–8 FPI，空调表冷推荐 10–14 FPI）`
      : `~${fpiVal} FPI (6–8 FPI anti-lint dryers, 10–14 FPI AHU coils)`;
  }

  const isIp = unitSystem === "IP";
  const zh = lang === "zh";
  const fmtT = (c) => isIp ? `${cToF(c).toFixed(1)} F` : `${c.toFixed(1)} C`;
  const fmtDT = (k) => isIp ? `${(k * 1.8).toFixed(2)} F` : `${k.toFixed(2)} K`;
  const fmtDuty = (kw) => isIp ? `${Math.round(kwToBtuh(kw)).toLocaleString()} BTU/h` : `${kw.toFixed(2)} kW`;
  const fmtMass = (kg) => isIp ? `${kgToLb(kg).toFixed(1)} lb` : `${kg.toFixed(1)} kg`;
  const fmtArea = (m2) => isIp ? `${m2ToFt2(m2).toFixed(1)} ft2` : `${m2.toFixed(2)} m2`;
  const fmtLen = (mm) => isIp ? `${mmToIn(mm).toFixed(2)} in` : `${mm.toFixed(1)} mm`;
  const fmtAirVel = (ms) => isIp ? `${msToFpm(ms).toFixed(0)} fpm` : `${ms.toFixed(2)} m/s`;
  const fmtTubeVel = (ms) => isIp ? `${msToFts(ms).toFixed(2)} ft/s` : `${ms.toFixed(2)} m/s`;
  const fmtCond = (kgh) => isIp ? `${kgToLb(kgh).toFixed(1)} lb/h` : `${kgh.toFixed(2)} kg/h`;

  // 1. Thermo-Hydraulic
  let thermo = null;
  let lmtdInfo = null;
  const thermoAlerts = [];
  try {
    thermo = rateFinnedCoil({
      finned_length_mm: s.finned_length_mm,
      finned_height_mm: s.finned_height_mm,
      rows: s.rows,
      tube_pitch_mm: s.tube_pitch_mm,
      tube_od_mm: s.tube_od_mm,
      tube_wall_mm: s.tube_wall_mm,
      tube_material: s.tube_material,
      fin_od_mm: s.fin_od_mm,
      fin_pitch_mm: s.fin_pitch_mm,
      fin_thickness_mm: s.fin_thickness_mm,
      fin_material: s.fin_material,
      fin_bond_method: s.fin_bond_method,
      airflow_m3_h: s.airflow_m3_h,
      t_air_in_c: s.t_air_in_c,
      rh_air_in_pct: s.rh_air_in_pct,
      tube_fluid: s.tube_fluid,
      t_tube_in_c: s.t_tube_in_c,
      steam_gauge_mpa: isSteam ? s.steam_gauge_mpa : null,
      liquid_flow_m3_h: s.liquid_flow_m3_h,
      glycol_wt_pct: s.glycol_wt_pct,
      flow_arrangement: s.flow_arrangement,
    });
    const tHotIn = Math.max(thermo.tube_inlet_c, thermo.air_inlet_c);
    const tHotOut = thermo.tube_inlet_c > thermo.air_inlet_c ? thermo.tube_outlet_c : thermo.air_outlet_c;
    const tColdIn = Math.min(thermo.tube_inlet_c, thermo.air_inlet_c);
    const tColdOut = thermo.tube_inlet_c > thermo.air_inlet_c ? thermo.air_outlet_c : thermo.tube_outlet_c;
    lmtdInfo = calcLmtd(tHotIn, tHotOut, tColdIn, tColdOut, s.flow_arrangement);

    const rowsHtml = [
      [zh ? "工况模式" : "Regime", `${thermo.surface_regime} (${thermo.flow_arrangement})`],
      [zh ? "总换热量" : "Total Thermal Duty", fmtDuty(thermo.total_duty_kw)],
      [zh ? "显热 / 潜热 (显热比)" : "Sensible / Latent", `${fmtDuty(thermo.sensible_duty_kw)} / ${fmtDuty(thermo.latent_duty_kw)} (SHR ${thermo.sensible_heat_ratio})`],
      [zh ? "空气进 -> 出 (露点)" : "Air In -> Out", `${fmtT(thermo.air_inlet_c)} -> ${fmtT(thermo.air_outlet_c)} (DP ${fmtT(thermo.inlet_dew_point_c)})`],
      [zh ? "管内进 -> 出" : "Tube In -> Out", `${fmtT(thermo.tube_inlet_c)} -> ${fmtT(thermo.tube_outlet_c)}`],
      [zh ? "有效温差 / Bowman F" : "LMTD / Bowman F", `${fmtDT(lmtdInfo.effective_mtd_c)} (LMTD ${fmtDT(lmtdInfo.lmtd_c)}, F=${lmtdInfo.bowman_f_factor})`],
      [zh ? "总传热系数 Uo / 效能" : "Overall Uo / UA", `${thermo.overall_u_ext_w_m2k} W/m2K | ${thermo.ua_kw_k} kW/K (eff ${(thermo.effectiveness * 100).toFixed(1)}%)`],
      [zh ? "迎面风速 / 风阻" : "Air Face Vel / dP", `${fmtAirVel(thermo.face_velocity_m_s)} | ${isIp ? `${paToInh2o(thermo.air_pressure_drop_pa).toFixed(2)} inH2O` : `${thermo.air_pressure_drop_pa} Pa`}`],
      [zh ? "管内流速 / 水阻" : "Tube Vel / dP", `${fmtTubeVel(thermo.tube_velocity_m_s)} (${thermo.circuits} circuits) | ${isIp ? `${kpaToPsi(thermo.water_pressure_drop_kpa).toFixed(2)} psi` : `${thermo.water_pressure_drop_kpa} kPa`}`],
      [zh ? "冷凝水 / 蒸汽耗量" : "Condensate Rate", isSteam ? `${fmtCond(thermo.steam_condensate_kg_h)} steam (h_fg=${thermo.steam_properties.h_fg_kj_kg} kJ/kg)` : `${fmtCond(thermo.air_condensate_kg_h)} air moisture`],
    ].map(([k, v]) => `<tr><th>${escapeHtml(k)}</th><td>${escapeHtml(v)}</td></tr>`).join("");
    $("thermoOutputBody").innerHTML = rowsHtml;

    if (thermo.alerts.length === 0) {
      thermoAlerts.push(`<div class="alert-item alert-ok">${escapeHtml(zh ? "热力、风速吹水及管内冲刷流速均在安全范围内。" : "Thermo-hydraulic & velocity checks passed inside material limits.")}</div>`);
      setVerdictCard(
        "vcThermo", "vcThermoTitle", "vcThermoDesc", "ok",
        zh ? `✅ 负荷 ${fmtDuty(thermo.total_duty_kw)}` : `OK · ${fmtDuty(thermo.total_duty_kw)}`,
        zh ? `出风 ${fmtT(thermo.air_outlet_c)}，风速 ${fmtAirVel(thermo.face_velocity_m_s)} 安全无风险。` : `Air out ${fmtT(thermo.air_outlet_c)}, velocity ${fmtAirVel(thermo.face_velocity_m_s)} within bounds.`
      );
    } else {
      thermo.alerts.forEach((a) => thermoAlerts.push(`<div class="alert-item alert-warn">${escapeHtml(a)}</div>`));
      setVerdictCard(
        "vcThermo", "vcThermoTitle", "vcThermoDesc", "warn",
        zh ? `⚠️ 负荷 ${fmtDuty(thermo.total_duty_kw)}（有预警）` : `WARN · ${fmtDuty(thermo.total_duty_kw)}`,
        thermo.alerts[0]
      );
    }
    $("kpiDuty").textContent = fmtDuty(thermo.total_duty_kw);
  } catch (err) {
    const msg = friendlyErr(err.message);
    $("thermoOutputBody").innerHTML = `<tr><th>${escapeHtml(zh ? "输入纠偏" : "Input Error")}</th><td>${escapeHtml(msg)}</td></tr>`;
    thermoAlerts.push(`<div class="alert-item alert-danger">${escapeHtml(msg)}</div>`);
    $("kpiDuty").textContent = "--";
    setVerdictCard("vcThermo", "vcThermoTitle", "vcThermoDesc", "danger", zh ? "🛑 参数待修正" : "CHECK INPUT", msg);
  }
  $("thermoAlerts").innerHTML = thermoAlerts.join("");

  // 2. Corrosion & Regulatory Scope (decoupled from Module 3 via inScopeDn)
  let corr = null;
  let scopeRes = null;
  const corrAlerts = [];
  try {
    corr = selectCorrosionMaterial({
      h2o_vol_pct: s.h2o_vol_pct,
      so3_ppm_vol: s.so3_ppm_vol,
      coldest_wall_temp_c: s.coldest_wall_temp_c,
      chloride_ppm: s.chloride_ppm,
      hcl_ppmv: s.hcl_ppmv,
    });
    const dp = corr.dew_points;
    const fmtOptT = (v) => (v !== null && v !== undefined) ? fmtT(v) : (zh ? "无硫 (不适用)" : "N/A (0 ppmv SO3)");
    $("corrOutputBody").innerHTML = [
      ["Verhoff-Banchero (1974)", fmtOptT(dp.verhoff_banchero_c)],
      ["Okkes (1987) / ZareNezhad", `${fmtOptT(dp.okkes_1987_c)} / ${fmtOptT(dp.zarenezhad_2009_c)}`],
      ["Kiang (1981) HCl DP", dp.hcl_dew_point_c !== null ? fmtT(dp.hcl_dew_point_c) : (zh ? "无 HCl" : "N/A (0 ppmv HCl)")],
      [zh ? "纯水露点" : "Water Dew Point", fmtT(dp.water_dew_point_c)],
      [zh ? "壁温安全裕度" : "Wall Temp Margin", `${corr.margin_above_h2so4_dp_c >= 0 ? "+" : ""}${fmtDT(corr.margin_above_h2so4_dp_c)}`],
      [zh ? "推荐耐腐材质" : "Recommended Material", corr.recommended_material],
    ].map(([k, v], i) => `<tr><th>${escapeHtml(k)}</th><td>${i === 5 ? `<strong>${escapeHtml(v)}</strong>` : escapeHtml(v)}</td></tr>`).join("");
    corrAlerts.push(`<div class="alert-item ${corr.risk_zone.includes("VETO") ? "alert-danger" : "alert-ok"}">${escapeHtml(corr.rationale)}</div>`);

    scopeRes = checkRegulatoryScope({
      equipment_type: s.equipment_type,
      design_pressure_mpa: s.design_pressure_mpa,
      dn_mm: s.scope_dn_mm,
      market: s.market,
    });
    corrAlerts.push(`<div class="alert-item ${scopeRes.eligible ? "alert-ok" : "alert-danger"}">${escapeHtml(scopeRes.rule_basis)}: ${escapeHtml(scopeRes.reason)}</div>`);

    const corrLevel = (corr.risk_zone.includes("VETO") || !scopeRes.eligible) ? "danger" : (corr.risk_zone.includes("CONDENSING") ? "warn" : "ok");
    setVerdictCard(
      "vcCorr", "vcCorrTitle", "vcCorrDesc", corrLevel,
      (corrLevel === "danger" ? "🛑 " : (corrLevel === "warn" ? "⚠️ " : "✅ ")) + corr.recommended_material,
      scopeRes.eligible
        ? (zh ? `常压范围合规（${scopeRes.rule_basis}）。` : `${scopeRes.rule_basis} — In scope.`)
        : (zh ? `超出常压范围：${scopeRes.reason}` : `Scope alert: ${scopeRes.reason}`)
    );
  } catch (err) {
    const msg = friendlyErr(err.message);
    $("corrOutputBody").innerHTML = `<tr><th>${escapeHtml(zh ? "输入纠偏" : "Input Error")}</th><td>${escapeHtml(msg)}</td></tr>`;
    corrAlerts.push(`<div class="alert-item alert-danger">${escapeHtml(msg)}</div>`);
    setVerdictCard("vcCorr", "vcCorrTitle", "vcCorrDesc", "danger", zh ? "🛑 参数待修正" : "CHECK INPUT", msg);
  }
  $("corrAlerts").innerHTML = corrAlerts.join("");

  // 3. Flange Lookup & Collision
  let flangeMatches = [];
  let collision = null;
  const flangeAlerts = [];
  let flangeOk = false;
  try {
    flangeMatches = matchFlangeCaliper({
      od_mm: s.flange_od_mm,
      pcd_mm: s.flange_pcd_mm,
      adjacent_hole_mm: s.flange_chord_mm,
      bolt_count: s.flange_bolts,
      bolt_hole_mm: s.flange_hole_mm,
      dn_mm: s.flange_dn,
      top_k: 5,
    });
    if (flangeMatches.length === 0) {
      $("flangeTableBody").innerHTML = `<tr><td colspan="6" class="muted">${escapeHtml(zh ? "当前筛选条件无匹配法兰，请放宽 DN 筛选或核对尺寸。" : "No flange matched the active filter.")}</td></tr>`;
      $("flangeSvgBox").innerHTML = "";
      flangeAlerts.push(`<div class="alert-item alert-warn">${escapeHtml(zh ? "未找到匹配的法兰记录。" : "No matching flange records found.")}</div>`);
      setVerdictCard("vcFlange", "vcFlangeTitle", "vcFlangeDesc", "warn", zh ? "⚠️ 无匹配法兰" : "NO MATCH", zh ? "请检查 DN 筛选或卡尺输入。" : "Adjust DN filter or caliper values.");
    } else {
      flangeOk = true;
      $("flangeTableBody").innerHTML = flangeMatches.map((m) =>
        `<tr><td>${escapeHtml(m.standard)}</td><td>${escapeHtml(m.pressure_class)}</td><td>${escapeHtml(fmtLen(m.od_mm))}</td><td>${escapeHtml(fmtLen(m.pcd_mm))}</td><td>${m.bolt_count}×${escapeHtml(fmtLen(m.bolt_hole_mm))} / ${escapeHtml(fmtLen(m.thickness_mm))}</td><td>${m.exact_caliper_match ? "EXACT" : m.penalty_score}</td></tr>`
      ).join("");
      const top = flangeMatches[0];
      const cmpRec = FLANGE_RECORDS[Number($("inCompareFlange").value || 0)] || top;
      collision = checkFlangeCollision(top, cmpRec);
      flangeAlerts.push(
        `<div class="alert-item ${collision.direct_mate ? "alert-ok" : "alert-danger"}">${escapeHtml(collision.summary)}</div>`
      );
      if (top.alerts && top.alerts.length) {
        top.alerts.forEach((a) => flangeAlerts.push(`<div class="alert-item alert-warn">${escapeHtml(a)}</div>`));
      }
      $("flangeSvgBox").innerHTML = renderFlangeCollisionSvg(top, cmpRec);
      $("kpiFlangeAlloy").textContent = `${top.dn} · ${s.tube_material}`;

      setVerdictCard(
        "vcFlange", "vcFlangeTitle", "vcFlangeDesc",
        collision.direct_mate ? "ok" : "danger",
        collision.direct_mate
          ? (zh ? `✅ ${top.dn} 可直接对孔安装` : `OK · ${top.dn} Direct Bolt Match`)
          : (zh ? `🛑 撞栓 / 孔距不匹配 (${collision.status})` : `CLASH · ${collision.status}`),
        zh
          ? `最匹配 ${top.standard} (${top.bolt_count}孔)，与 B 对比 dPCD=${collision.pcd_delta_mm >= 0 ? "+" : ""}${collision.pcd_delta_mm}mm、dOD=${collision.od_delta_mm >= 0 ? "+" : ""}${collision.od_delta_mm}mm。`
          : `Top match: ${top.standard} (${top.bolt_count} bolts). vs B: dPCD=${collision.pcd_delta_mm} mm, dOD=${collision.od_delta_mm} mm.`
      );
    }
  } catch (err) {
    const msg = friendlyErr(err.message);
    $("flangeTableBody").innerHTML = "";
    $("flangeSvgBox").innerHTML = "";
    flangeAlerts.push(`<div class="alert-item alert-danger">${escapeHtml(msg)}</div>`);
    setVerdictCard("vcFlange", "vcFlangeTitle", "vcFlangeDesc", "danger", zh ? "🛑 法兰尺寸矛盾" : "INVALID FLANGE", msg);
  }
  $("flangeAlerts").innerHTML = flangeAlerts.join("");
  setButtonsDisabled(["btnFlangeDxf", "btnFlangeStl"], !flangeOk);

  // 4. Bare-Core Weight, 6m Cut-List & Quote Audit
  let audit = null;
  let coilSpecOk = false;
  const weightAlerts = [];
  const specA = {
    finned_length_mm: s.finned_length_mm,
    finned_height_mm: s.finned_height_mm,
    rows: s.rows,
    tube_pitch_mm: s.tube_pitch_mm,
    tube_od_mm: s.tube_od_mm,
    tube_wall_mm: s.tube_wall_mm,
    tube_material: s.tube_material,
    fin_od_mm: s.fin_od_mm,
    fin_pitch_mm: s.fin_pitch_mm,
    fin_thickness_mm: s.fin_thickness_mm,
    fin_material: s.fin_material,
  };
  const specB = {
    ...specA,
    rows: s.quote_b_rows,
    tube_wall_mm: s.quote_b_wall_mm,
    tube_material: s.quote_b_mat,
    fin_pitch_mm: s.quote_b_fin_pitch_mm,
  };
  try {
    audit = auditCompetingQuotes(specA, specB);
    coilSpecOk = true;
    const a = audit.quote_a;
    const b = audit.quote_b;
    const cutText = a.exceeds_6m_stock
      ? `${fmtLen(a.saw_cut_len_mm)} (>6m custom/splice) | ${a.bars_6m_required}×6m equiv, ${a.u_bends_count} U-bends`
      : `${fmtLen(a.saw_cut_len_mm)} (${a.pcs_per_6m_bar}/bar) | ${a.bars_6m_required}×6m bars, ${a.u_bends_count} U-bends (${a.offcut_scrap_pct}% scrap)`;
    const cutTextB = b.exceeds_6m_stock
      ? `${fmtLen(b.saw_cut_len_mm)} (>6m) | ${b.bars_6m_required}×6m equiv, ${b.u_bends_count} U-bends`
      : `${fmtLen(b.saw_cut_len_mm)} (${b.pcs_per_6m_bar}/bar) | ${b.bars_6m_required}×6m bars, ${b.u_bends_count} U-bends (${b.offcut_scrap_pct}% scrap)`;

    $("weightTableBody").innerHTML = [
      [zh ? "总管数 / 翅化比" : "Total Tubes / Finning Ratio", `${a.total_tubes} tubes (${a.fpi} FPI) | ${a.finning_ratio}x`],
      [zh ? "报价 A 管重 / 翅片重" : "Quote A Tube / Fin Mass", `${fmtMass(a.tube_mass_kg)} / ${fmtMass(a.fin_mass_kg)}`],
      [zh ? "报价 A 裸芯净重 (整机估算)" : "Quote A Bare-Core Mass", `${fmtMass(a.bare_core_mass_kg)} (${fmtMass(a.assembly_mass_min_kg)} – ${fmtMass(a.assembly_mass_max_kg)})`],
      [zh ? "报价 A 外换热面积" : "Quote A External Surface", fmtArea(a.external_area_m2)],
      [zh ? "报价 A 6米原管下料" : "Quote A 6m Stock Cut-List", cutText],
      [zh ? "报价 B 裸芯重 / 面积" : "Quote B Bare-Core / Area", `${fmtMass(b.bare_core_mass_kg)} | ${fmtArea(b.external_area_m2)}`],
      [zh ? "报价 B 6米原管下料" : "Quote B 6m Stock Cut-List", cutTextB],
      [zh ? "A vs B 净重与面积差异" : "Mass / Area Variance", `${audit.mass_delta_kg >= 0 ? "+" : ""}${fmtMass(audit.mass_delta_kg)} (${audit.mass_delta_pct}%) | ${audit.area_delta_m2 >= 0 ? "+" : ""}${fmtArea(audit.area_delta_m2)} (${audit.area_delta_pct}%)`],
    ].map(([k, v], i) => `<tr><th>${escapeHtml(k)}</th><td>${i === 2 ? `<strong>${escapeHtml(v)}</strong>` : escapeHtml(v)}</td></tr>`).join("");
    $("kpiMass").textContent = fmtMass(a.bare_core_mass_kg);

    const cls = audit.verdict === "HIGH_RISK_SPEC_DOWNGRADE" ? "alert-danger" : (audit.verdict === "MINOR_VARIANCE" ? "alert-warn" : "alert-ok");
    const verdictMsg = zh
      ? (audit.verdict === "HIGH_RISK_SPEC_DOWNGRADE"
        ? `🛑 高风险减配预警：报价 B 裸芯偷轻 ${Math.abs(audit.mass_delta_pct)}%，面积缩水 ${Math.abs(audit.area_delta_pct)}%，切勿只看低价下单！`
        : audit.verdict === "MINOR_VARIANCE"
          ? `⚠️ 规格略有差异：净重差 ${audit.mass_delta_pct}%，请核对排数、壁厚与片距。`
          : "✅ 规格基本一致：两家报价金属净重与面积差异在 5% 以内。")
      : `Audit Verdict: ${audit.verdict} (Pure physics metal mass check; zero pricing formulas).`;
    weightAlerts.push(`<div class="alert-item ${cls}">${escapeHtml(verdictMsg)}</div>`);

    setVerdictCard(
      "vcAudit", "vcAuditTitle", "vcAuditDesc",
      audit.verdict === "HIGH_RISK_SPEC_DOWNGRADE" ? "danger" : (audit.verdict === "MINOR_VARIANCE" ? "warn" : "ok"),
      zh
        ? (audit.verdict === "HIGH_RISK_SPEC_DOWNGRADE" ? `🛑 疑似减配 (${audit.mass_delta_pct}%)` : audit.verdict === "MINOR_VARIANCE" ? `⚠️ 差异 ${audit.mass_delta_pct}%` : "✅ 规格一致可比价")
        : `${audit.verdict} (${audit.mass_delta_pct}%)`,
      zh
        ? `报价 A 裸芯 ${fmtMass(a.bare_core_mass_kg)} vs 报价 B ${fmtMass(b.bare_core_mass_kg)}。`
        : `Quote A ${fmtMass(a.bare_core_mass_kg)} vs Quote B ${fmtMass(b.bare_core_mass_kg)}.`
    );
  } catch (err) {
    const msg = friendlyErr(err.message);
    $("weightTableBody").innerHTML = `<tr><th>${escapeHtml(zh ? "输入纠偏" : "Input Error")}</th><td>${escapeHtml(msg)}</td></tr>`;
    weightAlerts.push(`<div class="alert-item alert-danger">${escapeHtml(msg)}</div>`);
    $("kpiMass").textContent = "--";
    setVerdictCard("vcAudit", "vcAuditTitle", "vcAuditDesc", "danger", zh ? "🛑 参数待修正" : "CHECK INPUT", msg);
  }
  $("weightAlerts").innerHTML = weightAlerts.join("");
  setButtonsDisabled(
    ["btnQuickCoilDxf", "btnQuickCoilStl", "btnQuickSvg", "btnExportCoilDxf", "btnExportCoilStl", "btnExportCoilScad", "btnExportSvg"],
    !coilSpecOk
  );

  lastState = { s, specA, coilSpecOk, flangeOk, thermo, lmtdInfo, corr, flangeMatches, collision, audit, scopeRes };
  updatePayloadPreview();
  if (coilSpecOk) update3DParametricCoil();
}

function buildCalculationPayload() {
  const { s, thermo, corr, flangeMatches, audit } = lastState;
  return {
    tool: "open-hx-studio",
    unit_system: unitSystem,
    envelope_mm: {
      length: Number.isFinite(s?.finned_length_mm) ? Math.round(s.finned_length_mm) : null,
      height: Number.isFinite(s?.finned_height_mm) ? Math.round(s.finned_height_mm) : null,
      rows: Number.isFinite(s?.rows) ? s.rows : null,
      tube_od: Number.isFinite(s?.tube_od_mm) ? Number(s.tube_od_mm.toFixed(2)) : null,
      tube_wall: Number.isFinite(s?.tube_wall_mm) ? Number(s.tube_wall_mm.toFixed(2)) : null,
      fin_od: Number.isFinite(s?.fin_od_mm) ? Number(s.fin_od_mm.toFixed(2)) : null,
      fin_pitch: Number.isFinite(s?.fin_pitch_mm) ? Number(s.fin_pitch_mm.toFixed(2)) : null,
      tube_material: s?.tube_material ?? "304",
      fin_material: s?.fin_material ?? "Aluminum",
      fin_bond: s?.fin_bond_method ?? "bimetallic_extruded",
    },
    duty_kw: thermo?.total_duty_kw ?? null,
    bare_core_mass_kg: audit?.quote_a?.bare_core_mass_kg ?? null,
    bars_6m_required: audit?.quote_a?.bars_6m_required ?? null,
    flange_top_match: flangeMatches?.[0]
      ? `${flangeMatches[0].dn} ${flangeMatches[0].standard} ${flangeMatches[0].pressure_class}`
      : "DN100 EN 1092-1 PN16",
    recommended_alloy: corr?.recommended_material ?? null,
  };
}

function buildBuyerSpecText() {
  const p = buildCalculationPayload();
  const series = $("rfqSeries")?.value || "SAC-AHU-COIL";
  return [
    "=== OpenHX-Studio Buyer Technical Specification Sheet / 工业换热器采购技术确认单 ===",
    `Equipment Series / 设备系列: ${series}`,
    `Core Envelope / 翅片芯体尺寸 (A×B×Rows): ${p.envelope_mm.length ?? "-"} × ${p.envelope_mm.height ?? "-"} mm, ${p.envelope_mm.rows ?? "-"} Rows`,
    `Tube & Fin / 管材与翅片: OD ${p.envelope_mm.tube_od ?? "-"} × Wall ${p.envelope_mm.tube_wall ?? "-"} mm (${p.envelope_mm.tube_material}) | Fin OD ${p.envelope_mm.fin_od ?? "-"} mm, Pitch ${p.envelope_mm.fin_pitch ?? "-"} mm (${p.envelope_mm.fin_material}, ${p.envelope_mm.fin_bond})`,
    `Thermal Duty / 核算换热量: ${p.duty_kw ?? "-"} kW`,
    `Bare-Core Net Metal Mass / 裸芯理论纯金属净重: ${p.bare_core_mass_kg ?? "-"} kg (6m bars est.: ${p.bars_6m_required ?? "-"})`,
    `Mating Flange / 接口法兰标准: ${p.flange_top_match}`,
    `Acid Dew-Point Alloy Note / 选材建议: ${p.recommended_alloy ?? "-"}`,
    `Engineering Desk / 技术支持: MAZELU Heat Exchange (sales@wxjnhr.com · +86 187 9561 3962)`,
  ].join("\n");
}

function updatePayloadPreview() {
  const pre = $("rfqPayloadPreview");
  if (!pre) return;
  pre.textContent = JSON.stringify(buildCalculationPayload(), null, 2);
}

// === CAD Downloads ===
function bindExports() {
  const guardCoil = (fn) => () => {
    if (!lastState.coilSpecOk) {
      showToast(lang === "zh" ? "请先修正红色输入错误后再导出图纸。" : "Fix highlighted geometry errors before exporting CAD.");
      return;
    }
    try { fn(); } catch (err) { showToast(friendlyErr(err.message)); }
  };

  const dlCoilDxf = guardCoil(() => downloadText("open-hx-coil-r12.dxf", generateCoilDxf(lastState.specA)));
  const dlCoilStl = guardCoil(() => downloadText("open-hx-coil.stl", generateCoilStl(lastState.specA)));
  const dlSvg = guardCoil(() => downloadText("open-hx-confirmation-a4.svg", generateConfirmationSvg(lastState.specA, {
    total_duty_kw: lastState.thermo?.total_duty_kw ?? "-",
    bare_core_mass_kg: lastState.audit?.quote_a?.bare_core_mass_kg ?? "-",
    flange_label: lastState.flangeMatches?.[0] ? `${lastState.flangeMatches[0].dn} ${lastState.flangeMatches[0].standard}` : "EN 1092-1 DN100",
  }), "image/svg+xml;charset=utf-8"));

  $("btnQuickCoilDxf").onclick = dlCoilDxf;
  $("btnExportCoilDxf").onclick = dlCoilDxf;
  $("btnQuickCoilStl").onclick = dlCoilStl;
  $("btnExportCoilStl").onclick = dlCoilStl;
  $("btnQuickSvg").onclick = dlSvg;
  $("btnExportSvg").onclick = dlSvg;

  $("btnExportCoilScad").onclick = guardCoil(() =>
    downloadText("open-hx-coil.scad", generateCoilScad(lastState.specA, lastState.flangeMatches?.[0] ?? null))
  );
  $("btnExportJson").onclick = () => downloadText("open-hx-datasheet.json", JSON.stringify(buildCalculationPayload(), null, 2));
  $("btnExportCsv").onclick = () => {
    const p = buildCalculationPayload();
    const rows = [
      ["finned_length_mm", p.envelope_mm.length ?? "", "mm"],
      ["finned_height_mm", p.envelope_mm.height ?? "", "mm"],
      ["rows", p.envelope_mm.rows ?? "", "-"],
      ["tube_material", p.envelope_mm.tube_material, "-"],
      ["duty_kw", p.duty_kw ?? "", "kW"],
      ["bare_core_mass_kg", p.bare_core_mass_kg ?? "", "kg"],
      ["bars_6m_required", p.bars_6m_required ?? "", "bars"],
      ["flange_top_match", p.flange_top_match, "-"],
      ["recommended_alloy", p.recommended_alloy ?? "", "-"],
    ];
    downloadText("open-hx-datasheet.csv", generateDatasheetCsv(rows), "text/csv;charset=utf-8");
  };

  $("btnFlangeDxf").onclick = () => {
    const rec = lastState.flangeMatches?.[0];
    if (!rec) { showToast(lang === "zh" ? "无有效匹配法兰，请检查尺寸。" : "No valid flange match to export."); return; }
    downloadText(`flange-${rec.dn}-${rec.standard_slug || "std"}.dxf`, generateFlangeDxf(rec));
  };
  $("btnFlangeStl").onclick = () => {
    const rec = lastState.flangeMatches?.[0];
    if (!rec) { showToast(lang === "zh" ? "无有效匹配法兰，请检查尺寸。" : "No valid flange match to export."); return; }
    downloadText(`flange-${rec.dn}-${rec.standard_slug || "std"}.stl`, generateFlangeStl(rec));
  };
}

// === Inquiry Submission & Spec Copy ===
function bindRfqLoop() {
  $("rfqForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const contact = $("rfqContact").value.trim();
    if (!contact) return;
    const company = $("rfqCompany").value.trim() || "-";
    const market = $("rfqMarket").value;
    const series = $("rfqSeries").value;
    const notes = $("rfqNotes").value.trim();
    const refId = genRfqId();
    const payload = buildCalculationPayload();
    const brief = [
      `Reference ID: ${refId}`,
      `Series: ${series}`,
      `Market: ${market}`,
      `Contact: ${contact} | Company: ${company}`,
      `Notes: ${notes || "-"}`,
      "",
      buildBuyerSpecText(),
      "",
      `Calculation JSON: ${JSON.stringify(payload)}`,
    ].join("\n");

    const btn = $("btnSubmitRfq");
    btn.disabled = true;
    btn.textContent = lang === "zh" ? "提交中..." : "Submitting...";

    let transport = "delivered";
    try {
      const fd = new FormData();
      fd.append("access_key", WEB3FORMS_KEY);
      fd.append("subject", `[OpenHX-Studio RFQ] ${series} | ${refId} (${market})`);
      fd.append("from_name", "OpenHX-Studio Web Workbench (MAZELU Heat Exchange)");
      fd.append("reference_id", refId);
      fd.append("contact", contact);
      fd.append("company", company);
      fd.append("market", market);
      fd.append("source", "open-hx-studio");
      fd.append("calc_payload", JSON.stringify(payload));
      fd.append("message", brief);

      const resp = await fetch("https://api.web3forms.com/submit", {
        method: "POST",
        headers: { Accept: "application/json" },
        body: fd,
      });
      let bodyOk = false;
      if (resp.ok) {
        try {
          const data = await resp.json();
          bodyOk = Boolean(data && data.success);
        } catch (_) {
          bodyOk = false;
        }
      }
      if (!bodyOk) transport = "offline_receipt";
    } catch (_) {
      transport = "offline_receipt";
    } finally {
      btn.disabled = false;
      btn.textContent = t("btn_rfq_submit");
    }

    recordLocalEvent("rfq_submit", { ref_id: refId, series, market, transport });
    const receiptObj = { ref_id: refId, transport, series, market, contact, company, calculation: payload };
    const statusLabel = transport === "delivered"
      ? (lang === "zh" ? "已送达 sales@wxjnhr.com" : "Delivered to sales@wxjnhr.com")
      : (lang === "zh" ? "已生成本地离线回执" : "Offline Receipt Ready");
    $("rfqReceiptBox").innerHTML = `
      <div class="alert-item alert-ok">
        <strong>${escapeHtml(refId)}</strong> (${escapeHtml(statusLabel)}).
        ${escapeHtml(lang === "zh" ? "通常 1 个工作日内返回预算报价与 2D 确认图。" : "We aim to return a budgetary quote within 1 working day and a 2D confirmation drawing before fabrication.")}
        <div class="export-bar" style="margin-top:8px;">
          <button type="button" class="stage-btn" id="btnDlReceiptTxt">Download .TXT</button>
          <button type="button" class="stage-btn" id="btnDlReceiptJson">Download .JSON</button>
        </div>
      </div>
    `;
    $("btnDlReceiptTxt").onclick = () => downloadText(`${refId}.txt`, brief);
    $("btnDlReceiptJson").onclick = () => downloadText(`${refId}.json`, JSON.stringify(receiptObj, null, 2));
    showToast(`RFQ ${refId} ready.`);
  });

  $("btnCopyBuyerRfq").addEventListener("click", async () => {
    const specTxt = buildBuyerSpecText();
    await copyText(specTxt);
    recordLocalEvent("copy_buyer_spec", { series: $("rfqSeries").value });
    showToast(lang === "zh" ? "已复制中英双语采购技术清单，可直接粘贴发给供应商或微信。" : "Bilingual buyer specification sheet copied to clipboard.");
  });

  $("btnHandoffWxjnhr").addEventListener("click", () => {
    const payload = buildCalculationPayload();
    const series = $("rfqSeries").value;
    const specTxt = buildBuyerSpecText();
    const params = new URLSearchParams({
      utm_source: "open-hx-studio",
      utm_medium: "web_workbench",
      ref_tool: "open-hx-studio",
      series,
      duty_kw: String(payload.duty_kw ?? ""),
      flange_std: payload.flange_top_match,
      calc_payload: JSON.stringify(payload),
    });
    const targetUrl = `${OFFICIAL_RFQ_URL}?${params.toString()}`;

    // Copy synchronously before window.open while the page still has focus,
    // and call window.open synchronously inside the click handler (no await)
    // so Chromium's popup blocker preserves user activation.
    const copiedSync = fallbackCopy(specTxt);
    window.open(targetUrl, "_blank", "noopener");
    if (!copiedSync && navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(specTxt).catch(() => {});
    }

    recordLocalEvent("portal_handoff", { series, duty_kw: payload.duty_kw });
    showToast(lang === "zh" ? "参数已复制并正在打开官方报价台..." : "Parameters copied — opening official engineering quote portal...");
  });
}

// === Self-Hosted Three.js 3D Stage (Zero-Leak Disposal + GLB Controls) ===
let threeCtx = null;

function disposeGroupResources(group) {
  const geos = new Set();
  const mats = new Set();
  group.traverse((obj) => {
    if (obj.geometry) geos.add(obj.geometry);
    if (obj.material) {
      if (Array.isArray(obj.material)) obj.material.forEach((m) => mats.add(m));
      else mats.add(obj.material);
    }
  });
  geos.forEach((g) => g.dispose());
  mats.forEach((m) => {
    if (m.map) m.map.dispose();
    m.dispose();
  });
  while (group.children.length) group.remove(group.children[0]);
}

function applyGlbViewModes() {
  if (!threeCtx || $("glbAssetSelect").value === "parametric") return;
  const root = threeCtx.glbGroup.children[0];
  if (!root) return;
  let idx = 0;
  root.traverse((obj) => {
    if (obj.isMesh) {
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      mats.forEach((m) => {
        if (m && "wireframe" in m) m.wireframe = wireMode;
      });
      if (!glbOriginalPositions.has(obj.uuid)) {
        glbOriginalPositions.set(obj.uuid, obj.position.clone());
      }
      const orig = glbOriginalPositions.get(obj.uuid);
      if (explodeMode) {
        const dir = orig.lengthSq() > 1e-6 ? orig.clone().normalize() : new THREE.Vector3((idx % 3) - 1, 0.3, ((idx + 1) % 3) - 1).normalize();
        obj.position.copy(orig).addScaledVector(dir, 0.18);
      } else {
        obj.position.copy(orig);
      }
      idx++;
    }
  });
}

function init3DStage() {
  const canvas = $("threeStage");
  const wrap = canvas.parentElement;
  let renderer = null;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  } catch (_) {
    renderer = null;
  }

  if (!renderer) {
    $("stageStatus").textContent = "2D Isometric Preview (WebGL Fallback)";
    draw2DFallback(canvas, wrap);
    return;
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(wrap.clientWidth, wrap.clientHeight, false);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(42, wrap.clientWidth / Math.max(1, wrap.clientHeight), 0.1, 100);
  camera.position.set(2.4, 1.5, 2.7);

  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;

  scene.add(new THREE.AmbientLight(0xdbeafe, 0.9));
  const dir1 = new THREE.DirectionalLight(0xffffff, 1.4);
  dir1.position.set(4, 6, 5);
  scene.add(dir1);
  const dir2 = new THREE.DirectionalLight(0x38bdf8, 0.6);
  dir2.position.set(-4, -2, -3);
  scene.add(dir2);

  const grid = new THREE.GridHelper(5, 16, 0x243247, 0x162131);
  grid.position.y = -0.65;
  scene.add(grid);

  const parametricGroup = new THREE.Group();
  const glbGroup = new THREE.Group();
  scene.add(parametricGroup);
  scene.add(glbGroup);

  threeCtx = { renderer, scene, camera, controls, parametricGroup, glbGroup, wrap, gltfLoader: new GLTFLoader() };

  const onResize = () => {
    if (!threeCtx) return;
    const w = wrap.clientWidth;
    const h = Math.max(1, wrap.clientHeight);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h, false);
  };
  window.addEventListener("resize", onResize);

  function animate() {
    requestAnimationFrame(animate);
    controls.update();
    renderer.render(scene, camera);
  }
  animate();
}

function draw2DFallback(canvas, wrap) {
  canvas.width = wrap.clientWidth || 500;
  canvas.height = wrap.clientHeight || 320;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  ctx.fillStyle = "#0b111a";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.strokeStyle = "#38bdf8";
  ctx.lineWidth = 2;
  const w = canvas.width * 0.5, h = canvas.height * 0.48;
  const x = canvas.width * 0.25, y = canvas.height * 0.28;
  ctx.strokeRect(x, y, w, h);
  ctx.strokeStyle = "#f59e0b";
  for (let i = 1; i <= 6; i++) {
    const yy = y + (h / 7) * i;
    ctx.beginPath();
    ctx.moveTo(x - 16, yy);
    ctx.lineTo(x + w + 16, yy);
    ctx.stroke();
  }
}

function update3DParametricCoil() {
  if (!threeCtx || !lastState.s || !lastState.coilSpecOk) return;
  const { parametricGroup, glbGroup } = threeCtx;
  if ($("glbAssetSelect").value !== "parametric") return;
  glbGroup.visible = false;
  parametricGroup.visible = true;

  disposeGroupResources(parametricGroup);

  const s = lastState.s;
  const scale = 1.6 / Math.max(s.finned_length_mm, s.finned_height_mm, 600);
  const L = s.finned_length_mm * scale;
  const H = s.finned_height_mm * scale;
  const D = Math.max(120, s.rows * s.tube_pitch_mm * 0.8660254 + 80) * scale;
  const hdrW = Math.max(70, s.tube_od_mm * 3.0) * scale;
  const exp = explodeMode ? 0.22 : 0.0;

  const tubeMatColors = { Copper: 0xd97706, "304": 0x94a3b8, "316L": 0xcbd5e1, "20#": 0x475569, "09CrCuSb": 0x64748b };
  const tubeMat = new THREE.MeshStandardMaterial({
    color: tubeMatColors[s.tube_material] || 0x94a3b8,
    metalness: 0.72,
    roughness: 0.28,
    wireframe: wireMode,
  });
  const finMat = new THREE.MeshStandardMaterial({
    color: s.fin_material === "Aluminum" ? 0x38bdf8 : 0x94a3b8,
    metalness: 0.45,
    roughness: 0.4,
    transparent: true,
    opacity: wireMode ? 1.0 : 0.42,
    wireframe: wireMode,
  });
  const hdrMat = new THREE.MeshStandardMaterial({
    color: 0xf59e0b,
    metalness: 0.65,
    roughness: 0.35,
    wireframe: wireMode,
  });

  const finSlices = Math.min(18, Math.max(6, Math.round(L * 11)));
  const finGeo = new THREE.BoxGeometry(0.008, H, D);
  for (let i = 0; i < finSlices; i++) {
    const fin = new THREE.Mesh(finGeo, finMat);
    fin.position.set(-L / 2 + (i + 0.5) * (L / finSlices), 0, 0);
    parametricGroup.add(fin);
  }

  const tubesVis = Math.min(10, Math.max(3, Math.floor(s.finned_height_mm / s.tube_pitch_mm)));
  const rowsVis = Math.min(8, s.rows);
  const tRadius = Math.max(0.012, (s.tube_od_mm * scale) / 2);
  const tubeGeo = new THREE.CylinderGeometry(tRadius, tRadius, L + 0.08, 12);
  tubeGeo.rotateZ(Math.PI / 2);
  for (let r = 0; r < rowsVis; r++) {
    const zPos = -D * 0.35 + (rowsVis > 1 ? (r / (rowsVis - 1)) * (D * 0.7) : D * 0.35);
    for (let t = 0; t < tubesVis; t++) {
      const yPos = -H * 0.42 + (tubesVis > 1 ? (t / (tubesVis - 1)) * (H * 0.84) : H * 0.42);
      const m = new THREE.Mesh(tubeGeo, tubeMat);
      m.position.set(0, yPos, zPos);
      parametricGroup.add(m);
    }
  }

  const hdrGeo = new THREE.BoxGeometry(hdrW, H * 0.96, D * 0.88);
  const hdrL = new THREE.Mesh(hdrGeo, hdrMat);
  hdrL.position.set(-L / 2 - hdrW / 2 - 0.01 - exp, 0, 0);
  const hdrR = new THREE.Mesh(hdrGeo, hdrMat);
  hdrR.position.set(L / 2 + hdrW / 2 + 0.01 + exp, 0, 0);
  parametricGroup.add(hdrL, hdrR);

  // Sync 3D flange diameter and thickness with Module 3 matched flange
  const topFlange = lastState.flangeMatches?.[0];
  const flRadius = Math.min(H * 0.24, Math.max(D * 0.26, ((topFlange?.od_mm ?? 220) * scale) / 2));
  const flThk = Math.max(0.02, ((topFlange?.thickness_mm ?? 20) * scale));
  const flGeo = new THREE.CylinderGeometry(flRadius, flRadius, flThk, 24);
  flGeo.rotateZ(Math.PI / 2);
  const flTop = new THREE.Mesh(flGeo, tubeMat);
  flTop.position.set(-L / 2 - hdrW - flThk * 1.4 - exp * 1.4, H * 0.28, 0);
  const flBot = new THREE.Mesh(flGeo, tubeMat);
  flBot.position.set(-L / 2 - hdrW - flThk * 1.4 - exp * 1.4, -H * 0.28, 0);
  parametricGroup.add(flTop, flBot);
}

async function loadAssetManifest() {
  try {
    const resp = await fetch("./assets/assets_manifest.json", { cache: "no-store" });
    if (!resp.ok) return;
    const manifest = await resp.json();
    const sel = $("glbAssetSelect");
    const glbMap = new Map();
    if (Array.isArray(manifest.models) && manifest.models.length > 0) {
      manifest.models.forEach((m) => {
        const opt = document.createElement("option");
        opt.value = m.path;
        opt.textContent = m.label || m.name;
        sel.appendChild(opt);
        glbMap.set(m.name, m.path);
      });
    }

    const videoGrid = $("videoLabGrid");
    if (videoGrid && Array.isArray(manifest.videos) && manifest.videos.length > 0) {
      const cards = manifest.videos.map((v) => {
        const vttTrack = v.vtt
          ? `<track kind="subtitles" src="${escapeHtml(v.vtt)}" srclang="en" label="English" default />`
          : "";
        const srtLink = v.srt
          ? `<a class="stage-btn" href="${escapeHtml(v.srt)}" download>SRT</a>`
          : "";
        return `
          <div class="media-card">
            <video controls preload="metadata" poster="${escapeHtml(v.poster || "")}" crossorigin="anonymous">
              <source src="${escapeHtml(v.path)}" type="video/mp4" />
              ${vttTrack}
            </video>
            <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; margin-top:8px;">
              <div class="muted" style="font-size:12px;"><strong>${escapeHtml(v.episode || "")}</strong> &middot; ${escapeHtml(v.title || v.path)}</div>
              ${srtLink}
            </div>
          </div>
        `;
      });
      if (manifest.demo_webm) {
        cards.unshift(`
          <div class="media-card">
            <video controls muted loop playsinline preload="metadata" poster="${escapeHtml(manifest.renders?.[0]?.path || "")}">
              <source src="${escapeHtml(manifest.demo_webm)}" type="video/webm" />
            </video>
            <div class="muted" style="margin-top:8px; font-size:12px;"><strong>REEL</strong> &middot; OpenHX-Studio 3D &amp; Thermal Demo (VP9 WebM)</div>
          </div>
        `);
      }
      videoGrid.innerHTML = cards.join("");
    }

    const rendersGrid = $("rendersGalleryGrid");
    if (rendersGrid && Array.isArray(manifest.renders) && manifest.renders.length > 0) {
      rendersGrid.innerHTML = manifest.renders.map((r) => {
        const fname = r.path.split("/").pop() || "";
        const baseModel = fname.replace(/_(hero34|macro)_4k\.webp$/, "");
        const glbPath = glbMap.get(baseModel) || "";
        const btnHtml = glbPath
          ? `<button type="button" class="stage-btn btn-load-glb" data-glb="${escapeHtml(glbPath)}" style="margin-top:6px;">Load 3D GLB</button>`
          : "";
        return `
          <div class="media-card">
            <img src="${escapeHtml(r.path)}" alt="${escapeHtml(r.alt || "MAZELU Heat Exchange 3D render")}" loading="lazy" />
            <div class="muted" style="margin-top:6px; font-size:11px;">${escapeHtml(r.title || fname)}</div>
            ${btnHtml}
          </div>
        `;
      }).join("");
      rendersGrid.querySelectorAll(".btn-load-glb").forEach((btn) => {
        btn.addEventListener("click", () => {
          sel.value = btn.dataset.glb;
          sel.dispatchEvent(new Event("change"));
          window.scrollTo({ top: 0, behavior: "smooth" });
        });
      });
    }

    const anchorsGrid = $("anchorsGalleryGrid");
    if (anchorsGrid) {
      const combined = [...(manifest.anchors || []), ...(manifest.community || [])];
      anchorsGrid.innerHTML = combined.map((a) => `
        <div class="media-card">
          <img src="${escapeHtml(a.path)}" alt="${escapeHtml(a.alt || "MAZELU Heat Exchange Wuxi Hudai workshop")}" loading="lazy" />
          <div class="muted" style="margin-top:6px; font-size:11px;">${escapeHtml(a.title || "")}</div>
        </div>
      `).join("");
    }

    await loadDatasetAndBenchmark(manifest.dataset || {});
  } catch (_) {}
}

async function loadDatasetAndBenchmark(datasetPaths) {
  try {
    if (datasetPaths["coolprop_100k_summary.json"]) {
      const sResp = await fetch(datasetPaths["coolprop_100k_summary.json"], { cache: "no-store" });
      if (sResp.ok) {
        const s = await sResp.json();
        const nr = s.numeric_ranges || {};
        $("datasetSummaryBody").innerHTML = [
          ["Dataset", s.dataset_name],
          ["Rows / Sample", `${Number(s.total_rows).toLocaleString()} total (${s.sample_rows} in preview CSV)`],
          ["Scope", s.regulatory_scope],
          ["Steam Range (MPa.g)", `${nr.steam_pressure_mpa_g?.min} .. ${nr.steam_pressure_mpa_g?.max} MPa (${nr.steam_sat_temp_c?.min} .. ${nr.steam_sat_temp_c?.max} C)`],
          ["Heat Duty (kW/m2)", `${nr.heat_duty_kw_per_m2_face?.min} .. ${nr.heat_duty_kw_per_m2_face?.max} (mean ${nr.heat_duty_kw_per_m2_face?.mean})`],
          ["H2SO4 Dew Point (C)", `${nr.sulfuric_acid_dew_point_c?.min} .. ${nr.sulfuric_acid_dew_point_c?.max} (mean ${nr.sulfuric_acid_dew_point_c?.mean})`],
        ].map(([k, v]) => `<tr><th>${escapeHtml(k)}</th><td>${escapeHtml(v)}</td></tr>`).join("");
      }
    }
    if (datasetPaths["colab_1800cu_repro.json"]) {
      const cResp = await fetch(datasetPaths["colab_1800cu_repro.json"], { cache: "no-store" });
      if (cResp.ok) {
        const c = await cResp.json();
        const tb = c.thermalequip_bench_500 || {};
        $("benchSummaryBody").innerHTML = [
          ["Compute Target", `${c.colab_gpu} (${c.colab_compute_units} CU)`],
          ["Benchmark Size", `${tb.sample_size} deterministic items (SHA-256 locked)`],
          ["DeepSeek-Chat Zero-Shot", `${tb.deepseek_chat_baseline_accuracy_pct}% overall (${tb.deepseek_thermal_calculation_accuracy_pct}% Track B)`],
          ["Deterministic Grounding (v2)", `${tb.deterministic_grounding_overall_pct ?? 100}% overall (${tb.deterministic_grounding_track_b_pct ?? 100}% Track B)`],
        ].map(([k, v]) => `<tr><th>${escapeHtml(k)}</th><td>${escapeHtml(v)}</td></tr>`).join("");
      }
    }
    if (datasetPaths["coolprop_sample_500.csv"]) {
      const csvResp = await fetch(datasetPaths["coolprop_sample_500.csv"], { cache: "no-store" });
      if (csvResp.ok) {
        const lines = (await csvResp.text()).trim().split(/\r?\n/);
        const headers = lines[0].split(",");
        const idxId = headers.indexOf("sample_id");
        const idxAlloy = headers.indexOf("tube_alloy");
        const idxP = headers.indexOf("steam_pressure_mpa_g");
        const idxQ = headers.indexOf("heat_duty_kw_per_m2_face");
        const idxDp = headers.indexOf("sulfuric_acid_dew_point_c");
        $("datasetSampleBody").innerHTML = lines.slice(1, 21).map((line) => {
          const cols = line.split(",");
          return `<tr><td>${escapeHtml(cols[idxId])}</td><td>${escapeHtml(cols[idxAlloy])}</td><td>${escapeHtml(cols[idxP])}</td><td>${escapeHtml(cols[idxQ])}</td><td>${escapeHtml(cols[idxDp])}</td></tr>`;
        }).join("");
      }
    }
  } catch (_) {}
}

function bindShowcaseTabs() {
  const buttons = document.querySelectorAll("[data-tab]");
  const panels = document.querySelectorAll(".showcase-panel");
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      buttons.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      panels.forEach((p) => {
        p.style.display = p.id === btn.dataset.tab ? "" : "none";
      });
    });
  });
}

function bindStageControls() {
  $("btnViewIso").onclick = () => {
    explodeMode = false;
    wireMode = false;
    $("btnViewIso").classList.add("active");
    $("btnViewExplode").classList.remove("active");
    $("btnViewWire").classList.remove("active");
    if (threeCtx) {
      threeCtx.camera.position.set(2.4, 1.5, 2.7);
      threeCtx.controls.target.set(0, 0, 0);
    }
    if ($("glbAssetSelect").value === "parametric") update3DParametricCoil();
    else applyGlbViewModes();
  };
  $("btnViewExplode").onclick = () => {
    explodeMode = !explodeMode;
    $("btnViewExplode").classList.toggle("active", explodeMode);
    if ($("glbAssetSelect").value === "parametric") update3DParametricCoil();
    else applyGlbViewModes();
  };
  $("btnViewWire").onclick = () => {
    wireMode = !wireMode;
    $("btnViewWire").classList.toggle("active", wireMode);
    if ($("glbAssetSelect").value === "parametric") update3DParametricCoil();
    else applyGlbViewModes();
  };
  $("glbAssetSelect").onchange = () => {
    const val = $("glbAssetSelect").value;
    if (!threeCtx) return;
    if (val === "parametric") {
      $("stageStatus").textContent = "WebGL 3D Parametric Coil";
      update3DParametricCoil();
      return;
    }
    $("stageStatus").textContent = "Loading GLB Model...";
    threeCtx.parametricGroup.visible = false;
    threeCtx.glbGroup.visible = true;
    glbOriginalPositions.clear();
    disposeGroupResources(threeCtx.glbGroup);
    threeCtx.gltfLoader.load(
      val,
      (gltf) => {
        const root = gltf.scene;
        const box = new THREE.Box3().setFromObject(root);
        const size = box.getSize(new THREE.Vector3());
        const center = box.getCenter(new THREE.Vector3());
        const scale = 1.8 / Math.max(size.x, size.y, size.z, 0.001);
        root.scale.setScalar(scale);
        root.position.sub(center.multiplyScalar(scale));
        threeCtx.glbGroup.add(root);
        applyGlbViewModes();
        $("stageStatus").textContent = `Loaded GLB (${val.split("/").pop()})`;
      },
      undefined,
      () => {
        $("stageStatus").textContent = "GLB unavailable -> Parametric Coil";
        $("glbAssetSelect").value = "parametric";
        update3DParametricCoil();
      }
    );
  };
}

// === Boot ===
document.addEventListener("DOMContentLoaded", () => {
  populateFlangeSelectors();
  init3DStage();
  bindStageControls();
  bindExports();
  bindRfqLoop();
  bindShowcaseTabs();

  $("btnUnitSI").onclick = () => switchUnitSystem("SI");
  $("btnUnitIP").onclick = () => switchUnitSystem("IP");
  $("btnLangEN").onclick = () => applyLanguage("en");
  $("btnLangZH").onclick = () => applyLanguage("zh");

  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => applyPreset(btn.dataset.preset));
  });

  // Smart default liquid temp when switching between hot_water and chilled_water
  $("inFluidMode").addEventListener("change", () => {
    const mode = $("inFluidMode").value;
    const isIp = unitSystem === "IP";
    const airT = Number($("inAirTemp").value);
    const liqT = Number($("inLiqTemp").value);
    if (mode === "hot_water" && (!Number.isFinite(liqT) || liqT <= airT)) {
      $("inLiqTemp").value = isIp ? "185.0" : "85.0";
    } else if (mode === "chilled_water" && (!Number.isFinite(liqT) || liqT >= airT)) {
      $("inLiqTemp").value = isIp ? "44.6" : "7.0";
    }
    recomputeAll();
  });

  document.querySelectorAll("input, select").forEach((el) => {
    if (el.id === "glbAssetSelect" || el.id === "inFluidMode") return;
    el.addEventListener("input", recomputeAll);
    el.addEventListener("change", recomputeAll);
  });

  // Detect URL ?lang=zh or saved preference
  const urlLang = new URLSearchParams(window.location.search).get("lang");
  let savedLang = "en";
  try { savedLang = localStorage.getItem("open_hx_lang") || "en"; } catch (_) {}
  applyLanguage(urlLang === "zh" || (!urlLang && savedLang === "zh") ? "zh" : "en");
  loadAssetManifest();
});
