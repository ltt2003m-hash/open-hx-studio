"""零依赖 ISO 10303-21 (AP214/AP203) 参数化 B-Rep 三维实体 .step 导出与严格拓扑几何校验引擎。"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Tuple

from .cad_export import _coil_geom, _pos_float, _pos_int


def _norm_zero(val: float, digits: int = 6) -> float:
    """消除 -0.0 浮点残留并按精度归零。"""
    f = float(val)
    if abs(f) < 0.5 * (10.0 ** (-digits)):
        return 0.0
    return f + 0.0


def _fmt_real(val: float, digits: int = 6) -> str:
    """格式化 ISO 10303-21 实数（固定小数位，保障 Python 与 JS 字节级一致）。"""
    v = _norm_zero(val, digits)
    return f"{v:.{digits}f}"


def _fmt_pt(pt: Tuple[float, float, float]) -> str:
    return f"({_fmt_real(pt[0], 6)},{_fmt_real(pt[1], 6)},{_fmt_real(pt[2], 6)})"


def _fmt_dir(vec: Tuple[float, float, float]) -> str:
    mag = math.sqrt(vec[0] * vec[0] + vec[1] * vec[1] + vec[2] * vec[2])
    if mag < 1e-12:
        ux, uy, uz = 0.0, 0.0, 1.0
    else:
        ux, uy, uz = vec[0] / mag, vec[1] / mag, vec[2] / mag
    return f"({_fmt_real(ux, 8)},{_fmt_real(uy, 8)},{_fmt_real(uz, 8)})"


def _cross(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> Tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _dot(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _sub(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> Tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _norm_vec(v: Tuple[float, float, float]) -> Tuple[float, float, float]:
    m = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if m < 1e-12:
        return (0.0, 0.0, 1.0)
    return (v[0] / m, v[1] / m, v[2] / m)


class _StepBuilder:
    """ISO 10303-21 AP214 纯内存实体构建器（支持多独立闭合实体装配）。"""

    def __init__(self, product_name: str, description: str) -> None:
        self.product_name = product_name
        self.description = description
        self._entities: List[str] = []
        self.solids: List[int] = []

    def add(self, body: str) -> int:
        eid = len(self._entities) + 1
        self._entities.append(f"#{eid}={body};")
        return eid

    def pt(self, xyz: Tuple[float, float, float]) -> int:
        return self.add(f"CARTESIAN_POINT('',{_fmt_pt(xyz)})")

    def dir(self, vec: Tuple[float, float, float]) -> int:
        return self.add(f"DIRECTION('',{_fmt_dir(vec)})")

    def axis2(
        self,
        origin: Tuple[float, float, float],
        z_dir: Tuple[float, float, float],
        x_dir: Tuple[float, float, float],
    ) -> int:
        p = self.pt(origin)
        zd = self.dir(z_dir)
        xd = self.dir(x_dir)
        return self.add(f"AXIS2_PLACEMENT_3D('',#{p},#{zd},#{xd})")

    def vertex(self, xyz: Tuple[float, float, float]) -> int:
        p = self.pt(xyz)
        return self.add(f"VERTEX_POINT('',#{p})")

    def line_edge(
        self,
        v1: int,
        v2: int,
        p1: Tuple[float, float, float],
        p2: Tuple[float, float, float],
    ) -> int:
        dx, dy, dz = p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2]
        mag = math.sqrt(dx * dx + dy * dy + dz * dz)
        if mag < 1e-12:
            raise ValueError("Degenerate zero-length LINE edge in STEP builder.")
        p_id = self.pt(p1)
        d_id = self.dir((dx / mag, dy / mag, dz / mag))
        vec_id = self.add(f"VECTOR('',#{d_id},{_fmt_real(mag, 6)})")
        ln_id = self.add(f"LINE('',#{p_id},#{vec_id})")
        return self.add(f"EDGE_CURVE('',#{v1},#{v2},#{ln_id},.T.)")

    def circle_edge(
        self,
        v1: int,
        v2: int,
        center: Tuple[float, float, float],
        radius: float,
        z_dir: Tuple[float, float, float] = (0.0, 0.0, 1.0),
        x_dir: Tuple[float, float, float] = (1.0, 0.0, 0.0),
    ) -> int:
        ax = self.axis2(center, z_dir, x_dir)
        c_id = self.add(f"CIRCLE('',#{ax},{_fmt_real(radius, 6)})")
        return self.add(f"EDGE_CURVE('',#{v1},#{v2},#{c_id},.T.)")

    def oriented_loop(self, edge_specs: List[Tuple[int, bool]]) -> int:
        oe_ids: List[str] = []
        for ec_id, orient in edge_specs:
            flag = ".T." if orient else ".F."
            oe = self.add(f"ORIENTED_EDGE('',*,*,#{ec_id},{flag})")
            oe_ids.append(f"#{oe}")
        return self.add(f"EDGE_LOOP('',({','.join(oe_ids)}))")

    def adv_face(
        self,
        outer_loop: int,
        surf_id: int,
        same_sense: bool,
        inner_loops: Optional[List[int]] = None,
    ) -> int:
        fob = self.add(f"FACE_OUTER_BOUND('',#{outer_loop},.T.)")
        bounds = [f"#{fob}"]
        if inner_loops:
            for il in inner_loops:
                fb = self.add(f"FACE_BOUND('',#{il},.T.)")
                bounds.append(f"#{fb}")
        sense = ".T." if same_sense else ".F."
        bounds_str = ",".join(bounds)
        return self.add(f"ADVANCED_FACE('',({bounds_str}),#{surf_id},{sense})")

    def add_solid(self, name: str, face_ids: List[int]) -> int:
        faces_str = ",".join(f"#{f}" for f in face_ids)
        shell = self.add(f"CLOSED_SHELL('',({faces_str}))")
        solid = self.add(f"MANIFOLD_SOLID_BREP('{name}',#{shell})")
        self.solids.append(solid)
        return solid

    def add_box_solid(
        self,
        name: str,
        x0: float,
        y0: float,
        z0: float,
        x1: float,
        y1: float,
        z1: float,
    ) -> int:
        """构建独立闭合六面体 B-Rep 实体，保证外法线与 1.T.+1.F. 边配对。"""
        pts = [
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
        ]
        vs = [self.vertex(p) for p in pts]
        edge_pairs = [
            (0, 1), (1, 2), (2, 3), (3, 0),  # 0..3 底面边
            (4, 5), (5, 6), (6, 7), (7, 4),  # 4..7 顶面边
            (0, 4), (1, 5), (2, 6), (3, 7),  # 8..11 竖棱
        ]
        es = [self.line_edge(vs[a], vs[b], pts[a], pts[b]) for a, b in edge_pairs]

        # 每个面按外法线逆时针（右手定则指向实体外部）定义边环
        face_defs = [
            # 底面 -Z (0 -> 3 -> 2 -> 1)
            (pts[0], (0.0, 0.0, -1.0), (1.0, 0.0, 0.0), [(es[3], False), (es[2], False), (es[1], False), (es[0], False)]),
            # 顶面 +Z (4 -> 5 -> 6 -> 7)
            (pts[4], (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), [(es[4], True), (es[5], True), (es[6], True), (es[7], True)]),
            # 前面 -Y (0 -> 1 -> 5 -> 4)
            (pts[0], (0.0, -1.0, 0.0), (1.0, 0.0, 0.0), [(es[0], True), (es[9], True), (es[4], False), (es[8], False)]),
            # 后面 +Y (2 -> 3 -> 7 -> 6)
            (pts[2], (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0), [(es[2], True), (es[11], True), (es[6], False), (es[10], False)]),
            # 右面 +X (1 -> 2 -> 6 -> 5)
            (pts[1], (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), [(es[1], True), (es[10], True), (es[5], False), (es[9], False)]),
            # 左面 -X (3 -> 0 -> 4 -> 7)
            (pts[3], (-1.0, 0.0, 0.0), (0.0, -1.0, 0.0), [(es[3], True), (es[8], True), (es[7], False), (es[11], False)]),
        ]
        faces: List[int] = []
        for orig, n_dir, x_dir, eloop in face_defs:
            ax = self.axis2(orig, n_dir, x_dir)
            pl = self.add(f"PLANE('',#{ax})")
            lp = self.oriented_loop(eloop)
            faces.append(self.adv_face(lp, pl, True))
        return self.add_solid(name, faces)

    def add_perforated_cylinder_solid(
        self,
        name: str,
        cx: float,
        cy: float,
        z0: float,
        z1: float,
        r_outer: float,
        holes: Optional[List[Tuple[float, float, float]]] = None,
    ) -> int:
        """构建带任意通孔（中心孔、螺栓孔、管孔）的半圆剖分圆柱体 B-Rep 实体。"""
        hole_list = list(holes or [])
        faces: List[int] = []

        # 外圆柱面（拆分为 [0, pi] 与 [pi, 2pi] 两个半圆柱，same_sense=.T.）
        vb0 = self.vertex((cx + r_outer, cy, z0))
        vb1 = self.vertex((cx - r_outer, cy, z0))
        vt0 = self.vertex((cx + r_outer, cy, z1))
        vt1 = self.vertex((cx - r_outer, cy, z1))

        cb1 = self.circle_edge(vb0, vb1, (cx, cy, z0), r_outer)
        cb2 = self.circle_edge(vb1, vb0, (cx, cy, z0), r_outer)
        ct1 = self.circle_edge(vt0, vt1, (cx, cy, z1), r_outer)
        ct2 = self.circle_edge(vt1, vt0, (cx, cy, z1), r_outer)
        ev0 = self.line_edge(vb0, vt0, (cx + r_outer, cy, z0), (cx + r_outer, cy, z1))
        ev1 = self.line_edge(vb1, vt1, (cx - r_outer, cy, z0), (cx - r_outer, cy, z1))

        cyl_out = self.add(f"CYLINDRICAL_SURFACE('',#{self.axis2((cx, cy, z0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))},{_fmt_real(r_outer, 6)})")
        lp_o1 = self.oriented_loop([(cb1, True), (ev1, True), (ct1, False), (ev0, False)])
        lp_o2 = self.oriented_loop([(cb2, True), (ev0, True), (ct2, False), (ev1, False)])
        faces.append(self.adv_face(lp_o1, cyl_out, True))
        faces.append(self.adv_face(lp_o2, cyl_out, True))

        top_inner_loops: List[int] = []
        bot_inner_loops: List[int] = []

        # 每个内孔拆分为两半圆柱，same_sense=.F.（法线指向孔心=指向实体外部）
        for hx, hy, hr in hole_list:
            hvb0 = self.vertex((hx + hr, hy, z0))
            hvb1 = self.vertex((hx - hr, hy, z0))
            hvt0 = self.vertex((hx + hr, hy, z1))
            hvt1 = self.vertex((hx - hr, hy, z1))

            hcb1 = self.circle_edge(hvb0, hvb1, (hx, hy, z0), hr)
            hcb2 = self.circle_edge(hvb1, hvb0, (hx, hy, z0), hr)
            hct1 = self.circle_edge(hvt0, hvt1, (hx, hy, z1), hr)
            hct2 = self.circle_edge(hvt1, hvt0, (hx, hy, z1), hr)
            hev0 = self.line_edge(hvb0, hvt0, (hx + hr, hy, z0), (hx + hr, hy, z1))
            hev1 = self.line_edge(hvb1, hvt1, (hx - hr, hy, z0), (hx - hr, hy, z1))

            cyl_hole = self.add(f"CYLINDRICAL_SURFACE('',#{self.axis2((hx, hy, z0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))},{_fmt_real(hr, 6)})")
            lp_h1 = self.oriented_loop([(hcb1, False), (hev0, True), (hct1, True), (hev1, False)])
            lp_h2 = self.oriented_loop([(hcb2, False), (hev1, True), (hct2, True), (hev0, False)])
            faces.append(self.adv_face(lp_h1, cyl_hole, False))
            faces.append(self.adv_face(lp_h2, cyl_hole, False))

            # 顶面内孔环需顺时针（从+Z俯视）；底面内孔环逆时针（从-Z仰视为顺时针）
            top_inner_loops.append(self.oriented_loop([(hct2, False), (hct1, False)]))
            bot_inner_loops.append(self.oriented_loop([(hcb1, True), (hcb2, True)]))

        # 顶面 (+Z) 与底面 (-Z)
        pl_top = self.add(f"PLANE('',#{self.axis2((cx, cy, z1), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))})")
        lp_top_out = self.oriented_loop([(ct1, True), (ct2, True)])
        faces.append(self.adv_face(lp_top_out, pl_top, True, top_inner_loops))

        pl_bot = self.add(f"PLANE('',#{self.axis2((cx, cy, z0), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0))})")
        lp_bot_out = self.oriented_loop([(cb2, False), (cb1, False)])
        faces.append(self.adv_face(lp_bot_out, pl_bot, True, bot_inner_loops))

        return self.add_solid(name, faces)

    def add_spiral_wall_solid(
        self,
        name: str,
        r_start: float,
        pitch_pair: float,
        plate_thk: float,
        width_z: float,
        turns: int,
        z0: float = 0.0,
    ) -> int:
        """采用偏心交替圆心半圆柱面 (y=0 处 C1 相切) 构建严格闭合螺旋板实体。"""
        half_thk = 0.5 * plate_thk
        dx_shift = 0.5 * pitch_pair
        n_halves = 2 * turns
        z1 = z0 + width_z

        # 生成各半圈接合点 (位于 y=0 轴) 的内外顶点与垂直棱
        stations: List[Tuple[int, int, int, int, float, float, int, int]] = []
        for k in range(n_halves + 1):
            m = k // 2
            if k % 2 == 0:
                # 偶数站点：从 x > 0 处进入上半圆（中心在 (0, 0)）
                r_mid = r_start + m * pitch_pair
                x_in = r_mid - half_thk
                x_out = r_mid + half_thk
            else:
                # 奇数站点：位于 x < 0 处，上半圆与下半圆在 y=0 处 C1 相切
                r_mid = r_start + m * pitch_pair
                x_in = -(r_mid - half_thk)
                x_out = -(r_mid + half_thk)

            p_ib = (x_in, 0.0, z0)
            p_ob = (x_out, 0.0, z0)
            p_it = (x_in, 0.0, z1)
            p_ot = (x_out, 0.0, z1)
            vib = self.vertex(p_ib)
            vob = self.vertex(p_ob)
            vit = self.vertex(p_it)
            vot = self.vertex(p_ot)
            ev_i = self.line_edge(vib, vit, p_ib, p_it)
            ev_o = self.line_edge(vob, vot, p_ob, p_ot)
            stations.append((vib, vob, vit, vot, x_in, x_out, ev_i, ev_o))

        faces: List[int] = []
        # 端头径向封口面（k=0 处，外法线指向 -Y；k=n_halves 处，外法线指向 +Y 或 -Y）
        # k=0 时从 (x_in, 0) 到 (x_out, 0) 为 +X，螺旋向 +Y 展开，故端面法线为 -Y
        s0 = stations[0]
        eb_start = self.line_edge(s0[0], s0[1], (s0[4], 0.0, z0), (s0[5], 0.0, z0))
        et_start = self.line_edge(s0[2], s0[3], (s0[4], 0.0, z1), (s0[5], 0.0, z1))
        pl_start = self.add(f"PLANE('',#{self.axis2((s0[4], 0.0, z0), (0.0, -1.0, 0.0), (1.0, 0.0, 0.0))})")
        lp_start = self.oriented_loop([(eb_start, True), (s0[7], True), (et_start, False), (s0[6], False)])
        faces.append(self.adv_face(lp_start, pl_start, True))

        # 末端径向封口面 (n_halves 为偶数时末端在 +X，螺旋由 -Y 方向进入，故端面外法线为 +Y)
        s_end = stations[n_halves]
        eb_end = self.line_edge(s_end[0], s_end[1], (s_end[4], 0.0, z0), (s_end[5], 0.0, z0))
        et_end = self.line_edge(s_end[2], s_end[3], (s_end[4], 0.0, z1), (s_end[5], 0.0, z1))
        pl_end = self.add(f"PLANE('',#{self.axis2((s_end[4], 0.0, z0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0))})")
        lp_end = self.oriented_loop([(eb_end, False), (s_end[6], True), (et_end, True), (s_end[7], False)])
        faces.append(self.adv_face(lp_end, pl_end, True))

        # 用于接合上下半圈之间的径向分割线（共享于相邻底/顶平面片）
        prev_eb_sep = eb_start
        prev_et_sep = et_start

        for k in range(n_halves):
            m = k // 2
            sa = stations[k]
            sb = stations[k + 1]

            if k % 2 == 0:
                # 偶数半圈：上半圆 theta in [0, pi]，圆心 (0, 0)
                cx_k = 0.0
                r_mid = r_start + m * pitch_pair
            else:
                # 奇数半圈：下半圆 theta in [pi, 2pi]，圆心 (dx_shift, 0)
                cx_k = dx_shift
                r_mid = r_start + m * pitch_pair + dx_shift

            r_in = r_mid - half_thk
            r_out = r_mid + half_thk

            # 内弧与外弧圆边（均按逆时针从 sa 到 sb）
            c_ib = self.circle_edge(sa[0], sb[0], (cx_k, 0.0, z0), r_in)
            c_it = self.circle_edge(sa[2], sb[2], (cx_k, 0.0, z1), r_in)
            c_ob = self.circle_edge(sa[1], sb[1], (cx_k, 0.0, z0), r_out)
            c_ot = self.circle_edge(sa[3], sb[3], (cx_k, 0.0, z1), r_out)

            # 内圆柱壁（same_sense=.F.，指向圆心即远离板厚方向）
            cyl_in = self.add(f"CYLINDRICAL_SURFACE('',#{self.axis2((cx_k, 0.0, z0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))},{_fmt_real(r_in, 6)})")
            lp_in = self.oriented_loop([(c_ib, False), (sa[6], True), (c_it, True), (sb[6], False)])
            faces.append(self.adv_face(lp_in, cyl_in, False))

            # 外圆柱壁（same_sense=.T.，径向朝外）
            cyl_out = self.add(f"CYLINDRICAL_SURFACE('',#{self.axis2((cx_k, 0.0, z0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))},{_fmt_real(r_out, 6)})")
            lp_out = self.oriented_loop([(c_ob, True), (sb[7], True), (c_ot, False), (sa[7], False)])
            faces.append(self.adv_face(lp_out, cyl_out, True))

            if k < n_halves - 1:
                next_eb_sep = self.line_edge(sb[0], sb[1], (sb[4], 0.0, z0), (sb[5], 0.0, z0))
                next_et_sep = self.line_edge(sb[2], sb[3], (sb[4], 0.0, z1), (sb[5], 0.0, z1))
            else:
                next_eb_sep = eb_end
                next_et_sep = et_end

            # 顶面 (+Z) 与底面 (-Z) 环片
            pl_top = self.add(f"PLANE('',#{self.axis2((cx_k, 0.0, z1), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))})")
            lp_top = self.oriented_loop([(prev_et_sep, True), (c_ot, True), (next_et_sep, False), (c_it, False)])
            faces.append(self.adv_face(lp_top, pl_top, True))

            pl_bot = self.add(f"PLANE('',#{self.axis2((cx_k, 0.0, z0), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0))})")
            lp_bot = self.oriented_loop([(prev_eb_sep, False), (c_ib, True), (next_eb_sep, True), (c_ob, False)])
            faces.append(self.adv_face(lp_bot, pl_bot, True))

            prev_eb_sep = next_eb_sep
            prev_et_sep = next_et_sep

        return self.add_solid(name, faces)

    def build(self) -> str:
        """封装完整 ISO 10303-21 AP214 ASCII 文件文本。"""
        if not self.solids:
            raise ValueError("STEP assembly must contain at least one MANIFOLD_SOLID_BREP.")

        app_ctx = self.add("APPLICATION_CONTEXT('automotive design')")
        self.add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#{app_ctx})")
        prod_ctx = self.add(f"PRODUCT_CONTEXT('',# {app_ctx},'mechanical')".replace("# ", "#"))
        prod = self.add(f"PRODUCT('{self.product_name}','{self.product_name}','{self.description}',(#{prod_ctx}))")
        pdf = self.add(f"PRODUCT_DEFINITION_FORMATION('1.0','',#{prod})")
        pdc = self.add(f"PRODUCT_DEFINITION_CONTEXT('part definition',#{app_ctx},'design')")
        pd = self.add(f"PRODUCT_DEFINITION('design','',#{pdf},#{pdc})")
        pds = self.add(f"PRODUCT_DEFINITION_SHAPE('','',#{pd})")

        u_len = self.add("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))")
        u_ang = self.add("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))")
        u_sol = self.add("(NAMED_UNIT(*)SOLID_ANGLE_UNIT()SI_UNIT($,.STERADIAN.))")
        unc = self.add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-06),#{u_len},'distance_accuracy_value','CONFUSION ACCURACY')")
        ctx = self.add(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#{unc}))GLOBAL_UNIT_ASSIGNED_CONTEXT((#{u_len},#{u_ang},#{u_sol}))REPRESENTATION_CONTEXT('Context3D','3D Context'))")

        rep_axis = self.axis2((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))
        items_str = ",".join(f"#{s}" for s in self.solids) + f",#{rep_axis}"
        brep_rep = self.add(f"ADVANCED_BREP_SHAPE_REPRESENTATION('',({items_str}),#{ctx})")
        self.add(f"SHAPE_DEFINITION_REPRESENTATION(#{pds},#{brep_rep})")

        lines = [
            "ISO-10303-21;",
            "HEADER;",
            "FILE_DESCRIPTION(('OpenHX-Studio Zero-Dependency AP214 B-Rep STEP'),'2;1');",
            f"FILE_NAME('{self.product_name}.step','2026-01-01T00:00:00',('OpenHX-Studio'),('OpenHX-Studio'),'OpenHX-Studio STEP Kernel','OpenHX-Studio','');",
            "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));",
            "ENDSEC;",
            "DATA;",
            *self._entities,
            "ENDSEC;",
            "END-ISO-10303-21;",
        ]
        return "\n".join(lines) + "\n"


def generate_flange_step(
    record: Dict[str, Any],
    thickness_mm: Optional[float] = None,
    bore_mm: Optional[float] = None,
) -> str:
    """生成带真实中心孔与全部螺栓孔的 ISO 10303-21 AP214 法兰 B-Rep 三维实体 (.step)。"""
    dn_mm = _pos_float(record["dn_mm"], "dn_mm")
    bore = _pos_float(bore_mm, "bore_mm") if bore_mm is not None else dn_mm
    od = _pos_float(record["od_mm"], "od_mm")
    pcd = _pos_float(record["pcd_mm"], "pcd_mm")
    bolt_count = _pos_int(record["bolt_count"], "bolt_count", min_val=3)
    bolt_hole = _pos_float(record["bolt_hole_mm"], "bolt_hole_mm")
    thk = _pos_float(thickness_mm if thickness_mm is not None else record.get("thickness_mm", 20.0), "thickness_mm")
    if bore >= od:
        raise ValueError("bore_mm must be < od_mm.")

    r_inner = 0.5 * bore
    r_outer = 0.5 * od
    r_pcd = 0.5 * pcd
    r_hole = 0.5 * bolt_hole

    holes: List[Tuple[float, float, float]] = [(0.0, 0.0, r_inner)]
    min_chord_half = r_pcd * math.sin(math.pi / bolt_count)
    if r_inner + 0.5 < r_pcd - r_hole and r_pcd + r_hole < r_outer - 0.5 and r_hole < min_chord_half - 0.5:
        for i in range(bolt_count):
            ang = 2.0 * math.pi * (i + 0.5) / bolt_count
            holes.append((r_pcd * math.cos(ang), r_pcd * math.sin(ang), r_hole))

    dn_lbl = str(record.get("dn", f"DN{int(round(dn_mm))}"))
    builder = _StepBuilder(f"flange_{dn_lbl}", f"{record.get('standard', 'STD')} {dn_lbl}")
    builder.add_perforated_cylinder_solid(f"Flange_{dn_lbl}", 0.0, 0.0, 0.0, thk, r_outer, holes)
    return builder.build()


def generate_coil_step(
    spec: Dict[str, Any],
    flange_record: Optional[Dict[str, Any]] = None,
) -> str:
    """生成翅片盘管多实体装配 B-Rep .step（芯体、左右集管、上下安装槽独立 CLOSED_SHELL）。"""
    g = _coil_geom(spec)
    fl, fh, depth, hdr_w = g["fl"], g["fh"], g["depth"], g["header_w"]

    builder = _StepBuilder("open_hx_coil", "Parametric Finned-Tube Coil Assembly")
    builder.add_box_solid("Core_Envelope", 0.0, 0.0, 0.0, fl, fh, depth)
    builder.add_box_solid("Header_Left", -hdr_w - 1.0, 10.0, 10.0, -1.0, fh - 10.0, depth - 10.0)
    builder.add_box_solid("Header_Right", fl + 1.0, 10.0, 10.0, fl + hdr_w + 1.0, fh - 10.0, depth - 10.0)
    builder.add_box_solid("Channel_Top", 0.0, fh + 1.0, 0.0, fl, fh + 25.0, depth)
    builder.add_box_solid("Channel_Bottom", 0.0, -25.0, 0.0, fl, -1.0, depth)

    if flange_record is not None:
        r_in = 0.5 * _pos_float(flange_record["dn_mm"], "dn_mm")
        r_out = 0.5 * _pos_float(flange_record["od_mm"], "od_mm")
        r_pcd = 0.5 * _pos_float(flange_record["pcd_mm"], "pcd_mm")
        b_cnt = _pos_int(flange_record["bolt_count"], "bolt_count", min_val=3)
        r_h = 0.5 * _pos_float(flange_record["bolt_hole_mm"], "bolt_hole_mm")
        f_thk = _pos_float(flange_record.get("thickness_mm", 20.0), "thickness_mm")
        f_holes: List[Tuple[float, float, float]] = [(0.0, 0.0, r_in)]
        min_ch = r_pcd * math.sin(math.pi / b_cnt)
        if r_in + 0.5 < r_pcd - r_h and r_pcd + r_h < r_out - 0.5 and r_h < min_ch - 0.5:
            for i in range(b_cnt):
                ang = 2.0 * math.pi * (i + 0.5) / b_cnt
                f_holes.append((r_pcd * math.cos(ang), r_pcd * math.sin(ang), r_h))
        z_f0 = -f_thk - 5.0
        z_f1 = -5.0
        cx_noz = -0.5 * hdr_w - 1.0
        cy_in = 0.75 * fh
        cy_out = 0.25 * fh
        f_holes_in = [(cx_noz + hx, cy_in + hy, hr) for hx, hy, hr in f_holes]
        f_holes_out = [(cx_noz + hx, cy_out + hy, hr) for hx, hy, hr in f_holes]
        builder.add_perforated_cylinder_solid("Nozzle_Flange_In", cx_noz, cy_in, z_f0, z_f1, r_out, f_holes_in)
        builder.add_perforated_cylinder_solid("Nozzle_Flange_Out", cx_noz, cy_out, z_f0, z_f1, r_out, f_holes_out)

    return builder.build()


def _split_top_args(arg_str: str) -> List[str]:
    """按顶层逗号拆分 STEP 实体参数，保留括号与单引号字符串完整。"""
    args: List[str] = []
    buf: List[str] = []
    depth = 0
    in_str = False
    i = 0
    while i < len(arg_str):
        ch = arg_str[i]
        if ch == "'":
            in_str = not in_str
            buf.append(ch)
        elif not in_str:
            if ch == "(":
                depth += 1
                buf.append(ch)
            elif ch == ")":
                depth -= 1
                buf.append(ch)
            elif ch == "," and depth == 0:
                args.append("".join(buf).strip())
                buf = []
                i += 1
                continue
            else:
                buf.append(ch)
        else:
            buf.append(ch)
        i += 1
    if buf or args:
        args.append("".join(buf).strip())
    return args


def _parse_refs(expr: str) -> List[int]:
    return [int(m) for m in re.findall(r"#(\d+)", expr)]


def _parse_tuple_floats(expr: str) -> Tuple[float, float, float]:
    s = expr.strip()
    if s.startswith("(") and s.endswith(")"):
        s = s[1:-1]
    parts = [float(p.strip()) for p in s.split(",") if p.strip()]
    if len(parts) == 2:
        return (parts[0], parts[1], 0.0)
    return (parts[0], parts[1], parts[2])


def _strip_comments_and_strings(text: str) -> str:
    no_comments = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"'([^']|'')*'", "''", no_comments)


def validate_step_ap214(step_text: str) -> Dict[str, Any]:
    """严格校验 ISO 10303-21 AP214/AP203 语法、引用完整性、欧拉-庞加莱拓扑、顶点残差与正体积。"""
    errors: List[str] = []
    if not step_text or not step_text.isascii():
        errors.append("STEP text must be non-empty ASCII.")
        return {"valid": False, "errors": errors, "solid_count": 0, "solids": [], "max_vertex_residual_mm": 0.0}

    stripped = step_text.strip()
    if not stripped.startswith("ISO-10303-21;"):
        errors.append("Missing ISO-10303-21; header marker.")
    if not stripped.endswith("END-ISO-10303-21;"):
        errors.append("Missing END-ISO-10303-21; footer marker.")
    if "HEADER;" not in stripped or "DATA;" not in stripped:
        errors.append("Missing HEADER; or DATA; section.")

    scrubbed = _strip_comments_and_strings(stripped)
    if re.search(r"\b(nan|inf|infinity)\b", scrubbed, flags=re.I):
        errors.append("Non-finite coordinate (NaN/Infinity) detected in STEP.")

    # 提取 DATA 段实体
    m_data = re.search(r"DATA;(.*)ENDSEC;", stripped, flags=re.S)
    if not m_data:
        errors.append("Could not locate DATA; ... ENDSEC; block.")
        return {"valid": False, "errors": errors, "solid_count": 0, "solids": [], "max_vertex_residual_mm": 0.0}

    data_body = m_data.group(1)
    # 按引号外分号拆行
    statements: List[str] = []
    cur: List[str] = []
    in_s = False
    for ch in data_body:
        if ch == "'":
            in_s = not in_s
            cur.append(ch)
        elif ch == ";" and not in_s:
            stmt = "".join(cur).strip()
            if stmt:
                statements.append(stmt)
            cur = []
        else:
            cur.append(ch)

    entities: Dict[int, Tuple[str, str]] = {}
    for stmt in statements:
        m = re.match(r"^#(\d+)\s*=\s*(.+)$", stmt, flags=re.S)
        if not m:
            errors.append(f"Malformed DATA statement: {stmt[:60]}")
            continue
        eid = int(m.group(1))
        if eid in entities:
            errors.append(f"Duplicate entity ID #{eid}.")
            continue
        rhs = m.group(2).strip()
        if rhs.startswith("(") and rhs.endswith(")"):
            entities[eid] = ("COMPLEX", rhs)
        else:
            m2 = re.match(r"^([A-Z0-9_]+)\s*\((.*)\)$", rhs, flags=re.S)
            if not m2:
                errors.append(f"Malformed entity #{eid}: {rhs[:60]}")
                continue
            entities[eid] = (m2.group(1), m2.group(2))

    # 校验全部引用 #id 已定义
    for eid, (_, raw_args) in entities.items():
        clean_args = re.sub(r"'([^']|'')*'", "''", raw_args)
        for ref in _parse_refs(clean_args):
            if ref not in entities:
                errors.append(f"Unresolved reference #{ref} in entity #{eid}.")

    if errors:
        return {"valid": False, "errors": errors, "solid_count": 0, "solids": [], "max_vertex_residual_mm": 0.0}

    # 几何求值辅助函数
    def get_pt(eid: int) -> Tuple[float, float, float]:
        _, args = entities[eid]
        parts = _split_top_args(args)
        return _parse_tuple_floats(parts[1])

    def get_dir(eid: int) -> Tuple[float, float, float]:
        _, args = entities[eid]
        parts = _split_top_args(args)
        return _norm_vec(_parse_tuple_floats(parts[1]))

    def get_axis2(eid: int) -> Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]:
        _, args = entities[eid]
        parts = _split_top_args(args)
        orig = get_pt(int(parts[1].lstrip("#")))
        w = get_dir(int(parts[2].lstrip("#"))) if len(parts) > 2 and parts[2] != "$" else (0.0, 0.0, 1.0)
        if len(parts) > 3 and parts[3] != "$":
            u_raw = get_dir(int(parts[3].lstrip("#")))
            u = _norm_vec(_sub(u_raw, (w[0] * _dot(u_raw, w), w[1] * _dot(u_raw, w), w[2] * _dot(u_raw, w))))
        else:
            ref = (1.0, 0.0, 0.0) if abs(w[0]) < 0.9 else (0.0, 1.0, 0.0)
            u = _norm_vec(_cross(ref, w))
        v = _norm_vec(_cross(w, u))
        return orig, u, v, w

    def get_vertex_pt(eid: int) -> Tuple[float, float, float]:
        _, args = entities[eid]
        parts = _split_top_args(args)
        return get_pt(int(parts[1].lstrip("#")))

    max_residual = 0.0
    solids_info: List[Dict[str, Any]] = []

    brep_reps = [eid for eid, (etype, _) in entities.items() if etype == "ADVANCED_BREP_SHAPE_REPRESENTATION"]
    if not brep_reps:
        errors.append("Missing ADVANCED_BREP_SHAPE_REPRESENTATION.")

    solid_ids = [eid for eid, (etype, _) in entities.items() if etype == "MANIFOLD_SOLID_BREP"]
    if not solid_ids:
        errors.append("No MANIFOLD_SOLID_BREP solids found.")

    for sid in solid_ids:
        _, s_args = entities[sid]
        s_parts = _split_top_args(s_args)
        solid_name = s_parts[0].strip("'")
        shell_id = int(s_parts[1].lstrip("#"))
        sh_type, sh_args = entities[shell_id]
        if sh_type != "CLOSED_SHELL":
            errors.append(f"MANIFOLD_SOLID_BREP #{sid} does not reference a CLOSED_SHELL.")
            continue
        sh_parts = _split_top_args(sh_args)
        face_ids = _parse_refs(sh_parts[1])

        ec_counts: Dict[int, List[int]] = {}
        verts_in_shell: set[int] = set()
        edges_in_shell: set[int] = set()
        inner_rings = 0
        vol3 = 0.0
        xs: List[float] = []
        ys: List[float] = []
        zs: List[float] = []

        for fid in face_ids:
            ft, f_args = entities[fid]
            if ft != "ADVANCED_FACE":
                errors.append(f"Shell #{shell_id} contains non-ADVANCED_FACE #{fid}.")
                continue
            fp = _split_top_args(f_args)
            bound_ids = _parse_refs(fp[1])
            surf_id = int(fp[2].lstrip("#"))
            face_same_sense = (fp[3].strip() == ".T.")

            surf_type, surf_args = entities[surf_id]
            sp = _split_top_args(surf_args)
            surf_ax = get_axis2(int(sp[1].lstrip("#")))
            surf_r = float(sp[2]) if surf_type == "CYLINDRICAL_SURFACE" else 0.0

            o_s, u_s, v_s, w_s = surf_ax
            if surf_type == "PLANE":
                n_eff = w_s if face_same_sense else (-w_s[0], -w_s[1], -w_s[2])
                u_eff = u_s if face_same_sense else v_s
                v_eff = v_s if face_same_sense else u_s
                plane_area = 0.0
            elif surf_type == "CYLINDRICAL_SURFACE":
                cyl_tz_area = 0.0

            for bid in bound_ids:
                bt, b_args = entities[bid]
                if bt == "FACE_BOUND":
                    inner_rings += 1
                elif bt != "FACE_OUTER_BOUND":
                    errors.append(f"Unexpected bound type {bt} in face #{fid}.")
                    continue
                bp = _split_top_args(b_args)
                loop_id = int(bp[1].lstrip("#"))
                bound_orient = (bp[2].strip() == ".T.")
                _, l_args = entities[loop_id]
                lp = _split_top_args(l_args)
                oe_ids = _parse_refs(lp[1])

                cyl_loops_theta_z: List[Tuple[float, float]] = []
                bound_plane_area = 0.0
                bound_cyl_tz_area = 0.0

                for oe_id in oe_ids:
                    _, oe_args = entities[oe_id]
                    oep = _split_top_args(oe_args)
                    ec_id = int(oep[3].lstrip("#"))
                    oe_orient = (oep[4].strip() == ".T.")
                    edges_in_shell.add(ec_id)

                    _, ec_args = entities[ec_id]
                    ecp = _split_top_args(ec_args)
                    v_start = int(ecp[1].lstrip("#"))
                    v_end = int(ecp[2].lstrip("#"))
                    curve_id = int(ecp[3].lstrip("#"))
                    ec_sense = (ecp[4].strip() == ".T.")
                    eff_fwd = (oe_orient == ec_sense) if bound_orient else (oe_orient != ec_sense)

                    rec = ec_counts.setdefault(ec_id, [0, 0])
                    if eff_fwd:
                        rec[0] += 1
                    else:
                        rec[1] += 1

                    verts_in_shell.add(v_start)
                    verts_in_shell.add(v_end)
                    p_st = get_vertex_pt(v_start)
                    p_en = get_vertex_pt(v_end)

                    # 顶点到曲面残差
                    for vp in (p_st, p_en):
                        d = _sub(vp, o_s)
                        if surf_type == "PLANE":
                            res_s = abs(_dot(d, w_s))
                        elif surf_type == "CYLINDRICAL_SURFACE":
                            dz_s = _dot(d, w_s)
                            d_perp = _sub(d, (w_s[0] * dz_s, w_s[1] * dz_s, w_s[2] * dz_s))
                            res_s = abs(math.sqrt(_dot(d_perp, d_perp)) - surf_r)
                        else:
                            res_s = 0.0
                        if res_s > max_residual:
                            max_residual = res_s

                    # 顶点到曲线残差 + 边弧离散采样
                    ct, c_args = entities[curve_id]
                    cp = _split_top_args(c_args)
                    if ct == "LINE":
                        l_p0 = get_pt(int(cp[1].lstrip("#")))
                        _, vec_args = entities[int(cp[2].lstrip("#"))]
                        vp_dir = get_dir(int(_split_top_args(vec_args)[1].lstrip("#")))
                        for vp in (p_st, p_en):
                            dl = _sub(vp, l_p0)
                            proj = _dot(dl, vp_dir)
                            perp = _sub(dl, (vp_dir[0] * proj, vp_dir[1] * proj, vp_dir[2] * proj))
                            res_c = math.sqrt(_dot(perp, perp))
                            if res_c > max_residual:
                                max_residual = res_c
                        seg_pts = [p_st, p_en] if eff_fwd else [p_en, p_st]
                    elif ct == "CIRCLE":
                        o_c, u_c, v_c, w_c = get_axis2(int(cp[1].lstrip("#")))
                        r_c = float(cp[2])
                        for vp in (p_st, p_en):
                            dc = _sub(vp, o_c)
                            res_c = math.hypot(_dot(dc, w_c), math.hypot(_dot(dc, u_c), _dot(dc, v_c)) - r_c)
                            if res_c > max_residual:
                                max_residual = res_c
                        th_st = math.atan2(_dot(_sub(p_st, o_c), v_c), _dot(_sub(p_st, o_c), u_c))
                        th_en = math.atan2(_dot(_sub(p_en, o_c), v_c), _dot(_sub(p_en, o_c), u_c))
                        dth = (th_en - th_st) % (2.0 * math.pi)
                        if dth <= 1e-9:
                            dth = 2.0 * math.pi
                        n_seg = 64
                        seg_pts = []
                        if eff_fwd:
                            for s_i in range(n_seg + 1):
                                th = th_st + (s_i / n_seg) * dth
                                seg_pts.append((
                                    o_c[0] + r_c * (math.cos(th) * u_c[0] + math.sin(th) * v_c[0]),
                                    o_c[1] + r_c * (math.cos(th) * u_c[1] + math.sin(th) * v_c[1]),
                                    o_c[2] + r_c * (math.cos(th) * u_c[2] + math.sin(th) * v_c[2]),
                                ))
                        else:
                            for s_i in range(n_seg + 1):
                                th = th_en - (s_i / n_seg) * dth
                                seg_pts.append((
                                    o_c[0] + r_c * (math.cos(th) * u_c[0] + math.sin(th) * v_c[0]),
                                    o_c[1] + r_c * (math.cos(th) * u_c[1] + math.sin(th) * v_c[1]),
                                    o_c[2] + r_c * (math.cos(th) * u_c[2] + math.sin(th) * v_c[2]),
                                ))
                    else:
                        seg_pts = [p_st, p_en] if eff_fwd else [p_en, p_st]

                    for pt_s in seg_pts:
                        xs.append(pt_s[0])
                        ys.append(pt_s[1])
                        zs.append(pt_s[2])

                    if surf_type == "PLANE":
                        for k_i in range(len(seg_pts) - 1):
                            pa, pb = seg_pts[k_i], seg_pts[k_i + 1]
                            ua, va = _dot(_sub(pa, o_s), u_eff), _dot(_sub(pa, o_s), v_eff)
                            ub, vb = _dot(_sub(pb, o_s), u_eff), _dot(_sub(pb, o_s), v_eff)
                            bound_plane_area += 0.5 * (ua * vb - ub * va)
                    elif surf_type == "CYLINDRICAL_SURFACE":
                        th_prev: Optional[float] = cyl_loops_theta_z[-1][0] if cyl_loops_theta_z else None
                        for k_i, pt_s in enumerate(seg_pts):
                            ds = _sub(pt_s, o_s)
                            z_loc = _dot(ds, w_s)
                            th_raw = math.atan2(_dot(ds, v_s), _dot(ds, u_s))
                            if th_prev is not None:
                                diff = th_raw - th_prev
                                while diff > math.pi:
                                    th_raw -= 2.0 * math.pi
                                    diff -= 2.0 * math.pi
                                while diff < -math.pi:
                                    th_raw += 2.0 * math.pi
                                    diff += 2.0 * math.pi
                            th_prev = th_raw
                            if k_i > 0:
                                th0, z0_l = cyl_loops_theta_z[-1]
                                ou = _dot(o_s, u_s)
                                ov = _dot(o_s, v_s)
                                F0 = surf_r * (ou * math.sin(th0) - ov * math.cos(th0) + surf_r * th0)
                                F1 = surf_r * (ou * math.sin(th_raw) - ov * math.cos(th_raw) + surf_r * th_raw)
                                z_mid = 0.5 * (z0_l + z_loc)
                                vol3 -= z_mid * (F1 - F0)
                                bound_cyl_tz_area += 0.5 * (th0 * z_loc - th_raw * z0_l)
                            cyl_loops_theta_z.append((th_raw, z_loc))

                if surf_type == "PLANE":
                    plane_area += bound_plane_area
                    if bt == "FACE_OUTER_BOUND" and bound_plane_area <= 0.0:
                        errors.append(f"Plane face #{fid} outer loop has inverted orientation.")
                    elif bt == "FACE_BOUND" and bound_plane_area >= 0.0:
                        errors.append(f"Plane face #{fid} inner hole loop has inverted orientation.")
                elif surf_type == "CYLINDRICAL_SURFACE":
                    cyl_tz_area += bound_cyl_tz_area

            if surf_type == "PLANE":
                vol3 += _dot(o_s, n_eff) * plane_area
            elif surf_type == "CYLINDRICAL_SURFACE":
                if face_same_sense and cyl_tz_area <= 0.0:
                    errors.append(f"Cylindrical face #{fid} has same_sense=.T. but CW loop orientation.")
                elif (not face_same_sense) and cyl_tz_area >= 0.0:
                    errors.append(f"Cylindrical face #{fid} has same_sense=.F. but CCW loop orientation.")

        unpaired = sum(1 for pos, neg in ec_counts.values() if not (pos == 1 and neg == 1))
        if unpaired > 0:
            errors.append(f"Solid '{solid_name}' has {unpaired} edge(s) violating exact 1.T.+1.F. pairing.")

        v_cnt = len(verts_in_shell)
        e_cnt = len(edges_in_shell)
        f_cnt = len(face_ids)
        genus_est = inner_rings // 2
        euler_lhs = v_cnt - e_cnt + f_cnt - inner_rings
        euler_rhs = 2 * (1 - genus_est)
        if inner_rings % 2 != 0 or euler_lhs != euler_rhs:
            errors.append(
                f"Solid '{solid_name}' failed generalized Euler-Poincare check: V={v_cnt}, E={e_cnt}, F={f_cnt}, R={inner_rings} (lhs={euler_lhs} != rhs={euler_rhs})."
            )

        signed_vol = vol3 / 3.0
        if signed_vol <= 0.0:
            errors.append(f"Solid '{solid_name}' has non-positive signed volume ({signed_vol:.4f} mm3).")

        bbox = {
            "x_min": round(min(xs), 4), "x_max": round(max(xs), 4),
            "y_min": round(min(ys), 4), "y_max": round(max(ys), 4),
            "z_min": round(min(zs), 4), "z_max": round(max(zs), 4),
        } if xs else {}

        solids_info.append({
            "name": solid_name,
            "vertices": v_cnt,
            "edges": e_cnt,
            "faces": f_cnt,
            "inner_rings": inner_rings,
            "genus": genus_est,
            "euler_characteristic": euler_lhs,
            "signed_volume_mm3": round(signed_vol, 2),
            "bbox_mm": bbox,
        })

    if max_residual >= 1e-5:
        errors.append(f"Max vertex-to-curve/surface residual {max_residual:.3e} mm exceeds 1e-5 mm.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "solid_count": len(solids_info),
        "solids": solids_info,
        "max_vertex_residual_mm": float(f"{max_residual:.3e}"),
        "total_signed_volume_mm3": round(sum(s["signed_volume_mm3"] for s in solids_info), 2),
    }
