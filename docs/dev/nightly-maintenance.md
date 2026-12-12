# Nightly maintenance

## Restore on another machine

Clone and unlock this repository as described in the README. Install Ubuntu, the desired apps and the APT, Snap and Flatpak package managers. Then, from the repository root:

```bash
sudo bash scripts/install-nightly-maintenance.sh "$USER"
```

Requirements include `python3-gi` (Gio/GLib desktop notifications) and `zenity` (log viewer), in addition to the package managers.

The installer resolves the account's home directory, installs root-owned copies of the scripts and units, and enables the timer. Re-running it updates the installation. It does not execute the maintenance service or reboot immediately. Files under `config/nightly-maintenance/` are installer inputs, not Stow symlinks.

Only the configuration is restored. The [package inventory](package-inventory.md) is a reference for selecting apps; it does not restore application data, credentials, repositories or project dependencies.

## Warning, skipping and errors

At 01:55 Europe/Berlin a desktop notification warns that the user will be logged out at 02:00. Choose **Heute aussetzen** before 02:00 to skip that local day's inventory, updates and reboot. Tomorrow's scheduled run is unaffected. Closing the notification does not skip the run. The button requires an active desktop session and working desktop notifications; a locked/logged-out session may not show it.

The warning timer requests waking from suspend five minutes before maintenance. It does not catch up missed warnings. After login, a desktop autostart entry shows the most recent unacknowledged failure, including a run interrupted by reboot. **Details anzeigen** opens the update log. A warning or failure is not an interactive gate: without skipping, maintenance continues as scheduled.

Failure metadata survives reboot in `/var/lib/nightly-maintenance/`; it contains dates and step labels, not credentials. The selected user's skip/seen markers live under `~/.local/state/nightly-maintenance/`. An unacknowledged failure is retained even if a later night's run succeeds.

If `machine-backup.service` or a manually started backup (including the first setup backup) is still running at 02:00, maintenance is skipped for that day so it does not interrupt the backup. If it is started after the maintenance check, this protection cannot retroactively delay the update; the default backup schedule is 21:00.

## Schedule and behavior

At 02:00 Europe/Berlin each day, `nightly-maintenance.timer` starts `nightly-maintenance.service`. The script first refreshes the selected user's package inventory in this repository, then ends the selected user's sessions and processes before running updates, then requests a normal reboot after they finish. Unsaved work may be lost. There is no fixed reboot time or hard update timeout.

The timer requests waking from suspend, subject to hardware support. It cannot power on a shut-down machine. Missed runs are not caught up at boot; a delayed trigger outside the 02:00–02:59 Berlin time window is skipped. The schedule follows German daylight saving time.

A failed inventory refresh preserves the previous list and is logged; updates still proceed. Individual update failures are logged and do not prevent the remaining steps or reboot. Failure to terminate the user's processes aborts the run. A failed APT index refresh skips the APT upgrade. Existing modified APT configuration files are retained.

## Update scope and paths

| Tool | Updated scope / expected location |
| --- | --- |
| APT | Installed packages, including required new dependencies; no distribution release upgrade |
| Snap | Installed snaps |
| Flatpak | System and selected user's installations |
| npm | Global packages under NVM's `default` Node version; `~/.nvm/nvm.sh` |
| Homebrew | Installed formulae/casks; `/home/linuxbrew/.linuxbrew/bin` |
| pipx | Installed pipx applications |
| uv | Installed uv tools |
| Rustup | Installed official update channels and rustup |
| Flutter / Dart | `/opt/flutter` and `~/fvm/versions/stable`; bundled Dart follows Flutter |

Optional user tools are updated when found in `~/.local/bin`, `~/.cargo/bin`, Homebrew's bin directory, or the standard system paths. If a Flutter SDK's only local change is an unstaged modification to its root `pubspec.lock`, maintenance restores that generated lockfile from HEAD before a normal upgrade. Flutter's own local-change protection remains enabled for other changes. Flutter retains its configured channel; these two installations currently use stable.

Adapt the source scripts before installing if SDK/package-manager paths differ. Version-pinned SDKs, Node itself, separately installed Cargo/Dart executables, firmware and project dependencies are outside this update scope. The service targets one account; it does not log out other users or stop all system services.

## Inspect, preview and disable

```bash
systemctl list-timers nightly-maintenance.timer
systemctl cat nightly-maintenance.service nightly-maintenance.timer
journalctl -u nightly-maintenance.service
```

Preview commands without updating, logging out or rebooting:

```bash
bash config/nightly-maintenance/nightly-maintenance.sh --check
bash config/nightly-maintenance/user-updates.sh --check
```

The user preview resolves your NVM default and prints the Flutter upgrade command. The root preview prints the installed user-script invocation; preview the user script separately as shown above.

Disable future runs (does not interrupt a maintenance service already running):

```bash
sudo systemctl disable --now nightly-maintenance.timer nightly-maintenance-warning.timer
```

The installer binds the inventory output to the location of this repository. If you move it, rerun the installer. Keep it writable by the selected user. Installed scripts live in `/usr/local/lib/nightly-maintenance/`; unit files live in `/etc/systemd/system/`. Editing this repo does not change installed copies until the installer is rerun. Do not manually start the service to test it: during the maintenance window it terminates your processes and reboots.
