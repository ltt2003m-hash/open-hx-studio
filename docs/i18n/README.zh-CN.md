# OpenHX-Studio（简体中文）

**工业换热器确定性物理内核（14/14 权威文献基准，最大误差 `0.02599%`）· 真 OCCT 8.0.1 B-Rep 实体实测（`BRepCheck_Analyzer: VALID`）· 5 材质 SSOT 工业库与 `Strict 5-Alloy 车间模式` · 纯浏览器 3D 工作台**

[![CI](https://github.com/ltt2003m-hash/open-hx-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/ltt2003m-hash/open-hx-studio/actions/workflows/ci.yml)
[![Live Web Workbench](https://img.shields.io/badge/Web_Workbench-GitHub_Pages-0ea5e9)](https://ltt2003m-hash.github.io/open-hx-studio/)
[![OCCT B-Rep](https://img.shields.io/badge/OCCT_8.0.1-BRepCheck_VALID-10b981)](../WHITEPAPER_ZH.md)
[![MCP Stdio](https://img.shields.io/badge/AI_Agent-Local_MCP_JSON--RPC_2.0-8b5cf6)](../../src/open_hx/mcp_server.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](../../LICENSE)

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

[工程物理白皮书（中文）](../WHITEPAPER_ZH.md) · [Physics Whitepaper (EN)](../WHITEPAPER_EN.md) · [可复现工程案例](../CASE_STUDIES.md) · [系统架构说明](../ARCHITECTURE.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../assets/workbench_procurement.png" alt="OpenHX-Studio 零 CDN 三维换热器工作台" width="880" />
  </a>
  <br />
  <sub>纯浏览器零 CDN 3D WebGL 工作台（EN / 中文 · SI ↔ IP · 5 材质 SSOT / Strict 5-Alloy 车间切换）· <a href="https://ltt2003m-hash.github.io/open-hx-studio/">在线启动工作台</a> · <a href="../../web/assets/demo/open_hx_studio_demo.gif">查看动态演示 GIF</a></sub>
</p>

---

## 真实 OpenCASCADE (OCCT 8.0.1) B-Rep 实体与剖切实测

本仓导出的每一份 ISO 10303-21 AP214 `.step` 文件均经真实 OpenCASCADE Technology 内核（`STEPControl_Reader` → `BRepCheck_Analyzer` → `BRepGProp` → `BRepBndLib` → `BRepAdaptor_Surface` → `BRepAlgoAPI_Cut`）实测验货：

<p align="center">
  <img src="../assets/occt_coil_flanged_solid.png" alt="真 OCCT 8.0.1 7 实体带法兰盘管 B-Rep 实测图" width="430" />
  <img src="../assets/occt_flange_section_cut.png" alt="真 OCCT BRepAlgoAPI_Cut GOST vs EN DN100 半剖装配对比图" width="430" />
</p>
<p align="center">
  <img src="../assets/occt_brep_topology_audit.png" alt="五国法兰与带法兰盘管 OCCT 拓扑及体积误差实测表" width="868" />
</p>

| 实测样本 | 实体数 (`TopAbs_SOLID`) | `BRepCheck_Analyzer` | OCCT 解析体积 ($\text{mm}^3$) | 体积相对误差 | 识别圆柱孔特征 |
| :--- | :---: | :---: | ---: | ---: | :--- |
| 五国 DN15–DN600 全量 160 片法兰 | 单片 `1` | **`160/160 VALID`** | 解析一致 | **`<= 1.383e-15`** | 精确匹配主通径 + 全部螺栓孔 |
| 盘管裸框体（5 实体） | `5` | **`VALID`** | `283,127,484.14` | `2.11e-16` | `0`（框架与集箱） |
| 盘管 + 2× GOST DN100 法兰（7 实体） | `7` | **`VALID`** | `284,184,096.00` | `4.19e-16` | **`18`**（`2` 主孔 + `16` 螺栓孔） |
| `BRepAlgoAPI_Cut` 22.5° 半剖装配体 | `2` 半剖体 | **`VALID`** | `264,152.96` / `281,235.37` | `50.00%` 精确 | 清晰呈现 GOST 215 vs EN 220 `+5.0 mm` 阶差 |

---

## 权威物理内核升级与 14/14 文献基准对照

| 物理模块 | 传统简化算法 | OpenHX-Studio v1.1.0 权威 R2 内核 | 实测最大相对误差 |
| :--- | :--- | :--- | :--- |
| **水与饱和蒸汽物性** | 固定常数/简易拟合 | **IAPWS-IF97 Region 1** 与 **Region 4** 精确方程 | **`0.00000%`**（`BM-09`） |
| **湿空气与乙二醇溶液** | 固定 `cp=1006, Pr=0.71` | **ASHRAE Fundamentals (2021) Ch.1 & Ch.31 / Melinder (2010)** + **Hyland-Wexler** | **`0.01931%`**（`BM-10`），`0.00%`（`BM-14`） |
| **翅片管空气侧传热压降** | 单一经验公式 | **Wang et al. (2000)** Eqs. (10)–(18) + **Gray & Webb (1986)** + **Briggs-Young** | **`0.00031%`**（`BM-06`），`0.00%`（`BM-07`） |
| **多排交叉逆流 $\varepsilon$-NTU** | 固定经验修正倍率 | **Shah & Sekulić (2003) Ch. 3** 1/2/3/4 排解析公式 + **Bowman (1940)** $F$ | **`0.00000%`**（`BM-05`） |
| **壳程传热与压降** | 单一估算式 | **Bell-Delaware / Taborek (1983)** + **Kern (1950)** 经典方法 | **`0.00020%`**（`BM-04`），`0.00005%`（`BM-03`） |
| **流致振动阻尼与稳定** | 固定阻尼常数 | **TEMA 10th + Connors (1970) + Pettigrew & Taylor (1991, 1994)** | **`0.00529%`**（`BM-12`） |
| **第一/二定律与质量守恒** | 无内置守恒自检 | 自动审计能量平衡 $\epsilon_{\text{1st}} \le 10^{-6}$、$\dot{S}_{\text{gen}} \ge 0$、质量与 $\Delta P > 0$ | **`0.00000%`**（`BM-14`，14/14 全部通过，总最大误差 **`0.02599%`**） |

---

## 5 材质 SSOT 工业库与一键 `Strict 5-Alloy Shop Mode`

- **5 材质 SSOT 工业库 (`Copper`, `304`, `316L`, `20#`, `09CrCuSb`)**：内置随温度变化的 $k(T), E(T), \alpha(T), S(T)$ 曲线与氯离子/硫酸/氨介质耐蚀边界。
- **一键 `Strict 5-Alloy Shop Mode`（`--strict-5alloy` / `strict_5alloy_mode=True` / Web 顶部开关）**：锁定车间 5 材质白名单，尝试非白名单材质即刻抛出 `STRICT_5ALLOY_SHOP_MODE_VIOLATION` 拦截。
- **非签章声明与常微压红线**：ASME Sec VIII Div.1 / GB/T 150.3 壁厚校核仅供**工程预估校核参考，严禁替代法定压力容器设计签章与监检**；烟气空预器严格守恒 `< 0.1 MPa` 与 `< 100 kPa` 双重硬红线；WPS 与试压文件统一标注 `"按合同约定"`。
- **官方制造合作伙伴 (`MAZELU Heat Exchange`)**：[https://www.wxjnhr.com/](https://www.wxjnhr.com/) · [携带计算载荷直达报价器](https://www.wxjnhr.com/geo/quick-rfq-builder.html?utm_source=open-hx-studio&ref_tool=open-hx-studio) · `sales@wxjnhr.com`

---

## 快速安装与验证

```bash
pip install open-hx-studio
pip install "open-hx-studio[occt]"   # 可选：启用真实 OCCT B-Rep 验货内核

open-hx benchmark --format md        # 运行 14 组权威文献基准
open-hx materials --temp 150         # 查看 5 材质 SSOT 随温物性与耐蚀边界
open-hx materials --strict-5alloy    # 切换至车间 5 材质红线模式

# 完整测试（含真实 OCCT B-Rep 门禁与 Playwright 桌面/移动端 E2E）
OPEN_HX_REQUIRE_OCCT=1 python -m pytest -v
node --test tests/kernel.test.mjs
```

<p align="center">
  <img src="../assets/workbench_rnd_sweep.png" alt="R&D 物理边界与敏感性扫描工作台" width="430" />
  <img src="../assets/workbench_workshop_cam.png" alt="车间 AP214 STEP 与 6m 下料工作台" width="430" />
</p>
