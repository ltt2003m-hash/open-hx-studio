# OpenHX-Studio 工程物理与计算几何白皮书（简体中文）

**版本**: 1.0.0 · **跨端一致性**: Python (`src/open_hx/`) $\leftrightarrow$ Browser/Node ESM (`web/js/`) 误差 $\le 10^{-6}$

> **适用域与法定合规声明**：本仓库所有承压壁厚与最大允许工作压力（MAWP）校核均为**工程预估校核**，严禁替代法定压力容器设计签章、规范有限元应力分析或特种设备监督检验（ASME Sec VIII / GB/T 150 / TSG 21 / PED 2014/68/EU）。烟气空预器等设备严格守恒常微压 $< 0.1\text{ MPa}$ 设计压力与 $< 100\text{ kPa}$ 气侧压降红线。

---

## 1. 热工水力第一性原理求解内核

### 1.1 对数平均温差（LMTD）与效能–传热单元数（$\varepsilon$-NTU）

对于逆流、顺流与错流换热器：

$$\Delta T_{\text{lm}} = \frac{\Delta T_1 - \Delta T_2}{\ln(\Delta T_1 / \Delta T_2)}$$

当 $|\Delta T_1 - \Delta T_2| < 10^{-9}$ 时自动采用 L'Hôpital 连续极限 $\Delta T_{\text{lm}} \to \Delta T_1$。多管程及错流工况采用 **Bowman-Mueller-Nagle (1940)** 温差修正系数 $F$（`bowman_f_factor`，$Q = U A F \Delta T_{\text{lm,cf}}$），并在发生 $\Delta T_1 \le 0$ 或 $\Delta T_2 \le 0$（包括逆流温度交叉 $T_{h,\text{out}} \le T_{c,\text{in}}$）时触发热力学第二定律拦截（抛出 `ValueError`）。

对于两侧不混合错流（$N_r \ge 4$ 按 Kays & London 关联式）：

$$\varepsilon = 1 - \exp\!\left[\frac{\text{NTU}^{0.22}}{C_r}\left(\exp(-C_r\,\text{NTU}^{0.78}) - 1\right)\right], \quad C_r = \frac{C_{\min}}{C_{\max}}$$

### 1.2 IAPWS-IF97 Region 4 饱和蒸汽与 Buck (1981) 湿空气表冷模型

- **饱和蒸汽加热**：内置 **IAPWS-IF97 Region 4** 饱和压力–温度方程与汽化潜热 $h_{fg}(T)$。
- **湿空气饱和水蒸气分压**：采用 **Buck (1981)** 公式：
  $$P_{ws}(T) = 611.21 \exp\!\left[\left(18.678 - \frac{T}{234.5}\right)\left(\frac{T}{257.14 + T}\right)\right] \quad [\text{Pa}]$$
- **湿工况焓差法**：当壁温 $T_s < T_{\text{dp,in}}$ 时自动分解显热 $Q_s$ 与潜热 $Q_l$、计算冷凝水析出量（$\text{kg/h}$），并在迎面风速 $V_{\text{face}} > 2.6\text{ m/s}$ 时触发带水飞沫告警。

### 1.3 管程对流与粗糙管摩擦（`Gnielinski / Petukhov / Haaland / Colebrook`）

设管内径 $D_i = d_o - 2 t_w$，$\text{Re} = \frac{\rho u D_i}{\mu}$，$\text{Pr} = \frac{c_p \mu}{k}$，相对粗糙度 $\varepsilon / D_i$：

- **层流区（$\text{Re} < 2300$）**：
  $$f = \frac{64}{\max(10.0, \text{Re})}, \quad \text{Nu}_{\text{lam}} = 3.66 + \frac{0.0668\,\text{Gz}}{1 + 0.04\,\text{Gz}^{2/3}}, \quad \text{Gz} = \frac{D_i}{L_{\text{eff}}}\,\text{Re}\,\text{Pr}$$
- **过渡区（$2300 \le \text{Re} < 4000$）**：在层流锚点（$\text{Re}=2300$）与当前选定摩擦模型对应的湍流锚点（$\text{Re}=4000$）之间按 $\alpha = (\text{Re}-2300)/1700$ 线性光滑过渡。
- **湍流区（$\text{Re} \ge 4000$）**：
  - **Petukhov (1970)** 光滑管：$f = (0.790 \ln\text{Re} - 1.64)^{-2}$
  - **Haaland (1983)** 显式粗糙管：
    $$f = \left[-1.8 \log_{10}\!\left(\left(\frac{\varepsilon/D_i}{3.7}\right)^{1.11} + \frac{6.9}{\text{Re}}\right)\right]^{-2}$$
  - **Colebrook-White (1939)** 隐式粗糙管：以 Haaland 解为初值 $x_0 = 1/\sqrt{f_{\text{Haaland}}}$，执行 8 步 Newton-Raphson 迭代求解 $g(x) = x + 2\log_{10}\!\left(\frac{\varepsilon/D_i}{3.7} + \frac{2.51}{\text{Re}}x\right) = 0$。
  - **Gnielinski (1976)** 传热系数（可选入口段修正 $1 + (D_i/L_{\text{eff}})^{2/3}$）：
    $$\text{Nu} = \frac{(f/8)(\text{Re} - 1000)\text{Pr}}{1 + 12.7\sqrt{f/8}(\text{Pr}^{2/3} - 1)}$$

**物理适用域告警（`validity_warnings`）**：$2300 \le \text{Re} \le 5\times 10^6$（分别输出 `RE_LOW_LAMINAR`、$[2300,3000)$ `RE_TRANSITIONAL` 与 `RE_HIGH_OUT_OF_RANGE`），$0.5 \le \text{Pr} \le 2000$。同时按白名单材质施加管内经济/防冲刷流速上下限（紫铜 `Copper`: $0.6\text{–}1.8\text{ m/s}$、`304`: $0.8\text{–}3.0\text{ m/s}$、`316L`: $0.8\text{–}3.5\text{ m/s}$、`20#`: $0.8\text{–}2.8\text{ m/s}$、`09CrCuSb`: $0.8\text{–}2.8\text{ m/s}$）。

### 1.4 空气侧翅片管关联式（`Briggs-Young / Robinson-Briggs` 与 `Gray-Webb`）

- **默认螺旋/轧制翅片模式（`briggs_young`）**：
  - **Briggs & Young (1963)** 传热与 **Robinson & Briggs (1966)** 压降：
    $$\text{Nu}_d = 0.134\,\text{Re}_d^{0.681}\,\text{Pr}^{1/3}\left(\frac{s_f}{h_f}\right)^{0.200}\left(\frac{s_f}{t_f}\right)^{0.1134}, \quad f_{RB} = 9.465\,\text{Re}_d^{-0.316}\left(\frac{p_t}{d_o}\right)^{-0.927}\left(\frac{p_t}{p_{\text{diag}}}\right)^{0.515}$$
  - **适用域**：$1100 \le \text{Re}_d \le 18000$，$1.5 \le p_t/d_o \le 4.0$，$0.1 \le h_f/d_o \le 1.0$。
- **整体套片/板式翅片模式（`gray_webb`, Gray & Webb 1986）**：
  $$j_4 = 0.14\,\text{Re}_d^{-0.328}\left(\frac{p_t}{p_l}\right)^{-0.502}\left(\frac{s_f}{d_o}\right)^{0.0312}$$
  当 $N_r < 4$ 时乘以排数修正系数 $0.991\left[2.24\,\text{Re}_d^{-0.092}(N_r/4)^{-0.031}\right]^{0.607(4-N_r)}$；摩擦因子按翅片面积与光管基面凸加权组合（杜绝双重扣减翅片厚度）：
  $$f_f = 0.508\,\text{Re}_d^{-0.521}\left(\frac{p_t}{d_o}\right)^{1.318}, \quad f_t = 0.192\left(\frac{p_t}{d_o}\right)^{-0.40}\text{Re}_d^{-0.15}, \quad f = f_f\frac{A_{\text{fin}}}{A_{\text{tot}}} + f_t\left(1 - \frac{A_{\text{fin}}}{A_{\text{tot}}}\right)$$
  - **锁定基准核验点**：在 $d_o=16.0\text{ mm}, p_t=38.0\text{ mm}, p_l=33.0\text{ mm}, d_f=34.0\text{ mm}, p_f=2.5\text{ mm}, t_f=0.25\text{ mm}, N_r=4, \text{Re}_d=3000$ 下：$j_4 = 0.0088776$（`0.008878`），$f_f = 0.0245137$（`0.024514`），$f_t = 0.0408759$（`0.040876`）。
  - **适用域**：$500 \le \text{Re}_d \le 24700$，$1.97 \le p_t/d_o \le 2.55$，$1.70 \le p_l/d_o \le 2.58$，$0.08 \le s_f/d_o \le 0.64$。
- **翅片效率与接触热阻**：采用 **Schmidt (1949)** 环形翅片效率，并对 6 种白名单成型工艺计入差异化接触热阻。

---

## 2. Bell-Delaware 壳程热工水力模型

严格依据 **Bell (1963)** / **Taborek (1983)**（*HEDH* 与 Serth *Process Heat Transfer* Table 5.2）实现，覆盖 $30^\circ$ 正三角、$45^\circ$ 转角正方形与 $90^\circ$ 正方形排管：

- **理想管束与横流面积 $S_m$**：按 Taborek 5 段分段 $\text{Re}_s$ 幂律系数计算理想 Colburn 因子 $j_i$ 与摩擦因子 $f_i$，求得 $h_{\text{id}} = j_i c_p G_s \text{Pr}_s^{-2/3}(\mu_s/\mu_w)^{0.14}$。
- **五项传热修正因子**：
  - $J_c$：折流板缺口几何修正（$0.55 + 0.72 F_c$）；
  - $J_l$：管–折流板间隙（$S_{tb}$）与壳–折流板间隙（$S_{sb}$）旁路漏流修正；
  - $J_b$：管束外缘（$D_s - D_{\text{otl}}$）与分程隔板通道旁路修正，计入防冲/密封条对数 $N_{ss}^+$；
  - $J_s$：进出口不等折流板间距（$L_{bi}, L_{bo}$）端部修正；
  - $J_r$：低雷诺数（$\text{Re}_s \in [20, 100]$）层流温度梯度修正。
  - 最终壳程传热系数：$h_s = h_{\text{id}} J_c J_l J_b J_s J_r$。
- **三项压降修正因子（$R_l, R_b, R_s$）**：
  $$\Delta P_s = \left[(N_b - 1)\Delta P_{bi} R_b + N_b \Delta P_{wi}\right] R_l + 2\Delta P_{bi}\left(1 + \frac{N_{cw}}{N_{cc}}\right) R_b R_s$$
- **适用域告警**：$10 \le \text{Re}_s \le 10^5$，$0.5 \le \text{Pr}_s \le 1000$，$1.20 \le p_t/d_o \le 2.50$，$15\% \le B_c \le 45\%$，$0.2 D_i \le L_{bc} \le 1.0 D_i$。

---

## 3. TEMA / Connors 流致振动与折流窗跨距联动

依据 **TEMA RGP-RCB-4.53** 与 **Connors (1970)** 流体弹性失稳准则：

- **附加质量与有效线密度**：$m_{\text{eff}} = m_{\text{tube}} + m_{\text{fluid}} + C_m \rho_s \frac{\pi}{4} d_o^2$，其中 $C_m = \frac{(D_e/d_o)^2+1}{(D_e/d_o)^2-1}$。
- **固有频率与 $2 L_{bc}$ 折流窗跨距校核**：
  $$f_n = \frac{\lambda_1^2}{2\pi L_{\text{span}}^2}\sqrt{\frac{E I}{m_{\text{eff}}}}$$
  开启 `eval_baffle_window=True` 时，除核算内部跨距 $L_{bc}$ 外，**强制同时校核折流窗区无支撑跨距 $2 L_{bc}$（两端简支 $\lambda_1^2 = 9.8696$）**，并取控制性的最小 $f_n$ 与最低临界流速 $V_{\text{crit}}$。
- **失稳判定与涡激共振**：$V_{\text{crit}} = K_c f_n d_o \sqrt{\frac{m_{\text{eff}}\delta_n}{\rho_s d_o^2}}$（$K_c=2.4$），$R_{FE} = V_{\text{gap}}/V_{\text{crit}}$（$<0.70$ `PASS`、$[0.70,0.85)$ `WARN`、$\ge 0.85$ `FAIL`）；当卡门涡街脱落频率与固有频率比 $f_{vs}/f_n \in [0.5, 1.5]$ 时触发 `VORTEX_RESONANCE_RISK` 告警。

---

## 4. 多酸露点腐蚀与白名单选材矩阵

- **硫酸露点**：并行计算 **Verhoff-Banchero (1974)**、**Okkes (1987)** 与 **ZareNezhad (2009)** 露点温度；
- **盐酸露点与氯离子点蚀**：集成 **Kiang (1981)** $\text{HCl}$ 露点及水侧 $\text{Cl}^- > 50\text{ ppm}$ 点蚀判据；
- **R4 强制白名单（严格 5 材质 + 6 工艺）**：
  - 允许材质：`Copper`（紫铜 / `TP2`，$T_{\max}=220^\circ\text{C}$）、`304`（$T_{\max}=420^\circ\text{C}$）、`316L`（$T_{\max}=450^\circ\text{C}$）、`20#`（20#碳钢，$T_{\max}=380^\circ\text{C}$）、`09CrCuSb`（ND钢，$T_{\max}=400^\circ\text{C}$）。
  - 允许翅片工艺：`tension_wound`（缠绕）、`plate_collar`（套片）、`g_embedded`（镶嵌）、`integral_rolled`（整体轧制）、`hf_welded`（高频焊）、`brazed`（钎焊）。
  - 其余非白名单合金（如轻合金及特种耐蚀合金等）一律直接抛出 `ValueError` / `Error` 拦截。

---

## 5. ASME Sec VIII Div.1 / GB/T 150 薄壁承压预校核与红线拦截

- **温度分段线性插值许用应力 $S(T)$**：内置上述 5 种白名单材质从 $20^\circ\text{C}$ 到各自最高许用温度 $T_{\max}$ 的分段线性许用应力表，越界温度直接报错拦截。
- **双标准薄膜壁厚与 MAWP 公式**：
  - `ASME_VIII_DIV1`：筒体（UG-27）$t_{\text{req}} = \frac{P R_i}{S E - 0.6 P} + CA$；2:1 椭圆封头（UG-32）$t_{\text{req}} = \frac{P D_i}{2 S E - 0.2 P} + CA$；平盖（UG-34）$t_{\text{req}} = D_i\sqrt{\frac{0.33 P}{S E}} + CA$。
  - `GB_T_150`：中径公式 $t_{\text{req}} = \frac{P D_i}{2 S E - P} + CA$；2:1 椭圆封头 $t_{\text{req}} = \frac{P D_i}{2 S E - 0.5 P} + CA$。
- **烟气空预器 `<0.1 MPa` 与 `<100 kPa` 双重硬红线**：当 `equipment_type == "preheater"` 时，只要设计压力 $\ge 0.1\text{ MPa}$ **或** 气体压降 $\ge 100\text{ kPa}$，内核直接拒绝求解并报错。

---

## 6. 零依赖 ISO 10303-21 (AP214) B-Rep STEP 与车间制造包

### 6.1 分半圆柱解析 B-Rep 实体建模与拓扑自检

无需任何第三方 CAD 内核（纯 Python 标准库与纯浏览器 JS ESM），生成严格符合 ISO 10303-21 AP214 的真三维 B-Rep `.step` 文件：
- 将每个圆柱体沿 $\theta \in [0,\pi]$ 与 $[\pi,2\pi]$ 分解为两段解析 `CYLINDRICAL_SURFACE`（外表面 `same_sense = .T.`，内孔/螺栓孔 `same_sense = .F.`），彻底规避整圆自交拓扑缺陷；
- 各独立零件（芯体包络、左右集箱、安装槽钢、法兰盘）各自输出为独立的 `MANIFOLD_SOLID_BREP` / `CLOSED_SHELL`；
- 内置 `validate_step_ap214` 校验器逐壳检验：`EDGE_CURVE` 严格 `1 .T. + 1 .F.` 配对、广义欧拉-庞加莱不变量 $V - E + F - R = 2(S - G)$、顶点到曲线/曲面几何残差 $< 10^{-5}\text{ mm}$ 与有符号体积 $> 0$。
- 与严格 **AutoCAD R12 (`AC1009`)** `.dxf`（仅含 `"0"` 图层）及 100% 2-流形水密 `.stl` 协同并存。

### 6.2 车间直接交付能力

1. **6m 定尺一维最优下料排料**：支持混排、锯缝（$4.0\text{ mm}$）、可回用余料阈值（$\ge 300\text{ mm}$）及超 6m 管对接焊自动分段提示（`SPLICE_BUTT_WELD_REQUIRED`）。
2. **焊材消耗与 TIG/SAW WPS 工艺卡**：针对不锈钢与碳钢/ND 钢异种金属接头（`304`/`316L` $\leftrightarrow$ `20#`/`09CrCuSb`）强制指定 `ER309L` 过渡焊材并输出稀释率与预热/层间温度控制要点，检验声明固定标注 `"按合同约定"`。
3. **CNC 钻孔 G-Code（`.nc`）**：盘片边界与孔距干涉检验、按白名单材质自动匹配转速与进给、Fanuc `G83` 深孔啄钻/`G81` 浅孔循环，以及 NN + 2-opt 最短空行程刀路优化。
4. **双模式试压保压记录表 & 现场卡尺检具卡**：覆盖水压试验（含不锈钢 $\text{Cl}^- \le 25\text{ mg/L}$ 限制）与常微压气密/煤油渗透试验，以及管板/折流板孔径、法兰与外框 `A×B×C×D` GO/NO-GO 检具卡。
