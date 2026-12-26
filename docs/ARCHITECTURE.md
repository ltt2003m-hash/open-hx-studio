# OpenHX-Studio Architecture (v1.1.0)

OpenHX-Studio is engineered around **five-surface capability parity** with **zero mandatory runtime dependencies** across Python, Browser/Node ESM (`npm: open-hx-studio`), CLI (`open-hx`), local stdio MCP (`open-hx mcp`), and GitHub Pages, paired with an optional real **OpenCASCADE (`cadquery-ocp 8.0.1`)** B-Rep verification gate in CI.

```text
+---------------------------------------------------------------------------------+
|            Unified v1.1.0 Physics, Materials & B-Rep Specification              |
|  13-Alloy Global Library (T-dependent k,E,alpha,S) + Strict 5-Alloy Shop Mode   |
|  IAPWS-IF97 R1/R4 + ASHRAE Ch.1/31 + Wang(2000) + Kern + Pettigrew & Taylor     |
|  Preheater <0.1 MPa & <100 kPa Guard | Non-Statutory Pressure Estimate Notice   |
+-----------------------+-----------------------------------+---------------------+
                        |                                   |
          Python Stdlib v                 Browser / Node ESM v (<= 1e-6 Parity)
+---------------------------------------+   +-------------------------------------+
| src/open_hx/                          |   | web/js/                             |
|  - fluid_props.py (IF97, ASHRAE, MEG) |   |  - hx_kernel.mjs (incl. 14 bench)   |
|  - materials.py + materials_industrial|   |  - materials_data.mjs (13 alloys)   |
|  - benchmarks.py (14/14 BM-01..BM-14) |   |  - flange_data.mjs (160 records)    |
|  - thermo.py (Wang/GW/BY/BD/Kern/FIV) |   |  - cad_export.mjs (R12 DXF/STL/SVG) |
|  - corrosion.py (Verhoff/Okkes/ZN/K)  |   |  - step_export.mjs (AP214 B-Rep)    |
|  - flange.py + weight_audit.py        |   |  - workshop_pkg.mjs (Nest/WPS/CNC)  |
|  - step_export.py + occt_verify.py*   |   +------------------+------------------+
|  - cad_export.py + workshop_pkg.py    |                      |
+-----------+---------------+-----------+                      v
            |               |               +-------------------------------------+
            v               v               | web/index.html + app.js + vendor/   |
+-------------------+ +-----------------+   |  - Self-hosted Three.js (Zero CDN)  |
| open-hx CLI       | | open-hx mcp     |   |  - 13-Alloy / Strict 5-Alloy Switch |
| (20+ subcommands) | | 19 JSON-RPC 2.0 |   |  - 14/14 Live Literature Benchmarks |
+-------------------+ +-----------------+   |  - OCCT B-Rep Summary & Section PNGs|
                                            +-------------------------------------+
* occt_verify.py is optional at runtime ([occt] extra) and mandatory in CI occt-brep-gate.
```

---

## 1. Five-Surface Parity Matrix

| Capability | Python API (`open_hx`) | CLI (`open-hx`) | Local MCP (`open-hx mcp`) | Browser ESM (`web/js/`) | Web UI (`web/index.html`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Variable Fluid & Air Props (`IF97 R1/R4`, `ASHRAE`, `MEG`) | `fluid_props.*` | via `rate`/`benchmark` | via `rate_finned_coil` | `hx_kernel.mjs` | Module 01 & Benchmarks |
| Finned-Coil Coupled Solver (`Wang 2000`, `Gray-Webb`, `Briggs-Young`) | `rate_finned_coil` | `rate` | `rate_finned_coil` | `rateFinnedCoil` | Procurement & R&D |
| 14-Case Literature & Standard Benchmarks (`BM-01`..`BM-14`) | `run_literature_benchmarks` | `benchmark` | `run_literature_benchmarks` | `runLiteratureBenchmarks` | R&D & Showcase Tab |
| 13-Alloy Library + `Strict 5-Alloy Shop Mode` Gate | `load_materials_matrix` / `get_material_props_at_temp` | `materials` / `--strict-5alloy` | `list_industrial_materials` | `materials_data.mjs` | Topbar Toggle & Matrix |
| Bell-Delaware & Kern Shell-Side Solvers | `calc_shellside_bell_delaware` / `calc_shellside_kern` | `shellside` | `calc_shellside_bell_delaware` | `calcShellsideBellDelaware` / `calcShellsideKern` | R&D Persona |
| Gnielinski + Petukhov / Haaland / Colebrook Friction | `calc_tubeside_gnielinski` | via `rate` | `calc_tubeside_gnielinski` | `calcTubesideGnielinski` | Procurement & R&D |
| TEMA / Connors / Pettigrew & Taylor FIV + $2 L_{bc}$ Span | `calc_tube_vibration_tema` | `vibration` | `calc_tube_vibration_tema` | `calcTubeVibrationTema` | R&D Persona |
| ASME Sec VIII Div.1 / GB/T 150.3 Thin-Wall Pre-Check | `calc_thin_wall_precheck` | `pressure-check` | `calc_thin_wall_precheck` | `calcThinWallPrecheck` | R&D Persona |
| Parameter Sweep, 2D Envelope & Experimental Parity | `sweep_parameter` / `analyze_operating_envelope` / `compare_experimental_data` | `sweep` | `sweep_parameter` | `sweepParameter` / `analyzeOperatingEnvelope` / `compareExperimentalData` | R&D Persona |
| Multi-Acid Dew Point (`H2SO4` Consensus + `HCl`) | `calc_multi_acid_dew_point` / `select_corrosion_material` | `dewpoint` | `select_corrosion_material` | `calcMultiAcidDewPoint` / `selectCorrosionMaterial` | Module 02 |
| 5-Standard DN15–DN600 Flange Caliper & Collision | `match_flange_caliper` / `check_flange_collision` | `flange` / `collision` | `match_flange_caliper` / `check_flange_collision` | `matchFlangeCaliper` / `checkFlangeCollision` | Module 03 |
| Bare-Core Mass & Quote Anti-Downgrade Audit | `compute_bare_core_weight` / `audit_competing_quotes` | `weight` / `audit-quotes` | `compute_bare_core_weight` | `computeBareCoreWeight` / `auditCompetingQuotes` | Module 04 |
| AP214 `.step` + Built-in Validator + Real `OCP` Verifier | `step_export.*` / `occt_verify.*` | `export-step` | `generate_coil_step` / `generate_flange_step` | `step_export.mjs` | Hero, Workshop & OCCT Tab |
| Strict AC1009 R12 `.dxf`, Watertight `.stl`, `.scad`, `.svg` | `cad_export.*` | `export-coil` / `export-flange` | — | `cad_export.mjs` | Hero & Workshop |
| Workshop CAM (`6m Nesting`, `ER309L WPS`, `CNC .nc`, `Hydro`, `Caliper`) | `workshop_pkg.*` | `nesting`/`wps`/`gcode`/`pressure-test`/`caliper-card` | 5 MCP tools | `workshop_pkg.mjs` | Workshop Persona |

---

## 2. Cross-Language Verification, OCCT Gate & CI Pipeline

- **Cross-Language Parity (`<= 1e-6`)**: `tests/test_cross_lang_parity.py`, `tests/test_r1_physics_benchmarks.py`, `tests/test_r2_literature_benchmarks.py`, and `tests/test_r2_step_workshop.py` execute Python and Node ESM side-by-side, verifying numerical parity across all 13 materials, 14 literature benchmarks, conservation audits, and byte-level STEP/DXF/STL/G-Code equivalence.
- **Mandatory Real OCCT B-Rep CI Gate (`occt-brep-gate`)**: Installs `cadquery-ocp>=8.0.1.1.0` with `OPEN_HX_REQUIRE_OCCT=1` and runs `tests/test_occt_brep.py`, asserting `BRepCheck_Analyzer.IsValid() == True`, exact `TopAbs_SOLID` counts, analytical volume/surface/bbox accuracy (`<= 1e-4`, measured `<= 1.383e-15` on flanges), cylinder-hole detection, and STL/DXF cross-verification.
- **Playwright Chromium E2E (`tests/test_web_e2e.py`)**: Serves `web/` locally and runs real headless Chromium on Desktop (`1440×900`) and Mobile (`390×844`), verifying 13-material selection, `Strict 5-Alloy Shop Mode` toggle and blocking, live 14/14 Literature Benchmarks & CSV/JSON exports, OCCT summary & image rendering, STEP/DXF/STL/NC downloads, 0 console/page/HTTP errors, 0 external network requests (Zero-CDN), 0 horizontal overflow, and 0 overlapping controls.
- **Compliance & Link Integrity (`tests/test_repo_compliance.py`)**: Scans the repository for zero factory-brand leaks, zero internal pricing artifacts, valid `Strict 5-Alloy Shop Mode` enforcement, Zero-CDN guarantees, and 100% valid relative Markdown links across `README.md` and `docs/**/*.md`.
