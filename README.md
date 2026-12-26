# OpenHX-Studio

**Deterministic Heat-Exchanger Physics Engine, Bell-Delaware & TEMA FIV Solver, Zero-Dependency ISO 10303-21 AP214 STEP B-Rep CAD, Workshop CAM Pack & Pure-Browser 3D Workbench**

[![CI](https://github.com/ltt2003m-hash/open-hx-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/ltt2003m-hash/open-hx-studio/actions/workflows/ci.yml)
[![Live Web Workbench](https://img.shields.io/badge/Web_Workbench-GitHub_Pages-0ea5e9)](https://ltt2003m-hash.github.io/open-hx-studio/)
[![STEP AP214](https://img.shields.io/badge/CAD_B--Rep-ISO_10303--21_AP214-10b981)](docs/WHITEPAPER_EN.md#6-zero-dependency-iso-10303-21-ap214-b-rep-step--workshop-cam)
[![MCP Stdio](https://img.shields.io/badge/AI_Agent-Local_MCP_JSON--RPC_2.0-8b5cf6)](src/open_hx/mcp_server.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776ab.svg)](pyproject.toml)
[![Browser ESM](https://img.shields.io/badge/Browser_ESM-Parity_%E2%89%A4_1e--6-f59e0b.svg)](web/js/hx_kernel.mjs)

[English](README.md) · [简体中文](docs/i18n/README.zh-CN.md) · [Deutsch](docs/i18n/README.de.md) · [Español](docs/i18n/README.es.md) · [Русский](docs/i18n/README.ru.md) · [日本語](docs/i18n/README.ja.md)

[Physics Whitepaper (EN)](docs/WHITEPAPER_EN.md) · [工程白皮书 (中文)](docs/WHITEPAPER_ZH.md) · [5 Reproducible Case Studies](docs/CASE_STUDIES.md) · [System Architecture](docs/ARCHITECTURE.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="docs/assets/workbench_procurement.png" alt="OpenHX-Studio Zero-CDN 3D Heat Exchanger Workbench — Procurement Quick-Start & Live WebGL Stage" width="880" />
  </a>
  <br />
  <sub>Pure-Browser Zero-CDN 3D WebGL Workbench (EN / 中文 · SI ↔ IP) · <a href="https://ltt2003m-hash.github.io/open-hx-studio/">Launch Live Workbench</a> · <a href="web/assets/demo/open_hx_studio_demo.gif">Animated Overview GIF</a></sub>
</p>

---

## Why OpenHX-Studio?

Industrial heat-exchanger sizing and replacement projects frequently fail on three real-world traps:
1. **Unbounded LLM / Spreadsheet Hallucinations**: Missing Second-Law temperature-cross checks, omitted wet-coil latent carryover (`> 2.6 m/s`), and out-of-range correlation extrapolation.
2. **International Flange Bolt-Circle Clashes**: Blindly ordering a `DN100` flange without noticing `GOST 33259-2015` (`OD 215 mm`), `EN 1092-1 / HG/T 20592` (`OD 220 mm`), `ANSI/ASME B16.5` (`PCD 190.5 mm`), and `JIS B2220 10K` (`PCD 175 mm`) collisions.
3. **CAD Kernel Lock-In & Shop-Floor Friction**: Needing heavyweight commercial CAD seats just to export a watertight `.step` solid, optimize 6 m stock tube nesting, check `ER309L` dissimilar-metal welding consumables, or generate Fanuc `.nc` CNC drilling G-Code.

`open-hx-studio` solves all three with **zero external runtime dependencies** across Python, Browser/Node ESM, CLI, and local stdio MCP (`<= 1e-6` numerical parity).

---

## Three Seamless Workbench Personas

| 1. Procurement Quick-Start (Zero Technical Barrier) | 2. R&D Physics Sweep & Boundary Validation | 3. Workshop STEP B-Rep & CAM Pack |
| :---: | :---: | :---: |
| <img src="docs/assets/workbench_procurement.png" alt="Procurement Quick-Start Workbench" width="280" /> | <img src="docs/assets/workbench_rnd_sweep.png" alt="R&D Physics Sweep Workbench" width="280" /> | <img src="docs/assets/workbench_cnc_wps.png" alt="Workshop CAM & CNC Toolpath Workbench" width="280" /> |
| 5 one-click scenario presets, 4 traffic-light verdicts, 5-standard flange caliper lookup, bare-core mass anti-downgrade audit, and offline `.JSON`/`.TXT` spec export. | **Bell-Delaware** shell-side, **Gnielinski / Haaland / Colebrook** tube-side, **Gray-Webb**, **TEMA / Connors FIV** (incl. $2 L_{bc}$ window span), **ASME/GB** pre-check, 1D/2D sweeps & experimental CSV parity. | Zero-dependency **ISO 10303-21 AP214 `.step`**, strict `AC1009` R12 `.dxf`, 2-manifold `.stl`, 6 m 1D cutting-stock nesting, `ER309L` WPS cards, NN+2-opt CNC `.nc` G-Code, pressure test & caliper gauge cards. |

- **Live Zero-CDN Web Workbench**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/)
- **Repository Telemetry Ledger**: [https://ltt2003m-hash.github.io/open-hx-studio/telemetry.html](https://ltt2003m-hash.github.io/open-hx-studio/telemetry.html)

---

## Quickstart by Role

### 1. Zero-Install Browser Mode (Procurement & Field Inspection)
Open [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/) (or open `web/index.html` over any local static HTTP server). Switch between **EN | 中文** and **SI | IP**, click a preset, inspect the 4 traffic lights, and download `.step`, `.dxf`, `.stl`, `.svg`, or an offline RFQ specification pack.

### 2. CLI & Python API (R&D Engineers & Shop CAM)

```bash
pip install git+https://github.com/ltt2003m-hash/open-hx-studio.git

# Finned-coil rating (Briggs-Young or Gray-Webb) + 6m bare-core weight
open-hx rate --length 1500 --height 900 --rows 4 --tube-mat 304 --fin-mat 304 --fin-bond hf_welded --steam-gauge 0.40
open-hx weight --length 1500 --height 900 --rows 4 --tube-mat 304 --fin-mat 304

# Bell-Delaware shell-side + TEMA/Connors FIV (including 2*L_bc baffle window span)
open-hx shellside --di 500 --tube-od 25 --tube-pitch 32 --baffle-spacing 250 --n-baffles 10 --mass-flow 18
open-hx vibration --tube-od 25 --tube-wall 2 --tube-pitch 32 --span 250 --velocity 0.572 --eval-baffle-window

# ASME Sec VIII Div.1 / GB/T 150 thin-wall pre-check & multi-acid dew point
open-hx dewpoint --h2o 11.0 --so3 20.0 --wall-temp 118.0 --hcl 5.0
open-hx pressure-check --standard GB_T_150 --material 09CrCuSb --pressure 0.05 --temp 180 --shell-id 1200 --shell-thk 6 --equipment-type preheater --dp-kpa 0.0757

# Zero-dependency AP214 STEP, 6m nesting, ER309L WPS & NN+2-opt Fanuc CNC G-Code
open-hx export-step --target coil --out coil.step
open-hx export-step --target flange --dn 100 --standard GOST --out gost_dn100.step
open-hx wps --tube-mat 304 --shell-mat 20# --tube-od 25 --tube-count 152 --process TIG --format txt
open-hx gcode --dn 100 --standard GOST --plate-thk 20 --material 304 --format nc --out flange_drill.nc
```

### 3. Local Zero-Dependency MCP Server (`open-hx mcp`)

Expose all 17 deterministic thermal, vibration, thin-wall, flange, AP214 STEP, and workshop CAM tools over local stdio JSON-RPC 2.0 (supporting both `Content-Length` framing and JSONL):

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

Or run directly from source without installation: `PYTHONPATH=src python -m open_hx mcp`.

---

## Five-Surface Parity & Core Capabilities

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the complete API map across Python, CLI, Local MCP, Browser ESM, and Web UI.

| Domain | Peer-Reviewed / Standard Basis | Built-In Engineering Guardrails |
| :--- | :--- | :--- |
| **Finned-Coil Thermo-Hydraulics** | LMTD (Bowman $F$), $\varepsilon$-NTU, **Briggs & Young (1963)**, **Robinson & Briggs (1966)**, **Gray & Webb (1986)**, **Schmidt (1949)**, **IAPWS-IF97 Region 4**, **Buck (1981)** | Second-Law temperature-cross rejection, wet-coil carryover alert (`> 2.6 m/s`), `Re`/`Pr`/pitch validity warnings, preheater `< 100 kPa` hard gate |
| **Shell-and-Tube & FIV** | **Bell-Delaware (1963) / Taborek (1983)** ($J_c, J_l, J_b, J_s, J_r$ & $R_l, R_b, R_s$), **Gnielinski (1976)** + **Petukhov / Haaland / Colebrook**, **TEMA / Connors (1970)** | Evaluates both interior ($L_{bc}$) and baffle-window ($2 L_{bc}$) spans, $R_{FE}$ stability (`PASS < 0.70`), Strouhal vortex resonance (`0.5 <= f_vs/f_n <= 1.5`) |
| **Acid Dew Point & Thin-Wall Pre-Check** | **Verhoff-Banchero (1974)**, **Okkes (1987)**, **ZareNezhad (2009)** $\text{H}_2\text{SO}_4$, **Kiang (1981)** $\text{HCl}$, **ASME Sec VIII Div.1**, **GB/T 150.3** | Temperature-dependent $S(T)$ curves, explicit **non-statutory engineering pre-estimate** disclaimer, hard block on preheaters with $P \ge 0.1\text{ MPa}$ or $\Delta P \ge 100\text{ kPa}$ |
| **5-Standard Flange CAD** | `HG/T 20592-2009`, `EN 1092-1`, `ANSI/ASME B16.5`, `JIS B2220`, `GOST 33259-2015` (`DN15–DN600`, 160 records) | Catches `GOST DN100 OD=215 vs EN 220 mm`, `DN65` 8-hole vs legacy 4-hole, `ANSI PCD=190.5 mm`, bolt-hole clash, and chord-to-PCD lookup |
| **True 3D AP214 STEP & Workshop CAM** | **ISO 10303-21 AP214** split-half-cylinder B-Rep, strict **AutoCAD R12 (`AC1009`)** DXF, 2-manifold `.stl`, 6 m 1D BFD/B&B nesting, Fanuc `G83`/`G81` | Verifies `1 .T. + 1 .F.` edge pairing, Euler–Poincaré $V-E+F-R=2(S-G)$, `< 1e-5 mm` vertex residuals, `ER309L` dissimilar-metal WPS, NN+2-opt CNC travel |

---

## R4 Whitelist & Compliance Boundaries

- **Strict 5-Alloy Material Whitelist**: `Copper` (`TP2` / `紫铜`), `304`, `316L`, `20#` (`20#碳钢`), and `09CrCuSb` (`ND钢`). All non-whitelist alloys (light alloys, titanium grades, duplex stainless, nickel-base alloys) are deterministically rejected across Python, JS ESM, CLI, MCP, and Web UI.
- **Strict 6-Process Fin-Bonding Whitelist**: `tension_wound` (`缠绕`), `plate_collar` (`套片`), `g_embedded` (`镶嵌`), `integral_rolled` (`整体轧制`), `hf_welded` (`高频焊`), `brazed` (`钎焊`).
- **Preheater Pressure & Pressure-Drop Hard Gate**: Strictly enforces `< 0.1 MPa` design pressure and `< 100 kPa` gas/air pressure drop.
- **Zero Vendor/Pricing Leakage**: Verified automatically by `tests/test_repo_compliance.py` across all source, web, data, and documentation files.

---

## Anti-Hallucination Benchmark (`ThermalEquip-Bench`)

LLMs without deterministic physics tools frequently misidentify international flange bolt circles and violate thermodynamic bounds. Evaluated on the 500-item `ThermalEquip-Bench` suite:

| Solver / Model | Track A: Flange (150) | Track B: Thermal (150) | Track C: Regulatory (100) | Track D: Material (100) | Overall (500) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Unassisted LLM Baseline (Zero-Shot)** | `38.00%` | `41.33%` | `63.00%` | `70.00%` | **`50.40%`** |
| **OpenHX-Studio Deterministic Grounding** | `100.00%` | `100.00%` | `100.00%` | `100.00%` | **`100.00%`** |

---

## Verification & Test Suite

```bash
# Full Python test suite (R1 benchmarks, R2 STEP/workshop, R4 whitelist,
# Python<->ESM <= 1e-6 parity, Playwright Chromium E2E, and repo compliance)
python -m pytest -v

# Standalone Node.js ESM kernel test suite
node --test tests/kernel.test.mjs
```

---

## Gallery & Engineering Documentation

- [docs/WHITEPAPER_EN.md](docs/WHITEPAPER_EN.md) — Complete equations, applicability domains, B-Rep topology & workshop algorithms (English)
- [docs/WHITEPAPER_ZH.md](docs/WHITEPAPER_ZH.md) — 完整公式推导、适用边界、B-Rep 拓扑与车间算法白皮书（简体中文）
- [docs/CASE_STUDIES.md](docs/CASE_STUDIES.md) — 5 reproducible real-world engineering case studies with verified CLI & Python outputs
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Five-surface parity map, CI/Pages architecture & verification pipeline
- [docs/GOOD_FIRST_ISSUES.md](docs/GOOD_FIRST_ISSUES.md) — Open engineering roadmap & starter contributor tasks

<p align="center">
  <img src="docs/assets/workbench_workshop_cam.png" alt="OpenHX-Studio Workshop STEP & 6m Nesting Workbench" width="430" />
  <img src="web/assets/anchors/01_workshop_aerial_base.webp" alt="Industrial Heat Exchanger Workshop Reference" width="430" />
</p>
