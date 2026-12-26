# OpenHX-Studio (Español)

**Motor Determinista para Intercambiadores de Calor, Bell-Delaware y TEMA FIV, CAD B-Rep STEP AP214 sin Dependencias, Paquete CAM de Taller y Banco Web 3D**

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

[Physics Whitepaper (EN)](../WHITEPAPER_EN.md) · [Case Studies](../CASE_STUDIES.md) · [Architecture](../ARCHITECTURE.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../assets/workbench_procurement.png" alt="OpenHX-Studio Banco Web 3D y STEP AP214" width="760" />
  </a>
</p>

---

## Banco Web Interactivo e Instalación Rápida

- **Banco de Trabajo Web 3D (Zero-CDN)**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/) (3 modos integrados: Compras, I+D y Taller CAM; cambio `SI ↔ IP`; exportación instantánea de `.step` AP214, `.dxf` R12 `AC1009`, `.stl` estanco, `.scad`, `.svg` y código G `.nc`)

```bash
pip install git+https://github.com/ltt2003m-hash/open-hx-studio.git
open-hx rate --length 1500 --height 900 --rows 4 --tube-mat 304 --fin-mat 304 --fin-bond hf_welded
open-hx export-step --target coil --out coil.step
```

## Capacidades Técnicas

- **Termohidráulica y Vibración**: LMTD (Bowman $F$), $\varepsilon$-NTU, aire húmedo (Buck 1981), vapor IAPWS-IF97, Gnielinski + Haaland/Colebrook, Briggs-Young / Gray-Webb, carcasa **Bell-Delaware** ($J_c, J_l, J_b, J_s, J_r$), inestabilidad fluidoelástica **TEMA / Connors** (incluyendo vano de ventana $2 L_{bc}$) y pre-verificación **ASME Sec VIII Div.1 / GB/T 150** (solo pre-estimación técnica; límite estricto `< 0.1 MPa` / `< 100 kPa` en precalentadores).
- **Punto de Rocío Ácido y Lista Blanca**: Verhoff-Banchero / Okkes / ZareNezhad ($\text{H}_2\text{SO}_4$) + Kiang ($\text{HCl}$) restringidos estrictamente a `Copper (TP2)`, `304`, `316L`, `20#` y `09CrCuSb (Acero ND)`.
- **Bridas DN15–DN600 y Paquete CAM de Taller**: `HG/T 20592-2009`, `EN 1092-1`, `ANSI/ASME B16.5`, `JIS B2220`, `GOST 33259-2015`, anidamiento 1D en barras de 6 m, WPS con transición `ER309L` y código CNC Fanuc `G83`/`G81` optimizado con NN+2-opt.
- **Paridad Python ↔ Browser ESM (`<= 1e-6`) y MCP Local**: `open-hx mcp` (stdio JSON-RPC 2.0).
