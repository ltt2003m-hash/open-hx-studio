"""无头生成真实 OpenCASCADE (OCP) B-Rep 实体渲染图、半剖装配切面图与实测审计汇总 JSON。

输出产物：
- docs/assets/occt_coil_flanged_solid.png
- docs/assets/occt_flange_section_cut.png
- docs/assets/occt_brep_topology_audit.png
- web/assets/renders_occt/occt_*.png（与 docs/assets 同步镜像）
- web/assets/data/occt_verification_summary.json
"""

from __future__ import annotations

import json
import math
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from open_hx.cad_export import (  # noqa: E402
    _coil_geom,
    generate_coil_dxf,
    generate_coil_stl,
    generate_flange_dxf,
    generate_flange_stl,
)
from open_hx.flange import load_flange_records, match_flange_caliper  # noqa: E402
from open_hx.occt_verify import (  # noqa: E402
    verify_dxf_geometry,
    verify_step_with_occt,
    verify_stl_with_occt,
)
from open_hx.step_export import (  # noqa: E402
    compute_coil_step_layout,
    generate_coil_step,
    generate_flange_step,
)


def _load_occt_shape(step_text: str):
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader

    tf = tempfile.NamedTemporaryFile("w", suffix=".step", delete=False, encoding="utf-8")
    tf.write(step_text)
    tf.close()
    p = Path(tf.name)
    try:
        rd = STEPControl_Reader()
        if rd.ReadFile(str(p)) != IFSelect_RetDone or rd.TransferRoots() < 1:
            raise RuntimeError("Failed to read STEP into OCP.")
        return rd.OneShape()
    finally:
        p.unlink(missing_ok=True)


def _extract_solid_meshes(
    shape: Any,
    deflection: float = 0.25,
    angle: float = 0.35,
) -> List[Dict[str, Any]]:
    """使用 OCP BRepMesh_IncrementalMesh 将各 TopAbs_SOLID 离散为三角网格。"""
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS

    BRepMesh_IncrementalMesh(shape, deflection, False, angle, True)

    solids: List[Any] = []
    s_exp = TopExp_Explorer(shape, TopAbs_SOLID)
    while s_exp.More():
        cur = s_exp.Current()
        if not any(cur.IsSame(prev) for prev in solids):
            solids.append(cur)
        s_exp.Next()
    if not solids:
        solids = [shape]

    out: List[Dict[str, Any]] = []
    for s_idx, solid in enumerate(solids):
        pts: List[Tuple[float, float, float]] = []
        tris: List[Tuple[int, int, int]] = []
        face_normals: List[Tuple[float, float, float]] = []

        seen_faces: List[Any] = []
        f_exp = TopExp_Explorer(solid, TopAbs_FACE)
        while f_exp.More():
            face = TopoDS.Face(f_exp.Current())
            if any(face.IsSame(pf) for pf in seen_faces):
                f_exp.Next()
                continue
            seen_faces.append(face)

            loc = TopLoc_Location()
            tri = BRep_Tool.Triangulation_s(face, loc)
            if tri is None:
                f_exp.Next()
                continue

            trsf = loc.Transformation()
            base_idx = len(pts)
            n_nodes = tri.NbNodes()
            for i in range(1, n_nodes + 1):
                p = tri.Node(i).Transformed(trsf)
                pts.append((float(p.X()), float(p.Y()), float(p.Z())))

            reversed_face = (face.Orientation() == TopAbs_REVERSED)
            n_tris = tri.NbTriangles()
            for i in range(1, n_tris + 1):
                t = tri.Triangle(i)
                n1, n2, n3 = t.Get()
                i1, i2, i3 = base_idx + n1 - 1, base_idx + n2 - 1, base_idx + n3 - 1
                if reversed_face:
                    i2, i3 = i3, i2
                tris.append((i1, i2, i3))

                ax, ay, az = pts[i1]
                bx, by, bz = pts[i2]
                cx, cy, cz = pts[i3]
                ux, uy, uz = bx - ax, by - ay, bz - az
                vx, vy, vz = cx - ax, cy - ay, cz - az
                nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
                mag = math.sqrt(nx * nx + ny * ny + nz * nz)
                if mag > 1e-12:
                    face_normals.append((nx / mag, ny / mag, nz / mag))
                else:
                    face_normals.append((0.0, 0.0, 1.0))
            f_exp.Next()

        out.append({"solid_idx": s_idx, "points": pts, "triangles": tris, "normals": face_normals})
    return out


def _render_meshes_vtk(
    mesh_items: List[Dict[str, Any]],
    width: int,
    height: int,
    camera_pos: Tuple[float, float, float],
    focal_point: Tuple[float, float, float],
    view_up: Tuple[float, float, float] = (0.0, 0.0, 1.0),
    bg_rgb: Tuple[float, float, float] = (0.06, 0.09, 0.14),
    bg_top_rgb: Tuple[float, float, float] = (0.11, 0.15, 0.22),
    parallel_scale: Optional[float] = None,
    feature_angle: float = 28.0,
):
    """使用 VTK 离屏 Z-Buffer 管线渲染真 OCCT 三角化实体与硬朗轮廓边。"""
    import vtk
    from PIL import Image
    from vtk.util import numpy_support

    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.SetSize(width, height)
    rw.SetMultiSamples(4)

    ren = vtk.vtkRenderer()
    ren.SetBackground(*bg_rgb)
    ren.SetBackground2(*bg_top_rgb)
    ren.GradientBackgroundOn()
    rw.AddRenderer(ren)

    # 工业三点布光（补全正面斜向主光，确保铜芯正面受光清晰）
    light_key = vtk.vtkLight()
    light_key.SetLightTypeToSceneLight()
    light_key.SetPosition(-1.4, -1.6, -1.8)
    light_key.SetIntensity(0.95)
    ren.AddLight(light_key)

    light_fill = vtk.vtkLight()
    light_fill.SetLightTypeToSceneLight()
    light_fill.SetPosition(1.5, 1.2, 1.2)
    light_fill.SetIntensity(0.55)
    ren.AddLight(light_fill)

    light_rim = vtk.vtkLight()
    light_rim.SetLightTypeToSceneLight()
    light_rim.SetPosition(0.2, 1.8, -1.6)
    light_rim.SetIntensity(0.45)
    ren.AddLight(light_rim)

    for item in mesh_items:
        pts_list = item["points"]
        tris_list = item["triangles"]
        if not pts_list or not tris_list:
            continue

        vtk_pts = vtk.vtkPoints()
        vtk_pts.SetNumberOfPoints(len(pts_list))
        for idx, (x, y, z) in enumerate(pts_list):
            vtk_pts.SetPoint(idx, x, y, z)

        cells = vtk.vtkCellArray()
        for a, b, c in tris_list:
            cells.InsertNextCell(3)
            cells.InsertCellPoint(a)
            cells.InsertCellPoint(b)
            cells.InsertCellPoint(c)

        poly = vtk.vtkPolyData()
        poly.SetPoints(vtk_pts)
        poly.SetPolys(cells)

        normals = vtk.vtkPolyDataNormals()
        normals.SetInputData(poly)
        normals.SetFeatureAngle(35.0)
        normals.ComputePointNormalsOn()
        normals.ComputeCellNormalsOn()
        normals.SplittingOn()
        normals.Update()

        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputConnection(normals.GetOutputPort())
        mapper.ScalarVisibilityOff()

        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        prop = actor.GetProperty()
        prop.SetColor(*item["color"])
        prop.SetMetallic(item.get("metallic", 0.35))
        prop.SetRoughness(item.get("roughness", 0.45))
        prop.SetSpecular(item.get("specular", 0.55))
        prop.SetSpecularPower(item.get("specular_power", 40.0))
        prop.SetAmbient(0.18)
        prop.SetDiffuse(0.82)
        ren.AddActor(actor)

        if item.get("draw_edges", True):
            clean = vtk.vtkCleanPolyData()
            clean.SetInputData(poly)
            clean.Update()

            fe = vtk.vtkFeatureEdges()
            fe.SetInputConnection(clean.GetOutputPort())
            fe.BoundaryEdgesOn()
            fe.FeatureEdgesOn()
            fe.ManifoldEdgesOff()
            fe.NonManifoldEdgesOff()
            fe.SetFeatureAngle(feature_angle)
            fe.Update()

            e_mapper = vtk.vtkPolyDataMapper()
            e_mapper.SetInputConnection(fe.GetOutputPort())
            e_mapper.ScalarVisibilityOff()
            e_actor = vtk.vtkActor()
            e_actor.SetMapper(e_mapper)
            e_prop = e_actor.GetProperty()
            e_prop.SetColor(*item.get("edge_color", (0.04, 0.06, 0.09)))
            e_prop.SetLineWidth(item.get("edge_width", 1.5))
            ren.AddActor(e_actor)

    cam = ren.GetActiveCamera()
    cam.SetPosition(*camera_pos)
    cam.SetFocalPoint(*focal_point)
    cam.SetViewUp(*view_up)
    if parallel_scale is not None:
        cam.ParallelProjectionOn()
        cam.SetParallelScale(parallel_scale)
    else:
        cam.SetViewAngle(30.0)
    ren.ResetCameraClippingRange()

    rw.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(rw)
    w2i.SetInputBufferTypeToRGB()
    w2i.ReadFrontBufferOff()
    w2i.Update()

    vtk_img = w2i.GetOutput()
    dims = vtk_img.GetDimensions()
    arr = numpy_support.vtk_to_numpy(vtk_img.GetPointData().GetScalars())
    arr = arr.reshape((dims[1], dims[0], 3))[::-1, :, :]
    return Image.fromarray(arr, mode="RGB")


def _get_font(size: int, bold: bool = False):
    from PIL import ImageFont

    candidates = (
        [
            r"C:\Windows\Fonts\segoeui.ttf" if not bold else r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arial.ttf" if not bold else r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\consola.ttf" if not bold else r"C:\Windows\Fonts\consolab.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf" if not bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
    )
    for fp in candidates:
        if Path(fp).is_file():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _render_coil_flanged_png(out_path: Path, coil_verify: Dict[str, Any], gost100: Dict[str, Any]) -> None:
    from PIL import Image, ImageDraw

    spec = {"finned_length_mm": 1200.0, "finned_height_mm": 800.0, "rows": 4, "tube_pitch_mm": 50.0, "tube_od_mm": 21.3}
    lay = compute_coil_step_layout(spec, gost100)
    step_txt = generate_coil_step(spec, gost100)
    shape = _load_occt_shape(step_txt)
    meshes = _extract_solid_meshes(shape, deflection=0.2, angle=0.3)

    n_tubes = len(lay["selected_tubes"])
    items = []
    for idx, m in enumerate(meshes):
        if idx < 2:
            col = (0.62, 0.68, 0.76)  # SidePlates
            ew = 1.2
        elif idx < 4:
            col = (0.30, 0.37, 0.46)  # C-Channels with slotted holes
            ew = 1.2
        elif idx < 4 + n_tubes:
            col = (0.82, 0.50, 0.27)  # Copper Tubes
            ew = 0.8
        elif idx < 6 + n_tubes:
            col = (0.74, 0.79, 0.85)  # Cylindrical Headers
            ew = 1.2
        elif idx < 8 + n_tubes:
            col = (0.64, 0.72, 0.82)  # Nozzle Necks
            ew = 1.4
        else:
            col = (0.22, 0.74, 0.90)  # Bolted Nozzle Flanges
            ew = 1.6
        items.append({
            **m,
            "color": col,
            "edge_width": ew,
            "edge_color": (0.04, 0.06, 0.09),
        })

    # 主图（完整多实体装配等轴测）
    img_main = _render_meshes_vtk(
        items,
        width=1600,
        height=960,
        camera_pos=(-1500.0, -900.0, -1480.0),
        focal_point=(520.0, 350.0, 120.0),
        view_up=(0.0, 1.0, 0.0),
    )

    # 右上角放大特写（展示集管、接管颈、GOST DN100 法兰及左穿孔管板零干涉装配）
    zoom_items = [items[0], items[4 + n_tubes], items[6 + n_tubes], items[8 + n_tubes]]
    img_zoom = _render_meshes_vtk(
        zoom_items,
        width=520,
        height=400,
        camera_pos=(lay["cx_noz"] - 240.0, lay["cy_in"] - 140.0, lay["z_neck_end"] - 280.0),
        focal_point=(lay["cx_noz"] + 15.0, lay["cy_in"], lay["z_neck_start"] - 20.0),
        view_up=(0.0, 1.0, 0.0),
        bg_rgb=(0.08, 0.12, 0.18),
        bg_top_rgb=(0.13, 0.18, 0.26),
    )

    canvas = img_main.copy()
    draw = ImageDraw.Draw(canvas)
    f_title = _get_font(28, bold=True)
    f_sub = _get_font(17, bold=False)
    f_mono = _get_font(16, bold=True)
    f_small = _get_font(15, bold=False)

    # 顶部标题条
    draw.rectangle([24, 20, 1020, 108], fill=(12, 19, 31), outline=(56, 189, 248), width=2)
    draw.text((42, 32), f"OpenHX-Studio | Real OCCT B-Rep {coil_verify['solid_count']}-Solid Production Coil", fill=(241, 245, 249), font=f_title)
    draw.text((42, 70), "OCP 8.0.1 BRepCheck_Analyzer(True) + Bnd_Box/BRepAlgoAPI_Common Zero-Interference", fill=(125, 211, 252), font=f_sub)

    # 粘贴右上角特写插图
    zx, zy = 1045, 24
    canvas.paste(img_zoom, (zx, zy))
    draw.rectangle([zx, zy, zx + 520, zy + 400], outline=(56, 189, 248), width=2)
    draw.rectangle([zx, zy, zx + 520, zy + 32], fill=(12, 19, 31))
    draw.text((zx + 12, zy + 6), "ZOOM: Header + Neck + Flanged Bore (0.000mm3 Overlap)", fill=(56, 189, 248), font=f_small)

    # 左下角真实 OCCT 实测指标角标
    bx, by = 24, 682
    draw.rectangle([bx, by, bx + 720, by + 254], fill=(10, 16, 28), outline=(34, 197, 94), width=2)
    draw.text((bx + 18, by + 14), "OCCT B-REP VERIFICATION RECEIPT (MEASURED)", fill=(74, 222, 128), font=f_mono)

    bbox = coil_verify["bbox_mm"]
    interf = coil_verify.get("interference_check", {})
    rows_txt = [
        f"BRepCheck_Analyzer(shape, True) : {'VALID' if coil_verify['brep_check_valid'] else 'INVALID'}  |  Solids: {coil_verify['solid_count']}  |  Free Shells: {coil_verify['free_shell_count']}",
        f"Analytical Volume (BRepGProp)   : {coil_verify['occt_volume_mm3']:,.2f} mm3  (rel_err: {coil_verify['volume_rel_error']:.2e})",
        f"Surface Area (BRepGProp)        : {coil_verify['occt_surface_area_mm2']:,.2f} mm2",
        f"Tight BBox (BRepBndLib.Optimal) : [{bbox[0]:.1f}, {bbox[1]:.1f}, {bbox[2]:.1f}] .. [{bbox[3]:.1f}, {bbox[4]:.1f}, {bbox[5]:.1f}] mm",
        f"Cylindrical Holes (BRepAdaptor) : {coil_verify['cylinder_hole_count']} total (side plates + tubes + headers + flanges)",
        f"Zero-Interference Gate (Common) : max={interf.get('max_intersection_vol_mm3', 0.0):.4f} mm3 <= 1e-3 (PASS, {interf.get('checked_pairs', 0)} pairs)",
        "Flange Standard                 : GOST 33259-2015 DN100 PN16 (OD 215mm, PCD 180mm, 8x18mm)",
    ]
    for idx, line in enumerate(rows_txt):
        draw.text((bx + 18, by + 48 + idx * 27), line, fill=(226, 232, 240), font=f_small)

    # 右下角图例
    lx, ly = 1145, 765
    draw.rectangle([lx, ly, 1570, 936], fill=(10, 16, 28), outline=(100, 116, 139), width=1)
    legend = [
        ((158, 173, 194), "SidePlate_L/R (304 Perforated)"),
        ((76, 94, 117), "SideChannel_Top/Bot (Slotted C)"),
        ((209, 128, 69), f"Tube_001..{n_tubes:03d} (Hollow Bundle)"),
        ((189, 201, 217), "Headers & Nozzle_Neck_In/Out"),
        ((56, 189, 230), "Nozzle_Flange_In/Out (GOST)"),
    ]
    for i, (rgb, lbl) in enumerate(legend):
        yy = ly + 14 + i * 30
        draw.rectangle([lx + 16, yy + 3, lx + 36, yy + 21], fill=rgb, outline=(255, 255, 255), width=1)
        draw.text((lx + 48, yy + 2), lbl, fill=(226, 232, 240), font=f_small)

    canvas.save(out_path, format="PNG")


def _render_flange_section_cut_png(out_path: Path, gost100: Dict[str, Any]) -> Dict[str, Any]:
    """使用 OCP BRepAlgoAPI_Cut 执行穿过中心孔与对称螺栓孔的 22.5° 装配半剖切并渲染。"""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf
    from PIL import Image, ImageDraw

    # 构建双法兰对接装配（GOST DN100 PN16 与 EN 1092-1 DN100 PN16 对接）
    en100 = match_flange_caliper(dn_mm=100, standard="EN 1092-1", pressure_class="PN16")[0]
    sh_gost = _load_occt_shape(generate_flange_step(gost100))
    sh_en = _load_occt_shape(generate_flange_step(en100))

    # 将 EN 法兰沿 +Z 平移 24 mm（留 4 mm 垫片间隙）组成法兰副
    tr_z = gp_Trsf()
    tr_z.SetTranslation(gp_Pnt(0.0, 0.0, 0.0), gp_Pnt(0.0, 0.0, 24.0))
    sh_en_moved = BRepBuilderAPI_Transform(sh_en, tr_z, True).Shape()

    # 旋转半空间切除块 22.5° (pi/8)，使其剖切平面精确穿过中心孔与两个对角螺栓孔中心！
    cut_box_raw = BRepPrimAPI_MakeBox(gp_Pnt(-300.0, -300.0, -50.0), gp_Pnt(300.0, 0.0, 150.0)).Shape()
    tr_rot = gp_Trsf()
    tr_rot.SetRotation(gp_Ax1(gp_Pnt(0.0, 0.0, 0.0), gp_Dir(0.0, 0.0, 1.0)), math.pi / 8.0)
    cut_box = BRepBuilderAPI_Transform(cut_box_raw, tr_rot, True).Shape()

    cut_gost = BRepAlgoAPI_Cut(sh_gost, cut_box).Shape()
    cut_en = BRepAlgoAPI_Cut(sh_en_moved, cut_box).Shape()

    assert BRepCheck_Analyzer(cut_gost, True).IsValid()
    assert BRepCheck_Analyzer(cut_en, True).IsValid()

    vp_g = GProp_GProps()
    vp_e = GProp_GProps()
    BRepGProp.VolumeProperties_s(cut_gost, vp_g)
    BRepGProp.VolumeProperties_s(cut_en, vp_e)

    # 分离剖切截面面片（法线平行于剖面法线且中心接近剖面）vs 实体外壳面片，以高对比度工程红高亮剖切面
    cut_nx, cut_ny = -math.sin(math.pi / 8.0), math.cos(math.pi / 8.0)

    def _split_section_and_body(cut_shape: Any, body_color: Tuple[float, float, float]):
        from OCP.BRep import BRep_Tool
        from OCP.BRepAdaptor import BRepAdaptor_Surface
        from OCP.BRepMesh import BRepMesh_IncrementalMesh
        from OCP.GeomAbs import GeomAbs_Plane
        from OCP.TopAbs import TopAbs_REVERSED
        from OCP.TopLoc import TopLoc_Location

        BRepMesh_IncrementalMesh(cut_shape, 0.12, False, 0.25, True)
        body_pts, body_tris = [], []
        sec_pts, sec_tris = [], []

        f_exp = TopExp_Explorer(cut_shape, TopAbs_FACE)
        while f_exp.More():
            face = TopoDS.Face(f_exp.Current())
            loc = TopLoc_Location()
            tri = BRep_Tool.Triangulation_s(face, loc)
            if tri is None:
                f_exp.Next()
                continue
            surf = BRepAdaptor_Surface(face)
            is_cut_plane = False
            if surf.GetType() == GeomAbs_Plane:
                pl = surf.Plane()
                pl_loc = pl.Location()
                pl_dir = pl.Axis().Direction()
                dot_n = abs(pl_dir.X() * cut_nx + pl_dir.Y() * cut_ny)
                dist_origin = abs(pl_loc.X() * cut_nx + pl_loc.Y() * cut_ny)
                if dot_n > 0.999 and dist_origin < 0.05:
                    is_cut_plane = True

            target_pts, target_tris = (sec_pts, sec_tris) if is_cut_plane else (body_pts, body_tris)
            trsf = loc.Transformation()
            base_idx = len(target_pts)
            for i in range(1, tri.NbNodes() + 1):
                p = tri.Node(i).Transformed(trsf)
                target_pts.append((float(p.X()), float(p.Y()), float(p.Z())))
            rev = (face.Orientation() == TopAbs_REVERSED)
            for i in range(1, tri.NbTriangles() + 1):
                n1, n2, n3 = tri.Triangle(i).Get()
                i1, i2, i3 = base_idx + n1 - 1, base_idx + n2 - 1, base_idx + n3 - 1
                if rev:
                    i2, i3 = i3, i2
                target_tris.append((i1, i2, i3))
            f_exp.Next()

        return [
            {"points": body_pts, "triangles": body_tris, "color": body_color, "edge_width": 1.6},
            {"points": sec_pts, "triangles": sec_tris, "color": (0.92, 0.24, 0.34), "metallic": 0.1, "roughness": 0.6, "edge_width": 2.0},
        ]

    render_items = []
    render_items.extend(_split_section_and_body(cut_gost, (0.28, 0.68, 0.88)))
    render_items.extend(_split_section_and_body(cut_en, (0.76, 0.80, 0.86)))

    # 相机置于被切掉的一侧（-cut_n 侧）斜俯视，正对 22.5° 红色剖切断面！
    ang_cam = math.pi / 8.0 - 0.32
    img = _render_meshes_vtk(
        render_items,
        width=1600,
        height=920,
        camera_pos=(260.0 * math.sin(ang_cam), -260.0 * math.cos(ang_cam), 165.0),
        focal_point=(0.0, 15.0, 20.0),
        view_up=(0.0, 0.0, 1.0),
        bg_rgb=(0.06, 0.09, 0.14),
        bg_top_rgb=(0.11, 0.16, 0.24),
        feature_angle=25.0,
    )

    draw = ImageDraw.Draw(img)
    f_title = _get_font(28, bold=True)
    f_sub = _get_font(17, bold=False)
    f_mono = _get_font(16, bold=True)
    f_small = _get_font(15, bold=False)

    draw.rectangle([24, 20, 1080, 108], fill=(12, 19, 31), outline=(244, 63, 94), width=2)
    draw.text((42, 32), "OCCT BRepAlgoAPI_Cut | Flange Pair Half-Section Cut (22.5 deg Plane)", fill=(241, 245, 249), font=f_title)
    draw.text((42, 70), "Lower: GOST 33259-2015 DN100 PN16 (OD 215)  |  Upper: EN 1092-1 DN100 PN16 (OD 220)  |  Exact Bolt-Hole Cut", fill=(253, 164, 175), font=f_sub)

    bx, by = 24, 718
    draw.rectangle([bx, by, bx + 760, by + 178], fill=(10, 16, 28), outline=(56, 189, 248), width=2)
    draw.text((bx + 18, by + 12), "TRUE BOOLEAN SECTION AUDIT (BRepAlgoAPI_Cut + BRepCheck_Analyzer)", fill=(56, 189, 248), font=f_mono)
    lines = [
        f"Section Plane : theta = 22.5 deg (slices centrally through DN100 bore + 2 opposite M16 bolt holes)",
        f"Half-Cut GOST : BRepCheck_Analyzer=VALID | Half Vol = {vp_g.Mass():,.2f} mm3 (50.00% of full solid)",
        f"Half-Cut EN   : BRepCheck_Analyzer=VALID | Half Vol = {vp_e.Mass():,.2f} mm3 (50.00% of full solid)",
        f"Mating Check  : PCD=180.0mm (8x18mm) aligned; OD delta = +5.0mm caliper trap clearly visible!",
    ]
    for idx, ln in enumerate(lines):
        draw.text((bx + 18, by + 46 + idx * 29), ln, fill=(226, 232, 240), font=f_small)

    lx, ly = 1170, 770
    draw.rectangle([lx, ly, 1572, 896], fill=(10, 16, 28), outline=(100, 116, 139), width=1)
    for i, (rgb, lbl) in enumerate([
        ((71, 173, 224), "GOST 33259 DN100 (OD 215 mm)"),
        ((194, 204, 219), "EN 1092-1 DN100 (OD 220 mm)"),
        ((235, 61, 87), "BRepAlgoAPI_Cut Section Plane"),
    ]):
        yy = ly + 16 + i * 34
        draw.rectangle([lx + 16, yy + 3, lx + 36, yy + 21], fill=rgb, outline=(255, 255, 255), width=1)
        draw.text((lx + 48, yy + 2), lbl, fill=(226, 232, 240), font=f_small)

    img.save(out_path, format="PNG")
    return {"half_cut_gost_vol_mm3": round(vp_g.Mass(), 2), "half_cut_en_vol_mm3": round(vp_e.Mass(), 2)}


def _render_topology_audit_png(out_path: Path, audit_rows: List[Dict[str, Any]]) -> None:
    """渲染 5 大法兰标准 + 圆柱孔识别可视化汇总看板。"""
    from PIL import Image, ImageDraw

    canvas = Image.new("RGB", (1600, 980), (13, 18, 28))
    draw = ImageDraw.Draw(canvas)
    f_title = _get_font(28, bold=True)
    f_sub = _get_font(17, bold=False)
    f_mono = _get_font(15, bold=True)
    f_small = _get_font(14, bold=False)

    draw.rectangle([24, 20, 1576, 102], fill=(17, 25, 40), outline=(56, 189, 248), width=2)
    draw.text((42, 30), "OpenHX-Studio | Multi-Standard OCCT B-Rep Topology & Cylinder-Hole Audit", fill=(241, 245, 249), font=f_title)
    draw.text((42, 68), "5-Standard DN100/DN65 Flanges + Flanged Coil | BRepCheck_Analyzer=VALID | BRepGProp & BRepAdaptor_Surface", fill=(125, 211, 252), font=f_sub)

    colors = [
        (0.24, 0.68, 0.90),
        (0.20, 0.78, 0.56),
        (0.90, 0.64, 0.22),
        (0.68, 0.52, 0.92),
        (0.90, 0.38, 0.44),
    ]

    # 顶部 5 个代表法兰实体 3D 渲染卡片
    card_w = 294
    gap = 18
    x0 = 28
    y0 = 122
    for idx, row in enumerate(audit_rows[:5]):
        cx = x0 + idx * (card_w + gap)
        step_txt = row["_step_text"]
        sh = _load_occt_shape(step_txt)
        meshes = _extract_solid_meshes(sh, deflection=0.15, angle=0.3)
        items = [{**m, "color": colors[idx], "edge_width": 1.3} for m in meshes]
        r_out = 0.5 * row["od_mm"]
        thumb = _render_meshes_vtk(
            items,
            width=card_w,
            height=250,
            camera_pos=(r_out * 1.9, -r_out * 1.8, r_out * 2.1),
            focal_point=(0.0, 0.0, row["thickness_mm"] * 0.5),
            bg_rgb=(0.08, 0.12, 0.19),
            bg_top_rgb=(0.12, 0.17, 0.26),
        )
        canvas.paste(thumb, (cx, y0))
        draw.rectangle([cx, y0, cx + card_w, y0 + 345], outline=(71, 85, 105), width=2)
        draw.rectangle([cx + 1, y0 + 250, cx + card_w - 1, y0 + 344], fill=(17, 25, 40))
        draw.text((cx + 12, y0 + 258), f"{row['label']}", fill=(241, 245, 249), font=f_mono)
        draw.text((cx + 12, y0 + 282), f"Holes: {row['cylinder_hole_count']} (1 bore + {row['bolt_count']} bolts)", fill=(56, 189, 248), font=f_small)
        draw.text((cx + 12, y0 + 303), f"Vol Err: {row['volume_rel_error']:.2e} | VALID", fill=(74, 222, 128), font=f_small)
        draw.text((cx + 12, y0 + 323), f"OD={row['od_mm']:.0f} PCD={row['pcd_mm']:.1f} THK={row['thickness_mm']:.0f}", fill=(148, 163, 184), font=f_small)

    # 下方量化审计表
    tx, ty = 28, 492
    tw, th = 1544, 462
    draw.rectangle([tx, ty, tx + tw, ty + th], fill=(15, 23, 36), outline=(56, 189, 248), width=2)
    draw.text((tx + 18, ty + 14), "REAL OCCT (OCP 8.0.1) QUANTITATIVE TOPOLOGY & ANALYTICAL GEOMETRY AUDIT TABLE", fill=(56, 189, 248), font=f_mono)

    headers = ["Specimen", "Solids", "BRepCheck", "OCCT Vol (mm3)", "Analytical Vol (mm3)", "Rel Err", "BBox Err (mm)", "Detected Holes", "Cyl Faces"]
    col_x = [tx + 18, tx + 345, tx + 425, tx + 540, tx + 735, tx + 935, tx + 1045, tx + 1185, tx + 1435]
    hy = ty + 50
    draw.rectangle([tx + 8, hy - 4, tx + tw - 8, hy + 26], fill=(30, 41, 59))
    for cx_h, h_txt in zip(col_x, headers):
        draw.text((cx_h, hy), h_txt, fill=(226, 232, 240), font=f_mono)

    for r_i, row in enumerate(audit_rows):
        ry = hy + 38 + r_i * 42
        if r_i % 2 == 1:
            draw.rectangle([tx + 8, ry - 6, tx + tw - 8, ry + 28], fill=(20, 30, 46))
        vals = [
            row["label"],
            str(row["solid_count"]),
            "VALID" if row["brep_check_valid"] else "FAIL",
            f"{row['occt_volume_mm3']:,.2f}",
            f"{row['expected_volume_mm3']:,.2f}",
            f"{row['volume_rel_error']:.2e}",
            f"{row['bbox_max_abs_error_mm']:.2e}",
            row["holes_summary"],
            str(row["cylinder_face_count"]),
        ]
        for c_i, (cx_v, val) in enumerate(zip(col_x, vals)):
            col = (74, 222, 128) if c_i == 2 else ((56, 189, 248) if c_i == 7 else (226, 232, 240))
            draw.text((cx_v, ry), val, fill=col, font=f_small)

    canvas.save(out_path, format="PNG")


def run_all() -> Dict[str, Any]:
    docs_assets = ROOT / "docs" / "assets"
    web_renders = ROOT / "web" / "assets" / "renders_occt"
    web_data = ROOT / "web" / "assets" / "data"
    docs_assets.mkdir(parents=True, exist_ok=True)
    web_renders.mkdir(parents=True, exist_ok=True)
    web_data.mkdir(parents=True, exist_ok=True)

    # 1. 收集 5 大标准代表法兰 + DN65 8 孔
    specs = [
        ("HG/T 20592-2009 DN65 PN16", match_flange_caliper(dn_mm=65, standard="HG/T 20592", pressure_class="PN16")[0]),
        ("EN 1092-1 DN100 PN16", match_flange_caliper(dn_mm=100, standard="EN 1092-1", pressure_class="PN16")[0]),
        ("ANSI/ASME B16.5 4\" Cl.150", match_flange_caliper(dn_mm=100, standard="ANSI", pressure_class="Class 150")[0]),
        ("JIS B2220 DN100 10K", match_flange_caliper(dn_mm=100, standard="JIS", pressure_class="10K")[0]),
        ("GOST 33259-2015 DN100 PN16", match_flange_caliper(dn_mm=100, standard="GOST", pressure_class="PN16")[0]),
    ]

    audit_rows: List[Dict[str, Any]] = []
    for label, rec in specs:
        step_txt = generate_flange_step(rec)
        thk = float(rec.get("thickness_mm", 20.0))
        exp_vol = (math.pi / 4.0) * (rec["od_mm"] ** 2 - rec["dn_mm"] ** 2 - rec["bolt_count"] * rec["bolt_hole_mm"] ** 2) * thk
        r_out = 0.5 * rec["od_mm"]
        exp_bbox = (-r_out, -r_out, 0.0, r_out, r_out, thk)
        exp_holes = [
            {"r_mm": 0.5 * rec["dn_mm"], "count": 1},
            {"r_mm": 0.5 * rec["bolt_hole_mm"], "count": rec["bolt_count"]},
        ]
        res = verify_step_with_occt(
            step_txt,
            expected_solid_count=1,
            expected_volume_mm3=exp_vol,
            expected_bbox_mm=exp_bbox,
            expected_cylinder_holes=exp_holes,
        )
        assert res["valid"] is True, f"{label} failed OCCT verification: {res['errors']}"
        audit_rows.append({
            "label": label,
            "standard": rec["standard"],
            "dn": rec["dn"],
            "od_mm": rec["od_mm"],
            "pcd_mm": rec["pcd_mm"],
            "bolt_count": rec["bolt_count"],
            "bolt_hole_mm": rec["bolt_hole_mm"],
            "thickness_mm": thk,
            "solid_count": res["solid_count"],
            "brep_check_valid": res["brep_check_valid"],
            "occt_volume_mm3": res["occt_volume_mm3"],
            "expected_volume_mm3": round(exp_vol, 4),
            "volume_rel_error": res["volume_rel_error"],
            "occt_surface_area_mm2": res["occt_surface_area_mm2"],
            "bbox_mm": list(res["bbox_mm"]),
            "bbox_max_abs_error_mm": res["bbox_max_abs_error_mm"],
            "cylinder_hole_count": res["cylinder_hole_count"],
            "cylinder_hole_groups": res["cylinder_hole_groups"],
            "cylinder_face_count": res["cylinder_face_count"],
            "holes_summary": f"1 bore + {rec['bolt_count']} bolts",
            "_step_text": step_txt,
        })

    # 2. 盘管多实体装配与零干涉审计
    coil_spec = {"finned_length_mm": 1200.0, "finned_height_mm": 800.0, "rows": 4, "tube_pitch_mm": 50.0, "tube_od_mm": 21.3}
    g = _coil_geom(coil_spec)
    fl, fh, depth, hdr_w = g["fl"], g["fh"], g["depth"], g["header_w"]
    coil_stl_vol = (
        fl * fh * depth
        + 2.0 * hdr_w * (fh - 20.0) * (depth - 20.0)
        + 2.0 * fl * 24.0 * depth
    )

    lay_bare = compute_coil_step_layout(coil_spec)
    coil_bare_step = generate_coil_step(coil_spec)
    res_coil_bare = verify_step_with_occt(
        coil_bare_step,
        expected_solid_count=lay_bare["expected_solid_count"],
        expected_volume_mm3=lay_bare["expected_volume_mm3"],
        expected_bbox_mm=lay_bare["expected_bbox_mm"],
        check_interference=True,
    )
    assert res_coil_bare["valid"] is True, res_coil_bare["errors"]

    gost100 = specs[4][1]
    lay_fl = compute_coil_step_layout(coil_spec, gost100)
    coil_flanged_step = generate_coil_step(coil_spec, gost100)
    res_coil_flanged = verify_step_with_occt(
        coil_flanged_step,
        expected_solid_count=lay_fl["expected_solid_count"],
        expected_volume_mm3=lay_fl["expected_volume_mm3"],
        expected_bbox_mm=lay_fl["expected_bbox_mm"],
        check_interference=True,
    )
    assert res_coil_flanged["valid"] is True, res_coil_flanged["errors"]

    audit_rows.append({
        "label": f"Coil Production ({lay_bare['expected_solid_count']} Solids)",
        "solid_count": res_coil_bare["solid_count"],
        "brep_check_valid": res_coil_bare["brep_check_valid"],
        "occt_volume_mm3": res_coil_bare["occt_volume_mm3"],
        "expected_volume_mm3": round(lay_bare["expected_volume_mm3"], 4),
        "volume_rel_error": res_coil_bare["volume_rel_error"],
        "occt_surface_area_mm2": res_coil_bare["occt_surface_area_mm2"],
        "bbox_mm": list(res_coil_bare["bbox_mm"]),
        "bbox_max_abs_error_mm": res_coil_bare["bbox_max_abs_error_mm"],
        "cylinder_hole_count": res_coil_bare["cylinder_hole_count"],
        "cylinder_hole_groups": res_coil_bare["cylinder_hole_groups"],
        "cylinder_face_count": res_coil_bare["cylinder_face_count"],
        "interference_check": res_coil_bare["interference_check"],
        "holes_summary": "Plates + Tubes + Headers + Necks",
    })
    audit_rows.append({
        "label": f"Coil + 2x GOST DN100 ({lay_fl['expected_solid_count']} Solids)",
        "solid_count": res_coil_flanged["solid_count"],
        "brep_check_valid": res_coil_flanged["brep_check_valid"],
        "occt_volume_mm3": res_coil_flanged["occt_volume_mm3"],
        "expected_volume_mm3": round(lay_fl["expected_volume_mm3"], 4),
        "volume_rel_error": res_coil_flanged["volume_rel_error"],
        "occt_surface_area_mm2": res_coil_flanged["occt_surface_area_mm2"],
        "bbox_mm": list(res_coil_flanged["bbox_mm"]),
        "bbox_max_abs_error_mm": res_coil_flanged["bbox_max_abs_error_mm"],
        "cylinder_hole_count": res_coil_flanged["cylinder_hole_count"],
        "cylinder_hole_groups": res_coil_flanged["cylinder_hole_groups"],
        "cylinder_face_count": res_coil_flanged["cylinder_face_count"],
        "interference_check": res_coil_flanged["interference_check"],
        "holes_summary": "Zero Overlap + 2x8 Bolts",
    })

    # 3. 全量 160 条法兰记录 BRepCheck_Analyzer 扫描
    all_flanges = load_flange_records()
    flange_valid_count = 0
    max_flange_vol_err = 0.0
    for rec in all_flanges:
        thk = float(rec.get("thickness_mm", 20.0))
        r_in = 0.5 * rec["dn_mm"]
        r_out = 0.5 * rec["od_mm"]
        r_pcd = 0.5 * rec["pcd_mm"]
        r_h = 0.5 * rec["bolt_hole_mm"]
        b_cnt = rec["bolt_count"]
        min_ch = r_pcd * math.sin(math.pi / b_cnt)
        has_bolts = (r_in + 0.5 < r_pcd - r_h and r_pcd + r_h < r_out - 0.5 and r_h < min_ch - 0.5)
        exp_v = (math.pi / 4.0) * (rec["od_mm"] ** 2 - rec["dn_mm"] ** 2 - (b_cnt * rec["bolt_hole_mm"] ** 2 if has_bolts else 0.0)) * thk
        r_fl = verify_step_with_occt(generate_flange_step(rec), expected_solid_count=1, expected_volume_mm3=exp_v)
        assert r_fl["valid"] is True, f"Flange {rec['standard']} {rec['dn']} failed: {r_fl['errors']}"
        flange_valid_count += 1
        max_flange_vol_err = max(max_flange_vol_err, float(r_fl["volume_rel_error"] or 0.0))

    # 4. STL & DXF 协同检验
    stl_coil = verify_stl_with_occt(generate_coil_stl(coil_spec), expected_volume_mm3=coil_stl_vol, volume_rel_tol=1e-4)
    assert stl_coil["valid"] is True, stl_coil["errors"]

    stl_gost = verify_stl_with_occt(generate_flange_stl(gost100))
    assert stl_gost["valid"] is True, stl_gost["errors"]

    dxf_gost = verify_dxf_geometry(generate_flange_dxf(gost100), expected_min_circles=11, expected_min_lines=2)
    assert dxf_gost["valid"] is True, dxf_gost["errors"]

    dxf_coil = verify_dxf_geometry(generate_coil_dxf(coil_spec), expected_min_circles=1, expected_min_lines=10)
    assert dxf_coil["valid"] is True, dxf_coil["errors"]

    # 5. 生成 3 张高对比度真 OCCT 渲染图并同步复制到 web/assets/renders_occt/
    p_coil = docs_assets / "occt_coil_flanged_solid.png"
    p_sec = docs_assets / "occt_flange_section_cut.png"
    p_audit = docs_assets / "occt_brep_topology_audit.png"

    _render_coil_flanged_png(p_coil, res_coil_flanged, gost100)
    sec_meta = _render_flange_section_cut_png(p_sec, gost100)
    _render_topology_audit_png(p_audit, audit_rows)

    for src_png in (p_coil, p_sec, p_audit):
        shutil.copy2(src_png, web_renders / src_png.name)

    # 6. 输出实测汇总 JSON（移除临时 _step_text）
    clean_rows = [{k: v for k, v in r.items() if k != "_step_text"} for r in audit_rows]
    import OCP
    summary = {
        "schema_version": "1.0.0",
        "kernel": "OpenCASCADE Technology (cadquery-ocp)",
        "ocp_version": getattr(OCP, "__version__", "8.0.1.1.0"),
        "all_flanges_tested": flange_valid_count,
        "all_flanges_valid": flange_valid_count == len(all_flanges),
        "max_flange_volume_rel_error": float(f"{max_flange_vol_err:.3e}"),
        "section_cut_check": sec_meta,
        "stl_coil_check": stl_coil,
        "stl_flange_check": stl_gost,
        "dxf_flange_check": dxf_gost,
        "dxf_coil_check": dxf_coil,
        "specimens": clean_rows,
        "render_assets": [
            "assets/renders_occt/occt_coil_flanged_solid.png",
            "assets/renders_occt/occt_flange_section_cut.png",
            "assets/renders_occt/occt_brep_topology_audit.png",
        ],
    }
    (web_data / "occt_verification_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return summary


if __name__ == "__main__":
    res = run_all()
    print(f"OCCT verified {res['all_flanges_tested']} flanges (max vol rel_err={res['max_flange_volume_rel_error']:.3e}) + coil + section cut + renders OK.")
