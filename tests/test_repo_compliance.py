"""Repository-wide R4 zero-leak compliance, link integrity, and Zero-CDN audit."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TEXT_EXTS = {
    ".py",
    ".mjs",
    ".js",
    ".html",
    ".css",
    ".json",
    ".csv",
    ".md",
    ".yml",
    ".yaml",
    ".cff",
    ".srt",
    ".vtt",
    ".toml",
    ".txt",
}

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules"}

# Build forbidden brand patterns dynamically so this file itself contains zero literal brand tokens.
ALWAYS_FORBIDDEN_PATTERNS = [
    "\u739b\u6cfd\u8def",  # legacy CN brand
    "\u80e1\u57ed",        # legacy workshop town
    "MZ" + "L-",
    "\u6606\u5c71",        # legacy city
    "\u4e01\u9999\u4e1c\u8def",
    "hud" + "ai",
    "wxm" + "zlkj",
    "ksm" + "zljx",
]

CORE_BRAND_FORBIDDEN = [
    "wxj" + "nhr",
    "187956" + "13962",
    "sal" + "es@",
    "MAZ" + "ELU",
]

NON_SHOP_8_ALLOYS = (
    "Al1060",
    "Al1100",
    "Al3003",
    "TA2",
    "2205",
    "Hastelloy C-276",
    "Inconel 625",
    "CuNi 90/10",
)

PRICING_LEAK_MARKER = "_\u5185\u90e8\u5e95\u4ef7\u6838\u91cd\u53c2\u8003_"


def _iter_repo_text_files(*, include_tests: bool = False):
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(ROOT).parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        if rel_parts[:2] == ("web", "vendor"):
            continue
        if not include_tests and rel_parts[0] == "tests":
            continue
        if p.suffix.lower() in TEXT_EXTS:
            yield p


def test_zero_factory_brand_and_colab_leaks_outside_tests():
    """All source, web, data, docs, and GitHub metadata must have zero factory-brand or broken Colab leaks."""
    brand_hits: list[str] = []
    broken_colab_hits: list[str] = []

    colab_marker = "1800CU_Master_" + "Colab.ipynb"

    for path in _iter_repo_text_files(include_tests=False):
        text = path.read_text(encoding="utf-8", errors="ignore")
        rel = path.relative_to(ROOT).as_posix()
        for pat in ALWAYS_FORBIDDEN_PATTERNS:
            if re.search(re.escape(pat), text, re.IGNORECASE):
                brand_hits.append(f"{rel}: matched {pat!r}")
        if rel.startswith("src/open_hx/") or rel.startswith("web/js/"):
            for pat in CORE_BRAND_FORBIDDEN:
                if re.search(re.escape(pat), text, re.IGNORECASE):
                    brand_hits.append(f"{rel}: core leak matched {pat!r}")
        if colab_marker.lower() in text.lower():
            broken_colab_hits.append(rel)

    assert not brand_hits, f"Factory-brand leaks found:\n" + "\n".join(brand_hits)
    assert not broken_colab_hits, f"Deprecated external Colab link found in: {broken_colab_hits}"


def test_5alloy_ssot_whitelist_and_strict_shop_mode_gate():
    """open-hx-studio enforces the canonical 5-alloy SSOT whitelist and rejects all non-whitelist alloys."""
    import pytest
    from open_hx import (
        SHOP_5ALLOY_KEYS,
        SSOT_5ALLOY_KEYS,
        calc_thin_wall_precheck,
        calc_tube_vibration_tema,
        calc_tubeside_gnielinski,
        calc_welding_wps_card,
        compute_bare_core_weight,
        generate_cnc_drilling_gcode,
        generate_pressure_test_record,
        load_materials_matrix,
        rate_finned_coil,
    )

    full_mat = load_materials_matrix(strict_5alloy_mode=False)
    assert [m["key"] for m in full_mat["materials"]] == list(SSOT_5ALLOY_KEYS)
    shop_mat = load_materials_matrix(strict_5alloy_mode=True)
    assert [m["key"] for m in shop_mat["materials"]] == list(SHOP_5ALLOY_KEYS)

    for alloy in (*NON_SHOP_8_ALLOYS, "Aluminum", "20G", "Bronze-C95400"):
        with pytest.raises(ValueError, match="Unsupported"):
            rate_finned_coil(fin_material=alloy, strict_5alloy_mode=False)
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            rate_finned_coil(fin_material=alloy, strict_5alloy_mode=True)
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            calc_tubeside_gnielinski(
                finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
                tube_od_mm=21.3, tube_wall_mm=2.0, tube_material=alloy, liquid_flow_m3_h=12.0,
                strict_5alloy_mode=True,
            )
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            calc_tube_vibration_tema(
                tube_od_mm=25.0, tube_wall_mm=2.0, tube_pitch_mm=32.0, unsupported_span_mm=500.0,
                crossflow_velocity_m_s=0.9, shell_fluid_rho_kg_m3=995.0, tube_material=alloy,
                strict_5alloy_mode=True,
            )
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            calc_thin_wall_precheck(
                standard="GB_T_150", material=alloy, design_pressure_mpa=0.05,
                shell_id_mm=400.0, shell_thickness_mm=6.0, strict_5alloy_mode=True,
            )
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            compute_bare_core_weight(
                finned_length_mm=1200.0, finned_height_mm=800.0, rows=4, tube_pitch_mm=50.0,
                tube_od_mm=21.3, tube_wall_mm=2.0, tube_material="304", fin_od_mm=43.0,
                fin_pitch_mm=3.2, fin_material=alloy, strict_5alloy_mode=True,
            )
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            calc_welding_wps_card(alloy, "304", 21.3, 40, strict_5alloy_mode=True)
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            generate_cnc_drilling_gcode(
                [{"x": 0.0, "y": 0.0, "d": 20.0}], 20.0, material=alloy, strict_5alloy_mode=True,
            )
        with pytest.raises(ValueError, match="STRICT_5ALLOY_SHOP_MODE_VIOLATION"):
            generate_pressure_test_record(
                "HX-TEST", 0.05, tube_material=alloy, strict_5alloy_mode=True,
            )


def test_no_internal_pricing_files_anywhere():
    """Internal bottom-price verification files must never exist inside open-hx-studio."""
    leaked_files = [
        p.relative_to(ROOT).as_posix()
        for p in ROOT.rglob("*")
        if PRICING_LEAK_MARKER in p.name
    ]
    assert not leaked_files, f"Internal pricing files leaked into repo: {leaked_files}"


def test_no_legacy_brand_filenames():
    """No mzl-* or legacy workshop filenames may remain in web/assets."""
    legacy_prefix = "m" + "zl"
    legacy_town = "hud" + "ai"
    offenders = []
    for p in (ROOT / "web" / "assets").rglob("*"):
        if p.is_file():
            low = p.name.lower()
            if low.startswith(legacy_prefix + "-") or low.startswith(legacy_prefix + "_") or legacy_town in low:
                offenders.append(p.relative_to(ROOT).as_posix())
    assert not offenders, f"Legacy branded asset filenames found: {offenders}"


def test_markdown_relative_links_resolve():
    """Every relative image/doc link in README.md and docs/**/*.md must resolve to an existing file."""
    md_files = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
    link_re = re.compile(r"!\[[^\]]*\]\(([^)]+)\)|\[[^\]]+\]\(([^)]+)\)|<img[^>]+src=[\"']([^\"']+)[\"']")
    broken: list[str] = []

    for md in md_files:
        assert md.exists(), f"Missing expected doc file: {md}"
        content = md.read_text(encoding="utf-8")
        # Remove fenced code blocks so code examples do not trigger link checks
        stripped = re.sub(r"```.*?```", "", content, flags=re.DOTALL)
        for m in link_re.finditer(stripped):
            target = next(g for g in m.groups() if g is not None).strip()
            if not target or target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target_path = target.split("#", 1)[0].split("?", 1)[0]
            if not target_path:
                continue
            resolved = (md.parent / target_path).resolve()
            if not resolved.exists():
                broken.append(f"{md.relative_to(ROOT).as_posix()} -> {target}")

    assert not broken, "Broken relative Markdown links:\n" + "\n".join(broken)


def test_agents_and_workflows_use_local_mcp_and_zero_cdn():
    """AGENTS.md must specify local stdio MCP, and web/ must remain 100% self-hosted Zero-CDN."""
    agents_txt = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "open-hx mcp" in agents_txt

    ci_txt = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "pytest" in ci_txt
    assert "node --test tests/kernel.test.mjs" in ci_txt
    assert "playwright" in ci_txt

    for rel in ("web/index.html", "web/telemetry.html", "web/app.js"):
        txt = (ROOT / rel).read_text(encoding="utf-8")
        assert "cdn.jsdelivr" not in txt.lower()
        assert "unpkg.com" not in txt.lower()
        assert "fonts.googleapis.com" not in txt.lower()
