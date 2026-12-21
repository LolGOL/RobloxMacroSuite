<p align="center">
  <img src="assets/icon.png" width="72" height="72" alt="RobloxMacroSuite app icon">
</p>

<h1 align="center">RobloxMacroSuite</h1>

<p align="center"><strong>Record. Edit. Automate.</strong></p>

<p align="center">
  A Windows macro recorder and automation toolkit for Roblox with a visual step editor, reusable profiles, and screen-based triggers.
</p>

<p align="center">
  <strong>English</strong> | <a href="README_RU.md">Русский</a>
</p>

<p align="center">
  <a href="https://github.com/LolGOL/RobloxMacroSuite/releases"><img alt="Release history" src="https://img.shields.io/badge/Release%20history-047857?style=for-the-badge"></a>
</p>

<p align="center">
  <a href="https://roblox-macro-suite.vercel.app/">Official website</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#development">Development</a>
</p>

<p align="center">
  <a href="https://github.com/LolGOL/RobloxMacroSuite/releases"><img alt="Latest release" src="https://img.shields.io/github/v/release/LolGOL/RobloxMacroSuite?style=flat-square&amp;label=release&amp;logo=github&amp;color=047857"></a>
  <a href="https://github.com/LolGOL/RobloxMacroSuite/releases"><img alt="EXE downloads across releases" src="https://img.shields.io/github/downloads/LolGOL/RobloxMacroSuite/RobloxMacroSuite.exe?displayAssetName=false&amp;style=flat-square&amp;label=EXE%20downloads&amp;color=475569"></a>
  <a href="https://github.com/LolGOL/RobloxMacroSuite"><img alt="GitHub stars" src="https://img.shields.io/github/stars/LolGOL/RobloxMacroSuite?style=flat-square&amp;label=stars&amp;color=475569"></a>
  <a href="#system-requirements"><img alt="Windows 10 and 11, 64-bit" src="https://img.shields.io/badge/Windows-10%20%2F%2011%20x64-475569?style=flat-square"></a>
  <br><sub>Counts downloads of RobloxMacroSuite.exe across releases, including repeat downloads. Checksum files are excluded.</sub>
</p>

<p align="center">
  <a href="main.py"><img alt="Primary repository language" src="https://img.shields.io/github/languages/top/LolGOL/RobloxMacroSuite?style=flat-square&amp;logo=python&amp;color=475569"></a>
  <a href="#run-from-source"><img alt="Python 3.14.6 recommended" src="https://img.shields.io/badge/Python-3.14.6-475569?style=flat-square&amp;logo=python"></a>
  <a href="requirements.txt"><img alt="PySide6 Essentials 6.12.0" src="https://img.shields.io/badge/GUI-PySide6%20Essentials%20%286.12.0%29-475569?style=flat-square&amp;logo=qt"></a>
  <a href="https://github.com/LolGOL/RobloxMacroSuite/actions/workflows/release.yml"><img alt="Release Build workflow status" src="https://img.shields.io/github/actions/workflow/status/LolGOL/RobloxMacroSuite/release.yml?style=flat-square&amp;label=release%20build&amp;logo=githubactions"></a>
  <a href="https://github.com/LolGOL/RobloxMacroSuite/commits/main/"><img alt="Last commit on main" src="https://img.shields.io/github/last-commit/LolGOL/RobloxMacroSuite/main?style=flat-square&amp;color=475569"></a>
</p>

<p align="center">
  <img src="docs/screenshots/editor.png" width="398" alt="Macros tab with profile controls, a step table, and playback settings">
  <br><sub>The sample profile types “demo”. Each row shows a key event and its delay.</sub>
</p>

## Overview

Save a recording as a reusable profile and adjust individual steps as the layout or timing changes. Screen cues let playback wait for a control to appear before continuing.

> [!IMPORTANT]
> Follow the rules of Roblox and the individual experience. Roblox lists unattended gameplay and programs that play for you among prohibited third-party uses. Check the [Roblox guidance on third-party programs](https://en.help.roblox.com/hc/en-us/articles/56300668614548-Third-Party-Programs-and-Your-Roblox-Account) before using automation.

## Download

Install the [Microsoft Visual C++ Redistributable (x64)](https://aka.ms/vc14/vc_redist.x64.exe) before running the portable build. Download the portable build from the [v1.4.6 release page](https://github.com/LolGOL/RobloxMacroSuite/releases/tag/v1.4.6). For a move from v1.4.4 or v1.4.5 to v1.4.6, follow the [manual upgrade steps](docs/releases/v1.4.6.md#upgrade-instructions).

Use the [source setup](#run-from-source) to inspect, develop, or build the application. See [all releases](https://github.com/LolGOL/RobloxMacroSuite/releases) for version history and update notes.

## Quick start

1. Run the app, open **Macros**, and choose **Create profile** (the plus icon) to name your first profile.
2. With Roblox in the foreground, press **F6** or use **Rec [F6]** to start recording. Perform a short sequence of permitted actions and press **F6** again to finish.
3. Double-click a row to adjust its action or delay. Back in **Macros**, click **Save profile** or press **Ctrl+S**.
4. Return to the Roblox window and press **F7** to play the sequence. Press **F8** to stop all active tasks.

**F9** controls the autoclicker in its configured toggle or hold-to-run mode, and **F10** toggles Anti-AFK. Rebind **F9** in **Utilities** and the other four shortcuts in **Settings**.

## Features

- **Recording and playback.** Capture keystrokes, clicks, scrolling, and optional mouse movement. Set the speed, loop count, delay variation, and Bézier cursor smoothing.
  - The recorder filters configured shortcuts and adds release events for held inputs at the end of a recording. Cancelled, failed, or empty recordings preserve the previous macro. Playback tries to release held keys and buttons on stop or error.
- **Visual editor and profiles.** Insert, reorder, and edit steps. Save or share sequences as JSON profiles.
  - Use fixed screen coordinates or positions relative to the Roblox client area that follow the window as it moves or resizes. Relative mouse recording stores movement as offsets.
- **Screen cues.** Wait for a pixel to match or differ from a target color (`wait_pixel`), wait for an image (`wait_image`), or click or press a key when an image matches (`click_image`).
  - Set the color tolerance, image match threshold, and what happens on timeout. With Roblox-only playback enabled, losing focus pauses both playback and screen-step timeouts.
  - **+ Img** captures a template and saves it in the profile as a base64-encoded PNG. The image search looks in the Roblox client area and falls back to the primary monitor. For image clicks, Turbo mode checks more often and moves the cursor directly to the match.
- **Utilities.** Anti-AFK provides activity presets and an inactivity countdown. The autoclicker repeats or holds a mouse button or key.
  - The optional **Watchdog** uses local Roblox logs, the disconnect dialog, and process state to try reconnecting in place or relaunching into a configured private server. It can restart selected tasks after recovery, with macros starting at step one. A manual stop cancels pending task restarts.
- **Desktop controls.** Switch between English and Russian, keep the window on top, use the system tray, or launch at Windows sign-in. The optional **Mini-HUD** shows task status over Roblox.

<details>
<summary>See a screen trigger, Anti-AFK, Utilities, Settings, and the Mini-HUD</summary>

**Wait for Image.** This example waits up to 10 seconds for a button with an 85% match threshold.

<img src="docs/screenshots/trigger.png" width="398" alt="Button template, match threshold, and timeout in the step editor">

**Anti-AFK** includes Random, Ping-Pong, and Zoom activity modes and a 20-minute countdown.

![Anti-AFK screen with a countdown, mode presets, and interval controls](docs/screenshots/afk_tab.png)

**Utilities** groups the autoclicker and the reconnect Watchdog.

![Utilities screen with autoclicker and Watchdog controls](docs/screenshots/utilities_tab.png)

**Settings** includes hotkeys and manual update checks.

<img src="docs/screenshots/settings.png" width="398" alt="Shortcut bindings and Check for updates in Settings">

**Mini-HUD** shows which tasks are active while the game is in view.

![Mini-HUD overlay showing the Anti-AFK status and timer](docs/screenshots/mini_hud.png)

</details>

## System requirements

| Setup | Requirements |
| --- | --- |
| Portable EXE | 64-bit Windows 10 or 11 and Microsoft Visual C++ Redistributable (x64). Install the Roblox desktop client for in-game workflows. |
| From source | 64-bit Windows 10 or 11, Python, and the dependencies in [requirements.txt](requirements.txt). Python 3.14.6 is the recommended version used in release builds. |

## Run from source

Open PowerShell with Git and Python 3.14.6 available on PATH. Run the following from the directory where you want to clone the repository.

```powershell
git clone https://github.com/LolGOL/RobloxMacroSuite.git
cd RobloxMacroSuite
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

If script activation is unavailable, run the last two commands with `.\.venv\Scripts\python.exe` in place of `python`.

## Architecture

[main.py](main.py) starts the PySide6 desktop app. The [Qt bridge](backend/qt_bridge.py) passes commands and status between the UI and the [application service](backend/service.py). Playback, recording, and desktop integration sit behind that service.

| Layer | Responsibilities |
| --- | --- |
| [`ui/`](ui/) | PySide6 Essentials windows, tabs, visual step editor, screen snipper, and overlays. |
| [`backend/`](backend/) | Application state, background workers, global hotkeys, reconnect Watchdog, and signals back to the UI. |
| [`core/`](core/) | Input capture via `pynput`, playback via Windows `SendInput`, screen sampling via `mss`, NumPy template matching using normalized cross-correlation, profiles, and the updater. |
| [`tests/`](tests/) and [`website/`](website/) | Smoke and regression tests for the desktop app. The Next.js project website is a separate application. |

## Security and privacy

- **Roblox and input.** The desktop integration queries Windows for process and window information and sends simulated keyboard and mouse events through `SendInput`. The Watchdog reads local Roblox logs and can close and relaunch the client when configured. These paths use Windows APIs and Roblox launch URIs. They do not inject code into the client or read or write game memory. Global keyboard and mouse listeners detect shortcuts and collect input events during recording.
- **Screen capture and local files.** Screen pixels are used for color checks, template matching, the screen snipper, and disconnect detection. Captures used as templates can persist in JSON profiles. The app stores `config.json` and `profiles/*.json` beside the EXE, or in the project root when run from source. If that location is unwritable, it uses `%APPDATA%\RobloxMacroSuite`. Remove private-server links, codes, and sensitive templates before sharing files.
- **Network and updates.** In **Settings**, select **Check for updates** to query the GitHub Releases API. In the packaged app, **Download & Install** downloads and stages the replacement EXE and restarts the app. The app requires HTTPS for downloads and redirects, validates the EXE size and `MZ` header, and checks SHA-256 against the GitHub asset digest or its companion `.sha256` file. It rejects invalid or mismatched checksums. Starting with v1.4.6, the download requires a SHA-256 checksum. The installer verifies the staged EXE again and keeps a recovery copy for rollback. The reviewed desktop code paths contain no telemetry or screen upload. A Watchdog relaunch delegates the connection to the Roblox client.

- **Local diagnostics.** v1.4.6 writes bounded diagnostic logs under `%APPDATA%\RobloxMacroSuite\logs`. These logs use fixed messages and omit recorded input, profile contents and private-server links. The separate update log can contain local paths.

## Development

After [installing the source dependencies](#run-from-source), run the unit suite from the repository root. It covers input cleanup, window-relative steps, profile handling, and update integrity, among other behaviors.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Run `.\build.bat` to test and build the single-file `dist\v1.4.6\RobloxMacroSuite.exe` with PyInstaller and [RobloxMacroSuite.spec](RobloxMacroSuite.spec). The [Release Build workflow](.github/workflows/release.yml) runs on Windows for version tags and manual dispatch. It tests, builds, and generates a SHA-256 checksum. Manual runs upload the candidate and its checksums for testing. Version-tag runs can build a new release draft. For v1.4.6, the release uses the accepted Windows build and its matching checksums and relinking kit.

## FAQ

**Is it free to download?** Yes. The Windows build is available for free on GitHub Releases.

**Is it open source?** The source code is public. See [License](#license) for its licensing status.

**Do I need to install Python?** The portable EXE bundles Python. Install Python 3.14.6 to follow the [source setup](#run-from-source).

**Which versions of Windows are supported?** 64-bit Windows 10 and 11.

**Where are profiles and settings stored?** Look for `profiles/` and `config.json` beside the EXE or in the project root when running from source. If that location is unwritable, look in `%APPDATA%\RobloxMacroSuite`.

**How do I check for updates?** In **Settings**, select **Check for updates**. If a new version is available, the portable EXE can install it with **Download & Install**.

**Why did playback pause when I switched windows?** With Roblox-only playback enabled, the macro waits until Roblox is back in the foreground. **F8** is the default stop shortcut.

## About the project

RobloxMacroSuite began as a personal macro. As the author added features, it grew into a set of recording, editing, and automation tools. The author then published the code and builds so others could try the app and follow its development.

## Contributing

Use [GitHub Issues](https://github.com/LolGOL/RobloxMacroSuite/issues) to report a bug or suggest a feature. For a bug report, include the app version, your Windows version, and steps to reproduce it. Discuss larger changes in an issue and submit proposed changes through [Pull Requests](https://github.com/LolGOL/RobloxMacroSuite/pulls).

## License

The repository is public. An explicit project license has yet to be published. See [GitHub's guidance on repository licensing](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository).

### Third-party licenses

Bundled components retain their own licenses. See [notices and source information](THIRD_PARTY_NOTICES.txt) and [license texts](licenses/). These terms do not license RobloxMacroSuite itself.

## Support the project

If the app is useful to you, consider starring [RobloxMacroSuite on GitHub](https://github.com/LolGOL/RobloxMacroSuite).
