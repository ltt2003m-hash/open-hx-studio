"""使用真实无头 Chromium (Playwright) 对 OpenHX-Studio 零 CDN Web 工作台执行全流程 E2E 与视觉布局验证。"""

from __future__ import annotations

import functools
import http.server
import socketserver
import threading
from pathlib import Path

import pytest
sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
SCREENSHOT_DIR = Path(r"C:\Users\lshy\.gemini\antigravity\scratch\teamwork_tmp\6631a95c-45d3-4d2d-9ab1-8f4c6525e3b0")


class _ReusableThreadingTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    request_queue_size = 64
    daemon_threads = True


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    """静默静态文件服务器，确保 .mjs / .webp / .glb 等 MIME 类型正确。"""

    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".mjs": "application/javascript; charset=utf-8",
        ".js": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".html": "text/html; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".csv": "text/csv; charset=utf-8",
        ".svg": "image/svg+xml",
        ".webp": "image/webp",
        ".glb": "model/gltf-binary",
        ".vtt": "text/vtt; charset=utf-8",
        ".srt": "text/plain; charset=utf-8",
    }

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return


@pytest.fixture(scope="module")
def web_server_url():
    handler = functools.partial(_QuietHandler, directory=str(WEB_DIR))
    httpd = _ReusableThreadingTCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        httpd.shutdown()
        httpd.server_close()


def _assert_no_horizontal_overflow(page, label: str) -> None:
    dims = page.evaluate(
        """() => {
            const np = document.querySelector('.nav-pills');
            return {
                sw: document.documentElement.scrollWidth,
                cw: document.documentElement.clientWidth,
                npSw: np ? np.scrollWidth : 0,
                npCw: np ? np.clientWidth : 0,
            };
        }"""
    )
    assert dims["sw"] <= dims["cw"], f"[{label}] Horizontal overflow detected: scrollWidth={dims['sw']} > clientWidth={dims['cw']}"
    assert dims["npSw"] <= dims["npCw"] + 1, f"[{label}] Topbar nav-pills clipped: {dims['npSw']} > {dims['npCw']}"


def _assert_no_button_overlap(page, selector: str, label: str) -> None:
    boxes = page.evaluate(
        """(sel) => {
            const els = Array.from(document.querySelectorAll(sel));
            return els
              .filter(el => {
                const r = el.getBoundingClientRect();
                const st = getComputedStyle(el);
                return r.width > 0 && r.height > 0 && st.display !== 'none' && st.visibility !== 'hidden';
              })
              .map(el => {
                const r = el.getBoundingClientRect();
                return { text: (el.innerText || el.id || '').trim().slice(0, 30), x: r.left, y: r.top, r: r.right, b: r.bottom };
              });
        }""",
        selector,
    )
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            ix = min(a["r"], b["r"]) - max(a["x"], b["x"])
            iy = min(a["b"], b["b"]) - max(a["y"], b["y"])
            assert not (ix > 2.0 and iy > 2.0), f"[{label}] Overlapping interactive controls: {a['text']!r} and {b['text']!r}"


def _assert_apple_hig_tokens_and_contrast(page, mode: str, label: str) -> None:
    """Assert Apple Light/Dark color tokens, zero < 13px text above the fold, and WCAG AA >= 4.5:1 contrast."""
    audit = page.evaluate(
        """(mode) => {
            const parseRgb = (s) => {
                const m = String(s || '').match(/rgba?\\(\\s*(\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?\\)/);
                if (!m) return null;
                return [Number(m[1]), Number(m[2]), Number(m[3]), m[4] !== undefined ? Number(m[4]) : 1.0];
            };
            const relLum = (rgb) => {
                const norm = rgb.slice(0, 3).map(v => {
                    const c = v / 255;
                    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
                });
                return 0.2126 * norm[0] + 0.7152 * norm[1] + 0.0722 * norm[2];
            };
            const contrastRatio = (fg, bg) => {
                const l1 = relLum(fg), l2 = relLum(bg);
                const hi = Math.max(l1, l2), lo = Math.min(l1, l2);
                return (hi + 0.05) / (lo + 0.05);
            };
            const effectiveBg = (el) => {
                let cur = el;
                while (cur) {
                    const bg = parseRgb(getComputedStyle(cur).backgroundColor);
                    if (bg && bg[3] > 0.85) return bg;
                    cur = cur.parentElement;
                }
                return parseRgb(getComputedStyle(document.body).backgroundColor) || [255, 255, 255, 1];
            };

            const bodyBg = getComputedStyle(document.body).backgroundColor;
            const firstCardBg = getComputedStyle(document.querySelector('.card')).backgroundColor;
            const primaryBtn = document.querySelector('.btn-primary');
            const primaryBtnBg = getComputedStyle(primaryBtn).backgroundColor;
            const primaryBtnFg = getComputedStyle(primaryBtn).color;

            // Check WCAG AA contrast on primary text and primary buttons
            const checks = [];
            for (const sel of ['h1', '.muted', '.kpi-label', '.kpi-val', '.btn-primary', '.nav-pill.active']) {
                const el = document.querySelector(sel);
                if (!el) continue;
                const st = getComputedStyle(el);
                if (st.display === 'none' || st.visibility === 'hidden') continue;
                const fg = parseRgb(st.color);
                const bg = effectiveBg(el);
                if (fg && bg) {
                    checks.push({ sel, ratio: contrastRatio(fg, bg), color: st.color, bg: bg.join(',') });
                }
            }

            // Check zero < 13px text above the fold (y < 900)
            const sub13 = [];
            const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
            let node;
            while ((node = walker.nextNode())) {
                const st = getComputedStyle(node);
                if (st.display === 'none' || st.visibility === 'hidden') continue;
                const r = node.getBoundingClientRect();
                if (r.width <= 0 || r.height <= 0 || r.top >= 900) continue;
                const hasDirectText = Array.from(node.childNodes).some(c => c.nodeType === 3 && c.textContent.trim().length > 0);
                if (!hasDirectText) continue;
                const fs = parseFloat(st.fontSize);
                if (fs < 13.0) {
                    sub13.push({ tag: node.tagName, cls: node.className, fs, text: node.textContent.trim().slice(0, 24) });
                }
            }
            return { bodyBg, firstCardBg, primaryBtnBg, primaryBtnFg, checks, sub13 };
        }""",
        mode,
    )
    if mode == "light":
        assert audit["bodyBg"] == "rgb(245, 245, 247)", f"[{label}] Expected #F5F5F7 canvas, got {audit['bodyBg']}"
        assert audit["primaryBtnBg"] == "rgb(0, 113, 227)", f"[{label}] Expected #0071E3 accent, got {audit['primaryBtnBg']}"
    else:
        assert audit["bodyBg"] == "rgb(0, 0, 0)", f"[{label}] Expected #000000 dark canvas, got {audit['bodyBg']}"
        assert audit["firstCardBg"] == "rgb(28, 28, 30)", f"[{label}] Expected #1C1C1E dark surface, got {audit['firstCardBg']}"

    for item in audit["checks"]:
        assert item["ratio"] >= 4.5, f"[{label}] WCAG AA contrast failed for {item['sel']}: {item['ratio']:.2f} < 4.5 ({item})"
    assert not audit["sub13"], f"[{label}] Found < 13px text above the fold: {audit['sub13']}"


def _attach_guards(page, base_url: str):
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    external_requests: list[str] = []

    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda exc: page_errors.append(str(exc)))

    def on_response(resp):
        if resp.status >= 400:
            failed_requests.append(f"{resp.status} {resp.url}")

    def on_request(req):
        url = req.url
        if not (url.startswith(base_url) or url.startswith("data:") or url.startswith("blob:") or url == "https://api.web3forms.com/submit"):
            external_requests.append(url)

    def on_request_failed(req):
        # 跳过视频元数据预加载被浏览器取消的情况，仅拦截真实加载失败
        err_text = (req.failure or "")
        if "ERR_ABORTED" not in err_text:
            failed_requests.append(f"FAILED {req.url} ({err_text})")

    page.on("response", on_response)
    page.on("request", on_request)
    page.on("requestfailed", on_request_failed)
    return console_errors, page_errors, failed_requests, external_requests


def test_web_workbench_full_e2e_desktop_and_mobile(web_server_url: str, tmp_path: Path):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            # === 1. Desktop 1440x900 全流程测试 ===
            context = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
            page = context.new_page()
            page.route(
                "**/api.web3forms.com/submit",
                lambda route: route.fulfill(
                    status=200,
                    content_type="application/json",
                    body='{"success": true, "message": "e2e mocked relay"}',
                ),
            )
            console_errors, page_errors, failed_requests, external_requests = _attach_guards(page, web_server_url)

            page.goto(f"{web_server_url}/index.html", wait_until="networkidle")
            page.wait_for_selector("#kpiDuty")

            # === M3. Apple Light / Dark 令牌、WCAG AA 对比度与 3D PBR 视图验证 ===
            _assert_apple_hig_tokens_and_contrast(page, "light", "desktop_light")
            assert page.evaluate("() => { const c = document.getElementById('threeStage'); const r = c.getBoundingClientRect(); return r.width > 200 && r.height > 200; }")
            page.click("#btnViewXray")
            page.click("#btnViewExplode")
            page.click("#btnViewSection")
            assert page.locator("#sectionCutBar.active").count() == 1
            page.click("#btnViewSolid")

            SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(SCREENSHOT_DIR / "repo_a_light_desktop.png"))

            page.click("#btnThemeDark")
            page.wait_for_function("() => getComputedStyle(document.body).backgroundColor === 'rgb(0, 0, 0)'")
            _assert_apple_hig_tokens_and_contrast(page, "dark", "desktop_dark")
            page.screenshot(path=str(SCREENSHOT_DIR / "repo_a_dark_desktop.png"))
            page.click("#btnThemeLight")
            page.wait_for_function("() => getComputedStyle(document.body).backgroundColor === 'rgb(245, 245, 247)'")

            # === M3. Local Project History 模态保存 / 载入 / 删除 ===
            page.click("#btnHistoryModal")
            page.wait_for_selector("#historyModal.open")
            page.fill("#historyTitleInput", "E2E Steam Coil Check")
            page.click("#btnSaveHistoryProject")
            page.wait_for_selector("#historyListContainer .history-row")
            assert "E2E Steam Coil Check" in page.text_content("#historyListContainer")
            page.click("#historyListContainer .btn-hist-load")
            assert page.locator("#historyModal.open").count() == 0
            page.click("#btnHistoryModal")
            page.click("#historyListContainer .btn-hist-del")
            page.click("#btnCloseHistoryModal")

            # === M4-1. 5 材质 SSOT 库 & Strict 5-Alloy Shop Mode 切换实测 ===
            tube_opt_vals = page.evaluate("() => Array.from(document.querySelectorAll('#inTubeMat option')).map(o => o.value)")
            assert tube_opt_vals == ["Copper", "304", "316L", "20#", "09CrCuSb"], (
                f"Expected 5 SSOT alloys by default, got: {tube_opt_vals}"
            )

            # 切换至 09CrCuSb + Copper + Wang (2000) 并核验实时热工与温度材料卡
            page.select_option("#inTubeMat", "09CrCuSb")
            page.select_option("#inFinMat", "Copper")
            page.select_option("#inAirCorr", "wang_2000")
            assert page.text_content("#kpiDuty").strip() not in ("", "--", "-- kW")
            assert "PASS" in page.text_content("#conservationBadge")
            mat_card_txt = page.text_content("#activeMaterialCard")
            assert "GB/T 41999" in mat_card_txt and "MPa" in mat_card_txt

            # 切换 316L 实时计算
            page.select_option("#inTubeMat", "316L")
            assert "ASTM A249" in page.text_content("#activeMaterialCard")

            # 一键开启 Strict 5-Alloy Shop Mode 并测试非白名单材质红线拦截
            page.click("#btnShopModeToggle")
            shop_opt_vals = page.evaluate("() => Array.from(document.querySelectorAll('#inTubeMat option')).map(o => o.value)")
            assert shop_opt_vals == ["Copper", "304", "316L", "20#", "09CrCuSb"], f"Shop mode failed to filter: {shop_opt_vals}"
            page.click("#btnProbeShopGate")
            assert "STRICT_5ALLOY_SHOP_MODE_VIOLATION" in page.text_content("#shopModeAlertBox")

            # 切回常规 5 材质视图
            page.click("#btnShopModeToggle")
            assert len(page.evaluate("() => Array.from(document.querySelectorAll('#inTubeMat option'))")) == 5

            # 布局与重叠核查（桌面端）
            _assert_no_horizontal_overflow(page, "desktop_procurement")
            _assert_no_button_overlap(page, ".nav-pill, .persona-tab, .preset-btn", "desktop_procurement")

            # 采购预设切换与红绿灯校验
            for preset in ("ahu_cooling", "flue_nd", "gost_flange", "quote_audit", "steam_dryer"):
                page.click(f'.preset-btn[data-preset="{preset}"]')
                assert page.text_content("#kpiDuty").strip() not in ("", "--", "-- kW")
                assert page.text_content("#vcThermoTitle").strip() != "--"

            # 测试 STEP 下载与 AP214 拓扑校验 + CNC .NC 下载校验
            from open_hx.step_export import validate_step_ap214
            from open_hx.workshop_pkg import parse_and_validate_gcode

            with page.expect_download() as dl_step:
                page.click("#btnQuickCoilStep")
            step_path = tmp_path / "quick_coil.step"
            dl_step.value.save_as(step_path)
            step_txt = step_path.read_text(encoding="utf-8")
            assert validate_step_ap214(step_txt)["valid"] is True

            with page.expect_download() as dl_fl_nc:
                page.click("#btnExportFlangeGcode")
            fl_nc_path = tmp_path / "flange_drill.nc"
            dl_fl_nc.value.save_as(fl_nc_path)
            assert parse_and_validate_gcode(fl_nc_path.read_text(encoding="utf-8"))["valid"] is True

            # 非视频 Module 5 断言 + 7 张 4K WebP 剖视图 + 14 组文献基准误差面板 + 真 OCCT B-Rep 实测 + 6 模型 ThermalEquip-Bench
            assert page.locator("video").count() == 0
            assert page.locator("#tabBtnVideos").count() == 0
            assert page.locator("#tabBtnFlowPlates").count() == 1
            plates_ok = page.evaluate("""async () => {
                const imgs = Array.from(document.querySelectorAll('#flowPlatesGrid img'));
                if (imgs.length !== 7) return false;
                await Promise.all(imgs.map(img => img.complete ? Promise.resolve() : new Promise(r => { img.onload = r; img.onerror = r; })));
                return imgs.every(img => img.complete && img.naturalWidth > 0);
            }""")
            assert plates_ok is True, "7 cutaway plates in #flowPlatesGrid failed to load"

            page.click("#tabBtnLitBench")
            assert "17 / 17 PASS" in page.text_content("#litBenchStatusBadge")
            assert page.locator("#litBenchBody tr").count() == 17
            page.click("#btnRunLitBench")
            with page.expect_download() as dl_lit_json:
                page.click("#btnExportLitBenchJson")
            lit_json_path = tmp_path / "lit_bench.json"
            dl_lit_json.value.save_as(lit_json_path)
            import json as _lit_json
            assert _lit_json.loads(lit_json_path.read_text(encoding="utf-8"))["passed_cases"] == 17
            with page.expect_download() as dl_lit_csv:
                page.click("#btnExportLitBenchCsv")
            lit_csv_path = tmp_path / "lit_bench.csv"
            dl_lit_csv.value.save_as(lit_csv_path)
            assert "BM-17" in lit_csv_path.read_text(encoding="utf-8")

            page.click("#tabBtnOcctVerify")
            assert "VALID" in page.text_content("#occtStatusBadge")
            assert page.locator("#occtSpecimensBody tr").count() >= 7
            occt_imgs_ok = page.evaluate("""async () => {
                const imgs = Array.from(document.querySelectorAll('#occtRendersGrid img'));
                if (imgs.length < 3) return false;
                await Promise.all(imgs.map(img => img.complete ? Promise.resolve() : new Promise(r => { img.onload = r; img.onerror = r; })));
                return imgs.every(img => img.complete && img.naturalWidth > 0);
            }""")
            assert occt_imgs_ok is True, "OCCT B-Rep render images failed to load"

            page.click("#tabBtnDataset")
            assert "ThermalEquip-Bench" in page.text_content("#mod-showcase")
            assert page.locator("#benchLeaderboardBody tr").count() == 6
            assert "92.8%" in page.text_content("#benchLeaderboardBody")
            handoff_href = page.get_attribute("#btnHandoffWxjnhr", "href") or ""
            assert "https://www.wxjnhr.com/geo/quick-rfq-builder.html" in handoff_href
            assert "calc_payload=" in handoff_href and "utm_source=open-hx-studio" in handoff_href and "ref_tool=open-hx-studio" in handoff_href

            # 测试中英双语切换
            page.click("#btnLangZH")
            assert page.evaluate("() => document.documentElement.lang") == "zh-CN"
            assert "采购极速选型" in page.text_content("#btnPersonaProcurement")
            page.click("#btnLangEN")
            assert page.evaluate("() => document.documentElement.lang") == "en"

            # 测试 RFQ 提交回执与离线 TXT/JSON 规格包导出（已由 Playwright route 拦截，不触发真实外发请求）
            page.fill("#rfqContact", "[E2E-SMOKE-AUDIT] qa@example.org")
            page.click("#btnSubmitRfq")
            page.wait_for_selector("#btnDlReceiptTxt")
            assert "RFQ-" in page.text_content("#rfqReceiptBox")
            assert page.locator("#btnDlReceiptTxt").is_visible()
            assert page.locator("#btnDlReceiptJson").is_visible()

            with page.expect_download() as dl_txt:
                page.click("#btnDlReceiptTxt")
            txt_path = tmp_path / "rfq_receipt.txt"
            dl_txt.value.save_as(txt_path)
            assert "Reference ID: RFQ-" in txt_path.read_text(encoding="utf-8")

            with page.expect_download() as dl_json:
                page.click("#btnDlReceiptJson")
            json_path = tmp_path / "rfq_receipt.json"
            dl_json.value.save_as(json_path)
            import json as _json
            receipt_data = _json.loads(json_path.read_text(encoding="utf-8"))
            assert str(receipt_data.get("ref_id", "")).startswith("RFQ-")
            assert "calculation" in receipt_data

            # === 2. R&D Physics Sweep 模式 ===
            page.click("#btnPersonaRnD")
            page.wait_for_selector("#bdOutputBody tr")
            _assert_no_horizontal_overflow(page, "desktop_rnd")
            _assert_no_button_overlap(page, ".persona-tab", "desktop_rnd")

            assert "W/m2K" in page.text_content("#bdOutputBody")
            assert "Hz" in page.text_content("#vibOutputBody")
            assert "PRE-ESTIMATE" in page.text_content("#precheckDisclaimerBanner").upper()
            assert "MPa" in page.text_content("#pwOutputBody")
            assert page.locator("#sweepSvgBox svg path").count() >= 2
            assert page.locator("#envelopeTableContainer table tbody tr").count() >= 4
            assert page.locator("#expRowsBody tr").count() >= 4

            # 触发预热器 >=0.1 MPa 红线拦截
            page.select_option("#pwEquipType", "preheater")
            page.fill("#pwPressure", "0.12")
            page.click("#btnRunPrecheck")
            assert "PREHEATER" in page.text_content("#pwAlerts")
            # 恢复合规参数
            page.fill("#pwPressure", "0.08")
            page.click("#btnRunPrecheck")

            with page.expect_download() as dl_sw:
                page.click("#btnExportSweepCsv")
            sw_path = tmp_path / "sweep.csv"
            dl_sw.value.save_as(sw_path)
            assert "airflow_m3_h,feasible" in sw_path.read_text(encoding="utf-8")

            # === 3. Workshop Manufacturing 模式 ===
            page.click("#btnPersonaWorkshop")
            page.wait_for_selector("#wsStepDetailsBody tr")
            _assert_no_horizontal_overflow(page, "desktop_workshop")
            assert "VALID" in page.text_content("#wsStepBadge")
            step_details_txt = page.text_content("#wsStepDetailsBody")
            assert "mm3" in step_details_txt
            assert "0 mm3" not in step_details_txt and "0.0 mm3" not in step_details_txt
            import re as _re
            m_vol = _re.search(r"([\d,]+(?:\.\d+)?)\s*mm3", step_details_txt)
            assert m_vol is not None and float(m_vol.group(1).replace(",", "")) > 0.0, f"Expected positive STEP volume, got: {step_details_txt}"

            # 6m 下料排料 + CSV 下载
            page.click("#btnRunNesting")
            assert page.locator("#nestBarsBody tr").count() >= 1
            with page.expect_download() as dl_nest:
                page.click("#btnExportNestingCsv")
            nest_path = tmp_path / "nesting.csv"
            dl_nest.value.save_as(nest_path)
            assert "bar_no,stock_length_mm" in nest_path.read_text(encoding="utf-8")

            # 焊接工艺卡 (316L + 20# -> ER309L)
            page.select_option("#wpsTubeMat", "316L")
            page.select_option("#wpsBaseMat", "20#")
            page.click("#btnRunWps")
            wps_txt = page.text_content("#wpsCardPreview")
            assert "ER309L" in wps_txt and "按合同约定" in wps_txt

            # CNC 钻孔 G-Code + SVG 刀路预览 + .nc 下载
            page.click("#btnRunCnc")
            assert page.locator("#cncToolpathSvg svg circle").count() >= 4
            assert "G83" in page.text_content("#cncGcodePreview") or "G81" in page.text_content("#cncGcodePreview")
            with page.expect_download() as dl_nc:
                page.click("#btnDownloadCncNc")
            nc_path = tmp_path / "drill.nc"
            dl_nc.value.save_as(nc_path)
            assert "M30" in nc_path.read_text(encoding="utf-8")

            # 试压记录表 & 卡尺检具卡
            page.click("#btnRunPressureTest")
            assert "按合同约定" in page.text_content("#ptPreview")
            page.click("#btnRunCaliperCard")
            assert page.locator("#caliperItemsBody tr").count() >= 5

            # === 4. telemetry.html 状态页检查 ===
            page.goto(f"{web_server_url}/telemetry.html", wait_until="networkidle")
            page.wait_for_selector("#repoMetaBody tr")
            _assert_no_horizontal_overflow(page, "desktop_telemetry")
            assert "ltt2003m-hash/open-hx-studio" in page.text_content("#repoMetaBody")
            assert "VALID" in page.text_content("#teleOcctBody")
            assert "17/17 PASS" in page.text_content("#teleBenchBody")

            assert console_errors == [], f"Console errors on desktop: {console_errors}"
            assert page_errors == [], f"Page errors on desktop: {page_errors}"
            assert failed_requests == [], f"Failed HTTP requests on desktop: {failed_requests}"
            assert external_requests == [], f"Unexpected external requests on desktop: {external_requests}"
            context.close()

            # === 5. Mobile 390x844 响应式与零溢出核查 ===
            mob_ctx = browser.new_context(viewport={"width": 390, "height": 844})
            mob_page = mob_ctx.new_page()
            m_console, m_pageerr, m_failed, m_ext = _attach_guards(mob_page, web_server_url)

            mob_page.goto(f"{web_server_url}/index.html", wait_until="networkidle")
            mob_page.wait_for_selector("#kpiDuty")
            _assert_no_horizontal_overflow(mob_page, "mobile_procurement")
            _assert_no_button_overlap(mob_page, ".nav-pill, .persona-tab", "mobile_procurement")
            mob_page.screenshot(path=str(SCREENSHOT_DIR / "repo_a_mobile.png"))

            mob_page.click("#btnPersonaRnD")
            mob_page.wait_for_selector("#sweepSvgBox svg")
            _assert_no_horizontal_overflow(mob_page, "mobile_rnd")

            mob_page.click("#btnPersonaWorkshop")
            mob_page.wait_for_selector("#cncToolpathSvg svg")
            _assert_no_horizontal_overflow(mob_page, "mobile_workshop")

            mob_page.goto(f"{web_server_url}/telemetry.html", wait_until="networkidle")
            mob_page.wait_for_selector("#repoMetaBody tr")
            _assert_no_horizontal_overflow(mob_page, "mobile_telemetry")

            assert m_console == [], f"Console errors on mobile: {m_console}"
            assert m_pageerr == [], f"Page errors on mobile: {m_pageerr}"
            assert m_failed == [], f"Failed HTTP requests on mobile: {m_failed}"
            assert m_ext == [], f"Unexpected external requests on mobile: {m_ext}"
            mob_ctx.close()
        finally:
            browser.close()
