/**
 * OpenHX-Studio Browser & Node ESM CAD Exporters
 * Deterministic 1:1 parity mirror of src/open_hx/cad_export.py
 */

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
    "70", String(layers.length),
  ];
  for (const [name, color, ltype] of layers) {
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
  const dnMm = Number(record.dn_mm);
  const bore = boreMm !== null && boreMm !== undefined ? Number(boreMm) : dnMm;
  const od = Number(record.od_mm);
  const pcd = Number(record.pcd_mm);
  const boltCount = Number(record.bolt_count);
  const boltHole = Number(record.bolt_hole_mm);
  const std = String(record.standard);
  const pCls = String(record.pressure_class);
  const halfSpan = od * 0.65;

  const lines = [
    ...dxfHeader(-halfSpan, -halfSpan, halfSpan, halfSpan),
    ...dxfTables([
      ["OUTLINE", 7, "CONTINUOUS"],
      ["PCD", 1, "DASHDOT"],
      ["BOLT_HOLES", 3, "CONTINUOUS"],
      ["BORE", 4, "CONTINUOUS"],
      ["CENTERLINES", 8, "DASHDOT"],
      ["TEXT", 2, "CONTINUOUS"],
    ]),
    ...dxfBlocks(),
    "0", "SECTION", "2", "ENTITIES",
    ...dxfCircle("OUTLINE", 0.0, 0.0, od / 2.0),
    ...dxfCircle("BORE", 0.0, 0.0, bore / 2.0),
    ...dxfCircle("PCD", 0.0, 0.0, pcd / 2.0),
    ...dxfLine("CENTERLINES", -halfSpan * 0.88, 0.0, halfSpan * 0.88, 0.0),
    ...dxfLine("CENTERLINES", 0.0, -halfSpan * 0.88, 0.0, halfSpan * 0.88),
  ];

  for (let i = 0; i < boltCount; i++) {
    const ang = 2.0 * Math.PI * (i + 0.5) / boltCount;
    const bx = 0.5 * pcd * Math.cos(ang);
    const by = 0.5 * pcd * Math.sin(ang);
    lines.push(...dxfCircle("BOLT_HOLES", bx, by, boltHole / 2.0));
  }

  const txtH = Math.max(3.5, Math.round(od * 0.025 * 10) / 10);
  lines.push(...dxfText("TEXT", -od * 0.52, -od * 0.57, txtH, `${record.dn} ${std} ${pCls}`));
  lines.push(...dxfText(
    "TEXT",
    -od * 0.52,
    -od * 0.57 - txtH * 1.5,
    txtH * 0.85,
    `OD=${od.toFixed(1)}mm PCD=${pcd.toFixed(1)}mm ${boltCount}x${boltHole.toFixed(1)}mm`
  ));
  lines.push("0", "ENDSEC", "0", "EOF");
  return lines.join("\n") + "\n";
}

export function generateCoilDxf(spec) {
  const fl = Number(spec.finned_length_mm ?? 1200.0);
  const fh = Number(spec.finned_height_mm ?? 800.0);
  const rows = Number(spec.rows ?? 4);
  const pt = Number(spec.tube_pitch_mm ?? 50.0);
  const od = Number(spec.tube_od_mm ?? 21.3);
  const casingDepth = Math.max(120.0, rows * pt * 0.866 + 80.0);
  const headerW = Math.max(80.0, od * 3.0);

  const minX = -headerW - 60.0;
  const minY = -80.0;
  const maxX = fl + headerW + casingDepth + 120.0;
  const maxY = fh + 100.0;

  const lines = [
    ...dxfHeader(minX, minY, maxX, maxY),
    ...dxfTables([
      ["CASING", 7, "CONTINUOUS"],
      ["TUBES", 3, "CONTINUOUS"],
      ["HEADERS", 4, "CONTINUOUS"],
      ["CENTERLINES", 8, "DASHDOT"],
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
  const lines = dxfText.trimEnd().split(/\r?\n/);
  const errors = [];
  if (lines.length < 20 || lines[lines.length - 1].trim() !== "EOF") errors.push("Missing EOF.");
  if (!lines.includes("AC1009")) errors.push("Missing AC1009.");
  if (dxfText.includes("$INSUNITS")) errors.push("Forbidden $INSUNITS.");
  if (dxfText.includes("AcDb")) errors.push("Forbidden AcDb.");
  if (lines.includes("ENDBLK")) errors.push("Forbidden ENDBLK.");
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

function formatAsciiStl(name, tris) {
  const out = [`solid ${name}`];
  for (const [p1, p2, p3] of tris) {
    const [nx, ny, nz] = triNormal(p1, p2, p3);
    out.push(`  facet normal ${nx.toFixed(6)} ${ny.toFixed(6)} ${nz.toFixed(6)}`);
    out.push("    outer loop");
    out.push(`      vertex ${p1[0].toFixed(4)} ${p1[1].toFixed(4)} ${p1[2].toFixed(4)}`);
    out.push(`      vertex ${p2[0].toFixed(4)} ${p2[1].toFixed(4)} ${p2[2].toFixed(4)}`);
    out.push(`      vertex ${p3[0].toFixed(4)} ${p3[1].toFixed(4)} ${p3[2].toFixed(4)}`);
    out.push("    endloop");
    out.push("  endfacet");
  }
  out.push(`endsolid ${name}`);
  return out.join("\n") + "\n";
}

export function generateFlangeStl(record, thicknessMm = 22.0, boreMm = null) {
  const dnMm = Number(record.dn_mm);
  const bore = boreMm !== null && boreMm !== undefined ? Number(boreMm) : dnMm;
  const od = Number(record.od_mm);
  const tris = [];
  appendAnnulusTris(tris, bore / 2.0, od / 2.0, 0.0, thicknessMm, 48);
  return formatAsciiStl(`flange_${record.dn}`, tris);
}

export function generateCoilStl(spec) {
  const fl = Number(spec.finned_length_mm ?? 1200.0);
  const fh = Number(spec.finned_height_mm ?? 800.0);
  const rows = Number(spec.rows ?? 4);
  const pt = Number(spec.tube_pitch_mm ?? 50.0);
  const od = Number(spec.tube_od_mm ?? 21.3);
  const depth = Math.max(120.0, rows * pt * 0.866 + 80.0);
  const hdrW = Math.max(60.0, od * 2.5);
  const tris = [];
  appendBoxTris(tris, 0.0, 0.0, 0.0, fl, fh, depth);
  appendBoxTris(tris, -hdrW - 1.0, 10.0, 10.0, -1.0, fh - 10.0, depth - 10.0);
  appendBoxTris(tris, fl + 1.0, 10.0, 10.0, fl + hdrW + 1.0, fh - 10.0, depth - 10.0);
  appendBoxTris(tris, 0.0, fh + 1.0, 0.0, fl, fh + 25.0, depth);
  appendBoxTris(tris, 0.0, -25.0, 0.0, fl, -1.0, depth);
  return formatAsciiStl("open_hx_coil", tris);
}

export function generateCoilScad(spec, flangeRecord = null) {
  const fl = Number(spec.finned_length_mm ?? 1200.0);
  const fh = Number(spec.finned_height_mm ?? 800.0);
  const rows = Number(spec.rows ?? 4);
  const pt = Number(spec.tube_pitch_mm ?? 50.0);
  const od = Number(spec.tube_od_mm ?? 21.3);
  const fod = Number(spec.fin_od_mm ?? 43.0);
  const fp = Number(spec.fin_pitch_mm ?? 3.2);
  const depth = Math.max(120.0, rows * pt * 0.866 + 80.0);
  const fOd = flangeRecord ? Number(flangeRecord.od_mm) : 220.0;
  const fPcd = flangeRecord ? Number(flangeRecord.pcd_mm) : 180.0;
  const fDn = flangeRecord ? Number(flangeRecord.dn_mm) : 100.0;
  const fBolts = flangeRecord ? Number(flangeRecord.bolt_count) : 8;
  const fHole = flangeRecord ? Number(flangeRecord.bolt_hole_mm) : 18.0;

  return `// Parametric Finned-Tube Heat Exchanger Assembly - OpenHX-Studio
finned_length = ${fl.toFixed(1)};
finned_height = ${fh.toFixed(1)};
coil_depth = ${depth.toFixed(1)};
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

module flange_ring() {
  difference() {
    cylinder(h=22, d=flange_od, $fn=48);
    translate([0,0,-1]) cylinder(h=24, d=flange_bore, $fn=48);
    for (i = [0:flange_bolts-1]) {
      ang = (i + 0.5) * 360 / flange_bolts;
      translate([0.5*flange_pcd*cos(ang), 0.5*flange_pcd*sin(ang), -1])
        cylinder(h=24, d=flange_hole, $fn=24);
    }
  }
}

module coil_assembly() {
  cube([finned_length, finned_height, coil_depth]);
  translate([-70, 15, 15]) cube([70, finned_height-30, coil_depth-30]);
  translate([finned_length, 15, 15]) cube([70, finned_height-30, coil_depth-30]);
  translate([-70, finned_height*0.75, coil_depth*0.5]) rotate([0,-90,0]) flange_ring();
  translate([-70, finned_height*0.25, coil_depth*0.5]) rotate([0,-90,0]) flange_ring();
}

coil_assembly();
`;
}

export function generateConfirmationSvg(spec, summary = null) {
  const fl = Number(spec.finned_length_mm ?? 1200.0);
  const fh = Number(spec.finned_height_mm ?? 800.0);
  const rows = Number(spec.rows ?? 4);
  const pt = Number(spec.tube_pitch_mm ?? 50.0);
  const depth = Math.max(120.0, rows * pt * 0.866 + 80.0);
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
  <text x="64" y="672" font-family="monospace" font-size="14" fill="#0f172a">Nozzle Flange: ${flange} | Tube OD/Pt: ${spec.tube_od_mm ?? 21.3} / ${pt.toFixed(1)} mm</text>
  <text x="64" y="704" font-family="monospace" font-size="12" fill="#475569">Fabricated by MAZELU Heat Exchange (sales@wxjnhr.com) - Equipment Engineering &amp; Fabrication Only</text>
</svg>
`;
}

export function generateDatasheetCsv(flatRows) {
  const esc = (v) => {
    const s = String(v ?? "");
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  return ["parameter,value,unit", ...flatRows.map(([p, v, u]) => `${esc(p)},${esc(v)},${esc(u)}`)].join("\n") + "\n";
}
