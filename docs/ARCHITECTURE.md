# OpenHX-Studio Architecture

OpenHX-Studio is designed around **five-surface capability parity** with **zero external runtime dependencies** across Python, Node/Browser ESM, CLI, local MCP, and GitHub Pages.

```text
+-------------------------------------------------------------------------+
|                    Unified R4 Compliance & Physics Spec                 |
|  5 Whitelist Alloys (Copper, 304, 316L, 20#, 09CrCuSb) | 6 Fin Bonds   |
|  Preheater <0.1 MPa & <100 kPa Guard | Non-Statutory Pressure Disclaimer|
+--------------------+-------------------------------+--------------------+
                     |                               |
       Python Stdlib v                 Browser / Node v ESM (<= 1e-6 Parity)
+-----------------------------------+   +-----------------------------------+
| src/open_hx/                      |   | web/js/                           |
|  - thermo.py (LMTD, Bell-Delaware,|   |  - hx_kernel.mjs                  |
|    Gnielinski/Colebrook, Gray-Webb|   |  - flange_data.mjs                |
|    TEMA FIV, ASME/GB, Sweep/Exp)  |   |  - cad_export.mjs                 |
|  - corrosion.py (Verhoff/Kiang)   |   |  - step_export.mjs                |
|  - flange.py + data/*.json        |   |  - workshop_pkg.mjs               |
|  - weight_audit.py                |   +-----------------+-----------------+
|  - cad_export.py (R12 DXF/STL/SVG)|                     |
|  - step_export.py (AP214 B-Rep)   |                     v
|  - workshop_pkg.py (Nest/WPS/CNC) |   +-----------------------------------+
+---------+----------------+--------+   | web/index.html + app.js + vendor/ |
          |                |            |  - Self-hosted Three.js (Zero CDN) |
          v                v            |  - 3 Seamless Personas (EN | 中文)  |
+------------------+ +----------------+ |  - Offline JSON/TXT RFQ Export    |
| open-hx CLI      | | open-hx mcp    | +-----------------------------------+
| (19 subcommands) | | JSON-RPC 2.0   |
+------------------+ +----------------+
```

---

## 1. Five-Surface Parity Matrix

| Capability | Python API (`open_hx`) | CLI (`open-hx`) | Local MCP (`open-hx mcp`) | Browser ESM (`web/js/`) | Web UI (`web/index.html`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Finned-Coil Coupled Solver (`Briggs-Young` / `Gray-Webb`) | `rate_finned_coil` | `rate` | `rate_finned_coil` | `rateFinnedCoil` | Procurement & R&D |
| Bell-Delaware Shell-Side (`Jc/Jl/Jb/Js/Jr`, `Rl/Rb/Rs`) | `calc_shellside_bell_delaware` | `shellside` | `calc_shellside_bell_delaware` | `calcShellsideBellDelaware` | R&D Persona |
| Gnielinski + Petukhov/Haaland/Colebrook Friction | `calc_tubeside_gnielinski` | via `rate` | `calc_tubeside_gnielinski` | `calcTubesideGnielinski` | R&D Persona |
| TEMA / Connors FIV + `2*L_bc` Window Span | `calc_tube_vibration_tema` | `vibration` | `calc_tube_vibration_tema` | `calcTubeVibrationTema` | R&D Persona |
| ASME Sec VIII Div.1 / GB/T 150 Thin-Wall Pre-Check | `calc_thin_wall_precheck` | `pressure-check` | `calc_thin_wall_precheck` | `calcThinWallPrecheck` | R&D Persona |
| Parameter Sweep, 2D Envelope & Experimental Parity | `sweep_parameter` / `analyze_operating_envelope` / `compare_experimental_data` | `sweep` | `sweep_parameter` | `sweepParameter` / `analyzeOperatingEnvelope` / `compareExperimentalData` | R&D Persona |
| Multi-Acid Dew Point (`H2SO4` + `HCl`) & Whitelist | `select_corrosion_material` | `dewpoint` | `select_corrosion_material` | `selectCorrosionMaterial` | Procurement |
| 5-Standard DN15–DN600 Flange Caliper & Collision | `match_flange_caliper` / `check_flange_collision` | `flange` / `collision` | `match_flange_caliper` / `check_flange_collision` | `matchFlangeCaliper` / `checkFlangeCollision` | Procurement |
| Bare-Core Mass & Quote Anti-Downgrade Audit | `compute_bare_core_weight` / `audit_competing_quotes` | `weight` / `audit-quotes` | `compute_bare_core_weight` | `computeBareCoreWeight` / `auditCompetingQuotes` | Procurement |
| Zero-Dependency ISO 10303-21 AP214 `.step` + Validator | `generate_coil_step` / `generate_flange_step` / `validate_step_ap214` | `export-step` | `generate_coil_step` / `generate_flange_step` | `generateCoilStep` / `generateFlangeStep` / `validateStepAp214` | Hero & Workshop |
| Strict AC1009 R12 `.dxf`, Watertight `.stl`, `.scad`, `.svg` | `cad_export.*` | `export-coil` / `export-flange` | — | `cad_export.mjs` | Hero & Workshop |
| 6m 1D Optimal Cutting-Stock Nesting | `optimize_cutting_stock_1d` | `nesting` | `optimize_cutting_stock_1d` | `optimizeCuttingStock1d` | Workshop |
| Welding Consumables & `ER309L` TIG/SAW WPS Card | `calc_welding_wps_card` | `wps` | `calc_welding_wps_card` | `calcWeldingWpsCard` | Workshop |
| NN+2-opt Fanuc CNC Drilling `.nc` G-Code | `generate_cnc_drilling_gcode` | `gcode` | `generate_cnc_drilling_gcode` | `generateCncDrillingGcode` | Workshop |
| Dual-Mode Pressure Test & Caliper GO/NO-GO Card | `generate_pressure_test_record` / `generate_caliper_gauge_card` | `pressure-test` / `caliper-card` | `generate_pressure_test_record` / `generate_caliper_gauge_card` | `generatePressureTestRecord` / `generateCaliperGaugeCard` | Workshop |

---

## 2. Cross-Language Verification & CI Pipeline

- `tests/test_cross_lang_parity.py`, `tests/test_r1_physics_benchmarks.py`, and `tests/test_r2_step_workshop.py` execute Python and Node ESM side-by-side in subprocesses, asserting `<= 1e-6` numerical parity, identical dictionary key sets, `-0.0` normalization, and byte-level CAD/STEP/G-Code equivalence.
- `tests/test_web_e2e.py` launches a local HTTP static server and drives real headless Chromium via Playwright across Desktop (`1440x900`) and Mobile (`390x844`), asserting:
  - 0 console errors, 0 uncaught page errors, 0 HTTP `>= 400` responses, and **0 external runtime network requests**;
  - 0 horizontal overflow and 0 overlapping interactive buttons across all 3 personas and `EN`/`中文` toggles;
  - Real browser-downloaded `.step`, `.nc`, and `.csv` files pass Python AP214 topology and G-Code parsers.
- `tests/test_repo_compliance.py` scans the entire repository to enforce zero brand leakage, zero internal pricing artifact leakage, zero disallowed alloy options in code/UI/docs, and zero broken links in `README.md`.
