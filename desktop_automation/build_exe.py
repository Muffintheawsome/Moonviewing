"""Build a stand-alone MacroForge with PyInstaller.

    pip install -r requirements-dev.txt
    python build_exe.py              # folder build:  dist/MacroForge/MacroForge(.exe)   (recommended)
    python build_exe.py --onefile    # single file (slower to start, some antivirus tools dislike it)
    python build_exe.py --console    # keep a console window so command-line output is visible

Build on the operating system you want to run it on (PyInstaller does not cross-compile).
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--onefile", action="store_true", help="build a single executable file")
    ap.add_argument("--console", action="store_true", help="show a console window (useful for the CLI commands)")
    args = ap.parse_args()
    try:
        import PyInstaller.__main__ as pyi
    except ImportError:
        print("PyInstaller is not installed.  Run:  pip install pyinstaller")
        return 1
    sep = os.pathsep                                    # ';' on Windows, ':' elsewhere
    cmd = [
        str(ROOT / "main.py"),
        "--name", "MacroForge",
        "--noconfirm", "--clean",
        "--distpath", str(ROOT / "dist"), "--workpath", str(ROOT / "build"), "--specpath", str(ROOT / "build"),
        "--onefile" if args.onefile else "--onedir",
        "--console" if args.console else "--windowed",
        # data files that are not Python modules: the phone web app and the icons
        "--add-data", f"{ROOT / 'macroforge' / 'remote' / 'static'}{sep}macroforge/remote/static",
        "--add-data", f"{ROOT / 'macroforge' / 'resources'}{sep}macroforge/resources",
        "--hidden-import", "macroforge.demo.test_pad",
        "--exclude-module", "pytest",
    ]
    # pynput chooses its platform backend at run time, so PyInstaller cannot see it.  Name the modules
    # explicitly: "--collect-submodules pynput" would import pynput during the build, which fails on
    # Linux when no X display is running and then silently collects nothing.
    for mod in ("pynput.keyboard", "pynput.mouse"):
        for backend in ("_win32", "_darwin", "_xorg"):
            cmd += ["--hidden-import", f"{mod}.{backend}"]
    cmd += ["--hidden-import", "pynput._util.win32", "--hidden-import", "pynput._util.darwin",
            "--hidden-import", "pynput._util.xorg", "--hidden-import", "pynput._util.win32_vks",
            "--hidden-import", "pynput._util.xorg_keysyms", "--hidden-import", "pynput._util.darwin_vks"]
    if sys.platform.startswith("linux"):
        cmd += ["--collect-submodules", "Xlib"]       # python-xlib: pure Python, imported lazily by pynput
    icon = ROOT / "macroforge" / "resources" / "icon.ico"
    if icon.exists() and sys.platform.startswith("win"):
        cmd += ["--icon", str(icon)]
    print("PyInstaller", " ".join(cmd))
    pyi.run(cmd)
    out = ROOT / "dist" / ("MacroForge" + (".exe" if sys.platform.startswith("win") and args.onefile else ""))
    print(f"\nDone. Run: {out if args.onefile else out / ('MacroForge' + ('.exe' if sys.platform.startswith('win') else ''))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
