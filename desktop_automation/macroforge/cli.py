"""Command line: ``python main.py`` opens the window, the sub-commands work without one.

    python main.py                       open the window
    python main.py list                  list saved macros
    python main.py run "My macro"        run it (asks for the same approvals as the window)
    python main.py run X --dry-run       simulate only
    python main.py validate X            check a macro without running it
    python main.py export X file.json    export / import macros (with their images)
    python main.py import file.json
    python main.py code X                print a macro as text code (to copy and share)
    python main.py from-code file.txt    make a macro from text code ("-" reads the code from standard input)
    python main.py serve                 start only the phone server (no window)
    python main.py demo                  run the harmless Test Pad demo
"""
from __future__ import annotations

import argparse
import sys
import threading
import time
from pathlib import Path

from . import APP_NAME, __version__
from .core.execution_manager import ACTIVE_STATES, RunOptions
from .core.macro import Macro, RepeatSettings
from .core.prompts import Confirmation
from .core.script import macro_to_script, parse_script
from .core.validation import validate_macro
from .services import Services, build_services
from .storage.macro_manager import MacroImportError
from .utils.logging_setup import setup_logging


def _find(services: Services, text: str) -> Macro:
    infos = services.macros.list_macros()
    exact = [i for i in infos if i.id == text or i.name.lower() == text.lower()]
    part = [i for i in infos if text.lower() in i.name.lower()]
    hit = exact or part
    if not hit:
        raise SystemExit(f"No macro matches '{text}'. Try: python main.py list")
    if len(hit) > 1:
        raise SystemExit("More than one macro matches:\n  " + "\n  ".join(f"{i.name}  ({i.id})" for i in hit))
    return services.macros.load(hit[0].id)


class ConsolePrompter:
    """Answers the engine's questions in the terminal."""

    def __init__(self, services: Services, assume_yes: bool):
        self.services = services
        self.assume_yes = assume_yes
        self._seen: set[str] = set()
        services.prompts.subscribe(self._on_event, "desktop")

    def _on_event(self, event: str, payload) -> None:
        if event == "notify":
            print(f"[{payload['level']}] {payload['title']}: {payload['message']}")
        elif event == "prompt":
            threading.Thread(target=self._ask, args=(payload,), daemon=True).start()

    def _ask(self, req) -> None:
        if req.kind == "confirm":
            print(f"\n{req.title}\n{req.message}")
            for d in req.details:
                print(f"  - {d}")
            if self.assume_yes:
                print("  --yes given: approved.")
                self.services.prompts.answer(req.id, Confirmation(True))
                return
            if not sys.stdin or not sys.stdin.isatty():
                print("  No terminal to ask on - declined. Re-run with --yes to approve in advance.")
                self.services.prompts.answer(req.id, Confirmation(False))
                return
            ans = input("Approve? [y/N] ").strip().lower()
            self.services.prompts.answer(req.id, Confirmation(ans in ("y", "yes")))
        else:
            import getpass
            text = getpass.getpass(f"{req.message} ") if req.secret else input(f"{req.message} ")
            self.services.prompts.answer(req.id, text)


def cmd_list(services: Services, _args) -> int:
    infos = services.macros.list_macros()
    if not infos:
        print("No macros yet.")
    for i in infos:
        print(f"{i.name:<40} {i.action_count:>3} {'action ' if i.action_count == 1 else 'actions'}  "
              f"{i.speed_mode:<9} {i.id}")
    return 0


def cmd_validate(services: Services, args) -> int:
    macro = _find(services, args.macro)
    report = validate_macro(macro, asset_exists=lambda n: services.macros.asset_exists(macro.id, n))
    for issue in report.issues:
        print(issue)
    print("OK - this macro can run." if report.ok else "This macro cannot run until the errors are fixed.")
    return 0 if report.ok else 1


def cmd_run(services: Services, args) -> int:
    macro = _find(services, args.macro)
    ConsolePrompter(services, args.yes)
    services.emergency.start()
    repeat = RepeatSettings(mode="count", count=args.repeat, delay_between_s=macro.settings.repeat.delay_between_s) \
        if args.repeat else None
    result = services.manager.start(macro, RunOptions(speed_mode=args.speed, repeat=repeat, dry_run=args.dry_run,
                                                      countdown_s=args.countdown, source="cli"))
    if not result.ok:
        print(result.message)
        for line in result.issues:
            print("  -", line)
        return 1
    stop_hint = services.config.hotkey_stop
    print(f"Running '{macro.name}'. Stop with {stop_hint} or Ctrl+C.")
    seq = 0
    try:
        while True:
            for e in services.manager.events_since(seq):
                seq = e["seq"]
                if e["kind"] != "action" or args.verbose:
                    print(f"[{time.strftime('%H:%M:%S', time.localtime(e['ts']))}] {e['message']}")
            if not services.manager.is_active and services.manager.status()["state"] not in ACTIVE_STATES \
                    and services.manager.wait(0.05):
                break
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nStopping...")
        services.manager.stop("Stopped from the terminal")
        services.manager.wait(5)
    for e in services.manager.events_since(seq):
        if e["kind"] != "action" or args.verbose:
            print(f"[{time.strftime('%H:%M:%S', time.localtime(e['ts']))}] {e['message']}")
    state = services.manager.status()["state"]
    services.emergency.shutdown()
    return 0 if state == "finished" else 1


def cmd_export(services: Services, args) -> int:
    macro = _find(services, args.macro)
    services.macros.export_macro(macro.id, Path(args.file))
    print(f"Exported '{macro.name}' to {args.file}")
    return 0


def cmd_import(services: Services, args) -> int:
    try:
        macro = services.macros.import_macro(Path(args.file))
    except MacroImportError as exc:
        print(f"Cannot import: {exc}")
        return 1
    print(f"Imported as '{macro.name}' ({macro.id}). It will show a safety review before its first run.")
    return 0


def cmd_code(services: Services, args) -> int:
    sys.stdout.write(macro_to_script(_find(services, args.macro)))
    return 0


def cmd_from_code(services: Services, args) -> int:
    try:
        text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"Cannot read the code: {exc}")
        return 1
    parsed = parse_script(text, name=args.name or Path(args.file).stem.replace("_", " ").strip() or None)
    for problem in parsed.problems:
        print(f"{'ERROR' if problem.level == 'error' else 'warning'}: {problem}")
    if not parsed.ok:
        print("Nothing was created. Fix the problems above and try again.")
        return 1
    macro = parsed.macro
    if args.name:
        macro.name = args.name
    macro.name = services.macros.unique_name(macro.name)
    if not parsed.has_speed:
        macro.settings.speed_mode = services.config.speed_mode
    services.macros.save(macro)
    print(f"Created '{macro.name}' ({len(macro.actions)} steps). Run it with:  python main.py run \"{macro.name}\"")
    return 0


def cmd_serve(services: Services, args) -> int:
    from .remote.server import RemoteServer
    cfg = services.config.remote
    cfg.enabled = True
    if args.lan:
        cfg.lan = True
    if args.port:
        cfg.port = args.port
    server = RemoteServer(services)
    if not server.start():
        print(server.error)
        return 1
    services.emergency.start()
    url = server.pairing_url()
    print(f"Phone server is running. Open this on the phone (same Wi-Fi):\n  {url}\n")
    try:
        import segno
        segno.make(url).terminal(compact=True)
    except Exception:
        pass
    if not cfg.lan:
        print("Only this computer can connect. Add --lan to allow your phone (unencrypted - trusted networks only).")
    print("Press Ctrl+C to stop.")
    ConsolePrompter(services, False)
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    server.stop()
    services.manager.stop("Server stopped")
    services.emergency.shutdown()
    services.store.save()
    return 0


def cmd_demo(services: Services, args) -> int:
    services.ensure_samples()
    args.macro = "Demo: Test Pad walkthrough"
    args.speed, args.repeat, args.countdown, args.verbose = None, 0, None, False
    return cmd_run(services, args)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="macroforge", description=f"{APP_NAME} {__version__} - desktop automation",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    sub = ap.add_subparsers(dest="command")
    sub.add_parser("gui", help="open the window (default)")
    sub.add_parser("list", help="list saved macros")
    p = sub.add_parser("validate", help="check a macro")
    p.add_argument("macro")
    p = sub.add_parser("run", help="run a macro")
    p.add_argument("macro", help="name or id")
    p.add_argument("--dry-run", action="store_true", help="simulate only")
    p.add_argument("--speed", choices=("fast", "normal", "precision"))
    p.add_argument("--repeat", type=int, default=0, help="repeat this many times (0 = as saved)")
    p.add_argument("--countdown", type=int, help="seconds to wait before starting")
    p.add_argument("--yes", action="store_true", help="approve the safety review in advance")
    p.add_argument("--verbose", action="store_true", help="print every step")
    p = sub.add_parser("export", help="export a macro with its images")
    p.add_argument("macro")
    p.add_argument("file")
    p = sub.add_parser("import", help="import an exported macro")
    p.add_argument("file")
    p = sub.add_parser("code", help="print a macro as text code")
    p.add_argument("macro")
    p = sub.add_parser("from-code", help="make a macro from text code")
    p.add_argument("file", help='a text file, or "-" for standard input')
    p.add_argument("--name", help="name for the new macro")
    p = sub.add_parser("serve", help="start the phone server without a window")
    p.add_argument("--lan", action="store_true", help="allow other devices on the network")
    p.add_argument("--port", type=int)
    p = sub.add_parser("demo", help="run the safe Test Pad demo macro")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--yes", action="store_true")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    command = args.command or "gui"
    if command == "gui":
        from .app import run_gui
        return run_gui([sys.argv[0]])
    setup_logging()
    services = build_services()
    handler = {"list": cmd_list, "validate": cmd_validate, "run": cmd_run, "export": cmd_export,
               "import": cmd_import, "code": cmd_code, "from-code": cmd_from_code, "serve": cmd_serve,
               "demo": cmd_demo}[command]
    services.ensure_samples()
    return handler(services, args)
