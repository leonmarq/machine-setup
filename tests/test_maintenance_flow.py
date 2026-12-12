import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "config/nightly-maintenance/nightly-maintenance.sh"


class MaintenanceFlowTests(unittest.TestCase):
    def run_flow(self, skip=False, apt_failure=False, backup_active=False, manual_backup=False, flutter=False, sdk_status=' M pubspec.lock'):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            trace = root / "trace"
            executable = root / "command"
            executable.write_text("""#!/usr/bin/python3
import os,sys
from pathlib import Path
name=Path(sys.argv[0]).name
with open(os.environ['TRACE'],'a') as log:log.write(name+' '+' '.join(sys.argv[1:])+'\\n')
if name=='date':
 print('02' if sys.argv[-1]=='+%H' else 'test-time')
 sys.exit(0)
if name=='runuser' and 'skip-check' in sys.argv:sys.exit(0 if os.environ['SKIP']=='1' else 1)
if name=='runuser' and 'backup-running' in sys.argv:sys.exit(0 if os.environ['MANUAL_BACKUP']=='1' else 1)
if name=='apt-get' and sys.argv[-1]=='update':sys.exit(int(os.environ['APT_FAILURE']))
if name=='systemctl' and 'show' in sys.argv:print('active' if os.environ['BACKUP']=='1' else 'inactive')
if name=='git':print(os.environ['SDK_STATUS'])
""")
            executable.chmod(0o755)
            for command in ('date','runuser','loginctl','apt-get','snap','flatpak','systemctl'):
                (root / command).symlink_to(executable)
            (root / "maintenance.py").write_text("""import os,sys
with open(os.environ['TRACE'],'a') as log:log.write('state '+' '.join(sys.argv[1:])+'\\n')
""")
            text = SCRIPT.read_text().replace('(( EUID != 0 ))', 'false')
            text = text.replace('export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',
                                f'export PATH={root}:/usr/bin:/bin')
            text = text.replace('readonly INSTALL_DIR=/usr/local/lib/nightly-maintenance',
                                f'readonly INSTALL_DIR={root}')
            text = text.replace('readonly SYSTEM_FLUTTER=/opt/flutter', f'readonly SYSTEM_FLUTTER={root}/absent')
            if flutter:
                sdk = root / 'flutter'
                (sdk / 'bin').mkdir(parents=True)
                (sdk / 'bin/flutter').symlink_to(executable)
                (root / 'git').symlink_to(executable)
                text = text.replace(f'readonly SYSTEM_FLUTTER={root}/absent', f'readonly SYSTEM_FLUTTER={sdk}')
            env = dict(os.environ, TRACE=str(trace), SKIP=str(int(skip)),
                       APT_FAILURE=str(int(apt_failure)), BACKUP=str(int(backup_active)), MANUAL_BACKUP=str(int(manual_backup)), SDK_STATUS=sdk_status)
            result = subprocess.run(['bash','-c',text],env=env,capture_output=True,text=True)
            return result.returncode, trace.read_text()

    def test_system_flutter_restores_generated_lockfile_before_upgrade(self):
        code, trace = self.run_flow(flutter=True)
        self.assertEqual(code, 0)
        self.assertIn('restore --source=HEAD --worktree -- pubspec.lock', trace)
        self.assertIn('flutter upgrade\n', trace)
        self.assertNotIn('flutter upgrade --force', trace)

    def test_system_flutter_preserves_other_changes(self):
        code, trace = self.run_flow(flutter=True, sdk_status=' M pubspec.lock\n M bin/flutter')
        self.assertEqual(code, 0)
        self.assertNotIn('restore --source=HEAD', trace)
        self.assertIn('flutter upgrade\n', trace)
        self.assertNotIn('flutter upgrade --force', trace)

    def test_skip_never_logs_out_updates_or_reboots(self):
        code, trace = self.run_flow(skip=True)
        self.assertEqual(code,0)
        self.assertIn('state skip Heute ausgesetzt',trace)
        self.assertNotIn('loginctl',trace)
        self.assertNotIn('apt-get',trace)
        self.assertNotIn('reboot',trace)

    def test_failed_apt_refresh_is_recorded_and_other_steps_continue(self):
        code, trace = self.run_flow(apt_failure=True)
        self.assertEqual(code,1)
        self.assertIn('state fail APT-Paketlisten',trace)
        self.assertNotIn('upgrade --with-new-pkgs',trace)
        self.assertIn('snap refresh',trace)
        self.assertIn('systemctl --no-block reboot',trace)

    def test_running_backup_prevents_logout_and_reboot(self):
        code, trace = self.run_flow(backup_active=True)
        self.assertEqual(code,0)
        self.assertIn('state skip Datensicherung läuft noch',trace)
        self.assertNotIn('loginctl',trace)
        self.assertNotIn('reboot',trace)

    def test_manual_first_backup_prevents_logout_and_reboot(self):
        code, trace = self.run_flow(manual_backup=True)
        self.assertEqual(code,0)
        self.assertIn('state skip Datensicherung läuft noch',trace)
        self.assertNotIn('loginctl',trace)
        self.assertNotIn('reboot',trace)


if __name__=='__main__':unittest.main()
