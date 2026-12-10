#!/usr/bin/env bash
set -euo pipefail
(( EUID == 0 )) || { printf 'Bitte mit sudo ausführen.\n' >&2; exit 1; }
account=${1:-${SUDO_USER:-}}
[[ -n "$account" && "$account" != root ]] || { printf 'Normalen Benutzer angeben.\n' >&2; exit 1; }
entry=$(getent passwd "$account")
IFS=: read -r account _ account_uid _ _ account_home _ <<< "$entry"
(( account_uid != 0 )) || exit 1
repo_dir=$(cd -- "$(dirname -- "$0")/.." && pwd)
[[ -f "$account_home/.config/machine-backup/config.json" && -f "$account_home/.config/machine-backup/password" ]] || { printf 'Zuerst den Backup-Assistenten abschließen.\n' >&2; exit 1; }
runuser --user "$account" -- env HOME="$account_home" /usr/bin/python3 "$repo_dir/scripts/machine-backup.py" verify
install -d -o root -g root -m 0755 /usr/local/lib/machine-backup
install -o root -g root -m 0644 "$repo_dir/scripts/machine-backup.py" /usr/local/lib/machine-backup/machine-backup.py
unit=$(< "$repo_dir/config/backup/machine-backup.service")
unit=${unit/'User=leonmarq'/"User=$account"}
unit=${unit/'Environment=HOME=/home/leonmarq'/"Environment=\"HOME=$account_home\""}
staged=$(mktemp)
trap 'rm -f -- "$staged"' EXIT
printf '%s\n' "$unit" > "$staged"
install -o root -g root -m 0644 "$staged" /etc/systemd/system/machine-backup.service
install -o root -g root -m 0644 "$repo_dir/config/backup/machine-backup.timer" /etc/systemd/system/machine-backup.timer
systemd-analyze verify /etc/systemd/system/machine-backup.service /etc/systemd/system/machine-backup.timer
systemctl daemon-reload
systemctl disable --now nextcloud-backup.timer 2>/dev/null || true
runuser --user "$account" -- env XDG_RUNTIME_DIR="/run/user/$account_uid" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$account_uid/bus" systemctl --user disable --now backup-code.timer 2>/dev/null || true
systemctl enable --now machine-backup.timer
systemctl list-timers machine-backup.timer --no-pager
