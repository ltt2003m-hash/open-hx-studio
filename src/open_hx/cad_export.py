"""Real-time CAD exporters for strict AutoCAD R12 (AC1009) DXF, 2-manifold bolted watertight ASCII STL, OpenSCAD, A4 SVG, and CSV/JSON."""

from __future__ import annotations

import csv
import io
import json
import math
from typing import Any, Dict, Iterable, List, Optional, Tuple


def _pos_float(val: Any, name: str) -> float:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"{name} must be a positive finite number.")
    f = float(val)
    if not math.isfinite(f) or f <= 0.0:
        raise ValueError(f"{name} must be finite and > 0 (got {val!r}).")
    return f


def _pos_int(val: Any, name: str, min_val: int = 1) -> int:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"{name} must be an integer >= {min_val}.")
    f = float(val)
    if not math.isfinite(f) or int(f) != f or int(f) < min_val:
        raise ValueError(f"{name} must be an integer >= {min_val} (got {val!r}).")
    return int(f)


def _coil_geom(spec: Dict[str, Any]) -> Dict[str, float]:
    """Single source of truth for coil envelope geometry across DXF, STL, SCAD, and SVG."""
    fl = _pos_float(spec.get("finned_length_mm", 1200.0), "finned_length_mm")
    fh = _pos_float(spec.get("finned_height_mm", 800.0), "finned_height_mm")
    rows = _pos_int(spec.get("rows", 4), "rows", min_val=1)
    pt = _pos_float(spec.get("tube_pitch_mm", 50.0), "tube_pitch_mm")
    od = _pos_float(spec.get("tube_od_mm", 21.3), "tube_od_mm")
    fod = _pos_float(spec.get("fin_od_mm", od * 2.02), "fin_od_mm")
    fp = _pos_float(spec.get("fin_pitch_mm", 3.2), "fin_pitch_mm")
    if pt <= od:
        raise ValueError("tube_pitch_mm must exceed tube_od_mm.")
    depth = max(120.0, rows * pt * 0.8660254 + 80.0)
    header_w = max(70.0, od * 3.0)
    return {
        "fl": fl,
        "fh": fh,
        "rows": float(rows),
        "pt": pt,
        "od": od,
        "fod": fod,
        "fp": fp,
        "depth": depth,
        "header_w": header_w,
    }


def calc_sheet_metal_bend_allowance(
    thickness_mm: float,
    material: str = "304",
    bend_angle_deg: float = 90.0,
    inside_radius_mm: Optional[float] = None,
) -> Dict[str, Any]:
    """计算钣金折弯 K 因子、折弯补偿(BA)、折弯扣除(BD)与激光割缝补偿。"""
    thk = _pos_float(thickness_mm, "thickness_mm")
    ang = _pos_float(bend_angle_deg, "bend_angle_deg")
    mat_u = str(material or "304").upper()
    if any(k in mat_u for k in ("CU", "T2", "COPPER", "紫铜")):
        k_factor = 0.45
    elif any(k in mat_u for k in ("20#", "CS", "ND", "09CRCUSB", "Q235", "碳钢", "ND钢")):
        k_factor = 0.38
    elif any(k in mat_u for k in ("304", "316", "SS", "SUS")):
        k_factor = 0.42
    else:
        k_factor = 0.40
    r_in = _pos_float(inside_radius_mm, "inside_radius_mm") if inside_radius_mm is not None else max(1.0, thk)
    theta = math.radians(ang)
    ba = theta * (r_in + k_factor * thk)
    ossb = math.tan(0.5 * theta) * (r_in + thk)
    bd = 2.0 * ossb - ba
    kerf_mm = 0.15 if thk <= 4.0 else 0.25
    return {
        "material": str(material),
        "thickness_mm": round(thk, 3),
        "k_factor": k_factor,
        "bend_angle_deg": round(ang, 2),
        "inside_radius_mm": round(r_in, 3),
        "bend_allowance_mm": round(ba, 3),
        "bend_deduction_mm": round(bd, 3),
        "laser_kerf_mm": kerf_mm,
        "kerf_offset_mm": round(0.5 * kerf_mm, 4),
    }


def _dxf_header(ext_min_x: float, ext_min_y: float, ext_max_x: float, ext_max_y: float) -> List[str]:
    return [
        "0", "SECTION",
        "2", "HEADER",
        "9", "$ACADVER",
        "1", "AC1009",
        "9", "$MEASUREMENT",
        "70", "1",
        "9", "$LUNITS",
        "70", "2",
        "9", "$EXTMIN",
        "10", f"{ext_min_x:.3f}",
        "20", f"{ext_min_y:.3f}",
        "30", "0.0",
        "9", "$EXTMAX",
        "10", f"{ext_max_x:.3f}",
        "20", f"{ext_max_y:.3f}",
        "30", "0.0",
        "0", "ENDSEC",
    ]


def _dxf_tables(layers: List[Tuple[str, int, str]]) -> List[str]:
    # Ensure AutoCAD R12 required default layer "0" is always present first
    all_layers: List[Tuple[str, int, str]] = [("0", 7, "CONTINUOUS")]
    for item in layers:
        if item[0] != "0":
            all_layers.append(item)

    lines: List[str] = [
        "0", "SECTION",
        "2", "TABLES",
        "0", "TABLE",
        "2", "LTYPE",
        "70", "2",
        "0", "LTYPE",
        "2", "CONTINUOUS",
        "70", "0",
        "3", "Solid line",
        "72", "65",
        "73", "0",
        "40", "0.0",
        "0", "LTYPE",
        "2", "DASHDOT",
        "70", "0",
        "3", "Center line ____ . ____ . ____",
        "72", "65",
        "73", "4",
        "40", "18.0",
        "49", "10.0",
        "49", "-3.0",
        "49", "2.0",
        "49", "-3.0",
        "0", "ENDTAB",
        "0", "TABLE",
        "2", "LAYER",
        "70", str(len(all_layers)),
    ]
    for name, color, ltype in all_layers:
        lines.extend(["0", "LAYER", "2", name, "70", "0", "62", str(color), "6", ltype])
    lines.extend(["0", "ENDTAB", "0", "ENDSEC"])
    return lines


def _dxf_blocks() -> List[str]:
    return ["0", "SECTION", "2", "BLOCKS", "0", "ENDSEC"]


def _circle(layer: str, cx: float, cy: float, radius: float, color: Optional[int] = None) -> List[str]:
    out = ["0", "CIRCLE", "8", layer]
    if color is not None:
        out.extend(["62", str(color)])
    out.extend(["10", f"{cx:.4f}", "20", f"{cy:.4f}", "30", "0.0", "40", f"{radius:.4f}"])
    return out


def _line(layer: str, x1: float, y1: float, x2: float, y2: float) -> List[str]:
    return [
        "0", "LINE", "8", layer,
        "10", f"{x1:.4f}", "20", f"{y1:.4f}", "30", "0.0",
        "11", f"{x2:.4f}", "21", f"{y2:.4f}", "31", "0.0",
    ]


def _text(layer: str, x: float, y: float, height: float, content: str) -> List[str]:
    ascii_safe = content.encode("ascii", errors="replace").decode("ascii")
    return [
        "0", "TEXT", "8", layer,
        "10", f"{x:.4f}", "20", f"{y:.4f}", "30", "0.0",
        "40", f"{height:.2f}", "1", ascii_safe,
    ]


def generate_flange_dxf(record: Dict[str, Any], bore_mm: Optional[float] = None) -> str:
    """Generate a strict 1:1 mm AutoCAD R12 (AC1009) ASCII DXF drawing for a flange record."""
    dn_mm = _pos_float(record["dn_mm"], "dn_mm")
    bore = _pos_float(bore_mm, "bore_mm") if bore_mm is not None else dn_mm
    od = _pos_float(record["od_mm"], "od_mm")
    pcd = _pos_float(record["pcd_mm"], "pcd_mm")
    bolt_count = _pos_int(record["bolt_count"], "bolt_count", min_val=3)
    bolt_hole = _pos_float(record["bolt_hole_mm"], "bolt_hole_mm")
    if pcd + bolt_hole >= od:
        raise ValueError("Invalid flange geometry: pcd_mm + bolt_hole_mm must be < od_mm.")
    if bore >= od:
        raise ValueError("Invalid flange geometry: bore_mm must be < od_mm.")
    std = str(record["standard"])
    p_cls = str(record["pressure_class"])

    txt_h = max(3.5, round(od * 0.025, 1))
    half_span = max(od * 0.65, od * 0.57 + txt_h * 3.0)
    lines: List[str] = []
    lines.extend(_dxf_header(-half_span, -half_span, half_span, half_span))
    lines.extend(_dxf_tables([
        ("OUTLINE", 7, "CONTINUOUS"),
        ("PCD", 1, "DASHDOT"),
        ("BOLT_HOLES", 3, "CONTINUOUS"),
        ("BORE", 4, "CONTINUOUS"),
        ("CENTERLINES", 8, "DASHDOT"),
        ("ENGRAVE", 6, "CONTINUOUS"),
        ("TEXT", 2, "CONTINUOUS"),
    ]))
    lines.extend(_dxf_blocks())
    lines.extend(["0", "SECTION", "2", "ENTITIES"])

    lines.extend(_circle("OUTLINE", 0.0, 0.0, od / 2.0))
    lines.extend(_circle("BORE", 0.0, 0.0, bore / 2.0))
    lines.extend(_circle("PCD", 0.0, 0.0, pcd / 2.0))
    lines.extend(_line("CENTERLINES", -od * 0.57, 0.0, od * 0.57, 0.0))
    lines.extend(_line("CENTERLINES", 0.0, -od * 0.57, 0.0, od * 0.57))

    for i in range(bolt_count):
        ang = 2.0 * math.pi * (i + 0.5) / bolt_count
        bx = 0.5 * pcd * math.cos(ang)
        by = 0.5 * pcd * math.sin(ang)
        lines.extend(_circle("BOLT_HOLES", bx, by, bolt_hole / 2.0))

    thk_val = float(record.get("thickness_mm", 20.0))
    kerf_val = 0.15 if thk_val <= 4.0 else 0.25
    lines.extend(_line("ENGRAVE", 0.0, od * 0.5 - 5.0, 0.0, od * 0.5 - 1.5))
    lines.extend(_text("ENGRAVE", -od * 0.22, pcd * 0.28, max(3.0, txt_h - 1.0), f"{record['dn']} KERF+{0.5*kerf_val:.3f}"))
    lines.extend(_text("TEXT", -od * 0.52, -od * 0.57, txt_h, f"{record['dn']} {std} {p_cls}"))
    lines.extend(_text(
        "TEXT", -od * 0.52, -od * 0.57 - txt_h * 1.5, txt_h * 0.85,
        f"OD={od:.1f}mm PCD={pcd:.1f}mm {bolt_count}x{bolt_hole:.1f}mm THK={float(record.get('thickness_mm', 20.0)):.1f}mm",
    ))
    lines.extend(["0", "ENDSEC", "0", "EOF"])
    return "\n".join(lines) + "\n"


def generate_coil_dxf(spec: Dict[str, Any]) -> str:
    """Generate a strict 1:1 mm AutoCAD R12 (AC1009) 2D envelope confirmation DXF for a finned-tube coil."""
    g = _coil_geom(spec)
    fl, fh, rows, pt, od, casing_depth, header_w = g["fl"], g["fh"], int(g["rows"]), g["pt"], g["od"], g["depth"], g["header_w"]

    min_x, min_y = -header_w - 60.0, -80.0
    max_x, max_y = fl + header_w + casing_depth + 160.0, fh + 100.0

    lines: List[str] = []
    lines.extend(_dxf_header(min_x, min_y, max_x, max_y))
    lines.extend(_dxf_tables([
        ("CASING", 7, "CONTINUOUS"),
        ("TUBES", 3, "CONTINUOUS"),
        ("HEADERS", 4, "CONTINUOUS"),
        ("CENTERLINES", 8, "DASHDOT"),
        ("BEND_LINE", 5, "DASHDOT"),
        ("ENGRAVE", 6, "CONTINUOUS"),
        ("TEXT", 2, "CONTINUOUS"),
    ]))
    lines.extend(_dxf_blocks())
    lines.extend(["0", "SECTION", "2", "ENTITIES"])

    lines.extend(_line("CASING", 0.0, 0.0, fl, 0.0))
    lines.extend(_line("CASING", fl, 0.0, fl, fh))
    lines.extend(_line("CASING", fl, fh, 0.0, fh))
    lines.extend(_line("CASING", 0.0, fh, 0.0, 0.0))

    lines.extend(_line("HEADERS", -header_w, 0.0, 0.0, 0.0))
    lines.extend(_line("HEADERS", -header_w, 0.0, -header_w, fh))
    lines.extend(_line("HEADERS", -header_w, fh, 0.0, fh))
    lines.extend(_line("HEADERS", fl, 0.0, fl + header_w, 0.0))
    lines.extend(_line("HEADERS", fl + header_w, 0.0, fl + header_w, fh))
    lines.extend(_line("HEADERS", fl + header_w, fh, fl, fh))

    n_tubes = max(1, int(math.floor((fh + 1e-6) / pt)))
    for i in range(n_tubes):
        y = (i + 0.5) * (fh / n_tubes)
        lines.extend(_line("TUBES", 0.0, y, fl, y))

    sx = fl + header_w + 80.0
    lines.extend(_line("CASING", sx, 0.0, sx + casing_depth, 0.0))
    lines.extend(_line("CASING", sx + casing_depth, 0.0, sx + casing_depth, fh))
    lines.extend(_line("CASING", sx + casing_depth, fh, sx, fh))
    lines.extend(_line("CASING", sx, fh, sx, 0.0))

    # 折弯线与激光刻字标记严格保留在外轮廓包络框内，确保 CAM 几何校验精度
    bend_mat = str(spec.get("casing_material", "304"))
    bend_thk = float(spec.get("channel_thk_mm", 3.0))
    bend_info = calc_sheet_metal_bend_allowance(bend_thk, material=bend_mat)
    bend_inset_y = min(22.0, fh * 0.12)
    bend_inset_x = min(22.0, casing_depth * 0.18)
    lines.extend(_line("BEND_LINE", 0.0, bend_inset_y, fl, bend_inset_y))
    lines.extend(_line("BEND_LINE", 0.0, fh - bend_inset_y, fl, fh - bend_inset_y))
    lines.extend(_line("BEND_LINE", sx + bend_inset_x, 0.0, sx + bend_inset_x, fh))
    lines.extend(_line("BEND_LINE", sx + casing_depth - bend_inset_x, 0.0, sx + casing_depth - bend_inset_x, fh))

    ax0 = sx + 0.2 * casing_depth
    ax1 = sx + 0.8 * casing_depth
    ay = 0.5 * fh
    lines.extend(_line("ENGRAVE", ax0, ay, ax1, ay))
    lines.extend(_line("ENGRAVE", ax1 - 10.0, ay + 6.0, ax1, ay))
    lines.extend(_line("ENGRAVE", ax1 - 10.0, ay - 6.0, ax1, ay))
    lines.extend(_text(
        "ENGRAVE",
        max(15.0, fl * 0.04),
        max(8.0, bend_inset_y + 6.0),
        12.0,
        f"BEND K={bend_info['k_factor']:.2f} BA={bend_info['bend_allowance_mm']:.2f} BD={bend_info['bend_deduction_mm']:.2f} KERF={bend_info['laser_kerf_mm']:.2f}mm",
    ))

    row_pitch = pt * 0.8660254
    start_x = sx + (casing_depth - (rows - 1) * row_pitch) / 2.0
    for r in range(rows):
        cx = start_x + r * row_pitch
        for i in range(n_tubes):
            cy = (i + 0.5) * (fh / n_tubes) + (0.25 * pt if (r % 2 == 1 and n_tubes > 1) else 0.0)
            if 0.5 * od < cy < fh - 0.5 * od:
                lines.extend(_circle("TUBES", cx, cy, od / 2.0))

    lines.extend(_text("TEXT", 0.0, fh + 28.0, 22.0,
                       f"OPEN-HX-STUDIO COIL {fl:.0f}x{fh:.0f}x{casing_depth:.0f}mm ({rows}R)"))
    lines.extend(_text("TEXT", 0.0, -42.0, 16.0,
                       f"TUBES={n_tubes*rows} OD={od:.1f}mm PT={pt:.1f}mm"))
    lines.extend(["0", "ENDSEC", "0", "EOF"])
    return "\n".join(lines) + "\n"


def validate_r12_dxf(dxf_text: str) -> Dict[str, Any]:
    """Strictly validate AutoCAD R12 (AC1009) ASCII syntax, HEADER/TABLES/LAYER-0/BLOCKS/ENTITIES compliance."""
    lines = dxf_text.splitlines()
    errors: List[str] = []

    if not dxf_text.isascii():
        errors.append("Non-ASCII bytes detected in R12 DXF.")
    if len(lines) < 20 or len(lines) % 2 != 0:
        errors.append("DXF must have an even number of group-code/value lines (>= 20).")
    if len(lines) < 2 or lines[-2].strip() != "0" or lines[-1].strip() != "EOF":
        errors.append("Missing 0/EOF marker at end of DXF.")

    if "$INSUNITS" in dxf_text:
        errors.append("Forbidden R2000+ $INSUNITS tag detected.")
    if "AcDb" in dxf_text:
        errors.append("Forbidden R2000+ AcDb subclass marker detected.")
    if "NaN" in dxf_text or "Infinity" in dxf_text or "nan" in [l.strip().lower() for l in lines]:
        errors.append("Non-finite coordinate (NaN/Infinity) detected in DXF.")

    pairs = [(lines[i].strip(), lines[i + 1].strip()) for i in range(0, len(lines) - 1, 2)]
    sections = [val for code, val in pairs if code == "2"]
    for req_sec in ("HEADER", "TABLES", "BLOCKS", "ENTITIES"):
        if req_sec not in sections:
            errors.append(f"Missing required {req_sec} section.")

    header_vars = {val for code, val in pairs if code == "9"}
    for req_var in ("$ACADVER", "$MEASUREMENT", "$LUNITS", "$EXTMIN", "$EXTMAX"):
        if req_var not in header_vars:
            errors.append(f"Missing required HEADER variable {req_var}.")
    if ("1", "AC1009") not in pairs:
        errors.append("Missing $ACADVER AC1009.")

    if ("0", "ENDBLK") in pairs:
        errors.append("Forbidden orphan ENDBLK in empty BLOCKS section.")

    # Check TABLES -> LTYPE & LAYER contains "0"
    in_layer_table = False
    layer_names: List[str] = []
    has_ltype = False
    for idx, (code, val) in enumerate(pairs):
        if code == "2" and val == "LTYPE":
            has_ltype = True
        if code == "2" and val == "LAYER":
            in_layer_table = True
        elif in_layer_table and code == "0" and val == "ENDTAB":
            in_layer_table = False
        elif in_layer_table and code == "0" and val == "LAYER":
            if idx + 1 < len(pairs) and pairs[idx + 1][0] == "2":
                layer_names.append(pairs[idx + 1][1])

    if not has_ltype:
        errors.append("Missing LTYPE table in TABLES section.")
    if "0" not in layer_names:
        errors.append("Missing required default layer '0' in LAYER table.")

    return {"valid": len(errors) == 0, "errors": errors, "line_count": len(lines)}


def _tri_normal(p1: Tuple[float, float, float], p2: Tuple[float, float, float], p3: Tuple[float, float, float]) -> Tuple[float, float, float]:
    ux, uy, uz = p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2]
    vx, vy, vz = p3[0] - p1[0], p3[1] - p1[1], p3[2] - p1[2]
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    mag = math.sqrt(nx * nx + ny * ny + nz * nz)
    if mag < 1e-12:
        return (0.0, 0.0, 1.0)
    return (nx / mag + 0.0, ny / mag + 0.0, nz / mag + 0.0)


def _append_box_tris(
    tris: List[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]],
    x0: float, y0: float, z0: float, x1: float, y1: float, z1: float,
) -> None:
    v = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    faces = [
        (0, 2, 1), (0, 3, 2),
        (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4),
        (2, 3, 7), (2, 7, 6),
        (1, 2, 6), (1, 6, 5),
        (3, 0, 4), (3, 4, 7),
    ]
    for a, b, c in faces:
        tris.append((v[a], v[b], v[c]))


def _append_annulus_tris(
    tris: List[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]],
    r_inner: float, r_outer: float, z0: float, z1: float, segments: int = 48,
) -> None:
    bi, bo, ti, to = [], [], [], []
    for k in range(segments):
        ang = 2.0 * math.pi * k / segments
        ca, sa = math.cos(ang), math.sin(ang)
        bi.append((r_inner * ca, r_inner * sa, z0))
        bo.append((r_outer * ca, r_outer * sa, z0))
        ti.append((r_inner * ca, r_inner * sa, z1))
        to.append((r_outer * ca, r_outer * sa, z1))

    for k in range(segments):
        kn = (k + 1) % segments
        tris.append((ti[k], to[k], to[kn]))
        tris.append((ti[k], to[kn], ti[kn]))
        tris.append((bo[k], bi[k], bi[kn]))
        tris.append((bo[k], bi[kn], bo[kn]))
        tris.append((bo[k], bo[kn], to[kn]))
        tris.append((bo[k], to[kn], to[k]))
        tris.append((ti[k], ti[kn], bi[kn]))
        tris.append((ti[k], bi[kn], bi[k]))


def _append_bolted_flange_tris(
    tris: List[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]],
    r_inner: float, r_outer: float, r_pcd: float, r_hole: float, bolt_count: int, z0: float, z1: float,
) -> None:
    """Exact 2-manifold watertight bolted flange mesh via N-sector polar decomposition around each bolt hole."""
    # Check non-overlapping radial & circumferential clearance; fallback to annulus only if degenerate custom bore
    min_chord_half = r_pcd * math.sin(math.pi / bolt_count)
    if not (r_inner + 0.5 < r_pcd - r_hole and r_pcd + r_hole < r_outer - 0.5 and r_hole < min_chord_half - 0.5):
        _append_annulus_tris(tris, r_inner, r_outer, z0, z1, segments=48)
        return

    # 4 subdivisions per side => 16 vertices per sector perimeter & 16 around each bolt hole
    sub = 4
    m_pts = 4 * sub
    # Precompute shared radial seam angles so adjacent sectors share bitwise-identical seam coordinates
    seam_angles = [2.0 * math.pi * k / bolt_count for k in range(bolt_count)]
    radial_steps = [r_inner + (s / sub) * (r_outer - r_inner) for s in range(sub + 1)]

    def _pt(r: float, ang: float, z: float) -> Tuple[float, float, float]:
        return (round(r * math.cos(ang), 4) + 0.0, round(r * math.sin(ang), 4) + 0.0, round(z, 4) + 0.0)

    for k in range(bolt_count):
        k_next = (k + 1) % bolt_count
        a0 = seam_angles[k]
        a1 = seam_angles[k_next] if k_next != 0 else 2.0 * math.pi
        a_mid = 0.5 * (a0 + a1)
        hcx = r_pcd * math.cos(a_mid)
        hcy = r_pcd * math.sin(a_mid)

        # Build 16 CCW sector perimeter points: outer arc (0..3), right seam (4..7), inner arc (8..11), left seam (12..15)
        o_bot: List[Tuple[float, float, float]] = []
        o_top: List[Tuple[float, float, float]] = []

        # 0..3: outer arc from a0 to a1 (exclusive of a1)
        for s in range(sub):
            ang = a0 if s == 0 else a0 + (s / sub) * (a1 - a0)
            o_bot.append(_pt(r_outer, ang, z0))
            o_top.append(_pt(r_outer, ang, z1))
        # 4..7: right seam at seam_angles[k_next] from r_outer down to r_inner (exclusive of r_inner)
        ang_r = seam_angles[k_next]
        for s in range(sub, 0, -1):
            o_bot.append(_pt(radial_steps[s], ang_r, z0))
            o_top.append(_pt(radial_steps[s], ang_r, z1))
        # 8..11: inner arc from a1 down to a0 (exclusive of a0)
        for s in range(sub):
            ang = ang_r if s == 0 else a1 - (s / sub) * (a1 - a0)
            o_bot.append(_pt(r_inner, ang, z0))
            o_top.append(_pt(r_inner, ang, z1))
        # 12..15: left seam at seam_angles[k] from r_inner up to r_outer (exclusive of r_outer)
        ang_l = seam_angles[k]
        for s in range(0, sub):
            o_bot.append(_pt(radial_steps[s], ang_l, z0))
            o_top.append(_pt(radial_steps[s], ang_l, z1))

        # 16 CCW points around bolt hole aligned with outer-mid at index 2 (angle = a_mid)
        h_bot: List[Tuple[float, float, float]] = []
        h_top: List[Tuple[float, float, float]] = []
        for j in range(m_pts):
            phi = a_mid + ((j - 2) * 2.0 * math.pi) / m_pts
            hx = round(hcx + r_hole * math.cos(phi), 4) + 0.0
            hy = round(hcy + r_hole * math.sin(phi), 4) + 0.0
            h_bot.append((hx, hy, round(z0, 4) + 0.0))
            h_top.append((hx, hy, round(z1, 4) + 0.0))

        for j in range(m_pts):
            jn = (j + 1) % m_pts
            # Top face (+Z normal): (h_top[j], o_top[j], o_top[jn], h_top[jn])
            tris.append((h_top[j], o_top[j], o_top[jn]))
            tris.append((h_top[j], o_top[jn], h_top[jn]))
            # Bottom face (-Z normal): reverse orientation
            tris.append((o_bot[j], h_bot[j], h_bot[jn]))
            tris.append((o_bot[j], h_bot[jn], o_bot[jn]))
            # Bolt-hole inner cylinder wall (normal pointing inward toward hole center)
            tris.append((h_bot[j], h_top[j], h_top[jn]))
            tris.append((h_bot[j], h_top[jn], h_bot[jn]))

            # Outer rim wall (j=0..sub-1) and inner bore wall (j=2*sub..3*sub-1); radial seams cancel with neighbors
            if (0 <= j < sub) or (2 * sub <= j < 3 * sub):
                tris.append((o_bot[j], o_bot[jn], o_top[jn]))
                tris.append((o_bot[j], o_top[jn], o_top[j]))


def _fmt_zero(val: float, digits: int) -> str:
    v = 0.0 if abs(val) < 0.5 * (10.0 ** (-digits)) else val
    return f"{v + 0.0:.{digits}f}"


def _format_ascii_stl(name: str, tris: List[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]]) -> str:
    out = [f"solid {name}"]
    for p1, p2, p3 in tris:
        nx, ny, nz = _tri_normal(p1, p2, p3)
        out.append(f"  facet normal {_fmt_zero(nx, 6)} {_fmt_zero(ny, 6)} {_fmt_zero(nz, 6)}")
        out.append("    outer loop")
        out.append(f"      vertex {_fmt_zero(p1[0], 4)} {_fmt_zero(p1[1], 4)} {_fmt_zero(p1[2], 4)}")
        out.append(f"      vertex {_fmt_zero(p2[0], 4)} {_fmt_zero(p2[1], 4)} {_fmt_zero(p2[2], 4)}")
        out.append(f"      vertex {_fmt_zero(p3[0], 4)} {_fmt_zero(p3[1], 4)} {_fmt_zero(p3[2], 4)}")
        out.append("    endloop")
        out.append("  endfacet")
    out.append(f"endsolid {name}")
    return "\n".join(out) + "\n"


def generate_flange_stl(record: Dict[str, Any], thickness_mm: Optional[float] = None, bore_mm: Optional[float] = None) -> str:
    """Generate a watertight 2-manifold 3D ASCII STL solid for a standard flange with actual drilled bolt holes."""
    dn_mm = _pos_float(record["dn_mm"], "dn_mm")
    bore = _pos_float(bore_mm, "bore_mm") if bore_mm is not None else dn_mm
    od = _pos_float(record["od_mm"], "od_mm")
    pcd = _pos_float(record["pcd_mm"], "pcd_mm")
    bolt_count = _pos_int(record["bolt_count"], "bolt_count", min_val=3)
    bolt_hole = _pos_float(record["bolt_hole_mm"], "bolt_hole_mm")
    thk = _pos_float(thickness_mm if thickness_mm is not None else record.get("thickness_mm", 20.0), "thickness_mm")
    if bore >= od:
        raise ValueError("bore_mm must be < od_mm.")

    tris: List[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]] = []
    _append_bolted_flange_tris(tris, bore / 2.0, od / 2.0, pcd / 2.0, bolt_hole / 2.0, bolt_count, 0.0, thk)
    return _format_ascii_stl(f"flange_{record['dn']}", tris)


def generate_coil_stl(spec: Dict[str, Any]) -> str:
    """Generate a watertight 2-manifold 3D ASCII STL assembly (core, unified headers, mounting channels) in mm."""
    g = _coil_geom(spec)
    fl, fh, depth, hdr_w = g["fl"], g["fh"], g["depth"], g["header_w"]

    tris: List[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]] = []
    _append_box_tris(tris, 0.0, 0.0, 0.0, fl, fh, depth)
    _append_box_tris(tris, -hdr_w - 1.0, 10.0, 10.0, -1.0, fh - 10.0, depth - 10.0)
    _append_box_tris(tris, fl + 1.0, 10.0, 10.0, fl + hdr_w + 1.0, fh - 10.0, depth - 10.0)
    _append_box_tris(tris, 0.0, fh + 1.0, 0.0, fl, fh + 25.0, depth)
    _append_box_tris(tris, 0.0, -25.0, 0.0, fl, -1.0, depth)
    return _format_ascii_stl("open_hx_coil", tris)


def check_stl_watertight(stl_text: str) -> Dict[str, Any]:
    """Strictly verify 2-manifold closed watertightness: every undirected edge shared by exactly 1 forward + 1 reverse face, zero degenerate faces, positive signed volume."""
    verts: List[Tuple[str, str, str]] = []
    fverts: List[Tuple[float, float, float]] = []
    for line in stl_text.splitlines():
        s = line.strip()
        if s.startswith("vertex "):
            parts = s.split()
            if len(parts) != 4:
                return {"watertight": False, "triangles": 0, "unmatched_edges": -1, "non_manifold_edges": -1, "degenerate_faces": -1, "signed_volume_mm3": 0.0}
            verts.append((parts[1], parts[2], parts[3]))
            fverts.append((float(parts[1]), float(parts[2]), float(parts[3])))
    if len(verts) % 3 != 0 or len(verts) == 0:
        return {"watertight": False, "triangles": 0, "unmatched_edges": -1, "non_manifold_edges": -1, "degenerate_faces": -1, "signed_volume_mm3": 0.0}

    edge_counts: Dict[Tuple[Tuple[str, str, str], Tuple[str, str, str]], List[int]] = {}
    degenerate = 0
    signed_vol6 = 0.0

    for i in range(0, len(verts), 3):
        a, b, c = verts[i], verts[i + 1], verts[i + 2]
        fa, fb, fc = fverts[i], fverts[i + 1], fverts[i + 2]
        ux, uy, uz = fb[0] - fa[0], fb[1] - fa[1], fb[2] - fa[2]
        vx, vy, vz = fc[0] - fa[0], fc[1] - fa[1], fc[2] - fa[2]
        cx, cy, cz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        if math.sqrt(cx * cx + cy * cy + cz * cz) < 1e-10:
            degenerate += 1
        signed_vol6 += fa[0] * (fb[1] * fc[2] - fb[2] * fc[1]) - fa[1] * (fb[0] * fc[2] - fb[2] * fc[0]) + fa[2] * (fb[0] * fc[1] - fb[1] * fc[0])

        for u, v in ((a, b), (b, c), (c, a)):
            if u < v:
                rec = edge_counts.get((u, v))
                if rec is None:
                    edge_counts[(u, v)] = [1, 0]
                else:
                    rec[0] += 1
            else:
                rec = edge_counts.get((v, u))
                if rec is None:
                    edge_counts[(v, u)] = [0, 1]
                else:
                    rec[1] += 1

    unmatched = sum(1 for pos, neg in edge_counts.values() if pos != neg)
    non_manifold = sum(1 for pos, neg in edge_counts.values() if not (pos == 1 and neg == 1))
    vol = signed_vol6 / 6.0
    is_valid = (unmatched == 0) and (non_manifold == 0) and (degenerate == 0) and (vol > 0.0)
    return {
        "watertight": is_valid,
        "triangles": len(verts) // 3,
        "unmatched_edges": unmatched,
        "non_manifold_edges": non_manifold,
        "degenerate_faces": degenerate,
        "signed_volume_mm3": round(vol, 2),
    }


def generate_coil_scad(spec: Dict[str, Any], flange_record: Optional[Dict[str, Any]] = None) -> str:
    """Generate a parametric OpenSCAD (.scad) script matching unified DXF/STL coil and flange geometry."""
    g = _coil_geom(spec)
    fl, fh, rows, pt, od, fod, fp, depth, hdr_w = (
        g["fl"], g["fh"], int(g["rows"]), g["pt"], g["od"], g["fod"], g["fp"], g["depth"], g["header_w"],
    )
    f_od = float(flange_record["od_mm"]) if flange_record else 220.0
    f_pcd = float(flange_record["pcd_mm"]) if flange_record else 180.0
    f_dn = float(flange_record["dn_mm"]) if flange_record else 100.0
    f_bolts = int(flange_record["bolt_count"]) if flange_record else 8
    f_hole = float(flange_record["bolt_hole_mm"]) if flange_record else 18.0
    f_thk = float(flange_record.get("thickness_mm", 20.0)) if flange_record else 20.0

    return (
        "// Parametric Finned-Tube Heat Exchanger Assembly - OpenHX-Studio\n"
        f"finned_length = {fl:.1f};\n"
        f"finned_height = {fh:.1f};\n"
        f"coil_depth = {depth:.1f};\n"
        f"header_width = {hdr_w:.1f};\n"
        f"rows = {rows};\n"
        f"tube_pitch = {pt:.1f};\n"
        f"tube_od = {od:.1f};\n"
        f"fin_od = {fod:.1f};\n"
        f"fin_pitch = {fp:.2f};\n"
        f"flange_od = {f_od:.1f};\n"
        f"flange_pcd = {f_pcd:.1f};\n"
        f"flange_bore = {f_dn:.1f};\n"
        f"flange_bolts = {f_bolts};\n"
        f"flange_hole = {f_hole:.1f};\n"
        f"flange_thickness = {f_thk:.1f};\n\n"
        "module flange_ring() {\n"
        "  difference() {\n"
        "    cylinder(h=flange_thickness, d=flange_od, $fn=48);\n"
        "    translate([0,0,-1]) cylinder(h=flange_thickness+2, d=flange_bore, $fn=48);\n"
        "    for (i = [0:flange_bolts-1]) {\n"
        "      ang = (i + 0.5) * 360 / flange_bolts;\n"
        "      translate([0.5*flange_pcd*cos(ang), 0.5*flange_pcd*sin(ang), -1])\n"
        "        cylinder(h=flange_thickness+2, d=flange_hole, $fn=24);\n"
        "    }\n"
        "  }\n"
        "}\n\n"
        "module coil_assembly() {\n"
        "  cube([finned_length, finned_height, coil_depth]);\n"
        "  translate([-header_width, 10, 10]) cube([header_width, finned_height-20, coil_depth-20]);\n"
        "  translate([finned_length, 10, 10]) cube([header_width, finned_height-20, coil_depth-20]);\n"
        "  translate([-header_width, finned_height*0.75, coil_depth*0.5]) rotate([0,-90,0]) flange_ring();\n"
        "  translate([-header_width, finned_height*0.25, coil_depth*0.5]) rotate([0,-90,0]) flange_ring();\n"
        "}\n\n"
        "coil_assembly();\n"
    )


def generate_confirmation_svg(spec: Dict[str, Any], summary: Optional[Dict[str, Any]] = None) -> str:
    """Generate a printable A4 landscape SVG 2D confirmation drawing (1122x793 viewBox)."""
    g = _coil_geom(spec)
    fl, fh, rows, pt, od, depth = g["fl"], g["fh"], int(g["rows"]), g["pt"], g["od"], g["depth"]
    duty = summary.get("total_duty_kw", "-") if summary else "-"
    mass = summary.get("bare_core_mass_kg", "-") if summary else "-"
    flange = summary.get("flange_label", "EN 1092-1 DN100 PN16") if summary else "EN 1092-1 DN100 PN16"

    scale = min(560.0 / max(fl, 100.0), 380.0 / max(fh, 100.0))
    w_px = fl * scale
    h_px = fh * scale
    x0 = 120.0
    y0 = 110.0
    d_px = min(210.0, max(50.0, depth * scale))
    sx0 = x0 + w_px + 90.0

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1122 793">\n'
        '  <rect width="1122" height="793" fill="#ffffff"/>\n'
        '  <rect x="24" y="24" width="1074" height="745" fill="none" stroke="#0f172a" stroke-width="2"/>\n'
        '  <text x="44" y="58" font-family="monospace" font-size="18" font-weight="bold" fill="#0f172a">'
        '2D CONFIRMATION DRAWING (PRELIMINARY) - OPEN-HX-STUDIO</text>\n'
        f'  <rect x="{x0:.1f}" y="{y0:.1f}" width="{w_px:.1f}" height="{h_px:.1f}" fill="#f8fafc" stroke="#0f172a" stroke-width="2"/>\n'
        f'  <rect x="{x0-28:.1f}" y="{y0:.1f}" width="28" height="{h_px:.1f}" fill="#e2e8f0" stroke="#0f172a" stroke-width="1.5"/>\n'
        f'  <rect x="{x0+w_px:.1f}" y="{y0:.1f}" width="28" height="{h_px:.1f}" fill="#e2e8f0" stroke="#0f172a" stroke-width="1.5"/>\n'
        f'  <rect x="{sx0:.1f}" y="{y0:.1f}" width="{d_px:.1f}" height="{h_px:.1f}" fill="#f8fafc" stroke="#0f172a" stroke-width="2"/>\n'
        f'  <text x="{x0 + w_px*0.35:.1f}" y="{y0 + h_px + 30:.1f}" font-family="monospace" font-size="14" fill="#0f172a">A (Length) = {fl:.0f} mm</text>\n'
        f'  <text x="{x0 - 85:.1f}" y="{y0 + h_px*0.5:.1f}" font-family="monospace" font-size="14" fill="#0f172a">B={fh:.0f}</text>\n'
        f'  <text x="{sx0:.1f}" y="{y0 + h_px + 30:.1f}" font-family="monospace" font-size="14" fill="#0f172a">C (Depth) = {depth:.0f} mm ({rows}R)</text>\n'
        '  <rect x="44" y="610" width="1034" height="135" fill="#f8fafc" stroke="#0f172a" stroke-width="1.5"/>\n'
        f'  <text x="64" y="642" font-family="monospace" font-size="14" fill="#0f172a">Envelope: {fl:.0f} x {fh:.0f} x {depth:.0f} mm | Duty: {duty} kW | Bare Core Mass: {mass} kg</text>\n'
        f'  <text x="64" y="672" font-family="monospace" font-size="14" fill="#0f172a">Nozzle Flange: {flange} | Tube OD/Pt: {od:.1f} / {pt:.1f} mm</text>\n'
        '  <text x="64" y="704" font-family="monospace" font-size="12" fill="#475569">Generated by OpenHX-Studio - Equipment Engineering &amp; Fabrication Only</text>\n'
        '</svg>\n'
    )


def generate_datasheet_json(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def generate_datasheet_csv(flat_rows: Iterable[Tuple[str, Any, str]]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["parameter", "value", "unit"])
    for param, val, unit in flat_rows:
        writer.writerow([param, val, unit])
    return buf.getvalue()
