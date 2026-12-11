"""Questions the engine asks the human: confirmations and run-time text entry.

The engine runs on a worker thread and must be able to *block* until the user
answers, but it must also be interruptible (STOP cancels a pending question).
The :class:`PromptBroker` is the meeting point: user interfaces (the desktop
window, the phone app, a console) subscribe, show the question and call
:meth:`PromptBroker.answer`.

Safe default: if no interface is attached that is able to answer, a
confirmation is **declined** instead of waiting forever or assuming "yes".
"""
from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Confirmation:
    ok: bool
    trust: bool = False        # the user ticked "trust this macro as it is"


@dataclass
class PromptRequest:
    kind: str                  # "confirm" | "text"
    title: str
    message: str
    details: list[str] = field(default_factory=list)
    secret: bool = False
    remote_ok: bool = False    # may the phone answer this one?
    offer_trust: bool = False
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    created: float = field(default_factory=time.time)
    answer: Any = None
    event: threading.Event = field(default_factory=threading.Event, repr=False)

    def to_public(self) -> dict:
        return {"id": self.id, "kind": self.kind, "title": self.title, "message": self.message,
                "details": self.details, "secret": self.secret, "remote_ok": self.remote_ok,
                "offer_trust": self.offer_trust, "created": self.created}


Subscriber = Callable[[str, Any], None]


class PromptBroker:
    def __init__(self):
        self._lock = threading.Lock()
        self._pending: dict[str, PromptRequest] = {}
        self._subs: list[tuple[Subscriber, str]] = []
        self.auto_confirm: bool | None = None     # tests/CLI: answer confirmations without a UI

    # ------------------------------------------------------------ UI side
    def subscribe(self, callback: Subscriber, kind: str = "desktop") -> Callable[[], None]:
        """``callback(event, payload)`` gets 'prompt', 'resolved' and 'notify' events."""
        entry = (callback, kind)
        with self._lock:
            self._subs.append(entry)

        def unsubscribe():
            with self._lock:
                if entry in self._subs:
                    self._subs.remove(entry)
        return unsubscribe

    def _fire(self, event: str, payload: Any) -> None:
        with self._lock:
            subs = list(self._subs)
        for cb, _ in subs:
            try:
                cb(event, payload)
            except Exception:
                pass

    def pending(self, remote_only: bool = False) -> list[PromptRequest]:
        with self._lock:
            reqs = list(self._pending.values())
        return [r for r in reqs if r.remote_ok or not remote_only]

    def answer(self, prompt_id: str, value: Any, *, from_remote: bool = False) -> bool:
        with self._lock:
            req = self._pending.get(prompt_id)
        if req is None or (from_remote and not req.remote_ok):
            return False
        if req.kind == "confirm" and not isinstance(value, Confirmation):
            value = Confirmation(bool(value))
        req.answer = value
        req.event.set()
        return True

    # ------------------------------------------------------------ engine side
    def _can_answer(self, remote_ok: bool) -> bool:
        with self._lock:
            kinds = [k for _, k in self._subs]
        return "desktop" in kinds or (remote_ok and "remote" in kinds)

    def _ask(self, req: PromptRequest, timeout_s: float, cancel: threading.Event | None) -> Any:
        with self._lock:
            self._pending[req.id] = req
        self._fire("prompt", req)
        deadline = time.monotonic() + timeout_s
        try:
            while not req.event.wait(0.1):
                if (cancel is not None and cancel.is_set()) or time.monotonic() > deadline:
                    break
            return req.answer if req.event.is_set() else None
        finally:
            with self._lock:
                self._pending.pop(req.id, None)
            self._fire("resolved", req.id)

    def ask_confirm(self, title: str, message: str, details: list[str] | None = None, *,
                    remote_ok: bool = False, offer_trust: bool = False, timeout_s: float = 300,
                    cancel: threading.Event | None = None) -> Confirmation:
        if self.auto_confirm is not None:
            return Confirmation(self.auto_confirm)
        if not self._can_answer(remote_ok):
            return Confirmation(False)
        req = PromptRequest("confirm", title, message, details or [], remote_ok=remote_ok, offer_trust=offer_trust)
        answer = self._ask(req, timeout_s, cancel)
        return answer if isinstance(answer, Confirmation) else Confirmation(False)

    def ask_text(self, title: str, message: str, *, secret: bool = True, timeout_s: float = 300,
                 cancel: threading.Event | None = None) -> str | None:
        """Ask for text on the desktop only (never over the network)."""
        if not self._can_answer(False):
            return None
        req = PromptRequest("text", title, message, secret=secret, remote_ok=False)
        answer = self._ask(req, timeout_s, cancel)
        return answer if isinstance(answer, str) else None

    def notify(self, title: str, message: str, level: str = "info") -> None:
        self._fire("notify", {"title": title, "message": message, "level": level, "time": time.time()})
