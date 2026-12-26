# OpenHX-Studio

**Deterministic Heat-Exchanger Physics Engine (14/14 Literature Benchmarks, Max Err `0.02599%`), Real OCCT 8.0.1 B-Rep CAD (`BRepCheck_Analyzer: VALID`), 13-Alloy Global Library + Strict 5-Alloy Shop Mode, Workshop CAM Pack & Pure-Browser 3D Workbench**

[![CI](https://github.com/ltt2003m-hash/open-hx-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/ltt2003m-hash/open-hx-studio/actions/workflows/ci.yml)
[![Live Web Workbench](https://img.shields.io/badge/Web_Workbench-GitHub_Pages-0ea5e9)](https://ltt2003m-hash.github.io/open-hx-studio/)
[![OCCT B-Rep](https://img.shields.io/badge/OCCT_8.0.1-BRepCheck_VALID-10b981)](docs/WHITEPAPER_EN.md#6-real-occt-b-rep-verification-iso-10303-21-ap214--workshop-cam)
[![Benchmarks](https://img.shields.io/badge/Literature_Benchmarks-14%2F14_PASS-0ea5e9)](docs/CASE_STUDIES.md)
[![MCP Stdio](https://img.shields.io/badge/AI_Agent-Local_MCP_JSON--RPC_2.0-8b5cf6)](src/open_hx/mcp_server.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776ab.svg)](pyproject.toml)
[![Browser ESM](https://img.shields.io/badge/Browser_ESM-Parity_%E2%89%A4_1e--6-f59e0b.svg)](web/js/hx_kernel.mjs)

[English](README.md) · [简体中文](docs/i18n/README.zh-CN.md) · [Deutsch](docs/i18n/README.de.md) · [Español](docs/i18n/README.es.md) · [Русский](docs/i18n/README.ru.md) · [日本語](docs/i18n/README.ja.md)

[Physics Whitepaper (EN)](docs/WHITEPAPER_EN.md) · [工程白皮书 (中文)](docs/WHITEPAPER_ZH.md) · [Reproducible Case Studies](docs/CASE_STUDIES.md) · [System Architecture](docs/ARCHITECTURE.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="docs/assets/workbench_procurement.png" alt="OpenHX-Studio Zero-CDN 3D Heat Exchanger Workbench — 13-Alloy Library, Strict 5-Alloy Shop Mode & OCCT Verified Badges" width="880" />
  </a>
  <br />
  <sub>Pure-Browser Zero-CDN 3D WebGL Workbench (EN / 中文 · SI ↔ IP · 13-Alloy / 5-Alloy Shop Toggle) · <a href="https://ltt2003m-hash.github.io/open-hx-studio/">Launch Live Workbench</a> · <a href="web/assets/demo/open_hx_studio_demo.gif">Animated Overview GIF</a></sub>
</p>

---

## Why OpenHX-Studio?

Industrial heat-exchanger sizing and replacement projects frequently fail on three real-world traps:
1. **Unbounded LLM / Spreadsheet Hallucinations**: Missing Second-Law temperature-cross checks, constant-property air/water approximations, omitted wet-coil latent carryover (`> 2.6 m/s`), and out-of-range correlation extrapolation.
2. **International Flange Bolt-Circle Clashes**: Blindly ordering a `DN100` flange without noticing `GOST 33259-2015` (`OD 215 mm`), `EN 1092-1 / HG/T 20592` (`OD 220 mm`), `ANSI/ASME B16.5` (`PCD 190.5 mm`), and `JIS B2220 10K` (`PCD 175 mm`) collisions.
3. **CAD Kernel Lock-In & Shop-Floor Friction**: Needing heavyweight commercial CAD seats just to export a watertight `.step` solid verified by OpenCASCADE (`OCP`), optimize 6 m stock tube nesting, check `ER309L` dissimilar-metal welding consumables, or generate Fanuc `.nc` CNC drilling G-Code.

`open-hx-studio` solves all three with **zero mandatory runtime dependencies** across Python, Browser/Node ESM, CLI, and local stdio MCP (`<= 1e-6` numerical parity), while supporting an optional `[occt]` CI gate (`cadquery-ocp 8.0.1`) that mathematically proves B-Rep geometry validity.

---

## Real OpenCASCADE (OCCT 8.0.1) B-Rep & Boolean Section Verification

Every ISO 10303-21 AP214 `.step` solid emitted by `open-hx-studio` (pure Python & Browser ESM) is audited against real OpenCASCADE Technology (`STEPControl_Reader` → `BRepCheck_Analyzer` → `BRepGProp` → `BRepBndLib` → `BRepAdaptor_Surface` → `BRepAlgoAPI_Cut`):

<p align="center">
  <img src="docs/assets/occt_coil_flanged_solid.png" alt="Real OCCT 8.0.1 7-Solid Flanged Coil B-Rep Verification" width="430" />
  <img src="docs/assets/occt_flange_section_cut.png" alt="Real OCCT BRepAlgoAPI_Cut Half-Section Assembly comparing GOST 33259 OD 215 mm vs EN 1092-1 OD 220 mm" width="430" />
</p>
<p align="center">
  <img src="docs/assets/occt_brep_topology_audit.png" alt="Multi-Standard OCCT B-Rep Topology and Cylinder-Hole Audit Table" width="868" />
</p>

| Specimen / Audit Target | Solids (`TopAbs_SOLID`) | `BRepCheck_Analyzer` | OCCT Volume ($\text{mm}^3$) | Analytical Rel. Error | Detected Cylindrical Holes |
| :--- | :---: | :---: | ---: | ---: | :--- |
| `HG/T 20592-2009 DN65 PN16` (8-hole) | `1` | **`VALID`** | `387,471.47` | `4.51e-16` | `9` (`1` bore + `8` bolts) |
| `EN 1092-1 DN100 PN16` | `1` | **`VALID`** | `562,470.75` | `4.14e-16` | `9` (`1` bore + `8` bolts) |
| `ANSI/ASME B16.5 4" Cl.150` | `1` | **`VALID`** | `738,442.01` | `4.73e-16` | `9` (`1` bore + `8` bolts) |
| `JIS B2220 DN100 10K` | `1` | **`VALID`** | `441,249.25` | `3.96e-16` | `9` (`1` bore + `8` bolts) |
| `GOST 33259-2015 DN100 PN16` | `1` | **`VALID`** | `528,305.93` | `6.61e-16` | `9` (`1` bore + `8` bolts) |
| **All 160 DN15–DN600 Flanges Sweep** | `1` each | **`160/160 VALID`** | Exact | **`<= 1.383e-15`** | Exact bore + bolt counts |
| `Coil Bare Frame` (nozzle-less) | `5` | **`VALID`** | `283,127,484.14` | `2.11e-16` | `0` (box frame) |
| `Coil + 2x GOST DN100` | `7` | **`VALID`** | `284,184,096.00` | `4.19e-16` | **`18`** (`2` bores + `16` bolts) |
| `BRepAlgoAPI_Cut` Half-Section (`22.5°`) | `2` half-cuts | **`VALID`** | `264,152.96` / `281,235.37` | `50.00%` exact | Reveals `+5.0 mm` OD caliper step |

---

## Authoritative Physics Upgrades & 14/14 Literature Benchmarks

| Subsystem | Legacy / Textbook Shortcut | OpenHX-Studio v1.1.0 Authoritative Model | Measured Error vs. Reference |
| :--- | :--- | :--- | :--- |
| **Water / Steam Properties** | Constant-property fits | **IAPWS-IF97 Region 1** ($v, \rho, c_p, h, \mu, k$) & **Region 4** saturation | **`0.00000%`** (`BM-09` vs IF97 Table 5) |
| **Moist Air & Ethylene Glycol** | Fixed `cp=1006, Pr=0.71` | **ASHRAE Fundamentals (2021) Ch.1 & Ch.31 / Melinder (2010)** + **Hyland-Wexler (1983)** | **`0.01931%`** (`BM-10`), `0.00%` (`BM-14`) |
| **Plain Fin-and-Tube Air-Side** | Single empirical curve | **Wang et al. (2000)** Eqs. (10)–(18) + **Gray & Webb (1986)** + **Briggs-Young (1963)** | **`0.00031%`** (`BM-06`), `0.00%` (`BM-07`), `0.01454%` (`BM-08`) |
| **Multi-Row $\varepsilon$-NTU / LMTD** | Fixed empirical multipliers | **Shah & Sekulić (2003) Ch. 3** exact 1/2/3/4-row & **Bowman (1940)** $F$ | **`0.00000%`** (`BM-05`) |
| **Shell-Side Heat & $\Delta P$** | Single-method estimate | **Bell-Delaware / Taborek (1983)** ($J_c, J_l, J_b, J_s, J_r$) + **Kern (1950)** | **`0.00020%`** (`BM-04`), `0.00005%` (`BM-03`) |
| **Flow-Induced Vibration** | Fixed $\delta$ constant | **TEMA 10th Ed. + Connors (1970) + Pettigrew & Taylor (1991, 1994)** ($\delta_s + \delta_v + \delta_{sf}$) | **`0.00529%`** (`BM-12`) |
| **Conservation & Second Law** | Unchecked energy balance | Coupled **1st Law** ($\epsilon_{\text{1st}} \le 10^{-6}$), **2nd Law** ($\dot{S}_{\text{gen}} \ge 0$), mass & $\Delta P > 0$ | **`0.00000%`** (`BM-14`, 14/14 PASS, max **`0.02599%`**) |

Run all 14 literature benchmarks anytime via CLI (`open-hx benchmark`), Python (`run_literature_benchmarks()`), MCP (`run_literature_benchmarks`), or live in the Web UI (`Literature Benchmarks (14/14)`).

---

## 13-Alloy Global Industrial Library & One-Click `Strict 5-Alloy Shop Mode`

OpenHX-Studio decouples open-source international alloy data from shop-floor manufacturing constraints:
- **Default Open-Source Mode (`strict_5alloy_mode=False`)**: Exposes **13 international industrial materials** with authoritative standards, density $\rho$, $T_{\max}$, temperature-dependent $k(T), E(T), \alpha(T), S(T)$ curves, velocity limits, and corrosion boundaries (`Copper`, `304`, `316L`, `20#`, `09CrCuSb`, `Al1060`, `Al1100`, `Al3003`, `TA2`, `2205`, `Hastelloy C-276`, `Inconel 625`, `CuNi 90/10`).
- **One-Click `Strict 5-Alloy Shop Mode` (`--strict-5alloy` / `strict_5alloy_mode=True` / Web Topbar Toggle)**: Immediately filters and locks all calculations, STEP/CAM exports, and dropdowns to the 5 shop alloys (`Copper`, `304`, `316L`, `20#`, `09CrCuSb`), raising `STRICT_5ALLOY_SHOP_MODE_VIOLATION` if any non-5 alloy is requested.
- **6 Verified Fin-Bonding Processes**: `tension_wound` (`缠绕`), `plate_collar` (`套片`), `g_embedded` (`镶嵌`), `integral_rolled` (`整体轧制`), `hf_welded` (`高频焊`), `brazed` (`钎焊`).
- **Non-Statutory Pressure Vessel Pre-Check Disclaimer**: All ASME Sec VIII Div.1 / GB/T 150.3 calculations are **engineering pre-estimates only** (`ENGINEERING PRE-ESTIMATE ONLY — DOES NOT REPLACE STATUTORY PRESSURE VESSEL DESIGN STAMP`), excluding external-pressure/vacuum buckling, nozzle reinforcement, and fatigue. Preheaters enforce `< 0.1 MPa` and `< 100 kPa` hard gates.

---

## Three Seamless Workbench Personas

| 1. Procurement Quick-Start (Zero Technical Barrier) | 2. R&D Physics Sweep & Boundary Validation | 3. Workshop STEP B-Rep & CAM Pack |
| :---: | :---: | :---: |
| <img src="docs/assets/workbench_procurement.png" alt="Procurement Quick-Start Workbench" width="280" /> | <img src="docs/assets/workbench_rnd_sweep.png" alt="R&D Physics Sweep Workbench" width="280" /> | <img src="docs/assets/workbench_cnc_wps.png" alt="Workshop CAM & CNC Toolpath Workbench" width="280" /> |
| 13-Alloy Library + one-click `Strict 5-Alloy Shop Mode`, 5 scenario presets, 4 traffic-light verdicts, 5-std flange caliper lookup, bare-core mass anti-downgrade audit, and offline `.JSON`/`.TXT` spec export. | **Bell-Delaware**, **Kern**, **Gnielinski / Colebrook**, **Wang (2000) / Gray-Webb / Briggs-Young**, **TEMA / Pettigrew & Taylor FIV**, **ASME/GB** pre-check, 1D/2D sweeps & 14/14 live literature benchmarks. | Zero-dependency **ISO 10303-21 AP214 `.step`**, strict `AC1009` R12 `.dxf`, 2-manifold `.stl`, 6 m 1D cutting-stock nesting, `ER309L` WPS cards, NN+2-opt CNC `.nc` G-Code, pressure test & caliper gauge cards. |

- **Live Zero-CDN Web Workbench**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/)
- **Repository Telemetry Ledger**: [https://ltt2003m-hash.github.io/open-hx-studio/telemetry.html](https://ltt2003m-hash.github.io/open-hx-studio/telemetry.html)

---

## Quickstart by Role

### 1. Zero-Install Browser Mode (Procurement & Field Inspection)
Open [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/) (or serve `web/` over any local static HTTP server). Toggle **EN | 中文**, **SI | IP**, and **13-Alloy Library ↔ Strict 5-Alloy Shop Mode**, inspect the 4 traffic lights, run the **14-case Literature Benchmarks**, inspect **OCCT B-Rep & Section Cuts**, and download `.step`, `.dxf`, `.stl`, `.svg`, or an offline RFQ specification pack.

### 2. CLI & Python API (R&D Engineers & Shop CAM)

```bash
pip install open-hx-studio
# Or install with optional OCCT B-Rep verification kernel:
pip install "open-hx-studio[occt]"

# Run all 14 authoritative literature & standard benchmarks
open-hx benchmark --format md

# Inspect 13-alloy industrial library (or lock to Strict 5-Alloy Shop Mode)
open-hx materials --temp 150
open-hx materials --strict-5alloy

# Finned-coil rating (Wang 2000 / Briggs-Young / Gray-Webb) + conservation audit
open-hx rate --length 1500 --height 900 --rows 4 --tube-mat TA2 --fin-mat Al1100 --air-corr wang_2000
open-hx rate --length 1500 --height 900 --rows 4 --tube-mat 304 --fin-mat 304 --fin-bond hf_welded --strict-5alloy

# Bell-Delaware shell-side + TEMA/Pettigrew & Taylor FIV + ASME/GB pre-check
open-hx shellside --di 500 --tube-od 25 --tube-pitch 32 --baffle-spacing 250 --n-baffles 10 --mass-flow 18
open-hx vibration --tube-od 25 --tube-wall 2 --tube-pitch 32 --span 250 --velocity 0.572 --eval-baffle-window
open-hx pressure-check --standard GB_T_150 --material 09CrCuSb --pressure 0.05 --temp 180 --shell-id 1200 --shell-thk 6 --equipment-type preheater --dp-kpa 0.0757

# Zero-dependency AP214 STEP, ER309L WPS & NN+2-opt Fanuc CNC G-Code
open-hx export-step --target coil --out coil.step
open-hx export-step --target flange --dn 100 --standard GOST --out gost_dn100.step
open-hx wps --tube-mat 304 --shell-mat 20# --tube-od 25 --tube-count 152 --process TIG --format txt
open-hx gcode --dn 100 --standard GOST --plate-thk 20 --material 304 --format nc --out flange_drill.nc
```

### 3. Local Zero-Dependency MCP Server (`open-hx mcp`)

Expose all 19 deterministic thermal, benchmark, alloy library, vibration, thin-wall, flange, AP214 STEP, and workshop CAM tools over local stdio JSON-RPC 2.0:

```json
{
  "mcpServers": {
    "open-hx-studio": {
      "command": "open-hx",
      "args": ["mcp"]
    }
  }
}
```

### 4. Browser / Node.js ESM (`npm install open-hx-studio`)

```js
import { rateFinnedCoil, runLiteratureBenchmarks, loadMaterialsMatrix } from "open-hx-studio";

const bench = runLiteratureBenchmarks(); // 14/14 PASS, max_rel_err_pct <= 0.02599%
const alloys = loadMaterialsMatrix(false); // 13 industrial alloys
const res = rateFinnedCoil({ tube_material: "TA2", fin_material: "Al1100", air_correlation: "wang_2000" });
```

---

## Anti-Hallucination Benchmark (`ThermalEquip-Bench`)

Evaluated on the 500-item `ThermalEquip-Bench` suite:

| Solver / Model | Track A: Flange (150) | Track B: Thermal (150) | Track C: Regulatory (100) | Track D: Material (100) | Overall (500) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Unassisted LLM Baseline (Zero-Shot)** | `38.00%` | `41.33%` | `63.00%` | `70.00%` | **`50.40%`** |
| **OpenHX-Studio Deterministic Grounding** | `100.00%` | `100.00%` | `100.00%` | `100.00%` | **`100.00%`** |

---

## Verification & Test Suite

```bash
# Full Python test suite (with mandatory OCCT B-Rep gate)
OPEN_HX_REQUIRE_OCCT=1 python -m pytest -v

# Standalone Node.js ESM kernel test suite
node --test tests/kernel.test.mjs
```

---

## Gallery & Engineering Documentation

- [docs/WHITEPAPER_EN.md](docs/WHITEPAPER_EN.md) — Complete equations, IF97/ASHRAE/Wang/Pettigrew models, OCCT B-Rep audit & workshop algorithms (English)
- [docs/WHITEPAPER_ZH.md](docs/WHITEPAPER_ZH.md) — 完整公式推导、变温物性、OCCT 实测验证与车间算法白皮书（简体中文）
- [docs/CASE_STUDIES.md](docs/CASE_STUDIES.md) — Reproducible real-world engineering case studies & 14-case literature benchmark table
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Five-surface parity map, CI/OCCT/Pages architecture & verification pipeline
- [docs/GOOD_FIRST_ISSUES.md](docs/GOOD_FIRST_ISSUES.md) — Open engineering roadmap & starter contributor tasks

<p align="center">
  <img src="docs/assets/workbench_workshop_cam.png" alt="OpenHX-Studio Workshop STEP & 6m Nesting Workbench" width="430" />
  <img src="web/assets/anchors/01_workshop_aerial_base.webp" alt="Industrial Heat Exchanger Workshop Reference" width="430" />
</p>
