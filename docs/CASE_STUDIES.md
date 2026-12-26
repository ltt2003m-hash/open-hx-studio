# OpenHX-Studio Engineering Case Studies (Reproducible Benchmarks)

All five field engineering case studies below use verified **OpenHX-Studio v1.0.0** commands (`open-hx` CLI / Python API) and identical Browser ESM outputs (`<= 1e-6` parity). Every numerical result can be reproduced verbatim from the repository root.

---

## Case 1: Industrial Dryer Steam Air Heater (`304` Tube + `304` HF-Welded Fin)

**Scenario**: Textile/chemical hot-air dryer steam coil replacing an aging unit prone to lint fouling. Requires `6 FPI` wide fin spacing (`4.2 mm` pitch), `304` stainless steel tubes and `HF-welded` `304` fins to resist damp wash-down, plus verified bare-core mass and a 3D AP214 `.step` assembly for frame fit-up.

**Reproducible CLI**:
```bash
open-hx rate --length 1500 --height 900 --rows 4 --tube-pitch 50 --tube-od 21.3 --tube-wall 2.0 --tube-mat 304 --fin-od 43.0 --fin-pitch 4.2 --fin-thk 0.40 --fin-mat 304 --fin-bond hf_welded --airflow 18000 --t-air-in 20 --rh-air-in 45 --fluid saturated_steam --steam-gauge 0.40
open-hx weight --length 1500 --height 900 --rows 4 --tube-pitch 50 --tube-od 21.3 --tube-wall 2.0 --tube-mat 304 --fin-od 43.0 --fin-pitch 4.2 --fin-thk 0.40 --fin-mat 304
open-hx export-step --target coil --length 1500 --height 900 --rows 4 --tube-pitch 50 --tube-od 21.3 --out /tmp/case1_dryer.step
```

**Verified Output**:
- **Thermal Duty**: `241.391 kW` · **Air Outlet**: `59.79 °C` · **Face Velocity**: `3.704 m/s`
- **Air Pressure Drop**: `103.4 Pa` · **Steam Condensate Rate**: `416.98 kg/h` (at `0.40 MPa(g)` IAPWS-IF97 saturation)
- **Bare-Core Dry Metal Mass**: `193.24 kg` (`24` standard 6 m stock bars required)
- **AP214 STEP B-Rep Validation**: `5` independent `MANIFOLD_SOLID_BREP` solids (`total_signed_volume = 388,788,489.62 mm³`, vertex residual `0.0 mm < 1e-5 mm`, Euler–Poincaré valid)

---

## Case 2: Commercial AHU Chilled-Water Surface Cooler (`Copper` / `Copper` Collar-Fin, Gray-Webb)

**Scenario**: Subtropical summer dehumidifying coil (`32 °C`, `70% RH` incoming air) chilled with `7 °C` water (`18.0 m³/h`) using **Gray-Webb (1986)** plate/collar-fin correlation on `Ø16.0 × 1.0 mm` `Copper` (`TP2`) tubes and `0.25 mm` `Copper` collar fins (`2.5 mm` fin pitch).

**Reproducible Python**:
```python
import open_hx as hx

res = hx.rate_finned_coil(
    finned_length_mm=1600.0, finned_height_mm=1000.0, rows=6,
    tube_pitch_mm=38.0, tube_od_mm=16.0, tube_wall_mm=1.0, tube_material="Copper",
    fin_od_mm=34.0, fin_pitch_mm=2.5, fin_thickness_mm=0.25, fin_material="Copper",
    fin_bond_method="plate_collar", airflow_m3_h=16500.0, t_air_in_c=32.0, rh_air_in_pct=70.0,
    tube_fluid="chilled_water", t_tube_in_c=7.0, liquid_flow_m3_h=18.0,
    air_correlation="gray_webb", row_pitch_mm=33.0,
)
```

**Verified Output**:
- **Surface Regime**: `WET_DEHUMIDIFYING_COIL` (Buck 1981 enthalpy potential)
- **Total Duty**: `182.629 kW` = **Sensible** `72.436 kW` + **Latent** `110.193 kW`
- **Condensate Generation**: `156.46 kg/h` · **Air Outlet**: `18.49 °C` · **Air ΔP**: `71.0 Pa`
- **Carryover & Erosion Margin**: Face velocity `2.865 m/s` (triggers `> 2.6 m/s` carryover eliminator warning!); tube-side copper velocity `1.249 m/s` (safely below `1.8 m/s` copper erosion bound).

---

## Case 3: Flue-Gas Air Preheater (`09CrCuSb` ND Steel, Acid Dew-Point & `< 100 kPa` Redline)

**Scenario**: Boiler/kiln exhaust gas heat recovery preheater with `11.0 vol% H₂O`, `20 ppmv SO₃`, `5 ppmv HCl`, and `15 ppm Cl⁻` at a coldest wall temperature of `118 °C`, operating at atmospheric micro-pressure (`0.05 MPa`, `GB/T 150`).

**Reproducible CLI**:
```bash
open-hx dewpoint --h2o 11.0 --so3 20.0 --wall-temp 118.0 --hcl 5.0 --chloride 15.0
open-hx rate --length 1800 --height 1200 --rows 4 --tube-pitch 58 --tube-od 25.0 --tube-wall 2.5 --tube-mat 09CrCuSb --fin-od 50 --fin-pitch 4.5 --fin-thk 0.50 --fin-mat 09CrCuSb --fin-bond hf_welded --airflow 24000 --t-air-in 25 --fluid hot_water --t-tube-in 145 --liquid-flow 25 --equipment-type preheater
open-hx pressure-check --standard GB_T_150 --material 09CrCuSb --pressure 0.05 --temp 180 --shell-id 1200 --shell-thk 6.0 --equipment-type preheater --dp-kpa 0.0757
```

**Verified Output**:
- **Multi-Acid Dew Point Matrix**:
  - Verhoff–Banchero (1974): `145.25 °C` (`418.40 K`)
  - Okkes (1987): `140.40 °C`
  - ZareNezhad (2009): `144.27 °C`
  - Kiang (1981) HCl Dew Point: `47.93 °C`
- **Risk Zone & Material Recommendation**: `CONDENSING_H2SO4_ZONE` → **`09CrCuSb (ND Steel)`**
- **Thermal Duty & Pressure Redline**: `379.078 kW` · Air ΔP `75.7 Pa` (`0.0757 kPa`, `< 100 kPa` preheater redline PASS)
- **GB/T 150.3 Thin-Wall Pre-Check (Non-Statutory Estimate)**: Required shell thickness `1.276 mm` (`6.0 mm` provided → PASS), `MAWP = 0.9029 MPa` (`0.05 MPa < 0.1 MPa` atmospheric micro-pressure confirmed). Setting `--pressure 0.10` or `--dp-kpa 100` triggers an immediate `ValueError` block.

---

## Case 4: Shell-and-Tube Oil/Water Cooler (Bell-Delaware + TEMA FIV + ASME Sec VIII + `ER309L` WPS)

**Scenario**: Horizontal baffled shell-and-tube cooler (`Di = 500 mm`, `25 mm OD × 2.0 mm` `304` tubes on `32 mm` $30^\circ$ triangular pitch, `10` baffles at `250 mm` spacing, `22%` baffle cut, `1` sealing-strip pair, `20#` carbon-steel shell at `0.80 MPa` / `150 °C`).

**Reproducible CLI**:
```bash
open-hx shellside --di 500 --tube-od 25 --tube-pitch 32 --layout-angle 30 --baffle-spacing 250 --baffle-cut 22 --n-baffles 10 --sealing-strips 1 --tube-passes 4 --mass-flow 18 --rho 995 --cp 4.18 --mu 0.00065 --k 0.64
open-hx vibration --tube-od 25 --tube-wall 2 --tube-pitch 32 --span 250 --velocity 0.572 --shell-rho 995 --tube-fluid-rho 860 --tube-mat 304 --support fixed_pinned --eval-baffle-window
open-hx pressure-check --standard ASME_VIII_DIV1 --material 304 --pressure 0.80 --temp 150 --shell-id 500 --shell-thk 8.0
open-hx wps --tube-mat 304 --shell-mat 20# --tube-od 25 --tube-count 152 --tube-wall 2.0 --process TIG --format txt
```

**Verified Output**:
- **Bell-Delaware Shell-Side**:
  - $\text{Re}_s = 21,880.34$ · Crossflow velocity $V_{\text{gap}} = 0.5717\text{ m/s}$
  - Five correction factors: $J_c = 1.08509$, $J_l = 0.76611$, $J_b = 0.86214$, $J_s = 1.0$, $J_r = 1.0$
  - Corrected Shell HTC: $h_s = 4329.34\text{ W/(m}^2\cdot\text{K)}$ · Shell Pressure Drop: $\Delta P_s = 8.6608\text{ kPa}$
- **TEMA / Connors FIV (With `2 * L_bc = 500 mm` Window Span Linkage)**:
  - Governing window span `500.0 mm` (`pinned_pinned`) → Natural frequency $f_n = 184.16\text{ Hz}$
  - Critical velocity $V_{\text{crit}} = 5.829\text{ m/s}$ → Stability ratio $R_{FE} = 0.0981$ → **`PASS`** (`< 0.70`, zero vortex resonance risk)
- **ASME Sec VIII Div.1 Pre-Check (Non-Statutory)**: Required shell thickness `2.832 mm` (`8.0 mm` provided → PASS), `MAWP = 3.0195 MPa`
- **Dissimilar-Metal Welding WPS**: Automatically selects **`ER309L`** ($23\text{Cr-}12\text{Ni}$) transition filler (`0.640 kg` TIG wire required at `0.92` deposition efficiency), with dilution control & `"按合同约定"` inspection claim.

---

## Case 5: DN100 Five-Standard Flange Clash Audit, AP214 STEP & 24-Hole Tubesheet CNC G-Code

**Scenario**: Field replacement crew measures a legacy DN100 flange (`OD = 215 mm`, `PCD = 180 mm`, `8 × Ø18 mm` bolts) and checks interchangeability against `EN 1092-1`, `ANSI/ASME B16.5`, `JIS B2220 10K`, and `HG/T 20592-2009`, while generating a verified AP214 `.step` solid and NN+2-opt Fanuc CNC drilling program for a `24`-hole (`Ø25.2 mm` drilled holes on `300 × 220 mm` plate) `304` tubesheet (`28 mm` thick).

**Reproducible CLI & Python**:
```bash
open-hx flange --od 215 --pcd 180 --bolts 8 --hole 18
open-hx collision --dn 100 --std-a "EN 1092-1" --std-b "ANSI"
open-hx export-step --target flange --dn 100 --standard GOST --out /tmp/gost_dn100.step
```

```python
import open_hx as hx

# 24-hole (4x6 grid, Ø25.2 mm) 304 tubesheet CNC G-Code benchmark (300 x 220 x 28 mm)
holes = [{"x": 60.0 + c * 32.0, "y": 60.0 + r * 28.0, "d": 25.2} for r in range(4) for c in range(6)]
scrambled_holes = holes[::2] + holes[1::2]
gc = hx.generate_cnc_drilling_gcode(
    holes=scrambled_holes,
    plate_thickness_mm=28.0,
    material="304",
    bounds={"shape": "rect", "width_mm": 300.0, "height_mm": 220.0},
)
```

**Verified Output**:
- **5-Standard DN100 Table**:
  - `GOST 33259-2015`: `OD = 215.0 mm`, `PCD = 180.0 mm`, `8 × Ø18.0 mm`, `t = 20.0 mm` → vs `EN 1092-1`: **`BOLT_MATCH_OD_DIFF`** (bolts align, 5 mm OD step)
  - `EN 1092-1` / `HG/T 20592-2009`: `OD = 220.0 mm`, `PCD = 180.0 mm`, `8 × Ø18.0 mm`, `t = 20.0 mm`
  - `ANSI/ASME B16.5`: `OD = 228.6 mm`, `PCD = 190.5 mm`, `8 × Ø19.1 mm`, `t = 23.9 mm` → vs `EN`: **`BOLT_COLLISION_INCOMPATIBLE`**
  - `JIS B2220 (10K)`: `OD = 210.0 mm`, `PCD = 175.0 mm`, `8 × Ø19.0 mm`, `t = 18.0 mm` → vs `EN`: **`BOLT_COLLISION_INCOMPATIBLE`**
- **AP214 STEP Validation (`GOST DN100`)**: `valid = true`, closed genus-9 `MANIFOLD_SOLID_BREP` (`total_signed_volume = 528,235.22 mm³`, vertex residual `3.553e-15 mm`)
- **24-Hole (`Ø25.2 mm`) `304` Tubesheet CNC G-Code (`NN + 2-opt`)**: `S413`, `F58`, `G81` cycle (`Z_depth = -32.0 mm`), rapid travel reduced from `2022.57 mm` to `748.85 mm` (**`62.98%` travel saved**, estimated cycle `15.16 min`).
