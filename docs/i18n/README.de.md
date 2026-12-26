# OpenHX-Studio (Deutsch)

**Deterministischer Wärmeübertrager-Rechenkern, Bell-Delaware & TEMA FIV, ISO 10303-21 AP214 STEP B-Rep CAD, Werkstatt-CAM-Paket & Installationsfreie 3D-Web-Workbench**

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

[Physics Whitepaper (EN)](../WHITEPAPER_EN.md) · [Case Studies](../CASE_STUDIES.md) · [Architecture](../ARCHITECTURE.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../assets/workbench_procurement.png" alt="OpenHX-Studio 3D-Wärmeübertrager- und STEP-Workbench" width="760" />
  </a>
</p>

---

## Live-Workbench & Schnellstart

- **3D-Web-Workbench (Zero-CDN)**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/) (3 nahtlose Modi für Einkauf, F&E-Parameterstudien und Werkstatt-CAM, `SI ↔ IP`, Echtzeit-Export für AP214 `.step`, R12 `.dxf`, wasserdichtes `.stl`, `.scad`, `.svg` & `.nc` G-Code)

```bash
pip install git+https://github.com/ltt2003m-hash/open-hx-studio.git
open-hx rate --length 1500 --height 900 --rows 4 --tube-mat 304 --fin-mat 304 --fin-bond hf_welded
open-hx export-step --target coil --out coil.step
```

## Kernfunktionen

- **Thermohydraulik & FIV**: Gegen-/Gleich-/Kreuzstrom-LMTD (Bowman-$F$), $\varepsilon$-NTU, Feuchtluft (Buck 1981), IAPWS-IF97, Gnielinski + Haaland/Colebrook, Briggs-Young / Gray-Webb, **Bell-Delaware** Mantelraum ($J_c, J_l, J_b, J_s, J_r$), **TEMA / Connors** Schwingungsanalyse (inkl. $2 L_{bc}$ Fenster-Spannweite) und **ASME Sec VIII Div.1 / GB/T 150** Dünnwand-Vorbemessung (reine Vorabschätzung; `< 0.1 MPa` / `< 100 kPa` Luftvorwärmer-Schutzgrenze).
- **Säuretaupunkt & Werkstoff-Whitelist**: Verhoff-Banchero / Okkes / ZareNezhad ($\text{H}_2\text{SO}_4$) + Kiang ($\text{HCl}$) strikt für `Copper (TP2)`, `304`, `316L`, `20#` und `09CrCuSb (ND-Stahl)`.
- **DN15–DN600 Flansch-Abgleich**: `EN 1092-1`, `ANSI/ASME B16.5`, `JIS B2220`, `HG/T 20592-2009`, `GOST 33259-2015` inkl. Bolzenkollisions-SVG, AP214 STEP & Fanuc `G83`/`G81` CNC-Bohrprogramme (NN+2-opt).
- **Python ↔ Browser-ESM Parität (`<= 1e-6`) & Lokaler MCP-Server**: Starten via `open-hx mcp` (stdio JSON-RPC 2.0, null externe Abhängigkeiten).
