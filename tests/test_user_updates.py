import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'config/nightly-maintenance/user-updates.sh'


class UserUpdatesTests(unittest.TestCase):
    def run_updates(self, sdk_status):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            commands = root / 'commands'
            commands.mkdir()
            stub = commands / 'stub'
            stub.write_text('''#!/bin/bash
printf '%s %s\\n' "${0##*/}" "$*" >> "$TRACE"
if [[ "${0##*/}" == git ]]; then printf '%s\\n' "$SDK_STATUS"; fi
''')
            stub.chmod(0o755)
            for name in ('flatpak', 'git', 'date'):
                (commands / name).symlink_to(stub)
            sdk = root / 'fvm/versions/stable/bin'
            sdk.mkdir(parents=True)
            (sdk / 'flutter').symlink_to(stub)
            trace = root / 'trace'
            script = SCRIPT.read_text().replace(
                'export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/home/linuxbrew/.linuxbrew/bin:/usr/local/bin:/usr/bin:/bin"',
                f'export PATH="{commands}"',
            )
            result = subprocess.run(
                ['/bin/bash', '-c', script],
                env=dict(os.environ, HOME=str(root), TRACE=str(trace), SDK_STATUS=sdk_status),
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return trace.read_text()

    def test_flutter_restores_generated_lockfile_before_upgrade(self):
        trace = self.run_updates(' M pubspec.lock')
        self.assertIn('restore --source=HEAD --worktree -- pubspec.lock', trace)
        self.assertIn('flutter upgrade\n', trace)
        self.assertNotIn('--force', trace)

    def test_flutter_preserves_other_changes(self):
        trace = self.run_updates(' M pubspec.lock\n M bin/flutter')
        self.assertNotIn('restore --source=HEAD', trace)
        self.assertIn('flutter upgrade\n', trace)
        self.assertNotIn('--force', trace)


if __name__ == '__main__':
    unittest.main()
