"""Regression tests for input release and update integrity."""

from __future__ import annotations

import hashlib
from http.client import IncompleteRead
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
    VerifiedUpdate,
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
            self.assertTrue(player._inputs.has_inputs(player._stop_event))

            with self.assertLogs("core.input_ownership", level="WARNING"):
                player.stop()
            self.assertTrue(player._inputs.has_inputs(player._stop_event))

            player.stop()
            self.assertFalse(player._inputs.has_inputs(player._stop_event))
            self.assertEqual(key_up.call_count, 3)
            self.assertEqual(mouse_up.call_count, 3)
            key_up.assert_called_with(key_name="w", scan_code=17, extended=None, vk=None)
            mouse_up.assert_called_with(button="right")

    def test_step_exception_retries_both_held_inputs(self) -> None:
        player = MacroPlayer()
        held_by_step: dict[int, bool] = {}

        def record_held(step: int, _cycle: int) -> None:
            held_by_step[step] = player._inputs.has_inputs(player._stop_event)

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

        self.assertTrue(held_by_step[3])
        self.assertFalse(held_by_step[5])
        self.assertEqual(key_up.call_count, 2)
        self.assertEqual(mouse_up.call_count, 2)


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
    ) -> tuple[UpdateDownloadWorker, list[VerifiedUpdate], list[str]]:
        worker = UpdateDownloadWorker(
            url, target_dir=target, min_size_bytes=2, expected_size=len(self._payload),
            asset_digest=digest, checksum_url=checksum_url,
        )
        finished: list[VerifiedUpdate] = []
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
            self.assertEqual(list(Path(target).iterdir()), [])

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
            self.assertEqual(len(finished), 1)
            update = finished[0]
            self.assertEqual(update.path.name, STAGED_EXE_FILENAME)
            self.assertEqual(update.path.parent.parent, Path(target))
            self.assertEqual(update.path.read_bytes(), self._payload)
            self.assertEqual(update.sha256, digest.removeprefix("sha256:"))
            open_url.assert_called_once()

    def test_rejects_wrong_or_malformed_digest(self) -> None:
        valid_checksum = hashlib.sha256(self._payload).hexdigest()
        for digest in (f"sha256:{'0' * 64}", "sha256:invalid", f"ſha256:{valid_checksum}"):
            with self.subTest(digest=digest), TemporaryDirectory() as target, mock.patch(
                "core.updater._HTTPS_OPENER.open", return_value=self._response(self._payload)
            ):
                worker, finished, failed = self._worker(target, digest=digest)
                worker.run()
                self.assertEqual(failed, [tr("set.upd_bad_checksum")])
                self.assertEqual(finished, [])
                self.assertEqual(list(Path(target).iterdir()), [])

    def test_verifies_checksum_asset_when_digest_is_missing(self) -> None:
        checksum_url = f"{self._url}.sha256"
        info = parse_github_release({"tag_name": "v2", "assets": [
            {"name": TARGET_ASSET_NAME, "browser_download_url": self._url},
            {"name": f"{TARGET_ASSET_NAME}.sha256", "browser_download_url": checksum_url},
        ]})
        self.assertIsNone(info.asset_digest)
        self.assertEqual(info.checksum_url, checksum_url)
        valid_sha256 = hashlib.sha256(self._payload).hexdigest().upper()
        for checksum_file, valid in (
            (f"{valid_sha256}  {TARGET_ASSET_NAME}\r\n".encode("ascii"), True),
            (f"{valid_sha256} *{TARGET_ASSET_NAME}\n".encode("ascii"), True),
            (valid_sha256.encode("ascii"), True),
            (f"{'0' * 64}  {TARGET_ASSET_NAME}".encode("ascii"), False),
            (f"{valid_sha256}  wrong.exe".encode("ascii"), False),
            (b"invalid", False),
            (f"{valid_sha256}\n{valid_sha256}".encode("ascii"), False),
            (b" " * 1024 + valid_sha256.encode("ascii"), False),
        ):
            with self.subTest(checksum_file=checksum_file[:100]), TemporaryDirectory() as target:
                worker, finished, failed = self._worker(target, checksum_url=info.checksum_url)
                with mock.patch("core.updater._HTTPS_OPENER.open", side_effect=[
                    self._response(checksum_file), self._response(self._payload),
                ]) as open_url:
                    worker.run()
                urls = [call.args[0].full_url for call in open_url.call_args_list]
                self.assertEqual(urls[0], checksum_url)
                self.assertEqual(bool(finished), valid)
                self.assertEqual(failed, [] if valid else [tr("set.upd_bad_checksum")])
                self.assertEqual(bool(list(Path(target).iterdir())), valid)

    def test_requires_checksum_before_staging_or_downloading(self) -> None:
        with TemporaryDirectory() as target, mock.patch("core.updater._HTTPS_OPENER.open") as open_url:
            worker, finished, failed = self._worker(target)
            worker.run()
            open_url.assert_not_called()
            self.assertEqual(finished, [])
            self.assertEqual(failed, [tr("set.upd_missing_checksum")])
            self.assertEqual(list(Path(target).iterdir()), [])

    def test_invalid_digest_does_not_fall_back_to_checksum_asset(self) -> None:
        info = parse_github_release({"tag_name": "v2", "assets": [
            {"name": TARGET_ASSET_NAME, "browser_download_url": self._url, "digest": ""},
            {"name": f"{TARGET_ASSET_NAME}.sha256", "browser_download_url": f"{self._url}.sha256"},
        ]})
        with TemporaryDirectory() as target, mock.patch("core.updater._HTTPS_OPENER.open") as open_url:
            worker, finished, failed = self._worker(target, digest=info.asset_digest, checksum_url=info.checksum_url)
            worker.run()
            open_url.assert_not_called()
            self.assertEqual(failed, [tr("set.upd_bad_checksum")])
            self.assertEqual(finished, [])
            self.assertEqual(list(Path(target).iterdir()), [])

    def test_rejects_non_https_and_incomplete_checksum_responses(self) -> None:
        for https in (False, True):
            with self.subTest(https=https), TemporaryDirectory() as target:
                checksum_url = f"{self._url}.sha256"
                if not https:
                    checksum_url = checksum_url.replace("https:", "http:")
                worker, finished, failed = self._worker(target, checksum_url=checksum_url)
                data = hashlib.sha256(self._payload).hexdigest().encode("ascii")
                response = self._response(data)
                response.headers["Content-Length"] = str(len(data) + 12)
                with mock.patch("core.updater._HTTPS_OPENER.open", return_value=response) as open_url:
                    worker.run()
                self.assertEqual(open_url.call_count, int(https))
                expected = "set.upd_bad_checksum" if https else "set.upd_invalid_url"
                self.assertEqual(failed, [tr(expected)])
                self.assertEqual(finished, [])
                self.assertEqual(list(Path(target).iterdir()), [])

    def test_corrupt_payload_and_stream_size_limit_still_apply(self) -> None:
        cases = (
            (b"NO" + self._payload[2:], len(self._payload), {}, "set.upd_bad_payload"),
            (self._payload, len(self._payload) - 1, {}, "set.upd_too_large"),
            (self._payload, len(self._payload) + 1, {"Content-Length": "999999"}, "set.upd_too_large"),
        )
        for data, max_size, headers, error in cases:
            with self.subTest(error=error, headers=headers), TemporaryDirectory() as target:
                worker = UpdateDownloadWorker(
                    self._url, target_dir=target, min_size_bytes=2, max_size_bytes=max_size,
                    asset_digest=f"sha256:{hashlib.sha256(data).hexdigest()}",
                )
                response = self._response(data)
                response.headers = headers
                finished, failed = [], []
                worker.download_finished.connect(finished.append)
                worker.download_failed.connect(failed.append)
                with mock.patch("core.updater._HTTPS_OPENER.open", return_value=response):
                    worker.run()
                self.assertEqual(finished, [])
                self.assertEqual(failed, [tr(error)])
                self.assertEqual(list(Path(target).iterdir()), [])

    def test_incomplete_http_read_cleans_partial_stage(self) -> None:
        digest = f"sha256:{hashlib.sha256(self._payload).hexdigest()}"
        with TemporaryDirectory() as target:
            worker, finished, failed = self._worker(target, digest=digest)
            response = self._response(self._payload)
            response.read.side_effect = [self._payload[:4], IncompleteRead(b"partial", 100)]
            with mock.patch("core.updater._HTTPS_OPENER.open", return_value=response):
                worker.run()
            self.assertEqual(finished, [])
            self.assertIn("IncompleteRead", failed[0])
            self.assertEqual(list(Path(target).iterdir()), [])

    def test_cancel_cleans_partial_stage_without_publishing_failure(self) -> None:
        digest = f"sha256:{hashlib.sha256(self._payload).hexdigest()}"
        with TemporaryDirectory() as target:
            worker, finished, failed = self._worker(target, digest=digest)
            response = self._response(self._payload)

            def cancel_read(_limit: int) -> bytes:
                worker.cancel()
                return self._payload[:4]

            response.read.side_effect = cancel_read
            with (
                mock.patch("core.updater._HTTPS_OPENER.open", return_value=response),
                mock.patch.object(worker, "requestInterruption") as request,
                mock.patch.object(worker, "isInterruptionRequested", side_effect=lambda: request.called),
            ):
                worker.run()
            response.close.assert_called_once()
            self.assertEqual(finished, [])
            self.assertEqual(failed, [])
            self.assertEqual(list(Path(target).iterdir()), [])

    def test_cancel_after_download_disposes_unclaimed_stage_only(self) -> None:
        digest = f"sha256:{hashlib.sha256(self._payload).hexdigest()}"
        for claimed in (False, True):
            with self.subTest(claimed=claimed), TemporaryDirectory() as target:
                worker, finished, failed = self._worker(target, digest=digest)
                with mock.patch("core.updater._HTTPS_OPENER.open", return_value=self._response(self._payload)):
                    worker.run()
                self.assertEqual(failed, [])
                update = finished[0]
                if claimed:
                    self.assertTrue(worker.take_verified_update(update))
                worker.cancel()
                self.assertEqual(update.path.exists(), claimed)
                self.assertFalse(worker.take_verified_update(update))

    def test_staging_error_leaves_current_file_and_allows_retry(self) -> None:
        digest = f"sha256:{hashlib.sha256(self._payload).hexdigest()}"
        with TemporaryDirectory() as target:
            current = Path(target) / TARGET_ASSET_NAME
            current.write_bytes(b"old executable")
            worker, finished, failed = self._worker(target, digest=digest)
            with (
                mock.patch("core.updater.tempfile.mkdtemp", side_effect=PermissionError("denied")),
                mock.patch("core.updater._HTTPS_OPENER.open") as open_url,
            ):
                worker.run()
                open_url.assert_not_called()
            self.assertEqual(finished, [])
            self.assertEqual(failed, [tr("set.upd_stage_failed", err="denied")])
            self.assertEqual(list(Path(target).iterdir()), [current])
            worker, finished, failed = self._worker(target, digest=digest)
            with mock.patch("core.updater._HTTPS_OPENER.open", return_value=self._response(self._payload)):
                worker.run()
            self.assertEqual(failed, [])
            self.assertEqual(finished[0].path.read_bytes(), self._payload)
            self.assertEqual(current.read_bytes(), b"old executable")
