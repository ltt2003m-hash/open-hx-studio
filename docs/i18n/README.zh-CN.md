# OpenHX-Studio（简体中文）

**工业翅片管换热器确定性热工水力求解引擎 · 多酸露点选材矩阵 · DN15–DN600 五国法兰卡尺反查与 R12 DXF/STL 实时出图工作台**

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../../web/assets/demo/open_hx_studio_demo.gif" alt="OpenHX-Studio 三维换热器、五国法兰与热工求解演示" width="720" />
  </a>
</p>

---

## 在线免安装工作台与监测面板

- **在线 3D Web 工作台**：[https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/)（100% 本地自托管 Three.js 与 ESM 内核，零外部 CDN 运行时请求，支持公英制 `SI ↔ IP` 一键切换与 DXF/STL/SCAD/SVG 实时导出）
- **公开 Star 与询盘漏斗看板**：[https://ltt2003m-hash.github.io/open-hx-studio/telemetry.html](https://ltt2003m-hash.github.io/open-hx-studio/telemetry.html)

## 一行命令安装与运行

```bash
pip install git+https://github.com/ltt2003m-hash/open-hx-studio.git && open-hx rate --length 1200 --height 800 --rows 4
```

## 核心工程能力

1. **热工与水力耦合**：逆流/顺流/错流 LMTD（含 Bowman $F$ 修正）、$\varepsilon$-NTU、湿空气表冷焓差法（显热/潜热/冷凝水量及 `> 2.6 m/s` 飞沫预警）、IAPWS-IF97 Region 4 饱和蒸汽物性、Gnielinski 管内换热与流速冲刷预警、Briggs-Young / Robinson-Briggs 气侧传热压降。
2. **多酸露点与白名单选材**：Verhoff-Banchero (1974) / Okkes (1987) / ZareNezhad (2009) 硫酸露点 + Kiang (1981) 盐酸露点预警，匹配 `TP2 紫铜 / SUS304 / SUS316L / 20# 碳钢 / 09CrCuSb ND 钢` 与 6 种自有翅片成型工艺（常压 `< 0.1 MPa` 边界）。
3. **DN15–DN600 五国法兰互换性与撞栓诊断**：覆盖 `HG/T 20592-2009`、`EN 1092-1`、`ANSI/ASME B16.5`、`JIS B2220`、`GOST 33259-2015`，支持卡尺尺寸反查、弦长反算 PCD 与实时 2D 碰撞 SVG 叠加图。
4. **裸芯防偷工重量审计与 CAD 导出**：纯物理金属干重核算（不含任何估价公式），支持 Python 与浏览器双端输出 AutoCAD R12 (`AC1009`) `.dxf`、水密 `.stl`、`.scad` 与 A4 `.svg` 确认图（跨语言误差 `<= 1e-6`）。
5. **AI Agent MCP 复用**：直接接入 [`ltt2003m-hash/thermal-engineering-mcp`](https://github.com/ltt2003m-hash/thermal-engineering-mcp)（托管端点 `https://mcp.wxjnhr.com/mcp`）。

## 非标定制与旧件无图替换合作

- **工程与制造支持**：**玛泽路换热（MAZELU Heat Exchange）**（[https://www.wxjnhr.com/](https://www.wxjnhr.com/)）
- **交付边界**：仅承接设备工程设计与制造（不含现场安装），1 台起订（MOQ 1），1 个工作日内反馈初算报价，制造前提供 2D 确认图。
- **工程部联系**：`sales@wxjnhr.com` · 电话/WhatsApp：`+86 187 9561 3962`
