import importlib.util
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
