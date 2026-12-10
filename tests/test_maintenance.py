import importlib.util
import fcntl
from datetime import datetime
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

SCRIPT = Path(__file__).resolve().parents[1] / "config/nightly-maintenance/maintenance.py"
SPEC = importlib.util.spec_from_file_location("maintenance", SCRIPT)
maintenance = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(maintenance)


class MaintenanceTests(unittest.TestCase):
    def test_live_backup_lock_is_detected_and_released(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            lock = home / ".local/state/machine-backup/backup.lock"
            lock.parent.mkdir(parents=True)
            lock.touch()
            with patch.object(maintenance.Path, "home", return_value=home):
                self.assertFalse(maintenance.backup_running())
                with lock.open("a") as handle:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    self.assertTrue(maintenance.backup_running())
                self.assertFalse(maintenance.backup_running())

    def test_skip_applies_only_to_selected_local_day(self):
        zone = ZoneInfo("Europe/Berlin")
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            maintenance.skip_today(directory, datetime(2026, 12, 11, 1, 55, tzinfo=zone))
            self.assertTrue(maintenance.should_skip(directory, datetime(2026, 12, 11, 2, tzinfo=zone)))
            self.assertFalse(maintenance.should_skip(directory, datetime(2026, 12, 12, 2, tzinfo=zone)))

    def test_failure_survives_reboot_and_following_success_until_seen(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "system"
            user = Path(temporary) / "user"
            maintenance.record("begin", directory=directory)
            maintenance.record("fail", "APT", directory)
            maintenance.record("finish", directory=directory)
            failure = maintenance.pending_failure(directory, user)
            self.assertEqual(failure["failed_steps"], ["APT"])
            maintenance.record("begin", directory=directory)
            maintenance.record("finish", directory=directory)
            self.assertEqual(maintenance.pending_failure(directory, user)["id"], failure["id"])
            maintenance.save(user / "seen.json", {"id": failure["id"]})
            self.assertIsNone(maintenance.pending_failure(directory, user))

    def test_interrupted_run_is_reported_after_reboot(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            maintenance.record("begin", directory=directory)
            with patch.object(maintenance, "boot_id", return_value="next-boot"):
                self.assertEqual(maintenance.pending_failure(directory, directory / "user")["outcome"],
                                 "interrupted")

    def test_expected_finish_is_not_changed_by_stop_hook(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            maintenance.record("begin", directory=directory)
            maintenance.record("skip", "Heute ausgesetzt", directory)
            maintenance.record("abort", directory=directory)
            self.assertEqual(maintenance.load(directory / "status.json")["outcome"], "skipped")


if __name__ == "__main__":
    unittest.main()
