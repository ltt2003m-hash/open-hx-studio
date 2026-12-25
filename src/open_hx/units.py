"""Deterministic SI <-> IP engineering unit conversions for heat exchangers."""

from __future__ import annotations

import math
from typing import Dict

KPA_PER_PSI = 6.894757293168361
ATM_KPA = 101.325
M3H_PER_CFM = 1.69901079552
M3H_PER_GPM = 0.22712470704
LB_PER_KG = 2.20462262185
BTUH_PER_KW = 3412.141633127942
KW_PER_RT = 3.5168528420667
PA_PER_INH2O = 249.08891


def _finite(val: float, name: str) -> float:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"{name} must be a finite real number.")
    f = float(val)
    if not math.isfinite(f):
        raise ValueError(f"{name} must be finite (got {val!r}).")
    return f


def c_to_f(temp_c: float) -> float:
    return _finite(temp_c, "temp_c") * 9.0 / 5.0 + 32.0


def f_to_c(temp_f: float) -> float:
    return (_finite(temp_f, "temp_f") - 32.0) * 5.0 / 9.0


def m3h_to_cfm(flow_m3_h: float) -> float:
    return _finite(flow_m3_h, "flow_m3_h") / M3H_PER_CFM


def cfm_to_m3h(flow_cfm: float) -> float:
    return _finite(flow_cfm, "flow_cfm") * M3H_PER_CFM


def m3h_to_gpm(flow_m3_h: float) -> float:
    return _finite(flow_m3_h, "flow_m3_h") / M3H_PER_GPM


def gpm_to_m3h(flow_gpm: float) -> float:
    return _finite(flow_gpm, "flow_gpm") * M3H_PER_GPM


def kpa_to_psi(dp_kpa: float) -> float:
    return _finite(dp_kpa, "dp_kpa") / KPA_PER_PSI


def psi_to_kpa(dp_psi: float) -> float:
    return _finite(dp_psi, "dp_psi") * KPA_PER_PSI


def mpa_gauge_to_psig(p_gauge_mpa: float) -> float:
    return (_finite(p_gauge_mpa, "p_gauge_mpa") * 1000.0) / KPA_PER_PSI


def psig_to_mpa_gauge(p_psig: float) -> float:
    return (_finite(p_psig, "p_psig") * KPA_PER_PSI) / 1000.0


def mm_to_in(length_mm: float) -> float:
    return _finite(length_mm, "length_mm") / 25.4


def in_to_mm(length_in: float) -> float:
    return _finite(length_in, "length_in") * 25.4


def fpi_to_fin_pitch_mm(fpi: float) -> float:
    val = _finite(fpi, "fpi")
    if val <= 0.0:
        raise ValueError("fpi must be > 0.")
    return 25.4 / val


def fin_pitch_mm_to_fpi(fin_pitch_mm: float) -> float:
    val = _finite(fin_pitch_mm, "fin_pitch_mm")
    if val <= 0.0:
        raise ValueError("fin_pitch_mm must be > 0.")
    return 25.4 / val


def kg_to_lb(mass_kg: float) -> float:
    return _finite(mass_kg, "mass_kg") * LB_PER_KG


def lb_to_kg(mass_lb: float) -> float:
    return _finite(mass_lb, "mass_lb") / LB_PER_KG


def kw_to_btuh(duty_kw: float) -> float:
    return _finite(duty_kw, "duty_kw") * BTUH_PER_KW


def btuh_to_kw(duty_btuh: float) -> float:
    return _finite(duty_btuh, "duty_btuh") / BTUH_PER_KW


def kw_to_rt(duty_kw: float) -> float:
    return _finite(duty_kw, "duty_kw") / KW_PER_RT


def pa_to_inh2o(dp_pa: float) -> float:
    return _finite(dp_pa, "dp_pa") / PA_PER_INH2O


def inh2o_to_pa(dp_inh2o: float) -> float:
    return _finite(dp_inh2o, "dp_inh2o") * PA_PER_INH2O


def convert_summary_to_ip(si_summary: Dict[str, float]) -> Dict[str, float]:
    """Convert standard SI summary keys into IP engineering equivalents."""
    out: Dict[str, float] = {}
    if "duty_kw" in si_summary:
        out["duty_btuh"] = round(kw_to_btuh(si_summary["duty_kw"]), 1)
        out["duty_rt"] = round(kw_to_rt(si_summary["duty_kw"]), 3)
    if "airflow_m3_h" in si_summary:
        out["airflow_cfm"] = round(m3h_to_cfm(si_summary["airflow_m3_h"]), 1)
    if "liquid_flow_m3_h" in si_summary:
        out["liquid_flow_gpm"] = round(m3h_to_gpm(si_summary["liquid_flow_m3_h"]), 2)
    if "mass_kg" in si_summary:
        out["mass_lb"] = round(kg_to_lb(si_summary["mass_kg"]), 2)
    if "air_dp_pa" in si_summary:
        out["air_dp_inh2o"] = round(pa_to_inh2o(si_summary["air_dp_pa"]), 3)
    if "water_dp_kpa" in si_summary:
        out["water_dp_psi"] = round(kpa_to_psi(si_summary["water_dp_kpa"]), 3)
    return out
