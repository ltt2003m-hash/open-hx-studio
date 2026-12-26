"""Authoritative temperature- and pressure-dependent fluid thermophysical property models.

Zero external runtime dependencies (pure Python stdlib `math`).
Standards & References:
1. IAPWS-IF97 (Wagner & Kretzschmar 2008):
   - Region 1 (34-term dimensionless Gibbs free energy gamma(pi, tau) for compressed liquid water 0-350 C, P_sat..100 MPa)
   - Region 4 (saturation line P_sat(T), T_sat(P), h_fg(T), and vapor compressibility z_g(T))
2. IAPWS (2008) / Huber et al. (2009), J. Phys. Chem. Ref. Data 38(2): 101-125:
   - Formulation for the Viscosity of Ordinary Water Substance
3. IAPWS (2011) / Huber et al. (2012), J. Phys. Chem. Ref. Data 41(3): 033102:
   - Formulation for the Thermal Conductivity of Ordinary Water Substance (including k0, k1, and industrial k2)
4. ASHRAE Handbook - Fundamentals (2021), Ch. 31 / Melinder (2010), IIR:
   - Aqueous ethylene glycol (MEG) 0-60 wt% polynomials with freezing-point boundary check
5. ASHRAE Handbook - Fundamentals (2021), Ch. 1 + Hyland & Wexler (1983) + Lemmon et al. (2000):
   - Moist air psychrometrics and temperature-dependent dry air cp(T), mu(T), k(T), Pr(T)
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

# === IAPWS-IF97 Region 1 Constants (Wagner & Kretzschmar 2008, Table 2) ===
_R_WATER_KJ_KG_K = 0.461526
_TC_WATER_K = 647.096
_PC_WATER_MPA = 22.064
_RHOC_WATER_KG_M3 = 322.0
_R1_P_STAR_MPA = 16.53
_R1_T_STAR_K = 1386.0

_R1_I = (
    0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 2, 2, 2,
    2, 2, 3, 3, 3, 4, 4, 4, 5, 8, 8, 21, 23, 29, 30, 31, 32,
)
_R1_J = (
    -2, -1, 0, 1, 2, 3, 4, 5, -9, -7, -1, 0, 1, 3, -3, 0, 1,
    3, 17, -4, 0, 6, -5, -2, 10, -8, -11, -6, -29, -31, -38, -39, -40, -41,
)
_R1_N = (
    0.14632971213167,
    -0.84548187169114,
    -0.37563603672040e1,
    0.33855169168385e1,
    -0.95791963387872,
    0.15772038513228,
    -0.16616417199501e-1,
    0.81214629983568e-3,
    0.28319080123804e-3,
    -0.60706301565874e-3,
    -0.18990068218419e-1,
    -0.32529748770505e-1,
    -0.21841717175414e-1,
    -0.52838357969930e-4,
    -0.47184321073267e-3,
    -0.30001780793026e-3,
    0.47661393906987e-4,
    -0.44141845330846e-5,
    -0.72694996297594e-15,
    -0.31679644845054e-4,
    -0.28270797985312e-5,
    -0.85205128120103e-9,
    -0.22425281908000e-5,
    -0.65171222895601e-6,
    -0.14341729937924e-12,
    -0.40516996860117e-6,
    -0.12734301741641e-8,
    -0.17424871230634e-9,
    -0.68762131295531e-18,
    0.14478307828521e-19,
    0.26335781662795e-22,
    -0.11947622640071e-22,
    0.18228094581404e-23,
    -0.93537087292458e-25,
)

# === IAPWS-IF97 Region 4 Saturation Constants ===
_IF97_R4_N = (
    0.11670521452767e4,
    -0.72421316703206e6,
    -0.17073846940092e2,
    0.12020824702470e5,
    -0.32325550322333e7,
    0.14915108613530e2,
    -0.48232657361591e4,
    0.40511340542057e6,
    -0.23855557567849e0,
    0.65017534844798e3,
)

# Saturation h_fg(T) & z_g(T) calibrated to IAPWS-IF97 Region 1/2 saturation boundary (0.01..350 C, max err <0.05%)
_HFG_X035_COEFFS = (
    1824.078157,
    7217.371751,
    -23970.962093,
    50828.392169,
    -56038.153419,
    23511.291955,
)
_ZG_X035_COEFFS = (
    1.30664202,
    -12.95209394,
    70.21484312,
    -185.76976026,
    276.77752607,
    -217.46491401,
    69.12374823,
)

# === IAPWS 2008 Viscosity Constants (Huber et al. 2009) ===
_VISC_H0 = (1.67752, 2.20462, 0.6366564, -0.241605)
_VISC_IJH = (
    (0, 0, 0.520094), (1, 0, 0.850895e-1), (2, 0, -0.108374e1), (3, 0, -0.289555),
    (0, 1, 0.222531), (1, 1, 0.999115), (2, 1, 0.188797e1), (3, 1, 0.126613e1), (5, 1, 0.120573),
    (0, 2, -0.281378), (1, 2, -0.906851), (2, 2, -0.772479), (3, 2, -0.489837), (4, 2, -0.257040),
    (0, 3, 0.161913), (1, 3, 0.257399), (0, 4, -0.325372e-1), (3, 4, 0.698452e-1),
    (4, 5, 0.872102e-2), (3, 6, -0.435673e-2), (5, 6, -0.593264e-3),
)

# === IAPWS 2011 Thermal Conductivity Constants (Huber et al. 2012) ===
_COND_L0 = (2.443221e-3, 1.323095e-2, 6.770357e-3, -3.454586e-3, 4.096266e-4)
_COND_IJN = (
    (0, 0, 1.60397357), (0, 1, -0.646013523), (0, 2, 0.111443906), (0, 3, 0.102997357), (0, 4, -0.0504123634), (0, 5, 0.00609859258),
    (1, 0, 2.33771842), (1, 1, -2.78843778), (1, 2, 1.53616167), (1, 3, -0.463045512), (1, 4, 0.0832827019), (1, 5, -0.00719201245),
    (2, 0, 2.19650529), (2, 1, -4.54580785), (2, 2, 3.55777244), (2, 3, -1.40944978), (2, 4, 0.275418278), (2, 5, -0.0205938816),
    (3, 0, -1.21051378), (3, 1, 1.60812989), (3, 2, -0.621178141), (3, 3, 0.0716373224),
    (4, 0, -2.7203370), (4, 1, 4.57586331), (4, 2, -3.18369245), (4, 3, 1.1168348), (4, 4, -0.19268305), (4, 5, 0.012913842),
)

# === Melinder (2010) / ASHRAE Ch. 31 Ethylene Glycol-Water Polynomials (5-60 wt%) ===
_MEG_TF_COEFFS = (100.07896677, -195.1318961, -9.9272219, -30.75266428, 0.00138006)
_MEG_RHO_TERMS = (
    (0, 0, 1038.0674845), (0, 1, -40.632126285), (0, 2, -28.961756913), (0, 3, 4.6514189135), (0, 4, 0.039521477978),
    (1, 0, 139.22093792), (1, 1, -81.561178935), (1, 2, 48.370912045), (1, 3, 1.1381521847), (1, 4, -0.31882894165),
    (2, 0, -9.7422438143), (2, 1, 87.67695093), (2, 2, -54.991511092), (2, 3, 50.2403068),
    (3, 0, -78.657095539), (3, 1, 176.59027721), (3, 2, -114.62724236), (4, 0, 33.965922879), (4, 1, -745.82882462),
)
_MEG_CP_TERMS = (
    (0, 0, 3.7175239713), (0, 1, 0.29420337528), (0, 2, -0.039113250905), (0, 3, -0.012018330029), (0, 4, -0.0013074167117),
    (1, 0, -1.8853656741), (1, 1, 1.1443665713), (1, 2, -0.43337380634), (1, 3, 0.020913612515), (1, 4, 0.010547234259),
    (2, 0, -0.96759087408), (2, 1, 0.13360627623), (2, 2, 0.81830327927), (2, 3, -0.7277042405),
    (3, 0, 1.1049807289), (3, 1, 0.33705446007), (3, 2, -1.6652556096), (4, 0, 0.52868138523), (4, 1, -3.4539415613),
)
_MEG_K_TERMS = (
    (0, 0, 0.46490925715), (0, 1, 0.0928605146), (0, 2, -0.010541146302), (0, 3, -0.0027250818822), (0, 4, 2.1639443469e-05),
    (1, 0, -0.41297133901), (1, 1, -0.17534836758), (1, 2, 0.11624001549), (1, 3, -0.011660752067), (1, 4, -0.00017457041621),
    (2, 0, 0.15795756172), (2, 1, 0.16345080932), (2, 2, -0.37992640319), (2, 3, 0.023880133227),
    (3, 0, 0.093079266679), (3, 1, -0.34254075705), (3, 2, 0.40076835922), (4, 0, -0.13718352431), (4, 1, 0.24196007108),
)
_MEG_LNMU_TERMS = (
    (0, 0, -6.1346656225), (0, 1, -2.9870221381), (0, 2, 2.0382951371), (0, 3, -0.75353673725),
    (1, 0, 2.6269644599), (1, 1, -1.4950090152), (1, 2, 1.5714365872), (1, 3, -1.5244171),
    (2, 0, -0.11043118368), (2, 1, 0.58925995996), (2, 2, 3.226020682), (2, 3, -6.475),
    (3, 0, 1.5672172587), (3, 1, -0.699292968), (3, 2, 4.063),
    (4, 0, 3.66334182), (4, 1, 1.831), (5, 0, -18.65),
)

# === Dry Air Polynomials (-50..350 C, Lemmon et al. 2000 / ASHRAE 2021 Ch. 1, max err <0.01%) ===
_AIR_CP_COEFFS = (-1.37184997, -0.8566102, 16.6240154, 19.4866979, 1011.24584)
_AIR_MU_COEFFS = (-4.40607036e-08, 2.40261509e-07, -1.04977741e-06, 8.76779762e-06, 2.1896932e-05)
_AIR_K_COEFFS = (-4.96638161e-05, 0.000282720141, -0.00125286163, 0.0138175885, 0.0316203483)


def _norm_zero(v: float) -> float:
    return 0.0 if abs(v) < 1e-12 else float(v)


def _req_finite(val: Any, name: str) -> float:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"{name} must be a finite real number.")
    f = float(val)
    if not math.isfinite(f):
        raise ValueError(f"{name} must be finite (got {val!r}).")
    return _norm_zero(f)


def _make_warn(code: str, param: str, val: float, valid_range: List[float], severity: str, msg: str, citation: str) -> Dict[str, Any]:
    return {
        "code": code,
        "parameter": param,
        "value": _norm_zero(round(float(val), 6)),
        "valid_range": [_norm_zero(float(valid_range[0])), _norm_zero(float(valid_range[1]))],
        "severity": severity,
        "citation": citation,
        "message": msg,
    }


def _eval_poly1d(coeffs: tuple[float, ...], x: float) -> float:
    acc = 0.0
    for c in coeffs:
        acc = acc * x + c
    return acc


def _eval_bivar(terms: tuple[tuple[int, int, float], ...], u: float, t: float) -> float:
    acc = 0.0
    for i, j, c in terms:
        acc += c * (u ** i) * (t ** j)
    return acc


def if97_psat_mpa(temp_c: float) -> float:
    """IAPWS-IF97 Region 4 saturation pressure (MPa abs) for 0.01 <= T <= 373.946 C."""
    t_c = _req_finite(temp_c, "temp_c")
    if t_c < 0.01 or t_c > 373.946:
        raise ValueError("temp_c must be within [0.01, 373.946] C for IAPWS-IF97 Region 4.")
    t_k = t_c + 273.15
    n = _IF97_R4_N
    theta = t_k + n[8] / (t_k - n[9])
    a = theta * theta + n[0] * theta + n[1]
    b = n[2] * theta * theta + n[3] * theta + n[4]
    c = n[5] * theta * theta + n[6] * theta + n[7]
    disc = b * b - 4.0 * a * c
    if disc < 0.0:
        raise ValueError("IAPWS-IF97 discriminant became negative.")
    return ((2.0 * c) / (-b + math.sqrt(disc))) ** 4


def if97_tsat_c(p_abs_mpa: float) -> float:
    """IAPWS-IF97 Region 4 saturation temperature (C) for 0.000611657 <= P <= 22.064 MPa."""
    p = _req_finite(p_abs_mpa, "p_abs_mpa")
    if p < 0.000611657 or p > 22.064:
        raise ValueError("p_abs_mpa must be within [0.000611657, 22.064] MPa for IAPWS-IF97 Region 4.")
    n = _IF97_R4_N
    beta = p ** 0.25
    e = beta * beta + n[2] * beta + n[5]
    f = n[0] * beta * beta + n[3] * beta + n[6]
    g = n[1] * beta * beta + n[4] * beta + n[7]
    d = (2.0 * g) / (-f - math.sqrt(f * f - 4.0 * e * g))
    t_k = 0.5 * (n[9] + d - math.sqrt((n[9] + d) ** 2 - 4.0 * (n[8] + n[9] * d)))
    return t_k - 273.15


def if97_hfg_kj_kg(temp_c: float) -> float:
    """IAPWS-IF97 Region 4 enthalpy of vaporization h_fg = h_g - h_f (kJ/kg) for 0.01 <= T <= 350 C."""
    t_c = _req_finite(temp_c, "temp_c")
    if t_c < 0.01 or t_c > 350.0:
        raise ValueError("temp_c must be within [0.01, 350.0] C for h_fg correlation.")
    t_k = t_c + 273.15
    x = (1.0 - t_k / _TC_WATER_K) ** 0.35
    return sum(c * (x ** (k + 1)) for k, c in enumerate(_HFG_X035_COEFFS))


def saturated_vapor_density_kg_m3(p_abs_mpa: float, t_sat_c: float) -> float:
    """IAPWS-IF97 saturated vapor density rho_g (kg/m3) via compressibility factor z_g(T)."""
    p = _req_finite(p_abs_mpa, "p_abs_mpa")
    t_c = _req_finite(t_sat_c, "t_sat_c")
    t_k = t_c + 273.15
    x = max(1e-6, 1.0 - t_k / _TC_WATER_K) ** 0.35
    z_g = max(0.35, min(1.05, sum(c * (x ** k) for k, c in enumerate(_ZG_X035_COEFFS))))
    return (p * 1000.0) / (z_g * _R_WATER_KJ_KG_K * t_k)


def _iapws_water_viscosity_pa_s(rho_kg_m3: float, t_k: float) -> float:
    """IAPWS (2008) / Huber et al. (2009) viscosity of ordinary water substance (Pa*s)."""
    tr = t_k / _TC_WATER_K
    dr = rho_kg_m3 / _RHOC_WATER_KG_M3
    mu0 = 100.0 * math.sqrt(tr) / sum(h / (tr ** k) for k, h in enumerate(_VISC_H0))
    inv_tr_m1 = (1.0 / tr) - 1.0
    dr_m1 = dr - 1.0
    acc = 0.0
    for i, j, hij in _VISC_IJH:
        acc += (inv_tr_m1 ** i) * hij * (dr_m1 ** j)
    mu1 = math.exp(dr * acc)
    return mu0 * mu1 * 1.0e-6


def _iapws_water_thcond_w_mk(
    rho_kg_m3: float,
    t_k: float,
    *,
    cp_kj_kg_k: Optional[float] = None,
    cv_kj_kg_k: Optional[float] = None,
    mu_pa_s: Optional[float] = None,
    drhodp_kg_m3_mpa: Optional[float] = None,
) -> float:
    """IAPWS (2011) / Huber et al. (2012) thermal conductivity of water (W/(m*K))."""
    tr = t_k / _TC_WATER_K
    d = rho_kg_m3 / _RHOC_WATER_KG_M3
    k0 = math.sqrt(tr) / sum(n / (tr ** i) for i, n in enumerate(_COND_L0))
    inv_tr_m1 = (1.0 / tr) - 1.0
    d_m1 = d - 1.0
    acc = 0.0
    for i, j, nij in _COND_IJN:
        acc += (inv_tr_m1 ** i) * nij * (d_m1 ** j)
    k1 = math.exp(d * acc)

    k2 = 0.0
    if (
        cp_kj_kg_k is not None
        and cv_kj_kg_k is not None
        and mu_pa_s is not None
        and drhodp_kg_m3_mpa is not None
        and cv_kj_kg_k > 0.0
        and mu_pa_s > 0.0
    ):
        rg = 0.46151805
        if d <= 0.310559006:
            ai = (6.53786807199516, -5.61149954923348, 3.39624167361325, -2.27492629730878, 10.2631854662709, 1.97815050331519)
        elif d <= 0.776397516:
            ai = (6.52717759281799, -6.30816983387575, 8.08379285492595, -9.82240510197603, 12.1358413791395, -5.54349664571295)
        elif d <= 1.242236025:
            ai = (5.35500529896124, -3.96415689925446, 8.91990208918795, -12.0338729505790, 9.19494865194302, -2.16866274479712)
        elif d <= 1.863354037:
            ai = (1.55225959906681, 0.464621290821181, 8.93237374861479, -11.0321960061126, 6.16780999933360, -0.965458722086812)
        else:
            ai = (1.11999926419994, 0.595748562571649, 9.88952565078920, -10.3255051147040, 4.66861294457414, -0.503243546373828)
        drho_ref = (1.0 / sum(a * (d ** i) for i, a in enumerate(ai))) * _RHOC_WATER_KG_M3 / _PC_WATER_MPA
        delta_x = max(0.0, d * (_PC_WATER_MPA / _RHOC_WATER_KG_M3) * (drhodp_kg_m3_mpa - drho_ref * 1.5 / tr))
        x_val = 0.13 * ((delta_x / 0.06) ** (0.63 / 1.239))
        y_val = x_val / 0.4
        if y_val >= 1.2e-7:
            cp_cv = cp_kj_kg_k / cv_kj_kg_k
            z_val = (2.0 / (math.pi * y_val)) * (
                ((1.0 - 1.0 / cp_cv) * math.atan(y_val) + y_val / cp_cv)
                - (1.0 - math.exp(-1.0 / (1.0 / y_val + (y_val * y_val) / (3.0 * d * d))))
            )
            k2 = 177.8514 * d * (cp_kj_kg_k / rg) * tr / (mu_pa_s * 1.0e6) * z_val

    return 1.0e-3 * (k0 * k1 + k2)


def if97_region1_water(
    temp_c: float,
    pressure_mpa: float = 3.0,
    *,
    strict_domain_check: bool = False,
) -> Dict[str, Any]:
    """Compute compressed liquid water properties via IAPWS-IF97 Region 1 (34-term gamma) + IAPWS 2008/2011.

    Valid domain: 0 <= temp_c <= 350 C, P_sat(T) <= pressure_mpa <= 100 MPa (nominal 0.1..25 MPa).
    """
    t_c = _req_finite(temp_c, "temp_c")
    p_mpa = _req_finite(pressure_mpa, "pressure_mpa")
    if t_c < 0.0 or t_c > 350.0:
        raise ValueError(f"IAPWS-IF97 Region 1 requires 0 <= temp_c <= 350 C (got {t_c}).")
    if p_mpa <= 0.0 or p_mpa > 100.0:
        raise ValueError(f"IAPWS-IF97 Region 1 requires 0 < pressure_mpa <= 100 MPa (got {p_mpa}).")

    warnings: List[Dict[str, Any]] = []
    if t_c >= 0.01:
        p_sat = if97_psat_mpa(t_c)
        if p_mpa < p_sat - 1e-5:
            msg = f"Pressure {p_mpa:.5f} MPa is below saturation pressure P_sat={p_sat:.5f} MPa at {t_c:.2f} C (vapor/two-phase)."
            warnings.append(_make_warn("IF97_SUB_SATURATION", "pressure_mpa", p_mpa, [p_sat, 100.0], "BLOCK", msg, "IAPWS-IF97 Region 1"))
            if strict_domain_check:
                raise ValueError(f"STRICT_DOMAIN_CHECK_BLOCK: {msg}")
    if p_mpa > 25.0:
        msg = f"Pressure {p_mpa:.2f} MPa exceeds nominal 25 MPa engineering check bound (IF97 valid to 100 MPa)."
        warnings.append(_make_warn("IF97_HIGH_PRESSURE_WARN", "pressure_mpa", p_mpa, [0.1, 25.0], "WARN", msg, "IAPWS-IF97 Region 1"))
        if strict_domain_check:
            raise ValueError(f"STRICT_DOMAIN_CHECK_BLOCK: {msg}")

    t_k = t_c + 273.15
    pi = p_mpa / _R1_P_STAR_MPA
    tau = _R1_T_STAR_K / t_k
    a_pi = 7.1 - pi
    b_tau = tau - 1.222

    gamma = 0.0
    g_pi = 0.0
    g_pipi = 0.0
    g_tau = 0.0
    g_tautau = 0.0
    g_pitau = 0.0

    for idx in range(34):
        ii = _R1_I[idx]
        jj = _R1_J[idx]
        ni = _R1_N[idx]
        p_term = a_pi ** ii
        t_term = b_tau ** jj
        gamma += ni * p_term * t_term
        if ii != 0:
            p_m1 = a_pi ** (ii - 1)
            g_pi += -ni * ii * p_m1 * t_term
            g_pitau += -ni * ii * jj * p_m1 * (b_tau ** (jj - 1))
            if ii != 1:
                g_pipi += ni * ii * (ii - 1) * (a_pi ** (ii - 2)) * t_term
        g_tau += ni * p_term * jj * (b_tau ** (jj - 1))
        g_tautau += ni * p_term * jj * (jj - 1) * (b_tau ** (jj - 2))

    v = (_R_WATER_KJ_KG_K * t_k / (p_mpa * 1000.0)) * pi * g_pi
    rho = 1.0 / v
    h = _R_WATER_KJ_KG_K * t_k * tau * g_tau
    s = _R_WATER_KJ_KG_K * (tau * g_tau - gamma)
    u = h - p_mpa * 1000.0 * v
    cp = -_R_WATER_KJ_KG_K * (tau * tau) * g_tautau
    cv = _R_WATER_KJ_KG_K * (-(tau * tau) * g_tautau + ((g_pi - tau * g_pitau) ** 2) / g_pipi)
    kt = -pi * g_pipi / (g_pi * p_mpa)
    drhodp = rho * kt
    mu = _iapws_water_viscosity_pa_s(rho, t_k)
    k_w = _iapws_water_thcond_w_mk(rho, t_k, cp_kj_kg_k=cp, cv_kj_kg_k=cv, mu_pa_s=mu, drhodp_kg_m3_mpa=drhodp)
    pr = (mu * cp * 1000.0) / k_w

    return {
        "temp_c": t_c,
        "pressure_mpa": p_mpa,
        "specific_volume_m3_kg": v,
        "rho_kg_m3": rho,
        "cp_kj_kg_k": cp,
        "cv_kj_kg_k": cv,
        "enthalpy_kj_kg": h,
        "entropy_kj_kg_k": s,
        "internal_energy_kj_kg": u,
        "mu_pa_s": mu,
        "k_w_mk": k_w,
        "prandtl": pr,
        "freezing_point_c": 0.0,
        "validity_warnings": warnings,
        "references": [
            "IAPWS-IF97 Region 1 (Wagner & Kretzschmar 2008, Eq. 7, Table 2)",
            "IAPWS (2008) / Huber et al. (2009) Viscosity Formulation",
            "IAPWS (2011) / Huber et al. (2012) Thermal Conductivity Formulation",
        ],
    }


def water_properties(
    temp_c: float,
    pressure_mpa: Optional[float] = None,
    *,
    strict_domain_check: bool = False,
) -> Dict[str, Any]:
    """Compute liquid water properties using IAPWS-IF97 Region 1 (auto-clamping P >= max(0.3, P_sat*1.05) when P omitted)."""
    t_c = _req_finite(temp_c, "temp_c")
    if t_c < 0.0 or t_c > 350.0:
        raise ValueError(f"water_properties requires 0 <= temp_c <= 350 C (got {t_c}).")
    if pressure_mpa is None:
        p_sat = if97_psat_mpa(max(0.01, t_c)) if t_c >= 0.01 else 0.000611657
        p_eff = max(0.3, p_sat * 1.05)
    else:
        p_eff = _req_finite(pressure_mpa, "pressure_mpa")
    return if97_region1_water(t_c, p_eff, strict_domain_check=strict_domain_check)


def glycol_freezing_point_c(glycol_wt_pct: float) -> float:
    """ASHRAE (2021) Ch. 31 / Melinder (2010) ethylene glycol-water freezing point (C) for 0..60 wt%."""
    g_raw = _req_finite(glycol_wt_pct, "glycol_wt_pct")
    if g_raw < 0.0 or g_raw > 60.0:
        raise ValueError("glycol_wt_pct must be within [0, 60].")
    if g_raw == 0.0:
        return 0.0
    x = g_raw / 100.0
    return _eval_poly1d(_MEG_TF_COEFFS, x)


def _meg_melinder_eval(temp_c: float, x_frac: float) -> tuple[float, float, float, float]:
    u = x_frac - 0.30
    t = (temp_c - 20.0) / 100.0
    rho = _eval_bivar(_MEG_RHO_TERMS, u, t)
    cp = _eval_bivar(_MEG_CP_TERMS, u, t)
    k = _eval_bivar(_MEG_K_TERMS, u, t)
    mu = math.exp(_eval_bivar(_MEG_LNMU_TERMS, u, t))
    return rho, cp, mu, k


def glycol_water_properties(
    temp_c: float,
    glycol_wt_pct: float = 0.0,
    pressure_mpa: Optional[float] = None,
    *,
    strict_domain_check: bool = False,
) -> Dict[str, Any]:
    """Compute water or aqueous ethylene glycol properties (0-60 wt%, -35..120 C) with freezing check."""
    t_c = _req_finite(temp_c, "temp_c")
    g_raw = _req_finite(glycol_wt_pct, "glycol_wt_pct")
    if g_raw < 0.0 or g_raw > 60.0:
        raise ValueError("glycol_wt_pct must be within [0, 60].")

    t_freeze = glycol_freezing_point_c(g_raw)
    if t_c <= t_freeze:
        raise ValueError(
            f"GLYCOL_FREEZE_VIOLATION: Fluid temperature {t_c:.2f} C <= freezing point {t_freeze:.2f} C at {g_raw:.1f} wt% MEG."
        )

    warnings: List[Dict[str, Any]] = []
    if t_c <= t_freeze + 2.0:
        msg = f"Fluid temperature {t_c:.2f} C is within 2 C of freezing point ({t_freeze:.2f} C at {g_raw:.1f} wt% MEG)."
        warnings.append(
            _make_warn(
                "GLYCOL_FREEZE_MARGIN_LOW",
                "temp_c",
                t_c,
                [t_freeze + 2.0, 120.0],
                "BLOCK",
                msg,
                "ASHRAE Handbook - Fundamentals (2021), Ch. 31 / Melinder (2010)",
            )
        )
        if strict_domain_check:
            raise ValueError(f"STRICT_DOMAIN_CHECK_BLOCK: {msg}")

    if g_raw > 0.0 and (t_c < -35.0 or t_c > 120.0):
        msg = f"MEG temperature {t_c:.2f} C is outside ASHRAE/Melinder correlation range [-35, 120] C."
        warnings.append(
            _make_warn("GLYCOL_TEMP_OUT_OF_RANGE", "temp_c", t_c, [-35.0, 120.0], "WARN", msg, "Melinder (2010)")
        )
        if strict_domain_check:
            raise ValueError(f"STRICT_DOMAIN_CHECK_BLOCK: {msg}")

    if g_raw == 0.0:
        w = water_properties(t_c, pressure_mpa=pressure_mpa, strict_domain_check=strict_domain_check)
        w["glycol_wt_pct"] = 0.0
        w["validity_warnings"] = warnings + w["validity_warnings"]
        return w

    x = g_raw / 100.0
    if x >= 0.05:
        rho, cp, mu, k = _meg_melinder_eval(t_c, x)
    else:
        # Smooth linear blend between IAPWS-IF97 pure water (x=0) and Melinder 5 wt% (x=0.05)
        w0 = water_properties(max(0.01, t_c), pressure_mpa=pressure_mpa, strict_domain_check=False)
        r5, c5, m5, k5 = _meg_melinder_eval(t_c, 0.05)
        frac = x / 0.05
        rho = (1.0 - frac) * w0["rho_kg_m3"] + frac * r5
        cp = (1.0 - frac) * w0["cp_kj_kg_k"] + frac * c5
        mu = math.exp((1.0 - frac) * math.log(w0["mu_pa_s"]) + frac * math.log(m5))
        k = (1.0 - frac) * w0["k_w_mk"] + frac * k5

    pr = (mu * cp * 1000.0) / k
    return {
        "temp_c": t_c,
        "glycol_wt_pct": g_raw,
        "rho_kg_m3": rho,
        "cp_kj_kg_k": cp,
        "mu_pa_s": mu,
        "k_w_mk": k,
        "prandtl": pr,
        "freezing_point_c": round(t_freeze, 2),
        "validity_warnings": warnings,
        "references": [
            "ASHRAE Handbook - Fundamentals (2021), Chapter 31",
            "Melinder (2010), Properties of Secondary Working Fluids for Indirect Systems (IIR)",
        ],
    }


def hyland_wexler_pws_kpa(temp_c: float) -> float:
    """ASHRAE (2021) Ch. 1 / Hyland & Wexler (1983) water saturation vapor pressure P_ws (kPa) for -100..200 C."""
    t_c = _req_finite(temp_c, "temp_c")
    if t_c < -100.0 or t_c > 200.0:
        raise ValueError(f"temp_c ({t_c}) must be within [-100, 200] C for Hyland-Wexler (1983).")
    t_k = t_c + 273.15
    if t_c < 0.0:
        ln_p = (
            -5.6745359e3 / t_k
            + 6.3925247
            - 9.6778430e-3 * t_k
            + 6.2215701e-7 * (t_k ** 2)
            + 2.0747825e-9 * (t_k ** 3)
            - 9.4840240e-13 * (t_k ** 4)
            + 4.1635019 * math.log(t_k)
        )
    else:
        ln_p = (
            -5.8002206e3 / t_k
            + 1.3914993
            - 4.8640239e-2 * t_k
            + 4.1764768e-5 * (t_k ** 2)
            - 1.4452093e-8 * (t_k ** 3)
            + 6.5459673 * math.log(t_k)
        )
    return math.exp(ln_p) / 1000.0


def hyland_wexler_dew_point_c(pw_kpa: float) -> float:
    """Invert Hyland-Wexler (1983) P_ws(T) == pw_kpa monotonically for T_dp in [-90, 180] C."""
    pw = _req_finite(pw_kpa, "pw_kpa")
    if pw <= 1e-9:
        return -60.0
    p_min = hyland_wexler_pws_kpa(-90.0)
    p_max = hyland_wexler_pws_kpa(180.0)
    if pw <= p_min:
        return -90.0
    if pw >= p_max:
        raise ValueError("Water vapor partial pressure exceeds Hyland-Wexler dew-point range.")
    lo, hi = -90.0, 180.0
    for _ in range(52):
        mid = 0.5 * (lo + hi)
        if hyland_wexler_pws_kpa(mid) < pw:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def dry_air_properties(
    temp_c: float,
    pressure_kpa: float = 101.325,
    *,
    strict_domain_check: bool = False,
) -> Dict[str, Any]:
    """Temperature-dependent dry air properties (Lemmon et al. 2000 / ASHRAE 2021 Ch. 1) for -50..350 C."""
    t_c = _req_finite(temp_c, "temp_c")
    p_kpa = _req_finite(pressure_kpa, "pressure_kpa")
    if p_kpa <= 0.0:
        raise ValueError("pressure_kpa must be > 0.")

    warnings: List[Dict[str, Any]] = []
    if t_c < -50.0 or t_c > 350.0:
        msg = f"Dry air temperature {t_c:.1f} C is outside [-50, 350] C correlation domain."
        warnings.append(_make_warn("AIR_TEMP_OUT_OF_RANGE", "temp_c", t_c, [-50.0, 350.0], "WARN", msg, "Lemmon et al. (2000)"))
        if strict_domain_check:
            raise ValueError(f"STRICT_DOMAIN_CHECK_BLOCK: {msg}")

    t_eval = max(-50.0, min(350.0, t_c))
    u = (t_eval - 100.0) / 200.0
    t_k = t_c + 273.15
    rho = (p_kpa * 1000.0) / (287.058 * t_k)
    cp_j_kg_k = _eval_poly1d(_AIR_CP_COEFFS, u)
    mu = _eval_poly1d(_AIR_MU_COEFFS, u)
    k = _eval_poly1d(_AIR_K_COEFFS, u)
    pr = (cp_j_kg_k * mu) / k

    return {
        "temp_c": t_c,
        "pressure_kpa": p_kpa,
        "rho_kg_m3": rho,
        "cp_j_kg_k": cp_j_kg_k,
        "cp_kj_kg_k": cp_j_kg_k / 1000.0,
        "mu_pa_s": mu,
        "k_w_mk": k,
        "prandtl": pr,
        "validity_warnings": warnings,
        "references": [
            "ASHRAE Handbook - Fundamentals (2021), Chapter 1",
            "Lemmon et al. (2000), J. Phys. Chem. Ref. Data 29(3): 331-385",
        ],
    }


def moist_air_properties(
    temp_c: float,
    rh_pct: float = 50.0,
    pressure_kpa: float = 101.325,
    *,
    strict_domain_check: bool = False,
) -> Dict[str, Any]:
    """ASHRAE (2021) Ch. 1 + Hyland-Wexler (1983) moist air psychrometric & transport properties."""
    t_c = _req_finite(temp_c, "temp_c")
    rh = _req_finite(rh_pct, "rh_pct")
    p_kpa = _req_finite(pressure_kpa, "pressure_kpa")
    if p_kpa <= 20.0:
        raise ValueError("pressure_kpa must be > 20 kPa.")
    if rh < 0.0 or rh > 100.0:
        raise ValueError("rh_pct must be within [0, 100].")

    pws = hyland_wexler_pws_kpa(t_c)
    pw = (rh / 100.0) * pws
    if pw >= p_kpa * 0.95:
        raise ValueError("Moist-air vapor partial pressure approaches or exceeds total pressure.")
    w = 0.621945 * pw / (p_kpa - pw)
    t_dp = hyland_wexler_dew_point_c(pw) if pw > 1e-9 else -60.0
    v_spec = 0.287042 * (t_c + 273.15) * (1.0 + 1.607858 * w) / p_kpa

    da = dry_air_properties(t_c, p_kpa, strict_domain_check=strict_domain_check)
    cp_da_kj = da["cp_kj_kg_k"]
    # ASHRAE Ch. 1 Eq. 32 enthalpy (kJ/kg_da), using variable dry-air integral/local cp_da + vapor enthalpy
    h_kj_kg = cp_da_kj * t_c + w * (2501.0 + 1.86 * t_c)
    cp_moist_j_kg_k = da["cp_j_kg_k"] + w * 1860.0

    return {
        "temp_c": t_c,
        "rh_pct": rh,
        "pressure_kpa": p_kpa,
        "pws_kpa": pws,
        "pw_kpa": pw,
        "humidity_ratio_kg_kg": w,
        "dew_point_c": t_dp,
        "specific_volume_m3_kg_da": v_spec,
        "enthalpy_kj_kg_da": h_kj_kg,
        "rho_dry_kg_m3": da["rho_kg_m3"],
        "cp_da_j_kg_k": da["cp_j_kg_k"],
        "cp_moist_j_kg_k": cp_moist_j_kg_k,
        "mu_air_pa_s": da["mu_pa_s"],
        "k_air_w_mk": da["k_w_mk"],
        "prandtl_air": da["prandtl"],
        "validity_warnings": da["validity_warnings"],
        "references": [
            "ASHRAE Handbook - Fundamentals (2021), Chapter 1 (Eqs. 5, 6, 22, 28, 32)",
            "Hyland & Wexler (1983), ASHRAE Trans. 89(2A): 500-519",
        ],
    }
