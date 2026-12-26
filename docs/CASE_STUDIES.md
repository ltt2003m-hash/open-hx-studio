# OpenHX-Studio Engineering Case Studies & 14-Case Literature Benchmarks

All benchmarks and case studies below execute deterministically across **Python (`open-hx` / `src/open_hx/`)** and **Browser/Node ESM (`web/js/hx_kernel.mjs`)** with `<= 1e-6` numerical parity, plus optional **OpenCASCADE (`cadquery-ocp 8.0.1`)** B-Rep CAD verification.

---

## 1. Authoritative 14-Case Literature & Standard Benchmarks (`BM-01` .. `BM-14`)

Run `open-hx benchmark --format md` or click **Literature Benchmarks (14/14)** in the Web Workbench to reproduce all 14 cases live (`14/14 PASS`, max relative error **`0.02599%`**):

| ID | Benchmark Case | Authoritative Reference | Metric | Reference | Computed | Rel. Err% | Threshold | Status |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :---: |
| `BM-01` | Tube-side Turbulent Convection | VDI Heat Atlas (2010), Ch. G1 / Gnielinski (1976) | `nusselt_inside` | `210.603` | `210.61` | `0.01078%` | `<= 0.5%` | **PASS** |
| `BM-02` | Rough Pipe Darcy Friction | Colebrook (1939) / Moody ($\varepsilon/D=0.002, Re=10^5$) | `darcy_friction_f` | `0.025107` | `0.0251` | `0.02599%` | `<= 0.05%` | **PASS** |
| `BM-03` | Shell-Side Kern Method | D.Q. Kern (1950), *Process Heat Transfer*, Ch. 7 | `shell_htc_w_m2k` | `8462.76` | `8462.76` | `0.00005%` | `<= 1.0%` | **PASS** |
| `BM-04` | Shell-Side Bell-Delaware | Bell (1963) / Taborek (1983) / Serth (2007) Ch. 5 | `shell_htc_w_m2k` | `5194.88` | `5194.89` | `0.00020%` | `<= 1.0%` | **PASS** |
| `BM-05` | Multi-Row Cross-Counterflow $\varepsilon$-NTU | Shah & Sekulić (2003), Ch. 3 / Bowman (1940) | `effectiveness_2row` | `0.664839` | `0.664839` | `0.00000%` | `<= 0.1%` | **PASS** |
| `BM-06` | Plain Fin-and-Tube Air-Side | Wang, Chi & Chang (2000), *IJHMT* 43: 2693–2700 | `j_factor` | `0.0134596` | `0.0134596` | `0.00031%` | `<= 0.5%` | **PASS** |
| `BM-07` | Plate-Fin Air-Side | Gray & Webb (1986), ASME-JSME ($Re=3000$) | `j4_factor` | `0.0088776` | `0.0088776` | `0.00000%` | `<= 0.1%` | **PASS** |
| `BM-08` | High-Finned Tube Air-Side | Briggs & Young (1963) / Robinson & Briggs (1966) | `air_htc_w_m2k` | `61.87` | `61.87` | `0.01454%` | `<= 0.5%` | **PASS** |
| `BM-09` | Water/Steam IAPWS-IF97 R1 & R4 | IAPWS-IF97 Table 5 ($T=300\text{ K}, P=3\text{ MPa}$) | `rho_kg_m3` | `997.85294` | `997.85294` | `0.00000%` | `<= 0.1%` | **PASS** |
| `BM-10` | ASHRAE Moist Air (`30 C, 60% RH`) | ASHRAE Fundamentals (2021), Ch. 1 + Hyland–Wexler | `enthalpy_kj_kg_da` | `71.2077` | `71.2077` | `0.01931%` | `<= 0.3%` | **PASS** |
| `BM-11` | Multi-Acid Dew-Point Cross-Check | Verhoff–Banchero + Okkes + ZareNezhad + Kiang | `verhoff_banchero_c` | `141.39` | `141.39` | `0.00215%` | `<= 0.5%` | **PASS** |
| `BM-12` | TEMA / Pettigrew & Taylor FIV | TEMA 10th Ed. + Connors + Pettigrew & Taylor (1991) | `natural_frequency_hz` | `45.75` | `45.75` | `0.00529%` | `<= 0.5%` | **PASS** |
| `BM-13` | ASME VIII-1 / GB/T 150.3 Thin-Wall | ASME BPVC VIII-1 UG-27, UG-32 / GB/T 150.3 | `t_shell_req_mm` | `5.416` | `5.416` | `0.00424%` | `<= 0.1%` | **PASS** |
| `BM-14` | MEG Glycol & Coupled Conservation | ASHRAE (2021) Ch. 31 / Melinder + 1st/2nd Law | `first_law_rel_err_pct` | `0` | `0` | `0.00000%` | `<= 0.0001%` | **PASS** |

---

## 2. Real OCCT 8.0.1 B-Rep & Boolean Section Audit Visuals

<p align="center">
  <img src="assets/occt_coil_flanged_solid.png" alt="OCCT 8.0.1 7-Solid Flanged Coil B-Rep Verification" width="430" />
  <img src="assets/occt_flange_section_cut.png" alt="OCCT BRepAlgoAPI_Cut Half-Section Assembly GOST vs EN" width="430" />
</p>
<p align="center">
  <img src="assets/occt_brep_topology_audit.png" alt="OCCT 5-Standard Flange and Coil B-Rep Audit Table" width="868" />
</p>

---

## 3. Five Field Engineering Case Studies

### Case 1: Industrial Dryer Steam Air Heater (`304` Tube + `304` HF-Welded Fin)

**Scenario**: Textile/chemical hot-air dryer steam coil replacing an aging unit prone to lint fouling (`6 FPI`, `4.2 mm` pitch, `304` tubes and `HF-welded` `304` fins), with verified bare-core mass and a 3D AP214 `.step` assembly.

```bash
open-hx rate --length 1500 --height 900 --rows 4 --tube-pitch 50 --tube-od 21.3 --tube-wall 2.0 --tube-mat 304 --fin-od 43.0 --fin-pitch 4.2 --fin-thk 0.40 --fin-mat 304 --fin-bond hf_welded --airflow 18000 --t-air-in 20 --rh-air-in 45 --fluid saturated_steam --steam-gauge 0.40
open-hx weight --length 1500 --height 900 --rows 4 --tube-pitch 50 --tube-od 21.3 --tube-wall 2.0 --tube-mat 304 --fin-od 43.0 --fin-pitch 4.2 --fin-thk 0.40 --fin-mat 304
open-hx export-step --target coil --length 1500 --height 900 --rows 4 --tube-pitch 50 --tube-od 21.3 --out /tmp/case1_dryer.step
```

### Case 2: Seawater / Brine Cooler (`TA2` Titanium Tube + `Al1100` Fin, Wang 2000 & Strict Shop Mode Contrast)

**Scenario**: Coastal/high-chloride industrial cooling coil using **Titanium Grade 2 (`TA2`, `ASME SB-338 Gr.2`)** tubes ($\text{Cl}^- \to 25,000\text{ ppm}$ seawater rated) and **`Al1100`** plate fins evaluated with **Wang et al. (2000)** (`--air-corr wang_2000`), demonstrating the 13-alloy global library vs. `Strict 5-Alloy Shop Mode` interception (`--strict-5alloy`).

```bash
# Default 13-Alloy Global Library (succeeds with conservation_audit.all_passed = true)
open-hx rate --length 1600 --height 1000 --rows 4 --tube-pitch 38 --tube-od 16.0 --tube-wall 1.0 --tube-mat TA2 --fin-od 34.0 --fin-pitch 2.5 --fin-thk 0.25 --fin-mat Al1100 --fin-bond plate_collar --airflow 16500 --t-air-in 32 --rh-air-in 70 --fluid chilled_water --t-tube-in 7 --liquid-flow 18 --air-corr wang_2000

# Strict 5-Alloy Shop Mode (exits with code 2 and STRICT_5ALLOY_SHOP_MODE_VIOLATION)
open-hx rate --tube-mat TA2 --fin-mat Al1100 --strict-5alloy
```

### Case 3: Flue-Gas Air Preheater (`09CrCuSb` ND Steel, Multi-Acid Dew-Point & `< 100 kPa` Redline)

**Scenario**: Boiler/kiln exhaust gas heat recovery preheater (`11.0 vol% H₂O`, `20 ppmv SO₃`, `5 ppmv HCl`, `15 ppm Cl⁻`, wall `118 °C`, `0.05 MPa`, `GB/T 150`).

```bash
open-hx dewpoint --h2o 11.0 --so3 20.0 --wall-temp 118.0 --hcl 5.0 --chloride 15.0
open-hx rate --length 1800 --height 1200 --rows 4 --tube-pitch 58 --tube-od 25.0 --tube-wall 2.5 --tube-mat 09CrCuSb --fin-od 50 --fin-pitch 4.5 --fin-thk 0.50 --fin-mat 09CrCuSb --fin-bond hf_welded --airflow 24000 --t-air-in 25 --fluid hot_water --t-tube-in 145 --liquid-flow 25 --equipment-type preheater
open-hx pressure-check --standard GB_T_150 --material 09CrCuSb --pressure 0.05 --temp 180 --shell-id 1200 --shell-thk 6.0 --equipment-type preheater --dp-kpa 0.0757
```

*(Note: Thin-wall pre-check is an **engineering pre-estimate only** and does not replace statutory pressure-vessel design stamps. Setting `--pressure 0.10` or `--dp-kpa 100` triggers an immediate `ValueError` block.)*

### Case 4: Shell-and-Tube Oil/Water Cooler (Bell-Delaware + Kern + Pettigrew & Taylor FIV + `ER309L` WPS)

**Scenario**: Horizontal baffled shell-and-tube cooler (`Di = 500 mm`, `25 mm OD × 2.0 mm` `304` tubes, `10` baffles at `250 mm` spacing, `22%` cut, `20#` shell at `0.80 MPa` / `150 °C`).

```bash
open-hx shellside --di 500 --tube-od 25 --tube-pitch 32 --layout-angle 30 --baffle-spacing 250 --baffle-cut 22 --n-baffles 10 --sealing-strips 1 --tube-passes 4 --mass-flow 18 --rho 995 --cp 4.18 --mu 0.00065 --k 0.64
open-hx vibration --tube-od 25 --tube-wall 2 --tube-pitch 32 --span 250 --velocity 0.572 --shell-rho 995 --tube-fluid-rho 860 --tube-mat 304 --support fixed_pinned --eval-baffle-window
open-hx pressure-check --standard ASME_VIII_DIV1 --material 304 --pressure 0.80 --temp 150 --shell-id 500 --shell-thk 8.0
open-hx wps --tube-mat 304 --shell-mat 20# --tube-od 25 --tube-count 152 --tube-wall 2.0 --process TIG --format txt
```

### Case 5: DN100 Five-Standard Flange Clash Audit, OCCT-Verified AP214 STEP & 24-Hole CNC G-Code

**Scenario**: Field replacement crew measures a legacy DN100 flange (`OD = 215 mm`, `PCD = 180 mm`, `8 × Ø18 mm` bolts), checks interchangeability across `GOST 33259`, `EN 1092-1`, `ANSI B16.5`, `JIS B2220`, and `HG/T 20592`, exports an OCCT-verified AP214 `.step`, and generates an NN+2-opt Fanuc drilling `.nc` program for a 24-hole `304` tubesheet.

```bash
open-hx flange --od 215 --pcd 180 --bolts 8 --hole 18
open-hx collision --dn 100 --std-a "EN 1092-1" --std-b "ANSI"
open-hx export-step --target flange --dn 100 --standard GOST --out /tmp/gost_dn100.step
```
