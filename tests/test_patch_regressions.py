"""Regression tests for input release and update integrity."""

from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from core.i18n import tr
from core.player import MacroPlayer
from core.updater import (
    STAGED_EXE_FILENAME,
    TARGET_ASSET_NAME,
    UpdateDownloadWorker,
    build_update_batch_script,
    parse_github_release,
)


class AlwaysOnTopTests(unittest.TestCase):
    def test_windows_pin_preserves_window_handle_and_visibility(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication, QMainWindow

        from ui.app import RobloxMacroApp

        class Window(RobloxMacroApp):
            def __init__(self) -> None:
                QMainWindow.__init__(self)
                self.titlebar = mock.Mock()
                self._has_shown = False

        app = QApplication.instance() or QApplication([])
        window = Window()
        try:
            window._apply_always_on_top(True)
            self.assertTrue(window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
            window.show()
            hwnd = int(window.winId())
            with (
                mock.patch("core.win_input.user32.SetWindowPos", return_value=True) as set_position,
                mock.patch.object(window, "setWindowFlag", wraps=window.setWindowFlag) as set_flag,
                mock.patch.object(window, "show", wraps=window.show) as show,
            ):
                window._apply_always_on_top(False)
                window._apply_always_on_top(True)
                self.assertTrue(window.isVisible())
                self.assertEqual(int(window.winId()), hwnd)
                window.hide()
                window._apply_always_on_top(False)
                self.assertFalse(window.isVisible())
                self.assertEqual(int(window.winId()), hwnd)
                self.assertEqual(set_position.call_args_list, [
                    mock.call(hwnd, -2, 0, 0, 0, 0, 0x0013),
                    mock.call(hwnd, -1, 0, 0, 0, 0, 0x0013),
                    mock.call(hwnd, -2, 0, 0, 0, 0, 0x0013),
                ])
                set_flag.assert_not_called()
                show.assert_not_called()
        finally:
            window.hide()
            window.deleteLater()
            app.processEvents()


class InputReleaseTests(unittest.TestCase):
    def test_stop_retries_failed_key_and_mouse_release(self) -> None:
        player = MacroPlayer()
        with (
            mock.patch("core.win_input.key_down", return_value=True),
            mock.patch("core.win_input.mouse_down", return_value=True),
            mock.patch("core.win_input.key_up", side_effect=[False, False, True]) as key_up,
            mock.patch("core.win_input.mouse_up", side_effect=[False, False, True]) as mouse_up,
        ):
            self.assertTrue(player._execute_step({"type": "key_down", "key": "w", "scan_code": 17}))
            self.assertTrue(player._execute_step({"type": "mouse_down", "button": "right"}))
            self.assertFalse(player._execute_step({"type": "key_up", "key": "w", "scan_code": 17}))
            self.assertFalse(player._execute_step({"type": "mouse_up", "button": "right"}))
            self.assertIn("w", player._held_keys)
            self.assertIn("right", player._held_buttons)

            with self.assertLogs("core.player", level="WARNING"):
                player.stop()
            self.assertIn("w", player._held_keys)
            self.assertIn("right", player._held_buttons)

            player.stop()
            self.assertEqual(player._held_keys, {})
            self.assertEqual(player._held_buttons, set())
            self.assertEqual(key_up.call_count, 3)
            self.assertEqual(mouse_up.call_count, 3)
            key_up.assert_called_with(key_name="w", scan_code=17, extended=None, vk=None)
            mouse_up.assert_called_with(button="right")

    def test_step_exception_retries_both_held_inputs(self) -> None:
        player = MacroPlayer()
        held_by_step: dict[int, tuple[set[str], set[str]]] = {}

        def record_held(step: int, _cycle: int) -> None:
            held_by_step[step] = (set(player._held_keys), set(player._held_buttons))

        player.on_step = record_held
        steps = [
            {"type": "key_down", "key": "w"},
            {"type": "mouse_down", "button": "right"},
            {"type": "key_up", "key": "w"},
            {"type": "mouse_up", "button": "right"},
            {"type": "wait", "delay": "malformed"},
            {"type": "wait"},
        ]
        with (
            mock.patch("core.win_input.key_down", return_value=True),
            mock.patch("core.win_input.mouse_down", return_value=True),
            mock.patch("core.win_input.key_up", side_effect=[False, True]) as key_up,
            mock.patch("core.win_input.mouse_up", side_effect=[False, True]) as mouse_up,
            self.assertLogs("core.player", level="WARNING"),
        ):
            player._run(steps, 1, False, 1.0, False, False)

        self.assertEqual(held_by_step[3], ({"w"}, {"right"}))
        self.assertEqual(held_by_step[5], (set(), set()))
        self.assertEqual(key_up.call_count, 2)
        self.assertEqual(mouse_up.call_count, 2)


class UpdateRestartTests(unittest.TestCase):
    def test_batch_starts_new_onefile_instance_with_reset_environment(self) -> None:
        install_dir = Path("release folder")
        current_exe = install_dir / TARGET_ASSET_NAME
        script = build_update_batch_script(current_exe, install_dir / STAGED_EXE_FILENAME, pid=4242)
        commands = script.splitlines()
        launch = commands.index(":_launch")

        self.assertIn("setlocal", commands[:launch])
        self.assertEqual(commands[launch + 1 : commands.index(":_cleanup")], [
            f'cd /d "{install_dir}"',
            'set "PYINSTALLER_RESET_ENVIRONMENT=1"',
            'set "_PYI_ARCHIVE_FILE="',
            'set "_MEIPASS2="',
            f'start "" "{current_exe}"',
        ])


class UpdateIntegrityTests(unittest.TestCase):
    _payload = b"MZ" + b"\0" * 65536
    _url = f"https://github.com/example/repo/releases/download/v2/{TARGET_ASSET_NAME}"

    @staticmethod
    def _response(payload: bytes) -> mock.MagicMock:
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.headers = {"Content-Length": str(len(payload))}
        response.read.side_effect = io.BytesIO(payload).read
        return response

    def _worker(
        self, target: str, *, url: str = _url, digest: str | None = None, checksum_url: str | None = None,
    ) -> tuple[UpdateDownloadWorker, list[str], list[str]]:
        worker = UpdateDownloadWorker(
            url, target_dir=target, min_size_bytes=2, expected_size=len(self._payload),
            asset_digest=digest, checksum_url=checksum_url,
        )
        finished: list[str] = []
        failed: list[str] = []
        worker.download_finished.connect(finished.append)
        worker.download_failed.connect(failed.append)
        return worker, finished, failed

    def test_rejects_http_before_download(self) -> None:
        with TemporaryDirectory() as target, mock.patch("core.updater._HTTPS_OPENER.open") as open_url:
            worker, finished, failed = self._worker(target, url=self._url.replace("https:", "http:"))
            worker.run()
            open_url.assert_not_called()
            self.assertEqual(failed, [tr("set.upd_invalid_url")])
            self.assertEqual(finished, [])
            self.assertFalse((Path(target) / STAGED_EXE_FILENAME).exists())

    def test_rejects_redirect_to_http(self) -> None:
        from urllib.request import Request

        from core.updater import _HTTPSRedirectHandler

        with mock.patch("urllib.request.HTTPRedirectHandler.redirect_request") as follow_redirect:
            response = io.BytesIO()
            with self.assertRaisesRegex(ValueError, tr("set.upd_invalid_url")):
                _HTTPSRedirectHandler().redirect_request(
                    Request(self._url), response, 302, "Found", {}, "http://release-assets.githubusercontent.com/a"
                )
            follow_redirect.assert_not_called()
            self.assertTrue(response.closed)

    def test_verifies_github_digest(self) -> None:
        digest = f"sha256:{hashlib.sha256(self._payload).hexdigest()}"
        info = parse_github_release({"tag_name": "v2", "assets": [
            {"name": TARGET_ASSET_NAME, "browser_download_url": self._url, "digest": digest},
            {"name": f"{TARGET_ASSET_NAME}.sha256", "browser_download_url": f"{self._url}.sha256"},
        ]})
        self.assertEqual(info.asset_digest, digest)
        self.assertIsNone(info.checksum_url)
        with TemporaryDirectory() as target, mock.patch(
            "core.updater._HTTPS_OPENER.open", return_value=self._response(self._payload)
        ) as open_url:
            worker, finished, failed = self._worker(target, url=info.download_url, digest=info.asset_digest)
            worker.run()
            self.assertEqual(failed, [])
            staged = Path(target) / STAGED_EXE_FILENAME
            self.assertEqual(finished, [str(staged)])
            self.assertEqual(staged.read_bytes(), self._payload)
            open_url.assert_called_once()

    def test_rejects_wrong_or_malformed_digest(self) -> None:
        for digest in (f"sha256:{'0' * 64}", "sha256:invalid"):
            with self.subTest(digest=digest), TemporaryDirectory() as target, mock.patch(
                "core.updater._HTTPS_OPENER.open", return_value=self._response(self._payload)
            ):
                worker, finished, failed = self._worker(target, digest=digest)
                worker.run()
                self.assertEqual(failed, [tr("set.upd_bad_checksum")])
                self.assertEqual(finished, [])
                self.assertFalse((Path(target) / STAGED_EXE_FILENAME).exists())

    def test_verifies_checksum_asset_when_digest_is_missing(self) -> None:
        checksum_url = f"{self._url}.sha256"
        info = parse_github_release({"tag_name": "v2", "assets": [
            {"name": TARGET_ASSET_NAME, "browser_download_url": self._url},
            {"name": f"{TARGET_ASSET_NAME}.sha256", "browser_download_url": checksum_url},
        ]})
        self.assertIsNone(info.asset_digest)
        self.assertEqual(info.checksum_url, checksum_url)
        valid_sha256 = hashlib.sha256(self._payload).hexdigest().upper()
        for checksum, valid in ((valid_sha256, True), ("0" * 64, False), ("invalid", False)):
            with self.subTest(checksum=checksum), TemporaryDirectory() as target:
                worker, finished, failed = self._worker(target, checksum_url=info.checksum_url)
                checksum_file = f"{checksum}  {TARGET_ASSET_NAME}\r\n".encode("ascii")
                with mock.patch("core.updater._HTTPS_OPENER.open", side_effect=[
                    self._response(checksum_file), self._response(self._payload),
                ]) as open_url:
                    worker.run()
                urls = [call.args[0].full_url for call in open_url.call_args_list]
                self.assertEqual(urls[0], checksum_url)
                self.assertEqual(bool(finished), valid)
                self.assertEqual(failed, [] if valid else [tr("set.upd_bad_checksum")])
                self.assertEqual((Path(target) / STAGED_EXE_FILENAME).exists(), valid)

    def test_checks_size_and_mz_for_legacy_release(self) -> None:
        for payload, valid in ((self._payload, True), (b"NO" + self._payload[2:], False), (b"MZsmall", False)):
            with self.subTest(size=len(payload), header=payload[:2]), TemporaryDirectory() as target:
                worker, finished, failed = self._worker(target)
                with (
                    mock.patch("core.updater._HTTPS_OPENER.open", return_value=self._response(payload)),
                    self.assertLogs("core.updater", level="WARNING") as logs,
                ):
                    worker.run()
                self.assertIn("no SHA-256 checksum", logs.output[0])
                self.assertEqual(bool(finished), valid)
                self.assertEqual(bool(failed), not valid)
                self.assertEqual((Path(target) / STAGED_EXE_FILENAME).exists(), valid)
