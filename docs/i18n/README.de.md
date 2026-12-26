# OpenHX-Studio (Deutsch)

**Deterministischer Wärmeübertrager-Rechenkern (14/14 Literatur-Benchmarks, max. Fehler `0.02599%`), echte OCCT 8.0.1 B-Rep-Verifizierung (`BRepCheck_Analyzer: VALID`), 13-Werkstoff-Bibliothek & Ein-Klick `Strict 5-Alloy Shop Mode`**

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

[Physics Whitepaper (EN)](../WHITEPAPER_EN.md) · [Case Studies](../CASE_STUDIES.md) · [Architecture](../ARCHITECTURE.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../assets/workbench_procurement.png" alt="OpenHX-Studio 3D-Wärmeübertrager- und STEP-Workbench" width="760" />
  </a>
</p>

<p align="center">
  <img src="../assets/occt_coil_flanged_solid.png" alt="Echte OCCT 8.0.1 B-Rep-Verifizierung Register mit Flanschen" width="375" />
  <img src="../assets/occt_flange_section_cut.png" alt="Echter OCCT BRepAlgoAPI_Cut Halbschnitt GOST vs EN" width="375" />
</p>

---

## Kernfunktionen (v1.1.0)

- **14/14 Literatur- & Norm-Benchmarks (`max_rel_err <= 0.02599%`)**: **IAPWS-IF97 Region 1/4**, **ASHRAE (2021) Ch. 1 & 31**, **Wang et al. (2000)**, **Gray & Webb (1986)**, **Briggs-Young**, **Shah & Sekulić (2003)**, **Bell-Delaware / Kern (1950)**, **TEMA / Pettigrew & Taylor (1991)** sowie gekoppelte 1./2.-Hauptsatz- und Massenbilanzen (`open-hx benchmark`).
- **Echte OCCT (`cadquery-ocp 8.0.1`) B-Rep-Prüfung**: Alle 160 DN15–DN600-Flansche (`rel_err <= 1.383e-15`) und das 7-Körper-Register mit 18 zylindrischen Bohrungen bestehen `BRepCheck_Analyzer: VALID` und `BRepAlgoAPI_Cut`-Schnittprüfungen.
- **13-Werkstoff-Bibliothek & `Strict 5-Alloy Shop Mode`**: Standardmäßig 13 Industriewerkstoffe (`Copper`, `304`, `316L`, `20#`, `09CrCuSb`, `Al1060`, `Al1100`, `Al3003`, `TA2`, `2205`, `Hastelloy C-276`, `Inconel 625`, `CuNi 90/10`) mit $k(T), E(T), \alpha(T), S(T)$ und Korrosionsgrenzen; per `--strict-5alloy` bzw. Web-Schalter sofort auf die 5 Werkstatt-Legierungen sperrbar.
- **Vorabschätzungs-Hinweis**: ASME Sec VIII Div.1 / GB/T 150.3 Dünnwand-Prüfungen sind reine Vorabschätzungen ohne gesetzliche Abnahme-Zertifizierung (`< 0.1 MPa` / `< 100 kPa` Luftvorwärmer-Schutzgrenze).
- **Zero-CDN Web-Workbench & Lokaler MCP (`open-hx mcp`)**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/)
