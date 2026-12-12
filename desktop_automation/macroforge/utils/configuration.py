"""Application configuration: where data lives and the user's settings.

All user data (macros, config, logs) lives in one folder so the app can be
backed up or reset by copying/deleting a single directory.  Set the
``MACROFORGE_HOME`` environment variable to use a different folder (handy for
tests and portable installs).
"""
from __future__ import annotations

import json
import os
import secrets
import sys
import tempfile
import threading
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any


def data_dir() -> Path:
    """Return (and create) the folder that holds all MacroForge data."""
    override = os.environ.get("MACROFORGE_HOME")
    if override:
        base = Path(override)
    elif sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming"))) / "MacroForge"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "MacroForge"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "macroforge"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _clamp(value: Any, lo: float, hi: float, default: float, cast=float):
    try:
        v = cast(value)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, v))


@dataclass
class RemoteConfig:
    """Settings for the phone/tablet companion server (see remote/server.py)."""

    enabled: bool = False        # off by default: nothing listens on the network
    lan: bool = False            # False = only this computer (127.0.0.1)
    port: int = 8765
    token: str = ""              # pairing secret, generated the first time it is needed

    def ensure_token(self) -> str:
        if len(self.token) < 24:
            self.token = secrets.token_urlsafe(24)
        return self.token


@dataclass
class AppConfig:
    theme: str = "dark"                     # "dark" | "light"
    speed_mode: str = "normal"              # "fast" | "normal" | "precision"
    mouse_speed_pct: int = 100              # 100 = profile default, 200 = twice as fast
    typing_speed_pct: int = 100
    execution_delay_ms: int = 0             # extra pause added after every action
    default_repeat_count: int = 1
    start_countdown_s: int = 3              # "get ready" countdown before a run starts
    hotkey_stop: str = "<ctrl>+<alt>+s"     # global emergency stop
    hotkey_pause: str = "<ctrl>+<alt>+p"    # global pause / resume
    hotkey_privacy: str = "<ctrl>+<alt>+h"  # recorder: toggle "hide typing" mode
    failsafe_corner: bool = True            # slam the mouse into a screen corner to stop
    show_overlay: bool = True               # always-on-top "automation running" badge
    abort_on_user_mouse: bool = False       # pause if the user moves the mouse during a run
    max_run_hours: float = 8.0              # hard cap on any single run
    preflight_review: bool = True           # ask before running macros with risky actions
    minimize_on_run: bool = False
    remote: RemoteConfig = field(default_factory=RemoteConfig)
    last_macro_id: str = ""
    easy_examples_added: bool = False       # the "Easy: ..." starter macros were created once

    # ------------------------------------------------------------------ io
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "AppConfig":
        cfg = cls()
        if not isinstance(data, dict):
            return cfg
        known = {f.name for f in fields(cls)}
        for key, value in data.items():
            if key not in known or key == "remote":
                continue
            setattr(cfg, key, value)
        remote = data.get("remote")
        if isinstance(remote, dict):
            for f in fields(RemoteConfig):
                if f.name in remote:
                    setattr(cfg.remote, f.name, remote[f.name])
        cfg.sanitize()
        return cfg

    def sanitize(self) -> None:
        """Clamp every value into a safe range (config files can be hand-edited)."""
        self.theme = self.theme if self.theme in ("dark", "light") else "dark"
        self.speed_mode = self.speed_mode if self.speed_mode in ("fast", "normal", "precision") else "normal"
        self.mouse_speed_pct = _clamp(self.mouse_speed_pct, 10, 1000, 100, int)
        self.typing_speed_pct = _clamp(self.typing_speed_pct, 10, 1000, 100, int)
        self.execution_delay_ms = _clamp(self.execution_delay_ms, 0, 60_000, 0, int)
        self.default_repeat_count = _clamp(self.default_repeat_count, 1, 1_000_000, 1, int)
        self.start_countdown_s = _clamp(self.start_countdown_s, 0, 60, 3, int)
        self.max_run_hours = _clamp(self.max_run_hours, 0.01, 72, 8.0, float)
        for name in ("failsafe_corner", "show_overlay", "abort_on_user_mouse", "preflight_review", "minimize_on_run",
                     "easy_examples_added"):
            setattr(self, name, bool(getattr(self, name)))
        for name in ("hotkey_stop", "hotkey_pause", "hotkey_privacy"):
            if not isinstance(getattr(self, name), str) or not getattr(self, name).strip():
                setattr(self, name, getattr(AppConfig(), name))
        r = self.remote
        r.enabled = bool(r.enabled)
        r.lan = bool(r.lan)
        r.port = _clamp(r.port, 1024, 65535, 8765, int)
        r.token = r.token if isinstance(r.token, str) else ""


class ConfigStore:
    """Loads and atomically saves :class:`AppConfig` as ``config.json``."""

    def __init__(self, path: Path | None = None):
        self.path = path or (data_dir() / "config.json")
        self._lock = threading.Lock()
        self.config = self._load()

    def _load(self) -> AppConfig:
        try:
            return AppConfig.from_dict(json.loads(self.path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return AppConfig()

    def save(self) -> None:
        with self._lock:
            self.config.sanitize()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".config-", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    json.dump(self.config.to_dict(), fh, indent=2)
                os.replace(tmp, self.path)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
