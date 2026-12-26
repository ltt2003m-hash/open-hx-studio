/**
 * OpenHX-Studio Browser & Node ESM CAD Exporters
 * Deterministic 1:1 byte-exact parity mirror of src/open_hx/cad_export.py
 */

function posFloat(val, name) {
  if (typeof val === "boolean" || val === null || val === undefined || val === "") {
    throw new Error(`${name} must be a positive finite number.`);
  }
  const f = Number(val);
  if (!Number.isFinite(f) || f <= 0.0) {
    throw new Error(`${name} must be finite and > 0 (got ${val}).`);
  }
  return f;
}

function posInt(val, name, minVal = 1) {
  if (typeof val === "boolean" || val === null || val === undefined || val === "") {
    throw new Error(`${name} must be an integer >= ${minVal}.`);
  }
  const f = Number(val);
  if (!Number.isFinite(f) || !Number.isInteger(f) || f < minVal) {
    throw new Error(`${name} must be an integer >= ${minVal} (got ${val}).`);
  }
  return f;
}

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

function coilGeom(spec) {
  const fl = posFloat(spec.finned_length_mm ?? 1200.0, "finned_length_mm");
  const fh = posFloat(spec.finned_height_mm ?? 800.0, "finned_height_mm");
  const rows = posInt(spec.rows ?? 4, "rows", 1);
  const pt = posFloat(spec.tube_pitch_mm ?? 50.0, "tube_pitch_mm");
  const od = posFloat(spec.tube_od_mm ?? 21.3, "tube_od_mm");
  const fod = posFloat(spec.fin_od_mm ?? od * 2.02, "fin_od_mm");
  const fp = posFloat(spec.fin_pitch_mm ?? 3.2, "fin_pitch_mm");
  if (pt <= od) throw new Error("tube_pitch_mm must exceed tube_od_mm.");
  const depth = Math.max(120.0, rows * pt * 0.8660254 + 80.0);
  const headerW = Math.max(70.0, od * 3.0);
  return { fl, fh, rows, pt, od, fod, fp, depth, headerW };
}

export function calcSheetMetalBendAllowance(thicknessMm, material = "304", bendAngleDeg = 90.0, insideRadiusMm = null) {
  const thk = posFloat(thicknessMm, "thickness_mm");
  const ang = posFloat(bendAngleDeg, "bend_angle_deg");
  const matU = String(material ?? "304").toUpperCase();
  let kFactor = 0.40;
  if (["CU", "T2", "COPPER", "紫铜"].some((k) => matU.includes(k))) kFactor = 0.45;
  else if (["20#", "CS", "ND", "09CRCUSB", "Q235", "碳钢", "ND钢"].some((k) => matU.includes(k))) kFactor = 0.38;
  else if (["304", "316", "SS", "SUS"].some((k) => matU.includes(k))) kFactor = 0.42;
  const rIn = (insideRadiusMm !== null && insideRadiusMm !== undefined) ? posFloat(insideRadiusMm, "inside_radius_mm") : Math.max(1.0, thk);
  const theta = ang * Math.PI / 180.0;
  const ba = theta * (rIn + kFactor * thk);
  const ossb = Math.tan(0.5 * theta) * (rIn + thk);
  const bd = 2.0 * ossb - ba;
  const kerfMm = thk <= 4.0 ? 0.15 : 0.25;
  return {
    material: String(material),
    thickness_mm: roundPy(thk, 3),
    k_factor: kFactor,
    bend_angle_deg: roundPy(ang, 2),
    inside_radius_mm: roundPy(rIn, 3),
    bend_allowance_mm: roundPy(ba, 3),
    bend_deduction_mm: roundPy(bd, 3),
    laser_kerf_mm: kerfMm,
    kerf_offset_mm: roundPy(0.5 * kerfMm, 4),
  };
}

function dxfHeader(extMinX, extMinY, extMaxX, extMaxY) {
  return [
    "0", "SECTION",
    "2", "HEADER",
    "9", "$ACADVER",
    "1", "AC1009",
    "9", "$MEASUREMENT",
    "70", "1",
    "9", "$LUNITS",
    "70", "2",
    "9", "$EXTMIN",
    "10", extMinX.toFixed(3),
    "20", extMinY.toFixed(3),
    "30", "0.0",
    "9", "$EXTMAX",
    "10", extMaxX.toFixed(3),
    "20", extMaxY.toFixed(3),
    "30", "0.0",
    "0", "ENDSEC",
  ];
}

function dxfTables(layers) {
  const allLayers = [["0", 7, "CONTINUOUS"], ...layers.filter((x) => x[0] !== "0")];
  const lines = [
    "0", "SECTION",
    "2", "TABLES",
    "0", "TABLE",
    "2", "LTYPE",
    "70", "2",
    "0", "LTYPE",
    "2", "CONTINUOUS",
    "70", "0",
    "3", "Solid line",
    "72", "65",
    "73", "0",
    "40", "0.0",
    "0", "LTYPE",
    "2", "DASHDOT",
    "70", "0",
    "3", "Center line ____ . ____ . ____",
    "72", "65",
    "73", "4",
    "40", "18.0",
    "49", "10.0",
    "49", "-3.0",
    "49", "2.0",
    "49", "-3.0",
    "0", "ENDTAB",
    "0", "TABLE",
    "2", "LAYER",
    "70", String(allLayers.length),
  ];
  for (const [name, color, ltype] of allLayers) {
    lines.push("0", "LAYER", "2", name, "70", "0", "62", String(color), "6", ltype);
  }
  lines.push("0", "ENDTAB", "0", "ENDSEC");
  return lines;
}

function dxfBlocks() {
  return ["0", "SECTION", "2", "BLOCKS", "0", "ENDSEC"];
}

function dxfCircle(layer, cx, cy, radius, color = null) {
  const out = ["0", "CIRCLE", "8", layer];
  if (color !== null && color !== undefined) out.push("62", String(color));
  out.push("10", cx.toFixed(4), "20", cy.toFixed(4), "30", "0.0", "40", radius.toFixed(4));
  return out;
}

function dxfLine(layer, x1, y1, x2, y2) {
  return [
    "0", "LINE", "8", layer,
    "10", x1.toFixed(4), "20", y1.toFixed(4), "30", "0.0",
    "11", x2.toFixed(4), "21", y2.toFixed(4), "31", "0.0",
  ];
}

function dxfText(layer, x, y, height, content) {
  const asciiSafe = String(content).replace(/[^\x20-\x7E]/g, "?");
  return [
    "0", "TEXT", "8", layer,
    "10", x.toFixed(4), "20", y.toFixed(4), "30", "0.0",
    "40", height.toFixed(2), "1", asciiSafe,
  ];
}

export function generateFlangeDxf(record, boreMm = null) {
  const dnMm = posFloat(record.dn_mm, "dn_mm");
  const bore = boreMm !== null && boreMm !== undefined ? posFloat(boreMm, "bore_mm") : dnMm;
  const od = posFloat(record.od_mm, "od_mm");
  const pcd = posFloat(record.pcd_mm, "pcd_mm");
  const boltCount = posInt(record.bolt_count, "bolt_count", 3);
  const boltHole = posFloat(record.bolt_hole_mm, "bolt_hole_mm");
  if (pcd + boltHole >= od) throw new Error("Invalid flange geometry: pcd_mm + bolt_hole_mm must be < od_mm.");
  if (bore >= od) throw new Error("Invalid flange geometry: bore_mm must be < od_mm.");
  const std = String(record.standard);
  const pCls = String(record.pressure_class);
  const thk = Number(record.thickness_mm ?? 20.0);

  const txtH = Math.max(3.5, roundPy(od * 0.025, 1));
  const halfSpan = Math.max(od * 0.65, od * 0.57 + txtH * 3.0);

  const lines = [
    ...dxfHeader(-halfSpan, -halfSpan, halfSpan, halfSpan),
    ...dxfTables([
      ["OUTLINE", 7, "CONTINUOUS"],
      ["PCD", 1, "DASHDOT"],
      ["BOLT_HOLES", 3, "CONTINUOUS"],
      ["BORE", 4, "CONTINUOUS"],
      ["CENTERLINES", 8, "DASHDOT"],
      ["ENGRAVE", 6, "CONTINUOUS"],
      ["TEXT", 2, "CONTINUOUS"],
    ]),
    ...dxfBlocks(),
    "0", "SECTION", "2", "ENTITIES",
    ...dxfCircle("OUTLINE", 0.0, 0.0, od / 2.0),
    ...dxfCircle("BORE", 0.0, 0.0, bore / 2.0),
    ...dxfCircle("PCD", 0.0, 0.0, pcd / 2.0),
    ...dxfLine("CENTERLINES", -od * 0.57, 0.0, od * 0.57, 0.0),
    ...dxfLine("CENTERLINES", 0.0, -od * 0.57, 0.0, od * 0.57),
  ];

  for (let i = 0; i < boltCount; i++) {
    const ang = 2.0 * Math.PI * (i + 0.5) / boltCount;
    const bx = 0.5 * pcd * Math.cos(ang);
    const by = 0.5 * pcd * Math.sin(ang);
    lines.push(...dxfCircle("BOLT_HOLES", bx, by, boltHole / 2.0));
  }

  const kerfVal = thk <= 4.0 ? 0.15 : 0.25;
  lines.push(...dxfLine("ENGRAVE", 0.0, od * 0.5 - 5.0, 0.0, od * 0.5 - 1.5));
  lines.push(...dxfText("ENGRAVE", -od * 0.22, pcd * 0.28, Math.max(3.0, txtH - 1.0), `${record.dn} KERF+${(0.5 * kerfVal).toFixed(3)}`));
  lines.push(...dxfText("TEXT", -od * 0.52, -od * 0.57, txtH, `${record.dn} ${std} ${pCls}`));
  lines.push(...dxfText(
    "TEXT",
    -od * 0.52,
    -od * 0.57 - txtH * 1.5,
    txtH * 0.85,
    `OD=${od.toFixed(1)}mm PCD=${pcd.toFixed(1)}mm ${boltCount}x${boltHole.toFixed(1)}mm THK=${thk.toFixed(1)}mm`
  ));
  lines.push("0", "ENDSEC", "0", "EOF");
  return lines.join("\n") + "\n";
}

export function generateCoilDxf(spec) {
  const g = coilGeom(spec);
  const { fl, fh, rows, pt, od, depth: casingDepth, headerW } = g;

  const minX = -headerW - 60.0;
  const minY = -80.0;
  const maxX = fl + headerW + casingDepth + 160.0;
  const maxY = fh + 100.0;

  const lines = [
    ...dxfHeader(minX, minY, maxX, maxY),
    ...dxfTables([
      ["CASING", 7, "CONTINUOUS"],
      ["TUBES", 3, "CONTINUOUS"],
      ["HEADERS", 4, "CONTINUOUS"],
      ["CENTERLINES", 8, "DASHDOT"],
      ["BEND_LINE", 5, "DASHDOT"],
      ["ENGRAVE", 6, "CONTINUOUS"],
      ["TEXT", 2, "CONTINUOUS"],
    ]),
    ...dxfBlocks(),
    "0", "SECTION", "2", "ENTITIES",
    ...dxfLine("CASING", 0.0, 0.0, fl, 0.0),
    ...dxfLine("CASING", fl, 0.0, fl, fh),
    ...dxfLine("CASING", fl, fh, 0.0, fh),
    ...dxfLine("CASING", 0.0, fh, 0.0, 0.0),
    ...dxfLine("HEADERS", -headerW, 0.0, 0.0, 0.0),
    ...dxfLine("HEADERS", -headerW, 0.0, -headerW, fh),
    ...dxfLine("HEADERS", -headerW, fh, 0.0, fh),
    ...dxfLine("HEADERS", fl, 0.0, fl + headerW, 0.0),
    ...dxfLine("HEADERS", fl + headerW, 0.0, fl + headerW, fh),
    ...dxfLine("HEADERS", fl + headerW, fh, fl, fh),
  ];

  const nTubes = Math.max(1, Math.floor((fh + 1e-6) / pt));
  for (let i = 0; i < nTubes; i++) {
    const y = (i + 0.5) * (fh / nTubes);
    lines.push(...dxfLine("TUBES", 0.0, y, fl, y));
  }

  const sx = fl + headerW + 80.0;
  lines.push(...dxfLine("CASING", sx, 0.0, sx + casingDepth, 0.0));
  lines.push(...dxfLine("CASING", sx + casingDepth, 0.0, sx + casingDepth, fh));
  lines.push(...dxfLine("CASING", sx + casingDepth, fh, sx, fh));
  lines.push(...dxfLine("CASING", sx, fh, sx, 0.0));

  const bendMat = String(spec.casing_material ?? "304");
  const bendThk = Number(spec.channel_thk_mm ?? 3.0);
  const bendInfo = calcSheetMetalBendAllowance(bendThk, bendMat);
  const bendInsetY = Math.min(22.0, fh * 0.12);
  const bendInsetX = Math.min(22.0, casingDepth * 0.18);
  lines.push(...dxfLine("BEND_LINE", 0.0, bendInsetY, fl, bendInsetY));
  lines.push(...dxfLine("BEND_LINE", 0.0, fh - bendInsetY, fl, fh - bendInsetY));
  lines.push(...dxfLine("BEND_LINE", sx + bendInsetX, 0.0, sx + bendInsetX, fh));
  lines.push(...dxfLine("BEND_LINE", sx + casingDepth - bendInsetX, 0.0, sx + casingDepth - bendInsetX, fh));

  const ax0 = sx + 0.2 * casingDepth;
  const ax1 = sx + 0.8 * casingDepth;
  const ay = 0.5 * fh;
  lines.push(...dxfLine("ENGRAVE", ax0, ay, ax1, ay));
  lines.push(...dxfLine("ENGRAVE", ax1 - 10.0, ay + 6.0, ax1, ay));
  lines.push(...dxfLine("ENGRAVE", ax1 - 10.0, ay - 6.0, ax1, ay));
  lines.push(...dxfText(
    "ENGRAVE",
    Math.max(15.0, fl * 0.04),
    Math.max(8.0, bendInsetY + 6.0),
    12.0,
    `BEND K=${bendInfo.k_factor.toFixed(2)} BA=${bendInfo.bend_allowance_mm.toFixed(2)} BD=${bendInfo.bend_deduction_mm.toFixed(2)} KERF=${bendInfo.laser_kerf_mm.toFixed(2)}mm`,
  ));

  const rowPitch = pt * 0.8660254;
  const startX = sx + (casingDepth - (rows - 1) * rowPitch) / 2.0;
  for (let r = 0; r < rows; r++) {
    const cx = startX + r * rowPitch;
    for (let i = 0; i < nTubes; i++) {
      const cy = (i + 0.5) * (fh / nTubes) + (r % 2 === 1 && nTubes > 1 ? 0.25 * pt : 0.0);
      if (0.5 * od < cy && cy < fh - 0.5 * od) {
        lines.push(...dxfCircle("TUBES", cx, cy, od / 2.0));
      }
    }
  }

  lines.push(...dxfText("TEXT", 0.0, fh + 28.0, 22.0, `OPEN-HX-STUDIO COIL ${fl.toFixed(0)}x${fh.toFixed(0)}x${casingDepth.toFixed(0)}mm (${rows}R)`));
  lines.push(...dxfText("TEXT", 0.0, -42.0, 16.0, `TUBES=${nTubes * rows} OD=${od.toFixed(1)}mm PT=${pt.toFixed(1)}mm`));
  lines.push("0", "ENDSEC", "0", "EOF");
  return lines.join("\n") + "\n";
}

export function validateR12Dxf(dxfText) {
  const lines = dxfText.replace(/\r?\n$/, "").split(/\r?\n/);
  const errors = [];
  if (/[^\x00-\x7F]/.test(dxfText)) errors.push("Non-ASCII bytes detected in R12 DXF.");
  if (lines.length < 20 || lines.length % 2 !== 0) errors.push("DXF must have an even number of group-code/value lines (>= 20).");
  if (lines.length < 2 || lines[lines.length - 2].trim() !== "0" || lines[lines.length - 1].trim() !== "EOF") {
    errors.push("Missing 0/EOF marker at end of DXF.");
  }
  if (dxfText.includes("$INSUNITS")) errors.push("Forbidden R2000+ $INSUNITS tag detected.");
  if (dxfText.includes("AcDb")) errors.push("Forbidden R2000+ AcDb subclass marker detected.");
  if (dxfText.includes("NaN") || dxfText.includes("Infinity")) errors.push("Non-finite coordinate (NaN/Infinity) detected in DXF.");

  const pairs = [];
  for (let i = 0; i + 1 < lines.length; i += 2) {
    pairs.push([lines[i].trim(), lines[i + 1].trim()]);
  }
  const sections = pairs.filter(([c]) => c === "2").map(([, v]) => v);
  for (const reqSec of ["HEADER", "TABLES", "BLOCKS", "ENTITIES"]) {
    if (!sections.includes(reqSec)) errors.push(`Missing required ${reqSec} section.`);
  }
  const headerVars = new Set(pairs.filter(([c]) => c === "9").map(([, v]) => v));
  for (const reqVar of ["$ACADVER", "$MEASUREMENT", "$LUNITS", "$EXTMIN", "$EXTMAX"]) {
    if (!headerVars.has(reqVar)) errors.push(`Missing required HEADER variable ${reqVar}.`);
  }
  if (!pairs.some(([c, v]) => c === "1" && v === "AC1009")) errors.push("Missing $ACADVER AC1009.");
  if (pairs.some(([c, v]) => c === "0" && v === "ENDBLK")) errors.push("Forbidden orphan ENDBLK in empty BLOCKS section.");

  let inLayer = false;
  let hasLtype = false;
  const layerNames = [];
  for (let i = 0; i < pairs.length; i++) {
    const [code, val] = pairs[i];
    if (code === "2" && val === "LTYPE") hasLtype = true;
    if (code === "2" && val === "LAYER") inLayer = true;
    else if (inLayer && code === "0" && val === "ENDTAB") inLayer = false;
    else if (inLayer && code === "0" && val === "LAYER") {
      if (i + 1 < pairs.length && pairs[i + 1][0] === "2") layerNames.push(pairs[i + 1][1]);
    }
  }
  if (!hasLtype) errors.push("Missing LTYPE table in TABLES section.");
  if (!layerNames.includes("0")) errors.push("Missing required default layer '0' in LAYER table.");

  return { valid: errors.length === 0, errors, line_count: lines.length };
}

function triNormal(p1, p2, p3) {
  const ux = p2[0] - p1[0], uy = p2[1] - p1[1], uz = p2[2] - p1[2];
  const vx = p3[0] - p1[0], vy = p3[1] - p1[1], vz = p3[2] - p1[2];
  const nx = uy * vz - uz * vy;
  const ny = uz * vx - ux * vz;
  const nz = ux * vy - uy * vx;
  const mag = Math.sqrt(nx * nx + ny * ny + nz * nz);
  if (mag < 1e-12) return [0.0, 0.0, 1.0];
  return [nx / mag + 0.0, ny / mag + 0.0, nz / mag + 0.0];
}

function appendBoxTris(tris, x0, y0, z0, x1, y1, z1) {
  const v = [
    [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
    [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1],
  ];
  const faces = [
    [0, 2, 1], [0, 3, 2],
    [4, 5, 6], [4, 6, 7],
    [0, 1, 5], [0, 5, 4],
    [2, 3, 7], [2, 7, 6],
    [1, 2, 6], [1, 6, 5],
    [3, 0, 4], [3, 4, 7],
  ];
  for (const [a, b, c] of faces) tris.push([v[a], v[b], v[c]]);
}

function appendAnnulusTris(tris, rInner, rOuter, z0, z1, segments = 48) {
  const bi = [], bo = [], ti = [], to = [];
  for (let k = 0; k < segments; k++) {
    const ang = 2.0 * Math.PI * k / segments;
    const ca = Math.cos(ang), sa = Math.sin(ang);
    bi.push([rInner * ca, rInner * sa, z0]);
    bo.push([rOuter * ca, rOuter * sa, z0]);
    ti.push([rInner * ca, rInner * sa, z1]);
    to.push([rOuter * ca, rOuter * sa, z1]);
  }
  for (let k = 0; k < segments; k++) {
    const kn = (k + 1) % segments;
    tris.push([ti[k], to[k], to[kn]], [ti[k], to[kn], ti[kn]]);
    tris.push([bo[k], bi[k], bi[kn]], [bo[k], bi[kn], bo[kn]]);
    tris.push([bo[k], bo[kn], to[kn]], [bo[k], to[kn], to[k]]);
    tris.push([ti[k], ti[kn], bi[kn]], [ti[k], bi[kn], bi[k]]);
  }
}

function appendBoltedFlangeTris(tris, rInner, rOuter, rPcd, rHole, boltCount, z0, z1) {
  const minChordHalf = rPcd * Math.sin(Math.PI / boltCount);
  if (!(rInner + 0.5 < rPcd - rHole && rPcd + rHole < rOuter - 0.5 && rHole < minChordHalf - 0.5)) {
    appendAnnulusTris(tris, rInner, rOuter, z0, z1, 48);
    return;
  }

  const sub = 4;
  const mPts = 4 * sub;
  const seamAngles = Array.from({ length: boltCount }, (_, k) => 2.0 * Math.PI * k / boltCount);
  const radialSteps = Array.from({ length: sub + 1 }, (_, s) => rInner + (s / sub) * (rOuter - rInner));

  const pt = (r, ang, z) => [roundPy(r * Math.cos(ang), 4), roundPy(r * Math.sin(ang), 4), roundPy(z, 4)];

  for (let k = 0; k < boltCount; k++) {
    const kNext = (k + 1) % boltCount;
    const a0 = seamAngles[k];
    const a1 = kNext !== 0 ? seamAngles[kNext] : 2.0 * Math.PI;
    const aMid = 0.5 * (a0 + a1);
    const hcx = rPcd * Math.cos(aMid);
    const hcy = rPcd * Math.sin(aMid);

    const oBot = [], oTop = [];
    for (let s = 0; s < sub; s++) {
      const ang = s === 0 ? a0 : a0 + (s / sub) * (a1 - a0);
      oBot.push(pt(rOuter, ang, z0));
      oTop.push(pt(rOuter, ang, z1));
    }
    const angR = seamAngles[kNext];
    for (let s = sub; s > 0; s--) {
      oBot.push(pt(radialSteps[s], angR, z0));
      oTop.push(pt(radialSteps[s], angR, z1));
    }
    for (let s = 0; s < sub; s++) {
      const ang = s === 0 ? angR : a1 - (s / sub) * (a1 - a0);
      oBot.push(pt(rInner, ang, z0));
      oTop.push(pt(rInner, ang, z1));
    }
    const angL = seamAngles[k];
    for (let s = 0; s < sub; s++) {
      oBot.push(pt(radialSteps[s], angL, z0));
      oTop.push(pt(radialSteps[s], angL, z1));
    }

    const hBot = [], hTop = [];
    for (let j = 0; j < mPts; j++) {
      const phi = aMid + ((j - 2) * 2.0 * Math.PI) / mPts;
      const hx = roundPy(hcx + rHole * Math.cos(phi), 4);
      const hy = roundPy(hcy + rHole * Math.sin(phi), 4);
      hBot.push([hx, hy, roundPy(z0, 4)]);
      hTop.push([hx, hy, roundPy(z1, 4)]);
    }

    for (let j = 0; j < mPts; j++) {
      const jn = (j + 1) % mPts;
      tris.push([hTop[j], oTop[j], oTop[jn]], [hTop[j], oTop[jn], hTop[jn]]);
      tris.push([oBot[j], hBot[j], hBot[jn]], [oBot[j], hBot[jn], oBot[jn]]);
      tris.push([hBot[j], hTop[j], hTop[jn]], [hBot[j], hTop[jn], hBot[jn]]);
      if ((j >= 0 && j < sub) || (j >= 2 * sub && j < 3 * sub)) {
        tris.push([oBot[j], oBot[jn], oTop[jn]], [oBot[j], oTop[jn], oTop[j]]);
      }
    }
  }
}

function fmtZero(val, digits) {
  const v = Math.abs(val) < 0.5 * Math.pow(10, -digits) ? 0.0 : val;
  return (v + 0.0).toFixed(digits);
}

function formatAsciiStl(name, tris) {
  const out = [`solid ${name}`];
  for (const [p1, p2, p3] of tris) {
    const [nx, ny, nz] = triNormal(p1, p2, p3);
    out.push(`  facet normal ${fmtZero(nx, 6)} ${fmtZero(ny, 6)} ${fmtZero(nz, 6)}`);
    out.push("    outer loop");
    out.push(`      vertex ${fmtZero(p1[0], 4)} ${fmtZero(p1[1], 4)} ${fmtZero(p1[2], 4)}`);
    out.push(`      vertex ${fmtZero(p2[0], 4)} ${fmtZero(p2[1], 4)} ${fmtZero(p2[2], 4)}`);
    out.push(`      vertex ${fmtZero(p3[0], 4)} ${fmtZero(p3[1], 4)} ${fmtZero(p3[2], 4)}`);
    out.push("    endloop");
    out.push("  endfacet");
  }
  out.push(`endsolid ${name}`);
  return out.join("\n") + "\n";
}

export function generateFlangeStl(record, thicknessMm = null, boreMm = null) {
  const dnMm = posFloat(record.dn_mm, "dn_mm");
  const bore = boreMm !== null && boreMm !== undefined ? posFloat(boreMm, "bore_mm") : dnMm;
  const od = posFloat(record.od_mm, "od_mm");
  const pcd = posFloat(record.pcd_mm, "pcd_mm");
  const boltCount = posInt(record.bolt_count, "bolt_count", 3);
  const boltHole = posFloat(record.bolt_hole_mm, "bolt_hole_mm");
  const thk = posFloat(thicknessMm !== null && thicknessMm !== undefined ? thicknessMm : (record.thickness_mm ?? 20.0), "thickness_mm");
  if (bore >= od) throw new Error("bore_mm must be < od_mm.");

  const tris = [];
  appendBoltedFlangeTris(tris, bore / 2.0, od / 2.0, pcd / 2.0, boltHole / 2.0, boltCount, 0.0, thk);
  return formatAsciiStl(`flange_${record.dn}`, tris);
}

export function generateCoilStl(spec) {
  const g = coilGeom(spec);
  const { fl, fh, depth, headerW: hdrW } = g;
  const tris = [];
  appendBoxTris(tris, 0.0, 0.0, 0.0, fl, fh, depth);
  appendBoxTris(tris, -hdrW - 1.0, 10.0, 10.0, -1.0, fh - 10.0, depth - 10.0);
  appendBoxTris(tris, fl + 1.0, 10.0, 10.0, fl + hdrW + 1.0, fh - 10.0, depth - 10.0);
  appendBoxTris(tris, 0.0, fh + 1.0, 0.0, fl, fh + 25.0, depth);
  appendBoxTris(tris, 0.0, -25.0, 0.0, fl, -1.0, depth);
  return formatAsciiStl("open_hx_coil", tris);
}

export function checkStlWatertight(stlText) {
  const verts = [];
  const fverts = [];
  for (const line of stlText.split(/\r?\n/)) {
    const s = line.trim();
    if (s.startsWith("vertex ")) {
      const parts = s.split(/\s+/);
      if (parts.length !== 4) {
        return { watertight: false, triangles: 0, unmatched_edges: -1, non_manifold_edges: -1, degenerate_faces: -1, signed_volume_mm3: 0.0 };
      }
      verts.push(`${parts[1]}|${parts[2]}|${parts[3]}`);
      fverts.push([Number(parts[1]), Number(parts[2]), Number(parts[3])]);
    }
  }
  if (verts.length === 0 || verts.length % 3 !== 0) {
    return { watertight: false, triangles: 0, unmatched_edges: -1, non_manifold_edges: -1, degenerate_faces: -1, signed_volume_mm3: 0.0 };
  }

  const edgeCounts = new Map();
  let degenerate = 0;
  let signedVol6 = 0.0;

  for (let i = 0; i < verts.length; i += 3) {
    const a = verts[i], b = verts[i + 1], c = verts[i + 2];
    const fa = fverts[i], fb = fverts[i + 1], fc = fverts[i + 2];
    const ux = fb[0] - fa[0], uy = fb[1] - fa[1], uz = fb[2] - fa[2];
    const vx = fc[0] - fa[0], vy = fc[1] - fa[1], vz = fc[2] - fa[2];
    const cx = uy * vz - uz * vy, cy = uz * vx - ux * vz, cz = ux * vy - uy * vx;
    if (Math.sqrt(cx * cx + cy * cy + cz * cz) < 1e-10) degenerate++;
    signedVol6 += fa[0] * (fb[1] * fc[2] - fb[2] * fc[1]) - fa[1] * (fb[0] * fc[2] - fb[2] * fc[0]) + fa[2] * (fb[0] * fc[1] - fb[1] * fc[0]);

    for (const [u, v] of [[a, b], [b, c], [c, a]]) {
      const fwd = u < v;
      const key = fwd ? `${u}>${v}` : `${v}>${u}`;
      const rec = edgeCounts.get(key) || [0, 0];
      if (fwd) rec[0]++;
      else rec[1]++;
      edgeCounts.set(key, rec);
    }
  }

  let unmatched = 0, nonManifold = 0;
  for (const [pos, neg] of edgeCounts.values()) {
    if (pos !== neg) unmatched++;
    if (!(pos === 1 && neg === 1)) nonManifold++;
  }
  const vol = signedVol6 / 6.0;
  return {
    watertight: unmatched === 0 && nonManifold === 0 && degenerate === 0 && vol > 0.0,
    triangles: verts.length / 3,
    unmatched_edges: unmatched,
    non_manifold_edges: nonManifold,
    degenerate_faces: degenerate,
    signed_volume_mm3: roundPy(vol, 2),
  };
}

export function generateCoilScad(spec, flangeRecord = null) {
  const g = coilGeom(spec);
  const { fl, fh, rows, pt, od, fod, fp, depth, headerW: hdrW } = g;
  const fOd = flangeRecord ? Number(flangeRecord.od_mm) : 220.0;
  const fPcd = flangeRecord ? Number(flangeRecord.pcd_mm) : 180.0;
  const fDn = flangeRecord ? Number(flangeRecord.dn_mm) : 100.0;
  const fBolts = flangeRecord ? Number(flangeRecord.bolt_count) : 8;
  const fHole = flangeRecord ? Number(flangeRecord.bolt_hole_mm) : 18.0;
  const fThk = flangeRecord ? Number(flangeRecord.thickness_mm ?? 20.0) : 20.0;

  return `// Parametric Finned-Tube Heat Exchanger Assembly - OpenHX-Studio
finned_length = ${fl.toFixed(1)};
finned_height = ${fh.toFixed(1)};
coil_depth = ${depth.toFixed(1)};
header_width = ${hdrW.toFixed(1)};
rows = ${rows};
tube_pitch = ${pt.toFixed(1)};
tube_od = ${od.toFixed(1)};
fin_od = ${fod.toFixed(1)};
fin_pitch = ${fp.toFixed(2)};
flange_od = ${fOd.toFixed(1)};
flange_pcd = ${fPcd.toFixed(1)};
flange_bore = ${fDn.toFixed(1)};
flange_bolts = ${fBolts};
flange_hole = ${fHole.toFixed(1)};
flange_thickness = ${fThk.toFixed(1)};

module flange_ring() {
  difference() {
    cylinder(h=flange_thickness, d=flange_od, $fn=48);
    translate([0,0,-1]) cylinder(h=flange_thickness+2, d=flange_bore, $fn=48);
    for (i = [0:flange_bolts-1]) {
      ang = (i + 0.5) * 360 / flange_bolts;
      translate([0.5*flange_pcd*cos(ang), 0.5*flange_pcd*sin(ang), -1])
        cylinder(h=flange_thickness+2, d=flange_hole, $fn=24);
    }
  }
}

module coil_assembly() {
  cube([finned_length, finned_height, coil_depth]);
  translate([-header_width, 10, 10]) cube([header_width, finned_height-20, coil_depth-20]);
  translate([finned_length, 10, 10]) cube([header_width, finned_height-20, coil_depth-20]);
  translate([-header_width, finned_height*0.75, coil_depth*0.5]) rotate([0,-90,0]) flange_ring();
  translate([-header_width, finned_height*0.25, coil_depth*0.5]) rotate([0,-90,0]) flange_ring();
}

coil_assembly();
`;
}

export function generateConfirmationSvg(spec, summary = null) {
  const g = coilGeom(spec);
  const { fl, fh, rows, pt, od, depth } = g;
  const duty = summary?.total_duty_kw ?? "-";
  const mass = summary?.bare_core_mass_kg ?? "-";
  const flange = summary?.flange_label ?? "EN 1092-1 DN100 PN16";
  const scale = Math.min(560.0 / Math.max(fl, 100.0), 380.0 / Math.max(fh, 100.0));
  const wPx = fl * scale;
  const hPx = fh * scale;
  const x0 = 120.0;
  const y0 = 110.0;
  const dPx = Math.min(210.0, Math.max(50.0, depth * scale));
  const sx0 = x0 + wPx + 90.0;

  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1122 793">
  <rect width="1122" height="793" fill="#ffffff"/>
  <rect x="24" y="24" width="1074" height="745" fill="none" stroke="#0f172a" stroke-width="2"/>
  <text x="44" y="58" font-family="monospace" font-size="18" font-weight="bold" fill="#0f172a">2D CONFIRMATION DRAWING (PRELIMINARY) - OPEN-HX-STUDIO</text>
  <rect x="${x0.toFixed(1)}" y="${y0.toFixed(1)}" width="${wPx.toFixed(1)}" height="${hPx.toFixed(1)}" fill="#f8fafc" stroke="#0f172a" stroke-width="2"/>
  <rect x="${(x0 - 28).toFixed(1)}" y="${y0.toFixed(1)}" width="28" height="${hPx.toFixed(1)}" fill="#e2e8f0" stroke="#0f172a" stroke-width="1.5"/>
  <rect x="${(x0 + wPx).toFixed(1)}" y="${y0.toFixed(1)}" width="28" height="${hPx.toFixed(1)}" fill="#e2e8f0" stroke="#0f172a" stroke-width="1.5"/>
  <rect x="${sx0.toFixed(1)}" y="${y0.toFixed(1)}" width="${dPx.toFixed(1)}" height="${hPx.toFixed(1)}" fill="#f8fafc" stroke="#0f172a" stroke-width="2"/>
  <text x="${(x0 + wPx * 0.35).toFixed(1)}" y="${(y0 + hPx + 30).toFixed(1)}" font-family="monospace" font-size="14" fill="#0f172a">A (Length) = ${fl.toFixed(0)} mm</text>
  <text x="${(x0 - 85).toFixed(1)}" y="${(y0 + hPx * 0.5).toFixed(1)}" font-family="monospace" font-size="14" fill="#0f172a">B=${fh.toFixed(0)}</text>
  <text x="${sx0.toFixed(1)}" y="${(y0 + hPx + 30).toFixed(1)}" font-family="monospace" font-size="14" fill="#0f172a">C (Depth) = ${depth.toFixed(0)} mm (${rows}R)</text>
  <rect x="44" y="610" width="1034" height="135" fill="#f8fafc" stroke="#0f172a" stroke-width="1.5"/>
  <text x="64" y="642" font-family="monospace" font-size="14" fill="#0f172a">Envelope: ${fl.toFixed(0)} x ${fh.toFixed(0)} x ${depth.toFixed(0)} mm | Duty: ${duty} kW | Bare Core Mass: ${mass} kg</text>
  <text x="64" y="672" font-family="monospace" font-size="14" fill="#0f172a">Nozzle Flange: ${flange} | Tube OD/Pt: ${od.toFixed(1)} / ${pt.toFixed(1)} mm</text>
  <text x="64" y="704" font-family="monospace" font-size="12" fill="#475569">Generated by OpenHX-Studio - Equipment Engineering &amp; Fabrication Only</text>
</svg>
`;
}

export function generateDatasheetCsv(flatRows) {
  const esc = (v) => {
    const s = String(v ?? "");
    return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  return ["parameter,value,unit", ...flatRows.map(([p, v, u]) => `${esc(p)},${esc(v)},${esc(u)}`)].join("\n") + "\n";
}
