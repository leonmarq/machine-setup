import configparser
import contextlib
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/machine-backup.py"
SPEC = importlib.util.spec_from_file_location("backup_login", SCRIPT)
backup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backup)
SERVER = "https://cloud.example.test/nextcloud"
FLOW = {"login": SERVER + "/login/v2/flow/test-login", "poll": {
    "token": "test-poll-token", "endpoint": SERVER + "/login/v2/poll"}}


class NextcloudLoginTests(unittest.TestCase):
    def setUp(self):
        connected = patch.object(backup, "remote_connected", return_value=False)
        self.connected = connected.start()
        self.addCleanup(connected.stop)

    def test_existing_connection_is_reused_without_creating_another_app_password(self):
        self.connected.return_value = True
        with patch.object(backup, "post_json") as post, contextlib.redirect_stdout(io.StringIO()):
            backup.browser_login()
        post.assert_not_called()

    def test_browser_login_polls_and_stores_issued_credentials_without_printing_them(self):
        credentials = {"server": SERVER, "loginName": "test-user", "appPassword": "test-app-secret"}
        output = io.StringIO()
        with patch.object(backup, "server_url", return_value=SERVER), \
             patch.object(backup, "post_json", side_effect=[FLOW, None, credentials]) as post, \
             patch.object(backup.subprocess, "run") as launch, \
             patch.object(backup.time, "sleep"), \
             patch.object(backup, "save_remote_credentials") as save, \
             contextlib.redirect_stdout(output):
            backup.browser_login()
        self.assertEqual(launch.call_args.args[0], ["xdg-open", FLOW["login"]])
        self.assertEqual(post.call_args.args, (FLOW["poll"]["endpoint"], {"token": "test-poll-token"}))
        save.assert_called_once_with("test-app-secret", "test-user", SERVER)
        self.assertNotIn("test-app-secret", output.getvalue())
        self.assertNotIn("test-poll-token", output.getvalue())

    def test_cross_origin_poll_endpoint_is_rejected_before_launch_or_token_submission(self):
        flow = dict(FLOW, poll={"token": "test-token", "endpoint": "https://other.example.test/poll"})
        with patch.object(backup, "server_url", return_value=SERVER), \
             patch.object(backup, "post_json", return_value=flow) as post, \
             patch.object(backup.subprocess, "run") as launch:
            with self.assertRaises(RuntimeError):
                backup.browser_login()
        self.assertEqual(post.call_count, 1)
        launch.assert_not_called()

    def test_server_installation_subpath_is_preserved(self):
        data = configparser.ConfigParser()
        data["nextcloud"] = {"url": SERVER + "/remote.php/dav/files/test-user/"}
        with patch.object(backup, "rclone_config", return_value=(Path("unused"), data)):
            self.assertEqual(backup.server_url(), SERVER)

    def test_failed_connection_keeps_original_remote_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "rclone.conf"
            target.write_text("[nextcloud]\ntype = webdav\npass = original-fixture\n")
            previous = target.read_bytes()
            data = configparser.ConfigParser()
            data.read(target)
            with patch.object(backup, "rclone_config", return_value=(target, data)), \
                 patch.object(backup.subprocess, "run", side_effect=[SimpleNamespace(stdout="obscured-fixture"),
                    subprocess.CalledProcessError(1, ["rclone", "lsf"]) ]):
                with self.assertRaises(subprocess.CalledProcessError):
                    backup.save_remote_credentials("test-app-secret", "test-user", SERVER)
            self.assertEqual(target.read_bytes(), previous)
            self.assertEqual(list(Path(temporary).iterdir()), [target])


if __name__ == "__main__":
    unittest.main()
