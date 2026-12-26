"""One-command PyInstaller builder for OpenHX_Studio.exe (Windows Native WebView2)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SPEC_PATH = ROOT_DIR / "scripts" / "open_hx_desktop.spec"
DIST_ROOT = ROOT_DIR / "dist_desktop"
WORK_ROOT = ROOT_DIR / "build" / "pyinstaller_desktop"
BUNDLE_DIR = DIST_ROOT / "OpenHX_Studio"
EXE_PATH = BUNDLE_DIR / "OpenHX_Studio.exe"

_FORBIDDEN_HEAVY_PKGS = ("ocp", "cadquery_ocp", "coolprop", "iapws", "playwright", "vtk", "pyside6")


def _audit_bundle(bundle_dir: Path) -> tuple[int, int]:
    file_count = 0
    total_bytes = 0
    violations: list[str] = []
    for item in bundle_dir.rglob("*"):
        rel = item.relative_to(bundle_dir).as_posix().lower()
        if rel.startswith("_internal/"):
            parts = rel.split("/")[1:]
            if any(p in _FORBIDDEN_HEAVY_PKGS or p.startswith("cadquery_ocp") for p in parts):
                violations.append(rel)
        if item.is_file():
            file_count += 1
            total_bytes += item.stat().st_size
    if violations:
        raise RuntimeError(f"Forbidden heavy package leaked into bundle: {violations[:10]}")
    wv2_dlls = list((bundle_dir / "_internal").rglob("*WebView2Loader*.dll"))
    if not wv2_dlls:
        raise RuntimeError("Missing WebView2Loader.dll inside _internal/")
    if not (bundle_dir / "_internal" / "web" / "index.html").is_file():
        raise RuntimeError("Missing bundled _internal/web/index.html")
    return file_count, total_bytes


def build() -> int:
    if not SPEC_PATH.is_file():
        raise FileNotFoundError(f"Spec not found: {SPEC_PATH}")

    if BUNDLE_DIR.exists():
        shutil.rmtree(BUNDLE_DIR)
    if WORK_ROOT.exists():
        shutil.rmtree(WORK_ROOT)
    DIST_ROOT.mkdir(parents=True, exist_ok=True)
    WORK_ROOT.mkdir(parents=True, exist_ok=True)

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--distpath",
        str(DIST_ROOT),
        "--workpath",
        str(WORK_ROOT),
        str(SPEC_PATH),
    ]
    print("[BUILD] Running:", " ".join(cmd))
    res = subprocess.run(cmd, cwd=str(ROOT_DIR))
    if res.returncode != 0:
        return res.returncode

    if not EXE_PATH.is_file():
        raise RuntimeError(f"Build finished without producing {EXE_PATH}")

    file_count, total_bytes = _audit_bundle(BUNDLE_DIR)

    env = dict(os.environ)
    env["OPEN_HX_HEADLESS_TEST"] = "1"
    chk = subprocess.run(
        [str(EXE_PATH), "--headless-check"],
        cwd=str(BUNDLE_DIR),
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
    )
    if chk.returncode != 0:
        raise RuntimeError(f"--headless-check failed ({chk.returncode}): {chk.stderr}")
    meta = json.loads(chk.stdout.strip().splitlines()[-1])
    if not meta.get("ok") or not meta.get("web_exists"):
        raise RuntimeError(f"Unexpected --headless-check payload: {meta}")

    size_mb = total_bytes / (1024 * 1024)
    print(f"[BUILD OK] {EXE_PATH} | files={file_count} | size={size_mb:.2f} MB | audit=PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(build())
