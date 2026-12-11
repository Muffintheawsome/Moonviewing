"""Visual recognition: find an image on screen, detect when the screen settles.

Technique
---------
*Template matching* (OpenCV ``matchTemplate`` with normalised cross
correlation).  The captured template is slid over a screenshot and every
position gets a similarity score from -1 to 1; the best score is compared with
the user's *confidence* threshold.

Limitations (also in the docs - set expectations honestly)
----------------------------------------------------------
* Matching is pixel based.  A different display scale (125 % vs 100 %), theme,
  font smoothing, or an animated/translucent element lowers the score.
  ``multi_scale`` tries several template sizes, which helps with scaling but not
  with changed colours or layout.
* It finds *appearance*, not meaning: two identical-looking buttons both match.
* Search cost grows with the searched area - give a search region when you can.
* A capture only sees what is displayed: windows hidden behind others or on
  another virtual desktop cannot be matched.
* Some protected content (DRM video, some games, elevated/secure windows)
  appears black to screen capture.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from ..core.errors import ActionError
from ..utils.screens import Monitor, virtual_bounds

MULTI_SCALES = (1.0, 0.9, 1.1, 0.8, 1.25, 0.75, 1.5)


@dataclass(frozen=True)
class Match:
    x: int
    y: int
    w: int
    h: int
    score: float

    @property
    def center(self) -> tuple[int, int]:
        return self.x + self.w // 2, self.y + self.h // 2


def _require_cv():
    try:
        import cv2
        import numpy as np
    except Exception as exc:
        raise ActionError(
            "Image recognition needs OpenCV and NumPy: pip install opencv-python-headless numpy "
            f"({exc})") from exc
    return cv2, np


class ScreenDetector:
    def __init__(self, backend, monitors_provider: Callable[[], list[Monitor]]):
        self.backend = backend
        self._monitors = monitors_provider
        self._cache: dict[str, tuple[float, object]] = {}
        self._lock = threading.Lock()
        self.last_score = 0.0

    # ------------------------------------------------------------ regions
    def region(self, rx: int = 0, ry: int = 0, rw: int = 0, rh: int = 0) -> tuple[int, int, int, int]:
        """Resolve a search area; zero width/height means the whole desktop."""
        vx, vy, vw, vh = virtual_bounds(self._monitors())
        if rw <= 0 or rh <= 0:
            return vx, vy, vw, vh
        x0, y0 = max(rx, vx), max(ry, vy)
        x1, y1 = min(rx + rw, vx + vw), min(ry + rh, vy + vh)
        if x1 <= x0 or y1 <= y0:
            raise ActionError("The search area is outside the screen.")
        return x0, y0, x1 - x0, y1 - y0

    # ------------------------------------------------------------ templates
    def load_template(self, path: Path):
        """Load (and cache) an image file as an RGB NumPy array."""
        _, np = _require_cv()
        from PIL import Image

        try:
            mtime = path.stat().st_mtime
        except OSError:
            raise ActionError(f"Image file '{path.name}' was not found for this macro.") from None
        key = str(path)
        with self._lock:
            hit = self._cache.get(key)
            if hit and hit[0] == mtime:
                return hit[1]
        try:
            with Image.open(path) as im:
                arr = np.asarray(im.convert("RGB")).copy()
        except Exception as exc:
            raise ActionError(f"Image '{path.name}' could not be read: {exc}") from exc
        with self._lock:
            self._cache[key] = (mtime, arr)
        return arr

    def preload(self, paths: list[Path]) -> None:
        """Decode templates on a background thread while earlier actions run.

        Safe to overlap with input actions because it only reads files and
        never touches the mouse or keyboard.
        """
        def work():
            for p in paths:
                try:
                    self.load_template(p)
                except ActionError:
                    pass
        threading.Thread(target=work, name="template-preload", daemon=True).start()

    # ------------------------------------------------------------ matching
    def find(self, image_path: Path, *, confidence: float = 0.9, region: tuple[int, int, int, int] = (0, 0, 0, 0),
             grayscale: bool = True, multi_scale: bool = False) -> Match | None:
        cv2, np = _require_cv()
        tmpl = self.load_template(image_path)
        rx, ry, rw, rh = self.region(*region)
        shot = np.asarray(self.backend.screenshot((rx, ry, rw, rh)).convert("RGB"))
        if grayscale:
            shot = cv2.cvtColor(shot, cv2.COLOR_RGB2GRAY)
            tmpl = cv2.cvtColor(tmpl, cv2.COLOR_RGB2GRAY)
        best: Match | None = None
        for scale in (MULTI_SCALES if multi_scale else (1.0,)):
            t = tmpl if scale == 1.0 else cv2.resize(
                tmpl, None, fx=scale, fy=scale,
                interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
            th, tw = t.shape[:2]
            if th < 2 or tw < 2 or th > shot.shape[0] or tw > shot.shape[1]:
                continue
            if float(t.std()) < 1.0:
                # A flat colour has no variance, so correlation is undefined: compare differences instead.
                res = cv2.matchTemplate(shot, t, cv2.TM_SQDIFF_NORMED)
                min_v, _, min_loc, _ = cv2.minMaxLoc(res)
                score, loc = 1.0 - float(min_v), min_loc
            else:
                res = cv2.matchTemplate(shot, t, cv2.TM_CCOEFF_NORMED)
                res = np.nan_to_num(res, nan=0.0, posinf=0.0, neginf=0.0)
                _, max_v, _, max_loc = cv2.minMaxLoc(res)
                score, loc = float(max_v), max_loc
            if best is None or score > best.score:
                best = Match(rx + loc[0], ry + loc[1], tw, th, score)
            if score >= 0.995:
                break
        self.last_score = best.score if best else 0.0
        return best if best is not None and best.score >= confidence else None

    # ------------------------------------------------------------ settling
    def signature(self, region: tuple[int, int, int, int] = (0, 0, 0, 0)):
        """A tiny greyscale thumbnail used to detect whether the screen changed."""
        _, np = _require_cv()
        rx, ry, rw, rh = self.region(*region)
        img = self.backend.screenshot((rx, ry, rw, rh)).convert("L").resize((96, 54))
        return np.asarray(img, dtype="float32")

    @staticmethod
    def difference(a, b) -> float:
        """Mean absolute pixel difference (0-255) between two signatures."""
        return float(abs(a - b).mean())

    # ------------------------------------------------------------ capture
    def capture_png(self, region: tuple[int, int, int, int], dest: Path) -> None:
        """Save a screen region as a PNG (used to create templates)."""
        rx, ry, rw, rh = self.region(*region)
        self.backend.screenshot((rx, ry, rw, rh)).save(dest, "PNG")
