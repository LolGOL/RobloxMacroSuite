[🇺🇸 English](README.md) | [🇷🇺 Русский](README.ru.md)

<div align="center">

# Roblox Macro Suite

**A lightweight external Roblox Macro, Anti-AFK, Auto-Reconnect & Bezier Mouse automation suite built with the *Calm Obsidian* UI — a modern TinyTask alternative for Windows.**

[![Latest Release](https://img.shields.io/github/v/release/LolGOL/RobloxMacroSuite?style=for-the-badge&color=22c55e&label=Release)](https://github.com/LolGOL/RobloxMacroSuite/releases/latest)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078d4?style=for-the-badge&logo=windows)](https://github.com/LolGOL/RobloxMacroSuite/releases/latest)
[![Tech Stack](https://img.shields.io/badge/Stack-Python%203.11%2B%20%E2%80%A2%20PySide6%20%E2%80%A2%20WinAPI-3776ab?style=for-the-badge&logo=python&logoColor=white)](#run-from-source)
[![Downloads](https://img.shields.io/github/downloads/LolGOL/RobloxMacroSuite/total?style=for-the-badge&color=8b5cf6&label=Downloads)](https://github.com/LolGOL/RobloxMacroSuite/releases)

</div>

---

## UI Showcase

Designed around a compact **Calm Obsidian** dark interface (`PySide6`) with zero clutter, clear live status indicators, and an optional always-on-top Mini-HUD.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/afk_tab.png" alt="Anti-AFK Tab" width="360"/><br/>
      <sub><b>Anti-AFK</b> — 20-minute kick timer, presets & 3 activity modes</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/macro_tab.png" alt="Macros Tab with Smooth Mouse" width="360"/><br/>
      <sub><b>Macros</b> — Visual step editor, Relative delta & Smooth Bezier mouse</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/utilities_tab.png" alt="Utilities Tab: Auto-Clicker & Watchdog" width="360"/><br/>
      <sub><b>Utilities</b> — Configurable Auto-Clicker & Auto-Reconnect Watchdog</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/mini_hud.png" alt="Floating Mini-HUD Overlay" width="360"/><br/>
      <sub><b>Mini-HUD</b> — Non-intrusive live status overlay over the game window</sub>
    </td>
  </tr>
</table>

---

## 100% External & Safe

> [!IMPORTANT]
> **Ban-Safe by Architecture:** `Roblox Macro Suite` operates **exclusively through the standard Windows API (`SendInput`)** using hardware scan codes.
> - **No memory reading or writing** inside the Roblox process.
> - **No DLL injection**, kernel drivers, or client file tampering.
> - **100% Open Source** — every input call, curve formula, and watchdog check can be audited directly in this repository.

---

## ✨ Key Features

* **Window-Relative Coordinates (`0.0–1.0`):** Records mouse actions and pixel checks relative to the inner Roblox client area (`GetClientRect` + `ClientToScreen`), ignoring Windows titlebar offsets. Share `.json` profiles across `1080p`, `2K`, `4K`, or windowed modes without broken clicks (with full backward compatibility for legacy absolute coordinates).
* **Screen Region Snipper & Fast Template Matching:** Built-in `Win+Shift+S`-style screen snipper and lightweight `numpy` Normalized Cross-Correlation (`NCC`) vision engine — zero OpenCV bloat. Use **`Find & Click Image`** (`click_image`, with optional **Turbo / Instant mode** or **Keyboard Keypress** trigger for fast QTEs) and **`Wait for Image`** (`wait_image`). Templates are embedded as `base64` directly inside your `.json` profile.
* **Built-In GitHub Auto-Updater:** Check for new releases, inspect changelogs, and download & install verified `.exe` updates right from the **Settings** tab without manually hunting for files.
* **VIP Server & Crash Watchdog:** Monitors Roblox logs (`Error 267 / 277 / 278 / 279 / 529`) and process health. Automatically relaunches closed or disconnected clients straight into your private VIP server (`roblox://placeId=...&linkCode=...`), waits for map loading, and resumes your active Macro and Anti-AFK routines.
* **Humanized Bezier Mouse Movement:** Smooth, organic cursor trajectories with micro-jitter and variable speed instead of robotic instant teleports.
* **Visual Step Editor & Mini-HUD:** Edit delays, coordinates, thresholds, and image steps (double-click any row or use `+ Img`), plus an always-on-top compact Mini-HUD overlay.
* **Bilingual UI (`EN / RU`):** Instant on-the-fly language switching without restarting the app.

## 🆚 Why Roblox Macro Suite vs. TinyTask?

| Feature | TinyTask | Roblox Macro Suite `v1.4.1` |
| :--- | :---: | :---: |
| **Window-Relative Coords (Multi-Resolution)** | ❌ Fixed screen pixels | ✅ Auto-scales to any window size |
| **Image Search + Turbo / Keypress Triggers** | ❌ | ✅ Built-in Region Snipper + `base64` templates |
| **Built-In One-Click Auto-Updater** | ❌ | ✅ GitHub Releases check & self-update |
| **VIP Server Reconnect & Crash Relaunch** | ❌ | ✅ `roblox://` auto-relaunch + auto-resume |
| **Humanized Bezier Cursor Paths** | ❌ Linear / instant | ✅ Natural curves + jitter (or instant Turbo) |
| **Visual Step-by-Step Editor** | ❌ Blind binary `.rec` | ✅ Editable & portable `.json` profiles |
| **Anti-AFK & Compact Mini-HUD** | ❌ | ✅ Built-in |
| **Memory Injection / DLL Hooks** | ✅ External | ✅ 100% External WinAPI (`SendInput`) |

---

## Quick Start

### Option 1: Download Pre-Built `.exe` (Recommended)

1. Open the [**Latest Release**](https://github.com/LolGOL/RobloxMacroSuite/releases/latest) page.
2. Download **`RobloxMacroSuite.exe`** from the **Assets** section.
3. Launch `RobloxMacroSuite.exe` (no installation required; profiles and `config.json` are stored next to the executable or in your working folder).

> [!NOTE]
> **Windows SmartScreen Notice:** Because this is a free open-source release without a paid EV code-signing certificate, Windows Defender SmartScreen may show *"Windows protected your PC"* on the first run. Click **More info** → **Run anyway** to launch, or build the executable yourself from source below.
>
> If Roblox does not receive simulated input due to Windows **UIPI** (User Interface Privilege Isolation), run `RobloxMacroSuite.exe` **as Administrator**.

---

### Global Hotkeys

All global hotkeys can be rebound at any time in the **Settings** tab:

| Default Hotkey | Action |
| :---: | :--- |
| **`F6`** | Start / Stop macro recording |
| **`F7`** | Play / Pause current macro |
| **`F8`** | Stop all active tasks (Macro, Anti-AFK, Auto-Clicker) |
| **`F9`** | Toggle / Hold Auto-Clicker |
| **`F10`** | Start / Stop Anti-AFK |

---

## Run from Source

Requires **Windows 10 / 11** and **Python 3.11+**:

```powershell
git clone https://github.com/LolGOL/RobloxMacroSuite.git
cd RobloxMacroSuite

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python main.py
```

### Tests & Building `.exe`

```powershell
# Run unit & smoke tests
python -m unittest discover -s tests -v

# Build standalone dist\RobloxMacroSuite.exe via PyInstaller
.\build.bat
```
