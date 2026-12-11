"""Locate bundled files both from source and from a PyInstaller build."""
from __future__ import annotations

import sys
from pathlib import Path


def package_dir() -> Path:
    """Folder that holds the ``macroforge`` package files (also inside a frozen app)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "macroforge"
    return Path(__file__).resolve().parent.parent


def resource_path(name: str) -> Path:
    return package_dir() / "resources" / name
