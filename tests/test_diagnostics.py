"""Portable tests for the application file log and configuration fixtures."""

import logging
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import main
from core.config_manager import ConfigManager
from core.diagnostics import LOCAL, local_diagnostics

FIXTURES = Path(__file__).parent / "fixtures"
logger = logging.getLogger("core.test")


class DiagnosticsTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / "logs"

    def test_main_records_startup_failure_and_preserves_exit_code(self) -> None:
        with patch("core.diagnostics.get_appdata_dir", return_value=self.directory.parent):
            with patch("main._run_application", return_value=7), self.assertRaises(SystemExit) as exit_info:
                main.main()
            self.assertEqual(exit_info.exception.code, 7)
            path = self.directory / "rms.log"
            self.assertFalse(path.exists())
            with (
                patch("main._run_application", side_effect=RuntimeError("private-startup-value")),
                self.assertRaises(RuntimeError),
            ):
                main.main()
        line = path.read_text(encoding="utf-8")
        self.assertRegex(line, r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} ERROR main:\d+ Application startup")
        self.assertNotIn("private-startup-value", line)

    def test_rotation_bounds_files_and_keeps_latest_event(self) -> None:
        with patch("core.diagnostics.LOG_MAX_BYTES", 384), local_diagnostics(self.directory):
            for _ in range(50):
                logger.warning("Example recurring application failure", extra=LOCAL)
            logger.error("Newest example failure", extra=LOCAL)
        files = sorted(p.name for p in self.directory.iterdir())
        self.assertEqual(files, ["rms.log", "rms.log.1", "rms.log.2"])
        for path in self.directory.iterdir():
            self.assertLessEqual(path.stat().st_size, 384)
        self.assertIn("Newest example failure", (self.directory / "rms.log").read_text(encoding="utf-8"))

    def test_unavailable_directory_and_failed_file_open_allow_normal_exit(self) -> None:
        self.directory.write_text("existing file", encoding="utf-8")
        with local_diagnostics(self.directory):
            logger.warning("Example failure with unavailable directory", extra=LOCAL)
        self.assertEqual(self.directory.read_text(encoding="utf-8"), "existing file")

        self.directory.unlink()
        log_file = self.directory / "rms.log"
        log_file.mkdir(parents=True)
        with local_diagnostics(self.directory):
            logger.warning("Example failure with unavailable file", extra=LOCAL)
        self.assertTrue(log_file.is_dir())

    def test_unapproved_messages_and_exception_details_are_excluded(self) -> None:
        private = (
            "password=fixtureSecret token=fixtureToken",
            "https://www.roblox.com/games/123?privateServerLinkCode=fixtureInvite",
            "key_down fixtureText key_up",
            '{"name":"fixturePrivateProfile"}',
            "data:image/png;base64,fixtureScreen",
        )
        with local_diagnostics(self.directory):
            for value in private:
                logger.warning(value)
                logger.warning("Interpolated application value %s", value, extra=LOCAL)
            try:
                raise ValueError(" ".join(private))
            except ValueError:
                logger.error("Background operation failed", extra=LOCAL, exc_info=True, stack_info=True)
        content = (self.directory / "rms.log").read_text(encoding="utf-8")
        self.assertIn("Background operation failed", content)
        self.assertEqual(len(content.splitlines()), 1)
        for value in (*private, "ValueError", "Traceback", "test_diagnostics.py"):
            self.assertNotIn(value, content)

    def test_unhandled_worker_errors_use_only_fixed_text(self) -> None:
        def fail() -> None:
            raise RuntimeError("private-thread-value")

        with patch("threading.excepthook") as original:
            with local_diagnostics(self.directory):
                worker = threading.Thread(target=fail, name="private-thread-name")
                worker.start()
                worker.join(timeout=3)
                self.assertFalse(worker.is_alive())
            self.assertIs(threading.excepthook, original)
            original.assert_called_once()
        content = (self.directory / "rms.log").read_text(encoding="utf-8")
        self.assertIn("Uncaught background worker error", content)
        self.assertNotIn("private-thread-", content)


class ConfigFixtureTests(unittest.TestCase):
    def test_modern_and_legacy_configuration(self) -> None:
        modern = ConfigManager(FIXTURES / "app-modern.json").load()
        self.assertEqual(modern["anti_afk"]["min_interval"], 30)
        self.assertEqual(modern["hotkeys"]["record"], "ctrl+f6")
        self.assertEqual(modern["app"]["language"], "en")
        self.assertEqual(modern["reconnect"]["place_id"], "123")
        self.assertEqual(modern["autoclicker"]["max_ms"], 80)
        self.assertTrue(modern["app"]["close_to_tray"])

        legacy = ConfigManager(FIXTURES / "app-legacy.json").load()
        self.assertEqual(legacy["anti_afk"]["min_interval"], 0.5)
        self.assertEqual(legacy["anti_afk"]["allowed_keys"], ["a", "space"])
        self.assertFalse(legacy["anti_afk"]["only_roblox"])
        self.assertEqual(legacy["hotkeys"]["record"], "f6")
        self.assertFalse(legacy["reconnect"]["enabled"])

    def test_invalid_configuration_uses_defaults_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            path = directory / "config.json"
            invalid = (FIXTURES / "invalid-json.json").read_bytes()
            path.write_bytes(invalid)
            defaults = ConfigManager(directory / "missing.json").load()
            with local_diagnostics(directory / "logs"):
                self.assertEqual(ConfigManager(path).load(), defaults)
            self.assertEqual(path.read_bytes(), invalid)
            log = (directory / "logs" / "rms.log").read_text(encoding="utf-8")
            self.assertIn("Could not read configuration JSON", log)
            self.assertNotIn('"steps"', log)
