"""OpenHX-Studio 13-Alloy Global Industrial Standard Library & Strict 5-Alloy Shop Mode Gate."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DATA_INDUSTRIAL_PATH = Path(__file__).resolve().parent / "data" / "materials_industrial.json"
DATA_5STD_PATH = Path(__file__).resolve().parent / "data" / "materials_5std.json"

SHOP_5ALLOY_KEYS: Tuple[str, ...] = ("Copper", "304", "316L", "20#", "09CrCuSb")
SSOT_5ALLOY_KEYS: Tuple[str, ...] = SHOP_5ALLOY_KEYS
INDUSTRIAL_13_KEYS: Tuple[str, ...] = (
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
)

_RAW_DB: Dict[str, Any] = json.loads(DATA_INDUSTRIAL_PATH.read_text(encoding="utf-8"))
_MATERIALS_BY_KEY: Dict[str, Dict[str, Any]] = {m["key"]: m for m in _RAW_DB["materials"]}

_ALIAS_MAP: Dict[str, str] = {}
for _mat in _RAW_DB["materials"]:
    _canon = _mat["key"]
    _candidates = [_canon, _mat["label"], *_mat.get("aliases", [])]
    for _tok in _candidates:
        _norm1 = _tok.strip().upper().replace(" ", "")
        _norm2 = _norm1.replace("-", "").replace("_", "")
        _ALIAS_MAP[_norm1] = _canon
        _ALIAS_MAP[_norm2] = _canon

_ALIAS_MAP.update(
    {
        "CARBON_STEEL_20": "20#",
        "CARBONSTEEL20": "20#",
        "SA106": "20#",
        "SA516": "20#",
        "SA51670": "20#",
        "CUNI9010": "CuNi 90/10",
        "ALLOYC276": "Hastelloy C-276",
        "ALLOY625": "Inconel 625",
    }
)


def _norm_zero(val: float, tol: float = 1e-12) -> float:
    return 0.0 if abs(val) < tol else float(val)


def _require_bool(val: Any, name: str) -> bool:
    if not isinstance(val, bool):
        raise ValueError(f"{name} must be a boolean.")
    return val


def _require_finite(val: Any, name: str) -> float:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"{name} must be a finite real number.")
    f = float(val)
    if not math.isfinite(f):
        raise ValueError(f"{name} must be finite (got {val!r}).")
    return _norm_zero(f)


def _interp_curve(curve: List[List[float]], temp_c: float, *, clamp: bool = True) -> float:
    t = float(temp_c)
    if t <= curve[0][0]:
        return float(curve[0][1]) if clamp else float(curve[0][1])
    if t >= curve[-1][0]:
        return float(curve[-1][1]) if clamp else float(curve[-1][1])
    for i in range(len(curve) - 1):
        t0, v0 = float(curve[i][0]), float(curve[i][1])
        t1, v1 = float(curve[i + 1][0]), float(curve[i + 1][1])
        if t0 <= t <= t1:
            frac = (t - t0) / (t1 - t0)
            return v0 + frac * (v1 - v0)
    return float(curve[-1][1])


def resolve_material_key(
    material: Any,
    *,
    strict_5alloy_mode: bool = False,
    field_name: str = "material",
) -> str:
    """Resolve user/standard material alias to canonical key, enforcing Strict 5-Alloy Shop Mode when requested."""
    _require_bool(strict_5alloy_mode, "strict_5alloy_mode")
    if not isinstance(material, str) or not material.strip():
        raise ValueError(f"{field_name} must be a non-empty material string.")

    norm1 = material.strip().upper().replace(" ", "")
    norm2 = norm1.replace("-", "").replace("_", "")
    canon = _ALIAS_MAP.get(norm1) or _ALIAS_MAP.get(norm2)
    if canon is None:
        if strict_5alloy_mode:
            raise ValueError(
                f"Unsupported {field_name} {material!r}. Allowed Strict 5-Alloy Shop Mode: {', '.join(SHOP_5ALLOY_KEYS)}."
            )
        raise ValueError(
            f"Unsupported {field_name} {material!r}. Allowed 13-alloy industrial library: {', '.join(INDUSTRIAL_13_KEYS)}."
        )

    if strict_5alloy_mode and canon not in SHOP_5ALLOY_KEYS:
        raise ValueError(
            f"STRICT_5ALLOY_SHOP_MODE_VIOLATION: {field_name} {material!r} ({canon}) is disallowed in Strict 5-Alloy Shop Mode; "
            f"allowed shop alloys: {', '.join(SHOP_5ALLOY_KEYS)}."
        )
    return canon


def load_industrial_materials(strict_5alloy_mode: bool = False) -> Dict[str, Any]:
    """Load the 13-alloy industrial standard matrix (default) or Strict 5-Alloy Shop whitelist."""
    _require_bool(strict_5alloy_mode, "strict_5alloy_mode")
    if strict_5alloy_mode:
        mats = [dict(m) for m in _RAW_DB["materials"] if m["is_shop_5alloy"]]
    else:
        mats = [dict(m) for m in _RAW_DB["materials"]]
    fin_mats = [
        {
            "key": m["key"],
            "label": m["label"],
            "aliases": list(m["aliases"]),
            "standards": list(m["standards"]),
            "is_shop_5alloy": m["is_shop_5alloy"],
            "density_kg_m3": m["density_kg_m3"],
            "thermal_k_w_mk": m["thermal_k_w_mk"],
            "max_temp_c": m["max_temp_c"],
        }
        for m in mats
    ]
    return {
        "schema_version": _RAW_DB["schema_version"],
        "strict_5alloy_mode": strict_5alloy_mode,
        "shop_5alloy_keys": list(SHOP_5ALLOY_KEYS),
        "industrial_13_keys": list(INDUSTRIAL_13_KEYS),
        "materials": mats,
        "fin_materials": fin_mats,
        "fin_processes": [dict(p) for p in _RAW_DB["fin_processes"]],
    }


def list_materials(*, strict_5alloy_mode: bool = False) -> List[Dict[str, Any]]:
    """Return list of the 13 industrial materials (or 5 shop alloys when strict_5alloy_mode=True)."""
    return load_industrial_materials(strict_5alloy_mode=strict_5alloy_mode)["materials"]


def get_material_spec(material: str, *, strict_5alloy_mode: bool = False) -> Dict[str, Any]:
    """Return full material record for canonical name or alias."""
    canon = resolve_material_key(material, strict_5alloy_mode=strict_5alloy_mode)
    return dict(_MATERIALS_BY_KEY[canon])


def get_material_props_at_temp(
    material: str,
    temp_c: float = 20.0,
    *,
    strict_5alloy_mode: bool = False,
    clamp_temp: bool = False,
) -> Dict[str, Any]:
    """Evaluate temperature-dependent k(T), E(T), alpha(T), and S(T) via piecewise linear interpolation."""
    _require_bool(clamp_temp, "clamp_temp")
    canon = resolve_material_key(material, strict_5alloy_mode=strict_5alloy_mode)
    t_val = _require_finite(temp_c, "temp_c")
    spec = _MATERIALS_BY_KEY[canon]
    t_max = float(spec["max_temp_c"])

    if not clamp_temp and (t_val < -40.0 or t_val > t_max):
        raise ValueError(
            f"design_temp_c ({t_val:.1f} C) exceeds allowable range [-40.0, {t_max:.1f}] C for material {canon!r}."
        )

    k_val = _interp_curve(spec["k_curve_w_mk"], t_val, clamp=True)
    e_val = _interp_curve(spec["e_curve_gpa"], t_val, clamp=True)
    alpha_val = _interp_curve(spec["alpha_curve_1e6_k"], t_val, clamp=True)
    s_val = _interp_curve(spec["allowable_stress_curve_mpa"], t_val, clamp=True)

    return {
        "key": canon,
        "label": spec["label"],
        "standards": list(spec["standards"]),
        "category": spec["category"],
        "is_shop_5alloy": bool(spec["is_shop_5alloy"]),
        "temp_c": round(t_val, 2),
        "max_temp_c": t_max,
        "density_kg_m3": float(spec["density_kg_m3"]),
        "k_w_mk": round(k_val, 4),
        "e_gpa": round(e_val, 4),
        "alpha_1e6_k": round(alpha_val, 4),
        "allowable_stress_mpa": round(s_val, 4),
        "velocity_min_m_s": float(spec["velocity_min_m_s"]),
        "velocity_max_m_s": float(spec["velocity_max_m_s"]),
        "corrosion": dict(spec["corrosion"]),
    }


def check_material_corrosion_compatibility(
    material: str,
    *,
    temp_c: float = 25.0,
    chloride_ppm: float = 0.0,
    seawater: bool = False,
    condensing_h2so4: bool = False,
    condensing_hcl: bool = False,
    ammonia_present: bool = False,
    fluoride_present: bool = False,
    strict_5alloy_mode: bool = False,
) -> Dict[str, Any]:
    """Check whether a candidate alloy satisfies chemical/thermal corrosion boundaries."""
    canon = resolve_material_key(material, strict_5alloy_mode=strict_5alloy_mode)
    t_val = _require_finite(temp_c, "temp_c")
    cl = _require_finite(chloride_ppm, "chloride_ppm")
    if cl < 0.0:
        raise ValueError("chloride_ppm must be >= 0.")
    spec = _MATERIALS_BY_KEY[canon]
    corr = spec["corrosion"]
    warnings: List[str] = []

    if t_val > float(spec["max_temp_c"]):
        warnings.append(f"TEMP_EXCEEDS_MAX: {t_val:.1f} C > T_max {spec['max_temp_c']:.1f} C for {canon}.")
    cl_limit = float(corr["chloride_max_ppm_ge60c"] if t_val >= 60.0 else corr["chloride_max_ppm_lt60c"])
    if cl > cl_limit:
        warnings.append(f"CHLORIDE_EXCEEDS_LIMIT: Cl- {cl:.1f} ppm > {cl_limit:.1f} ppm limit at {t_val:.1f} C for {canon}.")
    if seawater and not corr["seawater_suitable"]:
        warnings.append(f"SEAWATER_INCOMPATIBLE: {canon} is not rated for continuous seawater immersion.")
    if condensing_h2so4 and not corr["h2so4_dewpoint_resistant"]:
        warnings.append(f"H2SO4_DEWPOINT_RISK: {canon} lacks sulfuric-acid dew-point resistance.")
    if condensing_hcl and not corr["hcl_dewpoint_resistant"]:
        warnings.append(f"HCL_CONDENSATION_RISK: {canon} is attacked by condensing HCl.")
    if ammonia_present and not corr["ammonia_compatible"]:
        warnings.append(f"AMMONIA_SCC_RISK: {canon} (copper-bearing) suffers stress-corrosion cracking in ammonia.")
    if fluoride_present and not corr["fluoride_compatible"]:
        warnings.append(f"FLUORIDE_ATTACK_RISK: {canon} is attacked by HF/fluoride species.")

    return {
        "material": canon,
        "compatible": len(warnings) == 0,
        "warnings": warnings,
        "corrosion_limits": dict(corr),
    }


def format_materials_markdown(
    *,
    strict_5alloy_mode: bool = False,
    temp_c: Optional[float] = None,
) -> str:
    """Render 13-alloy industrial or 5-alloy shop mode specification table in Markdown."""
    t_eval = 20.0 if temp_c is None else _require_finite(temp_c, "temp_c")
    mats = list_materials(strict_5alloy_mode=strict_5alloy_mode)
    mode_lbl = (
        "Strict 5-Alloy Shop Mode (5 Shop Alloys)"
        if strict_5alloy_mode
        else "Global 13-Alloy Industrial Library (13 Standard Alloys)"
    )
    lines = [
        f"# OpenHX-Studio Material Library — {mode_lbl}",
        "",
        f"Evaluated at **T = {t_eval:.1f} °C** (clamped to each alloy's valid upper limit when exceeded).",
        "",
        "| Key | Label | Standards | Shop 5 | rho (kg/m3) | T_max (C) | k(T) (W/mK) | E(T) (GPa) | alpha (1e-6/K) | S(T) (MPa) |",
        "| :--- | :--- | :--- | :-: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for m in mats:
        props = get_material_props_at_temp(m["key"], t_eval, strict_5alloy_mode=strict_5alloy_mode, clamp_temp=True)
        shop_mark = "YES" if m["is_shop_5alloy"] else "NO"
        stds = " / ".join(m["standards"])
        lines.append(
            f"| `{m['key']}` | {m['label']} | {stds} | {shop_mark} | "
            f"{m['density_kg_m3']:.0f} | {m['max_temp_c']:.0f} | "
            f"{props['k_w_mk']:.2f} | {props['e_gpa']:.1f} | {props['alpha_1e6_k']:.2f} | {props['allowable_stress_mpa']:.1f} |"
        )
    return "\n".join(lines) + "\n"
