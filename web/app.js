import * as THREE from "./vendor/three.module.min.js";
import { OrbitControls } from "./vendor/OrbitControls.js";
import { GLTFLoader } from "./vendor/GLTFLoader.js";
import {
  FLANGE_RECORDS,
  auditCompetingQuotes,
  cToF,
  calcLmtd,
  calcMultiAcidDewPoint,
  cfmToM3h,
  checkFlangeCollision,
  computeBareCoreWeight,
  fToC,
  finPitchMmToFpi,
  fpiToFinPitchMm,
  gpmToM3h,
  inToMm,
  kgToLb,
  kpaToPsi,
  kwToBtuh,
  m3hToCfm,
  m3hToGpm,
  matchFlangeCaliper,
  mmToIn,
  mpaGaugeToPsig,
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
let explodeMode = false;
let wireMode = false;
let lastState = {};

const $ = (id) => document.getElementById(id);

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

function recordFunnelEvent(type, extra = {}) {
  try {
    const key = "open_hx_rfq_events";
    const list = JSON.parse(localStorage.getItem(key) || "[]");
    list.unshift({
      ts: new Date().toISOString(),
      type,
      utm_source: "open-hx-studio",
      utm_medium: "web_workbench",
      utm_campaign: "github_10k_launch",
      ...extra,
    });
    localStorage.setItem(key, JSON.stringify(list.slice(0, 50)));
  } catch (_) {}
}

// === Unit conversion helpers for UI ===
function readSiInputs() {
  const isIp = unitSystem === "IP";
  const len = Number($("inLength").value);
  const ht = Number($("inHeight").value);
  const pt = Number($("inTubePitch").value);
  const od = Number($("inTubeOd").value);
  const wall = Number($("inTubeWall").value);
  const fpOrFpi = Number($("inFinPitch").value);
  const airflow = Number($("inAirflow").value);
  const airT = Number($("inAirTemp").value);
  const steamP = Number($("inSteamGauge").value);
  const liqT = Number($("inLiqTemp").value);
  const liqFlow = Number($("inLiqFlow").value);
  const wallT = Number($("inWallTemp").value);
  const desP = Number($("inDesignPress").value);
  const flOd = Number($("inFlangeOd").value);
  const flPcd = Number($("inFlangePcd").value);
  const flChordRaw = $("inFlangeChord").value.trim();
  const flHole = Number($("inFlangeHole").value);
  const qBWall = Number($("inQuoteBWall").value);
  const qBFpOrFpi = Number($("inQuoteBFinPitch").value);

  return {
    finned_length_mm: isIp ? inToMm(len) : len,
    finned_height_mm: isIp ? inToMm(ht) : ht,
    rows: Math.max(1, Math.round(Number($("inRows").value))),
    tube_pitch_mm: isIp ? inToMm(pt) : pt,
    tube_od_mm: isIp ? inToMm(od) : od,
    tube_wall_mm: isIp ? inToMm(wall) : wall,
    tube_material: $("inTubeMat").value,
    fin_od_mm: (isIp ? inToMm(od) : od) * 2.02,
    fin_pitch_mm: isIp ? fpiToFinPitchMm(fpOrFpi) : fpOrFpi,
    fin_thickness_mm: 0.35,
    fin_material: $("inFinMat").value,
    fin_bond_method: $("inFinBond").value,
    airflow_m3_h: isIp ? cfmToM3h(airflow) : airflow,
    t_air_in_c: isIp ? fToC(airT) : airT,
    rh_air_in_pct: Number($("inAirRh").value),
    tube_fluid: $("inFluidMode").value,
    flow_arrangement: $("inFlowArrangement").value,
    steam_gauge_mpa: isIp ? psigToMpaGauge(steamP) : steamP,
    t_tube_in_c: isIp ? fToC(liqT) : liqT,
    liquid_flow_m3_h: isIp ? gpmToM3h(liqFlow) : liqFlow,
    h2o_vol_pct: Number($("inH2o").value),
    so3_ppm_vol: Number($("inSo3").value),
    hcl_ppmv: Number($("inHcl").value),
    coldest_wall_temp_c: isIp ? fToC(wallT) : wallT,
    chloride_ppm: Number($("inChloride").value),
    design_pressure_mpa: isIp ? psigToMpaGauge(desP) : desP,
    market: $("inMarket").value,
    equipment_type: $("inEquipType").value,
    flange_dn: $("inFlangeDn").value ? Number($("inFlangeDn").value) : null,
    flange_od_mm: isIp ? inToMm(flOd) : flOd,
    flange_pcd_mm: flChordRaw ? null : (isIp ? inToMm(flPcd) : flPcd),
    flange_chord_mm: flChordRaw ? (isIp ? inToMm(Number(flChordRaw)) : Number(flChordRaw)) : null,
    flange_bolts: Number($("inFlangeBolts").value),
    flange_hole_mm: isIp ? inToMm(flHole) : flHole,
    quote_b_rows: Math.max(1, Math.round(Number($("inQuoteBRows").value))),
    quote_b_wall_mm: isIp ? inToMm(qBWall) : qBWall,
    quote_b_mat: $("inQuoteBMat").value,
    quote_b_fin_pitch_mm: isIp ? fpiToFinPitchMm(qBFpOrFpi) : qBFpOrFpi,
  };
}

function switchUnitSystem(target) {
  if (target === unitSystem) return;
  const toIp = target === "IP";
  const convVal = (id, fn, dec = 2) => {
    const el = $(id);
    if (!el || !el.value) return;
    el.value = fn(Number(el.value)).toFixed(dec);
  };
  if (toIp) {
    convVal("inLength", mmToIn, 3);
    convVal("inHeight", mmToIn, 3);
    convVal("inTubePitch", mmToIn, 4);
    convVal("inTubeOd", mmToIn, 4);
    convVal("inTubeWall", mmToIn, 4);
    convVal("inFinPitch", finPitchMmToFpi, 2);
    convVal("inAirflow", m3hToCfm, 1);
    convVal("inAirTemp", cToF, 2);
    convVal("inSteamGauge", mpaGaugeToPsig, 2);
    convVal("inLiqTemp", cToF, 2);
    convVal("inLiqFlow", m3hToGpm, 2);
    convVal("inWallTemp", cToF, 2);
    convVal("inDesignPress", mpaGaugeToPsig, 2);
    convVal("inFlangeOd", mmToIn, 3);
    convVal("inFlangePcd", mmToIn, 3);
    if ($("inFlangeChord").value) convVal("inFlangeChord", mmToIn, 3);
    convVal("inFlangeHole", mmToIn, 4);
    convVal("inQuoteBWall", mmToIn, 4);
    convVal("inQuoteBFinPitch", finPitchMmToFpi, 2);
  } else {
    convVal("inLength", inToMm, 1);
    convVal("inHeight", inToMm, 1);
    convVal("inTubePitch", inToMm, 2);
    convVal("inTubeOd", inToMm, 2);
    convVal("inTubeWall", inToMm, 2);
    convVal("inFinPitch", fpiToFinPitchMm, 2);
    convVal("inAirflow", cfmToM3h, 0);
    convVal("inAirTemp", fToC, 1);
    convVal("inSteamGauge", psigToMpaGauge, 3);
    convVal("inLiqTemp", fToC, 1);
    convVal("inLiqFlow", gpmToM3h, 1);
    convVal("inWallTemp", fToC, 1);
    convVal("inDesignPress", psigToMpaGauge, 3);
    convVal("inFlangeOd", inToMm, 1);
    convVal("inFlangePcd", inToMm, 1);
    if ($("inFlangeChord").value) convVal("inFlangeChord", inToMm, 1);
    convVal("inFlangeHole", inToMm, 1);
    convVal("inQuoteBWall", inToMm, 2);
    convVal("inQuoteBFinPitch", fpiToFinPitchMm, 2);
  }
  unitSystem = target;
  $("btnUnitSI").classList.toggle("active", !toIp);
  $("btnUnitIP").classList.toggle("active", toIp);

  $("lblLength").textContent = toIp ? "Finned Length A (in)" : "Finned Length A (mm)";
  $("lblHeight").textContent = toIp ? "Finned Height B (in)" : "Finned Height B (mm)";
  $("lblTubePitch").textContent = toIp ? "Tube Pitch Pt (in)" : "Tube Pitch Pt (mm)";
  $("lblTubeOd").textContent = toIp ? "Tube OD (in)" : "Tube OD (mm)";
  $("lblTubeWall").textContent = toIp ? "Tube Wall (in)" : "Tube Wall (mm)";
  $("lblFinPitch").textContent = toIp ? "Fin Density (FPI)" : "Fin Pitch (mm)";
  $("lblAirflow").textContent = toIp ? "Airflow (CFM)" : "Airflow (m3/h)";
  $("lblAirTemp").textContent = toIp ? "Inlet Air Temp (F)" : "Inlet Air Temp (C)";
  $("lblSteamGauge").textContent = toIp ? "Steam Gauge Pressure (psig)" : "Steam Gauge Pressure (MPa)";
  $("lblLiqTemp").textContent = toIp ? "Liquid Inlet Temp (F)" : "Liquid Inlet Temp (C)";
  $("lblLiqFlow").textContent = toIp ? "Liquid Flow (GPM)" : "Liquid Flow (m3/h)";
  $("lblWallTemp").textContent = toIp ? "Coldest Wall Temp (F)" : "Coldest Wall Temp (C)";
  $("lblDesignPress").textContent = toIp ? "Design Gauge Pressure (psig)" : "Design Gauge Pressure (MPa)";
  $("lblFlangeOd").textContent = toIp ? "Measured OD (in)" : "Measured OD (mm)";
  $("lblFlangePcd").textContent = toIp ? "Measured PCD (in)" : "Measured PCD (mm)";
  $("lblFlangeChord").textContent = toIp ? "Or Adj. Hole Chord (in)" : "Or Adj. Hole Chord (mm)";
  $("lblFlangeHole").textContent = toIp ? "Bolt Hole Dia (in)" : "Bolt Hole Dia (mm)";
  $("lblQuoteBWall").textContent = toIp ? "Quote B Tube Wall (in)" : "Quote B Tube Wall (mm)";
  $("lblQuoteBFinPitch").textContent = toIp ? "Quote B Fin Density (FPI)" : "Quote B Fin Pitch (mm)";
  recomputeAll();
}

function populateFlangeSelectors() {
  const dnSel = $("inFlangeDn");
  const dns = [...new Set(FLANGE_RECORDS.map((r) => r.dn_mm))].sort((a, b) => a - b);
  dnSel.innerHTML = `<option value="">All DN15-DN600</option>` + dns.map((d) => `<option value="${d}">DN${d}</option>`).join("");

  const cmpSel = $("inCompareFlange");
  cmpSel.innerHTML = FLANGE_RECORDS.map((r, idx) =>
    `<option value="${idx}">${r.dn} · ${r.standard} · ${r.pressure_class} (OD ${r.od_mm} / PCD ${r.pcd_mm})</option>`
  ).join("");
  const ansi100Idx = FLANGE_RECORDS.findIndex((r) => r.dn_mm === 100 && r.standard === "ANSI/ASME B16.5" && r.pressure_class === "Class 150");
  if (ansi100Idx >= 0) cmpSel.value = String(ansi100Idx);
}

function checkRegScopeJs(eq, pMpa, dnMm, mkt) {
  if (eq === "statutory_high_pressure_check") {
    return { eligible: false, msg: "EXCLUDED: Statutory pressure parts (TSG 11-2020 / CAT I-IV) are out of scope." };
  }
  if (mkt === "EU") {
    if (pMpa <= 0.05) return { eligible: true, msg: "EU 2014/68/EU Art. 1(1) & UK PESR 2016: PS <= 0.5 bar exempt (no CE/UKCA pressure mark)." };
    if (dnMm && dnMm <= 25) return { eligible: true, msg: "EU 2014/68/EU Art. 4(3) SEP (DN <= 25): no CE/UKCA pressure mark." };
    return { eligible: false, msg: "EU/UK Export Alert: PS > 0.5 bar (0.05 MPa) with DN > 25 falls outside non-certificated SEP scope." };
  }
  if (pMpa < 0.1) return { eligible: true, msg: "Atmospheric / Micro-Pressure (< 0.1 MPa) Non-Statutory Scope." };
  return { eligible: false, msg: "Pressure >= 0.1 MPa requires project-specific verification." };
}

function recomputeAll() {
  const s = readSiInputs();
  const isSteam = s.tube_fluid === "saturated_steam";
  $("grpSteamPress").style.display = isSteam ? "" : "none";
  $("grpLiqTemp").style.display = isSteam ? "none" : "";
  $("grpLiqFlow").style.display = isSteam ? "none" : "";

  const isIp = unitSystem === "IP";
  const fmtT = (c) => isIp ? `${cToF(c).toFixed(1)} F` : `${c.toFixed(1)} C`;
  const fmtDuty = (kw) => isIp ? `${Math.round(kwToBtuh(kw)).toLocaleString()} BTU/h` : `${kw.toFixed(2)} kW`;
  const fmtMass = (kg) => isIp ? `${kgToLb(kg).toFixed(1)} lb` : `${kg.toFixed(1)} kg`;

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
    });
    const tHotIn = Math.max(thermo.tube_inlet_c, thermo.air_inlet_c);
    const tHotOut = thermo.tube_inlet_c > thermo.air_inlet_c ? thermo.tube_outlet_c : thermo.air_outlet_c;
    const tColdIn = Math.min(thermo.tube_inlet_c, thermo.air_inlet_c);
    const tColdOut = thermo.tube_inlet_c > thermo.air_inlet_c ? thermo.air_outlet_c : thermo.tube_outlet_c;
    lmtdInfo = calcLmtd(tHotIn, tHotOut, tColdIn, tColdOut, s.flow_arrangement);

    const rowsHtml = [
      ["Regime", thermo.surface_regime],
      ["Total Thermal Duty", fmtDuty(thermo.total_duty_kw)],
      ["Sensible / Latent", `${fmtDuty(thermo.sensible_duty_kw)} / ${fmtDuty(thermo.latent_duty_kw)} (SHR ${thermo.sensible_heat_ratio})`],
      ["Air In -> Out", `${fmtT(thermo.air_inlet_c)} -> ${fmtT(thermo.air_outlet_c)} (DP ${fmtT(thermo.inlet_dew_point_c)})`],
      ["Tube In -> Out", `${fmtT(thermo.tube_inlet_c)} -> ${fmtT(thermo.tube_outlet_c)}`],
      ["LMTD / Bowman F", `${lmtdInfo.effective_mtd_c.toFixed(2)} K (LMTD ${lmtdInfo.lmtd_c.toFixed(2)} K, F=${lmtdInfo.bowman_f_factor})`],
      ["Overall Uo / UA", `${thermo.overall_u_ext_w_m2k} W/m2K | ${thermo.ua_kw_k} kW/K (eff ${(thermo.effectiveness * 100).toFixed(1)}%)`],
      ["Air Face Vel / dP", `${thermo.face_velocity_m_s} m/s | ${isIp ? `${paToInh2o(thermo.air_pressure_drop_pa).toFixed(2)} inH2O` : `${thermo.air_pressure_drop_pa} Pa`}`],
      ["Tube Vel / dP", `${thermo.tube_velocity_m_s} m/s (${thermo.circuits} circuits) | ${isIp ? `${kpaToPsi(thermo.water_pressure_drop_kpa).toFixed(2)} psi` : `${thermo.water_pressure_drop_kpa} kPa`}`],
      ["Condensate Rate", isSteam ? `${thermo.steam_condensate_kg_h} kg/h steam (h_fg=${thermo.steam_properties.h_fg_kj_kg} kJ/kg)` : `${thermo.air_condensate_kg_h} kg/h air moisture`],
    ].map(([k, v]) => `<tr><th>${k}</th><td>${v}</td></tr>`).join("");
    $("thermoOutputBody").innerHTML = rowsHtml;

    if (thermo.alerts.length === 0) {
      thermoAlerts.push(`<div class="alert-item alert-ok">Thermo-hydraulic &amp; velocity checks passed inside material limits.</div>`);
    } else {
      thermo.alerts.forEach((a) => thermoAlerts.push(`<div class="alert-item alert-warn">${a}</div>`));
    }
    $("kpiDuty").textContent = fmtDuty(thermo.total_duty_kw);
  } catch (err) {
    $("thermoOutputBody").innerHTML = `<tr><th>Error</th><td>${err.message}</td></tr>`;
    thermoAlerts.push(`<div class="alert-item alert-danger">${err.message}</div>`);
  }
  $("thermoAlerts").innerHTML = thermoAlerts.join("");

  // 2. Corrosion & Regulatory Scope
  let corr = null;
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
    $("corrOutputBody").innerHTML = [
      ["Verhoff-Banchero (1974)", fmtT(dp.verhoff_banchero_c)],
      ["Okkes (1987) / ZareNezhad", `${fmtT(dp.okkes_1987_c)} / ${fmtT(dp.zarenezhad_2009_c)}`],
      ["Kiang (1981) HCl DP", dp.hcl_dew_point_c !== null ? fmtT(dp.hcl_dew_point_c) : "N/A (0 ppmv HCl)"],
      ["Water Dew Point", fmtT(dp.water_dew_point_c)],
      ["Margin Above H2SO4 DP", `${corr.margin_above_h2so4_dp_c >= 0 ? "+" : ""}${corr.margin_above_h2so4_dp_c} K`],
      ["Recommended Material", `<strong>${corr.recommended_material}</strong>`],
    ].map(([k, v]) => `<tr><th>${k}</th><td>${v}</td></tr>`).join("");
    corrAlerts.push(`<div class="alert-item ${corr.risk_zone.includes("VETO") ? "alert-danger" : "alert-ok"}">${corr.rationale}</div>`);
  } catch (err) {
    corrAlerts.push(`<div class="alert-item alert-danger">${err.message}</div>`);
  }

  // 3. Flange Lookup & Collision
  let flangeMatches = [];
  let collision = null;
  const flangeAlerts = [];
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
    $("flangeTableBody").innerHTML = flangeMatches.map((m) =>
      `<tr><td>${m.standard}</td><td>${m.pressure_class}</td><td>${m.od_mm}</td><td>${m.pcd_mm}</td><td>${m.bolt_count}x${m.bolt_hole_mm}</td><td>${m.exact_caliper_match ? "EXACT" : m.penalty_score}</td></tr>`
    ).join("");
    if (flangeMatches.length > 0) {
      const top = flangeMatches[0];
      const cmpRec = FLANGE_RECORDS[Number($("inCompareFlange").value || 0)] || top;
      collision = checkFlangeCollision(top, cmpRec);
      flangeAlerts.push(
        `<div class="alert-item ${collision.direct_mate ? "alert-ok" : "alert-danger"}">${collision.status}: dOD=${collision.od_delta_mm} mm, dPCD=${collision.pcd_delta_mm} mm, min hole dist=${collision.min_hole_center_dist_mm} mm</div>`
      );
      $("flangeSvgBox").innerHTML = renderFlangeCollisionSvg(top, cmpRec);
      $("kpiFlangeAlloy").textContent = `${top.dn} · ${s.tube_material}`;
    }
  } catch (err) {
    flangeAlerts.push(`<div class="alert-item alert-danger">${err.message}</div>`);
  }
  $("flangeAlerts").innerHTML = flangeAlerts.join("");

  const topDn = flangeMatches[0]?.dn_mm ?? 100;
  const scopeRes = checkRegScopeJs(s.equipment_type, s.design_pressure_mpa, topDn, s.market);
  corrAlerts.push(`<div class="alert-item ${scopeRes.eligible ? "alert-ok" : "alert-danger"}">${scopeRes.msg}</div>`);
  $("corrAlerts").innerHTML = corrAlerts.join("");

  // 4. Bare-Core Weight & Quote Audit
  let audit = null;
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
    const a = audit.quote_a;
    const b = audit.quote_b;
    $("weightTableBody").innerHTML = [
      ["Total Tubes / Finning Ratio", `${a.total_tubes} tubes | ${a.finning_ratio}x`],
      ["Quote A Tube / Fin Mass", `${fmtMass(a.tube_mass_kg)} / ${fmtMass(a.fin_mass_kg)}`],
      ["Quote A Bare-Core Mass", `<strong>${fmtMass(a.bare_core_mass_kg)}</strong> (Assembly ${fmtMass(a.assembly_mass_min_kg)} - ${fmtMass(a.assembly_mass_max_kg)})`],
      ["Quote A External Surface", `${a.external_area_m2} m2`],
      ["Quote B Bare-Core / Area", `${fmtMass(b.bare_core_mass_kg)} | ${b.external_area_m2} m2`],
      ["Mass / Area Variance", `${audit.mass_delta_kg >= 0 ? "+" : ""}${audit.mass_delta_kg} kg (${audit.mass_delta_pct}%) | ${audit.area_delta_m2} m2 (${audit.area_delta_pct}%)`],
    ].map(([k, v]) => `<tr><th>${k}</th><td>${v}</td></tr>`).join("");
    $("kpiMass").textContent = fmtMass(a.bare_core_mass_kg);
    const cls = audit.verdict === "HIGH_RISK_SPEC_DOWNGRADE" ? "alert-danger" : (audit.verdict === "MINOR_VARIANCE" ? "alert-warn" : "alert-ok");
    weightAlerts.push(`<div class="alert-item ${cls}">Audit Verdict: ${audit.verdict} (Pure physics metal mass check; zero pricing formulas)</div>`);
  } catch (err) {
    weightAlerts.push(`<div class="alert-item alert-danger">${err.message}</div>`);
  }
  $("weightAlerts").innerHTML = weightAlerts.join("");

  lastState = { s, specA, thermo, lmtdInfo, corr, flangeMatches, collision, audit, scopeRes };
  updatePayloadPreview();
  update3DParametricCoil();
}

function buildCalculationPayload() {
  const { s, thermo, corr, flangeMatches, audit } = lastState;
  return {
    tool: "open-hx-studio",
    unit_system: unitSystem,
    envelope_mm: {
      length: Math.round(s?.finned_length_mm ?? 1200),
      height: Math.round(s?.finned_height_mm ?? 800),
      rows: s?.rows ?? 4,
      tube_od: Number((s?.tube_od_mm ?? 21.3).toFixed(2)),
      tube_wall: Number((s?.tube_wall_mm ?? 2.0).toFixed(2)),
      tube_material: s?.tube_material ?? "304",
      fin_material: s?.fin_material ?? "Aluminum",
      fin_bond: s?.fin_bond_method ?? "bimetallic_extruded",
    },
    duty_kw: thermo?.total_duty_kw ?? null,
    bare_core_mass_kg: audit?.quote_a?.bare_core_mass_kg ?? null,
    flange_top_match: flangeMatches?.[0]
      ? `${flangeMatches[0].dn} ${flangeMatches[0].standard} ${flangeMatches[0].pressure_class}`
      : "DN100 EN 1092-1 PN16",
    recommended_alloy: corr?.recommended_material ?? null,
    utm_attribution: {
      utm_source: "open-hx-studio",
      utm_medium: "web_workbench",
      utm_campaign: "github_10k_launch",
    },
  };
}

function updatePayloadPreview() {
  const pre = $("rfqPayloadPreview");
  if (!pre) return;
  pre.textContent = JSON.stringify(buildCalculationPayload(), null, 2);
}

// === CAD Downloads ===
function bindExports() {
  const dlCoilDxf = () => downloadText("open-hx-coil-r12.dxf", generateCoilDxf(lastState.specA));
  const dlCoilStl = () => downloadText("open-hx-coil.stl", generateCoilStl(lastState.specA));
  const dlSvg = () => downloadText("open-hx-confirmation-a4.svg", generateConfirmationSvg(lastState.specA, {
    total_duty_kw: lastState.thermo?.total_duty_kw ?? "-",
    bare_core_mass_kg: lastState.audit?.quote_a?.bare_core_mass_kg ?? "-",
    flange_label: lastState.flangeMatches?.[0] ? `${lastState.flangeMatches[0].dn} ${lastState.flangeMatches[0].standard}` : "EN 1092-1 DN100",
  }), "image/svg+xml;charset=utf-8");

  $("btnQuickCoilDxf").onclick = dlCoilDxf;
  $("btnExportCoilDxf").onclick = dlCoilDxf;
  $("btnQuickCoilStl").onclick = dlCoilStl;
  $("btnExportCoilStl").onclick = dlCoilStl;
  $("btnQuickSvg").onclick = dlSvg;
  $("btnExportSvg").onclick = dlSvg;

  $("btnExportCoilScad").onclick = () => downloadText("open-hx-coil.scad", generateCoilScad(lastState.specA, lastState.flangeMatches?.[0] ?? null));
  $("btnExportJson").onclick = () => downloadText("open-hx-datasheet.json", JSON.stringify(buildCalculationPayload(), null, 2));
  $("btnExportCsv").onclick = () => {
    const p = buildCalculationPayload();
    const rows = [
      ["finned_length_mm", p.envelope_mm.length, "mm"],
      ["finned_height_mm", p.envelope_mm.height, "mm"],
      ["rows", p.envelope_mm.rows, "-"],
      ["tube_material", p.envelope_mm.tube_material, "-"],
      ["duty_kw", p.duty_kw ?? "", "kW"],
      ["bare_core_mass_kg", p.bare_core_mass_kg ?? "", "kg"],
      ["flange_top_match", p.flange_top_match, "-"],
      ["recommended_alloy", p.recommended_alloy ?? "", "-"],
    ];
    downloadText("open-hx-datasheet.csv", generateDatasheetCsv(rows), "text/csv;charset=utf-8");
  };

  $("btnFlangeDxf").onclick = () => {
    const rec = lastState.flangeMatches?.[0] || FLANGE_RECORDS[0];
    downloadText(`flange-${rec.dn}-${rec.standard_slug || "std"}.dxf`, generateFlangeDxf(rec));
  };
  $("btnFlangeStl").onclick = () => {
    const rec = lastState.flangeMatches?.[0] || FLANGE_RECORDS[0];
    downloadText(`flange-${rec.dn}-${rec.standard_slug || "std"}.stl`, generateFlangeStl(rec));
  };
}

// === Overseas RFQ Path A (Live Web3Forms) & Path B (Official Portal Handoff) ===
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
      `Calculation JSON: ${JSON.stringify(payload)}`,
    ].join("\n");

    const btn = $("btnSubmitRfq");
    btn.disabled = true;
    btn.textContent = "Submitting...";

    let transport = "web3forms_live";
    try {
      const fd = new FormData();
      fd.append("access_key", WEB3FORMS_KEY);
      fd.append("subject", `[OpenHX-Studio RFQ] ${series} | ${refId} (${market})`);
      fd.append("from_name", "OpenHX-Studio Web Workbench (MAZELU Heat Exchange)");
      fd.append("reference_id", refId);
      fd.append("contact", contact);
      fd.append("company", company);
      fd.append("market", market);
      fd.append("utm_source", "open-hx-studio");
      fd.append("utm_medium", "web_workbench");
      fd.append("utm_campaign", "github_10k_launch");
      fd.append("calc_payload", JSON.stringify(payload));
      fd.append("message", brief);

      const resp = await fetch("https://api.web3forms.com/submit", {
        method: "POST",
        headers: { Accept: "application/json" },
        body: fd,
      });
      if (!resp.ok) transport = "receipt_fallback";
    } catch (_) {
      transport = "receipt_fallback";
    } finally {
      btn.disabled = false;
      btn.textContent = "Path A: Submit Engineering RFQ Directly";
    }

    recordFunnelEvent("path_a_rfq_submit", { ref_id: refId, series, market, transport });
    const receiptObj = { ref_id: refId, transport, series, market, contact, company, calculation: payload };
    const box = $("rfqReceiptBox");
    box.innerHTML = `
      <div class="alert-item alert-ok">
        <strong>${refId}</strong> recorded (${transport === "web3forms_live" ? "Delivered to sales@wxjnhr.com" : "Offline Receipt Ready"}).
        We aim to return a budgetary quote within 1 working day and a 2D confirmation drawing before fabrication.
        <div class="export-bar" style="margin-top:8px;">
          <button type="button" class="stage-btn" id="btnDlReceiptTxt">Download .TXT Receipt</button>
          <button type="button" class="stage-btn" id="btnDlReceiptJson">Download .JSON Receipt</button>
        </div>
      </div>
    `;
    $("btnDlReceiptTxt").onclick = () => downloadText(`${refId}.txt`, brief);
    $("btnDlReceiptJson").onclick = () => downloadText(`${refId}.json`, JSON.stringify(receiptObj, null, 2));
    showToast(`RFQ ${refId} generated.`);
  });

  $("btnHandoffWxjnhr").addEventListener("click", async () => {
    const payload = buildCalculationPayload();
    const series = $("rfqSeries").value;
    const brief = [
      `[OpenHX-Studio Engineering Brief]`,
      `Series: ${series}`,
      `Envelope: ${payload.envelope_mm.length} x ${payload.envelope_mm.height} mm, ${payload.envelope_mm.rows} rows, ${payload.envelope_mm.tube_material}`,
      `Duty: ${payload.duty_kw ?? "-"} kW | Bare Core Mass: ${payload.bare_core_mass_kg ?? "-"} kg`,
      `Flange: ${payload.flange_top_match} | Alloy Note: ${payload.recommended_alloy ?? "-"}`,
      `JSON: ${JSON.stringify(payload)}`,
    ].join("\n");

    await copyText(brief);
    recordFunnelEvent("path_b_official_handoff", { series, duty_kw: payload.duty_kw });
    showToast("Engineering parameter brief copied to clipboard — ready to paste on wxjnhr.com");

    const params = new URLSearchParams({
      utm_source: "open-hx-studio",
      utm_medium: "web_workbench",
      utm_campaign: "github_10k_launch",
      utm_content: "path_b_handoff",
      ref_tool: "open-hx-studio",
      series,
      duty_kw: String(payload.duty_kw ?? ""),
      flange_std: payload.flange_top_match,
      calc_payload: JSON.stringify(payload),
    });
    window.open(`${OFFICIAL_RFQ_URL}?${params.toString()}`, "_blank", "noopener");
  });
}

// === Self-Hosted Three.js 3D Stage + Canvas Fallback + M2 Manifest Loader ===
let threeCtx = null;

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
  if (!threeCtx || !lastState.s) return;
  const { parametricGroup, glbGroup } = threeCtx;
  if ($("glbAssetSelect").value !== "parametric") return;
  glbGroup.visible = false;
  parametricGroup.visible = true;

  while (parametricGroup.children.length) {
    const obj = parametricGroup.children.pop();
    if (obj.geometry) obj.geometry.dispose();
  }

  const s = lastState.s;
  const scale = 1.6 / Math.max(s.finned_length_mm, s.finned_height_mm, 600);
  const L = s.finned_length_mm * scale;
  const H = s.finned_height_mm * scale;
  const D = Math.max(120, s.rows * s.tube_pitch_mm * 0.866 + 80) * scale;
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

  // Fin bank slices
  const finSlices = Math.min(18, Math.max(6, Math.round(L * 11)));
  const finGeo = new THREE.BoxGeometry(0.008, H, D);
  for (let i = 0; i < finSlices; i++) {
    const fin = new THREE.Mesh(finGeo, finMat);
    fin.position.set(-L / 2 + (i + 0.5) * (L / finSlices), 0, 0);
    parametricGroup.add(fin);
  }

  // Tubes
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

  // Left & Right headers + Flanges
  const hdrGeo = new THREE.CylinderGeometry(D * 0.28, D * 0.28, H * 0.96, 18);
  const hdrL = new THREE.Mesh(hdrGeo, hdrMat);
  hdrL.position.set(-L / 2 - 0.07 - exp, 0, 0);
  const hdrR = new THREE.Mesh(hdrGeo, hdrMat);
  hdrR.position.set(L / 2 + 0.07 + exp, 0, 0);
  parametricGroup.add(hdrL, hdrR);

  const flGeo = new THREE.CylinderGeometry(D * 0.34, D * 0.34, 0.025, 24);
  flGeo.rotateZ(Math.PI / 2);
  const flTop = new THREE.Mesh(flGeo, tubeMat);
  flTop.position.set(-L / 2 - 0.16 - exp * 1.4, H * 0.3, 0);
  const flBot = new THREE.Mesh(flGeo, tubeMat);
  flBot.position.set(-L / 2 - 0.16 - exp * 1.4, -H * 0.3, 0);
  parametricGroup.add(flTop, flBot);
}

async function loadM2AssetManifest() {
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

    // 1. Flow V3 Video Lab (5 English 720p MP4 + WebP poster + VTT subtitles + WebM demo)
    const videoGrid = $("videoLabGrid");
    if (videoGrid && Array.isArray(manifest.videos) && manifest.videos.length > 0) {
      const cards = manifest.videos.map((v) => {
        const vttTrack = v.vtt
          ? `<track kind="subtitles" src="${v.vtt}" srclang="en" label="English" default />`
          : "";
        const srtLink = v.srt
          ? `<a class="stage-btn" href="${v.srt}" download>SRT</a>`
          : "";
        return `
          <div class="media-card">
            <video controls preload="metadata" poster="${v.poster || ""}" crossorigin="anonymous">
              <source src="${v.path}" type="video/mp4" />
              ${vttTrack}
            </video>
            <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; margin-top:8px;">
              <div class="muted" style="font-size:12px;"><strong>${v.episode || ""}</strong> &middot; ${v.title || v.path}</div>
              ${srtLink}
            </div>
          </div>
        `;
      });
      if (manifest.demo_webm) {
        cards.unshift(`
          <div class="media-card">
            <video controls muted loop playsinline preload="metadata" poster="${manifest.renders?.[0]?.path || ""}">
              <source src="${manifest.demo_webm}" type="video/webm" />
            </video>
            <div class="muted" style="margin-top:8px; font-size:12px;"><strong>REEL</strong> &middot; OpenHX-Studio 3D &amp; Thermal Demo (VP9 WebM)</div>
          </div>
        `);
      }
      videoGrid.innerHTML = cards.join("");
    }

    // 2. 38 4K Cycles Renders Gallery (click to load matching 3D GLB in WebGL Stage)
    const rendersGrid = $("rendersGalleryGrid");
    if (rendersGrid && Array.isArray(manifest.renders) && manifest.renders.length > 0) {
      rendersGrid.innerHTML = manifest.renders.map((r) => {
        const fname = r.path.split("/").pop() || "";
        const baseModel = fname.replace(/_(hero34|macro)_4k\.webp$/, "");
        const glbPath = glbMap.get(baseModel) || "";
        const btnHtml = glbPath
          ? `<button type="button" class="stage-btn btn-load-glb" data-glb="${glbPath}" style="margin-top:6px;">Load 3D GLB</button>`
          : "";
        return `
          <div class="media-card">
            <img src="${r.path}" alt="${r.alt || "MAZELU Heat Exchange 3D render"}" loading="lazy" />
            <div class="muted" style="margin-top:6px; font-size:11px;">${r.title || fname}</div>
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

    // 3. 10 Hudai Workshop Anchors + 4 Community Visuals
    const anchorsGrid = $("anchorsGalleryGrid");
    if (anchorsGrid) {
      const combined = [...(manifest.anchors || []), ...(manifest.community || [])];
      anchorsGrid.innerHTML = combined.map((a) => `
        <div class="media-card">
          <img src="${a.path}" alt="${a.alt || "MAZELU Heat Exchange Wuxi Hudai workshop"}" loading="lazy" />
          <div class="muted" style="margin-top:6px; font-size:11px;">${a.title || ""}</div>
        </div>
      `).join("");
    }

    // 4. 100K CoolProp Dataset & ThermalEquip-Bench Summary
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
        ].map(([k, v]) => `<tr><th>${k}</th><td>${v}</td></tr>`).join("");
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
          ["Deterministic Thermal Baseline", `${tb.deterministic_thermal_calculation_accuracy_pct}% Track B (${tb.deterministic_physics_v1_accuracy_pct}% v1)`],
        ].map(([k, v]) => `<tr><th>${k}</th><td>${v}</td></tr>`).join("");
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
          return `<tr><td>${cols[idxId]}</td><td>${cols[idxAlloy]}</td><td>${cols[idxP]}</td><td>${cols[idxQ]}</td><td>${cols[idxDp]}</td></tr>`;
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
    update3DParametricCoil();
  };
  $("btnViewExplode").onclick = () => {
    explodeMode = !explodeMode;
    $("btnViewExplode").classList.toggle("active", explodeMode);
    update3DParametricCoil();
  };
  $("btnViewWire").onclick = () => {
    wireMode = !wireMode;
    $("btnViewWire").classList.toggle("active", wireMode);
    update3DParametricCoil();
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
    while (threeCtx.glbGroup.children.length) threeCtx.glbGroup.children.pop();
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

  document.querySelectorAll("input, select").forEach((el) => {
    if (el.id === "glbAssetSelect") return;
    el.addEventListener("input", recomputeAll);
    el.addEventListener("change", recomputeAll);
  });

  recomputeAll();
  loadM2AssetManifest();
});
