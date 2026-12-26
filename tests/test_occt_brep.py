"""真实 OpenCASCADE (OCP / cadquery-ocp) B-Rep 实体校验、STL/DXF 协同校验与无强依赖门禁测试。"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

import pytest

from open_hx.cad_export import (
    _coil_geom,
    generate_coil_dxf,
    generate_coil_stl,
    generate_flange_dxf,
    generate_flange_stl,
)
from open_hx.flange import load_flange_records, match_flange_caliper
from open_hx.occt_verify import (
    is_occt_available,
    verify_dxf_geometry,
    verify_step_with_occt,
    verify_stl_with_occt,
)
from open_hx.step_export import generate_coil_step, generate_flange_step

ROOT = Path(__file__).resolve().parent.parent
JS_STEP_URL = (ROOT / "web" / "js" / "step_export.mjs").as_uri()

FORBIDDEN_BRAND_TOKENS = (
    "玛泽路",
    "胡埭",
    "MZL-",
    "昆山",
    "丁香东路",
    "wxjnhr",
    "18795613962",
    "sales@",
    "MAZELU",
)


def _require_occt_or_gate() -> None:
    """支持 CI 门禁 `OPEN_HX_REQUIRE_OCCT=1`：缺 OCP 时强制 FAIL，禁止静默跳过。"""
    if is_occt_available():
        return
    if os.environ.get("OPEN_HX_REQUIRE_OCCT", "").strip() == "1":
        pytest.fail("OPEN_HX_REQUIRE_OCCT=1 is set, but cadquery-ocp (`OCP`) is not installed.")
    pytest.skip("cadquery-ocp (`OCP`) not installed and OPEN_HX_REQUIRE_OCCT!=1.")


def test_occt_zero_hard_runtime_dependency():
    """核心库与 occt_verify 模块在导入阶段绝不可顶层 `import OCP`。"""
    probe = (
        "import sys; "
        "import open_hx; "
        "import open_hx.step_export; "
        "import open_hx.occt_verify; "
        "assert 'OCP' not in sys.modules and not any(k.startswith('OCP.') for k in sys.modules)"
    )
    res = subprocess.run([sys.executable, "-c", probe], cwd=str(ROOT), capture_output=True, text=True)
    assert res.returncode == 0, f"Top-level OCP import detected: {res.stderr}"


def test_occt_five_flange_standards_and_dn65_full_sweep():
    """验证 5 大标准法兰（含 DN65 8 孔）及全量 160 条记录均通过真 OCCT B-Rep 校验。"""
    _require_occt_or_gate()

    representatives = [
        match_flange_caliper(dn_mm=65, standard="HG/T 20592", pressure_class="PN16")[0],
        match_flange_caliper(dn_mm=65, standard="EN 1092-1", pressure_class="PN16")[0],
        match_flange_caliper(dn_mm=100, standard="ANSI", pressure_class="Class 150")[0],
        match_flange_caliper(dn_mm=100, standard="JIS", pressure_class="10K")[0],
        match_flange_caliper(dn_mm=100, standard="GOST", pressure_class="PN16")[0],
    ]
    assert representatives[0]["bolt_count"] == 8
    assert representatives[1]["bolt_count"] == 8

    for rec in representatives:
        thk = float(rec.get("thickness_mm", 20.0))
        r_out = 0.5 * rec["od_mm"]
        exp_vol = (math.pi / 4.0) * (
            rec["od_mm"] ** 2 - rec["dn_mm"] ** 2 - rec["bolt_count"] * rec["bolt_hole_mm"] ** 2
        ) * thk
        res = verify_step_with_occt(
            generate_flange_step(rec),
            expected_solid_count=1,
            expected_volume_mm3=exp_vol,
            expected_bbox_mm=(-r_out, -r_out, 0.0, r_out, r_out, thk),
            expected_cylinder_holes=[
                {"r_mm": 0.5 * rec["dn_mm"], "count": 1},
                {"r_mm": 0.5 * rec["bolt_hole_mm"], "count": rec["bolt_count"]},
            ],
            volume_rel_tol=1e-4,
            bbox_abs_tol_mm=1e-2,
        )
        assert res["valid"] is True, f"Flange {rec['standard']} {rec['dn']} failed: {res['errors']}"
        assert res["brep_check_valid"] is True
        assert res["free_shell_count"] == 0
        assert res["volume_rel_error"] < 1e-5
        assert res["cylinder_hole_count"] == 1 + rec["bolt_count"]

    # 全量 160 条法兰 BRepCheck_Analyzer 零破面扫描
    all_records = load_flange_records()
    assert len(all_records) == 160
    for rec in all_records:
        thk = float(rec.get("thickness_mm", 20.0))
        r_in = 0.5 * rec["dn_mm"]
        r_out = 0.5 * rec["od_mm"]
        r_pcd = 0.5 * rec["pcd_mm"]
        r_h = 0.5 * rec["bolt_hole_mm"]
        b_cnt = rec["bolt_count"]
        min_ch = r_pcd * math.sin(math.pi / b_cnt)
        has_bolts = (r_in + 0.5 < r_pcd - r_h and r_pcd + r_h < r_out - 0.5 and r_h < min_ch - 0.5)
        exp_v = (math.pi / 4.0) * (
            rec["od_mm"] ** 2 - rec["dn_mm"] ** 2 - (b_cnt * rec["bolt_hole_mm"] ** 2 if has_bolts else 0.0)
        ) * thk
        res = verify_step_with_occt(generate_flange_step(rec), expected_solid_count=1, expected_volume_mm3=exp_v)
        assert res["valid"] is True, f"Flange {rec['standard']} {rec['dn']} failed: {res['errors']}"


def test_occt_coil_bare_and_flanged_coaxial_holes_py_and_js():
    """验证盘管纯框体(5 solids)与带接管法兰盘管(7 solids)修复孔心偏移后 100% 通过真 OCCT 与 JS 一致性。"""
    _require_occt_or_gate()

    coil_spec = {
        "finned_length_mm": 1200.0,
        "finned_height_mm": 800.0,
        "rows": 4,
        "tube_pitch_mm": 50.0,
        "tube_od_mm": 21.3,
    }
    from open_hx.step_export import compute_coil_step_layout

    lay_bare = compute_coil_step_layout(coil_spec)
    res_bare = verify_step_with_occt(
        generate_coil_step(coil_spec),
        expected_solid_count=lay_bare["expected_solid_count"],
        expected_volume_mm3=lay_bare["expected_volume_mm3"],
        expected_bbox_mm=lay_bare["expected_bbox_mm"],
        check_interference=True,
    )
    assert res_bare["valid"] is True, res_bare["errors"]
    assert res_bare["solid_count"] == lay_bare["expected_solid_count"] >= 20
    assert res_bare["volume_rel_error"] < 1e-5
    assert res_bare["interference_check"]["passed"] is True
    assert res_bare["interference_check"]["max_intersection_vol_mm3"] <= 1e-3

    gost100 = match_flange_caliper(dn_mm=100, standard="GOST", pressure_class="PN16")[0]
    lay_fl = compute_coil_step_layout(coil_spec, gost100)
    cx_noz = lay_fl["cx_noz"]

    py_flanged_step = generate_coil_step(coil_spec, gost100)
    res_flanged = verify_step_with_occt(
        py_flanged_step,
        expected_solid_count=lay_fl["expected_solid_count"],
        expected_volume_mm3=lay_fl["expected_volume_mm3"],
        expected_bbox_mm=lay_fl["expected_bbox_mm"],
        check_interference=True,
    )
    assert res_flanged["valid"] is True, res_flanged["errors"]
    assert res_flanged["solid_count"] == lay_fl["expected_solid_count"]
    assert res_flanged["interference_check"]["passed"] is True
    assert res_flanged["interference_check"]["max_intersection_vol_mm3"] <= 1e-3

    # 校验两片法兰上探测到的螺栓孔均围绕对应接管法兰中心 (cx_noz, cy_in/cy_out) 分布
    bolt_r = 0.5 * gost100["bolt_hole_mm"]
    bolt_holes_found = [
        h for h in res_flanged["cylinder_holes"]
        if abs(h["r_mm"] - bolt_r) < 0.05
    ]
    assert len(bolt_holes_found) == 2 * gost100["bolt_count"]
    for h in bolt_holes_found:
        hx, hy, _ = h["center_perp_mm"]
        assert abs(hx - cx_noz) <= 0.5 * gost100["pcd_mm"] + 0.1
        assert min(abs(hy - lay_fl["cy_in"]), abs(hy - lay_fl["cy_out"])) <= 0.5 * gost100["pcd_mm"] + 0.1

    # 验证 Node ESM step_export.mjs 输出与 Python 字节级一致且通过 OCCT
    js_code = (
        f"import * as s from {json.dumps(JS_STEP_URL)}; "
        f"process.stdout.write(s.generateCoilStep({json.dumps(coil_spec)}, {json.dumps(gost100)}));"
    )
    js_step = subprocess.check_output(["node", "--input-type=module", "-e", js_code], text=True, encoding="utf-8")
    assert js_step == py_flanged_step


def test_occt_stl_and_dxf_cross_verification():
    """验证 STL 2-流形 + StlAPI_Reader 协同检验与 AC1009 R12 DXF 外框包围盒偏差 <= 0.5 mm。"""
    _require_occt_or_gate()

    coil_spec = {"finned_length_mm": 1200.0, "finned_height_mm": 800.0, "rows": 4, "tube_pitch_mm": 50.0, "tube_od_mm": 21.3}
    g = _coil_geom(coil_spec)
    fl, fh, depth, hdr_w = g["fl"], g["fh"], g["depth"], g["header_w"]
    bare_vol = fl * fh * depth + 2.0 * hdr_w * (fh - 20.0) * (depth - 20.0) + 2.0 * fl * 24.0 * depth

    coil_stl_res = verify_stl_with_occt(
        generate_coil_stl(coil_spec),
        expected_volume_mm3=bare_vol,
        expected_bbox_mm=(-hdr_w - 1.0, -25.0, 0.0, fl + hdr_w + 1.0, fh + 25.0, depth),
        volume_rel_tol=1e-4,
        bbox_abs_tol_mm=1e-2,
    )
    assert coil_stl_res["valid"] is True, coil_stl_res["errors"]

    gost100 = match_flange_caliper(dn_mm=100, standard="GOST", pressure_class="PN16")[0]
    r_out = 0.5 * gost100["od_mm"]
    thk = float(gost100.get("thickness_mm", 20.0))
    fl_stl_res = verify_stl_with_occt(
        generate_flange_stl(gost100),
        expected_bbox_mm=(-r_out, -r_out, 0.0, r_out, r_out, thk),
        bbox_abs_tol_mm=1e-2,
    )
    assert fl_stl_res["valid"] is True, fl_stl_res["errors"]

    dxf_fl_txt = generate_flange_dxf(gost100)
    assert "ENGRAVE" in dxf_fl_txt
    dxf_fl = verify_dxf_geometry(
        dxf_fl_txt,
        expected_bbox_mm=(-gost100["od_mm"] * 0.57, gost100["od_mm"] * 0.57, -gost100["od_mm"] * 0.57, gost100["od_mm"] * 0.57),
        expected_min_circles=11,
        expected_min_lines=2,
        bbox_abs_tol_mm=0.5,
    )
    assert dxf_fl["valid"] is True, dxf_fl["errors"]

    sx = fl + hdr_w + 80.0
    dxf_cl_txt = generate_coil_dxf(coil_spec)
    assert "BEND_LINE" in dxf_cl_txt and "ENGRAVE" in dxf_cl_txt
    dxf_cl = verify_dxf_geometry(
        dxf_cl_txt,
        expected_bbox_mm=(-hdr_w, sx + depth, 0.0, fh),
        expected_min_circles=1,
        expected_min_lines=10,
        bbox_abs_tol_mm=0.5,
    )
    assert dxf_cl["valid"] is True, dxf_cl["errors"]


def test_occt_rejects_corrupted_step_and_verifies_render_assets():
    """校验 OCCT 验证器能可靠拦截拓扑破损 STEP，并核验生成渲染图/JSON 存在且无厂标泄密。"""
    _require_occt_or_gate()

    gost100 = match_flange_caliper(dn_mm=100, standard="GOST", pressure_class="PN16")[0]
    valid_step = generate_flange_step(gost100)
    # 破坏面法向 (ADVANCED_FACE .T. -> .F.)
    lines = valid_step.splitlines()
    for i, ln in enumerate(lines):
        if "ADVANCED_FACE(" in ln and ln.endswith(",.T.);"):
            lines[i] = ln[:-5] + ",.F.);"
            break
    bad_res = verify_step_with_occt("\n".join(lines) + "\n")
    assert bad_res["valid"] is False

    # 校验渲染资产与汇总 JSON
    for name in (
        "occt_coil_flanged_solid.png",
        "occt_flange_section_cut.png",
        "occt_brep_topology_audit.png",
    ):
        p_doc = ROOT / "docs" / "assets" / name
        p_web = ROOT / "web" / "assets" / "renders_occt" / name
        assert p_doc.is_file() and p_doc.stat().st_size > 20_000
        assert p_web.is_file() and p_web.stat().st_size == p_doc.stat().st_size

    summary_path = ROOT / "web" / "assets" / "data" / "occt_verification_summary.json"
    assert summary_path.is_file()
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["all_flanges_tested"] == 160
    assert summary["all_flanges_valid"] is True
    assert summary["max_flange_volume_rel_error"] < 1e-4

    # 开源仓新增 M1 文件零厂标泄密检查
    for rel in (
        "src/open_hx/occt_verify.py",
        "scripts/generate_occt_renders.py",
        "web/assets/data/occt_verification_summary.json",
    ):
        txt = (ROOT / rel).read_text(encoding="utf-8")
        for tok in FORBIDDEN_BRAND_TOKENS:
            assert tok.lower() not in txt.lower(), f"Brand token {tok!r} leaked in {rel}"
