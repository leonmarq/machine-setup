# machine-setup
my current config

> [!NOTE]
> This is written for my German system and personal needs, so it may need changes on other people's machines.

## Type
HP Elitebook 8 G1i 16"

## How to dual boot
> [!NOTE]
> you need windows 11 preinstalled

1. disable Bitlocker: https://documentation.ubuntu.com/desktop/en/latest/how-to/turn-off-bitlocker-in-windows/#turn-off-bitlocker-in-windows
2. Enable MS UEFI CA key: https://support.hp.com/us-en/document/ish_8680345-8679627-16
3. install linux from usb: https://linuxconfig.org/how-to-install-ubuntu-alongside-windows-11-dual-boot
4. resort grub bootmenu: https://ubuntuhandbook.org/index.php/2024/12/os-kernel-boot-default-ubuntu-linux/

## Windows


## Ubuntu
1. pull this repo, unlock it ([docs/dev/secrets.md](docs/dev/secrets.md)), then create symlinks with stowGUI
2. agent config (Claude Code, Codex): see [docs/dev/agents.md](docs/dev/agents.md)

### Daily updates and restart

On a new Ubuntu machine, install the apps and package managers first, then run from this repository:

```bash
sudo bash scripts/install-nightly-maintenance.sh "$USER"
```

This restores the 01:55 warning with “Heute aussetzen”, the daily 02:00 Europe/Berlin timer and a failure notice after login. The maintenance run uses your current user. It closes apps, updates the installed tools (including Flutter and Dart), then reboots. Save your work before 02:00. Installation itself does not run updates or reboot.

See [the maintenance guide](docs/dev/nightly-maintenance.md) for scope, paths, checks and disabling the timer. The scripts and timer are versioned in this repo; changes must be reinstalled on each machine.[^ai-curated]

### Backups

Use one encrypted, versioned backup of `~/Code`, `~/Strainvent` and the explicitly selected hidden configuration/key locations instead of the two old rclone jobs. Other personal folders are not included:

```bash
bash scripts/setup-backup.sh
```

Sign in to Nextcloud in the browser (existing passkeys work), choose a separate backup password locally, review the folders, then complete the first backup and recovery test before enabling the daily 21:00 schedule. Old remote backups stay untouched. Keep the backup password outside this computer. See [backup setup and recovery](docs/dev/backups.md).

### Installed programs

[Per-machine package lists](packages/) are a reference for choosing programs on a new installation. They are refreshed at the start of the daily 02:00 maintenance run, before logout and updates. The maintenance installer above also configures this step.

Refresh manually from the repository root:

```bash
python3 scripts/sync-package-inventory.py
```

Each hostname gets its own file, so a new machine keeps the previous machine's list. The inventory is saved locally without automatic commits or pushes; commit and push it before retiring a machine. It does not install anything. See [the inventory guide](docs/dev/package-inventory.md) for coverage and limitations.

### fingerprint service

### Shortcuts
| Command            | Shortcut     | Usecase     |
| ------------------ | ------------ | ----------- |
| sh -c 'kill -9 -1' | ctrl+alt+end | quitǹlogout |
|                    |              |             |

[^ai-curated]: The Flutter generated-lockfile handling in `config/nightly-maintenance/nightly-maintenance.sh` and `user-updates.sh`, its regression tests in `tests/test_maintenance_flow.py` and `tests/test_user_updates.py`, and the corresponding maintenance guide updates were curated with AI assistance from OpenAI.
