"""Update handoff regressions and Windows-only installer filesystem tests."""

from __future__ import annotations

import base64
import ctypes
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest import mock

from core import windows_update as installer
from core.updater import STAGED_EXE_FILENAME, STAGING_PREFIX, TARGET_ASSET_NAME, VerifiedUpdate


class UpdateFixture(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve() / "Обновление [test] 100% & (a)! ^ '"
        self.directory.mkdir()
        self.current = self.directory / TARGET_ASSET_NAME
        self.current.write_bytes(b"MZ synthetic previous version")

    def make_stage(self) -> VerifiedUpdate:
        stage = self.directory / (STAGING_PREFIX + "fixture")
        stage.mkdir()
        path = stage / STAGED_EXE_FILENAME
        data = b"MZ synthetic replacement that cannot run as an executable"
        path.write_bytes(data)
        return VerifiedUpdate(path, hashlib.sha256(data).hexdigest())


class UpdateHandoffTests(UpdateFixture):
    def setUp(self) -> None:
        super().setUp()
        self.enterContext(mock.patch.object(sys, "executable", str(self.current)))
        self.enterContext(mock.patch.object(sys, "frozen", True, create=True))
        self.enterContext(mock.patch.object(sys, "platform", "win32"))
        self.enterContext(mock.patch.object(installer, "_system_directory", return_value=self.directory))

    def test_source_mode_keeps_current_executable(self) -> None:
        update = self.make_stage()
        with mock.patch.object(sys, "frozen", False), mock.patch.object(installer, "_launch_installer") as launch:
            with self.assertRaises(OSError):
                installer.apply_windows_update_and_restart(update)
        launch.assert_not_called()
        self.assertEqual(self.current.read_bytes(), b"MZ synthetic previous version")
        self.assertFalse(update.path.parent.exists())

    def test_runtime_missing_or_not_loadable_does_not_launch_installer(self) -> None:
        for registered in (False, True):
            with self.subTest(registered=registered):
                update = self.make_stage()
                with (
                    mock.patch.object(installer, "_runtime_registered", return_value=registered),
                    mock.patch.object(installer, "_can_load_system_runtime", return_value=False) as load,
                    mock.patch.object(installer, "_launch_installer") as launch,
                    self.assertRaises(installer.MissingRuntimeError) as error,
                ):
                    installer.apply_windows_update_and_restart(update)
                self.assertIn(installer.VC_RUNTIME_URL, str(error.exception))
                self.assertEqual(load.call_count, int(registered))
                launch.assert_not_called()
                self.assertEqual(self.current.read_bytes(), b"MZ synthetic previous version")
                self.assertFalse(update.path.parent.exists())

    def test_missing_or_invalid_stage_keeps_current_executable(self) -> None:
        staged = self.make_stage()
        staged.path.unlink()
        for update in (staged, VerifiedUpdate(self.current, staged.sha256)):
            with (
                self.subTest(path=update.path),
                mock.patch.object(installer, "_runtime_registered") as runtime,
                self.assertRaises(OSError),
            ):
                installer.apply_windows_update_and_restart(update)
            runtime.assert_not_called()
            self.assertEqual(self.current.read_bytes(), b"MZ synthetic previous version")
        self.assertFalse(staged.path.parent.exists())

    def test_failed_handoff_cleans_stage_and_allows_retry(self) -> None:
        stage = self.make_stage()
        with (
            mock.patch.object(installer, "_runtime_registered", return_value=True),
            mock.patch.object(installer, "_can_load_system_runtime", return_value=True),
            mock.patch.object(installer, "_launch_installer", side_effect=[PermissionError("denied"), None]) as launch,
        ):
            with self.assertRaisesRegex(PermissionError, "denied"):
                installer.apply_windows_update_and_restart(stage)
            self.assertFalse(stage.path.parent.exists())
            self.assertEqual(self.current.read_bytes(), b"MZ synthetic previous version")

            retry = self.make_stage()
            installer.apply_windows_update_and_restart(retry)

        self.assertEqual(launch.call_args.args, (self.directory, self.current, retry, os.getpid()))
        self.assertTrue(retry.path.is_file())
        self.assertEqual(self.current.read_bytes(), b"MZ synthetic previous version")

    def test_handoff_passes_paths_as_data_and_resets_onefile_environment(self) -> None:
        update = self.make_stage()
        unpack_dir = self.directory / "_MEIexample"
        external = str(self.directory / "other")
        set_directory = mock.Mock(return_value=True)
        kernel32 = SimpleNamespace(SetDllDirectoryW=set_directory)
        with (
            mock.patch.object(sys, "_MEIPASS", str(unpack_dir), create=True),
            mock.patch.object(ctypes, "windll", SimpleNamespace(kernel32=kernel32), create=True),
            mock.patch.object(subprocess, "CREATE_NO_WINDOW", 0x08000000, create=True),
            mock.patch.dict(os.environ, {
                "PATH": os.pathsep.join((str(unpack_dir), str(unpack_dir / "PySide6"), external)),
                "_PYI_ARCHIVE_FILE": str(self.current),
                "_MEIPASS2": str(unpack_dir),
            }),
            mock.patch.object(subprocess, "Popen") as popen,
        ):
            installer._launch_installer(self.directory, self.current, update, 4242)

        (argv,), kwargs = popen.call_args
        self.assertEqual(Path(argv[0]), self.directory / "WindowsPowerShell" / "v1.0" / "powershell.exe")
        self.assertEqual(argv[1:-1], ["-NoLogo", "-NoProfile", "-NonInteractive", "-EncodedCommand"])
        script = base64.b64decode(argv[-1]).decode("utf-16-le")
        self.assertEqual(script, installer._INSTALL_SCRIPT)
        self.assertNotIn(str(self.directory), script)
        env = kwargs["env"]
        self.assertEqual(env["RMS_UPDATE_CURRENT"], str(self.current))
        self.assertEqual(env["RMS_UPDATE_STAGED"], str(update.path))
        self.assertEqual(env["RMS_UPDATE_SHA256"], update.sha256)
        self.assertEqual(env["RMS_UPDATE_PARENT"], "4242")
        self.assertEqual(env["PATH"], external)
        self.assertEqual(env["PYINSTALLER_RESET_ENVIRONMENT"], "1")
        self.assertNotIn("_PYI_ARCHIVE_FILE", env)
        self.assertNotIn("_MEIPASS2", env)
        self.assertEqual(set_directory.call_args_list, [mock.call(None), mock.call(str(unpack_dir))])
        self.assertIn("Preparing", installer.update_log_path().read_text(encoding="utf-8"))


class RuntimeProbeTests(unittest.TestCase):
    def test_registry_requires_installed_x64_package_with_supported_version(self) -> None:
        registry = SimpleNamespace(
            HKEY_LOCAL_MACHINE=1,
            KEY_QUERY_VALUE=2,
            KEY_WOW64_32KEY=4,
            KEY_WOW64_64KEY=8,
            REG_DWORD=4,
            REG_SZ=1,
            OpenKey=mock.MagicMock(),
            QueryValueEx=mock.Mock(),
        )
        for installed, version, expected in (
            (1, "v14.44.35211.0", True),
            (1, "14.50.1.0", True),
            (1, "v14.42.34438.0", False),
            (1, "not a runtime version", False),
            (0, "v14.50.1.0", False),
        ):
            with self.subTest(installed=installed, version=version):
                registry.QueryValueEx.side_effect = (
                    lambda _key, name: (installed, registry.REG_DWORD)
                    if name == "Installed" else (version, registry.REG_SZ)
                )
                registry.OpenKey.reset_mock()
                with mock.patch.dict(sys.modules, {"winreg": registry}):
                    self.assertEqual(installer._runtime_registered(), expected)
                for call in registry.OpenKey.call_args_list:
                    self.assertEqual(call.args[0], registry.HKEY_LOCAL_MACHINE)
                    self.assertTrue(call.args[1].endswith(r"\Runtimes\x64"))

    def test_required_dll_load_uses_system_directory_and_rejects_broken_dll(self) -> None:
        with TemporaryDirectory() as tmp:
            system_dir = Path(tmp)
            free_library = mock.Mock()
            kernel32 = SimpleNamespace(FreeLibrary=free_library)
            with (
                mock.patch.object(ctypes, "windll", SimpleNamespace(kernel32=kernel32), create=True),
                mock.patch.object(ctypes, "WinDLL", create=True) as load,
                self.assertLogs("core.windows_update", level="WARNING"),
            ):
                load.side_effect = [SimpleNamespace(_handle=52), OSError("load failed")]
                self.assertFalse(installer._can_load_system_runtime(system_dir))

        self.assertEqual(load.call_args_list, [
            mock.call(str(system_dir / "vcruntime140.dll"), winmode=0x800),
            mock.call(str(system_dir / "vcruntime140_1.dll"), winmode=0x800),
        ])
        free_library.assert_called_once_with(52)


@unittest.skipUnless(sys.platform == "win32", "requires Windows PowerShell and Win32 file replacement")
class WindowsInstallerTests(UpdateFixture):
    def run_installer(self, update: VerifiedUpdate) -> str:
        # Wait on an exited fixture process so the helper can proceed while the test observes it.
        with subprocess.Popen(
            [sys.executable, "-c", "pass"],
            creationflags=subprocess.CREATE_NO_WINDOW,
        ) as old_process:
            self.assertEqual(old_process.wait(timeout=10), 0)
            with installer._launch_installer(
                installer._system_directory(), self.current, update, old_process.pid,
            ) as helper:
                try:
                    result = helper.wait(timeout=50)
                except subprocess.TimeoutExpired:
                    helper.kill()
                    raise
        log = installer.update_log_path(self.current).read_text(encoding="utf-8", errors="replace")
        self.assertEqual(result, 1, log)
        return log

    def test_missing_and_modified_stage_leave_old_file_in_place(self) -> None:
        for missing in (False, True):
            with self.subTest(missing=missing):
                stage = self.make_stage()
                if missing:
                    stage.path.unlink()
                else:
                    stage.path.write_bytes(b"MZ modified after download")
                log = self.run_installer(stage)
                self.assertIn("staged EXE is missing" if missing else "SHA-256 no longer matches", log)
                self.assertEqual(self.current.read_bytes(), b"MZ synthetic previous version")
                self.assertFalse(stage.path.parent.exists())

    def test_replacement_denied_then_retry_restores_after_launch_failure(self) -> None:
        previous = self.directory / "RobloxMacroSuite.previous.exe"
        previous.write_bytes(b"existing recovery copy")
        stage = self.make_stage()
        # CRT file opening allows sharing reads and writes, but denies delete/rename.
        with self.current.open("rb"):
            log = self.run_installer(stage)
        self.assertIn("Replacement attempt 5", log)
        self.assertEqual(self.current.read_bytes(), b"MZ synthetic previous version")
        self.assertFalse(stage.path.parent.exists())

        retry = self.make_stage()
        log = self.run_installer(retry)
        self.assertIn("Previous EXE is available at", log)
        self.assertNotIn("Replacement attempt", log)
        self.assertEqual(self.current.read_bytes(), b"MZ synthetic previous version")
        self.assertEqual(previous.read_bytes(), b"existing recovery copy")
        self.assertFalse(retry.path.parent.exists())
