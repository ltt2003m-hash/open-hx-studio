# OpenHX-Studio (Русский)

**Детерминированное ядро расчёта теплообменников (14/14 эталонов литературы, макс. ошибка `0.02599%`), реальная проверка B-Rep OCCT 8.0.1 (`BRepCheck_Analyzer: VALID`), библиотека 13 сплавов и режим `Strict 5-Alloy Shop Mode` в один клик**

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

[Physics Whitepaper (EN)](../WHITEPAPER_EN.md) · [Case Studies](../CASE_STUDIES.md) · [Architecture](../ARCHITECTURE.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../assets/workbench_procurement.png" alt="OpenHX-Studio 3D Веб-верстак и STEP AP214" width="760" />
  </a>
</p>

<p align="center">
  <img src="../assets/occt_coil_flanged_solid.png" alt="Реальная проверка OCCT 8.0.1 B-Rep 7 тел калорифера с фланцами" width="375" />
  <img src="../assets/occt_flange_section_cut.png" alt="Булево сечение OCCT BRepAlgoAPI_Cut ГОСТ 33259 vs EN 1092-1" width="375" />
</p>

---

## Основные возможности (v1.1.0)

- **14/14 эталонных тестов (`max_rel_err <= 0.02599%`)**: **IAPWS-IF97 Region 1/4**, **ASHRAE (2021) гл. 1 и 31**, **Wang et al. (2000)**, **Gray & Webb (1986)**, **Briggs-Young**, **Shah & Sekulić (2003)**, **Bell-Delaware / Kern (1950)**, **TEMA / Pettigrew & Taylor (1991)** и проверка 1-го/2-го законов термодинамики и баланса массы (`open-hx benchmark`).
- **Реальная верификация OCCT (`cadquery-ocp 8.0.1`)**: Все 160 фланцев DN15–DN600 по 5 стандартам (вкл. `ГОСТ 33259-2015`, `rel_err <= 1.383e-15`) и 7-тельной змеевик с 18 цилиндрическими отверстиями прошли `BRepCheck_Analyzer: VALID`.
- **13 промышленных сплавов и `Strict 5-Alloy Shop Mode`**: В открытом режиме доступны 13 сплавов (`Copper`, `304`, `316L`, `20#`, `09CrCuSb`, `Al1060`, `Al1100`, `Al3003`, `TA2`, `2205`, `Hastelloy C-276`, `Inconel 625`, `CuNi 90/10`) с $k(T), E(T), \alpha(T), S(T)$; кнопка или флаг `--strict-5alloy` мгновенно блокирует выбор 5 цеховыми сплавами.
- **Инженерное ограничение**: Расчёт толщины стенки по ASME Sec VIII Div.1 / GB/T 150.3 носит исключительно предварительный оценочный характер и не заменяет официальную аттестацию сосудов под давлением (`< 0.1 МПа` и `< 100 кПа` для воздухоподогревателей).
- **Веб-верстак Zero-CDN и локальный MCP (`open-hx mcp`)**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/)
