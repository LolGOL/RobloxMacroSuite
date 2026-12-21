"""Regression coverage for the shared legacy and v1 profile fixtures."""

import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import Mock, patch

FIXTURES = Path(__file__).parent / "fixtures"


class ProfileFixtureTests(unittest.TestCase):
    def setUp(self) -> None:
        from core.config_manager import ConfigManager
        from core.profile_manager import ProfileManager

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.profiles = ProfileManager(self.directory / "profiles")
        self.config = ConfigManager(self.directory / "config.json")

    def copy_profile(self, fixture: str) -> Path:
        path = self.profiles.profiles_dir / fixture
        shutil.copyfile(FIXTURES / fixture, path)
        return path

    def make_service(self):
        from backend.service import MacroSuiteService

        return MacroSuiteService(config_manager=self.config, profile_manager=self.profiles)

    def test_legacy_array_loads_without_rewrite_and_imports_as_v1(self) -> None:
        path = self.copy_profile("profile-legacy.json")
        original = path.read_bytes()
        profile = self.profiles.load_profile(path.stem)
        self.assertEqual(profile["version"], 1)
        self.assertEqual(profile["settings"], {})
        self.assertEqual(profile["steps"], json.loads(original))
        move = profile["steps"][2]
        self.assertEqual(self.profiles.get_step_coord_mode(move), "screen_abs")
        self.assertEqual((move["x"], move["y"]), (-40, 60))

        name = self.make_service().import_profile(path)
        self.assertEqual(name, "profile-legacy_2")
        imported = self.profiles.load_profile(name)
        self.assertEqual(imported["steps"], profile["steps"])
        self.assertEqual(path.read_bytes(), original)

    def test_v1_fields_survive_import_save_export_and_rename(self) -> None:
        from core.step_types import SUPPORTED_STEP_TYPES
        from core.vision import base64_to_rgb_array

        path = self.copy_profile("profile-v1.json")
        original = path.read_bytes()
        profile = self.profiles.load_profile(path.stem)
        self.assertEqual(profile, json.loads(original))
        self.assertCountEqual([step["type"] for step in profile["steps"]], SUPPORTED_STEP_TYPES)
        self.assertEqual(self.profiles.get_step_coord_mode(profile["steps"][2]), "window_rel")
        for step in profile["steps"][-2:]:
            self.assertEqual(base64_to_rgb_array(step["template_b64"]).shape, (8, 8, 3))

        svc = self.make_service()
        svc.load_profile(path.stem)
        self.assertEqual(svc.current_profile_name, path.stem)
        svc.save_current_profile()
        self.assertTrue(path.is_file())
        self.assertFalse((path.parent / "synthetic-v1.json").exists())
        path.write_bytes(original)
        name = svc.import_profile(path)
        self.assertEqual(name, "synthetic-v1")
        svc.update_macro_settings(loops=4)
        svc.save_current_profile()
        svc.rename_profile("renamed")
        exported = svc.export_profile(self.directory / "exported.json")
        result = self.profiles.read_profile(exported)
        expected = json.loads(original)
        expected["name"] = "renamed"
        expected["settings"]["loops"] = 4
        self.assertEqual(result, expected)
        self.assertEqual(self.profiles.load_profile("renamed"), expected)
        self.assertEqual(path.read_bytes(), original)

    def test_unknown_step_blocks_playback_and_preserves_opaque_fields(self) -> None:
        from core.diagnostics import local_diagnostics
        from core.i18n import tr

        path = self.copy_profile("profile-unknown-step.json")
        svc = self.make_service()
        status = Mock()
        finished = Mock()
        svc.callbacks.on_status = status
        svc.callbacks.on_playback_finished = finished
        svc.load_profile(path.stem)
        unknown = json.loads(path.read_bytes())["steps"][1]
        log_dir = self.directory / "logs"
        with local_diagnostics(log_dir), patch.object(svc.player, "_run") as run:
            self.assertFalse(svc.start_playback())
        run.assert_not_called()
        finished.assert_not_called()
        status.assert_called_with(tr("player.unsupported_step", index=2))
        content = (log_dir / "rms.log").read_text(encoding="utf-8")
        self.assertIn("a macro step type is unsupported", content)
        self.assertNotIn("future_step", content)
        self.assertNotIn("space", content)
        svc.update_step_delay([1], 1.0)
        svc.scale_delays(2.0)
        self.assertEqual(svc.prune_mouse_moves(), 0)
        svc.save_current_profile()
        self.assertEqual(self.profiles.load_profile(path.stem)["steps"][1], unknown)

    def test_unknown_step_delay_is_read_only_in_the_editor(self) -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication
        from backend.qt_bridge import BackendController
        from ui.tabs.macro_tab import MacroTab

        app = QApplication.instance() or QApplication([])
        path = self.copy_profile("profile-unknown-step.json")
        svc = self.make_service()
        svc.load_profile(path.stem)
        controller = BackendController(service=svc)
        tab = MacroTab(controller, modal=None)
        self.addCleanup(tab.close)
        tab.steps_table.selectRow(1)
        item = tab.steps_table.item(1, 3)
        self.assertFalse(item.flags() & Qt.ItemFlag.ItemIsEditable)
        tab._apply_delay_edit()
        self.assertEqual(item.text(), "—")
        self.assertEqual(svc.steps[1]["delay"], {"unit": "frames", "value": 3})
        app.processEvents()

    def test_unsupported_version_and_invalid_json_do_not_modify_data(self) -> None:
        from core.i18n import tr

        valid = self.copy_profile("profile-legacy.json")
        svc = self.make_service()
        svc.load_profile(valid.stem)
        before_config = self.config.config_path.read_bytes()
        previous_steps = list(svc.steps)
        for fixture, error in (
            ("profile-unknown-version.json", ValueError),
            ("invalid-json.json", json.JSONDecodeError),
        ):
            with self.subTest(fixture=fixture):
                path = self.copy_profile(fixture)
                original = path.read_bytes()
                with self.assertRaises(error) as failed_load:
                    svc.load_profile(path.stem)
                if fixture == "profile-unknown-version.json":
                    self.assertEqual(str(failed_load.exception), tr("svc.unsupported_profile_version"))
                with self.assertRaises(error):
                    svc.import_profile(path, target_name="new")
                with self.assertRaises(error):
                    self.profiles.rename_profile(path.stem, "new")
                with self.assertRaises(error):
                    self.profiles.save_profile(path.stem, [{"type": "wait", "delay": 0}])
                self.assertFalse(self.profiles.profile_exists("new"))
                self.assertEqual(path.read_bytes(), original)
                self.assertEqual(svc.current_profile_name, valid.stem)
                self.assertEqual(svc.steps, previous_steps)
                self.assertEqual(self.config.config_path.read_bytes(), before_config)

    def test_missing_version_is_v1_and_unrecognized_explicit_versions_are_rejected(self) -> None:
        path = self.directory / "example.json"
        for version in (None, True, 1.5, [], "bad_ver"):
            with self.subTest(version=version):
                path.write_text(json.dumps({"steps": [], "version": version}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.profiles.read_profile(path)
        for payload in ({"steps": []}, {"steps": [], "version": "1"}, {"steps": [], "version": 1.0}):
            path.write_text(json.dumps(payload), encoding="utf-8")
            self.assertEqual(self.profiles.read_profile(path)["version"], 1)

    def test_failed_atomic_profile_write_keeps_original(self) -> None:
        path = self.copy_profile("profile-v1.json")
        original = path.read_bytes()
        with patch("core.profile_manager.os.replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.profiles.save_profile(path.stem, [{"type": "wait", "delay": 0}])
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(list(path.parent.iterdir()), [path])

    def test_initial_activation_preserves_corrupt_configuration(self) -> None:
        valid = self.copy_profile("profile-legacy.json")
        invalid = (FIXTURES / "invalid-json.json").read_bytes()
        self.config.config_path.write_bytes(invalid)
        svc = self.make_service()
        self.assertEqual(svc.load_initial_profile(), valid.stem)
        self.assertEqual(self.config.config_path.read_bytes(), invalid)

    def test_watchdog_diagnostics_exclude_private_launch_uri(self) -> None:
        from backend import reconnect_watchdog
        from core.diagnostics import local_diagnostics

        launch_uri = "roblox://placeId=123&linkCode=fixtureInvite"
        watchdog = reconnect_watchdog.ReconnectWatchdog(dict, lambda: 0.0, crash_relaunch_delay_sec=0)
        logs = self.directory / "logs"
        with (
            local_diagnostics(logs),
            patch.object(reconnect_watchdog.os, "startfile", create=True, side_effect=OSError(launch_uri)),
            patch.object(reconnect_watchdog.roblox_detector, "get_roblox_state",
                         return_value=reconnect_watchdog.RobloxState.NOT_RUNNING),
            patch.object(watchdog._log_watcher, "poll_disconnect_reason", return_value=None),
        ):
            watchdog._perform_reconnect({}, "fixture private disconnect reason", is_crash=True, launch_uri=launch_uri)
        content = (logs / "rms.log").read_text(encoding="utf-8")
        self.assertIn("Watchdog recovery failed", content)
        self.assertNotIn("fixtureInvite", content)
        self.assertNotIn("fixture private disconnect reason", content)
