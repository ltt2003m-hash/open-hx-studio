// 独立权威实验与文献基准静态数据（与 src/open_hx/data/experimental_benchmarks.json 严格 1:1 对齐）
export const EXPERIMENTAL_BENCHMARKS = {
  "schema_version": "2.0.0",
  "description": "Independent authoritative experimental, textbook, standard-table, and sanitized workshop calibration dataset for OpenHX-Studio (Zero Self-Inversion).",
  "benchmarks": {
    "BM-01": {
      "case_id": "BM-01",
      "name": "Tube-side Turbulent Convection (Gnielinski)",
      "source_type": "published_standard",
      "reference": "VDI Heat Atlas (2nd Ed., 2010), Ch. G1 / Gnielinski (1976), Int. Chem. Eng. 16:359-368",
      "metric_name": "nusselt_inside",
      "max_allowed_err_pct": 1.5,
      "domain_bounds": {
        "reynolds_inside": [
          2300.0,
          5000000.0
        ],
        "prandtl": [
          0.5,
          2000.0
        ]
      },
      "reference_points": [
        {
          "point_id": "VDI-G1-60C-12M3H",
          "inputs": {
            "finned_length_mm": 3000.0,
            "finned_height_mm": 500.0,
            "rows": 2,
            "tube_pitch_mm": 50.0,
            "tube_od_mm": 25.0,
            "tube_wall_mm": 2.5,
            "tube_material": "304",
            "liquid_flow_m3_h": 12.0,
            "liquid_mean_temp_c": 60.0,
            "circuits": 10,
            "friction_model": "petukhov",
            "apply_entrance_factor": true
          },
          "ref_nusselt": 210.603,
          "ref_darcy_f": 0.021498,
          "ref_reynolds": 44769.0,
          "ref_prandtl": 2.9936
        },
        {
          "point_id": "VDI-G1-20C-LOW-TURB",
          "inputs": {
            "finned_length_mm": 2000.0,
            "finned_height_mm": 500.0,
            "rows": 2,
            "tube_pitch_mm": 50.0,
            "tube_od_mm": 25.0,
            "tube_wall_mm": 2.5,
            "tube_material": "304",
            "liquid_flow_m3_h": 4.5446,
            "liquid_mean_temp_c": 20.0,
            "circuits": 10,
            "friction_model": "petukhov",
            "apply_entrance_factor": true
          },
          "ref_nusselt": 66.46,
          "ref_darcy_f": 0.0335,
          "ref_reynolds": 8011.0,
          "ref_prandtl": 7.01
        },
        {
          "point_id": "VDI-G1-60C-HIGH-RE",
          "inputs": {
            "finned_length_mm": 3000.0,
            "finned_height_mm": 500.0,
            "rows": 2,
            "tube_pitch_mm": 50.0,
            "tube_od_mm": 25.0,
            "tube_wall_mm": 2.5,
            "tube_material": "304",
            "liquid_flow_m3_h": 26.804,
            "liquid_mean_temp_c": 60.0,
            "circuits": 10,
            "friction_model": "petukhov",
            "apply_entrance_factor": true
          },
          "ref_nusselt": 413.3,
          "ref_darcy_f": 0.01797,
          "ref_reynolds": 99998.0,
          "ref_prandtl": 2.9936
        }
      ]
    },
    "BM-02": {
      "case_id": "BM-02",
      "name": "Rough Pipe Darcy Friction (Colebrook-White / Moody Chart)",
      "source_type": "published_standard",
      "reference": "Colebrook (1939), J. Inst. Civil Eng. 11(4):133-156 / Perry's Chemical Engineers' Handbook Moody Chart",
      "metric_name": "darcy_friction_f",
      "max_allowed_err_pct": 0.5,
      "domain_bounds": {
        "reynolds_inside": [
          4000.0,
          100000000.0
        ],
        "relative_roughness": [
          0.0,
          0.05
        ]
      },
      "reference_points": [
        {
          "point_id": "MOODY-002-1E5",
          "inputs": {
            "finned_length_mm": 2000.0,
            "finned_height_mm": 500.0,
            "rows": 2,
            "tube_pitch_mm": 50.0,
            "tube_od_mm": 25.0,
            "tube_wall_mm": 2.5,
            "tube_material": "20#",
            "liquid_flow_m3_h": 56.73647,
            "liquid_mean_temp_c": 20.0,
            "circuits": 10,
            "friction_model": "colebrook",
            "roughness_mm": 0.04
          },
          "relative_roughness": 0.002,
          "ref_darcy_f": 0.025107,
          "moody_chart_nominal": 0.0251
        },
        {
          "point_id": "MOODY-001-1E4",
          "inputs": {
            "finned_length_mm": 2000.0,
            "finned_height_mm": 500.0,
            "rows": 2,
            "tube_pitch_mm": 50.0,
            "tube_od_mm": 25.0,
            "tube_wall_mm": 2.5,
            "tube_material": "20#",
            "liquid_flow_m3_h": 5.67365,
            "liquid_mean_temp_c": 20.0,
            "circuits": 10,
            "friction_model": "colebrook",
            "roughness_mm": 0.02
          },
          "relative_roughness": 0.001,
          "ref_darcy_f": 0.032404,
          "moody_chart_nominal": 0.0318
        },
        {
          "point_id": "MOODY-001-1E5",
          "inputs": {
            "finned_length_mm": 2000.0,
            "finned_height_mm": 500.0,
            "rows": 2,
            "tube_pitch_mm": 50.0,
            "tube_od_mm": 25.0,
            "tube_wall_mm": 2.5,
            "tube_material": "20#",
            "liquid_flow_m3_h": 56.73647,
            "liquid_mean_temp_c": 20.0,
            "circuits": 10,
            "friction_model": "colebrook",
            "roughness_mm": 0.02
          },
          "relative_roughness": 0.001,
          "ref_darcy_f": 0.022174,
          "moody_chart_nominal": 0.0216
        },
        {
          "point_id": "MOODY-002-1E6",
          "inputs": {
            "finned_length_mm": 2000.0,
            "finned_height_mm": 500.0,
            "rows": 2,
            "tube_pitch_mm": 50.0,
            "tube_od_mm": 25.0,
            "tube_wall_mm": 2.5,
            "tube_material": "20#",
            "liquid_flow_m3_h": 567.36472,
            "liquid_mean_temp_c": 20.0,
            "circuits": 10,
            "friction_model": "colebrook",
            "roughness_mm": 0.04
          },
          "relative_roughness": 0.002,
          "ref_darcy_f": 0.023584,
          "moody_chart_nominal": 0.0235
        }
      ]
    },
    "BM-03": {
      "case_id": "BM-03",
      "name": "Shell-Side Kern Method (Kern 1950 Ex. 7.3 Kerosene-Crude & Ex. 7.4)",
      "source_type": "published_textbook",
      "reference": "D.Q. Kern (1950), Process Heat Transfer, Ex. 7.3 (Kerosene-Crude Oil Exchanger, p.148) & Ex. 7.4",
      "metric_name": "shell_htc_w_m2k",
      "max_allowed_err_pct": 12.0,
      "domain_bounds": {
        "reynolds_shell": [
          2000.0,
          1000000.0
        ],
        "pt_over_do": [
          1.2,
          2.5
        ]
      },
      "reference_points": [
        {
          "point_id": "KERN-EX73-KEROSENE-CRUDE",
          "inputs": {
            "di_mm": 539.75,
            "tube_od_mm": 25.4,
            "tube_pitch_mm": 31.75,
            "layout_angle_deg": 90,
            "baffle_spacing_mm": 127.0,
            "n_baffles": 37,
            "mass_flow_kg_s": 5.5187,
            "rho_kg_m3": 730.0,
            "cp_kj_kg_k": 2.47,
            "mu_pa_s": 0.000401,
            "k_w_mk": 0.132
          },
          "ref_shell_htc_w_m2k": 959.6,
          "textbook_ho_btu_hr_ft2_f": 169.0,
          "textbook_uc_btu_hr_ft2_f": 69.3,
          "textbook_area_ft2": 662.0,
          "textbook_q_btu_hr": 5100000.0
        }
      ],
      "ex74_ft_check": {
        "t_hot_in": 198.89,
        "t_hot_out": 93.33,
        "t_cold_in": 37.78,
        "t_cold_out": 76.67,
        "ref_lmtd_c": 84.56
      }
    },
    "BM-04": {
      "case_id": "BM-04",
      "name": "Shell-Side Bell-Delaware Correction Factors (Bell 1963 / Serth Ch. 5)",
      "source_type": "published_literature",
      "reference": "Bell (1963) Univ. Delaware Bull. No. 5 / Taborek (1983) / Serth (2007) Ch. 5",
      "metric_name": "shell_htc_w_m2k",
      "max_allowed_err_pct": 15.0,
      "domain_bounds": {
        "reynolds_shell": [
          10.0,
          100000.0
        ],
        "baffle_cut_pct": [
          15.0,
          45.0
        ]
      },
      "reference_points": [
        {
          "point_id": "BELL-30DEG-1STRIP",
          "inputs": {
            "di_mm": 800.0,
            "tube_od_mm": 19.05,
            "tube_pitch_mm": 25.4,
            "layout_angle_deg": 30,
            "baffle_spacing_mm": 300.0,
            "baffle_cut_pct": 25.0,
            "n_baffles": 10,
            "shell_baffle_clearance_mm": 4.0,
            "tube_baffle_clearance_mm": 0.5,
            "sealing_strip_pairs": 1,
            "tube_passes": 2,
            "pass_lane_width_mm": 14.0,
            "mass_flow_kg_s": 45.0,
            "rho_kg_m3": 990.0,
            "cp_kj_kg_k": 4.18,
            "mu_pa_s": 0.0006,
            "k_w_mk": 0.635
          },
          "ref_shell_htc_w_m2k": 5194.88,
          "ref_shell_dp_kpa": 19.1768,
          "ref_j_c": 1.01577,
          "ref_j_l": 0.75637,
          "ref_j_b": 0.88835
        }
      ]
    },
    "BM-05": {
      "case_id": "BM-05",
      "name": "Compact Heat Exchangers eps-NTU & Bowman LMTD (Kays & London 1984)",
      "source_type": "published_table",
      "reference": "Kays & London (1984) Compact Heat Exchangers 3rd Ed. / Shah & Sekulic (2003) Eq. 3.112",
      "metric_name": "effectiveness_2row",
      "max_allowed_err_pct": 0.5,
      "domain_bounds": {
        "ntu": [
          0.0,
          20.0
        ],
        "c_ratio": [
          0.0,
          1.0
        ]
      },
      "reference_points": [
        {
          "point_id": "KL-CF-1.0-0.5",
          "ntu": 1.0,
          "c_ratio": 0.5,
          "flow_arrangement": "counterflow",
          "rows": 4,
          "ref_effectiveness": 0.5652
        },
        {
          "point_id": "KL-UNMIXED-2.0-1.0",
          "ntu": 2.0,
          "c_ratio": 1.0,
          "flow_arrangement": "crossflow_unmixed",
          "rows": 1,
          "ref_effectiveness": 0.614
        },
        {
          "point_id": "SHAH-2ROW-1.6-0.65",
          "ntu": 1.6,
          "c_ratio": 0.65,
          "flow_arrangement": "cross_counterflow",
          "rows": 2,
          "ref_effectiveness": 0.664839
        }
      ],
      "lmtd_check": {
        "t_hot_in": 140.0,
        "t_hot_out": 60.0,
        "t_cold_in": 20.0,
        "t_cold_out": 90.0,
        "flow_arrangement": "counterflow",
        "ref_lmtd_c": 44.8142
      }
    },
    "BM-06": {
      "case_id": "BM-06",
      "name": "Plain Fin-and-Tube Air-Side Wind Tunnel (Wang 1996/2000 & K&L 7.75-5/8T)",
      "source_type": "published_experiment",
      "reference": "Wang et al. (1996) Int. J. Refrig. 19(4) & (2000) IJHMT 43(15); Kays & London (1984) 7.75-5/8T (p.270) & 8.0-3/8T",
      "metric_name": "colburn_j",
      "max_allowed_err_pct": 18.0,
      "domain_bounds": {
        "re_dc": [
          300.0,
          10000.0
        ],
        "rows": [
          1,
          12
        ]
      },
      "kays_london_surfaces": [
        {
          "surface_id": "7.75-5/8T",
          "tube_od_mm": 16.38,
          "fin_pitch_mm": 3.62,
          "fin_thickness_mm": 0.25,
          "tube_pitch_mm": 38.1,
          "row_pitch_mm": 44.45,
          "published_dh_mm": 6.68,
          "published_sigma": 0.449,
          "published_alpha_m2_m3": 269.0
        },
        {
          "surface_id": "8.0-3/8T",
          "tube_od_mm": 10.2,
          "fin_pitch_mm": 3.18,
          "fin_thickness_mm": 0.33,
          "tube_pitch_mm": 25.4,
          "row_pitch_mm": 22.0,
          "published_sigma": 0.534
        }
      ],
      "reference_points": [
        {
          "point_id": "WANG2000-R4-RE500",
          "inputs": {
            "tube_od_mm": 9.52,
            "tube_pitch_mm": 25.4,
            "row_pitch_mm": 22.0,
            "fin_od_mm": 24.0,
            "fin_pitch_mm": 2.0,
            "fin_thickness_mm": 0.12,
            "rows": 4,
            "re_dc": 500.0,
            "rho_air_kg_m3": 1.2,
            "u_max_m_s": 1.5
          },
          "ref_j": 0.0224921,
          "ref_f": 0.098828
        },
        {
          "point_id": "WANG2000-R4-RE1000",
          "inputs": {
            "tube_od_mm": 9.52,
            "tube_pitch_mm": 25.4,
            "row_pitch_mm": 22.0,
            "fin_od_mm": 24.0,
            "fin_pitch_mm": 2.0,
            "fin_thickness_mm": 0.12,
            "rows": 4,
            "re_dc": 1000.0,
            "rho_air_kg_m3": 1.2,
            "u_max_m_s": 3.0
          },
          "ref_j": 0.0163066,
          "ref_f": 0.0621027
        },
        {
          "point_id": "WANG2000-R4-RE1500",
          "inputs": {
            "tube_od_mm": 9.52,
            "tube_pitch_mm": 25.4,
            "row_pitch_mm": 22.0,
            "fin_od_mm": 24.0,
            "fin_pitch_mm": 2.0,
            "fin_thickness_mm": 0.12,
            "rows": 4,
            "re_dc": 1500.0,
            "rho_air_kg_m3": 1.2,
            "u_max_m_s": 4.5
          },
          "ref_j": 0.0134596,
          "ref_f": 0.0496687
        },
        {
          "point_id": "WANG2000-R4-RE3000",
          "inputs": {
            "tube_od_mm": 9.52,
            "tube_pitch_mm": 25.4,
            "row_pitch_mm": 22.0,
            "fin_od_mm": 24.0,
            "fin_pitch_mm": 2.0,
            "fin_thickness_mm": 0.12,
            "rows": 4,
            "re_dc": 3000.0,
            "rho_air_kg_m3": 1.2,
            "u_max_m_s": 9.0
          },
          "ref_j": 0.0096474,
          "ref_f": 0.0361474
        }
      ]
    },
    "BM-07": {
      "case_id": "BM-07",
      "name": "Multi-Row Plate-Fin Air-Side (Rich 1973/1975 & Gray & Webb 1986)",
      "source_type": "published_experiment",
      "reference": "Rich (1973) ASHRAE Trans. 79(2):137-145 & (1975); Gray & Webb (1986) Heat Transfer Eng.",
      "metric_name": "j4_factor",
      "max_allowed_err_pct": 15.0,
      "domain_bounds": {
        "re_d": [
          500.0,
          24700.0
        ],
        "pt_over_do": [
          1.97,
          2.55
        ]
      },
      "reference_points": [
        {
          "point_id": "GW86-R4-RE3000",
          "inputs": {
            "tube_od_mm": 16.0,
            "tube_pitch_mm": 38.0,
            "row_pitch_mm": 33.0,
            "fin_od_mm": 34.0,
            "fin_pitch_mm": 2.5,
            "fin_thickness_mm": 0.25,
            "rows": 4,
            "re_d": 3000.0
          },
          "ref_j4": 0.0088776,
          "ref_ff": 0.0245137,
          "ref_ft": 0.0408759
        }
      ],
      "rich_row_decay_check": {
        "re_dc": 1200.0,
        "rows_sequence": [
          1,
          2,
          4,
          6
        ]
      }
    },
    "BM-08": {
      "case_id": "BM-08",
      "name": "High-Finned Tube Air-Side (Briggs & Young 1963 / Robinson & Briggs 1966)",
      "source_type": "published_experiment",
      "reference": "Briggs & Young (1963) CEP Symp. Ser. 59 / Robinson & Briggs (1966) CEP Symp. Ser. 62",
      "metric_name": "air_htc_w_m2k",
      "max_allowed_err_pct": 15.0,
      "domain_bounds": {
        "re_d": [
          1100.0,
          18000.0
        ],
        "pt_over_do": [
          1.5,
          4.0
        ]
      },
      "reference_points": [
        {
          "point_id": "BY63-RB66-R4-18000",
          "inputs": {
            "finned_length_mm": 1500.0,
            "finned_height_mm": 1000.0,
            "rows": 4,
            "tube_pitch_mm": 58.0,
            "tube_od_mm": 25.0,
            "tube_wall_mm": 2.0,
            "tube_material": "304",
            "fin_od_mm": 51.0,
            "fin_pitch_mm": 3.5,
            "fin_thickness_mm": 0.4,
            "fin_material": "20#",
            "airflow_m3_h": 18000.0,
            "t_air_in_c": 20.0,
            "rh_air_in_pct": 50.0,
            "tube_fluid": "saturated_steam",
            "t_tube_in_c": 140.0,
            "air_correlation": "briggs_young"
          },
          "ref_air_htc_w_m2k": 61.87,
          "ref_air_dp_pa": 87.89
        }
      ]
    },
    "BM-09": {
      "case_id": "BM-09",
      "name": "Water/Steam IAPWS-IF97 Table 5 & Table 33 Official Verification",
      "source_type": "published_standard",
      "reference": "IAPWS-IF97 (Wagner & Kretzschmar 2008), Table 5 (Region 1) & Table 33 (Region 4)",
      "metric_name": "rho_kg_m3",
      "max_allowed_err_pct": 0.01,
      "domain_bounds": {
        "temp_c": [
          0.01,
          350.0
        ],
        "pressure_mpa": [
          0.000611657,
          100.0
        ]
      },
      "region1_table5": [
        {
          "point_id": "IF97-T5-300K-3MPA",
          "temp_k": 300.0,
          "temp_c": 26.85,
          "pressure_mpa": 3.0,
          "ref_v_m3_kg": 0.00100215168,
          "ref_rho_kg_m3": 997.85294,
          "ref_h_kj_kg": 115.331273,
          "ref_cp_kj_kg_k": 4.17301218
        },
        {
          "point_id": "IF97-T5-300K-80MPA",
          "temp_k": 300.0,
          "temp_c": 26.85,
          "pressure_mpa": 80.0,
          "ref_v_m3_kg": 0.000971180894,
          "ref_rho_kg_m3": 1029.674301,
          "ref_h_kj_kg": 184.142828,
          "ref_cp_kj_kg_k": 4.01008987
        },
        {
          "point_id": "IF97-T5-500K-3MPA",
          "temp_k": 500.0,
          "temp_c": 226.85,
          "pressure_mpa": 3.0,
          "ref_v_m3_kg": 0.001202418,
          "ref_rho_kg_m3": 831.657542,
          "ref_h_kj_kg": 975.542239,
          "ref_cp_kj_kg_k": 4.65580682
        }
      ],
      "region4_table33": [
        {
          "point_id": "IF97-T33-300K",
          "temp_k": 300.0,
          "temp_c": 26.85,
          "ref_psat_mpa": 0.00353658941
        },
        {
          "point_id": "IF97-T33-500K",
          "temp_k": 500.0,
          "temp_c": 226.85,
          "ref_psat_mpa": 2.63889776
        },
        {
          "point_id": "IF97-T33-600K",
          "temp_k": 600.0,
          "temp_c": 326.85,
          "ref_psat_mpa": 12.3443146
        }
      ],
      "boiling_1atm_c": 99.9743,
      "boiling_1atm_psat_mpa": 0.101325
    },
    "BM-10": {
      "case_id": "BM-10",
      "name": "ASHRAE Moist Air Psychrometric Tables (2021 Ch. 1)",
      "source_type": "published_standard",
      "reference": "ASHRAE Handbook - Fundamentals (2021), Ch. 1 + Hyland & Wexler (1983)",
      "metric_name": "enthalpy_kj_kg_da",
      "max_allowed_err_pct": 0.5,
      "domain_bounds": {
        "temp_c": [
          -50.0,
          120.0
        ],
        "rh_pct": [
          0.0,
          100.0
        ]
      },
      "reference_points": [
        {
          "point_id": "ASHRAE-20C-55RH",
          "temp_c": 20.0,
          "rh_pct": 55.0,
          "pressure_kpa": 101.325,
          "ref_w_kg_kg": 0.008032,
          "ref_h_kj_kg_da": 40.4968,
          "ref_tdp_c": 10.697
        },
        {
          "point_id": "ASHRAE-30C-60RH",
          "temp_c": 30.0,
          "rh_pct": 60.0,
          "pressure_kpa": 101.325,
          "ref_w_kg_kg": 0.016116,
          "ref_h_kj_kg_da": 71.3652,
          "ref_tdp_c": 21.391
        },
        {
          "point_id": "ASHRAE-35C-80RH",
          "temp_c": 35.0,
          "rh_pct": 80.0,
          "pressure_kpa": 101.325,
          "ref_w_kg_kg": 0.029065,
          "ref_h_kj_kg_da": 109.7415,
          "ref_tdp_c": 31.027
        },
        {
          "point_id": "ASHRAE-0C-50RH",
          "temp_c": 0.0,
          "rh_pct": 50.0,
          "pressure_kpa": 101.325,
          "ref_w_kg_kg": 0.001889,
          "ref_h_kj_kg_da": 4.7234,
          "ref_tdp_c": -8.164
        }
      ]
    },
    "BM-11": {
      "case_id": "BM-11",
      "name": "Boiler Flue-Gas Acid Dew Point (Verhoff-Banchero / Field Probe Band)",
      "source_type": "published_literature",
      "reference": "Verhoff & Banchero (1974), Chem. Eng. Prog. 70(8) + Okkes (1987) + ZareNezhad (2009) + Field Probe Band",
      "metric_name": "verhoff_banchero_c",
      "max_allowed_err_pct": 3.0,
      "domain_bounds": {
        "p_h2o_mmhg": [
          2.0,
          380.0
        ],
        "so3_ppmv": [
          0.5,
          500.0
        ]
      },
      "reference_points": [
        {
          "point_id": "VB-8H2O-5SO3",
          "h2o_vol_pct": 8.0,
          "so3_ppmv": 5.0,
          "gas_pressure_atm": 1.0,
          "hcl_ppmv": 0.0,
          "ref_vb_c": 128.24,
          "probe_band_c": [
            115.0,
            152.0
          ]
        },
        {
          "point_id": "VB-8H2O-10SO3",
          "h2o_vol_pct": 8.0,
          "so3_ppmv": 10.0,
          "gas_pressure_atm": 1.0,
          "hcl_ppmv": 0.0,
          "ref_vb_c": 135.09,
          "probe_band_c": [
            115.0,
            152.0
          ]
        },
        {
          "point_id": "VB-8H2O-25SO3",
          "h2o_vol_pct": 8.0,
          "so3_ppmv": 25.0,
          "gas_pressure_atm": 1.0,
          "hcl_ppmv": 0.0,
          "ref_vb_c": 144.52,
          "probe_band_c": [
            115.0,
            152.0
          ]
        },
        {
          "point_id": "VB-8H2O-50SO3",
          "h2o_vol_pct": 8.0,
          "so3_ppmv": 50.0,
          "gas_pressure_atm": 1.0,
          "hcl_ppmv": 0.0,
          "ref_vb_c": 151.95,
          "probe_band_c": [
            115.0,
            155.0
          ]
        },
        {
          "point_id": "VB-10H2O-15SO3-10HCL",
          "h2o_vol_pct": 10.0,
          "so3_ppmv": 15.0,
          "gas_pressure_atm": 1.0,
          "hcl_ppmv": 10.0,
          "ref_vb_c": 141.39,
          "probe_band_c": [
            115.0,
            160.0
          ]
        }
      ]
    },
    "BM-12": {
      "case_id": "BM-12",
      "name": "TEMA / Connors / Pettigrew & Taylor Flow-Induced Vibration",
      "source_type": "published_standard",
      "reference": "TEMA 10th Ed. Sec. 6 / RGP-RCB-4.53 + Connors (1970) + Pettigrew & Taylor (1991, 1994)",
      "metric_name": "natural_frequency_hz",
      "max_allowed_err_pct": 5.0,
      "domain_bounds": {
        "pt_over_do": [
          1.2,
          2.5
        ],
        "stability_ratio_rfe": [
          0.0,
          0.85
        ]
      },
      "reference_points": [
        {
          "point_id": "TEMA-FIV-304-1100MM",
          "inputs": {
            "tube_od_mm": 19.05,
            "tube_wall_mm": 1.65,
            "tube_pitch_mm": 25.4,
            "unsupported_span_mm": 1100.0,
            "crossflow_velocity_m_s": 1.2,
            "shell_fluid_rho_kg_m3": 990.0,
            "tube_fluid_rho_kg_m3": 990.0,
            "tube_material": "304",
            "support_condition": "fixed_pinned",
            "baffle_thickness_mm": 10.0,
            "n_spans": 4
          },
          "ref_natural_frequency_hz": 45.75,
          "ref_added_mass_coeff_cm": 1.4109,
          "ref_critical_velocity_connors_m_s": 0.829,
          "ref_critical_velocity_pettigrew_m_s": 1.036
        }
      ]
    },
    "BM-13": {
      "case_id": "BM-13",
      "name": "ASME VIII-1 UG-27 / GB/T 150.3 Thin-Wall Pressure Precheck",
      "source_type": "published_textbook",
      "reference": "ASME BPVC Sec. VIII Div.1 UG-27, UG-32 / GB/T 150.3 Worked Examples",
      "metric_name": "t_shell_req_mm",
      "max_allowed_err_pct": 0.5,
      "domain_bounds": {
        "t_shell_over_ri": [
          0.0,
          0.5
        ]
      },
      "reference_points": [
        {
          "point_id": "ASME-UG27-ID1000-1.5MPA",
          "inputs": {
            "standard": "ASME_VIII_DIV1",
            "material": "304",
            "design_pressure_mpa": 1.5,
            "design_temp_c": 20.0,
            "shell_id_mm": 1000.0,
            "shell_thickness_mm": 10.0,
            "weld_joint_efficiency": 1.0,
            "corrosion_allowance_mm": 3.0
          },
          "ref_t_shell_req_mm": 8.511,
          "ref_mawp_shell_mpa": 1.902,
          "expect_statutory_alert": true
        },
        {
          "point_id": "ASME-UG27-ID600-1.6MPA",
          "inputs": {
            "standard": "ASME_VIII_DIV1",
            "material": "304",
            "design_pressure_mpa": 1.6,
            "design_temp_c": 150.0,
            "shell_id_mm": 600.0,
            "shell_thickness_mm": 8.0,
            "weld_joint_efficiency": 0.85,
            "corrosion_allowance_mm": 1.0
          },
          "ref_t_shell_req_mm": 5.416,
          "ref_mawp_shell_mpa": 2.5232,
          "expect_statutory_alert": true
        }
      ]
    },
    "BM-14": {
      "case_id": "BM-14",
      "name": "ASHRAE MEG Glycol & Coupled First/Second Law Conservation Audit",
      "source_type": "published_standard",
      "reference": "ASHRAE (2021) Ch. 31 / Melinder (2010) + First & Second Law Conservation",
      "metric_name": "first_law_rel_err_pct",
      "max_allowed_err_pct": 0.5,
      "domain_bounds": {
        "glycol_wt_pct": [
          0.0,
          60.0
        ],
        "first_law_rel_err_pct": [
          0.0,
          0.5
        ]
      },
      "meg40_10c_ref_freezing_c": -23.81,
      "meg40_freezing_band_c": [
        -26.0,
        -22.0
      ],
      "dry_coil_inputs": {
        "finned_length_mm": 1200.0,
        "finned_height_mm": 800.0,
        "rows": 4,
        "tube_pitch_mm": 50.0,
        "tube_od_mm": 21.3,
        "tube_wall_mm": 2.0,
        "tube_material": "304",
        "fin_od_mm": 43.0,
        "fin_pitch_mm": 3.2,
        "fin_thickness_mm": 0.35,
        "fin_material": "Copper",
        "airflow_m3_h": 15000.0,
        "t_air_in_c": 10.0,
        "rh_air_in_pct": 50.0,
        "tube_fluid": "hot_water",
        "t_tube_in_c": 70.0,
        "liquid_flow_m3_h": 12.0,
        "glycol_wt_pct": 40.0,
        "air_correlation": "wang_2000"
      },
      "wet_coil_inputs": {
        "finned_length_mm": 1200.0,
        "finned_height_mm": 800.0,
        "rows": 6,
        "tube_pitch_mm": 50.0,
        "tube_od_mm": 21.3,
        "tube_wall_mm": 2.0,
        "tube_material": "Copper",
        "fin_od_mm": 43.0,
        "fin_pitch_mm": 3.2,
        "fin_thickness_mm": 0.35,
        "fin_material": "Copper",
        "airflow_m3_h": 12000.0,
        "t_air_in_c": 32.0,
        "rh_air_in_pct": 70.0,
        "tube_fluid": "chilled_water",
        "t_tube_in_c": 7.0,
        "liquid_flow_m3_h": 14.0,
        "air_correlation": "wang_2000"
      }
    },
    "BM-15": {
      "case_id": "BM-15",
      "name": "Five-Standard Official Flange Geometry & Disc Mass Verification",
      "source_type": "published_standard",
      "reference": "ASME B16.5 / EN 1092-1 / HG/T 20592-2009 / JIS B2220 / GOST 33259-2015 Official Tables",
      "metric_name": "flange_geometry_max_err_pct",
      "max_allowed_err_pct": 8.0,
      "domain_bounds": {
        "dn_mm": [
          15,
          600
        ],
        "geometry_err_pct": [
          0.0,
          1.0
        ],
        "mass_err_pct": [
          0.0,
          8.0
        ]
      },
      "reference_points": [
        {
          "point_id": "ASME-B16.5-NPS2-150",
          "dn_mm": 50,
          "standard": "ANSI/ASME B16.5",
          "pressure_class": "Class 150",
          "ref_od_mm": 152.4,
          "ref_pcd_mm": 120.7,
          "ref_bolt_count": 4,
          "ref_bolt_hole_mm": 19.1,
          "ref_thickness_mm": 19.1,
          "pipe_od_mm": 60.3,
          "ref_slipon_mass_kg": 2.27,
          "ref_wn_mass_kg": 2.7
        },
        {
          "point_id": "ASME-B16.5-NPS4-150",
          "dn_mm": 100,
          "standard": "ANSI/ASME B16.5",
          "pressure_class": "Class 150",
          "ref_od_mm": 228.6,
          "ref_pcd_mm": 190.5,
          "ref_bolt_count": 8,
          "ref_bolt_hole_mm": 19.1,
          "ref_thickness_mm": 23.9,
          "pipe_od_mm": 114.3,
          "ref_slipon_mass_kg": 5.9,
          "ref_wn_mass_kg": 7.4
        },
        {
          "point_id": "ASME-B16.5-NPS6-150",
          "dn_mm": 150,
          "standard": "ANSI/ASME B16.5",
          "pressure_class": "Class 150",
          "ref_od_mm": 279.4,
          "ref_pcd_mm": 241.3,
          "ref_bolt_count": 8,
          "ref_bolt_hole_mm": 22.4,
          "ref_thickness_mm": 25.4,
          "pipe_od_mm": 168.3,
          "ref_slipon_mass_kg": 7.5,
          "ref_wn_mass_kg": 11.7
        },
        {
          "point_id": "EN1092-DN100-PN16",
          "dn_mm": 100,
          "standard": "EN 1092-1",
          "pressure_class": "PN16",
          "ref_od_mm": 220.0,
          "ref_pcd_mm": 180.0,
          "ref_bolt_count": 8,
          "ref_bolt_hole_mm": 18.0,
          "ref_thickness_mm": 20.0,
          "pipe_od_mm": 114.3,
          "ref_slipon_mass_kg": 4.41
        },
        {
          "point_id": "HGT20592-DN100-PN16",
          "dn_mm": 100,
          "standard": "HG/T 20592-2009",
          "pressure_class": "PN16",
          "ref_od_mm": 220.0,
          "ref_pcd_mm": 180.0,
          "ref_bolt_count": 8,
          "ref_bolt_hole_mm": 18.0,
          "ref_thickness_mm": 20.0,
          "pipe_od_mm": 114.3,
          "ref_slipon_mass_kg": 4.41
        },
        {
          "point_id": "JIS-B2220-DN100-10K",
          "dn_mm": 100,
          "standard": "JIS B2220",
          "pressure_class": "10K",
          "ref_od_mm": 210.0,
          "ref_pcd_mm": 175.0,
          "ref_bolt_count": 8,
          "ref_bolt_hole_mm": 19.0,
          "ref_thickness_mm": 18.0,
          "pipe_od_mm": 114.3,
          "ref_slipon_mass_kg": 3.46
        },
        {
          "point_id": "GOST-33259-DN100-PN16",
          "dn_mm": 100,
          "standard": "GOST 33259-2015",
          "pressure_class": "PN16 (Row 1)",
          "ref_od_mm": 215.0,
          "ref_pcd_mm": 180.0,
          "ref_bolt_count": 8,
          "ref_bolt_hole_mm": 18.0,
          "ref_thickness_mm": 20.0,
          "pipe_od_mm": 108.0,
          "ref_slipon_mass_kg": 4.35
        }
      ]
    },
    "BM-16": {
      "case_id": "BM-16",
      "name": "Sanitized Workshop Specimens & 12 Non-OEM Field Survey Dimensions",
      "source_type": "workshop_specimen",
      "reference": "Sanitized Production GA Drawings (SPECIMEN-AEL800, SPECIMEN-COIL-100M2, SPECIMEN-COIL-50M2) & 12 Non-OEM Field Survey Coils",
      "metric_name": "specimen_area_max_err_pct",
      "max_allowed_err_pct": 1.5,
      "domain_bounds": {
        "area_err_pct": [
          0.0,
          1.5
        ],
        "dry_mass_err_pct": [
          0.0,
          3.0
        ]
      },
      "ael_specimen": {
        "specimen_id": "SPECIMEN-AEL800",
        "shell_id_mm": 800.0,
        "tube_od_mm": 25.0,
        "tube_wall_mm": 2.0,
        "tube_pitch_mm": 32.0,
        "tube_count": 352,
        "tierod_count": 8,
        "total_cnc_holes": 360,
        "tube_nom_len_mm": 4000.0,
        "shell_net_len_mm": 3920.0,
        "baffle_spacing_mm": 280.0,
        "n_baffles": 11,
        "baffle_cut_pct": 22.0,
        "ref_area_eff_m2": 108.37,
        "ref_area_nom_m2": 110.58,
        "ref_dry_mass_kg": 3047.5
      },
      "coil_specimens": [
        {
          "specimen_id": "SPECIMEN-COIL-100M2",
          "finned_length_mm": 600.0,
          "finned_height_mm": 495.0,
          "rows": 12,
          "tube_pitch_mm": 38.0,
          "tube_od_mm": 16.0,
          "tube_wall_mm": 1.0,
          "tube_material": "304",
          "fin_od_mm": 43.0,
          "fin_pitch_mm": 2.5,
          "fin_thickness_mm": 0.25,
          "fin_material": "304",
          "ref_area_m2": 100.0,
          "ref_tubes_per_row": 13,
          "ref_total_tubes": 156,
          "water_flange_dn": 50
        },
        {
          "specimen_id": "SPECIMEN-COIL-50M2",
          "finned_length_mm": 800.0,
          "finned_height_mm": 495.0,
          "rows": 4,
          "tube_pitch_mm": 38.0,
          "tube_od_mm": 16.0,
          "tube_wall_mm": 1.0,
          "tube_material": "304",
          "fin_od_mm": 43.0,
          "fin_pitch_mm": 2.2,
          "fin_thickness_mm": 0.25,
          "fin_material": "304",
          "ref_area_m2": 50.0,
          "ref_tubes_per_row": 13,
          "ref_total_tubes": 52,
          "water_flange_dn": 40
        }
      ],
      "survey_coils": [
        {
          "survey_id": "SURVEY-COIL-01",
          "series": "SAC",
          "finned_length_mm": 1524.0,
          "finned_height_mm": 914.0,
          "casing_depth_mm": 203.0,
          "rows": 4,
          "fpi": 10.0,
          "tube_od_mm": 16.0,
          "tube_wall_mm": 1.0,
          "tube_pitch_mm": 38.0,
          "fin_od_mm": 34.0,
          "tube_material": "Copper",
          "fin_material": "Copper",
          "fin_bond_method": "plate_collar",
          "handing": "RH",
          "flange_standard": "ANSI/ASME B16.5",
          "pressure_class": "Class 150",
          "dn_mm": 50
        },
        {
          "survey_id": "SURVEY-COIL-02",
          "series": "SAC",
          "finned_length_mm": 1800.0,
          "finned_height_mm": 1200.0,
          "casing_depth_mm": 260.0,
          "rows": 6,
          "fpi": 8.0,
          "tube_od_mm": 16.0,
          "tube_wall_mm": 1.0,
          "tube_pitch_mm": 38.0,
          "fin_od_mm": 34.0,
          "tube_material": "316L",
          "fin_material": "316L",
          "fin_bond_method": "plate_collar",
          "handing": "LH",
          "flange_standard": "JIS B2220",
          "pressure_class": "10K",
          "dn_mm": 80
        },
        {
          "survey_id": "SURVEY-COIL-03",
          "series": "SAC",
          "finned_length_mm": 1200.0,
          "finned_height_mm": 800.0,
          "casing_depth_mm": 180.0,
          "rows": 4,
          "fpi": 12.0,
          "tube_od_mm": 16.0,
          "tube_wall_mm": 1.0,
          "tube_pitch_mm": 38.0,
          "fin_od_mm": 34.0,
          "tube_material": "Copper",
          "fin_material": "Copper",
          "fin_bond_method": "brazed",
          "handing": "RH",
          "flange_standard": "HG/T 20592-2009",
          "pressure_class": "PN16",
          "dn_mm": 50
        },
        {
          "survey_id": "SURVEY-COIL-04",
          "series": "SRH",
          "finned_length_mm": 1219.0,
          "finned_height_mm": 914.0,
          "casing_depth_mm": 200.0,
          "rows": 3,
          "fpi": 6.0,
          "tube_od_mm": 21.3,
          "tube_wall_mm": 2.0,
          "tube_pitch_mm": 50.0,
          "fin_od_mm": 43.0,
          "tube_material": "304",
          "fin_material": "304",
          "fin_bond_method": "g_embedded",
          "handing": "OE_LR",
          "flange_standard": "ANSI/ASME B16.5",
          "pressure_class": "Class 150",
          "dn_mm": 50
        },
        {
          "survey_id": "SURVEY-COIL-05",
          "series": "SRH",
          "finned_length_mm": 1600.0,
          "finned_height_mm": 1000.0,
          "casing_depth_mm": 240.0,
          "rows": 4,
          "fpi": 7.0,
          "tube_od_mm": 21.3,
          "tube_wall_mm": 2.0,
          "tube_pitch_mm": 50.0,
          "fin_od_mm": 43.0,
          "tube_material": "20#",
          "fin_material": "20#",
          "fin_bond_method": "tension_wound",
          "handing": "RH",
          "flange_standard": "EN 1092-1",
          "pressure_class": "PN16",
          "dn_mm": 80
        },
        {
          "survey_id": "SURVEY-COIL-06",
          "series": "SRH",
          "finned_length_mm": 1500.0,
          "finned_height_mm": 1000.0,
          "casing_depth_mm": 220.0,
          "rows": 4,
          "fpi": 8.0,
          "tube_od_mm": 21.3,
          "tube_wall_mm": 2.0,
          "tube_pitch_mm": 50.0,
          "fin_od_mm": 43.0,
          "tube_material": "304",
          "fin_material": "304",
          "fin_bond_method": "integral_rolled",
          "handing": "OE_RL",
          "flange_standard": "GOST 33259-2015",
          "pressure_class": "PN16",
          "dn_mm": 65
        },
        {
          "survey_id": "SURVEY-COIL-07",
          "series": "SRH",
          "finned_length_mm": 2000.0,
          "finned_height_mm": 1400.0,
          "casing_depth_mm": 320.0,
          "rows": 6,
          "fpi": 5.0,
          "tube_od_mm": 21.3,
          "tube_wall_mm": 2.0,
          "tube_pitch_mm": 50.0,
          "fin_od_mm": 43.0,
          "tube_material": "20#",
          "fin_material": "20#",
          "fin_bond_method": "hf_welded",
          "handing": "LH",
          "flange_standard": "HG/T 20592-2009",
          "pressure_class": "PN16",
          "dn_mm": 100
        },
        {
          "survey_id": "SURVEY-COIL-08",
          "series": "ACC",
          "finned_length_mm": 2400.0,
          "finned_height_mm": 1200.0,
          "casing_depth_mm": 250.0,
          "rows": 4,
          "fpi": 9.0,
          "tube_od_mm": 21.3,
          "tube_wall_mm": 2.0,
          "tube_pitch_mm": 50.0,
          "fin_od_mm": 43.0,
          "tube_material": "316L",
          "fin_material": "316L",
          "fin_bond_method": "integral_rolled",
          "handing": "RH",
          "flange_standard": "EN 1092-1",
          "pressure_class": "PN16",
          "dn_mm": 100
        },
        {
          "survey_id": "SURVEY-COIL-09",
          "series": "ACC",
          "finned_length_mm": 2438.0,
          "finned_height_mm": 1524.0,
          "casing_depth_mm": 305.0,
          "rows": 6,
          "fpi": 10.0,
          "tube_od_mm": 21.3,
          "tube_wall_mm": 2.0,
          "tube_pitch_mm": 50.0,
          "fin_od_mm": 43.0,
          "tube_material": "20#",
          "fin_material": "20#",
          "fin_bond_method": "g_embedded",
          "handing": "OE_LR",
          "flange_standard": "ANSI/ASME B16.5",
          "pressure_class": "Class 150",
          "dn_mm": 100
        },
        {
          "survey_id": "SURVEY-COIL-10",
          "series": "ACC",
          "finned_length_mm": 1000.0,
          "finned_height_mm": 700.0,
          "casing_depth_mm": 160.0,
          "rows": 4,
          "fpi": 10.0,
          "tube_od_mm": 16.0,
          "tube_wall_mm": 1.0,
          "tube_pitch_mm": 38.0,
          "fin_od_mm": 34.0,
          "tube_material": "304",
          "fin_material": "304",
          "fin_bond_method": "brazed",
          "handing": "LH",
          "flange_standard": "JIS B2220",
          "pressure_class": "10K",
          "dn_mm": 50
        },
        {
          "survey_id": "SURVEY-COIL-11",
          "series": "FGC",
          "finned_length_mm": 1800.0,
          "finned_height_mm": 1200.0,
          "casing_depth_mm": 350.0,
          "rows": 6,
          "fpi": 5.0,
          "tube_od_mm": 25.0,
          "tube_wall_mm": 2.5,
          "tube_pitch_mm": 58.0,
          "fin_od_mm": 51.0,
          "tube_material": "09CrCuSb",
          "fin_material": "09CrCuSb",
          "fin_bond_method": "hf_welded",
          "handing": "OE_LR",
          "flange_standard": "GOST 33259-2015",
          "pressure_class": "PN16",
          "dn_mm": 100
        },
        {
          "survey_id": "SURVEY-COIL-12",
          "series": "FGC",
          "finned_length_mm": 2200.0,
          "finned_height_mm": 1500.0,
          "casing_depth_mm": 420.0,
          "rows": 8,
          "fpi": 4.0,
          "tube_od_mm": 25.0,
          "tube_wall_mm": 2.5,
          "tube_pitch_mm": 58.0,
          "fin_od_mm": 51.0,
          "tube_material": "09CrCuSb",
          "fin_material": "09CrCuSb",
          "fin_bond_method": "hf_welded",
          "handing": "OE_RL",
          "flange_standard": "GOST 33259-2015",
          "pressure_class": "PN25",
          "dn_mm": 125
        }
      ]
    },
    "BM-17": {
      "case_id": "BM-17",
      "name": "ThermalEquip-Bench Deterministic Industrial Verification Suite",
      "source_type": "deterministic_bench",
      "reference": "ThermalEquip-Bench v1.0 (500-item deterministic benchmark: flange, thermal, regulatory, material)",
      "metric_name": "pass_rate_pct",
      "max_allowed_err_pct": 0.0,
      "domain_bounds": {
        "pass_rate_pct": [
          100.0,
          100.0
        ]
      },
      "subset_items": [
        {
          "id": "TEB-0001",
          "category": "flange_compatibility",
          "subcategory": "bolt_circle_interchangeability",
          "params": {
            "dn_mm": 100,
            "std_a": "HG/T 20592-2009",
            "cls_a": "PN16",
            "std_b": "EN 1092-1",
            "cls_b": "PN16"
          },
          "ground_truth": "YES",
          "tolerance": 0.0
        },
        {
          "id": "TEB-0006",
          "category": "flange_compatibility",
          "subcategory": "od_delta_mm",
          "params": {
            "dn_mm": 100,
            "std_a": "HG/T 20592-2009",
            "cls_a": "PN16",
            "std_b": "GOST 33259-2015",
            "cls_b": "PN16"
          },
          "ground_truth": 5.0,
          "tolerance": 0.1
        },
        {
          "id": "TEB-0010",
          "category": "flange_compatibility",
          "subcategory": "bolt_circle_interchangeability",
          "params": {
            "dn_mm": 100,
            "std_a": "HG/T 20592-2009",
            "cls_a": "PN16",
            "std_b": "ANSI/ASME B16.5",
            "cls_b": "Class 150"
          },
          "ground_truth": "NO",
          "tolerance": 0.0
        },
        {
          "id": "TEB-0011",
          "category": "flange_compatibility",
          "subcategory": "pcd_delta_mm",
          "params": {
            "dn_mm": 100,
            "std_a": "HG/T 20592-2009",
            "cls_a": "PN16",
            "std_b": "ANSI/ASME B16.5",
            "cls_b": "Class 150"
          },
          "ground_truth": 10.5,
          "tolerance": 0.1
        },
        {
          "id": "TEB-0017",
          "category": "flange_compatibility",
          "subcategory": "pcd_delta_mm",
          "params": {
            "dn_mm": 100,
            "std_a": "HG/T 20592-2009",
            "cls_a": "PN16",
            "std_b": "JIS B2220",
            "cls_b": "10K"
          },
          "ground_truth": 5.0,
          "tolerance": 0.1
        },
        {
          "id": "TEB-0085",
          "category": "flange_compatibility",
          "subcategory": "dimension_lookup_pcd",
          "params": {
            "dn_mm": 100,
            "std": "HG/T 20592-2009",
            "cls": "PN16"
          },
          "ground_truth": 180.0,
          "tolerance": 0.1
        },
        {
          "id": "TEB-0086",
          "category": "flange_compatibility",
          "subcategory": "dimension_lookup_od",
          "params": {
            "dn_mm": 100,
            "std": "HG/T 20592-2009",
            "cls": "PN16"
          },
          "ground_truth": 220.0,
          "tolerance": 0.1
        },
        {
          "id": "TEB-0087",
          "category": "flange_compatibility",
          "subcategory": "dimension_lookup_hole",
          "params": {
            "dn_mm": 100,
            "std": "HG/T 20592-2009",
            "cls": "PN16"
          },
          "ground_truth": 18.0,
          "tolerance": 0.1
        },
        {
          "id": "TEB-0088",
          "category": "flange_compatibility",
          "subcategory": "dimension_lookup_bolts",
          "params": {
            "dn_mm": 100,
            "std": "HG/T 20592-2009",
            "cls": "PN16"
          },
          "ground_truth": 8,
          "tolerance": 0.0
        },
        {
          "id": "TEB-0124",
          "category": "flange_compatibility",
          "subcategory": "bolt_hole_delta_mm",
          "params": {
            "dn_mm": 100,
            "std_a": "HG/T 20592-2009",
            "cls_a": "PN16",
            "std_b": "ANSI/ASME B16.5",
            "cls_b": "Class 150"
          },
          "ground_truth": 1.1,
          "tolerance": 0.1
        },
        {
          "id": "TEB-0151",
          "category": "thermal_calculation",
          "subcategory": "sensible_heat_duty_kw",
          "params": {
            "m_kg_s": 0.5,
            "cp_kj_kg_k": 1.08,
            "t_in": 40.0,
            "t_out": 55.0
          },
          "ground_truth": 8.1,
          "tolerance": 0.15
        },
        {
          "id": "TEB-0201",
          "category": "thermal_calculation",
          "subcategory": "counterflow_lmtd",
          "params": {
            "t_hot_in": 140.0,
            "t_hot_out": 75.0,
            "t_cold_in": 20.0,
            "t_cold_out": 50.0
          },
          "ground_truth": 71.07,
          "tolerance": 0.15
        },
        {
          "id": "TEB-0251",
          "category": "thermal_calculation",
          "subcategory": "required_area_m2",
          "params": {
            "q_kw": 80.0,
            "u_w_m2k": 28.0,
            "lmtd_k": 30.0
          },
          "ground_truth": 95.24,
          "tolerance": 0.25
        },
        {
          "id": "TEB-0281",
          "category": "thermal_calculation",
          "subcategory": "second_law_feasibility",
          "params": {
            "t_hot_in": 115.0,
            "t_hot_out": 31.0,
            "t_cold_in": 35.0,
            "t_cold_out": 101.0
          },
          "ground_truth": "IMPOSSIBLE",
          "tolerance": 0.0
        },
        {
          "id": "TEB-0284",
          "category": "thermal_calculation",
          "subcategory": "second_law_feasibility",
          "params": {
            "t_hot_in": 170.0,
            "t_hot_out": 52.0,
            "t_cold_in": 34.0,
            "t_cold_out": 144.0
          },
          "ground_truth": "FEASIBLE",
          "tolerance": 0.0
        },
        {
          "id": "TEB-0301",
          "category": "regulatory_boundaries",
          "subcategory": "china_tsg21_tsg11",
          "params": {
            "equipment_type": "atmospheric_air_preheater",
            "design_pressure_mpa": 0.04,
            "market": "CN"
          },
          "ground_truth": "NON_STATUTORY_EXEMPT",
          "tolerance": 0.0
        },
        {
          "id": "TEB-0351",
          "category": "regulatory_boundaries",
          "subcategory": "eu_ped_boundary",
          "params": {
            "equipment_type": "finned_air_heater",
            "design_pressure_mpa": 0.02,
            "dn_mm": 15,
            "market": "EU"
          },
          "ground_truth": "OUT_OF_PED_SCOPE",
          "tolerance": 0.0
        },
        {
          "id": "TEB-0386",
          "category": "regulatory_boundaries",
          "subcategory": "eu_ped_sep_ce_prohibition",
          "params": {
            "equipment_type": "finned_air_heater",
            "design_pressure_mpa": 0.12,
            "dn_mm": 15,
            "market": "EU"
          },
          "ground_truth": "NO",
          "tolerance": 0.0
        },
        {
          "id": "TEB-0401",
          "category": "material_and_process",
          "subcategory": "material_selection_whitelist",
          "params": {
            "h2o_vol_pct": 8.0,
            "so3_ppm_vol": 20.0,
            "coldest_wall_temp_c": 125.0
          },
          "ground_truth": "09CrCuSb_ND_STEEL",
          "tolerance": 0.0
        },
        {
          "id": "TEB-0451",
          "category": "material_and_process",
          "subcategory": "fin_bonding_temp_limit",
          "params": {
            "fin_process": "tension_wound",
            "temp_c": 120.0
          },
          "ground_truth": "SUITABLE",
          "tolerance": 0.0
        }
      ]
    }
  }
};
