# OpenHX-Studio Engineering & Physics Whitepaper (English)

**Version**: 1.0.0 · **Kernel Parity**: Python (`src/open_hx/`) $\leftrightarrow$ Browser/Node ESM (`web/js/`) $\le 10^{-6}$

> **Scope & Statutory Disclaimer**: All pressure-retaining calculations in OpenHX-Studio are **engineering pre-estimates only** and MUST NOT replace statutory pressure-vessel design stamps, certified finite-element analysis, or notified-body inspection (ASME Sec VIII / GB/T 150 / TSG 21 / PED 2014/68/EU). Atmospheric/micro-pressure preheaters are strictly bounded to $< 0.1\text{ MPa}$ design pressure and $< 100\text{ kPa}$ gas-side pressure drop.

---

## 1. Thermo-Hydraulic Solver Architecture

### 1.1 Log-Mean Temperature Difference (LMTD) & Effectiveness-NTU

For counterflow, parallel-flow, and crossflow heat exchangers:

$$\Delta T_{\text{lm}} = \frac{\Delta T_1 - \Delta T_2}{\ln(\Delta T_1 / \Delta T_2)}$$

With numerical L'Hôpital continuity when $|\Delta T_1 - \Delta T_2| < 10^{-9}$ ($\Delta T_{\text{lm}} \to \Delta T_1$). Multi-pass / crossflow duties apply the **Bowman-Mueller-Nagle (1940)** $F$-factor correction (`bowman_f_factor`, $Q = U A F \Delta T_{\text{lm,cf}}$), with Second-Law temperature-cross trapping (`ValueError`) whenever $\Delta T_1 \le 0$ or $\Delta T_2 \le 0$ (including $T_{h,\text{out}} \le T_{c,\text{in}}$ in counterflow).

For unmixed–unmixed crossflow ($N_r \ge 4$ approximated via Kays & London / Incropera):

$$\varepsilon = 1 - \exp\!\left[\frac{\text{NTU}^{0.22}}{C_r}\left(\exp(-C_r\,\text{NTU}^{0.78}) - 1\right)\right], \quad C_r = \frac{C_{\min}}{C_{\max}}$$

### 1.2 IAPWS-IF97 Region 4 Saturated Steam & Buck (1981) Wet-Coil Psychrometrics

- **Saturated Steam**: Uses **IAPWS-IF97 Region 4** quadratic saturation pressure–temperature correlation ($T_{\text{sat}}(P)$, $P_{\text{sat}}(T)$) and enthalpy of vaporization $h_{fg}(T)$ for dry saturated steam heating coils.
- **Humid Air Saturation Vapor Pressure**: **Buck (1981)** enhanced Magnus formulation over liquid water:
  $$P_{ws}(T) = 611.21 \exp\!\left[\left(18.678 - \frac{T}{234.5}\right)\left(\frac{T}{257.14 + T}\right)\right] \quad [\text{Pa}]$$
- **Wet-Coil Enthalpy Potential**: Splits total cooling duty into sensible ($Q_s$) and latent ($Q_l$) components when tube surface temperature $T_s < T_{\text{dp,in}}$, computing condensate mass flow $\dot{m}_{\text{cond}}$ ($\text{kg/h}$) and triggering a droplet carryover warning whenever face velocity $V_{\text{face}} > 2.6\text{ m/s}$.

### 1.3 Tube-Side Convection & Rough-Pipe Friction (`Gnielinski / Petukhov / Haaland / Colebrook`)

Let $D_i = d_o - 2 t_w$, $\text{Re} = \frac{\rho u D_i}{\mu}$, $\text{Pr} = \frac{c_p \mu}{k}$, and relative roughness $\varepsilon / D_i$:

- **Laminar ($\text{Re} < 2300$)**:
  $$f = \frac{64}{\max(10.0, \text{Re})}, \quad \text{Nu}_{\text{lam}} = 3.66 + \frac{0.0668\,\text{Gz}}{1 + 0.04\,\text{Gz}^{2/3}}, \quad \text{Gz} = \frac{D_i}{L_{\text{eff}}}\,\text{Re}\,\text{Pr}$$
- **Transitional ($2300 \le \text{Re} < 4000$)**: Linear blend $\alpha = (\text{Re} - 2300)/1700$ between the laminar anchor ($\text{Re}=2300$) and the turbulent anchor ($\text{Re}=4000$) evaluated with the active friction model.
- **Turbulent ($\text{Re} \ge 4000$)**:
  - **Petukhov (1970)** smooth pipe: $f = (0.790 \ln\text{Re} - 1.64)^{-2}$
  - **Haaland (1983)** explicit rough pipe:
    $$f = \left[-1.8 \log_{10}\!\left(\left(\frac{\varepsilon/D_i}{3.7}\right)^{1.11} + \frac{6.9}{\text{Re}}\right)\right]^{-2}$$
  - **Colebrook-White (1939)** implicit rough pipe: 8 Newton–Raphson iterations on $g(x) = x + 2\log_{10}\!\left(\frac{\varepsilon/D_i}{3.7} + \frac{2.51}{\text{Re}}x\right) = 0$ ($x = 1/\sqrt{f}$), seeded at $x_0 = 1/\sqrt{f_{\text{Haaland}}}$.
  - **Gnielinski (1976)** Nusselt number (optional developing-flow factor $1 + (D_i/L_{\text{eff}})^{2/3}$):
    $$\text{Nu} = \frac{(f/8)(\text{Re} - 1000)\text{Pr}}{1 + 12.7\sqrt{f/8}(\text{Pr}^{2/3} - 1)}$$

**Applicability Bounds (`validity_warnings`)**: $2300 \le \text{Re} \le 5\times 10^6$ (warns `RE_LOW_LAMINAR` $<2300$, `RE_TRANSITIONAL` $[2300,3000)$, `RE_HIGH_OUT_OF_RANGE` $>5\times 10^6$), $0.5 \le \text{Pr} \le 2000$. Tube-side erosion/fouling velocity bounds are enforced per whitelist alloy (`Copper`: $0.6\text{–}1.8\text{ m/s}$, `304`: $0.8\text{–}3.0\text{ m/s}$, `316L`: $0.8\text{–}3.5\text{ m/s}$, `20#`: $0.8\text{–}2.8\text{ m/s}$, `09CrCuSb`: $0.8\text{–}2.8\text{ m/s}$).

### 1.4 Air-Side Finned-Tube Correlations (`Briggs-Young / Robinson-Briggs` & `Gray-Webb`)

- **Default (`briggs_young`)**:
  - **Briggs & Young (1963)** heat transfer for circular/tension-wound/extruded finned tubes:
    $$\text{Nu}_d = 0.134\,\text{Re}_d^{0.681}\,\text{Pr}^{1/3}\left(\frac{s_f}{h_f}\right)^{0.200}\left(\frac{s_f}{t_f}\right)^{0.1134}$$
  - **Robinson & Briggs (1966)** friction & pressure drop across $N_r$ tube rows:
    $$f_{RB} = 9.465\,\text{Re}_d^{-0.316}\left(\frac{p_t}{d_o}\right)^{-0.927}\left(\frac{p_t}{p_{\text{diag}}}\right)^{0.515}, \quad \Delta P_a = 2 f_{RB} N_r \rho_{\text{air}} u_{\max}^2$$
  - **Applicability Bounds**: $1100 \le \text{Re}_d \le 18000$, $1.5 \le p_t/d_o \le 4.0$, $0.1 \le h_f/d_o \le 1.0$.
- **Plate/Collar Fin Mode (`gray_webb`, Gray & Webb 1986)**:
  $$j_4 = 0.14\,\text{Re}_d^{-0.328}\left(\frac{p_t}{p_l}\right)^{-0.502}\left(\frac{s_f}{d_o}\right)^{0.0312}$$
  For $N_r < 4$:
  $$j_N = j_4 \cdot 0.991 \left[2.24\,\text{Re}_d^{-0.092}\left(\frac{N_r}{4}\right)^{-0.031}\right]^{0.607(4 - N_r)}$$
  Convex area-weighted Fanning friction factor (no double fin-thickness deduction):
  $$f_f = 0.508\,\text{Re}_d^{-0.521}\left(\frac{p_t}{d_o}\right)^{1.318}, \quad f_t = 0.192\left(\frac{p_t}{d_o}\right)^{-0.40}\text{Re}_d^{-0.15}$$
  $$f = f_f\frac{A_{\text{fin}}}{A_{\text{tot}}} + f_t\left(1 - \frac{A_{\text{fin}}}{A_{\text{tot}}}\right), \quad \Delta P_a = f\left(\frac{A_{\text{tot}}}{A_{\min}}\right)\frac{\rho_{\text{air}} u_{\max}^2}{2}$$
  - **Locked Benchmark Reference**: At $d_o=16.0\text{ mm}, p_t=38.0\text{ mm}, p_l=33.0\text{ mm}, d_f=34.0\text{ mm}, p_f=2.5\text{ mm}, t_f=0.25\text{ mm}, N_r=4, \text{Re}_d=3000$: $j_4 = 0.0088776$ ($0.008878$), $f_f = 0.0245137$ ($0.024514$), $f_t = 0.0408759$ ($0.040876$).
  - **Applicability Bounds**: $500 \le \text{Re}_d \le 24700$, $1.97 \le p_t/d_o \le 2.55$, $1.70 \le p_l/d_o \le 2.58$, $0.08 \le s_f/d_o \le 0.64$.
- **Fin Efficiency**: **Schmidt (1949)** annular-fin efficiency $\eta_f = \frac{\tanh(m r_o \phi)}{m r_o \phi}$ with $\phi = (R_{eq}/r_o - 1)[1 + 0.35\ln(R_{eq}/r_o)]$, explicitly accounting for bond contact resistance across the 6 whitelisted bonding processes (`integral_rolled`, `hf_welded`, `brazed`, `g_embedded`, `plate_collar`, `tension_wound`).

---

## 2. Bell-Delaware Shell-Side Solver

Implemented per **Bell (1963)** / **Taborek (1983)** (*Heat Exchanger Design Handbook* & Serth *Process Heat Transfer*, Table 5.2) for $30^\circ$ triangular, $45^\circ$ rotated square, and $90^\circ$ square layouts:

- **Crossflow Area & Ideal Bank**:
  $$S_m = \begin{cases} L_{bc}\left[(D_s - D_{\text{otl}}) + \frac{D_{\text{otl}} - d_o}{p_t}(p_t - d_o)\right] & 30^\circ, 90^\circ \\ L_{bc}\left[(D_s - D_{\text{otl}}) + \frac{D_{\text{otl}} - d_o}{p_n}\cdot 2(p_t - d_o)\right] & 45^\circ \end{cases}$$
  $$G_s = \frac{\dot{m}_s}{S_m}, \quad \text{Re}_s = \frac{d_o G_s}{\mu_s}, \quad a = \frac{a_3}{1 + 0.14\,\text{Re}_s^{a_4}}, \quad j_i = a_1\left(\frac{1.33}{p_t/d_o}\right)^a \text{Re}_s^{a_2}$$
  $$b = \frac{b_3}{1 + 0.14\,\text{Re}_s^{b_4}}, \quad f_i = b_1\left(\frac{1.33}{p_t/d_o}\right)^b \text{Re}_s^{b_2}, \quad h_{\text{id}} = j_i c_p G_s \text{Pr}_s^{-2/3}\left(\frac{\mu_s}{\mu_w}\right)^{0.14}$$
- **Heat-Transfer Correction Factors ($J_c, J_l, J_b, J_s, J_r$)**:
  - **Baffle Cut ($J_c$)**: $J_c = 0.55 + 0.72 F_c$, where $F_c = 1 - \frac{1}{\pi}(\theta_{\text{ctl}} - \sin\theta_{\text{ctl}})$.
  - **Leakage ($J_l$)**: Combines tube-to-baffle area $S_{tb}$ and shell-to-baffle area $S_{sb}$ via $r_s = S_{sb}/(S_{sb}+S_{tb})$ and $r_{lm} = (S_{sb}+S_{tb})/S_m$:
    $$J_l = 0.44(1 - r_s) + (1 - 0.44(1 - r_s))\exp(-2.2 r_{lm})$$
  - **Bundle Bypass ($J_b$)**: Accounts for shell-to-OTL clearance and multi-pass partition lanes ($w_{\text{lane}}$) mitigated by sealing strip pairs $N_{ss}^+ = N_{ss}/N_{cc}$:
    $$J_b = \exp\!\left(-C_{bh} F_{bp}\left(1 - (2 N_{ss}^+)^{1/3}\right)\right) \quad (N_{ss}^+ < 0.5)$$
  - **End-Zone Spacing ($J_s$)**: Accounts for unequal inlet/outlet baffle spacings ($L_{bi}, L_{bo}$) with exponent $n_s = 0.6$ ($\text{Re}_s \ge 100$) or $1/3$ ($\text{Re}_s < 100$).
  - **Laminar Gradient ($J_r$)**: $J_r = 1.0$ for $\text{Re}_s \ge 100$, linearly blended to $J_{r,20} = \min(1.0, (10 / ((N_b + 1) N_c))^{0.18})$ across $\text{Re}_s \in [20, 100]$.
  - **Corrected Shell HTC**: $h_s = h_{\text{id}} J_c J_l J_b J_s J_r$.
- **Pressure-Drop Corrections ($R_l, R_b, R_s$)**:
  $$\Delta P_s = \left[(N_b - 1)\Delta P_{bi} R_b + N_b \Delta P_{wi}\right] R_l + 2\Delta P_{bi}\left(1 + \frac{N_{cw}}{N_{cc}}\right) R_b R_s$$
- **Applicability Bounds**: $10 \le \text{Re}_s \le 10^5$, $0.5 \le \text{Pr}_s \le 1000$, $1.20 \le p_t/d_o \le 2.50$, $15\% \le B_c \le 45\%$, $0.2 D_i \le L_{bc} \le 1.0 D_i$.

---

## 3. TEMA / Connors Tube Vibration & Baffle Window Span Linkage

Evaluates both fluid-elastic instability (**Connors 1970 / TEMA RGP-RCB-4.53**) and vortex-shedding resonance:

- **Effective Mass per Unit Length**:
  $$m_{\text{eff}} = m_{\text{tube}} + m_{\text{fluid}} + C_m \rho_s \frac{\pi}{4} d_o^2, \quad \frac{D_e}{d_o} = \left(1.07 + 0.56\frac{p_t}{d_o}\right)\frac{p_t}{d_o}, \quad C_m = \frac{(D_e/d_o)^2 + 1}{(D_e/d_o)^2 - 1}$$
- **Natural Frequency & Window Span Linkage**:
  $$f_n = \frac{\lambda_1^2}{2\pi L_{\text{span}}^2}\sqrt{\frac{E I}{m_{\text{eff}}}}, \quad \lambda_1^2 \in \{22.373\text{ (fixed-fixed)}, 15.418\text{ (fixed-pinned)}, 9.8696\text{ (pinned-pinned)}\}$$
  When `eval_baffle_window=True`, tubes passing through the baffle cut have unsupported span $L_{\text{win}} = 2 L_{bc}$ (`pinned_pinned`). The solver evaluates both interior ($L_{bc}$) and window ($2 L_{bc}$) spans and reports the governing minimum $f_n$ and $V_{\text{crit}}$.
- **Stability & Vortex Thresholds**:
  $$V_{\text{crit}} = K_c f_n d_o \sqrt{\frac{m_{\text{eff}} \delta_n}{\rho_s d_o^2}} \quad (K_c = 2.4), \quad R_{FE} = \frac{V_{\text{gap}}}{V_{\text{crit}}}$$
  - $R_{FE} < 0.70 \to \text{PASS}$; $0.70 \le R_{FE} < 0.85 \to \text{WARN}$; $R_{FE} \ge 0.85 \to \text{FAIL}$.
  - Vortex shedding: $\text{St} = \text{clip}(0.21(1.33/(p_t/d_o))^{0.25}, 0.15, 0.35)$, $f_{vs} = \text{St}\cdot V_{\text{gap}}/d_o$, flagging `VORTEX_RESONANCE_RISK` if $0.5 \le f_{vs}/f_n \le 1.5$.

---

## 4. Multi-Acid Dew-Point Corrosion & Whitelist Material Matrix

### 4.1 Acid Dew-Point Equations

- **Verhoff & Banchero (1974)** ($\text{H}_2\text{SO}_4$, $P$ in $\text{mmHg}$):
  $$\frac{1000}{T_{\text{dp}} [\text{K}]} = 2.276 - 0.0294\ln P_{\text{H}_2\text{O}} - 0.0858\ln P_{\text{SO}_3} + 0.0062\ln P_{\text{H}_2\text{O}}\ln P_{\text{SO}_3}$$
- **Okkes (1987)** & **ZareNezhad (2009)** cross-checks provide independent $\text{H}_2\text{SO}_4$ dew-point brackets.
- **Kiang (1981)** ($\text{HCl}$ dew point) + aqueous chloride pitting checks ($\text{Cl}^- > 50\text{ ppm}$).

### 4.2 Strict R4 Material & Process Whitelist

| Canonical Material | Aliases | Density ($\text{kg/m}^3$) | $T_{\max}$ ($^\circ\text{C}$) | Primary Role |
| :--- | :--- | ---: | ---: | :--- |
| `Copper` | `TP2`, `紫铜` | 8960 | 220 | High-conductivity chilled/hot water coils & wound/collar fins |
| `304` | `SUS304`, `S30408` | 7930 | 420 | Clean steam air heaters, lint-free 6–8 FPI dryers, low-chloride service |
| `316L` | `SUS316L`, `S31603` | 7980 | 450 | Moderate chloride / wet condensing corrosion resistance |
| `20#` | `20#碳钢` | 7850 | 380 | Dry shells, headers, frames, non-condensing carbon-steel coils |
| `09CrCuSb` | `ND钢` | 7850 | 400 | Sulfuric-acid dew-point flue-gas air preheaters (`< 0.1 MPa`) |

Allowed fin-bonding processes: `tension_wound` (`缠绕`), `plate_collar` (`套片`), `g_embedded` (`镶嵌`), `integral_rolled` (`整体轧制`), `hf_welded` (`高频焊`), `brazed` (`钎焊`). All non-whitelist alloys (light alloys, titanium grades, duplex stainless, nickel-base alloys) are rejected with `ValueError` / `Error`.

---

## 5. Thin-Wall Internal-Pressure Pre-Check (`ASME Sec VIII Div.1` & `GB/T 150`)

- **Temperature-Dependent Allowable Stress $S(T)$**: Piecewise linear interpolation over validated material curves (`Copper` $41\to 29\text{ MPa}$ up to $220^\circ\text{C}$; `304` $137\to 102\text{ MPa}$ up to $420^\circ\text{C}$; `316L` $115\to 84\text{ MPa}$ up to $450^\circ\text{C}$; `20#` $130\to 95\text{ MPa}$ up to $380^\circ\text{C}$; `09CrCuSb` $135\to 102\text{ MPa}$ up to $400^\circ\text{C}$).
- **ASME Sec VIII Div.1**:
  - Shell (UG-27(c)(1)): $t_{\text{shell,req}} = \frac{P R_i}{S E - 0.6 P} + CA$, $\text{MAWP} = \frac{S E (t - CA)}{R_i + 0.6(t - CA)}$
  - 2:1 Ellipsoidal Head (UG-32(d)): $t_{\text{head,req}} = \frac{P D_i}{2 S E - 0.2 P} + CA$
  - Unstayed Flat Cover (UG-34): $t_{\text{head,req}} = D_i\sqrt{\frac{0.33 P}{S E}} + CA$
- **GB/T 150.3 Mean-Diameter Formulas**:
  - Shell: $t_{\text{shell,req}} = \frac{P D_i}{2 S E - P} + CA$, $\text{MAWP} = \frac{2 S E (t - CA)}{D_i + (t - CA)}$
  - 2:1 Ellipsoidal Head ($K=1.0$): $t_{\text{head,req}} = \frac{P D_i}{2 S E - 0.5 P} + CA$
- **Preheater Hard Redline**: When `equipment_type == "preheater"`, any `design_pressure_mpa >= 0.1` OR `dp_kpa >= 100.0` triggers a hard `ValueError` / `Error` block.

---

## 6. Zero-Dependency ISO 10303-21 (AP214) B-Rep STEP & Workshop CAM

### 6.1 Analytic Split-Half-Cylinder B-Rep Topology

Every cylindrical surface (outer OD, inner bore, bolt holes, nozzle stubs) is decomposed into two $180^\circ$ half-cylinders ($\theta \in [0,\pi]$ and $[\pi, 2\pi]$) using exact `CYLINDRICAL_SURFACE`, `PLANE`, `CIRCLE`, and `LINE` entities with zero spline approximation:
- Outer wall `ADVANCED_FACE`s carry `same_sense = .T.`; inner bore / bolt-hole `ADVANCED_FACE`s carry `same_sense = .F.`.
- Disconnected assembly parts (core envelope, headers, mounting channels, flanges) are emitted as independent `MANIFOLD_SOLID_BREP`s with distinct `CLOSED_SHELL`s inside `ADVANCED_BREP_SHAPE_REPRESENTATION`.
- **Topological & Geometric Validation (`validate_step_ap214`)**:
  1. Every `EDGE_CURVE` inside each `CLOSED_SHELL` has exact `1 .T. + 1 .F.` `ORIENTED_EDGE` pairing.
  2. Generalized Euler–Poincaré invariant holds for every shell: $V - E + F - R = 2(S - G)$ (where $R$ is total inner `FACE_BOUND` hole rings and $G = R/2$ for through-holes).
  3. All `VERTEX_POINT` coordinates satisfy curve/surface distance residuals $< 10^{-5}\text{ mm}$, and positive signed solid volume is verified.
- **Coexistence**: Strict **AutoCAD R12 (`AC1009`)** `.dxf` (layer `"0"`, zero `$INSUNITS` / `AcDb`) and 100% 2-manifold watertight `.stl` (`unmatched_edges == 0`, `non_manifold_edges == 0`, `signed_volume > 0`).

### 6.2 Shop-Floor Manufacturing Algorithms

1. **6m 1D Optimal Cutting-Stock Nesting**: Best-Fit Decreasing (BFD) + deterministic Branch-and-Bound ($N \le 24$), accounting for saw kerf ($4.0\text{ mm}$), reusable offcuts ($\ge 300\text{ mm}$), and automatic `SPLICE_BUTT_WELD_REQUIRED` splitting for lengths $> 6000\text{ mm}$.
2. **Welding Consumables & WPS Card**: Same-metal filler selection plus mandatory `ER309L` ($23\text{Cr-}12\text{Ni}$) transition filler for stainless-to-carbon/ND dissimilar joints (`304`/`316L` $\leftrightarrow$ `20#`/`09CrCuSb`), deposition efficiencies ($\eta_{\text{TIG}} = 0.92$, $\eta_{\text{SAW}} = 0.97$), Ar purge flows, and `"按合同约定"` inspection claim.
3. **CNC Drilling G-Code (`.nc`)**: Boundary/hole-overlap pre-check, alloy-specific RPM/feed scaling, Fanuc `G83` peck / `G81` shallow cycles ($Z_{\text{safe}} = 25\text{ mm}$, $R = 3\text{ mm}$, $Z_{\text{depth}} = -(t + 4)\text{ mm}$), and Nearest-Neighbor + 2-opt rapid-travel minimization.
4. **Dual-Mode Pressure Test & Caliper Gauge Card**: Hydrostatic ($\text{Cl}^- \le 25\text{ mg/L}$ for stainless steel) and pneumatic/kerosene leak records ($< 0.1\text{ MPa}$), plus GO/NO-GO caliper cards with 5-standard flange retrofit trap warnings.
