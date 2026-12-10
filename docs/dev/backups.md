# Encrypted backup and recovery

## One backup job

The replacement uses Restic 0.20.0 (installed with Homebrew) for encrypted, versioned snapshots and the existing rclone Nextcloud connection for transport. The old `nextcloud-backup.timer` and user `backup-code.timer` are disabled. Their remote data is retained. The old root-level Nextcloud tutorial describes the superseded setup.

The new repository is `rclone:nextcloud:Backups/Encrypted/<hostname>`. Its password is distinct from the Nextcloud app password. Repository contents, names and metadata are encrypted before upload. This does not encrypt the live source files on the laptop. For unattended operation, the backup password is stored locally with mode 0600 under `~/.config/machine-backup/password`; the directory is 0700. This password file is excluded from its own backup. A separate copy outside this computer is required for disaster recovery.

## Finish setup locally

From the repository root:

```bash
bash scripts/setup-backup.sh
```

The assistant guides four steps:

1. If the existing connection still works, it is reused without creating another app password. Otherwise the assistant opens Nextcloud in your default browser using Login Flow v2, named `Linux-Laptop`. Sign in with an existing passkey/WebAuthn device or your usual login method, then grant access. Nextcloud issues an app password in the background; there is no password to copy. The assistant checks the connection before replacing the local rclone config. Poll tokens and app passwords are not printed or passed through command arguments. Login/poll URLs must remain on the configured HTTPS server; redirects are rejected.
2. Choose a separate backup password of at least 20 characters. Save it in your password manager and keep an independent emergency copy before continuing. The assistant does not overwrite an existing backup password.
3. Review the exact source directories and the new repository path. Confirm before creating it, uploading the first encrypted snapshot and checking/restoring a probe file. Existing remote backups are untouched.
4. Approve installing the single new daily timer with sudo. Its installer verifies recovery before enabling the timer.

Never enter passwords or private keys in chat. The setup assistant intentionally runs in your own terminal. The browser login grants Nextcloud access to this device; it is separate from the backup encryption password and is not a shared login token for unrelated services. A failed stage stops setup; the old disabled timers are not re-enabled.

## Coverage

The selected scope is exactly `~/Code`, `~/Strainvent`, `~/.gnupg`, `~/.config`, `~/.local/share/keyrings`, `~/.gitconfig` and `~/.android/debug.keystore`, where present at setup. Other personal folders and standalone credential locations are not automatically included. Local configuration is stored in `~/.config/machine-backup/config.json`; review it before the first upload. Folders added later are not silently included.

Build outputs, common dependency directories, caches and Nextcloud's transient sync databases are excluded. The `build` name matches at every directory depth. VS Code/Electron `Cache`, `Code Cache`, `GPUCache`, `CachedData` and related shader/cache directories are excluded while `Code/User` settings remain included. `.git` and project secrets are included in the encrypted backup. Exclusions such as `build`, `dist` and `target` match directory names anywhere; rename or narrow them in local configuration if those names contain source data. Downloads, arbitrary external disks, cloud-only files and app data outside the selected paths (including many Snap/Flatpak profiles) are not included by default. Some browser profiles under `.config` are included, but this is not a guarantee of complete browser/session recovery. Password-manager login/emergency recovery should be maintained separately; a local application cache is not proof of recoverability.

No retention/deletion policy is enabled yet: all Restic snapshots are retained. The Nextcloud storage quota must accommodate the first backup and future changes. Old rclone mirrors/archives are not pruned or removed by the replacement.

## Interrupted uploads and proxy errors

A 502 from Nextcloud's gateway can surface as a 500 through rclone's local Restic bridge. Restic retries failed uploads, but this does not prove the server issue is resolved. Re-running setup reuses the initialized repository and password. Aborting does not create a completed snapshot; uploaded encrypted packs may remain. Before checking, the helper runs plain `restic unlock` to remove only locks Restic identifies as stale; it never uses `--remove-all`. Live locks still block the exclusive check. A local integration test verifies both behaviors. Do not delete the repository or change its password to retry.

The rclone backend now limits concurrency to two and uses the old backup's `--disable-http2` / `--low-level-retries 20` settings. These are conservative transport settings, not proof of a server-side fix. Repeated 502s require Nextcloud/reverse-proxy logs for the timestamp. Deliberate interruption is recorded as `interrupted`, not left as `running`.

## Schedule and inspection

After successful setup, `machine-backup.timer` runs daily between 21:00 and 21:15 Europe/Berlin. It catches up missed runs when possible. A running backup causes the 02:00 maintenance script to skip that day's logout/updates/reboot. An inventory/update skip does not disable this backup timer.

```bash
systemctl list-timers machine-backup.timer
journalctl -u machine-backup.service
python3 scripts/machine-backup.py snapshots
python3 scripts/machine-backup.py verify
```

`verify` checks repository structure and restores/compares the dedicated probe file, not every backed-up byte. Periodically test recovery of representative personal files and keys into an isolated folder. It does not overwrite the originals. Failed backups are recorded in `~/.local/state/machine-backup/` and the service journal; the login update notice currently reports update-service failures.

## Recover after replacing the computer

You need the Nextcloud account/app access and the repository password independently of the lost computer. The password manager must itself be recoverable without relying on this laptop or only on the backup being opened. The documented Git-crypt key copy in the password manager was not independently verified in this audit.

1. Install Restic and rclone. Configure a new `nextcloud` WebDAV remote locally, or restore its settings from a separately protected source. The remote URL/account are not sufficient without credentials.
2. Unlock the setup repo as described in `secrets.md`. If SSH access is unavailable, download/clone the public repo over HTTPS first; restore the Git-crypt key from the password manager. The encrypted backup itself does not depend on first unlocking the setup repo.
3. Put the **old** repository path and its password into local `~/.config/machine-backup/config.json` / `password`, preserving 0700/0600. The path includes the old hostname; do not accidentally initialize a new empty repository for recovery. The config requires `repository`, `sources` and `excludes` fields; a copy of the old config is itself in the encrypted backup. Restic can also be used directly with `-r` and an interactive password prompt, without this config.
4. Restore to a new empty folder:

```bash
python3 scripts/machine-backup.py restore --target "$HOME/backup-restore"
```

Absolute source paths appear under this target, for example `backup-restore/home/<old-user>/...`. Inspect the result, then copy selected data into the new home. Do not overwrite the entire new home or its credential stores blindly.

5. SSH keys are outside the selected scope and need an independent recovery route. Restore `.gnupg` with private permissions; GPG key availability depends on what existed in the snapshot. Cloud/CLI/browser accounts may require a new login. GNOME keyrings may require the old login password. Signing keys outside the captured directories need a separate verified backup.
6. Configure a fresh backup for the new host after verifying the recovered data. Keep the old repository until the replacement's backup and recovery are proven.

The dated audit report is saved outside the repo under `~/Dokumente/Agents/machine-setup/Backup-Pruefung-2026-12-10.md`. Its findings precede any successful cloud setup.

Sources: [Restic repositories and password recovery](https://restic.readthedocs.io/en/stable/030_preparing_a_new_repo.html), [Restic restore](https://restic.readthedocs.io/en/stable/050_restore.html), [rclone sync](https://rclone.org/commands/rclone_sync/), [rclone password obscuring](https://rclone.org/commands/rclone_obscure/), [Nextcloud Login Flow v2](https://docs.nextcloud.com/server/latest/developer_manual/client_apis/LoginFlow/index.html#login-flow-v2). rclone's password obscuring protects against accidental reading, not against an attacker with the config file.
