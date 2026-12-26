"""真实 OpenCASCADE (OCP / cadquery-ocp) B-Rep 实体、STL 网格与 R12 DXF 几何协同验证器。

设计原则：
- 核心运行时零强依赖：不在模块顶层 `import OCP`，仅在调用验证函数时延迟导入，
  确保未安装 `cadquery-ocp` 的轻量化环境可正常导入 `open_hx` 全部核心模块。
- 当环境变量 `OPEN_HX_REQUIRE_OCCT=1` 或在 `[occt]` 验证门禁调用时，执行完整 B-Rep 实测：
  1. `STEPControl_Reader` 读入与 root 实体传输；
  2. `BRepCheck_Analyzer(shape, True)` 全拓扑/几何零破面校验；
  3. `TopAbs_SOLID` 实体计数与零游离 `TopAbs_SHELL` 检查；
  4. `BRepGProp` 解析体积/表面积与 `BRepBndLib.AddOptimal_s` 紧致包围盒校核；
  5. `BRepAdaptor_Surface` 识别 `GeomAbs_Cylinder` 并聚类合并半圆柱面，精确统计圆孔特征；
  6. `StlAPI_Reader` 网格导入协同校核与 `AC1009` R12 DXF 几何包围盒校核。
"""

from __future__ import annotations

import math
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .cad_export import check_stl_watertight


def is_occt_available() -> bool:
    """检查当前 Python 环境是否已安装真实 OpenCASCADE (`OCP`) 绑定。"""
    try:
        import OCP.STEPControl  # noqa: F401
        import OCP.BRepCheck  # noqa: F401
        return True
    except ImportError:
        return False


def _canonical_axis_and_perp(
    lx: float, ly: float, lz: float, dx: float, dy: float, dz: float
) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    """将圆柱轴线方向规范化为单位向量（首个显著分量为正），并求原点到轴线的垂直足点。"""
    mag = math.sqrt(dx * dx + dy * dy + dz * dz)
    if mag < 1e-12:
        ux, uy, uz = 0.0, 0.0, 1.0
    else:
        ux, uy, uz = dx / mag, dy / mag, dz / mag

    # 规范化方向符号，消除反向参数化差异
    for comp in (ux, uy, uz):
        if abs(comp) > 1e-6:
            if comp < 0.0:
                ux, uy, uz = -ux, -uy, -uz
            break

    dot_la = lx * ux + ly * uy + lz * uz
    px = lx - dot_la * ux
    py = ly - dot_la * uy
    pz = lz - dot_la * uz
    return (ux, uy, uz), (px, py, pz)


def _extract_unique_solids(shape: Any) -> List[Any]:
    """使用 `IsSame` 去重提取所有 `TopAbs_SOLID` 实体。"""
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer

    solids: List[Any] = []
    exp = TopExp_Explorer(shape, TopAbs_SOLID)
    while exp.More():
        cur = exp.Current()
        if not any(cur.IsSame(prev) for prev in solids):
            solids.append(cur)
        exp.Next()
    return solids


def _analyze_cylinders_on_shape(shape: Any) -> Dict[str, Any]:
    """遍历所有面，统计平面/圆柱面数量并按同轴同径同轴向区间聚类合并半圆柱面。"""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    solids = _extract_unique_solids(shape)
    containers = solids if solids else [shape]

    plane_face_count = 0
    cylinder_face_count = 0
    other_face_count = 0
    clusters: List[Dict[str, Any]] = []

    for solid_idx, container in enumerate(containers):
        seen_faces: List[Any] = []
        f_exp = TopExp_Explorer(container, TopAbs_FACE)
        while f_exp.More():
            face = TopoDS.Face(f_exp.Current())
            if any(face.IsSame(pf) for pf in seen_faces):
                f_exp.Next()
                continue
            seen_faces.append(face)

            surf = BRepAdaptor_Surface(face)
            stype = surf.GetType()
            if stype == GeomAbs_Plane:
                plane_face_count += 1
            elif stype == GeomAbs_Cylinder:
                cylinder_face_count += 1
                cyl = surf.Cylinder()
                loc = cyl.Location()
                orig_dir = cyl.Axis().Direction()
                odx, ody, odz = float(orig_dir.X()), float(orig_dir.Y()), float(orig_dir.Z())
                ax_dir, p_perp = _canonical_axis_and_perp(
                    float(loc.X()), float(loc.Y()), float(loc.Z()), odx, ody, odz
                )

                v0 = float(surf.FirstVParameter())
                v1 = float(surf.LastVParameter())
                # 沿原始轴线方向取两端点并投影至规范轴向坐标
                t0 = (loc.X() + v0 * odx) * ax_dir[0] + (loc.Y() + v0 * ody) * ax_dir[1] + (loc.Z() + v0 * odz) * ax_dir[2]
                t1 = (loc.X() + v1 * odx) * ax_dir[0] + (loc.Y() + v1 * ody) * ax_dir[1] + (loc.Z() + v1 * odz) * ax_dir[2]
                t_min, t_max = min(t0, t1), max(t0, t1)

                u_span = abs(float(surf.LastUParameter()) - float(surf.FirstUParameter()))
                r_mm = float(cyl.Radius())
                is_hole = (face.Orientation() == TopAbs_REVERSED)

                matched = None
                for cl in clusters:
                    if cl["solid_idx"] != solid_idx or cl["is_hole"] != is_hole:
                        continue
                    if abs(cl["r_mm"] - r_mm) > 1e-2:
                        continue
                    dot_d = (
                        cl["ax_dir"][0] * ax_dir[0]
                        + cl["ax_dir"][1] * ax_dir[1]
                        + cl["ax_dir"][2] * ax_dir[2]
                    )
                    if dot_d < 1.0 - 1e-5:
                        continue
                    dp = math.sqrt(
                        (cl["p_perp"][0] - p_perp[0]) ** 2
                        + (cl["p_perp"][1] - p_perp[1]) ** 2
                        + (cl["p_perp"][2] - p_perp[2]) ** 2
                    )
                    if dp > 2e-2:
                        continue
                    if abs(cl["t_min"] - t_min) <= 2e-2 and abs(cl["t_max"] - t_max) <= 2e-2:
                        matched = cl
                        break

                if matched is not None:
                    matched["u_span_rad"] += u_span
                    matched["face_count"] += 1
                else:
                    clusters.append({
                        "solid_idx": solid_idx,
                        "is_hole": is_hole,
                        "r_mm": r_mm,
                        "ax_dir": ax_dir,
                        "p_perp": p_perp,
                        "t_min": t_min,
                        "t_max": t_max,
                        "u_span_rad": u_span,
                        "face_count": 1,
                    })
            else:
                other_face_count += 1
            f_exp.Next()

    full_circle_thresh = 2.0 * math.pi - 0.05
    cylinder_holes: List[Dict[str, Any]] = []
    cylinder_half_arcs_inner: List[Dict[str, Any]] = []
    cylinder_outers: List[Dict[str, Any]] = []
    cylinder_half_arcs_outer: List[Dict[str, Any]] = []

    for cl in clusters:
        entry = {
            "solid_idx": cl["solid_idx"],
            "r_mm": round(cl["r_mm"], 4),
            "center_perp_mm": [round(v, 4) for v in cl["p_perp"]],
            "axis_dir": [round(v, 6) for v in cl["ax_dir"]],
            "axial_span_mm": [round(cl["t_min"], 4), round(cl["t_max"], 4)],
            "u_span_rad": round(cl["u_span_rad"], 6),
            "face_count": cl["face_count"],
        }
        is_full = cl["u_span_rad"] >= full_circle_thresh
        if cl["is_hole"]:
            if is_full:
                cylinder_holes.append(entry)
            else:
                cylinder_half_arcs_inner.append(entry)
        else:
            if is_full:
                cylinder_outers.append(entry)
            else:
                cylinder_half_arcs_outer.append(entry)

    # 按半径聚合圆孔数量
    hole_groups_map: Dict[float, int] = {}
    for h in cylinder_holes:
        matched_r = None
        for kr in hole_groups_map:
            if abs(kr - h["r_mm"]) <= 1e-2:
                matched_r = kr
                break
        if matched_r is None:
            hole_groups_map[round(h["r_mm"], 4)] = 1
        else:
            hole_groups_map[matched_r] += 1

    cylinder_hole_groups = [
        {"r_mm": r_k, "count": cnt}
        for r_k, cnt in sorted(hole_groups_map.items(), key=lambda kv: (-kv[0], kv[1]))
    ]

    return {
        "plane_face_count": plane_face_count,
        "cylinder_face_count": cylinder_face_count,
        "other_face_count": other_face_count,
        "cylinder_holes": cylinder_holes,
        "cylinder_hole_count": len(cylinder_holes),
        "cylinder_hole_groups": cylinder_hole_groups,
        "cylinder_half_arcs_inner_count": len(cylinder_half_arcs_inner),
        "cylinder_outers": cylinder_outers,
        "cylinder_outer_count": len(cylinder_outers),
        "cylinder_half_arcs_outer_count": len(cylinder_half_arcs_outer),
    }


def check_solids_interference(
    shape: Any,
    tolerance_mm3: float = 1e-3,
) -> Dict[str, Any]:
    """使用 Bnd_Box Broad-Phase 包围盒粗筛 + BRepAlgoAPI_Common Narrow-Phase 布尔交集检测多实体零干涉。"""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    solids = _extract_unique_solids(shape)
    n_solids = len(solids)
    total_pairs = n_solids * (n_solids - 1) // 2

    if n_solids <= 1:
        return {
            "total_pairs": total_pairs,
            "aabb_candidate_pairs": 0,
            "checked_pairs": 0,
            "interfering_pairs": [],
            "max_intersection_vol_mm3": 0.0,
            "tolerance_mm3": tolerance_mm3,
            "passed": True,
        }

    boxes: List[Any] = []
    for s in solids:
        b = Bnd_Box()
        BRepBndLib.AddOptimal_s(s, b, False, False)
        boxes.append(b)

    candidate_pairs: List[Tuple[int, int]] = []
    for i in range(n_solids):
        bi = boxes[i]
        for j in range(i + 1, n_solids):
            if bi.IsOut(boxes[j]):
                continue
            candidate_pairs.append((i, j))

    interfering_pairs: List[Dict[str, Any]] = []
    max_vol = 0.0
    for i, j in candidate_pairs:
        common = BRepAlgoAPI_Common(solids[i], solids[j])
        common.Build()
        if not common.IsDone():
            continue
        c_shape = common.Shape()
        if c_shape.IsNull():
            continue
        vp = GProp_GProps()
        BRepGProp.VolumeProperties_s(c_shape, vp)
        vol = max(0.0, float(vp.Mass()))
        if vol > max_vol:
            max_vol = vol
        if vol > tolerance_mm3:
            interfering_pairs.append({
                "solid_i": i,
                "solid_j": j,
                "intersection_vol_mm3": round(vol, 6),
            })

    return {
        "total_pairs": total_pairs,
        "aabb_candidate_pairs": len(candidate_pairs),
        "checked_pairs": len(candidate_pairs),
        "interfering_pairs": interfering_pairs,
        "max_intersection_vol_mm3": round(max_vol, 6),
        "tolerance_mm3": tolerance_mm3,
        "passed": len(interfering_pairs) == 0,
    }


def verify_step_with_occt(
    step_path_or_text: str | Path,
    *,
    expected_solid_count: int | None = None,
    expected_volume_mm3: float | None = None,
    expected_bbox_mm: Tuple[float, float, float, float, float, float] | None = None,
    expected_cylinder_holes: Optional[List[Dict[str, Any]]] = None,
    volume_rel_tol: float = 1e-4,
    bbox_abs_tol_mm: float = 1e-2,
    check_interference: bool = True,
    interference_tol_mm3: float = 1e-3,
) -> Dict[str, Any]:
    """使用真实 OpenCASCADE (`OCP`) 验证 AP214 `.step` 文件或文本的拓扑、几何与特征精度。"""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader
    from OCP.TopAbs import TopAbs_FACE, TopAbs_SHELL, TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer

    errors: List[str] = []
    tmp_path: Optional[Path] = None

    try:
        if isinstance(step_path_or_text, Path):
            step_file = step_path_or_text
            if not step_file.is_file():
                return {"valid": False, "errors": [f"STEP file not found: {step_file}"], "occt_available": True}
        else:
            raw = str(step_path_or_text)
            if "ISO-10303-21" not in raw and Path(raw).is_file():
                step_file = Path(raw)
            else:
                tf = tempfile.NamedTemporaryFile("w", suffix=".step", delete=False, encoding="utf-8")
                tf.write(raw)
                tf.close()
                tmp_path = Path(tf.name)
                step_file = tmp_path

        reader = STEPControl_Reader()
        read_status = reader.ReadFile(str(step_file))
        if read_status != IFSelect_RetDone:
            return {
                "valid": False,
                "errors": [f"STEPControl_Reader.ReadFile failed (status={read_status})."],
                "occt_available": True,
            }

        roots = int(reader.TransferRoots())
        if roots < 1:
            return {
                "valid": False,
                "errors": [f"STEPControl_Reader.TransferRoots() returned {roots} (< 1)."],
                "occt_available": True,
            }

        shape = reader.OneShape()
        if shape.IsNull():
            return {
                "valid": False,
                "errors": ["STEPControl_Reader.OneShape() returned null shape."],
                "occt_available": True,
            }

        analyzer = BRepCheck_Analyzer(shape, True)
        brep_valid = bool(analyzer.IsValid())
        if not brep_valid:
            errors.append("BRepCheck_Analyzer(shape, True).IsValid() returned False.")

        solids = _extract_unique_solids(shape)
        solid_count = len(solids)

        free_shell_exp = TopExp_Explorer(shape, TopAbs_SHELL, TopAbs_SOLID)
        free_shell_count = 0
        while free_shell_exp.More():
            free_shell_count += 1
            free_shell_exp.Next()

        free_face_exp = TopExp_Explorer(shape, TopAbs_FACE, TopAbs_SHELL)
        free_face_count = 0
        while free_face_exp.More():
            free_face_count += 1
            free_face_exp.Next()

        if free_shell_count > 0:
            errors.append(f"Detected {free_shell_count} free TopAbs_SHELL outside TopAbs_SOLID.")
        if free_face_count > 0:
            errors.append(f"Detected {free_face_count} free TopAbs_FACE outside TopAbs_SHELL.")
        if solid_count < 1:
            errors.append("No TopAbs_SOLID entities found in transferred shape.")
        if expected_solid_count is not None and solid_count != expected_solid_count:
            errors.append(f"Expected {expected_solid_count} solids, got {solid_count}.")

        vprops = GProp_GProps()
        sprops = GProp_GProps()
        BRepGProp.VolumeProperties_s(shape, vprops)
        BRepGProp.SurfaceProperties_s(shape, sprops)
        occt_volume_mm3 = float(vprops.Mass())
        occt_surface_area_mm2 = float(sprops.Mass())

        if occt_volume_mm3 <= 0.0:
            errors.append(f"Non-positive OCCT volume: {occt_volume_mm3}.")
        if occt_surface_area_mm2 <= 0.0:
            errors.append(f"Non-positive OCCT surface area: {occt_surface_area_mm2}.")

        volume_rel_error: Optional[float] = None
        if expected_volume_mm3 is not None:
            volume_rel_error = abs(occt_volume_mm3 - expected_volume_mm3) / max(abs(expected_volume_mm3), 1e-12)
            if volume_rel_error > volume_rel_tol:
                errors.append(
                    f"OCCT volume {occt_volume_mm3:.4f} mm3 deviates from expected {expected_volume_mm3:.4f} mm3 "
                    f"(rel_err={volume_rel_error:.3e} > {volume_rel_tol:.3e})."
                )

        bnd = Bnd_Box()
        BRepBndLib.AddOptimal_s(shape, bnd, False, False)
        cmin, cmax = bnd.CornerMin(), bnd.CornerMax()
        bbox_mm = (
            round(float(cmin.X()), 6),
            round(float(cmin.Y()), 6),
            round(float(cmin.Z()), 6),
            round(float(cmax.X()), 6),
            round(float(cmax.Y()), 6),
            round(float(cmax.Z()), 6),
        )

        bbox_max_abs_error_mm: Optional[float] = None
        if expected_bbox_mm is not None:
            bbox_max_abs_error_mm = max(abs(a - b) for a, b in zip(bbox_mm, expected_bbox_mm))
            if bbox_max_abs_error_mm > bbox_abs_tol_mm:
                errors.append(
                    f"OCCT bbox {bbox_mm} deviates from expected {expected_bbox_mm} "
                    f"(max_err={bbox_max_abs_error_mm:.4f} mm > {bbox_abs_tol_mm:.4f} mm)."
                )

        cyl_info = _analyze_cylinders_on_shape(shape)
        if expected_cylinder_holes is not None:
            detected_holes = cyl_info["cylinder_holes"]
            for req in expected_cylinder_holes:
                req_r = float(req["r_mm"])
                req_cnt = int(req["count"])
                matched_cnt = sum(1 for h in detected_holes if abs(h["r_mm"] - req_r) <= 2e-2)
                if matched_cnt != req_cnt:
                    errors.append(
                        f"Expected {req_cnt} cylinder hole(s) with R={req_r:.3f} mm, detected {matched_cnt}."
                    )

        if check_interference:
            interference_check = check_solids_interference(shape, tolerance_mm3=interference_tol_mm3)
            if not interference_check["passed"]:
                errors.append(
                    f"Solid interference detected: {len(interference_check['interfering_pairs'])} pair(s), "
                    f"max_intersection_vol_mm3={interference_check['max_intersection_vol_mm3']}."
                )
        else:
            interference_check = {
                "total_pairs": solid_count * (solid_count - 1) // 2,
                "aabb_candidate_pairs": 0,
                "checked_pairs": 0,
                "interfering_pairs": [],
                "max_intersection_vol_mm3": 0.0,
                "tolerance_mm3": interference_tol_mm3,
                "passed": True,
            }

        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "occt_available": True,
            "transfer_roots": roots,
            "brep_check_valid": brep_valid,
            "solid_count": solid_count,
            "free_shell_count": free_shell_count,
            "free_face_count": free_face_count,
            "occt_volume_mm3": round(occt_volume_mm3, 4),
            "occt_surface_area_mm2": round(occt_surface_area_mm2, 4),
            "volume_rel_error": volume_rel_error,
            "bbox_mm": bbox_mm,
            "bbox_max_abs_error_mm": bbox_max_abs_error_mm,
            "interference_check": interference_check,
            **cyl_info,
        }
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def verify_stl_with_occt(
    stl_path_or_text: str | Path,
    *,
    expected_volume_mm3: float | None = None,
    expected_bbox_mm: Tuple[float, float, float, float, float, float] | None = None,
    volume_rel_tol: float = 1e-3,
    bbox_abs_tol_mm: float = 1e-2,
) -> Dict[str, Any]:
    """使用 2-流形水密校验与真实 OCCT `StlAPI_Reader` 导入验证 STL 实体封闭性、体积与包围盒。"""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.StlAPI import StlAPI_Reader
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS_Shape

    errors: List[str] = []
    tmp_path: Optional[Path] = None
    try:
        if isinstance(stl_path_or_text, Path):
            stl_file = stl_path_or_text
            if not stl_file.is_file():
                return {"valid": False, "errors": [f"STL file not found: {stl_file}"], "occt_available": True}
            stl_text = stl_file.read_text(encoding="utf-8", errors="replace")
        else:
            raw = str(stl_path_or_text)
            if "facet normal" not in raw and Path(raw).is_file():
                stl_file = Path(raw)
                stl_text = stl_file.read_text(encoding="utf-8", errors="replace")
            else:
                stl_text = raw
                tf = tempfile.NamedTemporaryFile("w", suffix=".stl", delete=False, encoding="utf-8")
                tf.write(stl_text)
                tf.close()
                tmp_path = Path(tf.name)
                stl_file = tmp_path

        wt = check_stl_watertight(stl_text)
        if not wt["watertight"]:
            errors.append(
                f"STL failed 2-manifold watertightness check: unmatched={wt['unmatched_edges']}, "
                f"non_manifold={wt['non_manifold_edges']}, degenerate={wt['degenerate_faces']}."
            )

        reader = StlAPI_Reader()
        shape = TopoDS_Shape()
        ok = bool(reader.Read(shape, str(stl_file)))
        if not ok or shape.IsNull():
            errors.append("StlAPI_Reader.Read failed or returned null shape.")
            return {"valid": False, "errors": errors, "occt_available": True, "watertight_report": wt}

        f_exp = TopExp_Explorer(shape, TopAbs_FACE)
        face_count = 0
        while f_exp.More():
            face_count += 1
            f_exp.Next()
        if wt["triangles"] > 0 and face_count != wt["triangles"]:
            errors.append(f"StlAPI_Reader face count ({face_count}) != STL triangle count ({wt['triangles']}).")

        vp = GProp_GProps()
        sp = GProp_GProps()
        BRepGProp.VolumeProperties_s(shape, vp)
        BRepGProp.SurfaceProperties_s(shape, sp)
        occt_vol = float(vp.Mass())
        occt_area = float(sp.Mass())

        mesh_vol_rel_err = abs(occt_vol - float(wt["signed_volume_mm3"])) / max(abs(occt_vol), 1e-12)
        if mesh_vol_rel_err > 1e-4:
            errors.append(f"OCCT STL volume {occt_vol:.4f} differs from signed mesh volume {wt['signed_volume_mm3']:.4f}.")

        volume_rel_error: Optional[float] = None
        if expected_volume_mm3 is not None:
            volume_rel_error = abs(occt_vol - expected_volume_mm3) / max(abs(expected_volume_mm3), 1e-12)
            if volume_rel_error > volume_rel_tol:
                errors.append(
                    f"OCCT STL volume {occt_vol:.4f} deviates from expected {expected_volume_mm3:.4f} "
                    f"(rel_err={volume_rel_error:.3e} > {volume_rel_tol:.3e})."
                )

        bnd = Bnd_Box()
        BRepBndLib.AddOptimal_s(shape, bnd, False, False)
        cmin, cmax = bnd.CornerMin(), bnd.CornerMax()
        bbox_mm = (
            round(float(cmin.X()), 6),
            round(float(cmin.Y()), 6),
            round(float(cmin.Z()), 6),
            round(float(cmax.X()), 6),
            round(float(cmax.Y()), 6),
            round(float(cmax.Z()), 6),
        )
        bbox_max_abs_error_mm: Optional[float] = None
        if expected_bbox_mm is not None:
            bbox_max_abs_error_mm = max(abs(a - b) for a, b in zip(bbox_mm, expected_bbox_mm))
            if bbox_max_abs_error_mm > bbox_abs_tol_mm:
                errors.append(f"STL bbox {bbox_mm} deviates from expected {expected_bbox_mm} (err={bbox_max_abs_error_mm:.4f}).")

        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "occt_available": True,
            "watertight": wt["watertight"],
            "triangles": wt["triangles"],
            "occt_face_count": face_count,
            "occt_volume_mm3": round(occt_vol, 4),
            "occt_surface_area_mm2": round(occt_area, 4),
            "volume_rel_error": volume_rel_error,
            "bbox_mm": bbox_mm,
            "bbox_max_abs_error_mm": bbox_max_abs_error_mm,
        }
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def verify_dxf_geometry(
    dxf_path_or_text: str | Path,
    *,
    encoding: str = "ascii",
    expected_bbox_mm: Tuple[float, float, float, float] | None = None,
    expected_min_circles: int | None = None,
    expected_min_lines: int | None = None,
    bbox_abs_tol_mm: float = 0.5,
) -> Dict[str, Any]:
    """校验 AutoCAD R12 (AC1009) DXF 语法规范、ENTITIES 几何实体数与外框包围盒偏差。"""
    errors: List[str] = []
    if isinstance(dxf_path_or_text, Path):
        if not dxf_path_or_text.is_file():
            return {"valid": False, "errors": [f"DXF file not found: {dxf_path_or_text}"]}
        text = dxf_path_or_text.read_bytes().decode(encoding)
    else:
        raw = str(dxf_path_or_text)
        if "SECTION" not in raw and Path(raw).is_file():
            text = Path(raw).read_bytes().decode(encoding)
        else:
            text = raw

    lines = [ln.strip() for ln in text.splitlines()]
    if len(lines) < 20 or len(lines) % 2 != 0:
        errors.append("DXF must have an even number of group-code/value lines (>= 20).")
    if len(lines) < 2 or lines[-2] != "0" or lines[-1] != "EOF":
        errors.append("Missing 0/EOF marker at end of DXF.")
    if "$INSUNITS" in text:
        errors.append("Forbidden R2000+ $INSUNITS tag detected in R12 DXF.")
    if "AcDb" in text:
        errors.append("Forbidden R2000+ AcDb subclass marker detected in R12 DXF.")

    pairs = [(lines[i], lines[i + 1]) for i in range(0, len(lines) - 1, 2)]
    if ("1", "AC1009") not in pairs:
        errors.append("Missing $ACADVER AC1009.")
    for req_sec in ("HEADER", "TABLES", "BLOCKS", "ENTITIES"):
        if ("2", req_sec) not in pairs:
            errors.append(f"Missing required {req_sec} section.")

    in_entities = False
    xs: List[float] = []
    ys: List[float] = []
    counts = {"LINE": 0, "CIRCLE": 0, "ARC": 0, "TEXT": 0}

    idx = 0
    while idx < len(pairs):
        code, val = pairs[idx]
        if code == "2" and val == "ENTITIES":
            in_entities = True
            idx += 1
            continue
        if in_entities and code == "0" and val == "ENDSEC":
            break
        if in_entities and code == "0" and val in ("LINE", "CIRCLE", "ARC", "TEXT"):
            etype = val
            counts[etype] += 1
            idx += 1
            rec: Dict[str, float] = {}
            while idx < len(pairs) and pairs[idx][0] != "0":
                c2, v2 = pairs[idx]
                if c2 in ("10", "20", "11", "21", "40"):
                    try:
                        rec[c2] = float(v2)
                    except ValueError:
                        errors.append(f"Invalid numeric coordinate {v2!r} in {etype}.")
                idx += 1
            if etype == "LINE":
                if "10" in rec and "20" in rec:
                    xs.append(rec["10"])
                    ys.append(rec["20"])
                if "11" in rec and "21" in rec:
                    xs.append(rec["11"])
                    ys.append(rec["21"])
            elif etype in ("CIRCLE", "ARC") and "10" in rec and "20" in rec and "40" in rec:
                r = rec["40"]
                xs.extend([rec["10"] - r, rec["10"] + r])
                ys.extend([rec["20"] - r, rec["20"] + r])
            continue
        idx += 1

    if not xs or not ys:
        errors.append("No geometric LINE/CIRCLE/ARC entities found in ENTITIES section.")
        bbox = (0.0, 0.0, 0.0, 0.0)
    else:
        bbox = (round(min(xs), 4), round(max(xs), 4), round(min(ys), 4), round(max(ys), 4))

    if expected_min_circles is not None and counts["CIRCLE"] < expected_min_circles:
        errors.append(f"Expected >= {expected_min_circles} CIRCLE entities, got {counts['CIRCLE']}.")
    if expected_min_lines is not None and counts["LINE"] < expected_min_lines:
        errors.append(f"Expected >= {expected_min_lines} LINE entities, got {counts['LINE']}.")

    bbox_err: Optional[float] = None
    if expected_bbox_mm is not None and xs and ys:
        bbox_err = max(abs(a - b) for a, b in zip(bbox, expected_bbox_mm))
        if bbox_err > bbox_abs_tol_mm:
            errors.append(
                f"DXF geometry bbox {bbox} deviates from expected {expected_bbox_mm} "
                f"(max_err={bbox_err:.4f} mm > {bbox_abs_tol_mm:.4f} mm)."
            )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "entity_counts": counts,
        "bbox_mm": bbox,
        "bbox_max_abs_error_mm": bbox_err,
    }
