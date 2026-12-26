# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller --onedir specification for OpenHX-Studio Windows Native Desktop Workbench.
Output: dist_desktop/OpenHX_Studio/OpenHX_Studio.exe
Excludes heavy optional packages (OCP, CoolProp, iapws, playwright, vtk, PySide6).
"""
from __future__ import annotations

from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

SPEC_DIR = Path(SPECPATH).resolve()
ROOT_DIR = SPEC_DIR.parent
SRC_DIR = ROOT_DIR / "src"
WEB_DIR = ROOT_DIR / "web"
DATA_DIR = SRC_DIR / "open_hx" / "data"

datas = (
    collect_data_files("webview")
    + collect_data_files("clr_loader")
    + collect_data_files("pythonnet")
)
if WEB_DIR.is_dir():
    datas.append((str(WEB_DIR), "web"))
for json_file in sorted(DATA_DIR.glob("*.json")):
    datas.append((str(json_file), "open_hx/data"))

hidden_imports = sorted(
    set(
        [
            "open_hx.desktop_shell",
            "webview",
            "webview.platforms.edgechromium",
            "clr_loader",
            "pythonnet",
            "sqlite3",
        ]
        + collect_submodules("webview")
    )
)

excluded_modules = [
    "OCP",
    "cadquery-ocp",
    "cadquery_ocp",
    "vtk",
    "vtkmodules",
    "CoolProp",
    "iapws",
    "playwright",
    "matplotlib",
    "numpy",
    "scipy",
    "pytest",
    "pandas",
    "PyQt5",
    "PyQt6",
    "PySide2",
    "PySide6",
]

a = Analysis(
    [str(SRC_DIR / "open_hx" / "desktop_shell.py")],
    pathex=[str(ROOT_DIR), str(SRC_DIR)],
    binaries=[],
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excluded_modules,
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="OpenHX_Studio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="OpenHX_Studio",
)
