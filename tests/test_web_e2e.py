"""使用真实无头 Chromium (Playwright) 对 OpenHX-Studio (shadcn-admin + Studio 3D PBR) 零 CDN 工作台执行全流程 E2E 与视觉布局验证。"""

from __future__ import annotations

import functools
import http.server
import json
import re
import socketserver
import threading
from pathlib import Path

import pytest

sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
DOCS_ASSETS_DIR = ROOT / "docs" / "assets"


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
        "() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth })"
    )
    assert dims["sw"] <= dims["cw"], f"[{label}] Horizontal overflow: scrollWidth={dims['sw']} > clientWidth={dims['cw']}"


def _assert_studio_theme_and_contrast(page, mode: str, label: str) -> None:
    """Assert Obsidian Dark / Crisp Light tokens and WCAG AA >= 4.5:1 primary text contrast."""
    audit = page.evaluate(
        """() => {
            const parseRgb = (s) => {
                const m = String(s || '').match(/rgba?\\(\\s*(\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?\\)/);
                return m ? [Number(m[1]), Number(m[2]), Number(m[3]), m[4] !== undefined ? Number(m[4]) : 1.0] : null;
            };
            const relLum = (rgb) => {
                const n = rgb.slice(0, 3).map(v => {
                    const c = v / 255;
                    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
                });
                return 0.2126 * n[0] + 0.7152 * n[1] + 0.0722 * n[2];
            };
            const ratio = (a, b) => {
                const l1 = relLum(a), l2 = relLum(b);
                return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
            };
            const effectiveBg = (el) => {
                let cur = el;
                while (cur) {
                    const bg = parseRgb(getComputedStyle(cur).backgroundColor);
                    if (bg && bg[3] > 0.85) return bg;
                    cur = cur.parentElement;
                }
                return parseRgb(getComputedStyle(document.body).backgroundColor) || [9, 9, 11, 1];
            };
            const checks = [];
            for (const sel of ['h1', '#kpiDuty', '#kpiMass']) {
                const el = document.querySelector(sel);
                if (!el) continue;
                const fg = parseRgb(getComputedStyle(el).color);
                const bg = effectiveBg(el);
                if (fg && bg) checks.push({ sel, ratio: ratio(fg, bg) });
            }
            return {
                isDark: document.documentElement.classList.contains('dark'),
                themeAttr: document.documentElement.dataset.theme,
                checks,
            };
        }"""
    )
    assert audit["themeAttr"] == mode, f"[{label}] Expected data-theme={mode}, got {audit['themeAttr']}"
    assert audit["isDark"] == (mode == "dark"), f"[{label}] Dark class mismatch"
    for item in audit["checks"]:
        assert item["ratio"] >= 4.5, f"[{label}] WCAG AA contrast failed for {item['sel']}: {item['ratio']:.2f} < 4.5"


def _attach_guards(page, base_url: str):
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    external_requests: list[str] = []

    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda exc: page_errors.append(str(exc)))
    page.on("response", lambda resp: failed_requests.append(f"{resp.status} {resp.url}") if resp.status >= 400 else None)

    def on_request(req):
        url = req.url
        if not (url.startswith(base_url) or url.startswith("data:") or url.startswith("blob:")):
            external_requests.append(url)

    def on_request_failed(req):
        err_text = req.failure or ""
        if "ERR_ABORTED" not in err_text:
            failed_requests.append(f"FAILED {req.url} ({err_text})")

    page.on("request", on_request)
    page.on("requestfailed", on_request_failed)
    return console_errors, page_errors, failed_requests, external_requests


def test_web_workbench_full_e2e_desktop_and_mobile(web_server_url: str, tmp_path: Path):
    # Static zero-CDN check on compiled index.html
    raw_html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    assert not re.findall(r"https?://", raw_html), f"External CDN URL leaked into web/index.html: {raw_html}"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            # === 1. Desktop 1440x900 全流程验收 ===
            context = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
            page = context.new_page()
            console_errors, page_errors, failed_requests, external_requests = _attach_guards(page, web_server_url)

            page.goto(f"{web_server_url}/index.html", wait_until="networkidle")
            page.wait_for_selector("#kpiDuty")

            # Obsidian Dark 默认主题 + WCAG AA 对比度 + Studio 3D PBR 视口与模式切换
            _assert_studio_theme_and_contrast(page, "dark", "desktop_dark")
            _assert_no_horizontal_overflow(page, "desktop_studio_dark")
            assert "PASS" in (page.text_content("#conservationBadge") or "")
            assert page.evaluate(
                "() => { const c = document.getElementById('threeStage'); const r = c.getBoundingClientRect(); return r.width > 300 && r.height > 250; }"
            )
            page.click("#btnViewXray")
            page.click("#btnViewExplode")
            page.click("#btnViewSection")
            assert page.locator("#sectionCutBar").is_visible()
            page.click("#btnViewSolid")

            # 切换 Crisp Light + 中文，再恢复 Dark + EN
            page.click("#btnThemeLight")
            _assert_studio_theme_and_contrast(page, "light", "desktop_light")
            page.click("#btnLangZH")
            assert page.evaluate("() => document.documentElement.lang") == "zh-CN"
            page.click("#btnThemeDark")
            page.click("#btnLangEN")
            assert page.evaluate("() => document.documentElement.lang") == "en"

            # Local Project History 模态保存 / 载入 / 删除
            page.click("#btnHistoryModal")
            page.wait_for_selector("#historyModal")
            page.fill("#historyTitleInput", "E2E Steam Coil Check")
            page.click("#btnSaveHistoryProject")
            page.wait_for_selector("#historyListContainer .history-row")
            assert "E2E Steam Coil Check" in (page.text_content("#historyListContainer") or "")
            page.click("#historyListContainer .btn-hist-load")
            page.wait_for_timeout(150)
            page.click("#btnHistoryModal")
            page.wait_for_selector("#historyListContainer .btn-hist-del")
            page.click("#historyListContainer .btn-hist-del")
            page.keyboard.press("Escape")

            # 5-Alloy SSOT 材料检查器 & 严格红线拦截
            page.locator('button[role="tab"]:has-text("5-Alloy")').click()
            page.wait_for_selector("#inTubeMat")
            tube_opt_vals = page.evaluate("() => Array.from(document.querySelectorAll('#inTubeMat option')).map(o => o.value)")
            assert tube_opt_vals == ["Copper", "304", "316L", "20#", "09CrCuSb"]
            page.select_option("#inTubeMat", "09CrCuSb")
            page.select_option("#inFinMat", "Copper")
            mat_card_txt = page.text_content("#activeMaterialCard") or ""
            assert "GB/T 41999" in mat_card_txt and "MPa" in mat_card_txt
            page.select_option("#inTubeMat", "316L")
            assert "ASTM A249" in (page.text_content("#activeMaterialCard") or "")
            page.click("#btnProbeShopGate")
            assert "STRICT_5ALLOY_SHOP_MODE_VIOLATION" in (page.text_content("#shopModeAlertBox") or "")

            # 5 大工业预设切换
            for preset in ("ahu_cooling", "flue_nd", "gost_flange", "quote_audit", "steam_dryer"):
                page.click(f'.preset-btn[data-preset="{preset}"]')
                assert (page.text_content("#kpiDuty") or "").strip() not in ("", "--")
                assert (page.text_content("#vcThermoTitle") or "").strip() != "--"

            # AP214 STEP 与 CNC .NC 下载验证
            from open_hx.step_export import validate_step_ap214
            from open_hx.workshop_pkg import parse_and_validate_gcode

            with page.expect_download() as dl_step:
                page.click("#btnQuickCoilStep")
            step_path = tmp_path / "quick_coil.step"
            dl_step.value.save_as(step_path)
            assert validate_step_ap214(step_path.read_text(encoding="utf-8"))["valid"] is True

            with page.expect_download() as dl_nc:
                page.click("#btnExportFlangeGcode")
            nc_path = tmp_path / "flange_drill.nc"
            dl_nc.value.save_as(nc_path)
            assert parse_and_validate_gcode(nc_path.read_text(encoding="utf-8"))["valid"] is True

            # === 2. 法兰防撞 / 过磅审重 / 酸露点 ===
            page.click("#nav-flange-weight")
            page.wait_for_timeout(200)
            _assert_no_horizontal_overflow(page, "desktop_flange_weight")
            assert "GOST" in (page.text_content("main") or "")

            # === 3. R&D Physics Sweep (Bell-Delaware / TEMA / ASME VIII-1) ===
            page.click("#nav-rnd")
            page.wait_for_selector("#sweepSvgBox svg")
            _assert_no_horizontal_overflow(page, "desktop_rnd")
            rnd_txt = page.text_content("main") or ""
            assert "W/m²K" in rnd_txt or "W/m2K" in rnd_txt
            assert "Hz" in rnd_txt
            assert "DOES NOT REPLACE STATUTORY" in rnd_txt.upper() or "PRE-ESTIMATE" in rnd_txt.upper() or "严禁替代" in rnd_txt

            # === 4. Bench Calibrator (Rf & ±3% Weighbridge) ===
            page.click("#nav-calibrator")
            page.wait_for_selector("#calibratorPanel")
            _assert_no_horizontal_overflow(page, "desktop_calibrator")
            assert "Rf" in (page.text_content("#calibratorRfBadge") or "")
            assert page.locator("#expRowsBody tr").count() >= 2

            # === 5. Workshop CAM Pack ===
            page.click("#nav-workshop")
            page.wait_for_timeout(200)
            _assert_no_horizontal_overflow(page, "desktop_workshop")
            assert "AP214 VALID" in (page.text_content("main") or "")

            # === 6. 17/17 Benchmarks + OCCT 8.0.1 ===
            page.click("#nav-benchmarks")
            page.wait_for_selector("#litBenchBody tr")
            _assert_no_horizontal_overflow(page, "desktop_benchmarks")
            assert page.locator("#litBenchBody tr").count() == 17
            assert "VALID" in (page.text_content("#occtStatusBadge") or "")
            occt_imgs_ok = page.evaluate(
                """async () => {
                    const imgs = Array.from(document.querySelectorAll('#occtRendersGrid img'));
                    if (imgs.length < 3) return false;
                    await Promise.all(imgs.map(i => i.complete ? Promise.resolve() : new Promise(r => { i.onload = r; i.onerror = r; })));
                    return imgs.every(i => i.complete && i.naturalWidth > 0);
                }"""
            )
            assert occt_imgs_ok is True

            # === 7. 4K Cutaways & RFQ ===
            page.click("#nav-showcase-rfq")
            page.wait_for_selector("#flowPlatesGrid img")
            _assert_no_horizontal_overflow(page, "desktop_showcase_rfq")
            assert page.locator("video").count() == 0
            plates_ok = page.evaluate(
                """async () => {
                    const imgs = Array.from(document.querySelectorAll('#flowPlatesGrid img'));
                    if (imgs.length !== 7) return false;
                    await Promise.all(imgs.map(i => i.complete ? Promise.resolve() : new Promise(r => { i.onload = r; i.onerror = r; })));
                    return imgs.every(i => i.complete && i.naturalWidth > 0);
                }"""
            )
            assert plates_ok is True

            # === 8. telemetry.html 状态页检查 ===
            page.goto(f"{web_server_url}/telemetry.html", wait_until="networkidle")
            page.wait_for_selector("#repoMetaBody tr")
            _assert_no_horizontal_overflow(page, "desktop_telemetry")
            assert "ltt2003m-hash/open-hx-studio" in (page.text_content("#repoMetaBody") or "")

            assert console_errors == [], f"Console errors on desktop: {console_errors}"
            assert page_errors == [], f"Page errors on desktop: {page_errors}"
            assert failed_requests == [], f"Failed HTTP requests on desktop: {failed_requests}"
            assert external_requests == [], f"Unexpected external requests on desktop: {external_requests}"
            context.close()

            # === 9. Mobile 390x844 零溢出核查 ===
            mob_ctx = browser.new_context(viewport={"width": 390, "height": 844})
            mob_page = mob_ctx.new_page()
            m_console, m_pageerr, m_failed, m_ext = _attach_guards(mob_page, web_server_url)
            mob_page.goto(f"{web_server_url}/index.html", wait_until="networkidle")
            mob_page.wait_for_selector("#kpiDuty")
            _assert_no_horizontal_overflow(mob_page, "mobile_studio")
            assert m_console == [] and m_pageerr == [] and m_failed == [] and m_ext == []
            mob_ctx.close()
        finally:
            browser.close()
