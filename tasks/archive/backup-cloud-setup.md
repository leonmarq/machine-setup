# Cloud backup setup completed — 2026-12-10

Browser authentication with the existing Bitwarden passkey created the Nextcloud device access named `Linux-Laptop`. The backup password was entered locally and is stored with restricted permissions; it was not exposed in chat. The user chose the password-manager entry name `files-backup`. Independent recovery of the password-manager account itself remains the user's responsibility.

The selected scope is exactly `~/Code`, `~/Strainvent`, `~/.gnupg`, `~/.config`, `~/.local/share/keyrings`, `~/.gitconfig` and `~/.android/debug.keystore`. Defaults and local configuration match. Other personal folders and `.ssh` are not standalone backup sources. Build directories at all depths and editor caches are excluded.

The first successful snapshot is `af34e8f4` in repository `39ba58fa`: 208843 files, 13.694 GiB processed, 4.617 GiB stored for that run, according to the completed backup output. A stale lock from the earlier aborted PID 3467375 prevented the initial verification. The process was confirmed absent, plain `restic unlock` removed one stale lock, and the real repository check plus byte-for-byte probe restore succeeded. The check reports nine additional unreferenced files from earlier attempts as non-critical; no pruning or snapshot deletion was performed.

The helper now removes only Restic-classified stale locks before verification. A real local process test proves that live locks still block verification and that locks left by a killed process are recovered.

`machine-backup.timer` is enabled for daily 21:00–21:15 Europe/Berlin; the installer repeated the real check/probe successfully before enabling it. Both former timers are disabled; remote legacy data is retained. The nightly maintenance skips logout/reboot while this backup (including a manual one) holds its local lock.

No retention/pruning policy is enabled; snapshots accumulate and storage quota needs monitoring. A sample restore and structural check do not verify every stored data byte or every application's recovery. Existing docs explain isolated restore and off-machine password recovery.

Audit: `~/Dokumente/Agents/machine-setup/Backup-Pruefung-2026-12-10.md`. Guide: `docs/dev/backups.md`. Project Knowledge context was unavailable due to its secure-store backend; evidence is from local files, actual service configuration and direct repository checks.
