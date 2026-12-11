"""Operating-system input/output backends.

Only *this* module touches the real mouse and keyboard.

* :class:`PyAutoGUIBackend` - the real thing (PyAutoGUI for mouse + key events,
  pynput for typing arbitrary Unicode characters, Pillow for screenshots).
* :class:`FakeBackend`      - records what would have happened.  Used by the
  "dry run" mode and by the automated tests.
* :class:`GatedBackend`     - wraps either of them and guarantees that, once
  STOP was requested, **no further input event is sent**.  It also takes the
  global input lock so two threads can never interleave low-level events.
"""
from __future__ import annotations

import sys
import threading
import time
from abc import ABC, abstractmethod

from .control import RunControl
from .errors import BackendUnavailable, FailSafeTriggered

# One lock for all synthetic input in the process: "prevent conflicting mouse
# and keyboard commands".  Re-entrant so a controller can hold it across a
# multi-step operation.
INPUT_LOCK = threading.RLock()


class InputBackend(ABC):
    name = "abstract"

    @abstractmethod
    def position(self) -> tuple[int, int]: ...

    @abstractmethod
    def move_to(self, x: int, y: int) -> None: ...

    @abstractmethod
    def mouse_down(self, button: str) -> None: ...

    @abstractmethod
    def mouse_up(self, button: str) -> None: ...

    @abstractmethod
    def scroll(self, amount: int, horizontal: bool = False) -> None: ...

    @abstractmethod
    def key_down(self, key: str) -> None: ...

    @abstractmethod
    def key_up(self, key: str) -> None: ...

    @abstractmethod
    def type_char(self, ch: str) -> None: ...

    @abstractmethod
    def screenshot(self, region: tuple[int, int, int, int]):
        """Return a PIL RGB image of ``region`` = (x, y, width, height)."""

    @abstractmethod
    def screen_size(self) -> tuple[int, int]: ...


# ---------------------------------------------------------------------------
class PyAutoGUIBackend(InputBackend):
    name = "pyautogui"

    def __init__(self, failsafe: bool = True):
        try:
            import pyautogui
        except (Exception, SystemExit) as exc:
            # SystemExit: on Linux PyAutoGUI's MouseInfo helper calls sys.exit() when tkinter is not installed
            hint = (" Install tkinter (Debian/Ubuntu: sudo apt install python3-tk)."
                    if "tkinter" in str(exc).lower() else "")
            raise BackendUnavailable(
                "The mouse/keyboard library (PyAutoGUI) could not start: "
                f"{str(exc).strip()[:300]}. On Linux a graphical (X11) session is required.{hint}"
            ) from None
        self._pg = pyautogui
        pyautogui.PAUSE = 0                 # we do our own, interruptible, pacing
        pyautogui.MINIMUM_DURATION = 0
        pyautogui.MINIMUM_SLEEP = 0
        pyautogui.FAILSAFE = bool(failsafe)
        self._kbd = None
        self._kbd_tried = False

    def set_failsafe(self, enabled: bool) -> None:
        self._pg.FAILSAFE = bool(enabled)

    def _call(self, fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except self._pg.FailSafeException as exc:
            raise FailSafeTriggered("Mouse moved into a screen corner (fail-safe).") from exc

    def position(self):
        p = self._pg.position()
        return int(p.x), int(p.y)

    def move_to(self, x, y):
        self._call(self._pg.moveTo, x, y, _pause=False)

    def mouse_down(self, button):
        self._call(self._pg.mouseDown, button=button, _pause=False)

    def mouse_up(self, button):
        self._call(self._pg.mouseUp, button=button, _pause=False)

    def scroll(self, amount, horizontal=False):
        if horizontal:
            self._call(self._pg.hscroll, amount, _pause=False)
        else:
            self._call(self._pg.scroll, amount, _pause=False)

    def key_down(self, key):
        self._call(self._pg.keyDown, key, _pause=False)

    def key_up(self, key):
        self._call(self._pg.keyUp, key, _pause=False)

    def _keyboard(self):
        if not self._kbd_tried:
            self._kbd_tried = True
            try:
                from pynput.keyboard import Controller

                self._kbd = Controller()
            except Exception:
                self._kbd = None
        return self._kbd

    def type_char(self, ch):
        kbd = self._keyboard()
        if kbd is not None:
            kbd.type(ch)        # handles any Unicode character, including emoji
        elif ch.isascii():
            self._call(self._pg.write, ch, _pause=False)
        else:
            raise BackendUnavailable("Typing non-ASCII text needs the 'pynput' package.")

    def screenshot(self, region):
        from PIL import ImageGrab

        x, y, w, h = region
        bbox = (x, y, x + w, y + h)
        if sys.platform.startswith("win"):
            img = ImageGrab.grab(bbox=bbox, all_screens=True)
        else:
            img = ImageGrab.grab(bbox=bbox)
        if img.size != (w, h):          # macOS retina: grab is in physical pixels
            img = img.resize((w, h))
        return img.convert("RGB")

    def screen_size(self):
        s = self._pg.size()
        return int(s.width), int(s.height)


# ---------------------------------------------------------------------------
class FakeBackend(InputBackend):
    """Records every call instead of touching the machine."""

    name = "fake"

    def __init__(self, size=(1920, 1080), screen=None, call_delay: float = 0.0):
        self.size = size
        self.pos = (size[0] // 2, size[1] // 2)
        self.events: list[tuple] = []
        self.screen = screen           # PIL image, or callable(region) -> image
        self.call_delay = call_delay   # simulate a slow OS (used by stop tests)
        self.fail_on: dict[str, Exception] = {}
        self._lock = threading.Lock()

    def _rec(self, *event):
        if self.call_delay:
            time.sleep(self.call_delay)
        exc = self.fail_on.get(event[0])
        if exc is not None:
            raise exc
        with self._lock:
            self.events.append(event)

    def names(self) -> list[str]:
        return [e[0] for e in self.events]

    def position(self):
        return self.pos

    def move_to(self, x, y):
        self._rec("move", x, y)
        self.pos = (x, y)

    def mouse_down(self, button):
        self._rec("down", button)

    def mouse_up(self, button):
        self._rec("up", button)

    def scroll(self, amount, horizontal=False):
        self._rec("hscroll" if horizontal else "scroll", amount)

    def key_down(self, key):
        self._rec("key_down", key)

    def key_up(self, key):
        self._rec("key_up", key)

    def type_char(self, ch):
        self._rec("char", ch)

    def typed_text(self) -> str:
        return "".join(e[1] for e in self.events if e[0] == "char")

    def screenshot(self, region):
        from PIL import Image

        x, y, w, h = region
        if callable(self.screen):
            return self.screen(region)
        if self.screen is not None:
            return self.screen.crop((x, y, x + w, y + h)).convert("RGB")
        return Image.new("RGB", (w, h), (30, 30, 30))

    def screen_size(self):
        return self.size


# ---------------------------------------------------------------------------
class GatedBackend:
    """Stop-aware, lock-protected view of a backend.

    ``raw`` is the unguarded backend; it is used only to *release* held keys
    and buttons, which must still work after a stop.
    """

    def __init__(self, backend: InputBackend, control: RunControl):
        self.raw = backend
        self._control = control

    def _gated(self, name, *args):
        with INPUT_LOCK:
            self._control.raise_if_stopped()
            return getattr(self.raw, name)(*args)

    def position(self):
        return self.raw.position()

    def screen_size(self):
        return self.raw.screen_size()

    def screenshot(self, region):
        return self.raw.screenshot(region)

    def move_to(self, x, y):
        return self._gated("move_to", x, y)

    def mouse_down(self, button):
        return self._gated("mouse_down", button)

    def mouse_up(self, button):
        return self._gated("mouse_up", button)

    def scroll(self, amount, horizontal=False):
        return self._gated("scroll", amount, horizontal)

    def key_down(self, key):
        return self._gated("key_down", key)

    def key_up(self, key):
        return self._gated("key_up", key)

    def type_char(self, ch):
        return self._gated("type_char", ch)
