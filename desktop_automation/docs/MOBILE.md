# MacroForge for iPhone 14 Pro Max (companion app)

![Control screen](screenshots/iphone-control-dark.png)

## What it is – and what it cannot be

iOS does not allow any app to move the pointer, click, or type **in other apps**. A phone version of the automation
engine therefore cannot exist, on any iPhone. So the iPhone version is a **remote control** for the desktop
program, served by it:

| On the phone | Where the work happens |
|---|---|
| Start / **STOP** / pause / resume a macro, choose speed, repeat count, dry run | the computer |
| Live progress: state, step, elapsed time, recent activity | the computer, polled every ~1 s |
| Answer the confirmation questions a macro asks | the computer waits for your tap |
| Create, edit, reorder, duplicate, delete, rename actions and macros | the phone edits the macro stored on the computer |

It is a web app (HTML/CSS/JS, no framework, no build step, no external requests) installed to the Home Screen, so there is
nothing to install from the App Store and no developer account is needed.

## Designed for the iPhone 14 Pro Max

* Layout for **430 × 932 pt** (portrait, 3× display), `viewport-fit=cover`.
* Safe areas: the **Dynamic Island** at the top and the **home indicator** at the bottom are respected through
  `env(safe-area-inset-*)`; the status bar is `black-translucent` in the installed app.
* One-thumb layout: tab bar and the red **STOP** bar at the bottom, large targets (≥ 44 pt), 16 px inputs (so Safari does not
  zoom on focus), bottom sheets instead of modal dialogs, no hover-only controls.
* Dark and light follow the phone's appearance setting.
* If the computer cannot be reached the app says so ("Cannot reach your computer") instead of failing silently.

| | | |
|---|---|---|
| ![](screenshots/iphone-pairing-light.png) | ![](screenshots/iphone-running-dark.png) | ![](screenshots/iphone-macros-dark.png) |
| Pairing | Running (STOP always visible) | Macros |
| ![](screenshots/iphone-editor-dark.png) | ![](screenshots/iphone-action-sheet-dark.png) | ![](screenshots/iphone-control-light.png) |
| Editor | Add-action sheet | Control, light mode |

## Setup

1. Computer and iPhone on the **same Wi-Fi** (not a guest network with client isolation).
2. Desktop app → **Settings → Phone app**: tick **Enable the phone app** and **Allow other devices on my Wi-Fi**.
   Allow the Windows Firewall prompt for *private* networks if it appears. (Command line: `python main.py serve --lan`.)
3. Scan the QR code with the iPhone **Camera**; tap the banner; Safari opens the app and pairs.
4. Optional: Safari **Share → Add to Home Screen** → full-screen app.
   *iOS keeps a Home-Screen app's storage separate from Safari's.* If the icon asks you to pair again, use
   **Settings → Phone app → Copy pairing link** on the computer, send the link to the phone (for example with
   AirDrop / Messages to yourself), and paste it into the "Pair with your computer" box – the app accepts the whole
   link or just the token.
5. Pairing can be revoked at any time with **Regenerate token**; all phones are then signed out.

## Using it

* **Control** – pick a macro, speed and repeat count, **START ▶**. The computer shows its own "automation running"
  badge and a **≥ 3 second countdown** before anything is clicked. **STOP** is always on screen while a run is active and works
  while paused. Dry run simulates without clicking or typing.
* **Macros** – list, search, create, open in the editor, rename, change the repeat mode, duplicate, delete (to the computer's trash,
  kept 30 days), **Dry run** from the detail page.
* **Editor** – tap an action to edit it (forms are generated from the same registry as the desktop), move / duplicate / delete
  from the action sheet, **+** for the add-action sheet (grouped like the desktop, with presets). Screen-position fields accept numbers; picking points by
  clicking still needs the computer. Problems are shown live (a "Fix before running" box on the macro page and a warning under the broken action), with the same
  validation messages as the desktop; Run is disabled until they are fixed.
* **Activity** – the run log. A macro that asks for confirmation opens a **"Confirmation needed"** sheet over whatever screen you are on.
* **Settings** – shows (read-only) the active hotkeys, speed defaults and whether the fail-safe is on.

Prompts that ask for *text* (the "Ask me to type" action – used for passwords) are **never** shown on the phone; they
are answered at the keyboard of the computer. A confirmation with no UI able to answer is **declined**.

## Protocol (for the curious)

All calls are JSON over HTTP and need the header `X-MacroForge-Token`.

| Method + path | Purpose |
|---|---|
| `GET /api/ping` | token check |
| `GET /api/spec` | action registry (fields, categories, presets, speed profiles) |
| `GET /api/status` | run state, progress, events since `?since=`, pending prompts, settings |
| `GET /api/macros`, `POST /api/macros` | list / create |
| `GET /api/macros/{id}`, `DELETE /api/macros/{id}` | read / delete (to the trash; refused while that macro runs) |
| `POST /api/macros/{id}/duplicate`, `/meta`, `/ops` | duplicate, rename+settings, structured edits (`add`, `move`, `delete`, `duplicate`, `update`) |
| `POST /api/run`, `/api/stop`, `/api/pause`, `/api/resume` | control |
| `POST /api/prompts/{id}` | answer a confirmation |
| `GET /`, `/app.js`, `/app.css`, `/manifest.webmanifest`, icons | the app itself (fixed list) |

## Security model and its limits

* **Off by default.** Nothing listens until you enable it. Even when enabled it listens on `127.0.0.1` only, until
  *Allow other devices on my Wi-Fi* is ticked.
* **Token:** 192-bit random secret, compared in constant time, sent in a custom header (so other websites cannot
  drive the API: no cookies, no CORS). QR code carries it in the URL *fragment*, which browsers never put on the
  network. After **5 wrong tokens an address is locked out for 60 s.**
* **The phone cannot create, modify or remove any step that opens something** – *Open website*, *Open app or file*
  and *Run program (advanced)* – and the phone's action list and presets do not offer them. So even a stolen token
  cannot add a step that opens a site or starts a program; macros that already contain such steps still require the
  **safety review approval on the computer**. (Pasting *MacroForge code*, see [SCRIPTS.md](SCRIPTS.md), is a
  computer-only feature for the same reason.)
* Strict **Content-Security-Policy** (no inline scripts, no third-party requests), a fixed whitelist of static files,
  request bodies capped at 1 MB, API paths matched against strict patterns.
* **Plain HTTP, no encryption.** Anyone on the same network who can sniff traffic could read the token and your macros.
  Use it on a home network you trust or over a VPN (for example Tailscale); never port-forward it to the internet. If you
  need more, leave the phone app off.
* A phone with the token can start any *already-saved* macro that passes the safety review, so protect the phone as you
  would any remote-control app.

## Honest status

* The app was run in **Chromium emulating an iPhone 14 Pro Max** (430 × 932, DPR 2, safe-area insets simulated), in
  light and dark mode, through every screen and flow, without console or CSP errors, against the real server with a fake
  mouse/keyboard; the server API is covered by `tests/test_remote.py`.
* It has **not been tested on a physical iPhone or in real Safari**. Things that can differ on a device: the exact
  safe-area values, Home-Screen storage separation (above), Safari's handling of QR deep links, and local-network
  local-network permission prompts.
* No push notifications (needs HTTPS + a server); the app polls while it is open.
