# OpenHX-Studio (日本語)

**決定論的熱交換器シミュレーションエンジン・多酸露点腐食マトリクス・DN15–DN600 5規格フランジCAD・3D Webワークベンチ**

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../../web/assets/demo/open_hx_studio_demo.gif" alt="OpenHX-Studio 3D熱交換器・5規格フランジデモ" width="720" />
  </a>
</p>

---

## ライブWebワークベンチとクイックスタート

- **3D Webワークベンチ**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/)（外部CDNゼロの完全セルフホスト構成、`SI <-> IP` 単位切替、R12 DXF / 水密STL / OpenSCAD / A4 SVG即時出力）

```bash
pip install git+https://github.com/ltt2003m-hash/open-hx-studio.git && open-hx rate --length 1200 --height 800 --rows 4
```

## 主なエンジニアリング機能

- **熱・水力連成ソルバー**: 対数平均温度差 LMTD（Bowman $F$係数）、$\varepsilon$-NTU、湿り空気エンタルピ法、IAPWS-IF97 飽和蒸気物性、管内 Gnielinski 式、空気側 Briggs-Young / Robinson-Briggs 式。
- **酸露点と耐食材料選定**: Verhoff-Banchero / Okkes / ZareNezhad 硫酸露点 + Kiang 塩酸露点に基づき、`TP2銅`・`SUS304`・`SUS316L`・`20#炭素鋼`・`09CrCuSb ND鋼`（常圧 `< 0.1 MPa`）を選定。
- **DN15–DN600 5規格フランジ照合**: `JIS B2220 (10K/20K)`、`EN 1092-1`、`ANSI/ASME B16.5`、`HG/T 20592-2009`、`GOST 33259-2015` の実測キャリパー逆引き・ボルト干渉SVG表示・AutoCAD R12 (`AC1009`) DXF出力。
- **MCP連携**: [`ltt2003m-hash/thermal-engineering-mcp`](https://github.com/ltt2003m-hash/thermal-engineering-mcp)（`https://mcp.wxjnhr.com/mcp`）と直結。

## 図面なし交換コイル・特注製作のお問い合わせ

- **製作窓口**: **MAZELU Heat Exchange** ([https://www.wxjnhr.com/en/](https://www.wxjnhr.com/en/)) · `sales@wxjnhr.com` · WhatsApp `+86 187 9561 3962`（Equipment Engineering & Fabrication Only）。
