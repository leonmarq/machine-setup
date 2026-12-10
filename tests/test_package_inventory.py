import contextlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/sync-package-inventory.py"
SPEC = importlib.util.spec_from_file_location("inventory", SCRIPT)
inventory = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(inventory)


class InventoryTests(unittest.TestCase):
    def run_snapshot(self, directory, packages, hostname="test-machine"):
        with patch.object(inventory.sys, "argv", [str(SCRIPT), "--output-dir", str(directory)]), \
             patch.object(inventory.socket, "gethostname", return_value=hostname), \
             patch.object(inventory, "collect", return_value=packages), \
             contextlib.redirect_stdout(io.StringIO()):
            inventory.main()

    def test_identical_inventory_preserves_file(self):
        with tempfile.TemporaryDirectory() as directory:
            self.run_snapshot(directory, [("APT", ["git"])])
            output = Path(directory) / "test-machine.md"
            previous = output.stat().st_mtime_ns
            self.run_snapshot(directory, [("APT", ["git"])])
            self.assertEqual(output.stat().st_mtime_ns, previous)

    def test_new_machine_keeps_old_machine_and_changed_inventory_replaces_own(self):
        with tempfile.TemporaryDirectory() as directory:
            self.run_snapshot(directory, [("APT", ["git"])])
            self.run_snapshot(directory, [("APT", ["curl"])], hostname="new-machine")
            old = Path(directory) / "test-machine.md"
            self.assertIn("git", old.read_text())
            self.run_snapshot(directory, [("APT", ["vim"])])
            self.assertIn("vim", old.read_text())
            self.assertIn("curl", (Path(directory) / "new-machine.md").read_text())
            self.assertEqual(len(list(Path(directory).iterdir())), 2)

    def test_query_failure_keeps_previous_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            self.run_snapshot(directory, [("APT", ["git"])])
            output = Path(directory) / "test-machine.md"
            previous = output.read_bytes()
            with patch.object(inventory.sys, "argv", [str(SCRIPT), "--output-dir", directory]), \
                 patch.object(inventory, "collect", side_effect=RuntimeError("APT unavailable")):
                with self.assertRaises(RuntimeError):
                    inventory.main()
            self.assertEqual(output.read_bytes(), previous)


if __name__ == "__main__":
    unittest.main()
