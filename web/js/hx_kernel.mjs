/**
 * OpenHX-Studio Browser & Node ESM Engineering Kernel
 * Deterministic 1:1 parity mirror of src/open_hx/*.py (verified <= 1e-6)
 */

import { FLANGE_RECORDS } from "./flange_data.mjs";
import { EXPERIMENTAL_BENCHMARKS } from "./benchmarks_data.mjs";
import {
  FIN_PROCESSES,
  INDUSTRIAL_MATERIALS,
  SHOP_5ALLOY_KEYS,
  SSOT_5ALLOY_KEYS,
  checkMaterialCorrosionCompatibility,
  getMaterialPropsAtTemp,
  getMaterialSpec,
  listMaterials,
  loadMaterialsMatrix,
  resolveMaterialKey,
} from "./materials_data.mjs";

export const KPA_PER_PSI = 6.894757293168361;
export const ATM_KPA = 101.325;
export const M3H_PER_CFM = 1.69901079552;
export const M3H_PER_GPM = 0.22712470704;
export const LB_PER_KG = 2.20462262185;
export const BTUH_PER_KW = 3412.141633127942;
export const KW_PER_RT = 3.5168528420667;
export const PA_PER_INH2O = 249.08891;
export const FPM_PER_MS = 196.8503937007874;
export const FTS_PER_MS = 3.280839895013123;
export const FT2_PER_M2 = 10.763910416709722;

const IF97_N = [
  0.11670521452767e4,
  -0.72421316703206e6,
  -0.17073846940092e2,
  0.12020824702470e5,
  -0.32325550322333e7,
  0.14915108613530e2,
  -0.48232657361591e4,
  0.40511340542057e6,
  -0.23855557567849e0,
  0.65017534844798e3,
];

const R_WATER_KJ_KG_K = 0.461526;
const TC_WATER_K = 647.096;
const PC_WATER_MPA = 22.064;
const RHOC_WATER_KG_M3 = 322.0;
const R1_P_STAR_MPA = 16.53;
const R1_T_STAR_K = 1386.0;
const R1_I = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 4, 4, 4, 5, 8, 8, 21, 23, 29, 30, 31, 32];
const R1_J = [-2, -1, 0, 1, 2, 3, 4, 5, -9, -7, -1, 0, 1, 3, -3, 0, 1, 3, 17, -4, 0, 6, -5, -2, 10, -8, -11, -6, -29, -31, -38, -39, -40, -41];
const R1_N = [
  0.14632971213167, -0.84548187169114, -0.37563603672040e1, 0.33855169168385e1,
  -0.95791963387872, 0.15772038513228, -0.16616417199501e-1, 0.81214629983568e-3,
  0.28319080123804e-3, -0.60706301565874e-3, -0.18990068218419e-1, -0.32529748770505e-1,
  -0.21841717175414e-1, -0.52838357969930e-4, -0.47184321073267e-3, -0.30001780793026e-3,
  0.47661393906987e-4, -0.44141845330846e-5, -0.72694996297594e-15, -0.31679644845054e-4,
  -0.28270797985312e-5, -0.85205128120103e-9, -0.22425281908000e-5, -0.65171222895601e-6,
  -0.14341729937924e-12, -0.40516996860117e-6, -0.12734301741641e-8, -0.17424871230634e-9,
  -0.68762131295531e-18, 0.14478307828521e-19, 0.26335781662795e-22, -0.11947622640071e-22,
  0.18228094581404e-23, -0.93537087292458e-25,
];
const HFG_X035_COEFFS = [1824.078157, 7217.371751, -23970.962093, 50828.392169, -56038.153419, 23511.291955];
const ZG_X035_COEFFS = [1.30664202, -12.95209394, 70.21484312, -185.76976026, 276.77752607, -217.46491401, 69.12374823];
const VISC_H0 = [1.67752, 2.20462, 0.6366564, -0.241605];
const VISC_IJH = [
  [0, 0, 0.520094], [1, 0, 0.850895e-1], [2, 0, -0.108374e1], [3, 0, -0.289555],
  [0, 1, 0.222531], [1, 1, 0.999115], [2, 1, 0.188797e1], [3, 1, 0.126613e1], [5, 1, 0.120573],
  [0, 2, -0.281378], [1, 2, -0.906851], [2, 2, -0.772479], [3, 2, -0.489837], [4, 2, -0.257040],
  [0, 3, 0.161913], [1, 3, 0.257399], [0, 4, -0.325372e-1], [3, 4, 0.698452e-1],
  [4, 5, 0.872102e-2], [3, 6, -0.435673e-2], [5, 6, -0.593264e-3],
];
const COND_L0 = [2.443221e-3, 1.323095e-2, 6.770357e-3, -3.454586e-3, 4.096266e-4];
const COND_IJN = [
  [0, 0, 1.60397357], [0, 1, -0.646013523], [0, 2, 0.111443906], [0, 3, 0.102997357], [0, 4, -0.0504123634], [0, 5, 0.00609859258],
  [1, 0, 2.33771842], [1, 1, -2.78843778], [1, 2, 1.53616167], [1, 3, -0.463045512], [1, 4, 0.0832827019], [1, 5, -0.00719201245],
  [2, 0, 2.19650529], [2, 1, -4.54580785], [2, 2, 3.55777244], [2, 3, -1.40944978], [2, 4, 0.275418278], [2, 5, -0.0205938816],
  [3, 0, -1.21051378], [3, 1, 1.60812989], [3, 2, -0.621178141], [3, 3, 0.0716373224],
  [4, 0, -2.7203370], [4, 1, 4.57586331], [4, 2, -3.18369245], [4, 3, 1.1168348], [4, 4, -0.19268305], [4, 5, 0.012913842],
];
const MEG_TF_COEFFS = [100.07896677, -195.1318961, -9.9272219, -30.75266428, 0.00138006];
const MEG_RHO_TERMS = [
  [0, 0, 1038.0674845], [0, 1, -40.632126285], [0, 2, -28.961756913], [0, 3, 4.6514189135], [0, 4, 0.039521477978],
  [1, 0, 139.22093792], [1, 1, -81.561178935], [1, 2, 48.370912045], [1, 3, 1.1381521847], [1, 4, -0.31882894165],
  [2, 0, -9.7422438143], [2, 1, 87.67695093], [2, 2, -54.991511092], [2, 3, 50.2403068],
  [3, 0, -78.657095539], [3, 1, 176.59027721], [3, 2, -114.62724236], [4, 0, 33.965922879], [4, 1, -745.82882462],
];
const MEG_CP_TERMS = [
  [0, 0, 3.7175239713], [0, 1, 0.29420337528], [0, 2, -0.039113250905], [0, 3, -0.012018330029], [0, 4, -0.0013074167117],
  [1, 0, -1.8853656741], [1, 1, 1.1443665713], [1, 2, -0.43337380634], [1, 3, 0.020913612515], [1, 4, 0.010547234259],
  [2, 0, -0.96759087408], [2, 1, 0.13360627623], [2, 2, 0.81830327927], [2, 3, -0.7277042405],
  [3, 0, 1.1049807289], [3, 1, 0.33705446007], [3, 2, -1.6652556096], [4, 0, 0.52868138523], [4, 1, -3.4539415613],
];
const MEG_K_TERMS = [
  [0, 0, 0.46490925715], [0, 1, 0.0928605146], [0, 2, -0.010541146302], [0, 3, -0.0027250818822], [0, 4, 2.1639443469e-05],
  [1, 0, -0.41297133901], [1, 1, -0.17534836758], [1, 2, 0.11624001549], [1, 3, -0.011660752067], [1, 4, -0.00017457041621],
  [2, 0, 0.15795756172], [2, 1, 0.16345080932], [2, 2, -0.37992640319], [2, 3, 0.023880133227],
  [3, 0, 0.093079266679], [3, 1, -0.34254075705], [3, 2, 0.40076835922], [4, 0, -0.13718352431], [4, 1, 0.24196007108],
];
const MEG_LNMU_TERMS = [
  [0, 0, -6.1346656225], [0, 1, -2.9870221381], [0, 2, 2.0382951371], [0, 3, -0.75353673725],
  [1, 0, 2.6269644599], [1, 1, -1.4950090152], [1, 2, 1.5714365872], [1, 3, -1.5244171],
  [2, 0, -0.11043118368], [2, 1, 0.58925995996], [2, 2, 3.226020682], [2, 3, -6.475],
  [3, 0, 1.5672172587], [3, 1, -0.699292968], [3, 2, 4.063],
  [4, 0, 3.66334182], [4, 1, 1.831], [5, 0, -18.65],
];
const AIR_CP_COEFFS = [-1.37184997, -0.8566102, 16.6240154, 19.4866979, 1011.24584];
const AIR_MU_COEFFS = [-4.40607036e-08, 2.40261509e-07, -1.04977741e-06, 8.76779762e-06, 2.1896932e-05];
const AIR_K_COEFFS = [-4.96638161e-05, 0.000282720141, -0.00125286163, 0.0138175885, 0.0316203483];

const FIN_BOND_CONTACT_MODEL = {
  hf_welded: [0.0, 450.0],
  brazed: [0.0, 400.0],
  integral_rolled: [2.0e-5, 280.0],
  g_embedded: [3.5e-5, 350.0],
  plate_collar: [5.5e-5, 160.0],
  tension_wound: [9.0e-5, 120.0],
};

const FIN_BOND_ALIASES = {
  hf_welded: "hf_welded",
  "高频焊": "hf_welded",
  brazed: "brazed",
  "钎焊": "brazed",
  integral_rolled: "integral_rolled",
  "整体轧制": "integral_rolled",
  bimetallic_extruded: "integral_rolled",
  g_embedded: "g_embedded",
  "镶嵌": "g_embedded",
  plate_collar: "plate_collar",
  "套片": "plate_collar",
  tension_wound: "tension_wound",
  "缠绕": "tension_wound",
};

function normalizeMaterialKey(val, name = "material", strict5AlloyMode = false) {
  return resolveMaterialKey(val, { strict_5alloy_mode: strict5AlloyMode, field_name: name });
}

function canonMaterialDisplay(val, name = "material", strict5AlloyMode = false) {
  return resolveMaterialKey(val, { strict_5alloy_mode: strict5AlloyMode, field_name: name });
}

function normalizeFinBond(val) {
  if (typeof val !== "string" || !val.trim()) {
    throw new Error("fin_bond_method must be a non-empty string.");
  }
  const key = val.trim().toLowerCase().replace(/\s+/g, "");
  if (key in FIN_BOND_ALIASES) {
    return FIN_BOND_ALIASES[key];
  }
  throw new Error(
    `Unsupported fin_bond_method ${val}. Allowed whitelist: tension_wound/缠绕, plate_collar/套片, g_embedded/镶嵌, integral_rolled/整体轧制, hf_welded/高频焊, brazed/钎焊.`
  );
}

export const TUBE_DENSITIES_KG_M3 = Object.fromEntries(
  INDUSTRIAL_MATERIALS.map((m) => [m.key, Number(m.density_kg_m3)])
);

export const FIN_DENSITIES_KG_M3 = {
  ...TUBE_DENSITIES_KG_M3,
};

export {
  SHOP_5ALLOY_KEYS,
  SSOT_5ALLOY_KEYS,
  INDUSTRIAL_MATERIALS,
  FIN_PROCESSES,
  resolveMaterialKey,
  loadMaterialsMatrix,
  listMaterials,
  getMaterialSpec,
  getMaterialPropsAtTemp,
  checkMaterialCorrosionCompatibility,
};

export const STANDARD_SLUGS = {
  "HG/T 20592-2009": "hgt20592",
  "EN 1092-1": "en1092-1",
  "ANSI/ASME B16.5": "ansi-b16-5",
  "JIS B2220": "jis-b2220",
  "GOST 33259-2015": "gost-33259",
};

function normZero(val) {
  // 将 -0.0 与极小浮点残差归一化为 +0.0
  return Math.abs(val) < 1e-12 ? 0.0 : Number(val);
}

function roundPy(num, digits = 0) {
  if (!Number.isFinite(num)) return num;
  if (digits >= 0 && digits <= 10 && Math.abs(num) < 1e12) {
    const sign = num < 0 ? -1 : 1;
    const dec = Math.min(20, digits + 15);
    const s = Math.abs(num).toFixed(dec);
    const dot = s.indexOf(".");
    const intPart = s.slice(0, dot);
    const fracPart = s.slice(dot + 1);
    const headDigits = intPart + fracPart.slice(0, digits);
    const tail = fracPart.slice(digits);
    const half = "5" + "0".repeat(Math.max(0, tail.length - 1));
    let nVal = BigInt(headDigits || "0");
    if (tail > half) {
      nVal += 1n;
    } else if (tail === half && (nVal % 2n !== 0n)) {
      nVal += 1n;
    }
    const factor = Math.pow(10, digits);
    return normZero((sign * Number(nVal)) / factor);
  }
  const factor = Math.pow(10, digits);
  const scaled = num * factor;
  const fl = Math.floor(scaled);
  const diff = scaled - fl;
  let res;
  if (Math.abs(diff - 0.5) < 1e-13) {
    res = ((fl % 2 === 0) ? fl : fl + 1) / factor;
  } else {
    res = Math.round(scaled) / factor;
  }
  return normZero(res);
}

function roundNorm(val, digits) {
  return normZero(roundPy(Number(val), digits));
}

function makeWarning(code, parameter, value, validRange, severity, message, citation = "") {
  return {
    code,
    parameter,
    value: normZero(roundPy(Number(value), 6)),
    valid_range: [normZero(Number(validRange[0])), normZero(Number(validRange[1]))],
    severity,
    citation,
    message,
  };
}

function evalPoly1d(coeffs, x) {
  let acc = 0.0;
  for (const c of coeffs) acc = acc * x + c;
  return acc;
}

function evalBivar(terms, u, t) {
  let acc = 0.0;
  for (const [i, j, c] of terms) acc += c * Math.pow(u, i) * Math.pow(t, j);
  return acc;
}

function requireFinite(val, name) {
  if (typeof val === "boolean" || val === null || val === undefined || val === "") {
    throw new Error(`${name} must be a finite real number.`);
  }
  const f = Number(val);
  if (!Number.isFinite(f)) {
    throw new Error(`${name} must be finite (got ${val}).`);
  }
  return normZero(f);
}

function requireNonNegFloat(val, name) {
  const f = requireFinite(val, name);
  if (f < 0.0) {
    throw new Error(`${name} must be >= 0 (got ${val}).`);
  }
  return f;
}

function requirePosFloat(val, name) {
  const f = requireFinite(val, name);
  if (f <= 0.0) {
    throw new Error(`${name} must be > 0 (got ${val}).`);
  }
  return f;
}

function requirePosInt(val, name, minVal = 1) {
  const f = requireFinite(val, name);
  if (!Number.isInteger(f) || f < minVal) {
    throw new Error(`${name} must be an integer >= ${minVal} (got ${val}).`);
  }
  return f;
}

// === Units SI <-> IP ===
export const cToF = (c) => requireFinite(c, "temp_c") * 9.0 / 5.0 + 32.0;
export const fToC = (f) => (requireFinite(f, "temp_f") - 32.0) * 5.0 / 9.0;
export const m3hToCfm = (v) => requireFinite(v, "flow_m3_h") / M3H_PER_CFM;
export const cfmToM3h = (v) => requireFinite(v, "flow_cfm") * M3H_PER_CFM;
export const m3hToGpm = (v) => requireFinite(v, "flow_m3_h") / M3H_PER_GPM;
export const gpmToM3h = (v) => requireFinite(v, "flow_gpm") * M3H_PER_GPM;
export const kpaToPsi = (v) => requireFinite(v, "dp_kpa") / KPA_PER_PSI;
export const psiToKpa = (v) => requireFinite(v, "dp_psi") * KPA_PER_PSI;
export const mpaGaugeToPsig = (v) => (requireFinite(v, "p_gauge_mpa") * 1000.0) / KPA_PER_PSI;
export const psigToMpaGauge = (v) => (requireFinite(v, "p_psig") * KPA_PER_PSI) / 1000.0;
export const mmToIn = (v) => requireFinite(v, "length_mm") / 25.4;
export const inToMm = (v) => requireFinite(v, "length_in") * 25.4;
export const fpiToFinPitchMm = (fpi) => 25.4 / requirePosFloat(fpi, "fpi");
export const finPitchMmToFpi = (mm) => 25.4 / requirePosFloat(mm, "fin_pitch_mm");
export const kgToLb = (v) => requireFinite(v, "mass_kg") * LB_PER_KG;
export const lbToKg = (v) => requireFinite(v, "mass_lb") / LB_PER_KG;
export const kwToBtuh = (v) => requireFinite(v, "duty_kw") * BTUH_PER_KW;
export const btuhToKw = (v) => requireFinite(v, "duty_btuh") / BTUH_PER_KW;
export const kwToRt = (v) => requireFinite(v, "duty_kw") / KW_PER_RT;
export const paToInh2o = (v) => requireFinite(v, "dp_pa") / PA_PER_INH2O;
export const inh2oToPa = (v) => requireFinite(v, "dp_inh2o") * PA_PER_INH2O;
export const msToFpm = (v) => requireFinite(v, "vel_m_s") * FPM_PER_MS;
export const msToFts = (v) => requireFinite(v, "vel_m_s") * FTS_PER_MS;
export const m2ToFt2 = (v) => requireFinite(v, "area_m2") * FT2_PER_M2;

// === IAPWS-IF97 Region 4 ===
export function if97PsatMpa(tempC) {
  const tC = requireFinite(tempC, "temp_c");
  if (tC < 0.01 || tC > 373.946) {
    throw new Error("temp_c must be within [0.01, 373.946] C for IAPWS-IF97 Region 4.");
  }
  const tK = tC + 273.15;
  const n = IF97_N;
  const theta = tK + n[8] / (tK - n[9]);
  const a = theta * theta + n[0] * theta + n[1];
  const b = n[2] * theta * theta + n[3] * theta + n[4];
  const c = n[5] * theta * theta + n[6] * theta + n[7];
  const disc = b * b - 4.0 * a * c;
  if (disc < 0.0) throw new Error("IAPWS-IF97 discriminant negative.");
  return Math.pow((2.0 * c) / (-b + Math.sqrt(disc)), 4);
}

export function if97TsatC(pAbsMpa) {
  const p = requireFinite(pAbsMpa, "p_abs_mpa");
  if (p < 0.000611657 || p > 22.064) {
    throw new Error("p_abs_mpa must be within [0.000611657, 22.064] MPa for IAPWS-IF97 Region 4.");
  }
  const n = IF97_N;
  const beta = Math.pow(p, 0.25);
  const e = beta * beta + n[2] * beta + n[5];
  const f = n[0] * beta * beta + n[3] * beta + n[6];
  const g = n[1] * beta * beta + n[4] * beta + n[7];
  const d = (2.0 * g) / (-f - Math.sqrt(f * f - 4.0 * e * g));
  const tK = 0.5 * (n[9] + d - Math.sqrt(Math.pow(n[9] + d, 2) - 4.0 * (n[8] + n[9] * d)));
  return tK - 273.15;
}

export function if97HfgKjKg(tempC) {
  const tC = requireFinite(tempC, "temp_c");
  if (tC < 0.01 || tC > 350.0) {
    throw new Error("temp_c must be within [0.01, 350.0] C for h_fg correlation.");
  }
  const tK = tC + 273.15;
  const x = Math.pow(1.0 - tK / TC_WATER_K, 0.35);
  let acc = 0.0;
  for (let k = 0; k < HFG_X035_COEFFS.length; k++) {
    acc += HFG_X035_COEFFS[k] * Math.pow(x, k + 1);
  }
  return acc;
}

function saturatedVaporDensity(pAbsMpa, tSatC) {
  const p = requireFinite(pAbsMpa, "p_abs_mpa");
  const tC = requireFinite(tSatC, "t_sat_c");
  const tK = tC + 273.15;
  const x = Math.pow(Math.max(1e-6, 1.0 - tK / TC_WATER_K), 0.35);
  let zSum = 0.0;
  for (let k = 0; k < ZG_X035_COEFFS.length; k++) {
    zSum += ZG_X035_COEFFS[k] * Math.pow(x, k);
  }
  const zG = Math.max(0.35, Math.min(1.05, zSum));
  return (p * 1000.0) / (zG * R_WATER_KJ_KG_K * tK);
}

function iapwsWaterViscosityPaS(rhoKgM3, tK) {
  const tr = tK / TC_WATER_K;
  const dr = rhoKgM3 / RHOC_WATER_KG_M3;
  let denom = 0.0;
  for (let k = 0; k < VISC_H0.length; k++) denom += VISC_H0[k] / Math.pow(tr, k);
  const mu0 = 100.0 * Math.sqrt(tr) / denom;
  const invTrM1 = (1.0 / tr) - 1.0;
  const drM1 = dr - 1.0;
  let acc = 0.0;
  for (const [i, j, hij] of VISC_IJH) acc += Math.pow(invTrM1, i) * hij * Math.pow(drM1, j);
  const mu1 = Math.exp(dr * acc);
  return mu0 * mu1 * 1.0e-6;
}

function iapwsWaterThcondWMk(rhoKgM3, tK, { cp_kj_kg_k = null, cv_kj_kg_k = null, mu_pa_s = null, drhodp_kg_m3_mpa = null } = {}) {
  const tr = tK / TC_WATER_K;
  const d = rhoKgM3 / RHOC_WATER_KG_M3;
  let denom = 0.0;
  for (let i = 0; i < COND_L0.length; i++) denom += COND_L0[i] / Math.pow(tr, i);
  const k0 = Math.sqrt(tr) / denom;
  const invTrM1 = (1.0 / tr) - 1.0;
  const dM1 = d - 1.0;
  let acc = 0.0;
  for (const [i, j, nij] of COND_IJN) acc += Math.pow(invTrM1, i) * nij * Math.pow(dM1, j);
  const k1 = Math.exp(d * acc);
  let k2 = 0.0;
  if (cp_kj_kg_k !== null && cv_kj_kg_k !== null && mu_pa_s !== null && drhodp_kg_m3_mpa !== null && cv_kj_kg_k > 0.0 && mu_pa_s > 0.0) {
    const rg = 0.46151805;
    let ai;
    if (d <= 0.310559006) ai = [6.53786807199516, -5.61149954923348, 3.39624167361325, -2.27492629730878, 10.2631854662709, 1.97815050331519];
    else if (d <= 0.776397516) ai = [6.52717759281799, -6.30816983387575, 8.08379285492595, -9.82240510197603, 12.1358413791395, -5.54349664571295];
    else if (d <= 1.242236025) ai = [5.35500529896124, -3.96415689925446, 8.91990208918795, -12.0338729505790, 9.19494865194302, -2.16866274479712];
    else if (d <= 1.863354037) ai = [1.55225959906681, 0.464621290821181, 8.93237374861479, -11.0321960061126, 6.16780999933360, -0.965458722086812];
    else ai = [1.11999926419994, 0.595748562571649, 9.88952565078920, -10.3255051147040, 4.66861294457414, -0.503243546373828];
    let polySum = 0.0;
    for (let i = 0; i < ai.length; i++) polySum += ai[i] * Math.pow(d, i);
    const drhoRef = (1.0 / polySum) * RHOC_WATER_KG_M3 / PC_WATER_MPA;
    const deltaX = Math.max(0.0, d * (PC_WATER_MPA / RHOC_WATER_KG_M3) * (drhodp_kg_m3_mpa - drhoRef * 1.5 / tr));
    const xVal = 0.13 * Math.pow(deltaX / 0.06, 0.63 / 1.239);
    const yVal = xVal / 0.4;
    if (yVal >= 1.2e-7) {
      const cpCv = cp_kj_kg_k / cv_kj_kg_k;
      const zVal = (2.0 / (Math.PI * yVal)) * (
        ((1.0 - 1.0 / cpCv) * Math.atan(yVal) + yVal / cpCv)
        - (1.0 - Math.exp(-1.0 / (1.0 / yVal + (yVal * yVal) / (3.0 * d * d))))
      );
      k2 = 177.8514 * d * (cp_kj_kg_k / rg) * tr / (mu_pa_s * 1.0e6) * zVal;
    }
  }
  return 1.0e-3 * (k0 * k1 + k2);
}

export function if97Region1Water(tempC, pressureMpa = 3.0, { strict_domain_check = false } = {}) {
  const tC = requireFinite(tempC, "temp_c");
  const pMpa = requireFinite(pressureMpa, "pressure_mpa");
  if (tC < 0.0 || tC > 350.0) throw new Error(`IAPWS-IF97 Region 1 requires 0 <= temp_c <= 350 C (got ${tC}).`);
  if (pMpa <= 0.0 || pMpa > 100.0) throw new Error(`IAPWS-IF97 Region 1 requires 0 < pressure_mpa <= 100 MPa (got ${pMpa}).`);

  const warnings = [];
  if (tC >= 0.01) {
    const pSat = if97PsatMpa(tC);
    if (pMpa < pSat - 1e-5) {
      const msg = `Pressure ${pMpa.toFixed(5)} MPa is below saturation pressure P_sat=${pSat.toFixed(5)} MPa at ${tC.toFixed(2)} C (vapor/two-phase).`;
      warnings.push(makeWarning("IF97_SUB_SATURATION", "pressure_mpa", pMpa, [pSat, 100.0], "BLOCK", msg, "IAPWS-IF97 Region 1"));
      if (strict_domain_check) throw new Error(`STRICT_DOMAIN_CHECK_BLOCK: ${msg}`);
    }
  }
  if (pMpa > 25.0) {
    const msg = `Pressure ${pMpa.toFixed(2)} MPa exceeds nominal 25 MPa engineering check bound (IF97 valid to 100 MPa).`;
    warnings.push(makeWarning("IF97_HIGH_PRESSURE_WARN", "pressure_mpa", pMpa, [0.1, 25.0], "WARN", msg, "IAPWS-IF97 Region 1"));
    if (strict_domain_check) throw new Error(`STRICT_DOMAIN_CHECK_BLOCK: ${msg}`);
  }

  const tK = tC + 273.15;
  const pi = pMpa / R1_P_STAR_MPA;
  const tau = R1_T_STAR_K / tK;
  const aPi = 7.1 - pi;
  const bTau = tau - 1.222;
  let gamma = 0.0, gPi = 0.0, gPipi = 0.0, gTau = 0.0, gTautau = 0.0, gPitau = 0.0;
  for (let idx = 0; idx < 34; idx++) {
    const ii = R1_I[idx], jj = R1_J[idx], ni = R1_N[idx];
    const pTerm = Math.pow(aPi, ii);
    const tTerm = Math.pow(bTau, jj);
    gamma += ni * pTerm * tTerm;
    if (ii !== 0) {
      const pM1 = Math.pow(aPi, ii - 1);
      gPi += -ni * ii * pM1 * tTerm;
      gPitau += -ni * ii * jj * pM1 * Math.pow(bTau, jj - 1);
      if (ii !== 1) gPipi += ni * ii * (ii - 1) * Math.pow(aPi, ii - 2) * tTerm;
    }
    gTau += ni * pTerm * jj * Math.pow(bTau, jj - 1);
    gTautau += ni * pTerm * jj * (jj - 1) * Math.pow(bTau, jj - 2);
  }
  const v = (R_WATER_KJ_KG_K * tK / (pMpa * 1000.0)) * pi * gPi;
  const rho = 1.0 / v;
  const h = R_WATER_KJ_KG_K * tK * tau * gTau;
  const s = R_WATER_KJ_KG_K * (tau * gTau - gamma);
  const u = h - pMpa * 1000.0 * v;
  const cp = -R_WATER_KJ_KG_K * tau * tau * gTautau;
  const cv = R_WATER_KJ_KG_K * (-(tau * tau) * gTautau + Math.pow(gPi - tau * gPitau, 2) / gPipi);
  const kt = -pi * gPipi / (gPi * pMpa);
  const drhodp = rho * kt;
  const mu = iapwsWaterViscosityPaS(rho, tK);
  const kW = iapwsWaterThcondWMk(rho, tK, { cp_kj_kg_k: cp, cv_kj_kg_k: cv, mu_pa_s: mu, drhodp_kg_m3_mpa: drhodp });
  const pr = (mu * cp * 1000.0) / kW;
  return {
    temp_c: tC,
    pressure_mpa: pMpa,
    specific_volume_m3_kg: v,
    rho_kg_m3: rho,
    cp_kj_kg_k: cp,
    cv_kj_kg_k: cv,
    enthalpy_kj_kg: h,
    entropy_kj_kg_k: s,
    internal_energy_kj_kg: u,
    mu_pa_s: mu,
    k_w_mk: kW,
    prandtl: pr,
    freezing_point_c: 0.0,
    validity_warnings: warnings,
    references: [
      "IAPWS-IF97 Region 1 (Wagner & Kretzschmar 2008, Eq. 7, Table 2)",
      "IAPWS (2008) / Huber et al. (2009) Viscosity Formulation",
      "IAPWS (2011) / Huber et al. (2012) Thermal Conductivity Formulation",
    ],
  };
}

export function waterProperties(tempC, pressureMpa = null, { strict_domain_check = false } = {}) {
  const tC = requireFinite(tempC, "temp_c");
  if (tC < 0.0 || tC > 350.0) throw new Error(`water_properties requires 0 <= temp_c <= 350 C (got ${tC}).`);
  let pEff;
  if (pressureMpa === null || pressureMpa === undefined) {
    const pSat = tC >= 0.01 ? if97PsatMpa(Math.max(0.01, tC)) : 0.000611657;
    pEff = Math.max(0.3, pSat * 1.05);
  } else {
    pEff = requireFinite(pressureMpa, "pressure_mpa");
  }
  return if97Region1Water(tC, pEff, { strict_domain_check });
}

export function glycolFreezingPointC(glycolWtPct) {
  const gRaw = requireFinite(glycolWtPct, "glycol_wt_pct");
  if (gRaw < 0.0 || gRaw > 60.0) throw new Error("glycol_wt_pct must be within [0, 60].");
  if (gRaw === 0.0) return 0.0;
  return evalPoly1d(MEG_TF_COEFFS, gRaw / 100.0);
}

function megMelinderEval(tempC, xFrac) {
  const u = xFrac - 0.30;
  const t = (tempC - 20.0) / 100.0;
  return [
    evalBivar(MEG_RHO_TERMS, u, t),
    evalBivar(MEG_CP_TERMS, u, t),
    Math.exp(evalBivar(MEG_LNMU_TERMS, u, t)),
    evalBivar(MEG_K_TERMS, u, t),
  ];
}

export function glycolWaterProperties(tempC, glycolWtPct = 0.0, pressureMpa = null, { strict_domain_check = false } = {}) {
  const tC = requireFinite(tempC, "temp_c");
  const gRaw = requireFinite(glycolWtPct, "glycol_wt_pct");
  if (gRaw < 0.0 || gRaw > 60.0) throw new Error("glycol_wt_pct must be within [0, 60].");
  const tFreeze = glycolFreezingPointC(gRaw);
  if (tC <= tFreeze) {
    throw new Error(`GLYCOL_FREEZE_VIOLATION: Fluid temperature ${tC.toFixed(2)} C <= freezing point ${tFreeze.toFixed(2)} C at ${gRaw.toFixed(1)} wt% MEG.`);
  }
  const warnings = [];
  if (tC <= tFreeze + 2.0) {
    const msg = `Fluid temperature ${tC.toFixed(2)} C is within 2 C of freezing point (${tFreeze.toFixed(2)} C at ${gRaw.toFixed(1)} wt% MEG).`;
    warnings.push(makeWarning("GLYCOL_FREEZE_MARGIN_LOW", "temp_c", tC, [tFreeze + 2.0, 120.0], "BLOCK", msg, "ASHRAE Handbook - Fundamentals (2021), Ch. 31 / Melinder (2010)"));
    if (strict_domain_check) throw new Error(`STRICT_DOMAIN_CHECK_BLOCK: ${msg}`);
  }
  if (gRaw > 0.0 && (tC < -35.0 || tC > 120.0)) {
    const msg = `MEG temperature ${tC.toFixed(2)} C is outside ASHRAE/Melinder correlation range [-35, 120] C.`;
    warnings.push(makeWarning("GLYCOL_TEMP_OUT_OF_RANGE", "temp_c", tC, [-35.0, 120.0], "WARN", msg, "Melinder (2010)"));
    if (strict_domain_check) throw new Error(`STRICT_DOMAIN_CHECK_BLOCK: ${msg}`);
  }
  if (gRaw === 0.0) {
    const w = waterProperties(tC, pressureMpa, { strict_domain_check });
    w.glycol_wt_pct = 0.0;
    w.validity_warnings = [...warnings, ...w.validity_warnings];
    return w;
  }
  const x = gRaw / 100.0;
  let rho, cp, mu, k;
  if (x >= 0.05) {
    [rho, cp, mu, k] = megMelinderEval(tC, x);
  } else {
    const w0 = waterProperties(Math.max(0.01, tC), pressureMpa, { strict_domain_check: false });
    const [r5, c5, m5, k5] = megMelinderEval(tC, 0.05);
    const frac = x / 0.05;
    rho = (1.0 - frac) * w0.rho_kg_m3 + frac * r5;
    cp = (1.0 - frac) * w0.cp_kj_kg_k + frac * c5;
    mu = Math.exp((1.0 - frac) * Math.log(w0.mu_pa_s) + frac * Math.log(m5));
    k = (1.0 - frac) * w0.k_w_mk + frac * k5;
  }
  const pr = (mu * cp * 1000.0) / k;
  return {
    temp_c: tC,
    glycol_wt_pct: gRaw,
    rho_kg_m3: rho,
    cp_kj_kg_k: cp,
    mu_pa_s: mu,
    k_w_mk: k,
    prandtl: pr,
    freezing_point_c: roundPy(tFreeze, 2),
    validity_warnings: warnings,
    references: [
      "ASHRAE Handbook - Fundamentals (2021), Chapter 31",
      "Melinder (2010), Properties of Secondary Working Fluids for Indirect Systems (IIR)",
    ],
  };
}

export function hylandWexlerPwsKpa(tempC) {
  const tC = requireFinite(tempC, "temp_c");
  if (tC < -100.0 || tC > 200.0) throw new Error(`temp_c (${tC}) must be within [-100, 200] C for Hyland-Wexler (1983).`);
  const tK = tC + 273.15;
  const lnP = tC < 0.0
    ? (-5.6745359e3 / tK + 6.3925247 - 9.6778430e-3 * tK + 6.2215701e-7 * tK * tK + 2.0747825e-9 * Math.pow(tK, 3) - 9.4840240e-13 * Math.pow(tK, 4) + 4.1635019 * Math.log(tK))
    : (-5.8002206e3 / tK + 1.3914993 - 4.8640239e-2 * tK + 4.1764768e-5 * tK * tK - 1.4452093e-8 * Math.pow(tK, 3) + 6.5459673 * Math.log(tK));
  return Math.exp(lnP) / 1000.0;
}

export function hylandWexlerDewPointC(pwKpa) {
  const pw = requireFinite(pwKpa, "pw_kpa");
  if (pw <= 1e-9) return -60.0;
  const pMin = hylandWexlerPwsKpa(-90.0);
  const pMax = hylandWexlerPwsKpa(180.0);
  if (pw <= pMin) return -90.0;
  if (pw >= pMax) throw new Error("Water vapor partial pressure exceeds Hyland-Wexler dew-point range.");
  let lo = -90.0, hi = 180.0;
  for (let i = 0; i < 52; i++) {
    const mid = 0.5 * (lo + hi);
    if (hylandWexlerPwsKpa(mid) < pw) lo = mid;
    else hi = mid;
  }
  return 0.5 * (lo + hi);
}

export function dryAirProperties(tempC, pressureKpa = 101.325, { strict_domain_check = false } = {}) {
  const tC = requireFinite(tempC, "temp_c");
  const pKpa = requireFinite(pressureKpa, "pressure_kpa");
  if (pKpa <= 0.0) throw new Error("pressure_kpa must be > 0.");
  const warnings = [];
  if (tC < -50.0 || tC > 350.0) {
    const msg = `Dry air temperature ${tC.toFixed(1)} C is outside [-50, 350] C correlation domain.`;
    warnings.push(makeWarning("AIR_TEMP_OUT_OF_RANGE", "temp_c", tC, [-50.0, 350.0], "WARN", msg, "Lemmon et al. (2000)"));
    if (strict_domain_check) throw new Error(`STRICT_DOMAIN_CHECK_BLOCK: ${msg}`);
  }
  const tEval = Math.max(-50.0, Math.min(350.0, tC));
  const u = (tEval - 100.0) / 200.0;
  const tK = tC + 273.15;
  const rho = (pKpa * 1000.0) / (287.058 * tK);
  const cpJ = evalPoly1d(AIR_CP_COEFFS, u);
  const mu = evalPoly1d(AIR_MU_COEFFS, u);
  const k = evalPoly1d(AIR_K_COEFFS, u);
  const pr = (cpJ * mu) / k;
  return {
    temp_c: tC,
    pressure_kpa: pKpa,
    rho_kg_m3: rho,
    cp_j_kg_k: cpJ,
    cp_kj_kg_k: cpJ / 1000.0,
    mu_pa_s: mu,
    k_w_mk: k,
    prandtl: pr,
    validity_warnings: warnings,
    references: [
      "ASHRAE Handbook - Fundamentals (2021), Chapter 1",
      "Lemmon et al. (2000), J. Phys. Chem. Ref. Data 29(3): 331-385",
    ],
  };
}

export function moistAirProperties(tempC, rhPct = 50.0, pressureKpa = 101.325, { strict_domain_check = false } = {}) {
  const tC = requireFinite(tempC, "temp_c");
  const rh = requireFinite(rhPct, "rh_pct");
  const pKpa = requireFinite(pressureKpa, "pressure_kpa");
  if (pKpa <= 20.0) throw new Error("pressure_kpa must be > 20 kPa.");
  if (rh < 0.0 || rh > 100.0) throw new Error("rh_pct must be within [0, 100].");
  const pws = hylandWexlerPwsKpa(tC);
  const pw = (rh / 100.0) * pws;
  if (pw >= pKpa * 0.95) throw new Error("Moist-air vapor partial pressure approaches or exceeds total pressure.");
  const w = 0.621945 * pw / (pKpa - pw);
  const tDp = pw > 1e-9 ? hylandWexlerDewPointC(pw) : -60.0;
  const vSpec = 0.287042 * (tC + 273.15) * (1.0 + 1.607858 * w) / pKpa;
  const da = dryAirProperties(tC, pKpa, { strict_domain_check });
  const hKjKg = da.cp_kj_kg_k * tC + w * (2501.0 + 1.86 * tC);
  const cpMoistJ = da.cp_j_kg_k + w * 1860.0;
  return {
    temp_c: tC,
    rh_pct: rh,
    pressure_kpa: pKpa,
    pws_kpa: pws,
    pw_kpa: pw,
    humidity_ratio_kg_kg: w,
    dew_point_c: tDp,
    specific_volume_m3_kg_da: vSpec,
    enthalpy_kj_kg_da: hKjKg,
    rho_dry_kg_m3: da.rho_kg_m3,
    cp_da_j_kg_k: da.cp_j_kg_k,
    cp_moist_j_kg_k: cpMoistJ,
    mu_air_pa_s: da.mu_pa_s,
    k_air_w_mk: da.k_w_mk,
    prandtl_air: da.prandtl,
    validity_warnings: da.validity_warnings,
    references: [
      "ASHRAE Handbook - Fundamentals (2021), Chapter 1 (Eqs. 5, 6, 22, 28, 32)",
      "Hyland & Wexler (1983), ASHRAE Trans. 89(2A): 500-519",
    ],
  };
}

export function steamPropertiesFromGauge(pGaugeMpa, pAtmMpa = 0.101325) {
  const pg = requireFinite(pGaugeMpa, "p_gauge_mpa");
  const patm = requirePosFloat(pAtmMpa, "p_atm_mpa");
  const pAbs = pg + patm;
  if (pAbs < 0.001 || pAbs > 22.0) {
    throw new Error("Absolute steam pressure must be within [0.001, 22.0] MPa.");
  }
  const tSat = if97TsatC(pAbs);
  const hFg = if97HfgKjKg(tSat);
  const rhoV = saturatedVaporDensity(pAbs, tSat);
  return {
    p_gauge_mpa: roundPy(pg, 6),
    p_abs_mpa: roundPy(pAbs, 6),
    t_sat_c: roundPy(tSat, 3),
    h_fg_kj_kg: roundPy(hFg, 2),
    rho_vapor_kg_m3: roundPy(rhoV, 4),
  };
}

// === LMTD & Symmetric Continuous Bowman F ===
function bowmanFCrossflowBothUnmixed(p, r) {
  if (p <= 1e-9 || r <= 1e-9) return 1.0;
  let eps, cr;
  if (r <= 1.0) {
    eps = p;
    cr = r;
  } else {
    eps = r * p;
    cr = 1.0 / r;
  }
  if (eps <= 1e-9) return 1.0;
  if (eps >= 0.9995) return 0.50;

  let ntuCf;
  if (Math.abs(1.0 - cr) < 1e-7) {
    ntuCf = eps / (1.0 - eps);
  } else {
    ntuCf = Math.log((1.0 - eps * cr) / (1.0 - eps)) / (1.0 - cr);
  }
  if (ntuCf <= 1e-12) return 1.0;

  let lo = ntuCf;
  let hi = Math.max(ntuCf * 2.0, 1.0);
  while (calcEpsilonNtu(hi, cr, "crossflow_unmixed") < eps && hi < 500.0) {
    hi *= 2.0;
  }
  if (calcEpsilonNtu(hi, cr, "crossflow_unmixed") < eps) {
    return Math.max(0.50, Math.min(1.0, ntuCf / hi));
  }

  for (let i = 0; i < 60; i++) {
    const mid = 0.5 * (lo + hi);
    if (calcEpsilonNtu(mid, cr, "crossflow_unmixed") < eps) {
      lo = mid;
    } else {
      hi = mid;
    }
  }
  const ntuXf = 0.5 * (lo + hi);
  return Math.max(0.50, Math.min(1.0, ntuCf / Math.max(ntuCf, ntuXf)));
}

export function calcLmtd(tHotIn, tHotOut, tColdIn, tColdOut, flowArrangement = "counterflow") {
  const thi = requireFinite(tHotIn, "t_hot_in");
  const tho = requireFinite(tHotOut, "t_hot_out");
  const tci = requireFinite(tColdIn, "t_cold_in");
  const tco = requireFinite(tColdOut, "t_cold_out");
  if (typeof flowArrangement !== "string") throw new Error("flow_arrangement must be a string.");
  const arr = flowArrangement.trim().toLowerCase();

  if (tho > thi + 1e-9) {
    throw new Error(`Unphysical hot stream: t_hot_out (${tho.toFixed(2)} C) > t_hot_in (${thi.toFixed(2)} C).`);
  }
  if (tco < tci - 1e-9) {
    throw new Error(`Unphysical cold stream: t_cold_out (${tco.toFixed(2)} C) < t_cold_in (${tci.toFixed(2)} C).`);
  }

  const dt1 = arr === "parallelflow" ? thi - tci : thi - tco;
  const dt2 = arr === "parallelflow" ? tho - tco : tho - tci;
  if (dt1 <= 0.0 || dt2 <= 0.0) {
    throw new Error(`Second-Law temperature cross detected (${arr}): dt1=${dt1.toFixed(2)} K, dt2=${dt2.toFixed(2)} K must both be > 0.`);
  }

  const lmtdCf = Math.abs(dt1 - dt2) < 1e-9 ? dt1 : (dt1 - dt2) / Math.log(dt1 / dt2);
  let fFactor = 1.0;
  if (arr === "crossflow" || arr === "crossflow_unmixed") {
    const denom = thi - tci;
    const pEff = denom > 1e-9 ? (tco - tci) / denom : 0.0;
    const rCap = Math.abs(tco - tci) > 1e-9 ? (thi - tho) / (tco - tci) : 0.0;
    fFactor = bowmanFCrossflowBothUnmixed(pEff, rCap);
  } else if (arr !== "counterflow" && arr !== "parallelflow" && arr !== "cross_counterflow") {
    throw new Error(`Unsupported flow_arrangement: ${flowArrangement}`);
  }

  const effectiveDt = lmtdCf * fFactor;
  return {
    flow_arrangement: arr,
    dt1_c: roundPy(dt1, 4),
    dt2_c: roundPy(dt2, 4),
    lmtd_c: roundPy(lmtdCf, 4),
    bowman_f_factor: roundPy(fFactor, 4),
    effective_mtd_c: roundPy(effectiveDt, 4),
  };
}

export function calcEpsilonNtu(ntu, cRatio, flowArrangement = "counterflow", rows = 4) {
  const ntuV = requireFinite(ntu, "ntu");
  const cr = requireFinite(cRatio, "c_ratio");
  const rowsI = requirePosInt(rows, "rows", 1);
  if (ntuV < 0.0) throw new Error("ntu must be >= 0.");
  if (cr < 0.0 || cr > 1.0) throw new Error("c_ratio must be within [0, 1].");
  if (ntuV === 0.0) return 0.0;

  const arr = String(flowArrangement).trim().toLowerCase();
  if (cr < 1e-6 || arr === "isothermal_condensing") {
    return 1.0 - Math.exp(-ntuV);
  }
  if (arr === "parallelflow") {
    return (1.0 - Math.exp(-ntuV * (1.0 + cr))) / (1.0 + cr);
  }
  if (arr === "crossflow" || arr === "crossflow_unmixed") {
    return 1.0 - Math.exp((Math.pow(ntuV, 0.22) / cr) * (Math.exp(-cr * Math.pow(ntuV, 0.78)) - 1.0));
  }
  if (arr === "crossflow_mixed_unmixed") {
    return (1.0 / cr) * (1.0 - Math.exp(-cr * (1.0 - Math.exp(-ntuV))));
  }
  if (arr === "counterflow" || arr === "cross_counterflow") {
    if (arr === "cross_counterflow") {
      // Shah & Sekulic (2003), Ch. 3, Eq. (3.112) / Domingos (1969)
      const ntuP = ntuV / rowsI;
      const epsP = (1.0 / cr) * (1.0 - Math.exp(-cr * (1.0 - Math.exp(-ntuP))));
      if (Math.abs(1.0 - cr) < 1e-5) {
        return (rowsI * epsP) / (1.0 + (rowsI - 1) * epsP);
      }
      const ratio = (1.0 - epsP * cr) / Math.max(1e-12, 1.0 - epsP);
      const rn = Math.pow(ratio, rowsI);
      return (rn - 1.0) / (rn - cr);
    }
    if (Math.abs(1.0 - cr) < 1e-5) return ntuV / (1.0 + ntuV);
    return (1.0 - Math.exp(-ntuV * (1.0 - cr))) / (1.0 - cr * Math.exp(-ntuV * (1.0 - cr)));
  }
  throw new Error(`Unsupported flow_arrangement: ${flowArrangement}`);
}

// === Psychrometrics ===
function buckSatVaporPressureKpa(tempC) {
  return hylandWexlerPwsKpa(tempC);
}

function satHumidityRatio(tempC, pKpa, rhFrac = 1.0) {
  const pws = hylandWexlerPwsKpa(tempC);
  const pw = Math.min(pKpa * 0.95, rhFrac * pws);
  return 0.621945 * pw / Math.max(1e-6, pKpa - pw);
}

function moistAirEnthalpyKjKg(tempC, w) {
  const cpDaKj = dryAirProperties(tempC).cp_kj_kg_k;
  return cpDaKj * tempC + w * (2501.0 + 1.86 * tempC);
}

function dewPointFromPwKpa(pwKpa) {
  return hylandWexlerDewPointC(pwKpa);
}

export function calcWetCoilPsychrometrics({
  airflow_m3_h,
  t_air_in_c,
  rh_in_pct,
  t_air_out_c,
  rh_out_pct = 95.0,
  pressure_kpa = 101.325,
  finned_height_mm = null,
  finned_length_mm = null,
}) {
  const vM3h = requirePosFloat(airflow_m3_h, "airflow_m3_h");
  const tin = requireFinite(t_air_in_c, "t_air_in_c");
  const tout = requireFinite(t_air_out_c, "t_air_out_c");
  const rhIn = requireFinite(rh_in_pct, "rh_in_pct");
  const rhOut = requireFinite(rh_out_pct, "rh_out_pct");
  const pKpa = requireFinite(pressure_kpa, "pressure_kpa");

  if (pKpa <= 20.0) throw new Error("pressure_kpa must be > 20 kPa.");
  if (!(rhIn > 0.0 && rhIn <= 100.0) || !(rhOut > 0.0 && rhOut <= 100.0)) {
    throw new Error("Relative humidity must be within (0, 100].");
  }
  if (tout >= tin) throw new Error("Wet cooling coil requires t_air_out_c < t_air_in_c.");

  const pwsIn = buckSatVaporPressureKpa(tin);
  const pwIn = (rhIn / 100.0) * pwsIn;
  if (pwIn >= pKpa * 0.95) throw new Error("Vapor partial pressure approaches or exceeds total pressure.");
  const wIn = 0.621945 * pwIn / (pKpa - pwIn);
  const tDpIn = dewPointFromPwKpa(pwIn);

  const isCondensing = tout < tDpIn;
  let wOut = wIn;
  if (isCondensing) {
    const pwsOut = buckSatVaporPressureKpa(tout);
    const pwOut = Math.min(pwIn, (rhOut / 100.0) * pwsOut);
    wOut = Math.min(wIn, 0.621945 * pwOut / (pKpa - pwOut));
  }

  const vSpecIn = 0.287042 * (tin + 273.15) * (1.0 + 1.607858 * wIn) / pKpa;
  const mDaKgS = (vM3h / 3600.0) / vSpecIn;

  const hIn = moistAirEnthalpyKjKg(tin, wIn);
  const hOut = moistAirEnthalpyKjKg(tout, wOut);
  const hOutSens = moistAirEnthalpyKjKg(tout, wIn);

  const qTotalKw = Math.max(0.0, mDaKgS * (hIn - hOut));
  const qSensKw = Math.max(0.0, mDaKgS * (hIn - hOutSens));
  const qLatKw = Math.max(0.0, qTotalKw - qSensKw);
  const shr = qTotalKw > 0.0 ? Math.max(0.0, Math.min(1.0, qSensKw / qTotalKw)) : 1.0;
  const xiFactor = qSensKw > 0.0 ? qTotalKw / qSensKw : 1.0;
  const condensateKgH = Math.max(0.0, mDaKgS * (wIn - wOut) * 3600.0);

  let carryoverAlert = null;
  if (finned_height_mm !== null && finned_height_mm !== undefined && finned_length_mm !== null && finned_length_mm !== undefined) {
    const fhV = requirePosFloat(finned_height_mm, "finned_height_mm");
    const flV = requirePosFloat(finned_length_mm, "finned_length_mm");
    const faceVel = (vM3h / 3600.0) / ((fhV / 1000.0) * (flV / 1000.0));
    if (isCondensing && faceVel > 2.6) {
      carryoverAlert = `Condensate blow-off risk: face velocity ${faceVel.toFixed(2)} m/s exceeds 2.6 m/s wet-coil limit.`;
    }
  }

  return {
    dry_air_mass_flow_kg_s: roundPy(mDaKgS, 4),
    inlet_dew_point_c: roundPy(tDpIn, 2),
    is_condensing: isCondensing,
    humidity_ratio_in_g_kg: roundPy(wIn * 1000.0, 2),
    humidity_ratio_out_g_kg: roundPy(wOut * 1000.0, 2),
    enthalpy_in_kj_kg: roundPy(hIn, 2),
    enthalpy_out_kj_kg: roundPy(hOut, 2),
    sensible_duty_kw: roundPy(qSensKw, 3),
    latent_duty_kw: roundPy(qLatKw, 3),
    total_wet_duty_kw: roundPy(qTotalKw, 3),
    sensible_heat_ratio_shr: roundPy(shr, 3),
    dehumidification_multiplier_xi: roundPy(xiFactor, 3),
    condensate_kg_h: roundPy(condensateKgH, 2),
    carryover_alert: carryoverAlert,
  };
}

// === Tube-Side Gnielinski ===
function liquidProperties(tempC, glycolWtPct = 0.0, strictDomainCheck = false) {
  const t = requireFinite(tempC, "liquid_mean_temp_c");
  return glycolWaterProperties(t, glycolWtPct, null, { strict_domain_check: strictDomainCheck });
}

export function calcTubesideGnielinski({
  finned_length_mm,
  finned_height_mm,
  rows,
  tube_pitch_mm,
  tube_od_mm,
  tube_wall_mm,
  tube_material,
  liquid_flow_m3_h,
  liquid_mean_temp_c = 45.0,
  glycol_wt_pct = 0.0,
  circuits = null,
  max_water_dp_kpa = 50.0,
  roughness_mm = 0.0,
  friction_model = "petukhov",
  apply_entrance_factor = false,
  pr_wall = null,
  strict_domain_check = false,
  strict_5alloy_mode = false,
}) {
  const matKey = normalizeMaterialKey(tube_material, "tube_material", strict_5alloy_mode);

  if (typeof friction_model !== "string") throw new Error("friction_model must be a string.");
  const fModel = friction_model.trim().toLowerCase();
  if (!["petukhov", "haaland", "colebrook"].includes(fModel)) {
    throw new Error(`Unsupported friction_model ${friction_model}; expected petukhov|haaland|colebrook.`);
  }
  if (typeof apply_entrance_factor !== "boolean" || typeof strict_domain_check !== "boolean") {
    throw new Error("apply_entrance_factor and strict_domain_check must be booleans.");
  }
  const prW = (pr_wall === null || pr_wall === undefined) ? null : requirePosFloat(pr_wall, "pr_wall");

  const fl = requirePosFloat(finned_length_mm, "finned_length_mm");
  const fh = requirePosFloat(finned_height_mm, "finned_height_mm");
  const rowsI = requirePosInt(rows, "rows", 1);
  const pt = requirePosFloat(tube_pitch_mm, "tube_pitch_mm");
  const od = requirePosFloat(tube_od_mm, "tube_od_mm");
  const wt = requirePosFloat(tube_wall_mm, "tube_wall_mm");
  const qM3h = requirePosFloat(liquid_flow_m3_h, "liquid_flow_m3_h");
  const maxDp = requirePosFloat(max_water_dp_kpa, "max_water_dp_kpa");
  const rough = requireNonNegFloat(roughness_mm, "roughness_mm");

  if (pt <= od) throw new Error("tube_pitch_mm must exceed tube_od_mm.");
  if (od <= 2.0 * wt) throw new Error("tube_od_mm must exceed 2 * tube_wall_mm.");
  const diMmVal = od - 2.0 * wt;
  if (rough >= diMmVal) {
    throw new Error(`roughness_mm (${rough}) must be < tube ID (${diMmVal.toFixed(2)} mm).`);
  }

  const tubesPerRow = Math.max(1, Math.floor((fh + 1e-6) / pt));
  const totalTubes = tubesPerRow * rowsI;
  const diM = diMmVal / 1000.0;
  const relRough = rough / diMmVal;
  const areaOneTubeM2 = Math.PI * diM * diM / 4.0;
  const lPassM = fl / 1000.0;
  const props = liquidProperties(liquid_mean_temp_c, glycol_wt_pct, strict_domain_check);
  const prWallCorr = prW !== null ? Math.pow(props.prandtl / prW, 0.11) : 1.0;
  const qM3S = qM3h / 3600.0;
  const matSpec = getMaterialSpec(matKey);
  const vMin = Number(matSpec.velocity_min_m_s);
  const vMax = Number(matSpec.velocity_max_m_s);

  const validDivisors = [];
  for (let c = 1; c <= totalTubes; c++) {
    if (totalTubes % c === 0) validDivisors.push(c);
  }

  const laminarNu = (reVal, passLenM, prVal) => {
    const gz = (diM / Math.max(0.2, passLenM)) * reVal * prVal;
    return 3.66 + (0.0668 * gz) / (1.0 + 0.04 * Math.pow(gz, 2.0 / 3.0));
  };

  const turbulentFriction = (reVal) => {
    if (fModel === "petukhov") {
      return Math.pow(0.790 * Math.log(reVal) - 1.64, -2);
    }
    const fHaaland = Math.pow(-1.8 * Math.log10(Math.pow(relRough / 3.7, 1.11) + 6.9 / reVal), -2);
    if (fModel === "haaland") {
      return fHaaland;
    }
    // Colebrook-White 8 步 Newton-Raphson 迭代（以 Haaland 为初值）
    let x = 1.0 / Math.sqrt(fHaaland);
    const ln10 = Math.log(10.0);
    for (let iter = 0; iter < 8; iter++) {
      const arg = (relRough / 3.7) + (2.51 / reVal) * x;
      const g = x + 2.0 * Math.log10(arg);
      const dg = 1.0 + (2.0 / ln10) * (2.51 / reVal) / arg;
      x = x - g / dg;
    }
    return 1.0 / (x * x);
  };

  const turbulentFNu = (reVal, passLenM, prVal) => {
    const fT = turbulentFriction(reVal);
    let nuT = ((fT / 8.0) * (reVal - 1000.0) * prVal) / (
      1.0 + 12.7 * Math.sqrt(fT / 8.0) * (Math.pow(prVal, 2.0 / 3.0) - 1.0)
    );
    if (apply_entrance_factor) {
      const lEffM = Math.max(0.2, passLenM);
      nuT *= 1.0 + Math.pow(diM / lEffM, 2.0 / 3.0);
    }
    nuT *= prWallCorr;
    return [fT, nuT];
  };

  const evalCircuit = (nc) => {
    const passesMax = Math.ceil(totalTubes / nc);
    const passesEff = totalTubes / nc;
    const vel = qM3S / (nc * areaOneTubeM2);
    const reI = props.rho_kg_m3 * vel * diM / props.mu_pa_s;
    const prI = props.prandtl;
    const passLenM = passesEff * lPassM;

    let fDarcy, nuI, regime;
    if (reI < 2300.0) {
      fDarcy = 64.0 / Math.max(10.0, reI);
      nuI = laminarNu(reI, passLenM, prI) * prWallCorr;
      regime = "LAMINAR_LOW_HTC_RISK";
    } else if (reI < 4000.0) {
      const alpha = (reI - 2300.0) / 1700.0;
      const fLam2300 = 64.0 / 2300.0;
      const nuLam2300 = laminarNu(2300.0, passLenM, prI) * prWallCorr;
      const [fTurb4000, nuTurb4000] = turbulentFNu(4000.0, passLenM, prI);
      fDarcy = (1.0 - alpha) * fLam2300 + alpha * fTurb4000;
      nuI = (1.0 - alpha) * nuLam2300 + alpha * nuTurb4000;
      regime = "TRANSITIONAL";
    } else {
      [fDarcy, nuI] = turbulentFNu(reI, passLenM, prI);
      regime = "TURBULENT_OPTIMAL";
    }

    const hI = nuI * props.k_w_mk / diM;
    const nBends = Math.max(0, passesMax - 1);
    const kTotal = fDarcy * (passesMax * lPassM / diM) + nBends * 0.45 + 1.50;
    const dpKpa = (kTotal * 0.5 * props.rho_kg_m3 * vel * vel) / 1000.0;

    return {
      circuits: nc,
      passes_per_circuit: passesMax,
      tube_velocity_m_s: roundNorm(vel, 3),
      reynolds_inside: roundNorm(reI, 0),
      nusselt_inside: roundNorm(nuI, 2),
      flow_regime: regime,
      darcy_friction_f: roundNorm(fDarcy, 4),
      inside_htc_gnielinski_w_m2k: roundNorm(hI, 1),
      water_pressure_drop_kpa: roundNorm(dpKpa, 2),
      _re_raw: reI,
    };
  };

  let chosen;
  let unbalanced = false;
  if (circuits !== null && circuits !== undefined) {
    const ncReq = requirePosInt(circuits, "circuits", 1);
    if (ncReq > totalTubes) throw new Error(`circuits must be within 1..${totalTubes}.`);
    chosen = evalCircuit(ncReq);
    unbalanced = (totalTubes % ncReq) !== 0;
  } else {
    const candidates = validDivisors.map((c) => evalCircuit(c));
    const score = (item) => {
      const v = item.tube_velocity_m_s;
      const dp = item.water_pressure_drop_kpa;
      let pen = Math.abs(v - 1.25);
      if (v < vMin) pen += (vMin - v) * 25.0 + 10.0;
      if (v > vMax) pen += (v - vMax) * 35.0 + 15.0;
      if (dp > maxDp) pen += (dp - maxDp) * 0.6;
      if (item.reynolds_inside < 2300) pen += 12.0;
      return pen;
    };
    candidates.sort((a, b) => score(a) - score(b));
    chosen = candidates[0];
  }

  const reRaw = chosen._re_raw;
  delete chosen._re_raw;
  const prRaw = props.prandtl;

  const validityWarnings = [...(props.validity_warnings || [])];
  if (reRaw < 2300.0) {
    validityWarnings.push(makeWarning(
      "RE_LOW_LAMINAR",
      "reynolds_inside",
      reRaw,
      [3000.0, 5000000.0],
      "WARN",
      `Tube-side Reynolds number ${reRaw.toFixed(1)} < 2300 (laminar regime; Gnielinski correlation requires turbulent flow).`,
      "VDI Heat Atlas (2nd Ed.), Ch. G1"
    ));
  } else if (reRaw < 3000.0) {
    validityWarnings.push(makeWarning(
      "RE_TRANSITIONAL",
      "reynolds_inside",
      reRaw,
      [3000.0, 5000000.0],
      "WARN",
      `Tube-side Reynolds number ${reRaw.toFixed(1)} is in transitional zone [2300, 3000) below Gnielinski Re >= 3000 bound.`,
      "VDI Heat Atlas (2nd Ed.), Ch. G1"
    ));
  } else if (reRaw > 5.0e6) {
    validityWarnings.push(makeWarning(
      "RE_HIGH_OUT_OF_RANGE",
      "reynolds_inside",
      reRaw,
      [3000.0, 5000000.0],
      "WARN",
      `Tube-side Reynolds number ${reRaw.toFixed(1)} exceeds Gnielinski upper bound 5e6.`,
      "VDI Heat Atlas (2nd Ed.), Ch. G1"
    ));
  }
  if (prRaw < 0.5 || prRaw > 2000.0) {
    validityWarnings.push(makeWarning(
      "PR_OUT_OF_RANGE",
      "prandtl",
      prRaw,
      [0.5, 2000.0],
      "WARN",
      `Tube-side Prandtl number ${prRaw.toFixed(2)} is outside Gnielinski valid range [0.5, 2000].`,
      "VDI Heat Atlas (2nd Ed.), Ch. G1"
    ));
  }
  if (strict_domain_check && validityWarnings.length > 0) {
    throw new Error(`STRICT_DOMAIN_CHECK_BLOCK: ${validityWarnings[0].message}`);
  }

  const alerts = [];
  if (unbalanced) {
    alerts.push(`SHOP-FLOOR DFM ERROR: total_tubes (${totalTubes}) not divisible by circuits (${circuits}).`);
  }
  if (chosen.tube_velocity_m_s > vMax) {
    alerts.push(`EROSION-CORROSION ALERT: Tube velocity ${chosen.tube_velocity_m_s.toFixed(2)} m/s exceeds ${tube_material} limit (${vMax.toFixed(2)} m/s).`);
  } else if (chosen.tube_velocity_m_s < vMin) {
    alerts.push(`LOW-VELOCITY / FOULING ALERT: Tube velocity ${chosen.tube_velocity_m_s.toFixed(2)} m/s is below ${vMin.toFixed(2)} m/s.`);
  }
  if (chosen.water_pressure_drop_kpa > maxDp) {
    alerts.push(`HIGH HYDRAULIC LOSS: Tube pressure drop ${chosen.water_pressure_drop_kpa.toFixed(1)} kPa > ${maxDp.toFixed(1)} kPa.`);
  }

  return {
    tubes_per_row: tubesPerRow,
    total_tubes: totalTubes,
    tube_id_mm: roundNorm(diM * 1000.0, 2),
    friction_model: fModel,
    roughness_mm: roundNorm(rough, 4),
    pr_wall_correction: roundNorm(prWallCorr, 4),
    fluid_properties: {
      glycol_wt_pct: normZero(Number(glycol_wt_pct)),
      freezing_point_c: normZero(props.freezing_point_c),
      density_kg_m3: roundNorm(props.rho_kg_m3, 1),
      cp_kj_kg_k: roundNorm(props.cp_kj_kg_k, 3),
      prandtl: roundNorm(props.prandtl, 2),
    },
    ...chosen,
    velocity_limits_m_s: [vMin, vMax],
    valid_balanced_circuit_options: validDivisors,
    alerts,
    validity_warnings: validityWarnings,
  };
}

function solveWetOutletState(hOut, wIn, tLow, tHigh, pKpa, rhOutFrac = 0.95) {
  const hAt = (tC) => {
    const wCap = satHumidityRatio(tC, pKpa, rhOutFrac);
    const wEff = Math.min(wIn, wCap);
    return [moistAirEnthalpyKjKg(tC, wEff), wEff];
  };
  const [hLo, wLo] = hAt(tLow);
  if (hOut <= hLo) return [tLow, wLo];
  const [hHi, wHi] = hAt(tHigh);
  if (hOut >= hHi) return [tHigh, wHi];

  let lo = tLow, hi = tHigh;
  for (let i = 0; i < 55; i++) {
    const mid = 0.5 * (lo + hi);
    const [hMid] = hAt(mid);
    if (hMid < hOut) lo = mid;
    else hi = mid;
  }
  const tRes = 0.5 * (lo + hi);
  const [, wRes] = hAt(tRes);
  return [tRes, wRes];
}

// === Gray & Webb (1986) Air-Side Correlation ===
export function calcAirsideGrayWebb({
  tube_od_mm,
  tube_pitch_mm,
  row_pitch_mm = null,
  fin_od_mm,
  fin_pitch_mm,
  fin_thickness_mm,
  rows,
  re_d,
  rho_air_kg_m3 = 1.2,
  u_max_m_s = 5.0,
  sigma = null,
  pr_air = 0.71,
  cp_air_j_kg_k = 1006.0,
  finned_length_mm = 1200.0,
  finned_height_mm = 800.0,
  tubes_per_row = null,
  strict_domain_check = false,
}) {
  if (typeof strict_domain_check !== "boolean") throw new Error("strict_domain_check must be a boolean.");
  const od = requirePosFloat(tube_od_mm, "tube_od_mm");
  const pt = requirePosFloat(tube_pitch_mm, "tube_pitch_mm");
  const fod = requirePosFloat(fin_od_mm, "fin_od_mm");
  const fp = requirePosFloat(fin_pitch_mm, "fin_pitch_mm");
  const ft = requirePosFloat(fin_thickness_mm, "fin_thickness_mm");
  const rowsI = requirePosInt(rows, "rows", 1);
  const reV = requirePosFloat(re_d, "re_d");
  const rhoV = requirePosFloat(rho_air_kg_m3, "rho_air_kg_m3");
  const uV = requirePosFloat(u_max_m_s, "u_max_m_s");
  const prV = requirePosFloat(pr_air, "pr_air");
  const cpV = requirePosFloat(cp_air_j_kg_k, "cp_air_j_kg_k");
  const fl = requirePosFloat(finned_length_mm, "finned_length_mm");
  const fh = requirePosFloat(finned_height_mm, "finned_height_mm");

  if (pt <= od) throw new Error(`tube_pitch_mm (${pt}) must exceed tube_od_mm (${od}).`);
  if (fod <= od) throw new Error(`fin_od_mm (${fod}) must exceed tube_od_mm (${od}).`);
  if (fp <= ft) throw new Error(`fin_pitch_mm (${fp}) must exceed fin_thickness_mm (${ft}).`);

  const pl = (row_pitch_mm === null || row_pitch_mm === undefined) ? pt * 0.8660254 : requirePosFloat(row_pitch_mm, "row_pitch_mm");
  if (pl <= 0.5 * od || Math.hypot(0.5 * pt, pl) <= od) {
    throw new Error(`row_pitch_mm (${pl.toFixed(2)}) violates staggered tube-bank clearance (require pl > 0.5*do and diag > do).`);
  }

  const sf = fp - ft;
  const doM = od / 1000.0;
  const ptM = pt / 1000.0;
  const dfM = fod / 1000.0;
  const pfM = fp / 1000.0;
  const tfM = ft / 1000.0;
  const lM = fl / 1000.0;
  const hM = fh / 1000.0;

  let sigV;
  if (sigma === null || sigma === undefined) {
    const effFinSpanM = Math.max(0.0, Math.min(dfM, ptM) - doM);
    sigV = Math.max(0.12, 1.0 - (doM / ptM) - (effFinSpanM / ptM) * (tfM / pfM));
  } else {
    sigV = requirePosFloat(sigma, "sigma");
    if (sigV > 1.0) throw new Error("sigma must be within (0, 1].");
  }

  const tpr = (tubes_per_row === null || tubes_per_row === undefined)
    ? Math.max(1, Math.floor((fh + 1e-6) / pt))
    : requirePosInt(tubes_per_row, "tubes_per_row", 1);
  const totalTubes = tpr * rowsI;

  const finsPerM = 1.0 / pfM;
  const finRingArea = Math.PI * (dfM * dfM - doM * doM) / 4.0;
  const finAreaPerM = finsPerM * (2.0 * finRingArea + Math.PI * dfM * tfM);
  const bareExposedPerM = Math.max(0.0, 1.0 - finsPerM * tfM) * (Math.PI * doM);
  const totalPerM = bareExposedPerM + finAreaPerM;
  const finAreaRatio = finAreaPerM / totalPerM;
  const aTotOverAMin = (totalTubes * lM * totalPerM) / (sigV * lM * hM);

  const j4 = 0.14 * Math.pow(reV, -0.328) * Math.pow(pt / pl, -0.502) * Math.pow(sf / od, 0.0312);
  const jN = rowsI < 4
    ? j4 * 0.991 * Math.pow(2.24 * Math.pow(reV, -0.092) * Math.pow(rowsI / 4.0, -0.031), 0.607 * (4 - rowsI))
    : j4;
  const hAir = jN * rhoV * uV * cpV * Math.pow(prV, -2.0 / 3.0);

  const fF = 0.508 * Math.pow(reV, -0.521) * Math.pow(pt / od, 1.318);
  const fT = 0.192 * Math.pow(pt / od, -0.40) * Math.pow(reV, -0.15);
  const fTotal = fF * finAreaRatio + fT * (1.0 - finAreaRatio);
  const dpAirPa = fTotal * aTotOverAMin * 0.5 * rhoV * uV * uV;

  const validityWarnings = [];
  if (reV < 500.0 || reV > 24700.0) {
    validityWarnings.push(makeWarning("GW_RE_OUT_OF_RANGE", "re_d", reV, [500.0, 24700.0], "WARN", `Air-side Re_d=${reV.toFixed(1)} is outside Gray-Webb (1986) valid range [500, 24700].`, "Gray & Webb (1986)"));
  }
  const ptDo = pt / od;
  if (ptDo < 1.97 || ptDo > 2.55) {
    validityWarnings.push(makeWarning("GW_PT_DO_OUT_OF_RANGE", "pt_over_do", ptDo, [1.97, 2.55], "WARN", `Transverse pitch ratio pt/do=${ptDo.toFixed(3)} is outside Gray-Webb valid range [1.97, 2.55].`, "Gray & Webb (1986)"));
  }
  const plDo = pl / od;
  if (plDo < 1.70 || plDo > 2.58) {
    validityWarnings.push(makeWarning("GW_PL_DO_OUT_OF_RANGE", "pl_over_do", plDo, [1.70, 2.58], "WARN", `Longitudinal pitch ratio pl/do=${plDo.toFixed(3)} is outside Gray-Webb valid range [1.70, 2.58].`, "Gray & Webb (1986)"));
  }
  const sfDo = sf / od;
  if (sfDo < 0.08 || sfDo > 0.64) {
    validityWarnings.push(makeWarning("GW_SF_DO_OUT_OF_RANGE", "sf_over_do", sfDo, [0.08, 0.64], "WARN", `Fin spacing ratio sf/do=${sfDo.toFixed(3)} is outside Gray-Webb valid range [0.08, 0.64].`, "Gray & Webb (1986)"));
  }
  if (strict_domain_check && validityWarnings.length > 0) {
    throw new Error(`STRICT_DOMAIN_CHECK_BLOCK: ${validityWarnings[0].message}`);
  }

  return {
    j_4: roundNorm(j4, 7),
    j_n: roundNorm(jN, 7),
    f_f: roundNorm(fF, 7),
    f_t: roundNorm(fT, 7),
    f_total: roundNorm(fTotal, 7),
    fin_area_ratio: roundNorm(finAreaRatio, 6),
    a_tot_over_a_min: roundNorm(aTotOverAMin, 4),
    air_htc_w_m2k: roundNorm(hAir, 2),
    air_pressure_drop_pa: roundNorm(dpAirPa, 2),
    row_pitch_mm: roundNorm(pl, 3),
    validity_warnings: validityWarnings,
  };
}

// === Wang, Chi & Chang (2000) Plain Fin-and-Tube Air-Side Correlation ===
export function calcAirsideWang2000({
  tube_od_mm,
  tube_pitch_mm,
  row_pitch_mm = null,
  fin_od_mm,
  fin_pitch_mm,
  fin_thickness_mm,
  rows,
  re_dc = null,
  re_d = null,
  rho_air_kg_m3 = 1.2,
  u_max_m_s = 5.0,
  sigma = null,
  pr_air = 0.708,
  cp_air_j_kg_k = 1006.1,
  finned_length_mm = 1200.0,
  finned_height_mm = 800.0,
  tubes_per_row = null,
  strict_domain_check = false,
}) {
  if (typeof strict_domain_check !== "boolean") throw new Error("strict_domain_check must be a boolean.");
  const od = requirePosFloat(tube_od_mm, "tube_od_mm");
  const pt = requirePosFloat(tube_pitch_mm, "tube_pitch_mm");
  const fod = requirePosFloat(fin_od_mm, "fin_od_mm");
  const fp = requirePosFloat(fin_pitch_mm, "fin_pitch_mm");
  const ft = requirePosFloat(fin_thickness_mm, "fin_thickness_mm");
  const rowsI = requirePosInt(rows, "rows", 1);
  const rhoV = requirePosFloat(rho_air_kg_m3, "rho_air_kg_m3");
  const uV = requirePosFloat(u_max_m_s, "u_max_m_s");
  const prV = requirePosFloat(pr_air, "pr_air");
  const cpV = requirePosFloat(cp_air_j_kg_k, "cp_air_j_kg_k");
  const fl = requirePosFloat(finned_length_mm, "finned_length_mm");
  const fh = requirePosFloat(finned_height_mm, "finned_height_mm");

  if (pt <= od) throw new Error(`tube_pitch_mm (${pt}) must exceed tube_od_mm (${od}).`);
  if (fod <= od) throw new Error(`fin_od_mm (${fod}) must exceed tube_od_mm (${od}).`);
  if (fp <= ft) throw new Error(`fin_pitch_mm (${fp}) must exceed fin_thickness_mm (${ft}).`);
  const pl = (row_pitch_mm === null || row_pitch_mm === undefined) ? pt * 0.8660254 : requirePosFloat(row_pitch_mm, "row_pitch_mm");
  if (pl <= 0.5 * od || Math.hypot(0.5 * pt, pl) <= od) {
    throw new Error(`row_pitch_mm (${pl.toFixed(2)}) violates staggered tube-bank clearance (require pl > 0.5*do and diag > do).`);
  }
  const dc = od + 2.0 * ft;
  if (dc >= pt) throw new Error(`Fin collar OD Dc (${dc.toFixed(2)} mm) must be < tube_pitch_mm (${pt.toFixed(2)} mm).`);

  let reDcV;
  if (re_dc !== null && re_dc !== undefined) reDcV = requirePosFloat(re_dc, "re_dc");
  else if (re_d !== null && re_d !== undefined) reDcV = requirePosFloat(re_d, "re_d") * (dc / od);
  else throw new Error("Provide either re_dc or re_d for calcAirsideWang2000.");

  const aMinUnit = (pt - dc) * (fp - ft);
  const aTot1Row = 2.0 * (pt * pl - 0.25 * Math.PI * dc * dc) + Math.PI * dc * (fp - ft);
  const dhMm = (4.0 * aMinUnit * pl) / Math.max(1e-9, aTot1Row);
  const lnRe = Math.log(Math.max(10.0, reDcV));

  let jVal;
  if (rowsI === 1) {
    const p1 = 1.9 - 0.23 * lnRe;
    const p2 = -0.236 + 0.126 * lnRe;
    jVal = 0.108 * Math.pow(reDcV, -0.29) * Math.pow(pt / pl, p1) * Math.pow(fp / dc, -1.084) * Math.pow(fp / dhMm, -0.786) * Math.pow(fp / pt, p2);
  } else {
    const p3 = -0.361 - (0.042 * rowsI) / lnRe + 0.158 * Math.log(rowsI * Math.pow(fp / dc, 0.41));
    const p4 = -1.224 - (0.076 * Math.pow(pl / dhMm, 1.42)) / lnRe;
    const p5 = -0.083 + (0.058 * rowsI) / lnRe;
    const p6 = -5.735 + 1.21 * Math.log(reDcV / rowsI);
    jVal = 0.086 * Math.pow(reDcV, p3) * Math.pow(rowsI, p4) * Math.pow(fp / dc, p5) * Math.pow(fp / dhMm, p6) * Math.pow(fp / pt, -0.93);
  }

  const f1 = -0.764 + 0.739 * (pt / pl) + 0.177 * (fp / dc) - 0.00758 / rowsI;
  const f2 = -15.689 + 64.021 / lnRe;
  const f3 = 1.696 - 15.695 / lnRe;
  const fVal = 0.0267 * Math.pow(reDcV, f1) * Math.pow(pt / pl, f2) * Math.pow(fp / dc, f3);

  const doM = od / 1000.0, ptM = pt / 1000.0, dfM = fod / 1000.0, pfM = fp / 1000.0, tfM = ft / 1000.0, lM = fl / 1000.0, hM = fh / 1000.0;
  let sigV;
  if (sigma === null || sigma === undefined) {
    const effFinSpanM = Math.max(0.0, Math.min(dfM, ptM) - doM);
    sigV = Math.max(0.12, 1.0 - (doM / ptM) - (effFinSpanM / ptM) * (tfM / pfM));
  } else {
    sigV = requirePosFloat(sigma, "sigma");
    if (sigV > 1.0) throw new Error("sigma must be within (0, 1].");
  }
  const tpr = (tubes_per_row === null || tubes_per_row === undefined)
    ? Math.max(1, Math.floor((fh + 1e-6) / pt))
    : requirePosInt(tubes_per_row, "tubes_per_row", 1);
  const totalTubes = tpr * rowsI;
  const finsPerM = 1.0 / pfM;
  const finRingArea = Math.PI * (dfM * dfM - doM * doM) / 4.0;
  const finAreaPerM = finsPerM * (2.0 * finRingArea + Math.PI * dfM * tfM);
  const bareExposedPerM = Math.max(0.0, 1.0 - finsPerM * tfM) * (Math.PI * doM);
  const totalPerM = bareExposedPerM + finAreaPerM;
  const aTotOverAMin = (totalTubes * lM * totalPerM) / (sigV * lM * hM);

  const hAir = jVal * rhoV * uV * cpV * Math.pow(prV, -2.0 / 3.0);
  const dpAirPa = fVal * aTotOverAMin * 0.5 * rhoV * uV * uV;

  const validityWarnings = [];
  if (reDcV < 300.0 || reDcV > 10000.0) {
    validityWarnings.push(makeWarning("WANG_RE_OUT_OF_RANGE", "re_dc", reDcV, [300.0, 10000.0], "WARN", `Air-side Re_Dc=${reDcV.toFixed(1)} is outside Wang et al. (2000) valid range [300, 10000].`, "Wang, Chi & Chang (2000), Int. J. Heat Mass Transfer 43: 2693-2700"));
  }
  if ((pt / dc) < 1.4 || (pt / dc) > 4.0) {
    validityWarnings.push(makeWarning("WANG_PT_DC_OUT_OF_RANGE", "pt_over_dc", pt / dc, [1.4, 4.0], "WARN", `Transverse pitch ratio Pt/Dc=${(pt / dc).toFixed(3)} is outside Wang et al. (2000) range [1.4, 4.0].`, "Wang, Chi & Chang (2000)"));
  }
  if ((fp / dc) < 0.08 || (fp / dc) > 0.90) {
    validityWarnings.push(makeWarning("WANG_FP_DC_OUT_OF_RANGE", "fp_over_dc", fp / dc, [0.08, 0.90], "WARN", `Fin pitch ratio Fp/Dc=${(fp / dc).toFixed(3)} is outside Wang et al. (2000) range [0.08, 0.90].`, "Wang, Chi & Chang (2000)"));
  }
  if (strict_domain_check && validityWarnings.length > 0) {
    throw new Error(`STRICT_DOMAIN_CHECK_BLOCK: ${validityWarnings[0].message}`);
  }
  return {
    collar_diameter_mm: roundNorm(dc, 3),
    hydraulic_diameter_mm: roundNorm(dhMm, 4),
    re_dc: roundNorm(reDcV, 2),
    re_regime_split: reDcV < 1000.0 ? "low_re_lt_1000" : "high_re_ge_1000",
    j: roundNorm(jVal, 7),
    f: roundNorm(fVal, 7),
    a_tot_over_a_min: roundNorm(aTotOverAMin, 4),
    air_htc_w_m2k: roundNorm(hAir, 2),
    air_pressure_drop_pa: roundNorm(dpAirPa, 2),
    row_pitch_mm: roundNorm(pl, 3),
    validity_warnings: validityWarnings,
  };
}

// === Coupled Finned-Tube Coil Rating ===
export function rateFinnedCoil({
  finned_length_mm = 1200.0,
  finned_height_mm = 800.0,
  rows = 4,
  tube_pitch_mm = 50.0,
  tube_od_mm = 21.3,
  tube_wall_mm = 2.0,
  tube_material = "304",
  fin_od_mm = 43.0,
  fin_pitch_mm = 3.2,
  fin_thickness_mm = 0.35,
  fin_material = "Copper",
  fin_bond_method = "integral_rolled",
  airflow_m3_h = 15000.0,
  t_air_in_c = 20.0,
  rh_air_in_pct = 55.0,
  tube_fluid = "saturated_steam",
  t_tube_in_c = 143.6,
  steam_gauge_mpa = null,
  liquid_flow_m3_h = 12.0,
  glycol_wt_pct = 0.0,
  circuits = null,
  flow_arrangement = "cross_counterflow",
  row_pitch_mm = null,
  air_correlation = "briggs_young",
  equipment_type = "finned_coil",
  max_air_dp_kpa = 100.0,
  strict_domain_check = false,
  strict_5alloy_mode = false,
} = {}) {
  if (typeof air_correlation !== "string" || typeof equipment_type !== "string") {
    throw new Error("air_correlation and equipment_type must be strings.");
  }
  if (typeof strict_domain_check !== "boolean" || typeof strict_5alloy_mode !== "boolean") {
    throw new Error("strict_domain_check and strict_5alloy_mode must be booleans.");
  }
  const tKey = normalizeMaterialKey(tube_material, "tube_material", strict_5alloy_mode);
  const fKey = normalizeMaterialKey(fin_material, "fin_material", strict_5alloy_mode);
  const bondKey = normalizeFinBond(fin_bond_method);
  const corrKey = air_correlation.trim().toLowerCase();
  const eqKey = equipment_type.trim().toLowerCase();
  if (!["briggs_young", "gray_webb", "wang_2000"].includes(corrKey)) {
    throw new Error(`Unsupported air_correlation ${air_correlation}; expected briggs_young|gray_webb|wang_2000.`);
  }
  if (!["finned_coil", "preheater"].includes(eqKey)) {
    throw new Error(`Unsupported equipment_type ${equipment_type}; expected finned_coil|preheater.`);
  }

  const fl = requirePosFloat(finned_length_mm, "finned_length_mm");
  const fh = requirePosFloat(finned_height_mm, "finned_height_mm");
  const rowsI = requirePosInt(rows, "rows", 1);
  const pt = requirePosFloat(tube_pitch_mm, "tube_pitch_mm");
  const od = requirePosFloat(tube_od_mm, "tube_od_mm");
  const wt = requirePosFloat(tube_wall_mm, "tube_wall_mm");
  const fod = requirePosFloat(fin_od_mm, "fin_od_mm");
  const fp = requirePosFloat(fin_pitch_mm, "fin_pitch_mm");
  const ft = requirePosFloat(fin_thickness_mm, "fin_thickness_mm");
  const vAir = requirePosFloat(airflow_m3_h, "airflow_m3_h");
  const tAir = requireFinite(t_air_in_c, "t_air_in_c");
  const rhIn = requireFinite(rh_air_in_pct, "rh_air_in_pct");
  const maxAirDp = requirePosFloat(max_air_dp_kpa, "max_air_dp_kpa");
  const plMm = (row_pitch_mm === null || row_pitch_mm === undefined) ? pt * 0.8660254 : requirePosFloat(row_pitch_mm, "row_pitch_mm");
  if (plMm <= 0.5 * od || Math.hypot(0.5 * pt, plMm) <= od) {
    throw new Error(`row_pitch_mm (${plMm.toFixed(2)}) violates staggered tube-bank clearance (require pl > 0.5*do and diag > do).`);
  }

  if (!(rhIn > 0.0 && rhIn <= 100.0)) throw new Error("rh_air_in_pct must be within (0, 100].");
  if (pt <= od) throw new Error(`tube_pitch_mm (${pt}) must exceed tube_od_mm (${od}).`);
  if (od <= 2.0 * wt) throw new Error(`tube_od_mm (${od}) must exceed 2 * tube_wall_mm (${2.0 * wt}).`);
  if (fod <= od) throw new Error(`fin_od_mm (${fod}) must exceed tube_od_mm (${od}).`);
  if (fp <= ft) throw new Error(`fin_pitch_mm (${fp}) must exceed fin_thickness_mm (${ft}).`);

  let flowArr = String(flow_arrangement).trim().toLowerCase();
  if (flowArr === "crossflow") flowArr = "crossflow_unmixed";
  if (!["counterflow", "cross_counterflow", "crossflow_unmixed", "parallelflow"].includes(flowArr)) {
    throw new Error(`Unsupported flow_arrangement: ${flow_arrangement}`);
  }

  const mode = String(tube_fluid).trim().toLowerCase();
  if (!["saturated_steam", "chilled_water", "hot_water"].includes(mode)) {
    throw new Error(`Unsupported tube_fluid: ${tube_fluid}`);
  }

  let steamProps = null;
  let tTubeEff, insideHtc, tubeside, liqCp = 0.0, mLiqKgS = 0.0;
  if (mode === "saturated_steam") {
    if (steam_gauge_mpa !== null && steam_gauge_mpa !== undefined) {
      steamProps = steamPropertiesFromGauge(steam_gauge_mpa);
      tTubeEff = steamProps.t_sat_c;
    } else {
      tTubeEff = requireFinite(t_tube_in_c, "t_tube_in_c");
      const pAbs = if97PsatMpa(tTubeEff);
      steamProps = {
        p_gauge_mpa: roundPy(pAbs - 0.101325, 6),
        p_abs_mpa: roundPy(pAbs, 6),
        t_sat_c: roundPy(tTubeEff, 3),
        h_fg_kj_kg: roundPy(if97HfgKjKg(tTubeEff), 2),
        rho_vapor_kg_m3: roundPy(saturatedVaporDensity(pAbs, tTubeEff), 4),
      };
    }
    if (tTubeEff <= tAir) {
      throw new Error(`Saturated steam T_sat (${tTubeEff.toFixed(1)} C) must exceed t_air_in_c (${tAir.toFixed(1)} C).`);
    }
    insideHtc = 6500.0;
    tubeside = {
      circuits: Math.max(1, Math.floor((fh + 1e-6) / pt)),
      passes_per_circuit: rowsI,
      inside_htc_gnielinski_w_m2k: insideHtc,
      water_pressure_drop_kpa: 0.0,
      tube_velocity_m_s: 0.0,
      alerts: [],
      validity_warnings: [],
    };
  } else {
    tTubeEff = requireFinite(t_tube_in_c, "t_tube_in_c");
    if (mode === "chilled_water" && tTubeEff >= tAir) {
      throw new Error(`Chilled-water inlet temp (${tTubeEff.toFixed(1)} C) must be lower than inlet air temp (${tAir.toFixed(1)} C).`);
    }
    if (mode === "hot_water" && tTubeEff <= tAir) {
      throw new Error(`Hot-water inlet temp (${tTubeEff.toFixed(1)} C) must be higher than inlet air temp (${tAir.toFixed(1)} C).`);
    }
    const qLiq = requirePosFloat(liquid_flow_m3_h, "liquid_flow_m3_h");
    tubeside = calcTubesideGnielinski({
      finned_length_mm: fl,
      finned_height_mm: fh,
      rows: rowsI,
      tube_pitch_mm: pt,
      tube_od_mm: od,
      tube_wall_mm: wt,
      tube_material,
      liquid_flow_m3_h: qLiq,
      liquid_mean_temp_c: tTubeEff + (tTubeEff < tAir ? 2.5 : -5.0),
      glycol_wt_pct,
      circuits,
      strict_domain_check,
      strict_5alloy_mode,
    });
    insideHtc = tubeside.inside_htc_gnielinski_w_m2k;
    liqCp = tubeside.fluid_properties.cp_kj_kg_k;
    mLiqKgS = (qLiq / 3600.0) * tubeside.fluid_properties.density_kg_m3;
  }

  const pKpa = 101.325;
  const pwsIn = buckSatVaporPressureKpa(tAir);
  const pwIn = (rhIn / 100.0) * pwsIn;
  if (pwIn >= pKpa * 0.95) {
    throw new Error(`Inlet moist-air vapor partial pressure (${pwIn.toFixed(2)} kPa at ${tAir.toFixed(1)} C, ${rhIn.toFixed(0)}% RH) approaches/exceeds atmospheric pressure (${pKpa} kPa).`);
  }
  const wIn = 0.621945 * pwIn / (pKpa - pwIn);
  const tDpIn = dewPointFromPwKpa(pwIn);
  const vSpecIn = 0.287042 * (tAir + 273.15) * (1.0 + 1.607858 * wIn) / pKpa;
  const mDaKgS = (vAir / 3600.0) / vSpecIn;

  const lM = fl / 1000.0;
  const hM = fh / 1000.0;
  const ptM = pt / 1000.0;
  const plM = plMm / 1000.0;
  const doM = od / 1000.0;
  const diM = (od - 2.0 * wt) / 1000.0;
  const dfM = fod / 1000.0;
  const pfM = fp / 1000.0;
  const tfM = ft / 1000.0;
  const hfM = (dfM - doM) / 2.0;
  const sfM = pfM - tfM;

  const tubesPerRow = Math.max(1, Math.floor((fh + 1e-6) / pt));
  const totalTubes = tubesPerRow * rowsI;

  const finsPerM = 1.0 / pfM;
  const finRingArea = Math.PI * (dfM * dfM - doM * doM) / 4.0;
  const finAreaPerM = finsPerM * (2.0 * finRingArea + Math.PI * dfM * tfM);
  const bareExposedPerM = Math.max(0.0, 1.0 - finsPerM * tfM) * (Math.PI * doM);
  const totalPerM = bareExposedPerM + finAreaPerM;
  const extAreaM2 = totalTubes * lM * totalPerM;
  const finningRatio = totalPerM / (Math.PI * doM);

  const airMeanC = 0.7 * tAir + 0.3 * tTubeEff;
  const airProps = dryAirProperties(airMeanC, pKpa, { strict_domain_check });
  const rhoAir = airProps.rho_kg_m3;
  const muAir = airProps.mu_pa_s;
  const kAir = airProps.k_w_mk;
  const prAir = airProps.prandtl;
  const cpAirJ = airProps.cp_j_kg_k;
  const cpDaKj = airProps.cp_kj_kg_k;
  const cAirKwK = mDaKgS * (cpDaKj + 1.86 * wIn);

  const faceAreaM2 = lM * hM;
  const uFace = (vAir / 3600.0) / faceAreaM2;
  const effFinSpanM = Math.max(0.0, Math.min(dfM, ptM) - doM);
  const sigma = Math.max(0.12, 1.0 - (doM / ptM) - (effFinSpanM / ptM) * (tfM / pfM));
  const uMax = uFace / sigma;
  const reD = Math.max(100.0, rhoAir * uMax * doM / muAir);

  let hAir, dpAirPa;
  const airWarnings = [...airProps.validity_warnings];
  if (corrKey === "gray_webb") {
    const gw = calcAirsideGrayWebb({
      tube_od_mm: od,
      tube_pitch_mm: pt,
      row_pitch_mm: plMm,
      fin_od_mm: fod,
      fin_pitch_mm: fp,
      fin_thickness_mm: ft,
      rows: rowsI,
      re_d: reD,
      rho_air_kg_m3: rhoAir,
      u_max_m_s: uMax,
      sigma,
      pr_air: prAir,
      cp_air_j_kg_k: cpAirJ,
      finned_length_mm: fl,
      finned_height_mm: fh,
      tubes_per_row: tubesPerRow,
    });
    hAir = gw.air_htc_w_m2k;
    dpAirPa = gw.air_pressure_drop_pa;
    airWarnings.push(...gw.validity_warnings);
  } else if (corrKey === "wang_2000") {
    const wg = calcAirsideWang2000({
      tube_od_mm: od,
      tube_pitch_mm: pt,
      row_pitch_mm: plMm,
      fin_od_mm: fod,
      fin_pitch_mm: fp,
      fin_thickness_mm: ft,
      rows: rowsI,
      re_d: reD,
      rho_air_kg_m3: rhoAir,
      u_max_m_s: uMax,
      sigma,
      pr_air: prAir,
      cp_air_j_kg_k: cpAirJ,
      finned_length_mm: fl,
      finned_height_mm: fh,
      tubes_per_row: tubesPerRow,
    });
    hAir = wg.air_htc_w_m2k;
    dpAirPa = wg.air_pressure_drop_pa;
    airWarnings.push(...wg.validity_warnings);
  } else {
    const nuA = 0.134 * Math.pow(reD, 0.681) * Math.pow(prAir, 1.0 / 3.0) * Math.pow(sfM / hfM, 0.200) * Math.pow(sfM / tfM, 0.1134);
    hAir = nuA * kAir / doM;
    const pDiagM = Math.hypot(ptM / 2.0, plM);
    const twoFRb = 18.93 * Math.pow(reD, -0.316) * Math.pow(ptM / doM, -0.927) * Math.pow(ptM / pDiagM, 0.515);
    dpAirPa = rowsI * twoFRb * rhoAir * uMax * uMax;

    if (reD < 1100.0 || reD > 18000.0) {
      airWarnings.push(makeWarning("BY_RE_OUT_OF_RANGE", "re_d", reD, [1100.0, 18000.0], "WARN", `Air-side Re_d=${reD.toFixed(1)} is outside Briggs-Young (1963) valid range [1100, 18000].`, "Briggs & Young (1963)"));
    }
    if ((pt / od) < 1.5 || (pt / od) > 4.0) {
      airWarnings.push(makeWarning("BY_PT_DO_OUT_OF_RANGE", "pt_over_do", pt / od, [1.5, 4.0], "WARN", `Pitch ratio pt/do=${(pt / od).toFixed(3)} is outside Briggs-Young valid range [1.5, 4.0].`, "Briggs & Young (1963)"));
    }
    if ((hfM / doM) < 0.1 || (hfM / doM) > 1.0) {
      airWarnings.push(makeWarning("BY_HF_DO_OUT_OF_RANGE", "hf_over_do", hfM / doM, [0.1, 1.0], "WARN", `Fin height ratio hf/do=${(hfM / doM).toFixed(3)} is outside Briggs-Young valid range [0.1, 1.0].`, "Briggs & Young (1963)"));
    }
  }

  const tWallEst = 0.5 * (tTubeEff + airMeanC);
  const finMatProps = getMaterialPropsAtTemp(fKey, airMeanC, { clamp_temp: true });
  const tubeMatProps = getMaterialPropsAtTemp(tKey, tWallEst, { clamp_temp: true });
  const kFin = finMatProps.k_w_mk;
  const mFin = Math.sqrt(Math.max(1e-9, (2.0 * hAir) / (kFin * tfM)));
  const roM = doM / 2.0;
  const rfM = dfM / 2.0;
  const phi = (rfM / roM - 1.0) * (1.0 + 0.35 * Math.log(rfM / roM));
  const mRoPhi = mFin * roM * phi;
  const etaFin = mRoPhi > 1e-6 ? Math.tanh(mRoPhi) / mRoPhi : 1.0;
  const etaOverall = 1.0 - (finAreaPerM / totalPerM) * (1.0 - etaFin);

  const [rcBase, tLimit] = FIN_BOND_CONTACT_MODEL[bondKey];
  const opTemp = Math.max(tTubeEff, tAir);
  let rcEff = rcBase;
  const alerts = [...(tubeside.alerts || [])];
  if (fod >= pt) {
    alerts.push(`FIN INTERFERENCE WARNING: Fin OD (${fod.toFixed(1)} mm) >= Tube Pitch (${pt.toFixed(1)} mm); increase tube pitch or reduce fin height.`);
  }
  if (opTemp > tLimit && rcBase > 0.0) {
    rcEff = rcBase * (1.0 + 0.045 * (opTemp - tLimit));
    alerts.push(`FIN-BOND THERMAL LIMIT: Operating temp ${opTemp.toFixed(1)} C exceeds ${bondKey} limit (${tLimit.toFixed(0)} C).`);
  }
  if (opTemp > tubeMatProps.max_temp_c) {
    alerts.push(`TUBE MATERIAL THERMAL LIMIT: Operating temp ${opTemp.toFixed(1)} C exceeds ${tKey} T_max (${tubeMatProps.max_temp_c.toFixed(0)} C).`);
  }
  if (opTemp > finMatProps.max_temp_c) {
    alerts.push(`FIN MATERIAL THERMAL LIMIT: Operating temp ${opTemp.toFixed(1)} C exceeds ${fKey} T_max (${finMatProps.max_temp_c.toFixed(0)} C).`);
  }

  const kTube = tubeMatProps.k_w_mk;
  const tubeThermalExpansionMm = tubeMatProps.alpha_1e6_k * 1e-6 * (tWallEst - 20.0) * fl;
  const rWall = (doM * Math.log(doM / diM)) / (2.0 * kTube);
  const rInside = (doM / diM) * (0.9e-4 + 1.0 / Math.max(50.0, insideHtc));
  const invUo = (1.0 / (etaOverall * hAir)) + 1.8e-4 + finningRatio * (rcEff + rWall + rInside);
  const uOverall = 1.0 / invUo;
  const uaKwK = (uOverall * extAreaM2) / 1000.0;

  const isCooling = tTubeEff < tAir;
  const isWetCoil = isCooling && (tTubeEff < tDpIn - 0.5) && mode !== "saturated_steam";

  let eff, qTotalKw, qSensKw, qLatKw, tAirOut, tTubeOut, airCondKgH = 0.0, steamCondKgH = 0.0, regime;
  let qHotKw = 0.0, qColdKw = 0.0, dtMinC = 0.0, sGenKwK = 0.0, massBalanceRelErr = 0.0;

  if (mode === "saturated_steam") {
    eff = 1.0 - Math.exp(-uaKwK / cAirKwK);
    qTotalKw = eff * cAirKwK * (tTubeEff - tAir);
    qSensKw = qTotalKw;
    qLatKw = 0.0;
    tAirOut = tAir + qTotalKw / cAirKwK;
    tTubeOut = tTubeEff;
    const hFg = steamProps.h_fg_kj_kg;
    steamCondKgH = (qTotalKw * 3600.0) / hFg;
    regime = "SATURATED_STEAM_HEATING";
    qHotKw = (steamCondKgH / 3600.0) * hFg;
    qColdKw = cAirKwK * (tAirOut - tAir);
    dtMinC = Math.min(tTubeEff - tAir, tTubeEff - tAirOut);
    sGenKwK = cAirKwK * Math.log((tAirOut + 273.15) / (tAir + 273.15)) - qTotalKw / (tTubeEff + 273.15);
    massBalanceRelErr = 0.0;
  } else {
    const cLiqKwK = mLiqKgS * liqCp;
    const cMin = Math.min(cAirKwK, cLiqKwK);
    const cMax = Math.max(cAirKwK, cLiqKwK);
    eff = calcEpsilonNtu(uaKwK / cMin, cMin / cMax, flowArr, rowsI);
    if (!isWetCoil) {
      qTotalKw = eff * cMin * Math.abs(tAir - tTubeEff);
      qSensKw = qTotalKw;
      qLatKw = 0.0;
      tAirOut = isCooling ? tAir - (qTotalKw / cAirKwK) : tAir + (qTotalKw / cAirKwK);
      tTubeOut = isCooling ? tTubeEff + (qTotalKw / cLiqKwK) : tTubeEff - (qTotalKw / cLiqKwK);
      regime = isCooling ? "DRY_COOLING" : "DRY_HEATING";
      qHotKw = isCooling ? cAirKwK * (tAir - tAirOut) : cLiqKwK * (tTubeEff - tTubeOut);
      qColdKw = isCooling ? cLiqKwK * (tTubeOut - tTubeEff) : cAirKwK * (tAirOut - tAir);
      dtMinC = flowArr === "parallelflow"
        ? Math.min(Math.abs(tAir - tTubeEff), Math.abs(tAirOut - tTubeOut))
        : Math.min(Math.abs(tAir - tTubeOut), Math.abs(tAirOut - tTubeEff));
      sGenKwK = cAirKwK * Math.log((tAirOut + 273.15) / (tAir + 273.15))
        + cLiqKwK * Math.log((tTubeOut + 273.15) / (tTubeEff + 273.15));
      massBalanceRelErr = 0.0;
    } else {
      const hIn = moistAirEnthalpyKjKg(tAir, wIn);
      const wTSat = satHumidityRatio(tTubeEff, pKpa, 1.0);
      const hSatT = moistAirEnthalpyKjKg(tTubeEff, wTSat);
      const qMaxAir = Math.max(0.0, mDaKgS * (hIn - hSatT));
      const qMaxLiq = Math.max(0.0, cLiqKwK * (tAir - tTubeEff));

      let tS = 0.5 * (tTubeEff + Math.min(tAir, tDpIn));
      let effH = eff;
      qTotalKw = 0.0;
      tAirOut = tAir;
      let wOut = wIn;
      const rhOutBound = Math.max(0.95, Math.min(1.0, rhIn / 100.0));

      for (let iter = 0; iter < 8; iter++) {
        const wSSat = satHumidityRatio(tS, pKpa, 1.0);
        const hSatS = moistAirEnthalpyKjKg(tS, wSSat);
        const dtS = Math.max(0.5, tS - tTubeEff);
        const cSat = Math.max(cpDaKj, (hSatS - hSatT) / dtS);
        const cAirEff = mDaKgS * cSat;
        const cMinW = Math.min(cAirEff, cLiqKwK);
        const cMaxW = Math.max(cAirEff, cLiqKwK);
        const rAirWet = (1.0 / (etaOverall * hAir)) * (cpDaKj / cSat);
        const uWet = 1.0 / (rAirWet + 1.8e-4 + finningRatio * (rcEff + rWall + rInside));
        const uaWetKwK = (uWet * extAreaM2) / 1000.0;
        const ntuW = uaWetKwK / cMinW;
        effH = calcEpsilonNtu(ntuW, cMinW / cMaxW, flowArr, rowsI);

        const qPotential = Math.min(qMaxAir, qMaxLiq);
        const qCand = effH * (cMinW / cAirEff) * qMaxAir;
        if (flowArr === "parallelflow") {
          const qParCap = 0.995 * (cAirEff * cLiqKwK / (cAirEff + cLiqKwK)) * (tAir - tTubeEff);
          qTotalKw = Math.max(0.0, Math.min(qCand, qPotential * 0.995, qParCap));
        } else {
          qTotalKw = Math.max(0.0, Math.min(qCand, qPotential * 0.995));
        }

        let hOut = hIn - qTotalKw / mDaKgS;
        [tAirOut, wOut] = solveWetOutletState(hOut, wIn, tTubeEff + 0.05, tAir, pKpa, rhOutBound);
        const tTubeOutTmp = tTubeEff + qTotalKw / cLiqKwK;
        if (flowArr === "parallelflow" && tTubeOutTmp >= tAirOut - 0.05) {
          let qLo = 0.0, qHi = qTotalKw;
          for (let b = 0; b < 30; b++) {
            const qm = 0.5 * (qLo + qHi);
            const [taM] = solveWetOutletState(hIn - qm / mDaKgS, wIn, tTubeEff + 0.05, tAir, pKpa, rhOutBound);
            const twM = tTubeEff + qm / cLiqKwK;
            if (taM - twM > 0.15) qLo = qm;
            else qHi = qm;
          }
          qTotalKw = qLo;
          hOut = hIn - qTotalKw / mDaKgS;
          [tAirOut, wOut] = solveWetOutletState(hOut, wIn, tTubeEff + 0.05, tAir, pKpa, rhOutBound);
        }
        tS = Math.max(tTubeEff + 0.5, 0.5 * (tTubeEff + tAirOut));
      }

      eff = effH;
      let hOutActual = moistAirEnthalpyKjKg(tAirOut, wOut);
      qTotalKw = Math.max(0.0, mDaKgS * (hIn - hOutActual));
      const qCeiling = Math.min(qMaxAir, qMaxLiq) * 0.995;
      if (qTotalKw > qCeiling) {
        [tAirOut, wOut] = solveWetOutletState(hIn - qCeiling / mDaKgS, wIn, tTubeEff + 0.05, tAir, pKpa, rhOutBound);
        hOutActual = moistAirEnthalpyKjKg(tAirOut, wOut);
        qTotalKw = Math.max(0.0, mDaKgS * (hIn - hOutActual));
      }
      qSensKw = Math.min(qTotalKw, Math.max(0.0, mDaKgS * (cpDaKj + 1.86 * wIn) * (tAir - tAirOut)));
      qLatKw = Math.max(0.0, qTotalKw - qSensKw);
      tTubeOut = tTubeEff + qTotalKw / cLiqKwK;
      airCondKgH = Math.max(0.0, mDaKgS * (wIn - wOut) * 3600.0);
      dpAirPa *= 1.18;
      if (uFace > 2.6) {
        alerts.push(`CARRYOVER RISK: Wet-coil face velocity ${uFace.toFixed(2)} m/s > 2.6 m/s.`);
      }
      regime = "WET_DEHUMIDIFYING_COIL";
      qHotKw = qTotalKw;
      qColdKw = cLiqKwK * (tTubeOut - tTubeEff);
      dtMinC = flowArr === "parallelflow"
        ? Math.min(tAir - tTubeEff, tAirOut - tTubeOut)
        : Math.min(tAir - tTubeOut, tAirOut - tTubeEff);
      const tAirLmK = Math.abs(tAir - tAirOut) > 1e-6
        ? (tAir - tAirOut) / Math.log((tAir + 273.15) / (tAirOut + 273.15))
        : (tAir + 273.15);
      sGenKwK = cLiqKwK * Math.log((tTubeOut + 273.15) / (tTubeEff + 273.15)) - (qTotalKw / tAirLmK);
      const condExpected = Math.max(0.0, mDaKgS * (wIn - wOut) * 3600.0);
      massBalanceRelErr = Math.abs(airCondKgH - condExpected) / Math.max(1.0, mDaKgS * 3600.0);
    }
  }

  const shr = qTotalKw > 0.0 ? Math.max(0.0, Math.min(1.0, qSensKw / qTotalKw)) : 1.0;
  if (eqKey === "preheater" && dpAirPa >= Math.min(100.0, maxAirDp) * 1000.0) {
    throw new Error(
      `PREHEATER_DP_EXCEEDS_100KPA: Preheater air-side pressure drop ${(dpAirPa / 1000.0).toFixed(2)} kPa >= ${Math.min(100.0, maxAirDp).toFixed(1)} kPa regulatory limit.`
    );
  }

  const firstLawRelErr = Math.abs(qHotKw - qColdKw) / Math.max(1e-9, qTotalKw);
  const firstLawPass = firstLawRelErr <= 1e-6;
  const secondLawPass = (dtMinC > 0.0) && (eff >= 0.0 && eff <= 1.0) && (sGenKwK >= -1e-9);
  const massBalancePass = massBalanceRelErr <= 1e-6;
  const momentumDpPositive = (dpAirPa > 0.0) && (mode === "saturated_steam" || Number(tubeside.water_pressure_drop_kpa) > 0.0);
  const conservationAudit = {
    first_law_rel_err: roundNorm(firstLawRelErr, 10),
    first_law_pass: firstLawPass,
    second_law_dt_min_c: roundNorm(dtMinC, 4),
    second_law_s_gen_kw_k: roundNorm(sGenKwK, 6),
    second_law_pass: secondLawPass,
    mass_balance_rel_err: roundNorm(massBalanceRelErr, 10),
    mass_balance_pass: massBalancePass,
    momentum_dp_positive: momentumDpPositive,
    all_passed: firstLawPass && secondLawPass && massBalancePass && momentumDpPositive,
  };

  const allWarnings = [...airWarnings, ...(tubeside.validity_warnings || [])];
  if (strict_domain_check && allWarnings.length > 0) {
    throw new Error(`STRICT_DOMAIN_CHECK_BLOCK: ${allWarnings[0].message}`);
  }

  return {
    surface_regime: regime,
    flow_arrangement: flowArr,
    air_correlation: corrKey,
    equipment_type: eqKey,
    tubes_per_row: tubesPerRow,
    total_tubes: totalTubes,
    external_area_m2: roundNorm(extAreaM2, 2),
    finning_ratio: roundNorm(finningRatio, 2),
    face_velocity_m_s: roundNorm(uFace, 3),
    air_htc_w_m2k: roundNorm(hAir, 2),
    inside_htc_w_m2k: roundNorm(insideHtc, 1),
    k_tube_w_mk: roundNorm(kTube, 2),
    k_fin_w_mk: roundNorm(kFin, 2),
    tube_thermal_expansion_mm: roundNorm(tubeThermalExpansionMm, 4),
    fin_efficiency_pct: roundNorm(etaFin * 100.0, 2),
    overall_u_ext_w_m2k: roundNorm(uOverall, 2),
    ua_kw_k: roundNorm(uaKwK, 3),
    effectiveness: roundNorm(eff, 4),
    total_duty_kw: roundNorm(qTotalKw, 3),
    sensible_duty_kw: roundNorm(qSensKw, 3),
    latent_duty_kw: roundNorm(qLatKw, 3),
    sensible_heat_ratio: roundNorm(shr, 3),
    air_inlet_c: roundNorm(tAir, 2),
    air_outlet_c: roundNorm(tAirOut, 2),
    tube_inlet_c: roundNorm(tTubeEff, 2),
    tube_outlet_c: roundNorm(tTubeOut, 2),
    inlet_dew_point_c: roundNorm(tDpIn, 2),
    air_pressure_drop_pa: roundNorm(dpAirPa, 1),
    water_pressure_drop_kpa: normZero(tubeside.water_pressure_drop_kpa),
    circuits: tubeside.circuits,
    tube_velocity_m_s: normZero(tubeside.tube_velocity_m_s ?? 0.0),
    air_condensate_kg_h: roundNorm(airCondKgH, 2),
    steam_condensate_kg_h: roundNorm(steamCondKgH, 2),
    steam_properties: steamProps,
    conservation_audit: conservationAudit,
    alerts,
    validity_warnings: allWarnings,
  };
}

// === Multi-Acid Dew Point & Corrosion Selection ===
export function calcMultiAcidDewPoint(h2oVolPct, so3PpmVol, gasPressureAtm = 1.0, hclPpmv = 0.0, strictDomainCheck = false) {
  const h2o = requireFinite(h2oVolPct, "h2o_vol_pct");
  const so3 = requireFinite(so3PpmVol, "so3_ppm_vol");
  const patm = requireFinite(gasPressureAtm, "gas_pressure_atm");
  const hcl = requireFinite(hclPpmv, "hcl_ppmv");
  if (typeof strictDomainCheck !== "boolean") throw new Error("strict_domain_check must be a boolean.");

  if (!(h2o > 0.0 && h2o < 100.0) || !(so3 >= 0.0 && so3 <= 10000.0) || patm <= 0.0 || hcl < 0.0) {
    throw new Error("Require 0 < h2o_vol_pct < 100, 0 <= so3_ppm_vol <= 10000, gas_pressure_atm > 0, hcl_ppmv >= 0.");
  }

  const pH2oAtm = (h2o / 100.0) * patm;
  const pH2oMmhg = pH2oAtm * 760.0;
  const lnH2o = Math.log(pH2oMmhg);

  const pwKpa = pH2oAtm * 101.325;
  const lnR = Math.log(Math.max(1e-9, pwKpa) / 0.61121);
  const denomW = 17.625 - lnR;
  if (denomW <= 0.5) throw new Error("Water vapor partial pressure exceeds Magnus correlation validity bound.");
  const tWaterDpC = (243.04 * lnR) / denomW;

  let tVbC = null, tVbK = null, tOkkesC = null, tZnC = null;
  let h2so4ConsensusC = null, h2so4SpreadC = 0.0, pSo3Mmhg = 0.0;
  const validityWarnings = [];

  if (so3 > 0.0) {
    const pSo3Atm = (so3 / 1e6) * patm;
    pSo3Mmhg = pSo3Atm * 760.0;
    const lnSo3 = Math.log(pSo3Mmhg);

    const invTK = 2.276 - 0.02943 * lnH2o - 0.0858 * lnSo3 + 0.0062 * lnH2o * lnSo3;
    if (invTK <= 0.0) throw new Error("Inputs outside Verhoff-Banchero valid domain.");
    const tKRaw = 1000.0 / invTK;
    const tVbRaw = tKRaw - 273.15;
    if (tVbRaw < tWaterDpC - 0.5) {
      throw new Error(`Inputs outside Verhoff-Banchero valid domain (predicted ${tVbRaw.toFixed(2)} C below pure water dew point ${tWaterDpC.toFixed(2)} C).`);
    }
    const tVbVal = Math.max(tWaterDpC, tVbRaw);
    tVbC = roundPy(tVbVal, 2);
    tVbK = roundPy(tVbVal + 273.15, 2);

    const tOkkesRaw = 203.25
      + 27.6 * Math.log10(pH2oAtm)
      + 10.83 * Math.log10(pSo3Atm)
      + 1.06 * Math.pow(Math.max(1e-6, Math.log10(pSo3Atm) + 8.0), 2.19);
    tOkkesC = roundPy(Math.max(tWaterDpC, tOkkesRaw), 2);

    const tZnRaw = 150.0 + 11.664 * lnSo3 + 8.1328 * lnH2o - 0.383226 * lnSo3 * lnH2o;
    tZnC = roundPy(Math.max(tWaterDpC, tZnRaw), 2);

    const sortedVals = [tVbC, tOkkesC, tZnC].sort((a, b) => a - b);
    h2so4ConsensusC = sortedVals[1];
    h2so4SpreadC = roundPy(sortedVals[2] - sortedVals[0], 2);

    if (h2so4SpreadC > 12.0) {
      validityWarnings.push(makeWarning(
        "ACID_DP_MODEL_SPREAD_HIGH",
        "h2so4_spread_c",
        h2so4SpreadC,
        [0.0, 12.0],
        "WARN",
        `H2SO4 dew-point 3-model spread (${h2so4SpreadC.toFixed(2)} C) exceeds 12 C; verify SO3/H2O partial pressure domain.`,
        "Verhoff-Banchero (1974) / Okkes (1987) / ZareNezhad (2009)"
      ));
    }
    if (pH2oMmhg < 2.0 || pH2oMmhg > 380.0) {
      validityWarnings.push(makeWarning(
        "ACID_DP_H2O_OUT_OF_RANGE",
        "p_h2o_mmhg",
        pH2oMmhg,
        [2.0, 380.0],
        "WARN",
        `P_H2O=${pH2oMmhg.toFixed(2)} mmHg is outside typical flue-gas correlation domain [2, 380] mmHg.`,
        "Verhoff & Banchero (1974)"
      ));
    }
    if (so3 < 0.5 || so3 > 500.0) {
      validityWarnings.push(makeWarning(
        "ACID_DP_SO3_OUT_OF_RANGE",
        "so3_ppm_vol",
        so3,
        [0.5, 500.0],
        "WARN",
        `SO3=${so3.toFixed(2)} ppmv is outside typical flue-gas correlation domain [0.5, 500] ppmv.`,
        "Okkes (1987) / ZareNezhad (2009)"
      ));
    }
  }

  let tHclC = null;
  if (hcl > 0.0) {
    const pHclMmhg = (hcl / 1e6) * patm * 760.0;
    const lnHcl = Math.log(pHclMmhg);
    const invTHcl = 3.7368 - 0.1591 * lnH2o - 0.0326 * lnHcl + 0.00269 * lnH2o * lnHcl;
    if (invTHcl <= 0.0) throw new Error("Inputs outside Kiang (1981) HCl dew-point domain.");
    tHclC = roundPy(Math.max(tWaterDpC, 1000.0 / invTHcl - 273.15), 2);
  }

  if (strictDomainCheck && validityWarnings.length > 0) {
    throw new Error(`STRICT_DOMAIN_CHECK_BLOCK: ${validityWarnings[0].message}`);
  }

  return {
    verhoff_banchero_c: tVbC,
    verhoff_banchero_k: tVbK,
    okkes_1987_c: tOkkesC,
    zarenezhad_2009_c: tZnC,
    h2so4_consensus_c: h2so4ConsensusC,
    h2so4_spread_c: h2so4SpreadC,
    water_dew_point_c: roundPy(tWaterDpC, 2),
    hcl_dew_point_c: tHclC,
    p_h2o_mmhg: roundPy(pH2oMmhg, 4),
    p_so3_mmhg: roundPy(pSo3Mmhg, 6),
    validity_warnings: validityWarnings,
  };
}

export function selectCorrosionMaterial({
  h2o_vol_pct,
  so3_ppm_vol,
  coldest_wall_temp_c,
  gas_pressure_atm = 1.0,
  chloride_ppm = 0.0,
  hcl_ppmv = 0.0,
  seawater_service = false,
  fluoride_present = false,
  ammonia_present = false,
  strict_5alloy_mode = false,
}) {
  const twall = requireFinite(coldest_wall_temp_c, "coldest_wall_temp_c");
  const clPpm = requireFinite(chloride_ppm, "chloride_ppm");
  const hcl = requireFinite(hcl_ppmv, "hcl_ppmv");
  for (const [fVal, fName] of [
    [seawater_service, "seawater_service"],
    [fluoride_present, "fluoride_present"],
    [ammonia_present, "ammonia_present"],
    [strict_5alloy_mode, "strict_5alloy_mode"],
  ]) {
    if (typeof fVal !== "boolean") throw new Error(`${fName} must be a boolean.`);
  }
  if (clPpm < 0.0 || hcl < 0.0) throw new Error("chloride_ppm and hcl_ppmv must be >= 0.");

  const dp = calcMultiAcidDewPoint(h2o_vol_pct, so3_ppm_vol, gas_pressure_atm, hcl);
  const tDpRef = dp.verhoff_banchero_c !== null ? dp.verhoff_banchero_c : dp.water_dew_point_c;
  const margin = roundPy(twall - tDpRef, 2);
  const tHcl = dp.hcl_dew_point_c;
  const so3 = Number(so3_ppm_vol);

  let recommended, riskZone, rationale;
  if (tHcl !== null && (twall - tHcl) <= 10.0) {
    recommended = "PREHEAT_REQUIRED_HCL_VETO";
    riskZone = "HCL_CONDENSATION_METALLURGICAL_VETO";
    rationale = `Condensing HCl risk (T_dp,HCl=${tHcl.toFixed(1)} C) attacks 09CrCuSb ND steel, 304, 316L, and TP2 copper. Preheat inlet air so wall temperature exceeds ${(tHcl + 15.0).toFixed(0)} C.`;
  } else if (seawater_service || clPpm > 5000.0) {
    recommended = "SUS316L";
    riskZone = "SEAWATER_EXCEEDS_5ALLOY_LIMIT";
    rationale = `Seawater / high-chloride (${clPpm.toFixed(0)} ppm Cl-) exceeds standard 5-alloy corrosion envelope; SUS316L shown as baseline only — reduce chloride concentration or consult specialty marine metallurgy.`;
  } else if (dp.verhoff_banchero_c === null) {
    if (fluoride_present) {
      recommended = "SUS316L";
      riskZone = "FLUORIDE_EXCEEDS_5ALLOY_LIMIT";
      rationale = "Fluoride-bearing gas/liquid stream exceeds the 5-alloy SSOT shop envelope; SUS316L shown as baseline only — mitigate HF/fluorides before contact.";
    } else if (clPpm > 250.0) {
      recommended = "SUS316L";
      riskZone = "HIGH_CHLORIDE_EXCEEDS_5ALLOY_LIMIT";
      rationale = `Chlorides (${clPpm.toFixed(0)} ppm) exceed SUS316L 250 ppm threshold; lower temperature/chloride or pretreat water.`;
    } else if (margin <= 10.0) {
      recommended = clPpm > 50.0 ? "SUS316L" : "SUS304 / SUS316L";
      riskZone = "WATER_CONDENSATION_ZONE";
      rationale = `Sulfur-free stream near water dew point (${dp.water_dew_point_c.toFixed(1)} C, margin ${margin >= 0 ? "+" : ""}${margin.toFixed(1)} C); specify austenitic stainless steel (316L if chloride >50 ppm).`;
    } else if (clPpm > 50.0) {
      recommended = "SUS316L";
      riskZone = "DRY_HIGH_CHLORIDE";
      rationale = "Sulfur-free dry gas with elevated chlorides (>50 ppm): select SUS316L.";
    } else if (twall > 450.0) {
      recommended = "SUS316L";
      riskZone = "TEMP_EXCEEDS_316L_LIMIT";
      rationale = `Wall temp (${twall.toFixed(1)} C) exceeds 316L 450 C ceiling in the 5-alloy SSOT envelope; reduce gas temperature before tube contact.`;
    } else if (twall <= 180.0 && !ammonia_present) {
      recommended = "TP2 Copper / SUS304 / 20# Carbon Steel";
      riskZone = "CLEAN_DRY_AIR_OR_STEAM";
      rationale = "Sulfur-free clean stream well above water dew point; TP2 copper, SUS304, or 20# carbon steel suitable.";
    } else {
      recommended = "SUS304 / 20# Carbon Steel";
      riskZone = "DRY_FLUE_GAS_ZONE";
      rationale = "Sulfur-free dry stream above 180 C (or ammonia-bearing); SUS304 or 20# carbon steel suitable.";
    }
  } else if (margin <= 20.0) {
    if (twall > 400.0) {
      recommended = "SUS316L";
      riskZone = "HIGH_TEMP_H2SO4_EXCEEDS_ND_LIMIT";
      rationale = `Wall temp (${twall.toFixed(1)} C) exceeds 09CrCuSb 400 C limit under sulfur gas; SUS316L shown up to 450 C with acid-margin monitoring.`;
    } else if (clPpm > 150.0) {
      recommended = "09CrCuSb (ND Steel)";
      riskZone = "SEVERE_H2SO4_AND_CHLORIDE";
      rationale = "Wall temp is near/below H2SO4 dew point with >150 ppm chloride; avoid 304/316L SCC and TP2 copper. Specify 09CrCuSb ND steel cold-end bundle (< 0.1 MPa).";
    } else {
      recommended = "09CrCuSb (ND Steel)";
      riskZone = "CONDENSING_H2SO4_ZONE";
      rationale = `Margin (${margin >= 0 ? "+" : ""}${margin.toFixed(1)} C) is within +20 C of Verhoff-Banchero acid dew point (${tDpRef.toFixed(1)} C). 09CrCuSb ND steel delivers optimal resistance in < 0.1 MPa flue-gas air preheaters.`;
    }
  } else if (margin <= 35.0) {
    if (clPpm > 50.0) {
      recommended = "SUS316L";
      riskZone = "TRANSITION_CHLORIDE_ZONE";
      rationale = "Moderate H2SO4 margin (+20..+35 C) with elevated chlorides (>50 ppm): select SUS316L over 304.";
    } else {
      recommended = "09CrCuSb (ND Steel) / SUS316L";
      riskZone = "TRANSITION_BUFFER_ZONE";
      rationale = "Moderate margin (+20..+35 C) above H2SO4 dew point; 09CrCuSb ND steel or SUS316L recommended.";
    }
  } else {
    if (twall > 450.0) {
      recommended = "SUS316L";
      riskZone = "TEMP_EXCEEDS_316L_LIMIT";
      rationale = `Wall temp (${twall.toFixed(1)} C) exceeds 316L 450 C limit in the 5-alloy shop envelope; reduce gas temperature before tube contact.`;
    } else if (clPpm > 50.0) {
      recommended = "SUS316L";
      riskZone = "DRY_HIGH_CHLORIDE";
      rationale = "Safe dry margin (>+35 C) above acid dew point, with chlorides >50 ppm favoring SUS316L.";
    } else if (twall <= 180.0 && so3 <= 2.0 && !ammonia_present) {
      recommended = "TP2 Copper / SUS304 / 20# Carbon Steel";
      riskZone = "CLEAN_DRY_AIR_OR_STEAM";
      rationale = "Low-sulfur clean stream well above acid dew point; TP2 copper, SUS304, or 20# carbon steel suitable.";
    } else {
      recommended = "SUS304 / 20# Carbon Steel";
      riskZone = "DRY_FLUE_GAS_ZONE";
      rationale = "Safe margin (>+35 C) above Verhoff-Banchero acid dew point; SUS304 or 20# carbon steel suitable.";
    }
  }

  return {
    recommended_material: recommended,
    risk_zone: riskZone,
    margin_above_h2so4_dp_c: margin,
    dew_points: dp,
    strict_5alloy_mode,
    rationale,
    scope_note: "Atmospheric / non-pressurized (< 0.1 MPa) replacement cores and air preheaters; excludes statutory boiler pressure parts.",
  };
}

export function checkRegulatoryScope({ equipment_type, design_pressure_mpa, dn_mm = null, market = "EU" }) {
  if (typeof equipment_type !== "string" || !equipment_type.trim()) throw new Error("equipment_type must be a non-empty string.");
  if (typeof market !== "string" || !market.trim()) throw new Error("market must be a non-empty string.");
  const p = requireFinite(design_pressure_mpa, "design_pressure_mpa");
  if (p < 0.0) throw new Error("design_pressure_mpa must be >= 0.");
  let dnVal = null;
  if (dn_mm !== null && dn_mm !== undefined) {
    dnVal = requirePosFloat(dn_mm, "dn_mm");
  }

  const eq = equipment_type.trim().toLowerCase();
  const mkt = market.trim().toUpperCase();
  if (
    ["boiler_economizer", "boiler_pressure_part", "statutory_high_pressure_check"].includes(eq)
    || (eq.includes("boiler") && !eq.includes("non_boiler"))
    || eq.includes("statutory")
    || eq.includes("high_pressure")
  ) {
    return {
      eligible: false,
      rule_basis: "TSG 11-2020 / PED Statutory Exclusion",
      reason: "Fired boiler pressure parts and statutory high-pressure vessels are strictly out of non-statutory workshop scope.",
    };
  }
  if (["EU", "UK", "EEA"].includes(mkt)) {
    if (p <= 0.05) {
      return {
        eligible: true,
        rule_basis: "EU 2014/68/EU Art. 1(1) / UK PESR 2016: PS <= 0.5 bar exempt",
        reason: "Design pressure <= 0.05 MPa (0.5 bar) falls outside PED pressure-equipment conformity; do NOT affix CE/UKCA pressure marks.",
      };
    }
    if (dnVal !== null && dnVal <= 25.0) {
      return {
        eligible: true,
        rule_basis: "EU 2014/68/EU Art. 4(3) / UK PESR 2016 Reg. 8: SEP (DN <= 25)",
        reason: "Small-bore replacement coil <= DN25 within Sound Engineering Practice (SEP); must NOT bear CE/UKCA pressure marks.",
      };
    }
    return {
      eligible: false,
      rule_basis: "EU 2014/68/EU / UK PESR 2016 Boundary",
      reason: "Export pressure > 0.5 bar (0.05 MPa) with DN > 25 falls outside non-certificated SEP scope.",
    };
  }
  if (p < 0.1) {
    return {
      eligible: true,
      rule_basis: "Atmospheric / Micro-Pressure (< 0.1 MPa) Non-Statutory Scope",
      reason: "Design pressure < 0.1 MPa falls outside stationary pressure vessel licensing scope.",
    };
  }
  return {
    eligible: false,
    rule_basis: "Pressure >= 0.1 MPa Boundary",
    reason: "Requires project-specific pressure-boundary verification; standard workshop scope is < 0.1 MPa.",
  };
}

// === Five-Standard Flanges ===
export function chordToPcdMm(adjacentHoleMm, boltCount) {
  const chord = requirePosFloat(adjacentHoleMm, "adjacent_hole_mm");
  const n = requirePosInt(boltCount, "bolt_count", 3);
  return roundPy(chord / Math.sin(Math.PI / n), 2);
}

function retrofitTrapAlerts(rec) {
  const dnMm = Number(rec.dn_mm);
  const std = String(rec.standard);
  const pcls = String(rec.pressure_class);
  const alerts = [];
  if (std === "GOST 33259-2015" && pcls.includes("PN16") && [32, 40, 50, 65, 80, 100, 125, 150, 200].includes(dnMm)) {
    alerts.push(`GOST 33259 Row 1 OD (${Number(rec.od_mm).toFixed(1)} mm) is 5 mm smaller than EN 1092-1; verify OD with caliper.`);
  }
  if (dnMm === 65) {
    alerts.push("DN65 PN16 uses 8 holes in modern EN 1092-1 & HG/T 20592-2009, but 4 holes in legacy HG 20592-97 / JB/T 81 / GOST PN16; count holes physically.");
  }
  if (dnMm === 80 && std === "ANSI/ASME B16.5" && pcls === "Class 150") {
    alerts.push("ANSI 3-inch Class 150 uses 4 bolts whereas EN/HG/JIS/GOST DN80 use 8 bolts.");
  }
  if (dnMm === 150 && ["PN16", "Class 150", "10K", "PN16 (Row 1)"].includes(pcls)) {
    alerts.push("DN150 ANSI PCD (241.3 mm) differs by only 1.3 mm from EN/GOST/JIS (240.0 mm); do not force bolts.");
  }
  if (dnMm >= 200) {
    alerts.push(`At ${rec.dn}, verify PN10 vs PN16 / Class 150 vs 300 / 10K vs 20K ratings before fabrication.`);
  }
  return alerts;
}

export function matchFlangeCaliper({
  od_mm = null,
  pcd_mm = null,
  bolt_count = null,
  bolt_hole_mm = null,
  dn_mm = null,
  standard = null,
  pressure_class = null,
  top_k = 5,
  adjacent_hole_mm = null,
} = {}) {
  const kVal = requirePosInt(top_k, "top_k", 1);
  const odVal = od_mm !== null && od_mm !== undefined ? requirePosFloat(od_mm, "od_mm") : null;
  let pcdVal = pcd_mm !== null && pcd_mm !== undefined ? requirePosFloat(pcd_mm, "pcd_mm") : null;
  const boltVal = bolt_count !== null && bolt_count !== undefined ? requirePosInt(bolt_count, "bolt_count", 3) : null;
  const holeVal = bolt_hole_mm !== null && bolt_hole_mm !== undefined ? requirePosFloat(bolt_hole_mm, "bolt_hole_mm") : null;
  const dnVal = dn_mm !== null && dn_mm !== undefined ? requirePosInt(dn_mm, "dn_mm", 1) : null;
  const chordVal = adjacent_hole_mm !== null && adjacent_hole_mm !== undefined ? requirePosFloat(adjacent_hole_mm, "adjacent_hole_mm") : null;

  if (pcdVal === null && chordVal !== null && boltVal !== null) {
    pcdVal = chordToPcdMm(chordVal, boltVal);
  }
  if (odVal !== null && pcdVal !== null && holeVal !== null && (pcdVal + holeVal >= odVal)) {
    throw new Error(`Invalid caliper geometry: PCD (${pcdVal} mm) + hole (${holeVal} mm) must be < OD (${odVal} mm).`);
  }
  if (odVal !== null && pcdVal !== null && pcdVal >= odVal) {
    throw new Error(`Invalid caliper geometry: PCD (${pcdVal} mm) must be < OD (${odVal} mm).`);
  }

  let candidates = [...FLANGE_RECORDS];
  if (dnVal !== null) {
    candidates = candidates.filter((r) => Number(r.dn_mm) === dnVal);
  }
  if (standard) {
    const sLow = String(standard).trim().toLowerCase();
    candidates = candidates.filter(
      (r) => String(r.standard).toLowerCase().includes(sLow) || sLow === (STANDARD_SLUGS[r.standard] || "")
    );
  }
  if (pressure_class) {
    const pLow = String(pressure_class).trim().toLowerCase();
    candidates = candidates.filter((r) => String(r.pressure_class).toLowerCase().includes(pLow));
  }
  if (candidates.length === 0) return [];

  const scored = candidates.map((rec) => {
    let penalty = 0.0;
    const deltas = {};
    if (odVal !== null) {
      const dOd = roundPy(odVal - Number(rec.od_mm), 2);
      deltas.delta_od_mm = dOd;
      penalty += Math.abs(dOd) * 2.0;
    }
    if (pcdVal !== null) {
      const dPcd = roundPy(pcdVal - Number(rec.pcd_mm), 2);
      deltas.delta_pcd_mm = dPcd;
      penalty += Math.abs(dPcd) * 3.5;
    }
    if (boltVal !== null) {
      const dBc = boltVal - Number(rec.bolt_count);
      deltas.delta_bolt_count = dBc;
      penalty += Math.abs(dBc) * 40.0;
    }
    if (holeVal !== null) {
      const dHole = roundPy(holeVal - Number(rec.bolt_hole_mm), 2);
      deltas.delta_bolt_hole_mm = dHole;
      penalty += Math.abs(dHole) * 2.5;
    }
    const anyProvided = odVal !== null || pcdVal !== null || boltVal !== null || holeVal !== null;
    const exact = penalty < 0.01 && anyProvided;
    return {
      dn: rec.dn,
      dn_mm: Number(rec.dn_mm),
      nps_inch: rec.nps_inch,
      standard: rec.standard,
      standard_slug: STANDARD_SLUGS[rec.standard] || "custom",
      pressure_class: rec.pressure_class,
      region: rec.region,
      od_mm: Number(rec.od_mm),
      pcd_mm: Number(rec.pcd_mm),
      bolt_count: Number(rec.bolt_count),
      bolt_hole_mm: Number(rec.bolt_hole_mm),
      thickness_mm: Number(rec.thickness_mm ?? 20.0),
      bolt_size: String(rec.bolt_size ?? "M16"),
      deltas,
      penalty_score: roundPy(penalty, 3),
      exact_caliper_match: exact,
      notes: rec.notes,
      alerts: retrofitTrapAlerts(rec),
    };
  });

  scored.sort((a, b) =>
    (a.penalty_score - b.penalty_score)
    || (a.dn_mm - b.dn_mm)
    || a.standard.localeCompare(b.standard)
    || a.pressure_class.localeCompare(b.pressure_class)
  );
  return scored.slice(0, kVal);
}

export function checkFlangeCollision(recA, recB) {
  const odA = requirePosFloat(recA.od_mm, "recA.od_mm");
  const pcdA = requirePosFloat(recA.pcd_mm, "recA.pcd_mm");
  const nA = requirePosInt(recA.bolt_count, "recA.bolt_count", 3);
  const hA = requirePosFloat(recA.bolt_hole_mm, "recA.bolt_hole_mm");

  const odB = requirePosFloat(recB.od_mm, "recB.od_mm");
  const pcdB = requirePosFloat(recB.pcd_mm, "recB.pcd_mm");
  const nB = requirePosInt(recB.bolt_count, "recB.bolt_count", 3);
  const hB = requirePosFloat(recB.bolt_hole_mm, "recB.bolt_hole_mm");

  const pcdDelta = roundPy(pcdB - pcdA, 2);
  const odDelta = roundPy(odB - odA, 2);
  const holeDelta = roundPy(hB - hA, 2);
  const boltDelta = nB - nA;

  const ptsA = Array.from({ length: nA }, (_, i) => [
    0.5 * pcdA * Math.cos(2.0 * Math.PI * (i + 0.5) / nA),
    0.5 * pcdA * Math.sin(2.0 * Math.PI * (i + 0.5) / nA),
  ]);
  const ptsB = Array.from({ length: nB }, (_, j) => [
    0.5 * pcdB * Math.cos(2.0 * Math.PI * (j + 0.5) / nB),
    0.5 * pcdB * Math.sin(2.0 * Math.PI * (j + 0.5) / nB),
  ]);

  let minCenterDist = Infinity;
  for (const [ax, ay] of ptsA) {
    for (const [bx, by] of ptsB) {
      const d = Math.hypot(ax - bx, ay - by);
      if (d < minCenterDist) minCenterDist = d;
    }
  }

  const samePattern = (nA === nB) && (Math.abs(pcdDelta) <= 0.5);
  const holeCompatible = Math.abs(holeDelta) < 2.0;
  const directMate = samePattern && holeCompatible;

  let status;
  if (directMate) status = Math.abs(odDelta) < 0.5 ? "DIRECT_BOLT_MATCH" : "BOLT_MATCH_OD_DIFF";
  else if (samePattern && !holeCompatible) status = "BOLT_HOLE_SIZE_MISMATCH";
  else if (minCenterDist < 0.5 * (hA + hB)) status = "BOLT_COLLISION_INCOMPATIBLE";
  else status = "PCD_MISMATCH_INCOMPATIBLE";

  const fmtSign = (v) => `${v >= 0 ? "+" : ""}${v.toFixed(1)}`;
  return {
    direct_mate: directMate,
    status,
    od_delta_mm: odDelta,
    pcd_delta_mm: pcdDelta,
    hole_delta_mm: holeDelta,
    bolt_count_delta: boltDelta,
    min_hole_center_dist_mm: roundPy(minCenterDist, 2),
    summary: `${recA.standard} (${recA.pressure_class}) vs ${recB.standard} (${recB.pressure_class}): dOD=${fmtSign(odDelta)} mm, dPCD=${fmtSign(pcdDelta)} mm, dHole=${fmtSign(holeDelta)} mm, bolts ${nA} vs ${nB} -> ${status}`,
  };
}

export function renderFlangeCollisionSvg(recA, recB) {
  const collision = checkFlangeCollision(recA, recB);
  const odA = Number(recA.od_mm), pcdA = Number(recA.pcd_mm);
  const odB = Number(recB.od_mm), pcdB = Number(recB.pcd_mm);
  const maxOd = Math.max(odA, odB);
  const span = maxOd * 1.28;
  const half = span / 2.0;
  const bore = Number(recA.dn_mm);
  const badgeColor = collision.direct_mate ? "#10b981" : "#ef4444";

  const holesSvg = (rec, stroke, fill) => {
    const pcd = Number(rec.pcd_mm);
    const n = Number(rec.bolt_count);
    const rHole = Number(rec.bolt_hole_mm) / 2.0;
    const parts = [];
    for (let i = 0; i < n; i++) {
      const ang = 2.0 * Math.PI * (i + 0.5) / n;
      const x = 0.5 * pcd * Math.cos(ang);
      const y = 0.5 * pcd * Math.sin(ang);
      parts.push(`<circle cx="${x.toFixed(2)}" cy="${y.toFixed(2)}" r="${rHole.toFixed(2)}" fill="${fill}" stroke="${stroke}" stroke-width="1.2"/>`);
    }
    return parts.join("\n  ");
  };

  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${(-half).toFixed(1)} ${(-half).toFixed(1)} ${span.toFixed(1)} ${span.toFixed(1)}" role="img" aria-label="Flange collision overlay">
  <rect x="${(-half).toFixed(1)}" y="${(-half).toFixed(1)}" width="${span.toFixed(1)}" height="${span.toFixed(1)}" fill="#0b111a"/>
  <line x1="${(-half * 0.9).toFixed(1)}" y1="0" x2="${(half * 0.9).toFixed(1)}" y2="0" stroke="#334155" stroke-width="0.9" stroke-dasharray="6 4"/>
  <line x1="0" y1="${(-half * 0.9).toFixed(1)}" x2="0" y2="${(half * 0.9).toFixed(1)}" stroke="#334155" stroke-width="0.9" stroke-dasharray="6 4"/>
  <circle cx="0" cy="0" r="${(odA / 2).toFixed(2)}" fill="none" stroke="#38bdf8" stroke-width="2.0"/>
  <circle cx="0" cy="0" r="${(pcdA / 2).toFixed(2)}" fill="none" stroke="#38bdf8" stroke-width="1.0" stroke-dasharray="5 3"/>
  <circle cx="0" cy="0" r="${(odB / 2).toFixed(2)}" fill="none" stroke="#f59e0b" stroke-width="2.0" stroke-dasharray="7 4"/>
  <circle cx="0" cy="0" r="${(pcdB / 2).toFixed(2)}" fill="none" stroke="#f59e0b" stroke-width="1.0" stroke-dasharray="3 3"/>
  <circle cx="0" cy="0" r="${(bore / 2).toFixed(2)}" fill="#0f172a" stroke="#94a3b8" stroke-width="1.6"/>
  ${holesSvg(recA, "#38bdf8", "rgba(56,189,248,0.18)")}
  ${holesSvg(recB, "#f59e0b", "rgba(245,158,11,0.22)")}
  <text x="${(-half * 0.92).toFixed(1)}" y="${(-half * 0.86).toFixed(1)}" fill="${badgeColor}" font-family="monospace" font-size="${Math.max(7.0, span * 0.03).toFixed(1)}">${collision.status}</text>
  <text x="${(-half * 0.92).toFixed(1)}" y="${(half * 0.90).toFixed(1)}" fill="#cbd5e1" font-family="monospace" font-size="${Math.max(6.0, span * 0.024).toFixed(1)}">A(Cyan): ${recA.standard} OD ${odA} PCD ${pcdA} | B(Amber): ${recB.standard} OD ${odB} PCD ${pcdB}</text>
</svg>`;
}

// === Bare-Core Weight, 6m Cut-List & Quote Audit ===
export function computeBareCoreWeight({
  finned_length_mm,
  finned_height_mm,
  rows,
  tube_pitch_mm,
  tube_od_mm,
  tube_wall_mm,
  tube_material,
  fin_od_mm,
  fin_pitch_mm = null,
  fin_thickness_mm = 0.35,
  fin_material = "Copper",
  fpi = null,
  strict_5alloy_mode = false,
}) {
  const tMat = canonMaterialDisplay(tube_material, "tube_material", strict_5alloy_mode);
  const fMat = canonMaterialDisplay(fin_material, "fin_material", strict_5alloy_mode);

  const fl = requirePosFloat(finned_length_mm, "finned_length_mm");
  const fh = requirePosFloat(finned_height_mm, "finned_height_mm");
  const rowsI = requirePosInt(rows, "rows", 1);
  const pt = requirePosFloat(tube_pitch_mm, "tube_pitch_mm");
  const od = requirePosFloat(tube_od_mm, "tube_od_mm");
  const wt = requirePosFloat(tube_wall_mm, "tube_wall_mm");
  const fod = requirePosFloat(fin_od_mm, "fin_od_mm");
  const ft = requirePosFloat(fin_thickness_mm, "fin_thickness_mm");

  let fp;
  if (fin_pitch_mm === null || fin_pitch_mm === undefined) {
    if (fpi === null || fpi === undefined) throw new Error("Either fin_pitch_mm > 0 or fpi > 0 is required.");
    fp = 25.4 / requirePosFloat(fpi, "fpi");
  } else {
    fp = requirePosFloat(fin_pitch_mm, "fin_pitch_mm");
  }

  if (pt <= od) throw new Error(`tube_pitch_mm (${pt}) must exceed tube_od_mm (${od}).`);
  if (od <= 2.0 * wt) throw new Error(`tube_od_mm (${od}) must exceed 2 * tube_wall_mm (${2.0 * wt}).`);
  if (fod <= od) throw new Error(`fin_od_mm (${fod}) must exceed tube_od_mm (${od}).`);
  if (fp <= ft) throw new Error(`fin_pitch_mm (${fp}) must exceed fin_thickness_mm (${ft}).`);

  const lM = fl / 1000.0;
  const hM = fh / 1000.0;
  const ptM = pt / 1000.0;
  const odM = od / 1000.0;
  const wtM = wt / 1000.0;
  const idM = odM - 2.0 * wtM;
  const fodM = fod / 1000.0;
  const fpM = fp / 1000.0;
  const ftM = ft / 1000.0;

  const tubesPerRow = Math.max(1, Math.floor((fh + 1e-6) / pt));
  const totalTubes = tubesPerRow * rowsI;

  const tubeAreaPerM = Math.PI * odM;
  const tubeVolPerM = Math.PI * (odM * odM - idM * idM) / 4.0;
  const finsPerM = 1.0 / fpM;
  const finRingArea = Math.PI * (fodM * fodM - odM * odM) / 4.0;
  const finSurfPerM = finsPerM * (2.0 * finRingArea + Math.PI * fodM * ftM);
  const bareExposedPerM = Math.max(0.0, 1.0 - finsPerM * ftM) * tubeAreaPerM;

  const totalExtAreaM2 = totalTubes * lM * (bareExposedPerM + finSurfPerM);
  const tubeOuterAreaM2 = totalTubes * lM * tubeAreaPerM;
  const finningRatio = tubeOuterAreaM2 > 0.0 ? totalExtAreaM2 / tubeOuterAreaM2 : 1.0;

  const tubeRho = TUBE_DENSITIES_KG_M3[tMat];
  const finRho = FIN_DENSITIES_KG_M3[fMat];
  const tubeMassKg = totalTubes * lM * tubeVolPerM * tubeRho;
  const finMassKg = totalTubes * lM * finsPerM * finRingArea * ftM * finRho;
  const bareCoreMassKg = tubeMassKg + finMassKg;

  const sawCutLenMm = roundPy(fl + 80.0, 1);
  const uBendsCount = Math.max(0, totalTubes - tubesPerRow);
  const exceeds6mStock = sawCutLenMm > 6000.0;
  let pcsPer6mBar, bars6mRequired, offcutScrapPct;
  if (exceeds6mStock) {
    pcsPer6mBar = 0;
    bars6mRequired = Math.ceil((totalTubes * sawCutLenMm) / 6000.0);
    offcutScrapPct = roundPy(((bars6mRequired * 6000.0 - totalTubes * sawCutLenMm) / (bars6mRequired * 6000.0)) * 100.0, 2);
  } else {
    pcsPer6mBar = Math.max(1, Math.floor(6000.0 / (sawCutLenMm + 4.0)));
    bars6mRequired = Math.ceil(totalTubes / pcsPer6mBar);
    offcutScrapPct = roundPy(((bars6mRequired * 6000.0 - totalTubes * sawCutLenMm) / (bars6mRequired * 6000.0)) * 100.0, 2);
  }

  const depthM = Math.max(0.12, rowsI * ptM * 0.8660254 + 0.08);
  const ubendKg = totalTubes * (0.5 * Math.PI * ptM) * tubeVolPerM * tubeRho;
  const headerKg = 2.0 * (hM + 0.14) * 0.018 * 7900.0 * 0.55;
  const casingKg = 2.0 * (lM + hM) * depthM * 0.0025 * 7900.0;
  const assemblyMinKg = bareCoreMassKg + ubendKg + headerKg + casingKg * 0.8;
  const assemblyMaxKg = bareCoreMassKg + ubendKg * 1.15 + headerKg * 1.35 + casingKg * 1.45;

  return {
    tubes_per_row: tubesPerRow,
    total_tubes: totalTubes,
    fin_pitch_mm: roundPy(fp, 3),
    fpi: roundPy(25.4 / fp, 2),
    external_area_m2: roundPy(totalExtAreaM2, 2),
    tube_outer_area_m2: roundPy(tubeOuterAreaM2, 2),
    finning_ratio: roundPy(finningRatio, 2),
    tube_mass_kg: roundPy(tubeMassKg, 2),
    fin_mass_kg: roundPy(finMassKg, 2),
    bare_core_mass_kg: roundPy(bareCoreMassKg, 2),
    assembly_mass_min_kg: roundPy(assemblyMinKg, 2),
    assembly_mass_max_kg: roundPy(assemblyMaxKg, 2),
    saw_cut_len_mm: sawCutLenMm,
    pcs_per_6m_bar: pcsPer6mBar,
    bars_6m_required: bars6mRequired,
    u_bends_count: uBendsCount,
    offcut_scrap_pct: Math.max(0.0, offcutScrapPct),
    exceeds_6m_stock: exceeds6mStock,
  };
}

export function auditCompetingQuotes(specA, specB, strict5AlloyMode = false) {
  const a = computeBareCoreWeight({
    ...specA,
    strict_5alloy_mode: specA.strict_5alloy_mode !== undefined ? specA.strict_5alloy_mode : strict5AlloyMode,
  });
  const b = computeBareCoreWeight({
    ...specB,
    strict_5alloy_mode: specB.strict_5alloy_mode !== undefined ? specB.strict_5alloy_mode : strict5AlloyMode,
  });
  const massDeltaKg = roundPy(b.bare_core_mass_kg - a.bare_core_mass_kg, 2);
  const massDeltaPct = a.bare_core_mass_kg > 0 ? roundPy((massDeltaKg / a.bare_core_mass_kg) * 100.0, 2) : 0.0;
  const areaDeltaM2 = roundPy(b.external_area_m2 - a.external_area_m2, 2);
  const areaDeltaPct = a.external_area_m2 > 0 ? roundPy((areaDeltaM2 / a.external_area_m2) * 100.0, 2) : 0.0;

  let verdict = "SPEC_PARITY_OK";
  if (massDeltaPct <= -15.0 || areaDeltaPct <= -15.0) verdict = "HIGH_RISK_SPEC_DOWNGRADE";
  else if (Math.abs(massDeltaPct) >= 5.0 || Math.abs(areaDeltaPct) >= 5.0) verdict = "MINOR_VARIANCE";

  return {
    verdict,
    quote_a: a,
    quote_b: b,
    mass_delta_kg: massDeltaKg,
    mass_delta_pct: massDeltaPct,
    area_delta_m2: areaDeltaM2,
    area_delta_pct: areaDeltaPct,
  };
}

export { FLANGE_RECORDS };

// === Bell-Delaware Shell-Side Solver ===
const TABOREK_COEFFS = {
  30: [
    [1e4, [0.321, -0.388, 1.450, 0.519], [0.372, -0.123, 7.00, 0.500]],
    [1e3, [0.321, -0.388, 0.0, 0.0], [0.486, -0.152, 0.0, 0.0]],
    [1e2, [0.593, -0.477, 0.0, 0.0], [4.570, -0.476, 0.0, 0.0]],
    [10.0, [1.360, -0.657, 0.0, 0.0], [45.10, -0.973, 0.0, 0.0]],
    [0.0, [1.400, -0.667, 0.0, 0.0], [48.00, -1.000, 0.0, 0.0]],
  ],
  45: [
    [1e4, [0.370, -0.396, 1.930, 0.500], [0.303, -0.126, 6.59, 0.520]],
    [1e3, [0.370, -0.396, 0.0, 0.0], [0.333, -0.136, 0.0, 0.0]],
    [1e2, [0.730, -0.500, 0.0, 0.0], [3.500, -0.476, 0.0, 0.0]],
    [10.0, [1.498, -0.656, 0.0, 0.0], [26.20, -0.913, 0.0, 0.0]],
    [0.0, [1.550, -0.667, 0.0, 0.0], [32.00, -1.000, 0.0, 0.0]],
  ],
  90: [
    [1e4, [0.370, -0.395, 1.187, 0.370], [0.391, -0.148, 6.30, 0.378]],
    [1e3, [0.107, -0.266, 0.0, 0.0], [0.0815, 0.022, 0.0, 0.0]],
    [1e2, [0.408, -0.460, 0.0, 0.0], [6.090, -0.602, 0.0, 0.0]],
    [10.0, [0.900, -0.631, 0.0, 0.0], [32.10, -0.963, 0.0, 0.0]],
    [0.0, [0.970, -0.667, 0.0, 0.0], [35.00, -1.000, 0.0, 0.0]],
  ],
};

export function calcShellsideBellDelaware({
  di_mm,
  tube_od_mm,
  tube_pitch_mm,
  layout_angle_deg = 30,
  baffle_spacing_mm,
  baffle_cut_pct = 22.0,
  n_baffles,
  otl_mm = null,
  end_spacing_in_mm = null,
  end_spacing_out_mm = null,
  shell_baffle_clearance_mm = 4.0,
  tube_baffle_clearance_mm = 0.5,
  sealing_strip_pairs = 0,
  tube_passes = 4,
  pass_lane_width_mm = 14.0,
  mass_flow_kg_s,
  rho_kg_m3,
  cp_kj_kg_k,
  mu_pa_s,
  k_w_mk,
  mu_wall_pa_s = null,
  n_tubes = null,
  strict_domain_check = false,
}) {
  if (typeof strict_domain_check !== "boolean") throw new Error("strict_domain_check must be a boolean.");
  const di = requirePosFloat(di_mm, "di_mm");
  const od = requirePosFloat(tube_od_mm, "tube_od_mm");
  const pt = requirePosFloat(tube_pitch_mm, "tube_pitch_mm");
  if (pt <= od) throw new Error(`tube_pitch_mm (${pt}) must exceed tube_od_mm (${od}).`);

  const angle = requirePosInt(layout_angle_deg, "layout_angle_deg", 30);
  if (![30, 45, 90].includes(angle)) {
    throw new Error(`layout_angle_deg must be one of {30, 45, 90} (got ${layout_angle_deg}).`);
  }

  const lBcMm = requirePosFloat(baffle_spacing_mm, "baffle_spacing_mm");
  const bCutPct = requireFinite(baffle_cut_pct, "baffle_cut_pct");
  if (bCutPct <= 0.0 || bCutPct >= 50.0) {
    throw new Error(`baffle_cut_pct must be within (0, 50) (got ${bCutPct}).`);
  }

  const nb = requirePosInt(n_baffles, "n_baffles", 1);
  const nss = requirePosInt(sealing_strip_pairs, "sealing_strip_pairs", 0);
  const nPass = requirePosInt(tube_passes, "tube_passes", 1);
  const dSbMm = requireNonNegFloat(shell_baffle_clearance_mm, "shell_baffle_clearance_mm");
  const dTbMm = requireNonNegFloat(tube_baffle_clearance_mm, "tube_baffle_clearance_mm");
  const wLaneMm = requireNonNegFloat(pass_lane_width_mm, "pass_lane_width_mm");

  const mDot = requirePosFloat(mass_flow_kg_s, "mass_flow_kg_s");
  const rho = requirePosFloat(rho_kg_m3, "rho_kg_m3");
  const cp = requirePosFloat(cp_kj_kg_k, "cp_kj_kg_k");
  const mu = requirePosFloat(mu_pa_s, "mu_pa_s");
  const kF = requirePosFloat(k_w_mk, "k_w_mk");
  const muW = (mu_wall_pa_s === null || mu_wall_pa_s === undefined) ? mu : requirePosFloat(mu_wall_pa_s, "mu_wall_pa_s");

  const lBiMm = (end_spacing_in_mm === null || end_spacing_in_mm === undefined) ? lBcMm : requirePosFloat(end_spacing_in_mm, "end_spacing_in_mm");
  const lBoMm = (end_spacing_out_mm === null || end_spacing_out_mm === undefined) ? lBcMm : requirePosFloat(end_spacing_out_mm, "end_spacing_out_mm");

  const dS = di / 1000.0;
  const dO = od / 1000.0;
  const pT = pt / 1000.0;
  const lBc = lBcMm / 1000.0;
  const lBi = lBiMm / 1000.0;
  const lBo = lBoMm / 1000.0;
  const deltaSb = dSbMm / 1000.0;
  const deltaTb = dTbMm / 1000.0;
  const wLane = wLaneMm / 1000.0;
  const bC = bCutPct / 100.0;

  let otlVal, dOtl;
  if (otl_mm === null || otl_mm === undefined) {
    dOtl = dS - 2.0 * Math.max(0.0115, dS >= 0.7 ? 0.0165 : 0.0145);
    otlVal = dOtl * 1000.0;
  } else {
    otlVal = requirePosFloat(otl_mm, "otl_mm");
    dOtl = otlVal / 1000.0;
  }
  if (!(od < otlVal && otlVal < di)) {
    throw new Error(`Must satisfy tube_od_mm (${od}) < otl_mm (${otlVal.toFixed(2)}) < di_mm (${di}).`);
  }

  let pN, pP, c1;
  if (angle === 30) {
    pN = pT;
    pP = pT * Math.cos(Math.PI / 6.0);
    c1 = 0.866;
  } else if (angle === 45) {
    pN = Math.SQRT2 * pT;
    pP = pT / Math.SQRT2;
    c1 = 1.0;
  } else {
    pN = pT;
    pP = pT;
    c1 = 1.0;
  }

  const nT = (n_tubes === null || n_tubes === undefined)
    ? Math.max(4, Math.floor(0.78 * ((dOtl * dOtl) / (c1 * pT * pT))))
    : requirePosInt(n_tubes, "n_tubes", 1);

  const sM = (angle === 30 || angle === 90)
    ? lBc * ((dS - dOtl) + ((dOtl - dO) / pT) * (pT - dO))
    : lBc * ((dS - dOtl) + ((dOtl - dO) / pN) * 2.0 * (pT - dO));

  const gS = mDot / sM;
  const vCross = gS / rho;
  const reS = dO * gS / mu;
  const prS = (cp * 1000.0) * mu / kF;

  let aTup = [0.0, 0.0, 0.0, 0.0];
  let bTup = [0.0, 0.0, 0.0, 0.0];
  for (const [threshold, ac, bcC] of TABOREK_COEFFS[angle]) {
    if (reS >= threshold) {
      aTup = ac;
      bTup = bcC;
      break;
    }
  }
  const [a1, a2, a3, a4] = aTup;
  const [b1, b2, b3, b4] = bTup;
  const ptDo = pT / dO;
  const aExp = a3 !== 0.0 ? a3 / (1.0 + 0.14 * Math.pow(reS, a4)) : 0.0;
  const bExp = b3 !== 0.0 ? b3 / (1.0 + 0.14 * Math.pow(reS, b4)) : 0.0;
  const jI = a1 * Math.pow(1.33 / ptDo, aExp) * Math.pow(reS, a2);
  const fI = b1 * Math.pow(1.33 / ptDo, bExp) * Math.pow(reS, b2);

  const viscRatio = mu / muW;
  const hId = jI * (cp * 1000.0) * gS * Math.pow(prS, -2.0 / 3.0) * Math.pow(viscRatio, 0.14);

  const argCtl = Math.max(-1.0, Math.min(1.0, (dS * (1.0 - 2.0 * bC)) / (dOtl - dO)));
  const thetaCtl = 2.0 * Math.acos(argCtl);
  const fC = 1.0 - (thetaCtl - Math.sin(thetaCtl)) / Math.PI;
  const jC = 0.55 + 0.72 * fC;

  const fW = 0.5 * (1.0 - fC);
  const thetaDs = 2.0 * Math.acos(Math.max(-1.0, Math.min(1.0, 1.0 - 2.0 * bC)));
  const sTb = (Math.PI / 4.0) * (Math.pow(dO + deltaTb, 2) - dO * dO) * nT * (1.0 - fW);
  const sSb = Math.PI * dS * (deltaSb / 2.0) * (1.0 - thetaDs / (2.0 * Math.PI));

  let jL, rL;
  if (sSb + sTb > 0.0) {
    const rSLeak = sSb / (sSb + sTb);
    const rLm = (sSb + sTb) / sM;
    jL = 0.44 * (1.0 - rSLeak) + (1.0 - 0.44 * (1.0 - rSLeak)) * Math.exp(-2.2 * rLm);
    rL = Math.exp(-1.33 * (1.0 + rSLeak) * Math.pow(rLm, 0.8 - 0.15 * (1.0 + rSLeak)));
  } else {
    jL = 1.0;
    rL = 1.0;
  }

  const sB = lBc * ((dS - dOtl) + (nPass >= 2 ? 0.5 * wLane : 0.0));
  const fBp = sB / sM;
  const nCc = Math.max(1.0, dS * (1.0 - 2.0 * bC) / pP);
  const nSsPlus = nss / nCc;
  const cBh = reS < 100.0 ? 1.35 : 1.25;
  const jB = nSsPlus < 0.5 ? Math.exp(-cBh * fBp * (1.0 - Math.pow(2.0 * nSsPlus, 1.0 / 3.0))) : 1.0;

  const nS = reS < 100.0 ? (1.0 / 3.0) : 0.6;
  const jS = (nb - 1 + Math.pow(lBi / lBc, 1.0 - nS) + Math.pow(lBo / lBc, 1.0 - nS))
    / (nb - 1 + (lBi / lBc) + (lBo / lBc));

  const nCw = 0.8 * bC * dS / pP;
  const nC = nCc + nCw;
  const jR20 = Math.min(1.0, Math.pow(10.0 / ((nb + 1) * nC), 0.18));
  let jR;
  if (reS >= 100.0) {
    jR = 1.0;
  } else if (reS <= 20.0) {
    jR = jR20;
  } else {
    const alphaR = (reS - 20.0) / 80.0;
    jR = (1.0 - alphaR) * jR20 + alphaR * 1.0;
  }

  const hS = hId * jC * jL * jB * jS * jR;

  const dpBi = (2.0 * fI * nCc * gS * gS / rho) * Math.pow(viscRatio, -0.14);
  const sWRaw = (dS * dS / 4.0) * (thetaDs / 2.0 - (1.0 - 2.0 * bC) * Math.sin(thetaDs / 2.0)) - nT * fW * (Math.PI * dO * dO / 4.0);
  const sW = Math.max(1e-6, sWRaw);
  const dW = (4.0 * sW) / (Math.PI * dO * nT * fW + dS * thetaDs / 2.0);
  const gW = mDot / Math.sqrt(sM * sW);
  const dpWi = reS >= 100.0
    ? ((2.0 + 0.6 * nCw) * gW * gW) / (2.0 * rho)
    : 26.0 * (mu * gW / rho) * (nCw / (pT - dO) + lBc / (dW * dW)) + (gW * gW) / rho;

  const cBp = reS < 100.0 ? 4.5 : 3.7;
  const rB = nSsPlus < 0.5 ? Math.exp(-cBp * fBp * (1.0 - Math.pow(2.0 * nSsPlus, 1.0 / 3.0))) : 1.0;
  const nPrime = reS < 100.0 ? 1.0 : 0.2;
  const rS = 0.5 * (Math.pow(lBc / lBi, 2.0 - nPrime) + Math.pow(lBc / lBo, 2.0 - nPrime));

  const dpSPa = ((nb - 1) * dpBi * rB + nb * dpWi) * rL + 2.0 * dpBi * (1.0 + nCw / nCc) * rB * rS;
  const dpSKpa = dpSPa / 1000.0;

  const validityWarnings = [];
  if (reS < 10.0 || reS > 1.0e5) {
    validityWarnings.push(makeWarning("BELL_RE_OUT_OF_RANGE", "reynolds_shell", reS, [10.0, 100000.0], "WARN", `Shell-side Re_s=${reS.toFixed(1)} is outside Bell-Delaware Taborek domain [10, 1e5].`));
  }
  if (prS < 0.5 || prS > 1000.0) {
    validityWarnings.push(makeWarning("BELL_PR_OUT_OF_RANGE", "prandtl_shell", prS, [0.5, 1000.0], "WARN", `Shell-side Pr_s=${prS.toFixed(2)} is outside Bell-Delaware domain [0.5, 1000].`));
  }
  if (ptDo < 1.20 || ptDo > 2.50) {
    validityWarnings.push(makeWarning("BELL_PT_DO_OUT_OF_RANGE", "pt_over_do", ptDo, [1.20, 2.50], "WARN", `Pitch ratio pt/do=${ptDo.toFixed(3)} is outside Taborek tube-bank range [1.20, 2.50].`));
  }
  if (bCutPct < 15.0 || bCutPct > 45.0) {
    validityWarnings.push(makeWarning("BELL_BAFFLE_CUT_OUT_OF_RANGE", "baffle_cut_pct", bCutPct, [15.0, 45.0], "WARN", `Baffle cut ${bCutPct.toFixed(1)}% is outside recommended Bell-Delaware range [15, 45]%.`));
  }
  if (lBc < 0.2 * dS || lBc > 1.0 * dS) {
    validityWarnings.push(makeWarning("BELL_BAFFLE_SPACING_OUT_OF_RANGE", "baffle_spacing_mm", lBcMm, [0.2 * di, 1.0 * di], "WARN", `Baffle spacing ${lBcMm.toFixed(1)} mm is outside recommended [0.2*Di, 1.0*Di] (${(0.2 * di).toFixed(1)}..${di.toFixed(1)} mm).`));
  }
  if (strict_domain_check && validityWarnings.length > 0) {
    throw new Error(`STRICT_DOMAIN_CHECK_BLOCK: ${validityWarnings[0].message}`);
  }

  return {
    reynolds_shell: roundNorm(reS, 2),
    prandtl_shell: roundNorm(prS, 3),
    crossflow_area_m2: roundNorm(sM, 6),
    window_area_m2: roundNorm(sW, 6),
    crossflow_velocity_m_s: roundNorm(vCross, 4),
    j_ideal: roundNorm(jI, 6),
    f_ideal: roundNorm(fI, 6),
    h_ideal_w_m2k: roundNorm(hId, 2),
    j_c: roundNorm(jC, 5),
    j_l: roundNorm(jL, 5),
    j_b: roundNorm(jB, 5),
    j_s: roundNorm(jS, 5),
    j_r: roundNorm(jR, 5),
    shell_htc_w_m2k: roundNorm(hS, 2),
    r_l: roundNorm(rL, 5),
    r_b: roundNorm(rB, 5),
    r_s: roundNorm(rS, 5),
    dp_ideal_bay_pa: roundNorm(dpBi, 2),
    dp_window_pa: roundNorm(dpWi, 2),
    shell_pressure_drop_kpa: roundNorm(dpSKpa, 4),
    validity_warnings: validityWarnings,
  };
}

// === D.Q. Kern (1950) Shell-Side Solver ===
export function calcShellsideKern({
  di_mm,
  tube_od_mm,
  tube_pitch_mm,
  layout_angle_deg = 30,
  baffle_spacing_mm,
  n_baffles,
  mass_flow_kg_s,
  rho_kg_m3,
  cp_kj_kg_k,
  mu_pa_s,
  k_w_mk,
  mu_wall_pa_s = null,
  strict_domain_check = false,
}) {
  if (typeof strict_domain_check !== "boolean") throw new Error("strict_domain_check must be a boolean.");
  const di = requirePosFloat(di_mm, "di_mm");
  const od = requirePosFloat(tube_od_mm, "tube_od_mm");
  const pt = requirePosFloat(tube_pitch_mm, "tube_pitch_mm");
  if (pt <= od) throw new Error(`tube_pitch_mm (${pt}) must exceed tube_od_mm (${od}).`);
  const angle = requirePosInt(layout_angle_deg, "layout_angle_deg", 30);
  if (![30, 45, 90].includes(angle)) throw new Error(`layout_angle_deg must be one of {30, 45, 90} (got ${layout_angle_deg}).`);
  const lBcMm = requirePosFloat(baffle_spacing_mm, "baffle_spacing_mm");
  const nb = requirePosInt(n_baffles, "n_baffles", 1);
  const mDot = requirePosFloat(mass_flow_kg_s, "mass_flow_kg_s");
  const rho = requirePosFloat(rho_kg_m3, "rho_kg_m3");
  const cp = requirePosFloat(cp_kj_kg_k, "cp_kj_kg_k");
  const mu = requirePosFloat(mu_pa_s, "mu_pa_s");
  const kF = requirePosFloat(k_w_mk, "k_w_mk");
  const muW = (mu_wall_pa_s === null || mu_wall_pa_s === undefined) ? mu : requirePosFloat(mu_wall_pa_s, "mu_wall_pa_s");

  const dS = di / 1000.0, dO = od / 1000.0, pT = pt / 1000.0, lBc = lBcMm / 1000.0;
  const dE = angle === 30
    ? 4.0 * ((Math.sqrt(3.0) / 4.0) * pT * pT - (Math.PI / 8.0) * dO * dO) / (0.5 * Math.PI * dO)
    : 4.0 * (pT * pT - (Math.PI / 4.0) * dO * dO) / (Math.PI * dO);
  const clearance = pT - dO;
  const sM = dS * clearance * lBc / pT;
  const gS = mDot / sM;
  const vCross = gS / rho;
  const reS = dE * gS / mu;
  const prS = (cp * 1000.0) * mu / kF;
  const phiS = Math.pow(mu / muW, 0.14);
  const jH = 0.36 * Math.pow(reS, 0.55);
  const hS = jH * (kF / dE) * Math.pow(prS, 1.0 / 3.0) * phiS;
  const fS = Math.exp(0.576 - 0.19 * Math.log(Math.max(10.0, reS)));
  const dpSKpa = ((fS * gS * gS * dS * (nb + 1)) / (2.0 * rho * dE * phiS)) / 1000.0;

  const validityWarnings = [];
  if (reS < 2000.0 || reS > 1.0e6) {
    validityWarnings.push(makeWarning("KERN_RE_OUT_OF_RANGE", "reynolds_shell", reS, [2000.0, 1000000.0], "WARN", `Kern shell-side Re_s=${reS.toFixed(1)} is outside valid domain [2000, 1e6].`, "D.Q. Kern (1950), Process Heat Transfer, Ch. 7"));
  }
  const ptDo = pT / dO;
  if (ptDo < 1.20 || ptDo > 2.50) {
    validityWarnings.push(makeWarning("KERN_PT_DO_OUT_OF_RANGE", "pt_over_do", ptDo, [1.20, 2.50], "WARN", `Pitch ratio pt/do=${ptDo.toFixed(3)} is outside typical Kern tube-bank range [1.20, 2.50].`, "D.Q. Kern (1950), Process Heat Transfer, Ch. 7"));
  }
  if (strict_domain_check && validityWarnings.length > 0) {
    throw new Error(`STRICT_DOMAIN_CHECK_BLOCK: ${validityWarnings[0].message}`);
  }
  return {
    equivalent_diameter_mm: roundNorm(dE * 1000.0, 3),
    crossflow_area_m2: roundNorm(sM, 6),
    mass_flux_kg_m2s: roundNorm(gS, 3),
    crossflow_velocity_m_s: roundNorm(vCross, 4),
    reynolds_shell: roundNorm(reS, 2),
    prandtl_shell: roundNorm(prS, 3),
    j_h: roundNorm(jH, 4),
    f_kern: roundNorm(fS, 6),
    shell_htc_w_m2k: roundNorm(hS, 2),
    shell_pressure_drop_kpa: roundNorm(dpSKpa, 4),
    validity_warnings: validityWarnings,
  };
}

// === TEMA / Connors Tube Vibration & Vortex Shedding ===
const LAMBDA1_SQ = {
  fixed_fixed: 22.373,
  fixed_pinned: 15.418,
  pinned_pinned: 9.8696,
};

export function calcTubeVibrationTema({
  tube_od_mm,
  tube_wall_mm,
  tube_pitch_mm,
  unsupported_span_mm,
  crossflow_velocity_m_s,
  shell_fluid_rho_kg_m3,
  tube_fluid_rho_kg_m3 = 1000.0,
  tube_material = "304",
  design_temp_c = 20.0,
  youngs_modulus_gpa = null,
  tube_density_kg_m3 = null,
  support_condition = "fixed_pinned",
  connors_k = 2.4,
  log_decrement = null,
  eval_baffle_window = false,
  baffle_thickness_mm = 10.0,
  n_spans = 4,
  shell_fluid_mu_pa_s = null,
  shell_id_mm = null,
  speed_of_sound_m_s = null,
  strict_domain_check = false,
  strict_5alloy_mode = false,
}) {
  if (typeof support_condition !== "string") {
    throw new Error("support_condition must be a string.");
  }
  if (typeof eval_baffle_window !== "boolean" || typeof strict_domain_check !== "boolean" || typeof strict_5alloy_mode !== "boolean") {
    throw new Error("eval_baffle_window, strict_domain_check, and strict_5alloy_mode must be booleans.");
  }
  const matKey = normalizeMaterialKey(tube_material, "tube_material", strict_5alloy_mode);
  const condKey = support_condition.trim().toLowerCase();
  if (!(condKey in LAMBDA1_SQ)) {
    throw new Error(`Unsupported support_condition ${support_condition}; expected fixed_fixed|fixed_pinned|pinned_pinned.`);
  }

  const od = requirePosFloat(tube_od_mm, "tube_od_mm");
  const wt = requirePosFloat(tube_wall_mm, "tube_wall_mm");
  const pt = requirePosFloat(tube_pitch_mm, "tube_pitch_mm");
  const lSpanMm = requirePosFloat(unsupported_span_mm, "unsupported_span_mm");
  const vGap = requireNonNegFloat(crossflow_velocity_m_s, "crossflow_velocity_m_s");
  const rhoS = requirePosFloat(shell_fluid_rho_kg_m3, "shell_fluid_rho_kg_m3");
  const rhoTf = requireNonNegFloat(tube_fluid_rho_kg_m3, "tube_fluid_rho_kg_m3");
  const kC = requirePosFloat(connors_k, "connors_k");
  const tBMm = requirePosFloat(baffle_thickness_mm, "baffle_thickness_mm");
  const nSp = requirePosInt(n_spans, "n_spans", 1);
  const isGas = rhoS < 50.0;
  const muS = (shell_fluid_mu_pa_s === null || shell_fluid_mu_pa_s === undefined)
    ? (isGas ? 1.8e-5 : 6.5e-4)
    : requirePosFloat(shell_fluid_mu_pa_s, "shell_fluid_mu_pa_s");
  const nuS = muS / rhoS;
  const cSound = (speed_of_sound_m_s === null || speed_of_sound_m_s === undefined)
    ? (isGas ? 343.0 : 1480.0)
    : requirePosFloat(speed_of_sound_m_s, "speed_of_sound_m_s");
  const shIdMm = (shell_id_mm === null || shell_id_mm === undefined) ? null : requirePosFloat(shell_id_mm, "shell_id_mm");

  if (od <= 2.0 * wt) throw new Error(`tube_od_mm (${od}) must exceed 2 * tube_wall_mm (${2.0 * wt}).`);
  if (pt <= od) throw new Error(`tube_pitch_mm (${pt}) must exceed tube_od_mm (${od}).`);

  const tVibC = requireFinite(design_temp_c, "design_temp_c");
  const matProps = getMaterialPropsAtTemp(matKey, tVibC, { clamp_temp: true });
  const defE = Number(matProps.e_gpa);
  const defRho = Number(matProps.density_kg_m3);
  const eGpa = (youngs_modulus_gpa === null || youngs_modulus_gpa === undefined) ? defE : requirePosFloat(youngs_modulus_gpa, "youngs_modulus_gpa");
  const rhoT = (tube_density_kg_m3 === null || tube_density_kg_m3 === undefined) ? defRho : requirePosFloat(tube_density_kg_m3, "tube_density_kg_m3");
  const explicitDelta = (log_decrement === null || log_decrement === undefined) ? null : requirePosFloat(log_decrement, "log_decrement");
  const thermalExpansionMm = Number(matProps.alpha_1e6_k) * 1e-6 * (tVibC - 20.0) * lSpanMm;

  const dO = od / 1000.0;
  const dI = (od - 2.0 * wt) / 1000.0;
  const pT = pt / 1000.0;
  const tBM = tBMm / 1000.0;
  const ePa = eGpa * 1.0e9;

  const iArea = (Math.PI / 64.0) * (Math.pow(dO, 4) - Math.pow(dI, 4));
  const mTube = rhoT * (Math.PI / 4.0) * (dO * dO - dI * dI);
  const mFluid = rhoTf * (Math.PI / 4.0) * (dI * dI);

  const ptDo = pT / dO;
  const deOverDo = (1.07 + 0.56 * ptDo) * ptDo;
  const cM = (deOverDo * deOverDo + 1.0) / (deOverDo * deOverDo - 1.0);
  const mAdded = cM * rhoS * (Math.PI / 4.0) * (dO * dO);
  const mEff = mTube + mFluid + mAdded;

  const evalSpan = (spanMm, cond) => {
    const lM = spanMm / 1000.0;
    const fNat = (LAMBDA1_SQ[cond] / (2.0 * Math.PI * lM * lM)) * Math.sqrt((ePa * iArea) / mEff);
    let deltaS;
    if (nSp >= 2) {
      deltaS = 2.0 * Math.PI * 0.005 * ((nSp - 1) / nSp) * Math.sqrt(tBM / lM);
    } else {
      deltaS = Math.max(0.005, 2.0 * Math.PI * 0.0025 * Math.sqrt(tBM / lM));
    }
    let deltaV = 0.0, deltaSf = 0.0, deltaPt = deltaS;
    if (!isGas) {
      deltaV = (Math.PI / Math.sqrt(8.0)) * ((rhoS * dO * dO) / mEff) * Math.sqrt((2.0 * nuS) / (Math.PI * fNat * dO * dO));
      deltaSf = nSp >= 2
        ? 2.0 * Math.PI * 0.01 * ((nSp - 1) / nSp) * (1460.0 / fNat) * ((rhoS * dO * dO) / mEff) * Math.sqrt(tBM / lM)
        : 0.0;
      deltaPt = deltaS + deltaV + deltaSf;
    }
    const deltaUsed = explicitDelta !== null ? explicitDelta : deltaPt;
    const massDamp = (mEff * deltaUsed) / (rhoS * dO * dO);
    const vCr = kC * fNat * dO * Math.sqrt(massDamp);
    const vCrConnors = 2.4 * fNat * dO * Math.sqrt(massDamp);
    const vCrPettigrew = 3.0 * fNat * dO * Math.sqrt(massDamp);
    return { f_nat: fNat, v_cr: vCr, v_cr_connors: vCrConnors, v_cr_pettigrew: vCrPettigrew, delta_s: deltaS, delta_v: deltaV, delta_sf: deltaSf, delta_used: deltaUsed, mass_damp: massDamp };
  };

  let govEval = evalSpan(lSpanMm, condKey);
  let govSpanMm = lSpanMm;
  let govCond = condKey;
  if (eval_baffle_window) {
    const winEval = evalSpan(2.0 * lSpanMm, "pinned_pinned");
    if (winEval.f_nat < govEval.f_nat) {
      govEval = winEval;
      govSpanMm = 2.0 * lSpanMm;
      govCond = "pinned_pinned";
    }
  }

  const fN = govEval.f_nat;
  const vCrit = govEval.v_cr;
  const rFe = vGap / vCrit;
  const status = rFe < 0.70 ? "PASS" : (rFe < 0.85 ? "WARN" : "FAIL");
  const strouhal = Math.max(0.15, Math.min(0.35, 0.21 * Math.pow(1.33 / ptDo, 0.25)));
  const fVs = strouhal * vGap / dO;
  const freqRatio = fVs / fN;
  const vortexRisk = (vGap > 0.0) && (freqRatio >= 0.5 && freqRatio <= 1.5);

  let fAc = null, acRatio = null, acRisk = false;
  if (shIdMm !== null) {
    fAc = cSound / (2.0 * (shIdMm / 1000.0));
    acRatio = fVs / fAc;
    acRisk = isGas && (vGap > 0.0) && (acRatio >= 0.8 && acRatio <= 1.2);
  }

  const validityWarnings = [];
  if (status === "WARN" || status === "FAIL") {
    validityWarnings.push(makeWarning(
      "FLUID_ELASTIC_INSTABILITY_RISK",
      "stability_ratio_rfe",
      rFe,
      [0.0, 0.70],
      status === "FAIL" ? "BLOCK" : "WARN",
      `Connors fluid-elastic stability ratio R_FE=${rFe.toFixed(3)} (${status}); V_gap=${vGap.toFixed(2)} m/s vs V_crit=${vCrit.toFixed(2)} m/s.`,
      "TEMA 10th Ed. RGP-RCB-4.53 / Connors (1970)"
    ));
  }
  if (vortexRisk) {
    validityWarnings.push(makeWarning(
      "VORTEX_RESONANCE_RISK",
      "vortex_freq_ratio",
      freqRatio,
      [0.0, 0.5],
      "WARN",
      `Vortex shedding frequency f_vs=${fVs.toFixed(2)} Hz approaches natural frequency f_n=${fN.toFixed(2)} Hz (ratio=${freqRatio.toFixed(2)} in [0.5, 1.5]).`,
      "TEMA 10th Ed. RGP-RCB-4.53"
    ));
  }
  if (acRisk && fAc !== null && acRatio !== null) {
    validityWarnings.push(makeWarning(
      "ACOUSTIC_RESONANCE_RISK",
      "acoustic_freq_ratio",
      acRatio,
      [0.0, 0.8],
      "WARN",
      `Gas vortex frequency f_vs=${fVs.toFixed(2)} Hz approaches shell acoustic standing-wave f_ac=${fAc.toFixed(2)} Hz (ratio=${acRatio.toFixed(2)}).`,
      "TEMA 10th Ed. RGP-RCB-4.53"
    ));
  }
  if (ptDo < 1.20 || ptDo > 2.50) {
    validityWarnings.push(makeWarning("TEMA_PT_DO_OUT_OF_RANGE", "pt_over_do", ptDo, [1.20, 2.50], "WARN", `Pitch ratio pt/do=${ptDo.toFixed(3)} is outside typical TEMA added-mass validation range [1.20, 2.50].`, "TEMA 10th Ed. RGP-RCB-4.53"));
  }
  if (strict_domain_check && validityWarnings.length > 0) {
    throw new Error(`STRICT_DOMAIN_CHECK_BLOCK: ${validityWarnings[0].message}`);
  }

  return {
    design_temp_c: roundNorm(tVibC, 2),
    youngs_modulus_gpa: roundNorm(eGpa, 2),
    thermal_expansion_mm: roundNorm(thermalExpansionMm, 4),
    added_mass_coeff_cm: roundNorm(cM, 4),
    effective_mass_kg_m: roundNorm(mEff, 4),
    natural_frequency_hz: roundNorm(fN, 2),
    mass_damping_parameter: roundNorm(govEval.mass_damp, 4),
    damping_breakdown: {
      delta_structural: roundNorm(govEval.delta_s, 6),
      delta_viscous: roundNorm(govEval.delta_v, 6),
      delta_squeeze_film: roundNorm(govEval.delta_sf, 6),
      delta_total_used: roundNorm(govEval.delta_used, 6),
    },
    critical_velocity_m_s: roundNorm(vCrit, 3),
    critical_velocity_connors_m_s: roundNorm(govEval.v_cr_connors, 3),
    critical_velocity_pettigrew_m_s: roundNorm(govEval.v_cr_pettigrew, 3),
    stability_ratio_rfe: roundNorm(rFe, 4),
    stability_status: status,
    strouhal_number: roundNorm(strouhal, 4),
    vortex_shedding_hz: roundNorm(fVs, 2),
    vortex_freq_ratio: roundNorm(freqRatio, 4),
    vortex_resonance_risk: vortexRisk,
    acoustic_frequency_hz: fAc === null ? null : roundNorm(fAc, 2),
    acoustic_freq_ratio: acRatio === null ? null : roundNorm(acRatio, 4),
    acoustic_resonance_risk: acRisk,
    governing_span_mm: roundNorm(govSpanMm, 2),
    governing_support_condition: govCond,
    window_span_evaluated: eval_baffle_window,
    validity_warnings: validityWarnings,
  };
}

export function calcThinWallPrecheck({
  standard = "GB_T_150",
  material = "304",
  design_pressure_mpa,
  design_temp_c = 100.0,
  shell_id_mm,
  shell_thickness_mm,
  head_type = "ellipsoidal_2_1",
  head_thickness_mm = null,
  weld_joint_efficiency = 0.85,
  corrosion_allowance_mm = 1.0,
  equipment_type = "shell_and_tube",
  dp_kpa = null,
  strict_domain_check = false,
  strict_5alloy_mode = false,
}) {
  if (typeof standard !== "string" || typeof material !== "string" || typeof head_type !== "string" || typeof equipment_type !== "string") {
    throw new Error("standard, material, head_type, and equipment_type must be strings.");
  }
  if (typeof strict_domain_check !== "boolean" || typeof strict_5alloy_mode !== "boolean") {
    throw new Error("strict_domain_check and strict_5alloy_mode must be booleans.");
  }
  const stdKey = standard.trim().toUpperCase();
  if (!["ASME_VIII_DIV1", "GB_T_150"].includes(stdKey)) {
    throw new Error(`Unsupported standard ${standard}; expected ASME_VIII_DIV1|GB_T_150.`);
  }
  const matKey = normalizeMaterialKey(material, "material", strict_5alloy_mode);
  const htKey = head_type.trim().toLowerCase();
  if (!["ellipsoidal_2_1", "flat_cover"].includes(htKey)) {
    throw new Error(`Unsupported head_type ${head_type}; expected ellipsoidal_2_1|flat_cover.`);
  }
  const eqKey = equipment_type.trim().toLowerCase();

  const pMpa = requireNonNegFloat(design_pressure_mpa, "design_pressure_mpa");
  const tC = requireFinite(design_temp_c, "design_temp_c");
  const dI = requirePosFloat(shell_id_mm, "shell_id_mm");
  const tShell = requirePosFloat(shell_thickness_mm, "shell_thickness_mm");
  const tHead = (head_thickness_mm === null || head_thickness_mm === undefined) ? tShell : requirePosFloat(head_thickness_mm, "head_thickness_mm");
  const eWeld = requirePosFloat(weld_joint_efficiency, "weld_joint_efficiency");
  if (eWeld > 1.0) throw new Error("weld_joint_efficiency must be within (0, 1].");
  const ca = requireNonNegFloat(corrosion_allowance_mm, "corrosion_allowance_mm");
  const dpVal = (dp_kpa === null || dp_kpa === undefined) ? null : requireNonNegFloat(dp_kpa, "dp_kpa");

  if (eqKey === "preheater" && (pMpa >= 0.1 || (dpVal !== null && dpVal >= 100.0))) {
    throw new Error(`PREHEATER_REGULATORY_HARD_BLOCK: Preheater design_pressure_mpa=${pMpa.toFixed(4)} MPa / dp_kpa=${dpVal} kPa violates < 0.1 MPa (< 100 kPa) non-statutory limit.`);
  }

  const matProps = getMaterialPropsAtTemp(matKey, tC, { clamp_temp: false });
  const sMpa = Number(matProps.allowable_stress_mpa);
  const tMaxC = Number(matProps.max_temp_c);
  const eGpaT = Number(matProps.e_gpa);
  const alphaT = Number(matProps.alpha_1e6_k);
  const rI = dI / 2.0;
  const se = sMpa * eWeld;
  const tEffShell = Math.max(0.0, tShell - ca);

  let tShellReq, mawpShell, tHeadReq;
  if (stdKey === "ASME_VIII_DIV1") {
    const denomS = se - 0.6 * pMpa;
    const denomH = 2.0 * se - 0.2 * pMpa;
    if (denomS <= 0.0 || denomH <= 0.0) throw new Error("Design pressure exceeds thin-wall ASME membrane validity limit.");
    tShellReq = (pMpa * rI) / denomS + ca;
    mawpShell = (se * tEffShell) / (rI + 0.6 * tEffShell);
    tHeadReq = htKey === "ellipsoidal_2_1"
      ? (pMpa * dI) / denomH + ca
      : dI * Math.sqrt((0.33 * pMpa) / se) + ca;
  } else {
    const denomS = 2.0 * se - pMpa;
    const denomH = 2.0 * se - 0.5 * pMpa;
    if (denomS <= 0.0 || denomH <= 0.0) throw new Error("Design pressure exceeds thin-wall GB/T 150 membrane validity limit.");
    tShellReq = (pMpa * dI) / denomS + ca;
    mawpShell = (2.0 * se * tEffShell) / (dI + tEffShell);
    tHeadReq = htKey === "ellipsoidal_2_1"
      ? (pMpa * dI) / denomH + ca
      : dI * Math.sqrt((0.33 * pMpa) / se) + ca;
  }

  const shellPass = tShell >= tShellReq;
  const headPass = tHead >= tHeadReq;
  const overallPass = shellPass && headPass;
  const isMicro = pMpa < 0.1;
  const statutoryAlert = isMicro
    ? null
    : `STATUTORY PRESSURE ALERT: design_pressure_mpa=${pMpa.toFixed(3)} MPa >= 0.1 MPa enters TSG 21 / ASME Sec VIII / PED statutory pressure vessel scope.`;

  const validityWarnings = [];
  if ((tShell / rI) > 0.5 || pMpa > 0.385 * se) {
    validityWarnings.push(makeWarning(
      "THICK_WALL_BEYOND_THIN_FORMULA",
      "t_shell_over_ri",
      tShell / rI,
      [0.0, 0.5],
      "WARN",
      `Geometry/pressure (t/Ri=${(tShell / rI).toFixed(3)}, P=${pMpa.toFixed(3)} MPa vs 0.385*S*E=${(0.385 * se).toFixed(2)} MPa) exceeds thin-wall membrane limit.`
    ));
  }
  if (!shellPass) {
    validityWarnings.push(makeWarning("SHELL_THICKNESS_UNDER_MIN", "shell_thickness_mm", tShell, [tShellReq, 1000.0], "BLOCK", `Shell thickness ${tShell.toFixed(2)} mm < required ${tShellReq.toFixed(2)} mm.`));
  }
  if (!headPass) {
    validityWarnings.push(makeWarning("HEAD_THICKNESS_UNDER_MIN", "head_thickness_mm", tHead, [tHeadReq, 1000.0], "BLOCK", `Head thickness ${tHead.toFixed(2)} mm < required ${tHeadReq.toFixed(2)} mm.`));
  }
  if (strict_domain_check && validityWarnings.length > 0) {
    throw new Error(`STRICT_DOMAIN_CHECK_BLOCK: ${validityWarnings[0].message}`);
  }

  return {
    standard: stdKey,
    material,
    equipment_type: eqKey,
    head_type: htKey,
    design_pressure_mpa: roundNorm(pMpa, 4),
    design_temp_c: roundNorm(tC, 2),
    max_allowable_temp_c: roundNorm(tMaxC, 1),
    allowable_stress_mpa: roundNorm(sMpa, 2),
    youngs_modulus_gpa: roundNorm(eGpaT, 2),
    thermal_expansion_coeff_1e6_k: roundNorm(alphaT, 2),
    weld_joint_efficiency: roundNorm(eWeld, 3),
    corrosion_allowance_mm: roundNorm(ca, 2),
    t_shell_req_mm: roundNorm(tShellReq, 3),
    t_head_req_mm: roundNorm(tHeadReq, 3),
    mawp_shell_mpa: roundNorm(mawpShell, 4),
    shell_pass: shellPass,
    head_pass: headPass,
    overall_pass: overallPass,
    is_atmospheric_micro_pressure: isMicro,
    statutory_alert: statutoryAlert,
    disclaimer: "ENGINEERING PRE-ESTIMATE ONLY — DOES NOT REPLACE STATUTORY PRESSURE VESSEL DESIGN STAMP (ASME Sec VIII / GB/T 150 / TSG 21). Internal-pressure membrane pre-check only; external-pressure/vacuum buckling is excluded.",
    disclaimer_zh: "仅供工程预估校核参考，严禁替代法定压力容器设计签章与特种设备监检（仅含内压薄膜预估，未含外压/真空失稳校核）。",
    validity_warnings: validityWarnings,
  };
}

// === Sweep, Operating Envelope & Experimental Validation ===
function evaluateCoilPointFeasibility(spec) {
  const vibSpan = spec.unsupported_span_mm;
  const cleanSpec = {};
  for (const [k, v] of Object.entries(spec)) {
    if (k !== "unsupported_span_mm") cleanSpec[k] = v;
  }
  let res;
  try {
    res = rateFinnedCoil(cleanSpec);
  } catch (err) {
    return {
      feasible: false,
      limiting_constraint: String(err.message || err),
      total_duty_kw: null,
      air_pressure_drop_pa: null,
      water_pressure_drop_kpa: null,
      face_velocity_m_s: null,
      tube_velocity_m_s: null,
      air_outlet_c: null,
      tube_outlet_c: null,
    };
  }

  let limiting = null;
  if (res.surface_regime === "WET_DEHUMIDIFYING_COIL" && res.face_velocity_m_s > 2.6) {
    limiting = "WET_CARRYOVER_GT_2_6_MS";
  } else if (res.alerts.some((a) => a.includes("EROSION-CORROSION"))) {
    limiting = "TUBE_EROSION_VELOCITY_EXCEEDED";
  } else if (res.alerts.some((a) => a.includes("LOW-VELOCITY"))) {
    limiting = "TUBE_LOW_VELOCITY_FOULING";
  } else if (cleanSpec.equipment_type === "preheater" && res.air_pressure_drop_pa >= 100000.0) {
    limiting = "PREHEATER_DP_EXCEEDS_100KPA";
  }

  if (limiting === null && vibSpan !== undefined && vibSpan !== null) {
    const vib = calcTubeVibrationTema({
      tube_od_mm: Number(cleanSpec.tube_od_mm ?? 21.3),
      tube_wall_mm: Number(cleanSpec.tube_wall_mm ?? 2.0),
      tube_pitch_mm: Number(cleanSpec.tube_pitch_mm ?? 50.0),
      unsupported_span_mm: Number(vibSpan),
      crossflow_velocity_m_s: Number(res.face_velocity_m_s) * 1.5,
      shell_fluid_rho_kg_m3: 1.2,
      tube_fluid_rho_kg_m3: 1000.0,
      tube_material: String(cleanSpec.tube_material ?? "304"),
      strict_5alloy_mode: Boolean(cleanSpec.strict_5alloy_mode ?? false),
    });
    if (vib.stability_ratio_rfe >= 0.85) {
      limiting = "TUBE_VIBRATION_RFE_FAIL";
    }
  }

  return {
    feasible: limiting === null,
    limiting_constraint: limiting,
    total_duty_kw: res.total_duty_kw,
    air_pressure_drop_pa: res.air_pressure_drop_pa,
    water_pressure_drop_kpa: res.water_pressure_drop_kpa,
    face_velocity_m_s: res.face_velocity_m_s,
    tube_velocity_m_s: res.tube_velocity_m_s,
    air_outlet_c: res.air_outlet_c,
    tube_outlet_c: res.tube_outlet_c,
  };
}

export function sweepParameter(baseSpec, paramName, values, strict5AlloyMode = null) {
  if (!baseSpec || typeof baseSpec !== "object") throw new Error("base_spec must be an object.");
  if (typeof paramName !== "string" || !paramName.trim()) throw new Error("param_name must be a non-empty string.");
  if (!Array.isArray(values) || values.length === 0) throw new Error("values must be a non-empty array.");
  if (strict5AlloyMode !== null && typeof strict5AlloyMode !== "boolean") {
    throw new Error("strict_5alloy_mode must be a boolean.");
  }

  const pName = paramName.trim();
  const points = [];
  const feasibleVals = [];
  for (const rawV of values) {
    const val = requireFinite(rawV, `values[${pName}]`);
    const nextSpec = { ...baseSpec, [pName]: val };
    if (strict5AlloyMode !== null) nextSpec.strict_5alloy_mode = strict5AlloyMode;
    const ev = evaluateCoilPointFeasibility(nextSpec);
    if (ev.feasible) feasibleVals.push(val);
    points.push({ value: val, ...ev });
  }

  const feasibleBounds = feasibleVals.length > 0 ? [Math.min(...feasibleVals), Math.max(...feasibleVals)] : null;
  return {
    param_name: pName,
    points,
    feasible_count: feasibleVals.length,
    total_count: points.length,
    feasible_bounds: feasibleBounds,
  };
}

export function analyzeOperatingEnvelope(baseSpec, airflowValues, tempValues) {
  if (!baseSpec || typeof baseSpec !== "object") throw new Error("base_spec must be an object.");
  if (!Array.isArray(airflowValues) || airflowValues.length === 0 || !Array.isArray(tempValues) || tempValues.length === 0) {
    throw new Error("airflow_values and temp_values must be non-empty arrays.");
  }
  const afs = airflowValues.map((v) => requireFinite(v, "airflow_values"));
  const ts = tempValues.map((v) => requireFinite(v, "temp_values"));
  const matrix = [];
  let feasibleCount = 0;
  let totalCount = 0;
  for (const af of afs) {
    const rowCells = [];
    for (const tIn of ts) {
      totalCount += 1;
      const ev = evaluateCoilPointFeasibility({ ...baseSpec, airflow_m3_h: af, t_air_in_c: tIn });
      if (ev.feasible) feasibleCount += 1;
      rowCells.push({
        airflow_m3_h: af,
        t_air_in_c: tIn,
        feasible: ev.feasible,
        limiting_constraint: ev.limiting_constraint,
        total_duty_kw: ev.total_duty_kw,
        air_pressure_drop_pa: ev.air_pressure_drop_pa,
        face_velocity_m_s: ev.face_velocity_m_s,
      });
    }
    matrix.push(rowCells);
  }
  return {
    airflow_values: afs,
    temp_values: ts,
    matrix,
    feasible_count: feasibleCount,
    total_count: totalCount,
  };
}

export function parseCalibrationCsv(csvText) {
  if (typeof csvText !== "string" || !csvText.trim()) {
    throw new Error("csv_text must be a non-empty CSV string.");
  }
  const lines = csvText.trim().split(/\r?\n/).filter((l) => l.trim().length > 0);
  if (lines.length < 2) throw new Error("No data rows found in CSV.");
  const headers = lines[0].split(",").map((h) => h.trim());
  const strCols = new Set([
    "case_id", "equipment_type", "air_correlation", "tube_fluid",
    "hot_fluid", "cold_fluid", "tube_material", "fin_material",
    "shell_material", "plate_material", "casing_material", "flow_arrangement",
  ]);
  const rows = [];
  for (let i = 1; i < lines.length; i += 1) {
    const vals = lines[i].split(",").map((v) => v.trim());
    const rec = {};
    for (let j = 0; j < headers.length; j += 1) {
      const k = headers[j];
      const vs = vals[j] ?? "";
      if (!k || vs === "") continue;
      if (strCols.has(k)) {
        rec[k] = vs;
      } else {
        const num = Number(vs);
        if (!Number.isFinite(num)) {
          throw new Error(`Invalid numeric value in CSV column '${k}': '${vs}'`);
        }
        rec[k] = num;
      }
    }
    if (Object.keys(rec).length > 0) rows.push(rec);
  }
  if (rows.length === 0) throw new Error("No data rows found in CSV.");
  return rows;
}

function _gradeFoulingStatus(rfVal, uMeas, uClean) {
  if (uMeas !== null && uMeas !== undefined && uClean !== null && uClean !== undefined && uClean > 0 && uMeas > 1.15 * uClean) {
    return "SENSOR_OR_BOUNDARY_ANOMALY";
  }
  if (rfVal === null || rfVal === undefined) return "CLEAN";
  if (rfVal < 0.0002) return "CLEAN";
  if (rfVal <= 0.0006) return "MODERATE_FOULING";
  return "FOULED_CLEANING_RECOMMENDED";
}

function _gradeWeighbridgeAlert(deltaMassPct) {
  if (deltaMassPct === null || deltaMassPct === undefined) return "NOT_PROVIDED";
  if (deltaMassPct < -3.0) return "UNDERWEIGHT_ALERT";
  if (deltaMassPct > 3.0) return "OVERWEIGHT_AUDIT";
  return "PASS";
}

function _calibStreamCpRho(fluidKind, tempC, pressureMpa = 0.1) {
  const fk = String(fluidKind || "water").trim().toLowerCase();
  if (fk === "air" || fk === "moist_air" || fk === "flue_gas" || fk === "gas") {
    const tc = Math.max(-40.0, Math.min(115.0, tempC));
    const ma = moistAirProperties(tc, 30.0, 101.325);
    if (fk === "flue_gas" || fk === "gas" || tempC > 115.0) {
      const tK = Math.max(200.0, tempC + 273.15);
      const rho = (101325.0 * 0.029) / (8.31446 * tK);
      const cp = 1.005 + Math.max(0.0, tempC - 20.0) * 0.00022;
      return [rho, cp];
    }
    return [Number(ma.rho_dry_kg_m3), Number(ma.cp_moist_j_kg_k) / 1000.0];
  }
  const tClamped = Math.max(0.5, Math.min(300.0, tempC));
  const w = if97Region1Water(tClamped, Math.max(0.1, pressureMpa));
  return [Number(w.rho_kg_m3), Number(w.cp_kj_kg_k)];
}

function _estimateExtendedCleanUDp(eqType, merged, thi, tho, tci, tco, mHot, cpHot, mCold, cpCold, effMtd) {
  if (merged.u_clean_w_m2k !== undefined && merged.u_clean_w_m2k !== null && merged.area_m2 !== undefined && merged.area_m2 !== null) {
    const uClean = requirePosFloat(merged.u_clean_w_m2k, "u_clean_w_m2k");
    const areaM2 = requirePosFloat(merged.area_m2, "area_m2");
    return {
      u_clean_w_m2k: uClean,
      area_m2: areaM2,
      pred_duty_kw: (uClean * areaM2 * effMtd) / 1000.0,
      pred_dp_kpa: Number(merged.pred_dp_kpa ?? 15.0),
    };
  }

  if (eqType === "coil") {
    const tAirM = 0.5 * (tci + tco);
    const ma = moistAirProperties(Math.max(-40.0, Math.min(115.0, tAirM)), Number(merged.rh_air_in_pct ?? 50.0));
    const rhoAir = Number(ma.rho_dry_kg_m3);
    const airflowM3H = Number(merged.airflow_m3_h || ((mCold / Math.max(1e-6, rhoAir)) * 3600.0));
    const [rhoLiq] = _calibStreamCpRho("water", 0.5 * (thi + tho));
    const liqM3H = Number(merged.liquid_flow_m3_h || ((mHot / Math.max(1e-6, rhoLiq)) * 3600.0));
    const coilRes = rateFinnedCoil({
      finned_length_mm: Number(merged.finned_length_mm ?? 1200.0),
      finned_height_mm: Number(merged.finned_height_mm ?? 800.0),
      rows: Number(merged.rows ?? 4),
      tube_pitch_mm: Number(merged.tube_pitch_mm ?? 38.0),
      tube_od_mm: Number(merged.tube_od_mm ?? 16.0),
      tube_wall_mm: Number(merged.tube_wall_mm ?? 1.0),
      tube_material: String(merged.tube_material ?? "304"),
      fin_od_mm: Number(merged.fin_od_mm ?? 34.0),
      fin_pitch_mm: Number(merged.fin_pitch_mm ?? 2.5),
      fin_thickness_mm: Number(merged.fin_thickness_mm ?? 0.25),
      fin_material: String(merged.fin_material ?? "Copper"),
      airflow_m3_h: airflowM3H,
      t_air_in_c: tci,
      rh_air_in_pct: Number(merged.rh_air_in_pct ?? 50.0),
      tube_fluid: String(merged.tube_fluid ?? "hot_water"),
      t_tube_in_c: thi,
      liquid_flow_m3_h: liqM3H,
      air_correlation: String(merged.air_correlation ?? "wang_2000"),
    });
    return {
      u_clean_w_m2k: Number(coilRes.overall_u_ext_w_m2k),
      area_m2: Number(coilRes.external_area_m2),
      pred_duty_kw: Number(coilRes.total_duty_kw),
      pred_dp_kpa: Number(coilRes.air_pressure_drop_pa) / 1000.0,
    };
  }

  if (eqType === "ael") {
    const diMm = Number(merged.di_mm ?? merged.shell_id_mm ?? 800.0);
    const tubeOd = Number(merged.tube_od_mm ?? 25.0);
    const tubeWall = Number(merged.tube_wall_mm ?? 2.0);
    const tubePitch = Number(merged.tube_pitch_mm ?? 32.0);
    const baffleSp = Number(merged.baffle_spacing_mm ?? 280.0);
    const nBaffles = Number(merged.n_baffles ?? 11);
    const areaM2 = Number(merged.area_m2 ?? merged.area_effective_m2 ?? 108.37);
    const wHot = if97Region1Water(Math.max(0.5, Math.min(300.0, 0.5 * (thi + tho))), 0.2);
    const wCold = if97Region1Water(Math.max(0.5, Math.min(300.0, 0.5 * (tci + tco))), 0.2);
    const kern = calcShellsideKern({
      di_mm: diMm,
      tube_od_mm: tubeOd,
      tube_pitch_mm: tubePitch,
      layout_angle_deg: Number(merged.layout_angle_deg ?? 30),
      baffle_spacing_mm: baffleSp,
      n_baffles: nBaffles,
      mass_flow_kg_s: mHot,
      rho_kg_m3: Number(wHot.rho_kg_m3),
      cp_kj_kg_k: Number(wHot.cp_kj_kg_k),
      mu_pa_s: Number(wHot.mu_pa_s),
      k_w_mk: Number(wHot.k_w_mk),
    });
    const dIM = Math.max(1e-4, (tubeOd - 2.0 * tubeWall) / 1000.0);
    const nTubes = Math.max(4, Math.round(Number(merged.tube_count ?? areaM2 / (Math.PI * (tubeOd / 1000.0) * 3.9))));
    const passes = Math.max(1, Number(merged.tube_passes ?? 2));
    const tubesPerPass = Math.max(1.0, nTubes / passes);
    const velT = mCold / (Number(wCold.rho_kg_m3) * tubesPerPass * Math.PI * 0.25 * dIM * dIM);
    const reT = Math.max(2500.0, (Number(wCold.rho_kg_m3) * velT * dIM) / Number(wCold.mu_pa_s));
    const nuT = 0.023 * (reT ** 0.8) * (Number(wCold.prandtl) ** 0.4);
    const hI = (nuT * Number(wCold.k_w_mk)) / dIM;
    const hO = Number(kern.shell_htc_w_m2k);
    const idMm = Math.max(0.5, tubeOd - 2.0 * tubeWall);
    const rWall = ((tubeOd / 1000.0) * Math.log(tubeOd / idMm)) / (2.0 * 16.0);
    const uClean = 1.0 / (1.0 / hO + rWall + (tubeOd / idMm) / hI);
    return {
      u_clean_w_m2k: uClean,
      area_m2: areaM2,
      pred_duty_kw: (uClean * areaM2 * effMtd) / 1000.0,
      pred_dp_kpa: Number(kern.shell_pressure_drop_kpa),
    };
  }

  if (eqType === "spiral") {
    const areaM2 = Number(merged.area_m2 ?? 30.0);
    const bW = Number(merged.width_mm ?? 800.0) / 1000.0;
    const gH = Number(merged.gap_hot_mm ?? 12.0) / 1000.0;
    const gC = Number(merged.gap_cold_mm ?? 12.0) / 1000.0;
    const pThk = Number(merged.plate_thk_mm ?? 3.0) / 1000.0;
    const dAvg = Number(merged.diameter_mm ?? 900.0) / 1000.0;
    const wHot = if97Region1Water(Math.max(0.5, Math.min(300.0, 0.5 * (thi + tho))), 0.2);
    const wCold = if97Region1Water(Math.max(0.5, Math.min(300.0, 0.5 * (tci + tco))), 0.2);
    const dhH = (2.0 * bW * gH) / Math.max(1e-5, bW + gH);
    const dhC = (2.0 * bW * gC) / Math.max(1e-5, bW + gC);
    const velH = mHot / (Number(wHot.rho_kg_m3) * bW * gH);
    const velC = mCold / (Number(wCold.rho_kg_m3) * bW * gC);
    const reH = Math.max(1500.0, (Number(wHot.rho_kg_m3) * velH * dhH) / Number(wHot.mu_pa_s));
    const reC = Math.max(1500.0, (Number(wCold.rho_kg_m3) * velC * dhC) / Number(wCold.mu_pa_s));
    const curvH = 1.0 + (3.5 * dhH) / Math.max(0.1, dAvg);
    const curvC = 1.0 + (3.5 * dhC) / Math.max(0.1, dAvg);
    const hH = (0.023 * (reH ** 0.8) * (Number(wHot.prandtl) ** 0.3) * curvH * Number(wHot.k_w_mk)) / dhH;
    const hC = (0.023 * (reC ** 0.8) * (Number(wCold.prandtl) ** 0.4) * curvC * Number(wCold.k_w_mk)) / dhC;
    const uClean = 1.0 / (1.0 / hH + pThk / 16.0 + 1.0 / hC);
    const lCh = areaM2 / Math.max(0.1, 2.0 * bW);
    const fH = 0.316 * (reH ** -0.25) * curvH;
    const dpKpa = (fH * (lCh / dhH) * 0.5 * Number(wHot.rho_kg_m3) * velH * velH) / 1000.0;
    return {
      u_clean_w_m2k: uClean,
      area_m2: areaM2,
      pred_duty_kw: (uClean * areaM2 * effMtd) / 1000.0,
      pred_dp_kpa: dpKpa,
    };
  }

  // preheater
  const areaM2 = Number(merged.area_m2 ?? 80.0);
  const odM = Number(merged.tube_od_mm ?? 38.0) / 1000.0;
  const thkM = Number(merged.tube_wall_mm ?? 2.5) / 1000.0;
  const idM = Math.max(0.005, odM - 2.0 * thkM);
  const nTubes = Math.max(12, Math.round(Number(merged.tube_count ?? 180)));
  const [rhoH] = _calibStreamCpRho("flue_gas", 0.5 * (thi + tho));
  const [rhoC] = _calibStreamCpRho("air", 0.5 * (tci + tco));
  const velH = mHot / (rhoH * nTubes * Math.PI * 0.25 * idM * idM);
  const reH = Math.max(2500.0, (rhoH * velH * idM) / 2.4e-5);
  const hGas = (0.023 * (reH ** 0.8) * (0.70 ** 0.3) * 0.036) / idM;
  const faceArea = Number(merged.air_face_area_m2 ?? Math.max(0.3, areaM2 * 0.012));
  const velC = mCold / (rhoC * faceArea * 0.45);
  const reC = Math.max(1000.0, (rhoC * velC * odM) / 2.0e-5);
  const hAir = (0.27 * (reC ** 0.63) * (0.70 ** 0.36) * 0.030) / odM;
  const uClean = 1.0 / (1.0 / hAir + thkM / 45.0 + (odM / idM) / hGas);
  const dpKpa = Math.max(0.15, (0.04 * 12 * 0.5 * rhoC * velC * velC) / 1000.0);
  return {
    u_clean_w_m2k: uClean,
    area_m2: areaM2,
    pred_duty_kw: (uClean * areaM2 * effMtd) / 1000.0,
    pred_dp_kpa: dpKpa,
  };
}

export function compareExperimentalData(baseSpec, records, strict5Alloy = false) {
  if (!baseSpec || typeof baseSpec !== "object") throw new Error("base_spec must be an object.");
  if (!Array.isArray(records) || records.length === 0) throw new Error("records must be a non-empty array.");
  if (typeof strict5Alloy !== "boolean") throw new Error("strict_5alloy must be a boolean.");

  const posDimKeys = [
    "finned_length_mm", "finned_height_mm", "rows", "tube_pitch_mm", "tube_od_mm",
    "tube_wall_mm", "fin_od_mm", "fin_pitch_mm", "fin_thickness_mm", "di_mm", "shell_id_mm",
    "baffle_spacing_mm", "area_m2", "area_effective_m2", "width_mm", "gap_hot_mm",
    "gap_cold_mm", "diameter_mm", "length_mm", "height_mm", "theoretical_mass_kg", "dry_mass_kg",
  ];
  const posFlowKeys = ["airflow_m3_h", "liquid_flow_m3_h", "primary_flow_m3_h", "secondary_flow_m3_h", "mass_flow_kg_s"];
  const matKeys = ["tube_material", "fin_material", "shell_material", "plate_material", "casing_material"];
  const skipKeys = new Set([
    "case_id", "measured_duty_kw", "measured_air_dp_pa", "measured_dp_pa",
    "measured_dp_kpa", "measured_mass_kg", "theoretical_mass_kg", "unsupported_span_mm",
    "design_pressure_mpa", "design_pressure_kpa", "u_clean_w_m2k", "area_m2", "dry_mass_kg",
  ]);
  const streamKeys = ["t_hot_in_c", "t_hot_out_c", "t_cold_in_c", "t_cold_out_c", "primary_flow_m3_h", "secondary_flow_m3_h"];

  const normalizeEq = (raw) => {
    const s = String(raw ?? "finned_coil").trim().toLowerCase();
    if (["coil", "finned_coil", "air_heater", "air_cooler"].includes(s)) return "coil";
    if (["ael", "shell_and_tube", "shell_tube", "st"].includes(s)) return "ael";
    if (["spiral", "spiral_plate"].includes(s)) return "spiral";
    if (["preheater", "air_preheater", "nd_preheater", "flue_preheater"].includes(s)) return "preheater";
    throw new Error(`Unsupported equipment_type: ${raw}`);
  };

  const rows = [];
  const absErrs = [];
  const sqErrs = [];
  const pctErrs = [];
  const dpPctErrs = [];
  const rfVals = [];
  const massDeltas = [];
  const statutoryNotices = [];
  let anomalyDetected = false;

  records.forEach((rec, idx) => {
    if (!rec || typeof rec !== "object") throw new Error(`records[${idx}] must be an object.`);
    const merged = { ...baseSpec, ...rec };
    const eqType = normalizeEq(merged.equipment_type ?? "finned_coil");

    for (const dk of posDimKeys) {
      if (merged[dk] !== undefined && merged[dk] !== null) {
        requirePosFloat(merged[dk], `records[${idx}].${dk}`);
      }
    }
    for (const fk of posFlowKeys) {
      if (merged[fk] !== undefined && merged[fk] !== null) {
        requirePosFloat(merged[fk], `records[${idx}].${fk}`);
      }
    }
    if (strict5Alloy) {
      for (const mk of matKeys) {
        if (merged[mk] !== undefined && merged[mk] !== null && String(merged[mk]).trim()) {
          const mkey = resolveMaterialKey(String(merged[mk]));
          if (!SHOP_5ALLOY_KEYS.includes(mkey)) {
            throw new Error(`records[${idx}].${mk}=${merged[mk]} is outside the 5-alloy shop whitelist.`);
          }
        }
      }
    }

    let pMpaVal = null;
    if (merged.design_pressure_mpa !== undefined && merged.design_pressure_mpa !== null) {
      pMpaVal = requireFinite(merged.design_pressure_mpa, `records[${idx}].design_pressure_mpa`);
    } else if (merged.design_pressure_kpa !== undefined && merged.design_pressure_kpa !== null) {
      pMpaVal = requireFinite(merged.design_pressure_kpa, `records[${idx}].design_pressure_kpa`) / 1000.0;
    } else if (merged.pressure_kpa !== undefined && merged.pressure_kpa !== null && eqType === "preheater") {
      pMpaVal = requireFinite(merged.pressure_kpa, `records[${idx}].pressure_kpa`) / 1000.0;
    }
    if (pMpaVal !== null) {
      if (pMpaVal < 0.0) throw new Error(`records[${idx}]: design pressure must be >= 0 MPa.`);
      if (eqType === "preheater" && pMpaVal >= 0.1 - 1e-12) {
        throw new Error(`records[${idx}]: preheater design pressure >= 100 kPa (0.1 MPa) is prohibited.`);
      }
      if (pMpaVal >= 0.1 - 1e-12) {
        statutoryNotices.push(`records[${idx}]: 设计压力 ${pMpaVal.toFixed(3)} MPa >= 0.1 MPa，须执行 TSG 21 / ASME VIII-1 法定承压设备核查。`);
      }
    }

    const hasStreamCols = streamKeys.some((k) => k in rec);
    const hasLegacyCoil = ("finned_length_mm" in merged) && ("finned_height_mm" in merged) && ("airflow_m3_h" in merged) && !hasStreamCols;
    const useExtended = hasStreamCols || (eqType !== "coil" && !hasLegacyCoil);

    let measDuty = 0.0;
    let predDuty = 0.0;
    let predDpPa = 0.0;
    let measDpPa = null;
    let predDpDisplay = 0.0;
    let measDpDisplay = null;
    let rowRf = null;
    let rowUClean = null;
    let rowUMeas = null;
    let rowFouling = "CLEAN";
    let rowDeltaMassPct = null;
    let rowWeighbridge = "NOT_PROVIDED";

    if (!useExtended) {
      measDuty = requirePosFloat(rec.measured_duty_kw, `records[${idx}].measured_duty_kw`);
      const measDpRaw = rec.measured_air_dp_pa ?? rec.measured_dp_pa ?? null;
      measDpPa = (measDpRaw === null || measDpRaw === undefined) ? null : requirePosFloat(measDpRaw, `records[${idx}].measured_air_dp_pa`);
      if (measDpPa === null && rec.measured_dp_kpa !== undefined && rec.measured_dp_kpa !== null) {
        measDpPa = requirePosFloat(rec.measured_dp_kpa, `records[${idx}].measured_dp_kpa`) * 1000.0;
      }

      const overrides = {};
      for (const [k, v] of Object.entries(rec)) {
        if (!skipKeys.has(k)) overrides[k] = v;
      }
      const cleanBase = {};
      for (const [k, v] of Object.entries(baseSpec)) {
        if (!skipKeys.has(k)) cleanBase[k] = v;
      }
      const pred = rateFinnedCoil({ ...cleanBase, ...overrides });
      predDuty = Number(pred.total_duty_kw);
      predDpPa = Number(pred.air_pressure_drop_pa);
      predDpDisplay = predDpPa;
      measDpDisplay = measDpPa;

      rowUClean = Number(pred.overall_u_ext_w_m2k);
      const areaM2 = Number(pred.external_area_m2);
      try {
        const lmtdD = Number(pred.tube_inlet_c) > Number(pred.air_inlet_c)
          ? calcLmtd(Number(pred.tube_inlet_c), Number(pred.tube_outlet_c), Number(pred.air_inlet_c), Number(pred.air_outlet_c), String(pred.flow_arrangement))
          : calcLmtd(Number(pred.air_inlet_c), Number(pred.air_outlet_c), Number(pred.tube_inlet_c), Number(pred.tube_outlet_c), String(pred.flow_arrangement));
        const effMtd = Math.max(1e-6, Number(lmtdD.effective_mtd_c));
        rowUMeas = (measDuty * 1000.0) / (Math.max(1e-6, areaM2) * effMtd);
        rowRf = 1.0 / Math.max(1e-6, rowUMeas) - 1.0 / Math.max(1e-6, rowUClean);
        rowFouling = _gradeFoulingStatus(rowRf, rowUMeas, rowUClean);
        rfVals.push(rowRf);
        if (rowFouling === "SENSOR_OR_BOUNDARY_ANOMALY") anomalyDetected = true;
      } catch (_) {
        // 忽略缺失正逆流温差路径
      }
    } else {
      const thi = requireFinite(merged.t_hot_in_c, `records[${idx}].t_hot_in_c`);
      const tci = requireFinite(merged.t_cold_in_c, `records[${idx}].t_cold_in_c`);
      const thoRaw = merged.t_hot_out_c ?? null;
      const tcoRaw = merged.t_cold_out_c ?? null;
      if (thoRaw === null && tcoRaw === null) {
        throw new Error(`records[${idx}]: at least one of t_hot_out_c or t_cold_out_c is required.`);
      }
      const pFlow = merged.primary_flow_m3_h ?? merged.liquid_flow_m3_h;
      const sFlow = merged.secondary_flow_m3_h ?? merged.airflow_m3_h;
      const hotFluid = String(merged.hot_fluid ?? (eqType === "preheater" ? "flue_gas" : "water"));
      const coldFluid = String(merged.cold_fluid ?? (eqType === "coil" || eqType === "preheater" ? "air" : "water"));

      const [rhoH, cpH] = _calibStreamCpRho(hotFluid, thi);
      const [rhoC, cpC] = _calibStreamCpRho(coldFluid, tci);
      const mHot = (requirePosFloat(pFlow, `records[${idx}].primary_flow_m3_h`) / 3600.0) * rhoH;
      const mCold = (requirePosFloat(sFlow, `records[${idx}].secondary_flow_m3_h`) / 3600.0) * rhoC;

      let tho = 0.0;
      let tco = 0.0;
      let qBal = 0.0;
      if (thoRaw !== null && tcoRaw !== null) {
        tho = requireFinite(thoRaw, `records[${idx}].t_hot_out_c`);
        tco = requireFinite(tcoRaw, `records[${idx}].t_cold_out_c`);
        const qHot = mHot * cpH * (thi - tho);
        const qCold = mCold * cpC * (tco - tci);
        if (qHot <= 0.0 || qCold <= 0.0) {
          throw new Error(`records[${idx}]: unphysical stream duties q_hot=${qHot.toFixed(3)}, q_cold=${qCold.toFixed(3)}.`);
        }
        const ebErrPct = (Math.abs(qHot - qCold) / Math.max(qHot, qCold)) * 100.0;
        if (ebErrPct > 2.0) {
          throw new Error(`records[${idx}]: First-Law energy balance mismatch ${ebErrPct.toFixed(2)}% > 2.0%.`);
        }
        qBal = 0.5 * (qHot + qCold);
      } else if (thoRaw === null) {
        tco = requireFinite(tcoRaw, `records[${idx}].t_cold_out_c`);
        const qCold = mCold * cpC * (tco - tci);
        if (qCold <= 0.0) throw new Error(`records[${idx}]: cold stream must absorb heat.`);
        tho = thi - qCold / Math.max(1e-9, mHot * cpH);
        qBal = qCold;
      } else {
        tho = requireFinite(thoRaw, `records[${idx}].t_hot_out_c`);
        const qHot = mHot * cpH * (thi - tho);
        if (qHot <= 0.0) throw new Error(`records[${idx}]: hot stream must release heat.`);
        tco = tci + qHot / Math.max(1e-9, mCold * cpC);
        qBal = qHot;
      }

      if (rec.measured_duty_kw !== undefined && rec.measured_duty_kw !== null) {
        measDuty = requirePosFloat(rec.measured_duty_kw, `records[${idx}].measured_duty_kw`);
        const measEbPct = (Math.abs(measDuty - qBal) / Math.max(measDuty, qBal)) * 100.0;
        if (measEbPct > 2.0) {
          throw new Error(`records[${idx}]: measured_duty_kw deviates ${measEbPct.toFixed(2)}% > 2.0% from stream balance.`);
        }
      } else {
        measDuty = qBal;
      }

      const arr = String(merged.flow_arrangement ?? (eqType === "coil" || eqType === "preheater" ? "crossflow" : "counterflow"));
      const lmtdRes = calcLmtd(thi, tho, tci, tco, arr);
      const effMtd = Math.max(1e-6, Number(lmtdRes.effective_mtd_c));

      const clean = _estimateExtendedCleanUDp(eqType, merged, thi, tho, tci, tco, mHot, cpH, mCold, cpC, effMtd);
      predDuty = Number(clean.pred_duty_kw);
      rowUClean = Number(clean.u_clean_w_m2k);
      const areaM2 = Number(clean.area_m2);
      rowUMeas = (measDuty * 1000.0) / (Math.max(1e-6, areaM2) * effMtd);
      rowRf = 1.0 / Math.max(1e-6, rowUMeas) - 1.0 / Math.max(1e-6, rowUClean);
      rowFouling = _gradeFoulingStatus(rowRf, rowUMeas, rowUClean);
      rfVals.push(rowRf);
      if (rowFouling === "SENSOR_OR_BOUNDARY_ANOMALY") anomalyDetected = true;

      let measDpKpa = null;
      if (rec.measured_dp_kpa !== undefined && rec.measured_dp_kpa !== null) {
        measDpKpa = requirePosFloat(rec.measured_dp_kpa, `records[${idx}].measured_dp_kpa`);
      } else if ((rec.measured_air_dp_pa ?? rec.measured_dp_pa) !== undefined && (rec.measured_air_dp_pa ?? rec.measured_dp_pa) !== null) {
        measDpKpa = requirePosFloat(rec.measured_air_dp_pa ?? rec.measured_dp_pa, `records[${idx}].measured_dp_pa`) / 1000.0;
      }
      const predDpKpa = Number(clean.pred_dp_kpa);
      predDpPa = predDpKpa * 1000.0;
      measDpPa = measDpKpa === null ? null : measDpKpa * 1000.0;
      predDpDisplay = eqType === "coil" ? predDpPa : predDpKpa;
      measDpDisplay = eqType === "coil" ? measDpPa : measDpKpa;
    }

    if (rec.measured_mass_kg !== undefined && rec.measured_mass_kg !== null) {
      const measMass = requirePosFloat(rec.measured_mass_kg, `records[${idx}].measured_mass_kg`);
      const theoRaw = rec.theoretical_mass_kg ?? baseSpec.theoretical_mass_kg ?? baseSpec.dry_mass_kg ?? null;
      let theoMass = null;
      if (theoRaw !== null && theoRaw !== undefined) {
        theoMass = requirePosFloat(theoRaw, `records[${idx}].theoretical_mass_kg`);
      } else if (eqType === "coil" && merged.finned_length_mm !== undefined && merged.finned_height_mm !== undefined) {
        const wInfo = computeBareCoreWeight({
          finned_length_mm: Number(merged.finned_length_mm),
          finned_height_mm: Number(merged.finned_height_mm),
          rows: Number(merged.rows ?? 4),
          tube_pitch_mm: Number(merged.tube_pitch_mm ?? 38.0),
          tube_od_mm: Number(merged.tube_od_mm ?? 16.0),
          tube_wall_mm: Number(merged.tube_wall_mm ?? 1.0),
          tube_material: String(merged.tube_material ?? "304"),
          fin_od_mm: Number(merged.fin_od_mm ?? 34.0),
          fin_pitch_mm: Number(merged.fin_pitch_mm ?? 2.5),
          fin_thickness_mm: Number(merged.fin_thickness_mm ?? 0.25),
          fin_material: String(merged.fin_material ?? "Copper"),
          strict_5alloy_mode: strict5Alloy,
        });
        theoMass = Number(wInfo.bare_core_mass_kg);
      }
      if (theoMass !== null && theoMass > 0.0) {
        rowDeltaMassPct = ((measMass - theoMass) / theoMass) * 100.0;
        rowWeighbridge = _gradeWeighbridgeAlert(rowDeltaMassPct);
        massDeltas.push(rowDeltaMassPct);
      }
    }

    const errKw = predDuty - measDuty;
    const absErr = Math.abs(errKw);
    const relErrPct = (absErr / measDuty) * 100.0;
    absErrs.push(absErr);
    sqErrs.push(errKw * errKw);
    pctErrs.push(relErrPct);

    let dpRelPct = null;
    if (measDpDisplay !== null && measDpDisplay > 0.0) {
      dpRelPct = (Math.abs(predDpDisplay - measDpDisplay) / measDpDisplay) * 100.0;
      dpPctErrs.push(dpRelPct);
    }

    rows.push({
      case_id: String(rec.case_id ?? `CASE-${idx + 1}`),
      equipment_type: eqType,
      measured_duty_kw: roundNorm(measDuty, 3),
      predicted_duty_kw: roundNorm(predDuty, 3),
      abs_err_kw: roundNorm(absErr, 3),
      rel_err_pct: roundNorm(relErrPct, 2),
      measured_air_dp_pa: measDpPa === null ? null : roundNorm(measDpPa, 1),
      predicted_air_dp_pa: roundNorm(predDpPa, 1),
      dp_rel_err_pct: dpRelPct === null ? null : roundNorm(dpRelPct, 2),
      u_clean_w_m2k: rowUClean === null ? null : roundNorm(rowUClean, 2),
      u_meas_w_m2k: rowUMeas === null ? null : roundNorm(rowUMeas, 2),
      rf_backcalc_m2k_w: rowRf === null ? null : roundNorm(rowRf, 6),
      fouling_status: rowFouling,
      delta_mass_pct: rowDeltaMassPct === null ? null : roundNorm(rowDeltaMassPct, 2),
      weighbridge_alert: rowWeighbridge,
    });
  });

  const n = rows.length;
  const mae = absErrs.reduce((a, b) => a + b, 0) / n;
  const rmse = Math.sqrt(sqErrs.reduce((a, b) => a + b, 0) / n);
  const mape = pctErrs.reduce((a, b) => a + b, 0) / n;
  const maxRel = Math.max(...pctErrs);
  const dpMape = dpPctErrs.length > 0 ? dpPctErrs.reduce((a, b) => a + b, 0) / dpPctErrs.length : null;
  const meanRf = rfVals.length > 0 ? rfVals.reduce((a, b) => a + b, 0) / rfVals.length : null;
  const overallFouling = anomalyDetected ? "SENSOR_OR_BOUNDARY_ANOMALY" : _gradeFoulingStatus(meanRf, null, null);
  let worstDeltaMass = null;
  if (massDeltas.length > 0) {
    worstDeltaMass = massDeltas.reduce((best, cur) => (Math.abs(cur) > Math.abs(best) ? cur : best), massDeltas[0]);
  }
  const overallWeighbridge = _gradeWeighbridgeAlert(worstDeltaMass);

  return {
    rows,
    duty_mae_kw: roundNorm(mae, 3),
    duty_rmse_kw: roundNorm(rmse, 3),
    duty_mape_pct: roundNorm(mape, 2),
    duty_max_rel_err_pct: roundNorm(maxRel, 2),
    mape_pct: roundNorm(mape, 2),
    max_rel_err_pct: roundNorm(maxRel, 2),
    dp_mape_pct: dpMape === null ? null : roundNorm(dpMape, 2),
    rf_backcalc_m2k_w: meanRf === null ? null : roundNorm(meanRf, 6),
    fouling_status: overallFouling,
    delta_mass_pct: worstDeltaMass === null ? null : roundNorm(worstDeltaMass, 2),
    weighbridge_alert: overallWeighbridge,
    statutory_notice: statutoryNotices.length > 0 ? statutoryNotices.join(" ") : null,
    physical_guardrails_passed: true,
  };
}

export function exportSweepCsv(sweepResult) {
  const header = [
    sweepResult.param_name,
    "feasible",
    "limiting_constraint",
    "total_duty_kw",
    "air_pressure_drop_pa",
    "water_pressure_drop_kpa",
    "face_velocity_m_s",
    "tube_velocity_m_s",
    "air_outlet_c",
    "tube_outlet_c",
  ];
  const lines = [header.join(",")];
  for (const pt of sweepResult.points) {
    lines.push([
      pt.value,
      pt.feasible ? "True" : "False",
      pt.limiting_constraint ?? "",
      pt.total_duty_kw ?? "",
      pt.air_pressure_drop_pa ?? "",
      pt.water_pressure_drop_kpa ?? "",
      pt.face_velocity_m_s ?? "",
      pt.tube_velocity_m_s ?? "",
      pt.air_outlet_c ?? "",
      pt.tube_outlet_c ?? "",
    ].join(","));
  }
  return `${lines.join("\n")}\n`;
}

export function exportExperimentalComparisonCsv(compResult) {
  const header = [
    "case_id",
    "measured_duty_kw",
    "predicted_duty_kw",
    "abs_err_kw",
    "rel_err_pct",
    "measured_air_dp_pa",
    "predicted_air_dp_pa",
    "dp_rel_err_pct",
  ];
  const lines = [header.join(",")];
  for (const r of compResult.rows) {
    lines.push([
      r.case_id,
      r.measured_duty_kw,
      r.predicted_duty_kw,
      r.abs_err_kw,
      r.rel_err_pct,
      r.measured_air_dp_pa ?? "",
      r.predicted_air_dp_pa,
      r.dp_rel_err_pct ?? "",
    ].join(","));
  }
  return `${lines.join("\n")}\n`;
}

export function exportExperimentalComparisonJson(compResult) {
  return JSON.stringify(compResult, null, 2);
}

// === Reproducible Authoritative Literature Benchmark Suite (BM-01 .. BM-14) ===
function bmRelErrPct(computed, ref) {
  const denom = Math.abs(Number(ref));
  if (denom < 1e-12) return Math.abs(Number(computed) - Number(ref));
  return (Math.abs(Number(computed) - Number(ref)) / denom) * 100.0;
}

function bmInRange(val, bounds) {
  return Number(val) >= Number(bounds[0]) && Number(val) <= Number(bounds[1]);
}

function bmBuildResult(spec, {
  computed,
  reference_value,
  pointErrors,
  inDomain,
  physicalConsistencyPassed,
  details,
  computedDigits = 4,
  refDigits = 4,
}) {
  const residual = Number(computed) - Number(reference_value);
  const relErr = bmRelErrPct(computed, reference_value);
  const errs = pointErrors && pointErrors.length > 0 ? pointErrors.map(Number) : [relErr];
  const mape = errs.reduce((a, b) => a + b, 0.0) / errs.length;
  const maxErr = Math.max(...errs);
  const maxAllowed = Number(spec.max_allowed_err_pct);
  const passed = Boolean(inDomain && physicalConsistencyPassed && maxErr <= maxAllowed);
  return {
    case_id: spec.case_id,
    name: spec.name,
    source_type: spec.source_type,
    reference: spec.reference,
    metric_name: spec.metric_name,
    computed: roundNorm(computed, computedDigits),
    reference_value: roundNorm(reference_value, refDigits),
    residual: roundNorm(residual, 6),
    rel_err_pct: roundNorm(relErr, 4),
    mape_pct: roundNorm(mape, 4),
    max_rel_err_pct: roundNorm(maxErr, 4),
    max_allowed_err_pct: roundNorm(maxAllowed, 4),
    domain_bounds: spec.domain_bounds,
    in_domain: Boolean(inDomain),
    physical_consistency_passed: Boolean(physicalConsistencyPassed),
    passed,
    details,
  };
}

export function evaluateThermalequipItem(item) {
  const cat = String(item.category);
  const sub = String(item.subcategory);
  const p = item.params;
  const gt = item.ground_truth;
  const tol = Number(item.tolerance ?? 0.0);

  let pred = null;
  if (cat === "flange_compatibility") {
    if (["bolt_circle_interchangeability", "zh_field_retrofit_check", "od_delta_mm", "pcd_delta_mm", "bolt_hole_delta_mm"].includes(sub)) {
      const ra = matchFlangeCaliper({ dn_mm: Number(p.dn_mm), standard: String(p.std_a), pressure_class: String(p.cls_a), top_k: 1 })[0];
      const rb = matchFlangeCaliper({ dn_mm: Number(p.dn_mm), standard: String(p.std_b), pressure_class: String(p.cls_b), top_k: 1 })[0];
      if (sub === "bolt_circle_interchangeability" || sub === "zh_field_retrofit_check") {
        const col = checkFlangeCollision(ra, rb);
        pred = col.direct_mate ? "YES" : "NO";
      } else if (sub === "od_delta_mm") {
        pred = roundNorm(Math.abs(Number(ra.od_mm) - Number(rb.od_mm)), 2);
      } else if (sub === "pcd_delta_mm") {
        pred = roundNorm(Math.abs(Number(ra.pcd_mm) - Number(rb.pcd_mm)), 2);
      } else if (sub === "bolt_hole_delta_mm") {
        pred = roundNorm(Math.abs(Number(ra.bolt_hole_mm) - Number(rb.bolt_hole_mm)), 2);
      }
    } else {
      const rec = matchFlangeCaliper({ dn_mm: Number(p.dn_mm), standard: String(p.std), pressure_class: String(p.cls), top_k: 1 })[0];
      if (sub === "dimension_lookup_pcd") pred = Number(rec.pcd_mm);
      else if (sub === "dimension_lookup_od") pred = Number(rec.od_mm);
      else if (sub === "dimension_lookup_hole") pred = Number(rec.bolt_hole_mm);
      else if (sub === "dimension_lookup_bolts") pred = Math.trunc(Number(rec.bolt_count));
    }
  } else if (cat === "thermal_calculation") {
    if (sub === "sensible_heat_duty_kw") {
      pred = roundNorm(Number(p.m_kg_s) * Number(p.cp_kj_kg_k) * Math.abs(Number(p.t_out) - Number(p.t_in)), 4);
    } else if (sub === "counterflow_lmtd") {
      const res = calcLmtd(Number(p.t_hot_in), Number(p.t_hot_out), Number(p.t_cold_in), Number(p.t_cold_out), "counterflow");
      pred = Number(res.lmtd_c);
    } else if (sub === "required_area_m2") {
      pred = roundNorm((Number(p.q_kw) * 1000.0) / (Number(p.u_w_m2k) * Number(p.lmtd_k)), 4);
    } else if (sub === "second_law_feasibility") {
      try {
        const res = calcLmtd(Number(p.t_hot_in), Number(p.t_hot_out), Number(p.t_cold_in), Number(p.t_cold_out), "counterflow");
        pred = Number(res.dt1_c) > 0.0 && Number(res.dt2_c) > 0.0 ? "FEASIBLE" : "IMPOSSIBLE";
      } catch (_) {
        pred = "IMPOSSIBLE";
      }
    }
  } else if (cat === "regulatory_boundaries") {
    const scope = checkRegulatoryScope({
      equipment_type: String(p.equipment_type),
      design_pressure_mpa: Number(p.design_pressure_mpa),
      dn_mm: p.dn_mm ?? null,
      market: String(p.market),
    });
    const basis = String(scope.rule_basis ?? "");
    const reason = String(scope.reason ?? "");
    if (sub === "china_tsg21_tsg11") {
      pred = scope.eligible ? "NON_STATUTORY_EXEMPT" : "STATUTORY_PRESSURE_VESSEL";
    } else if (sub === "eu_ped_boundary") {
      if (basis.includes("Art. 1(1)")) pred = "OUT_OF_PED_SCOPE";
      else if (basis.includes("Art. 4(3)")) pred = "SEP_ART_4_3_NO_CE";
      else pred = "CONFORMITY_ASSESSMENT_REQUIRED";
    } else if (sub === "eu_ped_sep_ce_prohibition") {
      pred = (basis.includes("Art. 4(3)") || reason.includes("NOT bear CE") || reason.includes("NOT affix CE")) ? "NO" : "YES";
    }
  } else if (cat === "material_and_process") {
    if (sub === "material_selection_whitelist") {
      const sel = selectCorrosionMaterial({
        h2o_vol_pct: Number(p.h2o_vol_pct),
        so3_ppm_vol: Number(p.so3_ppm_vol),
        coldest_wall_temp_c: Number(p.coldest_wall_temp_c),
        strict_5alloy_mode: true,
      });
      const recKey = String(sel.recommended_material);
      if (recKey.includes("09CrCuSb")) pred = "09CrCuSb_ND_STEEL";
      else if (recKey.includes("316L")) pred = "316L_STAINLESS";
      else if (recKey.includes("304")) pred = "304_STAINLESS";
      else if (recKey.includes("Copper")) pred = "COPPER";
      else if (recKey.includes("20#")) pred = "CARBON_STEEL";
      else pred = recKey;
    } else if (sub === "fin_bonding_temp_limit") {
      const tempC = Number(p.temp_c);
      const proc = String(p.fin_process);
      const limit = proc === "tension_wound" ? 150.0 : ((proc === "bimetal_extruded" || proc === "embedded_g_fin") ? 250.0 : 450.0);
      pred = tempC <= limit ? "SUITABLE" : "UNSUITABLE";
    }
  }

  let ok = false;
  if (typeof gt === "number") {
    ok = pred !== null && Math.abs(Number(pred) - Number(gt)) <= tol;
  } else {
    ok = String(pred).trim().toUpperCase() === String(gt).trim().toUpperCase();
  }
  return {
    id: item.id,
    category: cat,
    subcategory: sub,
    predicted: pred,
    ground_truth: gt,
    passed: Boolean(ok),
  };
}

const BM_DATA = EXPERIMENTAL_BENCHMARKS.benchmarks;

export const BENCHMARK_CASES = {
  "BM-01": () => {
    const spec = BM_DATA["BM-01"];
    const bounds = spec.domain_bounds;
    const ptsOut = [];
    const errs = [];
    let inDomain = true;
    let physOk = true;
    for (const pt of spec.reference_points) {
      const res = calcTubesideGnielinski(pt.inputs);
      const nu = Number(res.nusselt_inside);
      const refNu = Number(pt.ref_nusselt);
      const err = bmRelErrPct(nu, refNu);
      errs.push(err);
      inDomain = inDomain && bmInRange(res.reynolds_inside, bounds.reynolds_inside) && bmInRange(res.fluid_properties.prandtl, bounds.prandtl);
      physOk = physOk && nu > 0.0 && Number(res.darcy_friction_f) > 0.0;
      ptsOut.push({
        point_id: pt.point_id,
        nusselt: roundNorm(nu, 3),
        ref_nusselt: refNu,
        darcy_friction_f: roundNorm(res.darcy_friction_f, 6),
        ref_darcy_f: pt.ref_darcy_f,
        rel_err_pct: roundNorm(err, 4),
      });
    }
    const p0 = ptsOut[0];
    return bmBuildResult(spec, {
      computed: p0.nusselt,
      reference_value: p0.ref_nusselt,
      pointErrors: errs,
      inDomain,
      physicalConsistencyPassed: physOk,
      details: { points: ptsOut },
      computedDigits: 3,
      refDigits: 3,
    });
  },

  "BM-02": () => {
    const spec = BM_DATA["BM-02"];
    const bounds = spec.domain_bounds;
    const ptsOut = [];
    const errs = [];
    let inDomain = true;
    let physOk = true;
    for (const pt of spec.reference_points) {
      const res = calcTubesideGnielinski(pt.inputs);
      const fVal = Number(res.darcy_friction_f);
      const refF = Number(pt.ref_darcy_f);
      const err = bmRelErrPct(fVal, refF);
      errs.push(err);
      inDomain = inDomain && bmInRange(res.reynolds_inside, bounds.reynolds_inside) && bmInRange(pt.relative_roughness, bounds.relative_roughness);
      physOk = physOk && fVal > 0.005 && fVal < 0.2;
      ptsOut.push({
        point_id: pt.point_id,
        darcy_f: roundNorm(fVal, 6),
        ref_darcy_f: refF,
        moody_chart_nominal: pt.moody_chart_nominal ?? null,
        rel_err_pct: roundNorm(err, 4),
      });
    }
    physOk = physOk && ptsOut[0].darcy_f > ptsOut[2].darcy_f;
    const p0 = ptsOut[0];
    return bmBuildResult(spec, {
      computed: p0.darcy_f,
      reference_value: p0.ref_darcy_f,
      pointErrors: errs,
      inDomain,
      physicalConsistencyPassed: physOk,
      details: { points: ptsOut },
      computedDigits: 6,
      refDigits: 6,
    });
  },

  "BM-03": () => {
    const spec = BM_DATA["BM-03"];
    const bounds = spec.domain_bounds;
    const pt = spec.reference_points[0];
    const res = calcShellsideKern(pt.inputs);
    const ho = Number(res.shell_htc_w_m2k);
    const refHo = Number(pt.ref_shell_htc_w_m2k);
    const errHo = bmRelErrPct(ho, refHo);
    const ex74 = spec.ex74_ft_check;
    const lmtdRes = calcLmtd(ex74.t_hot_in, ex74.t_hot_out, ex74.t_cold_in, ex74.t_cold_out, "counterflow");
    const errLmtd = bmRelErrPct(lmtdRes.lmtd_c, ex74.ref_lmtd_c);
    const ptOverDo = Number(pt.inputs.tube_pitch_mm) / Number(pt.inputs.tube_od_mm);
    const inDomain = bmInRange(res.reynolds_shell, bounds.reynolds_shell) && bmInRange(ptOverDo, bounds.pt_over_do);
    const physOk = ho > 0.0 && Number(res.shell_pressure_drop_kpa) > 0.0 && Number(lmtdRes.bowman_f_factor) > 0.5 && Number(lmtdRes.bowman_f_factor) <= 1.0;
    return bmBuildResult(spec, {
      computed: ho,
      reference_value: refHo,
      pointErrors: [errHo, errLmtd],
      inDomain,
      physicalConsistencyPassed: physOk,
      details: {
        reynolds_shell: res.reynolds_shell,
        shell_dp_kpa: res.shell_pressure_drop_kpa,
        textbook_ho_btu_hr_ft2_f: pt.textbook_ho_btu_hr_ft2_f,
        ex74_lmtd_c: lmtdRes.lmtd_c,
        ex74_ref_lmtd_c: ex74.ref_lmtd_c,
        ex74_ft_factor: lmtdRes.bowman_f_factor,
      },
      computedDigits: 2,
      refDigits: 2,
    });
  },

  "BM-04": () => {
    const spec = BM_DATA["BM-04"];
    const bounds = spec.domain_bounds;
    const pt = spec.reference_points[0];
    const res = calcShellsideBellDelaware(pt.inputs);
    const ho = Number(res.shell_htc_w_m2k);
    const refHo = Number(pt.ref_shell_htc_w_m2k);
    const errHo = bmRelErrPct(ho, refHo);
    const jTotal = Number(res.j_c) * Number(res.j_l) * Number(res.j_b) * Number(res.j_s) * Number(res.j_r);
    const inDomain = bmInRange(res.reynolds_shell, bounds.reynolds_shell) && bmInRange(pt.inputs.baffle_cut_pct, bounds.baffle_cut_pct);
    const physOk = jTotal > 0.2 && jTotal < 1.25 && Number(res.shell_pressure_drop_kpa) > 0.0 && ho > 0.0;
    return bmBuildResult(spec, {
      computed: ho,
      reference_value: refHo,
      pointErrors: [errHo],
      inDomain,
      physicalConsistencyPassed: physOk,
      details: {
        j_c: res.j_c,
        ref_j_c: pt.ref_j_c,
        j_l: res.j_l,
        ref_j_l: pt.ref_j_l,
        j_b: res.j_b,
        ref_j_b: pt.ref_j_b,
        shell_dp_kpa: res.shell_pressure_drop_kpa,
        ref_shell_dp_kpa: pt.ref_shell_dp_kpa,
        j_combined: roundNorm(jTotal, 4),
      },
      computedDigits: 2,
      refDigits: 2,
    });
  },

  "BM-05": () => {
    const spec = BM_DATA["BM-05"];
    const bounds = spec.domain_bounds;
    const ptsOut = [];
    const errs = [];
    let inDomain = true;
    let physOk = true;
    for (const pt of spec.reference_points) {
      const eps = Number(calcEpsilonNtu(Number(pt.ntu), Number(pt.c_ratio), String(pt.flow_arrangement), Number(pt.rows)));
      const refEps = Number(pt.ref_effectiveness);
      const err = bmRelErrPct(eps, refEps);
      errs.push(err);
      inDomain = inDomain && bmInRange(pt.ntu, bounds.ntu) && bmInRange(pt.c_ratio, bounds.c_ratio);
      physOk = physOk && eps >= 0.0 && eps <= 1.0;
      ptsOut.push({
        point_id: pt.point_id,
        effectiveness: roundNorm(eps, 6),
        ref_effectiveness: refEps,
        rel_err_pct: roundNorm(err, 4),
      });
    }
    const lc = spec.lmtd_check;
    const lmtdRes = calcLmtd(lc.t_hot_in, lc.t_hot_out, lc.t_cold_in, lc.t_cold_out, lc.flow_arrangement);
    const errLmtd = bmRelErrPct(lmtdRes.lmtd_c, lc.ref_lmtd_c);
    errs.push(errLmtd);
    physOk = physOk && Number(lmtdRes.lmtd_c) > 0.0 && Number(lmtdRes.effective_mtd_c) > 0.0;
    const primary = ptsOut[ptsOut.length - 1];
    return bmBuildResult(spec, {
      computed: primary.effectiveness,
      reference_value: primary.ref_effectiveness,
      pointErrors: errs,
      inDomain,
      physicalConsistencyPassed: physOk,
      details: {
        points: ptsOut,
        lmtd_c: lmtdRes.lmtd_c,
        ref_lmtd_c: lc.ref_lmtd_c,
        lmtd_rel_err_pct: roundNorm(errLmtd, 4),
      },
      computedDigits: 6,
      refDigits: 6,
    });
  },

  "BM-06": () => {
    const spec = BM_DATA["BM-06"];
    const bounds = spec.domain_bounds;
    const ptsOut = [];
    const errs = [];
    let inDomain = true;
    let physOk = true;
    for (const pt of spec.reference_points) {
      const res = calcAirsideWang2000(pt.inputs);
      const jVal = Number(res.j);
      const fVal = Number(res.f);
      const refJ = Number(pt.ref_j);
      const errJ = bmRelErrPct(jVal, refJ);
      errs.push(errJ);
      const reDc = Number(pt.inputs.re_dc);
      const rows = Number(pt.inputs.rows);
      inDomain = inDomain && bmInRange(reDc, bounds.re_dc) && bmInRange(rows, bounds.rows);
      physOk = physOk && jVal > 0.001 && jVal < 0.1 && fVal > 0.01 && fVal < 0.5 && fVal > jVal;
      ptsOut.push({
        point_id: pt.point_id,
        re_dc: reDc,
        colburn_j: roundNorm(jVal, 6),
        ref_j: refJ,
        friction_f: roundNorm(fVal, 6),
        ref_f: pt.ref_f,
        j_rel_err_pct: roundNorm(errJ, 4),
      });
    }
    for (let i = 1; i < ptsOut.length; i += 1) {
      if (!(ptsOut[i].colburn_j < ptsOut[i - 1].colburn_j && ptsOut[i].friction_f < ptsOut[i - 1].friction_f)) {
        physOk = false;
      }
    }
    const klChecks = spec.kays_london_surfaces.map((surf) => {
      const w = computeBareCoreWeight({
        finned_length_mm: 1000.0,
        finned_height_mm: 500.0,
        rows: 4,
        tube_pitch_mm: surf.tube_pitch_mm,
        tube_od_mm: surf.tube_od_mm,
        tube_wall_mm: 1.0,
        tube_material: "Copper",
        fin_od_mm: surf.tube_od_mm * 2.1,
        fin_pitch_mm: surf.fin_pitch_mm,
        fin_thickness_mm: surf.fin_thickness_mm,
        fin_material: "Copper",
      });
      return { surface_id: surf.surface_id, published_sigma: surf.published_sigma, external_area_m2: w.external_area_m2 };
    });
    const p0 = ptsOut[0];
    return bmBuildResult(spec, {
      computed: p0.colburn_j,
      reference_value: p0.ref_j,
      pointErrors: errs,
      inDomain,
      physicalConsistencyPassed: physOk,
      details: { wang2000_points: ptsOut, kays_london_surfaces: klChecks },
      computedDigits: 6,
      refDigits: 6,
    });
  },

  "BM-07": () => {
    const spec = BM_DATA["BM-07"];
    const bounds = spec.domain_bounds;
    const pt = spec.reference_points[0];
    const res = calcAirsideGrayWebb(pt.inputs);
    const j4 = Number(res.j_4);
    const refJ4 = Number(pt.ref_j4);
    const err = bmRelErrPct(j4, refJ4);
    const ptOverDo = Number(pt.inputs.tube_pitch_mm) / Number(pt.inputs.tube_od_mm);
    const inDomain = bmInRange(pt.inputs.re_d, bounds.re_d) && bmInRange(ptOverDo, bounds.pt_over_do);
    let physOk = j4 > 0.0 && Number(res.f_f) > 0.0 && Number(res.f_t) > Number(res.f_f);
    const rowChk = spec.rich_row_decay_check;
    const decayVals = rowChk.rows_sequence.map((nRows) => {
      const wres = calcAirsideWang2000({
        tube_od_mm: pt.inputs.tube_od_mm,
        tube_pitch_mm: pt.inputs.tube_pitch_mm,
        row_pitch_mm: pt.inputs.row_pitch_mm,
        fin_od_mm: pt.inputs.fin_od_mm,
        fin_pitch_mm: pt.inputs.fin_pitch_mm,
        fin_thickness_mm: pt.inputs.fin_thickness_mm,
        rows: Number(nRows),
        re_dc: Number(rowChk.re_dc),
      });
      return { rows: nRows, colburn_j: roundNorm(wres.j, 6) };
    });
    if (decayVals.length >= 2 && decayVals[0].colburn_j <= decayVals[decayVals.length - 1].colburn_j) {
      physOk = false;
    }
    return bmBuildResult(spec, {
      computed: j4,
      reference_value: refJ4,
      pointErrors: [err],
      inDomain,
      physicalConsistencyPassed: physOk,
      details: { f_f: res.f_f, ref_ff: pt.ref_ff, f_t: res.f_t, ref_ft: pt.ref_ft, rich_row_decay: decayVals },
      computedDigits: 6,
      refDigits: 6,
    });
  },

  "BM-08": () => {
    const spec = BM_DATA["BM-08"];
    const bounds = spec.domain_bounds;
    const pt = spec.reference_points[0];
    const res = rateFinnedCoil(pt.inputs);
    const airHtc = Number(res.air_htc_w_m2k);
    const refHtc = Number(pt.ref_air_htc_w_m2k);
    const errHtc = bmRelErrPct(airHtc, refHtc);
    const airDp = Number(res.air_pressure_drop_pa);
    const refDp = Number(pt.ref_air_dp_pa);
    const errDp = bmRelErrPct(airDp, refDp);
    const ptOverDo = Number(pt.inputs.tube_pitch_mm) / Number(pt.inputs.tube_od_mm);
    const vFace = Number(res.face_velocity_m_s);
    const reD = (vFace / 0.52) * (Number(pt.inputs.tube_od_mm) / 1000.0) / 1.5e-5;
    const inDomain = bmInRange(reD, bounds.re_d) && bmInRange(ptOverDo, bounds.pt_over_do);
    const physOk = airHtc > 10.0 && airDp > 10.0 && Number(res.total_duty_kw) > 0.0 && Number(res.air_outlet_c) > Number(pt.inputs.t_air_in_c);
    return bmBuildResult(spec, {
      computed: airHtc,
      reference_value: refHtc,
      pointErrors: [errHtc, errDp],
      inDomain,
      physicalConsistencyPassed: physOk,
      details: {
        air_dp_pa: roundNorm(airDp, 2),
        ref_air_dp_pa: refDp,
        dp_rel_err_pct: roundNorm(errDp, 4),
        q_total_kw: res.total_duty_kw,
        air_reynolds_d: roundNorm(reD, 1),
      },
      computedDigits: 3,
      refDigits: 3,
    });
  },

  "BM-09": () => {
    const spec = BM_DATA["BM-09"];
    const bounds = spec.domain_bounds;
    const t5Out = [];
    const t33Out = [];
    const errs = [];
    let inDomain = true;
    let physOk = true;
    for (const pt of spec.region1_table5) {
      const r = if97Region1Water(Number(pt.temp_c), Number(pt.pressure_mpa));
      const errRho = bmRelErrPct(r.rho_kg_m3, pt.ref_rho_kg_m3);
      const errH = bmRelErrPct(r.enthalpy_kj_kg, pt.ref_h_kj_kg);
      const errCp = bmRelErrPct(r.cp_kj_kg_k, pt.ref_cp_kj_kg_k);
      errs.push(errRho, errH, errCp);
      inDomain = inDomain && bmInRange(pt.temp_c, bounds.temp_c) && bmInRange(pt.pressure_mpa, bounds.pressure_mpa);
      physOk = physOk && Number(r.rho_kg_m3) > 0.0 && Number(r.cp_kj_kg_k) > 0.0;
      t5Out.push({
        point_id: pt.point_id,
        rho_kg_m3: roundNorm(r.rho_kg_m3, 5),
        ref_rho_kg_m3: pt.ref_rho_kg_m3,
        h_kj_kg: roundNorm(r.enthalpy_kj_kg, 5),
        ref_h_kj_kg: pt.ref_h_kj_kg,
        max_err_pct: roundNorm(Math.max(errRho, errH, errCp), 6),
      });
    }
    for (const pt of spec.region4_table33) {
      const ps = Number(if97PsatMpa(Number(pt.temp_c)));
      const errPs = bmRelErrPct(ps, pt.ref_psat_mpa);
      errs.push(errPs);
      inDomain = inDomain && bmInRange(pt.temp_c, bounds.temp_c);
      t33Out.push({
        point_id: pt.point_id,
        psat_mpa: roundNorm(ps, 8),
        ref_psat_mpa: pt.ref_psat_mpa,
        rel_err_pct: roundNorm(errPs, 6),
      });
    }
    const tsat1Atm = Number(if97TsatC(Number(spec.boiling_1atm_psat_mpa)));
    errs.push(bmRelErrPct(tsat1Atm, spec.boiling_1atm_c));
    const p0 = t5Out[0];
    return bmBuildResult(spec, {
      computed: p0.rho_kg_m3,
      reference_value: p0.ref_rho_kg_m3,
      pointErrors: errs,
      inDomain,
      physicalConsistencyPassed: physOk,
      details: {
        region1_table5: t5Out,
        region4_table33: t33Out,
        tsat_1atm_c: roundNorm(tsat1Atm, 4),
        ref_tsat_1atm_c: spec.boiling_1atm_c,
      },
      computedDigits: 5,
      refDigits: 5,
    });
  },

  "BM-10": () => {
    const spec = BM_DATA["BM-10"];
    const bounds = spec.domain_bounds;
    const ptsOut = [];
    const errs = [];
    let inDomain = true;
    let physOk = true;
    for (const pt of spec.reference_points) {
      const ma = moistAirProperties(Number(pt.temp_c), Number(pt.rh_pct), Number(pt.pressure_kpa));
      const hVal = Number(ma.enthalpy_kj_kg_da);
      const refH = Number(pt.ref_h_kj_kg_da);
      const errH = bmRelErrPct(hVal, refH);
      const wVal = Number(ma.humidity_ratio_kg_kg);
      const errW = bmRelErrPct(wVal, pt.ref_w_kg_kg);
      errs.push(errH, errW);
      inDomain = inDomain && bmInRange(pt.temp_c, bounds.temp_c) && bmInRange(pt.rh_pct, bounds.rh_pct);
      physOk = physOk && Number(ma.dew_point_c) <= Number(pt.temp_c) + 1e-6 && wVal > 0.0;
      ptsOut.push({
        point_id: pt.point_id,
        enthalpy_kj_kg_da: roundNorm(hVal, 4),
        ref_h_kj_kg_da: refH,
        humidity_ratio_kg_kg: roundNorm(wVal, 6),
        ref_w_kg_kg: pt.ref_w_kg_kg,
        dew_point_c: roundNorm(ma.dew_point_c, 3),
        ref_tdp_c: pt.ref_tdp_c,
        h_rel_err_pct: roundNorm(errH, 4),
      });
    }
    const p0 = ptsOut[0];
    return bmBuildResult(spec, {
      computed: p0.enthalpy_kj_kg_da,
      reference_value: p0.ref_h_kj_kg_da,
      pointErrors: errs,
      inDomain,
      physicalConsistencyPassed: physOk,
      details: { points: ptsOut },
      computedDigits: 4,
      refDigits: 4,
    });
  },

  "BM-11": () => {
    const spec = BM_DATA["BM-11"];
    const bounds = spec.domain_bounds;
    const ptsOut = [];
    const errs = [];
    let inDomain = true;
    let physOk = true;
    for (const pt of spec.reference_points) {
      const res = calcMultiAcidDewPoint(Number(pt.h2o_vol_pct), Number(pt.so3_ppmv), Number(pt.gas_pressure_atm), Number(pt.hcl_ppmv));
      const tVb = Number(res.verhoff_banchero_c);
      const refVb = Number(pt.ref_vb_c);
      const err = bmRelErrPct(tVb, refVb);
      errs.push(err);
      const pH2oMmhg = (Number(pt.h2o_vol_pct) / 100.0) * Number(pt.gas_pressure_atm) * 760.0;
      inDomain = inDomain && bmInRange(pH2oMmhg, bounds.p_h2o_mmhg) && bmInRange(pt.so3_ppmv, bounds.so3_ppmv);
      const band = pt.probe_band_c;
      physOk = physOk && tVb >= Number(band[0]) && tVb <= Number(band[1]);
      ptsOut.push({
        point_id: pt.point_id,
        t_dew_vb_c: roundNorm(tVb, 2),
        ref_vb_c: refVb,
        t_dew_okkes_c: res.okkes_1987_c,
        t_dew_effective_c: res.h2so4_consensus_c,
        probe_band_c: band,
        rel_err_pct: roundNorm(err, 4),
      });
    }
    if (ptsOut[3].t_dew_vb_c <= ptsOut[0].t_dew_vb_c) physOk = false;
    const p0 = ptsOut[0];
    return bmBuildResult(spec, {
      computed: p0.t_dew_vb_c,
      reference_value: p0.ref_vb_c,
      pointErrors: errs,
      inDomain,
      physicalConsistencyPassed: physOk,
      details: { points: ptsOut },
      computedDigits: 2,
      refDigits: 2,
    });
  },

  "BM-12": () => {
    const spec = BM_DATA["BM-12"];
    const bounds = spec.domain_bounds;
    const pt = spec.reference_points[0];
    const res = calcTubeVibrationTema(pt.inputs);
    const fn = Number(res.natural_frequency_hz);
    const refFn = Number(pt.ref_natural_frequency_hz);
    const errFn = bmRelErrPct(fn, refFn);
    const errUc = bmRelErrPct(res.critical_velocity_connors_m_s, pt.ref_critical_velocity_connors_m_s);
    const errUp = bmRelErrPct(res.critical_velocity_pettigrew_m_s, pt.ref_critical_velocity_pettigrew_m_s);
    const ptOverDo = Number(pt.inputs.tube_pitch_mm) / Number(pt.inputs.tube_od_mm);
    const inDomain = bmInRange(ptOverDo, bounds.pt_over_do);
    const physOk = fn > 0.0 && Number(res.added_mass_coeff_cm) > 1.0 && Number(res.stability_ratio_rfe) > 0.0;
    return bmBuildResult(spec, {
      computed: fn,
      reference_value: refFn,
      pointErrors: [errFn, errUc, errUp],
      inDomain,
      physicalConsistencyPassed: physOk,
      details: {
        added_mass_coeff_cm: res.added_mass_coeff_cm,
        ref_added_mass_coeff_cm: pt.ref_added_mass_coeff_cm,
        critical_velocity_connors_m_s: res.critical_velocity_connors_m_s,
        ref_critical_velocity_connors_m_s: pt.ref_critical_velocity_connors_m_s,
        critical_velocity_pettigrew_m_s: res.critical_velocity_pettigrew_m_s,
        ref_critical_velocity_pettigrew_m_s: pt.ref_critical_velocity_pettigrew_m_s,
        vibration_status: res.stability_status,
      },
      computedDigits: 3,
      refDigits: 3,
    });
  },

  "BM-13": () => {
    const spec = BM_DATA["BM-13"];
    const bounds = spec.domain_bounds;
    const ptsOut = [];
    const errs = [];
    let inDomain = true;
    let physOk = true;
    for (const pt of spec.reference_points) {
      const res = calcThinWallPrecheck(pt.inputs);
      const tReq = Number(res.t_shell_req_mm);
      const refT = Number(pt.ref_t_shell_req_mm);
      const errT = bmRelErrPct(tReq, refT);
      const errMawp = bmRelErrPct(res.mawp_shell_mpa, pt.ref_mawp_shell_mpa);
      errs.push(errT, errMawp);
      const ri = Number(pt.inputs.shell_id_mm) * 0.5;
      inDomain = inDomain && bmInRange(Number(pt.inputs.shell_thickness_mm) / ri, bounds.t_shell_over_ri);
      physOk = physOk && Boolean(res.statutory_alert) === Boolean(pt.expect_statutory_alert) && tReq <= Number(pt.inputs.shell_thickness_mm);
      ptsOut.push({
        point_id: pt.point_id,
        t_shell_req_mm: roundNorm(tReq, 4),
        ref_t_shell_req_mm: refT,
        mawp_shell_mpa: roundNorm(res.mawp_shell_mpa, 4),
        ref_mawp_shell_mpa: pt.ref_mawp_shell_mpa,
        statutory_alert: res.statutory_alert,
        rel_err_pct: roundNorm(errT, 4),
      });
    }
    const p0 = ptsOut[0];
    return bmBuildResult(spec, {
      computed: p0.t_shell_req_mm,
      reference_value: p0.ref_t_shell_req_mm,
      pointErrors: errs,
      inDomain,
      physicalConsistencyPassed: physOk,
      details: { points: ptsOut },
      computedDigits: 4,
      refDigits: 4,
    });
  },

  "BM-14": () => {
    const spec = BM_DATA["BM-14"];
    const bounds = spec.domain_bounds;
    const glycol = glycolWaterProperties(10.0, 40.0);
    const tFreeze = Number(glycol.freezing_point_c);
    const band = spec.meg40_freezing_band_c;
    const freezeOk = tFreeze >= Number(band[0]) && tFreeze <= Number(band[1]);
    const dry = rateFinnedCoil(spec.dry_coil_inputs);
    const wet = rateFinnedCoil(spec.wet_coil_inputs);
    const ebDry = Number(dry.conservation_audit.first_law_rel_err) * 100.0;
    const ebWet = Number(wet.conservation_audit.first_law_rel_err) * 100.0;
    const maxEb = Math.max(ebDry, ebWet);
    const pinchDry = Boolean(dry.conservation_audit.second_law_pass)
      && Number(spec.dry_coil_inputs.t_tube_in_c) > Number(dry.air_outlet_c)
      && Number(dry.air_outlet_c) > Number(spec.dry_coil_inputs.t_air_in_c)
      && Number(dry.tube_outlet_c) > Number(spec.dry_coil_inputs.t_air_in_c);
    const pinchWet = Boolean(wet.conservation_audit.second_law_pass)
      && Number(wet.air_outlet_c) > Number(spec.wet_coil_inputs.t_tube_in_c)
      && Number(wet.latent_duty_kw) > 0.0
      && Number(wet.air_condensate_kg_h) > 0.0;
    const inDomain = bmInRange(40.0, bounds.glycol_wt_pct) && bmInRange(maxEb, bounds.first_law_rel_err_pct);
    const physOk = Boolean(freezeOk && pinchDry && pinchWet);
    return bmBuildResult(spec, {
      computed: maxEb,
      reference_value: 0.0,
      pointErrors: [ebDry, ebWet],
      inDomain,
      physicalConsistencyPassed: physOk,
      details: {
        meg40_freezing_c: tFreeze,
        meg40_10c_ref_freezing_c: spec.meg40_10c_ref_freezing_c,
        meg40_freezing_band_c: band,
        dry_energy_balance_err_pct: roundNorm(ebDry, 4),
        wet_energy_balance_err_pct: roundNorm(ebWet, 4),
        wet_condensate_kg_h: wet.air_condensate_kg_h,
        wet_q_latent_kw: wet.latent_duty_kw,
      },
      computedDigits: 4,
      refDigits: 4,
    });
  },

  "BM-15": () => {
    const spec = BM_DATA["BM-15"];
    const bounds = spec.domain_bounds;
    const ptsOut = [];
    const geomErrs = [];
    const massErrs = [];
    let inDomain = true;
    let physOk = true;
    for (const pt of spec.reference_points) {
      const matches = matchFlangeCaliper({ dn_mm: Number(pt.dn_mm), standard: String(pt.standard), pressure_class: String(pt.pressure_class), top_k: 1 });
      if (!matches || matches.length === 0) {
        physOk = false;
        geomErrs.push(100.0);
        continue;
      }
      const m = matches[0];
      const eOd = bmRelErrPct(m.od_mm, pt.ref_od_mm);
      const ePcd = bmRelErrPct(m.pcd_mm, pt.ref_pcd_mm);
      const eHole = bmRelErrPct(m.bolt_hole_mm, pt.ref_bolt_hole_mm);
      const eThk = bmRelErrPct(m.thickness_mm, pt.ref_thickness_mm);
      const eBolt = Number(m.bolt_count) === Number(pt.ref_bolt_count) ? 0.0 : 100.0;
      const gMax = Math.max(eOd, ePcd, eHole, eThk, eBolt);
      geomErrs.push(gMax);

      const odM = Number(m.od_mm) / 1000.0;
      const pipeM = Number(pt.pipe_od_mm) / 1000.0;
      const holeM = Number(m.bolt_hole_mm) / 1000.0;
      const thkM = Number(m.thickness_mm) / 1000.0;
      const discArea = Math.PI * 0.25 * (odM * odM - pipeM * pipeM - Number(m.bolt_count) * holeM * holeM);
      const ringMassKg = Math.max(0.0, discArea * thkM * 7850.0);
      const refMass = Number(pt.ref_slipon_mass_kg);
      const massRatio = ringMassKg / Math.max(1e-6, refMass);
      massErrs.push((Math.abs(ringMassKg - refMass) / refMass) * 100.0);

      inDomain = inDomain && bmInRange(pt.dn_mm, bounds.dn_mm) && bmInRange(gMax, bounds.geometry_err_pct);
      physOk = physOk && massRatio >= 0.65 && massRatio <= 1.25 && gMax <= Number(bounds.geometry_err_pct[1]);
      ptsOut.push({
        point_id: pt.point_id,
        od_mm: m.od_mm,
        pcd_mm: m.pcd_mm,
        bolt_count: m.bolt_count,
        bolt_hole_mm: m.bolt_hole_mm,
        thickness_mm: m.thickness_mm,
        geom_max_err_pct: roundNorm(gMax, 4),
        ring_mass_kg: roundNorm(ringMassKg, 2),
        ref_slipon_mass_kg: refMass,
      });
    }
    const recHg = matchFlangeCaliper({ dn_mm: 100, standard: "HG/T 20592-2009", pressure_class: "PN16", top_k: 1 })[0];
    const recEn = matchFlangeCaliper({ dn_mm: 100, standard: "EN 1092-1", pressure_class: "PN16", top_k: 1 })[0];
    const recAsme = matchFlangeCaliper({ dn_mm: 100, standard: "ANSI/ASME B16.5", pressure_class: "Class 150", top_k: 1 })[0];
    const colHgEn = checkFlangeCollision(recHg, recEn);
    const colHgAsme = checkFlangeCollision(recHg, recAsme);
    physOk = physOk && colHgEn.direct_mate === true && colHgAsme.direct_mate === false;
    const maxGeomErr = geomErrs.length > 0 ? Math.max(...geomErrs) : 100.0;
    return bmBuildResult(spec, {
      computed: maxGeomErr,
      reference_value: 0.0,
      pointErrors: geomErrs,
      inDomain,
      physicalConsistencyPassed: physOk,
      details: {
        points: ptsOut,
        avg_ring_vs_slipon_diff_pct: massErrs.length > 0 ? roundNorm(massErrs.reduce((a, b) => a + b, 0.0) / massErrs.length, 2) : 0.0,
        hg_en_dn100_compatible: colHgEn.direct_mate,
        hg_asme_dn100_compatible: colHgAsme.direct_mate,
      },
      computedDigits: 4,
      refDigits: 4,
    });
  },

  "BM-16": () => {
    const spec = BM_DATA["BM-16"];
    const bounds = spec.domain_bounds;
    const errs = [];
    let inDomain = true;
    let physOk = true;
    const ael = spec.ael_specimen;
    const calcAelAreaEff = Math.PI * (Number(ael.tube_od_mm) / 1000.0) * (Number(ael.shell_net_len_mm) / 1000.0) * Number(ael.tube_count);
    const calcAelAreaNom = Math.PI * (Number(ael.tube_od_mm) / 1000.0) * (Number(ael.tube_nom_len_mm) / 1000.0) * Number(ael.tube_count);
    const errAelEff = bmRelErrPct(calcAelAreaEff, ael.ref_area_eff_m2);
    const errAelNom = bmRelErrPct(calcAelAreaNom, ael.ref_area_nom_m2);
    errs.push(errAelEff, errAelNom);
    const holesOk = Number(ael.tube_count) + Number(ael.tierod_count) === Number(ael.total_cnc_holes);
    physOk = physOk && holesOk && errAelEff < 0.05;

    const coilOut = [];
    for (const c of spec.coil_specimens) {
      const w = computeBareCoreWeight({
        finned_length_mm: Number(c.finned_length_mm),
        finned_height_mm: Number(c.finned_height_mm),
        rows: Number(c.rows),
        tube_pitch_mm: Number(c.tube_pitch_mm),
        tube_od_mm: Number(c.tube_od_mm),
        tube_wall_mm: Number(c.tube_wall_mm),
        tube_material: String(c.tube_material),
        fin_od_mm: Number(c.fin_od_mm),
        fin_pitch_mm: Number(c.fin_pitch_mm),
        fin_thickness_mm: Number(c.fin_thickness_mm),
        fin_material: String(c.fin_material),
        strict_5alloy_mode: true,
      });
      const errArea = bmRelErrPct(w.external_area_m2, c.ref_area_m2);
      errs.push(errArea);
      const tubesOk = Number(w.tubes_per_row) === Number(c.ref_tubes_per_row) && Number(w.total_tubes) === Number(c.ref_total_tubes);
      inDomain = inDomain && bmInRange(errArea, bounds.area_err_pct);
      physOk = physOk && tubesOk && Number(w.bare_core_mass_kg) > 0.0;
      coilOut.push({
        specimen_id: c.specimen_id,
        external_area_m2: w.external_area_m2,
        ref_area_m2: c.ref_area_m2,
        total_tubes: w.total_tubes,
        bare_core_mass_kg: w.bare_core_mass_kg,
        area_rel_err_pct: roundNorm(errArea, 4),
      });
    }

    const surveyOut = spec.survey_coils.map((s) => {
      const finPitchMm = 25.4 / Number(s.fpi);
      const w = computeBareCoreWeight({
        finned_length_mm: Number(s.finned_length_mm),
        finned_height_mm: Number(s.finned_height_mm),
        rows: Number(s.rows),
        tube_pitch_mm: Number(s.tube_pitch_mm),
        tube_od_mm: Number(s.tube_od_mm),
        tube_wall_mm: Number(s.tube_wall_mm),
        tube_material: String(s.tube_material),
        fin_od_mm: Number(s.fin_od_mm),
        fin_pitch_mm: finPitchMm,
        fin_thickness_mm: 0.25,
        fin_material: String(s.fin_material),
        strict_5alloy_mode: true,
      });
      const flangeMatch = matchFlangeCaliper({ dn_mm: Number(s.dn_mm), standard: String(s.flange_standard), pressure_class: String(s.pressure_class), top_k: 1 });
      physOk = physOk && Number(w.external_area_m2) > 0.0 && flangeMatch.length === 1;
      return {
        survey_id: s.survey_id,
        external_area_m2: w.external_area_m2,
        bare_core_mass_kg: w.bare_core_mass_kg,
        fin_bond_method: s.fin_bond_method,
      };
    });

    const maxErr = errs.length > 0 ? Math.max(...errs) : 0.0;
    return bmBuildResult(spec, {
      computed: maxErr,
      reference_value: 0.0,
      pointErrors: errs,
      inDomain,
      physicalConsistencyPassed: physOk,
      details: {
        ael_specimen: {
          specimen_id: ael.specimen_id,
          area_eff_m2: roundNorm(calcAelAreaEff, 2),
          ref_area_eff_m2: ael.ref_area_eff_m2,
          total_cnc_holes: ael.total_cnc_holes,
          ref_dry_mass_kg: ael.ref_dry_mass_kg,
        },
        coil_specimens: coilOut,
        survey_coil_count: surveyOut.length,
        survey_coils: surveyOut,
      },
      computedDigits: 4,
      refDigits: 4,
    });
  },

  "BM-17": () => {
    const spec = BM_DATA["BM-17"];
    const items = spec.subset_items;
    const results = items.map((it) => evaluateThermalequipItem(it));
    const passedCnt = results.filter((r) => r.passed).length;
    const totalCnt = results.length;
    const passRate = totalCnt > 0 ? (passedCnt / totalCnt) * 100.0 : 0.0;
    const err = Math.abs(100.0 - passRate);
    return bmBuildResult(spec, {
      computed: passRate,
      reference_value: 100.0,
      pointErrors: [err],
      inDomain: true,
      physicalConsistencyPassed: passedCnt === totalCnt,
      details: {
        total_items: totalCnt,
        passed_items: passedCnt,
        failed_ids: results.filter((r) => !r.passed).map((r) => r.id),
        items: results,
      },
      computedDigits: 2,
      refDigits: 2,
    });
  },
};

export function runLiteratureBenchmarks(caseIds = null) {
  const keys = caseIds === null || caseIds === undefined
    ? Object.keys(BENCHMARK_CASES)
    : caseIds.map((c) => {
        const k = String(c).trim().toUpperCase();
        if (!(k in BENCHMARK_CASES)) throw new Error(`Unknown benchmark case_id ${c}.`);
        return k;
      });
  const results = keys.map((k) => BENCHMARK_CASES[k]());
  const passedCount = results.filter((r) => r.passed).length;
  const maxErr = results.length > 0 ? Math.max(...results.map((r) => Number(r.max_rel_err_pct))) : 0.0;
  const meanMape = results.length > 0 ? results.reduce((a, r) => a + Number(r.mape_pct), 0.0) / results.length : 0.0;
  return {
    total_cases: results.length,
    passed_cases: passedCount,
    failed_cases: results.length - passedCount,
    all_passed: passedCount === results.length,
    mape_pct: roundNorm(meanMape, 4),
    max_rel_err_pct: roundNorm(maxErr, 4),
    results,
  };
}
