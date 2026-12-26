# OpenHX-Studio Engineering & Physics Whitepaper (English)

**Version**: 1.1.0 · **Kernel Parity**: Python (`src/open_hx/`) $\leftrightarrow$ Browser/Node ESM (`web/js/`) $\le 10^{-6}$ · **B-Rep Kernel Audit**: Real OpenCASCADE (`OCP 8.0.1`) `BRepCheck_Analyzer: VALID`

> **Scope & Statutory Disclaimer**: All pressure-retaining calculations in OpenHX-Studio are **ENGINEERING PRE-ESTIMATE ONLY — DOES NOT REPLACE STATUTORY PRESSURE VESSEL DESIGN STAMP** (`ASME Sec VIII / GB/T 150 / TSG 21 / PED 2014/68/EU`), certified finite-element stress analysis, or notified-body inspection. Membrane pre-checks exclude external-pressure/vacuum buckling, nozzle reinforcement, and cyclic fatigue. Atmospheric/micro-pressure preheaters are strictly bounded to $< 0.1\text{ MPa}$ design pressure and $< 100\text{ kPa}$ gas-side pressure drop.

---

## 1. Thermo-Hydraulic Solver Architecture & Variable-Temperature Properties

### 1.1 Variable-Temperature Fluid & Moist-Air Properties (`fluid_props.py`)

OpenHX-Studio v1.1.0 eliminates fixed-constant air (`cp=1006, Pr=0.71`) and simplified liquid approximations in favor of peer-reviewed, temperature- and pressure-dependent thermophysical property models:

- **Water & Saturated Steam — IAPWS-IF97 Region 1 & Region 4** (*Wagner & Kretzschmar 2008*):
  - **Region 4** ($0.01\text{–}373.946^\circ\text{C}$): Exact quadratic $P_{\text{sat}}(T)$ and $T_{\text{sat}}(P)$ with Clapeyron-consistent enthalpy of vaporization $h_{fg}(T)$ and saturated vapor density $\rho_v$.
  - **Region 1** ($0\text{–}350^\circ\text{C}$, $0.1\text{–}25\text{ MPa}$): 34-term dimensionless Gibbs free energy $\gamma(\pi, \tau)$ yielding compressed-liquid specific volume $v(P,T)$, density $\rho(P,T)$, enthalpy $h(P,T)$, and $c_p(P,T)$ (exact match to IAPWS-IF97 Table 5 at $T=300\text{ K}, P=3\text{ MPa}$: $\rho = 997.85294\text{ kg/m}^3$, $c_p = 4.173012\text{ kJ/(kg}\cdot\text{K)}$), coupled with IAPWS 2008/2011 viscosity $\mu(T,\rho)$ and thermal conductivity $k(T,\rho)$.
- **Ethylene Glycol–Water (`0–60 wt%`, `-35..120 °C`) — ASHRAE Fundamentals (2021), Ch. 31 / Melinder (2010)**:
  - Composition- and temperature-dependent $\rho, c_p, \mu, k$ polynomials with hard freeze-margin alerting/blocking whenever $T_{\text{fluid}} \le T_{\text{freeze}} + 2^\circ\text{C}$.
- **Moist & Dry Air — ASHRAE Fundamentals (2021), Ch. 1 + Hyland & Wexler (1983)**:
  - Saturation vapor pressure $P_{ws}(T)$ via Hyland–Wexler (1983), NASA/ASHRAE polynomial $c_{p,a}(T)$, Sutherland viscosity $\mu_a(T)$, Eucken/ASHRAE conductivity $k_a(T)$, and real variable $\text{Pr}_a(T) = c_{p,a}\mu_a/k_a$.

### 1.2 LMTD, Bowman $F$, and Shah & Sekulić Multi-Row $\varepsilon$-NTU

- **LMTD**: $\Delta T_{\text{lm}} = \frac{\Delta T_1 - \Delta T_2}{\ln(\Delta T_1 / \Delta T_2)}$ with L'Hôpital continuity ($|\Delta T_1 - \Delta T_2| < 10^{-9}$) and **Bowman–Mueller–Nagle (1940)** $F$-factor correction. Second-Law temperature cross ($\Delta T_1 \le 0$ or $\Delta T_2 \le 0$) raises `ValueError`.
- **Exact Multi-Row Cross-Counterflow $\varepsilon$-NTU** (**Shah & Sekulić, *Fundamentals of Heat Exchanger Design*, Wiley, 2003, Ch. 3, Table 3.3**): Replaces empirical scaling multipliers with exact analytical 1/2/3/4-row mixed/unmixed cross-counterflow formulas and Kays & London asymptotic crossflow for $N_r > 4$.

### 1.3 Tube-Side Convection & Rough-Pipe Friction (`Gnielinski / Petukhov / Haaland / Colebrook`)

Let $D_i = d_o - 2 t_w$, $\text{Re} = \frac{\rho u D_i}{\mu}$, $\text{Pr} = \frac{c_p \mu}{k}$:
- **Laminar ($\text{Re} < 2300$)**: $f = 64/\max(10,\text{Re})$, $\text{Nu}_{\text{lam}} = 3.66 + \frac{0.0668\,\text{Gz}}{1 + 0.04\,\text{Gz}^{2/3}}$.
- **Transitional ($2300 \le \text{Re} < 4000$)**: Smooth linear blend between $\text{Re}=2300$ and $\text{Re}=4000$.
- **Turbulent ($\text{Re} \ge 4000$)**: **Petukhov (1970)** smooth pipe, **Haaland (1983)** explicit rough pipe, or 8-iteration Newton–Raphson **Colebrook–White (1939)** implicit friction, coupled with **VDI Heat Atlas (2010) Ch. G1 / Gnielinski (1976)** (with optional $(Pr/Pr_w)^{0.11}$ wall-viscosity correction).

### 1.4 Air-Side Finned-Tube Correlations (`Wang 2000`, `Gray-Webb 1986`, `Briggs-Young 1963`)

- **Wang, Chi & Chang (2000)** (*Int. J. Heat Mass Transfer* 43(15): 2693–2700, Eqs. 10–18, `air_correlation="wang_2000"`): Full plain fin-and-tube Colburn $j$ and Fanning $f$ correlation across $Re_{D_c} \in [300, 10000]$ (collar diameter $D_c = d_o + 2 t_f$, segmented $P_1\dots P_8$ for $N=1$ vs $N \ge 2$ and $Re_{D_c} = 1000$).
- **Gray & Webb (1986)** (`air_correlation="gray_webb"`): Plate-collar fin $j_4$, row correction for $N_r < 4$, and convex area-weighted Fanning $f$ ($j_4 = 0.0088776, f_f = 0.0245137, f_t = 0.0408759$ at $Re_d = 3000$).
- **Briggs & Young (1963) / Robinson & Briggs (1966)** (`air_correlation="briggs_young"`): High-finned circular/extruded/helical fin correlation.
- **Fin Efficiency**: **Schmidt (1949)** annular-fin efficiency using temperature-evaluated $k_{\text{fin}}(T)$ and bond contact resistance across the 6 verified fin-bonding processes.

### 1.5 Coupled Conservation Audit (`conservation_audit`)

Every `rate_finned_coil` evaluation automatically verifies:
1. **First Law Energy Balance**: $\epsilon_{\text{1st}} = |Q_{\text{hot}} - Q_{\text{cold}}| / \max(Q, 10^{-9}) \le 10^{-6}$.
2. **Second Law Feasibility**: $\Delta T_{\min} > 0$, $0 \le \varepsilon \le 1$, and non-negative entropy generation rate $\dot{S}_{\text{gen}} \ge 0$.
3. **Mass & Momentum Conservation**: Dry-air mass balance $\dot{m}_{da,\text{in}} = \dot{m}_{da,\text{out}}$, water vapor mass balance, and positive pressure drops $\Delta P > 0$.

---

## 2. Shell-Side Heat Transfer: Bell-Delaware & Kern

- **Bell (1963) / Taborek (1983)** (`calc_shellside_bell_delaware`): Full 5-regime ideal tube bank with $30^\circ$ triangular, $45^\circ$ rotated square, and $90^\circ$ square layouts, 5 heat-transfer correction factors ($J_c, J_l, J_b, J_s, J_r$) and 3 pressure-drop factors ($R_l, R_b, R_s$).
- **D.Q. Kern (1950)** (`calc_shellside_kern`, *Process Heat Transfer*, Ch. 7): Classic hydraulic equivalent diameter $D_e$, $j_H = 0.36\,\text{Re}_s^{0.55}$ ($\text{Re}_s \in [2000, 10^6]$), $f_s = \exp(0.576 - 0.19\ln\text{Re}_s)$, and $\Delta P_s$ for textbook cross-comparison.

---

## 3. TEMA / Connors / Pettigrew & Taylor Flow-Induced Vibration

Evaluates fluid-elastic instability (**TEMA 10th Ed. RGP-RCB-4.53**, **Connors 1970**, **Pettigrew & Taylor 1991, 1994**):
- **Added Mass & Window Span Linkage**: Evaluates both interior ($L_{bc}$) and baffle-window ($2 L_{bc}$, pinned-pinned) spans using temperature-dependent $E(T)$ and $\rho$ from the active alloy spec.
- **Pettigrew & Taylor (1991) Damping Decomposition**: Combines structural friction damping $\delta_s$, viscous damping $\delta_v = \frac{\pi}{\sqrt{8}}\frac{\rho d_o^2}{m_{\text{eff}}}\sqrt{\frac{2\nu}{\pi f_n d_o^2}}$, and squeeze-film damping $\delta_{sf}$ (using $\delta_{\text{gas}} = \delta_s$ conservatively for gas/vapor and $\delta_s + \delta_v + \delta_{sf}$ for liquids), reporting both conservative Connors ($K_c = 2.4$) and Pettigrew–Taylor ($K_c = 3.0$) critical velocities, Strouhal vortex-shedding ratio $f_{vs}/f_n$, and acoustic standing-wave frequency $f_{ac}$.

---

## 4. Multi-Acid Dew-Point Cross-Check & 13-Alloy Library + `Strict 5-Alloy Shop Mode`

- **Multi-Acid Dew Point**: Cross-validates **Verhoff & Banchero (1974)**, **Okkes (1987)**, and **ZareNezhad (2009)** for $\text{H}_2\text{SO}_4$ (reporting `h2so4_consensus_c` and `h2so4_spread_c` with `ACID_DP_MODEL_SPREAD_HIGH` warning when spread $> 12^\circ\text{C}$) plus **Kiang (1981)** for $\text{HCl}$.
- **13-Alloy Global Industrial Library (`strict_5alloy_mode=False`, default)**: Full temperature-dependent $k(T), E(T), \alpha(T), S(T)$ curves and corrosion limits for:
  - **5 Shop Alloys**: `Copper` (`ASTM B75`), `304` (`ASTM A249`), `316L` (`ASTM A249`), `20#` (`GB/T 8163 / ASME SA-106`), `09CrCuSb` (`GB/T 41999`, $<0.1\text{ MPa}$ $\text{H}_2\text{SO}_4$ dew-point steel).
  - **8 Global Industrial Alloys**: `Al1060`, `Al1100`, `Al3003` (`ASTM B209`), `TA2` (`ASME SB-338 Gr.2`, seawater/high-chloride), `2205` (`ASTM A789`, duplex SCC-resistant), `Hastelloy C-276` (`ASME SB-622`), `Inconel 625` (`ASME SB-444`), and `CuNi 90/10` (`ASME SB-111`, marine anti-biofouling).
- **`Strict 5-Alloy Shop Mode` (`strict_5alloy_mode=True` / `--strict-5alloy` / Web Toggle)**: Immediately locks every solver, CAD exporter, and workshop module to the 5 shop alloys and raises `ValueError("STRICT_5ALLOY_SHOP_MODE_VIOLATION: ...")` on any non-5 alloy.

---

## 5. Thin-Wall Internal-Pressure Pre-Check (`ASME Sec VIII Div.1` & `GB/T 150.3`)

Uses temperature-interpolated allowable stress $S(T)$ curves across all 13 materials (`ASME_VIII_DIV1` UG-27/UG-32/UG-34 and `GB_T_150` mean-diameter formulas). Preheaters enforce hard `< 0.1 MPa` and `< 100 kPa` blocks. Every output carries the mandatory non-statutory pre-estimate disclaimer.

---

## 6. Real OCCT B-Rep Verification, ISO 10303-21 (AP214) & Workshop CAM

### 6.1 Analytic Split-Half-Cylinder B-Rep & Real OpenCASCADE (`OCP 8.0.1`) Verification

Every cylindrical surface is emitted as two exact $180^\circ$ analytical `CYLINDRICAL_SURFACE` halves with zero spline approximation, validated both by the built-in zero-dependency `validate_step_ap214` invariant checker and by real OpenCASCADE Technology (`cadquery-ocp 8.0.1`) in CI (`OPEN_HX_REQUIRE_OCCT=1`):

<p align="center">
  <img src="assets/occt_coil_flanged_solid.png" alt="Real OCCT 8.0.1 7-Solid Flanged Coil B-Rep Verification" width="430" />
  <img src="assets/occt_flange_section_cut.png" alt="Real OCCT BRepAlgoAPI_Cut Half-Section Assembly GOST vs EN" width="430" />
</p>

- **160/160 DN15–DN600 5-Standard Flanges**: `BRepCheck_Analyzer(shape, True).IsValid() == True`, max analytical volume relative error **`1.383e-15`**.
- **7-Solid Flanged Coil (`Coil + 2x GOST DN100`)**: `7` independent `TopAbs_SOLID`s (`0` free shells), `284,184,096.00 mm³` (analytical rel. error `4.19e-16`), and **`18` coaxial cylindrical holes** (`2 × R50.0 mm` bores + `16 × R9.0 mm` bolt holes) confirmed via `BRepAdaptor_Surface`.
- **Boolean Section Audit (`BRepAlgoAPI_Cut`, $22.5^\circ$ plane)**: Slices through opposite M16 bolt holes on stacked `GOST 33259 DN100` (`OD 215 mm`) and `EN 1092-1 DN100` (`OD 220 mm`), proving exact `50.00%` half-volumes (`264,152.96 mm³` / `281,235.37 mm³`) and exposing the `+5.0 mm` outer-diameter caliper step.
- **STL / DXF Cross-Verification**: `StlAPI_Reader` confirms watertight 2-manifold STL volume parity (`7.96e-8` rel. error) and AC1009 R12 DXF bounding-box / entity-count accuracy.

### 6.2 14/14 Quantitative Literature Benchmark Summary (`BM-01` .. `BM-14`)

All 14 authoritative benchmarks execute identically in Python (`open-hx benchmark`) and Browser ESM (`runLiteratureBenchmarks()`) with **`14/14 PASS`** and maximum relative error **`0.02599%`** (complete per-case table in [CASE_STUDIES.md](CASE_STUDIES.md)).
