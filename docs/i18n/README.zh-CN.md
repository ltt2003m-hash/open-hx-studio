# OpenHX-Studio（简体中文）

**工业换热器确定性物理求解内核 · Bell-Delaware 与 TEMA 流致振动 · 零依赖 ISO 10303-21 AP214 真 3D `.step` · 车间 CAM 工艺包 · 纯浏览器 3D 工作台**

[![CI](https://github.com/ltt2003m-hash/open-hx-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/ltt2003m-hash/open-hx-studio/actions/workflows/ci.yml)
[![Live Web Workbench](https://img.shields.io/badge/Web_Workbench-GitHub_Pages-0ea5e9)](https://ltt2003m-hash.github.io/open-hx-studio/)
[![STEP AP214](https://img.shields.io/badge/CAD_B--Rep-ISO_10303--21_AP214-10b981)](../WHITEPAPER_ZH.md)
[![MCP Stdio](https://img.shields.io/badge/AI_Agent-Local_MCP_JSON--RPC_2.0-8b5cf6)](../../src/open_hx/mcp_server.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](../../LICENSE)

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

[工程物理白皮书（中文）](../WHITEPAPER_ZH.md) · [Physics Whitepaper (EN)](../WHITEPAPER_EN.md) · [5 组可复现工程案例](../CASE_STUDIES.md) · [系统架构说明](../ARCHITECTURE.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../assets/workbench_procurement.png" alt="OpenHX-Studio 零 CDN 三维换热器工作台" width="880" />
  </a>
  <br />
  <sub>纯浏览器零 CDN 3D WebGL 工作台（EN / 中文 · SI ↔ IP）· <a href="https://ltt2003m-hash.github.io/open-hx-studio/">在线启动工作台</a> · <a href="../../web/assets/demo/open_hx_studio_demo.gif">查看动态演示 GIF</a></sub>
</p>

---

## 三种角色无缝协同工作台

1. **普通采购极速选型模式（零技术门槛）**：内置 5 键典型工业工况预设、4 项红绿灯结论卡、DN15–DN600 五国法兰卡尺反查与防偷工减料裸芯干重审计，支持一键导出纯离线 `.JSON`/`.TXT` 询价规格包。
2. **工程研发试验模式（R&D Physics Sweep）**：完整 **Bell-Delaware** 壳程求解、**Gnielinski / Petukhov / Haaland / Colebrook** 管程换热与压降、**Briggs-Young / Gray-Webb** 空气侧关联式、**TEMA / Connors** 流致振动（含 $2 L_{bc}$ 折流窗跨距联动）、**ASME Sec VIII Div.1 / GB/T 150** 薄壁承压预校核（显式标注非替代法定压力容器设计签章），以及带可行域约束的参数敏感性扫描与试验数据对标。
3. **车间现场制造工艺包（Workshop CAM）**：纯标准库/纯浏览器直出严格符合 **ISO 10303-21 AP214** 的真三维 B-Rep `.step` 实体、严格 `AC1009` R12 `.dxf`、2-流形水密 `.stl`、6m 定尺 1D 最优下料排料表、含异种钢 `ER309L` 过渡焊材的 TIG/SAW 工艺卡（WPS）、NN+2-opt 刀路优化的 Fanuc `G83`/`G81` CNC 钻孔 `.nc` 程序、双模式试压记录表与卡尺 GO/NO-GO 检具卡。

- **在线免安装 Web 工作台**：[https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/)
- **仓库状态看板**：[https://ltt2003m-hash.github.io/open-hx-studio/telemetry.html](https://ltt2003m-hash.github.io/open-hx-studio/telemetry.html)

---

## 快速安装与使用

```bash
pip install git+https://github.com/ltt2003m-hash/open-hx-studio.git

# 翅片管热工核查与 6m 裸芯重量审计
open-hx rate --length 1500 --height 900 --rows 4 --tube-mat 304 --fin-mat 304 --fin-bond hf_welded --steam-gauge 0.40
open-hx weight --length 1500 --height 900 --rows 4 --tube-mat 304 --fin-mat 304

# 管壳式 Bell-Delaware 壳程、TEMA 流致振动与 GB/T 150 预校核
open-hx shellside --di 500 --tube-od 25 --tube-pitch 32 --baffle-spacing 250 --n-baffles 10 --mass-flow 18
open-hx vibration --tube-od 25 --tube-wall 2 --tube-pitch 32 --span 250 --velocity 0.572 --eval-baffle-window
open-hx pressure-check --standard GB_T_150 --material 09CrCuSb --pressure 0.05 --temp 180 --shell-id 1200 --shell-thk 6 --equipment-type preheater --dp-kpa 0.0757

# 零依赖导出 AP214 .step、异种钢 WPS 与 CNC 钻孔 .nc
open-hx export-step --target coil --out coil.step
open-hx wps --tube-mat 304 --shell-mat 20# --tube-od 25 --tube-count 152 --process TIG --format txt
open-hx gcode --dn 100 --standard GOST --plate-thk 20 --material 304 --format nc --out flange_drill.nc
```

### 本地零依赖 MCP 服务端（`open-hx mcp`）

```json
{
  "mcpServers": {
    "open-hx-studio": {
      "command": "open-hx",
      "args": ["mcp"]
    }
  }
}
```

---

## R4 强制白名单与合规红线

- **严选 5 种白名单材质**：`Copper`（紫铜/`TP2`）、`304`、`316L`、`20#`（20#碳钢）、`09CrCuSb`（ND钢）；所有非白名单合金（如轻合金及特种耐蚀合金等）均会被确定性拒绝。
- **严选 6 种翅片成型工艺**：`缠绕`（`tension_wound`）、`套片`（`plate_collar`）、`镶嵌`（`g_embedded`）、`整体轧制`（`integral_rolled`）、`高频焊`（`hf_welded`）、`钎焊`（`brazed`）。
- **常微压与预热器压降双红线**：烟气空预器严格拦截设计压力 $\ge 0.1\text{ MPa}$ 或气侧压降 $\ge 100\text{ kPa}$；WPS 与试压文件统一标注 `"按合同约定"`。
- **双端验证命令**：
  ```bash
  python -m pytest -v
  node --test tests/kernel.test.mjs
  ```

<p align="center">
  <img src="../assets/workbench_rnd_sweep.png" alt="R&D 物理边界与敏感性扫描工作台" width="430" />
  <img src="../assets/workbench_workshop_cam.png" alt="车间 AP214 STEP 与 6m 下料工作台" width="430" />
</p>
