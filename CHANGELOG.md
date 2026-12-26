# Changelog

All notable changes to **OpenHX-Studio** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - 2026-12-26

### Added
- **Real OpenCASCADE (OCCT 8.0.1) B-Rep Verification & Render Pipeline (`open_hx.occt_verify`)**:
  - Added `verify_step_with_occt`, `verify_stl_with_occt`, and `verify_dxf_geometry` using `cadquery-ocp` (`OCP` lazy-imported only on demand so core runtime remains zero-dependency).
  - Verified `BRepCheck_Analyzer(shape, True).IsValid() == True`, exact `TopAbs_SOLID` counts, zero free shells/faces, `BRepGProp` analytical volume/area conservation (`rel_err <= 1.383e-15` across all 160 DN15–DN600 5-standard flanges), `BRepBndLib` tight bounding boxes, and `BRepAdaptor_Surface` cylinder-hole recognition.
  - Added real OCCT solid and `BRepAlgoAPI_Cut` half-section comparison renders (`docs/assets/occt_*.png`, `web/assets/renders_occt/`) and verification summary (`web/assets/data/occt_verification_summary.json`).
- **Authoritative Thermophysical & Literature Benchmark Suite (`open_hx.fluid_props`, `open_hx.benchmarks`)**:
  - Implemented IAPWS-IF97 Region 1 compressed water (`v, rho, cp, h, mu, k`) and Region 4 saturation (`psat, tsat, hfg`), ASHRAE Fundamentals (2021) Ch. 1 moist/dry air polynomials & Hyland-Wexler (1983) saturation pressure, and Ch. 31 / Melinder (2010) ethylene-glycol-water (`0–60 wt%`) with freezing-point guardrails.
  - Added Wang et al. (2000) plain fin-and-tube air-side correlation (`calc_airside_wang_2000`), Kern (1950) shell-side rating (`calc_shellside_kern`), Shah & Sekulić (2003) exact multi-row cross-counterflow analytical `ε-NTU`/`LMTD` formulas, Pettigrew & Taylor (1991, 1994) FIV damping decomposition, and multi-acid dew-point cross-validation (`h2so4_consensus_c`, `h2so4_spread_c`, `ACID_DP_MODEL_SPREAD_HIGH`).
  - Added automatic `conservation_audit` (1st Law energy balance, 2nd Law entropy generation, dry-air/condensate mass balance, positive pressure drop) and structured `validity_warnings` domain checks.
  - Added 14 reproducible literature benchmarks (`BM-01`..`BM-14`, 14/14 PASS, max relative error `0.02599%`) exposed across Python (`run_literature_benchmarks`), CLI (`open-hx benchmark`), MCP (`run_literature_benchmarks`), Browser ESM (`runLiteratureBenchmarks`), and the Web Workbench.
- **5-Alloy SSOT Industrial Library & `Strict 5-Alloy Shop Mode` (`open_hx.materials`)**:
  - Enforced the canonical 5-alloy SSOT industrial library (`Copper`, `304`, `316L`, `20#`, `09CrCuSb`) with temperature-dependent `k(T)`, `E(T)`, `alpha(T)`, `S(T)` curves and corrosion boundaries (`src/open_hx/data/materials_industrial.json`, `web/js/materials_data.mjs`).
  - Added one-click `Strict 5-Alloy Shop Mode` (`strict_5alloy_mode=True` / `--strict-5alloy` / MCP schema / Web topbar toggle) raising `STRICT_5ALLOY_SHOP_MODE_VIOLATION` on any non-whitelist material while preserving backward compatibility for `load_materials_matrix()` and `materials_5std.json`.
- **Distribution, Packaging & CI/Release Gates**:
  - Added npm ESM package manifest (`package.json` exporting `.`, `./cad`, `./step`, `./workshop`, `./flanges`, `./materials`), `MANIFEST.in` (pruning `web/assets` and `docs/assets` for lightweight source distributions), `CHANGELOG.md`, and `.github/workflows/release.yml` for `r*` GitHub Releases (with PyPI frozen).
  - Added `occt-brep-gate` job in `.github/workflows/ci.yml` with `OPEN_HX_REQUIRE_OCCT=1` alongside the Python `3.10` / `3.12` + Node `22` + Playwright Chromium parity matrix.
  - Upgraded the Zero-CDN Web Workbench (`web/index.html`, `web/app.js`, `web/styles.css`, `web/telemetry.html`) with live 14-benchmark comparison, OCCT verification badges/renders, 7 Blender 4.5.3 Cycles cutaway WebP plates, live 6-model `ThermalEquip-Bench` leaderboard (`92.80%`), and the Strict 5-Alloy Shop Mode toggle.

### Fixed
- Fixed flanged coil nozzle bolt-hole center offset in `src/open_hx/step_export.py` and `web/js/step_export.mjs` (`generate_coil_step` / `generateCoilStep`), ensuring `Nozzle_Flange_In` and `Nozzle_Flange_Out` bolt holes remain coaxial with their flange disks (`7` `TopAbs_SOLID` bodies, `18` detected cylindrical holes, `BRepCheck_Analyzer: VALID`).
- Replaced ungrounded fixed multi-row crossflow multipliers with exact Shah & Sekulić (2003) / Bowman-Mueller-Nagle analytical formulas and variable-temperature IAPWS-IF97 / ASHRAE fluid properties.

## [1.0.0] - 2026-12-25

### Added
- Initial public release of **OpenHX-Studio** with zero mandatory runtime dependencies (`dependencies = []`) and Python ↔ Browser/Node ESM parity (`<= 1e-6`).
- Core thermo-hydraulic solvers (`thermo.py`), multi-acid dew point matrix (`corrosion.py`), 160-record DN15–DN600 5-standard flange caliper & collision engine (`flange.py`), bare-core mass auditor (`weight_audit.py`), and `open-hx` CLI + stdio JSON-RPC 2.0 `open-hx-mcp` server (17 initial tools).
- Zero-dependency ISO 10303-21 AP214 `.step` B-Rep generator (`step_export.py`), `AC1009` R12 `.dxf`, 2-manifold `.stl`, `.scad`, `.svg` exporters (`cad_export.py`), and workshop CAM suite (`workshop_pkg.py`: 6 m 1D BFD+B&B nesting, `ER309L` WPS cards, NN+2-opt Fanuc `.nc` G-Code, pressure-test records, caliper gauge cards).
- Pure-browser Zero-CDN 3D WebGL Workbench (`web/`) with GitHub Pages deployment (`.github/workflows/pages.yml`).
