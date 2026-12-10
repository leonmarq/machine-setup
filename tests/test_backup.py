import importlib.util
import contextlib
import io
import os
import json
from pathlib import Path
import secrets
import shutil
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/machine-backup.py"
SPEC = importlib.util.spec_from_file_location("backup", SCRIPT)
backup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backup)


class BackupConfigurationTests(unittest.TestCase):
    def test_configure_creates_private_password_and_recoverable_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            (home / "Code").mkdir()
            for name in ("Strainvent", "Trainvent", "Dokumente", "Bilder", "Desktop", "Musik", "Videos", ".ssh"):
                (home / name).mkdir()
            config_dir = home / ".config/machine-backup"
            password = config_dir / "password"
            config_file = config_dir / "config.json"
            fixture = "test-fixture-backup-password-12345"
            previous_umask = os.umask(0)
            try:
                with patch.multiple(backup, HOME=home, CONFIG_DIR=config_dir, PASSWORD_FILE=password,
                                    CONFIG_FILE=config_file, EXCLUDES=[str(password)]), \
                     patch.object(backup.sys, "stdin", io.StringIO(fixture + "\n")), \
                     contextlib.redirect_stdout(io.StringIO()):
                    backup.configure()
            finally:
                os.umask(previous_umask)
            self.assertEqual(password.read_text(), fixture + "\n")
            self.assertEqual(password.stat().st_mode & 0o777, 0o600)
            self.assertEqual(config_dir.stat().st_mode & 0o777, 0o700)
            data = json.loads(config_file.read_text())
            self.assertEqual(set(data["sources"]), {str(home / "Code"), str(home / "Strainvent"), str(config_dir.parent)})
            self.assertIn(str(password), data["excludes"])
            self.assertTrue((config_dir / "restore-probe.txt").is_file())

    def test_configure_preserves_existing_password(self):
        with tempfile.TemporaryDirectory() as temporary:
            config_dir = Path(temporary)
            password = config_dir / "password"
            password.write_text("existing-test-fixture")
            with patch.multiple(backup, CONFIG_DIR=config_dir, PASSWORD_FILE=password,
                                CONFIG_FILE=config_dir / "config.json"):
                with self.assertRaises(RuntimeError):
                    backup.configure()
            self.assertEqual(password.read_text(), "existing-test-fixture")


@unittest.skipUnless(shutil.which("restic", path=backup.PATH), "Restic required for local integration test")
class BackupTests(unittest.TestCase):
    def test_encrypted_snapshot_can_restore_and_excludes_its_password(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config_dir = root / "config"
            config_dir.mkdir()
            password = config_dir / "password"
            password.write_text(secrets.token_hex(32))
            probe = config_dir / "restore-probe.txt"
            probe.write_text("restore-test-" + secrets.token_hex(32))
            config_file = config_dir / "config.json"
            config_file.write_text(json.dumps({"repository": str(root / "repository"),
                "sources": [str(config_dir)], "excludes": [str(password)]}))
            with patch.multiple(backup, CONFIG_DIR=config_dir, PASSWORD_FILE=password,
                                CONFIG_FILE=config_file, STATE_DIR=root / "state"):
                backup.initialize()
                backup.backup()
                backup.verify()
                listing = backup.restic("ls", "latest", "--json", capture=True).stdout
                paths = [entry.get("path") for line in listing.splitlines() if (entry := json.loads(line))]
                self.assertNotIn(str(password), paths)
                self.assertIn(str(probe), paths)
                target = root / "restored"
                backup.restore(target)
                self.assertEqual((target / probe.relative_to("/")).read_bytes(), probe.read_bytes())
                self.assertEqual(json.loads((root / "state/status.json").read_text())["outcome"], "success")


if __name__ == "__main__":
    unittest.main()
