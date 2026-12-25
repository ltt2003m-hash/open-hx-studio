# OpenHX-Studio (Español)

**Motor Determinista para Intercambiadores de Calor, Matriz de Punto de Rocío Ácido, Bridas en 5 Normas DN15–DN600 y Banco de Trabajo Web 3D**

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../../web/assets/demo/open_hx_studio_demo.gif" alt="OpenHX-Studio Demo 3D de Intercambiadores y Bridas" width="720" />
  </a>
</p>

---

## Banco Web Interactivo e Instalación Rápida

- **Banco de Trabajo Web 3D**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/) (100% autoalojado sin CDN externo, cambio `SI <-> IP`, exportación en tiempo real de DXF R12, STL estanco, OpenSCAD y SVG A4)

```bash
pip install git+https://github.com/ltt2003m-hash/open-hx-studio.git && open-hx rate --length 1200 --height 800 --rows 4
```

## Capacidades Técnicas

- **Termohidráulica**: LMTD con factor Bowman $F$, $\varepsilon$-NTU, balance entálpico de aire húmedo (Buck 1981), vapor saturado IAPWS-IF97, Gnielinski interno y Briggs-Young / Robinson-Briggs lado aire.
- **Punto de Rocío Ácido y Aleaciones**: Verhoff-Banchero / Okkes / ZareNezhad ($H_2SO_4$) + Kiang ($HCl$) con matriz para `Cobre TP2`, `SUS304`, `SUS316L`, `Acero al Carbono 20#` y `Acero ND 09CrCuSb` (`< 0.1 MPa`).
- **Bridas DN15–DN600 en 5 Normas**: `HG/T 20592-2009`, `EN 1092-1`, `ANSI/ASME B16.5`, `JIS B2220`, `GOST 33259-2015` con detección de colisión de pernos y exportación DXF `AC1009`.
- **Paridad Python ↔ Browser ESM**: Verificada a `<= 1e-6` en CI.
- **Integración MCP**: Reutiliza [`ltt2003m-hash/thermal-engineering-mcp`](https://github.com/ltt2003m-hash/thermal-engineering-mcp) (`https://mcp.wxjnhr.com/mcp`).

## Fabricación a Medida y Reemplazo sin Planos

- **Fabricante**: **MAZELU Heat Exchange** ([https://www.wxjnhr.com/en/](https://www.wxjnhr.com/en/)) · `sales@wxjnhr.com` · WhatsApp `+86 187 9561 3962` (Equipment Engineering & Fabrication Only).
