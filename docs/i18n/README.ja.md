# OpenHX-Studio (日本語)

**決定論的熱交換器計算エンジン（14/14 文献ベンチマーク最大誤差 `0.02599%`）・実 OCCT 8.0.1 B-Rep 検証（`BRepCheck_Analyzer: VALID`）・13 材質グローバルライブラリ & ワンクリック `Strict 5-Alloy Shop Mode`・3D Webワークベンチ**

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

[Physics Whitepaper (EN)](../WHITEPAPER_EN.md) · [Case Studies](../CASE_STUDIES.md) · [Architecture](../ARCHITECTURE.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../assets/workbench_procurement.png" alt="OpenHX-Studio 3D Webワークベンチ・STEP AP214デモ" width="760" />
  </a>
</p>

<p align="center">
  <img src="../assets/occt_coil_flanged_solid.png" alt="実 OCCT 8.0.1 7ソリッド フランジ付コイル検証" width="375" />
  <img src="../assets/occt_flange_section_cut.png" alt="実 OCCT BRepAlgoAPI_Cut 半断面検証" width="375" />
</p>

---

## 主なエンジニアリング機能（v1.1.0）

- **14/14 文献・規格ベンチマーク実証済み**: **IAPWS-IF97 Region 1/4**、**ASHRAE (2021) Ch.1 & Ch.31**、**Wang et al. (2000)**、**Gray & Webb (1986)**、**Briggs-Young (1963)**、**Shah & Sekulić (2003)**、**Bell-Delaware / Kern (1950)**、**TEMA / Pettigrew & Taylor (1991)**、第一・第二法則および質量保存検証を標準搭載（`open-hx benchmark`、最大相対誤差 `0.02599%`）。
- **実 OCCT (`cadquery-ocp 8.0.1`) B-Rep 品質ゲート**: DN15–DN600 5規格 160枚すべてのフランジ（体積誤差 `<= 1.383e-15`）および 7ソリッド・18円筒孔付コイルが `BRepCheck_Analyzer: VALID` を通過。
- **13 材質グローバルライブラリ ＆ ワンクリック `Strict 5-Alloy Shop Mode`**: デフォルトでは `Copper`, `304`, `316L`, `20#`, `09CrCuSb`, `Al1060`, `Al1100`, `Al3003`, `TA2`, `2205`, `Hastelloy C-276`, `Inconel 625`, `CuNi 90/10`（温度依存 $k(T), E(T), \alpha(T), S(T)$・耐食限界）を収録。`--strict-5alloy` または Web トグルで即座に工場指定 5 材質へロック可能。
- **法定設計印代替不可の明示**: ASME Sec VIII Div.1 / GB/T 150.3 薄肉事前計算は工学参考値専用であり、法定圧力容器設計印・検査の代替とはなりません（予熱器 `< 0.1 MPa` / `< 100 kPa` 厳格遮断）。
- **ゼロCDN Webワークベンチ & ローカル MCP (`open-hx mcp`)**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/)
