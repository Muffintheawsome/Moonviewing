"""Phone/tablet companion server (the iPhone 14 Pro Max app is a web app served from here).

Why a web app?  iOS does not let any app control the mouse or keyboard of
*other* apps, so the automation itself must run on the computer.  The phone is
a remote control: start/stop/pause macros, watch progress live, edit macros
and answer confirmation questions.

Security model - read this before enabling it
----------------------------------------------
* **Off by default.**  Nothing listens until you enable it in Settings.
* **Localhost-only by default** even when enabled; "allow other devices on my
  network" must be ticked separately.
* Every API call needs the pairing token (an unguessable 192-bit secret) in
  the ``X-MacroForge-Token`` header.  Comparison is constant-time, failed
  attempts are throttled per address.  Because the token travels in a custom
  header the API cannot be driven from another website (no CORS, no cookies).
* The connection is plain HTTP.  Use it on a network you trust (home Wi-Fi) or
  through a VPN such as Tailscale; do not expose the port to the internet.
* The phone **cannot** create or change "Launch program" actions, so a stolen
  token cannot be used to run arbitrary programs.  Macros that contain risky
  actions still need approval *on the computer* before they run.
* Every run started from the phone shows a countdown (at least 3 s) and the
  desktop's always-visible indicator, and is logged.
* Only a fixed list of static files is served; API paths are matched against
  strict patterns.
"""
from __future__ import annotations

import hmac
import json
import re
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .. import APP_NAME, __version__
from ..core.actions import ACTION_SPECS, CATEGORIES, PRESETS
from ..core.execution_manager import RunOptions
from ..core.macro import Macro, RepeatSettings
from ..core.safety import scan_risks
from ..core.speed import SPEED_PROFILES
from ..core.validation import validate_macro
from ..editor import action_manager as am
from ..services import Services
from ..storage.macro_manager import MacroNotFound
from ..utils.logging_setup import get_logger

log = get_logger("remote")

STATIC_DIR = Path(__file__).resolve().parent / "static"
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
    "/icon-180.png": ("icon-180.png", "image/png"),
    "/icon-512.png": ("icon-512.png", "image/png"),
    "/favicon.png": ("icon-180.png", "image/png"),
    "/apple-touch-icon.png": ("icon-180.png", "image/png"),
}
MAX_BODY = 1_000_000
MAX_FAILS = 5
LOCKOUT_S = 60
ID = r"([a-z0-9]{6,32})"
REMOTE_FORBIDDEN_TYPES = {"launch_app", "open_url", "open_app"}


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def lan_addresses() -> list[str]:
    """This computer's IPv4 addresses on the local network (for the pairing QR code)."""
    found: list[str] = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))        # no packet is sent; this just selects the outgoing interface
        found.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip not in found:
                found.append(ip)
    except OSError:
        pass
    return [ip for ip in found if not ip.startswith("127.")]


class RemoteServer:
    def __init__(self, services: Services):
        self.svc = services
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._unsub = None
        self._fails: dict[str, tuple[int, float]] = {}
        self._fail_lock = threading.Lock()
        self.error = ""
        self._static = {p: (STATIC_DIR / f).read_bytes() for p, (f, _) in STATIC_FILES.items()
                        if (STATIC_DIR / f).exists()}

    # ------------------------------------------------------------ lifecycle
    @property
    def running(self) -> bool:
        return self._httpd is not None

    @property
    def port(self) -> int:
        return self._httpd.server_address[1] if self._httpd else self.svc.config.remote.port

    def urls(self) -> list[str]:
        cfg = self.svc.config.remote
        hosts = lan_addresses() if cfg.lan else ["127.0.0.1"]
        return [f"http://{h}:{self.port}/" for h in hosts] or [f"http://127.0.0.1:{self.port}/"]

    def pairing_url(self, host_url: str | None = None) -> str:
        """URL to put in the QR code: the token is in the #fragment, which browsers never send over the network."""
        base = host_url or self.urls()[0]
        return f"{base}#token={self.svc.config.remote.ensure_token()}"

    def start(self) -> bool:
        if self._httpd:
            return True
        cfg = self.svc.config.remote
        cfg.ensure_token()
        handler = self._make_handler()
        try:
            httpd = ThreadingHTTPServer(("0.0.0.0" if cfg.lan else "127.0.0.1", cfg.port), handler)
        except OSError as exc:
            self.error = f"Could not start the phone server on port {cfg.port}: {exc}"
            log.warning(self.error)
            return False
        httpd.daemon_threads = True
        self._httpd = httpd
        self._thread = threading.Thread(target=httpd.serve_forever, name="remote-server", daemon=True)
        self._thread.start()
        # the phone can answer 'confirm' questions, so it counts as an interface for the broker
        self._unsub = self.svc.prompts.subscribe(lambda ev, payload: None, kind="remote")
        self.error = ""
        log.info("Phone server listening on %s", ", ".join(self.urls()))
        return True

    def stop(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        log.info("Phone server stopped")

    # ------------------------------------------------------------ auth throttling
    def _locked(self, ip: str) -> bool:
        with self._fail_lock:
            n, until = self._fails.get(ip, (0, 0.0))
            return n >= MAX_FAILS and time.monotonic() < until

    def _record_fail(self, ip: str) -> None:
        with self._fail_lock:
            n, until = self._fails.get(ip, (0, 0.0))
            if time.monotonic() > until and n >= MAX_FAILS:
                n = 0
            self._fails[ip] = (n + 1, time.monotonic() + LOCKOUT_S)

    def _clear_fails(self, ip: str) -> None:
        with self._fail_lock:
            self._fails.pop(ip, None)

    # ------------------------------------------------------------ HTTP handler
    def _make_handler(self):
        server = self

        class Handler(BaseHTTPRequestHandler):
            server_version = APP_NAME
            sys_version = ""
            protocol_version = "HTTP/1.1"

            def log_message(self, fmt, *args):      # route access logs to our logger, quietly
                log.debug("%s %s", self.client_address[0], fmt % args)

            # ---- plumbing
            def _send(self, status: int, body: bytes, ctype: str, extra: dict | None = None):
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Cache-Control", "no-store")
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
                    "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)

            def _json(self, status: int, payload):
                self._send(status, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

            def _body(self):
                length = int(self.headers.get("Content-Length") or 0)
                if length > MAX_BODY:
                    raise ApiError(413, "Request too large.")
                if not length:
                    return {}
                try:
                    data = json.loads(self.rfile.read(length).decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    raise ApiError(400, "The request body must be JSON.") from None
                if not isinstance(data, dict):
                    raise ApiError(400, "The request body must be a JSON object.")
                return data

            def _authorise(self):
                ip = self.client_address[0]
                if server._locked(ip):
                    raise ApiError(429, "Too many wrong attempts. Wait a minute and try again.")
                supplied = self.headers.get("X-MacroForge-Token", "")
                expected = server.svc.config.remote.token
                if not expected or not hmac.compare_digest(supplied.encode(), expected.encode()):
                    server._record_fail(ip)
                    raise ApiError(401, "Wrong or missing pairing token.")
                server._clear_fails(ip)

            def _dispatch(self, method: str):
                parsed = urlparse(self.path)
                path = parsed.path
                try:
                    if method == "GET" and path in server._static:
                        _, ctype = STATIC_FILES[path]
                        return self._send(200, server._static[path], ctype)
                    if not path.startswith("/api/"):
                        raise ApiError(404, "Not found.")
                    self._authorise()
                    body = self._body() if method in ("POST", "PUT", "DELETE") else {}
                    result = server.route(method, path, parse_qs(parsed.query), body, self.client_address[0])
                    self._json(200, result)
                except ApiError as exc:
                    self._json(exc.status, {"error": exc.message})
                except MacroNotFound:
                    self._json(404, {"error": "That macro does not exist."})
                except Exception:       # never leak a traceback to the network
                    log.exception("API error on %s %s", method, path)
                    self._json(500, {"error": "Something went wrong on the computer. See its log."})

            def do_GET(self):
                self._dispatch("GET")

            def do_POST(self):
                self._dispatch("POST")

            def do_PUT(self):
                self._dispatch("PUT")

            def do_DELETE(self):
                self._dispatch("DELETE")

        return Handler

    # ------------------------------------------------------------ routing
    def route(self, method: str, path: str, query: dict, body: dict, ip: str):
        svc, mgr = self.svc, self.svc.manager
        m = None

        if method == "GET" and path == "/api/ping":
            return {"ok": True, "app": APP_NAME, "version": __version__, "host": socket.gethostname()}
        if method == "GET" and path == "/api/spec":
            return self._spec()
        if method == "GET" and path == "/api/status":
            return self._status(int(query.get("since", ["0"])[0] or 0))
        if method == "GET" and path == "/api/macros":
            return {"macros": [i.to_dict() for i in svc.macros.list_macros()]}
        if method == "POST" and path == "/api/macros":
            name = str(body.get("name") or "New macro").strip()[:120]
            macro = svc.macros.create(svc.macros.unique_name(name))
            macro.settings.speed_mode = svc.config.speed_mode
            return self._macro_payload(svc.macros.save(macro))

        if (m := re.fullmatch(rf"/api/macros/{ID}", path)):
            mid = m.group(1)
            if method == "GET":
                return self._macro_payload(svc.macros.load(mid))
            if method == "DELETE":
                if mgr.is_active and mgr.status()["macro_id"] == mid:
                    raise ApiError(409, "That macro is running. Stop it first.")
                svc.macros.delete(mid)
                return {"ok": True}
        if (m := re.fullmatch(rf"/api/macros/{ID}/duplicate", path)) and method == "POST":
            return self._macro_payload(svc.macros.duplicate(m.group(1)))
        if (m := re.fullmatch(rf"/api/macros/{ID}/meta", path)) and method == "POST":
            return self._edit_meta(m.group(1), body)
        if (m := re.fullmatch(rf"/api/macros/{ID}/ops", path)) and method == "POST":
            return self._edit_ops(m.group(1), body)

        if method == "POST" and path == "/api/run":
            return self._run(body, ip)
        if method == "POST" and path == "/api/stop":
            return {"stopped": mgr.stop("Stopped from the phone")}
        if method == "POST" and path == "/api/pause":
            return {"ok": mgr.pause()}
        if method == "POST" and path == "/api/resume":
            return {"ok": mgr.resume()}
        if (m := re.fullmatch(r"/api/prompts/([a-f0-9]{12})", path)) and method == "POST":
            ok = svc.prompts.answer(m.group(1), bool(body.get("ok")), from_remote=True)
            if not ok:
                raise ApiError(404, "That question is no longer waiting, or must be answered on the computer.")
            return {"ok": True}
        if path == "/api/settings":
            return self._settings(method, body)
        raise ApiError(404, "Unknown API call.")

    # ------------------------------------------------------------ handlers
    def _spec(self) -> dict:
        return {
            "categories": list(CATEGORIES),
            # the phone may not create actions that open websites, apps or programs
            "actions": [s.to_public() for s in ACTION_SPECS.values() if s.type not in REMOTE_FORBIDDEN_TYPES],
            "presets": [{"label": l, "type": t, "params": p} for l, t, p in PRESETS
                        if t not in REMOTE_FORBIDDEN_TYPES],
            "speeds": [{"id": p.name, "label": p.label, "description": p.description}
                       for p in SPEED_PROFILES.values()],
        }

    def _status(self, since: int) -> dict:
        mgr, cfg = self.svc.manager, self.svc.config
        return {
            "status": mgr.status(),
            "events": mgr.events_since(since, 100),
            "prompts": [r.to_public() for r in self.svc.prompts.pending(remote_only=True)],
            "settings": {"speed_mode": cfg.speed_mode, "mouse_speed_pct": cfg.mouse_speed_pct,
                         "typing_speed_pct": cfg.typing_speed_pct, "execution_delay_ms": cfg.execution_delay_ms,
                         "failsafe_corner": cfg.failsafe_corner},
            "hotkeys": {"stop": cfg.hotkey_stop, "pause": cfg.hotkey_pause},
        }

    def _macro_payload(self, macro: Macro) -> dict:
        report = validate_macro(macro, asset_exists=lambda n: self.svc.macros.asset_exists(macro.id, n))
        return {
            "macro": macro.to_dict(),
            "rows": am.describe(macro),
            "issues": [i.to_dict() for i in report.issues],
            "risks": [r.to_dict() for r in scan_risks(macro)],
        }

    def _edit_meta(self, mid: str, body: dict) -> dict:
        self._refuse_if_running(mid)
        macro = self.svc.macros.load(mid)
        if "name" in body:
            name = str(body["name"]).strip()[:120]
            if not name:
                raise ApiError(400, "The name cannot be empty.")
            macro.name = name
        if "description" in body:
            macro.description = str(body["description"])[:2000]
        s = macro.settings
        if body.get("speed_mode") in SPEED_PROFILES:
            s.speed_mode = body["speed_mode"]
        if body.get("on_error") in ("stop", "continue"):
            s.on_error = body["on_error"]
        if isinstance(body.get("repeat"), dict):
            merged = {**s.repeat.to_dict(), **body["repeat"]}
            s.repeat = RepeatSettings.from_dict(merged)
        self.svc.macros.save(macro)
        return self._macro_payload(macro)

    def _refuse_if_running(self, mid: str) -> None:
        mgr = self.svc.manager
        if mgr.is_active and mgr.status()["macro_id"] == mid:
            raise ApiError(409, "That macro is running. Stop it before editing.")

    def _edit_ops(self, mid: str, body: dict) -> dict:
        self._refuse_if_running(mid)
        macro = self.svc.macros.load(mid)
        op = body.get("op")

        def index_of(key="id") -> int:
            i = macro.action_index(str(body.get(key, "")))
            if i < 0:
                raise ApiError(404, "That action no longer exists. Refresh the macro.")
            return i

        problems: list[str] = []
        try:
            if op == "add":
                atype = str(body.get("type", ""))
                if atype in REMOTE_FORBIDDEN_TYPES:
                    raise ApiError(403, "'Launch program' actions can only be created on the computer.")
                after = index_of("after_id") if body.get("after_id") else None
                params = body.get("params") if isinstance(body.get("params"), dict) else {}
                am.add_action(macro, atype, after, params)
            elif op == "delete":
                i = index_of()
                if macro.actions[i].type in REMOTE_FORBIDDEN_TYPES:
                    raise ApiError(403, "'Launch program' actions can only be removed on the computer.")
                am.delete_action(macro, i)
            elif op == "duplicate":
                i = index_of()
                if macro.actions[i].type in REMOTE_FORBIDDEN_TYPES:
                    raise ApiError(403, "'Launch program' actions can only be copied on the computer.")
                am.duplicate_action(macro, i)
            elif op == "move":
                delta = -1 if int(body.get("delta", 0)) < 0 else 1
                am.move_action(macro, index_of(), delta)
            elif op == "update":
                i = index_of()
                a = macro.actions[i]
                if a.type in REMOTE_FORBIDDEN_TYPES:
                    raise ApiError(403, "'Launch program' actions can only be edited on the computer.")
                delay = body["delay_after_ms"] if "delay_after_ms" in body else "keep"
                if delay not in ("keep", None) and (isinstance(delay, bool) or not isinstance(delay, int)):
                    raise ApiError(400, "delay_after_ms must be a whole number or null.")
                params = body.get("params") if isinstance(body.get("params"), dict) else None
                if params:
                    unknown = set(params) - {f.name for f in a.spec.fields}
                    if unknown:
                        raise ApiError(400, f"Unknown field(s): {', '.join(sorted(unknown))}")
                problems = am.update_action(
                    macro, i, params=params, note=body.get("note"), delay_after_ms=delay,
                    confirm=body.get("confirm"), enabled=body.get("enabled"))
            else:
                raise ApiError(400, "Unknown edit operation.")
        except (ValueError, IndexError, TypeError) as exc:
            raise ApiError(400, str(exc)) from exc
        self.svc.macros.save(macro)
        payload = self._macro_payload(macro)
        payload["problems"] = problems
        return payload

    def _run(self, body: dict, ip: str) -> dict:
        mid = str(body.get("macro_id", ""))
        macro = self.svc.macros.load(mid)
        speed = body.get("speed_mode")
        repeat = None
        if body.get("repeat_count") is not None:
            try:
                count = int(body["repeat_count"])
            except (TypeError, ValueError):
                raise ApiError(400, "repeat_count must be a number.") from None
            repeat = RepeatSettings(mode="count", count=max(1, min(count, 100000)),
                                    delay_between_s=macro.settings.repeat.delay_between_s,
                                    max_duration_s=macro.settings.repeat.max_duration_s)
        res = self.svc.manager.start(macro, RunOptions(
            speed_mode=speed if speed in SPEED_PROFILES else None, repeat=repeat,
            dry_run=bool(body.get("dry_run")), source="remote", remote_addr=ip))
        if not res.ok:
            raise ApiError(409 if "already running" in res.message else 422, res.message)
        log.warning("Run of '%s' requested from %s", macro.name, ip)
        return {"ok": True, "run_id": res.run_id}

    def _settings(self, method: str, body: dict) -> dict:
        cfg = self.svc.config
        if method == "POST":
            if body.get("speed_mode") in SPEED_PROFILES:
                cfg.speed_mode = body["speed_mode"]
            for key, lo, hi in (("mouse_speed_pct", 10, 1000), ("typing_speed_pct", 10, 1000),
                                ("execution_delay_ms", 0, 60000)):
                if key in body:
                    try:
                        setattr(cfg, key, max(lo, min(hi, int(body[key]))))
                    except (TypeError, ValueError):
                        raise ApiError(400, f"{key} must be a number.") from None
            self.svc.store.save()
        return self._status(0)["settings"]
