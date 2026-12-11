"""Macro library: saving, loading, duplicating, importing and exporting macros.

Layout on disk::

    <data dir>/macros/<macro id>/macro.json
    <data dir>/macros/<macro id>/assets/<image>.png     (templates for image recognition)
    <data dir>/trash/<macro id>-<timestamp>/            (deleted macros, purged after 30 days)
    <data dir>/trusted.json                              (hashes of macros the user approved)

Everything that crosses a trust boundary (ids from the network, imported
files) is validated: ids and image names are matched against strict patterns
so they can never point outside the macro's own folder.
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import shutil
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from ..core.macro import Macro, utc_now
from ..core.validation import IMAGE_NAME_RE
from ..utils.configuration import data_dir

ID_RE = re.compile(r"^[a-z0-9]{6,32}$")
MAX_IMPORT_BYTES = 25 * 1024 * 1024
MAX_ASSET_BYTES = 5 * 1024 * 1024
MAX_ASSETS = 50
MAX_IMAGE_SIDE = 4000
EXPORT_FORMAT = "macroforge-export"
TRASH_DAYS = 30


class MacroNotFound(KeyError):
    pass


class MacroImportError(ValueError):
    pass


@dataclass
class MacroInfo:
    id: str
    name: str
    description: str
    action_count: int
    modified: str
    speed_mode: str

    def to_dict(self) -> dict:
        return self.__dict__.copy()


class MacroManager:
    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root else data_dir()
        self.macros_dir = self.root / "macros"
        self.trash_dir = self.root / "trash"
        self._trust_file = self.root / "trusted.json"
        self.macros_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._purge_trash()

    # ------------------------------------------------------------ paths
    def _dir(self, macro_id: str) -> Path:
        if not isinstance(macro_id, str) or not ID_RE.match(macro_id):
            raise MacroNotFound(macro_id)
        return self.macros_dir / macro_id

    def assets_dir(self, macro_id: str) -> Path:
        return self._dir(macro_id) / "assets"

    def asset_path(self, macro_id: str, name: str) -> Path:
        if not IMAGE_NAME_RE.match(name or ""):
            raise ValueError(f"Invalid image name: {name!r}")
        return self.assets_dir(macro_id) / name

    def asset_exists(self, macro_id: str, name: str) -> bool:
        try:
            return self.asset_path(macro_id, name).is_file()
        except (ValueError, MacroNotFound):
            return False

    # ------------------------------------------------------------ CRUD
    def list_macros(self) -> list[MacroInfo]:
        infos = []
        for d in sorted(self.macros_dir.iterdir()) if self.macros_dir.exists() else []:
            f = d / "macro.json"
            if not (d.is_dir() and ID_RE.match(d.name) and f.is_file()):
                continue
            try:
                m = Macro.from_dict(json.loads(f.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue   # a damaged file must not hide the rest of the library
            infos.append(MacroInfo(d.name, m.name, m.description, len(m.actions), m.modified, m.settings.speed_mode))
        return sorted(infos, key=lambda i: i.name.lower())

    def exists(self, macro_id: str) -> bool:
        try:
            return (self._dir(macro_id) / "macro.json").is_file()
        except MacroNotFound:
            return False

    def load(self, macro_id: str) -> Macro:
        f = self._dir(macro_id) / "macro.json"
        try:
            macro = Macro.from_dict(json.loads(f.read_text(encoding="utf-8")))
        except FileNotFoundError:
            raise MacroNotFound(macro_id) from None
        except (OSError, ValueError) as exc:
            raise ValueError(f"The macro file is damaged: {exc}") from exc
        macro.id = macro_id          # the folder name is authoritative
        return macro

    def save(self, macro: Macro) -> Macro:
        d = self._dir(macro.id)
        with self._lock:
            d.mkdir(parents=True, exist_ok=True)
            macro.modified = utc_now()
            target = d / "macro.json"
            fd, tmp = tempfile.mkstemp(dir=d, prefix=".macro-", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(macro.to_json())
                if target.exists():
                    shutil.copy2(target, d / "macro.json.bak")
                os.replace(tmp, target)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
        return macro

    def create(self, name: str = "New macro") -> Macro:
        return self.save(Macro(name=name.strip() or "New macro"))

    def unique_name(self, base: str) -> str:
        names = {i.name.lower() for i in self.list_macros()}
        if base.lower() not in names:
            return base
        n = 2
        while f"{base} ({n})".lower() in names:
            n += 1
        return f"{base} ({n})"

    def duplicate(self, macro_id: str) -> Macro:
        src = self.load(macro_id)
        copy = src.clone(name=self.unique_name(f"{src.name} (copy)"))
        self.save(copy)
        if self.assets_dir(macro_id).is_dir():
            shutil.copytree(self.assets_dir(macro_id), self.assets_dir(copy.id), dirs_exist_ok=True)
        return copy

    def rename(self, macro_id: str, name: str) -> Macro:
        m = self.load(macro_id)
        m.name = name.strip()[:120] or m.name
        return self.save(m)

    def delete(self, macro_id: str) -> None:
        """Move to the trash folder (recoverable for 30 days)."""
        d = self._dir(macro_id)
        if not d.exists():
            raise MacroNotFound(macro_id)
        with self._lock:
            self.trash_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(d), str(self.trash_dir / f"{macro_id}-{int(time.time())}"))

    def _purge_trash(self) -> None:
        if not self.trash_dir.exists():
            return
        cutoff = time.time() - TRASH_DAYS * 86400
        for d in self.trash_dir.iterdir():
            try:
                if d.stat().st_mtime < cutoff:
                    shutil.rmtree(d, ignore_errors=True)
            except OSError:
                pass

    # ------------------------------------------------------------ assets
    def add_asset(self, macro_id: str, image, name: str | None = None) -> str:
        """Store a PIL image as a PNG template; returns its file name."""
        d = self.assets_dir(macro_id)
        d.mkdir(parents=True, exist_ok=True)
        if not name:
            n = 1
            while (d / f"image_{n}.png").exists():
                n += 1
            name = f"image_{n}.png"
        if not IMAGE_NAME_RE.match(name):
            raise ValueError("Invalid image name.")
        image.convert("RGB").save(d / name, "PNG")
        return name

    def prune_assets(self, macro: Macro) -> int:
        """Delete asset files that no action references any more."""
        d = self.assets_dir(macro.id)
        if not d.is_dir():
            return 0
        keep = macro.image_names()
        removed = 0
        for f in d.iterdir():
            if f.is_file() and f.name not in keep:
                f.unlink()
                removed += 1
        return removed

    # ------------------------------------------------------------ import/export
    def export_macro(self, macro_id: str, dest: Path) -> Path:
        macro = self.load(macro_id)
        assets = {}
        for name in sorted(macro.image_names()):
            if self.asset_exists(macro_id, name):
                assets[name] = base64.b64encode(self.asset_path(macro_id, name).read_bytes()).decode("ascii")
        payload = {"format": EXPORT_FORMAT, "version": 1, "macro": macro.to_dict(), "assets": assets}
        dest = Path(dest)
        dest.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return dest

    def import_macro(self, src: Path) -> Macro:
        """Import an exported macro file.  Always creates a *new* macro (never overwrites)."""
        src = Path(src)
        try:
            size = src.stat().st_size
        except OSError as exc:
            raise MacroImportError(f"Cannot read the file: {exc}") from exc
        if size > MAX_IMPORT_BYTES:
            raise MacroImportError("The file is too large to be a macro export (limit 25 MB).")
        try:
            payload = json.loads(src.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise MacroImportError(f"The file is not valid JSON: {exc}") from exc
        if isinstance(payload, dict) and payload.get("format") == EXPORT_FORMAT:
            raw_macro, raw_assets = payload.get("macro"), payload.get("assets") or {}
        elif isinstance(payload, dict) and "actions" in payload:      # a bare macro.json
            raw_macro, raw_assets = payload, {}
        else:
            raise MacroImportError("This does not look like a MacroForge macro file.")
        if not isinstance(raw_assets, dict) or len(raw_assets) > MAX_ASSETS:
            raise MacroImportError(f"A macro can include at most {MAX_ASSETS} images.")
        try:
            macro = Macro.from_dict(raw_macro)
        except (ValueError, TypeError) as exc:
            raise MacroImportError(str(exc)) from exc

        images = {}
        for name, b64 in raw_assets.items():
            if not IMAGE_NAME_RE.match(str(name)):
                raise MacroImportError(f"Invalid image name in file: {name!r}")
            try:
                data = base64.b64decode(b64, validate=True)
            except Exception:
                raise MacroImportError(f"Image '{name}' is not valid base64 data.") from None
            if len(data) > MAX_ASSET_BYTES:
                raise MacroImportError(f"Image '{name}' is larger than 5 MB.")
            images[name] = data
            self._check_png(name, data)

        macro.id = Macro().id                       # never reuse an id from a file
        macro.name = self.unique_name(macro.name)
        macro.created = macro.modified = utc_now()
        self.save(macro)
        if images:
            d = self.assets_dir(macro.id)
            d.mkdir(parents=True, exist_ok=True)
            for name, data in images.items():
                (d / name).write_bytes(data)
        return macro

    @staticmethod
    def _check_png(name: str, data: bytes) -> None:
        from PIL import Image

        try:
            with Image.open(io.BytesIO(data)) as im:
                if im.format != "PNG":
                    raise MacroImportError(f"Image '{name}' is not a PNG file.")
                w, h = im.size
                im.verify()
        except MacroImportError:
            raise
        except Exception:
            raise MacroImportError(f"Image '{name}' is damaged or not an image.") from None
        if w > MAX_IMAGE_SIDE or h > MAX_IMAGE_SIDE:
            raise MacroImportError(f"Image '{name}' is larger than {MAX_IMAGE_SIDE}px.")

    # ------------------------------------------------------------ trust
    def _trusted(self) -> dict:
        try:
            data = json.loads(self._trust_file.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def is_trusted(self, macro: Macro) -> bool:
        return macro.content_hash() in self._trusted()

    def trust(self, macro: Macro) -> None:
        with self._lock:
            data = self._trusted()
            data[macro.content_hash()] = utc_now()
            self._trust_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
