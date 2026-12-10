import importlib.util
import json
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/machine-backup.py"
SPEC = importlib.util.spec_from_file_location("backup_locks", SCRIPT)
backup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backup)
RESTIC = shutil.which("restic", path=backup.PATH)


@unittest.skipUnless(RESTIC, "Restic required for lock integration test")
class BackupLockTests(unittest.TestCase):
    def test_verification_recovers_dead_process_lock_but_preserves_live_process_lock(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config_dir = root / "config"
            config_dir.mkdir()
            password = config_dir / "password"
            password.write_text(secrets.token_hex(32))
            (config_dir / "restore-probe.txt").write_text("restore-probe-fixture")
            configuration = config_dir / "config.json"
            repository = root / "repository"
            configuration.write_text(json.dumps({"repository": str(repository),
                "sources": [str(config_dir)], "excludes": [str(password)]}))
            with patch.multiple(backup, CONFIG_DIR=config_dir, PASSWORD_FILE=password,
                                CONFIG_FILE=configuration, STATE_DIR=root / "state"):
                backup.initialize()
                backup.backup()
                process = subprocess.Popen([RESTIC, "-r", str(repository), "--password-file", str(password),
                    "backup", "--stdin", "--stdin-filename", "lock-fixture"], stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                try:
                    deadline = time.monotonic() + 10
                    while not list((repository / "locks").glob("*")):
                        if process.poll() is not None or time.monotonic() > deadline:
                            self.fail("Restic did not acquire the fixture lock")
                        time.sleep(0.05)
                    with self.assertRaises(subprocess.CalledProcessError):
                        backup.verify()
                    self.assertIsNone(process.poll())
                    self.assertTrue(list((repository / "locks").glob("*")))
                    process.kill()
                    process.wait(timeout=10)
                    backup.verify()
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.wait(timeout=10)
                    process.stdin.close()
