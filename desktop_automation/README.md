# MacroForge

A desktop mouse-and-keyboard automation and macro tool for **your own computer**, written in Python with a
PySide6 interface, plus an **iPhone companion app** (a web app installed on the Home Screen, tuned for the
iPhone 14 Pro Max) that remote-controls the desktop program.

| Desktop (PySide6, dark / light) | iPhone 14 Pro Max companion |
|---|---|
| ![Dashboard](docs/screenshots/desktop-dashboard-dark.png) | ![Control](docs/screenshots/iphone-control-dark.png) |

> **What "the iPhone version" is, honestly.** iOS does not let any app click, type or drag in other apps, so a
> phone version of a *desktop automation engine* cannot exist. What the iPhone version does is the useful part:
> from the phone you can **start, pause, resume and STOP** macros on your computer, watch live progress, answer
> its confirmation questions, and create / edit macros with a touch-friendly editor. The engine always runs on
> the computer. Details: [docs/MOBILE.md](docs/MOBILE.md).

---

## Contents

1. [What it can do](#what-it-can-do)
2. [Install (Windows 10/11)](#install-windows-1011)
3. [Start it](#start-it)
4. [Your first macro](#your-first-macro-5-minutes)
5. [Paste code: macros as text](#paste-code-macros-as-text)
6. [Record and replay](#record-and-replay)
7. [The safe demo: the Test Pad](#the-safe-demo-the-test-pad)
8. [The iPhone companion](#the-iphone-companion)
9. [Speed modes: what can and cannot be made faster](#speed-modes-what-can-and-cannot-be-made-faster)
10. [Screen and window recognition (and its limits)](#screen-and-window-recognition-and-its-limits)
11. [Safety model](#safety-model)
12. [Command line](#command-line)
13. [Build a stand-alone .exe](#build-a-stand-alone-exe)
14. [Troubleshooting](#troubleshooting)
15. [Dependencies](#dependencies)
16. [Project layout](#project-layout)
17. [What has and has not been verified](#what-has-and-has-not-been-verified)

---

## What it can do

**Mouse** – move (instant, eased or curved path), left / right / middle click, double and triple click, press and
release separately, hold for a time, drag, scroll; desktop coordinates (negative values for monitors left of / above the primary are fine),
coordinates relative to one chosen monitor, or the current cursor position.

**Keyboard** – type text (with adjustable speed), single keys, shortcuts (`ctrl+shift+s`), press / release / hold a
key, and a *prompt-and-type* action that asks **you** for the text when the macro runs (so passwords never have
to be stored in a macro).

**Timing and waiting** – fixed waits, and "intelligent" waits that return the moment the condition is true:
wait for a window to appear / disappear, wait for an image to appear, wait for the screen (or a region) to stop
changing.

**Flow** – `If window …` / `If image …` / `Else` / `End if`, `Repeat N` / `End repeat`, stop-macro, notification,
confirm-before-continuing, comments. Whole-macro repeat: N times, until stopped, with a maximum duration and a
delay between repetitions.

**Screen** – click on an image found on screen (OpenCV template matching, with a threshold and a search region).

**Open** – **Open website** (any web address, in your normal browser) and **Open app or file** (pick *Notepad*,
*Calculator*, *Chrome* … from a list, or give a full path), each with an optional wait afterwards. *Run program
(advanced)* still starts a program with command-line options. All three are listed in the safety review.

**Easy macros and code** – five ready-made **Easy:** macros (open Google, open your morning websites, a Google
search, a Notepad note, Calculator 12 × 12), and a plain-text **code** format you can type, paste, copy and share:
`open website google.com`. See [Paste code](#paste-code-macros-as-text).

**Editor** – create, rename, duplicate, delete; add / edit / remove / reorder / duplicate actions (drag and drop
or ▲▼), undo, test a single step, validation with human-readable messages, import / export as JSON.

**Recorder** – records real mouse and keyboard input, pause / resume, trim the Stop click, "Hide typing" privacy
mode for passwords, review and delete steps before saving, replay as dry run or for real, save as a macro.

**Safety** – emergency STOP button (everywhere), global hotkey, mouse-to-corner fail-safe, pause / resume,
always-on-top "automation running" badge, a pre-run safety review, and a hard time limit.

| Screen | |
|---|---|
| Macro editor | ![Editor](docs/screenshots/desktop-editor-dark.png) |
| Recorder | ![Recorder](docs/screenshots/desktop-recorder-dark.png) |
| Saved macros | ![Library](docs/screenshots/desktop-library-dark.png) |
| Paste code (live preview) | ![Paste code](docs/screenshots/desktop-paste-code-dark.png) |
| Paste code (a typo is explained, nothing can be created yet) | ![Paste code problem](docs/screenshots/desktop-paste-code-problem-dark.png) |
| Settings (light theme) | ![Settings](docs/screenshots/desktop-settings-light.png) |

---

## Install (Windows 10/11)

You need **Python 3.10 or newer** (python.org installer, tick "Add python.exe to PATH").

```bat
cd desktop_automation
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

macOS and Linux are supported by the same code but are less tested – see [Troubleshooting](#troubleshooting)
(Linux needs the X11 session type and `python3-tk`; macOS needs Accessibility and Screen Recording permissions).

## Start it

Easiest: **double-click `start_macroforge.bat`**. The first time it creates a private Python environment and installs the
packages (a few minutes); after that it just opens MacroForge. (It needs Python 3.10+ with "Add python.exe to PATH".)

Or by hand, from the folder:

```bat
.venv\Scripts\python.exe main.py
```

Pick **Saved Macros → Demo: Test Pad walkthrough → Open on Dashboard → START AUTOMATION**.
A 3-second "get ready" countdown runs first; press the red **STOP** button, `Ctrl+Alt+S`, or throw the mouse into a
screen corner at any time to end it.

## Your first macro (5 minutes)

1. **Macro Editor → New macro**, name it *Notepad hello*.
2. **Add action → Open → Open app or file**, choose *notepad* from the list.
3. **Add action → Timing → Wait for window**, title `Notepad`.
4. **Add action → Keyboard → Type text**, `Hello from MacroForge`.
5. **Add action → Flow → Ask for confirmation** ("Save the file?"), then **Keyboard → Keyboard shortcut**
   `ctrl+s`, so you decide whether the save happens.
6. Click **Check** (validation) and **Save**. Use **Test step** on any row to try just that action.
7. **Open on Dashboard**, choose a speed mode, press **START AUTOMATION**. The safety review lists the "opens an
   app" step once; approve it.

Prefer typing? The same macro written as code (see [Paste code](#paste-code-macros-as-text)):

```macroforge
@name Notepad hello
open app notepad
wait for window Notepad
type Hello from MacroForge
ask Save the file?
press ctrl+s
```

Position fields have **Pick…** buttons: the whole desktop is dimmed, you click the target, and the coordinates are
filled in. Regions (for image search) are picked by dragging a rectangle.

## Paste code: macros as text

Every macro can be written as plain text, one step per line, in everyday words. You can paste code someone sent
you, or copy yours to send to someone else.

```macroforge
@name Notepad note
open app notepad
wait for window Notepad up to 15 seconds
type Hello! This note was typed by MacroForge.
press enter
```

* **Saved Macros → Paste code…** – paste or type code, or pick one of the **Examples**. The right-hand list shows
  what it will do and mistakes are explained line by line ("Did you mean *click*?"). **Create macro** makes a macro;
  **nothing runs** until you press START and approve the safety review.
* **Saved Macros → Copy code** – puts the selected macro on the clipboard as code.
* **Macro Editor → Code…** – the open macro as code; edit it and **Apply** (one Undo step).
* Command line: `python main.py code "<name>"` and `python main.py from-code file.txt`.

The first time you start this version, five **Easy: …** macros appear in the library (existing macros are left
alone, and they are not added again if you delete them). Full reference with every command and eight
ready-to-paste examples: **[docs/SCRIPTS.md](docs/SCRIPTS.md)**.

## Record and replay

1. **Recorder → Start recording.** The window minimises; do the task as usual.
2. Before typing something secret press **Hide typing** (or `Ctrl+Alt+H`): while it is on, *no key values at
   all* are recorded – the recorder inserts a "type it yourself when asked" step instead.
3. Press `Ctrl+Alt+S` (or restore the window and press **Stop**). Choose to keep exact timing or compress pauses,
   and whether to drop the last second of clicks (the click on Stop).
4. Review the list, delete steps you do not want, **Replay as dry run** (nothing is clicked) or **Replay for
   real**, then **Save as macro** or **Save and edit…**.

## The safe demo: the Test Pad

`python main.py --test-pad` opens a small practice window with a text box, buttons, a drag handle, a scroll area and
click counters. The built-in macro **"Demo: Test Pad walkthrough"** (also `python main.py demo`) opens it, types,
clicks, double-clicks, right-clicks, drags, scrolls and closes it. Nothing outside the pad is touched, so you can
see every feature work before pointing MacroForge at a real application.

## The iPhone companion

![Phone screens](docs/screenshots/iphone-running-dark.png)

1. Desktop app → **Settings → Phone app**: tick *Enable the phone app* and *Allow other devices on my Wi-Fi*.
   It is **off by default**, and when on it listens only on this computer unless you allow the network.
2. Scan the QR code with the iPhone camera (same Wi-Fi) → Safari opens the app and pairs using a secret token.
3. Safari **Share → Add to Home Screen** for a full-screen app icon.
4. Start / pause / resume / **STOP** macros, watch progress, answer prompts, create and edit macros.

The connection is plain HTTP on your local network, protected by the token. Use only on networks you trust (or
over a VPN); if your Wi-Fi is shared, leave the phone app off. More in [docs/MOBILE.md](docs/MOBILE.md).

## Speed modes: what can and cannot be made faster

| Mode | Behaviour | Use when |
|---|---|---|
| **Fast** | Cursor jumps, typing as fast as the OS takes it, no pauses | The target app reacts instantly and every target is already on screen |
| **Normal** | Short eased moves, small pauses | Most applications |
| **Precision** | Slow curved moves, the real cursor position is read back and corrected, longer settling | Fragile or laggy applications |

Per-action overrides (move duration, path, typing interval, delays) and global sliders (mouse speed, typing speed,
extra delay after every action) sit on top of the mode.

**What can be accelerated:** cursor travel time, typing interval, pauses that only exist for human eyes, polling
intervals of the waits.
**What cannot:** waiting for an application to *respond*. A window that takes 2 s to open takes 2 s whatever you
set. MacroForge cannot make other programs faster; a too-fast macro on a slow app simply misses clicks.
The right tool is the *wait for window / image / stable screen* actions – they poll quickly and continue the
instant the condition holds, so they are both faster and safer than fixed delays.

Operating-system input is serialised through one lock, so concurrent macros cannot interleave clicks; only one
macro runs at a time and starting a second is refused.

## Screen and window recognition (and its limits)

*Windows:* the window title (substring or regex), position and foreground state are read through the Windows API.
*Images:* OpenCV template matching on a screenshot (`TM_CCOEFF_NORMED` against a threshold you set, optionally
inside a region). Limits you should know:

- It matches **pixels**. A different theme, font smoothing, scale (DPI) or colour profile than the one the
  template was captured with can fail. Capture the template on the same machine and scale.
- It does not read text (no OCR) and does not understand what a button *means*.
- Animated, translucent or moving targets match unreliably; use *wait for screen to settle* first.
- Large search areas are slower; give a region.
- Windows that are covered or minimised are not in the screenshot.
- The "Test find" button in the editor tells you the score and position right now, so you can tune the threshold.

## Safety model

MacroForge is for automating **your own computer and software you are authorised to control**.

- It does **not** try to bypass logins, CAPTCHAs, security prompts, access controls or application protections,
  and has no feature for doing so. Do not use it for that.
- Nothing runs without you: START needs a click (or an explicit command-line command), there is a "get ready"
  countdown, a visible always-on-top badge while running, and a pre-run **safety review** listing risky steps
  (opening websites, apps or programs, hotkeys that can delete / close, very long runs, "until stopped").
- There are no uncontrolled infinite loops: "until stopped" runs always have the global time limit (default 8 h)
  and every loop iteration checks the STOP flag.
- Passwords are never stored: recorder privacy mode records no key values, and *prompt-and-type* asks at run
  time and keeps the answer only in memory.
- STOP is checked between every action and also inside long waits, moves and typing; after STOP the input layer
  refuses any further input.
- Websites must be plain `http(s)` addresses (no `javascript:`, `file:` …) and apps are started without a shell.
- Pasting code only *creates* a macro; it never runs one. Read code from other people before you create it.
- The phone cannot create, edit or remove steps that open websites, apps or programs, and remote-started runs
  always get a countdown.

## Command line

```text
python main.py                      open the window
python main.py list                 list macros
python main.py validate "<name>"    check a macro without running it
python main.py run "<name>" [--dry-run] [--speed fast|normal|precision] [--repeat N] [--countdown S] [--yes] [--verbose]
python main.py export "<name>" file.json
python main.py import file.json
python main.py code "<name>"               print a macro as text code
python main.py from-code file.txt [--name "My macro"]   make a macro from code (use - for standard input)
python main.py serve [--lan] [--port N]    only the phone server (prints a QR code)
python main.py demo [--dry-run] [--yes]    the Test Pad demo
```

Without `--yes` the safety review is answered on the console; without a terminal it is declined.
Data lives in `%APPDATA%\MacroForge` (Windows), `~/Library/Application Support/MacroForge` (macOS) or
`~/.local/share/macroforge` (Linux); set `MACROFORGE_HOME` to use another folder. Macros are readable JSON.

## Build a stand-alone .exe

```bat
pip install -r requirements-dev.txt
python build_exe.py              rem folder build  dist\MacroForge\MacroForge.exe   (recommended)
python build_exe.py --onefile    rem single file (slower start; some antivirus tools dislike it)
python build_exe.py --console    rem keep a console so command-line output is visible
```

Build on the operating system you want to run it on. The build bundles the phone web app and the icons.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Clicks have no effect in one program | That program runs **as administrator** and MacroForge does not. Windows blocks input from a lower-privilege process; start MacroForge the same way, only if you are sure. |
| Clicks land in the wrong place | Display scaling / several monitors. Re-pick the points with the **Pick…** button. If monitors use different scaling, prefer window-relative waits and image clicks. |
| Hotkey does nothing | Another program uses `Ctrl+Alt+S`; change it in **Settings → Global shortcuts**. On macOS grant *Accessibility* and *Input Monitoring*. The STOP buttons and mouse-corner fail-safe still work without global hotkeys. |
| "Global shortcuts are not active" | The keyboard hook could not start (no X display, Wayland, or missing permission). Everything else works. |
| Linux: "python3-tk" message | `sudo apt install python3-tk`; PyAutoGUI needs Tk on Linux. |
| Linux: nothing is clicked on Wayland | PyAutoGUI / pynput need X11. Log in with an "Xorg" session. |
| macOS: black screenshots / no clicks | System Settings → Privacy & Security → grant *Accessibility* and *Screen Recording* to your terminal / the app. |
| Image not found | Lower the threshold slightly, pick a smaller distinctive region, capture the template at the same scale, use *wait for screen to settle* first. Use **Test find**. |
| Phone cannot connect | Same Wi-Fi? "Allow other devices on my Wi-Fi" ticked? Windows Firewall prompt allowed (private networks)? Port (default 8765) not blocked? Guest / "client isolation" Wi-Fi blocks phones from the computer. |
| Phone says "unauthorized" | Token was regenerated – scan the QR again. After 5 wrong tries the phone is locked out for a while. |
| Macro stops with "refused – STOP pressed" | By design: after STOP the input layer refuses input. Start a new run. |
| Window does not minimise / badge missing | Disable in **Settings → Safety**. |

Logs are in the data folder (`macroforge.log`), also shown under **Recent activity** on the dashboard.

## Dependencies

| Package | Why |
|---|---|
| PySide6 | The desktop interface (Qt) |
| pyautogui | Sending real mouse and keyboard input, screenshots |
| pynput | Global hotkeys and the recorder's input listeners |
| opencv-python-headless + numpy | Image recognition (template matching) and "screen settled" detection |
| Pillow | Screen capture and image files |
| segno | The pairing QR code for the phone app |
| pytest, pyinstaller (dev) | Tests and building the executable |

The phone server uses only the Python standard library (`http.server`).

## Project layout

```text
main.py                 entry point (GUI, CLI, --test-pad)
build_exe.py            PyInstaller driver
macroforge/
  core/                 actions registry, validation, engine, speed profiles, input backends,
                        execution manager, emergency stop/pause, prompts, safety review,
                        launcher (open websites/apps), script (the text "code" format)
  recognition/          window detection, OpenCV screen detection
  recorder/             input recorder, converter to actions, playback
  editor/               ActionManager (add/move/duplicate/undo, block-aware)
  storage/              macro library, JSON import/export, .bak backup on save, 30-day trash
  remote/               phone server + the installable web app (static/)
  interface/            PySide6 pages, theme, picker overlay, dialogs
  demo/                 Test Pad window and the demo macros
  utils/                config, paths, monitors, logging
tests/                  unit, GUI (offscreen) and end-to-end (virtual display) tests
docs/                   SCRIPTS.md, ARCHITECTURE.md, TESTING.md, MOBILE.md, screenshots
```

Code format: [docs/SCRIPTS.md](docs/SCRIPTS.md) · Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) ·
Test plan: [docs/TESTING.md](docs/TESTING.md).

## What has and has not been verified

Development and testing were done on **Linux** (headless container, virtual X display). Honest status:

| Area | Status |
|---|---|
| Engine, validation, editor logic, storage, recorder converter, safety, remote API | Covered by automated tests (see TESTING.md) |
| Real mouse / keyboard input, window detection, OpenCV matching, recorder and global hotkey | Tested against a real X server (Xvfb) with the Test Pad |
| Text "code" format (parse, export, round trip, hostile input), Open website / Open app actions, the Paste code dialog | Automated tests. Opening is tested with a recording stand-in and, on Linux, by really starting a program; **`os.startfile` on Windows and `open -a` on macOS have not been run on those systems** |
| Desktop GUI | Automated offscreen tests; every page rendered and screenshotted |
| Phone app | Run in Chromium at 430×932 (iPhone 14 Pro Max viewport, DPR 2) in light/dark with no console errors; **not tested on a physical iPhone or real Safari** |
| PyInstaller build | Built and smoke-tested on Linux (CLI, phone server with bundled files, GUI start, demo with real input); **Windows build not tested** |
| **Windows 10/11 specifics** (window enumeration through ctypes, multi-monitor/DPI, UAC) | Written for Windows but **not run on Windows** – use the manual checklist in TESTING.md |
| macOS, Wayland | Not tested |
| Mixed-DPI multi-monitor click-picker mapping | Not tested on hardware |
