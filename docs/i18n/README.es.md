# OpenHX-Studio (Español)

**Motor Determinista para Intercambiadores de Calor (14/14 Benchmarks de Literatura, Error Máx. `0.02599%`), Verificación B-Rep OCCT 8.0.1 (`BRepCheck_Analyzer: VALID`), Biblioteca de 13 Aleaciones y `Strict 5-Alloy Shop Mode` en un Clic**

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

[Physics Whitepaper (EN)](../WHITEPAPER_EN.md) · [Case Studies](../CASE_STUDIES.md) · [Architecture](../ARCHITECTURE.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../assets/workbench_procurement.png" alt="OpenHX-Studio Banco Web 3D y STEP AP214" width="760" />
  </a>
</p>

<p align="center">
  <img src="../assets/occt_coil_flanged_solid.png" alt="Verificación B-Rep OCCT 8.0.1 de batería con bridas" width="375" />
  <img src="../assets/occt_flange_section_cut.png" alt="Corte booleano OCCT BRepAlgoAPI_Cut GOST vs EN" width="375" />
</p>

---

## Capacidades Técnicas (v1.1.0)

- **14/14 Benchmarks de Literatura (`max_rel_err <= 0.02599%`)**: **IAPWS-IF97 Region 1/4**, **ASHRAE (2021) Cap. 1 y 31**, **Wang et al. (2000)**, **Gray & Webb (1986)**, **Briggs-Young**, **Shah & Sekulić (2003)**, **Bell-Delaware / Kern (1950)**, **TEMA / Pettigrew & Taylor (1991)** y auditoría acoplada de 1.ª/2.ª Ley y masa (`open-hx benchmark`).
- **Auditoría Real OCCT (`cadquery-ocp 8.0.1`)**: Las 160 bridas DN15–DN600 (`rel_err <= 1.383e-15`) y el conjunto de 7 sólidos con 18 taladros cilíndricos superan `BRepCheck_Analyzer: VALID`.
- **13 Aleaciones Industriales y `Strict 5-Alloy Shop Mode`**: Incluye `Copper`, `304`, `316L`, `20#`, `09CrCuSb`, `Al1060`, `Al1100`, `Al3003`, `TA2`, `2205`, `Hastelloy C-276`, `Inconel 625` y `CuNi 90/10` con $k(T), E(T), \alpha(T), S(T)$ y límites de corrosión; bloqueable instantáneamente a las 5 aleaciones de taller mediante `--strict-5alloy` o el interruptor web.
- **Aviso No Reglamentario**: La pre-verificación ASME Sec VIII Div.1 / GB/T 150.3 es únicamente una estimación preliminar de ingeniería y no sustituye el sello reglamentario de recipientes a presión (límite estricto `< 0.1 MPa` / `< 100 kPa` en precalentadores).
- **Banco Web Zero-CDN y MCP Local (`open-hx mcp`)**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/)
