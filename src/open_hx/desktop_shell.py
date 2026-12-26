"""OpenHX-Studio Windows / Cross-Platform Native Desktop Shell (pywebview Edge WebView2).

Features:
  - True native OS window (`console=False`, zero black console window) powered by Edge WebView2.
  - Serves the bundled zero-CDN `web/` directory over loopback `ThreadingHTTPServer` on an ephemeral port with explicit `.mjs` MIME support.
  - Safe `sys.stdout` / `sys.stderr` redirection under PyInstaller GUI subsystem (`console=False`) to `app.log`.
  - Exposes `DesktopApi` (`window.pywebview.api`: `save_file`, `choose_output_dir`, `open_folder`, `history_list`, `history_save`, `history_delete`) with SQLite persistence.
  - Zero heavy top-level imports (`webview`, `OCP`, `CoolProp`, `iapws`, `numpy` are never imported on module load).
"""

from __future__ import annotations

import argparse
import base64
import importlib.util
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
import webbrowser
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Optional


def get_app_data_dir() -> Path:
    """Return per-user writable application data directory (honors OPEN_HX_DATA_DIR)."""
    override = os.environ.get("OPEN_HX_DATA_DIR", "").strip()
    if override:
        target = Path(override).expanduser().resolve()
    elif sys.platform.startswith("win"):
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        target = base / "OpenHX-Studio"
    elif sys.platform == "darwin":
        target = Path.home() / "Library" / "Application Support" / "OpenHX-Studio"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
        target = base / "OpenHX-Studio"
    target.mkdir(parents=True, exist_ok=True)
    return target


def ensure_stdio_streams(log_path: Optional[Path] = None) -> Path:
    """Guard against None stdout/stderr when packaged with PyInstaller console=False."""
    target = log_path or (get_app_data_dir() / "app.log")
    if sys.stdout is None or sys.stderr is None:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            stream = open(target, "a", encoding="utf-8", buffering=1)
        except Exception:
            stream = open(os.devnull, "w", encoding="utf-8")
        if sys.stdout is None:
            sys.stdout = stream
        if sys.stderr is None:
            sys.stderr = stream
    for s in (sys.stdout, sys.stderr):
        if s is not None and hasattr(s, "reconfigure"):
            try:
                s.reconfigure(encoding="utf-8")
            except Exception:
                pass
    return target


def resolve_web_dir() -> Path:
    """Locate the zero-CDN web workbench root in both frozen PyInstaller and source layouts."""
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "web")
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        candidates.extend([exe_dir / "_internal" / "web", exe_dir / "web"])
    here = Path(__file__).resolve()
    candidates.extend([here.parents[2] / "web", Path.cwd() / "web"])
    for cand in candidates:
        if (cand / "index.html").is_file():
            return cand
    return candidates[0]


def _init_history_db() -> Path:
    db_path = get_app_data_dir() / "projects.sqlite3"
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                params_json TEXT NOT NULL,
                summary_json TEXT NOT NULL,
                output_dir TEXT DEFAULT '',
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
    return db_path


def _extract_dialog_path(result: Any) -> Optional[str]:
    if not result:
        return None
    if isinstance(result, (list, tuple)):
        return str(result[0]) if result else None
    return str(result)


class DesktopApi:
    """Native JS-to-Python bridge exposed as `window.pywebview.api`."""

    def __init__(self, window_getter: Optional[Callable[[], Any]] = None) -> None:
        self._window: Any = None
        self._window_getter = window_getter
        self._db_path = _init_history_db()
        self._default_dir = get_app_data_dir() / "exports"
        self._default_dir.mkdir(parents=True, exist_ok=True)

    def attach_window(self, window: Any) -> None:
        self._window = window

    def _get_window(self) -> Any:
        if self._window is not None:
            return self._window
        return self._window_getter() if self._window_getter else None

    def _dialog_consts(self) -> tuple[Any, Any]:
        if os.environ.get("OPEN_HX_HEADLESS_TEST") == "1" and importlib.util.find_spec("webview") is None:
            return "SAVE", "FOLDER"
        import webview

        fd = getattr(webview, "FileDialog", None)
        save_c = (getattr(fd, "SAVE", None) if fd is not None else None) or getattr(webview, "SAVE_DIALOG")
        folder_c = (getattr(fd, "FOLDER", None) if fd is not None else None) or getattr(webview, "FOLDER_DIALOG")
        return save_c, folder_c

    def save_file(self, filename: str, content: str | bytes, is_base64: bool = False) -> dict[str, Any]:
        win = self._get_window()
        if win is None:
            return {"ok": False, "saved": False, "error": "Desktop window not attached"}
        save_c, _ = self._dialog_consts()
        safe_name = Path(filename or "open-hx-export.txt").name
        res = win.create_file_dialog(save_c, directory=str(self._default_dir), save_filename=safe_name)
        chosen = _extract_dialog_path(res)
        if not chosen:
            return {"ok": True, "saved": False, "cancelled": True}
        dest = Path(chosen)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if is_base64:
            raw = base64.b64decode(content) if isinstance(content, str) else bytes(content)
            dest.write_bytes(raw)
        elif isinstance(content, (bytes, bytearray)):
            dest.write_bytes(bytes(content))
        else:
            dest.write_text(str(content), encoding="utf-8")
        self._default_dir = dest.parent
        return {"ok": True, "saved": True, "path": str(dest)}

    def choose_output_dir(self) -> dict[str, Any]:
        win = self._get_window()
        if win is None:
            return {"ok": False, "error": "Desktop window not attached"}
        _, folder_c = self._dialog_consts()
        res = win.create_file_dialog(folder_c, directory=str(self._default_dir))
        chosen = _extract_dialog_path(res)
        if not chosen:
            return {"ok": False, "cancelled": True}
        target = Path(chosen).expanduser().resolve()
        target.mkdir(parents=True, exist_ok=True)
        self._default_dir = target
        return {"ok": True, "path": str(target)}

    def open_folder(self, path: str = "") -> dict[str, Any]:
        target = Path(path).expanduser().resolve() if path else self._default_dir
        if not target.exists():
            return {"ok": False, "error": f"Path not found: {target}"}
        if os.environ.get("OPEN_HX_HEADLESS_TEST") != "1":
            if sys.platform.startswith("win"):
                os.startfile(str(target))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(target)])
            else:
                subprocess.Popen(["xdg-open", str(target)])
        return {"ok": True, "path": str(target)}

    def history_list(self) -> dict[str, Any]:
        with sqlite3.connect(str(self._db_path)) as conn:
            rows = conn.execute(
                "SELECT id, title, params_json, summary_json, output_dir, updated_at "
                "FROM projects ORDER BY updated_at DESC LIMIT 30"
            ).fetchall()
        items = [
            {
                "id": r[0],
                "title": r[1],
                "params": json.loads(r[2]),
                "summary": json.loads(r[3]),
                "output_dir": r[4],
                "updated_at": r[5],
            }
            for r in rows
        ]
        return {"ok": True, "items": items}

    def history_save(self, payload: dict[str, Any]) -> dict[str, Any]:
        p = dict(payload or {})
        item_id = str(p.get("id") or uuid.uuid4().hex[:10])
        title = str(p.get("title") or p.get("name") or "Untitled Project")[:120]
        params = p.get("params") if isinstance(p.get("params"), dict) else {}
        summary = p.get("summary") if isinstance(p.get("summary"), dict) else {"text": str(p.get("summary") or "")}
        output_dir = str(p.get("output_dir") or "")
        now = datetime.now(timezone.utc).isoformat()
        with sqlite3.connect(str(self._db_path)) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO projects (id, title, params_json, summary_json, output_dir, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    item_id,
                    title,
                    json.dumps(params, ensure_ascii=False),
                    json.dumps(summary, ensure_ascii=False),
                    output_dir,
                    now,
                ),
            )
            conn.commit()
        item = {
            "id": item_id,
            "title": title,
            "params": params,
            "summary": summary,
            "output_dir": output_dir,
            "updated_at": now,
        }
        return {"ok": True, "item": item}

    def history_delete(self, item_id: str) -> dict[str, Any]:
        with sqlite3.connect(str(self._db_path)) as conn:
            cur = conn.execute("DELETE FROM projects WHERE id = ?", (str(item_id),))
            conn.commit()
            found = cur.rowcount > 0
        return {"ok": True, "deleted": str(item_id), "found": found}


OpenHXDesktopBridge = DesktopApi


class _OpenHXStaticHandler(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".mjs": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".svg": "image/svg+xml",
        ".json": "application/json; charset=utf-8",
        ".glb": "model/gltf-binary",
        ".webp": "image/webp",
    }

    def log_message(self, format: str, *args: Any) -> None:
        return None


def start_static_server(
    web_dir: Optional[Path] = None,
    host: str = "127.0.0.1",
    port: int = 0,
) -> tuple[ThreadingHTTPServer, str, threading.Thread]:
    """Start a threaded loopback HTTP server serving `web/` with explicit `.mjs` MIME types."""
    target_dir = web_dir or resolve_web_dir()

    class BoundHandler(_OpenHXStaticHandler):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, directory=str(target_dir), **kwargs)

    server = ThreadingHTTPServer((host, int(port)), BoundHandler)
    actual_port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, name="open-hx-loopback", daemon=True)
    thread.start()
    base_url = f"http://{host}:{actual_port}"

    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/index.html", timeout=1.5) as resp:
                if int(resp.status) == 200:
                    return server, base_url, thread
        except Exception:
            time.sleep(0.05)
    server.shutdown()
    server.server_close()
    raise RuntimeError(f"OpenHX-Studio static loopback server failed to start for {target_dir}")


def launch_desktop(port: int = 0, headless_smoke: bool = False) -> int:
    """Launch OpenHX-Studio in a native Edge WebView2 desktop window (zero console)."""
    ensure_stdio_streams()
    web_dir = resolve_web_dir()
    if not (web_dir / "index.html").is_file():
        raise FileNotFoundError(f"OpenHX-Studio web directory not found: {web_dir}")

    server, base_url, _thread = start_static_server(web_dir, host="127.0.0.1", port=port)
    if headless_smoke or os.environ.get("OPEN_HX_HEADLESS_TEST") == "1":
        server.shutdown()
        server.server_close()
        return 0

    if importlib.util.find_spec("webview") is None:
        server.shutdown()
        server.server_close()
        raise RuntimeError("pywebview is not installed. Run: pip install pywebview")

    import webview
    from webview.menu import Menu, MenuAction, MenuSeparator

    webview.settings["ALLOW_DOWNLOADS"] = True
    window_ref: list[Any] = []
    bridge = DesktopApi(window_getter=lambda: window_ref[0] if window_ref else None)

    def _win() -> Any:
        return window_ref[0] if window_ref else None

    def _set_theme(t: str) -> None:
        w = _win()
        if w is not None:
            btn = "btnThemeDark" if t == "dark" else "btnThemeLight"
            w.evaluate_js(f"document.getElementById('{btn}')?.click();")

    menus = [
        Menu(
            "File",
            [
                MenuAction("Open Export Folder", lambda: bridge.open_folder("")),
                MenuAction("Choose Export Folder...", lambda: bridge.choose_output_dir()),
                MenuSeparator(),
                MenuAction("Exit", lambda: _win().destroy() if _win() else None),
            ],
        ),
        Menu(
            "View",
            [
                MenuAction("Apple Light Theme", lambda: _set_theme("light")),
                MenuAction("Apple Dark Theme", lambda: _set_theme("dark")),
                MenuSeparator(),
                MenuAction("Reload Workbench", lambda: _win().evaluate_js("location.reload();") if _win() else None),
            ],
        ),
    ]

    win = webview.create_window(
        title="OpenHX-Studio — Industrial Heat-Exchanger Physics & CAD Workbench",
        url=f"{base_url}/index.html",
        js_api=bridge,
        width=1420,
        height=900,
        min_size=(1060, 700),
        text_select=True,
        menu=menus,
    )
    window_ref.append(win)
    bridge.attach_window(win)

    gui_backend = "edgechromium" if sys.platform.startswith("win") else None
    try:
        webview.start(gui=gui_backend, menu=menus)
    finally:
        server.shutdown()
        server.server_close()
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    ensure_stdio_streams()
    parser = argparse.ArgumentParser(prog="open-hx-desktop", description="OpenHX-Studio Native Desktop Client")
    parser.add_argument("--headless-check", action="store_true", help="Print JSON self-check and exit 0")
    parser.add_argument("--web", action="store_true", help="Serve locally in default web browser")
    parser.add_argument("--port", type=int, default=0, help="Loopback HTTP port (0 = ephemeral)")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open browser in --web mode")
    args = parser.parse_args(argv)

    web_dir = resolve_web_dir()
    if args.headless_check:
        payload = {
            "ok": True,
            "mode": "open_hx_desktop",
            "frozen": bool(getattr(sys, "frozen", False)),
            "web_dir": str(web_dir),
            "web_exists": (web_dir / "index.html").is_file(),
            "data_dir": str(get_app_data_dir()),
            "webview_available": importlib.util.find_spec("webview") is not None,
        }
        print(json.dumps(payload, ensure_ascii=False))
        return 0

    if args.web:
        server, base_url, _thread = start_static_server(web_dir, host="127.0.0.1", port=args.port or 8788)
        print(f"[OpenHX-Studio] Running offline at {base_url}/index.html (Ctrl+C to stop)")
        if not args.no_browser:
            threading.Timer(0.6, lambda: webbrowser.open(f"{base_url}/index.html")).start()
        try:
            while True:
                time.sleep(1.0)
        except KeyboardInterrupt:
            server.shutdown()
            server.server_close()
        return 0

    return launch_desktop(port=args.port)


if __name__ == "__main__":
    raise SystemExit(main())
