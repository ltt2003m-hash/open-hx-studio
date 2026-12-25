/**
 * OpenHX-Studio Browser & Node ESM Engineering Kernel
 * Deterministic 1:1 parity mirror of src/open_hx/*.py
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
  tp2: 390.0,
  "304": 16.2,
  ss304: 16.2,
  "316l": 16.3,
  ss316l: 16.3,
  "20#": 50.0,
  carbon_steel_20: 50.0,
  "09crcusb": 46.0,
  nd: 46.0,
  aluminum: 205.0,
};

const TUBE_VELOCITY_LIMITS_M_S = {
  copper: [0.6, 1.8],
  tp2: [0.6, 1.8],
  "304": [0.8, 3.0],
  ss304: [0.8, 3.0],
  "316l": [0.8, 3.5],
  ss316l: [0.8, 3.5],
  "20#": [0.8, 2.8],
  carbon_steel_20: [0.8, 2.8],
  "09crcusb": [0.8, 2.8],
  nd: [0.8, 2.8],
};

const FIN_BOND_CONTACT_MODEL = {
  hf_welded: [0.0, 450.0],
  brazed: [0.0, 400.0],
  bimetallic_extruded: [2.0e-5, 280.0],
  g_embedded: [3.5e-5, 350.0],
  plate_collar: [5.5e-5, 160.0],
  tension_wound: [9.0e-5, 120.0],
};

export const TUBE_DENSITIES_KG_M3 = {
  Copper: 8960.0,
  "304": 7930.0,
  "316L": 7980.0,
  "20#": 7850.0,
  "09CrCuSb": 7850.0,
};

export const FIN_DENSITIES_KG_M3 = {
  ...TUBE_DENSITIES_KG_M3,
  Aluminum: 2700.0,
};

export const STANDARD_SLUGS = {
  "HG/T 20592-2009": "hgt20592",
  "EN 1092-1": "en1092-1",
  "ANSI/ASME B16.5": "ansi-b16-5",
  "JIS B2220": "jis-b2220",
  "GOST 33259-2015": "gost-33259",
};

function roundPy(num, digits = 0) {
  const factor = Math.pow(10, digits);
  const scaled = num * factor;
  const fl = Math.floor(scaled);
  const diff = scaled - fl;
  if (Math.abs(diff - 0.5) < 1e-11) {
    return ((fl % 2 === 0) ? fl : fl + 1) / factor;
  }
  return Math.round(scaled) / factor;
}

function requireFinite(val, name) {
  if (typeof val === "boolean" || val === null || val === undefined || val === "") {
    throw new Error(`${name} must be a finite real number.`);
  }
  const f = Number(val);
  if (!Number.isFinite(f)) {
    throw new Error(`${name} must be finite (got ${val}).`);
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
export const fpiToFinPitchMm = (fpi) => 25.4 / requireFinite(fpi, "fpi");
export const finPitchMmToFpi = (mm) => 25.4 / requireFinite(mm, "fin_pitch_mm");
export const kgToLb = (v) => requireFinite(v, "mass_kg") * LB_PER_KG;
export const lbToKg = (v) => requireFinite(v, "mass_lb") / LB_PER_KG;
export const kwToBtuh = (v) => requireFinite(v, "duty_kw") * BTUH_PER_KW;
export const btuhToKw = (v) => requireFinite(v, "duty_btuh") / BTUH_PER_KW;
export const kwToRt = (v) => requireFinite(v, "duty_kw") / KW_PER_RT;
export const paToInh2o = (v) => requireFinite(v, "dp_pa") / PA_PER_INH2O;
export const inh2oToPa = (v) => requireFinite(v, "dp_inh2o") * PA_PER_INH2O;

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
    throw new Error("p_abs_mpa must be within [0.000611657, 22.064] MPa.");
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
  if (tC < 0.01 || tC > 350.0) throw new Error("temp_c must be within [0.01, 350.0] C.");
  const tCritK = 647.096;
  const tK = tC + 273.15;
  const trTerm = Math.max(1e-6, (tCritK - tK) / (tCritK - 373.15));
  return 2256.4 * Math.pow(trTerm, 0.378);
}

export function steamPropertiesFromGauge(pGaugeMpa, pAtmMpa = 0.101325) {
  const pg = requireFinite(pGaugeMpa, "p_gauge_mpa");
  const patm = requireFinite(pAtmMpa, "p_atm_mpa");
  const pAbs = pg + patm;
  if (pAbs < 0.001 || pAbs > 22.0) throw new Error("Absolute steam pressure must be within [0.001, 22.0] MPa.");
  const tSat = if97TsatC(pAbs);
  const hFg = if97HfgKjKg(tSat);
  const tK = tSat + 273.15;
  const zFac = Math.max(0.70, 1.0 - 0.022 * pAbs);
  const rhoV = (pAbs * 1e6) / (zFac * 461.52 * tK);
  return {
    p_gauge_mpa: roundPy(pg, 6),
    p_abs_mpa: roundPy(pAbs, 6),
    t_sat_c: roundPy(tSat, 3),
    h_fg_kj_kg: roundPy(hFg, 2),
    rho_vapor_kg_m3: roundPy(rhoV, 4),
  };
}

function bowmanFCrossflowBothUnmixed(p, r) {
  if (p <= 1e-9 || r <= 1e-9) return 1.0;
  if (p >= 0.999 || r * p >= 0.999) return 0.55;
  if (Math.abs(r - 1.0) < 1e-5) {
    const ntuApprox = p / Math.max(1e-6, 1.0 - p);
    const fVal = 1.0 / (1.0 + 0.145 * Math.pow(ntuApprox, 0.72));
    return Math.max(0.55, Math.min(1.0, fVal));
  }
  const term = Math.log((1.0 - p) / (1.0 - r * p)) / (r - 1.0);
  if (term <= 0.0) return 0.55;
  const fVal = 1.0 - 0.22 * Math.pow(p, 1.35) * Math.pow(Math.min(2.5, r), 0.65);
  return Math.max(0.55, Math.min(1.0, fVal));
}

export function calcLmtd(tHotIn, tHotOut, tColdIn, tColdOut, flowArrangement = "counterflow") {
  const thi = requireFinite(tHotIn, "t_hot_in");
  const tho = requireFinite(tHotOut, "t_hot_out");
  const tci = requireFinite(tColdIn, "t_cold_in");
  const tco = requireFinite(tColdOut, "t_cold_out");
  const arr = String(flowArrangement).trim().toLowerCase();

  let dt1;
  let dt2;
  if (arr === "parallelflow") {
    dt1 = thi - tci;
    dt2 = tho - tco;
  } else {
    dt1 = thi - tco;
    dt2 = tho - tci;
  }
  if (dt1 <= 0.0 || dt2 <= 0.0) {
    throw new Error(`Second-Law temperature cross detected (${arr}): dt1=${dt1.toFixed(2)} K, dt2=${dt2.toFixed(2)} K.`);
  }
  const lmtdCf = Math.abs(dt1 - dt2) < 1e-9 ? dt1 : (dt1 - dt2) / Math.log(dt1 / dt2);
  let fFactor = 1.0;
  if (arr === "crossflow" || arr === "crossflow_unmixed") {
    const denom = thi - tci;
    const pEff = denom > 1e-9 ? (tco - tci) / denom : 0.0;
    const rCap = Math.abs(tco - tci) > 1e-9 ? (thi - tho) / Math.max(1e-9, tco - tci) : 0.0;
    fFactor = bowmanFCrossflowBothUnmixed(pEff, rCap);
  } else if (arr !== "counterflow" && arr !== "parallelflow") {
    throw new Error(`Unsupported flow_arrangement: ${flowArrangement}`);
  }
  return {
    flow_arrangement: arr,
    dt1_c: roundPy(dt1, 4),
    dt2_c: roundPy(dt2, 4),
    lmtd_c: roundPy(lmtdCf, 4),
    bowman_f_factor: roundPy(fFactor, 4),
    effective_mtd_c: roundPy(lmtdCf * fFactor, 4),
  };
}

export function calcEpsilonNtu(ntu, cRatio, flowArrangement = "counterflow", rows = 4) {
  const ntuV = requireFinite(ntu, "ntu");
  const cr = requireFinite(cRatio, "c_ratio");
  if (ntuV < 0.0) throw new Error("ntu must be >= 0.");
  if (cr < 0.0 || cr > 1.0) throw new Error("c_ratio must be within [0, 1].");
  if (ntuV === 0.0) return 0.0;
  const arr = String(flowArrangement).trim().toLowerCase();
  if (cr < 1e-6 || arr === "isothermal_condensing") return 1.0 - Math.exp(-ntuV);
  if (arr === "parallelflow") return (1.0 - Math.exp(-ntuV * (1.0 + cr))) / (1.0 + cr);
  if (arr === "crossflow_unmixed") {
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
      if (rows === 1) return (1.0 / cr) * (1.0 - Math.exp(-cr * (1.0 - Math.exp(-ntuV))));
      if (rows === 2) return effCf * 0.945;
      if (rows === 3) return effCf * 0.980;
    }
    return effCf;
  }
  throw new Error(`Unsupported flow_arrangement: ${flowArrangement}`);
}

function buckSatVaporPressureKpa(tempC) {
  const t = requireFinite(tempC, "temp_c");
  return 0.61121 * Math.exp((18.678 - t / 234.5) * (t / (257.14 + t)));
}

function dewPointFromPwKpa(pwKpa) {
  if (pwKpa <= 1e-9) return -60.0;
  const lnR = Math.log(pwKpa / 0.61121);
  return (243.04 * lnR) / (17.625 - lnR);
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
  const vM3h = requireFinite(airflow_m3_h, "airflow_m3_h");
  const tin = requireFinite(t_air_in_c, "t_air_in_c");
  const tout = requireFinite(t_air_out_c, "t_air_out_c");
  const rhIn = requireFinite(rh_in_pct, "rh_in_pct");
  const rhOut = requireFinite(rh_out_pct, "rh_out_pct");
  const pKpa = requireFinite(pressure_kpa, "pressure_kpa");
  if (vM3h <= 0.0 || pKpa <= 20.0) throw new Error("airflow_m3_h and pressure_kpa must be positive.");
  if (rhIn <= 0.0 || rhIn > 100.0 || rhOut <= 0.0 || rhOut > 100.0) {
    throw new Error("Relative humidity must be within (0, 100].");
  }
  if (tout >= tin) throw new Error("Wet cooling coil requires t_air_out_c < t_air_in_c.");

  const pwsIn = buckSatVaporPressureKpa(tin);
  const pwIn = (rhIn / 100.0) * pwsIn;
  if (pwIn >= pKpa * 0.95) throw new Error("Vapor partial pressure approaches total pressure.");
  const wIn = 0.621945 * pwIn / (pKpa - pwIn);
  const tDpIn = dewPointFromPwKpa(pwIn);

  const isCondensing = tout < tDpIn;
  let wOut;
  if (isCondensing) {
    const pwsOut = buckSatVaporPressureKpa(tout);
    const pwOut = Math.min(pwIn, (rhOut / 100.0) * pwsOut);
    wOut = Math.min(wIn, 0.621945 * pwOut / (pKpa - pwOut));
  } else {
    wOut = wIn;
  }

  const vSpecIn = 0.287042 * (tin + 273.15) * (1.0 + 1.607858 * wIn) / pKpa;
  const mDa = (vM3h / 3600.0) / vSpecIn;

  const hIn = 1.006 * tin + wIn * (2501.0 + 1.86 * tin);
  const hOut = 1.006 * tout + wOut * (2501.0 + 1.86 * tout);
  const hOutSensible = 1.006 * tout + wIn * (2501.0 + 1.86 * tout);

  const qTotal = Math.max(0.0, mDa * (hIn - hOut));
  const qSensible = Math.max(0.0, mDa * (hIn - hOutSensible));
  const qLatent = Math.max(0.0, qTotal - qSensible);
  const shr = qTotal > 0.0 ? qSensible / qTotal : 1.0;
  const xi = qSensible > 0.0 ? qTotal / qSensible : 1.0;
  const condensateKgH = Math.max(0.0, mDa * (wIn - wOut) * 3600.0);

  let carryoverAlert = null;
  if (finned_height_mm && finned_length_mm && finned_height_mm > 0 && finned_length_mm > 0) {
    const faceVel = (vM3h / 3600.0) / ((finned_height_mm / 1000.0) * (finned_length_mm / 1000.0));
    if (isCondensing && faceVel > 2.6) {
      carryoverAlert = `Condensate blow-off risk: face velocity ${faceVel.toFixed(2)} m/s exceeds 2.6 m/s wet-coil limit.`;
    }
  }

  return {
    dry_air_mass_flow_kg_s: roundPy(mDa, 4),
    inlet_dew_point_c: roundPy(tDpIn, 2),
    is_condensing: isCondensing,
    humidity_ratio_in_g_kg: roundPy(wIn * 1000.0, 2),
    humidity_ratio_out_g_kg: roundPy(wOut * 1000.0, 2),
    enthalpy_in_kj_kg: roundPy(hIn, 2),
    enthalpy_out_kj_kg: roundPy(hOut, 2),
    sensible_duty_kw: roundPy(qSensible, 3),
    latent_duty_kw: roundPy(qLatent, 3),
    total_wet_duty_kw: roundPy(qTotal, 3),
    sensible_heat_ratio_shr: roundPy(shr, 3),
    dehumidification_multiplier_xi: roundPy(xi, 3),
    condensate_kg_h: roundPy(condensateKgH, 2),
    carryover_alert: carryoverAlert,
  };
}

function liquidProperties(tempC, glycolWtPct = 0.0) {
  const t = Math.max(-35.0, Math.min(140.0, Number(tempC)));
  const g = Math.max(0.0, Math.min(60.0, Number(glycolWtPct))) / 100.0;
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
}) {
  const matKey = String(tube_material).trim().toLowerCase();
  if (!(matKey in TUBE_VELOCITY_LIMITS_M_S)) throw new Error(`Unsupported tube_material ${tube_material}.`);
  const tubesPerRow = Math.max(1, Math.floor((Number(finned_height_mm) + 1e-6) / Number(tube_pitch_mm)));
  const totalTubes = tubesPerRow * Number(rows);
  const diM = (tube_od_mm - 2.0 * tube_wall_mm) / 1000.0;
  const areaOne = Math.PI * (diM * diM) / 4.0;
  const lPassM = finned_length_mm / 1000.0;
  const props = liquidProperties(liquid_mean_temp_c, glycol_wt_pct);
  const qM3s = liquid_flow_m3_h / 3600.0;
  const [vMin, vMax] = TUBE_VELOCITY_LIMITS_M_S[matKey];
  const validDivisors = [];
  for (let c = 1; c <= totalTubes; c++) {
    if (totalTubes % c === 0) validDivisors.push(c);
  }

  function evalCircuit(nc) {
    const passes = Math.floor(totalTubes / nc);
    const vel = qM3s / (nc * areaOne);
    const reI = props.rho_kg_m3 * vel * diM / props.mu_pa_s;
    const prI = props.prandtl;
    let fDarcy, nuI, regime;
    if (reI < 2300.0) {
      fDarcy = 64.0 / Math.max(10.0, reI);
      const gz = (diM / Math.max(0.2, passes * lPassM)) * reI * prI;
      nuI = 3.66 + (0.0668 * gz) / (1.0 + 0.04 * Math.pow(gz, 2.0 / 3.0));
      regime = "LAMINAR_LOW_HTC_RISK";
    } else {
      const fTurb = Math.pow(0.790 * Math.log(reI) - 1.64, -2);
      const nuTurb = ((fTurb / 8.0) * (reI - 1000.0) * prI) /
        (1.0 + 12.7 * Math.sqrt(fTurb / 8.0) * (Math.pow(prI, 2.0 / 3.0) - 1.0));
      if (reI < 4000.0) {
        const alpha = (reI - 2300.0) / 1700.0;
        fDarcy = (1.0 - alpha) * (64.0 / 2300.0) + alpha * fTurb;
        nuI = (1.0 - alpha) * 4.1 + alpha * nuTurb;
        regime = "TRANSITIONAL";
      } else {
        fDarcy = fTurb;
        nuI = nuTurb;
        regime = "TURBULENT_OPTIMAL";
      }
    }
    const hI = nuI * props.k_w_mk / diM;
    const nBends = Math.max(0, passes - 1);
    const kTotal = fDarcy * (passes * lPassM / diM) + nBends * 0.45 + 1.50;
    const dpKpa = (kTotal * 0.5 * props.rho_kg_m3 * (vel * vel)) / 1000.0;
    return {
      circuits: nc,
      passes_per_circuit: passes,
      tube_velocity_m_s: roundPy(vel, 3),
      reynolds_inside: roundPy(reI, 0),
      nusselt_inside: roundPy(nuI, 2),
      flow_regime: regime,
      darcy_friction_f: roundPy(fDarcy, 4),
      inside_htc_gnielinski_w_m2k: roundPy(hI, 1),
      water_pressure_drop_kpa: roundPy(dpKpa, 2),
    };
  }

  let chosen;
  let unbalanced = false;
  if (circuits !== null && circuits !== undefined) {
    chosen = evalCircuit(Number(circuits));
    unbalanced = (totalTubes % Number(circuits)) !== 0;
  } else {
    const candidates = validDivisors.map(evalCircuit);
    const score = (it) => {
      const v = it.tube_velocity_m_s;
      const dp = it.water_pressure_drop_kpa;
      let pen = Math.abs(v - 1.25);
      if (v < vMin) pen += (vMin - v) * 25.0 + 10.0;
      if (v > vMax) pen += (v - vMax) * 35.0 + 15.0;
      if (dp > max_water_dp_kpa) pen += (dp - max_water_dp_kpa) * 0.6;
      if (it.reynolds_inside < 2300) pen += 12.0;
      return pen;
    };
    candidates.sort((a, b) => score(a) - score(b));
    chosen = candidates[0];
  }

  const alerts = [];
  if (unbalanced) alerts.push(`SHOP-FLOOR DFM ERROR: total_tubes (${totalTubes}) not divisible by circuits (${circuits}).`);
  if (chosen.tube_velocity_m_s > vMax) {
    alerts.push(`EROSION-CORROSION ALERT: Tube velocity ${chosen.tube_velocity_m_s.toFixed(2)} m/s exceeds ${tube_material} limit (${vMax.toFixed(2)} m/s).`);
  } else if (chosen.tube_velocity_m_s < vMin) {
    alerts.push(`LOW-VELOCITY / FOULING ALERT: Tube velocity ${chosen.tube_velocity_m_s.toFixed(2)} m/s is below ${vMin.toFixed(2)} m/s.`);
  }
  if (chosen.water_pressure_drop_kpa > max_water_dp_kpa) {
    alerts.push(`HIGH HYDRAULIC LOSS: Tube pressure drop ${chosen.water_pressure_drop_kpa.toFixed(1)} kPa > ${max_water_dp_kpa.toFixed(1)} kPa.`);
  }

  return {
    tubes_per_row: tubesPerRow,
    total_tubes: totalTubes,
    tube_id_mm: roundPy(diM * 1000.0, 2),
    fluid_properties: {
      glycol_wt_pct,
      freezing_point_c: props.freezing_point_c,
      density_kg_m3: roundPy(props.rho_kg_m3, 1),
      cp_kj_kg_k: roundPy(props.cp_kj_kg_k, 3),
      prandtl: roundPy(props.prandtl, 2),
    },
    ...chosen,
    velocity_limits_m_s: [vMin, vMax],
    valid_balanced_circuit_options: validDivisors,
    alerts,
  };
}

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
  fin_material = "Aluminum",
  fin_bond_method = "bimetallic_extruded",
  airflow_m3_h = 15000.0,
  t_air_in_c = 20.0,
  rh_air_in_pct = 55.0,
  tube_fluid = "saturated_steam",
  t_tube_in_c = 143.6,
  steam_gauge_mpa = null,
  liquid_flow_m3_h = 12.0,
  glycol_wt_pct = 0.0,
  circuits = null,
} = {}) {
  const tKey = String(tube_material).trim().toLowerCase();
  const fKey = String(fin_material).trim().toLowerCase();
  const bondKey = String(fin_bond_method).trim().toLowerCase();
  if (!(tKey in THERMAL_CONDUCTIVITY_W_MK) || !(fKey in THERMAL_CONDUCTIVITY_W_MK)) {
    throw new Error(`Unsupported material key (${tube_material}, ${fin_material}).`);
  }
  if (!(bondKey in FIN_BOND_CONTACT_MODEL)) throw new Error(`Unsupported fin_bond_method ${fin_bond_method}.`);

  const mode = String(tube_fluid).trim().toLowerCase();
  let steamProps = null;
  let tTubeEff;
  let insideHtc;
  let tubeside;
  let liqCp = 0.0;
  let mLiqKgS = 0.0;

  if (mode === "saturated_steam") {
    if (steam_gauge_mpa !== null && steam_gauge_mpa !== undefined) {
      steamProps = steamPropertiesFromGauge(steam_gauge_mpa);
      tTubeEff = steamProps.t_sat_c;
    } else {
      tTubeEff = Number(t_tube_in_c);
      const pAbs = if97PsatMpa(Math.max(0.01, tTubeEff));
      steamProps = {
        p_gauge_mpa: roundPy(pAbs - 0.101325, 6),
        p_abs_mpa: roundPy(pAbs, 6),
        t_sat_c: roundPy(tTubeEff, 3),
        h_fg_kj_kg: roundPy(if97HfgKjKg(tTubeEff), 2),
        rho_vapor_kg_m3: roundPy((pAbs * 1e6) / (461.52 * (tTubeEff + 273.15)), 4),
      };
    }
    if (tTubeEff <= t_air_in_c) throw new Error(`Saturated steam T_sat (${tTubeEff} C) must exceed t_air_in_c (${t_air_in_c} C).`);
    insideHtc = 6500.0;
    tubeside = {
      circuits: Math.max(1, Math.floor((Number(finned_height_mm) + 1e-6) / Number(tube_pitch_mm))),
      passes_per_circuit: Number(rows),
      inside_htc_gnielinski_w_m2k: insideHtc,
      water_pressure_drop_kpa: 0.0,
      tube_velocity_m_s: 0.0,
      alerts: [],
    };
  } else {
    tTubeEff = Number(t_tube_in_c);
    tubeside = calcTubesideGnielinski({
      finned_length_mm,
      finned_height_mm,
      rows,
      tube_pitch_mm,
      tube_od_mm,
      tube_wall_mm,
      tube_material,
      liquid_flow_m3_h,
      liquid_mean_temp_c: tTubeEff + (tTubeEff < t_air_in_c ? 2.5 : -5.0),
      glycol_wt_pct,
      circuits,
    });
    insideHtc = Number(tubeside.inside_htc_gnielinski_w_m2k);
    liqCp = Number(tubeside.fluid_properties.cp_kj_kg_k);
    mLiqKgS = (liquid_flow_m3_h / 3600.0) * Number(tubeside.fluid_properties.density_kg_m3);
  }

  const lM = finned_length_mm / 1000.0;
  const hM = finned_height_mm / 1000.0;
  const ptM = tube_pitch_mm / 1000.0;
  const plM = ptM * 0.8660254;
  const doM = tube_od_mm / 1000.0;
  const diM = (tube_od_mm - 2.0 * tube_wall_mm) / 1000.0;
  const dfM = fin_od_mm / 1000.0;
  const pfM = fin_pitch_mm / 1000.0;
  const tfM = fin_thickness_mm / 1000.0;
  const hfM = (dfM - doM) / 2.0;
  const sfM = pfM - tfM;

  const tubesPerRow = Math.max(1, Math.floor((Number(finned_height_mm) + 1e-6) / Number(tube_pitch_mm)));
  const totalTubes = tubesPerRow * Number(rows);

  const finsPerM = 1.0 / pfM;
  const finRingArea = Math.PI * (dfM * dfM - doM * doM) / 4.0;
  const finAreaPerM = finsPerM * (2.0 * finRingArea + Math.PI * dfM * tfM);
  const bareExposedPerM = Math.max(0.0, 1.0 - finsPerM * tfM) * (Math.PI * doM);
  const totalPerM = bareExposedPerM + finAreaPerM;
  const extAreaM2 = totalTubes * lM * totalPerM;
  const finningRatio = totalPerM / (Math.PI * doM);

  const airMeanC = 0.7 * t_air_in_c + 0.3 * tTubeEff;
  const tK = airMeanC + 273.15;
  const rhoAir = 101325.0 / (287.058 * tK);
  const muAir = 1.716e-5 * Math.pow(tK / 273.15, 1.5) * (273.15 + 110.4) / (tK + 110.4);
  const kAir = 0.0241 * Math.pow(tK / 273.15, 0.82);
  const prAir = 0.71;

  const faceAreaM2 = lM * hM;
  const uFace = (airflow_m3_h / 3600.0) / faceAreaM2;
  const effFinSpanM = Math.max(0.0, Math.min(dfM, ptM) - doM);
  const sigma = Math.max(0.12, 1.0 - (doM / ptM) - (effFinSpanM / ptM) * (tfM / pfM));
  const uMax = uFace / sigma;
  const reD = Math.max(100.0, rhoAir * uMax * doM / muAir);

  const nuA = 0.134 * Math.pow(reD, 0.681) * Math.pow(prAir, 1.0 / 3.0) *
    Math.pow(sfM / hfM, 0.200) * Math.pow(sfM / tfM, 0.1134);
  const hAir = nuA * kAir / doM;

  const kFin = THERMAL_CONDUCTIVITY_W_MK[fKey];
  const mFin = Math.sqrt(Math.max(1e-9, (2.0 * hAir) / (kFin * tfM)));
  const roM = doM / 2.0;
  const rfM = dfM / 2.0;
  const phi = (rfM / roM - 1.0) * (1.0 + 0.35 * Math.log(rfM / roM));
  const mRoPhi = mFin * roM * phi;
  const etaFin = mRoPhi > 1e-6 ? Math.tanh(mRoPhi) / mRoPhi : 1.0;
  const etaOverall = 1.0 - (finAreaPerM / totalPerM) * (1.0 - etaFin);

  const [rcBase, tLimit] = FIN_BOND_CONTACT_MODEL[bondKey];
  const opTemp = Math.max(tTubeEff, t_air_in_c);
  let rcEff = rcBase;
  const alerts = [...(tubeside.alerts || [])];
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

  const pDiagM = Math.hypot(ptM / 2.0, plM);
  const twoFRb = 18.93 * Math.pow(reD, -0.316) * Math.pow(ptM / doM, -0.927) * Math.pow(ptM / pDiagM, 0.515);
  let dpAirPa = rows * twoFRb * rhoAir * (uMax * uMax);

  const pKpa = 101.325;
  const pwsIn = buckSatVaporPressureKpa(t_air_in_c);
  const pwIn = (Math.max(1.0, Math.min(100.0, rh_air_in_pct)) / 100.0) * pwsIn;
  const wIn = 0.621945 * pwIn / (pKpa - pwIn);
  const tDpIn = dewPointFromPwKpa(pwIn);
  const vSpecIn = 0.287042 * (t_air_in_c + 273.15) * (1.0 + 1.607858 * wIn) / pKpa;
  const mDa = (airflow_m3_h / 3600.0) / vSpecIn;
  const cAirKwK = mDa * (1.006 + 1.86 * wIn);

  const isCooling = tTubeEff < t_air_in_c;
  const isWetCoil = isCooling && (tTubeEff < tDpIn - 0.5) && mode !== "saturated_steam";

  let eff, qTotalKw, qSensibleKw, qLatentKw, tAirOut, tTubeOut, airCondKgH, steamCondKgH, regime;
  if (mode === "saturated_steam") {
    eff = 1.0 - Math.exp(-uaKwK / cAirKwK);
    qTotalKw = eff * cAirKwK * (tTubeEff - t_air_in_c);
    qSensibleKw = qTotalKw;
    qLatentKw = 0.0;
    tAirOut = t_air_in_c + qTotalKw / cAirKwK;
    tTubeOut = tTubeEff;
    steamCondKgH = (qTotalKw * 3600.0) / steamProps.h_fg_kj_kg;
    airCondKgH = 0.0;
    regime = "SATURATED_STEAM_HEATING";
  } else {
    const cLiqKwK = mLiqKgS * liqCp;
    const cMin = Math.min(cAirKwK, cLiqKwK);
    const cMax = Math.max(cAirKwK, cLiqKwK);
    eff = calcEpsilonNtu(uaKwK / cMin, cMin / cMax, "cross_counterflow", rows);
    if (!isWetCoil) {
      qTotalKw = eff * cMin * Math.abs(t_air_in_c - tTubeEff);
      qSensibleKw = qTotalKw;
      qLatentKw = 0.0;
      tAirOut = isCooling ? t_air_in_c - qTotalKw / cAirKwK : t_air_in_c + qTotalKw / cAirKwK;
      tTubeOut = isCooling ? tTubeEff + qTotalKw / cLiqKwK : tTubeEff - qTotalKw / cLiqKwK;
      airCondKgH = 0.0;
      regime = isCooling ? "DRY_COOLING" : "DRY_HEATING";
    } else {
      let tS = tTubeEff + 2.0;
      const hIn = 1.006 * t_air_in_c + wIn * (2501.0 + 1.86 * t_air_in_c);
      qTotalKw = eff * cMin * (t_air_in_c - tTubeEff) * 1.15;
      let wOut = wIn;
      tAirOut = t_air_in_c - qTotalKw / cAirKwK;
      for (let it = 0; it < 4; it++) {
        const pwsS = buckSatVaporPressureKpa(tS);
        const wS = 0.621945 * pwsS / (pKpa - pwsS);
        const hS = 1.006 * tS + wS * (2501.0 + 1.86 * tS);
        const cSat = Math.max(1.5, (hS - (1.006 * tTubeEff + wS * (2501.0 + 1.86 * tTubeEff))) / Math.max(0.5, tS - tTubeEff));
        const cStar = Math.min(1.0, (mDa * cSat) / cLiqKwK);
        const ntuH = uaKwK / (mDa * 1.006);
        const effH = calcEpsilonNtu(ntuH, cStar, "cross_counterflow", rows);
        const pwsT = buckSatVaporPressureKpa(tTubeEff);
        const wT = 0.621945 * pwsT / (pKpa - pwsT);
        const hSatT = 1.006 * tTubeEff + wT * (2501.0 + 1.86 * tTubeEff);
        qTotalKw = Math.max(0.0, effH * mDa * (hIn - hSatT));
        const hOut = hIn - qTotalKw / mDa;
        tAirOut = Math.max(tTubeEff + 0.5, (hOut - wIn * 2501.0) / (1.006 + 1.86 * wIn));
        const pwsOut = buckSatVaporPressureKpa(tAirOut);
        wOut = Math.min(wIn, 0.621945 * 0.95 * pwsOut / (pKpa - 0.95 * pwsOut));
        tAirOut = Math.max(tTubeEff + 0.5, (hOut - wOut * 2501.0) / (1.006 + 1.86 * wOut));
        tS = 0.5 * (tTubeEff + tAirOut);
      }
      qSensibleKw = Math.max(0.0, mDa * 1.006 * (t_air_in_c - tAirOut));
      qLatentKw = Math.max(0.0, qTotalKw - qSensibleKw);
      tTubeOut = tTubeEff + qTotalKw / cLiqKwK;
      airCondKgH = Math.max(0.0, mDa * (wIn - wOut) * 3600.0);
      dpAirPa *= 1.18;
      if (uFace > 2.6) alerts.push(`CARRYOVER RISK: Wet-coil face velocity ${uFace.toFixed(2)} m/s > 2.6 m/s.`);
      regime = "WET_DEHUMIDIFYING_COIL";
    }
    steamCondKgH = 0.0;
  }

  const shr = qTotalKw > 0.0 ? qSensibleKw / qTotalKw : 1.0;
  return {
    surface_regime: regime,
    tubes_per_row: tubesPerRow,
    total_tubes: totalTubes,
    external_area_m2: roundPy(extAreaM2, 2),
    finning_ratio: roundPy(finningRatio, 2),
    face_velocity_m_s: roundPy(uFace, 3),
    air_htc_w_m2k: roundPy(hAir, 2),
    inside_htc_w_m2k: roundPy(insideHtc, 1),
    fin_efficiency_pct: roundPy(etaFin * 100.0, 2),
    overall_u_ext_w_m2k: roundPy(uOverall, 2),
    ua_kw_k: roundPy(uaKwK, 3),
    effectiveness: roundPy(eff, 4),
    total_duty_kw: roundPy(qTotalKw, 3),
    sensible_duty_kw: roundPy(qSensibleKw, 3),
    latent_duty_kw: roundPy(qLatentKw, 3),
    sensible_heat_ratio: roundPy(shr, 3),
    air_inlet_c: roundPy(t_air_in_c, 2),
    air_outlet_c: roundPy(tAirOut, 2),
    tube_inlet_c: roundPy(tTubeEff, 2),
    tube_outlet_c: roundPy(tTubeOut, 2),
    inlet_dew_point_c: roundPy(tDpIn, 2),
    air_pressure_drop_pa: roundPy(dpAirPa, 1),
    water_pressure_drop_kpa: tubeside.water_pressure_drop_kpa,
    circuits: tubeside.circuits,
    tube_velocity_m_s: tubeside.tube_velocity_m_s || 0.0,
    air_condensate_kg_h: roundPy(airCondKgH, 2),
    steam_condensate_kg_h: roundPy(steamCondKgH, 2),
    steam_properties: steamProps,
    alerts,
  };
}

// === Multi-Acid Dew Point & Material Selection ===
export function calcMultiAcidDewPoint(h2oVolPct, so3PpmVol, gasPressureAtm = 1.0, hclPpmv = 0.0) {
  const h2o = requireFinite(h2oVolPct, "h2o_vol_pct");
  const so3 = requireFinite(so3PpmVol, "so3_ppm_vol");
  const pGas = requireFinite(gasPressureAtm, "gas_pressure_atm");
  const hcl = requireFinite(hclPpmv, "hcl_ppmv");
  if (h2o <= 0.0 || h2o >= 100.0 || so3 <= 0.0 || so3 > 10000.0 || pGas <= 0.0 || hcl < 0.0) {
    throw new Error("Require 0 < h2o < 100, 0 < so3 <= 10000, gas_pressure_atm > 0, hcl >= 0.");
  }
  const pH2oAtm = (h2o / 100.0) * pGas;
  const pSo3Atm = (so3 / 1e6) * pGas;
  const pH2oMmhg = pH2oAtm * 760.0;
  const pSo3Mmhg = pSo3Atm * 760.0;
  const lnH2o = Math.log(pH2oMmhg);
  const lnSo3 = Math.log(pSo3Mmhg);

  const invTK = 2.276 - 0.02943 * lnH2o - 0.0858 * lnSo3 + 0.0062 * lnH2o * lnSo3;
  if (invTK <= 0.0) throw new Error("Inputs outside Verhoff-Banchero domain.");
  const tK = 1000.0 / invTK;
  const tVbC = tK - 273.15;

  const pH2oBar = pH2oAtm * 1.01325;
  const pSo3Bar = pSo3Atm * 1.01325;
  const tOkkesC = 203.25 + 27.6 * Math.log10(pH2oBar) + 10.83 * Math.log10(pSo3Bar) +
    1.06 * Math.pow(Math.max(1e-6, Math.log10(pSo3Bar) + 8.0), 2.19);
  const tZnC = 150.0 + 11.664 * lnSo3 + 8.1328 * lnH2o - 0.383226 * lnSo3 * lnH2o;

  const pwKpa = pH2oAtm * 101.325;
  const lnR = Math.log(Math.max(1e-9, pwKpa) / 0.61121);
  const tWaterDpC = (243.04 * lnR) / (17.625 - lnR);

  let tHclC = null;
  if (hcl > 0.0) {
    const pHclMmhg = (hcl / 1e6) * pGas * 760.0;
    const lnHcl = Math.log(pHclMmhg);
    const invTHcl = 3.7368 - 0.1591 * lnH2o - 0.0326 * lnHcl + 0.00269 * lnH2o * lnHcl;
    if (invTHcl <= 0.0) throw new Error("Inputs outside Kiang (1981) HCl domain.");
    tHclC = roundPy(Math.max(tWaterDpC, 1000.0 / invTHcl - 273.15), 2);
  }
  return {
    verhoff_banchero_c: roundPy(tVbC, 2),
    verhoff_banchero_k: roundPy(tK, 2),
    okkes_1987_c: roundPy(tOkkesC, 2),
    zarenezhad_2009_c: roundPy(tZnC, 2),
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
  const wallT = requireFinite(coldest_wall_temp_c, "coldest_wall_temp_c");
  const cl = requireFinite(chloride_ppm, "chloride_ppm");
  const hcl = requireFinite(hcl_ppmv, "hcl_ppmv");
  if (cl < 0.0 || hcl < 0.0) throw new Error("chloride_ppm and hcl_ppmv must be >= 0.");

  const dp = calcMultiAcidDewPoint(h2o_vol_pct, so3_ppm_vol, gas_pressure_atm, hcl);
  const tDp = dp.verhoff_banchero_c;
  const margin = roundPy(wallT - tDp, 2);
  const tHcl = dp.hcl_dew_point_c;

  let recommended, riskZone, rationale;
  if (tHcl !== null && (wallT - tHcl) <= 10.0) {
    recommended = "PREHEAT_REQUIRED_HCL_VETO";
    riskZone = "HCL_CONDENSATION_METALLURGICAL_VETO";
    rationale = `Condensing HCl risk (T_dp,HCl=${tHcl.toFixed(1)} C) attacks 09CrCuSb ND steel, 304, 316L, and TP2 copper. Preheat inlet air so wall temperature exceeds ${(tHcl + 15.0).toFixed(0)} C.`;
  } else if (margin <= 20.0) {
    if (cl > 150.0) {
      recommended = "09CrCuSb (ND Steel)";
      riskZone = "SEVERE_H2SO4_AND_CHLORIDE";
      rationale = "Wall temp is near/below H2SO4 dew point with >150 ppm chloride; specify 09CrCuSb ND steel cold-end bundle (< 0.1 MPa).";
    } else {
      recommended = "09CrCuSb (ND Steel)";
      riskZone = "CONDENSING_H2SO4_ZONE";
      rationale = `Margin (${margin >= 0 ? "+" : ""}${margin.toFixed(1)} C) is within +20 C of Verhoff-Banchero acid dew point (${tDp.toFixed(1)} C). 09CrCuSb ND steel delivers optimal resistance in < 0.1 MPa flue-gas air preheaters.`;
    }
  } else if (margin <= 35.0) {
    if (cl > 50.0) {
      recommended = "SUS316L";
      riskZone = "TRANSITION_CHLORIDE_ZONE";
      rationale = "Moderate H2SO4 margin (+20..+35 C) with elevated chlorides (>50 ppm): select SUS316L over 304.";
    } else {
      recommended = "09CrCuSb (ND Steel) / SUS316L";
      riskZone = "TRANSITION_BUFFER_ZONE";
      rationale = "Moderate margin (+20..+35 C) above H2SO4 dew point; 09CrCuSb ND steel or SUS316L recommended.";
    }
  } else if (cl > 50.0) {
    recommended = "SUS316L";
    riskZone = "DRY_HIGH_CHLORIDE";
    rationale = "Safe dry margin (>+35 C) above acid dew point, with chlorides >50 ppm favoring SUS316L.";
  } else if (wallT <= 180.0 && so3_ppm_vol <= 2.0) {
    recommended = "TP2 Copper / SUS304 / 20# Carbon Steel";
    riskZone = "CLEAN_DRY_AIR_OR_STEAM";
    rationale = "Low-sulfur clean stream well above acid dew point; TP2 copper, SUS304, or 20# carbon steel suitable.";
  } else {
    recommended = "SUS304 / 20# Carbon Steel";
    riskZone = "DRY_FLUE_GAS_ZONE";
    rationale = "Safe margin (>+35 C) above Verhoff-Banchero acid dew point; SUS304 or 20# carbon steel suitable.";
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

// === Five-Standard Flange Lookup & Collision ===
export function chordToPcdMm(adjacentHoleMm, boltCount) {
  const chord = requireFinite(adjacentHoleMm, "adjacent_hole_mm");
  const n = Math.trunc(requireFinite(boltCount, "bolt_count"));
  if (chord <= 0 || n < 3) throw new Error("Require adjacent_hole_mm > 0 and bolt_count >= 3.");
  return roundPy(chord / Math.sin(Math.PI / n), 2);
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
  let effPcd = pcd_mm;
  if ((effPcd === null || effPcd === undefined) && adjacent_hole_mm !== null && bolt_count !== null) {
    effPcd = chordToPcdMm(adjacent_hole_mm, bolt_count);
  }
  if (od_mm !== null && effPcd !== null && effPcd >= od_mm) {
    throw new Error(`Invalid caliper geometry: PCD (${effPcd} mm) must be < OD (${od_mm} mm).`);
  }
  let candidates = FLANGE_RECORDS;
  if (dn_mm !== null && dn_mm !== undefined) {
    const f = candidates.filter((r) => Number(r.dn_mm) === Number(dn_mm));
    if (f.length) candidates = f;
  }
  if (standard) {
    const sLow = String(standard).trim().toLowerCase();
    const f = candidates.filter(
      (r) => String(r.standard).toLowerCase().includes(sLow) || STANDARD_SLUGS[r.standard] === sLow
    );
    if (f.length) candidates = f;
  }
  if (pressure_class) {
    const pLow = String(pressure_class).trim().toLowerCase();
    const f = candidates.filter((r) => String(r.pressure_class).toLowerCase().includes(pLow));
    if (f.length) candidates = f;
  }

  const scored = candidates.map((rec) => {
    let penalty = 0.0;
    const deltas = {};
    if (od_mm !== null && od_mm !== undefined) {
      const dOd = roundPy(od_mm - rec.od_mm, 2);
      deltas.delta_od_mm = dOd;
      penalty += Math.abs(dOd) * 2.0;
    }
    if (effPcd !== null && effPcd !== undefined) {
      const dPcd = roundPy(effPcd - rec.pcd_mm, 2);
      deltas.delta_pcd_mm = dPcd;
      penalty += Math.abs(dPcd) * 3.5;
    }
    if (bolt_count !== null && bolt_count !== undefined) {
      const dBc = Number(bolt_count) - Number(rec.bolt_count);
      deltas.delta_bolt_count = dBc;
      penalty += Math.abs(dBc) * 40.0;
    }
    if (bolt_hole_mm !== null && bolt_hole_mm !== undefined) {
      const dH = roundPy(bolt_hole_mm - rec.bolt_hole_mm, 2);
      deltas.delta_bolt_hole_mm = dH;
      penalty += Math.abs(dH) * 2.5;
    }
    const hasInput = [od_mm, effPcd, bolt_count, bolt_hole_mm].some((v) => v !== null && v !== undefined);
    const exact = penalty < 0.01 && hasInput;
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
      deltas,
      penalty_score: roundPy(penalty, 3),
      exact_caliper_match: exact,
      notes: rec.notes,
    };
  });

  scored.sort((a, b) => (
    a.penalty_score - b.penalty_score ||
    a.dn_mm - b.dn_mm ||
    a.standard.localeCompare(b.standard) ||
    a.pressure_class.localeCompare(b.pressure_class)
  ));
  return scored.slice(0, top_k);
}

export function checkFlangeCollision(recA, recB) {
  const odA = Number(recA.od_mm), pcdA = Number(recA.pcd_mm), nA = Number(recA.bolt_count), hA = Number(recA.bolt_hole_mm);
  const odB = Number(recB.od_mm), pcdB = Number(recB.pcd_mm), nB = Number(recB.bolt_count), hB = Number(recB.bolt_hole_mm);
  const pcdDelta = roundPy(pcdB - pcdA, 2);
  const odDelta = roundPy(odB - odA, 2);
  const boltDelta = nB - nA;

  let minCenterDist = Infinity;
  for (let i = 0; i < nA; i++) {
    const aAng = 2.0 * Math.PI * (i + 0.5) / nA;
    const ax = 0.5 * pcdA * Math.cos(aAng);
    const ay = 0.5 * pcdA * Math.sin(aAng);
    for (let j = 0; j < nB; j++) {
      const bAng = 2.0 * Math.PI * (j + 0.5) / nB;
      const bx = 0.5 * pcdB * Math.cos(bAng);
      const by = 0.5 * pcdB * Math.sin(bAng);
      minCenterDist = Math.min(minCenterDist, Math.hypot(ax - bx, ay - by));
    }
  }
  const directMate = nA === nB && Math.abs(pcdDelta) <= 0.5;
  let status;
  if (directMate) {
    status = Math.abs(odDelta) < 0.5 ? "DIRECT_BOLT_MATCH" : "BOLT_MATCH_OD_DIFF";
  } else if (minCenterDist < 0.5 * (hA + hB)) {
    status = "BOLT_COLLISION_INCOMPATIBLE";
  } else {
    status = "PCD_MISMATCH_INCOMPATIBLE";
  }
  return {
    direct_mate: directMate,
    status,
    od_delta_mm: odDelta,
    pcd_delta_mm: pcdDelta,
    bolt_count_delta: boltDelta,
    min_hole_center_dist_mm: roundPy(minCenterDist, 2),
  };
}

export function renderFlangeCollisionSvg(recA, recB) {
  const collision = checkFlangeCollision(recA, recB);
  const maxOd = Math.max(Number(recA.od_mm), Number(recB.od_mm));
  const span = maxOd * 1.28;
  const half = span / 2.0;
  const bore = Number(recA.dn_mm);

  const holesSvg = (rec, stroke, fill) => {
    const pcd = Number(rec.pcd_mm);
    const n = Number(rec.bolt_count);
    const rHole = Number(rec.bolt_hole_mm) / 2.0;
    const out = [];
    for (let i = 0; i < n; i++) {
      const ang = 2.0 * Math.PI * (i + 0.5) / n;
      const x = 0.5 * pcd * Math.cos(ang);
      const y = 0.5 * pcd * Math.sin(ang);
      out.push(`<circle cx="${x.toFixed(2)}" cy="${y.toFixed(2)}" r="${rHole.toFixed(2)}" fill="${fill}" stroke="${stroke}" stroke-width="1.2"/>`);
    }
    return out.join("\n  ");
  };

  const odA = Number(recA.od_mm), pcdA = Number(recA.pcd_mm);
  const odB = Number(recB.od_mm), pcdB = Number(recB.pcd_mm);
  const badgeColor = collision.direct_mate ? "#10b981" : "#ef4444";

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

// === Bare-Core Weight & Quote Audit ===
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
  fin_material = "Aluminum",
  fpi = null,
}) {
  if (!(tube_material in TUBE_DENSITIES_KG_M3)) throw new Error(`Unsupported tube_material ${tube_material}`);
  if (!(fin_material in FIN_DENSITIES_KG_M3)) throw new Error(`Unsupported fin_material ${fin_material}`);
  let effFinPitch = fin_pitch_mm;
  if (effFinPitch === null || effFinPitch === undefined) {
    if (!fpi || fpi <= 0) throw new Error("Either fin_pitch_mm > 0 or fpi > 0 is required.");
    effFinPitch = 25.4 / Number(fpi);
  }
  const lM = finned_length_mm / 1000.0;
  const hM = finned_height_mm / 1000.0;
  const ptM = tube_pitch_mm / 1000.0;
  const odM = tube_od_mm / 1000.0;
  const wtM = tube_wall_mm / 1000.0;
  const idM = odM - 2.0 * wtM;
  const fodM = fin_od_mm / 1000.0;
  const fpM = effFinPitch / 1000.0;
  const ftM = fin_thickness_mm / 1000.0;

  const tubesPerRow = Math.max(1, Math.floor((Number(finned_height_mm) + 1e-6) / Number(tube_pitch_mm)));
  const totalTubes = tubesPerRow * Number(rows);

  const tubeAreaPerM = Math.PI * odM;
  const tubeVolPerM = Math.PI * (odM * odM - idM * idM) / 4.0;
  const finsPerM = 1.0 / fpM;
  const finRingArea = Math.PI * (fodM * fodM - odM * odM) / 4.0;
  const finSurfPerM = finsPerM * (2.0 * finRingArea + Math.PI * fodM * ftM);
  const bareExposedPerM = Math.max(0.0, 1.0 - finsPerM * ftM) * tubeAreaPerM;

  const totalExtAreaM2 = totalTubes * lM * (bareExposedPerM + finSurfPerM);
  const tubeOuterAreaM2 = totalTubes * lM * tubeAreaPerM;
  const finningRatio = tubeOuterAreaM2 > 0.0 ? totalExtAreaM2 / tubeOuterAreaM2 : 1.0;

  const tubeRho = TUBE_DENSITIES_KG_M3[tube_material];
  const finRho = FIN_DENSITIES_KG_M3[fin_material];
  const tubeMassKg = totalTubes * lM * tubeVolPerM * tubeRho;
  const finMassKg = totalTubes * lM * finsPerM * finRingArea * ftM * finRho;
  const bareCoreMassKg = tubeMassKg + finMassKg;

  const depthM = Math.max(0.12, rows * ptM * 0.866 + 0.08);
  const ubendKg = totalTubes * (0.5 * Math.PI * ptM) * tubeVolPerM * tubeRho;
  const headerKg = 2.0 * (hM + 0.14) * 0.018 * 7900.0 * 0.55;
  const casingKg = 2.0 * (lM + hM) * depthM * 0.0025 * 7900.0;
  const assemblyMinKg = bareCoreMassKg + ubendKg + headerKg + casingKg * 0.8;
  const assemblyMaxKg = bareCoreMassKg + ubendKg * 1.15 + headerKg * 1.35 + casingKg * 1.45;

  return {
    tubes_per_row: tubesPerRow,
    total_tubes: totalTubes,
    fin_pitch_mm: roundPy(effFinPitch, 3),
    fpi: roundPy(25.4 / effFinPitch, 2),
    external_area_m2: roundPy(totalExtAreaM2, 2),
    tube_outer_area_m2: roundPy(tubeOuterAreaM2, 2),
    finning_ratio: roundPy(finningRatio, 2),
    tube_mass_kg: roundPy(tubeMassKg, 2),
    fin_mass_kg: roundPy(finMassKg, 2),
    bare_core_mass_kg: roundPy(bareCoreMassKg, 2),
    assembly_mass_min_kg: roundPy(assemblyMinKg, 2),
    assembly_mass_max_kg: roundPy(assemblyMaxKg, 2),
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
