# Testing plan

431 automated tests plus a manual checklist for what automation on a Linux container cannot cover.

## Running the tests

```bat
pip install -r requirements-dev.txt
python -m pytest                 rem everything that can run on this machine
python -m pytest -m "not display"   rem skip tests that need a real (or virtual) screen
```

On Linux the end-to-end tests need an X server: `xvfb-run -a python -m pytest`. They skip themselves, with a reason,
when no display is available. GUI tests use Qt's `offscreen` platform and need no display. Set `MACROFORGE_HOME` to a
temporary folder if you do not want tests to touch your real data folder (the fixtures already do this).

## Layers

| Layer | File | Tests | What it proves | Hardware needed |
|---|---|---:|---|---|
| Actions + validation | `test_actions_validation.py` | 35 | every action spec round-trips through JSON; bad parameters, unknown types and hand-edited garbage are rejected with readable messages; `if/else/end` and `repeat` blocks must balance and nest within a depth limit; an infinite repeat needs a limit or explicit opt-in; missing image assets are detected; loader size limits | none |
| Engine | `test_engine.py` | 44 | each action produces the right backend events (click, drag, hold, scroll chunking, percent / monitor coordinates, out-of-screen targets); path planning ends exactly on target; Normal moves smoothly, Precision detects a cursor that does not arrive; waits return as soon as the condition holds and obey their timeout policy; `if` / `else` / nested `repeat`; whole-macro repeat, duration limit, delay between repeats, hard cap, infinite-without-limit refused; **STOP releases held keys and buttons, no input after STOP, STOP while paused, STOP cancels a pending question**; pause halts input and resume continues; only one macro at a time; edits after start do not change a running macro; confirmations (declined when no UI can answer); `prompt_type` types secret text but never logs it; pre-flight approval and trust; ≥ 3 s countdown for remote runs; dry run touches nothing; validation blocks start | none (FakeBackend) |
| Editor logic | `test_action_manager.py` | 10 | add / delete / duplicate / move keep block structure valid (blocks move as units) | none |
| Recorder | `test_recorder_converter.py` | 13 | raw events → actions (clicks, double click, drag, typing, shortcuts), pause compression, Stop-click trim, **privacy mode records no key values** | none |
| Storage | `test_storage.py` | 16 | save / load / list / rename / duplicate / delete; saving twice keeps a `.bak`; ids cannot escape the library folder; a damaged file does not hide other macros; export → import round-trip with images; unreferenced images are pruned; hostile or oversized imports are rejected without side effects; imported macros are never pre-trusted | none |
| Recognition, safety, config | `test_recognition_safety_config.py` | 35 | template matching finds the button at the exact position and reports *not found* when it changed or is gone; search region offsets; multi-scale; flat template and missing template are handled; screen-signature change detection; `click_image` and `wait_stable` / `wait_image` through the engine; window-title matching and states; risky-pattern detection in the safety review; config sanitising, save / reload, broken file falls back to defaults; hotkey rules and conversion | none |
| Phone server | `test_remote.py` | 27 | static files are public but the API needs the token; 5 wrong tokens lock an address out; path traversal and unknown paths; malformed request bodies; binds to localhost unless LAN is enabled; the spec hides *Run program*, *Open website* and *Open app* (and the presets that use them); the phone cannot create, edit, duplicate or remove those actions; create / edit / reorder / delete over the API; a running macro cannot be edited; dry run, run, stop, pause, resume from the phone; ≥ 3 s countdown; run errors reported; confirmations answered from the phone but secret-text prompts refused; risky macros need approval on the desktop, including one that opens a website; settings clamped and saved | none (loopback sockets) |
| Open websites and apps | `test_launcher.py` | 47 | web addresses: `google.com` → `https://google.com`; `javascript:`, `file:`, `mailto:`, `ftp:`, spaces, bad ports and over-long addresses refused; app names and paths: empty, control characters, `\| < > * ? "` and `://` refused; friendly names and aliases resolve (case and `.exe` ignored), suggestions cover every known app once; per-OS launching with `os.startfile` / `open -a` / `xdg-open` replaced by recorders (argument lists, never a shell); on Linux a real program is started by path and by name; unknown names give a readable error | none |
| Open actions in the engine | `test_open_actions.py` | 12 | `open_url` / `open_app` reach the launcher with safe values; the wait afterwards is honoured and **STOP interrupts it**; dry run opens nothing; a launch failure stops the macro and names the reason; bad addresses are caught before running; limits; the safety review lists every opening step (and ignores disabled ones); a declined safety review opens nothing | none (FakeLauncher) |
| Text "code" format | `test_script.py` | 146 | every built-in example, every cheat-sheet snippet and every code block in the README and `docs/SCRIPTS.md` is accepted; 60 sample lines each become the right step; durations and positions; blocks and their errors; `@` settings; typos get a line number and a "did you mean"; dangerous web addresses refused; password warning; pasting from chats (curly quotes, fences, BOM / zero-width characters, CRLF); size limits; **hostile input is rejected in under a second**; macro → code → macro is lossless for every step type, for blocks, for the demo and example macros and for 300 seeded random awkward values | none |
| Command line | `test_cli.py` | 8 | first start creates demos and Easy starters; `code` prints text that reads back; `from-code` from a file or standard input, never overwrites a name, explains mistakes with the line and creates nothing; a missing file is explained; a macro made from code dry-runs | none |
| Backend import hardening | `test_backend_import.py` | 2 | importing PyAutoGUI without Tk (`SystemExit` on Linux) becomes a clear `BackendUnavailable` | none |
| Desktop GUI | `test_gui.py` | 30 | every page opens; every action type has a working form and editing a field updates the macro; dashboard dry run and a run with fake input, STOP button, invalid macro refused with a message; editor add / move / delete / undo / save; leaving a dirty editor asks first; library duplicate / rename / delete; confirmation dialog defaults to Decline and answers the engine; closing the window during a run asks and stops it; settings save, theme switch and hotkey validation; phone-server toggle and QR; Qt key names map to MacroForge names; **Paste code** dialog (live check, line-numbered problems, examples, cannot finish with errors, debounce), creating macros from pasted code in the library (unique names, default or coded speed, *Create and open in editor*, Cancel), **Copy code** to the clipboard, the editor's **Code…** button (apply, undo, no-op), the app-name suggestion field, the Easy starter macros seeded exactly once | none (offscreen Qt) |
| **End-to-end, real input** | `test_e2e_display.py` | 6 | the real PyAutoGUI drives the real **Test Pad**: ≥ 3 clicks, double and right click, drag moves the handle, scroll, typed text, window closes; STOP within 1.5 s; X11 window detection; OpenCV finds a template in a real screenshot (and does not find a missing one); the recorder captures real input and omits typed text under privacy; a real global `Ctrl+Alt+S` stops a run | X display (Xvfb is enough) |

### Recorded results (latest run in the development container, Linux, Python 3.12 and 3.13)

```text
Python 3.13, no GUI libs     : 395 passed   (everything except test_gui and test_e2e_display)
Python 3.12, offscreen Qt    :  32 passed   (test_gui + test_backend_import)
Python 3.12, under Xvfb      :   6 passed   (test_e2e_display)
Python 3.12, all files, Xvfb : 431 passed
```

Also checked by hand in the container (not automated): the CLI (`--help`, `list`, `validate`, `run`/`demo --yes`,
`serve`), the PyInstaller build on Linux (CLI, phone server serving the bundled web app, GUI starting under Xvfb,
the demo macro driving the Test Pad with real input), and the phone app in Chromium at 430 × 932 (light and dark)
without console / CSP errors.

## What the tests deliberately do not claim

* They do not prove behaviour on **Windows** (window enumeration through `ctypes`, `SendInput`, per-monitor DPI, UAC),
  **macOS** or **Wayland**.
* They do not prove the picker maps clicks correctly on **mixed-DPI multi-monitor** setups.
* They do not test a **physical iPhone / Safari**.
* End-to-end input was tested against the project's own Test Pad, not third-party applications.

## Manual checklist for real hardware (Windows 10/11)

Tick each; note anything that fails and open an issue with the log (`macroforge.log`).

**Install and start**
- [ ] `pip install -r requirements.txt` succeeds on Python 3.10+, `python main.py` shows the window in dark mode.
- [ ] Theme switch (Settings) works; restart keeps it.

**Demo and core actions (Test Pad)**
- [ ] *Saved Macros → Demo: Test Pad walkthrough → Open on Dashboard → START*: 3-second countdown, pad appears at the
      top-left, counters change, "Done!" typed, pad closes, state *Finished*.
- [ ] Same in **Fast**, **Normal**, **Precision**; Fast is visibly quicker; Precision lands every click on its target.
- [ ] Dry run clicks nothing.

**Emergency controls (run the demo with Repeat = 20 so you have time)**
- [ ] Red STOP on the dashboard ends the run within about a second; no button stays pressed.
- [ ] Sidebar STOP, tray menu STOP, `Ctrl+Alt+S` from another application's window.
- [ ] `Ctrl+Alt+P` pauses and resumes; the badge shows *Paused*.
- [ ] Mouse slammed into a corner stops the run (and the toggle in Settings disables it).
- [ ] "Always-on-top badge" is visible over other windows and clicks pass through it.

**Multiple monitors and scaling** (the part this project could not test)
- [ ] With a second monitor to the **left** (negative X) and **above** (negative Y): *Pick…* returns correct
      coordinates; a click action lands where picked.
- [ ] Display scaling 100 %, 125 %, 150 % and a **mixed-scale** pair: picked points still land correctly; image search
      still works when the template was captured at the same scale.
- [ ] Settings → Displays lists every monitor with correct size and position, and the live cursor readout matches.

**Windows-specific**
- [ ] *Wait for window* / *If window* see Notepad's title; regex matching works.
- [ ] A program started *as administrator* does not react to clicks (expected – see README) and the app does not crash.
- [ ] *Open app or file* with `notepad`, `calculator`, `chrome` and a full path to a document works, waits the set time,
      and is listed in the safety review. *Open website* with `google.com` opens the default browser; an unknown app name
      stops the macro with a message that names it. (`os.startfile` is **not yet verified on Windows**.)
- [ ] **Saved Macros → Paste code…**: pick each entry of *Examples*, press *Create macro*, run it from the Dashboard on
      the safe settings. *Copy code* on a macro and paste it back creates an identical copy. *Run program (advanced)* with
      `notepad` still works.
- [ ] Windows Firewall prompt appears when enabling the phone app on the LAN, and the phone connects after allowing.

**Recorder**
- [ ] Record clicking in Notepad and typing a sentence; replay as dry run, then for real.
- [ ] With **Hide typing** on, type a fake password: it is not in the review list or in the saved JSON; the macro contains
      an *Ask me to type* step; replaying asks for it on the desktop.
- [ ] The Stop click is trimmed; Pause / resume works; Ctrl+Alt+H toggles privacy.

**Image recognition**
- [ ] Pick a region, *Test find* reports a score and position; moving the target changes the position.
- [ ] A different theme or scale lowers the score (the documented limitation).

**Phone (real iPhone 14 Pro Max)**
- [ ] QR scan → Safari opens the app and pairs; Add to Home Screen; re-pair with a pasted link if asked.
- [ ] Dynamic Island and home indicator do not cover the title bar or the STOP bar.
- [ ] Start, pause, resume, **STOP** from the phone; a countdown runs on the computer first.
- [ ] A macro with *Ask for confirmation* opens a sheet on the phone; Decline stops the macro.
- [ ] Wrong token 5 times locks the phone out for a minute; *Regenerate token* signs the phone out.
- [ ] Editing a macro on the phone appears on the desktop (reopen the macro); *Open website*, *Open app* and *Run program* cannot be added from the phone.

**Packaging**
- [ ] `python build_exe.py` produces `dist\MacroForge\MacroForge.exe`; it starts without Python installed, the demo
      runs, the phone app loads (bundled web files), the hotkey works.

## Adding tests

Pure logic goes in the first layers (no hardware). Anything that would click for real belongs in
`test_e2e_display.py` and must only touch the Test Pad. Tests must never leave a modal dialog open (patch
`QMessageBox` or clear `editor.dirty`), or the run will hang.
