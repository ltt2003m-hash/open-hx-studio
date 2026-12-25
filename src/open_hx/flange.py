"""DN15-DN600 five-standard industrial flange interchangeability, caliper reverse-lookup, and bolt-collision analyzer."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

DATA_PATH = Path(__file__).resolve().parent / "data" / "flanges_dn15_dn600_5std.json"

STANDARD_SLUGS: Dict[str, str] = {
    "HG/T 20592-2009": "hgt20592",
    "EN 1092-1": "en1092-1",
    "ANSI/ASME B16.5": "ansi-b16-5",
    "JIS B2220": "jis-b2220",
    "GOST 33259-2015": "gost-33259",
}


def load_flange_records(data_file: Optional[Path] = None) -> List[Dict[str, Any]]:
    target = data_file or DATA_PATH
    payload = json.loads(target.read_text(encoding="utf-8"))
    if isinstance(payload, dict) and "records" in payload:
        return list(payload["records"])
    return list(payload)


def _ensure_pos_float(val: Any, name: str) -> float:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"{name} must be a positive finite number.")
    f = float(val)
    if not math.isfinite(f) or f <= 0.0:
        raise ValueError(f"{name} must be finite and > 0 (got {val!r}).")
    return f


def _ensure_pos_int(val: Any, name: str, min_val: int = 1) -> int:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"{name} must be an integer >= {min_val}.")
    f = float(val)
    if not math.isfinite(f) or int(f) != f or int(f) < min_val:
        raise ValueError(f"{name} must be an integer >= {min_val} (got {val!r}).")
    return int(f)


def chord_to_pcd_mm(adjacent_hole_mm: float, bolt_count: int) -> float:
    """Compute PCD from adjacent hole center-to-center chord distance when pipe blocks center caliper."""
    chord = _ensure_pos_float(adjacent_hole_mm, "adjacent_hole_mm")
    n = _ensure_pos_int(bolt_count, "bolt_count", min_val=3)
    return round(chord / math.sin(math.pi / n), 2)


def _retrofit_trap_alerts(rec: Dict[str, Any]) -> List[str]:
    dn_mm = int(rec["dn_mm"])
    std = str(rec["standard"])
    pcls = str(rec["pressure_class"])
    alerts: List[str] = []
    if std == "GOST 33259-2015" and "PN16" in pcls and dn_mm in (32, 40, 50, 65, 80, 100, 125, 150, 200):
        alerts.append(
            f"GOST 33259 Row 1 OD ({float(rec['od_mm']):.1f} mm) is 5 mm smaller than EN 1092-1; verify OD with caliper."
        )
    if dn_mm == 65:
        alerts.append(
            "DN65 PN16 uses 8 holes in modern EN 1092-1 & HG/T 20592-2009, but 4 holes in legacy HG 20592-97 / JB/T 81 / GOST PN16; count holes physically."
        )
    if dn_mm == 80 and std == "ANSI/ASME B16.5" and pcls == "Class 150":
        alerts.append("ANSI 3-inch Class 150 uses 4 bolts whereas EN/HG/JIS/GOST DN80 use 8 bolts.")
    if dn_mm == 150 and pcls in ("PN16", "Class 150", "10K", "PN16 (Row 1)"):
        alerts.append("DN150 ANSI PCD (241.3 mm) differs by only 1.3 mm from EN/GOST/JIS (240.0 mm); do not force bolts.")
    if dn_mm >= 200:
        alerts.append(f"At {rec['dn']}, verify PN10 vs PN16 / Class 150 vs 300 / 10K vs 20K ratings before fabrication.")
    return alerts


def match_flange_caliper(
    od_mm: Optional[float] = None,
    pcd_mm: Optional[float] = None,
    bolt_count: Optional[int] = None,
    bolt_hole_mm: Optional[float] = None,
    dn_mm: Optional[int] = None,
    standard: Optional[str] = None,
    pressure_class: Optional[str] = None,
    top_k: int = 5,
    adjacent_hole_mm: Optional[float] = None,
    data_file: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Reverse-lookup flange standards from caliper measurements across DN15-DN600."""
    k_val = _ensure_pos_int(top_k, "top_k", min_val=1)
    if od_mm is not None:
        od_mm = _ensure_pos_float(od_mm, "od_mm")
    if pcd_mm is not None:
        pcd_mm = _ensure_pos_float(pcd_mm, "pcd_mm")
    if bolt_count is not None:
        bolt_count = _ensure_pos_int(bolt_count, "bolt_count", min_val=3)
    if bolt_hole_mm is not None:
        bolt_hole_mm = _ensure_pos_float(bolt_hole_mm, "bolt_hole_mm")
    if dn_mm is not None:
        dn_mm = _ensure_pos_int(dn_mm, "dn_mm", min_val=1)
    if adjacent_hole_mm is not None:
        adjacent_hole_mm = _ensure_pos_float(adjacent_hole_mm, "adjacent_hole_mm")

    if pcd_mm is None and adjacent_hole_mm is not None and bolt_count is not None:
        pcd_mm = chord_to_pcd_mm(adjacent_hole_mm, bolt_count)
    if od_mm is not None and pcd_mm is not None and bolt_hole_mm is not None and (pcd_mm + bolt_hole_mm >= od_mm):
        raise ValueError(f"Invalid caliper geometry: PCD ({pcd_mm} mm) + hole ({bolt_hole_mm} mm) must be < OD ({od_mm} mm).")
    if od_mm is not None and pcd_mm is not None and pcd_mm >= od_mm:
        raise ValueError(f"Invalid caliper geometry: PCD ({pcd_mm} mm) must be < OD ({od_mm} mm).")

    candidates = load_flange_records(data_file)
    if dn_mm is not None:
        candidates = [r for r in candidates if int(r["dn_mm"]) == int(dn_mm)]
    if standard:
        s_low = standard.strip().lower()
        candidates = [
            r for r in candidates
            if s_low in str(r["standard"]).lower() or s_low == STANDARD_SLUGS.get(str(r["standard"]), "")
        ]
    if pressure_class:
        p_low = pressure_class.strip().lower()
        candidates = [r for r in candidates if p_low in str(r["pressure_class"]).lower()]

    if not candidates:
        return []

    scored: List[Dict[str, Any]] = []
    for rec in candidates:
        penalty = 0.0
        deltas: Dict[str, float | int] = {}
        if od_mm is not None:
            d_od = round(od_mm - float(rec["od_mm"]), 2)
            deltas["delta_od_mm"] = d_od
            penalty += abs(d_od) * 2.0
        if pcd_mm is not None:
            d_pcd = round(pcd_mm - float(rec["pcd_mm"]), 2)
            deltas["delta_pcd_mm"] = d_pcd
            penalty += abs(d_pcd) * 3.5
        if bolt_count is not None:
            d_bc = int(bolt_count) - int(rec["bolt_count"])
            deltas["delta_bolt_count"] = d_bc
            penalty += abs(d_bc) * 40.0
        if bolt_hole_mm is not None:
            d_hole = round(bolt_hole_mm - float(rec["bolt_hole_mm"]), 2)
            deltas["delta_bolt_hole_mm"] = d_hole
            penalty += abs(d_hole) * 2.5

        exact = penalty < 0.01 and any(v is not None for v in (od_mm, pcd_mm, bolt_count, bolt_hole_mm))
        scored.append({
            "dn": rec["dn"],
            "dn_mm": int(rec["dn_mm"]),
            "nps_inch": rec["nps_inch"],
            "standard": rec["standard"],
            "standard_slug": STANDARD_SLUGS.get(rec["standard"], "custom"),
            "pressure_class": rec["pressure_class"],
            "region": rec["region"],
            "od_mm": float(rec["od_mm"]),
            "pcd_mm": float(rec["pcd_mm"]),
            "bolt_count": int(rec["bolt_count"]),
            "bolt_hole_mm": float(rec["bolt_hole_mm"]),
            "thickness_mm": float(rec.get("thickness_mm", 20.0)),
            "bolt_size": str(rec.get("bolt_size", "M16")),
            "deltas": deltas,
            "penalty_score": round(penalty, 3),
            "exact_caliper_match": exact,
            "notes": rec["notes"],
            "alerts": _retrofit_trap_alerts(rec),
        })

    scored.sort(key=lambda x: (x["penalty_score"], x["dn_mm"], x["standard"], x["pressure_class"]))
    return scored[:k_val]


def check_flange_collision(rec_a: Dict[str, Any], rec_b: Dict[str, Any]) -> Dict[str, Any]:
    """Compare two flange records for bolt-hole alignment, PCD offset, hole-size match, and physical bolt collision."""
    od_a = _ensure_pos_float(rec_a["od_mm"], "rec_a.od_mm")
    pcd_a = _ensure_pos_float(rec_a["pcd_mm"], "rec_a.pcd_mm")
    n_a = _ensure_pos_int(rec_a["bolt_count"], "rec_a.bolt_count", min_val=3)
    h_a = _ensure_pos_float(rec_a["bolt_hole_mm"], "rec_a.bolt_hole_mm")

    od_b = _ensure_pos_float(rec_b["od_mm"], "rec_b.od_mm")
    pcd_b = _ensure_pos_float(rec_b["pcd_mm"], "rec_b.pcd_mm")
    n_b = _ensure_pos_int(rec_b["bolt_count"], "rec_b.bolt_count", min_val=3)
    h_b = _ensure_pos_float(rec_b["bolt_hole_mm"], "rec_b.bolt_hole_mm")

    pcd_delta = round(pcd_b - pcd_a, 2)
    od_delta = round(od_b - od_a, 2)
    hole_delta = round(h_b - h_a, 2)
    bolt_delta = n_b - n_a

    pts_a = [
        (0.5 * pcd_a * math.cos(2.0 * math.pi * (i + 0.5) / n_a), 0.5 * pcd_a * math.sin(2.0 * math.pi * (i + 0.5) / n_a))
        for i in range(n_a)
    ]
    pts_b = [
        (0.5 * pcd_b * math.cos(2.0 * math.pi * (j + 0.5) / n_b), 0.5 * pcd_b * math.sin(2.0 * math.pi * (j + 0.5) / n_b))
        for j in range(n_b)
    ]

    min_center_dist = min(math.hypot(ax - bx, ay - by) for ax, ay in pts_a for bx, by in pts_b)
    same_pattern = (n_a == n_b) and (abs(pcd_delta) <= 0.5)
    hole_compatible = abs(hole_delta) < 2.0
    direct_mate = same_pattern and hole_compatible

    if direct_mate:
        status = "DIRECT_BOLT_MATCH" if abs(od_delta) < 0.5 else "BOLT_MATCH_OD_DIFF"
    elif same_pattern and not hole_compatible:
        status = "BOLT_HOLE_SIZE_MISMATCH"
    elif min_center_dist < 0.5 * (h_a + h_b):
        status = "BOLT_COLLISION_INCOMPATIBLE"
    else:
        status = "PCD_MISMATCH_INCOMPATIBLE"

    return {
        "direct_mate": direct_mate,
        "status": status,
        "od_delta_mm": od_delta,
        "pcd_delta_mm": pcd_delta,
        "hole_delta_mm": hole_delta,
        "bolt_count_delta": bolt_delta,
        "min_hole_center_dist_mm": round(min_center_dist, 2),
        "summary": (
            f"{rec_a['standard']} ({rec_a['pressure_class']}) vs {rec_b['standard']} ({rec_b['pressure_class']}): "
            f"dOD={od_delta:+.1f} mm, dPCD={pcd_delta:+.1f} mm, dHole={hole_delta:+.1f} mm, bolts {n_a} vs {n_b} -> {status}"
        ),
    }


def render_flange_collision_svg(rec_a: Dict[str, Any], rec_b: Dict[str, Any]) -> str:
    """Render an ASCII-clean interactive 2D SVG overlay comparing two flanges and highlighting bolt collisions."""
    collision = check_flange_collision(rec_a, rec_b)
    max_od = max(float(rec_a["od_mm"]), float(rec_b["od_mm"]))
    span = max_od * 1.28
    half = span / 2.0
    bore = float(rec_a["dn_mm"])

    def _holes_svg(rec: Dict[str, Any], stroke: str, fill: str) -> str:
        pcd = float(rec["pcd_mm"])
        n = int(rec["bolt_count"])
        r_hole = float(rec["bolt_hole_mm"]) / 2.0
        parts = []
        for i in range(n):
            ang = 2.0 * math.pi * (i + 0.5) / n
            x = 0.5 * pcd * math.cos(ang)
            y = 0.5 * pcd * math.sin(ang)
            parts.append(
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r_hole:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>'
            )
        return "\n  ".join(parts)

    od_a, pcd_a = float(rec_a["od_mm"]), float(rec_a["pcd_mm"])
    od_b, pcd_b = float(rec_b["od_mm"]), float(rec_b["pcd_mm"])
    badge_color = "#10b981" if collision["direct_mate"] else "#ef4444"

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-half:.1f} {-half:.1f} {span:.1f} {span:.1f}" '
        f'role="img" aria-label="Flange collision overlay">\n'
        f'  <rect x="{-half:.1f}" y="{-half:.1f}" width="{span:.1f}" height="{span:.1f}" fill="#0b111a"/>\n'
        f'  <line x1="{-half*0.9:.1f}" y1="0" x2="{half*0.9:.1f}" y2="0" stroke="#334155" stroke-width="0.9" stroke-dasharray="6 4"/>\n'
        f'  <line x1="0" y1="{-half*0.9:.1f}" x2="0" y2="{half*0.9:.1f}" stroke="#334155" stroke-width="0.9" stroke-dasharray="6 4"/>\n'
        f'  <circle cx="0" cy="0" r="{od_a/2:.2f}" fill="none" stroke="#38bdf8" stroke-width="2.0"/>\n'
        f'  <circle cx="0" cy="0" r="{pcd_a/2:.2f}" fill="none" stroke="#38bdf8" stroke-width="1.0" stroke-dasharray="5 3"/>\n'
        f'  <circle cx="0" cy="0" r="{od_b/2:.2f}" fill="none" stroke="#f59e0b" stroke-width="2.0" stroke-dasharray="7 4"/>\n'
        f'  <circle cx="0" cy="0" r="{pcd_b/2:.2f}" fill="none" stroke="#f59e0b" stroke-width="1.0" stroke-dasharray="3 3"/>\n'
        f'  <circle cx="0" cy="0" r="{bore/2:.2f}" fill="#0f172a" stroke="#94a3b8" stroke-width="1.6"/>\n'
        f'  {_holes_svg(rec_a, "#38bdf8", "rgba(56,189,248,0.18)")}\n'
        f'  {_holes_svg(rec_b, "#f59e0b", "rgba(245,158,11,0.22)")}\n'
        f'  <text x="{-half*0.92:.1f}" y="{-half*0.86:.1f}" fill="{badge_color}" font-family="monospace" font-size="{max(7.0, span*0.03):.1f}">{collision["status"]}</text>\n'
        f'  <text x="{-half*0.92:.1f}" y="{half*0.90:.1f}" fill="#cbd5e1" font-family="monospace" font-size="{max(6.0, span*0.024):.1f}">'
        f'A(Cyan): {rec_a["standard"]} OD {od_a} PCD {pcd_a} | B(Amber): {rec_b["standard"]} OD {od_b} PCD {pcd_b}</text>\n'
        f'</svg>'
    )
