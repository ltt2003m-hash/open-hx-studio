# OpenHX-Studio (日本語)

**決定論的熱交換器シミュレーションエンジン・Bell-Delaware & TEMA FIV・ゼロ依存 ISO 10303-21 AP214 STEP・工場CAMパック・3D Webワークベンチ**

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

[Physics Whitepaper (EN)](../WHITEPAPER_EN.md) · [Case Studies](../CASE_STUDIES.md) · [Architecture](../ARCHITECTURE.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../assets/workbench_procurement.png" alt="OpenHX-Studio 3D Webワークベンチ・STEP AP214デモ" width="760" />
  </a>
</p>

---

## ライブWebワークベンチとクイックスタート

- **3D Webワークベンチ（外部CDNゼロ）**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/)（調達クイックスタート／R&D物理解析／工場CAMの3モード統合、`SI ↔ IP` 切替、AP214 `.step`・R12 `.dxf`・水密 `.stl`・`.scad`・`.svg`・CNC `.nc` 即時出力）

```bash
pip install git+https://github.com/ltt2003m-hash/open-hx-studio.git
open-hx rate --length 1500 --height 900 --rows 4 --tube-mat 304 --fin-mat 304 --fin-bond hf_welded
open-hx export-step --target coil --out coil.step
```

## 主なエンジニアリング機能

- **熱・水力・振動・耐圧プレチェック**: LMTD（Bowman $F$）、$\varepsilon$-NTU、湿り空気（Buck 1981）、IAPWS-IF97、Gnielinski + Haaland/Colebrook、Briggs-Young / Gray-Webb、**Bell-Delaware** 胴側伝熱圧損、**TEMA / Connors** 流力弾性振動（バッフル窓スパン $2 L_{bc}$ 連動）、**ASME Sec VIII Div.1 / GB/T 150** 薄肉事前計算（工学参考値専用・法定設計印代替不可、予熱器 `< 0.1 MPa` / `< 100 kPa` 厳格遮断）。
- **多酸露点とホワイトリスト材質**: Verhoff-Banchero / Okkes / ZareNezhad（$\text{H}_2\text{SO}_4$）+ Kiang（$\text{HCl}$）に基づき、`Copper (TP2)`・`304`・`316L`・`20#`・`09CrCuSb (ND鋼)` の5材質と6フィン接合工法のみを許可。
- **DN15–DN600 5規格フランジ照合・工場CAM**: `JIS B2220 (10K/20K)`・`EN 1092-1`・`ANSI/ASME B16.5`・`HG/T 20592-2009`・`GOST 33259-2015` の干渉診断、6 m 1D ネスティング、`ER309L` 異材溶接 WPS、NN+2-opt 最適化 Fanuc `G83`/`G81` NC プログラム生成。
- **Python ↔ Browser ESM 一致性 (`<= 1e-6`) & ローカルMCP**: `open-hx mcp`（ゼロ依存 stdio JSON-RPC 2.0）。
