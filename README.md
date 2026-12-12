[Русский](README.ru.md)

# Roblox Macro Suite

Roblox Macro Suite is a Windows 10 and 11 desktop app for recording and replaying keyboard and mouse actions in Roblox. You can edit a recording step by step, make it wait for a visible change in the game, and save the result as a reusable JSON profile. The interface uses PySide6, and playback sends input through the Windows API (`SendInput`).

[Download v1.4.4](https://github.com/LolGOL/RobloxMacroSuite/releases/tag/v1.4.4) · [All releases](https://github.com/LolGOL/RobloxMacroSuite/releases)

![Macro editor with a list of recorded steps and playback settings](docs/screenshots/macro_tab.png)

## Installation and launch

### Windows executable

Download `RobloxMacroSuite.exe` from **Assets** in [release v1.4.4](https://github.com/LolGOL/RobloxMacroSuite/releases/tag/v1.4.4) and run it directly. The release also includes `RobloxMacroSuite.exe.sha256` for checking the downloaded file.

### Run from source

On Windows, use Python 3.11 or later.

```powershell
git clone https://github.com/LolGOL/RobloxMacroSuite.git
cd RobloxMacroSuite
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

## Recording and playback

Press `F6` to record a sequence and press it again to finish. The recorder saves key presses and releases, clicks, scrolling, and optionally mouse movement, along with the delays between events. Double-click a row in **Macros** to edit a step, then save the steps and macro settings in a profile. Press `F7` to play the sequence or `F8` to stop it.

- **Coordinates.** Positions inside the Roblox client area can be stored as normalized coordinates from 0 to 1. On playback, the app maps them to the current client area, so they follow the window when it moves or resizes. Steps can also use fixed screen pixels, including in older profiles. The separate relative mouse mode records movement as `dx` and `dy` offsets for actions such as turning the camera.
- **Playback controls.** Set the playback speed and loop count, run continuously, vary the delays between steps, or enable Bézier interpolation for smoother cursor movement.
- **Input cleanup.** The recorder filters configured shortcuts and adds release steps for any keys or buttons still held at the end of a recording. The player attempts to release held inputs when playback stops or a step raises an error.

## Screen triggers

Use a screen trigger when the next step depends on what Roblox displays. A macro can wait for a menu button to appear before clicking it, or wait for a status indicator to change color before continuing.

| Step | Behavior |
| --- | --- |
| `wait_pixel` | Check a point against a target RGB color with a configurable tolerance. Continue when the color matches the target or falls outside the tolerance, depending on the selected condition. |
| `wait_image` | Wait for a template to appear on screen, then continue to the next step. |
| `click_image` | Find a template and click the center of the match or press a configured key. Turbo mode polls more often and moves the cursor directly to the match when clicking. |

Use **+ Img** in the macro editor to capture a screen region. The app stores the template as a base64-encoded PNG in the JSON profile. Image search captures the Roblox client area with `mss` when available and falls back to the primary monitor. It uses NumPy to find candidates with normalized cross-correlation (NCC) and refine them at full resolution.

Pixel and image steps can stop the macro or let it continue on timeout. Image steps also have a match threshold. With the Roblox-only setting enabled, playback pauses when Roblox loses focus, and time spent waiting for focus is excluded from these timeouts.

## In-game tools

- **Anti-AFK.** Shows a 20-minute inactivity countdown. Choose a preset or configure one of three activity modes (random key presses, Ping-Pong movement, or Safe Zoom). The tool can bring Roblox to the foreground before sending input.
- **Autoclicker.** Repeats or holds a mouse button or keyboard key. Set an interval range for repeated input and choose whether the hotkey toggles the tool or activates it only while held.
- **Reconnect watchdog.** Watches Roblox logs, the disconnect dialog, and the client process. Depending on the settings, it can try the **Reconnect** button or relaunch Roblox into a configured private server. It can restart the active macro, Anti-AFK, and autoclicker after recovery. Macro playback starts again from the first step.

## Settings and hotkeys

In **Settings**, switch between English and Russian, rebind global shortcuts, or configure always-on-top, system tray behavior, Windows startup, and the optional Mini-HUD. The [Mini-HUD](docs/screenshots/mini_hud.png) shows activity status over Roblox.

| Key | Default action |
| --- | --- |
| `F6` | Start or stop macro recording |
| `F7` | Start macro playback |
| `F8` | Stop all active tasks |
| `F9` | Toggle the autoclicker or run it while the key is held |
| `F10` | Start or stop Anti-AFK |

The app stores `config.json` and `profiles/*.json` beside the executable, or in the repository root when running from source. If that directory is unwritable, it uses `%APPDATA%\RobloxMacroSuite`.

## Project layout

| Path | Responsibility |
| --- | --- |
| [`core/`](core/) | Macro recording and playback, Windows input, screen matching, profiles, and updates |
| [`backend/`](backend/) | Application service, global hotkeys, reconnect watchdog, and Qt bridge |
| [`ui/`](ui/) | PySide6 window, tabs, step editor, and screen capture overlay |
| [`tests/`](tests/) | Smoke tests and regression tests, including input cleanup and update integrity |

## Updates, builds, and releases

**In-app updates.** Check for a newer GitHub release in **Settings**. The packaged app can download and install the update. Downloads and redirects require HTTPS. The updater checks the EXE against the SHA-256 digest in the GitHub asset metadata or, if that is absent, the release's `.sha256` file. It rejects a mismatch. For releases without a checksum, it falls back to checking the file size and the executable's `MZ` header.

**Local build.** After installing the dependencies into `.venv`, run `.\build.bat`. It runs the unit tests and uses [`RobloxMacroSuite.spec`](RobloxMacroSuite.spec) to build `dist\RobloxMacroSuite.exe` as a single PyInstaller executable. To run only the tests, use `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.

**Release builds.** The [GitHub Actions workflow](.github/workflows/release.yml) runs the tests, builds the EXE, and generates its SHA-256 checksum on Windows. For version tags, it publishes both files on GitHub Releases.

In [v1.4.4](https://github.com/LolGOL/RobloxMacroSuite/releases/tag/v1.4.4), the updater resets the PyInstaller environment before launching the replacement EXE, so the new process extracts into its own temporary directory. See [GitHub Releases](https://github.com/LolGOL/RobloxMacroSuite/releases) for earlier versions and release notes.
