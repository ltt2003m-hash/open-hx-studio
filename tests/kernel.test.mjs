import { describe, it } from "node:test";
import assert from "node:assert/strict";

import {
  FLANGE_RECORDS,
  calcLmtd,
  calcMultiAcidDewPoint,
  checkFlangeCollision,
  computeBareCoreWeight,
  matchFlangeCaliper,
  rateFinnedCoil,
  steamPropertiesFromGauge,
} from "../web/js/hx_kernel.mjs";
import {
  generateCoilDxf,
  generateCoilScad,
  generateCoilStl,
  generateFlangeDxf,
  validateR12Dxf,
} from "../web/js/cad_export.mjs";

describe("OpenHX-Studio Browser ESM Kernel", () => {
  it("covers DN15 through DN600 across 5 flange standards", () => {
    const dns = new Set(FLANGE_RECORDS.map((r) => r.dn_mm));
    assert.ok(dns.has(15));
    assert.ok(dns.has(100));
    assert.ok(dns.has(600));
    assert.equal(dns.size, 19);
  });

  it("identifies GOST 33259 DN100 OD=215mm and flags ANSI collision", () => {
    const gost = matchFlangeCaliper({ od_mm: 215, pcd_mm: 180, bolt_count: 8, bolt_hole_mm: 18 })[0];
    assert.equal(gost.standard, "GOST 33259-2015");
    assert.equal(gost.exact_caliper_match, true);

    const ansi = matchFlangeCaliper({ dn_mm: 100, standard: "ANSI", pressure_class: "Class 150" })[0];
    const coll = checkFlangeCollision(gost, ansi);
    assert.equal(coll.direct_mate, false);
  });

  it("computes IF97 steam, LMTD, dew point, and bare-core weight", () => {
    const st = steamPropertiesFromGauge(0.3);
    assert.ok(st.t_sat_c > 143 && st.t_sat_c < 144.2);

    const lmtd = calcLmtd(120, 60, 20, 80, "counterflow");
    assert.ok(Math.abs(lmtd.lmtd_c - 40.0) < 1e-6);

    const dp = calcMultiAcidDewPoint(8.0, 10.0, 1.0, 0.0);
    assert.ok(dp.verhoff_banchero_c > 130 && dp.verhoff_banchero_c < 140);

    const rated = rateFinnedCoil({ tube_fluid: "saturated_steam", steam_gauge_mpa: 0.3 });
    assert.ok(rated.total_duty_kw > 50);

    const wt = computeBareCoreWeight({
      finned_length_mm: 1200,
      finned_height_mm: 800,
      rows: 4,
      tube_pitch_mm: 50,
      tube_od_mm: 21.3,
      tube_wall_mm: 2.0,
      tube_material: "304",
      fin_od_mm: 43,
      fin_pitch_mm: 3.2,
    });
    assert.ok(wt.bare_core_mass_kg > 80 && wt.assembly_mass_min_kg > 100);
  });

  it("exports valid AC1009 DXF, STL, and SCAD", () => {
    const gost = matchFlangeCaliper({ dn_mm: 100, standard: "GOST", pressure_class: "PN16" })[0];
    const dxf1 = generateFlangeDxf(gost);
    const dxf2 = generateCoilDxf({ finned_length_mm: 1200, finned_height_mm: 800, rows: 4 });
    assert.equal(validateR12Dxf(dxf1).valid, true);
    assert.equal(validateR12Dxf(dxf2).valid, true);
    const stl = generateCoilStl({ finned_length_mm: 1200, finned_height_mm: 800, rows: 4 });
    assert.ok(stl.startsWith("solid open_hx_coil"));
    assert.ok(stl.includes("endsolid open_hx_coil"));
    const scad = generateCoilScad({ finned_length_mm: 1200, finned_height_mm: 800, rows: 4 }, gost);
    assert.ok(scad.includes("module coil_assembly()"));
  });
});
