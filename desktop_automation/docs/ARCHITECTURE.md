# MacroForge – architecture

## Goals that shaped the design

1. **One engine, several front-ends.** The PySide6 window, the command line and the phone app are thin shells over
   the same `ExecutionManager`. None of them contains automation logic.
2. **Data-driven actions.** Every action type is described once, in `core/actions.py` (`ACTION_SPECS`, 32 types).
   That single registry produces validation, the engine's dispatch table, the desktop form (`ActionForm`) and
   the phone editor (served as `/api/spec`). Adding an action means adding one spec and one engine handler.
3. **STOP always wins.** Every blocking call in the engine is interruptible and the input layer itself refuses
   input after STOP.
4. **Testable without hardware.** All real input goes through an `InputBackend`; tests use `FakeBackend`, which
   records events (`("move", x, y)`, `("down", "left")`, …), and a separate suite runs the real backend on a
   virtual X display.
5. **Safe by construction.** Off-by-default network service, a safety review before risky runs, no stored
   secrets, hard run-time cap.

## Layers

```text
 PySide6 window            CLI (cli.py)              Phone web app  ──HTTP──►  remote/server.py
 interface/*               main.py                    remote/static/*
        │                         │                                                 │
        └───────────────┬─────────┴─────────────────────────────────────────────────┘
                        ▼
                  services.py  (builds and wires everything: config, macro library, backend,
                        │       monitors, window/screen detectors, prompts, manager, emergency)
                        ▼
              core/execution_manager.py ── one run at a time, state machine, event log, preflight
                        │
                        ▼
              core/automation_engine.py ── interprets a macro (program counter + block table)
                 │          │            │
       mouse_controller  keyboard_controller  recognition/{window,screen}_detection
                 └──────────┴──────┐
                             core/input_backend.py
                     GatedBackend ─► PyAutoGUIBackend | FakeBackend
```

### `core/`

| Module | Responsibility |
|---|---|
| `actions.py` | `ActionSpec` / `FieldSpec` registry, defaults, human summaries (`describe`), `new_action` |
| `macro.py` | `Macro`, `Action`, `MacroSettings`, `RepeatSettings`; JSON (de)serialisation and schema versioning |
| `validation.py` | Per-field checks, block structure (`compute_blocks`), whole-macro limits; returns readable problems |
| `automation_engine.py` | Interpreter. Flat action list + program counter; `if_*`/`else`/`end_if` and `repeat`/`end_repeat` resolved through a jump table; whole-macro repeat / duration / delay |
| `mouse_controller.py`, `keyboard_controller.py` | Movement paths (direct / ease / curve), drag, hold, typing speed, shortcuts, optional read-back verification |
| `speed.py` | `fast` / `normal` / `precision` profiles + user sliders (`effective_profile`) |
| `control.py` | `RunControl`: stop and pause flags, deadlines, interruptible sleep |
| `input_backend.py` | `InputBackend` interface, `PyAutoGUIBackend`, `FakeBackend`, `GatedBackend` (global input lock + refuses input after STOP) |
| `execution_manager.py` | The only thing that starts runs: non-blocking lock (no duplicate runs), states `idle → preflight → countdown → running ⇄ paused → stopping → finished / stopped / failed`, event log, `status()`, `events_since()` |
| `emergency_controller.py` | Global hotkeys (pynput), mouse-corner fail-safe, handler lists for the recorder |
| `safety.py` | `scan_risks(macro)`: websites and apps that will be opened, programs, dangerous shortcuts, dangerous typed text, mass-delete, huge or unbounded repeats |
| `launcher.py` | `Launcher` protocol with `SystemLauncher` (Windows `os.startfile`, macOS `open -a`, Linux `xdg-open` / the program itself, always argument lists, never a shell) and `FakeLauncher` for tests. Also the friendly app-name table, `normalize_url` (http/https only) and `app_problems`. The engine's `open_url` / `open_app` steps go through the launcher injected into `ExecutionManager` |
| `script.py` | The text "MacroForge code" format: `parse_script` (text → macro, with line-numbered problems) and `macro_to_script` (macro → text, each friendly line verified to read back identically, else the general `action <type> k=v` form). Pure Python, no Qt; treats its input as untrusted (size and line limits, no catastrophic patterns). Reference: [SCRIPTS.md](SCRIPTS.md) |
| `prompts.py` | `PromptBroker`: confirmations and text questions routed to whichever UI can answer; **declined** when nobody can |
| `keys.py`, `errors.py` | Key-name normalisation, exception types |

### Execution flow

1. A front-end calls `manager.start(macro, RunOptions)`.
2. The manager takes its non-blocking run lock (a second start is refused, not queued), validates the macro and
   runs the **preflight**: if `scan_risks` finds anything and the user has not pre-approved, a confirmation is
   asked through the `PromptBroker`. No UI to answer → the run does not start.
3. Countdown ("get ready", ≥ 3 s when started from the phone), then a worker thread runs the engine with a
   fresh `RunControl`.
4. For each action the engine checks STOP / pause / deadline, executes it through the controllers, then applies
   the per-action or profile delay. Waits poll through `RunControl.sleep`, so STOP interrupts them within one
   polling interval.
5. The manager records events (shown on the dashboard, the CLI, and `/api/status`), releases the lock in a
   `finally`, and reports the final state.

### Stopping

* `RunControl.stop()` sets the flag; all sleeps wake up.
* `GatedBackend` checks the flag **before every physical input**, so even a controller stuck mid-way cannot
  click after STOP; buttons held down are released.
* Triggers: STOP buttons (window, sidebar, tray, phone), global hotkey, mouse in a screen corner (PyAutoGUI's
  fail-safe, surfaced as `FailSafeTriggered`), closing the app, CLI Ctrl+C, run-time cap.

### Recognition (`recognition/`)

* `window_detection.py` – titles / foreground window. Windows: `ctypes` (user32), the reference platform. Linux: X11 through
  `python-xlib` (installed with pynput). macOS: AppleScript through `osascript`. Substring or regex matching.
* `screen_detection.py` – grabs the desktop (Pillow `ImageGrab`), `cv2.matchTemplate` (`TM_CCOEFF_NORMED`, greyscale by
  default, threshold, optional region, optional multi-scale – off by default), and "screen stable" by comparing
  small greyscale thumbnails.

### Recorder (`recorder/`)

`input_recorder.py` listens with pynput (mouse buttons, scroll, keys). In **privacy mode** key presses are only
counted, never stored, and the recorder's own control shortcuts are tagged so they are not recorded. `converter.py` turns raw events into actions (merges clicks / drags /
typing, optional pause compression, trims the Stop click) and emits `prompt_type` instead of typed text while
privacy was on. `playback.py` replays through the normal engine, so replays obey every safety rule.

### Editor logic (`editor/action_manager.py`)

Pure Python functions (no Qt): `add_action`, `delete_action`, `duplicate_action`, `move_action`, `move_to`,
`update_action` with **block awareness** (an `If` or `Repeat` moves with its whole block; simple actions swap with
the neighbour; block structure is re-checked after every edit). The Qt page (`interface/editor_page.py`)
translates gestures into these calls and keeps the undo stack (snapshots of the macro), which is why the editing
rules can be unit-tested without a display.

### Storage (`storage/macro_manager.py`)

One folder per macro: `macro.json` (readable JSON, written atomically through a temp file, previous version kept as `macro.json.bak`) plus
an `assets/` folder for template images. Deleting moves the folder to `trash/` (purged after 30 days). Import
validates untrusted JSON (size limits: 25 MB file, 5 MB / 4000 px per image, 50 images; image names must match a strict
pattern so paths cannot escape the macro folder; macros get new ids).

### Remote (`remote/`)

Standard-library `ThreadingHTTPServer`; see [MOBILE.md](MOBILE.md) for the protocol and threat model.

### Interface (`interface/`)

Fusion style + QSS theme (`theme.py`, dark default, light option). Pages derive from `Page` (`on_show`,
`can_leave` so unsaved edits are never lost silently). The dashboard polls the manager every 120 ms – the UI
never blocks the engine and the engine never touches widgets. The always-on-top, click-through
`RunningBadge` shows the run state; `PromptPresenter` shows non-modal always-on-top confirmation dialogs whose
default button is **Decline**. `screen_picker.py` screenshots the virtual desktop, lets you click a point or drag a
region, and maps back to physical pixels. `script_dialog.py` is the *Paste code* / *Code…* dialog: a debounced live
preview built from `parse_script` and the same `describe` summaries the editor uses; it only ever returns a macro, it
never runs one.

## Threading and locking

| Resource | Protection |
|---|---|
| "Only one run" | Non-blocking lock in `ExecutionManager`, released in `finally` |
| Mouse / keyboard | `INPUT_LOCK` inside `GatedBackend`: macros, test-step and replay cannot interleave input |
| Run state / events | Manager-internal lock; readers get copies |
| Prompts | `PromptBroker` lock; each prompt has an id and a one-shot answer |
| Config / macro files | Atomic write (temp file + replace) |
| Qt | Only the GUI thread touches widgets; worker → GUI via signals / polling |

## Dependencies and why

See the table in the [README](../README.md#dependencies). The core engine only needs `pyautogui`; OpenCV, Pillow
and numpy are needed for image features; PySide6 only for the window; `segno` only for the QR code. Optional parts
degrade with a clear message instead of crashing (for example no Tk on Linux, no X display for hotkeys).

## Platform notes

* **Windows 10/11** – primary target: `ctypes` window enumeration, PyAutoGUI via Win32 `SendInput`. Per-monitor DPI
  and UAC behaviour are described in the README troubleshooting; this path has **not been run** by the author.
* **macOS** – same code paths through PyAutoGUI/pynput; needs Accessibility + Screen Recording permissions.
* **Linux** – X11 only (tested under Xvfb); Wayland blocks synthetic input by design.

## Extending

* **New action:** add an `ActionSpec` (fields, summary), implement `_do_<name>` in the engine, add tests to
  `test_actions_validation.py` and `test_engine.py`. The desktop form, the phone editor and validation pick it up.
  Give the action a line in `core/script.py` only if it deserves friendly wording – every action already works in
  code through the general `action <type> key=value` form, and the round-trip tests cover it automatically.
* **New front-end:** build `Services`, call `manager.start`, poll `manager.status()`.
* **New input backend** (for example a different OS API): subclass `InputBackend`; wrap it in `GatedBackend`.
