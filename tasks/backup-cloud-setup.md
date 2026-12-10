# Finish cloud backup setup

The former system `nextcloud-backup.timer` and user `backup-code.timer` are disabled at the user's request. Remote data is retained. The encrypted replacement is prepared, not yet authenticated or scheduled. Local encrypted snapshot/restore integration tests passed with temporary test data; this is not evidence that the actual Nextcloud backup is working.

The user selected exactly `~/Code`, `~/Strainvent`, `~/.gnupg`, `~/.config`, `~/.local/share/keyrings`, `~/.gitconfig` and `~/.android/debug.keystore`. Defaults and the existing local config now match. Other personal folders and `.ssh` are not standalone backup sources. A read-only check after the scope correction found zero complete Restic snapshots; no remote data was deleted.

Pending human step: run `bash scripts/setup-backup.sh` locally. It opens browser login with existing Passkeys/WebAuthn, receives a Nextcloud app password automatically, stores a separately chosen backup password with restricted permissions, shows the source set and new destination, asks before first upload, checks/restores a probe file and only then installs the single daily 21:00–21:15 system timer. Passwords must not be sent in chat. The old jobs are not re-enabled on failure.

Before considering complete, verify the real snapshot and probe recovery, timer enabled state, password recovery outside the laptop and current storage quota. Existing snapshots are retained without automatic pruning. Move this task to `tasks/archive/` after successful live setup.

Audit: `~/Dokumente/Agents/machine-setup/Backup-Pruefung-2026-12-10.md`. Restore/setup guide: `docs/dev/backups.md`. Project Knowledge context was unavailable due to its secure-store backend; implementation and audit use local files and direct read-only checks.
