# OpenHX-Studio 工程物理与计算几何白皮书（简体中文）

**版本**: 1.1.0 · **跨端一致性**: Python (`src/open_hx/`) $\leftrightarrow$ Browser/Node ESM (`web/js/`) 误差 $\le 10^{-6}$ · **真 B-Rep 验货**: OpenCASCADE (`OCP 8.0.1`) `BRepCheck_Analyzer: VALID`

> **适用域与法定合规声明**：本仓库所有承压壁厚与最大允许工作压力（MAWP）校核均为 **ENGINEERING PRE-ESTIMATE ONLY — DOES NOT REPLACE STATUTORY PRESSURE VESSEL DESIGN STAMP（仅供工程预估校核参考，严禁替代法定压力容器设计签章、规范有限元应力分析或特种设备监督检验 ASME Sec VIII / GB/T 150 / TSG 21 / PED 2014/68/EU）**。仅含内压薄膜预估，未含外压/真空失稳、开孔补强与疲劳校核；烟气空预器等设备严格守恒常微压 $< 0.1\text{ MPa}$ 设计压力与 $< 100\text{ kPa}$ 气侧压降红线。

---

## 1. 变温物性与第一性原理热工水力求解内核

### 1.1 权威变温物性模型（`fluid_props.py` & `hx_kernel.mjs`）

OpenHX-Studio v1.1.0 全面淘汰固定常数物性近似（如固定空气 `cp=1006, Pr=0.71`），接入随温度/压力变化的标准物性方程：

- **水与饱和蒸汽 — IAPWS-IF97 Region 1 & Region 4**：
  - **Region 4**（$0.01\text{–}373.946^\circ\text{C}$）：精确饱和压力 $P_{\text{sat}}(T)$、$T_{\text{sat}}(P)$、Clapeyron 潜热 $h_{fg}(T)$ 与饱和汽液密度。
  - **Region 1**（$0\text{–}350^\circ\text{C}$, $0.1\text{–}25\text{ MPa}$）：完整 34 项无量纲 Gibbs 自由能 $\gamma(\pi, \tau)$ 求解压缩液态水比容 $v(P,T)$、密度 $\rho(P,T)$、焓 $h(P,T)$ 与定压比热 $c_p(P,T)$（$T=300\text{ K}, P=3\text{ MPa}$ 验证点 $\rho = 997.85294\text{ kg/m}^3$、$c_p = 4.173012\text{ kJ/(kg}\cdot\text{K)}$ 与 IAPWS Table 5 误差 `0.00000%`），配合 IAPWS 粘度与导热系数关联式。
- **乙二醇-水溶液（`0–60 wt%`, `-35..120 °C`）— ASHRAE Fundamentals (2021) Ch. 31 / Melinder (2010)**：内置冰点曲线与 $T_{\text{fluid}} \le T_{\text{freeze}} + 2^\circ\text{C}$ 防冻硬拦截/告警。
- **湿空气与干空气 — ASHRAE Fundamentals (2021) Ch. 1 + Hyland & Wexler (1983)**：采用 Hyland-Wexler 饱和水蒸气分压、NASA/ASHRAE 多项式 $c_{p,a}(T)$、Sutherland 粘度 $\mu_a(T)$、Eucken/ASHRAE 导热系数 $k_a(T)$ 与实时变温 $\text{Pr}_a(T)$。

### 1.2 LMTD、Bowman $F$ 与 Shah & Sekulić 多排解析 $\varepsilon$-NTU

- 对数平均温差在 $|\Delta T_1 - \Delta T_2| < 10^{-9}$ 时采用 L'Hôpital 极限，发生温度交叉直接抛出 `ValueError`。
- 多排交叉逆流（`cross_counterflow`）全面升级为 **Shah & Sekulić (2003) Ch. 3 Table 3.3** 精确 1/2/3/4 排混合与非混合解析公式（彻底替代无依据经验倍率）。

### 1.3 管内对流与风侧关联式（`Wang 2000` / `Gray-Webb` / `Briggs-Young`）

- **管内**：**VDI Heat Atlas (2010) Ch. G1 / Gnielinski (1976)** 配 **Petukhov / Haaland / Colebrook-White**（8 步 Newton-Raphson）。
- **风侧**：新增 **Wang, Chi & Chang (2000)** (*Int. J. Heat Mass Transfer* 43: 2693–2700, Eqs. 10–18) 平直翅片通用 $j/f$ 关联式（`air_correlation="wang_2000"`），与 **Gray & Webb (1986)**、**Briggs & Young (1963) / Robinson & Briggs (1966)** 并行支持；**Schmidt (1949)** 环形翅片效率联动变温 $k_{\text{fin}}(T)$ 与 6 种翅片结合工艺接触热阻。

### 1.4 耦合守恒审计（`conservation_audit`）

每次耦合求解自动输出第一定律能量平衡误差（$\epsilon_{\text{1st}} \le 10^{-6}$）、第二定律最小温差与熵产率（$\Delta T_{\min} > 0, \dot{S}_{\text{gen}} \ge 0$）、干空气/凝结水质量守恒与压降正定性判定。

---

## 2. 壳程与流致振动（Bell-Delaware / Kern / Pettigrew & Taylor）

- **壳程对比**：除完整的 **Bell-Delaware / Taborek (1983)**（5 项传热因子 $J_c, J_l, J_b, J_s, J_r$ + 3 项压降因子 $R_l, R_b, R_s$）外，新增经典 **D.Q. Kern (1950)** 模型（`calc_shellside_kern`）。
- **流致振动**：在 **TEMA RGP-RCB-4.53** 与 **Connors (1970)** 基础上引入 **Pettigrew & Taylor (1991, 1994)** 阻尼分解（结构阻尼 $\delta_s$ + 液体黏性阻尼 $\delta_v$ + 挤压膜阻尼 $\delta_{sf}$），校核内部跨距 $L_{bc}$ 与折流窗 $2 L_{bc}$ 跨距、Connors ($K_c=2.4$) / Pettigrew ($K_c=3.0$) 临界流速、涡激频率比 $f_{vs}/f_n$ 与声学驻波频率 $f_{ac}$。

---

## 3. 13 材质全球工业库与一键 `Strict 5-Alloy Shop Mode`

- **多酸露点交叉验证**：并行计算 **Verhoff-Banchero (1974)**、**Okkes (1987)** 与 **ZareNezhad (2009)**，输出共识露点 `h2so4_consensus_c` 与模型离散带宽 `h2so4_spread_c`（$>12^\circ\text{C}$ 触发告警），并联动 **Kiang (1981)** HCl 露点。
- **13 材质全球工业库（开源默认 `strict_5alloy_mode=False`）**：完整收录 `Copper`, `304`, `316L`, `20#`, `09CrCuSb`, `Al1060`, `Al1100`, `Al3003`, `TA2`, `2205`, `Hastelloy C-276`, `Inconel 625`, `CuNi 90/10` 的权威标准出处、密度 $\rho$、$T_{\max}$、温度相关 $k(T), E(T), \alpha(T), S(T)$ 曲线及氯离子/海水/硫酸/氟化物耐蚀边界。
- **一键 `Strict 5-Alloy Shop Mode`（`strict_5alloy_mode=True` / `--strict-5alloy` / Web 顶部开关）**：立即锁定为车间 5 材质（`Copper`, `304`, `316L`, `20#`, `09CrCuSb`），任何非 5 材质均触发 `STRICT_5ALLOY_SHOP_MODE_VIOLATION` 拦截。

---

## 4. 真实 OCCT (OCP 8.0.1) B-Rep 实体实测与车间制造包

本仓纯 Python 与浏览器 ESM 导出的分半圆柱解析 AP214 `.step`（无任何样条近似）均已通过真实 OpenCASCADE Technology 内核（`cadquery-ocp 8.0.1`）实测：

<p align="center">
  <img src="assets/occt_coil_flanged_solid.png" alt="真 OCCT 8.0.1 7 实体带法兰盘管 B-Rep 实测图" width="430" />
  <img src="assets/occt_flange_section_cut.png" alt="真 OCCT BRepAlgoAPI_Cut 半剖装配对比图" width="430" />
</p>

- **五国 DN15–DN600 全量 160 片法兰**：`BRepCheck_Analyzer(shape, True).IsValid() == True` 100% 通过，解析体积最大相对误差 **`1.383e-15`**。
- **7 实体带法兰盘管（修复法兰孔圆心平移后）**：`7` 个独立 `TopAbs_SOLID`（`0` 游离壳），体积 `284,184,096.00 mm³`（误差 `4.19e-16`），`BRepAdaptor_Surface` 精确识别全部 **`18` 个同轴圆柱孔**（`2` 主通径 + `16` 螺栓孔）。
- **布尔半剖装配验证（`BRepAlgoAPI_Cut`, $22.5^\circ$ 剖面）**：精准切穿对角螺栓孔，实测 GOST DN100 (`264,152.96 mm³`) 与 EN DN100 (`281,235.37 mm³`) 严格等于全实体的 `50.00%`，并清晰揭示 `+5.0 mm` 外径卡尺差异。
- **14/14 权威文献基准实测**：全部 14 组算例（`BM-01` .. `BM-14`）在 Python 与浏览器 ESM 中 100% 通过，最大相对误差 **`0.02599%`**（明细见 [CASE_STUDIES.md](CASE_STUDIES.md)）。
