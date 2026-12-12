import json
import socket
import time
import urllib.error
import urllib.request

import pytest

from macroforge.core.actions import new_action as A
from macroforge.core.input_backend import FakeBackend
from macroforge.core.launcher import FakeLauncher
from macroforge.core.macro import Macro
from macroforge.recognition.window_detection import FakeWindowProbe
from macroforge.remote.server import RemoteServer
from macroforge.services import build_services
from macroforge.storage.macro_manager import MacroManager
from macroforge.utils.configuration import ConfigStore
from conftest import wait_for

TOKEN = "t" * 32


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def srv(tmp_path):
    fb = FakeBackend()
    svc = build_services(backend_factory=lambda: fb, macros=MacroManager(tmp_path / "lib"),
                         store=ConfigStore(tmp_path / "cfg.json"), windows=FakeWindowProbe())
    svc.config.remote.port = free_port()
    svc.config.remote.token = TOKEN
    svc.config.start_countdown_s = 0
    svc.prompts.subscribe(lambda ev, p: None)          # a desktop UI that never answers by itself
    server = RemoteServer(svc)
    assert server.start()
    svc.fb = fb
    svc.server = server
    svc.base = f"http://127.0.0.1:{server.port}"
    yield svc
    server.stop()


def call(svc, method, path, body=None, token=TOKEN, raw=None):
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["X-MacroForge-Token"] = token
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(svc.base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read() or b"null"), r.headers
    except urllib.error.HTTPError as e:
        raw_body = e.read()
        try:
            return e.code, json.loads(raw_body), e.headers
        except ValueError:
            return e.code, raw_body, e.headers


def make_macro(svc, *actions, name="Remote test"):
    m = Macro(name=name)
    m.actions = list(actions)
    return svc.macros.save(m)


# ---------------------------------------------------------------- serving & auth
def test_static_files_are_public_but_api_is_not(srv):
    for path, ctype in (("/", "text/html"), ("/app.js", "javascript"), ("/app.css", "text/css"),
                        ("/manifest.webmanifest", "manifest"), ("/apple-touch-icon.png", "image/png")):
        req = urllib.request.urlopen(srv.base + path)
        assert req.status == 200 and ctype in req.headers["Content-Type"]
        assert "default-src 'self'" in req.headers["Content-Security-Policy"]
        assert req.headers["X-Content-Type-Options"] == "nosniff"
    assert call(srv, "GET", "/api/ping", token=None)[0] == 401
    assert call(srv, "GET", "/api/ping", token="wrong")[0] == 401
    status, body, _ = call(srv, "GET", "/api/ping")
    assert status == 200 and body["app"] == "MacroForge"


def test_repeated_wrong_tokens_lock_out_the_address(srv):
    for _ in range(5):
        assert call(srv, "GET", "/api/ping", token="nope")[0] == 401
    status, body, _ = call(srv, "GET", "/api/ping")           # even the right token is refused for a while
    assert status == 429 and "Too many" in body["error"]


@pytest.mark.parametrize("path", ["/../../etc/passwd", "/%2e%2e/%2e%2e/etc/passwd", "/app.js/../../x", "/api/../app.js",
                                  "/secret.txt", "/api/macros/../../etc", "/api/macros/ABC", "/api/macros/a%2fb"])
def test_path_traversal_and_unknown_paths(srv, path):
    status, body, _ = call(srv, "GET", path)
    assert status in (404, 401) and b"root:" not in (body if isinstance(body, bytes) else json.dumps(body).encode())


def test_bad_bodies(srv):
    assert call(srv, "POST", "/api/macros", raw=b"{not json")[0] == 400
    assert call(srv, "POST", "/api/macros", raw=b"[1,2]")[0] == 400
    assert call(srv, "POST", "/api/macros", raw=b"x" * 1_200_000)[0] in (413, 400)


def test_server_binds_localhost_unless_lan_is_enabled(tmp_path):
    svc = build_services(backend_factory=lambda: FakeBackend(), macros=MacroManager(tmp_path / "l"),
                         store=ConfigStore(tmp_path / "c.json"))
    svc.config.remote.port = free_port()
    s = RemoteServer(svc)
    assert s.start() and s._httpd.server_address[0] == "127.0.0.1"
    s.stop()
    svc.config.remote.lan = True
    svc.config.remote.port = free_port()
    s2 = RemoteServer(svc)
    assert s2.start() and s2._httpd.server_address[0] == "0.0.0.0"
    s2.stop()
    assert "#token=" in s2.pairing_url("http://1.2.3.4:5/")


# ---------------------------------------------------------------- macros & editing
def test_spec_hides_launch_program(srv):
    _, spec, _ = call(srv, "GET", "/api/spec")
    types = {a["type"] for a in spec["actions"]}
    assert "click" in types and "launch_app" not in types
    assert spec["presets"] and [s["id"] for s in spec["speeds"]] == ["fast", "normal", "precision"]
    click = next(a for a in spec["actions"] if a["type"] == "click")
    assert any(f["name"] == "x" and f["show_if"] for f in click["fields"])


def test_spec_hides_every_open_action_and_the_presets_that_use_them(srv):
    _, spec, _ = call(srv, "GET", "/api/spec")
    hidden = {"launch_app", "open_url", "open_app"}
    assert not hidden & {a["type"] for a in spec["actions"]}
    assert not hidden & {p["type"] for p in spec["presets"]}           # no "Open Google" button on the phone
    assert spec["presets"]                                              # but the ordinary presets remain


def test_create_edit_reorder_delete_over_the_api(srv):
    _, created, _ = call(srv, "POST", "/api/macros", {"name": "From phone"})
    mid = created["macro"]["id"]
    assert created["macro"]["name"] == "From phone" and created["rows"] == []

    ops = f"/api/macros/{mid}/ops"
    _, r, _ = call(srv, "POST", ops, {"op": "add", "type": "type_text", "params": {"text": "hello"}})
    first = r["macro"]["actions"][0]["id"]
    _, r, _ = call(srv, "POST", ops, {"op": "add", "type": "if_window", "after_id": first})
    assert [a["type"] for a in r["macro"]["actions"]] == ["type_text", "if_window", "end_if"]
    _, r, _ = call(srv, "POST", ops, {"op": "add", "type": "click", "after_id": r["macro"]["actions"][1]["id"],
                                       "params": {"x": 10, "y": 20}})
    assert [row["depth"] for row in r["rows"]] == [0, 0, 1, 0]

    click = r["macro"]["actions"][2]["id"]
    _, r, _ = call(srv, "POST", ops, {"op": "update", "id": click, "params": {"x": 55, "button": "right"},
                                       "note": "go", "delay_after_ms": 120, "confirm": True})
    a = next(x for x in r["macro"]["actions"] if x["id"] == click)
    assert a["params"]["x"] == 55 and a["params"]["button"] == "right" and a["note"] == "go" \
        and a["delay_after_ms"] == 120 and a["confirm"] is True and r["problems"] == []

    _, r, _ = call(srv, "POST", ops, {"op": "update", "id": click, "params": {"clicks": 9}})
    assert r["problems"] and any(i["level"] == "error" for i in r["issues"])
    assert call(srv, "POST", ops, {"op": "update", "id": click, "params": {"bogus": 1}})[0] == 400
    assert call(srv, "POST", ops, {"op": "update", "id": "nosuchid"})[0] == 404
    assert call(srv, "POST", ops, {"op": "explode"})[0] == 400

    _, r, _ = call(srv, "POST", ops, {"op": "move", "id": first, "delta": 1})
    assert r["macro"]["actions"][0]["type"] == "if_window"
    _, r, _ = call(srv, "POST", ops, {"op": "duplicate", "id": click})
    assert [a["type"] for a in r["macro"]["actions"]].count("click") == 2
    _, r, _ = call(srv, "POST", ops, {"op": "delete", "id": r["macro"]["actions"][0]["id"]})   # the If: keeps contents
    assert [a["type"] for a in r["macro"]["actions"]] == ["type_text", "click", "click"]

    _, meta, _ = call(srv, "POST", f"/api/macros/{mid}/meta",
                      {"name": "Renamed", "speed_mode": "fast", "repeat": {"mode": "count", "count": 3}})
    assert meta["macro"]["name"] == "Renamed" and meta["macro"]["settings"]["repeat"]["count"] == 3
    assert srv.macros.load(mid).settings.speed_mode == "fast"          # really saved on the computer

    _, dup, _ = call(srv, "POST", f"/api/macros/{mid}/duplicate")
    assert dup["macro"]["id"] != mid
    assert call(srv, "DELETE", f"/api/macros/{mid}")[0] == 200
    assert call(srv, "GET", f"/api/macros/{mid}")[0] == 404


def test_the_phone_cannot_create_edit_or_remove_launch_actions(srv):
    m = make_macro(srv, A("launch_app", command="calc.exe"), A("wait"))
    ops = f"/api/macros/{m.id}/ops"
    assert call(srv, "POST", ops, {"op": "add", "type": "launch_app", "params": {"command": "evil.exe"}})[0] == 403
    launch = m.actions[0].id
    for body in ({"op": "update", "id": launch, "params": {"command": "evil.exe"}},
                 {"op": "update", "id": launch, "enabled": False},
                 {"op": "delete", "id": launch}, {"op": "duplicate", "id": launch}):
        assert call(srv, "POST", ops, body)[0] == 403
    assert srv.macros.load(m.id).actions[0].params["command"] == "calc.exe"      # untouched
    _, payload, _ = call(srv, "GET", f"/api/macros/{m.id}")
    assert payload["risks"]                                                       # and flagged for review


@pytest.mark.parametrize("kind,key,safe,evil", [("open_url", "url", "https://example.com", "https://evil.example"),
                                                ("open_app", "app", "notepad", "C:\\evil.exe")])
def test_the_phone_cannot_create_edit_or_remove_open_actions(srv, kind, key, safe, evil):
    m = make_macro(srv, A(kind, **{key: safe}), A("wait"))
    ops = f"/api/macros/{m.id}/ops"
    assert call(srv, "POST", ops, {"op": "add", "type": kind, "params": {key: evil}})[0] == 403
    step = m.actions[0].id
    for body in ({"op": "update", "id": step, "params": {key: evil}}, {"op": "update", "id": step, "enabled": False},
                 {"op": "delete", "id": step}, {"op": "duplicate", "id": step}):
        assert call(srv, "POST", ops, body)[0] == 403
    again = srv.macros.load(m.id)
    assert len(again.actions) == 2 and again.actions[0].params[key] == safe and again.actions[0].enabled


def test_a_phone_started_macro_that_opens_a_website_needs_desktop_approval(srv):
    srv.manager.launcher = launcher = FakeLauncher()
    m = make_macro(srv, A("open_url", url="example.com", wait_ms=0))
    _, payload, _ = call(srv, "GET", f"/api/macros/{m.id}")
    assert any("Opens a website: example.com" in str(r) for r in payload["risks"])
    assert call(srv, "POST", "/api/run", {"macro_id": m.id})[0] == 200
    assert wait_for(lambda: srv.manager.status()["state"] == "preflight", 3)
    assert srv.prompts.pending(remote_only=True) == []            # only the desktop can say yes
    srv.manager.stop()
    srv.manager.wait(5)
    assert launcher.calls == []


def test_cannot_edit_a_running_macro(srv):
    m = make_macro(srv, A("wait", duration_ms=30000))
    assert call(srv, "POST", "/api/run", {"macro_id": m.id})[0] == 200
    assert call(srv, "POST", f"/api/macros/{m.id}/ops", {"op": "add", "type": "wait"})[0] == 409
    assert call(srv, "DELETE", f"/api/macros/{m.id}")[0] == 409
    call(srv, "POST", "/api/stop")
    srv.manager.wait(5)


# ---------------------------------------------------------------- running
def test_dry_run_from_the_phone(srv):
    m = make_macro(srv, A("click", x=5, y=5), A("type_text", text="x"))
    status, body, _ = call(srv, "POST", "/api/run", {"macro_id": m.id, "dry_run": True, "speed_mode": "fast"})
    assert status == 200 and srv.manager.wait(5)
    _, st, _ = call(srv, "GET", "/api/status")
    assert st["status"]["state"] == "finished" and st["status"]["dry_run"] and st["status"]["source"] == "remote"
    assert srv.fb.events == []
    assert any(e["kind"] == "finished" for e in st["events"])
    _, again, _ = call(srv, "GET", f"/api/status?since={st['events'][-1]['seq']}")
    assert again["events"] == []


def test_phone_runs_get_a_countdown_and_can_be_stopped_from_the_phone(srv):
    m = make_macro(srv, A("type_text", text="hello"))
    assert call(srv, "POST", "/api/run", {"macro_id": m.id})[0] == 200
    assert wait_for(lambda: call(srv, "GET", "/api/status")[1]["status"]["state"] == "countdown", 3)
    assert call(srv, "POST", "/api/stop")[1]["stopped"] is True
    assert srv.manager.wait(5)
    assert srv.fb.events == [] and srv.manager.status()["state"] == "stopped"


def test_run_errors_are_reported_properly(srv):
    bad = make_macro(srv, A("key_press", key="nope"))
    status, body, _ = call(srv, "POST", "/api/run", {"macro_id": bad.id})
    assert status == 422 and "Unknown key" in body["error"]
    assert call(srv, "POST", "/api/run", {"macro_id": "abcdef123456"})[0] == 404
    slow = make_macro(srv, A("wait", duration_ms=30000), name="slow")
    assert call(srv, "POST", "/api/run", {"macro_id": slow.id, "dry_run": False})[0] == 200
    assert call(srv, "POST", "/api/run", {"macro_id": slow.id})[0] == 409
    call(srv, "POST", "/api/stop")
    srv.manager.wait(5)


def test_pause_and_resume_from_the_phone(srv):
    srv.config.start_countdown_s = 0
    m = make_macro(srv, A("wait", duration_ms=30000))
    call(srv, "POST", "/api/run", {"macro_id": m.id})
    assert wait_for(lambda: call(srv, "GET", "/api/status")[1]["status"]["state"] == "countdown", 3)
    call(srv, "POST", "/api/stop")
    srv.manager.wait(5)
    srv.manager.start(m, __import__("macroforge").core.execution_manager.RunOptions(source="test", skip_preflight=True, countdown_s=0))
    assert wait_for(lambda: srv.manager.status()["current_action"].startswith("Wait"))
    assert call(srv, "POST", "/api/pause")[1]["ok"] is True
    assert call(srv, "GET", "/api/status")[1]["status"]["state"] == "paused"
    assert call(srv, "POST", "/api/resume")[1]["ok"] is True
    call(srv, "POST", "/api/stop")
    srv.manager.wait(5)


# ---------------------------------------------------------------- prompts
def test_confirmations_can_be_answered_from_the_phone_but_secret_text_cannot(srv):
    m = make_macro(srv, A("confirm", message="Send the report?"), A("type_text", text="sent"))
    srv.manager.start(m, __import__("macroforge").core.execution_manager.RunOptions(source="test", skip_preflight=True, countdown_s=0))
    assert wait_for(lambda: srv.prompts.pending(remote_only=True))
    _, st, _ = call(srv, "GET", "/api/status")
    assert st["prompts"][0]["message"] == "Send the report?"
    assert call(srv, "POST", f"/api/prompts/{st['prompts'][0]['id']}", {"ok": True})[0] == 200
    assert srv.manager.wait(5) and srv.fb.typed_text() == "sent"

    t = make_macro(srv, A("prompt_type", prompt="password"), name="needs secret")
    srv.manager.start(t, __import__("macroforge").core.execution_manager.RunOptions(source="test", skip_preflight=True, countdown_s=0))
    assert wait_for(lambda: srv.prompts.pending())
    assert srv.prompts.pending(remote_only=True) == []                  # the phone never sees it ...
    pid = srv.prompts.pending()[0].id
    assert call(srv, "POST", f"/api/prompts/{pid}", {"ok": True})[0] == 404   # ... and cannot answer it
    srv.manager.stop()
    srv.manager.wait(5)


def test_risky_macros_started_from_the_phone_need_desktop_approval(srv):
    m = make_macro(srv, A("hotkey", keys="alt+f4"))
    assert call(srv, "POST", "/api/run", {"macro_id": m.id})[0] == 200
    assert wait_for(lambda: srv.manager.status()["state"] == "preflight", 3)
    assert srv.prompts.pending(remote_only=True) == []            # the phone cannot approve its own request
    assert srv.prompts.pending() and "alt+f4" in " ".join(srv.prompts.pending()[0].details).lower()
    srv.manager.stop()
    srv.manager.wait(5)
    assert srv.fb.events == []


# ---------------------------------------------------------------- settings
def test_settings_are_clamped_and_saved(srv):
    _, s, _ = call(srv, "POST", "/api/settings", {"mouse_speed_pct": 99999, "typing_speed_pct": 1,
                                                  "execution_delay_ms": 250, "speed_mode": "precision"})
    assert s["mouse_speed_pct"] == 1000 and s["typing_speed_pct"] == 10 and s["speed_mode"] == "precision"
    assert call(srv, "POST", "/api/settings", {"mouse_speed_pct": "fast"})[0] == 400
    assert ConfigStore(srv.store.path).config.execution_delay_ms == 250
