/**
 * OpenHX-Studio 浏览器与 Node ESM 车间制造工艺包引擎
 * 与 src/open_hx/workshop_pkg.py 保持严格 1:1 数值与格式一致性
 */

import { INDUSTRIAL_MATERIALS, resolveMaterialKey } from "./materials_data.mjs";

const MAT_DENSITY = Object.fromEntries(INDUSTRIAL_MATERIALS.map((m) => [m.key, Number(m.density_kg_m3)]));

function normZero(v, tol = 1e-12) {
  return Math.abs(v) < tol ? 0.0 : v + 0.0;
}

function roundPy(num, digits = 0) {
  const factor = Math.pow(10, digits);
  const scaled = num * factor;
  const fl = Math.floor(scaled);
  const diff = scaled - fl;
  if (Math.abs(diff - 0.5) < 1e-11) {
    return normZero(((fl % 2 === 0) ? fl : fl + 1) / factor);
  }
  return normZero(Math.round(scaled) / factor);
}

function fmtPy(num, digits = 2) {
  return roundPy(normZero(num, 0.5 * Math.pow(10, -digits)), digits).toFixed(digits);
}

function finiteFloat(val, name, minVal = null, allowZero = true) {
  if (typeof val === "boolean" || val === null || val === undefined || val === "") {
    throw new Error(`${name} must be a finite number.`);
  }
  const f = Number(val);
  if (!Number.isFinite(f)) {
    throw new Error(`${name} must be finite (got ${val}).`);
  }
  if (minVal !== null) {
    if (allowZero && f < minVal) throw new Error(`${name} must be >= ${minVal} (got ${f}).`);
    if (!allowZero && f <= minVal) throw new Error(`${name} must be > ${minVal} (got ${f}).`);
  }
  return normZero(f);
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

function canonMaterial(mat, name = "material", strict5AlloyMode = false) {
  return resolveMaterialKey(mat, { strict_5alloy_mode: strict5AlloyMode, field_name: name });
}

function csvEsc(v) {
  const s = String(v ?? "");
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

/**
 * 6m 定尺 1D 混合长度最优化下料排料求解器（BFD + 小规模精确分支定界 B&B）。
 */
export function optimizeCuttingStock1d(
  demands,
  stockLengthMm = 6000.0,
  kerfMm = 4.0,
  minReusableOffcutMm = 300.0
) {
  if (!Array.isArray(demands) || demands.length === 0) {
    throw new Error("demands must be a non-empty list of {part_id, length_mm, qty}.");
  }
  const stockLen = finiteFloat(stockLengthMm, "stock_length_mm", 0.0, false);
  const kerf = finiteFloat(kerfMm, "kerf_mm", 0.0, true);
  const minReusable = finiteFloat(minReusableOffcutMm, "min_reusable_offcut_mm", 0.0, true);

  const pieces = [];
  const spliceParts = [];
  const warnings = [];

  for (const item of demands) {
    if (!item || typeof item !== "object") throw new Error("Each demand entry must be a dict.");
    const pid = String(item.part_id ?? "").trim();
    if (!pid) throw new Error("Each demand must have a non-empty part_id.");
    const plen = finiteFloat(item.length_mm, `demands[${pid}].length_mm`, 0.0, false);
    const qty = posInt(item.qty, `demands[${pid}].qty`, 1);

    if (plen > stockLen + 1e-9) {
      const nFull = Math.floor(plen / stockLen);
      const rem = roundPy(plen - nFull * stockLen, 4);
      spliceParts.push({
        part_id: pid,
        length_mm: plen,
        qty,
        full_bars_per_pc: nFull,
        splice_tail_mm: rem,
      });
      warnings.push(`SPLICE_BUTT_WELD_REQUIRED: ${pid} length ${fmtPy(plen, 1)} mm > stock ${fmtPy(stockLen, 1)} mm (${nFull} full + ${fmtPy(rem, 1)} mm splice).`);
      for (let q = 0; q < qty; q++) {
        for (let f = 0; f < nFull; f++) pieces.push([stockLen, `${pid}#FULL`]);
        if (rem > 1e-6) pieces.push([rem, `${pid}#SPLICE`]);
      }
    } else {
      for (let q = 0; q < qty; q++) pieces.push([plen, pid]);
    }
  }

  pieces.sort((a, b) => {
    if (a[0] !== b[0]) return b[0] - a[0];
    return a[1] < b[1] ? -1 : a[1] > b[1] ? 1 : 0;
  });
  const nPcs = pieces.length;

  const canFit = (usedMm, nCutsOnBar, lengthMm) => {
    const addLen = nCutsOnBar === 0 ? lengthMm : kerf + lengthMm;
    if (usedMm + addLen <= stockLen + 1e-9) return [true, usedMm + addLen];
    return [false, usedMm];
  };

  // BFD 上界
  const bfdBars = [];
  for (const [plen, pid] of pieces) {
    let bestIdx = -1;
    let bestRem = 1e18;
    for (let idx = 0; idx < bfdBars.length; idx++) {
      const b = bfdBars[idx];
      const [ok, newUsed] = canFit(b.used_mm, b.cuts.length, plen);
      if (ok) {
        const remAfter = stockLen - newUsed;
        if (remAfter < bestRem - 1e-9) {
          bestRem = remAfter;
          bestIdx = idx;
        }
      }
    }
    if (bestIdx >= 0) {
      const b = bfdBars[bestIdx];
      const [, newUsed] = canFit(b.used_mm, b.cuts.length, plen);
      b.cuts.push([plen, pid]);
      b.used_mm = newUsed;
    } else {
      bfdBars.push({ cuts: [[plen, pid]], used_mm: plen });
    }
  }

  let bestSolution = bfdBars.map((b) => [b.cuts.map((c) => [...c]), b.used_mm]);
  let bestBarCount = bestSolution.length;

  const scoreBars = (barList) => {
    let reusable = 0.0;
    for (const b of barList) {
      const rem = stockLen - b[1];
      if (rem >= minReusable - 1e-9) reusable += rem;
    }
    return [barList.length, -reusable];
  };
  let bestScore = scoreBars(bestSolution);

  if (nPcs > 1 && nPcs <= 24) {
    const suffixSum = new Array(nPcs + 1).fill(0.0);
    for (let i = nPcs - 1; i >= 0; i--) suffixSum[i] = suffixSum[i + 1] + pieces[i][0];

    const curBars = [];
    let nodesVisited = 0;
    const nodeLimit = 40000;

    const dfs = (idx, prevBarIdx) => {
      if (nodesVisited >= nodeLimit) return;
      nodesVisited++;
      if (idx === nPcs) {
        const sc = scoreBars(curBars);
        if (sc[0] < bestScore[0] || (sc[0] === bestScore[0] && sc[1] < bestScore[1])) {
          bestScore = sc;
          bestBarCount = curBars.length;
          bestSolution = curBars.map((b) => [b[0].map((c) => [...c]), b[1]]);
        }
        return;
      }

      const remLen = suffixSum[idx];
      let freeInCur = 0.0;
      for (const b of curBars) freeInCur += Math.max(0.0, stockLen - b[1] - kerf);
      const extraNeeded = Math.ceil(Math.max(0.0, remLen - freeInCur - 1e-9) / stockLen);
      if (curBars.length + extraNeeded > bestBarCount) return;

      const [plen, pid] = pieces[idx];
      const sameAsPrev = idx > 0 && Math.abs(plen - pieces[idx - 1][0]) < 1e-9 && pid === pieces[idx - 1][1];
      const startB = sameAsPrev ? prevBarIdx : 0;

      const seenUsed = new Set();
      for (let bI = startB; bI < curBars.length; bI++) {
        const b = curBars[bI];
        const [ok, newUsed] = canFit(b[1], b[0].length, plen);
        if (!ok) continue;
        const uKey = roundPy(b[1], 4);
        if (seenUsed.has(uKey)) continue;
        seenUsed.add(uKey);
        const oldUsed = b[1];
        b[0].push([plen, pid]);
        b[1] = newUsed;
        dfs(idx + 1, bI);
        b[0].pop();
        b[1] = oldUsed;
      }

      if (curBars.length + 1 <= bestBarCount) {
        curBars.push([[[plen, pid]], plen]);
        dfs(idx + 1, curBars.length - 1);
        curBars.pop();
      }
    };

    dfs(0, 0);
  }

  const barsOut = [];
  let totalPartLen = 0.0;
  let totalKerf = 0.0;
  let reusableMm = 0.0;
  let scrapMm = 0.0;
  let reusableCnt = 0;

  bestSolution.forEach(([cuts, usedMm], i) => {
    const partSum = cuts.reduce((acc, c) => acc + c[0], 0.0);
    const barKerf = Math.max(0, cuts.length - 1) * kerf;
    const remnant = Math.max(0.0, roundPy(stockLen - usedMm, 2));
    const isReusable = remnant >= minReusable - 1e-9;
    if (isReusable) {
      reusableMm += remnant;
      reusableCnt++;
    } else {
      scrapMm += remnant;
    }
    totalPartLen += partSum;
    totalKerf += barKerf;
    barsOut.push({
      bar_no: i + 1,
      cuts: cuts.map((c) => ({ part_id: c[1], length_mm: roundPy(c[0], 2) })),
      used_mm: roundPy(usedMm, 2),
      kerf_mm: roundPy(barKerf, 2),
      remnant_mm: remnant,
      reusable_offcut: isReusable,
    });
  });

  const barsReq = barsOut.length;
  const totalStock = barsReq * stockLen;
  const utilPct = totalStock > 0 ? roundPy((totalPartLen / totalStock) * 100.0, 2) : 0.0;
  const scrapPct = totalStock > 0 ? roundPy(((totalStock - totalPartLen) / totalStock) * 100.0, 2) : 0.0;

  const csvRows = ["bar_no,stock_length_mm,cuts_detail,used_mm,kerf_mm,remnant_mm,reusable_offcut"];
  for (const b of barsOut) {
    const detail = b.cuts.map((c) => `${c.part_id}:${fmtPy(c.length_mm, 1)}`).join(" + ");
    csvRows.push([
      b.bar_no,
      fmtPy(stockLen, 1),
      csvEsc(detail),
      fmtPy(b.used_mm, 1),
      fmtPy(b.kerf_mm, 1),
      fmtPy(b.remnant_mm, 1),
      b.reusable_offcut ? "YES" : "NO",
    ].join(","));
  }

  return {
    stock_length_mm: roundPy(stockLen, 2),
    kerf_mm: roundPy(kerf, 2),
    min_reusable_offcut_mm: roundPy(minReusable, 2),
    bars_required: barsReq,
    total_stock_mm: roundPy(totalStock, 2),
    total_part_length_mm: roundPy(totalPartLen, 2),
    total_kerf_mm: roundPy(totalKerf, 2),
    utilization_pct: utilPct,
    offcut_scrap_pct: scrapPct,
    reusable_offcut_mm: roundPy(reusableMm, 2),
    scrap_offcut_mm: roundPy(scrapMm, 2),
    reusable_offcut_count: reusableCnt,
    splice_required: spliceParts.length > 0,
    splice_parts: spliceParts,
    warnings,
    bars: barsOut,
    csv_text: csvRows.join("\n") + "\n",
  };
}

/**
 * 焊材消耗量核算与 TIG/SAW 焊接工艺卡 (WPS) 参考生成（含异种钢 ER309L 过渡控制）。
 */
export function calcWeldingWpsCard({
  tube_material,
  sheet_or_shell_material,
  tube_od_mm,
  tube_count,
  tube_wall_mm = 2.0,
  weld_length_m = null,
  process = "TIG",
  joint_type = "tube_to_tubesheet",
  strict_5alloy_mode = false,
}) {
  const mTube = canonMaterial(tube_material, "tube_material", strict_5alloy_mode);
  const mBase = canonMaterial(sheet_or_shell_material, "sheet_or_shell_material", strict_5alloy_mode);
  const od = finiteFloat(tube_od_mm, "tube_od_mm", 0.0, false);
  const wt = finiteFloat(tube_wall_mm, "tube_wall_mm", 0.0, false);
  if (2.0 * wt >= od) throw new Error("tube_od_mm must exceed 2 * tube_wall_mm.");
  const cnt = posInt(tube_count, "tube_count", 1);

  const proc = String(process || "TIG").trim().toUpperCase();
  if (proc !== "TIG" && proc !== "SAW") {
    throw new Error(`Unsupported welding process ${process}. Allowed: TIG, SAW.`);
  }

  let wLen;
  if (weld_length_m !== null && weld_length_m !== undefined) {
    wLen = finiteFloat(weld_length_m, "weld_length_m", 0.0, false);
  } else {
    const ends = joint_type === "tube_to_tubesheet" ? 2 : 1;
    wLen = cnt * ends * Math.PI * (od / 1000.0);
  }

  const ssSet = new Set(["304", "316L"]);
  const csSet = new Set(["20#", "09CrCuSb"]);
  const alSet = new Set(["Al1060", "Al1100", "Al3003"]);
  const niSet = new Set(["Hastelloy C-276", "Inconel 625"]);
  const dissimilar = mTube !== mBase;
  const dissimilarSsCs = (ssSet.has(mTube) && csSet.has(mBase)) || (csSet.has(mTube) && ssSet.has(mBase));

  let filler, wpsNote;
  if (dissimilarSsCs) {
    filler = "ER309L";
    wpsNote = "异种钢过渡焊接(不锈钢<->碳钢/ND钢)：强制选用 ER309L (23Cr-12Ni) 焊丝，严控稀释率 <= 25%，层间温度 <= 150 C，防止马氏体脆化。";
  } else if (mTube === "TA2" || mBase === "TA2") {
    if (mTube === "TA2" && mBase === "TA2") {
      filler = "ERTi-2";
      wpsNote = "工业纯钛 TA2 同质焊接：高纯氩(99.999%)双面及拖罩保护，焊道严格控制银白/淡黄色无氧化。";
    } else {
      filler = "ERTi-2 (Explosion-Clad / Mechanical Roll)";
      wpsNote = "钛与异种钢不可直接熔焊（防脆性 Fe-Ti 金属间化合物）：须采用钛复合板过渡焊接或胀接+密封焊。";
    }
  } else if (alSet.has(mTube) || alSet.has(mBase)) {
    if (alSet.has(mTube) && alSet.has(mBase)) {
      filler = (mTube === "Al3003" || mBase === "Al3003") ? "ER4043" : "ER1100";
      wpsNote = "铝合金焊接/钎焊：AC-TIG 交流高频引弧或真空/氮气保护钎焊，焊前严格去除氧化膜。";
    } else {
      filler = "Brazed Transition / Mechanical Expand";
      wpsNote = "铝与钢/铜异种连接严禁直接熔焊：须采用钎焊过渡或机械胀接工艺。";
    }
  } else if (mTube === "Hastelloy C-276" || mBase === "Hastelloy C-276") {
    filler = "ERNiCrMo-4";
    wpsNote = "哈氏合金 C-276 焊接：选用 ERNiCrMo-4 焊丝，低线能量、层间温度 <= 100 C 防碳化物析出。";
  } else if (mTube === "Inconel 625" || mBase === "Inconel 625") {
    filler = "ERNiCrMo-3";
    wpsNote = "Inconel 625 镍基合金（含异种过渡）焊接：选用 ERNiCrMo-3 焊丝，高纯氩背面保护，防热裂纹。";
  } else if (mTube === "2205" || mBase === "2205") {
    filler = (mTube === "2205" && mBase === "2205") ? "ER2209" : "ER2209 / ER309L";
    wpsNote = "2205 双相不锈钢焊接：选用 ER2209 过镍焊材维持 40-60% 奥氏体/铁素体相比例，控制热输入 0.5-1.5 kJ/mm，层间温度 <= 150 C。";
  } else if (mTube === "CuNi 90/10" || mBase === "CuNi 90/10") {
    filler = "ERCuNi";
    wpsNote = "CuNi 90/10 白铜焊接：选用含钛脱氧 ERCuNi (70/30 Cu-Ni) 焊丝，高纯氩保护。";
  } else if (mTube === "Copper" && mBase === "Copper") {
    filler = "ERCu / HSCu";
    wpsNote = "紫铜同质焊接：焊前预热 150~250 C，采用高纯氩保护，防未熔合与气孔。";
  } else if (mTube === "Copper" || mBase === "Copper") {
    filler = "ENiCu-7 / ERCuNi";
    wpsNote = "铜与钢异种焊接：选用镍铜过渡焊材或铜基银钎焊，严控热输入防止渗透裂纹。";
  } else if (mTube === "304" && mBase === "304") {
    filler = "ER308L";
    wpsNote = "304 不锈钢焊接：低线能量多道焊，层间温度 <= 150 C，防晶间腐蚀。";
  } else if (mTube === "316L" || mBase === "316L") {
    filler = "ER316L";
    wpsNote = "316L 焊接：采用超低碳含钼 ER316L 焊丝，背面充氩保护。";
  } else if (mTube === "09CrCuSb" || mBase === "09CrCuSb") {
    filler = "ER50-ND";
    wpsNote = "ND钢 (09CrCuSb) 耐硫酸露点腐蚀专用焊材焊接：焊道耐蚀性与母材匹配。";
  } else {
    filler = proc === "TIG" ? "ER70S-6" : "H08MnA + HJ431";
    wpsNote = "20# 碳钢焊接：焊前坡口清理铁锈油污，厚板 (>16mm) 适当预热 100~120 C。";
  }

  const eff = proc === "TIG" ? 0.92 : 0.97;
  const legMm = Math.max(2.5, Math.min(6.0, wt * 1.25));
  const weldAreaM2 = 0.5 * Math.pow(legMm / 1000.0, 2);
  const rho = 0.5 * (MAT_DENSITY[mTube] + MAT_DENSITY[mBase]);
  const depositedKg = weldAreaM2 * wLen * rho;
  const consumableKg = roundPy(depositedKg / eff, 2);

  const needsArPurge = (
    ssSet.has(mTube) || ssSet.has(mBase) ||
    niSet.has(mTube) || niSet.has(mBase) ||
    mTube === "TA2" || mBase === "TA2" ||
    mTube === "2205" || mBase === "2205" ||
    filler === "ER309L"
  );
  let shieldingGas;
  if (alSet.has(mTube) || alSet.has(mBase)) {
    shieldingGas = proc === "TIG" ? "Ar (99.995% AC-TIG) 12-18 L/min" : "Nitrogen / Vacuum Brazing Atmosphere";
  } else if (mTube === "TA2" || mBase === "TA2") {
    shieldingGas = "Ar (99.999% + Trailing Shield) 15-22 L/min";
  } else {
    shieldingGas = proc === "TIG" ? "Ar (99.99%) 10-15 L/min" : "Fused/Agglomerated Flux (300-350 C x 2h bake)";
  }
  const backPurge = (proc === "TIG" && needsArPurge) ? "Ar 5-8 L/min" : "N/A";
  const currentA = proc === "TIG" ? "95-145 A (DCEN)" : "320-460 A (DCEP)";
  const voltageV = proc === "TIG" ? "11-15 V" : "28-32 V";
  let preheatC;
  if (csSet.has(mTube) || csSet.has(mBase)) {
    preheatC = "100-150 C (if thk >= 16mm)";
  } else if (mTube === "Copper") {
    preheatC = "150-250 C";
  } else if (mTube === "TA2" || mBase === "TA2" || niSet.has(mTube) || niSet.has(mBase) || mTube === "2205" || mBase === "2205") {
    preheatC = "Ambient (>= 15 C; NO preheat)";
  } else {
    preheatC = "Ambient (>= 10 C)";
  }
  let interpassC;
  if (mTube === "Hastelloy C-276" || mBase === "Hastelloy C-276" || mTube === "Inconel 625" || mBase === "Inconel 625") {
    interpassC = "<= 100 C";
  } else if (needsArPurge) {
    interpassC = "<= 150 C";
  } else {
    interpassC = "<= 250 C";
  }
  const inspectionClaim = "按合同约定";

  const cardLines = [
    "================================================================",
    `焊接工艺评定参考卡 (WPS) - ${proc} | ${joint_type}`,
    "================================================================",
    `母材组合 (Base Pair) : ${mTube} <-> ${mBase}${dissimilar ? " [异种钢过渡]" : " [同质焊接]"}`,
    `推荐焊材 (Filler)    : ${filler}`,
    `焊接方法与效率       : ${proc} (熔敷效率 ${fmtPy(eff, 2)})`,
    `电流/电压规范        : ${currentA} | ${voltageV}`,
    `保护气体/焊剂        : ${shieldingGas}`,
    `背面充氩保护         : ${backPurge}`,
    `预热 / 层间温度      : ${preheatC} / ${interpassC}`,
    `焊缝总长与焊角尺寸   : ${fmtPy(wLen, 2)} m (焊角 K=${fmtPy(legMm, 2)} mm)`,
    `理论净熔敷 / 焊材用量: ${fmtPy(depositedKg, 2)} kg / ${fmtPy(consumableKg, 2)} kg`,
    `工艺要点             : ${wpsNote}`,
    `检验声明             : ${inspectionClaim}`,
    "================================================================",
  ];

  return {
    tube_material: mTube,
    sheet_or_shell_material: mBase,
    dissimilar_metal: dissimilar,
    dissimilar_ss_cs_transition: dissimilarSsCs,
    process: proc,
    joint_type,
    filler_metal: filler,
    deposition_efficiency: eff,
    weld_leg_mm: roundPy(legMm, 2),
    weld_length_m: roundPy(wLen, 2),
    deposited_metal_kg: roundPy(depositedKg, 2),
    consumable_required_kg: consumableKg,
    shielding_gas: shieldingGas,
    back_purge: backPurge,
    current_range: currentA,
    voltage_range: voltageV,
    preheat_temp: preheatC,
    interpass_temp: interpassC,
    inspection_claim: inspectionClaim,
    wps_notes: wpsNote,
    card_text: cardLines.join("\n") + "\n",
  };
}

function fmtNc(val, digits = 3) {
  return fmtPy(val, digits);
}

function nn2OptPath(pts) {
  const n = pts.length;
  if (n === 0) return [[], 0.0, 0.0];
  const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);

  let unopt = dist([0.0, 0.0], pts[0]);
  for (let i = 0; i < n - 1; i++) unopt += dist(pts[i], pts[i + 1]);

  const visited = new Array(n).fill(false);
  const order = [];
  let cur = [0.0, 0.0];
  for (let step = 0; step < n; step++) {
    let bestI = -1;
    let bestD = 1e30;
    for (let i = 0; i < n; i++) {
      if (visited[i]) continue;
      const d = dist(cur, pts[i]);
      if (d < bestD - 1e-12) {
        bestD = d;
        bestI = i;
      }
    }
    visited[bestI] = true;
    order.push(bestI);
    cur = pts[bestI];
  }

  let improved = true;
  while (improved && n >= 2) {
    improved = false;
    for (let i = 0; i < n - 1; i++) {
      const pPrev = i === 0 ? [0.0, 0.0] : pts[order[i - 1]];
      let pI = pts[order[i]];
      for (let j = i + 1; j < n; j++) {
        const pJ = pts[order[j]];
        const pNext = j + 1 < n ? pts[order[j + 1]] : null;
        const oldCost = dist(pPrev, pI) + (pNext ? dist(pJ, pNext) : 0.0);
        const newCost = dist(pPrev, pJ) + (pNext ? dist(pI, pNext) : 0.0);
        if (oldCost - newCost > 1e-9) {
          const rev = order.slice(i, j + 1).reverse();
          order.splice(i, j - i + 1, ...rev);
          improved = true;
          pI = pts[order[i]];
        }
      }
    }
  }

  let opt = dist([0.0, 0.0], pts[order[0]]);
  for (let i = 0; i < n - 1; i++) opt += dist(pts[order[i]], pts[order[i + 1]]);
  return [order, unopt, opt];
}

/**
 * 生成带边界/孔距碰撞校验、材质切削参数、NN+2-opt 路径优化与 Fanuc G83/G81 的 CNC 钻孔 .nc 程序。
 */
export function generateCncDrillingGcode({
  holes,
  plate_thickness_mm,
  material = "304",
  bounds = null,
  program_no = 1001,
  optimize_path = true,
  strict_5alloy_mode = false,
}) {
  if (!Array.isArray(holes) || holes.length === 0) {
    throw new Error("holes must be a non-empty list of {x, y, d}.");
  }
  const thk = finiteFloat(plate_thickness_mm, "plate_thickness_mm", 0.0, false);
  const mat = canonMaterial(material, "material", strict_5alloy_mode);
  const prog = posInt(program_no, "program_no", 1);
  if (prog > 9999) throw new Error("program_no must be <= 9999.");

  const normHoles = holes.map((h, idx) => {
    if (!h || typeof h !== "object") throw new Error(`holes[${idx}] must be a dict.`);
    const hx = finiteFloat(h.x !== undefined ? h.x : h.x_mm, `holes[${idx}].x`);
    const hy = finiteFloat(h.y !== undefined ? h.y : h.y_mm, `holes[${idx}].y`);
    const hd = finiteFloat(h.d !== undefined ? h.d : h.d_mm, `holes[${idx}].d`, 0.0, false);
    return [hx, hy, hd];
  });

  if (bounds !== null && bounds !== undefined) {
    const shape = String(bounds.shape ?? "circle").trim().toLowerCase();
    if (shape === "circle") {
      const cx = finiteFloat(bounds.cx_mm ?? 0.0, "bounds.cx_mm");
      const cy = finiteFloat(bounds.cy_mm ?? 0.0, "bounds.cy_mm");
      const rad = "radius_mm" in bounds
        ? finiteFloat(bounds.radius_mm, "bounds.radius_mm", 0.0, false)
        : 0.5 * finiteFloat(bounds.diameter_mm, "bounds.diameter_mm", 0.0, false);
      normHoles.forEach(([hx, hy, hd], idx) => {
        if (Math.hypot(hx - cx, hy - cy) + 0.5 * hd > rad - 2.0 + 1e-9) {
          throw new Error(`Hole #${idx} (${fmtPy(hx, 2)}, ${fmtPy(hy, 2)}, D${fmtPy(hd, 2)}) violates circular plate margin >= 2.0 mm.`);
        }
      });
    } else if (shape === "rect") {
      let x0, x1, y0, y1;
      if ("width_mm" in bounds && "height_mm" in bounds) {
        x0 = finiteFloat(bounds.x_min_mm ?? 0.0, "bounds.x_min_mm");
        y0 = finiteFloat(bounds.y_min_mm ?? 0.0, "bounds.y_min_mm");
        x1 = x0 + finiteFloat(bounds.width_mm, "bounds.width_mm", 0.0, false);
        y1 = y0 + finiteFloat(bounds.height_mm, "bounds.height_mm", 0.0, false);
      } else {
        x0 = finiteFloat(bounds.x_min_mm, "bounds.x_min_mm");
        x1 = finiteFloat(bounds.x_max_mm, "bounds.x_max_mm");
        y0 = finiteFloat(bounds.y_min_mm, "bounds.y_min_mm");
        y1 = finiteFloat(bounds.y_max_mm, "bounds.y_max_mm");
      }
      normHoles.forEach(([hx, hy, hd], idx) => {
        const rH = 0.5 * hd;
        if (hx - rH < x0 + 2.0 - 1e-9 || hx + rH > x1 - 2.0 + 1e-9 || hy - rH < y0 + 2.0 - 1e-9 || hy + rH > y1 - 2.0 + 1e-9) {
          throw new Error(`Hole #${idx} (${fmtPy(hx, 2)}, ${fmtPy(hy, 2)}, D${fmtPy(hd, 2)}) violates rectangular plate margin >= 2.0 mm.`);
        }
      });
    } else {
      throw new Error(`Unsupported bounds.shape ${shape}.`);
    }
  }

  const nH = normHoles.length;
  for (let i = 0; i < nH; i++) {
    const [xi, yi, di] = normHoles[i];
    for (let j = i + 1; j < nH; j++) {
      const [xj, yj, dj] = normHoles[j];
      const dist = Math.hypot(xi - xj, yi - yj);
      const minReq = 0.5 * (di + dj) + 1.5;
      if (dist < minReq - 1e-9) {
        throw new Error(`Hole overlap/bridge violation between holes #${i} and #${j}: dist=${fmtPy(dist, 2)} mm < required ${fmtPy(minReq, 2)} mm.`);
      }
    }
  }

  const matParams = {
    Copper: [1400.0, 160.0],
    "20#": [900.0, 110.0],
    "09CrCuSb": [900.0, 110.0],
    "304": [520.0, 65.0],
    "316L": [520.0, 65.0],
    Al1060: [2200.0, 240.0],
    Al1100: [2100.0, 230.0],
    Al3003: [1950.0, 210.0],
    TA2: [380.0, 50.0],
    "2205": [400.0, 52.0],
    "Hastelloy C-276": [260.0, 38.0],
    "Inconel 625": [240.0, 35.0],
    "CuNi 90/10": [1100.0, 130.0],
  };
  const [baseS, baseF] = matParams[mat];

  const groups = new Map();
  for (const [hx, hy, hd] of normHoles) {
    const dk = roundPy(hd, 3);
    if (!groups.has(dk)) groups.set(dk, []);
    groups.get(dk).push([hx, hy]);
  }

  const zSafe = 25.0;
  const rPlane = 3.0;
  const zDepth = -(thk + 4.0);

  const lines = [
    "%",
    `O${String(prog).padStart(4, "0")} (OPENHX-STUDIO CNC DRILLING - MAT=${mat} THK=${fmtPy(thk, 1)}MM)`,
    "G90 G21 G17 G40 G49 G80",
  ];

  let totalUnopt = 0.0;
  let totalOpt = 0.0;
  let totalFeedTimeMin = 0.0;
  const orderedAll = [];
  const toolSummaries = [];

  const sortedDias = [...groups.keys()].sort((a, b) => a - b);
  sortedDias.forEach((dGrp, idx) => {
    const tIdx = idx + 1;
    const pts = groups.get(dGrp);
    let [order, unoptD, optD] = nn2OptPath(pts);
    if (!optimize_path) {
      order = pts.map((_, k) => k);
      optD = unoptD;
    }

    const sRpm = Math.round(roundPy(Math.max(180.0, Math.min(2800.0, baseS * (20.0 / dGrp))), 0));
    const fMmMin = Math.round(roundPy(Math.max(35.0, Math.min(320.0, baseF * Math.sqrt(20.0 / dGrp))), 0));
    const cycleCode = thk <= 1.5 * dGrp ? "G81" : "G83";
    const qPeck = roundPy(Math.min(6.0, Math.max(2.0, 0.5 * dGrp)), 2);

    totalUnopt += unoptD;
    totalOpt += optD;
    const strokePerHole = rPlane - zDepth;
    totalFeedTimeMin += (pts.length * strokePerHole) / fMmMin;

    const tTag = `T${String(tIdx).padStart(2, "0")}`;
    const hTag = `H${String(tIdx).padStart(2, "0")}`;
    lines.push(`${tTag} M06 (DRILL D=${fmtPy(dGrp, 2)}MM)`);
    lines.push("G54 G00 X0.000 Y0.000");
    lines.push(`G43 Z${fmtNc(zSafe, 3)} ${hTag} M03 S${sRpm} M08`);

    const firstPt = pts[order[0]];
    if (cycleCode === "G83") {
      lines.push(
        `G98 G83 X${fmtNc(firstPt[0], 3)} Y${fmtNc(firstPt[1], 3)} ` +
        `Z${fmtNc(zDepth, 3)} R${fmtNc(rPlane, 3)} Q${fmtNc(qPeck, 2)} F${fMmMin}`
      );
    } else {
      lines.push(
        `G98 G81 X${fmtNc(firstPt[0], 3)} Y${fmtNc(firstPt[1], 3)} ` +
        `Z${fmtNc(zDepth, 3)} R${fmtNc(rPlane, 3)} F${fMmMin}`
      );
    }
    orderedAll.push({ x: normZero(firstPt[0]), y: normZero(firstPt[1]), d: dGrp });

    for (let k = 1; k < order.length; k++) {
      const pt = pts[order[k]];
      lines.push(`X${fmtNc(pt[0], 3)} Y${fmtNc(pt[1], 3)}`);
      orderedAll.push({ x: normZero(pt[0]), y: normZero(pt[1]), d: dGrp });
    }

    lines.push("G80");
    lines.push(`G00 Z${fmtNc(zSafe, 3)} M09`);
    toolSummaries.push({
      tool: tTag,
      hole_dia_mm: dGrp,
      hole_count: pts.length,
      cycle: cycleCode,
      spindle_rpm: sRpm,
      feed_mm_min: fMmMin,
      peck_q_mm: cycleCode === "G83" ? qPeck : 0.0,
    });
  });

  lines.push("M05", "M30", "%");
  const savedPct = totalUnopt > 1e-9 ? roundPy(((totalUnopt - totalOpt) / totalUnopt) * 100.0, 2) : 0.0;
  const rapidTimeMin = totalOpt / 10000.0;
  const dwellRetractMin = nH * 0.025;
  const cycleMin = roundPy(rapidTimeMin + totalFeedTimeMin + dwellRetractMin, 2);

  return {
    program_no: prog,
    material: mat,
    plate_thickness_mm: roundPy(thk, 2),
    hole_count: nH,
    z_safe_mm: zSafe,
    r_plane_mm: rPlane,
    z_depth_mm: roundPy(zDepth, 3),
    unoptimized_travel_mm: roundPy(totalUnopt, 2),
    optimized_travel_mm: roundPy(totalOpt, 2),
    travel_saved_pct: Math.max(0.0, savedPct),
    estimated_cycle_min: cycleMin,
    tools: toolSummaries,
    ordered_holes: orderedAll,
    gcode_text: lines.join("\n") + "\n",
  };
}

/**
 * 解析并校验 Fanuc CNC 钻孔 .nc 程序语法、安全平面、固定循环闭环及孔坐标一致性。
 */
export function parseAndValidateGcode(gcodeText, expectedHoles = null) {
  const errors = [];
  if (!gcodeText || /[^\x00-\x7F]/.test(gcodeText)) {
    return { valid: false, errors: ["G-Code must be non-empty ASCII."], holes_parsed: 0, coords: [] };
  }
  if (gcodeText.includes("-0.000") || gcodeText.includes("NaN") || gcodeText.includes("Infinity")) {
    errors.push("Forbidden -0.000 or NaN/Infinity token found in G-Code.");
  }

  const lines = gcodeText.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  if (!lines.length || lines[0] !== "%" || lines[lines.length - 1] !== "%") {
    errors.push("Missing '%' start/end tape delimiters.");
  }
  if (!lines.some((l) => l.startsWith("O"))) errors.push("Missing Fanuc program number Oxxxx.");
  if (!lines.some((l) => l.includes("G90") && l.includes("G21"))) errors.push("Missing G90 G21 metric absolute mode header.");
  if (!lines.some((l) => l.includes("M30"))) errors.push("Missing M30 program end.");

  let inCycle = false;
  let cycleCount = 0;
  let g80Count = 0;
  const coords = [];

  for (const ln of lines) {
    const codePart = ln.replace(/\(.*?\)/g, "").trim();
    if (!codePart) continue;
    if (codePart.includes("G83") || codePart.includes("G81")) {
      inCycle = true;
      cycleCount++;
    } else if (codePart.includes("G80")) {
      inCycle = false;
      g80Count++;
      continue;
    }
    if (inCycle) {
      const mx = codePart.match(/X([-+]?\d+(?:\.\d+)?)/);
      const my = codePart.match(/Y([-+]?\d+(?:\.\d+)?)/);
      if (mx && my) coords.push([Number(mx[1]), Number(my[1])]);
    }
  }

  if (cycleCount === 0) errors.push("No G83/G81 drilling cycle found.");
  if (g80Count < cycleCount) errors.push("Unclosed drilling cycle (missing G80 cancel).");

  if (expectedHoles !== null && expectedHoles !== undefined) {
    if (coords.length !== expectedHoles.length) {
      errors.push(`Parsed hole count ${coords.length} != expected ${expectedHoles.length}.`);
    } else {
      const expPts = expectedHoles.map((h) => [Number(h.x ?? h.x_mm), Number(h.y ?? h.y_mm)]);
      const used = new Array(expPts.length).fill(false);
      let unmatched = 0;
      for (const [cx, cy] of coords) {
        let hit = -1;
        for (let idx = 0; idx < expPts.length; idx++) {
          if (!used[idx] && Math.hypot(cx - expPts[idx][0], cy - expPts[idx][1]) < 0.01) {
            hit = idx;
            break;
          }
        }
        if (hit >= 0) used[hit] = true;
        else unmatched++;
      }
      if (unmatched > 0) errors.push(`${unmatched} drilled coordinate(s) did not match expected hole layout.`);
    }
  }

  return {
    valid: errors.length === 0,
    errors,
    holes_parsed: coords.length,
    cycle_count: cycleCount,
    coords: coords.map(([x, y]) => ({ x, y })),
  };
}

/**
 * 生成双模式（水压试验 / 气密煤油渗漏试验）试压保压记录表模板。
 */
export function generatePressureTestRecord({
  equipment_name,
  design_pressure_mpa,
  test_mode = "hydrostatic",
  tube_material = "304",
  shell_material = "304",
  equipment_type = "general",
  hold_minutes = 30,
  strict_5alloy_mode = false,
}) {
  const pMpa = finiteFloat(design_pressure_mpa, "design_pressure_mpa", 0.0, true);
  const hold = posInt(hold_minutes, "hold_minutes", 30);
  const mTube = canonMaterial(tube_material, "tube_material", strict_5alloy_mode);
  const mShell = canonMaterial(shell_material, "shell_material", strict_5alloy_mode);
  const mode = String(test_mode || "hydrostatic").trim().toLowerCase();
  if (mode !== "hydrostatic" && mode !== "pneumatic_leak") {
    throw new Error(`Unsupported test_mode ${test_mode}. Allowed: hydrostatic, pneumatic_leak.`);
  }

  const isMicro = pMpa < 0.1;
  const hasAusteniticSs = mTube === "304" || mTube === "316L" || mShell === "304" || mShell === "316L";
  const hasDuplexOrNi = ["2205", "Hastelloy C-276", "Inconel 625"].includes(mTube) || ["2205", "Hastelloy C-276", "Inconel 625"].includes(mShell);
  const hasTiOrCuni = ["TA2", "CuNi 90/10"].includes(mTube) || ["TA2", "CuNi 90/10"].includes(mShell);
  const inspectionClaim = "按合同约定";

  let testPMpa, medium, chlorideLimit, acceptance;
  if (mode === "hydrostatic") {
    testPMpa = roundPy(Math.max(0.05, pMpa * 1.25), 3);
    if (hasAusteniticSs) {
      medium = "洁净工业水 (不锈钢设备 Cl- <= 25 mg/L)";
      chlorideLimit = "Cl- <= 25 mg/L";
    } else if (hasDuplexOrNi) {
      medium = "洁净工业水 (双相钢/镍基合金设备 Cl- <= 50 mg/L)";
      chlorideLimit = "Cl- <= 50 mg/L";
    } else if (hasTiOrCuni) {
      medium = "洁净工业水 (钛/铜镍耐氯离子设备 Cl- <= 200 mg/L)";
      chlorideLimit = "Cl- <= 200 mg/L";
    } else {
      medium = "洁净工业水 (常温 >= 5 C)";
      chlorideLimit = "N/A (CS/ND/Copper)";
    }
    acceptance = `保压 >= ${hold} min 期间无渗漏、无可见变形、压力表无压降；检验等级：${inspectionClaim}`;
  } else {
    testPMpa = roundPy(Math.max(0.005, pMpa * 1.10), 4);
    medium = "干燥无油压缩空气 / 氮气 (N2) 皂水检漏 或 焊缝煤油渗漏";
    chlorideLimit = "N/A (Dry Gas / Kerosene)";
    acceptance = `常微压 (<0.1 MPa) 保压 >= ${hold} min 皂膜无气泡 / 煤油白粉无油渍渗出；检验等级：${inspectionClaim}`;
  }

  const scopeNote = isMicro
    ? "常压/微正压设备 (< 0.1 MPa / 100 kPa 非特种承压监管范围)"
    : "设计压力 >= 0.1 MPa：仅作车间预试压记录参考，法定承压容器监检与耐压试验须以持证设计图及监管规范为准";

  const lines = [
    "====================================================================",
    `压力与密封性试验保压记录表 (${mode === "hydrostatic" ? "水压试验" : "气密/煤油渗漏试验"})`,
    "====================================================================",
    `设备名称/图号    : ${equipment_name}`,
    `设备类别 / 材质  : ${equipment_type} | 管侧: ${mTube} / 壳侧: ${mShell}`,
    `设计压力         : ${fmtPy(pMpa, 4)} MPa (${fmtPy(pMpa * 1000.0, 2)} kPa)`,
    `试验压力         : ${fmtPy(testPMpa, 4)} MPa (${fmtPy(testPMpa * 1000.0, 2)} kPa)`,
    `试验介质与水质   : ${medium}`,
    `氯离子控制指标   : ${chlorideLimit}`,
    `保压时间要求     : >= ${hold} min`,
    `适用边界说明     : ${scopeNote}`,
    `检验标准声明     : ${inspectionClaim}`,
    "--------------------------------------------------------------------",
    "压力表编号 / 量程: [ Gauge ID: _________ | Range: _________ MPa | 检定有效期: _________ ]",
    "环境温度 / 介质温度: [ Ambient: _____ C | Medium: _____ C ]",
    "分段保压记录     : 0 min [ ____ MPa ] -> 15 min [ ____ MPa ] -> 30 min [ ____ MPa ]",
    `验收结论         : ${acceptance}`,
    "--------------------------------------------------------------------",
    "制造厂质检员签字 : ___________________   日期: ____-__-__",
    "买方/第三方见证  : ___________________   日期: ____-__-__",
    "====================================================================",
  ];

  return {
    equipment_name: String(equipment_name),
    equipment_type: String(equipment_type),
    test_mode: mode,
    design_pressure_mpa: roundPy(pMpa, 4),
    test_pressure_mpa: testPMpa,
    hold_minutes: hold,
    is_micro_pressure: isMicro,
    stainless_chloride_limit: chlorideLimit,
    test_medium: medium,
    scope_note: scopeNote,
    inspection_claim: inspectionClaim,
    record_text: lines.join("\n") + "\n",
  };
}

/**
 * 生成车间现场卡尺实测公差带与 GO/NO-GO 检具卡（含五国法兰防撞栓预警）。
 */
export function generateCaliperGaugeCard(equipmentType = "coil", specs = null) {
  const sp = specs ? { ...specs } : {};
  const items = [];
  const add = (name, nom, plusT, minusT, tool, note) => {
    items.push({
      item: name,
      nominal_mm: roundPy(nom, 2),
      tol_plus_mm: roundPy(plusT, 2),
      tol_minus_mm: roundPy(minusT, 2),
      go_min_mm: roundPy(nom + minusT, 2),
      no_go_max_mm: roundPy(nom + plusT, 2),
      gauge_tool: tool,
      note,
    });
  };

  if ("ts_hole_mm" in sp) add("管板管孔 (Tubesheet Hole)", Number(sp.ts_hole_mm), 0.15, 0.0, "塞规 / 内径千分尺", "胀焊前严格止通规检测");
  if ("bf_hole_mm" in sp) add("折流板管孔 (Baffle Hole)", Number(sp.bf_hole_mm), 0.30, 0.0, "游标卡尺 / 塞规", "防穿管卡阻与偏振");
  if ("flange_od_mm" in sp) add("接管法兰外径 (Flange OD)", Number(sp.flange_od_mm), 1.0, -1.0, "钢卷尺 / 外卡尺", "核对 GOST/EN/ANSI 差异");
  if ("pcd_mm" in sp) add("螺栓孔中心圆 (PCD)", Number(sp.pcd_mm), 0.5, -0.5, "游标卡尺 (弦距反算)", "现场障碍时量邻孔距反算");
  if ("bolt_hole_mm" in sp) add("法兰螺栓孔径 (Bolt Hole)", Number(sp.bolt_hole_mm), 0.5, 0.0, "数显卡尺", "防 JIS 23mm / EN 22mm 混用");

  for (const [key, label] of [["a_len_mm", "外框总长 A"], ["b_height_mm", "外框总高 B"], ["c_frame_mm", "进风框厚 C"], ["d_nozzle_pitch_mm", "接管中心距 D"]]) {
    if (key in sp) add(label, Number(sp[key]), 1.5, -1.5, "钢卷尺 / 激光测距", "无图纸 1:1 现场替换基准");
  }

  if (!items.length) {
    add("管板管孔 (Tubesheet Hole)", 21.6, 0.15, 0.0, "塞规 / 内径千分尺", "基准示例 (+0.15/0)");
    add("折流板管孔 (Baffle Hole)", 21.8, 0.30, 0.0, "游标卡尺 / 塞规", "基准示例 (+0.30/0)");
    add("接管法兰外径 (Flange OD)", 220.0, 1.0, -1.0, "卡尺", "基准示例 (±1.0)");
    add("螺栓孔中心圆 (PCD)", 180.0, 0.5, -0.5, "游标卡尺", "基准示例 (±0.5)");
    add("法兰螺栓孔径 (Bolt Hole)", 18.0, 0.5, 0.0, "数显卡尺", "基准示例 (+0.5/0)");
    add("接管中心距 D", 720.0, 1.5, -1.5, "钢卷尺", "基准示例 (±1.5)");
  }

  const trapWarnings = [
    "GOST 33259 Row 1 OD is 5 mm smaller than EN 1092-1 at DN32-DN200 PN16; measure OD directly with caliper.",
    "DN65 PN16 uses 8 bolt holes in modern EN 1092-1 / HG/T 20592-2009 vs 4 bolt holes in legacy HG 20592-97 / JB/T 81.",
    "ANSI 3-inch Class 150 uses 4 bolts whereas EN/HG/JIS/GOST DN80 use 8 bolts.",
    "DN150 ANSI Class 150 PCD (241.3 mm) differs by 1.3 mm from EN/GOST/JIS (240.0 mm); do not force bolts.",
  ];

  const lines = [
    "====================================================================",
    `现场卡尺实测与 GO/NO-GO 公差带检具卡 (${equipmentType})`,
    "====================================================================",
    `${"检测项目".padEnd(28)} ${"公称mm".padStart(8)} ${"通端GO".padStart(8)} ${"止端NOGO".padStart(9)} ${"量具"}`,
    "--------------------------------------------------------------------",
  ];
  for (const it of items) {
    lines.push(
      `${it.item.padEnd(26)} ${fmtPy(it.nominal_mm, 2).padStart(8)} ${fmtPy(it.go_min_mm, 2).padStart(8)} ${fmtPy(it.no_go_max_mm, 2).padStart(9)}  ${it.gauge_tool}`
    );
  }
  lines.push("--------------------------------------------------------------------");
  lines.push("五国法兰防撞栓强制复核提示:");
  for (const w of trapWarnings) lines.push(`  - ${w}`);
  lines.push("检验声明: 按合同约定");
  lines.push("====================================================================");

  return {
    equipment_type: String(equipmentType),
    items,
    trap_warnings: trapWarnings,
    inspection_claim: "按合同约定",
    card_text: lines.join("\n") + "\n",
  };
}
