/**
 * OpenHX-Studio Browser & Node ESM Engineering Kernel
 * Deterministic 1:1 parity mirror of src/open_hx/*.py (verified <= 1e-6)
 */

import { FLANGE_RECORDS } from "./flange_data.mjs";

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

const THERMAL_CONDUCTIVITY_W_MK = {
  copper: 390.0,
  "304": 16.2,
  "316l": 16.3,
  "20#": 50.0,
  "09crcusb": 46.0,
};

const TUBE_VELOCITY_LIMITS_M_S = {
  copper: [0.6, 1.8],
  "304": [0.8, 3.0],
  "316l": [0.8, 3.5],
  "20#": [0.8, 2.8],
  "09crcusb": [0.8, 2.8],
};

const CANON_MATERIAL_LOWER = {
  copper: "copper",
  tp2: "copper",
  cu: "copper",
  "紫铜": "copper",
  "304": "304",
  sus304: "304",
  s30408: "304",
  "316l": "316l",
  sus316l: "316l",
  s31603: "316l",
  "20#": "20#",
  "20#碳钢": "20#",
  carbon_steel_20: "20#",
  "09crcusb": "09crcusb",
  nd: "09crcusb",
  "nd钢": "09crcusb",
};

const CANON_MATERIAL_DISPLAY = {
  copper: "Copper",
  "304": "304",
  "316l": "316L",
  "20#": "20#",
  "09crcusb": "09CrCuSb",
};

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

function normalizeMaterialKey(val, name = "material") {
  if (typeof val !== "string" || !val.trim()) {
    throw new Error(`${name} must be a non-empty whitelist material string.`);
  }
  const key = val.trim().toLowerCase().replace(/\s+/g, "");
  if (key in CANON_MATERIAL_LOWER) {
    return CANON_MATERIAL_LOWER[key];
  }
  throw new Error(
    `Unsupported ${name} ${val}. Allowed whitelist: Copper/TP2/紫铜, 304, 316L, 20#/20#碳钢, 09CrCuSb/ND钢.`
  );
}

function canonMaterialDisplay(val, name = "material") {
  return CANON_MATERIAL_DISPLAY[normalizeMaterialKey(val, name)];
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

export const TUBE_DENSITIES_KG_M3 = {
  Copper: 8960.0,
  "304": 7930.0,
  "316L": 7980.0,
  "20#": 7850.0,
  "09CrCuSb": 7850.0,
};

export const FIN_DENSITIES_KG_M3 = {
  ...TUBE_DENSITIES_KG_M3,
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

function makeWarning(code, parameter, value, validRange, severity, message) {
  return {
    code,
    parameter,
    value: normZero(roundPy(Number(value), 6)),
    valid_range: [normZero(Number(validRange[0])), normZero(Number(validRange[1]))],
    severity,
    message,
  };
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
  const tCritK = 647.096;
  const tK = tC + 273.15;
  const trTerm = Math.max(1e-6, (tCritK - tK) / (tCritK - 373.15));
  return 2256.4 * Math.pow(trTerm, 0.378);
}

function saturatedVaporDensity(pAbsMpa, tSatC) {
  const tK = tSatC + 273.15;
  const zFac = Math.max(0.70, 1.0 - 0.022 * pAbsMpa);
  return (pAbsMpa * 1e6) / (zFac * 461.52 * tK);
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
    const effCf = Math.abs(1.0 - cr) < 1e-5
      ? ntuV / (1.0 + ntuV)
      : (1.0 - Math.exp(-ntuV * (1.0 - cr))) / (1.0 - cr * Math.exp(-ntuV * (1.0 - cr)));
    if (arr === "cross_counterflow") {
      if (rowsI === 1) return (1.0 / cr) * (1.0 - Math.exp(-cr * (1.0 - Math.exp(-ntuV))));
      if (rowsI === 2) return effCf * 0.945;
      if (rowsI === 3) return effCf * 0.980;
    }
    return effCf;
  }
  throw new Error(`Unsupported flow_arrangement: ${flowArrangement}`);
}

// === Psychrometrics ===
function buckSatVaporPressureKpa(tempC) {
  const t = requireFinite(tempC, "temp_c");
  return 0.61121 * Math.exp((18.678 - t / 234.5) * (t / (257.14 + t)));
}

function satHumidityRatio(tempC, pKpa, rhFrac = 1.0) {
  const pws = buckSatVaporPressureKpa(tempC);
  const pw = Math.min(pKpa * 0.95, rhFrac * pws);
  return 0.621945 * pw / Math.max(1e-6, pKpa - pw);
}

function moistAirEnthalpyKjKg(tempC, w) {
  return 1.006 * tempC + w * (2501.0 + 1.86 * tempC);
}

function dewPointFromPwKpa(pwKpa) {
  if (pwKpa <= 1e-9) return -60.0;
  const lnR = Math.log(pwKpa / 0.61121);
  const denom = 17.625 - lnR;
  if (denom <= 0.5) throw new Error("Water vapor partial pressure exceeds dew-point correlation validity bound.");
  return (243.04 * lnR) / denom;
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
function liquidProperties(tempC, glycolWtPct = 0.0) {
  const t = Math.max(-35.0, Math.min(140.0, requireFinite(tempC, "liquid_mean_temp_c")));
  const gRaw = requireFinite(glycolWtPct, "glycol_wt_pct");
  if (gRaw < 0.0 || gRaw > 60.0) throw new Error("glycol_wt_pct must be within [0, 60].");
  const g = gRaw / 100.0;
  const rhoW = t >= 4.0 ? 1000.0 - 0.0178 * Math.pow(t - 4.0, 1.7) : 999.8;
  const rho = rhoW * (1.0 - g) + (1113.0 - 0.72 * t) * g;
  const cp = 4.184 * (1.0 - 0.42 * g) + 0.0005 * t;
  const muW = 0.00179 / (1.0 + 0.03368 * t + 0.000221 * t * t);
  const mu = muW * Math.exp(g * (3.1 - 0.018 * Math.min(80.0, t)));
  const kW = 0.569 + 0.0018 * t - 6.5e-6 * t * t;
  const k = kW * (1.0 - 0.52 * g);
  const pr = (mu * cp * 1000.0) / k;
  const freezingC = g > 0.0 ? -0.35 * (g * 100.0) - 0.0085 * Math.pow(g * 100.0, 2) : 0.0;
  return {
    rho_kg_m3: rho,
    cp_kj_kg_k: cp,
    mu_pa_s: mu,
    k_w_mk: k,
    prandtl: pr,
    freezing_point_c: roundPy(freezingC, 1),
  };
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
}) {
  const matKey = normalizeMaterialKey(tube_material, "tube_material");

  if (typeof friction_model !== "string") throw new Error("friction_model must be a string.");
  const fModel = friction_model.trim().toLowerCase();
  if (!["petukhov", "haaland", "colebrook"].includes(fModel)) {
    throw new Error(`Unsupported friction_model ${friction_model}; expected petukhov|haaland|colebrook.`);
  }
  if (typeof apply_entrance_factor !== "boolean") {
    throw new Error("apply_entrance_factor must be a boolean.");
  }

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
  const props = liquidProperties(liquid_mean_temp_c, glycol_wt_pct);
  const qM3S = qM3h / 3600.0;
  const [vMin, vMax] = TUBE_VELOCITY_LIMITS_M_S[matKey];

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
      nuI = laminarNu(reI, passLenM, prI);
      regime = "LAMINAR_LOW_HTC_RISK";
    } else if (reI < 4000.0) {
      const alpha = (reI - 2300.0) / 1700.0;
      const fLam2300 = 64.0 / 2300.0;
      const nuLam2300 = laminarNu(2300.0, passLenM, prI);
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

  const validityWarnings = [];
  if (reRaw < 2300.0) {
    validityWarnings.push(makeWarning(
      "RE_LOW_LAMINAR",
      "reynolds_inside",
      reRaw,
      [3000.0, 5000000.0],
      "WARN",
      `Tube-side Reynolds number ${reRaw.toFixed(1)} < 2300 (laminar regime; Gnielinski correlation requires turbulent flow).`
    ));
  } else if (reRaw < 3000.0) {
    validityWarnings.push(makeWarning(
      "RE_TRANSITIONAL",
      "reynolds_inside",
      reRaw,
      [3000.0, 5000000.0],
      "WARN",
      `Tube-side Reynolds number ${reRaw.toFixed(1)} is in transitional zone [2300, 3000) below Gnielinski Re >= 3000 bound.`
    ));
  } else if (reRaw > 5.0e6) {
    validityWarnings.push(makeWarning(
      "RE_HIGH_OUT_OF_RANGE",
      "reynolds_inside",
      reRaw,
      [3000.0, 5000000.0],
      "WARN",
      `Tube-side Reynolds number ${reRaw.toFixed(1)} exceeds Gnielinski upper bound 5e6.`
    ));
  }
  if (prRaw < 0.5 || prRaw > 2000.0) {
    validityWarnings.push(makeWarning(
      "PR_OUT_OF_RANGE",
      "prandtl",
      prRaw,
      [0.5, 2000.0],
      "WARN",
      `Tube-side Prandtl number ${prRaw.toFixed(2)} is outside Gnielinski valid range [0.5, 2000].`
    ));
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
}) {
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
    validityWarnings.push(makeWarning("GW_RE_OUT_OF_RANGE", "re_d", reV, [500.0, 24700.0], "WARN", `Air-side Re_d=${reV.toFixed(1)} is outside Gray-Webb (1986) valid range [500, 24700].`));
  }
  const ptDo = pt / od;
  if (ptDo < 1.97 || ptDo > 2.55) {
    validityWarnings.push(makeWarning("GW_PT_DO_OUT_OF_RANGE", "pt_over_do", ptDo, [1.97, 2.55], "WARN", `Transverse pitch ratio pt/do=${ptDo.toFixed(3)} is outside Gray-Webb valid range [1.97, 2.55].`));
  }
  const plDo = pl / od;
  if (plDo < 1.70 || plDo > 2.58) {
    validityWarnings.push(makeWarning("GW_PL_DO_OUT_OF_RANGE", "pl_over_do", plDo, [1.70, 2.58], "WARN", `Longitudinal pitch ratio pl/do=${plDo.toFixed(3)} is outside Gray-Webb valid range [1.70, 2.58].`));
  }
  const sfDo = sf / od;
  if (sfDo < 0.08 || sfDo > 0.64) {
    validityWarnings.push(makeWarning("GW_SF_DO_OUT_OF_RANGE", "sf_over_do", sfDo, [0.08, 0.64], "WARN", `Fin spacing ratio sf/do=${sfDo.toFixed(3)} is outside Gray-Webb valid range [0.08, 0.64].`));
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
} = {}) {
  if (typeof air_correlation !== "string" || typeof equipment_type !== "string") {
    throw new Error("air_correlation and equipment_type must be strings.");
  }
  const tKey = normalizeMaterialKey(tube_material, "tube_material");
  const fKey = normalizeMaterialKey(fin_material, "fin_material");
  const bondKey = normalizeFinBond(fin_bond_method);
  const corrKey = air_correlation.trim().toLowerCase();
  const eqKey = equipment_type.trim().toLowerCase();
  if (!["briggs_young", "gray_webb"].includes(corrKey)) {
    throw new Error(`Unsupported air_correlation ${air_correlation}; expected briggs_young|gray_webb.`);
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
  const cAirKwK = mDaKgS * (1.006 + 1.86 * wIn);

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
  const tK = airMeanC + 273.15;
  const rhoAir = 101325.0 / (287.058 * tK);
  const muAir = 1.716e-5 * Math.pow(tK / 273.15, 1.5) * (273.15 + 110.4) / (tK + 110.4);
  const kAir = 0.0241 * Math.pow(tK / 273.15, 0.82);
  const prAir = 0.71;

  const faceAreaM2 = lM * hM;
  const uFace = (vAir / 3600.0) / faceAreaM2;
  const effFinSpanM = Math.max(0.0, Math.min(dfM, ptM) - doM);
  const sigma = Math.max(0.12, 1.0 - (doM / ptM) - (effFinSpanM / ptM) * (tfM / pfM));
  const uMax = uFace / sigma;
  const reD = Math.max(100.0, rhoAir * uMax * doM / muAir);

  let hAir, dpAirPa;
  const airWarnings = [];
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
      cp_air_j_kg_k: 1006.0,
      finned_length_mm: fl,
      finned_height_mm: fh,
      tubes_per_row: tubesPerRow,
    });
    hAir = gw.air_htc_w_m2k;
    dpAirPa = gw.air_pressure_drop_pa;
    airWarnings.push(...gw.validity_warnings);
  } else {
    const nuA = 0.134 * Math.pow(reD, 0.681) * Math.pow(prAir, 1.0 / 3.0) * Math.pow(sfM / hfM, 0.200) * Math.pow(sfM / tfM, 0.1134);
    hAir = nuA * kAir / doM;
    const pDiagM = Math.hypot(ptM / 2.0, plM);
    const twoFRb = 18.93 * Math.pow(reD, -0.316) * Math.pow(ptM / doM, -0.927) * Math.pow(ptM / pDiagM, 0.515);
    dpAirPa = rowsI * twoFRb * rhoAir * uMax * uMax;

    if (reD < 1100.0 || reD > 18000.0) {
      airWarnings.push(makeWarning("BY_RE_OUT_OF_RANGE", "re_d", reD, [1100.0, 18000.0], "WARN", `Air-side Re_d=${reD.toFixed(1)} is outside Briggs-Young (1963) valid range [1100, 18000].`));
    }
    if ((pt / od) < 1.5 || (pt / od) > 4.0) {
      airWarnings.push(makeWarning("BY_PT_DO_OUT_OF_RANGE", "pt_over_do", pt / od, [1.5, 4.0], "WARN", `Pitch ratio pt/do=${(pt / od).toFixed(3)} is outside Briggs-Young valid range [1.5, 4.0].`));
    }
    if ((hfM / doM) < 0.1 || (hfM / doM) > 1.0) {
      airWarnings.push(makeWarning("BY_HF_DO_OUT_OF_RANGE", "hf_over_do", hfM / doM, [0.1, 1.0], "WARN", `Fin height ratio hf/do=${(hfM / doM).toFixed(3)} is outside Briggs-Young valid range [0.1, 1.0].`));
    }
  }

  const kFin = THERMAL_CONDUCTIVITY_W_MK[fKey];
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

  const kTube = THERMAL_CONDUCTIVITY_W_MK[tKey];
  const rWall = (doM * Math.log(doM / diM)) / (2.0 * kTube);
  const rInside = (doM / diM) * (0.9e-4 + 1.0 / Math.max(50.0, insideHtc));
  const invUo = (1.0 / (etaOverall * hAir)) + 1.8e-4 + finningRatio * (rcEff + rWall + rInside);
  const uOverall = 1.0 / invUo;
  const uaKwK = (uOverall * extAreaM2) / 1000.0;

  const isCooling = tTubeEff < tAir;
  const isWetCoil = isCooling && (tTubeEff < tDpIn - 0.5) && mode !== "saturated_steam";

  let eff, qTotalKw, qSensKw, qLatKw, tAirOut, tTubeOut, airCondKgH = 0.0, steamCondKgH = 0.0, regime;

  if (mode === "saturated_steam") {
    eff = 1.0 - Math.exp(-uaKwK / cAirKwK);
    qTotalKw = eff * cAirKwK * (tTubeEff - tAir);
    qSensKw = qTotalKw;
    qLatKw = 0.0;
    tAirOut = tAir + qTotalKw / cAirKwK;
    tTubeOut = tTubeEff;
    steamCondKgH = (qTotalKw * 3600.0) / steamProps.h_fg_kj_kg;
    regime = "SATURATED_STEAM_HEATING";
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

      for (let iter = 0; iter < 8; iter++) {
        const wSSat = satHumidityRatio(tS, pKpa, 1.0);
        const hSatS = moistAirEnthalpyKjKg(tS, wSSat);
        const dtS = Math.max(0.5, tS - tTubeEff);
        const cSat = Math.max(1.006, (hSatS - hSatT) / dtS);
        const cAirEff = mDaKgS * cSat;
        const cMinW = Math.min(cAirEff, cLiqKwK);
        const cMaxW = Math.max(cAirEff, cLiqKwK);
        const rAirWet = (1.0 / (etaOverall * hAir)) * (1.006 / cSat);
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
        [tAirOut, wOut] = solveWetOutletState(hOut, wIn, tTubeEff + 0.05, tAir, pKpa, 0.95);
        const tTubeOutTmp = tTubeEff + qTotalKw / cLiqKwK;
        if (flowArr === "parallelflow" && tTubeOutTmp >= tAirOut - 0.05) {
          let qLo = 0.0, qHi = qTotalKw;
          for (let b = 0; b < 30; b++) {
            const qm = 0.5 * (qLo + qHi);
            const [taM] = solveWetOutletState(hIn - qm / mDaKgS, wIn, tTubeEff + 0.05, tAir, pKpa, 0.95);
            const twM = tTubeEff + qm / cLiqKwK;
            if (taM - twM > 0.15) qLo = qm;
            else qHi = qm;
          }
          qTotalKw = qLo;
          hOut = hIn - qTotalKw / mDaKgS;
          [tAirOut, wOut] = solveWetOutletState(hOut, wIn, tTubeEff + 0.05, tAir, pKpa, 0.95);
        }
        tS = Math.max(tTubeEff + 0.5, 0.5 * (tTubeEff + tAirOut));
      }

      eff = effH;
      qSensKw = Math.min(qTotalKw, Math.max(0.0, mDaKgS * (1.006 + 1.86 * wIn) * (tAir - tAirOut)));
      qLatKw = Math.max(0.0, qTotalKw - qSensKw);
      tTubeOut = tTubeEff + qTotalKw / cLiqKwK;
      airCondKgH = Math.max(0.0, mDaKgS * (wIn - wOut) * 3600.0);
      dpAirPa *= 1.18;
      if (uFace > 2.6) {
        alerts.push(`CARRYOVER RISK: Wet-coil face velocity ${uFace.toFixed(2)} m/s > 2.6 m/s.`);
      }
      regime = "WET_DEHUMIDIFYING_COIL";
    }
  }

  const shr = qTotalKw > 0.0 ? Math.max(0.0, Math.min(1.0, qSensKw / qTotalKw)) : 1.0;
  if (eqKey === "preheater" && dpAirPa >= Math.min(100.0, maxAirDp) * 1000.0) {
    throw new Error(
      `PREHEATER_DP_EXCEEDS_100KPA: Preheater air-side pressure drop ${(dpAirPa / 1000.0).toFixed(2)} kPa >= ${Math.min(100.0, maxAirDp).toFixed(1)} kPa regulatory limit.`
    );
  }

  const allWarnings = [...airWarnings, ...(tubeside.validity_warnings || [])];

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
    alerts,
    validity_warnings: allWarnings,
  };
}

// === Multi-Acid Dew Point & Corrosion Selection ===
export function calcMultiAcidDewPoint(h2oVolPct, so3PpmVol, gasPressureAtm = 1.0, hclPpmv = 0.0) {
  const h2o = requireFinite(h2oVolPct, "h2o_vol_pct");
  const so3 = requireFinite(so3PpmVol, "so3_ppm_vol");
  const patm = requireFinite(gasPressureAtm, "gas_pressure_atm");
  const hcl = requireFinite(hclPpmv, "hcl_ppmv");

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

  let tVbC = null, tVbK = null, tOkkesC = null, tZnC = null, pSo3Mmhg = 0.0;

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
  }

  let tHclC = null;
  if (hcl > 0.0) {
    const pHclMmhg = (hcl / 1e6) * patm * 760.0;
    const lnHcl = Math.log(pHclMmhg);
    const invTHcl = 3.7368 - 0.1591 * lnH2o - 0.0326 * lnHcl + 0.00269 * lnH2o * lnHcl;
    if (invTHcl <= 0.0) throw new Error("Inputs outside Kiang (1981) HCl dew-point domain.");
    tHclC = roundPy(Math.max(tWaterDpC, 1000.0 / invTHcl - 273.15), 2);
  }

  return {
    verhoff_banchero_c: tVbC,
    verhoff_banchero_k: tVbK,
    okkes_1987_c: tOkkesC,
    zarenezhad_2009_c: tZnC,
    water_dew_point_c: roundPy(tWaterDpC, 2),
    hcl_dew_point_c: tHclC,
    p_h2o_mmhg: roundPy(pH2oMmhg, 4),
    p_so3_mmhg: roundPy(pSo3Mmhg, 6),
  };
}

export function selectCorrosionMaterial({
  h2o_vol_pct,
  so3_ppm_vol,
  coldest_wall_temp_c,
  gas_pressure_atm = 1.0,
  chloride_ppm = 0.0,
  hcl_ppmv = 0.0,
}) {
  const twall = requireFinite(coldest_wall_temp_c, "coldest_wall_temp_c");
  const clPpm = requireFinite(chloride_ppm, "chloride_ppm");
  const hcl = requireFinite(hcl_ppmv, "hcl_ppmv");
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
  } else if (dp.verhoff_banchero_c === null) {
    if (margin <= 10.0) {
      recommended = clPpm > 50.0 ? "SUS316L" : "SUS304 / SUS316L";
      riskZone = "WATER_CONDENSATION_ZONE";
      rationale = `Sulfur-free stream near water dew point (${dp.water_dew_point_c.toFixed(1)} C, margin ${margin >= 0 ? "+" : ""}${margin.toFixed(1)} C); specify austenitic stainless steel (316L if chloride >50 ppm).`;
    } else if (clPpm > 50.0) {
      recommended = "SUS316L";
      riskZone = "DRY_HIGH_CHLORIDE";
      rationale = "Sulfur-free dry gas with elevated chlorides (>50 ppm): select SUS316L.";
    } else if (twall <= 180.0) {
      recommended = "TP2 Copper / SUS304 / 20# Carbon Steel";
      riskZone = "CLEAN_DRY_AIR_OR_STEAM";
      rationale = "Sulfur-free clean stream well above water dew point; TP2 copper, SUS304, or 20# carbon steel suitable.";
    } else {
      recommended = "SUS304 / 20# Carbon Steel";
      riskZone = "DRY_FLUE_GAS_ZONE";
      rationale = "Sulfur-free dry stream above 180 C; SUS304 or 20# carbon steel suitable.";
    }
  } else if (margin <= 20.0) {
    if (clPpm > 150.0) {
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
    if (clPpm > 50.0) {
      recommended = "SUS316L";
      riskZone = "DRY_HIGH_CHLORIDE";
      rationale = "Safe dry margin (>+35 C) above acid dew point, with chlorides >50 ppm favoring SUS316L.";
    } else if (twall <= 180.0 && so3 <= 2.0) {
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
}) {
  const tMat = canonMaterialDisplay(tube_material, "tube_material");
  const fMat = canonMaterialDisplay(fin_material, "fin_material");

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

export function auditCompetingQuotes(specA, specB) {
  const a = computeBareCoreWeight(specA);
  const b = computeBareCoreWeight(specB);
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
}) {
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

// === TEMA / Connors Tube Vibration & Vortex Shedding ===
const VIBRATION_MAT_PROPS = {
  copper: [115.0, 8960.0],
  "304": [193.0, 7930.0],
  "316l": [193.0, 7980.0],
  "20#": [205.0, 7850.0],
  "09crcusb": [205.0, 7850.0],
};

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
  youngs_modulus_gpa = null,
  tube_density_kg_m3 = null,
  support_condition = "fixed_pinned",
  connors_k = 2.4,
  log_decrement = null,
  eval_baffle_window = false,
}) {
  if (typeof support_condition !== "string") {
    throw new Error("support_condition must be a string.");
  }
  if (typeof eval_baffle_window !== "boolean") {
    throw new Error("eval_baffle_window must be a boolean.");
  }
  const matKey = normalizeMaterialKey(tube_material, "tube_material");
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

  if (od <= 2.0 * wt) throw new Error(`tube_od_mm (${od}) must exceed 2 * tube_wall_mm (${2.0 * wt}).`);
  if (pt <= od) throw new Error(`tube_pitch_mm (${pt}) must exceed tube_od_mm (${od}).`);

  const [defE, defRho] = VIBRATION_MAT_PROPS[matKey] || [193.0, 7930.0];
  const eGpa = (youngs_modulus_gpa === null || youngs_modulus_gpa === undefined) ? defE : requirePosFloat(youngs_modulus_gpa, "youngs_modulus_gpa");
  const rhoT = (tube_density_kg_m3 === null || tube_density_kg_m3 === undefined) ? defRho : requirePosFloat(tube_density_kg_m3, "tube_density_kg_m3");
  const deltaN = (log_decrement === null || log_decrement === undefined)
    ? (rhoS < 50.0 ? 0.03 : 0.08)
    : requirePosFloat(log_decrement, "log_decrement");

  const dO = od / 1000.0;
  const dI = (od - 2.0 * wt) / 1000.0;
  const pT = pt / 1000.0;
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
    const vCr = kC * fNat * dO * Math.sqrt((mEff * deltaN) / (rhoS * dO * dO));
    return [fNat, vCr];
  };

  let [fN, vCrit] = evalSpan(lSpanMm, condKey);
  let govSpanMm = lSpanMm;
  let govCond = condKey;
  if (eval_baffle_window) {
    const [fWin, vWin] = evalSpan(2.0 * lSpanMm, "pinned_pinned");
    if (fWin < fN) {
      fN = fWin;
      vCrit = vWin;
      govSpanMm = 2.0 * lSpanMm;
      govCond = "pinned_pinned";
    }
  }

  const rFe = vGap / vCrit;
  const status = rFe < 0.70 ? "PASS" : (rFe < 0.85 ? "WARN" : "FAIL");
  const strouhal = Math.max(0.15, Math.min(0.35, 0.21 * Math.pow(1.33 / ptDo, 0.25)));
  const fVs = strouhal * vGap / dO;
  const freqRatio = fVs / fN;
  const vortexRisk = (vGap > 0.0) && (freqRatio >= 0.5 && freqRatio <= 1.5);

  const validityWarnings = [];
  if (status === "WARN" || status === "FAIL") {
    validityWarnings.push(makeWarning(
      "FLUID_ELASTIC_INSTABILITY_RISK",
      "stability_ratio_rfe",
      rFe,
      [0.0, 0.70],
      status === "FAIL" ? "BLOCK" : "WARN",
      `Connors fluid-elastic stability ratio R_FE=${rFe.toFixed(3)} (${status}); V_gap=${vGap.toFixed(2)} m/s vs V_crit=${vCrit.toFixed(2)} m/s.`
    ));
  }
  if (vortexRisk) {
    validityWarnings.push(makeWarning(
      "VORTEX_RESONANCE_RISK",
      "vortex_freq_ratio",
      freqRatio,
      [0.0, 0.5],
      "WARN",
      `Vortex shedding frequency f_vs=${fVs.toFixed(2)} Hz approaches natural frequency f_n=${fN.toFixed(2)} Hz (ratio=${freqRatio.toFixed(2)} in [0.5, 1.5]).`
    ));
  }
  if (ptDo < 1.20 || ptDo > 2.50) {
    validityWarnings.push(makeWarning("TEMA_PT_DO_OUT_OF_RANGE", "pt_over_do", ptDo, [1.20, 2.50], "WARN", `Pitch ratio pt/do=${ptDo.toFixed(3)} is outside typical TEMA added-mass validation range [1.20, 2.50].`));
  }

  return {
    added_mass_coeff_cm: roundNorm(cM, 4),
    effective_mass_kg_m: roundNorm(mEff, 4),
    natural_frequency_hz: roundNorm(fN, 2),
    critical_velocity_m_s: roundNorm(vCrit, 3),
    stability_ratio_rfe: roundNorm(rFe, 4),
    stability_status: status,
    strouhal_number: roundNorm(strouhal, 4),
    vortex_shedding_hz: roundNorm(fVs, 2),
    vortex_freq_ratio: roundNorm(freqRatio, 4),
    vortex_resonance_risk: vortexRisk,
    governing_span_mm: roundNorm(govSpanMm, 2),
    governing_support_condition: govCond,
    window_span_evaluated: eval_baffle_window,
    validity_warnings: validityWarnings,
  };
}

// === ASME Sec VIII Div.1 / GB/T 150 Thin-Wall Pressure Pre-Check ===
const MATERIAL_ALLOWABLE_STRESS_MPA = {
  copper: [220.0, [[20.0, 41.0], [100.0, 41.0], [150.0, 39.0], [200.0, 34.0], [220.0, 29.0]]],
  "304": [420.0, [[20.0, 137.0], [100.0, 137.0], [150.0, 129.0], [200.0, 121.0], [300.0, 110.0], [420.0, 102.0]]],
  "316l": [450.0, [[20.0, 115.0], [100.0, 115.0], [150.0, 107.0], [200.0, 100.0], [300.0, 91.0], [450.0, 84.0]]],
  "20#": [380.0, [[20.0, 130.0], [100.0, 130.0], [150.0, 127.0], [200.0, 122.0], [300.0, 110.0], [380.0, 95.0]]],
  "09crcusb": [400.0, [[20.0, 135.0], [100.0, 135.0], [150.0, 131.0], [200.0, 126.0], [300.0, 115.0], [400.0, 102.0]]],
};

function interpAllowableStressMpa(matKey, tempC) {
  const [tMax, pts] = MATERIAL_ALLOWABLE_STRESS_MPA[matKey];
  if (tempC < -40.0 || tempC > tMax) {
    throw new Error(`design_temp_c (${tempC.toFixed(1)} C) exceeds allowable range [-40.0, ${tMax.toFixed(1)}] C for material ${matKey}.`);
  }
  if (tempC <= pts[0][0]) return [pts[0][1], tMax];
  for (let i = 0; i < pts.length - 1; i++) {
    const [t0, s0] = pts[i];
    const [t1, s1] = pts[i + 1];
    if (tempC >= t0 && tempC <= t1) {
      const frac = (tempC - t0) / (t1 - t0);
      return [s0 + frac * (s1 - s0), tMax];
    }
  }
  return [pts[pts.length - 1][1], tMax];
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
}) {
  if (typeof standard !== "string" || typeof material !== "string" || typeof head_type !== "string" || typeof equipment_type !== "string") {
    throw new Error("standard, material, head_type, and equipment_type must be strings.");
  }
  const stdKey = standard.trim().toUpperCase();
  if (!["ASME_VIII_DIV1", "GB_T_150"].includes(stdKey)) {
    throw new Error(`Unsupported standard ${standard}; expected ASME_VIII_DIV1|GB_T_150.`);
  }
  const matKey = normalizeMaterialKey(material, "material");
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

  const [sMpa, tMaxC] = interpAllowableStressMpa(matKey, tC);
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

  return {
    standard: stdKey,
    material,
    equipment_type: eqKey,
    head_type: htKey,
    design_pressure_mpa: roundNorm(pMpa, 4),
    design_temp_c: roundNorm(tC, 2),
    max_allowable_temp_c: roundNorm(tMaxC, 1),
    allowable_stress_mpa: roundNorm(sMpa, 2),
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

export function sweepParameter(baseSpec, paramName, values) {
  if (!baseSpec || typeof baseSpec !== "object") throw new Error("base_spec must be an object.");
  if (typeof paramName !== "string" || !paramName.trim()) throw new Error("param_name must be a non-empty string.");
  if (!Array.isArray(values) || values.length === 0) throw new Error("values must be a non-empty array.");

  const pName = paramName.trim();
  const points = [];
  const feasibleVals = [];
  for (const rawV of values) {
    const val = requireFinite(rawV, `values[${pName}]`);
    const ev = evaluateCoilPointFeasibility({ ...baseSpec, [pName]: val });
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

export function compareExperimentalData(baseSpec, records) {
  if (!baseSpec || typeof baseSpec !== "object") throw new Error("base_spec must be an object.");
  if (!Array.isArray(records) || records.length === 0) throw new Error("records must be a non-empty array.");

  const cleanBase = {};
  for (const [k, v] of Object.entries(baseSpec)) {
    if (k !== "unsupported_span_mm") cleanBase[k] = v;
  }

  const rows = [];
  const absErrs = [];
  const sqErrs = [];
  const pctErrs = [];
  const dpPctErrs = [];

  records.forEach((rec, idx) => {
    if (!rec || typeof rec !== "object") throw new Error(`records[${idx}] must be an object.`);
    const measDuty = requirePosFloat(rec.measured_duty_kw, `records[${idx}].measured_duty_kw`);
    const measDpRaw = rec.measured_air_dp_pa ?? rec.measured_dp_pa ?? null;
    const measDp = (measDpRaw === null || measDpRaw === undefined) ? null : requirePosFloat(measDpRaw, `records[${idx}].measured_air_dp_pa`);

    const overrides = {};
    for (const [k, v] of Object.entries(rec)) {
      if (!["case_id", "measured_duty_kw", "measured_air_dp_pa", "measured_dp_pa", "unsupported_span_mm"].includes(k)) {
        overrides[k] = v;
      }
    }
    const pred = rateFinnedCoil({ ...cleanBase, ...overrides });
    const predDuty = Number(pred.total_duty_kw);
    const predDp = Number(pred.air_pressure_drop_pa);

    const errKw = predDuty - measDuty;
    const absErr = Math.abs(errKw);
    const relErrPct = (absErr / measDuty) * 100.0;
    absErrs.push(absErr);
    sqErrs.push(errKw * errKw);
    pctErrs.push(relErrPct);

    let dpRelPct = null;
    if (measDp !== null) {
      dpRelPct = (Math.abs(predDp - measDp) / measDp) * 100.0;
      dpPctErrs.push(dpRelPct);
    }

    rows.push({
      case_id: String(rec.case_id ?? `CASE-${idx + 1}`),
      measured_duty_kw: roundNorm(measDuty, 3),
      predicted_duty_kw: roundNorm(predDuty, 3),
      abs_err_kw: roundNorm(absErr, 3),
      rel_err_pct: roundNorm(relErrPct, 2),
      measured_air_dp_pa: measDp === null ? null : roundNorm(measDp, 1),
      predicted_air_dp_pa: roundNorm(predDp, 1),
      dp_rel_err_pct: dpRelPct === null ? null : roundNorm(dpRelPct, 2),
    });
  });

  const n = rows.length;
  const mae = absErrs.reduce((a, b) => a + b, 0) / n;
  const rmse = Math.sqrt(sqErrs.reduce((a, b) => a + b, 0) / n);
  const mape = pctErrs.reduce((a, b) => a + b, 0) / n;
  const maxRel = Math.max(...pctErrs);
  const dpMape = dpPctErrs.length > 0 ? dpPctErrs.reduce((a, b) => a + b, 0) / dpPctErrs.length : null;

  return {
    rows,
    duty_mae_kw: roundNorm(mae, 3),
    duty_rmse_kw: roundNorm(rmse, 3),
    duty_mape_pct: roundNorm(mape, 2),
    duty_max_rel_err_pct: roundNorm(maxRel, 2),
    dp_mape_pct: dpMape === null ? null : roundNorm(dpMape, 2),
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
