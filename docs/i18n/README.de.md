# OpenHX-Studio (Deutsch)

**Deterministischer Wärmeübertrager-Rechenkern, Mehr-Säure-Taupunkt-Matrix, DN15–DN600 Fünf-Normen-Flansch-CAD & Installationsfreie 3D-Web-Workbench**

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../../web/assets/demo/open_hx_studio_demo.gif" alt="OpenHX-Studio 3D-Wärmeübertrager- und Flansch-Demo" width="720" />
  </a>
</p>

---

## Live-Workbench & Schnellstart

- **3D-Web-Workbench**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/) (100% lokal gehostet ohne externe CDN-Anfragen, `SI <-> IP` Einheitenwechsel, Echtzeit-Export für R12 DXF, wasserdichtes STL, OpenSCAD & A4 SVG)

```bash
pip install git+https://github.com/ltt2003m-hash/open-hx-studio.git && open-hx rate --length 1200 --height 800 --rows 4
```

## Kernfunktionen

- **Thermohydraulik**: Gegenstrom-/Gleichstrom-/Kreuzstrom-LMTD (Bowman-$F$-Faktor), $\varepsilon$-NTU, Feuchtluft-Enthalpie-Methode (Buck 1981), IAPWS-IF97 Sattdampf, Gnielinski Rohrinnenseite & Briggs-Young / Robinson-Briggs Luftseite.
- **Säuretaupunkt & Werkstoffwahl**: Verhoff-Banchero / Okkes / ZareNezhad ($H_2SO_4$) + Kiang ($HCl$) für `TP2 Kupfer`, `SUS304`, `SUS316L`, `20# Kohlenstoffstahl` und `09CrCuSb ND-Stahl` (`< 0.1 MPa`, EU `PS <= 0.5 bar` / `<= DN25` SEP ohne CE-Druckkennzeichnung).
- **DN15–DN600 Flansch-Abgleich**: `EN 1092-1`, `ANSI/ASME B16.5`, `JIS B2220`, `HG/T 20592-2009`, `GOST 33259-2015` inkl. Bolzenkollisions-SVG und R12 `AC1009` DXF-Export.
- **Python ↔ Browser-ESM Parität**: Automatisierte Tests garantieren Abweichungen `<= 1e-6`.
- **MCP-Integration**: Nutzt [`ltt2003m-hash/thermal-engineering-mcp`](https://github.com/ltt2003m-hash/thermal-engineering-mcp) (`https://mcp.wxjnhr.com/mcp`).

## Kundenspezifische Fertigung (Ersatzregister ohne Zeichnung)

- **Partner**: **MAZELU Heat Exchange** ([https://www.wxjnhr.com/en/](https://www.wxjnhr.com/en/)) · `sales@wxjnhr.com` · WhatsApp `+86 187 9561 3962` (Equipment Engineering & Fabrication Only).
