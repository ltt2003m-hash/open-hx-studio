"""Real-time CAD exporters for AutoCAD R12 (AC1009) DXF, watertight ASCII STL, OpenSCAD, A4 SVG, and CSV/JSON."""

from __future__ import annotations

import csv
import io
import json
import math
from typing import Any, Dict, Iterable, List, Optional, Tuple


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
        "70", str(len(layers)),
    ]
    for name, color, ltype in layers:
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
    """Generate a 1:1 mm AutoCAD R12 (AC1009) ASCII DXF drawing for a flange record."""
    dn_mm = float(record["dn_mm"])
    bore = float(bore_mm) if bore_mm is not None else dn_mm
    od = float(record["od_mm"])
    pcd = float(record["pcd_mm"])
    bolt_count = int(record["bolt_count"])
    bolt_hole = float(record["bolt_hole_mm"])
    std = str(record["standard"])
    p_cls = str(record["pressure_class"])

    half_span = od * 0.65
    lines: List[str] = []
    lines.extend(_dxf_header(-half_span, -half_span, half_span, half_span))
    lines.extend(_dxf_tables([
        ("OUTLINE", 7, "CONTINUOUS"),
        ("PCD", 1, "DASHDOT"),
        ("BOLT_HOLES", 3, "CONTINUOUS"),
        ("BORE", 4, "CONTINUOUS"),
        ("CENTERLINES", 8, "DASHDOT"),
        ("TEXT", 2, "CONTINUOUS"),
    ]))
    lines.extend(_dxf_blocks())
    lines.extend(["0", "SECTION", "2", "ENTITIES"])

    lines.extend(_circle("OUTLINE", 0.0, 0.0, od / 2.0))
    lines.extend(_circle("BORE", 0.0, 0.0, bore / 2.0))
    lines.extend(_circle("PCD", 0.0, 0.0, pcd / 2.0))
    lines.extend(_line("CENTERLINES", -half_span * 0.88, 0.0, half_span * 0.88, 0.0))
    lines.extend(_line("CENTERLINES", 0.0, -half_span * 0.88, 0.0, half_span * 0.88))

    for i in range(bolt_count):
        ang = 2.0 * math.pi * (i + 0.5) / bolt_count
        bx = 0.5 * pcd * math.cos(ang)
        by = 0.5 * pcd * math.sin(ang)
        lines.extend(_circle("BOLT_HOLES", bx, by, bolt_hole / 2.0))

    txt_h = max(3.5, round(od * 0.025, 1))
    lines.extend(_text("TEXT", -od * 0.52, -od * 0.57, txt_h, f"{record['dn']} {std} {p_cls}"))
    lines.extend(_text("TEXT", -od * 0.52, -od * 0.57 - txt_h * 1.5, txt_h * 0.85,
                       f"OD={od:.1f}mm PCD={pcd:.1f}mm {bolt_count}x{bolt_hole:.1f}mm"))
    lines.extend(["0", "ENDSEC", "0", "EOF"])
    return "\n".join(lines) + "\n"


def generate_coil_dxf(spec: Dict[str, Any]) -> str:
    """Generate a 1:1 mm AutoCAD R12 (AC1009) 2D envelope confirmation DXF for a finned-tube coil."""
    fl = float(spec.get("finned_length_mm", 1200.0))
    fh = float(spec.get("finned_height_mm", 800.0))
    rows = int(spec.get("rows", 4))
    pt = float(spec.get("tube_pitch_mm", 50.0))
    od = float(spec.get("tube_od_mm", 21.3))
    casing_depth = max(120.0, rows * pt * 0.866 + 80.0)
    header_w = max(80.0, od * 3.0)

    min_x, min_y = -header_w - 60.0, -80.0
    max_x, max_y = fl + header_w + casing_depth + 120.0, fh + 100.0

    lines: List[str] = []
    lines.extend(_dxf_header(min_x, min_y, max_x, max_y))
    lines.extend(_dxf_tables([
        ("CASING", 7, "CONTINUOUS"),
        ("TUBES", 3, "CONTINUOUS"),
        ("HEADERS", 4, "CONTINUOUS"),
        ("CENTERLINES", 8, "DASHDOT"),
        ("TEXT", 2, "CONTINUOUS"),
    ]))
    lines.extend(_dxf_blocks())
    lines.extend(["0", "SECTION", "2", "ENTITIES"])

    # Front elevation rectangle (finned core A x B)
    lines.extend(_line("CASING", 0.0, 0.0, fl, 0.0))
    lines.extend(_line("CASING", fl, 0.0, fl, fh))
    lines.extend(_line("CASING", fl, fh, 0.0, fh))
    lines.extend(_line("CASING", 0.0, fh, 0.0, 0.0))

    # Left & right headers
    lines.extend(_line("HEADERS", -header_w, 0.0, 0.0, 0.0))
    lines.extend(_line("HEADERS", -header_w, 0.0, -header_w, fh))
    lines.extend(_line("HEADERS", -header_w, fh, 0.0, fh))
    lines.extend(_line("HEADERS", fl, 0.0, fl + header_w, 0.0))
    lines.extend(_line("HEADERS", fl + header_w, 0.0, fl + header_w, fh))
    lines.extend(_line("HEADERS", fl + header_w, fh, fl, fh))

    # Tube rows in front view
    n_tubes = max(1, int(math.floor((fh + 1e-6) / pt)))
    for i in range(n_tubes):
        y = (i + 0.5) * (fh / n_tubes)
        lines.extend(_line("TUBES", 0.0, y, fl, y))

    # Side section view offset to the right
    sx = fl + header_w + 80.0
    lines.extend(_line("CASING", sx, 0.0, sx + casing_depth, 0.0))
    lines.extend(_line("CASING", sx + casing_depth, 0.0, sx + casing_depth, fh))
    lines.extend(_line("CASING", sx + casing_depth, fh, sx, fh))
    lines.extend(_line("CASING", sx, fh, sx, 0.0))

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
    """Validate strict AutoCAD R12 (AC1009) syntax compliance."""
    lines = dxf_text.splitlines()
    errors: List[str] = []
    if len(lines) < 20 or lines[-1].strip() != "EOF":
        errors.append("Missing EOF marker at end of DXF.")
    if "AC1009" not in lines:
        errors.append("Missing $ACADVER AC1009.")
    if "$INSUNITS" in dxf_text:
        errors.append("Forbidden R2000+ $INSUNITS tag detected.")
    if "AcDb" in dxf_text:
        errors.append("Forbidden R2000+ AcDb subclass marker detected.")
    if "ENDBLK" in lines:
        errors.append("Forbidden orphan ENDBLK in empty BLOCKS section.")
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


def _append_box_tris(tris: List[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]],
                     x0: float, y0: float, z0: float, x1: float, y1: float, z1: float) -> None:
    v = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    faces = [
        (0, 2, 1), (0, 3, 2),  # -Z
        (4, 5, 6), (4, 6, 7),  # +Z
        (0, 1, 5), (0, 5, 4),  # -Y
        (2, 3, 7), (2, 7, 6),  # +Y
        (1, 2, 6), (1, 6, 5),  # +X
        (3, 0, 4), (3, 4, 7),  # -X
    ]
    for a, b, c in faces:
        tris.append((v[a], v[b], v[c]))


def _append_annulus_tris(
    tris: List[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]],
    r_inner: float,
    r_outer: float,
    z0: float,
    z1: float,
    segments: int = 48,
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
        # Top (+Z)
        tris.append((ti[k], to[k], to[kn]))
        tris.append((ti[k], to[kn], ti[kn]))
        # Bottom (-Z)
        tris.append((bo[k], bi[k], bi[kn]))
        tris.append((bo[k], bi[kn], bo[kn]))
        # Outer wall
        tris.append((bo[k], bo[kn], to[kn]))
        tris.append((bo[k], to[kn], to[k]))
        # Inner bore wall
        tris.append((ti[k], ti[kn], bi[kn]))
        tris.append((ti[k], bi[kn], bi[k]))


def _format_ascii_stl(name: str, tris: List[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]]) -> str:
    out = [f"solid {name}"]
    for p1, p2, p3 in tris:
        nx, ny, nz = _tri_normal(p1, p2, p3)
        out.append(f"  facet normal {nx:.6f} {ny:.6f} {nz:.6f}")
        out.append("    outer loop")
        out.append(f"      vertex {p1[0]:.4f} {p1[1]:.4f} {p1[2]:.4f}")
        out.append(f"      vertex {p2[0]:.4f} {p2[1]:.4f} {p2[2]:.4f}")
        out.append(f"      vertex {p3[0]:.4f} {p3[1]:.4f} {p3[2]:.4f}")
        out.append("    endloop")
        out.append("  endfacet")
    out.append(f"endsolid {name}")
    return "\n".join(out) + "\n"


def generate_flange_stl(record: Dict[str, Any], thickness_mm: float = 22.0, bore_mm: Optional[float] = None) -> str:
    """Generate a watertight 3D ASCII STL solid for a standard flange ring."""
    dn_mm = float(record["dn_mm"])
    bore = float(bore_mm) if bore_mm is not None else dn_mm
    od = float(record["od_mm"])
    tris: List[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]] = []
    _append_annulus_tris(tris, bore / 2.0, od / 2.0, 0.0, thickness_mm, segments=48)
    return _format_ascii_stl(f"flange_{record['dn']}", tris)


def generate_coil_stl(spec: Dict[str, Any]) -> str:
    """Generate a watertight 3D ASCII STL assembly (casing plates, core envelope, headers, flanges) in mm."""
    fl = float(spec.get("finned_length_mm", 1200.0))
    fh = float(spec.get("finned_height_mm", 800.0))
    rows = int(spec.get("rows", 4))
    pt = float(spec.get("tube_pitch_mm", 50.0))
    od = float(spec.get("tube_od_mm", 21.3))
    depth = max(120.0, rows * pt * 0.866 + 80.0)
    hdr_w = max(60.0, od * 2.5)

    tris: List[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]] = []
    # Main finned core block (disjoint watertight prism)
    _append_box_tris(tris, 0.0, 0.0, 0.0, fl, fh, depth)
    # Left & right headers (1 mm clearance so shells stay cleanly disjoint & watertight)
    _append_box_tris(tris, -hdr_w - 1.0, 10.0, 10.0, -1.0, fh - 10.0, depth - 10.0)
    _append_box_tris(tris, fl + 1.0, 10.0, 10.0, fl + hdr_w + 1.0, fh - 10.0, depth - 10.0)
    # Top & bottom mounting channels
    _append_box_tris(tris, 0.0, fh + 1.0, 0.0, fl, fh + 25.0, depth)
    _append_box_tris(tris, 0.0, -25.0, 0.0, fl, -1.0, depth)
    return _format_ascii_stl("open_hx_coil", tris)


def check_stl_watertight(stl_text: str) -> Dict[str, Any]:
    """Verify every directed edge in an ASCII STL mesh has an equal and opposite twin (2-manifold closed)."""
    verts: List[Tuple[str, str, str]] = []
    for line in stl_text.splitlines():
        s = line.strip()
        if s.startswith("vertex "):
            parts = s.split()
            verts.append((parts[1], parts[2], parts[3]))
    if len(verts) % 3 != 0 or len(verts) == 0:
        return {"watertight": False, "triangles": 0, "unmatched_edges": -1}

    edge_balance: Dict[Tuple[Tuple[str, str, str], Tuple[str, str, str]], int] = {}
    for i in range(0, len(verts), 3):
        a, b, c = verts[i], verts[i + 1], verts[i + 2]
        for u, v in ((a, b), (b, c), (c, a)):
            if u < v:
                key = (u, v)
                edge_balance[key] = edge_balance.get(key, 0) + 1
            else:
                key = (v, u)
                edge_balance[key] = edge_balance.get(key, 0) - 1

    unmatched = sum(1 for val in edge_balance.values() if val != 0)
    return {"watertight": unmatched == 0, "triangles": len(verts) // 3, "unmatched_edges": unmatched}


def generate_coil_scad(spec: Dict[str, Any], flange_record: Optional[Dict[str, Any]] = None) -> str:
    """Generate a parametric OpenSCAD (.scad) script for the coil assembly and mating flanges."""
    fl = float(spec.get("finned_length_mm", 1200.0))
    fh = float(spec.get("finned_height_mm", 800.0))
    rows = int(spec.get("rows", 4))
    pt = float(spec.get("tube_pitch_mm", 50.0))
    od = float(spec.get("tube_od_mm", 21.3))
    fod = float(spec.get("fin_od_mm", 43.0))
    fp = float(spec.get("fin_pitch_mm", 3.2))
    depth = max(120.0, rows * pt * 0.866 + 80.0)
    f_od = float(flange_record["od_mm"]) if flange_record else 220.0
    f_pcd = float(flange_record["pcd_mm"]) if flange_record else 180.0
    f_dn = float(flange_record["dn_mm"]) if flange_record else 100.0
    f_bolts = int(flange_record["bolt_count"]) if flange_record else 8
    f_hole = float(flange_record["bolt_hole_mm"]) if flange_record else 18.0

    return (
        "// Parametric Finned-Tube Heat Exchanger Assembly - OpenHX-Studio\n"
        f"finned_length = {fl:.1f};\n"
        f"finned_height = {fh:.1f};\n"
        f"coil_depth = {depth:.1f};\n"
        f"rows = {rows};\n"
        f"tube_pitch = {pt:.1f};\n"
        f"tube_od = {od:.1f};\n"
        f"fin_od = {fod:.1f};\n"
        f"fin_pitch = {fp:.2f};\n"
        f"flange_od = {f_od:.1f};\n"
        f"flange_pcd = {f_pcd:.1f};\n"
        f"flange_bore = {f_dn:.1f};\n"
        f"flange_bolts = {f_bolts};\n"
        f"flange_hole = {f_hole:.1f};\n\n"
        "module flange_ring() {\n"
        "  difference() {\n"
        "    cylinder(h=22, d=flange_od, $fn=48);\n"
        "    translate([0,0,-1]) cylinder(h=24, d=flange_bore, $fn=48);\n"
        "    for (i = [0:flange_bolts-1]) {\n"
        "      ang = (i + 0.5) * 360 / flange_bolts;\n"
        "      translate([0.5*flange_pcd*cos(ang), 0.5*flange_pcd*sin(ang), -1])\n"
        "        cylinder(h=24, d=flange_hole, $fn=24);\n"
        "    }\n"
        "  }\n"
        "}\n\n"
        "module coil_assembly() {\n"
        "  cube([finned_length, finned_height, coil_depth]);\n"
        "  translate([-70, 15, 15]) cube([70, finned_height-30, coil_depth-30]);\n"
        "  translate([finned_length, 15, 15]) cube([70, finned_height-30, coil_depth-30]);\n"
        "  translate([-70, finned_height*0.75, coil_depth*0.5]) rotate([0,-90,0]) flange_ring();\n"
        "  translate([-70, finned_height*0.25, coil_depth*0.5]) rotate([0,-90,0]) flange_ring();\n"
        "}\n\n"
        "coil_assembly();\n"
    )


def generate_confirmation_svg(spec: Dict[str, Any], summary: Optional[Dict[str, Any]] = None) -> str:
    """Generate a printable A4 landscape SVG 2D confirmation drawing (1122x793 viewBox)."""
    fl = float(spec.get("finned_length_mm", 1200.0))
    fh = float(spec.get("finned_height_mm", 800.0))
    rows = int(spec.get("rows", 4))
    pt = float(spec.get("tube_pitch_mm", 50.0))
    depth = max(120.0, rows * pt * 0.866 + 80.0)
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
        f'  <text x="64" y="672" font-family="monospace" font-size="14" fill="#0f172a">Nozzle Flange: {flange} | Tube OD/Pt: {spec.get("tube_od_mm", 21.3)} / {pt:.1f} mm</text>\n'
        '  <text x="64" y="704" font-family="monospace" font-size="12" fill="#475569">Fabricated by MAZELU Heat Exchange (sales@wxjnhr.com) - Equipment Engineering &amp; Fabrication Only</text>\n'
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
