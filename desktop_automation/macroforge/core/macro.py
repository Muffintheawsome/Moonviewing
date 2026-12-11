"""The Macro data model and its JSON (de)serialisation."""
from __future__ import annotations

import copy
import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .actions import Action

SCHEMA_VERSION = 1
MAX_ACTIONS = 5000
SPEED_MODES = ("fast", "normal", "precision")


def new_macro_id() -> str:
    return uuid.uuid4().hex[:12]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class RepeatSettings:
    mode: str = "count"            # "count" | "infinite" | "duration"
    count: int = 1
    max_duration_s: int = 0        # 0 = no time limit
    delay_between_s: float = 0.0
    allow_unbounded: bool = False  # explicit opt-in to "infinite with no time limit"

    def to_dict(self) -> dict:
        return {"mode": self.mode, "count": self.count, "max_duration_s": self.max_duration_s,
                "delay_between_s": self.delay_between_s, "allow_unbounded": self.allow_unbounded}

    @classmethod
    def from_dict(cls, d: Any) -> "RepeatSettings":
        r = cls()
        if not isinstance(d, dict):
            return r
        r.mode = d.get("mode", r.mode) if d.get("mode") in ("count", "infinite", "duration") else "count"
        r.count = _int(d.get("count"), 1)
        r.max_duration_s = max(0, _int(d.get("max_duration_s"), 0))
        try:
            r.delay_between_s = max(0.0, float(d.get("delay_between_s", 0.0)))
        except (TypeError, ValueError):
            r.delay_between_s = 0.0
        r.allow_unbounded = bool(d.get("allow_unbounded", False))
        return r


@dataclass
class MacroSettings:
    speed_mode: str = "normal"
    repeat: RepeatSettings = field(default_factory=RepeatSettings)
    on_error: str = "stop"             # "stop" | "continue"
    require_confirmation: bool = False  # always ask before starting this macro

    def to_dict(self) -> dict:
        return {"speed_mode": self.speed_mode, "repeat": self.repeat.to_dict(),
                "on_error": self.on_error, "require_confirmation": self.require_confirmation}

    @classmethod
    def from_dict(cls, d: Any) -> "MacroSettings":
        s = cls()
        if not isinstance(d, dict):
            return s
        s.speed_mode = d.get("speed_mode") if d.get("speed_mode") in SPEED_MODES else "normal"
        s.repeat = RepeatSettings.from_dict(d.get("repeat"))
        s.on_error = "continue" if d.get("on_error") == "continue" else "stop"
        s.require_confirmation = bool(d.get("require_confirmation", False))
        return s


def _int(value: Any, default: int) -> int:
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@dataclass
class Macro:
    name: str = "New macro"
    id: str = field(default_factory=new_macro_id)
    description: str = ""
    created: str = field(default_factory=utc_now)
    modified: str = field(default_factory=utc_now)
    settings: MacroSettings = field(default_factory=MacroSettings)
    actions: list[Action] = field(default_factory=list)

    # ---------------------------------------------------------------- io
    def to_dict(self) -> dict:
        return {
            "schema_version": SCHEMA_VERSION,
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "created": self.created,
            "modified": self.modified,
            "settings": self.settings.to_dict(),
            "actions": [a.to_dict() for a in self.actions],
        }

    @classmethod
    def from_dict(cls, data: Any) -> "Macro":
        if not isinstance(data, dict):
            raise ValueError("A macro file must contain a JSON object.")
        version = data.get("schema_version", 1)
        if not isinstance(version, int) or version > SCHEMA_VERSION:
            raise ValueError(f"This macro was made by a newer version of MacroForge (schema {version}).")
        raw_actions = data.get("actions", [])
        if not isinstance(raw_actions, list):
            raise ValueError("'actions' must be a list.")
        if len(raw_actions) > MAX_ACTIONS:
            raise ValueError(f"A macro can have at most {MAX_ACTIONS} actions.")
        macro = cls(
            name=str(data.get("name") or "Untitled macro")[:120],
            id=str(data.get("id") or new_macro_id()),
            description=str(data.get("description", ""))[:2000],
            created=str(data.get("created") or utc_now()),
            modified=str(data.get("modified") or utc_now()),
            settings=MacroSettings.from_dict(data.get("settings")),
            actions=[Action.from_dict(a) for a in raw_actions],
        )
        # action ids must be unique inside a macro (the editors address actions by id)
        seen: set[str] = set()
        for a in macro.actions:
            if a.id in seen:
                a.id = uuid.uuid4().hex[:10]
            seen.add(a.id)
        return macro

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)

    def clone(self, *, name: str | None = None) -> "Macro":
        c = Macro.from_dict(copy.deepcopy(self.to_dict()))
        c.id = new_macro_id()
        c.name = name or f"{self.name} (copy)"
        c.created = c.modified = utc_now()
        for a in c.actions:
            a.id = uuid.uuid4().hex[:10]
        return c

    # ---------------------------------------------------------------- helpers
    def content_hash(self) -> str:
        """Hash of everything that affects what the macro *does* (not its name or ids)."""
        body = {
            "settings": self.settings.to_dict(),
            "actions": [
                {"t": a.type, "p": a.params, "e": a.enabled, "d": a.delay_after_ms, "c": a.confirm}
                for a in self.actions
            ],
        }
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()

    def image_names(self) -> set[str]:
        names = set()
        for a in self.actions:
            img = a.params.get("image")
            if isinstance(img, str) and img:
                names.add(img)
        return names

    def action_index(self, action_id: str) -> int:
        for i, a in enumerate(self.actions):
            if a.id == action_id:
                return i
        return -1
