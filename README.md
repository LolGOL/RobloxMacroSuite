[Русский](README.ru.md)

# Roblox Macro Suite

Roblox Macro Suite records, edits, and plays back macros for Roblox on Windows 10 and 11. The app uses PySide6 for its interface and the Windows API to send keyboard and mouse input.

[Download v1.4.4](https://github.com/LolGOL/RobloxMacroSuite/releases/tag/v1.4.4) · [All releases](https://github.com/LolGOL/RobloxMacroSuite/releases)

## Features

| Module | What it does |
| --- | --- |
| Macro recorder and player | Record keyboard and mouse input, edit individual steps, and save JSON profiles. Playback supports Roblox window-relative coordinates and smooth Bézier cursor movement. |
| Computer vision | Wait for a pixel color or find an image template on screen. A match can trigger a click or keypress. Capture templates in the app and save them in the profile. |
| In-game tools | Anti-AFK, autoclicker, automatic reconnect, and a Mini-HUD for monitoring status. |
| Settings | Rebind global hotkeys and switch between English and Russian. |
| Auto-updater | Check for GitHub releases in **Settings** and install updates from the packaged app. Downloads require HTTPS. The updater verifies SHA-256 when the release provides a digest or a `.sha256` file. |

![Macro editor](docs/screenshots/macro_tab.png)

## Installation and launch

### Windows executable

1. Open [release v1.4.4](https://github.com/LolGOL/RobloxMacroSuite/releases/tag/v1.4.4) and download `RobloxMacroSuite.exe` from **Assets**.
2. Run the downloaded file directly.

### Run from source

Requires Python 3.11 or later.

```powershell
git clone https://github.com/LolGOL/RobloxMacroSuite.git
cd RobloxMacroSuite
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Run `.\build.bat` to run the tests and build `dist\RobloxMacroSuite.exe`.

## Default hotkeys

| Key | Action |
| --- | --- |
| `F6` | Start or stop macro recording |
| `F7` | Start macro playback |
| `F8` | Stop all active tasks |
| `F9` | Toggle or hold the autoclicker, depending on its mode |
| `F10` | Start or stop Anti-AFK |

## Releases

[v1.4.4](https://github.com/LolGOL/RobloxMacroSuite/releases/tag/v1.4.4) fixes the restart after an update. The updated executable extracts into its own PyInstaller temporary directory.

See [GitHub Releases](https://github.com/LolGOL/RobloxMacroSuite/releases) for earlier versions and release notes.
