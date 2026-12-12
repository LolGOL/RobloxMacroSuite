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

* **Window-Relative Coordinates (`0.0–1.0`) & Roblox Window Detector:** Records mouse actions and pixel checks relative to the inner Roblox client area (`GetClientRect` + `ClientToScreen`), ignoring Windows titlebar offsets. Uses fast `GetForegroundWindow()` active checks and background `client_rect` caching (~150 ms) so low-level hooks never stutter. Share `.json` profiles across `1080p`, `2K`, `4K`, or windowed modes (with full backward compatibility for legacy absolute coordinates).
* **Smart Macro Recorder & Player:** Combo-aware hotkey filtering (allows recording standalone `Ctrl` / `Shift` / `Alt` modifiers), automatic cleanup of dangling `key_down` / `mouse_down` events on stop, pause-compensated `wait_pixel` / `wait_image` timeouts across Alt+Tab, and automatic held-input release on stop or step errors.
* **Screen Region Snipper & Fast Template Matching:** Built-in `Win+Shift+S`-style screen snipper and lightweight `numpy` Normalized Cross-Correlation (`NCC`) vision engine — zero OpenCV bloat. Use **`Find & Click Image`** (`click_image`, with optional **Turbo / Instant mode** or **Keyboard Keypress** trigger for fast QTEs) and **`Wait for Image`** (`wait_image`). Templates are embedded as `base64` directly inside your `.json` profile.
* **Auto-Clicker (`Hold` & `Toggle` Modes):** Supports mouse buttons (`Left`, `Right`, `Middle`, `X1`, `X2`) and keyboard keys with randomized intervals, spam or continuous hold actions, and clean mode switching (`Hold` ↔ `Toggle`).
* **Smart Anti-AFK:** Built-in 20-minute kick countdown, ready-to-use presets, and 3 activity modes (*Random Key*, *Ping-Pong*, *Safe Zoom*) with optional auto-focus.
* **VIP Server & Crash Watchdog:** Monitors Roblox logs (`Error 267 / 277 / 278 / 279 / 529`), disconnect modal banners, and process health. Supports soft-reconnect clicks or full client relaunch straight into your private VIP server (`roblox://placeId=...&linkCode=...`), resuming your active Macro, Anti-AFK, and Auto-Clicker safely on the GUI thread.
* **Humanized Bezier Mouse Movement:** Smooth, organic cursor trajectories with micro-jitter and variable speed instead of robotic instant teleports.
* **Visual Step Editor, Mini-HUD & Built-In Auto-Updater:** Edit delays, coordinates, thresholds, and image steps (double-click any row or use `+ Img`), monitor status via the floating Mini-HUD, switch between `EN / RU` on the fly, and install verified GitHub `.exe` updates from the **Settings** tab.

---

## 🚀 Release v1.4.4

* **Auto-Updater:** Restarts the updated EXE with its own PyInstaller extraction directory.

## 🚀 Release v1.4.3

* **Always on Top:** Switched to native Windows Z-order updates after the first show to prevent flicker when toggling the pin.
* **Macro Player:** Retries failed key and mouse button releases during cleanup.
* **Auto-Updater:** Requires HTTPS and verifies SHA-256 when a checksum is available. Releases now include a `.sha256` file.

## 🚀 Release v1.4.2 — Stability, Thread-Safety & WinAPI Optimizations

### 🛠 Critical Bugfixes
* **Watchdog Soft-Reconnect:** fixed an `AttributeError` crash during soft-reconnect clicks by replacing the invalid call with a proper `mouse_down` / `mouse_up` sequence respecting `stop_event`.
* **Anti-AFK Hotkey Binding:** fixed `svc.unknown_action` when rebinding the Anti-AFK hotkey in the Settings tab.
* **Autoclicker State Leak:** fixed stuck mouse/key holds when switching activation modes (`Hold` → `Toggle`) mid-press.
* **Macro Recorder:** ensured all dangling `key_down` / `mouse_down` events are closed on recording stop, and fixed hotkey filtering so combo shortcuts (e.g., `Ctrl+F6`) no longer block standalone modifier keys.
* **Clean Shutdown:** forced `ManualStepOverlay` (`_picker` / `_snipper`) cleanup on window close to prevent lingering `mss` screen-capture timers.

### ⚡ Thread Safety & Performance
* **Watchdog / GUI Synchronization:** routed `ReconnectWatchdogThread` callbacks safely to the main Qt thread, guarded shared state with `_state_lock`, and restored active autoclicker state after reconnection.
* **WinAPI Hook Optimization:** removed heavy `EnumWindows` / `OpenProcess` calls from the low-level mouse move hook in favor of lightweight background rect caching (~150 ms), and switched active-window polling away from full process snapshots.
* **Pause & Error Resilience:** adjusted `wait_pixel` and `wait_for_template` timeout tracking across focus-loss pauses, ensured `_release_all_inputs()` runs on step errors, and stopped `_drain_timer` cleanly when recording finishes.

---

## 🆚 Why Roblox Macro Suite vs. TinyTask?

| Feature | TinyTask | Roblox Macro Suite `v1.4.4` |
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
