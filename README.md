# OpenHX-Studio

**Deterministic Industrial Heat-Exchanger Engineering Engine, Multi-Acid Dew-Point Matrix, DN15–DN600 Five-Standard Flange CAD Generator & Zero-Install 3D Web Workbench**

[![CI](https://github.com/ltt2003m-hash/open-hx-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/ltt2003m-hash/open-hx-studio/actions/workflows/ci.yml)
[![Live Web Workbench](https://img.shields.io/badge/Web_Workbench-GitHub_Pages-0ea5e9)](https://ltt2003m-hash.github.io/open-hx-studio/)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/ltt2003m-hash/industrial-heat-exchanger-flange-and-survey-kit/blob/main/colab_suite/MAZELU_1800CU_Master_Colab.ipynb)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776ab.svg)](pyproject.toml)
[![Node ESM](https://img.shields.io/badge/Browser_ESM-Parity_%E2%89%A4_1e--6-f59e0b.svg)](web/js/hx_kernel.mjs)

[English](README.md) · [简体中文](docs/i18n/README.zh-CN.md) · [Deutsch](docs/i18n/README.de.md) · [Español](docs/i18n/README.es.md) · [Русский](docs/i18n/README.ru.md) · [日本語](docs/i18n/README.ja.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="web/assets/demo/open_hx_studio_demo.gif" alt="OpenHX-Studio 3D Coil, Five-Standard Flange Clash and Thermal Solver Demo" width="760" />
  </a>
  <br />
  <sub>Interactive 3D Coil Inspection, DN15&ndash;DN600 Flange Clash Overlay &amp; Real-Time R12 DXF/STL Export &middot; <a href="https://ltt2003m-hash.github.io/open-hx-studio/assets/demo/open_hx_studio_demo.webm">Watch VP9 WebM Demo</a></sub>
</p>

---

## Live Interactive Workbench & Status

- **Zero-Install 3D Web Workbench (EN / 中文 · 30-Second Buyer Quick-Start)**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/) (100% self-hosted Three.js + ESM kernel, zero external CDN calls, 5 one-click buyer scenario presets, 4 traffic-light verdicts, instant strict R12 DXF / bolted watertight STL / OpenSCAD / A4 SVG export, full `SI <-> IP` unit toggle)
- **Repository Status & Local Receipt Ledger**: [https://ltt2003m-hash.github.io/open-hx-studio/telemetry.html](https://ltt2003m-hash.github.io/open-hx-studio/telemetry.html)

---

## Quick Install & Run

```bash
pip install git+https://github.com/ltt2003m-hash/open-hx-studio.git
open-hx rate --length 1200 --height 800 --rows 4
```

Or run directly from source (zero third-party Python dependencies):

```bash
git clone https://github.com/ltt2003m-hash/open-hx-studio.git
cd open-hx-studio
PYTHONPATH=src python -m open_hx flange --od 215 --pcd 180 --bolts 8 --hole 18
PYTHONPATH=src python -m open_hx export-coil --format stl --out coil.stl
```

---

## Core Engineering Capabilities & Mathematical Basis

`open-hx-studio` eliminates unit hallucinations, flange mismatch surprises, and wet-coil under-sizing by pairing a **pure-stdlib Python engine** (`src/open_hx/`) with a **byte-identical Browser/Node ESM kernel** (`web/js/hx_kernel.mjs`, verified to `<= 1e-6` cross-language parity).

| Module | Peer-Reviewed / Standard Basis | Key Engineering Guardrails |
| :--- | :--- | :--- |
| **Thermo-Hydraulic Solver** | Counter/Parallel/Crossflow LMTD (Bowman $F$), $\varepsilon$-NTU, **Briggs & Young (1963)** air-side $h_a$, **Robinson & Briggs (1966)** $\Delta P$, **Schmidt (1949)** fin efficiency | Enforces Second-Law temperature-cross rejection ($T_{h,out} \le T_{c,in}$ traps) |
| **Wet-Coil Psychrometrics** | **Buck (1981)** saturation vapor pressure + ASHRAE / GB/T 14294 enthalpy potential | Splits sensible vs. latent duty, condensate rate (`kg/h`), and flags `> 2.6 m/s` carryover |
| **Steam & Tube-Side** | **IAPWS-IF97 Region 4** $T_{\text{sat}}/P_{\text{sat}}/h_{fg}$, **Gnielinski (1976)** + **Petukhov (1970)** + Idelchik bends | Enforces material-specific tube velocity erosion bounds (`Copper`, `304`, `316L`, `20#`, `09CrCuSb`) |
| **Multi-Acid Dew Point** | **Verhoff-Banchero (1974)**, **Okkes (1987)**, **ZareNezhad (2009)** $H_2SO_4$ + **Kiang (1981)** $HCl$ | Recommends `09CrCuSb` ND steel vs. `316L` vs. `304` vs. `TP2` copper for `< 0.1 MPa` service |
| **5-Standard Flange CAD** | `HG/T 20592-2009`, `EN 1092-1`, `ANSI/ASME B16.5`, `JIS B2220`, `GOST 33259-2015` (`DN15–DN600`, 160 records w/ thickness & bolt sizes) | Catches `GOST DN100 OD=215 vs EN 220 mm`, `DN65` 8-hole vs legacy 4-hole, `ANSI 190.5 mm PCD`, bolt-hole diameter mismatches, chord-to-PCD |
| **Weight Audit & CAD** | Pure physics metal densities + 6m stock tube cut-list + strict **AutoCAD R12 (`AC1009`)** DXF (with layer `"0"`), bolted 2-manifold `.stl`, `.scad`, A4 `.svg` | Flags vendor spec downgrades (`HIGH_RISK_SPEC_DOWNGRADE`) with zero pricing heuristics |

---

## Anti-Hallucination Benchmark (`ThermalEquip-Bench`)

LLMs without deterministic physics tools frequently misidentify international flange bolt circles and violate thermodynamic bounds. Evaluated on the 500-item [`ThermalEquip-Bench`](https://github.com/ltt2003m-hash/ThermalEquip-Bench) benchmark:

| Solver / Model | Track A: Flange (150) | Track B: Thermal (150) | Track C: Regulatory (100) | Track D: Material (100) | Overall (500) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **DeepSeek-Chat (Zero-Shot)** | `38.00%` | `41.33%` | `63.00%` | `70.00%` | **`50.40%`** |
| **Deterministic Grounding** | `100.00%` | `100.00%` | `100.00%` | `100.00%` | **`100.00%`** |

---

## AI Agent Integration (MCP Reuse)

Instead of duplicating a separate MCP server, `open-hx-studio` integrates directly with [`ltt2003m-hash/thermal-engineering-mcp`](https://github.com/ltt2003m-hash/thermal-engineering-mcp) and its hosted Streamable HTTP endpoint maintained by **MAZELU Heat Exchange**:

```json
{
  "mcpServers": {
    "mazelu-thermal-engineering": {
      "url": "https://mcp.wxjnhr.com/mcp"
    }
  }
}
```

---

## Testing & Cross-Language Parity Verification

```bash
python -m pytest -v
node --test tests/kernel.test.mjs
```

- `tests/test_cross_lang_parity.py` verifies `<= 1e-6` numerical agreement between Python (`src/open_hx/`) and Browser ESM (`web/js/hx_kernel.mjs`), plus byte-exact parity on R12 `AC1009` `.dxf`, watertight `.stl`, and `.scad` outputs.

---

## Enterprise Custom Fabrication & No-Drawing Replacement

Need a custom replacement finned-tube coil, steam air heater, dry cooler, or atmospheric (`< 0.1 MPa`) `09CrCuSb` ND steel flue-gas air preheater built from field caliper measurements?

- **Engineering & Fabrication Partner**: **MAZELU Heat Exchange** ([https://www.wxjnhr.com/en/](https://www.wxjnhr.com/en/))
- **Scope**: Equipment Engineering & Fabrication Only (`MOQ 1` custom cores, `TP2 copper / SUS304 / SUS316L / 20# carbon steel / 09CrCuSb ND steel`, 6 verified fin-bonding processes, EU/UK `PS <= 0.5 bar` or `<= DN25` SEP). We aim to return a budgetary quote within 1 working day and a 2D confirmation drawing before fabrication.
- **Direct Engineering Desk**: `sales@wxjnhr.com` · WhatsApp: [+86 187 9561 3962](https://wa.me/8618795613962)
