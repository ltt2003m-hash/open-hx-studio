import test from "node:test";
import assert from "node:assert/strict";

import {
  FLANGE_RECORDS,
  SHOP_5ALLOY_KEYS,
  SSOT_5ALLOY_KEYS,
  auditCompetingQuotes,
  calcLmtd,
  calcMultiAcidDewPoint,
  calcThinWallPrecheck,
  calcTubeVibrationTema,
  calcTubesideGnielinski,
  checkFlangeCollision,
  checkRegulatoryScope,
  chordToPcdMm,
  computeBareCoreWeight,
  fpiToFinPitchMm,
  getMaterialPropsAtTemp,
  listMaterials,
  matchFlangeCaliper,
  rateFinnedCoil,
  steamPropertiesFromGauge,
} from "../web/js/hx_kernel.mjs";
import {
  calcWeldingWpsCard,
  generateCncDrillingGcode,
  generatePressureTestRecord,
} from "../web/js/workshop_pkg.mjs";
import {
  checkStlWatertight,
  generateCoilDxf,
  generateCoilScad,
  generateCoilStl,
  generateFlangeDxf,
  generateFlangeStl,
  validateR12Dxf,
} from "../web/js/cad_export.mjs";

test("OpenHX-Studio Browser ESM Kernel", async (t) => {
  await t.test("covers DN15 through DN600 across 5 flange standards with thickness & DN65 8-hole parity", () => {
    const dns = [...new Set(FLANGE_RECORDS.map((r) => r.dn_mm))].sort((a, b) => a - b);
    assert.equal(dns[0], 15);
    assert.equal(dns[dns.length - 1], 600);
    assert.equal(dns.length, 19);
    assert.equal(FLANGE_RECORDS.length, 160);
    const hg65 = matchFlangeCaliper({ dn_mm: 65, standard: "HG/T 20592-2009", pressure_class: "PN16" })[0];
    const en65 = matchFlangeCaliper({ dn_mm: 65, standard: "EN 1092-1", pressure_class: "PN16" })[0];
    assert.equal(hg65.bolt_count, 8);
    assert.equal(en65.bolt_count, 8);
    assert.equal(matchFlangeCaliper({ standard: "NO_SUCH_STD" }).length, 0);
  });

  await t.test("identifies GOST 33259 DN100 OD=215mm, ANSI collision, and hole-size mismatch", () => {
    const hits = matchFlangeCaliper({ od_mm: 215.0, pcd_mm: 180.0, bolt_count: 8, bolt_hole_mm: 18.0 });
    assert.equal(hits[0].standard, "GOST 33259-2015");
    assert.equal(hits[0].exact_caliper_match, true);
    assert.ok(Math.abs(chordToPcdMm(68.88, 8) - 180.0) < 0.1);

    const ansi = matchFlangeCaliper({ dn_mm: 100, standard: "ANSI", pressure_class: "Class 150" })[0];
    const coll = checkFlangeCollision(hits[0], ansi);
    assert.equal(coll.direct_mate, false);
    assert.ok(coll.status.includes("INCOMPATIBLE"));

    const en125 = matchFlangeCaliper({ dn_mm: 125, standard: "EN 1092-1", pressure_class: "PN16" })[0];
    const jis125 = matchFlangeCaliper({ dn_mm: 125, standard: "JIS B2220", pressure_class: "10K" })[0];
    assert.equal(checkFlangeCollision(en125, jis125).status, "BOLT_HOLE_SIZE_MISMATCH");
  });

  await t.test("enforces Second Law on wet coil, Bowman continuity, dew point, 6m cut-list, and input validation", () => {
    const st = steamPropertiesFromGauge(0.3);
    assert.ok(st.t_sat_c > 143.0 && st.t_sat_c < 144.2);

    const f1 = calcLmtd(100, 20, 0, 10, "crossflow_unmixed").bowman_f_factor;
    const f2 = calcLmtd(100, 90, 0, 80, "crossflow_unmixed").bowman_f_factor;
    assert.ok(Math.abs(f1 - f2) < 1e-4);

    const wetLow = rateFinnedCoil({
      finned_length_mm: 1200, finned_height_mm: 800, rows: 6, tube_pitch_mm: 38,
      tube_od_mm: 16, tube_wall_mm: 1.0, tube_material: "Copper", fin_od_mm: 34,
      fin_pitch_mm: 2.5, fin_thickness_mm: 0.25, fin_material: "Copper",
      fin_bond_method: "plate_collar", airflow_m3_h: 10000, t_air_in_c: 34,
      rh_air_in_pct: 70, tube_fluid: "chilled_water", t_tube_in_c: 7, liquid_flow_m3_h: 1.0,
    });
    assert.ok(wetLow.air_outlet_c > 7 && wetLow.air_outlet_c < 34);
    assert.ok(wetLow.tube_outlet_c > 7 && wetLow.tube_outlet_c < 34);

    const dp = calcMultiAcidDewPoint(8.0, 10.0, 1.0, 15.0);
    assert.ok(dp.verhoff_banchero_c > 130.0 && dp.hcl_dew_point_c !== null);
    assert.equal(calcMultiAcidDewPoint(8.0, 0.0, 1.0, 15.0).verhoff_banchero_c, null);
    assert.equal(checkRegulatoryScope({ equipment_type: "statutory_high_pressure_check", design_pressure_mpa: 0.04, market: "EU" }).eligible, false);

    const wt = computeBareCoreWeight({
      finned_length_mm: 1500, finned_height_mm: 1000, rows: 4, tube_pitch_mm: 50,
      tube_od_mm: 21.3, tube_wall_mm: 2.0, tube_material: "316L", fin_od_mm: 43.0, fin_pitch_mm: 3.2,
    });
    assert.ok(wt.bare_core_mass_kg > 150 && wt.bars_6m_required > 0 && wt.pcs_per_6m_bar === 3);
    assert.throws(() => fpiToFinPitchMm(0));
    assert.throws(() => auditCompetingQuotes({ ...wt, finned_length_mm: -100 }, wt));
  });

  await t.test("exports strict AC1009 DXF (with layer 0), bolted 2-manifold STL, and SCAD", () => {
    const rec = matchFlangeCaliper({ dn_mm: 100, standard: "GOST", pressure_class: "PN16" })[0];
    const dxf = generateFlangeDxf(rec);
    assert.equal(validateR12Dxf(dxf).valid, true);
    const flStl = generateFlangeStl(rec);
    assert.equal(checkStlWatertight(flStl).watertight, true);
    assert.ok(checkStlWatertight(flStl).signed_volume_mm3 > 0);

    const spec = { finned_length_mm: 1200, finned_height_mm: 800, rows: 4, tube_pitch_mm: 50, tube_od_mm: 21.3 };
    assert.equal(validateR12Dxf(generateCoilDxf(spec)).valid, true);
    const coilStl = generateCoilStl(spec);
    assert.equal(checkStlWatertight(coilStl).watertight, true);
    assert.ok(generateCoilScad(spec, rec).includes("flange_thickness"));
  });

  await t.test("enforces 5-alloy SSOT library and Strict 5-Alloy Shop Mode switch", () => {
    const all5 = listMaterials({ strict_5alloy_mode: false });
    assert.equal(all5.length, 5);
    assert.deepEqual(all5.map((m) => m.key), SSOT_5ALLOY_KEYS);
    const shop5 = listMaterials({ strict_5alloy_mode: true });
    assert.deepEqual(shop5.map((m) => m.key), SHOP_5ALLOY_KEYS);

    const p316 = getMaterialPropsAtTemp("316L", 300.0);
    assert.equal(p316.key, "316L");
    assert.equal(p316.k_w_mk, 18.6);
    assert.equal(p316.e_gpa, 175.0);
    assert.equal(p316.allowable_stress_mpa, 91.0);

    const zh = rateFinnedCoil({ tube_material: "ND钢", fin_material: "紫铜", fin_bond_method: "整体轧制" });
    assert.ok(zh.total_duty_kw > 0);
    const cuCoil = rateFinnedCoil({ tube_material: "304", fin_material: "Copper", fin_bond_method: "integral_rolled" });
    assert.ok(cuCoil.total_duty_kw > 0);

    for (const nonShop of ["Aluminum", "铝", "铝翅片", "1060铝", "1100", "Al3003", "TA2", "钛", "2205", "双相钢", "哈氏合金", "Hastelloy", "Inconel 625", "CuNi 90/10", "Bronze-C95400"]) {
      assert.throws(() => rateFinnedCoil({ fin_material: nonShop, strict_5alloy_mode: false }), /Unsupported/);
      assert.throws(() => rateFinnedCoil({ fin_material: nonShop, strict_5alloy_mode: true }), /STRICT_5ALLOY_SHOP_MODE_VIOLATION/);
      assert.throws(() => rateFinnedCoil({ tube_material: nonShop, strict_5alloy_mode: true }), /STRICT_5ALLOY_SHOP_MODE_VIOLATION/);
      assert.throws(() => computeBareCoreWeight({
        finned_length_mm: 1200, finned_height_mm: 800, rows: 4, tube_pitch_mm: 50,
        tube_od_mm: 21.3, tube_wall_mm: 2.0, tube_material: "304", fin_od_mm: 43.0, fin_pitch_mm: 3.2,
        fin_material: nonShop, strict_5alloy_mode: true,
      }), /STRICT_5ALLOY_SHOP_MODE_VIOLATION/);
      assert.throws(() => calcTubesideGnielinski({
        finned_length_mm: 1200, finned_height_mm: 800, rows: 4, tube_pitch_mm: 50,
        tube_od_mm: 21.3, tube_wall_mm: 2.0, tube_material: nonShop, liquid_flow_m3_h: 12.0,
        strict_5alloy_mode: true,
      }), /STRICT_5ALLOY_SHOP_MODE_VIOLATION/);
      assert.throws(() => calcTubeVibrationTema({
        tube_od_mm: 25, tube_wall_mm: 2, tube_pitch_mm: 32, unsupported_span_mm: 500,
        crossflow_velocity_m_s: 0.9, shell_fluid_rho_kg_m3: 995, tube_material: nonShop,
        strict_5alloy_mode: true,
      }), /STRICT_5ALLOY_SHOP_MODE_VIOLATION/);
      assert.throws(() => calcThinWallPrecheck({
        material: nonShop, design_pressure_mpa: 0.05, shell_id_mm: 400, shell_thickness_mm: 6,
        strict_5alloy_mode: true,
      }), /STRICT_5ALLOY_SHOP_MODE_VIOLATION/);
      assert.throws(() => calcWeldingWpsCard({
        tube_material: nonShop, sheet_or_shell_material: "304", tube_od_mm: 21.3, tube_count: 40, strict_5alloy_mode: true,
      }), /STRICT_5ALLOY_SHOP_MODE_VIOLATION/);
      assert.throws(() => generateCncDrillingGcode({
        holes: [{ x: 0, y: 0, d: 20 }], plate_thickness_mm: 20, material: nonShop, strict_5alloy_mode: true,
      }), /STRICT_5ALLOY_SHOP_MODE_VIOLATION/);
      assert.throws(() => generatePressureTestRecord({
        equipment_name: "HX", design_pressure_mpa: 0.05, tube_material: nonShop, strict_5alloy_mode: true,
      }), /STRICT_5ALLOY_SHOP_MODE_VIOLATION/);
    }
    assert.throws(() => rateFinnedCoil({ fin_material: "20G" }));
    assert.throws(() => rateFinnedCoil({ fin_bond_method: "epoxy_bond" }));
  });

  await t.test("runs all 17 non-self-inverted benchmarks and enforces R1 calibrator + R5 guardrails", async () => {
    const k = await import("../web/js/hx_kernel.mjs");
    const bmExport = await import("open-hx-studio/benchmarks");
    assert.ok(bmExport.EXPERIMENTAL_BENCHMARKS && bmExport.EXPERIMENTAL_BENCHMARKS.benchmarks["BM-17"]);

    const rep = k.runLiteratureBenchmarks();
    assert.equal(rep.total_cases, 17);
    assert.equal(rep.passed_cases, 17);
    assert.equal(rep.all_passed, true);
    assert.ok(rep.mape_pct <= 0.5);

    const csvText = [
      "case_id,equipment_type,primary_flow_m3_h,secondary_flow_m3_h,t_hot_in_c,t_hot_out_c,t_cold_in_c,t_cold_out_c,measured_duty_kw,measured_dp_kpa,measured_mass_kg",
      "JS-AEL,ael,45.0,45.0,85.0,,25.0,60.0,,18.2,2900.0",
    ].join("\n");
    const recs = k.parseCalibrationCsv(csvText);
    const comp = k.compareExperimentalData(
      { equipment_type: "ael", u_clean_w_m2k: 1400.0, area_m2: 108.37, theoretical_mass_kg: 3047.5 },
      recs,
      true
    );
    assert.equal(comp.weighbridge_alert, "UNDERWEIGHT_ALERT");
    assert.equal(comp.physical_guardrails_passed, true);

    assert.throws(() => k.compareExperimentalData(
      { equipment_type: "preheater", design_pressure_kpa: 100.0 },
      [{ case_id: "PH-BLK", equipment_type: "preheater", primary_flow_m3_h: 5000.0, secondary_flow_m3_h: 4000.0, t_hot_in_c: 180.0, t_cold_in_c: 25.0, t_cold_out_c: 90.0 }]
    ));
    assert.throws(() => k.compareExperimentalData(
      { equipment_type: "ael" },
      [{ case_id: "CROSS", primary_flow_m3_h: 20.0, secondary_flow_m3_h: 20.0, t_hot_in_c: 70.0, t_cold_in_c: 20.0, t_cold_out_c: 75.0 }]
    ));
  });
});
