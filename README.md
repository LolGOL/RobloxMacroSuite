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

## Key Features

- **Humanized Bezier Mouse (`Smooth Mouse`)**
  - Moves the cursor along randomized asymmetric **cubic Bezier curves** paired with a 5th-order **Minimum-Jerk** velocity profile (natural acceleration and deceleration).
  - High-precision **`100–120 Hz` time-driven interpolation** using a 1 ms Windows multimedia timer (`< 1% CPU` overhead) and sub-pixel residual accumulation so trajectories stay smooth and hit the exact target pixel.
  - Supports both absolute screen coordinates and **relative mouse deltas (`Rel.`)** for rotating the 3D Roblox camera.

- **Visual Step Editor**
  - Clean step table with inline double-click delay editing, manual step insertion (`Wait`, `Key`, `Click`, and **Pixel Trigger** `wait_pixel`), delay scaling (`×t Delays`), and redundant move pruning (`Prune`).
  - Fast keyboard editing with `Del`, `Ctrl+D` (duplicate), and `Alt+↑` / `Alt+↓` (reorder).
  - Target-window binding (`Roblox Only` + auto-focus), ±15% delay randomization, speed multiplier, and portable **`.json` profiles** with import/export.

- **Hybrid Watchdog & Smart Anti-AFK**
  - **Auto-Reconnect Watchdog:** Detects crashes, closed windows, and disconnects (including **Error 277** / `Connection lost`) by tailing Roblox client logs and checking the disconnect banner. Attempts a **soft click on the *Reconnect* button** first, or relaunches the game via `roblox://` deeplink using your `Place ID` and optional VIP server `Link Code`, then auto-resumes Anti-AFK or a chosen macro.
  - **Smart Anti-AFK:** Tracks the 20-minute AFK kick timer with three modes (**Random**, **Ping-Pong**, and **Zoom**), quick presets, custom keys, and window auto-focus.

- **Auto-Clicker & Non-Intrusive Mini-HUD**
  - **Auto-Clicker / Hold Engine:** Supports `LMB`, `RMB`, `Middle`, **side mouse buttons (`X1` / `X2`)**, and keyboard keys in **Spam** (randomized ms interval) or **Hold** mode, triggered via **Toggle** or **Hold-to-run**.
  - **Floating Mini-HUD:** Compact status overlay (`Idle`, `Anti-AFK`, `Playing`, `Recording`, `AutoClicker`) with `WS_EX_NOACTIVATE` so clicking `AFK` or `Stop` never steals focus from Roblox.

- **Bilingual Interface (`RU / EN`)**
  - Automatically detects your OS language on first launch and lets you switch between **English** and **Russian** on the fly in **Settings**.

---

## RobloxMacroSuite vs TinyTask

| Feature | Roblox Macro Suite | TinyTask |
| :--- | :--- | :--- |
| **Roblox Window Awareness** | Detects `RobloxPlayerBeta.exe` (Active / Background / Offline), supports **Roblox Only** & auto-focus | None — replays input blindly across whatever window is open |
| **Mouse Physics (Bezier)** | Cubic Bezier paths + Minimum-Jerk easing at `100–120 Hz` + relative 3D camera support | Raw linear / raw recorded cursor coordinates only |
| **Step Editing** | Visual table, inline delay edits, `Del` / `Ctrl+D` / `Alt+↑/↓`, delay scaling, `Pixel Trigger` | None — any mistake requires re-recording from scratch |
| **Watchdog & Anti-AFK** | Hybrid log + screen disconnect detection (Error 277), soft-click & deeplink reconnect, 3-mode Anti-AFK | Not available |
| **Interface & HUD** | *Calm Obsidian* dark UI, non-focus-stealing Mini-HUD (`WS_EX_NOACTIVATE`), system tray, `RU / EN` | Minimal legacy toolbar, no overlay HUD or localization |
| **Profile Format** | Human-readable `.json` profiles with import / export | Proprietary `.rec` binary files |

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
