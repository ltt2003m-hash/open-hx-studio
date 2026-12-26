/**
 * OpenHX-Studio 13-Alloy Global Industrial Standard Library & Strict 5-Alloy Shop Mode Gate
 * Exact 1:1 ESM mirror of src/open_hx/data/materials_industrial.json & src/open_hx/materials.py
 */

export const SHOP_5ALLOY_KEYS = ["Copper", "304", "316L", "20#", "09CrCuSb"];

export const SSOT_5ALLOY_KEYS = SHOP_5ALLOY_KEYS;

export const INDUSTRIAL_13_KEYS = [
  "Copper",
  "304",
  "316L",
  "20#",
  "09CrCuSb",
  "Al1060",
  "Al1100",
  "Al3003",
  "TA2",
  "2205",
  "Hastelloy C-276",
  "Inconel 625",
  "CuNi 90/10",
];

export const INDUSTRIAL_MATERIALS = [
  {
    key: "Copper",
    label: "TP2 Copper (C12200)",
    aliases: ["Copper", "TP2", "C12200", "Cu", "紫铜"],
    standards: ["ASTM B75", "GB/T 1527", "ASME SB-75"],
    category: "copper_alloy",
    is_shop_5alloy: true,
    density_kg_m3: 8960.0,
    thermal_k_w_mk: 390.0,
    max_temp_c: 220.0,
    velocity_min_m_s: 0.6,
    velocity_max_m_s: 1.8,
    k_curve_w_mk: [[20.0, 390.0], [100.0, 385.0], [150.0, 381.0], [200.0, 377.0], [220.0, 375.0]],
    e_curve_gpa: [[20.0, 115.0], [100.0, 112.0], [150.0, 109.0], [200.0, 107.0], [220.0, 106.0]],
    alpha_curve_1e6_k: [[20.0, 16.5], [100.0, 16.8], [200.0, 17.3], [220.0, 17.5]],
    allowable_stress_curve_mpa: [[20.0, 41.0], [100.0, 41.0], [150.0, 39.0], [200.0, 34.0], [220.0, 29.0]],
    corrosion: {
      chloride_max_ppm_lt60c: 200.0,
      chloride_max_ppm_ge60c: 50.0,
      seawater_suitable: false,
      h2so4_dewpoint_resistant: false,
      hcl_dewpoint_resistant: false,
      ammonia_compatible: false,
      fluoride_compatible: false,
      ph_range: [6.5, 8.5],
      summary: "High thermal conductivity for clean steam/water/refrigerant; avoid ammonia, high-sulfur flue gas, and high-velocity seawater (>1.8 m/s).",
      citation: "ASME BPVC Sec. II Part D / ASTM B75 / GB/T 1527",
    },
  },
  {
    key: "304",
    label: "SUS304 / 304L Stainless Steel (S30400)",
    aliases: ["304", "SUS304", "304L", "SUS304L", "S30400", "S30408"],
    standards: ["ASTM A249", "ASME SA-249", "GB/T 13296"],
    category: "austenitic_stainless",
    is_shop_5alloy: true,
    density_kg_m3: 7930.0,
    thermal_k_w_mk: 16.2,
    max_temp_c: 420.0,
    velocity_min_m_s: 0.8,
    velocity_max_m_s: 3.0,
    k_curve_w_mk: [[20.0, 14.9], [100.0, 16.2], [200.0, 17.7], [300.0, 19.1], [420.0, 20.5]],
    e_curve_gpa: [[20.0, 193.0], [100.0, 189.0], [200.0, 183.0], [300.0, 175.0], [420.0, 166.0]],
    alpha_curve_1e6_k: [[20.0, 17.2], [100.0, 17.3], [200.0, 17.8], [300.0, 18.2], [420.0, 18.6]],
    allowable_stress_curve_mpa: [[20.0, 137.0], [100.0, 137.0], [150.0, 129.0], [200.0, 121.0], [300.0, 110.0], [420.0, 102.0]],
    corrosion: {
      chloride_max_ppm_lt60c: 150.0,
      chloride_max_ppm_ge60c: 50.0,
      seawater_suitable: false,
      h2so4_dewpoint_resistant: false,
      hcl_dewpoint_resistant: false,
      ammonia_compatible: true,
      fluoride_compatible: false,
      ph_range: [4.0, 10.5],
      summary: "Good general oxidation and clean-steam/ammonia resistance; chloride SCC limit <= 50 ppm above 60 C.",
      citation: "ASME BPVC Sec. II Part D / ASTM A249 / GB/T 150.2",
    },
  },
  {
    key: "316L",
    label: "SUS316L Stainless Steel (S31603)",
    aliases: ["316L", "SUS316L", "S31603", "316"],
    standards: ["ASTM A249", "ASME SA-249", "GB/T 13296"],
    category: "austenitic_stainless",
    is_shop_5alloy: true,
    density_kg_m3: 7980.0,
    thermal_k_w_mk: 16.3,
    max_temp_c: 450.0,
    velocity_min_m_s: 0.8,
    velocity_max_m_s: 3.5,
    k_curve_w_mk: [[20.0, 14.6], [100.0, 15.8], [200.0, 17.2], [300.0, 18.6], [450.0, 20.2]],
    e_curve_gpa: [[20.0, 193.0], [100.0, 189.0], [200.0, 183.0], [300.0, 175.0], [450.0, 166.0]],
    alpha_curve_1e6_k: [[20.0, 16.5], [100.0, 16.6], [200.0, 17.2], [300.0, 17.6], [450.0, 18.2]],
    allowable_stress_curve_mpa: [[20.0, 115.0], [100.0, 115.0], [150.0, 107.0], [200.0, 100.0], [300.0, 91.0], [450.0, 84.0]],
    corrosion: {
      chloride_max_ppm_lt60c: 250.0,
      chloride_max_ppm_ge60c: 150.0,
      seawater_suitable: false,
      h2so4_dewpoint_resistant: false,
      hcl_dewpoint_resistant: false,
      ammonia_compatible: true,
      fluoride_compatible: false,
      ph_range: [3.5, 11.0],
      summary: "Mo-bearing austenitic stainless steel; Cl- <= 250 ppm (<60 C); marginal under condensing H2SO4/HCl.",
      citation: "ASME BPVC Sec. II Part D / ASTM A249 / GB/T 150.2",
    },
  },
  {
    key: "20#",
    label: "20# Carbon Steel / SA-106B",
    aliases: ["20#", "20#碳钢", "carbon_steel_20", "SA-106B", "SA106B", "SA-516-70", "A106B"],
    standards: ["GB/T 8163", "ASME SA-106", "ASME SA-516"],
    category: "carbon_steel",
    is_shop_5alloy: true,
    density_kg_m3: 7850.0,
    thermal_k_w_mk: 50.0,
    max_temp_c: 380.0,
    velocity_min_m_s: 0.8,
    velocity_max_m_s: 2.8,
    k_curve_w_mk: [[20.0, 51.9], [100.0, 50.0], [200.0, 47.0], [300.0, 43.8], [380.0, 41.0]],
    e_curve_gpa: [[20.0, 205.0], [100.0, 200.0], [200.0, 193.0], [300.0, 185.0], [380.0, 178.0]],
    alpha_curve_1e6_k: [[20.0, 12.1], [100.0, 12.5], [200.0, 13.0], [300.0, 13.6], [380.0, 14.0]],
    allowable_stress_curve_mpa: [[20.0, 130.0], [100.0, 130.0], [150.0, 127.0], [200.0, 122.0], [300.0, 110.0], [380.0, 95.0]],
    corrosion: {
      chloride_max_ppm_lt60c: 50.0,
      chloride_max_ppm_ge60c: 25.0,
      seawater_suitable: false,
      h2so4_dewpoint_resistant: false,
      hcl_dewpoint_resistant: false,
      ammonia_compatible: true,
      fluoride_compatible: false,
      ph_range: [7.0, 11.0],
      summary: "Dry clean gas, thermal oil, or treated boiler feedwater only; severe corrosion below water or acid dew point.",
      citation: "GB/T 8163 / GB/T 150.2 / ASME SA-106",
    },
  },
  {
    key: "09CrCuSb",
    label: "09CrCuSb (ND Steel)",
    aliases: ["09CrCuSb", "ND", "NDSteel", "ND钢"],
    standards: ["GB/T 41999", "NB/T 47019", "SH/T 3096"],
    category: "acid_dewpoint_steel",
    is_shop_5alloy: true,
    density_kg_m3: 7850.0,
    thermal_k_w_mk: 46.0,
    max_temp_c: 400.0,
    velocity_min_m_s: 0.8,
    velocity_max_m_s: 2.8,
    k_curve_w_mk: [[20.0, 46.0], [100.0, 44.5], [200.0, 42.5], [300.0, 40.5], [400.0, 38.5]],
    e_curve_gpa: [[20.0, 205.0], [100.0, 200.0], [200.0, 193.0], [300.0, 184.0], [400.0, 176.0]],
    alpha_curve_1e6_k: [[20.0, 12.0], [100.0, 12.4], [200.0, 12.9], [300.0, 13.5], [400.0, 13.9]],
    allowable_stress_curve_mpa: [[20.0, 135.0], [100.0, 135.0], [150.0, 131.0], [200.0, 126.0], [300.0, 115.0], [400.0, 102.0]],
    corrosion: {
      chloride_max_ppm_lt60c: 200.0,
      chloride_max_ppm_ge60c: 150.0,
      seawater_suitable: false,
      h2so4_dewpoint_resistant: true,
      hcl_dewpoint_resistant: false,
      ammonia_compatible: true,
      fluoride_compatible: false,
      ph_range: [1.5, 9.0],
      summary: "Primary < 0.1 MPa sulfuric acid dew-point steel for flue-gas air preheaters; avoid condensing HCl.",
      citation: "GB/T 41999 / NB/T 47019 / SH/T 3096",
    },
  },
  {
    key: "Al1060",
    label: "1060 / AA1060 Pure Aluminum Fin Stock",
    aliases: ["Al1060", "1060", "AA1060", "1060铝", "铝翅片", "PureAl", "纯铝"],
    standards: ["ASTM B209", "GB/T 3880"],
    category: "aluminum_alloy",
    is_shop_5alloy: false,
    density_kg_m3: 2705.0,
    thermal_k_w_mk: 234.0,
    max_temp_c: 150.0,
    velocity_min_m_s: 0.5,
    velocity_max_m_s: 2.0,
    k_curve_w_mk: [[20.0, 234.0], [100.0, 231.0], [150.0, 228.0]],
    e_curve_gpa: [[20.0, 69.0], [100.0, 65.0], [150.0, 62.0]],
    alpha_curve_1e6_k: [[20.0, 23.6], [100.0, 24.1], [150.0, 24.6]],
    allowable_stress_curve_mpa: [[20.0, 18.0], [100.0, 13.0], [150.0, 9.0]],
    corrosion: {
      chloride_max_ppm_lt60c: 30.0,
      chloride_max_ppm_ge60c: 10.0,
      seawater_suitable: false,
      h2so4_dewpoint_resistant: false,
      hcl_dewpoint_resistant: false,
      ammonia_compatible: true,
      fluoride_compatible: false,
      ph_range: [4.5, 8.5],
      summary: "Lightweight high-conductivity aluminum fins for clean neutral air (pH 4.5-8.5); avoid alkaline wash and coastal salt spray.",
      citation: "ASTM B209 / GB/T 3880 / ASME BPVC Sec. II Part D",
    },
  },
  {
    key: "Al1100",
    label: "1100 / AA1100 Aluminum Fin Stock",
    aliases: ["Al1100", "1100", "AA1100", "Aluminum", "Aluminium", "Al", "铝", "1100铝"],
    standards: ["ASTM B209", "ASME SB-209", "GB/T 3880"],
    category: "aluminum_alloy",
    is_shop_5alloy: false,
    density_kg_m3: 2710.0,
    thermal_k_w_mk: 222.0,
    max_temp_c: 150.0,
    velocity_min_m_s: 0.5,
    velocity_max_m_s: 2.0,
    k_curve_w_mk: [[20.0, 222.0], [100.0, 220.0], [150.0, 218.0]],
    e_curve_gpa: [[20.0, 69.0], [100.0, 65.0], [150.0, 62.0]],
    alpha_curve_1e6_k: [[20.0, 23.6], [100.0, 24.1], [150.0, 24.6]],
    allowable_stress_curve_mpa: [[20.0, 24.0], [100.0, 17.0], [150.0, 11.0]],
    corrosion: {
      chloride_max_ppm_lt60c: 30.0,
      chloride_max_ppm_ge60c: 10.0,
      seawater_suitable: false,
      h2so4_dewpoint_resistant: false,
      hcl_dewpoint_resistant: false,
      ammonia_compatible: true,
      fluoride_compatible: false,
      ph_range: [4.5, 8.5],
      summary: "Standard AHU/chilled-water aluminum fin alloy (pH 4.5-8.5); avoid caustic cleaning agents and seawater.",
      citation: "ASME SB-209 / ASTM B209",
    },
  },
  {
    key: "Al3003",
    label: "3003 / AA3003 Aluminum-Manganese Alloy",
    aliases: ["Al3003", "3003", "AA3003", "3003铝", "AlMn"],
    standards: ["ASTM B209", "ASME SB-209", "GB/T 3880"],
    category: "aluminum_alloy",
    is_shop_5alloy: false,
    density_kg_m3: 2730.0,
    thermal_k_w_mk: 162.0,
    max_temp_c: 200.0,
    velocity_min_m_s: 0.6,
    velocity_max_m_s: 2.2,
    k_curve_w_mk: [[20.0, 162.0], [100.0, 165.0], [150.0, 166.5], [200.0, 168.0]],
    e_curve_gpa: [[20.0, 69.0], [100.0, 66.0], [150.0, 64.0], [200.0, 61.0]],
    alpha_curve_1e6_k: [[20.0, 23.2], [100.0, 23.7], [200.0, 24.4]],
    allowable_stress_curve_mpa: [[20.0, 41.0], [100.0, 34.0], [150.0, 29.0], [200.0, 24.0]],
    corrosion: {
      chloride_max_ppm_lt60c: 50.0,
      chloride_max_ppm_ge60c: 20.0,
      seawater_suitable: false,
      h2so4_dewpoint_resistant: false,
      hcl_dewpoint_resistant: false,
      ammonia_compatible: true,
      fluoride_compatible: false,
      ph_range: [4.5, 8.5],
      summary: "Higher-strength brazed plate-fin and vibration-resistant aluminum alloy up to 200 C.",
      citation: "ASME SB-209 / ASTM B209 / ASME BPVC Sec. II Part D",
    },
  },
  {
    key: "TA2",
    label: "TA2 / Titanium Grade 2 (UNS R50400)",
    aliases: ["TA2", "Gr2", "Gr.2", "Grade2", "Titanium", "Ti", "R50400", "UNS R50400", "钛", "钛管"],
    standards: ["ASME SB-338", "ASTM B338", "GB/T 3625"],
    category: "titanium_alloy",
    is_shop_5alloy: false,
    density_kg_m3: 4510.0,
    thermal_k_w_mk: 21.9,
    max_temp_c: 315.0,
    velocity_min_m_s: 1.0,
    velocity_max_m_s: 6.0,
    k_curve_w_mk: [[20.0, 21.9], [100.0, 20.9], [200.0, 20.1], [315.0, 19.6]],
    e_curve_gpa: [[20.0, 105.0], [100.0, 100.0], [200.0, 94.0], [315.0, 88.0]],
    alpha_curve_1e6_k: [[20.0, 8.9], [100.0, 9.1], [200.0, 9.4], [315.0, 9.7]],
    allowable_stress_curve_mpa: [[20.0, 138.0], [100.0, 118.0], [150.0, 102.0], [200.0, 88.0], [315.0, 66.0]],
    corrosion: {
      chloride_max_ppm_lt60c: 25000.0,
      chloride_max_ppm_ge60c: 20000.0,
      seawater_suitable: true,
      h2so4_dewpoint_resistant: false,
      hcl_dewpoint_resistant: false,
      ammonia_compatible: true,
      fluoride_compatible: false,
      ph_range: [2.0, 11.5],
      summary: "Premier seawater, brackish water, and wet-chlorine alloy (Cl- > 20000 ppm, v up to 6.0 m/s); avoid HF/fluorides and anhydrous Cl2.",
      citation: "ASME SB-338 Gr.2 / GB/T 3625 / TEMA",
    },
  },
  {
    key: "2205",
    label: "2205 Duplex Stainless Steel (UNS S32205 / S31803)",
    aliases: ["2205", "UNS S32205", "S32205", "S31803", "Duplex2205", "Duplex", "双相钢", "双相不锈钢"],
    standards: ["ASTM A789", "ASME SA-789", "EN 10216-5", "GB/T 21833"],
    category: "duplex_stainless",
    is_shop_5alloy: false,
    density_kg_m3: 7805.0,
    thermal_k_w_mk: 15.0,
    max_temp_c: 315.0,
    velocity_min_m_s: 0.8,
    velocity_max_m_s: 4.0,
    k_curve_w_mk: [[20.0, 15.0], [100.0, 16.2], [200.0, 17.8], [315.0, 19.5]],
    e_curve_gpa: [[20.0, 200.0], [100.0, 194.0], [200.0, 186.0], [315.0, 174.0]],
    alpha_curve_1e6_k: [[20.0, 13.7], [100.0, 14.0], [200.0, 14.3], [315.0, 14.7]],
    allowable_stress_curve_mpa: [[20.0, 193.0], [100.0, 193.0], [150.0, 182.0], [200.0, 172.0], [315.0, 155.0]],
    corrosion: {
      chloride_max_ppm_lt60c: 2000.0,
      chloride_max_ppm_ge60c: 1000.0,
      seawater_suitable: false,
      h2so4_dewpoint_resistant: false,
      hcl_dewpoint_resistant: false,
      ammonia_compatible: true,
      fluoride_compatible: false,
      ph_range: [2.5, 11.5],
      summary: "High-strength austenitic-ferritic duplex stainless resisting chloride SCC up to 1000-2000 ppm; 315 C upper limit (475 C embrittlement).",
      citation: "ASME SA-789 / ASTM A789 / EN 10216-5",
    },
  },
  {
    key: "Hastelloy C-276",
    label: "Hastelloy C-276 (UNS N10276)",
    aliases: ["Hastelloy C-276", "Hastelloy", "C-276", "C276", "N10276", "UNS N10276", "Alloy C276", "哈氏合金"],
    standards: ["ASME SB-622", "ASTM B622", "GB/T 15007"],
    category: "nickel_superalloy",
    is_shop_5alloy: false,
    density_kg_m3: 8890.0,
    thermal_k_w_mk: 10.2,
    max_temp_c: 538.0,
    velocity_min_m_s: 0.8,
    velocity_max_m_s: 4.5,
    k_curve_w_mk: [[20.0, 10.2], [100.0, 11.5], [200.0, 13.0], [300.0, 14.6], [400.0, 16.2], [538.0, 18.0]],
    e_curve_gpa: [[20.0, 205.0], [100.0, 201.0], [200.0, 195.0], [300.0, 189.0], [400.0, 183.0], [538.0, 176.0]],
    alpha_curve_1e6_k: [[20.0, 11.2], [100.0, 11.7], [200.0, 12.2], [300.0, 12.7], [400.0, 13.2], [538.0, 13.8]],
    allowable_stress_curve_mpa: [[20.0, 188.0], [100.0, 188.0], [200.0, 180.0], [300.0, 169.0], [400.0, 158.0], [538.0, 148.0]],
    corrosion: {
      chloride_max_ppm_lt60c: 50000.0,
      chloride_max_ppm_ge60c: 30000.0,
      seawater_suitable: true,
      h2so4_dewpoint_resistant: true,
      hcl_dewpoint_resistant: true,
      ammonia_compatible: true,
      fluoride_compatible: true,
      ph_range: [0.5, 13.0],
      summary: "Ni-Mo-Cr superalloy for condensing HCl, mixed H2SO4/HCl flue gas, wet chlorine, and severe oxidizing/reducing chemical service.",
      citation: "ASME SB-622 / ASTM B622 / ASME BPVC Sec. II Part D",
    },
  },
  {
    key: "Inconel 625",
    label: "Inconel 625 / Alloy 625 (UNS N06625)",
    aliases: ["Inconel 625", "Inconel625", "Inconel", "Alloy 625", "Alloy625", "N06625", "UNS N06625", "625"],
    standards: ["ASME SB-444", "ASTM B444", "ASME SB-443"],
    category: "nickel_superalloy",
    is_shop_5alloy: false,
    density_kg_m3: 8440.0,
    thermal_k_w_mk: 9.8,
    max_temp_c: 649.0,
    velocity_min_m_s: 0.8,
    velocity_max_m_s: 4.5,
    k_curve_w_mk: [[20.0, 9.8], [100.0, 10.9], [200.0, 12.3], [300.0, 13.8], [400.0, 15.2], [500.0, 16.6], [600.0, 17.9], [649.0, 18.5]],
    e_curve_gpa: [[20.0, 207.0], [100.0, 202.0], [200.0, 196.0], [300.0, 190.0], [400.0, 184.0], [500.0, 179.0], [600.0, 175.0], [649.0, 173.0]],
    alpha_curve_1e6_k: [[20.0, 12.8], [100.0, 13.0], [200.0, 13.4], [300.0, 13.8], [400.0, 14.2], [500.0, 14.6], [600.0, 15.0], [649.0, 15.2]],
    allowable_stress_curve_mpa: [[20.0, 241.0], [100.0, 241.0], [200.0, 233.0], [300.0, 224.0], [400.0, 218.0], [500.0, 215.0], [600.0, 212.0], [649.0, 210.0]],
    corrosion: {
      chloride_max_ppm_lt60c: 50000.0,
      chloride_max_ppm_ge60c: 35000.0,
      seawater_suitable: true,
      h2so4_dewpoint_resistant: true,
      hcl_dewpoint_resistant: true,
      ammonia_compatible: true,
      fluoride_compatible: true,
      ph_range: [0.5, 13.5],
      summary: "High-temperature Ni-Cr-Mo-Nb superalloy up to 649 C for hot corrosive flue gas, sour seawater, and fluoride-containing brines.",
      citation: "ASME SB-444 / ASTM B444 / ASME BPVC Sec. II Part D",
    },
  },
  {
    key: "CuNi 90/10",
    label: "CuNi 90/10 Copper-Nickel (C70600 / BFe10-1-1)",
    aliases: ["CuNi 90/10", "CuNi90/10", "CuNi", "C70600", "C706", "BFe10-1-1", "B10", "白铜"],
    standards: ["ASME SB-111", "ASTM B111", "GB/T 8890"],
    category: "copper_nickel",
    is_shop_5alloy: false,
    density_kg_m3: 8940.0,
    thermal_k_w_mk: 45.0,
    max_temp_c: 260.0,
    velocity_min_m_s: 0.8,
    velocity_max_m_s: 2.5,
    k_curve_w_mk: [[20.0, 45.0], [100.0, 49.0], [200.0, 54.5], [260.0, 58.0]],
    e_curve_gpa: [[20.0, 135.0], [100.0, 130.0], [200.0, 124.0], [260.0, 120.0]],
    alpha_curve_1e6_k: [[20.0, 17.1], [100.0, 17.5], [200.0, 18.0], [260.0, 18.3]],
    allowable_stress_curve_mpa: [[20.0, 72.0], [100.0, 68.0], [150.0, 64.0], [200.0, 60.0], [260.0, 54.0]],
    corrosion: {
      chloride_max_ppm_lt60c: 25000.0,
      chloride_max_ppm_ge60c: 20000.0,
      seawater_suitable: true,
      h2so4_dewpoint_resistant: false,
      hcl_dewpoint_resistant: false,
      ammonia_compatible: false,
      fluoride_compatible: false,
      ph_range: [6.0, 9.0],
      summary: "Marine biofouling-resistant Cu-Ni for seawater coolers (strictly keep seawater velocity <= 2.5 m/s); avoid ammonia and sulfides.",
      citation: "ASME SB-111 / ASTM B111 / GB/T 8890",
    },
  },
];

export const FIN_PROCESSES = [
  { key: "tension_wound", label: "Tension-Wound (缠绕)", aliases: ["tension_wound", "缠绕"], contact_r_m2k_w: 9.0e-5, max_temp_c: 120.0 },
  { key: "plate_collar", label: "Expanded Plate-Collar (套片)", aliases: ["plate_collar", "套片"], contact_r_m2k_w: 5.5e-5, max_temp_c: 160.0 },
  { key: "g_embedded", label: "G-Type Embedded Fin (镶嵌)", aliases: ["g_embedded", "镶嵌"], contact_r_m2k_w: 3.5e-5, max_temp_c: 350.0 },
  { key: "integral_rolled", label: "Integral Rolled Fin (整体轧制)", aliases: ["integral_rolled", "整体轧制", "bimetallic_extruded"], contact_r_m2k_w: 2.0e-5, max_temp_c: 280.0 },
  { key: "hf_welded", label: "HF Helical / H-Type Welded (高频焊)", aliases: ["hf_welded", "高频焊"], contact_r_m2k_w: 0.0, max_temp_c: 450.0 },
  { key: "brazed", label: "Controlled-Atmosphere Brazed (钎焊)", aliases: ["brazed", "钎焊"], contact_r_m2k_w: 0.0, max_temp_c: 400.0 },
];

const MATERIALS_BY_KEY = Object.fromEntries(INDUSTRIAL_MATERIALS.map((m) => [m.key, m]));

const ALIAS_MAP = {};
for (const mat of INDUSTRIAL_MATERIALS) {
  const canon = mat.key;
  const candidates = [canon, mat.label, ...(mat.aliases || [])];
  for (const tok of candidates) {
    const norm1 = String(tok).trim().toUpperCase().replace(/\s+/g, "");
    const norm2 = norm1.replace(/[-_]/g, "");
    ALIAS_MAP[norm1] = canon;
    ALIAS_MAP[norm2] = canon;
  }
}
Object.assign(ALIAS_MAP, {
  CARBON_STEEL_20: "20#",
  CARBONSTEEL20: "20#",
  SA106: "20#",
  SA516: "20#",
  SA51670: "20#",
  CUNI9010: "CuNi 90/10",
  ALLOYC276: "Hastelloy C-276",
  ALLOY625: "Inconel 625",
});

function roundHalfEven(num, digits = 4) {
  const factor = Math.pow(10, digits);
  const scaled = num * factor;
  const fl = Math.floor(scaled);
  const diff = scaled - fl;
  let r;
  if (Math.abs(diff - 0.5) < 1e-12) {
    r = ((fl % 2 === 0) ? fl : fl + 1) / factor;
  } else {
    r = Math.round(scaled) / factor;
  }
  return Math.abs(r) < 1e-12 ? 0.0 : r;
}

function interpCurve(curve, tempC) {
  const t = Number(tempC);
  if (t <= curve[0][0]) return Number(curve[0][1]);
  if (t >= curve[curve.length - 1][0]) return Number(curve[curve.length - 1][1]);
  for (let i = 0; i < curve.length - 1; i++) {
    const [t0, v0] = curve[i];
    const [t1, v1] = curve[i + 1];
    if (t0 <= t && t <= t1) {
      const frac = (t - t0) / (t1 - t0);
      return v0 + frac * (v1 - v0);
    }
  }
  return Number(curve[curve.length - 1][1]);
}

export function resolveMaterialKey(material, { strict_5alloy_mode = false, field_name = "material" } = {}) {
  if (typeof strict_5alloy_mode !== "boolean") {
    throw new Error("strict_5alloy_mode must be a boolean.");
  }
  if (typeof material !== "string" || !material.trim()) {
    throw new Error(`${field_name} must be a non-empty material string.`);
  }
  const norm1 = material.trim().toUpperCase().replace(/\s+/g, "");
  const norm2 = norm1.replace(/[-_]/g, "");
  const canon = ALIAS_MAP[norm1] || ALIAS_MAP[norm2] || null;
  if (!canon) {
    if (strict_5alloy_mode) {
      throw new Error(`Unsupported ${field_name} ${material}. Allowed Strict 5-Alloy Shop Mode: ${SHOP_5ALLOY_KEYS.join(", ")}.`);
    }
    throw new Error(`Unsupported ${field_name} ${material}. Allowed 13-alloy industrial library: ${INDUSTRIAL_13_KEYS.join(", ")}.`);
  }
  if (strict_5alloy_mode && !SHOP_5ALLOY_KEYS.includes(canon)) {
    throw new Error(
      `STRICT_5ALLOY_SHOP_MODE_VIOLATION: ${field_name} ${material} (${canon}) is disallowed in Strict 5-Alloy Shop Mode; allowed shop alloys: ${SHOP_5ALLOY_KEYS.join(", ")}.`
    );
  }
  return canon;
}

export function loadMaterialsMatrix(strict5AlloyMode = false) {
  if (typeof strict5AlloyMode !== "boolean") {
    throw new Error("strict_5alloy_mode must be a boolean.");
  }
  const mats = strict5AlloyMode
    ? INDUSTRIAL_MATERIALS.filter((m) => m.is_shop_5alloy)
    : INDUSTRIAL_MATERIALS.slice();
  return {
    schema_version: "1.1.0",
    strict_5alloy_mode: strict5AlloyMode,
    shop_5alloy_keys: [...SHOP_5ALLOY_KEYS],
    industrial_13_keys: [...INDUSTRIAL_13_KEYS],
    materials: mats.map((m) => ({ ...m })),
    fin_materials: mats.map((m) => ({
      key: m.key,
      label: m.label,
      aliases: [...m.aliases],
      standards: [...m.standards],
      is_shop_5alloy: m.is_shop_5alloy,
      density_kg_m3: m.density_kg_m3,
      thermal_k_w_mk: m.thermal_k_w_mk,
      max_temp_c: m.max_temp_c,
    })),
    fin_processes: FIN_PROCESSES.map((p) => ({ ...p })),
  };
}

export function listMaterials({ strict_5alloy_mode = false } = {}) {
  return loadMaterialsMatrix(strict_5alloy_mode).materials;
}

export function getMaterialSpec(material, { strict_5alloy_mode = false } = {}) {
  const canon = resolveMaterialKey(material, { strict_5alloy_mode });
  return { ...MATERIALS_BY_KEY[canon] };
}

export function getMaterialPropsAtTemp(
  material,
  tempC = 20.0,
  { strict_5alloy_mode = false, clamp_temp = false } = {}
) {
  if (typeof clamp_temp !== "boolean") throw new Error("clamp_temp must be a boolean.");
  const canon = resolveMaterialKey(material, { strict_5alloy_mode });
  if (typeof tempC === "boolean" || tempC === null || tempC === undefined || !Number.isFinite(Number(tempC))) {
    throw new Error("temp_c must be a finite real number.");
  }
  const tVal = Math.abs(Number(tempC)) < 1e-12 ? 0.0 : Number(tempC);
  const spec = MATERIALS_BY_KEY[canon];
  const tMax = Number(spec.max_temp_c);
  if (!clamp_temp && (tVal < -40.0 || tVal > tMax)) {
    throw new Error(`design_temp_c (${tVal.toFixed(1)} C) exceeds allowable range [-40.0, ${tMax.toFixed(1)}] C for material ${canon}.`);
  }

  return {
    key: canon,
    label: spec.label,
    standards: [...spec.standards],
    category: spec.category,
    is_shop_5alloy: Boolean(spec.is_shop_5alloy),
    temp_c: roundHalfEven(tVal, 2),
    max_temp_c: tMax,
    density_kg_m3: Number(spec.density_kg_m3),
    k_w_mk: roundHalfEven(interpCurve(spec.k_curve_w_mk, tVal), 4),
    e_gpa: roundHalfEven(interpCurve(spec.e_curve_gpa, tVal), 4),
    alpha_1e6_k: roundHalfEven(interpCurve(spec.alpha_curve_1e6_k, tVal), 4),
    allowable_stress_mpa: roundHalfEven(interpCurve(spec.allowable_stress_curve_mpa, tVal), 4),
    velocity_min_m_s: Number(spec.velocity_min_m_s),
    velocity_max_m_s: Number(spec.velocity_max_m_s),
    corrosion: { ...spec.corrosion },
  };
}

export function checkMaterialCorrosionCompatibility(
  material,
  {
    temp_c = 25.0,
    chloride_ppm = 0.0,
    seawater = false,
    condensing_h2so4 = false,
    condensing_hcl = false,
    ammonia_present = false,
    fluoride_present = false,
    strict_5alloy_mode = false,
  } = {}
) {
  const canon = resolveMaterialKey(material, { strict_5alloy_mode });
  const tVal = Number(temp_c);
  const cl = Number(chloride_ppm);
  if (!Number.isFinite(tVal) || !Number.isFinite(cl) || cl < 0.0) {
    throw new Error("temp_c must be finite and chloride_ppm must be >= 0.");
  }
  const spec = MATERIALS_BY_KEY[canon];
  const corr = spec.corrosion;
  const warnings = [];
  if (tVal > Number(spec.max_temp_c)) {
    warnings.push(`TEMP_EXCEEDS_MAX: ${tVal.toFixed(1)} C > T_max ${Number(spec.max_temp_c).toFixed(1)} C for ${canon}.`);
  }
  const clLimit = Number(tVal >= 60.0 ? corr.chloride_max_ppm_ge60c : corr.chloride_max_ppm_lt60c);
  if (cl > clLimit) {
    warnings.push(`CHLORIDE_EXCEEDS_LIMIT: Cl- ${cl.toFixed(1)} ppm > ${clLimit.toFixed(1)} ppm limit at ${tVal.toFixed(1)} C for ${canon}.`);
  }
  if (seawater && !corr.seawater_suitable) {
    warnings.push(`SEAWATER_INCOMPATIBLE: ${canon} is not rated for continuous seawater immersion.`);
  }
  if (condensing_h2so4 && !corr.h2so4_dewpoint_resistant) {
    warnings.push(`H2SO4_DEWPOINT_RISK: ${canon} lacks sulfuric-acid dew-point resistance.`);
  }
  if (condensing_hcl && !corr.hcl_dewpoint_resistant) {
    warnings.push(`HCL_CONDENSATION_RISK: ${canon} is attacked by condensing HCl.`);
  }
  if (ammonia_present && !corr.ammonia_compatible) {
    warnings.push(`AMMONIA_SCC_RISK: ${canon} (copper-bearing) suffers stress-corrosion cracking in ammonia.`);
  }
  if (fluoride_present && !corr.fluoride_compatible) {
    warnings.push(`FLUORIDE_ATTACK_RISK: ${canon} is attacked by HF/fluoride species.`);
  }
  return {
    material: canon,
    compatible: warnings.length === 0,
    warnings,
    corrosion_limits: { ...corr },
  };
}
