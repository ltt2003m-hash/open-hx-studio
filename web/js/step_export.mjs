/**
 * OpenHX-Studio 浏览器与 Node ESM 零依赖 ISO 10303-21 (AP214/AP203) STEP B-Rep 导出与校验引擎
 * 与 src/open_hx/step_export.py 保持严格 1:1 字节级与数值一致性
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

function normZero(val, digits = 6) {
  const f = Number(val);
  if (Math.abs(f) < 0.5 * Math.pow(10, -digits)) return 0.0;
  return f + 0.0;
}

function fmtReal(val, digits = 6) {
  return normZero(val, digits).toFixed(digits);
}

function fmtPt(pt) {
  return `(${fmtReal(pt[0], 6)},${fmtReal(pt[1], 6)},${fmtReal(pt[2], 6)})`;
}

function fmtDir(vec) {
  const mag = Math.sqrt(vec[0] * vec[0] + vec[1] * vec[1] + vec[2] * vec[2]);
  const [ux, uy, uz] = mag < 1e-12 ? [0.0, 0.0, 1.0] : [vec[0] / mag, vec[1] / mag, vec[2] / mag];
  return `(${fmtReal(ux, 8)},${fmtReal(uy, 8)},${fmtReal(uz, 8)})`;
}

function cross(a, b) {
  return [
    a[1] * b[2] - a[2] * b[1],
    a[2] * b[0] - a[0] * b[2],
    a[0] * b[1] - a[1] * b[0],
  ];
}

function dot(a, b) {
  return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

function sub(a, b) {
  return [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
}

function normVec(v) {
  const m = Math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);
  if (m < 1e-12) return [0.0, 0.0, 1.0];
  return [v[0] / m, v[1] / m, v[2] / m];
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

function buildFrame(zDir, xDir = null) {
  const w = normVec(zDir);
  let u = null;
  if (xDir !== null && xDir !== undefined) {
    const xr = normVec(xDir);
    const dw = dot(xr, w);
    const proj = [xr[0] - w[0] * dw, xr[1] - w[1] * dw, xr[2] - w[2] * dw];
    if (Math.sqrt(proj[0] * proj[0] + proj[1] * proj[1] + proj[2] * proj[2]) > 1e-9) {
      u = normVec(proj);
    }
  }
  if (u === null) {
    const ref = Math.abs(w[0]) < 0.9 ? [1.0, 0.0, 0.0] : [0.0, 1.0, 0.0];
    u = normVec(cross(ref, w));
  }
  const v = normVec(cross(w, u));
  return [u, v, w];
}

function localPt(origin, u, v, w, lx, ly, lz) {
  return [
    origin[0] + lx * u[0] + ly * v[0] + lz * w[0],
    origin[1] + lx * u[1] + ly * v[1] + lz * w[1],
    origin[2] + lx * u[2] + ly * v[2] + lz * w[2],
  ];
}

class StepBuilder {
  /** ISO 10303-21 AP214 纯 JS 实体构建器（与 Python _StepBuilder 1:1 对齐）。 */
  constructor(productName, description) {
    this.productName = productName;
    this.description = description;
    this._entities = [];
    this.solids = [];
  }

  add(body) {
    const eid = this._entities.length + 1;
    this._entities.push(`#${eid}=${body};`);
    return eid;
  }

  pt(xyz) {
    return this.add(`CARTESIAN_POINT('',${fmtPt(xyz)})`);
  }

  dir(vec) {
    return this.add(`DIRECTION('',${fmtDir(vec)})`);
  }

  axis2(origin, zDir, xDir) {
    const p = this.pt(origin);
    const zd = this.dir(zDir);
    const xd = this.dir(xDir);
    return this.add(`AXIS2_PLACEMENT_3D('',#${p},#${zd},#${xd})`);
  }

  vertex(xyz) {
    const p = this.pt(xyz);
    return this.add(`VERTEX_POINT('',#${p})`);
  }

  lineEdge(v1, v2, p1, p2) {
    const dx = p2[0] - p1[0], dy = p2[1] - p1[1], dz = p2[2] - p1[2];
    const mag = Math.sqrt(dx * dx + dy * dy + dz * dz);
    if (mag < 1e-12) throw new Error("Degenerate zero-length LINE edge in STEP builder.");
    const pId = this.pt(p1);
    const dId = this.dir([dx / mag, dy / mag, dz / mag]);
    const vecId = this.add(`VECTOR('',#${dId},${fmtReal(mag, 6)})`);
    const lnId = this.add(`LINE('',#${pId},#${vecId})`);
    return this.add(`EDGE_CURVE('',#${v1},#${v2},#${lnId},.T.)`);
  }

  circleEdge(v1, v2, center, radius, zDir = [0.0, 0.0, 1.0], xDir = [1.0, 0.0, 0.0]) {
    const ax = this.axis2(center, zDir, xDir);
    const cId = this.add(`CIRCLE('',#${ax},${fmtReal(radius, 6)})`);
    return this.add(`EDGE_CURVE('',#${v1},#${v2},#${cId},.T.)`);
  }

  orientedLoop(edgeSpecs) {
    const oeIds = [];
    for (const [ecId, orient] of edgeSpecs) {
      const flag = orient ? ".T." : ".F.";
      const oe = this.add(`ORIENTED_EDGE('',*,*,#${ecId},${flag})`);
      oeIds.push(`#${oe}`);
    }
    return this.add(`EDGE_LOOP('',(${oeIds.join(",")}))`);
  }

  advFace(outerLoop, surfId, sameSense, innerLoops = null) {
    const bounds = [`#${this.add(`FACE_OUTER_BOUND('',#${outerLoop},.T.)`)}`];
    if (innerLoops) {
      for (const il of innerLoops) {
        bounds.push(`#${this.add(`FACE_BOUND('',#${il},.T.)`)}`);
      }
    }
    const sense = sameSense ? ".T." : ".F.";
    return this.add(`ADVANCED_FACE('',(${bounds.join(",")}),#${surfId},${sense})`);
  }

  addSolid(name, faceIds) {
    const shell = this.add(`CLOSED_SHELL('',(${faceIds.map((f) => `#${f}`).join(",")}))`);
    const solid = this.add(`MANIFOLD_SOLID_BREP('${name}',#${shell})`);
    this.solids.push(solid);
    return solid;
  }

  addBoxSolid(name, x0, y0, z0, x1, y1, z1) {
    const pts = [
      [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
      [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1],
    ];
    const vs = pts.map((p) => this.vertex(p));
    const edgePairs = [
      [0, 1], [1, 2], [2, 3], [3, 0],
      [4, 5], [5, 6], [6, 7], [7, 4],
      [0, 4], [1, 5], [2, 6], [3, 7],
    ];
    const es = edgePairs.map(([a, b]) => this.lineEdge(vs[a], vs[b], pts[a], pts[b]));

    const faceDefs = [
      [pts[0], [0.0, 0.0, -1.0], [1.0, 0.0, 0.0], [[es[3], false], [es[2], false], [es[1], false], [es[0], false]]],
      [pts[4], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0], [[es[4], true], [es[5], true], [es[6], true], [es[7], true]]],
      [pts[0], [0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [[es[0], true], [es[9], true], [es[4], false], [es[8], false]]],
      [pts[2], [0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [[es[2], true], [es[11], true], [es[6], false], [es[10], false]]],
      [pts[1], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [[es[1], true], [es[10], true], [es[5], false], [es[9], false]]],
      [pts[3], [-1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [[es[3], true], [es[8], true], [es[7], false], [es[11], false]]],
    ];
    const faces = [];
    for (const [orig, nDir, xDir, eloop] of faceDefs) {
      const ax = this.axis2(orig, nDir, xDir);
      const pl = this.add(`PLANE('',#${ax})`);
      const lp = this.orientedLoop(eloop);
      faces.push(this.advFace(lp, pl, true));
    }
    return this.addSolid(name, faces);
  }

  addPerforatedCylinderSolid(name, cx, cy, z0, z1, rOuter, holes = []) {
    const faces = [];
    const vb0 = this.vertex([cx + rOuter, cy, z0]);
    const vb1 = this.vertex([cx - rOuter, cy, z0]);
    const vt0 = this.vertex([cx + rOuter, cy, z1]);
    const vt1 = this.vertex([cx - rOuter, cy, z1]);

    const cb1 = this.circleEdge(vb0, vb1, [cx, cy, z0], rOuter);
    const cb2 = this.circleEdge(vb1, vb0, [cx, cy, z0], rOuter);
    const ct1 = this.circleEdge(vt0, vt1, [cx, cy, z1], rOuter);
    const ct2 = this.circleEdge(vt1, vt0, [cx, cy, z1], rOuter);
    const ev0 = this.lineEdge(vb0, vt0, [cx + rOuter, cy, z0], [cx + rOuter, cy, z1]);
    const ev1 = this.lineEdge(vb1, vt1, [cx - rOuter, cy, z0], [cx - rOuter, cy, z1]);

    const cylOut = this.add(`CYLINDRICAL_SURFACE('',#${this.axis2([cx, cy, z0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0])},${fmtReal(rOuter, 6)})`);
    const lpO1 = this.orientedLoop([[cb1, true], [ev1, true], [ct1, false], [ev0, false]]);
    const lpO2 = this.orientedLoop([[cb2, true], [ev0, true], [ct2, false], [ev1, false]]);
    faces.push(this.advFace(lpO1, cylOut, true));
    faces.push(this.advFace(lpO2, cylOut, true));

    const topInnerLoops = [];
    const botInnerLoops = [];

    for (const [hx, hy, hr] of holes) {
      const hvb0 = this.vertex([hx + hr, hy, z0]);
      const hvb1 = this.vertex([hx - hr, hy, z0]);
      const hvt0 = this.vertex([hx + hr, hy, z1]);
      const hvt1 = this.vertex([hx - hr, hy, z1]);

      const hcb1 = this.circleEdge(hvb0, hvb1, [hx, hy, z0], hr);
      const hcb2 = this.circleEdge(hvb1, hvb0, [hx, hy, z0], hr);
      const hct1 = this.circleEdge(hvt0, hvt1, [hx, hy, z1], hr);
      const hct2 = this.circleEdge(hvt1, hvt0, [hx, hy, z1], hr);
      const hev0 = this.lineEdge(hvb0, hvt0, [hx + hr, hy, z0], [hx + hr, hy, z1]);
      const hev1 = this.lineEdge(hvb1, hvt1, [hx - hr, hy, z0], [hx - hr, hy, z1]);

      const cylHole = this.add(`CYLINDRICAL_SURFACE('',#${this.axis2([hx, hy, z0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0])},${fmtReal(hr, 6)})`);
      const lpH1 = this.orientedLoop([[hcb1, false], [hev0, true], [hct1, true], [hev1, false]]);
      const lpH2 = this.orientedLoop([[hcb2, false], [hev1, true], [hct2, true], [hev0, false]]);
      faces.push(this.advFace(lpH1, cylHole, false));
      faces.push(this.advFace(lpH2, cylHole, false));

      topInnerLoops.push(this.orientedLoop([[hct2, false], [hct1, false]]));
      botInnerLoops.push(this.orientedLoop([[hcb1, true], [hcb2, true]]));
    }

    const plTop = this.add(`PLANE('',#${this.axis2([cx, cy, z1], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0])})`);
    const lpTopOut = this.orientedLoop([[ct1, true], [ct2, true]]);
    faces.push(this.advFace(lpTopOut, plTop, true, topInnerLoops));

    const plBot = this.add(`PLANE('',#${this.axis2([cx, cy, z0], [0.0, 0.0, -1.0], [1.0, 0.0, 0.0])})`);
    const lpBotOut = this.orientedLoop([[cb2, false], [cb1, false]]);
    faces.push(this.advFace(lpBotOut, plBot, true, botInnerLoops));

    return this.addSolid(name, faces);
  }

  addOrientedCylinderSolid(name, origin, axisDir, xDir, length, rOuter, holes = null) {
    const [u, v, w] = buildFrame(axisDir, xDir);
    const holeList = holes ? [...holes] : [];
    const faces = [];

    const pB0 = localPt(origin, u, v, w, rOuter, 0.0, 0.0);
    const pB1 = localPt(origin, u, v, w, -rOuter, 0.0, 0.0);
    const pT0 = localPt(origin, u, v, w, rOuter, 0.0, length);
    const pT1 = localPt(origin, u, v, w, -rOuter, 0.0, length);

    const vb0 = this.vertex(pB0);
    const vb1 = this.vertex(pB1);
    const vt0 = this.vertex(pT0);
    const vt1 = this.vertex(pT1);

    const cBot = origin;
    const cTop = localPt(origin, u, v, w, 0.0, 0.0, length);
    const cb1 = this.circleEdge(vb0, vb1, cBot, rOuter, w, u);
    const cb2 = this.circleEdge(vb1, vb0, cBot, rOuter, w, u);
    const ct1 = this.circleEdge(vt0, vt1, cTop, rOuter, w, u);
    const ct2 = this.circleEdge(vt1, vt0, cTop, rOuter, w, u);
    const ev0 = this.lineEdge(vb0, vt0, pB0, pT0);
    const ev1 = this.lineEdge(vb1, vt1, pB1, pT1);

    const cylOut = this.add(`CYLINDRICAL_SURFACE('',#${this.axis2(cBot, w, u)},${fmtReal(rOuter, 6)})`);
    faces.push(this.advFace(this.orientedLoop([[cb1, true], [ev1, true], [ct1, false], [ev0, false]]), cylOut, true));
    faces.push(this.advFace(this.orientedLoop([[cb2, true], [ev0, true], [ct2, false], [ev1, false]]), cylOut, true));

    const topInnerLoops = [];
    const botInnerLoops = [];
    for (const [hx, hy, hr] of holeList) {
      const hpB0 = localPt(origin, u, v, w, hx + hr, hy, 0.0);
      const hpB1 = localPt(origin, u, v, w, hx - hr, hy, 0.0);
      const hpT0 = localPt(origin, u, v, w, hx + hr, hy, length);
      const hpT1 = localPt(origin, u, v, w, hx - hr, hy, length);
      const hvb0 = this.vertex(hpB0);
      const hvb1 = this.vertex(hpB1);
      const hvt0 = this.vertex(hpT0);
      const hvt1 = this.vertex(hpT1);

      const hcB = localPt(origin, u, v, w, hx, hy, 0.0);
      const hcT = localPt(origin, u, v, w, hx, hy, length);
      const hcb1 = this.circleEdge(hvb0, hvb1, hcB, hr, w, u);
      const hcb2 = this.circleEdge(hvb1, hvb0, hcB, hr, w, u);
      const hct1 = this.circleEdge(hvt0, hvt1, hcT, hr, w, u);
      const hct2 = this.circleEdge(hvt1, hvt0, hcT, hr, w, u);
      const hev0 = this.lineEdge(hvb0, hvt0, hpB0, hpT0);
      const hev1 = this.lineEdge(hvb1, hvt1, hpB1, hpT1);

      const cylH = this.add(`CYLINDRICAL_SURFACE('',#${this.axis2(hcB, w, u)},${fmtReal(hr, 6)})`);
      faces.push(this.advFace(this.orientedLoop([[hcb1, false], [hev0, true], [hct1, true], [hev1, false]]), cylH, false));
      faces.push(this.advFace(this.orientedLoop([[hcb2, false], [hev1, true], [hct2, true], [hev0, false]]), cylH, false));
      topInnerLoops.push(this.orientedLoop([[hct2, false], [hct1, false]]));
      botInnerLoops.push(this.orientedLoop([[hcb1, true], [hcb2, true]]));
    }

    const plTop = this.add(`PLANE('',#${this.axis2(cTop, w, u)})`);
    faces.push(this.advFace(this.orientedLoop([[ct1, true], [ct2, true]]), plTop, true, topInnerLoops));
    const plBot = this.add(`PLANE('',#${this.axis2(cBot, [-w[0], -w[1], -w[2]], u)})`);
    faces.push(this.advFace(this.orientedLoop([[cb2, false], [cb1, false]]), plBot, true, botInnerLoops));
    return this.addSolid(name, faces);
  }

  _addSlotThroughFaces(origin, u, v, w, lz, sx, sy, halfStraight, rSlot, faces, topInnerLoops, botInnerLoops) {
    const d = halfStraight;
    const r = rSlot;
    const pB = [
      localPt(origin, u, v, w, sx + d, sy - r, 0.0),
      localPt(origin, u, v, w, sx + d, sy + r, 0.0),
      localPt(origin, u, v, w, sx - d, sy + r, 0.0),
      localPt(origin, u, v, w, sx - d, sy - r, 0.0),
    ];
    const pT = [
      localPt(origin, u, v, w, sx + d, sy - r, lz),
      localPt(origin, u, v, w, sx + d, sy + r, lz),
      localPt(origin, u, v, w, sx - d, sy + r, lz),
      localPt(origin, u, v, w, sx - d, sy - r, lz),
    ];
    const vb = pB.map((p) => this.vertex(p));
    const vt = pT.map((p) => this.vertex(p));
    const ev = [0, 1, 2, 3].map((k) => this.lineEdge(vb[k], vt[k], pB[k], pT[k]));

    const crB = localPt(origin, u, v, w, sx + d, sy, 0.0);
    const crT = localPt(origin, u, v, w, sx + d, sy, lz);
    const clB = localPt(origin, u, v, w, sx - d, sy, 0.0);
    const clT = localPt(origin, u, v, w, sx - d, sy, lz);

    const cbr = this.circleEdge(vb[0], vb[1], crB, r, w, u);
    const ctr = this.circleEdge(vt[0], vt[1], crT, r, w, u);
    const lbt = this.lineEdge(vb[1], vb[2], pB[1], pB[2]);
    const ltt = this.lineEdge(vt[1], vt[2], pT[1], pT[2]);
    const cbl = this.circleEdge(vb[2], vb[3], clB, r, w, u);
    const ctl = this.circleEdge(vt[2], vt[3], clT, r, w, u);
    const lbb = this.lineEdge(vb[3], vb[0], pB[3], pB[0]);
    const ltb = this.lineEdge(vt[3], vt[0], pT[3], pT[0]);

    const cylR = this.add(`CYLINDRICAL_SURFACE('',#${this.axis2(crB, w, u)},${fmtReal(r, 6)})`);
    faces.push(this.advFace(this.orientedLoop([[cbr, false], [ev[0], true], [ctr, true], [ev[1], false]]), cylR, false));

    const negV = [-v[0], -v[1], -v[2]];
    const negU = [-u[0], -u[1], -u[2]];
    const plUp = this.add(`PLANE('',#${this.axis2(pB[1], negV, negU)})`);
    faces.push(this.advFace(this.orientedLoop([[lbt, false], [ev[1], true], [ltt, true], [ev[2], false]]), plUp, true));

    const cylL = this.add(`CYLINDRICAL_SURFACE('',#${this.axis2(clB, w, u)},${fmtReal(r, 6)})`);
    faces.push(this.advFace(this.orientedLoop([[cbl, false], [ev[2], true], [ctl, true], [ev[3], false]]), cylL, false));

    const plDn = this.add(`PLANE('',#${this.axis2(pB[3], v, u)})`);
    faces.push(this.advFace(this.orientedLoop([[lbb, false], [ev[3], true], [ltb, true], [ev[0], false]]), plDn, true));

    topInnerLoops.push(this.orientedLoop([[ctr, false], [ltb, false], [ctl, false], [ltt, false]]));
    botInnerLoops.push(this.orientedLoop([[cbr, true], [lbt, true], [cbl, true], [lbb, true]]));
  }

  addPerforatedPlateSolid(name, origin, xDir, zDir, lx, ly, lz, holes = null, slots = null) {
    const [u, v, w] = buildFrame(zDir, xDir);
    const pts = [
      localPt(origin, u, v, w, 0.0, 0.0, 0.0),
      localPt(origin, u, v, w, lx, 0.0, 0.0),
      localPt(origin, u, v, w, lx, ly, 0.0),
      localPt(origin, u, v, w, 0.0, ly, 0.0),
      localPt(origin, u, v, w, 0.0, 0.0, lz),
      localPt(origin, u, v, w, lx, 0.0, lz),
      localPt(origin, u, v, w, lx, ly, lz),
      localPt(origin, u, v, w, 0.0, ly, lz),
    ];
    const vs = pts.map((p) => this.vertex(p));
    const edgePairs = [
      [0, 1], [1, 2], [2, 3], [3, 0],
      [4, 5], [5, 6], [6, 7], [7, 4],
      [0, 4], [1, 5], [2, 6], [3, 7],
    ];
    const es = edgePairs.map(([a, b]) => this.lineEdge(vs[a], vs[b], pts[a], pts[b]));

    const negU = [-u[0], -u[1], -u[2]];
    const negV = [-v[0], -v[1], -v[2]];
    const negW = [-w[0], -w[1], -w[2]];
    const sideDefs = [
      [pts[0], negV, u, [[es[0], true], [es[9], true], [es[4], false], [es[8], false]]],
      [pts[2], v, negU, [[es[2], true], [es[11], true], [es[6], false], [es[10], false]]],
      [pts[1], u, v, [[es[1], true], [es[10], true], [es[5], false], [es[9], false]]],
      [pts[3], negU, negV, [[es[3], true], [es[8], true], [es[7], false], [es[11], false]]],
    ];
    const faces = [];
    for (const [orig, nDir, xd, eloop] of sideDefs) {
      const pl = this.add(`PLANE('',#${this.axis2(orig, nDir, xd)})`);
      faces.push(this.advFace(this.orientedLoop(eloop), pl, true));
    }

    const topInner = [];
    const botInner = [];
    for (const [hx, hy, hr] of (holes || [])) {
      const hb0 = localPt(origin, u, v, w, hx + hr, hy, 0.0);
      const hb1 = localPt(origin, u, v, w, hx - hr, hy, 0.0);
      const ht0 = localPt(origin, u, v, w, hx + hr, hy, lz);
      const ht1 = localPt(origin, u, v, w, hx - hr, hy, lz);
      const hvb0 = this.vertex(hb0), hvb1 = this.vertex(hb1), hvt0 = this.vertex(ht0), hvt1 = this.vertex(ht1);
      const hcb = localPt(origin, u, v, w, hx, hy, 0.0);
      const hct = localPt(origin, u, v, w, hx, hy, lz);
      const hcb1 = this.circleEdge(hvb0, hvb1, hcb, hr, w, u);
      const hcb2 = this.circleEdge(hvb1, hvb0, hcb, hr, w, u);
      const hct1 = this.circleEdge(hvt0, hvt1, hct, hr, w, u);
      const hct2 = this.circleEdge(hvt1, hvt0, hct, hr, w, u);
      const hev0 = this.lineEdge(hvb0, hvt0, hb0, ht0);
      const hev1 = this.lineEdge(hvb1, hvt1, hb1, ht1);
      const cylH = this.add(`CYLINDRICAL_SURFACE('',#${this.axis2(hcb, w, u)},${fmtReal(hr, 6)})`);
      faces.push(this.advFace(this.orientedLoop([[hcb1, false], [hev0, true], [hct1, true], [hev1, false]]), cylH, false));
      faces.push(this.advFace(this.orientedLoop([[hcb2, false], [hev1, true], [hct2, true], [hev0, false]]), cylH, false));
      topInner.push(this.orientedLoop([[hct2, false], [hct1, false]]));
      botInner.push(this.orientedLoop([[hcb1, true], [hcb2, true]]));
    }

    for (const [sx, sy, dHalf, rSlot] of (slots || [])) {
      this._addSlotThroughFaces(origin, u, v, w, lz, sx, sy, dHalf, rSlot, faces, topInner, botInner);
    }

    const plBot = this.add(`PLANE('',#${this.axis2(pts[0], negW, u)})`);
    faces.push(this.advFace(this.orientedLoop([[es[3], false], [es[2], false], [es[1], false], [es[0], false]]), plBot, true, botInner));

    const plTop = this.add(`PLANE('',#${this.axis2(pts[4], w, u)})`);
    faces.push(this.advFace(this.orientedLoop([[es[4], true], [es[5], true], [es[6], true], [es[7], true]]), plTop, true, topInner));
    return this.addSolid(name, faces);
  }

  addCChannelSolid(name, x0, x1, y0, y1, z0, z1, thk = 3.0, openUp = true, webSlots = null) {
    let prof, webOuterIdx, webInnerIdx, webSlotOrigin, webU, webV, webW;
    if (openUp) {
      prof = [
        [y0, z1],
        [y0, z0],
        [y1, z0],
        [y1, z0 + thk],
        [y0 + thk, z0 + thk],
        [y0 + thk, z1 - thk],
        [y1, z1 - thk],
        [y1, z1],
      ];
      webOuterIdx = 0;
      webInnerIdx = 4;
      webSlotOrigin = [x0, y0, z1];
      webU = [1.0, 0.0, 0.0];
      webV = [0.0, 0.0, -1.0];
      webW = [0.0, 1.0, 0.0];
    } else {
      prof = [
        [y1, z0],
        [y1, z1],
        [y0, z1],
        [y0, z1 - thk],
        [y1 - thk, z1 - thk],
        [y1 - thk, z0 + thk],
        [y0, z0 + thk],
        [y0, z0],
      ];
      webOuterIdx = 0;
      webInnerIdx = 4;
      webSlotOrigin = [x0, y1, z0];
      webU = [1.0, 0.0, 0.0];
      webV = [0.0, 0.0, 1.0];
      webW = [0.0, -1.0, 0.0];
    }

    const nP = prof.length;
    const ptsL = prof.map(([py, pz]) => [x0, py, pz]);
    const ptsR = prof.map(([py, pz]) => [x1, py, pz]);
    const vsL = ptsL.map((p) => this.vertex(p));
    const vsR = ptsR.map((p) => this.vertex(p));

    const eb = prof.map((_, i) => this.lineEdge(vsL[i], vsL[(i + 1) % nP], ptsL[i], ptsL[(i + 1) % nP]));
    const et = prof.map((_, i) => this.lineEdge(vsR[i], vsR[(i + 1) % nP], ptsR[i], ptsR[(i + 1) % nP]));
    const ex = prof.map((_, i) => this.lineEdge(vsL[i], vsR[i], ptsL[i], ptsR[i]));

    const faces = [];
    const webTopInners = [];
    const webBotInners = [];
    for (const [sxAbs, szAbs, dHalf, rSlot] of (webSlots || [])) {
      const svLocal = openUp ? (z1 - szAbs) : (szAbs - z0);
      this._addSlotThroughFaces(
        webSlotOrigin, webU, webV, webW, thk,
        sxAbs - x0, svLocal, dHalf, rSlot,
        faces, webTopInners, webBotInners,
      );
    }

    const plL = this.add(`PLANE('',#${this.axis2(ptsL[0], [-1.0, 0.0, 0.0], [0.0, 1.0, 0.0])})`);
    const capL = [];
    for (let i = nP - 1; i >= 0; i--) capL.push([eb[i], false]);
    faces.push(this.advFace(this.orientedLoop(capL), plL, true));

    const plR = this.add(`PLANE('',#${this.axis2(ptsR[0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0])})`);
    const capR = [];
    for (let i = 0; i < nP; i++) capR.push([et[i], true]);
    faces.push(this.advFace(this.orientedLoop(capR), plR, true));

    for (let i = 0; i < nP; i++) {
      const inext = (i + 1) % nP;
      const pA = ptsL[i], pB = ptsL[inext];
      const dSeg = normVec(sub(pB, pA));
      const nSide = cross(dSeg, [1.0, 0.0, 0.0]);
      const plS = this.add(`PLANE('',#${this.axis2(pA, nSide, dSeg)})`);
      const eloop = [[eb[i], true], [ex[inext], true], [et[i], false], [ex[i], false]];
      let inners = null;
      if (i === webOuterIdx && webBotInners.length) inners = webBotInners;
      else if (i === webInnerIdx && webTopInners.length) inners = webTopInners;
      faces.push(this.advFace(this.orientedLoop(eloop), plS, true, inners));
    }

    return this.addSolid(name, faces);
  }

  build() {
    if (!this.solids.length) {
      throw new Error("STEP assembly must contain at least one MANIFOLD_SOLID_BREP.");
    }
    const appCtx = this.add("APPLICATION_CONTEXT('automotive design')");
    this.add(`APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#${appCtx})`);
    const prodCtx = this.add(`PRODUCT_CONTEXT('',#${appCtx},'mechanical')`);
    const prod = this.add(`PRODUCT('${this.productName}','${this.productName}','${this.description}',(#${prodCtx}))`);
    const pdf = this.add(`PRODUCT_DEFINITION_FORMATION('1.0','',#${prod})`);
    const pdc = this.add(`PRODUCT_DEFINITION_CONTEXT('part definition',#${appCtx},'design')`);
    const pd = this.add(`PRODUCT_DEFINITION('design','',#${pdf},#${pdc})`);
    const pds = this.add(`PRODUCT_DEFINITION_SHAPE('','',#${pd})`);

    const uLen = this.add("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))");
    const uAng = this.add("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))");
    const uSol = this.add("(NAMED_UNIT(*)SOLID_ANGLE_UNIT()SI_UNIT($,.STERADIAN.))");
    const unc = this.add(`UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-06),#${uLen},'distance_accuracy_value','CONFUSION ACCURACY')`);
    const ctx = this.add(`(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#${unc}))GLOBAL_UNIT_ASSIGNED_CONTEXT((#${uLen},#${uAng},#${uSol}))REPRESENTATION_CONTEXT('Context3D','3D Context'))`);

    const repAxis = this.axis2([0.0, 0.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]);
    const itemsStr = `${this.solids.map((s) => `#${s}`).join(",")},#${repAxis}`;
    const brepRep = this.add(`ADVANCED_BREP_SHAPE_REPRESENTATION('',(${itemsStr}),#${ctx})`);
    this.add(`SHAPE_DEFINITION_REPRESENTATION(#${pds},#${brepRep})`);

    return [
      "ISO-10303-21;",
      "HEADER;",
      "FILE_DESCRIPTION(('OpenHX-Studio Zero-Dependency AP214 B-Rep STEP'),'2;1');",
      `FILE_NAME('${this.productName}.step','2026-01-01T00:00:00',('OpenHX-Studio'),('OpenHX-Studio'),'OpenHX-Studio STEP Kernel','OpenHX-Studio','');`,
      "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));",
      "ENDSEC;",
      "DATA;",
      ...this._entities,
      "ENDSEC;",
      "END-ISO-10303-21;",
    ].join("\n") + "\n";
  }
}

/**
 * 生成带真实中心孔与全部螺栓孔的 ISO 10303-21 AP214 法兰 B-Rep 三维实体 (.step)。
 */
export function generateFlangeStep(record, thicknessMm = null, boreMm = null) {
  const dnMm = posFloat(record.dn_mm, "dn_mm");
  const bore = boreMm !== null && boreMm !== undefined ? posFloat(boreMm, "bore_mm") : dnMm;
  const od = posFloat(record.od_mm, "od_mm");
  const pcd = posFloat(record.pcd_mm, "pcd_mm");
  const boltCount = posInt(record.bolt_count, "bolt_count", 3);
  const boltHole = posFloat(record.bolt_hole_mm, "bolt_hole_mm");
  const thk = posFloat(thicknessMm !== null && thicknessMm !== undefined ? thicknessMm : (record.thickness_mm ?? 20.0), "thickness_mm");
  if (bore >= od) throw new Error("bore_mm must be < od_mm.");

  const rInner = 0.5 * bore;
  const rOuter = 0.5 * od;
  const rPcd = 0.5 * pcd;
  const rHole = 0.5 * boltHole;

  const holes = [[0.0, 0.0, rInner]];
  const minChordHalf = rPcd * Math.sin(Math.PI / boltCount);
  if (rInner + 0.5 < rPcd - rHole && rPcd + rHole < rOuter - 0.5 && rHole < minChordHalf - 0.5) {
    for (let i = 0; i < boltCount; i++) {
      const ang = 2.0 * Math.PI * (i + 0.5) / boltCount;
      holes.push([rPcd * Math.cos(ang), rPcd * Math.sin(ang), rHole]);
    }
  }

  const dnLbl = String(record.dn ?? `DN${Math.round(dnMm)}`);
  const builder = new StepBuilder(`flange_${dnLbl}`, `${record.standard ?? "STD"} ${dnLbl}`);
  builder.addPerforatedCylinderSolid(`Flange_${dnLbl}`, 0.0, 0.0, 0.0, thk, rOuter, holes);
  return builder.build();
}

/**
 * 计算生产级多实体翅片盘管 B-Rep 装配布局与精确解析体积基准（零实体干涉）。
 */
export function computeCoilStepLayout(spec, flangeRecord = null) {
  const g = coilGeom(spec);
  const { fl, fh, depth, headerW: hdrW, pt, od, fod } = g;
  const rows = Math.round(g.rows);

  let plateThk = Math.max(2.0, Math.min(10.0, Number(spec.side_plate_thk_mm ?? 4.0)));
  if (fl <= 2.0 * plateThk + 20.0) {
    plateThk = Math.max(2.0, (fl - 20.0) * 0.1);
  }

  const chH = Math.max(16.0, Math.min(40.0, Number(spec.channel_height_mm ?? 25.0)));
  const chThk = Math.max(2.0, Math.min(5.0, Number(spec.channel_thk_mm ?? 3.0)));
  const chGapY = 0.2;

  const tubeWall = Math.max(1.0, Math.min(3.0, Number(spec.tube_wall_mm ?? Math.max(1.2, Math.min(2.5, od * 0.08)))));
  const rTubeOut = 0.5 * od;
  const rTubeIn = Math.max(1.0, rTubeOut - tubeWall);
  const rPlateHole = rTubeOut + 0.3;

  const rowPitchZ = pt * 0.86602540378;
  const zSpan = Math.max(0.0, (rows - 1) * rowPitchZ);
  const zStart = 0.5 * (depth - zSpan);
  const edgeY = Math.max(rPlateHole + 6.0, Math.min(0.5 * fod + 8.0, 0.2 * fh));
  const nPerRow = Math.max(2, Math.floor((fh - 2.0 * edgeY) / pt) + 1);
  const ySpan = (nPerRow - 1) * pt;

  const allTubes = [];
  for (let r = 0; r < rows; r++) {
    const zc = zStart + r * rowPitchZ;
    if (zc - rPlateHole < 3.0 || zc + rPlateHole > depth - 3.0) continue;
    const stagger = (r % 2 === 1 && rows > 1) ? 0.5 * pt : 0.0;
    const yBase = 0.5 * (fh - ySpan) - 0.25 * pt * (rows > 1 ? 1.0 : 0.0) + stagger;
    for (let j = 0; j < nPerRow; j++) {
      const yc = yBase + j * pt;
      if (rPlateHole + 4.0 <= yc && yc <= fh - rPlateHole - 4.0) {
        allTubes.push([yc, zc]);
      }
    }
  }
  if (!allTubes.length) allTubes.push([0.5 * fh, 0.5 * depth]);

  const max3dTubes = Math.max(4, Math.trunc(Number(spec.max_3d_tubes ?? 32)));
  let selectedTubes;
  if (allTubes.length <= max3dTubes) {
    selectedTubes = [...allTubes];
  } else {
    const ysVals = allTubes.map((t) => t[0]);
    const zsVals = allTubes.map((t) => t[1]);
    const yMinT = Math.min(...ysVals), yMaxT = Math.max(...ysVals);
    const zMinT = Math.min(...zsVals), zMaxT = Math.max(...zsVals);
    const boundary = [];
    const interior = [];
    for (const t of allTubes) {
      if (
        Math.abs(t[0] - yMinT) < 1e-6 || Math.abs(t[0] - yMaxT) < 1e-6 ||
        Math.abs(t[1] - zMinT) < 1e-6 || Math.abs(t[1] - zMaxT) < 1e-6
      ) {
        boundary.push(t);
      } else {
        interior.push(t);
      }
    }
    selectedTubes = [];
    if (boundary.length >= max3dTubes) {
      const stepB = boundary.length / max3dTubes;
      for (let k = 0; k < max3dTubes; k++) selectedTubes.push(boundary[Math.floor(k * stepB)]);
    } else {
      selectedTubes.push(...boundary);
      const rem = max3dTubes - selectedTubes.length;
      if (interior.length && rem > 0) {
        const stepI = Math.max(1.0, interior.length / rem);
        let idxF = 0.0;
        while (selectedTubes.length < max3dTubes && Math.floor(idxF) < interior.length) {
          selectedTubes.push(interior[Math.floor(idxF)]);
          idxF += stepI;
        }
      }
    }
  }

  const tubeX0 = -2.0;
  const tubeX1 = fl + 2.0;
  const tubeLen = tubeX1 - tubeX0;

  const slotHalfD = 6.0;
  const slotR = 5.0;
  const zSlot = 0.5 * depth;
  const slotXs = fl < 260.0 ? [0.25 * fl, 0.75 * fl] : [0.15 * fl, 0.38 * fl, 0.62 * fl, 0.85 * fl];
  const webSlots = slotXs.map((sx) => [sx, zSlot, slotHalfD, slotR]);

  let hdrR = Math.max(0.5 * hdrW, 35.0);
  let rNozIn = Math.min(0.48 * hdrR, 20.0);
  if (flangeRecord !== null && flangeRecord !== undefined) {
    const dnMm = posFloat(flangeRecord.dn_mm, "dn_mm");
    rNozIn = 0.5 * dnMm;
    hdrR = Math.max(hdrR, rNozIn + 6.0);
  }
  const hdrWall = Math.max(3.0, Math.min(6.0, hdrR * 0.14));
  let hdrRIn = Math.max(4.0, hdrR - hdrWall);
  let rNozOut = Math.min(hdrR - 1.0, rNozIn + Math.max(4.0, 0.1 * rNozIn));
  if (rNozOut <= rNozIn + 1.0) {
    hdrR = rNozIn + 6.0;
    hdrRIn = Math.max(4.0, hdrR - hdrWall);
    rNozOut = rNozIn + 4.5;
  }

  const hdrY0 = 8.0;
  const hdrY1 = fh - 8.0;
  const hdrLen = hdrY1 - hdrY0;
  const cxHdrL = -hdrR - 4.0;
  const cxHdrR = fl + hdrR + 4.0;
  const czHdr = 0.5 * depth;

  const handing = String(spec.handing ?? "LH").toUpperCase();
  const cxNoz = handing === "RH" ? cxHdrR : cxHdrL;

  let cyIn = 0.75 * fh;
  let cyOut = 0.25 * fh;

  let flangeSpec = null;
  if (flangeRecord !== null && flangeRecord !== undefined) {
    const rInF = 0.5 * posFloat(flangeRecord.dn_mm, "dn_mm");
    const rOutF = 0.5 * posFloat(flangeRecord.od_mm, "od_mm");
    const rPcd = 0.5 * posFloat(flangeRecord.pcd_mm, "pcd_mm");
    const bCnt = posInt(flangeRecord.bolt_count, "bolt_count", 3);
    const rH = 0.5 * posFloat(flangeRecord.bolt_hole_mm, "bolt_hole_mm");
    const fThk = posFloat(flangeRecord.thickness_mm ?? 20.0, "thickness_mm");
    const fHoles = [[0.0, 0.0, rInF]];
    const minCh = rPcd * Math.sin(Math.PI / bCnt);
    if (rInF + 0.5 < rPcd - rH && rPcd + rH < rOutF - 0.5 && rH < minCh - 0.5) {
      for (let i = 0; i < bCnt; i++) {
        const ang = 2.0 * Math.PI * (i + 0.5) / bCnt;
        fHoles.push([rPcd * Math.cos(ang), rPcd * Math.sin(ang), rH]);
      }
    }
    if (cyIn - cyOut <= 2.0 * rOutF + 4.0) {
      cyIn = Math.min(fh - rOutF - 10.0, Math.max(0.5 * fh + rOutF + 3.0, cyIn));
      cyOut = Math.max(rOutF + 10.0, Math.min(0.5 * fh - rOutF - 3.0, cyOut));
    }
    flangeSpec = { rIn: rInF, rOut: rOutF, fThk, holes: fHoles };
  }

  const zNeckStart = czHdr - hdrR - 0.1;
  const zNeckEnd = Math.min(-10.0, zNeckStart - Math.max(32.0, 0.5 * hdrR));
  const neckLen = zNeckStart - zNeckEnd;

  const plateArea = fh * depth - selectedTubes.length * Math.PI * (rPlateHole ** 2);
  const volPlates = 2.0 * plateArea * plateThk;
  const chArea = chH * depth - (chH - chThk) * (depth - 2.0 * chThk);
  const slotArea = 4.0 * slotHalfD * slotR + Math.PI * (slotR ** 2);
  const volChannels = 2.0 * (chArea * fl - webSlots.length * slotArea * chThk);
  const volTubes = selectedTubes.length * Math.PI * (rTubeOut ** 2 - rTubeIn ** 2) * tubeLen;
  const volHeaders = 2.0 * Math.PI * (hdrR ** 2 - hdrRIn ** 2) * hdrLen;
  const volNecks = 2.0 * Math.PI * (rNozOut ** 2 - rNozIn ** 2) * neckLen;
  let volFlanges = 0.0;
  let solidCount = 2 + 2 + selectedTubes.length + 2 + 2;
  if (flangeSpec !== null) {
    let holeSum = 0.0;
    for (const [, , hr] of flangeSpec.holes) holeSum += Math.PI * (hr ** 2);
    volFlanges = 2.0 * (Math.PI * (flangeSpec.rOut ** 2) - holeSum) * flangeSpec.fThk;
    solidCount += 2;
  }

  const zMinBbox = flangeSpec !== null ? (zNeckEnd - flangeSpec.fThk) : Math.min(0.0, zNeckEnd);
  const zMaxBbox = Math.max(depth, czHdr + hdrR);
  const xMinBbox = Math.min(cxHdrL - hdrR, flangeSpec !== null ? (cxNoz - flangeSpec.rOut) : (cxHdrL - hdrR));
  const xMaxBbox = Math.max(cxHdrR + hdrR, flangeSpec !== null ? (cxNoz + flangeSpec.rOut) : (cxHdrR + hdrR));
  const yMinBbox = -chH - chGapY;
  const yMaxBbox = fh + chH + chGapY;

  return {
    fl, fh, depth, plateThk, chH, chThk, chGapY,
    rTubeOut, rTubeIn, rPlateHole, tubeX0, tubeX1, tubeLen,
    selectedTubes, totalDesignTubes: allTubes.length, webSlots,
    hdrR, hdrRIn, hdrY0, hdrY1, hdrLen, cxHdrL, cxHdrR, czHdr,
    cxNoz, cyIn, cyOut, rNozIn, rNozOut, neckLen, zNeckStart, zNeckEnd,
    flangeSpec,
    expectedSolidCount: solidCount,
    expectedVolumeMm3: volPlates + volChannels + volTubes + volHeaders + volNecks + volFlanges,
    expectedBboxMm: [xMinBbox, yMinBbox, zMinBbox, xMaxBbox, yMaxBbox, zMaxBbox],
  };
}

/**
 * 生成生产级翅片盘管多实体装配 B-Rep .step（打孔管板、C型腰孔槽钢、多排管束、双圆筒集管、接管颈与可选法兰）。
 */
export function generateCoilStep(spec, flangeRecord = null) {
  const lay = computeCoilStepLayout(spec, flangeRecord);
  const { fl, fh, depth, plateThk } = lay;

  const builder = new StepBuilder("open_hx_coil", "Parametric Finned-Tube Coil Multi-Solid Assembly");

  const plateHoles = lay.selectedTubes.map(([yc, zc]) => [yc, zc, lay.rPlateHole]);
  builder.addPerforatedPlateSolid(
    "SidePlate_Left",
    [0.0, 0.0, 0.0], [0.0, 1.0, 0.0], [1.0, 0.0, 0.0],
    fh, depth, plateThk,
    plateHoles,
  );
  builder.addPerforatedPlateSolid(
    "SidePlate_Right",
    [fl - plateThk, 0.0, 0.0], [0.0, 1.0, 0.0], [1.0, 0.0, 0.0],
    fh, depth, plateThk,
    plateHoles,
  );

  builder.addCChannelSolid(
    "SideChannel_Top",
    0.0, fl,
    fh + lay.chGapY, fh + lay.chH + lay.chGapY,
    0.0, depth,
    lay.chThk, true, lay.webSlots,
  );
  builder.addCChannelSolid(
    "SideChannel_Bot",
    0.0, fl,
    -lay.chH - lay.chGapY, -lay.chGapY,
    0.0, depth,
    lay.chThk, false, lay.webSlots,
  );

  lay.selectedTubes.forEach(([yc, zc], i) => {
    const tag = String(i + 1).padStart(3, "0");
    builder.addOrientedCylinderSolid(
      `Tube_${tag}`,
      [lay.tubeX0, yc, zc],
      [1.0, 0.0, 0.0], [0.0, 1.0, 0.0],
      lay.tubeLen, lay.rTubeOut,
      [[0.0, 0.0, lay.rTubeIn]],
    );
  });

  builder.addOrientedCylinderSolid(
    "Header_Inlet",
    [lay.cxHdrL, lay.hdrY0, lay.czHdr],
    [0.0, 1.0, 0.0], [0.0, 0.0, 1.0],
    lay.hdrLen, lay.hdrR,
    [[0.0, 0.0, lay.hdrRIn]],
  );
  builder.addOrientedCylinderSolid(
    "Header_Outlet",
    [lay.cxHdrR, lay.hdrY0, lay.czHdr],
    [0.0, 1.0, 0.0], [0.0, 0.0, 1.0],
    lay.hdrLen, lay.hdrR,
    [[0.0, 0.0, lay.hdrRIn]],
  );

  for (const [tag, cy] of [["In", lay.cyIn], ["Out", lay.cyOut]]) {
    builder.addOrientedCylinderSolid(
      `Nozzle_Neck_${tag}`,
      [lay.cxNoz, cy, lay.zNeckStart],
      [0.0, 0.0, -1.0], [-1.0, 0.0, 0.0],
      lay.neckLen, lay.rNozOut,
      [[0.0, 0.0, lay.rNozIn]],
    );
  }

  if (lay.flangeSpec !== null) {
    for (const [tag, cy] of [["In", lay.cyIn], ["Out", lay.cyOut]]) {
      builder.addOrientedCylinderSolid(
        `Nozzle_Flange_${tag}`,
        [lay.cxNoz, cy, lay.zNeckEnd],
        [0.0, 0.0, -1.0], [-1.0, 0.0, 0.0],
        lay.flangeSpec.fThk, lay.flangeSpec.rOut,
        lay.flangeSpec.holes,
      );
    }
  }

  return builder.build();
}

function splitTopArgs(argStr) {
  const args = [];
  let buf = [];
  let depth = 0;
  let inStr = false;
  for (let i = 0; i < argStr.length; i++) {
    const ch = argStr[i];
    if (ch === "'") {
      inStr = !inStr;
      buf.push(ch);
    } else if (!inStr) {
      if (ch === "(") {
        depth++;
        buf.push(ch);
      } else if (ch === ")") {
        depth--;
        buf.push(ch);
      } else if (ch === "," && depth === 0) {
        args.push(buf.join("").trim());
        buf = [];
      } else {
        buf.push(ch);
      }
    } else {
      buf.push(ch);
    }
  }
  if (buf.length || args.length) args.push(buf.join("").trim());
  return args;
}

function parseRefs(expr) {
  const out = [];
  const re = /#(\d+)/g;
  let m;
  while ((m = re.exec(expr)) !== null) out.push(Number(m[1]));
  return out;
}

function parseTupleFloats(expr) {
  let s = expr.trim();
  if (s.startsWith("(") && s.endsWith(")")) s = s.slice(1, -1);
  const parts = s.split(",").map((p) => p.trim()).filter(Boolean).map(Number);
  return parts.length === 2 ? [parts[0], parts[1], 0.0] : [parts[0], parts[1], parts[2]];
}

function stripCommentsAndStrings(text) {
  return text.replace(/\/\*[\s\S]*?\*\//g, " ").replace(/'([^']|'')*'/g, "''");
}

/**
 * 严格校验 ISO 10303-21 AP214/AP203 语法、引用完整性、欧拉-庞加莱拓扑、顶点残差与正体积。
 */
export function validateStepAp214(stepText) {
  const errors = [];
  if (!stepText || /[^\x00-\x7F]/.test(stepText)) {
    errors.push("STEP text must be non-empty ASCII.");
    return { valid: false, errors, solid_count: 0, solids: [], max_vertex_residual_mm: 0.0 };
  }

  const stripped = stepText.trim();
  if (!stripped.startsWith("ISO-10303-21;")) errors.push("Missing ISO-10303-21; header marker.");
  if (!stripped.endsWith("END-ISO-10303-21;")) errors.push("Missing END-ISO-10303-21; footer marker.");
  if (!stripped.includes("HEADER;") || !stripped.includes("DATA;")) errors.push("Missing HEADER; or DATA; section.");

  const scrubbed = stripCommentsAndStrings(stripped);
  if (/\b(nan|inf|infinity)\b/i.test(scrubbed)) {
    errors.push("Non-finite coordinate (NaN/Infinity) detected in STEP.");
  }

  const mData = stripped.match(/DATA;([\s\S]*)ENDSEC;/);
  if (!mData) {
    errors.push("Could not locate DATA; ... ENDSEC; block.");
    return { valid: false, errors, solid_count: 0, solids: [], max_vertex_residual_mm: 0.0 };
  }

  const dataBody = mData[1];
  const statements = [];
  let cur = [];
  let inS = false;
  for (let i = 0; i < dataBody.length; i++) {
    const ch = dataBody[i];
    if (ch === "'") {
      inS = !inS;
      cur.push(ch);
    } else if (ch === ";" && !inS) {
      const stmt = cur.join("").trim();
      if (stmt) statements.push(stmt);
      cur = [];
    } else {
      cur.push(ch);
    }
  }

  const entities = new Map();
  for (const stmt of statements) {
    const m = stmt.match(/^#(\d+)\s*=\s*([\s\S]+)$/);
    if (!m) {
      errors.push(`Malformed DATA statement: ${stmt.slice(0, 60)}`);
      continue;
    }
    const eid = Number(m[1]);
    if (entities.has(eid)) {
      errors.push(`Duplicate entity ID #${eid}.`);
      continue;
    }
    const rhs = m[2].trim();
    if (rhs.startsWith("(") && rhs.endsWith(")")) {
      entities.set(eid, ["COMPLEX", rhs]);
    } else {
      const m2 = rhs.match(/^([A-Z0-9_]+)\s*\(([\s\S]*)\)$/);
      if (!m2) {
        errors.push(`Malformed entity #${eid}: ${rhs.slice(0, 60)}`);
        continue;
      }
      entities.set(eid, [m2[1], m2[2]]);
    }
  }

  for (const [eid, [, rawArgs]] of entities.entries()) {
    const cleanArgs = rawArgs.replace(/'([^']|'')*'/g, "''");
    for (const ref of parseRefs(cleanArgs)) {
      if (!entities.has(ref)) errors.push(`Unresolved reference #${ref} in entity #${eid}.`);
    }
  }

  if (errors.length) {
    return { valid: false, errors, solid_count: 0, solids: [], max_vertex_residual_mm: 0.0 };
  }

  const getPt = (eid) => {
    const [, args] = entities.get(eid);
    return parseTupleFloats(splitTopArgs(args)[1]);
  };
  const getDir = (eid) => {
    const [, args] = entities.get(eid);
    return normVec(parseTupleFloats(splitTopArgs(args)[1]));
  };
  const getAxis2 = (eid) => {
    const [, args] = entities.get(eid);
    const parts = splitTopArgs(args);
    const orig = getPt(Number(parts[1].replace(/^#/, "")));
    const w = parts.length > 2 && parts[2] !== "$" ? getDir(Number(parts[2].replace(/^#/, ""))) : [0.0, 0.0, 1.0];
    let u;
    if (parts.length > 3 && parts[3] !== "$") {
      const uRaw = getDir(Number(parts[3].replace(/^#/, "")));
      const dw = dot(uRaw, w);
      u = normVec(sub(uRaw, [w[0] * dw, w[1] * dw, w[2] * dw]));
    } else {
      const ref = Math.abs(w[0]) < 0.9 ? [1.0, 0.0, 0.0] : [0.0, 1.0, 0.0];
      u = normVec(cross(ref, w));
    }
    const v = normVec(cross(w, u));
    return [orig, u, v, w];
  };
  const getVertexPt = (eid) => {
    const [, args] = entities.get(eid);
    return getPt(Number(splitTopArgs(args)[1].replace(/^#/, "")));
  };

  let maxResidual = 0.0;
  const solidsInfo = [];

  const brepReps = [...entities.entries()].filter(([, [t]]) => t === "ADVANCED_BREP_SHAPE_REPRESENTATION");
  if (!brepReps.length) errors.push("Missing ADVANCED_BREP_SHAPE_REPRESENTATION.");
  const solidIds = [...entities.entries()].filter(([, [t]]) => t === "MANIFOLD_SOLID_BREP").map(([id]) => id);
  if (!solidIds.length) errors.push("No MANIFOLD_SOLID_BREP solids found.");

  for (const sid of solidIds) {
    const [, sArgs] = entities.get(sid);
    const sParts = splitTopArgs(sArgs);
    const solidName = sParts[0].replace(/^'|'$/g, "");
    const shellId = Number(sParts[1].replace(/^#/, ""));
    const [shType, shArgs] = entities.get(shellId);
    if (shType !== "CLOSED_SHELL") {
      errors.push(`MANIFOLD_SOLID_BREP #${sid} does not reference a CLOSED_SHELL.`);
      continue;
    }
    const faceIds = parseRefs(splitTopArgs(shArgs)[1]);

    const ecCounts = new Map();
    const vertsInShell = new Set();
    const edgesInShell = new Set();
    let innerRings = 0;
    let vol3 = 0.0;
    const xs = [], ys = [], zs = [];

    for (const fid of faceIds) {
      const [ft, fArgs] = entities.get(fid);
      if (ft !== "ADVANCED_FACE") {
        errors.push(`Shell #${shellId} contains non-ADVANCED_FACE #${fid}.`);
        continue;
      }
      const fp = splitTopArgs(fArgs);
      const boundIds = parseRefs(fp[1]);
      const surfId = Number(fp[2].replace(/^#/, ""));
      const faceSameSense = fp[3].trim() === ".T.";

      const [surfType, surfArgs] = entities.get(surfId);
      const sp = splitTopArgs(surfArgs);
      const [oS, uS, vS, wS] = getAxis2(Number(sp[1].replace(/^#/, "")));
      const surfR = surfType === "CYLINDRICAL_SURFACE" ? Number(sp[2]) : 0.0;

      let nEff = wS, uEff = uS, vEff = vS, planeArea = 0.0, cylTzArea = 0.0;
      if (surfType === "PLANE") {
        nEff = faceSameSense ? wS : [-wS[0], -wS[1], -wS[2]];
        uEff = faceSameSense ? uS : vS;
        vEff = faceSameSense ? vS : uS;
      }

      for (const bid of boundIds) {
        const [bt, bArgs] = entities.get(bid);
        if (bt === "FACE_BOUND") innerRings++;
        else if (bt !== "FACE_OUTER_BOUND") {
          errors.push(`Unexpected bound type ${bt} in face #${fid}.`);
          continue;
        }
        const bp = splitTopArgs(bArgs);
        const loopId = Number(bp[1].replace(/^#/, ""));
        const boundOrient = bp[2].trim() === ".T.";
        const [, lArgs] = entities.get(loopId);
        const oeIds = parseRefs(splitTopArgs(lArgs)[1]);

        const cylLoopsThetaZ = [];
        let boundPlaneArea = 0.0;
        let boundCylTzArea = 0.0;

        for (const oeId of oeIds) {
          const [, oeArgs] = entities.get(oeId);
          const oep = splitTopArgs(oeArgs);
          const ecId = Number(oep[3].replace(/^#/, ""));
          const oeOrient = oep[4].trim() === ".T.";
          edgesInShell.add(ecId);

          const [, ecArgs] = entities.get(ecId);
          const ecp = splitTopArgs(ecArgs);
          const vStart = Number(ecp[1].replace(/^#/, ""));
          const vEnd = Number(ecp[2].replace(/^#/, ""));
          const curveId = Number(ecp[3].replace(/^#/, ""));
          const ecSense = ecp[4].trim() === ".T.";
          const effFwd = boundOrient ? (oeOrient === ecSense) : (oeOrient !== ecSense);

          const rec = ecCounts.get(ecId) || [0, 0];
          if (effFwd) rec[0]++;
          else rec[1]++;
          ecCounts.set(ecId, rec);

          vertsInShell.add(vStart);
          vertsInShell.add(vEnd);
          const pSt = getVertexPt(vStart);
          const pEn = getVertexPt(vEnd);

          for (const vp of [pSt, pEn]) {
            const d = sub(vp, oS);
            let resS = 0.0;
            if (surfType === "PLANE") resS = Math.abs(dot(d, wS));
            else if (surfType === "CYLINDRICAL_SURFACE") {
              const dzS = dot(d, wS);
              const dPerp = sub(d, [wS[0] * dzS, wS[1] * dzS, wS[2] * dzS]);
              resS = Math.abs(Math.sqrt(dot(dPerp, dPerp)) - surfR);
            }
            if (resS > maxResidual) maxResidual = resS;
          }

          const [ct, cArgs] = entities.get(curveId);
          const cp = splitTopArgs(cArgs);
          let segPts;
          if (ct === "LINE") {
            const lP0 = getPt(Number(cp[1].replace(/^#/, "")));
            const [, vecArgs] = entities.get(Number(cp[2].replace(/^#/, "")));
            const vpDir = getDir(Number(splitTopArgs(vecArgs)[1].replace(/^#/, "")));
            for (const vp of [pSt, pEn]) {
              const dl = sub(vp, lP0);
              const proj = dot(dl, vpDir);
              const perp = sub(dl, [vpDir[0] * proj, vpDir[1] * proj, vpDir[2] * proj]);
              const resC = Math.sqrt(dot(perp, perp));
              if (resC > maxResidual) maxResidual = resC;
            }
            segPts = effFwd ? [pSt, pEn] : [pEn, pSt];
          } else if (ct === "CIRCLE") {
            const [oC, uC, vC, wC] = getAxis2(Number(cp[1].replace(/^#/, "")));
            const rC = Number(cp[2]);
            for (const vp of [pSt, pEn]) {
              const dc = sub(vp, oC);
              const resC = Math.hypot(dot(dc, wC), Math.hypot(dot(dc, uC), dot(dc, vC)) - rC);
              if (resC > maxResidual) maxResidual = resC;
            }
            const thSt = Math.atan2(dot(sub(pSt, oC), vC), dot(sub(pSt, oC), uC));
            const thEn = Math.atan2(dot(sub(pEn, oC), vC), dot(sub(pEn, oC), uC));
            const twoPi = 2.0 * Math.PI;
            let dth = (((thEn - thSt) % twoPi) + twoPi) % twoPi;
            if (dth <= 1e-9) dth = twoPi;
            const nSeg = 64;
            segPts = [];
            for (let sI = 0; sI <= nSeg; sI++) {
              const th = effFwd ? (thSt + (sI / nSeg) * dth) : (thEn - (sI / nSeg) * dth);
              segPts.push([
                oC[0] + rC * (Math.cos(th) * uC[0] + Math.sin(th) * vC[0]),
                oC[1] + rC * (Math.cos(th) * uC[1] + Math.sin(th) * vC[1]),
                oC[2] + rC * (Math.cos(th) * uC[2] + Math.sin(th) * vC[2]),
              ]);
            }
          } else {
            segPts = effFwd ? [pSt, pEn] : [pEn, pSt];
          }

          for (const ptS of segPts) {
            xs.push(ptS[0]);
            ys.push(ptS[1]);
            zs.push(ptS[2]);
          }

          if (surfType === "PLANE") {
            for (let kI = 0; kI < segPts.length - 1; kI++) {
              const pa = segPts[kI], pb = segPts[kI + 1];
              const ua = dot(sub(pa, oS), uEff), va = dot(sub(pa, oS), vEff);
              const ub = dot(sub(pb, oS), uEff), vb = dot(sub(pb, oS), vEff);
              boundPlaneArea += 0.5 * (ua * vb - ub * va);
            }
          } else if (surfType === "CYLINDRICAL_SURFACE") {
            let thPrev = cylLoopsThetaZ.length ? cylLoopsThetaZ[cylLoopsThetaZ.length - 1][0] : null;
            for (let kI = 0; kI < segPts.length; kI++) {
              const ptS = segPts[kI];
              const ds = sub(ptS, oS);
              const zLoc = dot(ds, wS);
              let thRaw = Math.atan2(dot(ds, vS), dot(ds, uS));
              if (thPrev !== null) {
                let diff = thRaw - thPrev;
                while (diff > Math.PI) { thRaw -= 2.0 * Math.PI; diff -= 2.0 * Math.PI; }
                while (diff < -Math.PI) { thRaw += 2.0 * Math.PI; diff += 2.0 * Math.PI; }
              }
              thPrev = thRaw;
              if (kI > 0) {
                const [th0, z0L] = cylLoopsThetaZ[cylLoopsThetaZ.length - 1];
                const ou = dot(oS, uS);
                const ov = dot(oS, vS);
                const F0 = surfR * (ou * Math.sin(th0) - ov * Math.cos(th0) + surfR * th0);
                const F1 = surfR * (ou * Math.sin(thRaw) - ov * Math.cos(thRaw) + surfR * thRaw);
                const zMid = 0.5 * (z0L + zLoc);
                vol3 -= zMid * (F1 - F0);
                boundCylTzArea += 0.5 * (th0 * zLoc - thRaw * z0L);
              }
              cylLoopsThetaZ.push([thRaw, zLoc]);
            }
          }
        }

        if (surfType === "PLANE") {
          planeArea += boundPlaneArea;
          if (bt === "FACE_OUTER_BOUND" && boundPlaneArea <= 0.0) {
            errors.push(`Plane face #${fid} outer loop has inverted orientation.`);
          } else if (bt === "FACE_BOUND" && boundPlaneArea >= 0.0) {
            errors.push(`Plane face #${fid} inner hole loop has inverted orientation.`);
          }
        } else if (surfType === "CYLINDRICAL_SURFACE") {
          cylTzArea += boundCylTzArea;
        }
      }

      if (surfType === "PLANE") {
        vol3 += dot(oS, nEff) * planeArea;
      } else if (surfType === "CYLINDRICAL_SURFACE") {
        if (faceSameSense && cylTzArea <= 0.0) {
          errors.push(`Cylindrical face #${fid} has same_sense=.T. but CW loop orientation.`);
        } else if (!faceSameSense && cylTzArea >= 0.0) {
          errors.push(`Cylindrical face #${fid} has same_sense=.F. but CCW loop orientation.`);
        }
      }
    }

    let unpaired = 0;
    for (const [pos, neg] of ecCounts.values()) {
      if (!(pos === 1 && neg === 1)) unpaired++;
    }
    if (unpaired > 0) {
      errors.push(`Solid '${solidName}' has ${unpaired} edge(s) violating exact 1.T.+1.F. pairing.`);
    }

    const vCnt = vertsInShell.size;
    const eCnt = edgesInShell.size;
    const fCnt = faceIds.length;
    const genusEst = Math.floor(innerRings / 2);
    const eulerLhs = vCnt - eCnt + fCnt - innerRings;
    const eulerRhs = 2 * (1 - genusEst);
    if (innerRings % 2 !== 0 || eulerLhs !== eulerRhs) {
      errors.push(
        `Solid '${solidName}' failed generalized Euler-Poincare check: V=${vCnt}, E=${eCnt}, F=${fCnt}, R=${innerRings} (lhs=${eulerLhs} != rhs=${eulerRhs}).`
      );
    }

    const signedVol = vol3 / 3.0;
    if (signedVol <= 0.0) {
      errors.push(`Solid '${solidName}' has non-positive signed volume (${signedVol.toFixed(4)} mm3).`);
    }

    const bbox = xs.length ? {
      x_min: roundPy(Math.min(...xs), 4),
      x_max: roundPy(Math.max(...xs), 4),
      y_min: roundPy(Math.min(...ys), 4),
      y_max: roundPy(Math.max(...ys), 4),
      z_min: roundPy(Math.min(...zs), 4),
      z_max: roundPy(Math.max(...zs), 4),
    } : {};

    solidsInfo.push({
      name: solidName,
      vertices: vCnt,
      edges: eCnt,
      faces: fCnt,
      inner_rings: innerRings,
      genus: genusEst,
      euler_characteristic: eulerLhs,
      signed_volume_mm3: roundPy(signedVol, 2),
      bbox_mm: bbox,
    });
  }

  if (maxResidual >= 1e-5) {
    errors.push(`Max vertex-to-curve/surface residual ${maxResidual.toExponential(3)} mm exceeds 1e-5 mm.`);
  }

  return {
    valid: errors.length === 0,
    errors,
    solid_count: solidsInfo.length,
    solids: solidsInfo,
    max_vertex_residual_mm: Number(maxResidual.toExponential(3)),
    total_signed_volume_mm3: roundPy(solidsInfo.reduce((acc, s) => acc + s.signed_volume_mm3, 0.0), 2),
  };
}
