# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for single-file windowed Roblox Macro & Anti-AFK Suite."""

from PyInstaller.utils.hooks import collect_all

pynput_datas, pynput_binaries, pynput_hiddenimports = collect_all("pynput")
mss_datas, mss_binaries, mss_hiddenimports = collect_all("mss")

hidden_imports = sorted(
    set(
        pynput_hiddenimports
        + mss_hiddenimports
        + [
            "pynput.keyboard._win32",
            "pynput.mouse._win32",
            "pynput._util.win32",
            "pynput._util.win32_vks",
            "mss",
            "mss.windows",
            "ctypes",
            "ctypes.wintypes",
            "winreg",
            "core",
            "core.paths",
            "core.mouse_bezier",
            "core.win_input",
            "core.roblox_detector",
            "core.pixel_trigger",
            "core.vision",
            "core.autoclicker",
            "core.recorder",
            "core.player",
            "core.config_manager",
            "core.profile_manager",
            "backend",
            "backend.autostart",
            "backend.hotkeys",
            "backend.reconnect_watchdog",
            "backend.service",
            "backend.qt_bridge",
            "ui",
            "ui.theme",
            "ui.app",
            "ui.titlebar",
            "ui.widgets",
            "ui.snipper",
            "ui.tabs",
            "ui.tabs.macro_tab",
            "ui.tabs.afk_tab",
            "ui.tabs.utilities_tab",
            "ui.tabs.settings_tab",
        ]
    )
)

excluded_modules = [
    "tkinter",
    "customtkinter",
    "darkdetect",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.QtQuickControls2",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DExtras",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtGraphs",
    "PySide6.QtSpatialAudio",
    "PySide6.QtSql",
    "PySide6.QtSvg",
    "PySide6.QtTest",
    "PySide6.QtDesigner",
    "PySide6.QtHelp",
    "PySide6.QtPositioning",
    "PySide6.QtSensors",
    "PySide6.QtSerialPort",
    "PySide6.QtWebChannel",
    "PySide6.QtWebSockets",
    "PySide6.QtBluetooth",
    "PySide6.QtNfc",
]

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=pynput_binaries + mss_binaries,
    datas=[("assets", "assets")] + pynput_datas + mss_datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excluded_modules,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="RobloxMacroSuite",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/icon.ico",
)
