# MacroForge code: macros you can paste

A macro can be written, copied and shared as **plain text**, one step per line, in everyday words. You never have
to click through the editor if you would rather type (or paste something a friend sent you).

```macroforge
@name Open Google
open website google.com
```

That is a complete macro. Every `macroforge` block in this page is checked by the automated tests, so what you see
here is code the program really accepts.

> **Nothing runs when you paste.** Pasting only *creates* a macro. You still press **START**, wait for the
> countdown and approve the safety review (which lists every website and app the macro will open). Only paste code
> from people you trust, and read it first – it is short on purpose.

---

## Where to use it

| Where | What it does |
|---|---|
| **Saved Macros → Paste code…** | Opens a box. Paste or type code, pick an **Examples** entry to start from, watch the **What this will do** list on the right, then **Create macro** (or **Create and open in editor**). |
| **Saved Macros → Copy code** | Puts the selected macro on the clipboard as code. Paste it into a message, a note or another computer's *Paste code…*. |
| **Macro Editor → Code…** | Shows the open macro as code. Change it (or paste new code over it) and press **Apply to this macro**. It is one **Undo** step and it is not saved until you press Save. |
| Command line | `python main.py code "<name>"` prints a macro as code. `python main.py from-code file.txt` makes a macro from a text file (or `-` for standard input). |

![The Paste code box](screenshots/desktop-paste-code-dark.png)

The box checks your code as you type. Mistakes are listed with the line number and, when it can, a suggestion
("Line 3: I don't understand "clik 5 5". Did you mean "click"?"). **Create macro** stays grey until there are no
problems. The **?  What can I write?** button lists everything below.

![A mistake is explained and nothing can be created yet](screenshots/desktop-paste-code-problem-dark.png)

---

## The basics

* One step per line. Words are **not** case-sensitive: `Open Website Google.com` works.
* Blank lines are ignored. Lines starting with `#` or `//` are notes (they show up as comment steps).
* Indentation is optional and ignored – use it to make loops easier to read.
* Text after `type`, `say`, … is taken as it is. Put it in quotes if you want `\n` for a new line (see
  [Quotes and special characters](#quotes-and-special-characters)).
* Code pasted from a chat, web page or Markdown block is fine: curly quotes, `` ``` `` fences, hidden spaces and
  Windows line endings are all understood.

---

## Open websites and apps

```macroforge
open website google.com
open website https://www.youtube.com/watch?v=abc123
open website mail.google.com then wait 5 seconds
open app notepad
open app calculator
open app C:\Users\you\Documents\notes.txt
open app "C:\Program Files\Some Program\program.exe"
```

**Websites.** `google.com` is understood as `https://google.com`. Only normal `http` and `https` addresses are
accepted. Addresses that could do something else – `javascript:`, `file:`, `mailto:`, `ftp:`, addresses with
spaces – are refused with an explanation. The page opens in your usual browser.

**Apps and files.** Use a friendly name, or a full path to a program or to any document (a document opens in the
program Windows normally uses for it).

| Say | Opens |
|---|---|
| `notepad` | Notepad (TextEdit on a Mac) |
| `calculator` (or `calc`) | Calculator |
| `paint` | Paint |
| `file explorer` (or `explorer`, `files`, `folder`) | File Explorer (Finder on a Mac) |
| `command prompt` (or `cmd`, `terminal`) | Command Prompt (Terminal on a Mac) |
| `settings` | Windows Settings |
| `snipping tool` | Snipping Tool |
| `chrome`, `edge`, `firefox` | The browsers |
| `word`, `excel`, `powerpoint` | Microsoft Office, when it is installed |

A name that is not in the table is tried as a program name or a path. If it cannot be found, the macro stops and
tells you which name failed.

**Waiting after opening.** A page or app needs a moment. By default MacroForge waits about 2.5 seconds after a
website and 1.5 seconds after an app. Add `then wait 5 seconds` to change that (0 to 10 minutes). For slow things
it is better to wait for the actual window, which carries on the moment it appears:

```macroforge
open app notepad
wait for window Notepad up to 15 seconds
type It is open!
```

**Bare words work too.** `open google.com` is a website and `open notepad` is an app. `go to youtube.com` and
`visit example.org` are websites.

**Advanced: run a program with options.** `run C:\Tools\program.exe --option` starts a program with a command line.
Prefer `open app` when you can – it is simpler and easier to review.

---

## Every command

### Waiting

| Write | Meaning |
|---|---|
| `wait 2 seconds` | Pause. Also `wait 500 ms`, `wait 5 minutes`, `wait 1 hour` (one wait is at most 1 hour). |
| `wait for window Notepad up to 20 seconds` | Carry on as soon as a window with that in its title exists. |
| `wait for window Notepad to close` | Carry on when that window is gone. |
| `wait for image logo.png up to 5 seconds` | Carry on when the saved picture appears. Add `to disappear` for the opposite. |
| `wait for screen to settle` | Carry on when the screen stops changing (a page has finished loading). |

If an "up to" wait times out, the macro stops with a message – unless you change that behaviour in the editor.

### Mouse

| Write | Meaning |
|---|---|
| `click` | Click wherever the mouse is now. |
| `click 500 300` | Click at that position (pixels from the top-left). |
| `click 50% 50%` | Click in the middle of the screen. Percentages keep working on any screen size. |
| `click 500 300 on monitor 2` | A position on the second screen. |
| `right click …`, `middle click …`, `double click …`, `triple click …` | The same, with another button or more clicks. |
| `click image ok.png` | Find the saved picture on screen and click it. |
| `move 500 300` | Move the mouse. |
| `drag 100 200 to 400 200` | Press at the first point, drag, release at the second. |
| `scroll down 5` | Scroll the wheel (`up`, `down`, `left`, `right`). |

> **Pictures** (`click image …`, `wait for image …`) must be captured in the Macro Editor first – code can name a
> picture but cannot contain one. If a picture is missing, the safety check that runs when you press START says so.

### Keyboard

| Write | Meaning |
|---|---|
| `type Hello world` | Type text into whatever has the keyboard focus. |
| `type "Line one\nLine two"` | Quotes let you use `\n` (new line) and `\t` (tab). |
| `press enter` | One key: `enter`, `tab`, `esc`, `space`, `delete`, `f5`, `a` … |
| `press tab 3 times` | The same key several times. |
| `press ctrl+s` | A shortcut. `shortcut ctrl+c` and `hotkey alt+tab` mean the same. |
| `hold shift for 2 seconds` | Hold a key down. |
| `ask me to type Your name` | Pauses and asks **you** at run time. The answer is typed and then forgotten. Add `and press enter` to press Enter afterwards. |

> **Never put a password in a macro.** Use `ask me to type Password and press enter` so you type it when the
> macro runs. MacroForge warns you if a `type …` line looks like it contains a password.

### Messages and questions

| Write | Meaning |
|---|---|
| `say All done!` | Show a message on the desktop (`remind me to …` and `notify …` work too). |
| `ask Is it OK to continue?` | Stop and ask you. Choosing *No* ends the macro. |
| `stop Nothing more to do` | End the macro here. |

### Repeat and decide

```macroforge
repeat 3 times
  click
  wait 1 second
end repeat

if window Notepad
  say Notepad is open
else
  say Notepad is not open
end if
```

`if no window Notepad`, `if image ok.png` and `if no image ok.png` work as well. Every `repeat` and `if` needs its
`end repeat` / `end if`, and the checker tells you the line of any that is missing.

### Settings for the whole macro

Optional lines, usually at the top:

| Write | Meaning |
|---|---|
| `@name My macro` | The macro's name. |
| `@description What it is for` | A longer description. |
| `@speed fast` | `fast`, `normal` or `precision`. Without it your usual speed from Settings is used. |
| `@repeat 5` | Run the whole macro 5 times. |

### The general form, for anything else

Every step the editor offers can be written as `action <type> name=value …`. You will mostly see it in code that
was copied from a macro using unusual settings.

```macroforge
action click x=10 y=20 button="right"
action open_url url="https://example.com" wait_ms=800
action click x=5 y=5 _note="the Save button" _delay=300 _confirm=true _off=true
```

`_note="…"` adds a note, `_delay=N` waits N ms after the step, `_confirm=true` asks before the step and
`_off=true` leaves the step switched off. Unknown step types and setting names are reported, not ignored.

---

## Quotes and special characters

* You rarely need quotes: `type Hello, world` types `Hello, world`.
* Use quotes (`"…"`, `'…'` or curly quotes) when you need an escape: `\n` new line, `\t` tab, `\"` a quote
  character, `\\` a backslash.
* A path with spaces is fine without quotes after `open app`; quotes simply make it explicit.
* Code is limited to 500,000 characters, 10,000 per line and 5,000 steps. Longer text is refused politely.

---

## Ready-to-paste examples

The **Examples** list in the *Paste code* box contains these, and five of them are also in your library as
**Easy: …** macros the first time you start this version.

**Open Google**

```macroforge
@name Open Google
open website google.com
```

**Open my morning websites**

```macroforge
@name Morning websites
open website mail.google.com
wait 2 seconds
open website calendar.google.com
wait 2 seconds
open website news.google.com
```

**Google search**

```macroforge
@name Google search
open website google.com
wait for screen to settle
type weather today
press enter
```

**Notepad: type a note**

```macroforge
@name Notepad note
open app notepad
wait for window Notepad up to 15 seconds
type Hello! This note was typed by MacroForge.
press enter
type Have a great day.
```

**Calculator: 12 x 12**

```macroforge
@name Calculator 12 x 12
open app calculator
wait for window Calculator up to 15 seconds
type 12*12
press enter
```

**Click 5 times where the mouse is** (put the mouse on the button during the countdown)

```macroforge
@name Click 5 times
ask Click 5 times where the mouse is now?
repeat 5 times
  click
  wait 1 second
end repeat
say Finished clicking
```

**Scroll a page**

```macroforge
@name Scroll a page
repeat 4 times
  scroll down 5
  wait 1 second
end repeat
```

**Break reminder** (it simply waits, then tells you)

```macroforge
@name Break reminder
wait 20 minutes
say Time for a break! Stand up and stretch.
```

---

## When something is wrong

| Message | What to do |
|---|---|
| `I don't understand "…". Did you mean "click"?` | A typo. The suggestion is usually right. |
| `"press" is not complete. Example: press enter   or   press ctrl+s` | The command is known but something is missing; the message shows a working example. |
| `'Repeat block' is never closed - add 'End repeat'.` | Add the matching `end repeat` (or `end if`). |
| `This line is too long` | A line over 10,000 characters, or one with huge runs of spaces. |
| `Only http:// and https:// websites can be opened here.` | The address starts with something else (`javascript:`, `file:`, …). This is a safety rule. |
| `Unknown setting "@colour"` | Only `@name`, `@description`, `@speed` and `@repeat` exist. |
| A yellow ⚠ line | A warning, not an error – for example "this looks like a password". The macro can still be created. |

---

## Safety, in short

* **Pasting never runs anything.** Starting needs your click, the countdown and the safety review.
* **The safety review lists** every `open website`, `open app` and `run` step in the macro by name, so a pasted
  macro cannot quietly open something you did not expect.
* **Websites** can only be normal `http` / `https` pages. **Apps** are started without a shell, so characters
  like `&` in a name are just part of the name and cannot chain a second command; names containing `|`, `<`, `>`,
  `*`, `?` or `"` are rejected outright.
* **Passwords** are never stored – use `ask me to type`.
* **The phone** cannot add, edit or remove steps that open websites, apps or programs; do that on the computer.
  The phone can still start such a macro, and the computer then asks for approval.
* Code is plain text: you can read all of it before you create the macro, and *Copy code* shows exactly what a
  macro does.
* MacroForge is for automating **your own computer**. It has no feature for getting around logins, CAPTCHAs or
  other protections, and code cannot add one.

---

## What has and has not been verified

* The reader and writer of this format are covered by automated tests: every example and every snippet in the
  help and in this page is parsed, every step type survives *macro → code → macro* unchanged (including a seeded
  fuzz of awkward text), and hostile pasted input is checked to be rejected quickly instead of freezing the box.
* Opening websites and apps is tested with a recording stand-in (nothing real is opened), and the Linux launching
  code is run for real. **Opening things on Windows (`os.startfile`) and macOS (`open -a`) has not been run on
  those systems** – if `open app notepad` ever fails there, the macro stops with the name that failed, and
  `open app C:\full\path\to\program.exe` is the fallback.
