from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.responses import FileResponse


def _console_root() -> Path:
    return Path(__file__).resolve().parent.parent / "console"


def console_index_file() -> Path | None:
    """Built SPA first; otherwise Phase B stub (never raw Vite source index)."""
    root = _console_root()
    dist_index = root / "dist" / "index.html"
    if dist_index.is_file():
        return dist_index
    stub = root / "stub.html"
    if stub.is_file():
        return stub
    return None


def console_assets_dir() -> Path | None:
    assets = _console_root() / "dist" / "assets"
    return assets if assets.is_dir() else None


def mount_console(app: FastAPI) -> None:
    index = console_index_file()
    if not index:
        return

    assets = console_assets_dir()
    if assets:
        app.mount("/console/assets", StaticFiles(directory=str(assets)), name="console-assets")

    @app.get("/console", include_in_schema=False)
    @app.get("/console/", include_in_schema=False)
    async def console_page() -> FileResponse:
        return FileResponse(index)