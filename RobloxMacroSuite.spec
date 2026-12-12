# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for single-file windowed Roblox Macro & Anti-AFK Suite."""

import platform
from importlib.metadata import version
from pathlib import Path

import pefile
from PyInstaller.utils.hooks import collect_all

versions = {"Python": platform.python_version()}
for package in ("PySide6-Essentials", "shiboken6", "numpy", "mss", "pynput", "six", "PyInstaller"):
    versions[package] = version(package)
manifest = Path(workpath) / "BUILD-VERSIONS.txt"
manifest.write_text("".join(f"{k} {v}\n" for k, v in versions.items()), encoding="utf-8")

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
    datas=[
        ("assets", "assets"),
        ("THIRD_PARTY_NOTICES.txt", "."),
        ("licenses", "licenses"),
        (str(manifest), "licenses"),
    ] + pynput_datas + mss_datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excluded_modules,
    noarchive=False,
    optimize=0,
)
# pip records hashes of path-dependent command launchers not shipped in OneFile.
a.datas = [entry for entry in a.datas if not Path(entry[0]).match("*.dist-info/RECORD")]
# QtNetwork is used for local IPC. Its PyInstaller hook can pull these optional
# TLS DLLs from PATH. The updater uses CPython's own libssl-3/libcrypto-3 pair.
qt_openssl_from_path = {"libssl-3-x64.dll", "libcrypto-3-x64.dll"}
for name, source, _ in a.binaries:
    if Path(name).name.lower() in qt_openssl_from_path:
        print(f"Excluding optional Qt OpenSSL dependency {name} from {source}", flush=True)
# Windows 10/11 provide UCRT. Do not collect copies from the builder's PATH.
# Optional plugins can pull in Qt Virtual Keyboard (GPLv3) and Qt PDF.
a.binaries = [
    entry for entry in a.binaries
    # The app uses raster Qt Widgets and does not create OpenGL contexts.
    if Path(entry[0]).name.lower() not in {"ucrtbase.dll", "opengl32sw.dll"}
    and Path(entry[0]).name.lower() not in qt_openssl_from_path
    and not Path(entry[0]).name.lower().startswith("api-ms-win-")
    and not Path(entry[0]).name.lower().startswith(("msvcp140", "vcruntime140", "concrt140"))
    and not Path(entry[0]).name.lower().startswith(
        ("qtvirtualkeyboard", "qt6virtualkeyboard", "qt6qml", "qt6quick", "qpdf", "qt6pdf")
    )
]
# NumPy's Windows wheel uses a private filename for an unmodified MSVC DLL.
# Change just those PE import names in build copies so Windows loads the system CRT.
private_crt = b"msvcp140-a4c2229bdc2a2a630acdc095b4d86008.dll"
for index, (name, source, kind) in enumerate(a.binaries):
    if not name.startswith("numpy\\") or not name.endswith(".pyd"):
        continue
    with pefile.PE(source, fast_load=True) as pe:
        pe.parse_data_directories(directories=[1, 13])
        imports = [
            *getattr(pe, "DIRECTORY_ENTRY_IMPORT", []),
            *getattr(pe, "DIRECTORY_ENTRY_DELAY_IMPORT", []),
        ]
        matches = [entry for entry in imports if entry.dll == private_crt]
        if not matches:
            continue
        for entry in matches:
            name_rva = entry.struct.Name if hasattr(entry.struct, "Name") else entry.struct.szName
            offset = pe.get_offset_from_rva(name_rva)
            pe.set_bytes_at_offset(offset, b"msvcp140.dll".ljust(len(private_crt), b"\0"))
        output = Path(workpath) / "system-crt" / name
        output.parent.mkdir(parents=True, exist_ok=True)
        pe.write(filename=str(output))
    a.binaries[index] = (name, str(output), kind)
with manifest.open("a", encoding="utf-8") as report:
    for name, source, _ in sorted(a.binaries):
        if name.lower().endswith((".dll", ".pyd")):
            with pefile.PE(source, fast_load=True) as pe:
                pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
                fields = getattr(pe, "VS_FIXEDFILEINFO", [])
                file_version = ""
                if fields:
                    high, low = fields[0].FileVersionMS, fields[0].FileVersionLS
                    file_version = f" {high >> 16}.{high & 65535}.{low >> 16}.{low & 65535}"
                report.write(f"{name}{file_version}\n")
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
