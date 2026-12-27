# OpenHX-Studio

**Deterministic Heat-Exchanger Physics Engine (17/17 Non-Self-Inverted Benchmarks, Max Err `1.709%`), Real OCCT 8.0.1 Multi-Solid AP214 STEP (`BRepCheck_Analyzer: VALID`, Zero Solid Interference), 5-Alloy SSOT Library, Apple Light/Dark Web Workbench & Native Windows Desktop Client (`OpenHX_Studio.exe`)**

[![CI](https://github.com/ltt2003m-hash/open-hx-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/ltt2003m-hash/open-hx-studio/actions/workflows/ci.yml)
[![Live Web Workbench](https://img.shields.io/badge/Web_Workbench-GitHub_Pages-0071e3)](https://ltt2003m-hash.github.io/open-hx-studio/)
[![OCCT B-Rep](https://img.shields.io/badge/OCCT_8.0.1-BRepCheck_VALID-10b981)](docs/WHITEPAPER_EN.md#6-real-occt-b-rep-verification-iso-10303-21-ap214--workshop-cam)
[![Benchmarks](https://img.shields.io/badge/Experimental_%26_Literature-17%2F17_PASS-0071e3)](docs/CASE_STUDIES.md)
[![Windows Desktop](https://img.shields.io/badge/Windows_Desktop-Edge_WebView2_EXE-0071e3)](src/open_hx/desktop_shell.py)
[![MCP Stdio](https://img.shields.io/badge/AI_Agent-Local_MCP_JSON--RPC_2.0-8b5cf6)](src/open_hx/mcp_server.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776ab.svg)](pyproject.toml)
[![Browser ESM](https://img.shields.io/badge/Browser_ESM-Parity_%E2%89%A4_1e--6-f59e0b.svg)](web/js/hx_kernel.mjs)

[English](README.md) · [简体中文](docs/i18n/README.zh-CN.md) · [Deutsch](docs/i18n/README.de.md) · [Español](docs/i18n/README.es.md) · [Русский](docs/i18n/README.ru.md) · [日本語](docs/i18n/README.ja.md)

[Physics Whitepaper (EN)](docs/WHITEPAPER_EN.md) · [工程白皮书 (中文)](docs/WHITEPAPER_ZH.md) · [Reproducible Case Studies](docs/CASE_STUDIES.md) · [System Architecture](docs/ARCHITECTURE.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="docs/assets/workbench_procurement.png" alt="OpenHX-Studio Apple Light Zero-CDN 3D Heat Exchanger Workbench — 5-Alloy SSOT Library, 17/17 Benchmarks & OCCT Verified Badges" width="880" />
  </a>
  <br />
  <sub>Pure-Browser Zero-CDN 3D Studio Workbench (Apple Light / OLED Dark · EN / 中文 · SI ↔ IP · 5-Alloy SSOT) & Native Windows Desktop Client (<code>open-hx desktop</code>) · <a href="https://ltt2003m-hash.github.io/open-hx-studio/">Launch Live Workbench</a> · <a href="web/assets/demo/open_hx_studio_demo.gif">Animated Overview GIF</a></sub>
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

## Authoritative Physics Upgrades & 17/17 Non-Self-Inverted Benchmarks

All 17 benchmarks (`BM-01..BM-17`) validate against independent published manuals, test rigs, and shop-floor specimens with zero self-inverted targets (plus interactive **Workshop & Test-Bench Calibrator** for 5-col / 11-col CSV upload, fouling resistance $R_f$ back-calculation, and `±3%` weighbridge acceptance):

| Subsystem | Legacy / Textbook Shortcut | OpenHX-Studio v1.1.0 Authoritative Model | Measured Error vs. Reference |
| :--- | :--- | :--- | :--- |
| **Water / Steam Properties** | Constant-property fits | **IAPWS-IF97 Region 1** ($v, \rho, c_p, h, \mu, k$) & **Region 4** saturation | **`0.00000%`** (`BM-09` vs IF97 Table 5) |
| **Moist Air & Ethylene Glycol** | Fixed `cp=1006, Pr=0.71` | **ASHRAE Fundamentals (2021) Ch.1 & Ch.31 / Melinder (2010)** + **Hyland-Wexler (1983)** | **`0.01931%`** (`BM-10`), `0.00%` (`BM-14`) |
| **Plain Fin-and-Tube Air-Side** | Single empirical curve | **Wang et al. (2000)** Eqs. (10)–(18) + **Gray & Webb (1986)** + **Briggs-Young (1963)** | **`0.00031%`** (`BM-06`), `0.00%` (`BM-07`), `0.01454%` (`BM-08`) |
| **Multi-Row $\varepsilon$-NTU / LMTD** | Fixed empirical multipliers | **Shah & Sekulić (2003) Ch. 3** exact 1/2/3/4-row & **Bowman (1940)** $F$ | **`0.00000%`** (`BM-05`) |
| **Shell-Side Heat & $\Delta P$** | Single-method estimate | **Bell-Delaware / Taborek (1983)** ($J_c, J_l, J_b, J_s, J_r$) + **Kern (1950)** | **`0.00020%`** (`BM-04`), `0.00005%` (`BM-03`) |
| **Flow-Induced Vibration** | Fixed $\delta$ constant | **TEMA 10th Ed. + Connors (1970) + Pettigrew & Taylor (1991, 1994)** ($\delta_s + \delta_v + \delta_{sf}$) | **`0.00529%`** (`BM-12`) |
| **Conservation & Second Law** | Unchecked energy balance | Coupled **1st Law** ($\epsilon_{\text{1st}} \le 10^{-6}$), **2nd Law** ($\dot{S}_{\text{gen}} \ge 0$), mass & $\Delta P > 0$ | **`0.00000%`** (`BM-14`, 14/14 PASS, max **`0.02599%`**) |

Run all 17 benchmarks anytime via CLI (`open-hx benchmark`), Python (`run_literature_benchmarks()`), MCP (`run_literature_benchmarks`), or live in the Web/Desktop UI (`Literature Benchmarks (17/17)`).

### Native Windows Desktop Client (No Black Console Window)

Launch the standalone native Edge WebView2 desktop window with native Save File dialogs and local SQLite project history:

```bash
pip install "open-hx-studio[desktop]"
open-hx desktop
# Build portable Windows GUI .exe (console=False):
python scripts/build_desktop_exe.py
```

---

## 5-Alloy SSOT Industrial Library & One-Click `Strict 5-Alloy Shop Mode`

OpenHX-Studio enforces a verified industrial alloy library with full temperature-dependent curves and explicit shop-floor gating:
- **Canonical 5-Alloy SSOT Whitelist (`Copper`, `304`, `316L`, `20#`, `09CrCuSb`)**: Full standards traceability (`ASTM B75`, `ASTM A249`, `GB/T 8163`, `ASME SA-106`, `GB/T 41999`), density $\rho$, $T_{\max}$, temperature-interpolated $k(T), E(T), \alpha(T), S(T)$ curves, velocity erosion bounds, and multi-acid corrosion envelopes (`src/open_hx/data/materials_industrial.json`, `web/js/materials_data.mjs`).
- **One-Click `Strict 5-Alloy Shop Mode` (`--strict-5alloy` / `strict_5alloy_mode=True` / Web Topbar Toggle)**: Locks dropdowns, solvers, and STEP/CAM exports to the 5 shop alloys and raises `STRICT_5ALLOY_SHOP_MODE_VIOLATION` if any non-whitelist material is requested.
- **6 Verified Fin-Bonding Processes**: `tension_wound` (`缠绕`), `plate_collar` (`套片`), `g_embedded` (`镶嵌`), `integral_rolled` (`整体轧制`), `hf_welded` (`高频焊`), `brazed` (`钎焊`).
- **Non-Statutory Pressure Vessel Pre-Check Disclaimer**: All ASME Sec VIII Div.1 / GB/T 150.3 calculations are **engineering pre-estimates only** (`ENGINEERING PRE-ESTIMATE ONLY — DOES NOT REPLACE STATUTORY PRESSURE VESSEL DESIGN STAMP`), excluding external-pressure/vacuum buckling, nozzle reinforcement, and fatigue. Preheaters enforce `< 0.1 MPa` and `< 100 kPa` hard gates.

---

## Three Seamless Workbench Personas & Official Manufacturing Handoff

| 1. Procurement Quick-Start (Zero Technical Barrier) | 2. R&D Physics Sweep & Boundary Validation | 3. Workshop STEP B-Rep & CAM Pack |
| :---: | :---: | :---: |
| <img src="docs/assets/workbench_procurement.png" alt="Procurement Quick-Start Workbench" width="280" /> | <img src="docs/assets/workbench_rnd_sweep.png" alt="R&D Physics Sweep Workbench" width="280" /> | <img src="docs/assets/workbench_cnc_wps.png" alt="Workshop CAM & CNC Toolpath Workbench" width="280" /> |
| 5-Alloy SSOT + one-click `Strict 5-Alloy Shop Mode`, 5 scenario presets, 4 traffic-light verdicts, 5-std flange caliper lookup, bare-core mass anti-downgrade audit, Web3Forms / MAZELU Heat Exchange RFQ handoff & offline `.JSON`/`.TXT` export. | **Bell-Delaware**, **Kern**, **Gnielinski / Colebrook**, **Wang (2000) / Gray-Webb / Briggs-Young**, **TEMA / Pettigrew & Taylor FIV**, **ASME/GB** pre-check, 1D/2D sweeps & 17/17 live literature benchmarks. | Zero-dependency **ISO 10303-21 AP214 `.step`**, strict `AC1009` R12 `.dxf`, 2-manifold `.stl`, 6 m 1D cutting-stock nesting, `ER309L` WPS cards, NN+2-opt CNC `.nc` G-Code, pressure test & caliper gauge cards. |

- **Live Zero-CDN Web Workbench**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/)
- **Repository Telemetry Ledger**: [https://ltt2003m-hash.github.io/open-hx-studio/telemetry.html](https://ltt2003m-hash.github.io/open-hx-studio/telemetry.html)
- **Official Manufacturing Partner (`MAZELU Heat Exchange` · Kunshan Mazelu Machinery Technology Co., Ltd., Unified Domestic & Export)**: [https://www.wxjnhr.com/](https://www.wxjnhr.com/) · [No-Drawing Replacement Coils](https://www.wxjnhr.com/en/custom-coil-replacement.html?utm_source=open-hx-studio&ref_tool=open-hx-studio) · [A4 Survey Sheet PDF (v1.1)](https://www.wxjnhr.com/downloads/mazelu-coil-measurement-sheet-a4-en.pdf?rev=1.1) · [Quick RFQ Builder Payload Handoff](https://www.wxjnhr.com/geo/quick-rfq-builder.html?utm_source=open-hx-studio&ref_tool=open-hx-studio) · `sales@wxjnhr.com`

---

## Quickstart by Role

### 1. Zero-Install Browser Mode (Procurement & Field Inspection)
Open [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/) (or serve `web/` over any local static HTTP server). Toggle **EN | 中文**, **SI | IP**, and **5-Alloy SSOT ↔ Strict 5-Alloy Shop Mode**, inspect the 4 traffic lights, run the **17-case Literature Benchmarks**, inspect **OCCT B-Rep & Section Cuts**, browse **7 Blender 4.5.3 Cycles OPTIX 1920x1080 cutaway WebP plates**, and download `.step`, `.dxf`, `.stl`, `.svg`, or handoff directly to the MAZELU Heat Exchange RFQ Builder.

### 2. CLI & Python API (R&D Engineers & Shop CAM)

```bash
pip install "git+https://github.com/ltt2003m-hash/open-hx-studio.git"
# Or install locally with optional OCCT B-Rep verification kernel:
pip install -e ".[dev,occt]"

# Run all 14 authoritative literature & standard benchmarks
open-hx benchmark --format md

# Inspect 5-alloy SSOT library with temperature-dependent k(T), E(T), alpha(T), S(T)
open-hx materials --temp 150
open-hx materials --strict-5alloy

# Finned-coil rating (Wang 2000 / Briggs-Young / Gray-Webb) + conservation audit
open-hx rate --length 1500 --height 900 --rows 4 --tube-mat 304 --fin-mat Copper --air-corr wang_2000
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

### 4. Browser / Node.js ESM (`web/js/hx_kernel.mjs`)

```js
import { rateFinnedCoil, runLiteratureBenchmarks, loadMaterialsMatrix } from "open-hx-studio";

const bench = runLiteratureBenchmarks(); // 14/14 PASS, max_rel_err_pct <= 0.02599%
const alloys = loadMaterialsMatrix(false); // 5-alloy SSOT library
const res = rateFinnedCoil({ tube_material: "304", fin_material: "Copper", air_correlation: "wang_2000" });
```

---

## Anti-Hallucination Benchmark (`ThermalEquip-Bench`) & Colab A100 Verification

Measured on the immutable **500-item `ThermalEquip-Bench`** (`NVIDIA A100-SXM4-40GB` + live API verification; receipt: [colab_execution_receipt.json](web/assets/data/colab_execution_receipt.json), full scores: [leaderboard.json](web/assets/data/leaderboard.json)):

| Solver / Model | Flange (150) | Thermal (150) | Regulatory (100) | Material (100) | Overall (500) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **`open-hx + thermal-engineering-mcp` (Deterministic Solver)** | `92.00%` | **`100.00%`** | `88.00%` | `88.00%` | **`92.80%` (`464/500`)** |
| `deepseek-chat` (500-item live API, zero-shot) | `37.33%` | `42.00%` | `60.00%` | `71.00%` | `50.00%` (`250/500`) |
| `deepseek-ai/DeepSeek-R1-Distill-Qwen-7B` | `28.00%` | `26.00%` | `46.00%` | `47.00%` | `34.80%` (`174/500`) |
| `Qwen/Qwen2.5-14B-Instruct` | `26.67%` | `6.67%` | `46.00%` | `70.00%` | `33.20%` (`166/500`) |
| `Qwen/Qwen2.5-Coder-7B-Instruct` | `40.00%` | `6.00%` | `33.00%` | `56.00%` | `31.80%` (`159/500`) |
| `Qwen/Qwen2.5-7B-Instruct` | `30.00%` | `6.00%` | `43.00%` | `47.00%` | `28.80%` (`144/500`) |

- **Colab A100 CAD & Thermophysical Generation**: `124` watertight `.step`, `124` `AC1009` R12 `.dxf`, and `124` `.stl` assemblies (`build123d 0.15.0` + `ezdxf 1.4.5`, [cad_catalog.json](web/assets/data/cad_catalog.json)) plus **`100,000`-row `CoolProp 8.1.0`** dataset ([coolprop_100k_summary.json](web/assets/data/coolprop_100k_summary.json)).
- **Non-Video Engineering Cutaway Plates**: 7 `1920x1080` WebP plates (`48 KB–241 KB`, [flow_plates_manifest.json](web/assets/flow_plates/flow_plates_manifest.json)), locally rendered at `3840x2160` with **Blender 4.5.3 LTS Cycles OPTIX** (honest local fallback while Google Flow account region awaits eligible login).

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
